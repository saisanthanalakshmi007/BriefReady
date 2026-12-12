"""Automated tests for Demo Mode sample data integrity and both-provider failure safety."""

import json
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.config import Settings
from app.extractor import ExtractorAuthError, ExtractorConfigError, ExtractorError
from app.main import _RATE_BUCKETS, app
from app.provider_router import reset_groq_cooldown
from app.schemas import (
    AnalyzeResponse,
    CandidateExtractionResponse,
    CandidateItem,
    ProjectType,
    RequirementCategory,
)

DEMO_SAMPLES_PATH = (
    Path(__file__).resolve().parent.parent.parent / "frontend" / "src" / "data" / "demoSamples.json"
)


def test_demo_samples_cover_three_required_types_and_valid_evidence_spans():
    assert DEMO_SAMPLES_PATH.exists(), "frontend/src/data/demoSamples.json must exist"
    samples = json.loads(DEMO_SAMPLES_PATH.read_text(encoding="utf-8"))
    assert len(samples) >= 3

    project_types = {s["projectType"] for s in samples}
    assert {"website", "mobile_app", "design_project"} <= project_types

    for sample in samples:
        parsed = AnalyzeResponse.model_validate(sample["analysis"])
        assert parsed.original_request == sample["requestText"]
        assert len(parsed.confirmed) >= 1
        assert len(parsed.unclear) >= 1
        assert len(parsed.missing) >= 1
        assert len(parsed.deliverables_checklist) >= 1
        assert len(parsed.client_questions) >= 1

        # Every Confirmed & Unclear quote must match its exact character span in original_request
        for item in parsed.confirmed + parsed.unclear:
            assert item.quote is not None and item.span is not None
            assert (
                parsed.original_request[item.span.start : item.span.end] == item.quote
            )


def test_both_provider_failure_hides_keys_and_raw_provider_details():
    reset_groq_cooldown()
    cfg = Settings(
        gemini_api_key="gemini-secret-xyz",
        groq_api_key="groq-secret-abc",
        enable_groq_fallback=True,
    )

    def fail_gemini(*args, **kwargs):
        raise ExtractorError("Gemini 503", status_code=503)

    def fail_groq(*args, **kwargs):
        raise ExtractorError(
            "Backup AI provider error (HTTP 502). Upstream service could not complete extraction.",
            status_code=502,
        )

    client = TestClient(app)
    with patch("app.provider_router.get_settings", return_value=cfg), \
         patch("app.provider_router.extract_candidates", side_effect=fail_gemini), \
         patch("app.provider_router.extract_candidates_groq", side_effect=fail_groq):
        res = client.post(
            "/api/analyze",
            json={"request_text": "Build a modern bakery website.", "project_type": "website"},
        )

    assert res.status_code == 503
    payload = res.json()
    assert "brief_fields" not in payload
    detail = payload["detail"]
    assert "gemini-secret-xyz" not in detail
    assert "groq-secret-abc" not in detail
    assert "org_" not in detail
    assert "console.groq.com" not in detail
    assert "Demo Mode" in detail


def test_failure_matrix_auth_config_rate_limit_invalid_input_and_fallback():
    reset_groq_cooldown()
    _RATE_BUCKETS.clear()
    client = TestClient(app)

    # 1. Invalid user input -> 400, zero provider calls
    called = {"gemini": 0, "groq": 0}

    def count_gemini(*args, **kwargs):
        called["gemini"] += 1
        return CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.DELIVERABLE,
                    summary="Website",
                    proposed_status="confirmed",
                    quote="website",
                )
            ]
        )

    def count_groq(*args, **kwargs):
        called["groq"] += 1
        return count_gemini()

    cfg_on = Settings(gemini_api_key="g-secret", groq_api_key="q-secret", enable_groq_fallback=True)
    with patch("app.provider_router.get_settings", return_value=cfg_on), \
         patch("app.provider_router.extract_candidates", side_effect=count_gemini), \
         patch("app.provider_router.extract_candidates_groq", side_effect=count_groq):
        bad_res = client.post("/api/analyze", json={"request_text": "hi", "project_type": "website"})
        assert bad_res.status_code == 400
        assert called == {"gemini": 0, "groq": 0}

        # 2. Gemini succeeds -> Groq never called
        ok_res = client.post(
            "/api/analyze",
            json={"request_text": "Build a website for my shop.", "project_type": "website"},
        )
        assert ok_res.status_code == 200
        assert called == {"gemini": 1, "groq": 0}

    # 3. Missing API key & Invalid API key (401/403) -> never fall back to Groq
    called = {"gemini": 0, "groq": 0}
    for err in (ExtractorConfigError("Missing key"), ExtractorAuthError("Invalid key")):
        with patch("app.provider_router.get_settings", return_value=cfg_on), \
             patch("app.provider_router.extract_candidates", side_effect=err), \
             patch("app.provider_router.extract_candidates_groq", side_effect=count_groq):
            res = client.post(
                "/api/analyze",
                json={"request_text": "Build a website for my shop.", "project_type": "website"},
            )
            assert res.status_code in (502, 503)
            assert called["groq"] == 0

    # 4. Gemini 503 + Groq 429 -> 429 with Retry-After, no secrets leaked
    def fail_g_503(*args, **kwargs):
        raise ExtractorError("Gemini 503", status_code=503)

    def fail_q_429(*args, **kwargs):
        raise ExtractorError("Groq 429", status_code=429, retry_after_seconds=25)

    with patch("app.provider_router.get_settings", return_value=cfg_on), \
         patch("app.provider_router.extract_candidates", side_effect=fail_g_503), \
         patch("app.provider_router.extract_candidates_groq", side_effect=fail_q_429):
        res_429 = client.post(
            "/api/analyze",
            json={"request_text": "Build a website for my shop.", "project_type": "website"},
        )
        assert res_429.status_code == 429
        assert res_429.headers.get("Retry-After") == "25"
        assert "g-secret" not in res_429.json()["detail"]
        assert "q-secret" not in res_429.json()["detail"]
    reset_groq_cooldown()
