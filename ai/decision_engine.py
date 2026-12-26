"""Conservative rules that decide whether a detected issue is safe to change."""

AUTO_CORRECT = "AUTO_CORRECT"
REVIEW = "REVIEW"
DO_NOT_CORRECT = "DO_NOT_CORRECT"


def decide(issue):
    """Return an action, confidence (0-100), and an auditable explanation.

    Detection never changes data; this module deliberately permits only
    deterministic, reversible-to-audit corrections.
    """
    issue_type = issue["issue_type"]

    if issue_type == "missing_numeric" and issue.get("replacement_available"):
        return AUTO_CORRECT, 90, "Median of valid values in this numeric column."
    if issue_type == "missing_categorical" and issue.get("replacement_available") and issue.get("safe_to_impute"):
        return AUTO_CORRECT, 85, "Mode of valid values in this categorical column."
    if issue_type == "missing_categorical":
        return REVIEW, 30, "This semantic categorical value cannot be inferred safely."
    if issue_type in {"email_whitespace", "phone_formatting", "gender_variation"}:
        return AUTO_CORRECT, 99, "Safe deterministic normalization of the existing value."
    if issue_type == "invalid_age" and issue.get("replacement_available"):
        return AUTO_CORRECT, 90, "Age is outside the valid range 0-120; replaced with median of valid ages."
    if issue_type == "invalid_salary" and issue.get("replacement_available"):
        return AUTO_CORRECT, 90, "Negative salary is invalid; replaced with median of valid salaries."
    # IQR only identifies unusual values.  It is safe to correct one only
    # when a separate domain rule has established that it is invalid.
    if issue_type == "outlier" and issue.get("domain_invalid") and issue.get("replacement_available"):
        return AUTO_CORRECT, 90, issue["domain_reason"]
    if issue_type in {"missing_date", "invalid_email", "invalid_phone", "invalid_age",
                      "invalid_salary", "invalid_gender", "invalid_date", "invalid_numeric", "infinite_value",
                      "duplicate_record", "duplicate_identifier", "outlier"}:
        return REVIEW, 35, "A reliable replacement cannot be determined safely."

    return DO_NOT_CORRECT, 0, "No safe correction rule exists for this issue."
