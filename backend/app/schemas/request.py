"""Request schemas for BriefReady API endpoints."""

from __future__ import annotations

from typing import Optional
from pydantic import BaseModel, Field, field_validator

from app.schemas.requirement import RequirementItem


class AnalyzeRequest(BaseModel):
    request: str = Field(..., description="The original unstructured client request text.")

    @field_validator("request", mode="before")
    @classmethod
    def _coerce_and_strip(cls, value: object) -> str:
        if value is None:
            return ""
        return str(value)


class RecalculateRequest(BaseModel):
    requirements: list[RequirementItem] = Field(default_factory=list, max_length=200)
    excluded_categories: dict[str, str] = Field(
        default_factory=dict,
        description="Optional map of core category key -> reason for excluding it as not applicable.",
    )
    applicable_categories: Optional[list[str]] = Field(
        default=None,
        description="Optional explicit allow-list of applicable core category keys.",
    )
