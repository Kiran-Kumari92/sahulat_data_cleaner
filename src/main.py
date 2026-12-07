"""Text-menu interface (backup to the Streamlit dashboard).  Run: python src/main.py"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pandas as pd
from src.data_loader import load_csv, DataLoadError
from src.data_cleaner import run_cleaning, detect_issues, missing_counts
from src.analyzer import generate_insights, profile_columns
from src.exporter import export_all
from src.visualizer import save_static_charts

DEFAULT_CSV = ROOT / "data" / "original" / "bookings_messy.csv"
CUSTOMERS = ROOT / "data" / "original" / "customers_messy.csv"
SERVICES = ROOT / "data" / "original" / "services_reference.csv"
state = {"df": None, "name": None, "result": None, "insights": []}


def reference_data():
    """Optional reference files; the tool still works without them."""
    ids, ranges, services = None, None, None
    try:
        ids = set(load_csv(CUSTOMERS)["customer_id"])
    except (DataLoadError, KeyError):
        pass
    try:
        services = pd.read_csv(SERVICES)
        ranges = {r.service_id: (r.min_price_pkr, r.max_price_pkr) for r in services.itertuples()}
    except Exception:
        pass
    return ids, ranges, services


def menu_load():
    path = input(f"CSV path [Enter = {DEFAULT_CSV.relative_to(ROOT)}]: ").strip() or str(DEFAULT_CSV)
    try:
        state["df"] = load_csv(path); state["name"] = Path(path).name; state["result"] = None
        print(f"Loaded {state['name']}: {len(state['df']):,} rows x {state['df'].shape[1]} columns")
    except DataLoadError as exc:
        print(f"ERROR: {exc}")


def need_data():
    if state["df"] is None:
        print("Load a dataset first (option 1)."); return False
    return True


def menu_view():
    if not need_data(): return
    df = state["df"]
    print(df.head().to_string()); print(f"\nShape: {df.shape}")
    print(profile_columns(df).to_string(index=False))
    ids, ranges, _ = reference_data()
    print("\nIssues found:", detect_issues(df, ids, ranges))


def menu_clean():
    if not need_data(): return
    ids, ranges, services = reference_data()
    try:
        state["result"] = run_cleaning(state["df"], price_ranges=ranges, customer_ids=ids)
    except Exception as exc:
        print(f"ERROR while cleaning: {exc}"); return
    state["insights"] = generate_insights(state["result"]["clean_df"], state["result"]["summary"], services)
    for e in state["result"]["log"]:
        print(f"- {e['operation']}: {e['records_affected']} records [{e['outcome']}] {e['detail']}")


def menu_report():
    if not state["result"]: print("Run cleaning first (option 3)."); return
    s = state["result"]["summary"]
    for k in ("records_before", "records_after", "duplicates_removed", "missing_before", "missing_after",
              "values_standardized", "invalid_values_flagged", "orphan_rows_flagged", "records_with_flags",
              "issue_total_before", "issue_total_after"):
        print(f"{k:28s}: {s[k]:,}")
    print("\nInsights:"); [print(" *", i) for i in state["insights"]]


def menu_charts():
    if not state["result"]: print("Run cleaning first (option 3)."); return
    try:
        _, _, services = reference_data()
        for c in save_static_charts(state["result"]["clean_df"], state["result"]["summary"], ROOT / "output" / "charts", services):
            print(f"Saved {c['path']}\n   Insight: {c['insight']}")
    except Exception as exc:
        print(f"ERROR generating charts: {exc}")


def menu_export():
    if not state["result"]: print("Run cleaning first (option 3)."); return
    try:
        p = export_all(state["result"]["clean_df"], state["df"], state["result"]["summary"], state["insights"],
                       state["name"], ROOT / "data" / "cleaned", ROOT / "output" / "reports")
        [print(f"Wrote {v}") for v in p.values()]
    except OSError as exc:
        print(f"ERROR: {exc}")


ACTIONS = {"1": menu_load, "2": menu_view, "3": menu_clean, "4": menu_report, "5": menu_charts, "6": menu_export}


def main():
    while True:
        print("\n=== SAHULAT DATA CLEANER ===\n1 Load data  2 View data  3 Clean data  4 View report  5 Charts  6 Export  7 Exit")
        try:
            choice = input("Choose 1-7: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye."); return
        if choice == "7":
            print("Goodbye."); return
        action = ACTIONS.get(choice)
        if action is None:
            print("Invalid option. Please enter a number from 1 to 7."); continue
        try:
            action()
        except Exception as exc:  # last-resort guard; message is shown, never hidden
            print(f"Unexpected error: {type(exc).__name__}: {exc}")


if __name__ == "__main__":
    main()
