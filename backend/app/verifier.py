"""Deterministic quote verification, character span resolution, and negation protection."""

import re
from typing import Optional

from app.schemas import (
    CandidateItem,
    RequirementCategory,
    RequirementStatus,
    TextSpan,
    VerifiedRequirement,
)
from app.vague_terms import detect_vague_terms

_SMART_TRANSLATION = str.maketrans(
    {
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2013": "-",
        "\u2014": "-",
        "\u00a0": " ",
    }
)

_NEGATION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(?:no|not|without|never|avoid|skip|exclude|excluding)\b", re.IGNORECASE),
    re.compile(r"\b(?:do\s+not|don't|doesn't|does\s+not|won't|will\s+not)\s+(?:need|want|require|include)\b", re.IGNORECASE),
    re.compile(r"\b(?:not\s+required|not\s+needed|no\s+need\s+for|isn't\s+needed|aren't\s+needed)\b", re.IGNORECASE),
)

_SENTENCE_BOUNDARY_RE = re.compile(r"[.!?\n;]")

_ACCEPTANCE_CRITERIA_RE = re.compile(
    r"\b(?:"
    r"definition\s+of\s+done|"
    r"acceptance\s+criteria|"
    r"acceptance\s+test(?:s|ing)?|"
    r"user\s+acceptance|uat|"
    r"sign[\s-]off|signed[\s-]off|"
    r"(?:is|will\s+be)\s+(?:considered\s+)?(?:complete|done|finished|ready)\s+(?:when|once|after)|"
    r"considered\s+(?:complete|done|finished)|"
    r"marked\s+(?:complete|done)|"
    r"(?:must|should)\s+pass\s+all\s+[\w\s]{0,30}tests?|"
    r"accepted\s+(?:when|once|after)\s+(?:approval|all)|"
    r"(?:launch|handover|completion)\s+criteria|"
    r"launch\s+checklist|"
    r"(?:final|client|written)\s+approval|"
    r"(?:we|client|you)\s+approve\s+(?:the\s+)?(?:final\s+)?(?:website|site|app|design|deliverables?|work|build)|"
    r"(?:approve|approved)\s+(?:before|prior\s+to)\s+(?:launch|handover|release|going\s+live)|"
    r"upon\s+(?:client\s+)?approval"
    r")\b",
    re.IGNORECASE,
)

_MOBILE_UX_TERMS = frozenset({"mobile-friendly", "mobile friendly", "responsive", "responsive design"})

_OPERATIONAL_CLARIFICATION_RULES: tuple[dict[str, object], ...] = (
    {
        "topic": "Payment / UPI processing details",
        "trigger_re": re.compile(
            r"\b(?:upi|online\s+payments?|payments?|checkout|billing|in-app\s+purchase)\b",
            re.IGNORECASE,
        ),
        "resolved_re": re.compile(
            r"\b(?:razorpay|stripe|paypal|cashfree|payu|phonepe\s+gateway|payment\s+gateway|"
            r"static\s+qr|qr\s+code|upi\s+id|manual\s+verification|cash\s+on\s+delivery|cod|"
            r"apple\s+pay|google\s+pay\s+billing)\b",
            re.IGNORECASE,
        ),
        "summary": "Payment processing implementation details",
        "dedup_tokens": ("payment", "upi", "gateway", "razorpay", "stripe"),
        "reason": "The request names a payment capability without specifying whether an automated payment gateway or a static UPI QR / manual verification flow is required.",
        "question": "How should UPI / online payments be processed: automated payment gateway integration (instant confirmation) or a static UPI QR code / UPI ID with manual verification?",
        "checklist_key": None,
    },
    {
        "topic": "Delivery & pickup rules",
        "trigger_re": re.compile(
            r"\b(?:delivery|pickup|pick-up|shipping|takeaway)\b",
            re.IGNORECASE,
        ),
        "resolved_re": re.compile(
            r"\b(?:radius|delivery\s+zones?|pincodes?|pin\s+codes?|zip\s+codes?|"
            r"delivery\s+fees?|delivery\s+charges?|free\s+delivery|time\s+slots?|"
            r"pickup\s+hours|pickup\s+window|self-pickup\s+only|shiprocket|courier)\b",
            re.IGNORECASE,
        ),
        "summary": "Delivery and pickup operational rules",
        "dedup_tokens": ("delivery", "pickup", "pick-up", "fulfillment", "radius"),
        "reason": "The request mentions delivery or pickup without defining service area/radius, delivery fees, or time-slot rules.",
        "question": "What operational rules apply for delivery vs. pickup (service radius/areas, delivery fees, minimum order value, and pickup or delivery time slots)?",
        "checklist_key": None,
    },
    {
        "topic": "Order confirmation channel",
        "trigger_re": re.compile(
            r"\b(?:order\s+confirmations?|confirmation\s+messages?|order\s+notifications?|receipts?|notifications?|alerts?)\b",
            re.IGNORECASE,
        ),
        "resolved_re": re.compile(
            r"\b(?:whatsapp|sms|text\s+message|e-?mail|push\s+notifications?|in-app\s+notification|on-screen\s+only)\b",
            re.IGNORECASE,
        ),
        "summary": "Order confirmation delivery method",
        "dedup_tokens": ("confirmation", "notification", "whatsapp", "sms", "receipt"),
        "reason": "The request mentions order confirmation/notifications without specifying the delivery channel (WhatsApp, SMS, email, push, or on-screen only).",
        "question": "How should order confirmations or notifications be delivered to customers and your team (WhatsApp, SMS, email, push notification, or on-screen summary only)?",
        "checklist_key": None,
    },
)


def has_explicit_acceptance_criteria(text: str | None) -> bool:
    """Return True only when text explicitly states acceptance, sign-off, or Definition of Done criteria."""
    if not text or not text.strip():
        return False
    return bool(_ACCEPTANCE_CRITERIA_RE.search(text))


def has_sentence_acceptance_context(source_text: str, span: TextSpan) -> bool:
    """
    Return True when `span` sits inside a sentence that explicitly states completion/acceptance
    criteria (e.g. 'The website will be considered complete when <criterion1>, <criterion2>.').
    """
    if not source_text or span is None:
        return False
    sent_start = 0
    for m in _SENTENCE_BOUNDARY_RE.finditer(source_text[: span.start]):
        sent_start = m.end()
    sent_end_match = _SENTENCE_BOUNDARY_RE.search(source_text[span.end :])
    sent_end = span.end + sent_end_match.start() if sent_end_match else len(source_text)
    sentence = source_text[sent_start:sent_end]
    return has_explicit_acceptance_criteria(sentence)


def is_verified_definition_of_done(item: VerifiedRequirement) -> bool:
    """Return True when a VerifiedRequirement has verified acceptance/completion criteria."""
    return has_explicit_acceptance_criteria(item.quote) or (
        item.checklist_key == "definition_of_done"
        and item.reason.startswith("Verified completion criterion:")
    )


_YEAR_TOKEN_RE = re.compile(r"\b(?:19|20)\d{2}\b")
_TRAILING_YEAR_RE = re.compile(r"^(\s*,?\s*((?:19|20)\d{2}))\b")


def _preserve_explicit_date_year(
    source_text: str,
    exact_quote: str,
    span: TextSpan,
    summary: str,
) -> tuple[str, TextSpan, str]:
    """
    If `exact_quote` is a date/deadline without a year (e.g. '15 February') and the
    immediately following text in `source_text` supplies an explicit year (' 2027'),
    extend the verified quote, span, and summary to preserve the full date.
    Never invents a year if none is present in `source_text`.
    """
    if _YEAR_TOKEN_RE.search(exact_quote):
        return exact_quote, span, summary

    trailing = source_text[span.end : span.end + 10]
    match = _TRAILING_YEAR_RE.match(trailing)
    if not match:
        return exact_quote, span, summary

    year_suffix = match.group(1)
    year_digits = match.group(2)
    new_end = span.end + len(year_suffix)
    new_quote = source_text[span.start : new_end]
    new_span = TextSpan(start=span.start, end=new_end, source=span.source)
    new_summary = summary if _YEAR_TOKEN_RE.search(summary) else f"{summary.rstrip('.')} {year_digits}".strip()
    return new_quote, new_span, new_summary


_PAGE_DETAIL_RE = re.compile(
    r"\b(?:"
    r"pages?|screens?|sections?|views?|tabs?|wireframes?|mockups?|variations?|concepts?|"
    r"home|menu|about|contact|products?|gallery|landing|checkout|cart|profile|onboarding|dashboard|faq|blog|pricing|services|portfolio|"
    r"one|single|two|three|four|five|six|seven|eight|nine|ten|\d+"
    r")\b",
    re.IGNORECASE,
)

_PLATFORM_EVIDENCE_RE = re.compile(
    r"\b(?:android|ios|iphone|ipad|cross-?platform|flutter|react\s+native)\b",
    re.IGNORECASE,
)

_APP_DEPLOYMENT_EVIDENCE_RE = re.compile(
    r"\b(?:app\s+store|play\s+store|google\s+play|testflight|apk|ipa|publish(?:ing)?|developer\s+accounts?|store\s+submission|internal\s+distribution)\b",
    re.IGNORECASE,
)

_CONTENT_EVIDENCE_RE = re.compile(
    r"\b(?:"
    r"content|copy|copywriting|text\s+copy|photos?|images?|pictures?|logos?|brand(?:ing)?|"
    r"assets?|media|videos?|illustrations?|write-?ups?|menu\s+items|product\s+list"
    r")\b",
    re.IGNORECASE,
)

_HOSTING_EVIDENCE_RE = re.compile(
    r"\b(?:"
    r"hosting|domain|dns|ssl|hostinger|godaddy|namecheap|vercel|netlify|cpanel|cloudflare|server"
    r")\b",
    re.IGNORECASE,
)

_TECH_CONSTRAINT_EVIDENCE_RE = re.compile(
    r"\b(?:"
    r"cms|wordpress|react|shopify|wix|webflow|integration|integrations|api|"
    r"browser|wcag|accessibility|offline|security|compliance"
    r")\b",
    re.IGNORECASE,
)


def has_explicit_page_details(quote: str | None, summary: str = "") -> bool:
    """Return True only when the quote/summary names page/screen counts or specific pages/screens."""
    combined = f"{quote or ''} {summary}".strip()
    if not combined:
        return False
    return bool(_PAGE_DETAIL_RE.search(combined))


def has_explicit_content_evidence(quote: str | None) -> bool:
    """Return True only when the verbatim quote actually discusses text, photos, media, logo, or content."""
    if not quote or not quote.strip():
        return False
    return bool(_CONTENT_EVIDENCE_RE.search(quote))


def has_explicit_hosting_evidence(quote: str | None) -> bool:
    """Return True when the quote explicitly discusses domain or hosting ownership/setup."""
    if not quote or not quote.strip():
        return False
    return bool(_HOSTING_EVIDENCE_RE.search(quote))


def has_explicit_platform_evidence(quote: str | None) -> bool:
    """Return True when the quote explicitly states target mobile platforms (iOS, Android, etc.)."""
    if not quote or not quote.strip():
        return False
    return bool(_PLATFORM_EVIDENCE_RE.search(quote))


def has_explicit_app_deployment_evidence(quote: str | None) -> bool:
    """Return True only when the quote explicitly discusses app store publishing or developer accounts."""
    if not quote or not quote.strip():
        return False
    return bool(_APP_DEPLOYMENT_EVIDENCE_RE.search(quote))


def _strip_wrapping_quotes(quote: str) -> str:
    """Remove outer quotation marks added by an LLM if present."""
    cleaned = quote.strip()
    if len(cleaned) >= 2 and (
        (cleaned[0] == '"' and cleaned[-1] == '"')
        or (cleaned[0] == "'" and cleaned[-1] == "'")
    ):
        return cleaned[1:-1].strip()
    return cleaned


def _normalize_with_index_map(text: str) -> tuple[str, list[int]]:
    """
    Normalize smart punctuation and collapse whitespace runs to single spaces,
    returning both the normalized string and a map from normalized index -> original index.
    """
    normalized_chars: list[str] = []
    index_map: list[int] = []
    prev_was_space = False

    for idx, ch in enumerate(text):
        mapped = ch.translate(_SMART_TRANSLATION)
        if mapped.isspace():
            if not prev_was_space and normalized_chars:
                normalized_chars.append(" ")
                index_map.append(idx)
                prev_was_space = True
        else:
            normalized_chars.append(mapped.lower())
            index_map.append(idx)
            prev_was_space = False

    if normalized_chars and normalized_chars[-1] == " ":
        normalized_chars.pop()
        index_map.pop()

    return "".join(normalized_chars), index_map


def find_quote_span(
    source_text: str,
    quote: str,
    source_label: str = "original",
    occupied_spans: Optional[list[tuple[int, int]]] = None,
) -> Optional[tuple[str, TextSpan]]:
    """
    Verify that `quote` appears verbatim (or with trivial whitespace/smart-quote normalization)
    in `source_text`. Returns (exact_substring_from_source, TextSpan) or None.
    """
    if not source_text or not quote or not quote.strip():
        return None

    candidates = [quote.strip()]
    stripped = _strip_wrapping_quotes(quote)
    if stripped and stripped not in candidates:
        candidates.append(stripped)

    occupied = occupied_spans or []

    def _pick_non_overlapping(matches: list[tuple[int, int]]) -> Optional[tuple[int, int]]:
        if not matches:
            return None
        for start, end in matches:
            if not any(start == os and end == oe for os, oe in occupied):
                return start, end
        return matches[0]

    # 1. Exact substring match (case-sensitive, then case-insensitive)
    for cand in candidates:
        exact_matches: list[tuple[int, int]] = []
        search_from = 0
        while True:
            pos = source_text.find(cand, search_from)
            if pos == -1:
                break
            exact_matches.append((pos, pos + len(cand)))
            search_from = pos + 1

        chosen = _pick_non_overlapping(exact_matches)
        if chosen:
            start, end = chosen
            return source_text[start:end], TextSpan(start=start, end=end, source=source_label)

        ci_matches: list[tuple[int, int]] = []
        lower_source = source_text.lower()
        lower_cand = cand.lower()
        search_from = 0
        while True:
            pos = lower_source.find(lower_cand, search_from)
            if pos == -1:
                break
            ci_matches.append((pos, pos + len(cand)))
            search_from = pos + 1

        chosen = _pick_non_overlapping(ci_matches)
        if chosen:
            start, end = chosen
            return source_text[start:end], TextSpan(start=start, end=end, source=source_label)

    # 2. Normalized whitespace & smart-punctuation fallback mapped back to exact original indices
    norm_source, idx_map = _normalize_with_index_map(source_text)
    if not norm_source:
        return None

    for cand in candidates:
        norm_cand, _ = _normalize_with_index_map(cand)
        if not norm_cand:
            continue
        norm_matches: list[tuple[int, int]] = []
        search_from = 0
        while True:
            pos = norm_source.find(norm_cand, search_from)
            if pos == -1:
                break
            orig_start = idx_map[pos]
            orig_end = idx_map[pos + len(norm_cand) - 1] + 1
            norm_matches.append((orig_start, orig_end))
            search_from = pos + 1

        chosen = _pick_non_overlapping(norm_matches)
        if chosen:
            start, end = chosen
            return source_text[start:end], TextSpan(start=start, end=end, source=source_label)

    return None


def has_negation_context(source_text: str, span: TextSpan) -> bool:
    """
    Detect whether the matched quote or its immediate clause contains negation/exclusion wording
    so statements like 'No online payment is required' are never treated as requested features.
    """
    quote_slice = source_text[span.start : span.end]
    for pattern in _NEGATION_PATTERNS:
        if pattern.search(quote_slice):
            return True

    # Inspect up to 80 characters before the quote within the same sentence/clause.
    lookback_start = max(0, span.start - 80)
    prefix = source_text[lookback_start : span.start]
    # Trim anything before the last sentence boundary.
    boundary_matches = list(_SENTENCE_BOUNDARY_RE.finditer(prefix))
    if boundary_matches:
        prefix = prefix[boundary_matches[-1].end() :]

    # Inspect up to 25 characters immediately after the quote within the same clause (e.g. '... is not required').
    # Stop at comma-separated contrasts like ', not five' so the preceding positive span is not marked excluded.
    lookahead_end = min(len(source_text), span.end + 25)
    suffix = source_text[span.end : lookahead_end]
    suffix_boundaries = list(re.finditer(r"[.!?\n;,]", suffix))
    if suffix_boundaries:
        suffix = suffix[: suffix_boundaries[0].start()]

    clause_window = f"{prefix} {quote_slice} {suffix}"
    return any(pattern.search(clause_window) for pattern in _NEGATION_PATTERNS)


def verify_candidate_item(
    item: CandidateItem,
    source_text: str,
    item_id: str,
    source_label: str = "original",
    occupied_spans: Optional[list[tuple[int, int]]] = None,
) -> VerifiedRequirement:
    """
    Validate one AI-proposed candidate against strict backend rules:
    1. No verified quote -> quarantined to Needs Review (never Confirmed).
    2. Negation protection -> excluded features cannot become positive deliverables.
    3. Vague terms in quote -> cannot remain Confirmed; downgraded to Unclear with explanation.
    """
    match = find_quote_span(
        source_text=source_text,
        quote=item.quote,
        source_label=source_label,
        occupied_spans=occupied_spans,
    )

    if match is None:
        return VerifiedRequirement(
            id=item_id,
            category=item.category,
            checklist_key=item.checklist_key,
            summary=item.summary,
            status=RequirementStatus.NEEDS_REVIEW,
            quote=item.quote.strip() or None,
            span=None,
            vague_terms=[],
            is_exclusion=item.is_exclusion,
            reason=(
                "Quote could not be verified verbatim in the source text. "
                "Quarantined from Confirmed brief and checklist."
            ),
            evidence_source=source_label,
            clarification_question=item.clarification_question,
        )

    exact_quote, span = match

    # Strict checklist_key verification against actual quote evidence:
    checklist_key = item.checklist_key.strip().lower() if item.checklist_key else None
    summary = item.summary.strip()

    # Preserve explicit year on DATE / deadline quotes (e.g., "15 February" -> "15 February 2027")
    if item.category == RequirementCategory.DATE or checklist_key == "deadline":
        exact_quote, span, summary = _preserve_explicit_date_year(
            source_text, exact_quote, span, summary
        )

    if occupied_spans is not None:
        occupied_spans.append((span.start, span.end))

    # 1. Definition of Done requires explicit acceptance/sign-off wording in the quote or its enclosing sentence.
    dod_sentence_verified = False
    if checklist_key == "definition_of_done":
        if has_explicit_acceptance_criteria(exact_quote):
            dod_sentence_verified = True
        elif has_sentence_acceptance_context(source_text, span):
            dod_sentence_verified = True
        else:
            checklist_key = None
    elif checklist_key is None and has_explicit_acceptance_criteria(exact_quote):
        # Deterministically promote explicit acceptance criteria even if LLM left checklist_key null
        checklist_key = "definition_of_done"
        dod_sentence_verified = True

    # 2. Generic deliverables ("Build a website", "website") must not satisfy pages/screens checklists.
    if checklist_key in ("pages", "screens", "target_screens_or_assets") and not has_explicit_page_details(
        exact_quote, summary
    ):
        checklist_key = None

    # 3. Content checklist/claims require actual content/photos/copy/media evidence in the quote.
    summary_claims_content = bool(
        re.search(r"\b(?:photos?|images?|media\s+assets|text,\s*photos|copywriting)\b", summary, re.IGNORECASE)
    )
    if (checklist_key == "content" or summary_claims_content) and not has_explicit_content_evidence(exact_quote):
        return VerifiedRequirement(
            id=item_id,
            category=item.category,
            checklist_key=None,
            summary=summary,
            status=RequirementStatus.NEEDS_REVIEW,
            quote=exact_quote,
            span=span,
            vague_terms=[],
            is_exclusion=item.is_exclusion,
            reason=(
                "Quote does not mention content, text copy, photos, or media assets. "
                "Quarantined from Confirmed brief and checklist."
            ),
            evidence_source=source_label,
            clarification_question=item.clarification_question,
        )

    # 4. Map explicit domain/hosting quotes (e.g. Hostinger) to hosting_and_domain rather than general constraints.
    if has_explicit_hosting_evidence(exact_quote) and not _TECH_CONSTRAINT_EVIDENCE_RE.search(exact_quote):
        if checklist_key in (None, "constraints"):
            checklist_key = "hosting_and_domain"

    # 5. Separate platform compatibility (Android/iOS) from app store publishing/deployment.
    if checklist_key == "app_deployment" and not has_explicit_app_deployment_evidence(exact_quote):
        checklist_key = "platforms" if has_explicit_platform_evidence(exact_quote) else None
    elif checklist_key is None and has_explicit_platform_evidence(exact_quote):
        checklist_key = "platforms"

    # 6. Map explicit named pages (e.g. Products, Home, About, Contact) to pages when checklist_key was omitted.
    if (
        checklist_key is None
        and item.category == RequirementCategory.DELIVERABLE
        and has_explicit_page_details(exact_quote, summary)
        and not any(w in summary.lower() for w in ("website", "web site", "mobile app", "application"))
    ):
        checklist_key = "pages"

    # Negation protection
    negated = item.is_exclusion or has_negation_context(source_text, span)
    category = item.category
    if negated:
        category = RequirementCategory.EXCLUSION
        lowered = summary.lower()
        if not any(tok in lowered for tok in ("no ", "not ", "without ", "exclude", "avoid", "do not")):
            summary = f"Excluded: {summary}"

    # Vague-term guardrail
    vague_matches = detect_vague_terms(exact_quote)
    vague_term_names = [rule.term for rule in vague_matches]

    proposed = item.proposed_status.strip().lower()
    if vague_matches:
        status = RequirementStatus.UNCLEAR
        explanations = " ".join(rule.explanation for rule in vague_matches)
        reason = f"{explanations}".strip()
        if any(term in _MOBILE_UX_TERMS for term in vague_term_names):
            clarification_question = vague_matches[0].suggested_question
        else:
            clarification_question = item.clarification_question or vague_matches[0].suggested_question
    elif proposed == "unclear":
        status = RequirementStatus.UNCLEAR
        reason = item.reason.strip() or "Marked as unclear and requires client clarification."
        clarification_question = item.clarification_question
    elif not negated and (
        proposed == "phased"
        or re.search(
            r"\b(?:initially|in\s+phase\s*1|phase\s*1|phase\s*2|second\s+phase|next\s+phase|stage\s*1|stage\s*2|future\s+phase)\b",
            exact_quote,
            re.IGNORECASE,
        )
    ):
        status = RequirementStatus.PHASED
        q_low = exact_quote.lower()
        if any(tok in q_low for tok in ("initially", "phase 1", "stage 1")):
            phase_label = "Phase 1 / Initial"
        elif any(tok in q_low for tok in ("second phase", "phase 2", "next phase", "stage 2", "future phase")):
            phase_label = "Phase 2 / Later expansion"
        else:
            phase_label = "Phased"
        reason = item.reason.strip() or "Phased delivery requirement supported by an exact quote."
        clarification_question = None
        return VerifiedRequirement(
            id=item_id,
            category=category,
            checklist_key=checklist_key,
            summary=summary,
            status=status,
            quote=exact_quote,
            span=span,
            vague_terms=[],
            is_exclusion=negated,
            reason=reason,
            evidence_source=source_label,
            clarification_question=clarification_question,
            phase_label=phase_label,
        )
    else:
        status = RequirementStatus.CONFIRMED
        if negated:
            reason = item.reason.strip() or "Verified exclusion stated in the client's request."
        elif dod_sentence_verified:
            reason = (
                f"Verified completion criterion: {item.reason.strip()}"
                if item.reason.strip()
                else "Verified completion criterion explicitly stated by the client."
            )
        else:
            reason = item.reason.strip() or "Directly supported by an exact quote in the request."
        clarification_question = None

    return VerifiedRequirement(
        id=item_id,
        category=category,
        checklist_key=checklist_key,
        summary=summary,
        status=status,
        quote=exact_quote,
        span=span,
        vague_terms=vague_term_names,
        is_exclusion=negated,
        reason=reason,
        evidence_source=source_label,
        clarification_question=clarification_question,
    )


def detect_operational_clarifications(
    source_text: str,
    verified_items: list[VerifiedRequirement],
    contradicted_quotes: set[str] | None = None,
    next_index: int = 1,
) -> list[VerifiedRequirement]:
    """
    Identify verified positive requirements whose high-level capability is Confirmed
    but whose operational implementation details (e.g., UPI gateway vs. QR, delivery/pickup rules,
    order confirmation channel) are missing from the client's message.
    """
    if not source_text or not verified_items:
        return []

    blocked_quotes = contradicted_quotes or set()
    existing_unclear_blob = " ".join(
        f"{item.summary} {item.clarification_question or ''}"
        for item in verified_items
        if item.status == RequirementStatus.UNCLEAR
    ).lower()

    extra_clarifications: list[VerifiedRequirement] = []
    idx_counter = next_index

    for rule in _OPERATIONAL_CLARIFICATION_RULES:
        resolved_re = rule["resolved_re"]
        trigger_re = rule["trigger_re"]
        if isinstance(resolved_re, re.Pattern) and resolved_re.search(source_text):
            continue

        matching_item = next(
            (
                item
                for item in verified_items
                if item.span is not None
                and item.status != RequirementStatus.NEEDS_REVIEW
                and not item.is_exclusion
                and item.quote
                and item.quote not in blocked_quotes
                and isinstance(trigger_re, re.Pattern)
                and trigger_re.search(f"{item.quote} {item.summary}")
            ),
            None,
        )
        if matching_item is None:
            continue

        # Skip if an Unclear item already asks about this operational area
        rule_summary = str(rule["summary"])
        rule_reason = str(rule["reason"])
        rule_question = str(rule["question"])
        if rule.get("topic") == "Delivery & pickup rules" and not re.search(
            r"\b(?:pickup|pick-up|takeaway)\b", source_text, re.IGNORECASE
        ):
            rule_summary = "Delivery operational rules"
            rule_reason = "The request mentions delivery without defining service areas/radius, delivery fees, or time-slot rules."
            rule_question = (
                "What operational rules apply for delivery (service areas/radius, delivery fees, "
                "minimum order value, and delivery time slots)?"
            )
        dedup_tokens = rule["dedup_tokens"]
        if any(str(tok) in existing_unclear_blob for tok in dedup_tokens):  # type: ignore[union-attr]
            continue

        extra_clarifications.append(
            VerifiedRequirement(
                id=f"req-{idx_counter}",
                category=RequirementCategory.FEATURE,
                checklist_key=rule["checklist_key"],  # type: ignore[arg-type]
                summary=rule_summary,
                status=RequirementStatus.UNCLEAR,
                quote=matching_item.quote,
                span=matching_item.span,
                vague_terms=[],
                is_exclusion=False,
                reason=rule_reason,
                evidence_source=matching_item.evidence_source,
                clarification_question=rule_question,
            )
        )
        idx_counter += 1

    return extra_clarifications


def detect_missing_vague_cues(
    source_text: str,
    verified_items: list[VerifiedRequirement],
    contradicted_quotes: set[str] | None = None,
    next_index: int = 1,
) -> list[VerifiedRequirement]:
    """
    Deterministically detect critical layout/scope vague cues (such as 'mobile-friendly'
    or 'responsive') directly from `source_text` when an LLM omits them, using exact
    verbatim quote + span matching and preserving negation protection.
    """
    if not source_text:
        return []

    blocked_quotes = {q.lower() for q in (contradicted_quotes or set())}
    already_captured_terms = {
        term.lower()
        for item in verified_items
        if item.status != RequirementStatus.NEEDS_REVIEW
        for term in item.vague_terms
    }
    existing_spans = [
        (item.span.start, item.span.end)
        for item in verified_items
        if item.span is not None and item.span.source == "original"
    ]

    found: list[VerifiedRequirement] = []
    idx_counter = next_index

    for rule in detect_vague_terms(source_text):
        if rule.term.lower() not in _MOBILE_UX_TERMS:
            continue
        if rule.term.lower() in already_captured_terms:
            continue

        match = find_quote_span(source_text, rule.term, source_label="original")
        if match is None:
            continue
        exact_quote, span = match
        if exact_quote.lower() in blocked_quotes:
            continue
        if has_negation_context(source_text, span):
            continue
        # Skip if an existing verified item already explicitly covers this exact mobile term
        if any(
            not (span.end <= es or span.start >= ee)
            and any(t in (item.quote or "").lower() for t in _MOBILE_UX_TERMS)
            for item in verified_items
            if item.span is not None and item.span.source == "original"
            for es, ee in [(item.span.start, item.span.end)]
        ):
            continue

        found.append(
            VerifiedRequirement(
                id=f"req-{idx_counter}",
                category=RequirementCategory.CONSTRAINT,
                checklist_key=None,
                summary=f"Mobile layout requirement ({exact_quote})",
                status=RequirementStatus.UNCLEAR,
                quote=exact_quote,
                span=span,
                vague_terms=[rule.term],
                is_exclusion=False,
                reason=rule.explanation,
                evidence_source="original",
                clarification_question=rule.suggested_question,
            )
        )
        already_captured_terms.add(rule.term.lower())
        existing_spans.append((span.start, span.end))
        idx_counter += 1

    return found
