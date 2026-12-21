"""Response schemas for BriefReady API endpoints."""

from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field

from app.schemas.requirement import RequirementItem, RequirementStatus

PriorityLevel = Literal["High", "Medium", "Low"]
ReadinessLabel = Literal["Needs More Clarity", "Partially Ready", "Almost Ready", "Scope Ready"]
ProcessingMode = Literal["ai", "fallback"]
WarningSeverity = Literal["info", "warning", "critical"]


class ClarificationQuestion(BaseModel):
    id: str = Field(..., min_length=1, max_length=64)
    question: str = Field(..., min_length=1, max_length=600)
    related_requirement_id: Optional[str] = Field(default=None, max_length=64)
    explanation: str = Field(default="", max_length=800)
    scope_impact: int = Field(default=1, ge=0, le=3)
    timeline_impact: int = Field(default=1, ge=0, le=3)
    cost_impact: int = Field(default=1, ge=0, le=3)
    priority_score: int = Field(default=0, ge=0, le=21)
    priority_level: PriorityLevel = "Low"
    priority_reason: str = Field(default="", max_length=500)
    answered: bool = False
    answer: Optional[str] = Field(default=None, max_length=1000)


class DeliverableItem(BaseModel):
    id: str = Field(..., min_length=1, max_length=64)
    title: str = Field(..., min_length=1, max_length=200)
    description: str = Field(default="", max_length=600)
    related_requirement_id: Optional[str] = Field(default=None, max_length=64)
    completed: bool = False
    notes: Optional[str] = Field(default=None, max_length=600)
    source: Literal["explicit", "suggested"] = "suggested"


class BriefSection(BaseModel):
    id: str = Field(..., min_length=1, max_length=64)
    key: str = Field(..., min_length=1, max_length=64)
    title: str = Field(..., min_length=1, max_length=160)
    content: str = Field(default="", max_length=4000)
    is_suggestion: bool = False
    is_custom: bool = False


class ReadinessBreakdownItem(BaseModel):
    category: str
    label: str
    weight: int
    normalized_weight: float
    status: Literal["confirmed", "unclear", "missing", "not_applicable"]
    multiplier: float
    points: float
    max_points: float
    requirement_count: int
    explanation: str


class AnalysisWarning(BaseModel):
    id: str
    code: str
    severity: WarningSeverity = "warning"
    message: str


class RequirementCounts(BaseModel):
    total: int
    confirmed: int
    unclear: int
    missing: int
    reviewed: int


class AnalysisResponse(BaseModel):
    project_title: str
    project_summary: str
    requirements: list[RequirementItem]
    clarification_questions: list[ClarificationQuestion]
    deliverables: list[DeliverableItem]
    brief_sections: list[BriefSection]
    readiness_score: int = Field(..., ge=0, le=100)
    readiness_label: ReadinessLabel
    readiness_breakdown: list[ReadinessBreakdownItem]
    excluded_categories: dict[str, str] = Field(default_factory=dict)
    suggestions_to_improve: list[str] = Field(default_factory=list)
    warnings: list[AnalysisWarning] = Field(default_factory=list)
    processing_mode: ProcessingMode
    processing_notice: Optional[str] = None
    original_request_hash: str
    model_used: Optional[str] = None


class RecalculateResponse(BaseModel):
    readiness_score: int = Field(..., ge=0, le=100)
    readiness_label: ReadinessLabel
    readiness_breakdown: list[ReadinessBreakdownItem]
    excluded_categories: dict[str, str] = Field(default_factory=dict)
    suggestions_to_improve: list[str] = Field(default_factory=list)
    counts: RequirementCounts


class HealthResponse(BaseModel):
    status: Literal["ok"]
    app_name: str
    version: str
    ai_configured: bool
