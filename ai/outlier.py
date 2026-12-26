import streamlit as st
import pandas as pd
import numpy as np

from sklearn.ensemble import IsolationForest


# =========================================================
# 1. IQR OUTLIER DETECTION
# =========================================================

def detect_outliers(df):

    """
    Detect numerical outliers using IQR method.

    Returns:
        limits -> dictionary containing lower and upper limits
    """

    numeric_columns = df.select_dtypes(
        include=np.number
    ).columns.tolist()

    limits = {}

    if not numeric_columns:

        st.info(
            "ℹ️ No numerical columns available for IQR outlier detection."
        )

        return limits

    st.subheader("📊 IQR Outlier Detection")

    for column in numeric_columns:

        # Remove missing values
        data = pd.to_numeric(
            df[column],
            errors="coerce"
        ).dropna()

        if data.empty:
            continue

        # Calculate Q1 and Q3
        Q1 = data.quantile(0.25)
        Q3 = data.quantile(0.75)

        # Calculate IQR
        IQR = Q3 - Q1

        # Calculate limits
        lower_limit = Q1 - 1.5 * IQR
        upper_limit = Q3 + 1.5 * IQR

        limits[column] = {
            "Q1": Q1,
            "Q3": Q3,
            "IQR": IQR,
            "lower": lower_limit,
            "upper": upper_limit
        }

        # Find outliers
        outlier_mask = (
            (df[column] < lower_limit)
            |
            (df[column] > upper_limit)
        )

        outlier_rows = df[
            outlier_mask
        ]

        # Display
        st.write(
            f"🔎 Checking: **{column}**"
        )

        st.metric(
            f"Outliers ({column})",
            len(outlier_rows)
        )

        if not outlier_rows.empty:

            st.dataframe(
                outlier_rows,
                use_container_width=True
            )

        else:

            st.success(
                f"✅ No outliers detected in {column}"
            )

    return limits


# =========================================================
# 2. ISOLATION FOREST
# =========================================================

def isolation_forest_detection(df):

    """
    Detect multivariate outliers using Isolation Forest.

    Returns:
        outliers
        valid_columns
    """

    numeric_columns = df.select_dtypes(
        include=np.number
    ).columns.tolist()

    if not numeric_columns:

        st.info(
            "ℹ️ No numerical columns available "
            "for Isolation Forest."
        )

        return pd.DataFrame(), []

    # Copy numerical data
    data = df[
        numeric_columns
    ].copy()

    # Convert everything to numeric
    data = data.apply(
        pd.to_numeric,
        errors="coerce"
    )

    # Fill missing values with median
    data = data.fillna(
        data.median()
    )

    # If dataset has too few rows
    if len(data) < 5:

        st.warning(
            "⚠ Not enough records for Isolation Forest."
        )

        return pd.DataFrame(), numeric_columns

    # =====================================================
    # ISOLATION FOREST MODEL
    # =====================================================

    model = IsolationForest(
        n_estimators=100,
        contamination="auto",
        random_state=42
    )

    predictions = model.fit_predict(
        data
    )

    # -1 = outlier
    #  1 = normal

    outlier_mask = (
        predictions == -1
    )

    outliers = df[
        outlier_mask
    ].copy()

    # Add anomaly score
    outliers["Anomaly_Score"] = (
        model.decision_function(data)[
            outlier_mask
        ]
    )

    st.subheader(
        "🌲 Isolation Forest Detection"
    )

    st.metric(
        "Detected Anomalies",
        len(outliers)
    )

    if not outliers.empty:

        st.dataframe(
            outliers,
            use_container_width=True
        )

    else:

        st.success(
            "✅ No multivariate anomalies detected."
        )

    return outliers, numeric_columns


# =========================================================
# 3. EXPLAIN OUTLIERS
# =========================================================

def explain_outliers(
    outliers,
    valid_columns,
    limits
):

    """
    Provides a simple explanation of why
    an outlier was detected.
    """

    if outliers is None or outliers.empty:

        return

    st.subheader(
        "🧠 Outlier Explanation"
    )

    explanations = []

    for index, row in outliers.iterrows():

        reasons = []

        for column in valid_columns:

            if column not in limits:
                continue

            value = row[column]

            if pd.isna(value):
                continue

            lower = limits[column]["lower"]
            upper = limits[column]["upper"]

            if value < lower:

                reasons.append(
                    f"{column}={value} "
                    f"(below lower limit {lower:.2f})"
                )

            elif value > upper:

                reasons.append(
                    f"{column}={value} "
                    f"(above upper limit {upper:.2f})"
                )

        if reasons:

            explanations.append({
                "Row": index,
                "Reason": "; ".join(reasons)
            })

    if explanations:

        explanation_df = pd.DataFrame(
            explanations
        )

        st.dataframe(
            explanation_df,
            use_container_width=True
        )

    else:

        st.info(
            "ℹ️ Isolation Forest detected anomalies, "
            "but no individual IQR reason was identified."
        )