import pandas as pd


def calculate_data_quality(df):
    """
    Calculate overall data quality score
    based on Completeness, Validity,
    Uniqueness and Consistency.
    """

    if df.empty:
        return {
            "overall_score": 0,
            "completeness": 0,
            "validity": 0,
            "uniqueness": 0,
            "consistency": 0,
            "total_issues": 0
        }

    # ==================================================
    # 1. COMPLETENESS
    # ==================================================

    total_cells = df.shape[0] * df.shape[1]

    missing_cells = df.isnull().sum().sum()

    if total_cells > 0:
        completeness = (
            1 - (missing_cells / total_cells)
        ) * 100
    else:
        completeness = 0

    # ==================================================
    # 2. UNIQUENESS
    # ==================================================

    duplicate_rows = df.duplicated().sum()

    total_rows = len(df)

    if total_rows > 0:
        uniqueness = (
            1 - (duplicate_rows / total_rows)
        ) * 100
    else:
        uniqueness = 0

    # ==================================================
    # 3. VALIDITY
    # ==================================================

    invalid_count = 0

    # Email validation
    email_columns = [
        col for col in df.columns
        if "email" in col.lower()
    ]

    email_pattern = (
        r'^[A-Za-z0-9._%+-]+'
        r'@[A-Za-z0-9.-]+'
        r'\.[A-Za-z]{2,}$'
    )

    for col in email_columns:

        invalid_count += (
            df[col].notna()
            & ~df[col]
            .astype(str)
            .str.strip()
            .str.match(email_pattern)
        ).sum()

    # Phone validation for columns identified by their names.  Missing phones
    # are a completeness issue, not a second validity penalty.
    phone_columns = [
        col for col in df.columns
        if any(word in col.lower() for word in ("phone", "mobile", "contact"))
    ]
    for col in phone_columns:
        invalid_count += (
            df[col].notna()
            & ~df[col].astype(str).str.strip().str.match(r"^\d{10}$")
        ).sum()

    # Date and known numeric fields are checked without coercing the uploaded
    # DataFrame, so calculation remains read-only.
    date_columns = [
        col for col in df.columns
        if any(word in col.lower() for word in ("date", "dob", "birth", "joining", "join", "created", "updated"))
    ]
    for col in date_columns:
        converted = pd.to_datetime(df[col], errors="coerce")
        invalid_count += (df[col].notna() & converted.isna()).sum()

    numeric_name_columns = [
        col for col in df.columns
        if any(word in col.lower() for word in ("salary", "income", "wage", "amount", "price", "cost", "quantity", "score", "marks"))
    ]
    for col in numeric_name_columns:
        converted = pd.to_numeric(df[col], errors="coerce")
        invalid_count += (df[col].notna() & converted.isna()).sum()

    # Age validation
    age_columns = [
        col for col in df.columns
        if "age" in col.lower()
    ]

    for col in age_columns:

        age = pd.to_numeric(
            df[col],
            errors="coerce"
        )

        invalid_count += (
            (age < 0) |
            (age > 120) |
            (
                age.isnull() &
                df[col].notnull()
            )
        ).sum()

    # Gender validation
    gender_columns = [
        col for col in df.columns
        if "gender" in col.lower()
        or "sex" in col.lower()
    ]

    valid_genders = [
        "male",
        "female",
        "m",
        "f",
        "other"
    ]

    for col in gender_columns:

        invalid_count += (
            ~df[col]
            .fillna("")
            .astype(str)
            .str.lower()
            .str.strip()
            .isin(valid_genders)
        ).sum()

    total_values = total_cells

    if total_values > 0:
        validity = (
            1 - (
                invalid_count /
                total_values
            )
        ) * 100
    else:
        validity = 0

    validity = max(
        0,
        min(100, validity)
    )

    # ==================================================
    # 4. CONSISTENCY
    # ==================================================

    inconsistent_count = 0

    # Check duplicate rows as a consistency issue
    inconsistent_count += duplicate_rows

    # Check negative numeric values
    numeric_columns = df.select_dtypes(
        include="number"
    ).columns

    for col in numeric_columns:

        inconsistent_count += (
            df[col] < 0
        ).sum()

    if total_rows > 0:

        consistency = (
            1 - (
                inconsistent_count /
                total_rows
            )
        ) * 100

    else:

        consistency = 0

    consistency = max(
        0,
        min(100, consistency)
    )

    # ==================================================
    # 5. OVERALL SCORE
    # ==================================================

    overall_score = (
        completeness * 0.30 +
        validity * 0.30 +
        uniqueness * 0.20 +
        consistency * 0.20
    )

    overall_score = round(
        max(0, min(100, overall_score)),
        2
    )

    # ==================================================
    # TOTAL ISSUES
    # ==================================================

    total_issues = (
        int(missing_cells)
        + int(duplicate_rows)
        + int(invalid_count)
        + int(inconsistent_count)
    )

    return {
        "overall_score": overall_score,
        "completeness": round(completeness, 2),
        "validity": round(validity, 2),
        "uniqueness": round(uniqueness, 2),
        "consistency": round(consistency, 2),
        "total_issues": total_issues
    }
