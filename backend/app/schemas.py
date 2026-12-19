"""Pydantic schemas for BriefReady API contracts, AI candidate extraction, and verified outputs."""

from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


class ProjectType(str, Enum):
    """Supported project types for checklist selection (Improvement 3)."""

    WEBSITE = "website"
    MOBILE_APP = "mobile_app"
    DESIGN_PROJECT = "design_project"


class RequirementStatus(str, Enum):
    """Classification states including Needs Review, Contradiction, Revised, and Phased."""

    CONFIRMED = "Confirmed"
    UNCLEAR = "Unclear"
    MISSING = "Missing"
    NEEDS_REVIEW = "Needs Review"
    CONTRADICTION = "Contradiction"
    REVISED = "Revised"
    PHASED = "Phased"


class RequirementCategory(str, Enum):
    """Core requirement categories extracted from client messages."""

    DELIVERABLE = "deliverable"
    FEATURE = "feature"
    CONSTRAINT = "constraint"
    EXCLUSION = "exclusion"
    DATE = "date"
    BUDGET = "budget"
    RESPONSIBILITY = "responsibility"
    STYLE = "style"
    CONTEXT = "context"


class QuestionPriority(str, Enum):
    """Deterministic impact tiers for client questions."""

    SCOPE = "Scope"
    TIME_AND_COST = "Time and Cost"
    STYLE_AND_POLISH = "Style and Polish"


class TextSpan(BaseModel):
    """Exact character offsets in the source text for inline highlighting."""

    start: int = Field(..., ge=0)
    end: int = Field(..., gt=0)
    source: str = Field(default="original", description="'original' or 'reply'")


class CandidateItem(BaseModel):
    """Raw item proposed by the AI extractor before backend verification."""

    category: RequirementCategory
    checklist_key: Optional[str] = Field(
        default=None,
        description="Optional matching checklist key such as 'pages', 'features', 'deadline', 'budget', 'content', 'definition_of_done', 'constraints', 'responsibilities'.",
    )
    summary: str = Field(..., min_length=1, max_length=300)
    proposed_status: str = Field(..., description="'confirmed' or 'unclear'")
    quote: str = Field(default="", description="Exact verbatim phrase copied from the request.")
    reason: str = Field(default="", max_length=400)
    is_exclusion: bool = Field(
        default=False,
        description="True when the client explicitly states something should NOT be included.",
    )
    clarification_question: Optional[str] = Field(
        default=None,
        description="Optional plain-language question if status is unclear.",
    )


class CandidateContradiction(BaseModel):
    """Potential conflict proposed by the AI extractor, subject to backend verification."""

    topic: str = Field(..., min_length=1, max_length=120)
    quote_a: str = Field(..., min_length=1)
    quote_b: str = Field(..., min_length=1)
    explanation: str = Field(..., min_length=1, max_length=400)


class CandidateExtractionResponse(BaseModel):
    """Structured JSON schema returned by Gemini."""

    project_summary: Optional[str] = Field(
        default=None,
        description="Short plain-language description of what the client is asking for, if stated.",
    )
    items: list[CandidateItem] = Field(default_factory=list)
    contradictions: list[CandidateContradiction] = Field(default_factory=list)


class VerifiedRequirement(BaseModel):
    """Verified requirement item exposed to the frontend after Python checks."""

    id: str
    category: RequirementCategory
    checklist_key: Optional[str] = None
    summary: str
    status: RequirementStatus
    quote: Optional[str] = None
    span: Optional[TextSpan] = None
    vague_terms: list[str] = Field(default_factory=list)
    is_exclusion: bool = False
    reason: str
    evidence_source: str = Field(default="original", description="'original', 'reply', or 'checklist'")
    clarification_question: Optional[str] = None
    related_question: Optional[str] = Field(
        default=None,
        description="Clarification question resolved by this requirement (for reply-loop traceability).",
    )
    previous_quote: Optional[str] = Field(
        default=None,
        description="Previous statement preserved when a requirement is marked Revised.",
    )
    phase_label: Optional[str] = Field(
        default=None,
        description="Sequence or milestone label when a requirement is marked Phased.",
    )


class ContradictionFlag(BaseModel):
    """Verified contradiction with exact quotes for both conflicting statements."""

    id: str
    topic: str
    quote_a: str
    span_a: Optional[TextSpan] = None
    quote_b: str
    span_b: Optional[TextSpan] = None
    explanation: str
    resolved: bool = False


class ChecklistDeliverable(BaseModel):
    """Deliverable tick item derived strictly from verified Confirmed requirements."""

    id: str
    label: str
    quote: str
    checked: bool = True
    evidence_source: str = "original"


class BriefField(BaseModel):
    """Single editable field in the generated project brief."""

    key: str
    label: str
    value: str
    is_confirmed: bool


class ClientQuestion(BaseModel):
    """Prioritised plain-language question for the client."""

    id: str
    priority: QuestionPriority
    priority_rank: int
    question: str
    reason: str
    related_checklist_key: Optional[str] = None
    source_status: RequirementStatus


class AnalyzeRequest(BaseModel):
    """Input payload for analyzing one pasted client request."""

    request_text: str = Field(..., min_length=1, max_length=10000)
    project_type: ProjectType = ProjectType.WEBSITE


class AnalyzeResponse(BaseModel):
    """Full 8-stage structured BriefReady output."""

    original_request: str
    project_type: ProjectType
    confirmed: list[VerifiedRequirement]
    unclear: list[VerifiedRequirement]
    missing: list[VerifiedRequirement]
    needs_review: list[VerifiedRequirement]
    contradictions: list[ContradictionFlag]
    brief_fields: list[BriefField]
    deliverables_checklist: list[ChecklistDeliverable]
    client_questions: list[ClientQuestion]
    highlights: list[dict] = Field(default_factory=list)
    revised: list[VerifiedRequirement] = Field(default_factory=list)
    phased: list[VerifiedRequirement] = Field(default_factory=list)
    detected_domains: list[str] = Field(default_factory=list)
    detected_project_type_label: Optional[str] = None


class ReplyRequest(BaseModel):
    """Stateless payload for the Client Reply Loop (Improvement 1)."""

    original_request: str = Field(..., min_length=1, max_length=10000)
    project_type: ProjectType = ProjectType.WEBSITE
    client_reply: str = Field(..., min_length=1, max_length=10000)
    previous_confirmed: list[VerifiedRequirement] = Field(default_factory=list)
    previous_unclear: list[VerifiedRequirement] = Field(default_factory=list)
    previous_missing: list[VerifiedRequirement] = Field(default_factory=list)
    previous_needs_review: list[VerifiedRequirement] = Field(default_factory=list)
    previous_contradictions: list[ContradictionFlag] = Field(default_factory=list)
    previous_revised: list[VerifiedRequirement] = Field(default_factory=list)
    previous_phased: list[VerifiedRequirement] = Field(default_factory=list)


class ReplyResponse(AnalyzeResponse):
    """Updated analysis output after incorporating verified evidence from a client reply."""

    client_reply: str
    resolved_count: int = 0
    resolved_summaries: list[str] = Field(default_factory=list)
