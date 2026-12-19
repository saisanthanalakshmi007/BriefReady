"""Core 8-stage BriefReady pipeline orchestrator."""

from typing import Callable, Optional

from app.checklists import find_missing_checklist_items
from app.contradictions import detect_and_apply_contradictions
from app.domains import detect_domains_from_request
from app.generator import (
    build_brief_fields,
    build_client_questions,
    build_deliverables_checklist,
)
from app.provider_router import extract_candidates_with_fallback
from app.schemas import (
    AnalyzeResponse,
    CandidateExtractionResponse,
    ProjectType,
    RequirementCategory,
    RequirementStatus,
    VerifiedRequirement,
)
from app.verifier import (
    detect_missing_vague_cues,
    detect_operational_clarifications,
    verify_candidate_item,
)


def build_highlights(
    verified_items: list[VerifiedRequirement],
    contradictions: list,
    source_filter: str = "original",
) -> list[dict]:
    """Build non-overlapping inline highlight metadata for the original request display."""
    raw_highlights: list[dict] = []
    priority = {"Contradiction": 3, "Unclear": 2, "Confirmed": 1}

    for flag in contradictions:
        if not flag.resolved:
            if flag.span_a and flag.span_a.source == source_filter:
                raw_highlights.append(
                    {
                        "start": flag.span_a.start,
                        "end": flag.span_a.end,
                        "status": "Contradiction",
                        "label": flag.topic,
                        "quote": flag.quote_a,
                    }
                )
            if flag.span_b and flag.span_b.source == source_filter:
                raw_highlights.append(
                    {
                        "start": flag.span_b.start,
                        "end": flag.span_b.end,
                        "status": "Contradiction",
                        "label": flag.topic,
                        "quote": flag.quote_b,
                    }
                )

    for item in verified_items:
        if item.span and item.span.source == source_filter:
            raw_highlights.append(
                {
                    "start": item.span.start,
                    "end": item.span.end,
                    "status": item.status.value,
                    "label": item.summary,
                    "quote": item.quote,
                }
            )

    # Sort highest priority first, then earliest start, then longest span
    raw_highlights.sort(
        key=lambda h: (-priority.get(h["status"], 0), h["start"], -(h["end"] - h["start"]))
    )

    accepted: list[dict] = []
    for cand in raw_highlights:
        overlaps = any(
            not (cand["end"] <= existing["start"] or cand["start"] >= existing["end"])
            for existing in accepted
        )
        if not overlaps:
            accepted.append(cand)

    accepted.sort(key=lambda h: h["start"])
    return accepted


def run_analysis_pipeline(
    request_text: str,
    project_type: ProjectType,
    extractor_fn: Optional[Callable[[str, ProjectType], CandidateExtractionResponse]] = None,
) -> AnalyzeResponse:
    """
    Execute Stages 1–8:
    1-2: Preserve original request verbatim.
    3: Propose candidates via Gemini API.
    4: Verify quotes, spans, negation protection, vague terms, and contradictions.
    5: Sort into Confirmed, Unclear, Missing, and Needs Review.
    6-8: Build editable brief, deliverables checklist, and prioritised questions.
    """
    original_request = request_text
    extract = extractor_fn or extract_candidates_with_fallback
    extraction = extract(original_request, project_type)

    occupied_spans: list[tuple[int, int]] = []
    verified_items: list[VerifiedRequirement] = []

    for idx, candidate in enumerate(extraction.items, start=1):
        verified = verify_candidate_item(
            item=candidate,
            source_text=original_request,
            item_id=f"req-{idx}",
            source_label="original",
            occupied_spans=occupied_spans,
        )
        verified_items.append(verified)

    contradictions, verified_items = detect_and_apply_contradictions(
        source_text=original_request,
        candidate_contradictions=extraction.contradictions,
        verified_items=verified_items,
    )

    contradicted_quotes = {
        q
        for flag in contradictions
        if not flag.resolved
        for q in (flag.quote_a, flag.quote_b)
        if q
    }
    operational_clarifications = detect_operational_clarifications(
        source_text=original_request,
        verified_items=verified_items,
        contradicted_quotes=contradicted_quotes,
        next_index=len(verified_items) + 1,
    )
    if operational_clarifications:
        verified_items.extend(operational_clarifications)

    missing_vague_cues = detect_missing_vague_cues(
        source_text=original_request,
        verified_items=verified_items,
        contradicted_quotes=contradicted_quotes,
        next_index=len(verified_items) + 1,
    )
    if missing_vague_cues:
        verified_items.extend(missing_vague_cues)

    confirmed = [i for i in verified_items if i.status == RequirementStatus.CONFIRMED]
    unclear = [i for i in verified_items if i.status == RequirementStatus.UNCLEAR]
    needs_review = [i for i in verified_items if i.status == RequirementStatus.NEEDS_REVIEW]
    revised = [i for i in verified_items if i.status == RequirementStatus.REVISED]
    phased = [i for i in verified_items if i.status == RequirementStatus.PHASED]

    domain_keys, domain_labels, _ = detect_domains_from_request(original_request, project_type)

    missing_defs = find_missing_checklist_items(
        project_type=project_type,
        verified_items=confirmed + unclear + phased,
        request_text=original_request,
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
        project_type=project_type,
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

    return AnalyzeResponse(
        original_request=original_request,
        project_type=project_type,
        confirmed=confirmed,
        unclear=unclear,
        missing=missing_items,
        needs_review=needs_review,
        contradictions=contradictions,
        brief_fields=brief_fields,
        deliverables_checklist=deliverables,
        client_questions=questions,
        highlights=highlights,
        revised=revised,
        phased=phased,
        detected_domains=domain_keys,
        detected_project_type_label=" + ".join(domain_labels) if domain_labels else None,
    )
