"""Requirement data models and canonical category constants."""

from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field, field_validator

RequirementStatus = Literal["confirmed", "unclear", "missing"]

RequirementCategory = Literal[
    "project_goal",
    "pages_screens",
    "features",
    "content",
    "deadline",
    "budget",
    "definition_of_done",
    "other",
]

SourceType = Literal["original_request", "ai_inferred", "user_edit"]

EvidenceStatus = Literal["verified", "unverified", "not_applicable", "needs_review"]

CORE_CATEGORIES: tuple[str, ...] = (
    "project_goal",
    "pages_screens",
    "features",
    "content",
    "deadline",
    "budget",
    "definition_of_done",
)

CATEGORY_LABELS: dict[str, str] = {
    "project_goal": "Project Goal",
    "pages_screens": "Pages / Screens",
    "features": "Features",
    "content": "Content",
    "deadline": "Deadline",
    "budget": "Budget",
    "definition_of_done": "Definition of Done",
    "other": "Other",
}

CATEGORY_WEIGHTS: dict[str, int] = {
    "project_goal": 15,
    "pages_screens": 20,
    "features": 20,
    "content": 10,
    "deadline": 15,
    "budget": 10,
    "definition_of_done": 10,
}

STATUS_MULTIPLIERS: dict[str, float] = {
    "confirmed": 1.0,
    "unclear": 0.5,
    "missing": 0.0,
}


class RequirementItem(BaseModel):
    id: str = Field(..., min_length=1, max_length=64)
    category: RequirementCategory = "features"
    statement: str = Field(..., min_length=1, max_length=600)
    status: RequirementStatus
    evidence: Optional[str] = Field(default=None, max_length=1000)
    explanation: str = Field(default="", max_length=800)
    source_type: SourceType = "original_request"
    evidence_status: EvidenceStatus = "not_applicable"
    reviewed: bool = False
    user_note: Optional[str] = Field(default=None, max_length=600)

    @field_validator("statement", "explanation", mode="before")
    @classmethod
    def _strip_text(cls, value: object) -> str:
        if value is None:
            return ""
        return str(value).strip()

    @field_validator("evidence", mode="before")
    @classmethod
    def _normalize_evidence(cls, value: object) -> Optional[str]:
        if value is None:
            return None
        cleaned = str(value).strip()
        if not cleaned or cleaned.lower() in {"null", "none", "n/a"}:
            return None
        return cleaned
