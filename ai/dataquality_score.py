import pandas as pd


def calculate_data_quality_score(
    df,
    missing_count=0,
    duplicate_count=0,
    invalid_email_count=0,
    invalid_phone_count=0,
    invalid_date_count=0,
    invalid_salary_count=0,
    invalid_age_count=0,
    invalid_gender_count=0,
    invalid_name_count=0,
    outlier_count=0
):
    """
    Calculate overall data quality score out of 100.
    """

    total_rows = len(df)

    if total_rows == 0:
        return 0

    # Total possible problems
    total_issues = (
        missing_count
        + duplicate_count
        + invalid_email_count
        + invalid_phone_count
        + invalid_date_count
        + invalid_salary_count
        + invalid_age_count
        + invalid_gender_count
        + invalid_name_count
        + outlier_count
    )

    # Avoid score going below 0
    issue_rate = total_issues / total_rows

    score = 100 - (issue_rate * 100)

    score = max(0, min(100, score))

    return round(score, 2)


def get_quality_status(score):

    if score >= 90:
        return "Excellent"

    elif score >= 75:
        return "Good"

    elif score >= 50:
        return "Needs Improvement"

    else:
        return "Poor"