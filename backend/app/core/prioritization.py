"""Deterministic Question Prioritisation engine (Innovation 3)."""

from __future__ import annotations

from app.schemas.response import ClarificationQuestion, PriorityLevel


def _clamp_impact(value: object) -> int:
    try:
        parsed = int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        parsed = 1
    return max(0, min(3, parsed))


def compute_priority(
    scope_impact: int,
    timeline_impact: int,
    cost_impact: int,
) -> tuple[int, PriorityLevel, str]:
    """Calculate deterministic priority score and level.

    Formula: Priority = (3 * Scope Impact) + (2 * Timeline Impact) + (2 * Cost Impact)
    Each impact is clamped to [0, 3]. Maximum score = 21.
    Bands: High 15-21, Medium 8-14, Low 0-7.
    """
    scope = _clamp_impact(scope_impact)
    timeline = _clamp_impact(timeline_impact)
    cost = _clamp_impact(cost_impact)

    score = (3 * scope) + (2 * timeline) + (2 * cost)
    if score >= 15:
        level: PriorityLevel = "High"
    elif score >= 8:
        level = "Medium"
    else:
        level = "Low"

    reason = (
        f"Score {score}/21 = (3×{scope} Scope) + (2×{timeline} Timeline) + (2×{cost} Cost). "
        f"Rated {level} priority."
    )
    return score, level, reason


def prioritize_questions(
    questions: list[ClarificationQuestion],
) -> list[ClarificationQuestion]:
    """Recompute scores for every question and return sorted highest priority first."""
    scored: list[ClarificationQuestion] = []
    seen_ids: set[str] = set()

    for idx, q in enumerate(questions, start=1):
        text = q.question.strip()
        if not text:
            continue
        q_id = q.id.strip() if q.id and q.id.strip() else f"q_{idx:03d}"
        while q_id in seen_ids:
            q_id = f"q_{idx:03d}_{len(seen_ids) + 1}"
        seen_ids.add(q_id)

        scope = _clamp_impact(q.scope_impact)
        timeline = _clamp_impact(q.timeline_impact)
        cost = _clamp_impact(q.cost_impact)
        score, level, reason = compute_priority(scope, timeline, cost)

        scored.append(
            ClarificationQuestion(
                id=q_id,
                question=text,
                related_requirement_id=q.related_requirement_id,
                explanation=q.explanation.strip(),
                scope_impact=scope,
                timeline_impact=timeline,
                cost_impact=cost,
                priority_score=score,
                priority_level=level,
                priority_reason=reason,
                answered=q.answered,
                answer=q.answer,
            )
        )

    scored.sort(
        key=lambda item: (item.priority_score, item.scope_impact, item.timeline_impact, item.cost_impact),
        reverse=True,
    )
    return scored
