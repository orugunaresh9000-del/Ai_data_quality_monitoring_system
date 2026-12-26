"""Dataset-only quality detection used by the Streamlit pages and correction engine."""

from __future__ import annotations

import re
import numpy as np
import pandas as pd

EMAIL_PATTERN = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
PHONE_PATTERN = re.compile(r"^\d{10}$")
AUDIT_COLUMNS = ["row_index", "column", "original_value", "corrected_value", "issue_type", "action", "confidence", "reason"]


def _columns(df, keywords):
    return [col for col in df.columns if any(word in str(col).lower() for word in keywords)]


def _numeric_columns(df):
    names = _columns(df, ("age", "salary", "income", "wage", "amount", "price", "cost", "experience", "quantity", "score", "marks"))
    result = list(df.select_dtypes(include="number").columns)
    for col in names:
        if col not in result:
            result.append(col)
    return result


def _display(value):
    return "" if pd.isna(value) else str(value)


def detect_issues(df):
    """Return row-level issues plus inferred column metadata.  Does not mutate *df*."""
    if df is None or df.empty:
        return [], {"identifier_columns": [], "outlier_count": 0}

    issues = []
    numeric_columns = _numeric_columns(df)
    email_columns = _columns(df, ("email",))
    phone_columns = _columns(df, ("phone", "mobile", "contact"))
    age_columns = _columns(df, ("age",))
    salary_columns = _columns(df, ("salary",))
    gender_columns = _columns(df, ("gender", "sex"))
    date_columns = _columns(df, ("date", "dob", "birth", "joining", "join", "created", "updated", "admission", "discharge"))
    identifier_columns = _columns(df, ("id",))
    semantic_columns = set(email_columns + phone_columns + age_columns + date_columns + identifier_columns)

    # Missing values are classified before format validation so NaN is not also invalid.
    for col in df.columns:
        for index, value in df[col].items():
            if not pd.isna(value):
                continue
            if col in date_columns:
                issue_type = "missing_date"
            elif col in numeric_columns:
                issue_type = "missing_numeric"
            elif col in semantic_columns:
                issue_type = "missing_categorical"  # Decision engine keeps semantic values under review.
            else:
                issue_type = "missing_categorical"
            issues.append({"row_index": index, "column": col, "original_value": value, "issue_type": issue_type})

    for col in email_columns:
        for index, value in df[col].dropna().items():
            text = str(value)
            trimmed = text.strip()
            if text != trimmed and EMAIL_PATTERN.fullmatch(trimmed):
                issues.append({"row_index": index, "column": col, "original_value": value, "issue_type": "email_whitespace", "suggested_value": trimmed})
            elif not EMAIL_PATTERN.fullmatch(trimmed):
                issues.append({"row_index": index, "column": col, "original_value": value, "issue_type": "invalid_email"})

    for col in phone_columns:
        for index, value in df[col].dropna().items():
            text = str(value).strip()
            digits = re.sub(r"[\s()\-+.]+", "", text)
            if text != str(value) or (digits != text and PHONE_PATTERN.fullmatch(digits)):
                if PHONE_PATTERN.fullmatch(digits):
                    issues.append({"row_index": index, "column": col, "original_value": value, "issue_type": "phone_formatting", "suggested_value": digits})
                    continue
            if not PHONE_PATTERN.fullmatch(text):
                issues.append({"row_index": index, "column": col, "original_value": value, "issue_type": "invalid_phone"})

    for col in numeric_columns:
        numeric = pd.to_numeric(df[col], errors="coerce")
        for index, value in df[col].dropna().items():
            converted = numeric.loc[index]
            # Age has a more specific invalid_age classification below.
            if pd.isna(converted) and col not in age_columns:
                issues.append({"row_index": index, "column": col, "original_value": value, "issue_type": "invalid_numeric"})
            elif not np.isfinite(converted):
                issues.append({"row_index": index, "column": col, "original_value": value, "issue_type": "infinite_value"})

    for col in age_columns:
        numeric = pd.to_numeric(df[col], errors="coerce")
        for index, value in df[col].dropna().items():
            if pd.isna(numeric.loc[index]) or numeric.loc[index] < 0 or numeric.loc[index] > 120:
                issues.append({"row_index": index, "column": col, "original_value": value, "issue_type": "invalid_age"})

    for col in salary_columns:
        numeric = pd.to_numeric(df[col], errors="coerce")
        for index, value in df[col].dropna().items():
            if pd.notna(numeric.loc[index]) and numeric.loc[index] < 0:
                issues.append({"row_index": index, "column": col, "original_value": value, "issue_type": "invalid_salary"})

    gender_map = {"m": "Male", "male": "Male", "f": "Female", "female": "Female", "other": "Other"}
    for col in gender_columns:
        for index, value in df[col].dropna().items():
            normalized = str(value).strip().lower()
            if normalized in gender_map and str(value) != gender_map[normalized]:
                issues.append({"row_index": index, "column": col, "original_value": value, "issue_type": "gender_variation", "suggested_value": gender_map[normalized]})
            elif normalized not in gender_map:
                issues.append({"row_index": index, "column": col, "original_value": value, "issue_type": "invalid_gender"})

    for col in date_columns:
        converted = pd.to_datetime(df[col], errors="coerce")
        for index, value in df[col].dropna().items():
            if pd.isna(converted.loc[index]):
                issues.append({"row_index": index, "column": col, "original_value": value, "issue_type": "invalid_date"})

    for index in df.index[df.duplicated(keep="first")]:
        issues.append({"row_index": index, "column": "__record__", "original_value": "Duplicate record", "issue_type": "duplicate_record"})
    for col in identifier_columns:
        mask = df[col].notna() & df[col].duplicated(keep=False)
        for index, value in df.loc[mask, col].items():
            issues.append({"row_index": index, "column": col, "original_value": value, "issue_type": "duplicate_identifier"})

    outlier_count = 0
    for col in numeric_columns:
        numeric = pd.to_numeric(df[col], errors="coerce").replace([np.inf, -np.inf], np.nan).dropna()
        if len(numeric) < 4:
            continue
        q1, q3 = numeric.quantile([0.25, 0.75])
        iqr = q3 - q1
        if iqr == 0:
            continue
        mask = (numeric < q1 - 1.5 * iqr) | (numeric > q3 + 1.5 * iqr)
        for index, value in numeric[mask].items():
            issues.append({"row_index": index, "column": col, "original_value": value, "issue_type": "outlier"})
            outlier_count += 1

    return issues, {"identifier_columns": identifier_columns, "outlier_count": outlier_count}


def issue_counts(issues):
    counts = {"missing": 0, "duplicates": 0, "invalid": 0, "outliers": 0, "total": len(issues)}
    for issue in issues:
        kind = issue["issue_type"]
        if kind.startswith("missing"):
            counts["missing"] += 1
        elif kind in {"duplicate_record", "duplicate_identifier"}:
            counts["duplicates"] += 1
        elif kind == "outlier":
            counts["outliers"] += 1
        else:
            counts["invalid"] += 1
    return counts
