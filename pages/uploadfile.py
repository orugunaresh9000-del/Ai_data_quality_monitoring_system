import os
import sys

import pandas as pd
import plotly.express as px
import streamlit as st

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ai.auto_correction import run_auto_correction
from ai.data_quality import calculate_data_quality
from ai.decision_engine import AUTO_CORRECT, DO_NOT_CORRECT, REVIEW
from ai.error_detection import COLORS, build_after_preview, build_error_preview, filter_preview, style_preview
from ai.issue_detection import detect_issues, issue_counts
from auth import initialize_session, render_sidebar, require_login

# Pandas Styler refuses to style more cells than this by default (262,144).
# Raise it generously so styled previews don't blow up on larger datasets.
pd.set_option("styler.render.max_elements", 2_000_000)

# Hard cap on rows we actually pass through the Styler in one go, regardless
# of the pandas option above — styling hundreds of thousands of cells is
# slow in the browser even when Streamlit allows it.
MAX_STYLED_ROWS = 2000

initialize_session()
require_login()
render_sidebar()
message = st.session_state.pop("auth_message", None)
if message:
    getattr(st, message[0])(message[1])
st.title("Upload Dataset")

# ====================================================
# KPI CARD STYLING (colorful gradient cards)
# ====================================================
st.markdown(
    """
    <style>
    .dq-kpi-card {
        display: flex;
        align-items: center;
        gap: 14px;
        border-radius: 14px;
        padding: 18px 16px;
        margin-bottom: 12px;
        color: white;
        box-shadow: 0 4px 10px rgba(0,0,0,0.15);
        min-height: 92px;
    }
    .dq-kpi-icon {
        font-size: 28px;
        line-height: 1;
    }
    .dq-kpi-title {
        font-size: 13px;
        font-weight: 600;
        opacity: 0.9;
        text-transform: uppercase;
        letter-spacing: 0.03em;
    }
    .dq-kpi-value {
        font-size: 26px;
        font-weight: 800;
        line-height: 1.25;
    }
    .dq-kpi-description {
        font-size: 12px;
        opacity: 0.85;
    }
    .dq-red    { background: linear-gradient(135deg, #f85032, #e73827); }
    .dq-yellow { background: linear-gradient(135deg, #f7b733, #fc4a1a); }
    .dq-orange { background: linear-gradient(135deg, #ff9966, #ff5e62); }
    .dq-purple { background: linear-gradient(135deg, #a18cd1, #8e2de2); }
    .dq-blue   { background: linear-gradient(135deg, #4facfe, #00c6ff); }
    .dq-green  { background: linear-gradient(135deg, #43e97b, #0ba360); }
    </style>
    """,
    unsafe_allow_html=True,
)


def read_upload(uploaded_file):
    if uploaded_file.name.lower().endswith(".csv"):
        return pd.read_csv(uploaded_file)
    return pd.read_excel(uploaded_file)


def set_uploaded_dataset(uploaded_file):
    """Only replace session data when the user chooses a new file."""
    file_key = f"{uploaded_file.name}:{uploaded_file.size}"
    if st.session_state.get("uploaded_file_key") != file_key:
        df = read_upload(uploaded_file)
        st.session_state["uploaded_df"] = df.copy(deep=True)
        st.session_state["dataset_name"] = uploaded_file.name
        st.session_state["uploaded_file_key"] = file_key
        st.session_state.pop("corrected_df", None)
        st.session_state.pop("correction_audit", None)
        st.session_state.pop("before_quality", None)
        st.session_state.pop("after_quality", None)


def render_kpi_card(icon, title, value, description, accent_class):
    """Render one responsive dashboard card without changing the app theme."""
    st.markdown(
        f"""
        <div class="dq-kpi-card {accent_class}">
            <div class="dq-kpi-icon">{icon}</div>
            <div>
                <div class="dq-kpi-title">{title}</div>
                <div class="dq-kpi-value">{value}</div>
                <div class="dq-kpi-description">{description}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def safe_style_and_display(view_df, **style_kwargs):
    """
    Style + display a preview dataframe, guarding against the Pandas Styler
    cell-count limit. If the view is too large to style safely, paginate it
    instead of crashing.
    """
    n_rows, n_cols = view_df.shape
    n_cells = n_rows * max(n_cols, 1)

    if n_rows <= MAX_STYLED_ROWS:
        st.dataframe(style_preview(view_df, **style_kwargs), use_container_width=True, hide_index=False)
        return

    # Too many rows to style at once — paginate.
    page_size = MAX_STYLED_ROWS
    total_pages = max(1, (n_rows - 1) // page_size + 1)

    st.warning(
        f"This view has {n_rows:,} rows ({n_cells:,} cells) — too many to "
        f"highlight all at once. Showing {page_size:,} rows per page."
    )
    page_key = f"preview_page_{id(view_df)}_{n_rows}_{n_cols}"
    page = st.number_input(
        "Page", min_value=1, max_value=total_pages, value=1, step=1, key=page_key
    )
    start = (page - 1) * page_size
    end = start + page_size
    page_df = view_df.iloc[start:end]

    st.caption(f"Rows {start + 1}–{min(end, n_rows)} of {n_rows:,}")
    st.dataframe(style_preview(page_df, **style_kwargs), use_container_width=True, hide_index=False)


def render_detection_preview(original_df, detected_issues, counts):
    """Render the existing detection preview UI within the detail section."""
    error_preview, issue_details, cell_categories = build_error_preview(original_df, detected_issues)
    records_with_errors = int((error_preview["Status"] != "Valid").sum())
    error_metrics = st.columns(6)
    error_metrics[0].metric("Total Records", len(original_df))
    error_metrics[1].metric("Records With Errors", records_with_errors)
    error_metrics[2].metric("Missing Values", counts["missing"])
    error_metrics[3].metric("Invalid Values", counts["invalid"])
    error_metrics[4].metric("Duplicates", counts["duplicates"])
    error_metrics[5].metric("Outliers", counts["outliers"])

    st.subheader("Data Preview (Before vs After)")
    filter_option = st.selectbox(
        "Filter Records",
        ["All Records", "Errors Only", "Valid Records", "Duplicates", "Outliers", "Needs Fix", "Review"],
    )
    search_text = st.text_input("Search records")
    before_view = filter_preview(error_preview, filter_option, search_text)

    before_tab, after_tab = st.tabs(["Before Correction", "After Correction"])
    with before_tab:
        st.caption("Original uploaded data. Highlighted cells are taken directly from the existing detection results.")
        safe_style_and_display(before_view, cell_categories=cell_categories)
        with st.expander("Issue details for displayed records", expanded=False):
            if issue_details.empty:
                st.success("No detected issues in this dataset.")
            else:
                st.dataframe(issue_details[issue_details["row_index"].isin(before_view.index)], use_container_width=True)

    with after_tab:
        if "corrected_df" not in st.session_state:
            st.info("Run safe auto correction to view values that were actually corrected.")
        else:
            after_preview, fixed_cells = build_after_preview(
                st.session_state["corrected_df"], st.session_state.get("correction_audit")
            )
            after_view = filter_preview(after_preview, filter_option, search_text)
            st.caption("Green cells were changed by the Auto Correction module. Review statuses are not claimed as fixed.")
            safe_style_and_display(after_view, fixed_cells=fixed_cells)

    legend = [
        ("Missing", "missing"), ("Invalid", "invalid"), ("Duplicate", "duplicate"),
        ("Formatting", "formatting"), ("Outlier", "outlier"), ("Fixed", "fixed"),
    ]
    st.caption("Color Legend")
    legend_columns = st.columns(len(legend))
    for column, (label, color_name) in zip(legend_columns, legend):
        column.markdown(
            f"<span style='display:inline-block;width:14px;height:14px;background:{COLORS[color_name]};border:1px solid #999;vertical-align:middle'></span> {label}",
            unsafe_allow_html=True,
        )


def render_error_dashboard(total_missing, total_invalid_values, outlier_count, duplicate_count, quality_score):
    """Render the complete error dashboard after all detection modules finish."""
    st.markdown("---")
    st.header("🚨 Error Detection Dashboard")
    st.write("AI-powered data quality issue analysis")

    total_errors = (
        total_missing
        + total_invalid_values
        + outlier_count
        + duplicate_count
    )

    # ====================================================
    # COLORFUL KPI CARDS
    # ====================================================
    cards = [
        ("🔴", "Total Errors", total_errors, "Issues detected in dataset", "dq-red"),
        ("🟡", "Missing Values", total_missing, "Values requiring completion", "dq-yellow"),
        ("🟠", "Invalid Values", total_invalid_values, "Values failing validation", "dq-orange"),
        ("🟣", "Outliers", outlier_count, "Statistically unusual values", "dq-purple"),
        ("🔵", "Duplicate Records", duplicate_count, "Repeated full records", "dq-blue"),
        ("🟢", "Data Quality Score", f"{quality_score}%", "Overall dataset quality", "dq-green"),
    ]

    row1 = st.columns(3)
    for column, card in zip(row1, cards[:3]):
        with column:
            render_kpi_card(*card)

    row2 = st.columns(3)
    for column, card in zip(row2, cards[3:]):
        with column:
            render_kpi_card(*card)

    # ====================================================
    # ERROR DISTRIBUTION DATA
    # ====================================================
    error_data = pd.DataFrame({
        "Error Type": [
            "Missing Values",
            "Invalid Values",
            "Outliers",
            "Duplicate Records",
        ],
        "Count": [
            total_missing,
            total_invalid_values,
            outlier_count,
            duplicate_count,
        ],
    })

    # ====================================================
    # SIDE-BY-SIDE CHARTS
    # ====================================================
    chart_col1, chart_col2 = st.columns(2)

    with chart_col1:
        st.subheader("📊 Error Distribution")
        pie_data = error_data[error_data["Count"] > 0]

        if pie_data.empty:
            st.success("✅ No errors detected")
        else:
            fig_pie = px.pie(
                pie_data,
                names="Error Type",
                values="Count",
                hole=0.45,
                color="Error Type",
                color_discrete_map={
                    "Missing Values": "#f59e0b",
                    "Invalid Values": "#f97316",
                    "Outliers": "#8b5cf6",
                    "Duplicate Records": "#3b82f6",
                },
            )
            fig_pie.update_layout(
                margin=dict(t=20, b=15, l=10, r=10),
                legend_title_text="",
            )
            st.plotly_chart(fig_pie, use_container_width=True)

    with chart_col2:
        st.subheader("📈 Errors by Type")
        fig_bar = px.bar(
            error_data,
            x="Error Type",
            y="Count",
            text="Count",
            color="Error Type",
            labels={
                "Error Type": "Error Type",
                "Count": "Number of Errors",
            },
            color_discrete_map={
                "Missing Values": "#f59e0b",
                "Invalid Values": "#f97316",
                "Outliers": "#8b5cf6",
                "Duplicate Records": "#3b82f6",
            },
        )
        fig_bar.update_traces(textposition="outside")
        fig_bar.update_layout(
            margin=dict(t=20, b=15, l=10, r=10),
            showlegend=False,
        )
        st.plotly_chart(fig_bar, use_container_width=True)

    # ====================================================
    # DETECTION SUMMARY
    # ====================================================
    st.subheader("🔍 Detection Summary")

    summary_rows = []
    for error_type, count in zip(error_data["Error Type"], error_data["Count"]):
        if count == 0:
            status = "🟢 Clean"
        elif count <= 3:
            status = "🟡 Attention"
        else:
            status = "🔴 Critical"

        percentage = (count / total_errors * 100) if total_errors else 0
        summary_rows.append({
            "Error Type": error_type,
            "Count": int(count),
            "Percentage": f"{percentage:.1f}%",
            "Status": status,
        })

    summary_df = pd.DataFrame(summary_rows)
    st.dataframe(
        summary_df,
        use_container_width=True,
        hide_index=True,
    )


uploaded_file = st.file_uploader("Choose a CSV or Excel file", type=["csv", "xlsx"])
if uploaded_file is not None:
    try:
        set_uploaded_dataset(uploaded_file)
        st.success("Dataset uploaded successfully.")
    except Exception as error:
        st.error(f"Could not read the uploaded file: {error}")

if "uploaded_df" not in st.session_state:
    st.info("Upload a CSV or Excel file to begin analysis.")
    st.stop()

original_df = st.session_state["uploaded_df"].copy(deep=True)
if original_df.empty:
    st.warning("The uploaded dataset is empty. Upload a file containing at least one row.")
    st.stop()

try:
    detected_issues, metadata = detect_issues(original_df)
    counts = issue_counts(detected_issues)
    before_quality = calculate_data_quality(original_df)
    st.session_state["before_quality"] = before_quality
except Exception as error:
    st.error(f"Dataset analysis failed: {error}")
    st.stop()

missing_count = counts["missing"]
invalid_count = counts["invalid"]
outlier_count = counts["outliers"]
duplicate_count = int(original_df.duplicated().sum())
error_types = ["Missing Values", "Invalid Values", "Outliers", "Duplicate Records"]
error_counts = [missing_count, invalid_count, outlier_count, duplicate_count]
total_errors = sum(error_counts)
quality_score = before_quality["overall_score"]

st.subheader("🔍 Detection Details")
with st.expander("🔍 View Detection Details", expanded=False):
    if detected_issues:
        st.dataframe(pd.DataFrame(detected_issues), use_container_width=True)
    else:
        st.success("No quality issues were detected using the configured rules.")
    render_detection_preview(original_df, detected_issues, counts)

st.header("AI Auto Correction")
st.write("Detection → Decision Engine → Correction. Only deterministic, high-confidence rules modify a copied dataset.")

if st.button("Run safe auto correction", type="primary"):
    try:
        corrected_df, audit_df, _, _ = run_auto_correction(original_df)
        st.session_state["corrected_df"] = corrected_df
        st.session_state["correction_audit"] = audit_df
        st.session_state["after_quality"] = calculate_data_quality(corrected_df)
        st.success("Safe correction run completed. The original uploaded dataset was not changed.")
    except Exception as error:
        st.error(f"Auto correction could not complete safely: {error}")

if "correction_audit" in st.session_state:
    audit_df = st.session_state["correction_audit"]
    corrected_df = st.session_state["corrected_df"]
    after_quality = st.session_state["after_quality"]
    action_counts = audit_df["action"].value_counts() if not audit_df.empty else pd.Series(dtype=int)
    metrics = st.columns(4)
    metrics[0].metric("Total Issues", len(audit_df))
    metrics[1].metric("Auto Corrected", int(action_counts.get(AUTO_CORRECT, 0)))
    metrics[2].metric("Needs Review", int(action_counts.get(REVIEW, 0)))
    metrics[3].metric("Not Corrected", int(action_counts.get(DO_NOT_CORRECT, 0)))

    score_columns = st.columns(3)
    score_columns[0].metric("Before Correction", f"{before_quality['overall_score']}%")
    score_columns[1].metric("After Correction", f"{after_quality['overall_score']}%")
    score_columns[2].metric("Improvement", f"{after_quality['overall_score'] - before_quality['overall_score']:+.2f}%")

    st.subheader("Correction Details")
    st.dataframe(audit_df, use_container_width=True)

    st.download_button("Download Corrected Dataset", corrected_df.to_csv(index=False).encode("utf-8"), "corrected_dataset.csv", "text/csv")
    st.download_button("Download Correction Audit Log", audit_df.to_csv(index=False).encode("utf-8"), "correction_audit_log.csv", "text/csv")
else:
    st.info("Run safe auto correction to generate the corrected dataset and auditable decision log.")

# ====================================================
# ERROR DETECTION DASHBOARD — AFTER AUTO CORRECTION
# ====================================================
# The dashboard is intentionally rendered at the end of the page so that
# all detection results and the auto-correction module are shown first.
render_error_dashboard(
    missing_count,
    invalid_count,
    outlier_count,
    duplicate_count,
    quality_score,
)