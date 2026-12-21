"""Evidence-locked requirement validation and normalization."""

from __future__ import annotations

import re
from app.schemas.requirement import RequirementItem
from app.schemas.response import AnalysisWarning

_QUOTE_TRANSLATION = str.maketrans(
    {
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2013": "-",
        "\u2014": "-",
        "\u00a0": " ",
    }
)

_NEGATION_PREFIX = re.compile(
    r"\b(do\s+not\s+need|don't\s+need|no\s+need\s+for|without|exclude|not\s+required|no\s+)\s*$",
    re.IGNORECASE,
)

_NEGATED_CLAIM = re.compile(
    r"\b(do\s+not\s+need|don't\s+need|no\s+need\s+for|without|not\s+required|exclude)\b",
    re.IGNORECASE,
)

_POSITIVE_SUPPORT = re.compile(
    r"\b(should\s+(?:have|support|include|allow)|need(?:s)?\s+(?:a|an|the|to)?|must\s+(?:have|support|include)|want(?:s)?\s+(?:a|an|the|to)?)\b",
    re.IGNORECASE,
)


def normalize_for_matching(text: str) -> str:
    """Safely normalize quotes, whitespace, and casing for substring evidence verification."""
    translated = text.translate(_QUOTE_TRANSLATION)
    collapsed = re.sub(r"\s+", " ", translated).strip()
    return collapsed.casefold()


def strip_wrapping_quotes(text: str) -> str:
    cleaned = text.strip()
    while len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in {'"', "'"}:
        cleaned = cleaned[1:-1].strip()
    return cleaned


def evidence_exists_in_request(evidence: str, original_request: str) -> bool:
    """Verify that evidence quote appears verbatim (after safe whitespace/case normalization)."""
    cleaned_evidence = strip_wrapping_quotes(evidence)
    if not cleaned_evidence or len(cleaned_evidence) < 3:
        return False

    norm_evidence = normalize_for_matching(cleaned_evidence)
    norm_request = normalize_for_matching(original_request)

    if norm_evidence in norm_request:
        return True

    # Allow minor trailing punctuation differences (e.g., missing period at end of sentence quote)
    trimmed_evidence = norm_evidence.rstrip(".,;:!? ")
    if len(trimmed_evidence) >= 3 and trimmed_evidence in norm_request:
        return True

    return False


def _has_negation_conflict(requirement: RequirementItem, original_request: str) -> bool:
    """Detect if a confirmed positive requirement contradicts explicit negation in evidence or nearby text."""
    if requirement.status != "confirmed":
        return False
    statement_norm = normalize_for_matching(requirement.statement)
    # If the statement itself acknowledges exclusion ("no payment gateway"), it's accurate.
    if _NEGATED_CLAIM.search(statement_norm):
        return False

    if not requirement.evidence:
        return False
    evidence_norm = normalize_for_matching(strip_wrapping_quotes(requirement.evidence))
    if _NEGATED_CLAIM.search(evidence_norm) and _POSITIVE_SUPPORT.search(statement_norm):
        return True

    # Also check words immediately preceding the evidence in original_request
    norm_request = normalize_for_matching(original_request)
    idx = norm_request.find(evidence_norm.rstrip(".,;:!? "))
    if idx > 0:
        prefix = norm_request[max(0, idx - 32) : idx]
        if _NEGATION_PREFIX.search(prefix) and not _NEGATED_CLAIM.search(statement_norm):
            return True
    return False


def _is_negated_override_injection(requirement: RequirementItem, original_request: str) -> bool:
    """Guard against confirmed requirements mentioning a feature explicitly negated in the request."""
    if requirement.status != "confirmed":
        return False
    norm_statement = normalize_for_matching(requirement.statement)
    # If statement itself explicitly says "does not need" / "no", it's faithful
    if _NEGATED_CLAIM.search(norm_statement) or re.search(r"\bnot\b|\bno\b|\bwithout\b", norm_statement):
        return False

    norm_request = normalize_for_matching(original_request)
    negated_matches = re.finditer(
        r"(?:do\s+not\s+need|don't\s+need|no\s+need\s+for|without)\s+(?:a\s+|an\s+|the\s+)?([a-z0-9][a-z0-9\s-]{2,40}?)(?:[.,;\n]|$)",
        norm_request,
    )
    for match in negated_matches:
        phrase = match.group(1).strip()
        if len(phrase) >= 4 and phrase in norm_statement:
            # Make sure the phrase isn't simply echoed verbatim without override
            return True
    return False


def validate_requirements_evidence(
    requirements: list[RequirementItem],
    original_request: str,
) -> tuple[list[RequirementItem], list[AnalysisWarning]]:
    """Apply Innovation 1: Evidence-Locked Requirement Extraction validation."""
    validated: list[RequirementItem] = []
    warnings: list[AnalysisWarning] = []
    seen_ids: set[str] = set()
    seen_statements: set[str] = set()
    warn_counter = 1

    for idx, req in enumerate(requirements, start=1):
        # Ensure unique sequential fallback ID
        req_id = req.id.strip() if req.id and req.id.strip() else f"req_{idx:03d}"
        while req_id in seen_ids:
            req_id = f"req_{idx:03d}_{len(seen_ids) + 1}"
        seen_ids.add(req_id)

        statement = req.statement.strip()
        if not statement:
            continue

        # Deduplicate exact same normalized statement + category
        dedupe_key = f"{req.category}:{normalize_for_matching(statement)}"
        if dedupe_key in seen_statements:
            continue
        seen_statements.add(dedupe_key)

        status = req.status
        evidence = strip_wrapping_quotes(req.evidence) if req.evidence else None
        source_type = req.source_type
        explanation = req.explanation.strip()
        evidence_status = "not_applicable"

        if status == "missing":
            if evidence is not None:
                evidence = None
            evidence_status = "not_applicable"
            source_type = "ai_inferred" if source_type != "user_edit" else "user_edit"
        else:
            # confirmed or unclear must quote the original request
            if not evidence:
                evidence_status = "needs_review"
                warnings.append(
                    AnalysisWarning(
                        id=f"warn_{warn_counter:03d}",
                        code="MISSING_EVIDENCE",
                        severity="warning",
                        message=(
                            f"Requirement '{req_id}' lacked source evidence and was "
                            "downgraded for manual review."
                        ),
                    )
                )
                warn_counter += 1
                if status == "confirmed":
                    status = "unclear"
                    explanation = (
                        f"{explanation} (Note: No verbatim source quote was found; "
                        "verify this against the original request.)"
                    ).strip()
            elif not evidence_exists_in_request(evidence, original_request):
                evidence_status = "needs_review"
                warnings.append(
                    AnalysisWarning(
                        id=f"warn_{warn_counter:03d}",
                        code="UNVERIFIED_EVIDENCE",
                        severity="warning",
                        message=(
                            f"Unverified quote removed from '{req_id}' because it did not "
                            "match the original client request."
                        ),
                    )
                )
                warn_counter += 1
                evidence = None
                if status == "confirmed":
                    status = "unclear"
                    explanation = (
                        f"{explanation} (Note: Source quote could not be verified in the "
                        "original request; marked for review.)"
                    ).strip()
            else:
                evidence_status = "verified"

        # Guard against negated requirement mistakenly marked confirmed
        if status == "confirmed" and (
            _has_negation_conflict(
                req.model_copy(update={"status": status, "evidence": evidence}),
                original_request,
            )
            or _is_negated_override_injection(
                req.model_copy(update={"status": status, "evidence": evidence}),
                original_request,
            )
        ):
            status = "unclear"
            evidence_status = "needs_review"
            warnings.append(
                AnalysisWarning(
                    id=f"warn_{warn_counter:03d}",
                    code="NEGATION_CONFLICT",
                    severity="critical",
                    message=(
                        f"Requirement '{req_id}' appears to conflict with an explicit exclusion "
                        "in the client request and was downgraded for review."
                    ),
                )
            )
            warn_counter += 1
            explanation = (
                f"{explanation} (Flagged: original request contains a negation or exclusion "
                "near this requirement.)"
            ).strip()

        validated.append(
            RequirementItem(
                id=req_id,
                category=req.category,
                statement=statement,
                status=status,
                evidence=evidence,
                explanation=explanation,
                source_type=source_type,
                evidence_status=evidence_status,
                reviewed=req.reviewed,
                user_note=req.user_note,
            )
        )

    return validated, warnings
