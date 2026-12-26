"""Presentation helpers for the Error Detection UI.

This module only converts already-detected issue records into a display table.
It does not detect, score, correct, or mutate dataset values.
"""

from __future__ import annotations

import pandas as pd

from ai.decision_engine import AUTO_CORRECT, DO_NOT_CORRECT, REVIEW

ISSUE_MESSAGES = {
    "missing_numeric": "Missing numeric value",
    "missing_categorical": "Missing value",
    "missing_date": "Missing date; needs review",
    "invalid_email": "Invalid email format",
    "invalid_phone": "Invalid phone number",
    "invalid_numeric": "Invalid numeric value",
    "infinite_value": "Infinite numeric value",
    "invalid_age": "Age is outside the valid range",
    "invalid_salary": "Negative salary is invalid",
    "invalid_gender": "Unknown gender value",
    "invalid_date": "Invalid date format",
    "email_whitespace": "Email formatting needs normalization",
    "phone_formatting": "Phone formatting needs normalization",
    "gender_variation": "Gender formatting needs normalization",
    "duplicate_record": "Exact duplicate record",
    "duplicate_identifier": "Duplicate identifier",
    "outlier": "Possible outlier; needs review",
}

COLORS = {
    "missing": "#fff3cd",
    "invalid": "#f8d7da",
    "duplicate": "#e2d9f3",
    "formatting": "#dbeafe",
    "outlier": "#fde7c3",
    "fixed": "#d1e7dd",
}


def _category(issue_type):
    if issue_type.startswith("missing"):
        return "missing"
    if issue_type.startswith("duplicate"):
        return "duplicate"
    if issue_type == "outlier":
        return "outlier"
    if issue_type in {"email_whitespace", "phone_formatting", "gender_variation"}:
        return "formatting"
    return "invalid"


def _status_for_issue_types(issue_types):
    issue_types = set(issue_types)
    if "duplicate_record" in issue_types:
        return "Duplicate"
    if issue_types & {"missing_numeric", "missing_categorical", "invalid_email", "invalid_phone",
                      "email_whitespace", "phone_formatting", "gender_variation"}:
        return "Needs Fix"
    if "outlier" in issue_types:
        return "Outlier"
    if issue_types:
        return "Review"
    return "Valid"


def build_error_preview(df, issues):
    """Build a non-mutating display DataFrame, issue details, and cell colors."""
    display_df = df.copy(deep=True)
    row_issues = {}
    cell_categories = {}
    details = []
    for issue in issues:
        row_index = issue["row_index"]
        column = issue["column"]
        issue_type = issue["issue_type"]
        row_issues.setdefault(row_index, []).append(issue_type)
        if issue_type == "duplicate_record":
            for dataset_column in display_df.columns:
                cell_categories[(row_index, dataset_column)] = "duplicate"
        elif column in display_df.columns:
            cell_categories[(row_index, column)] = _category(issue_type)
        details.append({
            "row_index": row_index,
            "column": column,
            "issue_type": issue_type,
            "severity": _category(issue_type).title(),
            "message": ISSUE_MESSAGES.get(issue_type, issue_type.replace("_", " ").title()),
        })
    display_df["Status"] = [_status_for_issue_types(row_issues.get(index, [])) for index in display_df.index]
    return display_df, pd.DataFrame(details), cell_categories


def build_after_preview(corrected_df, audit_df):
    """Return an after-correction display table and cells actually changed by correction."""
    display_df = corrected_df.copy(deep=True)
    fixed_cells = set()
    row_actions = {}
    if audit_df is not None and not audit_df.empty:
        for _, audit in audit_df.iterrows():
            row_index, column, action = audit["row_index"], audit["column"], audit["action"]
            row_actions.setdefault(row_index, []).append(action)
            if action == AUTO_CORRECT and column in display_df.columns:
                fixed_cells.add((row_index, column))

    statuses = []
    for index in display_df.index:
        actions = set(row_actions.get(index, []))
        if REVIEW in actions:
            statuses.append("Still Needs Review")
        elif DO_NOT_CORRECT in actions:
            statuses.append("Not Corrected")
        elif AUTO_CORRECT in actions:
            statuses.append("Fixed")
        else:
            statuses.append("Valid")
    display_df["Status"] = statuses
    return display_df, fixed_cells


def filter_preview(display_df, option, search_text):
    """Filter only the presentation copy; never the session's uploaded DataFrame."""
    result = display_df.copy()
    if option == "Errors Only":
        result = result[result["Status"] != "Valid"]
    elif option == "Valid Records":
        result = result[result["Status"] == "Valid"]
    elif option == "Duplicates":
        result = result[result["Status"] == "Duplicate"]
    elif option == "Outliers":
        result = result[result["Status"] == "Outlier"]
    elif option == "Needs Fix":
        result = result[result["Status"] == "Needs Fix"]
    elif option == "Review":
        result = result[result["Status"].isin(["Review", "Still Needs Review", "Not Corrected"])]
    if search_text.strip():
        contains = result.astype(str).apply(lambda column: column.str.contains(search_text, case=False, na=False))
        result = result[contains.any(axis=1)]
    return result


def style_preview(display_df, cell_categories=None, fixed_cells=None):
    """Use pandas Styler attributes supported by Streamlit dataframes."""
    cell_categories = cell_categories or {}
    fixed_cells = fixed_cells or set()

    def apply_colors(data):
        styles = pd.DataFrame("", index=data.index, columns=data.columns)
        for row_index in data.index:
            for column in data.columns:
                if (row_index, column) in fixed_cells:
                    styles.loc[row_index, column] = f"background-color: {COLORS['fixed']};"
                elif (row_index, column) in cell_categories:
                    color = COLORS[cell_categories[(row_index, column)]]
                    styles.loc[row_index, column] = f"background-color: {color};"
        return styles

    return display_df.style.apply(apply_colors, axis=None)
