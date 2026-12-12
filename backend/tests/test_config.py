"""Tests ensuring backend/.env resolves reliably regardless of working directory."""

from pathlib import Path

from app.config import BACKEND_DIR, ENV_FILE_PATH, Settings, get_settings


def test_env_file_path_resolves_to_backend_dir():
    assert ENV_FILE_PATH.is_absolute()
    assert ENV_FILE_PATH == BACKEND_DIR / ".env"
    assert ENV_FILE_PATH.parent.name == "backend"


def test_settings_loads_from_backend_env_regardless_of_cwd(monkeypatch, tmp_path):
    # Simulate launching uvicorn from an unrelated directory without a local .env
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.chdir(tmp_path)
    get_settings.cache_clear()

    loaded = get_settings()
    assert Path(Settings.model_config["env_file"]) == ENV_FILE_PATH
    if ENV_FILE_PATH.exists():
        assert bool(loaded.gemini_api_key.strip())
    get_settings.cache_clear()


def test_default_timeout_and_sdk_http_options(monkeypatch, tmp_path):
    # Verify default timeout is 60s when no env override is present
    empty_env = tmp_path / "empty.env"
    empty_env.write_text("", encoding="utf-8")
    monkeypatch.delenv("LLM_TIMEOUT_SECONDS", raising=False)
    s = Settings(_env_file=empty_env, gemini_api_key="dummy")
    assert s.llm_timeout_seconds == 60

    captured = {}

    class InspectModels:
        def generate_content(self, **kwargs):
            from types import SimpleNamespace
            return SimpleNamespace(text='{"items":[],"contradictions":[]}')

    class InspectClient:
        def __init__(self, api_key, http_options=None, **kwargs):
            captured["http_options"] = http_options
            self.models = InspectModels()

    monkeypatch.setattr("app.extractor.genai.Client", InspectClient)
    from app.extractor import _call_gemini_structured

    _call_gemini_structured("hello", "sys", s)
    assert captured["http_options"].timeout == 60000
    assert captured["http_options"].retry_options.attempts == 1
