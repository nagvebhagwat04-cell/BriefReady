"""Canonical 19-section project brief builder and normalizer."""

from __future__ import annotations

from app.schemas.requirement import RequirementItem
from app.schemas.response import BriefSection, ClarificationQuestion, DeliverableItem

REQUIRED_BRIEF_SECTIONS: tuple[tuple[str, str, bool], ...] = (
    ("project_title", "Project Title", False),
    ("project_overview", "Project Overview", False),
    ("business_objective", "Business Objective", False),
    ("target_audience", "Target Audience", False),
    ("confirmed_scope", "Confirmed Scope", False),
    ("unclear_requirements", "Unclear Requirements", False),
    ("missing_information", "Missing Information", False),
    ("functional_requirements", "Functional Requirements", False),
    ("non_functional_requirements", "Non-Functional Requirements", True),
    ("pages_and_screens", "Pages and Screens", False),
    ("features_and_integrations", "Features and Integrations", False),
    ("content_responsibilities", "Content Responsibilities", False),
    ("timeline_and_milestones", "Timeline and Milestones", False),
    ("budget_information", "Budget Information", False),
    ("deliverables", "Deliverables", True),
    ("acceptance_criteria", "Acceptance Criteria", False),
    ("assumptions", "Assumptions", True),
    ("risks_and_dependencies", "Risks and Dependencies", True),
    ("open_questions", "Open Questions", False),
)


def _format_bullets(items: list[str], empty_text: str = "Not specified") -> str:
    cleaned = [item.strip() for item in items if item and item.strip()]
    if not cleaned:
        return empty_text
    return "\n".join(f"- {item}" for item in cleaned)


def build_default_brief_sections(
    project_title: str,
    project_summary: str,
    requirements: list[RequirementItem],
    questions: list[ClarificationQuestion],
    deliverables: list[DeliverableItem],
) -> list[BriefSection]:
    """Generate all 19 structured brief sections from verified analysis data."""
    confirmed = [r for r in requirements if r.status == "confirmed"]
    unclear = [r for r in requirements if r.status == "unclear"]
    missing = [r for r in requirements if r.status == "missing"]

    def by_cat(cat: str) -> list[RequirementItem]:
        return [r for r in requirements if r.category == cat]

    def fmt_req_list(items: list[RequirementItem], empty: str = "Not specified") -> str:
        if not items:
            return empty
        lines = []
        for r in items:
            tag = r.status.upper()
            lines.append(f"- [{tag}] {r.statement}")
        return "\n".join(lines)

    goals = [r.statement for r in by_cat("project_goal") if r.status != "missing"]
    pages = by_cat("pages_screens")
    features = by_cat("features")
    content = by_cat("content")
    deadline = by_cat("deadline")
    budget = by_cat("budget")
    dod = by_cat("definition_of_done")

    explicit_deliverables = [f"{d.title} (Explicit) — {d.description}" for d in deliverables if d.source == "explicit"]
    suggested_deliverables = [f"{d.title} (Suggestion) — {d.description}" for d in deliverables if d.source != "explicit"]

    defaults: dict[str, str] = {
        "project_title": project_title or "Untitled Project",
        "project_overview": project_summary or "Not specified",
        "business_objective": _format_bullets(goals, "Not specified — confirm primary business outcomes with the client."),
        "target_audience": "Not specified — clarify primary users, customer segments, and access roles.",
        "confirmed_scope": _format_bullets([r.statement for r in confirmed], "Not specified — no requirements are fully confirmed yet."),
        "unclear_requirements": _format_bullets(
            [f"{r.statement} ({r.explanation or 'Needs clarification'})" for r in unclear],
            "None flagged.",
        ),
        "missing_information": _format_bullets(
            [r.statement for r in missing],
            "No missing requirements identified.",
        ),
        "functional_requirements": fmt_req_list(
            [r for r in requirements if r.category in {"features", "pages_screens"}],
            "Not specified",
        ),
        "non_functional_requirements": (
            "[Suggestion] Confirm performance targets, browser/device compatibility, accessibility standards, "
            "security/privacy expectations, backups, and analytics requirements."
        ),
        "pages_and_screens": fmt_req_list(pages, "Not specified"),
        "features_and_integrations": fmt_req_list(features, "Not specified"),
        "content_responsibilities": fmt_req_list(content, "Not specified"),
        "timeline_and_milestones": fmt_req_list(deadline, "Not specified"),
        "budget_information": fmt_req_list(budget, "Not specified"),
        "deliverables": "\n".join(
            part
            for part in [
                _format_bullets(explicit_deliverables, "") if explicit_deliverables else "",
                _format_bullets(suggested_deliverables, "") if suggested_deliverables else "",
            ]
            if part
        )
        or "Not specified",
        "acceptance_criteria": fmt_req_list(dod, "Not specified — define objective sign-off criteria before launch."),
        "assumptions": (
            "[Suggestion] Assumes single primary language, standard modern browser support, and timely client "
            "feedback during milestone reviews unless clarified otherwise."
        ),
        "risks_and_dependencies": _format_bullets(
            [
                f"Unresolved item: {r.statement}" for r in (missing + unclear)[:5]
            ]
            + ["[Suggestion] Scope creep risk if missing requirements remain open after development begins."],
            "No major risks flagged.",
        ),
        "open_questions": _format_bullets(
            [f"[{q.priority_level} • {q.priority_score}/21] {q.question}" for q in questions],
            "No open clarification questions.",
        ),
    }

    sections: list[BriefSection] = []
    for idx, (key, title, is_suggestion) in enumerate(REQUIRED_BRIEF_SECTIONS, start=1):
        sections.append(
            BriefSection(
                id=f"sec_{idx:02d}",
                key=key,
                title=title,
                content=defaults[key],
                is_suggestion=is_suggestion,
                is_custom=False,
            )
        )
    return sections


def ensure_complete_brief_sections(
    ai_sections: list[BriefSection] | None,
    project_title: str,
    project_summary: str,
    requirements: list[RequirementItem],
    questions: list[ClarificationQuestion],
    deliverables: list[DeliverableItem],
) -> list[BriefSection]:
    """Ensure all 19 canonical sections exist, preferring non-empty AI text while never inventing missing facts."""
    defaults = build_default_brief_sections(
        project_title=project_title,
        project_summary=project_summary,
        requirements=requirements,
        questions=questions,
        deliverables=deliverables,
    )
    if not ai_sections:
        return defaults

    ai_by_key: dict[str, BriefSection] = {}
    extras: list[BriefSection] = []
    canonical_keys = {k for k, _, _ in REQUIRED_BRIEF_SECTIONS}

    for sec in ai_sections:
        norm_key = sec.key.strip().lower().replace(" ", "_").replace("-", "_")
        if norm_key in canonical_keys and norm_key not in ai_by_key:
            ai_by_key[norm_key] = sec
        elif sec.content.strip():
            extras.append(sec)

    merged: list[BriefSection] = []
    for default_sec in defaults:
        ai_sec = ai_by_key.get(default_sec.key)
        if ai_sec and ai_sec.content.strip():
            # Preserve exact deterministic sections that reflect validated requirements/questions
            if default_sec.key in {"confirmed_scope", "unclear_requirements", "missing_information", "open_questions"}:
                merged.append(default_sec)
            else:
                merged.append(
                    BriefSection(
                        id=default_sec.id,
                        key=default_sec.key,
                        title=default_sec.title,
                        content=ai_sec.content.strip(),
                        is_suggestion=default_sec.is_suggestion or ai_sec.is_suggestion,
                        is_custom=False,
                    )
                )
        else:
            merged.append(default_sec)

    for idx, extra in enumerate(extras, start=1):
        merged.append(
            BriefSection(
                id=extra.id or f"sec_custom_{idx:02d}",
                key=extra.key or f"custom_{idx:02d}",
                title=extra.title or f"Additional Note {idx}",
                content=extra.content.strip(),
                is_suggestion=extra.is_suggestion,
                is_custom=True,
            )
        )
    return merged
