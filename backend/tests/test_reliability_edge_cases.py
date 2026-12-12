"""Regression and reliability tests for edge cases, malformed Gemini responses, and all 3 improvements."""

from types import SimpleNamespace
import time
from fastapi.testclient import TestClient
from google.genai import errors as genai_errors

from app.config import Settings
from app.extractor import ExtractorError, _call_gemini_structured
from app.main import app
from app.pipeline import run_analysis_pipeline
from app.reply_processor import run_reply_pipeline
from app.schemas import (
    CandidateExtractionResponse,
    CandidateItem,
    ProjectType,
    ReplyRequest,
    RequirementCategory,
    RequirementStatus,
)


def test_long_and_empty_requests_rejected_cleanly():
    client = TestClient(app)

    empty_res = client.post("/api/analyze", json={"request_text": "   ", "project_type": "website"})
    assert empty_res.status_code == 400

    too_long_over_8000 = "a" * 8001
    long_res = client.post("/api/analyze", json={"request_text": too_long_over_8000, "project_type": "website"})
    assert long_res.status_code == 400

    too_long_over_10000 = "a" * 10005
    schema_res = client.post("/api/analyze", json={"request_text": too_long_over_10000, "project_type": "website"})
    assert schema_res.status_code == 422


def test_non_conflicting_repeated_count_does_not_trigger_contradiction():
    text = "We need a five-page bakery website with 5 pages: home, menu, about, contact, gallery."

    def fake_extractor(req: str, ptype: ProjectType) -> CandidateExtractionResponse:
        return CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="pages",
                    summary="5 pages (home, menu, about, contact, gallery)",
                    proposed_status="confirmed",
                    quote="five-page bakery website",
                )
            ]
        )

    result = run_analysis_pipeline(text, ProjectType.WEBSITE, extractor_fn=fake_extractor)
    assert result.contradictions == []
    assert len(result.confirmed) == 1


def test_multiple_negations_in_same_sentence_protected():
    text = "Build a bakery site. Do not include login, blog, or user registration."

    def fake_extractor(req: str, ptype: ProjectType) -> CandidateExtractionResponse:
        return CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.DELIVERABLE,
                    summary="Bakery site",
                    proposed_status="confirmed",
                    quote="bakery site",
                ),
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    summary="User registration",
                    proposed_status="confirmed",
                    quote="user registration",
                    is_exclusion=False,
                ),
            ]
        )

    result = run_analysis_pipeline(text, ProjectType.WEBSITE, extractor_fn=fake_extractor)
    assert [d.label for d in result.deliverables_checklist] == ["Bakery site"]
    assert any(c.is_exclusion and "user registration" in c.summary.lower() for c in result.confirmed)


def test_contradiction_resolved_via_client_reply_loop():
    initial_text = "Build a three-page website. We need five separate pages for home, menu, gallery, contact and about."

    def fake_initial(req: str, ptype: ProjectType) -> CandidateExtractionResponse:
        return CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="pages",
                    summary="Three-page website",
                    proposed_status="confirmed",
                    quote="three-page website",
                ),
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="pages",
                    summary="Five separate pages",
                    proposed_status="confirmed",
                    quote="five separate pages",
                ),
            ]
        )

    initial = run_analysis_pipeline(initial_text, ProjectType.WEBSITE, extractor_fn=fake_initial)
    assert len(initial.contradictions) == 1
    assert initial.confirmed == []

    reply_text = "Let's go with five separate pages: Home, Menu, Gallery, Contact, and About."

    def fake_reply(orig: str, reply: str, topics: list[str], ptype: ProjectType) -> CandidateExtractionResponse:
        return CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="pages",
                    summary="Five separate pages: Home, Menu, Gallery, Contact, About",
                    proposed_status="confirmed",
                    quote="five separate pages: Home, Menu, Gallery, Contact, and About",
                )
            ]
        )

    updated = run_reply_pipeline(
        ReplyRequest(
            original_request=initial.original_request,
            project_type=initial.project_type,
            client_reply=reply_text,
            previous_confirmed=initial.confirmed,
            previous_unclear=initial.unclear,
            previous_missing=initial.missing,
            previous_needs_review=initial.needs_review,
            previous_contradictions=initial.contradictions,
        ),
        reply_extractor_fn=fake_reply,
    )

    assert all(flag.resolved for flag in updated.contradictions)
    assert any(c.evidence_source == "reply" and "Five separate pages" in c.summary for c in updated.confirmed)
    assert updated.unclear == []


def test_unverified_requirements_never_enter_confirmed_brief_or_checklist():
    text = "Build a website for my shop."

    def fake_hallucinating_extractor(req: str, ptype: ProjectType) -> CandidateExtractionResponse:
        return CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.DELIVERABLE,
                    summary="Shop website",
                    proposed_status="confirmed",
                    quote="website for my shop",
                ),
                CandidateItem(
                    category=RequirementCategory.FEATURE,
                    checklist_key="features",
                    summary="AI chatbot integration",
                    proposed_status="confirmed",
                    quote="24/7 AI chatbot",  # Not in text!
                ),
                CandidateItem(
                    category=RequirementCategory.BUDGET,
                    checklist_key="budget",
                    summary="Budget $5000",
                    proposed_status="confirmed",
                    quote="$5000",  # Not in text!
                ),
            ]
        )

    result = run_analysis_pipeline(text, ProjectType.WEBSITE, extractor_fn=fake_hallucinating_extractor)
    assert len(result.needs_review) == 2
    assert [c.summary for c in result.confirmed] == ["Shop website"]
    assert [d.label for d in result.deliverables_checklist] == ["Shop website"]
    brief_map = {f.key: f.value for f in result.brief_fields}
    assert brief_map["budget"] == "To be confirmed"
    assert brief_map["features"] == "To be confirmed"


def test_malformed_json_and_gemini_exceptions_never_fabricate(monkeypatch):
    class FakeModels:
        def __init__(self, output_text=None, exc=None):
            self.output_text = output_text
            self.exc = exc

        def generate_content(self, **kwargs):
            if self.exc:
                raise self.exc
            return SimpleNamespace(text=self.output_text)

    class FakeClient:
        def __init__(self, api_key, **kwargs):
            self.models = FakeModels(output_text="{bad json")

    monkeypatch.setattr("app.extractor.genai.Client", FakeClient)
    cfg = Settings(gemini_api_key="dummy-test-key", llm_timeout_seconds=5)

    try:
        _call_gemini_structured("hello", "sys", cfg)
        assert False, "Expected ExtractorError for malformed JSON"
    except ExtractorError as exc:
        assert exc.status_code == 502
        assert "invalid structured JSON" in exc.message

    class FailingClient:
        def __init__(self, api_key, **kwargs):
            self.models = FakeModels(exc=RuntimeError("Upstream Gemini 503"))

    monkeypatch.setattr("app.extractor.genai.Client", FailingClient)
    try:
        _call_gemini_structured("hello", "sys", cfg)
        assert False, "Expected ExtractorError for SDK error"
    except ExtractorError as exc:
        assert exc.status_code == 502
        assert "RuntimeError" in exc.message


def test_gemini_503_api_error_and_non_blocking_timeout(monkeypatch):
    class BusyModels:
        def generate_content(self, **kwargs):
            raise genai_errors.APIError(
                503,
                {"error": {"code": 503, "message": "Model overloaded", "status": "UNAVAILABLE"}},
            )

    class BusyClient:
        def __init__(self, api_key, **kwargs):
            self.models = BusyModels()

    monkeypatch.setattr("app.extractor.genai.Client", BusyClient)
    cfg = Settings(gemini_api_key="dummy-secret-key", llm_timeout_seconds=1)
    try:
        _call_gemini_structured("hello", "sys", cfg)
        assert False, "Expected ExtractorError for 503 APIError"
    except ExtractorError as exc:
        assert exc.status_code == 503
        assert "503 UNAVAILABLE" in exc.message
        assert "dummy-secret-key" not in exc.message

    class SlowModels:
        def generate_content(self, **kwargs):
            time.sleep(3.0)
            return SimpleNamespace(text="{}")

    class SlowClient:
        def __init__(self, api_key, **kwargs):
            self.models = SlowModels()

    monkeypatch.setattr("app.extractor.genai.Client", SlowClient)
    t0 = time.perf_counter()
    try:
        _call_gemini_structured("hello", "sys", cfg)
        assert False, "Expected timeout ExtractorError"
    except ExtractorError as exc:
        elapsed = time.perf_counter() - t0
        assert exc.status_code == 504
        # Must return promptly around 1s, NOT block 3s waiting for thread shutdown!
        assert elapsed < 2.0


def test_http_429_rate_limit_preserves_status_retry_after_and_no_auto_retry(monkeypatch):
    call_count = 0

    class RateLimitModels:
        def generate_content(self, **kwargs):
            nonlocal call_count
            call_count += 1
            fake_resp = SimpleNamespace(headers={"Retry-After": "42"})
            raise genai_errors.APIError(
                429,
                {
                    "error": {
                        "code": 429,
                        "message": "Rate limit exceeded per minute. Please retry in 41.2s.",
                        "status": "RESOURCE_EXHAUSTED",
                        "details": [
                            {
                                "@type": "type.googleapis.com/google.rpc.QuotaFailure",
                                "violations": [{"quotaId": "GenerateRequestsPerMinutePerProjectPerModel"}],
                            },
                            {
                                "@type": "type.googleapis.com/google.rpc.RetryInfo",
                                "retryDelay": "41.2s",
                            },
                        ],
                    }
                },
                response=fake_resp,
            )

    class RateLimitClient:
        def __init__(self, api_key, **kwargs):
            self.models = RateLimitModels()

    monkeypatch.setattr("app.extractor.genai.Client", RateLimitClient)
    monkeypatch.setattr(
        "app.provider_router.get_settings",
        lambda: Settings(gemini_api_key="super-secret-do-not-leak", enable_groq_fallback=False),
    )
    monkeypatch.setattr(
        "app.extractor.get_settings",
        lambda: Settings(gemini_api_key="super-secret-do-not-leak", enable_groq_fallback=False),
    )

    client = TestClient(app)
    res = client.post(
        "/api/analyze",
        json={"request_text": "Build a bakery website.", "project_type": "website"},
    )
    assert res.status_code == 429
    assert res.headers.get("Retry-After") == "42"
    detail = res.json()["detail"]
    assert "Temporary Gemini API rate limit" in detail
    assert "42 seconds" in detail
    assert "super-secret-do-not-leak" not in detail
    assert call_count == 1  # Zero automatic retries!


def test_http_429_quota_exhausted_vs_ambiguous(monkeypatch):
    class QuotaExhaustedModels:
        def generate_content(self, **kwargs):
            raise genai_errors.APIError(
                429,
                {
                    "error": {
                        "code": 429,
                        "message": "You exceeded your current quota, limit: 0.",
                        "status": "RESOURCE_EXHAUSTED",
                        "details": [
                            {
                                "@type": "type.googleapis.com/google.rpc.QuotaFailure",
                                "violations": [{"quotaId": "GenerateRequestsPerDayPerProjectPerModel"}],
                            }
                        ],
                    }
                },
            )

    class QuotaClient:
        def __init__(self, api_key, **kwargs):
            self.models = QuotaExhaustedModels()

    monkeypatch.setattr("app.extractor.genai.Client", QuotaClient)
    cfg = Settings(gemini_api_key="secret-xyz")
    try:
        _call_gemini_structured("hello", "sys", cfg)
        assert False, "Expected 429 ExtractorError"
    except ExtractorError as exc:
        assert exc.status_code == 429
        assert "quota exhausted" in exc.message.lower()
        assert "secret-xyz" not in exc.message

    class Ambiguous429Models:
        def generate_content(self, **kwargs):
            raise genai_errors.APIError(
                429,
                {"error": {"code": 429, "message": "Resource exhausted", "status": "RESOURCE_EXHAUSTED"}},
            )

    class AmbiguousClient:
        def __init__(self, api_key, **kwargs):
            self.models = Ambiguous429Models()

    monkeypatch.setattr("app.extractor.genai.Client", AmbiguousClient)
    try:
        _call_gemini_structured("hello", "sys", cfg)
        assert False, "Expected ambiguous 429 ExtractorError"
    except ExtractorError as exc:
        assert exc.status_code == 429
        assert "rate limit or quota reached" in exc.message.lower()
        assert "secret-xyz" not in exc.message
