"""Client Reply Loop (Improvement 1): verify client replies and update unresolved items."""

import re
from typing import Callable, Optional

from app.checklists import find_missing_checklist_items
from app.domains import detect_domains_from_request
from app.generator import (
    build_brief_fields,
    build_client_questions,
    build_deliverables_checklist,
)
from app.pipeline import build_highlights
from app.provider_router import extract_reply_candidates_with_fallback
from app.schemas import (
    CandidateExtractionResponse,
    ContradictionFlag,
    ProjectType,
    ReplyRequest,
    ReplyResponse,
    RequirementCategory,
    RequirementStatus,
    VerifiedRequirement,
)
from app.verifier import verify_candidate_item


def _matches_unresolved_item(
    reply_item: VerifiedRequirement,
    old_item: VerifiedRequirement,
) -> bool:
    """Check whether a verified reply item resolves an existing Unclear item."""
    if (
        reply_item.checklist_key
        and old_item.checklist_key
        and reply_item.checklist_key == old_item.checklist_key
    ):
        return True
    if reply_item.category == old_item.category and old_item.category in (
        RequirementCategory.DATE,
        RequirementCategory.BUDGET,
        RequirementCategory.STYLE,
        RequirementCategory.RESPONSIBILITY,
    ):
        return True

    # Match operational or mobile-UX unclear items when the reply provides concrete details
    old_text = f"{old_item.summary} {old_item.quote or ''}".lower()
    reply_text = f"{reply_item.summary} {reply_item.quote or ''}".lower()
    domain_groups = (
        ("payment", "upi", "gateway", "razorpay", "stripe", "qr code", "upi id", "manual verification"),
        ("delivery", "pickup", "pick-up", "radius", "zone", "fee", "slot", "hours"),
        ("confirmation", "notification", "whatsapp", "sms", "email", "on-screen"),
        ("mobile-friendly", "mobile friendly", "responsive", "phone", "tablet", "desktop", "breakpoint"),
    )
    for group in domain_groups:
        if any(tok in old_text for tok in group) and any(tok in reply_text for tok in group):
            return True

    return False


def _reply_resolves_contradiction(
    reply_item: VerifiedRequirement,
    flag: ContradictionFlag,
) -> bool:
    """Check if a verified Confirmed reply item resolves an open contradiction."""
    if reply_item.status != RequirementStatus.CONFIRMED:
        return False
    topic_low = flag.topic.lower()
    if "page" in topic_low and (
        reply_item.checklist_key == "pages"
        or "page" in f"{reply_item.summary} {reply_item.quote or ''}".lower()
    ):
        return True
    if ("pricing" in topic_low or "subscription" in topic_low) and any(
        tok in f"{reply_item.summary} {reply_item.quote or ''}".lower()
        for tok in ("free", "subscription", "paid", "pricing", "plan", "cost")
    ):
        return True
    if ("timeline" in topic_low or "launch" in topic_low or "date" in topic_low) and (
        reply_item.category == RequirementCategory.DATE
        or reply_item.checklist_key == "deadline"
    ):
        return True
    if any(
        tok in f"{reply_item.summary} {reply_item.quote or ''}".lower()
        for tok in topic_low.replace("(", " ").replace(")", " ").split()
        if len(tok) > 3
    ):
        return True
    return False


def run_reply_pipeline(
    payload: ReplyRequest,
    reply_extractor_fn: Optional[
        Callable[[str, str, list[str], ProjectType], CandidateExtractionResponse]
    ] = None,
) -> ReplyResponse:
    """
    Analyze a client's reply, verify quotes strictly against `client_reply`,
    update resolved Unclear/Missing/Contradiction items, and keep unanswered items open.
    """
    open_topics: list[str] = [
        f"{item.checklist_key or item.category.value}: {item.summary}"
        for item in payload.previous_unclear + payload.previous_missing
    ]
    for flag in payload.previous_contradictions:
        if not flag.resolved:
            open_topics.append(f"Contradiction ({flag.topic}): {flag.explanation}")

    extract = reply_extractor_fn or extract_reply_candidates_with_fallback
    extraction = extract(
        payload.original_request,
        payload.client_reply,
        open_topics,
        payload.project_type,
    )

    occupied_reply_spans: list[tuple[int, int]] = []
    verified_reply_items: list[VerifiedRequirement] = []
    for idx, candidate in enumerate(extraction.items, start=1):
        verified = verify_candidate_item(
            item=candidate,
            source_text=payload.client_reply,
            item_id=f"reply-{idx}",
            source_label="reply",
            occupied_spans=occupied_reply_spans,
        )
        verified_reply_items.append(verified)

    confirmed = list(payload.previous_confirmed)
    unclear = list(payload.previous_unclear)
    needs_review = list(payload.previous_needs_review)
    contradictions = [c.model_copy() for c in payload.previous_contradictions]
    revised = list(payload.previous_revised)
    phased = list(payload.previous_phased)

    reply_revision_re = re.compile(
        r"\b(?:instead\s+of|changed\s+(?:from|to)|no\s+longer|replaced\s+(?:by|with)|updated\s+from|now\s+(?:want|need)|switch(?:ed)?\s+to)\b",
        re.IGNORECASE,
    )
    reply_is_revision = bool(reply_revision_re.search(payload.client_reply))

    resolved_summaries: list[str] = []

    for reply_item in verified_reply_items:
        if reply_item.status == RequirementStatus.NEEDS_REVIEW:
            needs_review.append(reply_item)
            continue

        if reply_item.status == RequirementStatus.CONFIRMED:
            # Duplicate reply detection: skip if an equivalent confirmed item already exists
            norm_reply_summary = reply_item.summary.strip().lower()
            norm_reply_quote = (reply_item.quote or "").strip().lower()
            already_confirmed = any(
                (existing.summary.strip().lower() == norm_reply_summary)
                or (
                    norm_reply_quote
                    and existing.quote
                    and existing.quote.strip().lower() == norm_reply_quote
                    and existing.checklist_key == reply_item.checklist_key
                )
                for existing in confirmed
            )
            if already_confirmed:
                continue

            # Explicit revision handling: move superseded Confirmed item to `revised`
            if reply_is_revision and reply_item.checklist_key:
                kept_confirmed: list[VerifiedRequirement] = []
                for existing in confirmed:
                    if existing.checklist_key == reply_item.checklist_key and existing.quote != reply_item.quote:
                        revised.append(
                            existing.model_copy(
                                update={
                                    "status": RequirementStatus.REVISED,
                                    "previous_quote": existing.quote,
                                    "reason": f"Superseded by client reply ('{reply_item.quote}').",
                                }
                            )
                        )
                        resolved_summaries.append(
                            f"Revised '{existing.summary}' -> '{reply_item.summary}'"
                        )
                    else:
                        kept_confirmed.append(existing)
                confirmed = kept_confirmed

            # Resolve matching contradictions
            newly_resolved_flags: list[ContradictionFlag] = []
            resolved_question_text: str | None = None
            for flag in contradictions:
                if not flag.resolved and _reply_resolves_contradiction(reply_item, flag):
                    flag.resolved = True
                    newly_resolved_flags.append(flag)
                    resolved_question_text = (
                        f'Your message mentions both "{flag.quote_a}" and "{flag.quote_b}" ({flag.topic}). Which one should we follow?'
                    )
                    resolved_summaries.append(f"Resolved conflict ({flag.topic}): {reply_item.summary}")

            # Resolve matching unclear items
            remaining_unclear: list[VerifiedRequirement] = []
            resolved_any_unclear = False
            for old_unclear in unclear:
                resolved_via_flag = any(
                    (old_unclear.quote and (old_unclear.quote in flag.quote_a or flag.quote_a in old_unclear.quote or old_unclear.quote in flag.quote_b or flag.quote_b in old_unclear.quote))
                    or (flag.topic and flag.topic in old_unclear.reason)
                    for flag in newly_resolved_flags
                )
                if _matches_unresolved_item(reply_item, old_unclear) or resolved_via_flag:
                    resolved_any_unclear = True
                    if not resolved_question_text and old_unclear.clarification_question:
                        resolved_question_text = old_unclear.clarification_question
                    resolved_summaries.append(f"Clarified '{old_unclear.summary}': {reply_item.summary}")
                else:
                    remaining_unclear.append(old_unclear)
            unclear = remaining_unclear

            # Check if it resolves a previously missing item for reporting & traceability
            for old_missing in payload.previous_missing:
                if old_missing.checklist_key and reply_item.checklist_key == old_missing.checklist_key:
                    if not resolved_question_text and old_missing.clarification_question:
                        resolved_question_text = old_missing.clarification_question
                    resolved_summaries.append(f"Answered missing '{old_missing.checklist_key}': {reply_item.summary}")
                    break
            else:
                if not resolved_any_unclear and not newly_resolved_flags:
                    resolved_summaries.append(f"Added from reply: {reply_item.summary}")

            if resolved_question_text:
                reply_item = reply_item.model_copy(update={"related_question": resolved_question_text})

            confirmed.append(reply_item)

        elif reply_item.status == RequirementStatus.UNCLEAR:
            # Even if the reply is still vague, avoid duplicating identical unclear items
            norm_reply_quote = (reply_item.quote or "").strip().lower()
            already_unclear = any(
                existing.summary.strip().lower() == reply_item.summary.strip().lower()
                and (existing.quote or "").strip().lower() == norm_reply_quote
                for existing in unclear
            )
            if not already_unclear:
                unclear.append(reply_item)

    # Deduplicate resolved summaries while preserving order
    unique_resolved = list(dict.fromkeys(resolved_summaries))

    domain_keys, domain_labels, _ = detect_domains_from_request(payload.original_request, payload.project_type)

    # Recompute Missing strictly from the dynamic checklist against updated Confirmed + Unclear + Phased
    missing_defs = find_missing_checklist_items(
        project_type=payload.project_type,
        verified_items=confirmed + unclear + phased,
        request_text=payload.original_request,
    )
    missing_items = [
        VerifiedRequirement(
            id=f"missing-{idx}",
            category=RequirementCategory.CONSTRAINT
            if d.key == "constraints"
            else RequirementCategory.DATE
            if d.key == "deadline"
            else RequirementCategory.BUDGET
            if d.key == "budget"
            else RequirementCategory.RESPONSIBILITY
            if d.key == "responsibilities"
            else RequirementCategory.FEATURE,
            checklist_key=d.key,
            summary=d.missing_summary,
            status=RequirementStatus.MISSING,
            quote=None,
            span=None,
            reason=d.priority_reason,
            evidence_source="checklist",
            clarification_question=d.question,
        )
        for idx, d in enumerate(missing_defs, start=1)
    ]

    brief_fields = build_brief_fields(
        project_type=payload.project_type,
        confirmed=confirmed,
        phased=phased,
        detected_domains=domain_keys,
    )
    deliverables = build_deliverables_checklist(confirmed=confirmed, phased=phased)
    questions = build_client_questions(
        unclear=unclear,
        missing_definitions=missing_defs,
        contradictions=contradictions,
    )
    highlights = build_highlights(confirmed + unclear + phased, contradictions, source_filter="original")

    return ReplyResponse(
        original_request=payload.original_request,
        project_type=payload.project_type,
        client_reply=payload.client_reply,
        confirmed=confirmed,
        unclear=unclear,
        missing=missing_items,
        needs_review=needs_review,
        contradictions=contradictions,
        brief_fields=brief_fields,
        deliverables_checklist=deliverables,
        client_questions=questions,
        highlights=highlights,
        resolved_count=len(unique_resolved),
        resolved_summaries=unique_resolved,
        revised=revised,
        phased=phased,
        detected_domains=domain_keys,
        detected_project_type_label=" + ".join(domain_labels) if domain_labels else None,
    )
