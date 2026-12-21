"""Analysis and recalculation endpoints."""

from __future__ import annotations

import logging
from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.config import Settings, get_settings
from app.core.scoring import calculate_readiness, count_requirements
from app.core.security import InMemoryRateLimiter
from app.schemas.request import AnalyzeRequest, RecalculateRequest
from app.schemas.response import AnalysisResponse, RecalculateResponse
from app.services.analysis_service import analyze_client_request

logger = logging.getLogger("briefready.router")

router = APIRouter(prefix="/api", tags=["analysis"])

_rate_limiter: InMemoryRateLimiter | None = None


def get_rate_limiter(settings: Settings = Depends(get_settings)) -> InMemoryRateLimiter:
    global _rate_limiter
    if _rate_limiter is None or _rate_limiter.max_requests != settings.rate_limit_per_minute:
        _rate_limiter = InMemoryRateLimiter(
            max_requests=settings.rate_limit_per_minute,
            window_seconds=60,
        )
    return _rate_limiter


def _client_key(http_request: Request) -> str:
    forwarded = http_request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if http_request.client and http_request.client.host:
        return http_request.client.host
    return "unknown"


@router.post("/analyze", response_model=AnalysisResponse)
def analyze_request_endpoint(
    payload: AnalyzeRequest,
    http_request: Request,
    settings: Settings = Depends(get_settings),
    limiter: InMemoryRateLimiter = Depends(get_rate_limiter),
) -> AnalysisResponse:
    if not limiter.allow(_client_key(http_request)):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many requests. Please wait a minute and try again.",
        )

    try:
        return analyze_client_request(payload.request, settings)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        logger.error("unexpected_analyze_error error_type=%s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to complete analysis right now. Please try again shortly.",
        ) from exc


@router.post("/recalculate", response_model=RecalculateResponse)
def recalculate_score_endpoint(
    payload: RecalculateRequest,
    http_request: Request,
    limiter: InMemoryRateLimiter = Depends(get_rate_limiter),
) -> RecalculateResponse:
    if not limiter.allow(_client_key(http_request)):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many requests. Please wait a minute and try again.",
        )

    try:
        score, label, breakdown, excluded, suggestions = calculate_readiness(
            requirements=payload.requirements,
            excluded_categories=payload.excluded_categories,
            applicable_categories=payload.applicable_categories,
        )
        counts = count_requirements(payload.requirements)
        return RecalculateResponse(
            readiness_score=score,
            readiness_label=label,
            readiness_breakdown=breakdown,
            excluded_categories=excluded,
            suggestions_to_improve=suggestions,
            counts=counts,
        )
    except Exception as exc:
        logger.error("unexpected_recalculate_error error_type=%s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to recalculate readiness score. Please verify your requirements.",
        ) from exc
