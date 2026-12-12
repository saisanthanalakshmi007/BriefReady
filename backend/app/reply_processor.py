"""Client Reply Loop (Improvement 1): verify client replies and update unresolved items."""

from typing import Callable, Optional

from app.checklists import find_missing_checklist_items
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

    resolved_summaries: list[str] = []

    for reply_item in verified_reply_items:
        if reply_item.status == RequirementStatus.NEEDS_REVIEW:
            needs_review.append(reply_item)
            continue

        if reply_item.status == RequirementStatus.CONFIRMED:
            # Resolve matching contradictions
            newly_resolved_flags: list[ContradictionFlag] = []
            for flag in contradictions:
                if not flag.resolved and _reply_resolves_contradiction(reply_item, flag):
                    flag.resolved = True
                    newly_resolved_flags.append(flag)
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
                    resolved_summaries.append(f"Clarified '{old_unclear.summary}': {reply_item.summary}")
                else:
                    remaining_unclear.append(old_unclear)
            unclear = remaining_unclear

            # Check if it resolves a previously missing item for reporting
            for old_missing in payload.previous_missing:
                if old_missing.checklist_key and reply_item.checklist_key == old_missing.checklist_key:
                    resolved_summaries.append(f"Answered missing '{old_missing.checklist_key}': {reply_item.summary}")
                    break
            else:
                if not resolved_any_unclear:
                    resolved_summaries.append(f"Added from reply: {reply_item.summary}")

            confirmed.append(reply_item)

        elif reply_item.status == RequirementStatus.UNCLEAR:
            # Even if the reply is still vague, record it transparently under Unclear
            unclear.append(reply_item)

    # Deduplicate resolved summaries while preserving order
    unique_resolved = list(dict.fromkeys(resolved_summaries))

    # Recompute Missing strictly from the predefined checklist against updated Confirmed + Unclear
    missing_defs = find_missing_checklist_items(
        project_type=payload.project_type,
        verified_items=confirmed + unclear,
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

    brief_fields = build_brief_fields(project_type=payload.project_type, confirmed=confirmed)
    deliverables = build_deliverables_checklist(confirmed=confirmed)
    questions = build_client_questions(
        unclear=unclear,
        missing_definitions=missing_defs,
        contradictions=contradictions,
    )
    highlights = build_highlights(confirmed + unclear, contradictions, source_filter="original")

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
    )
