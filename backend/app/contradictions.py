"""Contradiction detection (Improvement 2): quotes both sides and prevents Confirmed status."""

import re
from typing import Optional

from app.schemas import (
    CandidateContradiction,
    ContradictionFlag,
    RequirementCategory,
    RequirementStatus,
    TextSpan,
    VerifiedRequirement,
)
from app.verifier import find_quote_span

_WORD_TO_NUM = {
    "one": 1,
    "single": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
}

_PAGE_COUNT_RE = re.compile(
    r"\b(one|single|two|three|four|five|six|seven|eight|nine|ten|\d+)\s*[-\s]?\s*(?:separate\s+)?pages?\b",
    re.IGNORECASE,
)
_SEPARATE_PAGE_RE = re.compile(
    r"\b(?:a\s+)?separate\s+[a-z]+\s+page\b",
    re.IGNORECASE,
)


def _parse_number_token(token: str) -> Optional[int]:
    low = token.lower().strip()
    if low.isdigit():
        return int(low)
    return _WORD_TO_NUM.get(low)


def _spans_overlap(a: Optional[TextSpan], b: Optional[TextSpan]) -> bool:
    if a is None or b is None or a.source != b.source:
        return False
    return not (a.end <= b.start or a.start >= b.end)


def _extract_page_counts_from_text(text: str) -> frozenset[int]:
    counts: set[int] = set()
    for m in _PAGE_COUNT_RE.finditer(text):
        parsed = _parse_number_token(m.group(1))
        if parsed is not None and parsed > 0:
            counts.add(parsed)
    return frozenset(counts)


def _conflict_signature(flag: ContradictionFlag) -> Optional[tuple[str, ...]]:
    """
    Build a canonical signature for a contradiction so repeated wording or
    overlapping deterministic + AI detections of the same conflict deduplicate cleanly,
    while genuinely independent contradictions remain distinct.
    """
    topic_low = flag.topic.lower()
    combined = f"{flag.quote_a} {flag.quote_b}"

    if "page" in topic_low or _PAGE_COUNT_RE.search(combined):
        counts = _extract_page_counts_from_text(combined)
        if len(counts) >= 2:
            return ("page_count", *(str(c) for c in sorted(counts)))
        if _SEPARATE_PAGE_RE.search(combined) and (
            1 in counts or re.search(r"\b(?:one|single)\b", combined, re.IGNORECASE)
        ):
            return ("page_structure", "single_vs_separate")

    if flag.id.startswith("contradiction-incl-excl") or "conflicting requirement" in topic_low:
        stop_words = {
            "conflicting", "requirement", "no", "not", "without", "excluded",
            "include", "website", "app", "page", "pages", "with", "and", "the",
            "for", "is", "required",
        }
        tokens_a = {
            w for w in re.findall(r"[a-z0-9]+", flag.quote_a.lower())
            if len(w) > 2 and w not in stop_words
        }
        tokens_b = {
            w for w in re.findall(r"[a-z0-9]+", flag.quote_b.lower())
            if len(w) > 2 and w not in stop_words
        }
        shared = tokens_a & tokens_b
        if shared:
            return ("incl_excl", *sorted(shared))

    return None


def _is_duplicate_contradiction(
    candidate: ContradictionFlag,
    existing_flags: list[ContradictionFlag],
) -> bool:
    """Return True when `candidate` represents the same underlying conflict as an existing flag."""
    cand_pair = tuple(sorted([candidate.quote_a.lower(), candidate.quote_b.lower()]))
    cand_sig = _conflict_signature(candidate)

    for existing in existing_flags:
        existing_pair = tuple(sorted([existing.quote_a.lower(), existing.quote_b.lower()]))
        if cand_pair == existing_pair:
            return True

        # Overlapping spans on both sides indicate the exact same two conflicting phrases
        same_spans = (
            _spans_overlap(candidate.span_a, existing.span_a)
            and _spans_overlap(candidate.span_b, existing.span_b)
        )
        swapped_spans = (
            _spans_overlap(candidate.span_a, existing.span_b)
            and _spans_overlap(candidate.span_b, existing.span_a)
        )
        if same_spans or swapped_spans:
            return True

        # Same semantic conflict (e.g., repeated 3-vs-5 page count wording or AI + deterministic rule)
        if cand_sig is not None and cand_sig == _conflict_signature(existing):
            return True

    return False


def _detect_deterministic_contradictions(
    source_text: str,
    verified_items: list[VerifiedRequirement],
) -> list[ContradictionFlag]:
    """Detect high-confidence contradictions deterministically in Python."""
    flags: list[ContradictionFlag] = []

    # 1. Conflicting page counts (e.g., "three-page website" vs "five separate pages", or "one page" vs "separate menu page")
    page_mentions: list[tuple[int, str, TextSpan]] = []
    for m in _PAGE_COUNT_RE.finditer(source_text):
        count = _parse_number_token(m.group(1))
        if count is not None and count > 0:
            span = TextSpan(start=m.start(), end=m.end(), source="original")
            page_mentions.append((count, m.group(0), span))

    if len(page_mentions) >= 2:
        distinct_counts = {c for c, _, _ in page_mentions}
        if len(distinct_counts) >= 2:
            first = page_mentions[0]
            second = next(pm for pm in page_mentions[1:] if pm[0] != first[0])
            flags.append(
                ContradictionFlag(
                    id="contradiction-pages-count",
                    topic="Page count",
                    quote_a=first[1],
                    span_a=first[2],
                    quote_b=second[1],
                    span_b=second[2],
                    explanation=(
                        f"Conflicting page counts stated: '{first[1]}' ({first[0]}) "
                        f"versus '{second[1]}' ({second[0]})."
                    ),
                )
            )

    # Check "one page" / "single page" vs "separate <name> page"
    single_page_mentions = [pm for pm in page_mentions if pm[0] == 1]
    separate_page_match = _SEPARATE_PAGE_RE.search(source_text)
    if single_page_mentions and separate_page_match and not flags:
        first = single_page_mentions[0]
        sep_span = TextSpan(
            start=separate_page_match.start(),
            end=separate_page_match.end(),
            source="original",
        )
        flags.append(
            ContradictionFlag(
                id="contradiction-single-vs-separate",
                topic="Page structure",
                quote_a=first[1],
                span_a=first[2],
                quote_b=separate_page_match.group(0),
                span_b=sep_span,
                explanation=(
                    f"Request asks for '{first[1]}' while also requesting '{separate_page_match.group(0)}'."
                ),
            )
        )

    # 2. Inclusion vs. exclusion conflict on overlapping feature keywords
    positive_features = [
        item
        for item in verified_items
        if item.span is not None
        and not item.is_exclusion
        and item.category in (RequirementCategory.FEATURE, RequirementCategory.DELIVERABLE)
    ]
    exclusions = [
        item
        for item in verified_items
        if item.span is not None
        and (item.is_exclusion or item.category == RequirementCategory.EXCLUSION)
    ]

    stop_words = {"no", "not", "without", "excluded", "include", "website", "app", "page", "pages", "with", "and", "the", "for", "is", "required"}
    for pos in positive_features:
        pos_tokens = {
            w for w in re.findall(r"[a-z0-9]+", f"{pos.summary} {pos.quote or ''}".lower())
            if len(w) > 2 and w not in stop_words
        }
        for exc in exclusions:
            exc_tokens = {
                w for w in re.findall(r"[a-z0-9]+", f"{exc.summary} {exc.quote or ''}".lower())
                if len(w) > 2 and w not in stop_words
            }
            shared = pos_tokens & exc_tokens
            if shared and pos.quote and exc.quote and not _spans_overlap(pos.span, exc.span):
                candidate_flag = ContradictionFlag(
                    id=f"contradiction-incl-excl-{len(flags)+1}",
                    topic=f"Conflicting requirement ({', '.join(sorted(shared))})",
                    quote_a=pos.quote,
                    span_a=pos.span,
                    quote_b=exc.quote,
                    span_b=exc.span,
                    explanation="One part of the request asks for this feature while another part excludes it.",
                )
                if not _is_duplicate_contradiction(candidate_flag, flags):
                    flags.append(candidate_flag)

    return flags


def detect_and_apply_contradictions(
    source_text: str,
    candidate_contradictions: list[CandidateContradiction],
    verified_items: list[VerifiedRequirement],
) -> tuple[list[ContradictionFlag], list[VerifiedRequirement]]:
    """
    Verify AI-proposed contradictions against exact quotes, merge deterministic Python
    contradiction checks, and prevent any contradictory item from remaining Confirmed.
    """
    verified_flags: list[ContradictionFlag] = _detect_deterministic_contradictions(
        source_text, verified_items
    )

    for idx, cand in enumerate(candidate_contradictions, start=1):
        match_a = find_quote_span(source_text, cand.quote_a, source_label="original")
        match_b = find_quote_span(source_text, cand.quote_b, source_label="original")
        if not match_a or not match_b:
            continue

        qa, span_a = match_a
        qb, span_b = match_b
        if qa.lower() == qb.lower() and span_a.start == span_b.start:
            continue

        candidate_flag = ContradictionFlag(
            id=f"contradiction-ai-{idx}",
            topic=cand.topic,
            quote_a=qa,
            span_a=span_a,
            quote_b=qb,
            span_b=span_b,
            explanation=cand.explanation,
        )
        if _is_duplicate_contradiction(candidate_flag, verified_flags):
            continue

        verified_flags.append(candidate_flag)

    if not verified_flags:
        return [], verified_items

    # Prevent contradictory Confirmed items from remaining Confirmed.
    updated_items: list[VerifiedRequirement] = []
    for item in verified_items:
        matching_flag: Optional[ContradictionFlag] = None
        for flag in verified_flags:
            if (
                _spans_overlap(item.span, flag.span_a)
                or _spans_overlap(item.span, flag.span_b)
                or (
                    item.checklist_key == "pages"
                    and "page" in flag.topic.lower()
                )
            ):
                matching_flag = flag
                break

        if matching_flag and item.status == RequirementStatus.CONFIRMED:
            updated_items.append(
                item.model_copy(
                    update={
                        "status": RequirementStatus.UNCLEAR,
                        "reason": (
                            f"Blocked from Confirmed due to contradiction ({matching_flag.topic}): "
                            f"{matching_flag.explanation}"
                        ),
                        "clarification_question": (
                            f"Your request says both \"{matching_flag.quote_a}\" and "
                            f"\"{matching_flag.quote_b}\" — which one should we follow?"
                        ),
                    }
                )
            )
        else:
            updated_items.append(item)

    return verified_flags, updated_items
