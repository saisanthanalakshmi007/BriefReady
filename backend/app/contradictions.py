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


_MONTH_MAP = {
    "january": 1, "jan": 1,
    "february": 2, "feb": 2,
    "march": 3, "mar": 3,
    "april": 4, "apr": 4,
    "may": 5,
    "june": 6, "jun": 6,
    "july": 7, "jul": 7,
    "august": 8, "aug": 8,
    "september": 9, "sep": 9, "sept": 9,
    "october": 10, "oct": 10,
    "november": 11, "nov": 11,
    "december": 12, "dec": 12,
}

_FREE_PRICING_RE = re.compile(
    r"\b(?:must\s+be\s+free|completely\s+free|free\s+to\s+use|free\s+(?:app|application|website|platform|for\s+users)|at\s+no\s+cost)\b",
    re.IGNORECASE,
)
_PAID_SUBSCRIPTION_RE = re.compile(
    r"\b(?:mandatory\s+subscription|paid\s+subscription|monthly\s+subscription|users?\s+must\s+pay(?:\s+a\s+mandatory\s+subscription)?|paid\s+plan|subscription\s+fee)\b",
    re.IGNORECASE,
)

_BEFORE_DATE_RE = re.compile(
    r"\b(?:launch|ready|complete|completed|live|due)?\s*before\s+(\d{1,2})\s+(january|jan|february|feb|march|mar|april|apr|may|june|jun|july|jul|august|aug|september|sep|sept|october|oct|november|nov|december|dec)(?:\s+(20\d{2}))?\b",
    re.IGNORECASE,
)
_AFTER_DATE_RE = re.compile(
    r"\b(?:launch|ready|complete|completed|live|start)?\s*after\s+(\d{1,2})\s+(january|jan|february|feb|march|mar|april|apr|may|june|jun|july|jul|august|aug|september|sep|sept|october|oct|november|nov|december|dec)(?:\s+(20\d{2}))?\b",
    re.IGNORECASE,
)

_GENERIC_CONFLICT_STOPWORDS = frozenset(
    {
        "no", "not", "without", "excluded", "exclude", "include", "website", "site", "app",
        "application", "page", "pages", "with", "and", "the", "for", "is", "are", "required",
        "needed", "want", "wants", "need", "needs", "online", "digital", "custom", "mobile",
        "web", "system", "feature", "features", "service", "services", "support", "user",
        "users", "option", "client", "using", "only", "must", "should", "have", "has",
    }
)


def _date_sort_tuple(day_str: str, month_str: str, year_str: Optional[str]) -> tuple[int, int, int]:
    year = int(year_str) if year_str else 2000
    month = _MONTH_MAP.get(month_str.lower(), 1)
    day = int(day_str)
    return (year, month, day)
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


_REVISION_WINDOW_RE = re.compile(
    r"\b(?:originally\s+planned|previously\s+planned|changed\s+(?:the\s+)?scope\s+to|now\s+changed|instead\s+of|replaced\s+(?:by|with)|updated\s+to|switched\s+to|no\s+longer)\b",
    re.IGNORECASE,
)
_PHASED_EXPANSION_RE = re.compile(
    r"\b(?:initially|in\s+phase\s*1|phase\s*2|second\s+phase|later,\s*expand|expand\s+(?:the\s+)?(?:website|app|system)|in\s+(?:the\s+)?next\s+phase|stage\s*1|stage\s*2|future\s+phase)\b",
    re.IGNORECASE,
)
_AMBIGUOUS_LATER_RE = re.compile(
    r"\b(?:later|eventually|afterwards)\b",
    re.IGNORECASE,
)

_BUDGET_AMOUNT_RE = re.compile(
    r"(?:(?:total\s+|maximum\s+|max\s+|project\s+|client\s+)?(?:budget|spend|spending|amount\s+we\s+can\s+spend|spending\s+limit|budget\s+cap)\s*(?:is|of|:)?\s*(?:₹|rs\.?|inr|\$|usd|eur|€|£)\s*([\d,]+(?:\.\d+)?))|"
    r"(?:(?:₹|rs\.?|inr|\$|usd|eur|€|£)\s*([\d,]+(?:\.\d+)?)\s*(?:total\s+|maximum\s+|max\s+)?(?:budget|maximum\s+spend|max\s+spend|spend|spending)\b)",
    re.IGNORECASE,
)


def _sentence_bounds(text: str, pos: int) -> tuple[int, int]:
    start = max(
        text.rfind(".", 0, pos),
        text.rfind("!", 0, pos),
        text.rfind("?", 0, pos),
        text.rfind("\n", 0, pos),
    ) + 1
    candidates = [i for i in (text.find(".", pos), text.find("!", pos), text.find("?", pos), text.find("\n", pos)) if i != -1]
    end = min(candidates) if candidates else len(text)
    return start, end


def _classify_sequence_relationship(
    source_text: str,
    span_a: TextSpan,
    span_b: TextSpan,
) -> str:
    """
    Distinguish genuine conflict vs explicit revision vs phased delivery vs ambiguous sequencing:
    - 'revision': explicit replacement ('originally planned X, now changed scope to Y')
    - 'phased': explicit phased delivery ('initially ... later, expand to ...')
    - 'ambiguous_sequence': 'later' without clear expansion/phase wording
    - 'conflict': genuine contradiction
    """
    s1_start, s1_end = _sentence_bounds(source_text, span_a.start)
    s2_start, s2_end = _sentence_bounds(source_text, span_b.start)
    window = source_text[min(s1_start, s2_start) : max(s1_end, s2_end)]

    if _REVISION_WINDOW_RE.search(window):
        return "revision"
    if _PHASED_EXPANSION_RE.search(window):
        return "phased"
    if _AMBIGUOUS_LATER_RE.search(source_text[span_a.end : span_b.end]):
        return "ambiguous_sequence"
    return "conflict"


def _detect_deterministic_contradictions(
    source_text: str,
    verified_items: list[VerifiedRequirement],
) -> tuple[list[ContradictionFlag], list[tuple[TextSpan, TextSpan, str]]]:
    """
    Detect high-confidence contradictions deterministically in Python, while
    recognising explicit revisions and phased deliveries separately.
    Returns (contradiction_flags, contextual_transitions).
    """
    flags: list[ContradictionFlag] = []
    transitions: list[tuple[TextSpan, TextSpan, str]] = []

    # 1. Conflicting page counts vs phased/revised/ambiguous sequencing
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
            rel = _classify_sequence_relationship(source_text, first[2], second[2])
            if rel in ("revision", "phased"):
                transitions.append((first[2], second[2], rel))
            elif rel == "ambiguous_sequence":
                flags.append(
                    ContradictionFlag(
                        id="contradiction-pages-sequence",
                        topic="Page count sequencing (initial vs. later phase)",
                        quote_a=first[1],
                        span_a=first[2],
                        quote_b=second[1],
                        span_b=second[2],
                        explanation=(
                            f"Ambiguous sequencing: '{first[1]}' ({first[0]}) followed later by '{second[1]}' ({second[0]}). "
                            "Clarify whether the additional pages belong to a later phase or the initial delivery."
                        ),
                    )
                )
            else:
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
    if single_page_mentions and separate_page_match and not flags and not transitions:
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

    # 1b. Conflicting explicit budgets (e.g., "₹40,000 total budget" vs "₹25,000 maximum budget")
    budget_mentions: list[tuple[float, str, TextSpan]] = []
    for m in _BUDGET_AMOUNT_RE.finditer(source_text):
        raw_num = (m.group(1) or m.group(2) or "").replace(",", "")
        try:
            amount = float(raw_num)
        except ValueError:
            continue
        if amount > 0:
            bspan = TextSpan(start=m.start(), end=m.end(), source="original")
            budget_mentions.append((amount, m.group(0), bspan))

    if len(budget_mentions) >= 2:
        first_b = budget_mentions[0]
        second_b = next((bm for bm in budget_mentions[1:] if bm[0] != first_b[0]), None)
        if second_b is not None:
            rel_b = _classify_sequence_relationship(source_text, first_b[2], second_b[2])
            if rel_b in ("revision", "phased"):
                transitions.append((first_b[2], second_b[2], rel_b))
            else:
                flags.append(
                    ContradictionFlag(
                        id="contradiction-budget-amount",
                        topic="Budget conflict",
                        quote_a=first_b[1],
                        span_a=first_b[2],
                        quote_b=second_b[1],
                        span_b=second_b[2],
                        explanation=(
                            f"Conflicting budgets stated: '{first_b[1]}' versus '{second_b[1]}'."
                        ),
                    )
                )

    # 2. Pricing / monetization conflict (free vs mandatory/paid subscription)
    free_match = _FREE_PRICING_RE.search(source_text)
    paid_match = _PAID_SUBSCRIPTION_RE.search(source_text)
    if free_match and paid_match:
        free_span = TextSpan(start=free_match.start(), end=free_match.end(), source="original")
        paid_span = TextSpan(start=paid_match.start(), end=paid_match.end(), source="original")
        if not _spans_overlap(free_span, paid_span):
            flags.append(
                ContradictionFlag(
                    id="contradiction-pricing-model",
                    topic="Pricing & subscription model",
                    quote_a=free_match.group(0),
                    span_a=free_span,
                    quote_b=paid_match.group(0),
                    span_b=paid_span,
                    explanation=(
                        f"Request states '{free_match.group(0)}' while also requiring '{paid_match.group(0)}'."
                    ),
                )
            )

    # 3. Timeline / launch-window conflict (launch before earlier date vs launch after later date)
    before_match = _BEFORE_DATE_RE.search(source_text)
    after_match = _AFTER_DATE_RE.search(source_text)
    if before_match and after_match:
        before_dt = _date_sort_tuple(before_match.group(1), before_match.group(2), before_match.group(3))
        after_dt = _date_sort_tuple(after_match.group(1), after_match.group(2), after_match.group(3))
        if before_dt <= after_dt:
            b_span = TextSpan(start=before_match.start(), end=before_match.end(), source="original")
            a_span = TextSpan(start=after_match.start(), end=after_match.end(), source="original")
            if not _spans_overlap(b_span, a_span):
                flags.append(
                    ContradictionFlag(
                        id="contradiction-launch-window",
                        topic="Launch timeline window",
                        quote_a=before_match.group(0),
                        span_a=b_span,
                        quote_b=after_match.group(0),
                        span_b=a_span,
                        explanation=(
                            f"Impossible launch window: '{before_match.group(0)}' conflicts with '{after_match.group(0)}'."
                        ),
                    )
                )

    # 4. Inclusion vs. exclusion conflict on overlapping concrete feature keywords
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

    for pos in positive_features:
        pos_tokens = {
            w for w in re.findall(r"[a-z0-9]+", f"{pos.summary} {pos.quote or ''}".lower())
            if len(w) > 2 and w not in _GENERIC_CONFLICT_STOPWORDS
        }
        for exc in exclusions:
            exc_tokens = {
                w for w in re.findall(r"[a-z0-9]+", f"{exc.summary} {exc.quote or ''}".lower())
                if len(w) > 2 and w not in _GENERIC_CONFLICT_STOPWORDS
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

    return flags, transitions


_EXCLUSION_CUE_RE = re.compile(r"\b(?:no|not|without|never|avoid|exclude|excluding|not\s+required|not\s+needed)\b", re.IGNORECASE)


def _is_plausible_ai_contradiction(qa: str, qb: str, topic: str) -> bool:
    """
    Reject clear false positives from AI-proposed contradictions (e.g. 'enquiry form' vs
    'No online payment is required' sharing no concrete domain concept).
    """
    a_excl = bool(_EXCLUSION_CUE_RE.search(qa))
    b_excl = bool(_EXCLUSION_CUE_RE.search(qb))
    if a_excl != b_excl:
        tok_a = {w for w in re.findall(r"[a-z0-9]+", qa.lower()) if len(w) > 2 and w not in _GENERIC_CONFLICT_STOPWORDS}
        tok_b = {w for w in re.findall(r"[a-z0-9]+", qb.lower()) if len(w) > 2 and w not in _GENERIC_CONFLICT_STOPWORDS}
        if not (tok_a & tok_b):
            return False
    return True


def detect_and_apply_contradictions(
    source_text: str,
    candidate_contradictions: list[CandidateContradiction],
    verified_items: list[VerifiedRequirement],
) -> tuple[list[ContradictionFlag], list[VerifiedRequirement]]:
    """
    Verify AI-proposed contradictions against exact quotes, merge deterministic Python
    contradiction checks, and prevent any contradictory item from remaining Confirmed.
    """
    verified_flags, transitions = _detect_deterministic_contradictions(
        source_text, verified_items
    )

    # Apply explicit revision or phased delivery transitions before contradiction blocking
    working_items = list(verified_items)
    for span_a, span_b, rel in transitions:
        quote_a = source_text[span_a.start : span_a.end]
        quote_b = source_text[span_b.start : span_b.end]
        next_working: list[VerifiedRequirement] = []
        for item in working_items:
            if rel == "revision" and _spans_overlap(item.span, span_a):
                next_working.append(
                    item.model_copy(
                        update={
                            "status": RequirementStatus.REVISED,
                            "previous_quote": item.quote or quote_a,
                            "reason": f"Explicitly revised/replaced by later statement ('{quote_b}').",
                        }
                    )
                )
            elif rel == "phased" and _spans_overlap(item.span, span_a):
                next_working.append(
                    item.model_copy(
                        update={
                            "status": RequirementStatus.PHASED,
                            "phase_label": "Phase 1 / Initial",
                            "reason": f"Identified as initial delivery phase before '{quote_b}'.",
                        }
                    )
                )
            elif rel == "phased" and _spans_overlap(item.span, span_b):
                next_working.append(
                    item.model_copy(
                        update={
                            "status": RequirementStatus.PHASED,
                            "phase_label": "Phase 2 / Later expansion",
                            "reason": f"Identified as later expansion phase after '{quote_a}'.",
                        }
                    )
                )
            else:
                next_working.append(item)
        working_items = next_working

    for idx, cand in enumerate(candidate_contradictions, start=1):
        match_a = find_quote_span(source_text, cand.quote_a, source_label="original")
        match_b = find_quote_span(source_text, cand.quote_b, source_label="original")
        if not match_a or not match_b:
            continue

        qa, span_a = match_a
        qb, span_b = match_b
        if qa.lower() == qb.lower() and span_a.start == span_b.start:
            continue
        # Do not let an AI-proposed contradiction override a deterministic revision or phased delivery
        if any(
            (_spans_overlap(span_a, ta) and _spans_overlap(span_b, tb))
            or (_spans_overlap(span_a, tb) and _spans_overlap(span_b, ta))
            for ta, tb, _ in transitions
        ):
            continue
        if not _is_plausible_ai_contradiction(qa, qb, cand.topic):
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
        return [], working_items

    # Prevent contradictory Confirmed items from remaining Confirmed.
    updated_items: list[VerifiedRequirement] = []
    for item in working_items:
        matching_flag: Optional[ContradictionFlag] = None
        for flag in verified_flags:
            if (
                _spans_overlap(item.span, flag.span_a)
                or _spans_overlap(item.span, flag.span_b)
                or (
                    item.checklist_key == "pages"
                    and "page" in flag.topic.lower()
                )
                or (
                    item.checklist_key == "budget"
                    and "budget" in flag.topic.lower()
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
