"""Template-driven Brief, Deliverables Checklist, and Prioritised Question generators."""

import re

from app.checklists import ChecklistItemDefinition, get_project_type_profile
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
    has_explicit_app_deployment_evidence,
    has_explicit_content_evidence,
    has_explicit_hosting_evidence,
    has_explicit_page_details,
    has_explicit_platform_evidence,
    is_verified_definition_of_done,
)

UNRESOLVED_LABEL = "To be confirmed"

_PRIORITY_ORDER = {
    QuestionPriority.SCOPE: 1,
    QuestionPriority.TIME_AND_COST: 2,
    QuestionPriority.STYLE_AND_POLISH: 3,
}


_YEAR_IN_TEXT_RE = re.compile(r"\b(?:19|20)\d{2}\b")
_CURRENCY_NUM_RE = re.compile(r"(?:₹|rs\.?|inr|\$|usd|eur|€|£)\s*[\d,]+|[\d,]+\s*(?:rupees|inr|usd|dollars)", re.IGNORECASE)
_MILESTONE_HINT_RE = re.compile(r"\b(?:milestone|phase|beta|prototype|review|draft|alpha|v1|stage)\b", re.IGNORECASE)


def _normalize_brief_text(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s₹$€£]", " ", text.lower())).strip()


def _extract_numeric_tokens(text: str) -> list[str]:
    return [tok.replace(",", "") for tok in re.findall(r"\d[\d,]*", text)]


_GENERIC_BUDGET_LABELS = frozenset({"budget", "project budget", "total budget", "client budget"})
_GENERIC_DATE_LABELS = frozenset({"deadline", "target deadline", "launch date", "ready date", "due date", "timeline"})


def _deduplicate_brief_items(items: list[VerifiedRequirement]) -> list[VerifiedRequirement]:
    """
    Consolidate semantically equivalent Confirmed items inside a single BriefField
    (e.g., repeated budgets like 'Budget ₹25,000' + '₹25,000 budget', or a date refined
    with an explicit year like 'Launch by 15 February' + 'Launch by 15 February 2027')
    without merging genuinely distinct milestones or contradictory values.
    """
    kept: list[VerifiedRequirement] = []
    for item in items:
        s_new = item.summary.strip()
        if not s_new:
            continue
        norm_new = _normalize_brief_text(s_new)
        nums_new = _extract_numeric_tokens(s_new)
        replaced = False
        duplicate = False

        for idx, existing in enumerate(kept):
            s_old = existing.summary.strip()
            norm_old = _normalize_brief_text(s_old)
            if norm_new == norm_old:
                duplicate = True
                break

            # Budget equivalence: same numeric amount(s), or generic "Budget" superseded by specific amount
            if item.category == RequirementCategory.BUDGET or item.checklist_key == "budget":
                nums_old = _extract_numeric_tokens(s_old)
                if nums_new and nums_old and nums_new == nums_old:
                    if len(s_new) > len(s_old):
                        kept[idx] = item
                    duplicate = True
                    break
                if norm_old in _GENERIC_BUDGET_LABELS and nums_new:
                    kept[idx] = item
                    replaced = True
                    break
                if norm_new in _GENERIC_BUDGET_LABELS and nums_old:
                    duplicate = True
                    break

            # Date / deadline refinement: e.g. "15 February" -> "15 February 2027" or generic "Launch date" -> specific date
            if item.category == RequirementCategory.DATE or item.checklist_key == "deadline":
                if not _MILESTONE_HINT_RE.search(s_new) and not _MILESTONE_HINT_RE.search(s_old):
                    nums_old = _extract_numeric_tokens(s_old)
                    if norm_old in _GENERIC_DATE_LABELS and nums_new:
                        kept[idx] = item
                        replaced = True
                        break
                    if norm_new in _GENERIC_DATE_LABELS and nums_old:
                        duplicate = True
                        break
                    has_year_new = bool(_YEAR_IN_TEXT_RE.search(s_new))
                    has_year_old = bool(_YEAR_IN_TEXT_RE.search(s_old))
                    base_new = _YEAR_IN_TEXT_RE.sub("", norm_new).strip()
                    base_old = _YEAR_IN_TEXT_RE.sub("", norm_old).strip()
                    # Strip leading filler words like "ready by" / "launch by" to compare core date
                    core_new = re.sub(r"^(?:ready|launch|due|complete|completed|target)\s+by\s+", "", base_new).strip()
                    core_old = re.sub(r"^(?:ready|launch|due|complete|completed|target)\s+by\s+", "", base_old).strip()
                    if core_new and core_old and (core_new == core_old or core_new in core_old or core_old in core_new):
                        if has_year_new and not has_year_old:
                            kept[idx] = item
                            replaced = True
                        elif has_year_new == has_year_old and len(s_new) > len(s_old):
                            kept[idx] = item
                            replaced = True
                        duplicate = True
                        break

        if not duplicate and not replaced:
            kept.append(item)

    return kept


def _join_confirmed_summaries(items: list[VerifiedRequirement]) -> str:
    deduped = _deduplicate_brief_items(items)
    unique: list[str] = []
    for item in deduped:
        text = item.summary.strip()
        if text and text not in unique:
            unique.append(text)
    return "; ".join(unique) if unique else UNRESOLVED_LABEL


_SOCIAL_MEDIA_DELIV_RE = re.compile(
    r"\b(?:social\s+media|templates?|instagram|facebook|linkedin|carousel|social\s+posts?)\b",
    re.IGNORECASE,
)
_FILE_FORMAT_RE = re.compile(
    r"\b(?:ai|png|svg|pdf|eps|psd|figma|jpg|jpeg|formats?|file\s+formats?|cmyk|rgb|dpi|vector|print-?ready)\b",
    re.IGNORECASE,
)


def _resolve_brief_template_kind(
    project_type: ProjectType,
    detected_domains: list[str] | None,
) -> str:
    """
    Determine the appropriate brief template from detected domains without forcing
    a mobile-app or website template onto unrelated or domain-uncertain requests.
    """
    domains = detected_domains or []
    if domains == ["general"]:
        return "general"
    if "design_branding" in domains and "website" not in domains and "mobile_app" not in domains:
        return "design_project"
    if "mobile_app" in domains and "website" not in domains and "design_branding" not in domains:
        return "mobile_app"
    if "website" in domains:
        return "website"
    if "mobile_app" in domains:
        return "mobile_app"
    if "design_branding" in domains:
        return "design_project"
    if domains:
        return "general"
    return project_type.value


def build_brief_fields(
    project_type: ProjectType,
    confirmed: list[VerifiedRequirement],
    phased: list[VerifiedRequirement] | None = None,
    detected_domains: list[str] | None = None,
) -> list[BriefField]:
    """
    Generate the editable brief strictly from verified Confirmed (and Phased) items,
    using a domain-appropriate template. Any field without verified Confirmed evidence
    is explicitly set to 'To be confirmed'.
    """
    active_confirmed = list(confirmed)
    phased_pages: list[VerifiedRequirement] = []
    if phased:
        for p in phased:
            tagged = p.model_copy(
                update={"summary": f"[{p.phase_label}] {p.summary}" if p.phase_label else p.summary}
            )
            if p.checklist_key == "pages":
                phased_pages.append(tagged)
            else:
                active_confirmed.append(tagged)
    confirmed = active_confirmed

    template_kind = _resolve_brief_template_kind(project_type, detected_domains)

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
    dod_items = [i for i in confirmed if is_verified_definition_of_done(i)]

    if template_kind == "design_project":
        social_items = [
            i for i in confirmed
            if not i.is_exclusion
            and i.category in (RequirementCategory.DELIVERABLE, RequirementCategory.FEATURE)
            and _SOCIAL_MEDIA_DELIV_RE.search(f"{i.summary} {i.quote or ''}")
        ]
        format_items = [
            i for i in confirmed
            if not i.is_exclusion
            and _FILE_FORMAT_RE.search(f"{i.summary} {i.quote or ''}")
            and i.checklist_key not in ("budget", "deadline", "content", "responsibilities", "definition_of_done")
        ]
        design_deliv_items = [
            i for i in confirmed
            if not i.is_exclusion
            and (i.checklist_key == "design_deliverables" or i.category == RequirementCategory.DELIVERABLE)
            and i not in social_items
            and i not in format_items
        ]
        asset_count_items = [
            i for i in confirmed if i.checklist_key == "target_screens_or_assets"
        ]
        brand_items = [
            i for i in confirmed
            if i.checklist_key == "brand_guidelines" or i.category == RequirementCategory.STYLE
        ]
        design_overview_items = [
            i for i in confirmed
            if i.category == RequirementCategory.CONTEXT and not i.is_exclusion
        ] or overview_items
        design_feature_items = [
            i for i in feature_items if i not in social_items and i not in format_items
        ]
        return [
            BriefField(
                key="project_overview",
                label="Project Overview",
                value=_join_confirmed_summaries(design_overview_items),
                is_confirmed=bool(design_overview_items),
            ),
            BriefField(
                key="design_deliverables",
                label="Brand & Design Scope",
                value=_join_confirmed_summaries(design_deliv_items),
                is_confirmed=bool(design_deliv_items),
            ),
            BriefField(
                key="social_media_deliverables",
                label="Social Media Deliverables",
                value=_join_confirmed_summaries(social_items),
                is_confirmed=bool(social_items),
            ),
            BriefField(
                key="file_formats",
                label="File Formats & Delivery Specifications",
                value=_join_confirmed_summaries(format_items),
                is_confirmed=bool(format_items),
            ),
            BriefField(
                key="brand_guidelines",
                label="Brand Guidelines",
                value=_join_confirmed_summaries(brand_items),
                is_confirmed=bool(brand_items),
            ),
            BriefField(
                key="target_screens_or_assets",
                label="Design Dimensions and Variations",
                value=_join_confirmed_summaries(asset_count_items),
                is_confirmed=bool(asset_count_items),
            ),
            BriefField(
                key="features",
                label="Concepts and Revision Rounds",
                value=_join_confirmed_summaries(design_feature_items),
                is_confirmed=bool(design_feature_items),
            ),
            BriefField(
                key="deadline",
                label="First Draft Timeline",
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

    if template_kind == "mobile_app":
        profile = get_project_type_profile(ProjectType.MOBILE_APP)
        platform_items = [
            i for i in confirmed
            if i.checklist_key == "platforms" or has_explicit_platform_evidence(i.quote)
        ]
        screen_items = [i for i in confirmed if i.checklist_key == "screens"]
        deployment_items = [
            i for i in confirmed
            if i.checklist_key == "app_deployment" and has_explicit_app_deployment_evidence(i.quote)
        ]
        fields: list[BriefField] = [
            BriefField(
                key="project_overview",
                label=profile.overview_label,
                value=_join_confirmed_summaries(overview_items),
                is_confirmed=bool(overview_items),
            ),
            BriefField(
                key="platforms",
                label="Target Platforms",
                value=_join_confirmed_summaries(platform_items),
                is_confirmed=bool(platform_items),
            ),
            BriefField(
                key="screens",
                label="Screens / User Flows",
                value=_join_confirmed_summaries(screen_items),
                is_confirmed=bool(screen_items),
            ),
            BriefField(
                key="app_deployment",
                label="App Store / Play Store Deployment",
                value=_join_confirmed_summaries(deployment_items),
                is_confirmed=bool(deployment_items),
            ),
        ]
    elif template_kind == "website":
        profile = get_project_type_profile(ProjectType.WEBSITE)
        page_items = [
            i for i in confirmed
            if i.checklist_key == "pages" and has_explicit_page_details(i.quote, i.summary)
        ] + phased_pages
        hosting_items = [
            i for i in confirmed
            if i.checklist_key == "hosting_and_domain" or has_explicit_hosting_evidence(i.quote)
        ]
        fields = [
            BriefField(
                key="project_overview",
                label=profile.overview_label,
                value=_join_confirmed_summaries(overview_items),
                is_confirmed=bool(overview_items),
            ),
            BriefField(
                key="pages",
                label="Pages / Structure",
                value=_join_confirmed_summaries(page_items),
                is_confirmed=bool(page_items),
            ),
            BriefField(
                key="hosting_and_domain",
                label="Hosting & Domain",
                value=_join_confirmed_summaries(hosting_items),
                is_confirmed=bool(hosting_items),
            ),
        ]
    else:
        profile = get_project_type_profile(ProjectType.WEBSITE)
        page_items = [
            i for i in confirmed
            if i.checklist_key == "pages" and has_explicit_page_details(i.quote, i.summary)
        ] + phased_pages
        fields = [
            BriefField(
                key="project_overview",
                label="Project Overview",
                value=_join_confirmed_summaries(overview_items),
                is_confirmed=bool(overview_items),
            ),
        ]
        if page_items:
            fields.append(
                BriefField(
                    key="pages",
                    label="Pages / Deliverables",
                    value=_join_confirmed_summaries(page_items),
                    is_confirmed=bool(page_items),
                )
            )

    fields.extend(
        [
            BriefField(
                key="features",
                label="Confirmed Features & Scope" if template_kind == "general" else profile.features_label,
                value=_join_confirmed_summaries(feature_items),
                is_confirmed=bool(feature_items),
            ),
            BriefField(
                key="constraints",
                label="Constraints & Exclusions" if template_kind == "general" else profile.constraints_label,
                value=_join_confirmed_summaries(constraint_items),
                is_confirmed=bool(constraint_items),
            ),
            BriefField(
                key="content",
                label="Content & Assets" if template_kind == "general" else profile.content_label,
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
                label="Responsibilities" if template_kind == "general" else profile.responsibilities_label,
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


_FORMAT_ONLY_RE = re.compile(
    r"^(?:(?:output|file|export|deliverable|source)\s+formats?\s*(?::|in|as)?\s*)?"
    r"(?:(?:ai|png|svg|pdf|eps|psd|jpg|jpeg|webp|fig|figma|xd|sketch|cmyk|rgb)(?:\s*(?:,|/|and|&)\s*)?)+"
    r"(?:\s*(?:file\s*)?formats?|\s*exports?|\s*files?)?$",
    re.IGNORECASE,
)


def _is_umbrella_deliverable(item: VerifiedRequirement) -> bool:
    """
    Return True when `item` is an overarching generic/contextual wrapper
    (e.g. 'Website', 'Build a website', 'Bakery website', 'Build a mobile-friendly bakery website')
    or a pure file-format specification (e.g. 'AI and PNG formats') rather than a concrete deliverable.
    """
    if _FORMAT_ONLY_RE.match(item.summary.strip()):
        return True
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
    phased: list[VerifiedRequirement] | None = None,
) -> list[ChecklistDeliverable]:
    """
    Build the deliverables tick list exclusively from verified Confirmed (and explicitly Phased)
    positive deliverables and features (excluding negated/excluded items), while removing
    duplicate and redundant umbrella wrappers when specific deliverables exist.
    """
    candidates: list[VerifiedRequirement] = []
    seen_labels: set[str] = set()

    combined_source = list(confirmed)
    if phased:
        for item in phased:
            combined_source.append(
                item.model_copy(
                    update={"summary": f"[{item.phase_label}] {item.summary.strip()}" if item.phase_label else item.summary}
                )
            )

    for item in combined_source:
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
        if item.checklist_key == "budget" and "budget" in flag.topic.lower():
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
    covered_keys: set[str] = set()
    for flag in contradictions:
        if flag.resolved:
            continue
        topic_low = flag.topic.lower()
        ckey = "pages" if "page" in topic_low else ("budget" if "budget" in topic_low else None)
        if ckey:
            covered_keys.add(ckey)
        _add_question(
            priority=QuestionPriority.SCOPE,
            question_text=(
                f"Your message mentions both \"{flag.quote_a}\" and \"{flag.quote_b}\" "
                f"({flag.topic}). Which one should we follow?"
            ),
            reason_text=f"Resolves a direct contradiction in scope: {flag.explanation}",
            source_status=RequirementStatus.UNCLEAR,
            checklist_key=ckey,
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
        if definition.key in covered_keys:
            continue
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
