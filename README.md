# SAHULAT DATA INTELLIGENCE — Smart Data Cleaning & Analytics Platform
*(Sahulat Python AI & Data Science challenge — Data Cleaning track)*

> **Data notice:** all data is **synthetic** and supplied for the competition. No real customer information is used.
> **AI assistance:** this project was built with AI coding assistance (Claude by Anthropic) and reviewed/tested by the author.

## Problem statement
Sahulat is a proposed Pakistani super app for booking, paying for and tracking everyday services. Its `bookings_messy.csv` contains duplicate rows, mixed date formats, missing / negative / placeholder prices, lowercase statuses and orphan customer IDs. Reports built on this data would be wrong.

## Why it matters to Sahulat
Wrong booking counts, revenue and completion rates mislead operations and finance, and orphan IDs break the link between bookings and customers. A transparent cleaner makes reports trustworthy and shows exactly what was changed.

## Dataset chosen: `bookings_messy.csv` (8,133 rows, 10 columns)
Chosen because it has the richest mix of planted problems (duplicates, dates, prices, categories, references) and links to customers and services.

## Features
- Streamlit dashboard (7 pages) + backup text menu
- 6 cleaning operations, selectable, with preview, counts and a progress bar
- Before/after comparison; separates **corrected / removed / flagged-unresolved**
- 5 Plotly charts in the dashboard, 5 PNG charts for export, auto-generated insights
- Downloads: original CSV, cleaned CSV, JSON report, summary CSV, PNG charts, ZIP
- Runs offline; relative paths only; original files never modified

## Actual results (bookings_messy.csv)
| Metric | Before | After |
|---|---|---|
| Records | 8,133 | 8,073 (60 duplicates removed) |
| Non-ISO dates (DD/MM/YYYY) | 402 | 0 |
| Inconsistent status text (e.g. `completed`) | 81 | 0 |
| Negative (20) + placeholder 9,999,999 (10) prices | 30 | 0 (set to missing, flagged) |
| Missing values (blank cells) | 149 | 178 (+30 invalid prices now explicitly unknown) |
| Orphan customer IDs | 26 | 25 remain, flagged (not fixable without inventing data) |
| Detected issues (excl. missing) | 599 | 25 |
| Records with a `dq_flags` entry | – | 202 (7,871 have none) |

Area standardization changed 0 cells in bookings (that file's areas were already consistent); the same engine fixed 25 messy areas in `customers_messy.csv`, and fixed 30 text amounts and 50 `jazz cash` values in `payments_messy.csv`.

## Cleaning operations
1. **Text & categories** – trim spaces; map status / city / payment method (`completed`→`Completed`, `KHI`→`Karachi`, `jazz cash`→`JazzCash`).
2. **Area names** – dictionary mapping of case/spacing/spelling variants; different areas are never merged.
3. **Dates** – `YYYY-MM-DD` and `DD/MM/YYYY` (day-first) → `YYYY-MM-DD`; unparseable dates blanked and flagged.
4. **Prices** – strips `PKR`/commas; negative, `9999999` placeholder, non-numeric → blank + flagged. **Missing prices are never invented.**
5. **Missing values** – kept as missing and marked in `dq_flags`.
6. **Duplicates** – exact duplicate rows removed, first kept.

Orphan `customer_id`s and out-of-catalogue prices (using `services_reference.csv`) are flagged only.

## Project structure
```
app.py                 Streamlit dashboard (UI only)
src/data_loader.py     load + validate CSV
src/data_cleaner.py    cleaning engine (no UI code)
src/analyzer.py        profiling + insights
src/visualizer.py      matplotlib PNG charts + plotly helpers
src/exporter.py        CSV / JSON / ZIP export
src/main.py            text menu (backup UI)
tests/test_cleaner.py  13 automated tests
data/original/         starter CSVs (never modified)   data/cleaned/  cleaned output
output/charts|reports  generated PNGs and reports
docs/                  flowchart, test report, viva, demo script, deployment
.streamlit/config.toml theme
```

## Install & run
```bash
pip install -r requirements.txt
streamlit run app.py          # dashboard  -> http://localhost:8501
python src/main.py            # text menu
```
Dashboard flow: **Load bundled sample (or upload) → Data Cleaning → CLEAN DATA → Analytics → Quality Report → Export Center.**
Text menu: 1 Load · 2 View · 3 Clean · 4 Report · 5 Charts · 6 Export · 7 Exit.

## Testing
```bash
pip install -r requirements-dev.txt
python -m pytest tests -v
```
13 tests (normal, invalid, edge cases). Results: `docs/TEST_REPORT.md`.

## Output files
`data/cleaned/bookings_cleaned.csv`, `output/reports/bookings_quality_report.json`, `output/reports/bookings_summary.csv`, `output/charts/*.png`, `docs/flowchart.png`.

## Limitations & future work
- Only exact duplicates are removed (near-duplicates are not).
- Date rule assumes slash dates are day-first.
- Area map is limited to the known Karachi areas; unknown areas are left as typed.
- Orphan IDs and invalid prices are flagged, not repaired. Out-of-catalogue price flags are in `dq_flags` but not shown as a chart.
- Future: fuzzy matching, rule editor in the UI, joining customers/payments, scheduled cleaning.

## Deployment
See `docs/DEPLOYMENT.md` (Streamlit Community Cloud; needs your GitHub account).
