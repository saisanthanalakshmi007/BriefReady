"""Template-driven Brief, Deliverables Checklist, and Prioritised Question generators."""

import re

from app.checklists import ChecklistItemDefinition
from app.schemas import (
    BriefField,
    ChecklistDeliverable,
    ClientQuestion,
    ContradictionFlag,
    ProjectType,
    QuestionPriority,
    RequirementCategory,
    RequirementStatus,
    VerifiedRequirement,
)
from app.verifier import (
    has_explicit_acceptance_criteria,
    has_explicit_content_evidence,
    has_explicit_hosting_evidence,
    has_explicit_page_details,
)

UNRESOLVED_LABEL = "To be confirmed"

_PRIORITY_ORDER = {
    QuestionPriority.SCOPE: 1,
    QuestionPriority.TIME_AND_COST: 2,
    QuestionPriority.STYLE_AND_POLISH: 3,
}


def _join_confirmed_summaries(items: list[VerifiedRequirement]) -> str:
    unique: list[str] = []
    for item in items:
        text = item.summary.strip()
        if text and text not in unique:
            unique.append(text)
    return "; ".join(unique) if unique else UNRESOLVED_LABEL


def build_brief_fields(
    project_type: ProjectType,
    confirmed: list[VerifiedRequirement],
) -> list[BriefField]:
    """
    Generate the editable brief strictly from verified Confirmed items.
    Any field without verified Confirmed evidence is explicitly set to 'To be confirmed'.
    """
    overview_items = [
        i for i in confirmed
        if i.category in (RequirementCategory.DELIVERABLE, RequirementCategory.CONTEXT)
        and not i.is_exclusion
    ]
    feature_items = [
        i for i in confirmed
        if i.category == RequirementCategory.FEATURE and not i.is_exclusion
    ]
    constraint_items = [
        i for i in confirmed
        if i.is_exclusion
        or i.category in (RequirementCategory.CONSTRAINT, RequirementCategory.EXCLUSION)
    ]
    date_items = [
        i for i in confirmed
        if i.category == RequirementCategory.DATE or i.checklist_key == "deadline"
    ]
    budget_items = [
        i for i in confirmed
        if i.category == RequirementCategory.BUDGET or i.checklist_key == "budget"
    ]
    content_items = [
        i for i in confirmed
        if i.checklist_key == "content" and has_explicit_content_evidence(i.quote)
    ]
    responsibility_items = [
        i for i in confirmed
        if i.category == RequirementCategory.RESPONSIBILITY or i.checklist_key == "responsibilities"
    ]
    dod_items = [
        i for i in confirmed
        if i.checklist_key == "definition_of_done" and has_explicit_acceptance_criteria(i.quote)
    ]

    fields: list[BriefField] = [
        BriefField(
            key="project_overview",
            label="Project & Context",
            value=_join_confirmed_summaries(overview_items),
            is_confirmed=bool(overview_items),
        )
    ]

    if project_type == ProjectType.WEBSITE:
        page_items = [
            i for i in confirmed
            if i.checklist_key == "pages" and has_explicit_page_details(i.quote, i.summary)
        ]
        hosting_items = [
            i for i in confirmed
            if i.checklist_key == "hosting_and_domain" or has_explicit_hosting_evidence(i.quote)
        ]
        fields.append(
            BriefField(
                key="pages",
                label="Pages / Structure",
                value=_join_confirmed_summaries(page_items),
                is_confirmed=bool(page_items),
            )
        )
        fields.append(
            BriefField(
                key="hosting_and_domain",
                label="Hosting & Domain",
                value=_join_confirmed_summaries(hosting_items),
                is_confirmed=bool(hosting_items),
            )
        )
    elif project_type == ProjectType.MOBILE_APP:
        platform_items = [i for i in confirmed if i.checklist_key == "platforms"]
        screen_items = [i for i in confirmed if i.checklist_key in ("screens", "pages")]
        fields.append(
            BriefField(
                key="platforms",
                label="Target Platforms",
                value=_join_confirmed_summaries(platform_items),
                is_confirmed=bool(platform_items),
            )
        )
        fields.append(
            BriefField(
                key="screens",
                label="Screens / User Flows",
                value=_join_confirmed_summaries(screen_items),
                is_confirmed=bool(screen_items),
            )
        )
    else:
        design_deliv_items = [i for i in confirmed if i.checklist_key == "design_deliverables"]
        asset_count_items = [
            i for i in confirmed if i.checklist_key in ("target_screens_or_assets", "pages")
        ]
        fields.append(
            BriefField(
                key="design_deliverables",
                label="Design Deliverables & Formats",
                value=_join_confirmed_summaries(design_deliv_items),
                is_confirmed=bool(design_deliv_items),
            )
        )
        fields.append(
            BriefField(
                key="target_screens_or_assets",
                label="Screens / Assets Count",
                value=_join_confirmed_summaries(asset_count_items),
                is_confirmed=bool(asset_count_items),
            )
        )

    fields.extend(
        [
            BriefField(
                key="features",
                label="Confirmed Features",
                value=_join_confirmed_summaries(feature_items),
                is_confirmed=bool(feature_items),
            ),
            BriefField(
                key="constraints",
                label="Constraints & Exclusions",
                value=_join_confirmed_summaries(constraint_items),
                is_confirmed=bool(constraint_items),
            ),
            BriefField(
                key="content",
                label="Content & Media Ownership",
                value=_join_confirmed_summaries(content_items),
                is_confirmed=bool(content_items),
            ),
            BriefField(
                key="deadline",
                label="Target Deadline",
                value=_join_confirmed_summaries(date_items),
                is_confirmed=bool(date_items),
            ),
            BriefField(
                key="budget",
                label="Budget",
                value=_join_confirmed_summaries(budget_items),
                is_confirmed=bool(budget_items),
            ),
            BriefField(
                key="responsibilities",
                label="Responsibilities",
                value=_join_confirmed_summaries(responsibility_items),
                is_confirmed=bool(responsibility_items),
            ),
            BriefField(
                key="definition_of_done",
                label="Definition of Done",
                value=_join_confirmed_summaries(dod_items),
                is_confirmed=bool(dod_items),
            ),
        ]
    )

    return fields


_GENERIC_DELIVERABLE_LABELS = frozenset(
    {
        "website",
        "build a website",
        "create a website",
        "make a website",
        "build website",
        "new website",
        "website build",
        "site",
        "web site",
        "website pages",
        "web pages",
        "pages",
        "app",
        "build an app",
        "create an app",
        "mobile app",
        "build a mobile app",
        "create a mobile app",
        "application",
        "mobile application",
        "design",
        "design project",
    }
)


_UMBRELLA_PRODUCT_TAIL_RE = re.compile(
    r"^(?:(?:build|create|make|design|develop|new)\s+(?:a|an|the)?\s*)?"
    r"(?:[a-z0-9]+\s+){0,4}"
    r"(?:website|site|web\s*site|website\s+pages|web\s+pages|pages|app|mobile\s+app|application|mobile\s+application|design\s+project)$",
    re.IGNORECASE,
)

_STANDALONE_DELIVERABLE_CUE_RE = re.compile(
    r"\b(?:"
    r"logo|brand\s*kit|style\s*guide|wireframes?|mockups?|prototypes?|figma|"
    r"payments?|upi|razorpay|stripe|whatsapp|sms|email|integration|integrations|"
    r"gallery|menu|home|about|contact|checkout|cart|booking|ordering|order\s+confirmation|"
    r"delivery|pickup|dashboard|login|auth|search|blog|faq|catalog"
    r")\b",
    re.IGNORECASE,
)


def _normalize_deliverable_label(label: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s]", " ", label.lower())).strip()


def _is_umbrella_deliverable(item: VerifiedRequirement) -> bool:
    """
    Return True when `item` is an overarching generic/contextual wrapper
    (e.g. 'Website', 'Build a website', 'Bakery website', 'Build a mobile-friendly bakery website')
    rather than a concrete standalone deliverable, page list, or feature.
    """
    norm = _normalize_deliverable_label(item.summary)
    if norm in _GENERIC_DELIVERABLE_LABELS:
        return True
    if item.category != RequirementCategory.DELIVERABLE:
        return False
    if item.checklist_key in ("pages", "screens", "design_deliverables", "target_screens_or_assets", "features"):
        return False
    return bool(_UMBRELLA_PRODUCT_TAIL_RE.match(norm)) and not bool(
        _STANDALONE_DELIVERABLE_CUE_RE.search(norm)
    )


def build_deliverables_checklist(
    confirmed: list[VerifiedRequirement],
) -> list[ChecklistDeliverable]:
    """
    Build the deliverables tick list exclusively from verified Confirmed positive
    deliverables and features (excluding negated/excluded items), while removing
    duplicate and redundant umbrella wrappers when specific deliverables exist.
    """
    candidates: list[VerifiedRequirement] = []
    seen_labels: set[str] = set()

    for item in confirmed:
        if item.is_exclusion:
            continue
        if item.category not in (RequirementCategory.DELIVERABLE, RequirementCategory.FEATURE):
            continue
        if not item.quote:
            continue
        norm = _normalize_deliverable_label(item.summary)
        if not norm or norm in seen_labels:
            continue
        seen_labels.add(norm)
        candidates.append(item)

    has_specific = any(not _is_umbrella_deliverable(item) for item in candidates)
    if has_specific:
        candidates = [item for item in candidates if not _is_umbrella_deliverable(item)]
    elif len(candidates) > 1:
        # If only umbrella wrappers exist (e.g. "Website" + "Bakery website"), drop subsumed shorter ones.
        norms = [_normalize_deliverable_label(item.summary) for item in candidates]
        candidates = [
            item
            for idx, item in enumerate(candidates)
            if not any(
                other_idx != idx and norms[idx] in norms[other_idx] and len(norms[idx]) < len(norms[other_idx])
                for other_idx in range(len(candidates))
            )
        ]

    return [
        ChecklistDeliverable(
            id=f"deliv-{idx}",
            label=item.summary.strip(),
            quote=item.quote,
            checked=True,
            evidence_source=item.evidence_source,
        )
        for idx, item in enumerate(candidates, start=1)
        if item.quote
    ]


def _infer_priority_for_unclear(item: VerifiedRequirement) -> tuple[QuestionPriority, str]:
    """Map an Unclear item deterministically to Scope, Time & Cost, or Style & Polish."""
    if any(
        term in item.vague_terms
        for term in ("mobile-friendly", "mobile friendly", "responsive", "responsive design")
    ):
        return (
            QuestionPriority.SCOPE,
            "Clarifies supported devices, breakpoints, and mobile interaction scope.",
        )

    if item.category == RequirementCategory.STYLE or any(
        term in item.vague_terms
        for term in ("modern", "clean", "sleek", "nice", "professional", "minimalist")
    ):
        return (
            QuestionPriority.STYLE_AND_POLISH,
            "Clarifies visual style and subjective look-and-feel preferences.",
        )

    if item.category in (
        RequirementCategory.DATE,
        RequirementCategory.BUDGET,
        RequirementCategory.RESPONSIBILITY,
    ) or item.checklist_key in ("deadline", "budget", "content", "responsibilities", "definition_of_done"):
        return (
            QuestionPriority.TIME_AND_COST,
            "Impacts delivery timeline, budget expectations, or ownership.",
        )

    return (
        QuestionPriority.SCOPE,
        "Clarifies core functional or structural scope before estimation or build.",
    )


def _spans_overlap(a, b) -> bool:
    if a is None or b is None or a.source != b.source:
        return False
    return not (a.end <= b.start or a.start >= b.end)


def _is_covered_by_contradiction(
    item: VerifiedRequirement,
    contradictions: list[ContradictionFlag],
) -> bool:
    """
    Return True when an Unclear item is already represented by an unresolved
    ContradictionFlag so its clarification question is not repeated in Client Questions.
    """
    if item.reason.startswith("Blocked from Confirmed due to contradiction"):
        return True

    for flag in contradictions:
        if flag.resolved:
            continue
        if _spans_overlap(item.span, flag.span_a) or _spans_overlap(item.span, flag.span_b):
            return True
        if item.checklist_key == "pages" and "page" in flag.topic.lower():
            return True
        if item.quote and len(item.quote.strip()) >= 4:
            q_low = item.quote.strip().lower()
            qa_low = flag.quote_a.lower()
            qb_low = flag.quote_b.lower()
            if q_low in qa_low or qa_low in q_low or q_low in qb_low or qb_low in q_low:
                return True

    return False


def build_client_questions(
    unclear: list[VerifiedRequirement],
    missing_definitions: list[ChecklistItemDefinition],
    contradictions: list[ContradictionFlag],
) -> list[ClientQuestion]:
    """
    Build and deterministically rank client questions:
    1. Scope
    2. Time and Cost
    3. Style and Polish
    """
    questions: list[ClientQuestion] = []
    seen_questions: set[str] = set()

    def _add_question(
        priority: QuestionPriority,
        question_text: str,
        reason_text: str,
        source_status: RequirementStatus,
        checklist_key: str | None = None,
    ) -> None:
        normalized = question_text.strip().lower()
        if not normalized or normalized in seen_questions:
            return
        seen_questions.add(normalized)
        questions.append(
            ClientQuestion(
                id=f"q-{len(questions) + 1}",
                priority=priority,
                priority_rank=_PRIORITY_ORDER[priority],
                question=question_text.strip(),
                reason=reason_text.strip(),
                related_checklist_key=checklist_key,
                source_status=source_status,
            )
        )

    # 1. Unresolved contradictions always affect scope/clarity first
    for flag in contradictions:
        if flag.resolved:
            continue
        _add_question(
            priority=QuestionPriority.SCOPE,
            question_text=(
                f"Your message mentions both \"{flag.quote_a}\" and \"{flag.quote_b}\" "
                f"({flag.topic}). Which one should we follow?"
            ),
            reason_text=f"Resolves a direct contradiction in scope: {flag.explanation}",
            source_status=RequirementStatus.UNCLEAR,
            checklist_key="pages" if "page" in flag.topic.lower() else None,
        )

    # 2. Unclear items from verified quotes (e.g., vague terms) — skip items already covered by a contradiction
    for item in unclear:
        if _is_covered_by_contradiction(item, contradictions):
            continue
        priority, default_reason = _infer_priority_for_unclear(item)
        question_text = item.clarification_question or (
            f"Could you clarify what you specifically mean by \"{item.quote}\"?"
            if item.quote
            else f"Could you clarify: {item.summary}?"
        )
        reason_text = item.reason if item.reason else default_reason
        _add_question(
            priority=priority,
            question_text=question_text,
            reason_text=reason_text,
            source_status=RequirementStatus.UNCLEAR,
            checklist_key=item.checklist_key,
        )

    # 3. Missing decisions from the predefined project-type checklist
    for definition in missing_definitions:
        _add_question(
            priority=definition.priority,
            question_text=definition.question,
            reason_text=definition.priority_reason,
            source_status=RequirementStatus.MISSING,
            checklist_key=definition.key,
        )

    questions.sort(key=lambda q: (q.priority_rank, int(q.id.split("-")[1])))
    # Re-index IDs cleanly after deterministic sorting
    return [
        q.model_copy(update={"id": f"q-{idx}"})
        for idx, q in enumerate(questions, start=1)
    ]
