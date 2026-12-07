# Viva preparation

## Major functions
| Function | What it does |
|---|---|
| `load_csv` | Reads the CSV as text (so '1500 PKR' is not coerced), raises `DataLoadError` with a clear message for missing/empty/invalid files |
| `detect_columns` | Finds column roles (area, date, price, status…) from column names so nothing is hard-coded to one file |
| `parse_date_value` | Tries known formats; slash dates are day-first; returns None if invalid |
| `parse_price_value` | Strips PKR/commas; classifies ok / missing / negative / placeholder / non-numeric |
| `detect_issues` | Read-only scan counting each problem type (used for "before" and "after") |
| `run_cleaning` | Runs selected operations on a **copy**, builds the log, `dq_flags` and summary |
| `generate_insights` | Builds sentences from the actual numbers |
| `save_static_charts` | Matplotlib PNG charts; raises a clear error if nothing is chartable |
| `export_all`, `build_zip` | Write cleaned CSV, JSON, summary CSV; ZIP for download |

## Likely questions
1. **Why bookings?** Most planted problem types and links to customers/services.
2. **Why read everything as text?** pandas would silently turn '1500 PKR' into NaN or mixed types; we want to see and report it.
3. **Why not fill missing prices with the median?** It would fabricate data and distort revenue. We keep them unknown and flag them.
4. **Why did missing values go from 149 to 178?** 30 invalid prices (20 negative, 10 placeholder) became explicitly unknown; 149 + 30 = 179, minus 1 blank that was in a removed duplicate row = 178.
5. **How do you treat 05/08/2025?** Day-first (5 Aug), as is standard in Pakistan.
6. **Why was area standardization 0 for bookings?** That file's areas were already consistent; the same code fixed 25 in customers.
7. **How do you avoid merging Nazimabad and North Nazimabad?** The dictionary maps only exact variants of each name.
8. **How do you know the original is untouched?** We work on a copy; a test compares file bytes before/after.
9. **What does `dq_flags` mean?** Per-row text listing unresolved problems (e.g. `invalid_price:quoted_price_pkr`, `orphan_customer_id`).
10. **How do you prevent double cleaning?** Cleaning always starts from the original DataFrame in session state.
11. **Why remove only exact duplicates?** Near-duplicates could be real separate bookings.
12. **How is the flowchart tied to code?** Order: text → area → dates → prices → missing → duplicates, as in `run_cleaning`.

## Limitations to admit
Exact duplicates only; day-first assumption; limited area dictionary; orphans/invalid prices flagged not repaired; deployment not done until you push to GitHub.
