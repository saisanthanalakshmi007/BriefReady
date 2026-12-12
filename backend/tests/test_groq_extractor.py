"""Unit and mocked error-handling tests for the experimental Groq backup extractor."""

import json
from types import SimpleNamespace

import httpx
from groq import APIStatusError, APITimeoutError

from app.config import Settings
from app.extractor import ExtractorConfigError, ExtractorError
from app.groq_extractor import (
    _call_groq_structured,
    extract_candidates_groq,
    sanitize_candidate_checklist_keys,
)
from app.schemas import (
    CandidateExtractionResponse,
    CandidateItem,
    ProjectType,
    RequirementCategory,
)


def test_sanitize_checklist_keys_rejects_invented_and_cross_project_keys():
    raw = CandidateExtractionResponse(
        items=[
            CandidateItem(
                category=RequirementCategory.FEATURE,
                checklist_key="pages",
                summary="Home and Menu pages",
                proposed_status="confirmed",
                quote="Home and Menu",
            ),
            CandidateItem(
                category=RequirementCategory.FEATURE,
                checklist_key="platforms",  # Mobile App key, invalid for Website!
                summary="Should not keep cross-project key",
                proposed_status="confirmed",
                quote="Home",
            ),
            CandidateItem(
                category=RequirementCategory.CONTEXT,
                checklist_key="invented_seo_key",  # Invented key!
                summary="Invented key test",
                proposed_status="confirmed",
                quote="bakery",
            ),
        ]
    )

    cleaned = sanitize_candidate_checklist_keys(raw, ProjectType.WEBSITE)
    assert [i.checklist_key for i in cleaned.items] == ["pages", None, None]


def test_groq_config_and_single_attempt_reasoning_low(monkeypatch):
    captured = {}

    class FakeCompletions:
        def create(self, **kwargs):
            captured["create_kwargs"] = kwargs
            payload = {
                "project_summary": None,
                "items": [
                    {
                        "category": "deliverable",
                        "checklist_key": "invented_key",
                        "summary": "Website",
                        "proposed_status": "confirmed",
                        "quote": "website",
                        "reason": "Explicitly requested",
                        "is_exclusion": False,
                        "clarification_question": None,
                    }
                ],
                "contradictions": [],
            }
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(payload)))]
            )

    class FakeGroqClient:
        def __init__(self, api_key, max_retries=None, **kwargs):
            captured["max_retries"] = max_retries
            self.chat = SimpleNamespace(completions=FakeCompletions())

    monkeypatch.setattr("app.groq_extractor.Groq", FakeGroqClient)
    cfg = Settings(groq_api_key="dummy-groq-key", groq_model="openai/gpt-oss-20b")
    res = extract_candidates_groq("Build a website", ProjectType.WEBSITE, settings=cfg)

    assert captured["max_retries"] == 0
    assert captured["create_kwargs"]["reasoning_effort"] == "low"
    assert captured["create_kwargs"]["response_format"]["json_schema"]["strict"] is True
    # Invented checklist key must be stripped before reaching pipeline
    assert res.items[0].checklist_key is None


def test_groq_mocked_429_500_timeout_and_missing_key(monkeypatch):
    # 1. Missing key -> 503
    try:
        _call_groq_structured("hi", "sys", ProjectType.WEBSITE, Settings(groq_api_key=""))
        assert False, "Expected ExtractorConfigError"
    except ExtractorConfigError as exc:
        assert exc.status_code == 503

    req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
    cfg = Settings(groq_api_key="secret-groq-key-123", llm_timeout_seconds=10)

    # 2. Mocked 429 with ms retry hint & no Retry-After header -> single call, retry_after=1s, key redacted
    calls = {"count": 0}

    class Mock429Completions:
        def create(self, **kwargs):
            calls["count"] += 1
            resp = httpx.Response(429, request=req)
            raise APIStatusError(
                "Rate limit reached on TPM: Limit 8000. Please try again in 832.5ms. secret-groq-key-123",
                response=resp,
                body={"error": {"message": "Rate limit reached. Please try again in 832.5ms."}},
            )

    class Mock429Client:
        def __init__(self, **kwargs):
            self.chat = SimpleNamespace(completions=Mock429Completions())

    monkeypatch.setattr("app.groq_extractor.Groq", Mock429Client)
    try:
        _call_groq_structured("hi", "sys", ProjectType.WEBSITE, cfg)
        assert False, "Expected 429 ExtractorError"
    except ExtractorError as exc:
        assert exc.status_code == 429
        assert exc.retry_after_seconds == 1
        assert "Temporary Groq API rate/TPM limit" in exc.message
        assert "secret-groq-key-123" not in exc.message
        assert calls["count"] == 1

    # 3. Mocked 500 -> 502 error without fabricating
    class Mock500Completions:
        def create(self, **kwargs):
            resp = httpx.Response(500, request=req)
            raise APIStatusError("Internal server error", response=resp, body={"error": {"message": "Server error"}})

    class Mock500Client:
        def __init__(self, **kwargs):
            self.chat = SimpleNamespace(completions=Mock500Completions())

    monkeypatch.setattr("app.groq_extractor.Groq", Mock500Client)
    try:
        _call_groq_structured("hi", "sys", ProjectType.WEBSITE, cfg)
        assert False, "Expected 502 ExtractorError"
    except ExtractorError as exc:
        assert exc.status_code == 502
        assert "HTTP 500" in exc.message

    # 4. Mocked timeout -> 504 error
    class MockTimeoutCompletions:
        def create(self, **kwargs):
            raise APITimeoutError(request=req)

    class MockTimeoutClient:
        def __init__(self, **kwargs):
            self.chat = SimpleNamespace(completions=MockTimeoutCompletions())

    monkeypatch.setattr("app.groq_extractor.Groq", MockTimeoutClient)
    try:
        _call_groq_structured("hi", "sys", ProjectType.WEBSITE, cfg)
        assert False, "Expected 504 ExtractorError"
    except ExtractorError as exc:
        assert exc.status_code == 504
