"""Deterministic Scope Readiness Score calculation (Innovation 2)."""

from __future__ import annotations

from typing import Optional
from app.schemas.requirement import (
    CATEGORY_LABELS,
    CATEGORY_WEIGHTS,
    CORE_CATEGORIES,
    STATUS_MULTIPLIERS,
    RequirementItem,
)
from app.schemas.response import (
    ReadinessBreakdownItem,
    ReadinessLabel,
    RequirementCounts,
)


def get_readiness_label(score: int) -> ReadinessLabel:
    if score >= 90:
        return "Scope Ready"
    if score >= 70:
        return "Almost Ready"
    if score >= 40:
        return "Partially Ready"
    return "Needs More Clarity"


def count_requirements(requirements: list[RequirementItem]) -> RequirementCounts:
    confirmed = sum(1 for r in requirements if r.status == "confirmed")
    unclear = sum(1 for r in requirements if r.status == "unclear")
    missing = sum(1 for r in requirements if r.status == "missing")
    reviewed = sum(1 for r in requirements if r.reviewed)
    return RequirementCounts(
        total=len(requirements),
        confirmed=confirmed,
        unclear=unclear,
        missing=missing,
        reviewed=reviewed,
    )


def _derive_category_status(items: list[RequirementItem]) -> tuple[str, str]:
    """Derive a category's overall status from its requirements."""
    if not items:
        return "missing", "No requirements identified for this category yet."

    confirmed = sum(1 for i in items if i.status == "confirmed")
    unclear = sum(1 for i in items if i.status == "unclear")
    missing = sum(1 for i in items if i.status == "missing")

    if confirmed == len(items):
        return "confirmed", f"All {confirmed} requirement(s) are explicitly confirmed."
    if missing == len(items):
        return "missing", f"{missing} requirement(s) missing critical details."
    parts: list[str] = []
    if confirmed:
        parts.append(f"{confirmed} confirmed")
    if unclear:
        parts.append(f"{unclear} unclear")
    if missing:
        parts.append(f"{missing} missing")
    return "unclear", f"Mixed clarity ({', '.join(parts)})."


def calculate_readiness(
    requirements: list[RequirementItem],
    excluded_categories: Optional[dict[str, str]] = None,
    applicable_categories: Optional[list[str]] = None,
) -> tuple[int, ReadinessLabel, list[ReadinessBreakdownItem], dict[str, str], list[str]]:
    """Compute the deterministic Scope Readiness Score (0-100).

    Formula: Sum of (Normalized Category Weight * Status Multiplier)
    Multipliers: confirmed = 1.0, unclear = 0.5, missing = 0.0
    """
    excluded: dict[str, str] = {}
    if excluded_categories:
        for key, reason in excluded_categories.items():
            if key in CATEGORY_WEIGHTS:
                excluded[key] = (reason or "Marked as not applicable.").strip()

    if applicable_categories is not None:
        allowed = {c for c in applicable_categories if c in CATEGORY_WEIGHTS}
        for key in CORE_CATEGORIES:
            if key not in allowed and key not in excluded:
                excluded[key] = "Excluded from applicable scope."

    applicable_keys = [k for k in CORE_CATEGORIES if k not in excluded]
    total_applicable_weight = sum(CATEGORY_WEIGHTS[k] for k in applicable_keys)

    # Guard against excluding every single category
    if total_applicable_weight == 0:
        breakdown = [
            ReadinessBreakdownItem(
                category=k,
                label=CATEGORY_LABELS[k],
                weight=CATEGORY_WEIGHTS[k],
                normalized_weight=0.0,
                status="not_applicable",
                multiplier=0.0,
                points=0.0,
                max_points=0.0,
                requirement_count=sum(1 for r in requirements if r.category == k),
                explanation=excluded.get(k, "Not applicable."),
            )
            for k in CORE_CATEGORIES
        ]
        return 0, get_readiness_label(0), breakdown, excluded, [
            "Re-enable at least one applicable scope category to calculate readiness."
        ]

    grouped: dict[str, list[RequirementItem]] = {k: [] for k in CORE_CATEGORIES}
    for req in requirements:
        if req.category in grouped:
            grouped[req.category].append(req)

    breakdown: list[ReadinessBreakdownItem] = []
    raw_total = 0.0
    improvement_candidates: list[tuple[float, str]] = []

    for key in CORE_CATEGORIES:
        items = grouped[key]
        base_weight = CATEGORY_WEIGHTS[key]
        label = CATEGORY_LABELS[key]

        if key in excluded:
            breakdown.append(
                ReadinessBreakdownItem(
                    category=key,
                    label=label,
                    weight=base_weight,
                    normalized_weight=0.0,
                    status="not_applicable",
                    multiplier=0.0,
                    points=0.0,
                    max_points=0.0,
                    requirement_count=len(items),
                    explanation=f"Excluded: {excluded[key]}",
                )
            )
            continue

        normalized_weight = (base_weight / total_applicable_weight) * 100.0
        status, explanation = _derive_category_status(items)
        multiplier = STATUS_MULTIPLIERS[status]
        points = normalized_weight * multiplier
        raw_total += points

        potential_gain = normalized_weight - points
        if potential_gain > 0.1:
            action = "Define missing" if status == "missing" else "Clarify unclear"
            improvement_candidates.append(
                (
                    potential_gain,
                    f"{action} {label} details to gain up to +{round(potential_gain)} pts.",
                )
            )

        breakdown.append(
            ReadinessBreakdownItem(
                category=key,
                label=label,
                weight=base_weight,
                normalized_weight=round(normalized_weight, 1),
                status=status,  # type: ignore[arg-type]
                multiplier=multiplier,
                points=round(points, 1),
                max_points=round(normalized_weight, 1),
                requirement_count=len(items),
                explanation=explanation,
            )
        )

    score = max(0, min(100, int(round(raw_total))))
    readiness_label = get_readiness_label(score)
    improvement_candidates.sort(key=lambda pair: pair[0], reverse=True)
    suggestions = [text for _, text in improvement_candidates[:5]]

    if not suggestions and score >= 90:
        suggestions = ["Scope is well-defined. Share the final brief for client sign-off before building."]

    return score, readiness_label, breakdown, excluded, suggestions
