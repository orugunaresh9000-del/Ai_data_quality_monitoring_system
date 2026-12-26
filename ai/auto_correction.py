"""Apply only Decision Engine-approved corrections to a copy of the uploaded data."""

from __future__ import annotations

import numpy as np
import pandas as pd

from ai.decision_engine import AUTO_CORRECT, decide
from ai.issue_detection import AUDIT_COLUMNS, detect_issues


def _replacement(df, issue):
    if "suggested_value" in issue:
        return issue["suggested_value"]
    col = issue["column"]
    if issue["issue_type"] == "missing_numeric":
        values = pd.to_numeric(df[col], errors="coerce").replace([np.inf, -np.inf], np.nan)
        column_name = str(col).lower()
        if "age" in column_name:
            values = values[(values >= 0) & (values <= 120)]
        elif "salary" in column_name:
            values = values[values >= 0]
        values = values.dropna()
        if not values.empty:
            return values.median()
    if issue["issue_type"] in {"invalid_age", "invalid_salary", "outlier"}:
        values = pd.to_numeric(df[col], errors="coerce").replace([np.inf, -np.inf], np.nan)
        if issue["issue_type"] == "invalid_age" or (issue["issue_type"] == "outlier" and "age" in str(col).lower()):
            values = values[(values >= 0) & (values <= 120)]
        elif issue["issue_type"] == "invalid_salary" or (issue["issue_type"] == "outlier" and "salary" in str(col).lower()):
            values = values[values >= 0]
        else:
            return None
        if not values.empty:
            return values.median()
    if issue["issue_type"] == "missing_categorical":
        values = df[col].dropna()
        if not values.empty and col.lower() not in {"email", "phone", "mobile", "contact", "id"}:
            mode = values.mode(dropna=True)
            if not mode.empty:
                return mode.iloc[0]
    return None


def _domain_invalid(issue):
    """Return whether an outlier violates a deterministic domain rule."""
    column = str(issue["column"]).lower()
    value = pd.to_numeric(pd.Series([issue.get("original_value")]), errors="coerce").iloc[0]
    if pd.isna(value):
        return False, ""
    if "age" in column and (value < 0 or value > 120):
        return True, "Age is outside the valid range 0-120; replaced with median of valid ages."
    if "salary" in column and value < 0:
        return True, "Negative salary is invalid; replaced with median of valid salaries."
    return False, ""


def run_auto_correction(df):
    """Return corrected_df, audit_df, and all detected issues.  Never mutates *df*."""
    original_df = df.copy(deep=True)
    corrected_df = df.copy(deep=True)
    issues, metadata = detect_issues(original_df)
    audit = []
    for issue in issues:
        candidate = dict(issue)
        replacement = _replacement(original_df, candidate)
        candidate["replacement_available"] = replacement is not None
        candidate["domain_invalid"], candidate["domain_reason"] = _domain_invalid(candidate)
        column_name = str(candidate["column"]).lower()
        candidate["safe_to_impute"] = not any(
            keyword in column_name for keyword in ("email", "phone", "mobile", "contact", "id")
        )
        action, confidence, reason = decide(candidate)
        corrected_value = candidate.get("original_value")

        if action == AUTO_CORRECT and replacement is not None:
            corrected_df.at[candidate["row_index"], candidate["column"]] = replacement
            corrected_value = replacement

        audit.append({
            "row_index": candidate["row_index"], "column": candidate["column"],
            "original_value": candidate.get("original_value"), "corrected_value": corrected_value,
            "issue_type": candidate["issue_type"], "action": action,
            "confidence": confidence, "reason": reason,
        })

    return corrected_df, pd.DataFrame(audit, columns=AUDIT_COLUMNS), issues, metadata
