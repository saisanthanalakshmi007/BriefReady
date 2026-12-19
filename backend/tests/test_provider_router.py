"""Automated tests for Gemini-primary + opt-in Groq backup provider routing."""

import logging
import time
from fastapi.testclient import TestClient

from app.config import Settings
from app.extractor import ExtractorAuthError, ExtractorConfigError, ExtractorError
from app.main import _RATE_BUCKETS, app
from app.provider_router import (
    DEFAULT_GROQ_COOLDOWN_SECONDS,
    MAX_GROQ_COOLDOWN_SECONDS,
    extract_candidates_with_fallback,
    extract_reply_candidates_with_fallback,
    get_remaining_groq_cooldown_seconds,
    reset_groq_cooldown,
)
from app.schemas import (
    CandidateExtractionResponse,
    CandidateItem,
    ProjectType,
    RequirementCategory,
)


def _sample_extraction(quote: str = "website") -> CandidateExtractionResponse:
    return CandidateExtractionResponse(
        items=[
            CandidateItem(
                category=RequirementCategory.DELIVERABLE,
                summary="Website",
                proposed_status="confirmed",
                quote=quote,
            )
        ]
    )


def test_defaults_keep_groq_fallback_disabled_and_deadline_under_75s():
    s = Settings(gemini_api_key="g", groq_api_key="q", _env_file=None)
    assert s.enable_groq_fallback is False
    assert s.overall_request_deadline_seconds == 68
    assert s.overall_request_deadline_seconds < 75


def test_fallback_disabled_by_default_preserves_gemini_error(monkeypatch):
    reset_groq_cooldown()
    groq_called = {"count": 0}

    def fail_gemini(*args, **kwargs):
        raise ExtractorError("Gemini busy", status_code=503)

    def track_groq(*args, **kwargs):
        groq_called["count"] += 1
        return _sample_extraction()

    monkeypatch.setattr("app.provider_router.extract_candidates", fail_gemini)
    monkeypatch.setattr("app.provider_router.extract_candidates_groq", track_groq)

    cfg = Settings(gemini_api_key="g", groq_api_key="q", enable_groq_fallback=False)
    try:
        extract_candidates_with_fallback("Build a website", ProjectType.WEBSITE, settings=cfg)
        assert False, "Expected Gemini 503 error"
    except ExtractorError as exc:
        assert exc.status_code == 503
        assert groq_called["count"] == 0


def test_non_recoverable_errors_never_trigger_fallback(monkeypatch):
    reset_groq_cooldown()
    groq_called = {"count": 0}

    def track_groq(*args, **kwargs):
        groq_called["count"] += 1
        return _sample_extraction()

    monkeypatch.setattr("app.provider_router.extract_candidates_groq", track_groq)
    cfg = Settings(gemini_api_key="g", groq_api_key="q", enable_groq_fallback=True)

    for exc in (
        ExtractorConfigError("Missing key"),
        ExtractorAuthError("Invalid Gemini API key"),
        KeyError("unexpected bug"),
    ):
        monkeypatch.setattr("app.provider_router.extract_candidates", lambda *a, e=exc, **kw: (_ for _ in ()).throw(e))
        try:
            extract_candidates_with_fallback("Build a website", ProjectType.WEBSITE, settings=cfg)
            assert False, f"Expected {type(exc).__name__}"
        except type(exc):
            pass

    assert groq_called["count"] == 0


def test_app_level_429_rate_limit_does_not_trigger_groq_fallback(monkeypatch):
    reset_groq_cooldown()
    groq_called = {"count": 0}

    def track_groq(*args, **kwargs):
        groq_called["count"] += 1
        return _sample_extraction()

    monkeypatch.setattr("app.provider_router.extract_candidates_groq", track_groq)
    monkeypatch.setattr(
        "app.provider_router.get_settings",
        lambda: Settings(gemini_api_key="g", groq_api_key="q", enable_groq_fallback=True),
    )

    # Simulate exhausted app-level rate limit bucket for TestClient host
    _RATE_BUCKETS.clear()
    now = time.monotonic()
    for _ in range(30):
        _RATE_BUCKETS["testclient"].append(now)

    try:
        client = TestClient(app)
        res = client.post(
            "/api/analyze",
            json={"request_text": "Build a modern bakery website.", "project_type": "website"},
        )
        assert res.status_code == 429
        assert "Local API rate limit exceeded" in res.json()["detail"]
        assert groq_called["count"] == 0
    finally:
        _RATE_BUCKETS.clear()


def test_recoverable_gemini_error_uses_groq_and_runs_full_verifier_for_analyze_and_reply(monkeypatch, caplog):
    reset_groq_cooldown()
    caplog.set_level(logging.WARNING)

    def fail_gemini_503(*args, **kwargs):
        raise ExtractorError("Gemini 503", status_code=503)

    def groq_with_hallucination(*args, **kwargs):
        return CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.DELIVERABLE,
                    summary="Website",
                    proposed_status="confirmed",
                    quote="website",
                ),
                CandidateItem(
                    category=RequirementCategory.BUDGET,
                    checklist_key="budget",
                    summary="Invented $999 budget",
                    proposed_status="confirmed",
                    quote="$999",  # Not in user text -> must go to Needs Review!
                ),
            ]
        )

    def groq_reply(*args, **kwargs):
        return CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.DATE,
                    checklist_key="deadline",
                    summary="Launch by 15 February",
                    proposed_status="confirmed",
                    quote="Launch by 15 February",
                )
            ]
        )

    monkeypatch.setattr("app.provider_router.extract_candidates", fail_gemini_503)
    monkeypatch.setattr("app.provider_router.extract_candidates_groq", groq_with_hallucination)
    monkeypatch.setattr("app.provider_router.extract_reply_candidates", fail_gemini_503)
    monkeypatch.setattr("app.provider_router.extract_reply_candidates_groq", groq_reply)
    monkeypatch.setattr(
        "app.provider_router.get_settings",
        lambda: Settings(
            gemini_api_key="secret-gemini-999",
            groq_api_key="secret-groq-888",
            enable_groq_fallback=True,
        ),
    )

    client = TestClient(app)
    secret_user_text = "Build a website for Confidential Bakery Owner Name."
    analyze_res = client.post(
        "/api/analyze",
        json={"request_text": secret_user_text, "project_type": "website"},
    )
    assert analyze_res.status_code == 200
    body = analyze_res.json()
    # Verified quote enters Confirmed; unverified '$999' goes to Needs Review!
    assert [c["summary"] for c in body["confirmed"]] == ["Website"]
    assert [n["quote"] for n in body["needs_review"]] == ["$999"]
    assert all(f["value"] == "To be confirmed" for f in body["brief_fields"] if f["key"] == "budget")

    # Client Reply Loop fallback
    reply_res = client.post(
        "/api/reply",
        json={
            "original_request": body["original_request"],
            "project_type": "website",
            "client_reply": "Launch by 15 February.",
            "previous_confirmed": body["confirmed"],
            "previous_unclear": body["unclear"],
            "previous_missing": body["missing"],
            "previous_needs_review": body["needs_review"],
            "previous_contradictions": body["contradictions"],
        },
    )
    assert reply_res.status_code == 200
    rbody = reply_res.json()
    assert rbody["resolved_count"] >= 1
    assert any(c["evidence_source"] == "reply" for c in rbody["confirmed"])

    # Verify privacy: neither API keys nor user request text appear in logs
    logs = caplog.text
    assert "secret-gemini-999" not in logs
    assert "secret-groq-888" not in logs
    assert "Confidential Bakery Owner Name" not in logs


def test_groq_429_bounded_cooldown_and_default_60s(monkeypatch):
    reset_groq_cooldown()

    def fail_gemini_429(*args, **kwargs):
        raise ExtractorError("Gemini 429", status_code=429, retry_after_seconds=30)

    groq_calls = {"count": 0}

    def fail_groq_429_no_header(*args, **kwargs):
        groq_calls["count"] += 1
        raise ExtractorError("Groq 429", status_code=429, retry_after_seconds=None)

    monkeypatch.setattr("app.provider_router.extract_candidates", fail_gemini_429)
    monkeypatch.setattr("app.provider_router.extract_candidates_groq", fail_groq_429_no_header)
    cfg = Settings(gemini_api_key="g", groq_api_key="q", enable_groq_fallback=True)

    # First call: Groq fails with 429 and no Retry-After -> bounded default 60s cooldown activates
    try:
        extract_candidates_with_fallback("Build a website", ProjectType.WEBSITE, settings=cfg)
        assert False
    except ExtractorError as exc:
        assert exc.status_code == 429
        assert exc.retry_after_seconds == DEFAULT_GROQ_COOLDOWN_SECONDS
    assert groq_calls["count"] == 1
    assert 1 <= get_remaining_groq_cooldown_seconds() <= DEFAULT_GROQ_COOLDOWN_SECONDS

    # Second call during active cooldown: Groq must NOT be called!
    try:
        extract_candidates_with_fallback("Build a website", ProjectType.WEBSITE, settings=cfg)
        assert False
    except ExtractorError as exc:
        assert exc.status_code == 429
        assert "cooldown" in exc.message.lower()
    assert groq_calls["count"] == 1

    # Verify upper bound cap (e.g., Retry-After=999 -> capped at MAX_GROQ_COOLDOWN_SECONDS=120)
    reset_groq_cooldown()

    def fail_groq_429_huge(*args, **kwargs):
        raise ExtractorError("Groq 429", status_code=429, retry_after_seconds=999)

    monkeypatch.setattr("app.provider_router.extract_candidates_groq", fail_groq_429_huge)
    try:
        extract_candidates_with_fallback("Build a website", ProjectType.WEBSITE, settings=cfg)
        assert False
    except ExtractorError as exc:
        assert exc.status_code == 429
        assert exc.retry_after_seconds == MAX_GROQ_COOLDOWN_SECONDS
    reset_groq_cooldown()


def test_overall_backend_deadline_prevents_overrun(monkeypatch):
    reset_groq_cooldown()
    groq_called = {"count": 0}

    def slow_gemini(req, pt, settings=None):
        time.sleep(3.2)
        raise ExtractorError("Gemini timeout", status_code=504)

    def track_groq(*args, **kwargs):
        groq_called["count"] += 1
        return _sample_extraction()

    monkeypatch.setattr("app.provider_router.extract_candidates", slow_gemini)
    monkeypatch.setattr("app.provider_router.extract_candidates_groq", track_groq)

    # Overall deadline 5s, Gemini takes 3.2s -> remaining 1.8s (<3s min viable budget), so Groq is skipped cleanly
    cfg = Settings(
        gemini_api_key="g",
        groq_api_key="q",
        enable_groq_fallback=True,
        overall_request_deadline_seconds=5,
        llm_timeout_seconds=60,
    )

    try:
        extract_candidates_with_fallback("Build a website", ProjectType.WEBSITE, settings=cfg)
        assert False
    except ExtractorError as exc:
        assert exc.status_code == 504
        assert groq_called["count"] == 0


def test_independent_timeout_budgets_give_groq_22s_reserve_on_reply(monkeypatch):
    reset_groq_cooldown()
    seen_budgets: dict[str, int] = {}

    def timeout_gemini_reply(orig, reply, topics, pt, settings=None):
        seen_budgets["gemini"] = settings.llm_timeout_seconds
        raise ExtractorError("Gemini 504 timeout", status_code=504)

    def ok_groq_reply(orig, reply, topics, pt, settings=None):
        seen_budgets["groq"] = settings.llm_timeout_seconds
        return CandidateExtractionResponse(
            items=[
                CandidateItem(
                    category=RequirementCategory.BUDGET,
                    checklist_key="budget",
                    summary="₹25,000 budget",
                    proposed_status="confirmed",
                    quote="₹25,000",
                )
            ]
        )

    monkeypatch.setattr("app.provider_router.extract_reply_candidates", timeout_gemini_reply)
    monkeypatch.setattr("app.provider_router.extract_reply_candidates_groq", ok_groq_reply)

    cfg = Settings(
        gemini_api_key="g",
        groq_api_key="q",
        enable_groq_fallback=True,
        llm_timeout_seconds=60,
        overall_request_deadline_seconds=68,
    )
    res = extract_reply_candidates_with_fallback(
        "Build a website.",
        "Our budget is ₹25,000.",
        ["budget"],
        ProjectType.WEBSITE,
        settings=cfg,
    )
    assert seen_budgets["gemini"] == 46
    assert seen_budgets["groq"] >= 21
    assert len(res.items) == 1
