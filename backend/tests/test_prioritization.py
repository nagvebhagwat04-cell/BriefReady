"""Tests for Innovation 3: Deterministic Question Prioritisation."""

from app.core.prioritization import compute_priority, prioritize_questions
from app.schemas.response import ClarificationQuestion


def test_compute_priority_formula_and_bands():
    score, level, reason = compute_priority(3, 3, 3)
    assert score == 21
    assert level == "High"
    assert "21/21" in reason

    score, level, _ = compute_priority(3, 2, 1)  # 9 + 4 + 2 = 15
    assert score == 15
    assert level == "High"

    score, level, _ = compute_priority(2, 2, 2)  # 6 + 4 + 4 = 14
    assert score == 14
    assert level == "Medium"

    score, level, _ = compute_priority(0, 2, 2)  # 8
    assert score == 8
    assert level == "Medium"

    score, level, _ = compute_priority(1, 1, 1)  # 7
    assert score == 7
    assert level == "Low"

    score, level, _ = compute_priority(0, 0, 0)
    assert score == 0
    assert level == "Low"


def test_prioritize_questions_overrides_ai_score_and_sorts():
    q_low = ClarificationQuestion(
        id="q_low",
        question="What font do you prefer?",
        scope_impact=0,
        timeline_impact=1,
        cost_impact=0,
        priority_score=21,  # fake AI score must be ignored
        priority_level="High",
    )
    q_high = ClarificationQuestion(
        id="q_high",
        question="Which payment gateway should be integrated?",
        scope_impact=3,
        timeline_impact=2,
        cost_impact=3,
        priority_score=1,  # fake AI score must be ignored
        priority_level="Low",
    )
    result = prioritize_questions([q_low, q_high])
    assert result[0].id == "q_high"
    assert result[0].priority_score == 19
    assert result[0].priority_level == "High"
    assert result[1].id == "q_low"
    assert result[1].priority_score == 2
    assert result[1].priority_level == "Low"
