"""FastAPI application entrypoint for BriefReady (stateless, no database, no request logging)."""

import time
from collections import defaultdict, deque

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.extractor import ExtractorError
from app.pipeline import run_analysis_pipeline
from app.reply_processor import run_reply_pipeline
from app.schemas import AnalyzeRequest, AnalyzeResponse, ReplyRequest, ReplyResponse

settings = get_settings()

app = FastAPI(
    title="BriefReady API",
    version="1.0.0",
    description="Evidence-based project request analyzer and brief generator.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
    expose_headers=["Retry-After"],
)

# Lightweight in-memory per-IP rate limiter (no request contents stored)
_RATE_BUCKETS: dict[str, deque[float]] = defaultdict(deque)


def _enforce_rate_limit(request: Request) -> None:
    client_ip = request.client.host if request.client else "unknown"
    now = time.monotonic()
    window_start = now - 60.0
    bucket = _RATE_BUCKETS[client_ip]
    while bucket and bucket[0] < window_start:
        bucket.popleft()
    if len(bucket) >= settings.rate_limit_per_minute:
        raise HTTPException(
            status_code=429,
            detail="Local API rate limit exceeded. Please wait 60 seconds before analyzing another request.",
            headers={"Retry-After": "60"},
        )
    bucket.append(now)


def _validate_text_length(text: str, field_name: str) -> str:
    stripped = text.strip()
    if len(stripped) < settings.min_request_chars:
        raise HTTPException(
            status_code=400,
            detail=f"{field_name} is too short. Please paste at least {settings.min_request_chars} characters.",
        )
    if len(text) > settings.max_request_chars:
        raise HTTPException(
            status_code=400,
            detail=f"{field_name} exceeds the {settings.max_request_chars}-character limit.",
        )
    return text


@app.get("/health")
def health_check() -> dict[str, str]:
    """Lightweight health check endpoint for Render wake-up and uptime monitoring."""
    return {"status": "ok", "service": "briefready-api"}


@app.post("/api/analyze", response_model=AnalyzeResponse)
def analyze_request(payload: AnalyzeRequest, request: Request) -> AnalyzeResponse:
    """Run the 8-stage evidence-verified analysis pipeline on one pasted request."""
    _enforce_rate_limit(request)
    _validate_text_length(payload.request_text, "Project request")

    try:
        return run_analysis_pipeline(
            request_text=payload.request_text,
            project_type=payload.project_type,
        )
    except ExtractorError as exc:
        headers = (
            {"Retry-After": str(exc.retry_after_seconds)}
            if exc.retry_after_seconds is not None
            else None
        )
        raise HTTPException(
            status_code=exc.status_code, detail=exc.message, headers=headers
        ) from exc


@app.post("/api/reply", response_model=ReplyResponse)
def process_client_reply(payload: ReplyRequest, request: Request) -> ReplyResponse:
    """Stateless Client Reply Loop: verify new evidence and update unresolved items."""
    _enforce_rate_limit(request)
    _validate_text_length(payload.original_request, "Original request")
    _validate_text_length(payload.client_reply, "Client reply")

    try:
        return run_reply_pipeline(payload=payload)
    except ExtractorError as exc:
        headers = (
            {"Retry-After": str(exc.retry_after_seconds)}
            if exc.retry_after_seconds is not None
            else None
        )
        raise HTTPException(
            status_code=exc.status_code, detail=exc.message, headers=headers
        ) from exc
