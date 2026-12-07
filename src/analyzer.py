"""Analysis helpers: profiling, chart tables and auto-generated insights."""
import pandas as pd
from src.data_cleaner import detect_columns, missing_counts

PALETTE = {"navy": "#142B43", "green": "#218B50", "light_green": "#EAF5EE",
           "bg": "#F5F7FA", "text": "#1E293B", "muted": "#64748B", "amber": "#D97706", "red": "#C2410C"}


def profile_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Per-column info: type guess, missing, unique."""
    rows = []
    for c in df.columns:
        s = df[c]
        blank = int((s.isna() | (s.astype(str).str.strip() == "")).sum())
        num = pd.to_numeric(s.astype(str).str.replace(",", ""), errors="coerce")
        kind = "numeric" if num.notna().mean() > 0.9 else "text"
        rows.append({"column": c, "type": kind, "missing": blank,
                     "missing_%": round(100 * blank / max(len(df), 1), 2), "unique": int(s.nunique())})
    return pd.DataFrame(rows)


def add_numeric_view(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy with price columns as numbers (for charts only)."""
    out = df.copy()
    for c in detect_columns(df)["price"]:
        out[c] = pd.to_numeric(out[c], errors="coerce")
    return out


def with_service_category(df, services):
    if services is not None and "service_id" in df.columns:
        return df.merge(services[["service_id", "category", "service_name"]], on="service_id", how="left")
    return df


def area_counts(df):
    roles = detect_columns(df)
    if not roles["area"]:
        return None
    return df[roles["area"][0]].replace("", pd.NA).dropna().value_counts().rename_axis("area").reset_index(name="records")


def category_counts(df):
    roles = detect_columns(df)
    col = (roles["status"] or roles["method"] or [None])[0]
    if col is None:
        return None, None
    return col, df[col].value_counts().rename_axis(col).reset_index(name="records")


def generate_insights(clean: pd.DataFrame, summary: dict, services=None) -> list:
    """Plain-language facts computed from the real data."""
    out = []
    s = summary
    out.append(f"{s['records_before']:,} raw records became {s['records_after']:,} after removing {s['duplicates_removed']} duplicate rows.")
    ib, ia = s["issues_before"], s["issues_after"]
    out.append(f"Detected issues fell from {s['issue_total_before']:,} to {s['issue_total_after']:,}; "
               f"{s['records_with_flags']:,} records still carry a data-quality flag (kept, not guessed).")
    num = add_numeric_view(clean)
    roles = detect_columns(clean)
    if roles["price"]:
        p = num[roles["price"][0]].dropna()
        if len(p):
            out.append(f"Median valid price is PKR {p.median():,.0f} (range {p.min():,.0f} to {p.max():,.0f}) across {len(p):,} priced records.")
    a = area_counts(clean)
    if a is not None and len(a):
        top = a.iloc[0]
        out.append(f"{top['area']} has the most records ({top['records']:,}, {100*top['records']/len(clean):.1f}% of the data).")
    col, cc = category_counts(clean)
    if cc is not None and len(cc):
        out.append(f"Most common {col}: {cc.iloc[0][col]} ({100*cc.iloc[0]['records']/len(clean):.1f}%).")
    if s.get("orphan_rows_flagged"):
        out.append(f"{s['orphan_rows_flagged']} bookings reference customer IDs that do not exist in the customers file.")
    return out
