"""Provider router: Gemini primary with opt-in, failure-only Groq backup.

Note on cooldown scope: The in-memory Groq 429 cooldown state is per backend
process (no database or shared cache is used in BriefReady).
"""

import logging
import math
import threading
import time
from typing import Callable, Optional

from app.config import Settings, get_settings
from app.extractor import (
    ExtractorAuthError,
    ExtractorConfigError,
    ExtractorError,
    extract_candidates,
    extract_reply_candidates,
)
from app.groq_extractor import extract_candidates_groq, extract_reply_candidates_groq
from app.schemas import CandidateExtractionResponse, ProjectType

logger = logging.getLogger(__name__)

_RECOVERABLE_UPSTREAM_STATUSES = frozenset({429, 502, 503, 504})
_MIN_GROQ_RESERVE_SECONDS = 22
_MIN_VIABLE_GROQ_BUDGET_SECONDS = 3
DEFAULT_GROQ_COOLDOWN_SECONDS = 60
MIN_GROQ_COOLDOWN_SECONDS = 1
MAX_GROQ_COOLDOWN_SECONDS = 120

_COOLDOWN_LOCK = threading.Lock()
_groq_cooldown_until: float = 0.0


def reset_groq_cooldown() -> None:
    """Clear the per-process Groq 429 cooldown (intended for unit tests)."""
    global _groq_cooldown_until
    with _COOLDOWN_LOCK:
        _groq_cooldown_until = 0.0


def get_remaining_groq_cooldown_seconds() -> int:
    """Return remaining seconds in the per-process Groq 429 cooldown, or 0 if clear."""
    with _COOLDOWN_LOCK:
        remaining = _groq_cooldown_until - time.monotonic()
    return max(0, math.ceil(remaining)) if remaining > 0 else 0


def _activate_groq_cooldown(retry_after_seconds: Optional[int]) -> int:
    """Set bounded per-process Groq 429 cooldown and return the bounded duration."""
    global _groq_cooldown_until
    raw = retry_after_seconds if retry_after_seconds is not None else DEFAULT_GROQ_COOLDOWN_SECONDS
    bounded = max(MIN_GROQ_COOLDOWN_SECONDS, min(int(raw), MAX_GROQ_COOLDOWN_SECONDS))
    with _COOLDOWN_LOCK:
        _groq_cooldown_until = time.monotonic() + bounded
    return bounded


def _is_groq_enabled(settings: Settings) -> bool:
    key = (settings.groq_api_key or "").strip()
    return bool(settings.enable_groq_fallback) and bool(key) and key != "your_groq_api_key_here"


def _combine_provider_errors(
    gemini_err: ExtractorError,
    groq_err: ExtractorError,
) -> ExtractorError:
    """Build a safe combined error when both providers fail without leaking internal provider details."""
    if groq_err.status_code == 429:
        wait_sec = groq_err.retry_after_seconds or DEFAULT_GROQ_COOLDOWN_SECONDS
        return ExtractorError(
            f"Both primary and backup AI providers are currently rate-limited or out of quota. "
            f"Please wait {wait_sec} seconds before retrying, or explore Demo Mode sample data.",
            status_code=429,
            retry_after_seconds=wait_sec,
        )

    combined_status = 504 if (gemini_err.status_code == 504 and groq_err.status_code == 504) else 503
    return ExtractorError(
        "Live AI analysis is currently unavailable because both primary and backup providers could not complete the request. "
        "Please try again shortly, or explore Demo Mode sample data.",
        status_code=combined_status,
        retry_after_seconds=gemini_err.retry_after_seconds,
    )


def _run_with_optional_fallback(
    *,
    settings: Settings,
    primary_fn: Callable[[Settings], CandidateExtractionResponse],
    backup_fn: Callable[[Settings], CandidateExtractionResponse],
) -> CandidateExtractionResponse:
    """
    Execute Gemini primary extraction first, enforcing an overall backend request
    deadline and falling back to Groq only on recoverable upstream Gemini errors.
    """
    deadline = time.monotonic() + max(5, settings.overall_request_deadline_seconds)
    groq_enabled = _is_groq_enabled(settings)

    if groq_enabled:
        reserve = _MIN_GROQ_RESERVE_SECONDS if settings.overall_request_deadline_seconds >= (_MIN_GROQ_RESERVE_SECONDS + 8) else 0
        gemini_budget = min(
            settings.llm_timeout_seconds,
            max(1, settings.overall_request_deadline_seconds - reserve),
        )
    else:
        gemini_budget = min(settings.llm_timeout_seconds, settings.overall_request_deadline_seconds)

    gemini_cfg = settings.model_copy(update={"llm_timeout_seconds": gemini_budget})

    try:
        return primary_fn(gemini_cfg)
    except (ExtractorConfigError, ExtractorAuthError):
        # Never mask missing configuration or bad API keys via silent fallback.
        raise
    except ExtractorError as gemini_err:
        if gemini_err.status_code not in _RECOVERABLE_UPSTREAM_STATUSES:
            raise
        if not groq_enabled:
            raise

        cooldown_left = get_remaining_groq_cooldown_seconds()
        if cooldown_left > 0:
            logger.warning(
                "Gemini failed (status=%s); skipping Groq backup during %ss cooldown.",
                gemini_err.status_code,
                cooldown_left,
            )
            return_err = ExtractorError(
                f"Live AI analysis is temporarily unavailable and the backup provider is in a {cooldown_left}-second rate-limit cooldown. "
                f"Please wait {cooldown_left} seconds before retrying, or explore Demo Mode sample data.",
                status_code=429,
                retry_after_seconds=cooldown_left,
            )
            raise return_err from gemini_err

        remaining_budget = math.floor(deadline - time.monotonic())
        if remaining_budget < _MIN_VIABLE_GROQ_BUDGET_SECONDS:
            logger.warning(
                "Gemini failed (status=%s); insufficient time (%ss) before overall deadline for Groq backup.",
                gemini_err.status_code,
                remaining_budget,
            )
            raise ExtractorError(
                f"Primary AI provider failed (HTTP {gemini_err.status_code}) and the overall request deadline was reached before backup could run. Please try again.",
                status_code=504,
            ) from gemini_err

        logger.warning(
            "Gemini failed with recoverable status=%s; attempting Groq backup (budget=%ss).",
            gemini_err.status_code,
            remaining_budget,
        )
        groq_cfg = settings.model_copy(
            update={"llm_timeout_seconds": min(settings.llm_timeout_seconds, remaining_budget)}
        )

        try:
            return backup_fn(groq_cfg)
        except (ExtractorConfigError, ExtractorAuthError) as groq_auth_or_cfg:
            logger.warning(
                "Groq backup failed with non-recoverable status=%s.",
                groq_auth_or_cfg.status_code,
            )
            raise _combine_provider_errors(gemini_err, groq_auth_or_cfg) from groq_auth_or_cfg
        except ExtractorError as groq_err:
            if groq_err.status_code == 429:
                bounded = _activate_groq_cooldown(groq_err.retry_after_seconds)
                groq_err = ExtractorError(
                    groq_err.message,
                    status_code=429,
                    retry_after_seconds=bounded,
                )
            logger.warning("Groq backup failed with status=%s.", groq_err.status_code)
            raise _combine_provider_errors(gemini_err, groq_err) from groq_err


def extract_candidates_with_fallback(
    request_text: str,
    project_type: ProjectType,
    settings: Settings | None = None,
) -> CandidateExtractionResponse:
    """Initial analysis router: Gemini primary, optional Groq backup."""
    cfg = settings or get_settings()
    return _run_with_optional_fallback(
        settings=cfg,
        primary_fn=lambda c: extract_candidates(request_text, project_type, settings=c),
        backup_fn=lambda c: extract_candidates_groq(request_text, project_type, settings=c),
    )


def extract_reply_candidates_with_fallback(
    original_request: str,
    client_reply: str,
    open_topics: list[str],
    project_type: ProjectType,
    settings: Settings | None = None,
) -> CandidateExtractionResponse:
    """Client Reply Loop router: Gemini primary, optional Groq backup."""
    cfg = settings or get_settings()
    return _run_with_optional_fallback(
        settings=cfg,
        primary_fn=lambda c: extract_reply_candidates(
            original_request, client_reply, open_topics, project_type, settings=c
        ),
        backup_fn=lambda c: extract_reply_candidates_groq(
            original_request, client_reply, open_topics, project_type, settings=c
        ),
    )
