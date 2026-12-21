"""Tests for Innovation 2: Deterministic Scope Readiness Score."""

from app.core.scoring import calculate_readiness, get_readiness_label
from app.schemas.requirement import RequirementItem


def _make_req(rid: str, category: str, status: str) -> RequirementItem:
    return RequirementItem(
        id=rid,
        category=category,  # type: ignore[arg-type]
        statement=f"{category} requirement",
        status=status,  # type: ignore[arg-type]
        evidence="sample quote" if status != "missing" else None,
        explanation="test",
    )


def test_exact_prompt_example_scores_55():
    reqs = [
        _make_req("r1", "project_goal", "confirmed"),     # 15
        _make_req("r2", "pages_screens", "unclear"),      # 10
        _make_req("r3", "features", "missing"),           # 0
        _make_req("r4", "content", "confirmed"),          # 10
        _make_req("r5", "deadline", "confirmed"),         # 15
        _make_req("r6", "budget", "missing"),             # 0
        _make_req("r7", "definition_of_done", "unclear"), # 5
    ]
    score, label, breakdown, excluded, suggestions = calculate_readiness(reqs)
    assert score == 55
    assert label == "Partially Ready"
    assert len(breakdown) == 7
    assert excluded == {}
    assert len(suggestions) > 0


def test_all_confirmed_scores_100():
    reqs = [
        _make_req("r1", "project_goal", "confirmed"),
        _make_req("r2", "pages_screens", "confirmed"),
        _make_req("r3", "features", "confirmed"),
        _make_req("r4", "content", "confirmed"),
        _make_req("r5", "deadline", "confirmed"),
        _make_req("r6", "budget", "confirmed"),
        _make_req("r7", "definition_of_done", "confirmed"),
    ]
    score, label, _, _, _ = calculate_readiness(reqs)
    assert score == 100
    assert label == "Scope Ready"


def test_empty_requirements_scores_zero():
    score, label, _, _, _ = calculate_readiness([])
    assert score == 0
    assert label == "Needs More Clarity"


def test_excluded_category_normalizes_weights_to_100():
    # Exclude budget (10) and deadline (15) -> remaining weight = 75
    # If all remaining are confirmed, normalized score must be 100
    reqs = [
        _make_req("r1", "project_goal", "confirmed"),
        _make_req("r2", "pages_screens", "confirmed"),
        _make_req("r3", "features", "confirmed"),
        _make_req("r4", "content", "confirmed"),
        _make_req("r5", "definition_of_done", "confirmed"),
    ]
    score, label, breakdown, excluded, _ = calculate_readiness(
        reqs,
        excluded_categories={
            "budget": "Internal non-budgeted initiative",
            "deadline": "No hard launch date",
        },
    )
    assert score == 100
    assert label == "Scope Ready"
    assert set(excluded.keys()) == {"budget", "deadline"}
    applicable_sum = sum(item.normalized_weight for item in breakdown if item.status != "not_applicable")
    assert round(applicable_sum, 0) == 100


def test_readiness_label_bands():
    assert get_readiness_label(0) == "Needs More Clarity"
    assert get_readiness_label(39) == "Needs More Clarity"
    assert get_readiness_label(40) == "Partially Ready"
    assert get_readiness_label(69) == "Partially Ready"
    assert get_readiness_label(70) == "Almost Ready"
    assert get_readiness_label(89) == "Almost Ready"
    assert get_readiness_label(90) == "Scope Ready"
    assert get_readiness_label(100) == "Scope Ready"
