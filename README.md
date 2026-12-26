# AI Data Quality Monitor

A Streamlit application for inspecting tabular data, finding common data quality problems, applying conservative automatic corrections, and downloading the corrected data with an audit log.

The app supports CSV and Excel uploads. It reports a quality score, shows detected issues in a highlighted preview, and keeps the original upload available for comparison with any corrections.

## Features

- **Account registration and login** using a local SQLite database. Passwords are stored as bcrypt hashes.
- **CSV and Excel upload** (`.csv` and `.xlsx`).
- **Issue detection** for missing values, invalid email and phone formats, invalid numeric/date values, age and salary constraints, gender variations, duplicate records and identifiers, and numerical outliers.
- **Quality scoring** across completeness, validity, uniqueness, and consistency.
- **Before and after previews** with issue highlighting, filtering, and text search.
- **Conservative auto-correction** for cases with a deterministic or statistical replacement that the rules consider safe. Issues without a reliable replacement remain flagged for review.
- **Downloads** of the corrected dataset and a correction audit log as CSV files.
- **Session dashboard** with dataset dimensions, issue counts, and quality scores.

## Requirements

- Python 3.10 or later (the codebase uses modern type annotation syntax).
- Packages used by the application:
  - `streamlit`
  - `pandas`
  - `numpy`
  - `plotly`
  - `bcrypt`
  - `openpyxl` (for `.xlsx` uploads)

The separate `ai/outlier.py` module also imports `scikit-learn` for its Isolation Forest helper. The main upload workflow detects outliers with an IQR rule and does not call that helper.

## Installation

Open a terminal in the project directory and create an environment:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install the application dependencies:

```powershell
python -m pip install streamlit pandas numpy plotly bcrypt openpyxl
```

To use the optional Isolation Forest helper as well:

```powershell
python -m pip install scikit-learn
```

There is currently no dependency lockfile or `requirements.txt` in the repository. The commands above install the packages imported by the app.

## Run the application

From the project directory, run:

```powershell
streamlit run app.py
```

Streamlit prints a local URL in the terminal. Open it in a browser, register an account, and log in. After logging in, use **Upload Dataset** to choose a CSV or Excel file.

## Using the app

1. **Register and log in.** User records are stored in `users.db` in the project directory.
2. **Upload a dataset.** Select a `.csv` or `.xlsx` file. The file is read into the current Streamlit session.
3. **Review the report.** The upload page calculates the quality score, displays issue counts and charts, and provides a preview. Use the filters and search box to focus on relevant records.
4. **Run auto-correction.** Choose the correction action on the upload page. The original DataFrame is copied before changes are applied. Corrections and unresolved review actions are captured in the audit table.
5. **Inspect and download.** Compare the before and after previews, then download `corrected_dataset.csv` and `correction_audit_log.csv` if needed.
6. **Open the dashboard.** The dashboard summarizes the active session’s dataset and, when correction has run, the corrected quality score and action counts.

## Detection and correction behavior

The detectors infer likely semantic fields from column names. For example, columns containing `email`, `phone`, `age`, `salary`, `gender`, `date`, or `id` receive corresponding checks. Numerical columns are also considered for outliers.

Outliers in the main workflow are identified with the interquartile range (IQR) rule: values below Q1 − 1.5 × IQR or above Q3 + 1.5 × IQR are flagged. An outlier is not automatically replaced solely because it is statistically unusual. A correction is permitted only when a domain rule also marks it invalid, such as an age outside 0–120 or a negative salary.

Depending on the detected issue and available values, auto-correction can:

- Fill eligible missing numeric values with the column median.
- Fill eligible non-semantic categorical values with the column mode.
- Normalize recognized email whitespace, phone formatting, and common gender variants.
- Replace invalid ages or negative salaries with the median of valid values in that column.

Invalid emails, dates, phone numbers, identifiers, duplicates, and other cases that cannot be safely inferred are left for review. The audit log includes row index, column, original and resulting values, issue type, action, confidence, and reason. Review the output before using it in a downstream system.

## Project structure

```text
.
├── app.py                    # Streamlit entry point and page registration
├── auth.py                   # Registration, login, session, and sidebar helpers
├── users.db                  # Local SQLite user database (created/used at runtime)
├── database/
│   └── database.py           # Database initialization helper
├── pages/
│   ├── register.py           # Account registration page
│   ├── login.py              # Login page
│   ├── uploadfile.py         # Upload, analysis, correction, and downloads
│   └── dashboard.py          # Dataset summary dashboard
└── ai/
    ├── issue_detection.py    # Rule-based issue detection and counts
    ├── data_quality.py       # Completeness, validity, uniqueness, consistency score
    ├── decision_engine.py    # Correction action rules
    ├── auto_correction.py    # Safe corrections and audit log generation
    ├── error_detection.py    # Preview statuses, filtering, and cell styling
    ├── dataquality_score.py  # Additional score helper
    └── outlier.py            # IQR and optional Isolation Forest helpers
```

## Data and privacy notes

- Uploaded datasets and correction results are held in Streamlit session state; this app does not save uploaded datasets to the SQLite database.
- User accounts are kept in the local `users.db` file. Keep that file private and back it up if the account records need to be retained.
- The included database file may contain existing local user records. Do not publish it or commit it to a shared repository.
- This project is a local application and does not include deployment hardening, multi-user storage isolation, or a production secrets-management setup.

## Troubleshooting

- **`streamlit` is not recognized:** activate the virtual environment or run `python -m streamlit run app.py`.
- **Excel upload reports a missing engine:** install `openpyxl` in the same Python environment used to run Streamlit.
- **A column is not checked as expected:** the built-in rules infer field types partly from column names. Rename the column to include a relevant term (for example, `email`, `age`, or `date`) and upload the file again.
- **The dashboard says there is no dataset:** upload a file in the current session. Streamlit session state is not durable across sessions or server restarts.

## Development notes

Run the app from the repository root so the page modules can import the `ai` package. There is no test suite or automated test configuration currently included in this repository.
