"""Exporting: cleaned CSV, JSON/CSV reports, ZIP bundle. Original files are never written to."""
import io, json, zipfile
from datetime import datetime
from pathlib import Path
import pandas as pd


def report_dict(dataset_name, summary, insights) -> dict:
    return {"dataset": dataset_name, "generated_at": datetime.now().isoformat(timespec="seconds"),
            "summary": {k: v for k, v in summary.items() if k != "log"},
            "cleaning_log": summary["log"], "insights": insights,
            "note": "Synthetic Sahulat competition data. Flagged values were kept as missing, never fabricated."}


def summary_table(summary) -> pd.DataFrame:
    rows = [("Records before", summary["records_before"]), ("Records after", summary["records_after"]),
            ("Duplicates removed", summary["duplicates_removed"]), ("Values standardized/corrected", summary["values_standardized"]),
            ("Invalid values flagged (set to missing)", summary["invalid_values_flagged"]),
            ("Orphan customer IDs flagged", summary["orphan_rows_flagged"]),
            ("Missing values before", summary["missing_before"]), ("Missing values after", summary["missing_after"]),
            ("Records with a data-quality flag", summary["records_with_flags"]),
            ("Records with no flags", summary["records_without_flags"]),
            ("Detected issues before", summary["issue_total_before"]), ("Detected issues after", summary["issue_total_after"])]
    return pd.DataFrame(rows, columns=["metric", "value"])


def export_all(clean_df, original_df, summary, insights, dataset_name, data_dir, report_dir) -> dict:
    """Write cleaned CSV + JSON + CSV summary. Returns paths; raises OSError with clear message."""
    try:
        data_dir, report_dir = Path(data_dir), Path(report_dir)
        data_dir.mkdir(parents=True, exist_ok=True); report_dir.mkdir(parents=True, exist_ok=True)
        stem = Path(dataset_name).stem.replace("_messy", "")
        paths = {"cleaned_csv": data_dir / f"{stem}_cleaned.csv",
                 "report_json": report_dir / f"{stem}_quality_report.json",
                 "summary_csv": report_dir / f"{stem}_summary.csv"}
        clean_df.to_csv(paths["cleaned_csv"], index=False)
        with open(paths["report_json"], "w", encoding="utf-8") as f:
            json.dump(report_dict(dataset_name, summary, insights), f, indent=2, default=str)
        summary_table(summary).to_csv(paths["summary_csv"], index=False)
        return {k: str(v) for k, v in paths.items()}
    except OSError as exc:
        raise OSError(f"Export failed: {exc}") from exc


def build_zip(files: dict) -> bytes:
    """files: {archive_name: bytes|path}. Returns ZIP bytes."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, src in files.items():
            if isinstance(src, (bytes, bytearray)):
                z.writestr(name, bytes(src))
            elif Path(src).is_file():
                z.write(src, name)
    return buf.getvalue()
