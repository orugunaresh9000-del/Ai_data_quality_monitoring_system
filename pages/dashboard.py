import os
import sys

import streamlit as st

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ai.issue_detection import detect_issues, issue_counts
from ai.data_quality import calculate_data_quality
from auth import initialize_session, render_sidebar, require_login

initialize_session()
require_login()
render_sidebar()
st.title("AI Data Quality Monitoring Dashboard")

if "uploaded_df" not in st.session_state:
    st.info("No dataset is in this session yet. Upload one from the Upload Dataset page.")
    st.stop()

df = st.session_state["uploaded_df"]
issues, metadata = detect_issues(df)
counts = issue_counts(issues)
quality = st.session_state.get("before_quality", calculate_data_quality(df))
audit = st.session_state.get("correction_audit")
auto_corrected = int((audit["action"] == "AUTO_CORRECT").sum()) if audit is not None else 0
needs_review = int((audit["action"] == "REVIEW").sum()) if audit is not None else 0

st.subheader(st.session_state.get("dataset_name", "Uploaded dataset"))

# --- KPI card styling ---
st.markdown(
    """
    <style>
    .kpi-card {
        border-radius: 12px;
        padding: 18px 14px;
        text-align: center;
        color: white;
        box-shadow: 0 2px 6px rgba(0,0,0,0.15);
        height: 100px;
        display: flex;
        flex-direction: column;
        justify-content: center;
    }
    .kpi-value {
        font-size: 26px;
        font-weight: 700;
        line-height: 1.2;
    }
    .kpi-label {
        font-size: 13px;
        opacity: 0.9;
        margin-top: 4px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

def kpi_card(label, value, color1, color2):
    st.markdown(
        f"""
        <div class="kpi-card" style="background: linear-gradient(135deg, {color1}, {color2});">
            <div class="kpi-value">{value}</div>
            <div class="kpi-label">{label}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

cols = st.columns(5)
with cols[0]:
    kpi_card("Rows", len(df), "#4facfe", "#00f2fe")
with cols[1]:
    kpi_card("Columns", len(df.columns), "#43e97b", "#38f9d7")
with cols[2]:
    kpi_card("Missing values", counts["missing"], "#fa709a", "#fee140")
with cols[3]:
    kpi_card("Duplicate records", int(df.duplicated().sum()), "#f857a6", "#ff5858")
with cols[4]:
    kpi_card("Data Quality Score", f"{quality['overall_score']}%", "#764ba2", "#667eea")

st.write("")  # spacing

st.write(f"Invalid values: {counts['invalid']} | Outliers: {counts['outliers']} | Issues detected: {counts['total']}")
st.write(f"Issues automatically corrected: {auto_corrected} | Issues requiring review: {needs_review}")

if "corrected_df" in st.session_state:
    after = st.session_state.get("after_quality", calculate_data_quality(st.session_state["corrected_df"]))
    delta = after['overall_score'] - quality['overall_score']
    delta_color = "#43e97b" if delta >= 0 else "#f5576c"
    st.markdown(
        f"""
        <div class="kpi-card" style="background: linear-gradient(135deg, #11998e, #38ef7d); max-width: 260px;">
            <div class="kpi-value">{after['overall_score']}%</div>
            <div class="kpi-label">Score after correction 
                <span style="color:{delta_color}; font-weight:700;">({delta:+.2f}%)</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )