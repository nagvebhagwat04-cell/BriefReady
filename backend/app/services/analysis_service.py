"""Orchestrates sanitization, Gemini AI / fallback analysis, validation, and scoring."""

from __future__ import annotations

import logging
from typing import Any

from app.config import Settings
from app.core.prioritization import prioritize_questions
from app.core.scoring import calculate_readiness
from app.core.security import (
    detect_prompt_injection,
    hash_request_for_logging,
    sanitize_request_text,
)
from app.core.validation import validate_requirements_evidence
from app.schemas.requirement import RequirementItem
from app.schemas.response import (
    AnalysisResponse,
    AnalysisWarning,
    BriefSection,
    ClarificationQuestion,
    DeliverableItem,
)
from app.services.brief_builder import ensure_complete_brief_sections
from app.services.fallback_service import FALLBACK_NOTICE, run_fallback_analysis
from app.services.gemini_service import GeminiAnalysisError, analyze_with_gemini

logger = logging.getLogger("briefready.analysis")

_VALID_CATEGORIES = {
    "project_goal",
    "pages_screens",
    "features",
    "content",
    "deadline",
    "budget",
    "definition_of_done",
    "other",
}
_VALID_STATUSES = {"confirmed", "unclear", "missing"}
_VALID_SOURCES = {"original_request", "ai_inferred", "user_edit"}


def _coerce_requirements(raw_items: Any) -> list[RequirementItem]:
    if not isinstance(raw_items, list):
        return []
    result: list[RequirementItem] = []
    for idx, item in enumerate(raw_items, start=1):
        if not isinstance(item, dict):
            continue
        statement = str(item.get("statement") or "").strip()
        if not statement:
            continue
        category = str(item.get("category") or "features").strip().lower()
        if category not in _VALID_CATEGORIES:
            category = "other"
        status = str(item.get("status") or "unclear").strip().lower()
        if status not in _VALID_STATUSES:
            status = "unclear"
        source_type = str(item.get("source_type") or "original_request").strip().lower()
        if source_type not in _VALID_SOURCES:
            source_type = "ai_inferred" if status == "missing" else "original_request"
        try:
            result.append(
                RequirementItem(
                    id=str(item.get("id") or f"req_{idx:03d}").strip(),
                    category=category,  # type: ignore[arg-type]
                    statement=statement[:600],
                    status=status,  # type: ignore[arg-type]
                    evidence=item.get("evidence"),
                    explanation=str(item.get("explanation") or "")[:800],
                    source_type=source_type,  # type: ignore[arg-type]
                )
            )
        except Exception:
            continue
    return result


def _coerce_questions(raw_items: Any, valid_req_ids: set[str]) -> list[ClarificationQuestion]:
    if not isinstance(raw_items, list):
        return []
    result: list[ClarificationQuestion] = []
    for idx, item in enumerate(raw_items, start=1):
        if not isinstance(item, dict):
            continue
        q_text = str(item.get("question") or "").strip()
        if not q_text:
            continue
        rel = item.get("related_requirement_id")
        rel_id = str(rel).strip() if rel and str(rel).strip() in valid_req_ids else None
        try:
            scope = max(0, min(3, int(item.get("scope_impact", 1))))
        except (TypeError, ValueError):
            scope = 1
        try:
            timeline = max(0, min(3, int(item.get("timeline_impact", 1))))
        except (TypeError, ValueError):
            timeline = 1
        try:
            cost = max(0, min(3, int(item.get("cost_impact", 1))))
        except (TypeError, ValueError):
            cost = 1

        try:
            result.append(
                ClarificationQuestion(
                    id=str(item.get("id") or f"q_{idx:03d}").strip(),
                    question=q_text[:600],
                    related_requirement_id=rel_id,
                    explanation=str(item.get("explanation") or "")[:800],
                    scope_impact=scope,
                    timeline_impact=timeline,
                    cost_impact=cost,
                )
            )
        except Exception:
            continue
    return result


def _coerce_deliverables(raw_items: Any, valid_req_ids: set[str]) -> list[DeliverableItem]:
    if not isinstance(raw_items, list):
        return []
    result: list[DeliverableItem] = []
    seen_ids: set[str] = set()
    for idx, item in enumerate(raw_items, start=1):
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "").strip()
        if not title:
            continue
        did = str(item.get("id") or f"del_{idx:03d}").strip()
        while did in seen_ids:
            did = f"del_{idx:03d}_{len(seen_ids) + 1}"
        seen_ids.add(did)

        rel = item.get("related_requirement_id")
        rel_id = str(rel).strip() if rel and str(rel).strip() in valid_req_ids else None
        source = str(item.get("source") or "suggested").strip().lower()
        if source not in {"explicit", "suggested"}:
            source = "suggested"

        result.append(
            DeliverableItem(
                id=did,
                title=title[:200],
                description=str(item.get("description") or "")[:600],
                related_requirement_id=rel_id,
                completed=False,
                notes=None,
                source=source,  # type: ignore[arg-type]
            )
        )
    return result


def _coerce_brief_sections(raw_items: Any) -> list[BriefSection]:
    if not isinstance(raw_items, list):
        return []
    result: list[BriefSection] = []
    for idx, item in enumerate(raw_items, start=1):
        if not isinstance(item, dict):
            continue
        key = str(item.get("key") or "").strip()
        title = str(item.get("title") or key.replace("_", " ").title()).strip()
        content = str(item.get("content") or "").strip()
        if not key or not content:
            continue
        result.append(
            BriefSection(
                id=str(item.get("id") or f"sec_{idx:02d}").strip(),
                key=key[:64],
                title=title[:160],
                content=content[:4000],
                is_suggestion=bool(item.get("is_suggestion", False)),
                is_custom=bool(item.get("is_custom", False)),
            )
        )
    return result


def analyze_client_request(raw_request: str, settings: Settings) -> AnalysisResponse:
    """Full pipeline: sanitize -> analyze (Gemini or fallback) -> validate -> score."""
    cleaned_request = sanitize_request_text(raw_request, max_chars=settings.max_request_chars)
    req_hash = hash_request_for_logging(cleaned_request)
    warnings: list[AnalysisWarning] = []

    # Security scan: flag prompt-injection attempts while continuing safely as data
    injection_hits = detect_prompt_injection(cleaned_request)
    if injection_hits:
        warnings.append(
            AnalysisWarning(
                id="warn_sec_001",
                code="PROMPT_INJECTION_DETECTED",
                severity="critical",
                message=(
                    "Instruction-like phrasing was detected inside the client request. "
                    "It was treated strictly as untrusted data and ignored as a system directive."
                ),
            )
        )
        logger.warning("prompt_injection_signal hash=%s signals=%s", req_hash, ",".join(injection_hits))

    if len(cleaned_request.split()) < 6:
        warnings.append(
            AnalysisWarning(
                id="warn_short_001",
                code="VERY_SHORT_REQUEST",
                severity="info",
                message=(
                    "This request is very brief. Add more client context or send the "
                    "clarification questions below to get a sharper brief."
                ),
            )
        )

    processing_mode: str = "ai"
    processing_notice: str | None = None
    model_used: str | None = None
    payload: dict[str, Any]

    if settings.is_ai_configured:
        try:
            payload = analyze_with_gemini(cleaned_request, settings)
            model_used = settings.gemini_model
        except GeminiAnalysisError as exc:
            logger.warning("falling_back_to_heuristic hash=%s reason=%s", req_hash, str(exc))
            payload = run_fallback_analysis(cleaned_request)
            processing_mode = "fallback"
            processing_notice = FALLBACK_NOTICE
            warnings.append(
                AnalysisWarning(
                    id="warn_fallback_001",
                    code="FALLBACK_MODE",
                    severity="warning",
                    message=FALLBACK_NOTICE,
                )
            )
    else:
        payload = run_fallback_analysis(cleaned_request)
        processing_mode = "fallback"
        processing_notice = FALLBACK_NOTICE
        warnings.append(
            AnalysisWarning(
                id="warn_fallback_001",
                code="FALLBACK_MODE",
                severity="warning",
                message=FALLBACK_NOTICE,
            )
        )

    project_title = str(payload.get("project_title") or "Project Brief").strip()[:160]
    project_summary = str(payload.get("project_summary") or "").strip()[:1000]

    raw_requirements = _coerce_requirements(payload.get("requirements"))
    if not raw_requirements:
        # If AI returned empty requirements list, safely fall back so user isn't stuck
        fallback_payload = run_fallback_analysis(cleaned_request)
        raw_requirements = _coerce_requirements(fallback_payload.get("requirements"))
        if processing_mode == "ai":
            processing_mode = "fallback"
            processing_notice = FALLBACK_NOTICE
            warnings.append(
                AnalysisWarning(
                    id="warn_fallback_empty",
                    code="FALLBACK_MODE",
                    severity="warning",
                    message=FALLBACK_NOTICE,
                )
            )
            payload = fallback_payload

    # Innovation 1: Evidence-Locked Validation
    validated_requirements, evidence_warnings = validate_requirements_evidence(
        raw_requirements, cleaned_request
    )
    warnings.extend(evidence_warnings)

    valid_req_ids = {r.id for r in validated_requirements}

    # Innovation 3: Deterministic Question Prioritisation
    raw_questions = _coerce_questions(payload.get("clarification_questions"), valid_req_ids)
    questions = prioritize_questions(raw_questions)

    # Deliverables
    deliverables = _coerce_deliverables(payload.get("deliverables"), valid_req_ids)

    # Innovation 2: Deterministic Scope Readiness Score
    readiness_score, readiness_label, readiness_breakdown, excluded_categories, suggestions = (
        calculate_readiness(validated_requirements)
    )

    # 19 Canonical Brief Sections
    ai_sections = _coerce_brief_sections(payload.get("brief_sections"))
    brief_sections = ensure_complete_brief_sections(
        ai_sections=ai_sections,
        project_title=project_title,
        project_summary=project_summary,
        requirements=validated_requirements,
        questions=questions,
        deliverables=deliverables,
    )

    return AnalysisResponse(
        project_title=project_title,
        project_summary=project_summary,
        requirements=validated_requirements,
        clarification_questions=questions,
        deliverables=deliverables,
        brief_sections=brief_sections,
        readiness_score=readiness_score,
        readiness_label=readiness_label,
        readiness_breakdown=readiness_breakdown,
        excluded_categories=excluded_categories,
        suggestions_to_improve=suggestions,
        warnings=warnings,
        processing_mode=processing_mode,  # type: ignore[arg-type]
        processing_notice=processing_notice,
        original_request_hash=req_hash,
        model_used=model_used,
    )
