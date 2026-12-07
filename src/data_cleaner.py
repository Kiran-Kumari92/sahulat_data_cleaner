"""Cleaning engine (no UI code).

Column roles (area / date / price / status ...) are DETECTED from the column
names, so the same engine works on bookings, customers or payments files.
Every operation reports whether records were CORRECTED, REMOVED or only FLAGGED.
"""
import re
import pandas as pd

# Known equivalent spellings of Karachi areas. Keys: lowercase, spaces only.
AREA_MAP = {
    "gulshan e iqbal": "Gulshan-e-Iqbal", "gulshan iqbal": "Gulshan-e-Iqbal",
    "gulistan e johar": "Gulistan-e-Johar", "gulistan johar": "Gulistan-e-Johar",
    "dha": "DHA", "pechs": "PECHS", "fb area": "FB Area", "f b area": "FB Area",
    "north nazimabad": "North Nazimabad", "nazimabad": "Nazimabad",
    "clifton": "Clifton", "saddar": "Saddar", "korangi": "Korangi",
    "malir": "Malir", "lyari": "Lyari",
}
CITY_MAP = {"khi": "Karachi", "karachi": "Karachi"}
METHOD_MAP = {"jazz cash": "JazzCash", "jazzcash": "JazzCash",
              "easy paisa": "Easypaisa", "easypaisa": "Easypaisa"}
STATUS_MAP = {"completed": "Completed", "pending": "Pending", "in progress": "In Progress",
              "cancelled": "Cancelled", "canceled": "Cancelled",
              "no-show": "No-show", "no show": "No-show"}
PRICE_SENTINEL = 9_999_999  # placeholder planted in the data, not a real price

OPERATIONS = {
    "text": "Normalize text & categories",
    "area": "Standardize area names",
    "dates": "Normalize dates to YYYY-MM-DD",
    "prices": "Clean price / amount columns",
    "missing": "Handle missing values (flag, never fabricate)",
    "duplicates": "Remove duplicate records",
}
OP_HELP = {
    "text": "Trims whitespace and maps status, city and payment-method spellings (e.g. 'completed' -> 'Completed', 'KHI' -> 'Karachi', 'jazz cash' -> 'JazzCash').",
    "area": "Maps area spellings, case and spacing to canonical names with a dictionary. Different areas (e.g. Nazimabad vs North Nazimabad) are never merged.",
    "dates": "Converts mixed formats (YYYY-MM-DD and DD/MM/YYYY) to YYYY-MM-DD. Unparseable dates are blanked and flagged.",
    "prices": "Strips 'PKR'/commas and converts to numbers. Negative, placeholder (9,999,999) and non-numeric prices become blank (unknown) and are flagged. Nothing is invented.",
    "missing": "Marks rows with blank key values in 'dq_flags'. Missing values stay missing.",
    "duplicates": "Removes exact duplicate rows (first occurrence kept).",
}


def _blank(s: pd.Series) -> pd.Series:
    return s.isna() | (s.astype(str).str.strip() == "")


def detect_columns(df: pd.DataFrame) -> dict:
    cols = list(df.columns)
    low = {c: c.lower() for c in cols}
    return {
        "id": cols[0] if cols else None,
        "area": [c for c in cols if "area" in low[c]],
        "date": [c for c in cols if re.search(r"date|_at$|scheduled", low[c])],
        "price": [c for c in cols if re.search(r"price|amount", low[c])],
        "status": [c for c in cols if low[c] == "status"],
        "city": [c for c in cols if low[c] == "city"],
        "method": [c for c in cols if low[c] == "method"],
        "email": [c for c in cols if "email" in low[c]],
    }


def missing_counts(df: pd.DataFrame) -> dict:
    return {c: int(_blank(df[c]).sum()) for c in df.columns}


# ---------------------------------------------------------------- parsers
_DATE_FORMATS = ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d",
                 "%d/%m/%Y %H:%M", "%d/%m/%Y", "%d-%m-%Y")


def parse_date_value(val):
    """Return a Timestamp or None. Slash dates are read day-first (Pakistan)."""
    v = "" if val is None else str(val).strip()
    if v == "":
        return None
    for fmt in _DATE_FORMATS:
        try:
            return pd.to_datetime(v, format=fmt)
        except (ValueError, TypeError):
            continue
    return None


def parse_price_value(val):
    """Return (number|None, reason). reason: ok/missing/non_numeric/negative/sentinel."""
    v = "" if val is None else str(val).strip().lower()
    if v == "":
        return None, "missing"
    v = re.sub(r"(pkr|rs\.?|rupees?)", "", v).replace(",", "").replace("₨", "").strip()
    try:
        num = float(v)
    except ValueError:
        return None, "non_numeric"
    if num < 0:
        return None, "negative"
    if num == PRICE_SENTINEL:
        return None, "sentinel"
    return num, "ok"


def _clean_space(x):
    return re.sub(r"\s+", " ", str(x).strip())


def _canon(x, mapping):
    s = _clean_space(x)
    return mapping.get(s.lower(), s)


def _canon_area(x):
    s = _clean_space(x)
    k = s.lower().replace("-", " ")
    if k in AREA_MAP:
        return AREA_MAP[k]
    return s  # unknown area: left as typed (never guessed)


def _cat_maps(roles):
    out = []
    for role, mp in (("status", STATUS_MAP), ("city", CITY_MAP), ("method", METHOD_MAP)):
        out += [(c, mp) for c in roles[role]]
    return out


# ------------------------------------------------------- issue detection
def detect_issues(df: pd.DataFrame, customer_ids=None, price_ranges=None) -> dict:
    """Read-only scan. Returns counts of each kind of problem."""
    df = df.drop(columns=["dq_flags"], errors="ignore")
    roles = detect_columns(df)
    iss = {"duplicate_rows": int(df.duplicated().sum())}
    iss["missing_values"] = int(sum(missing_counts(df).values()))
    non_iso = invalid = 0
    for c in roles["date"]:
        for v in df[c]:
            if str(v).strip() == "":
                continue
            if parse_date_value(v) is None:
                invalid += 1
            elif "/" in str(v):
                non_iso += 1
    iss["non_iso_dates"], iss["invalid_dates"] = non_iso, invalid
    reasons = {"negative": 0, "placeholder": 0, "non_numeric": 0, "text_amount": 0}
    for c in roles["price"]:
        for v in df[c]:
            n, r = parse_price_value(v)
            if r == "sentinel":
                reasons["placeholder"] += 1
            elif r in ("negative", "non_numeric"):
                reasons[r] += 1
            elif r == "ok" and not re.fullmatch(r"\s*\d+(\.\d+)?\s*", str(v)):
                reasons["text_amount"] += 1
    iss["price_issues"] = reasons
    inc = sum(int((df[c] != df[c].map(_canon_area)).sum()) for c in roles["area"])
    inc += sum(int((df[c] != df[c].map(lambda x, m=m: _canon(x, m))).sum()) for c, m in _cat_maps(roles))
    iss["inconsistent_text"] = inc
    if customer_ids is not None and "customer_id" in df.columns:
        iss["orphan_customer_ids"] = int((~df["customer_id"].isin(customer_ids)).sum())
    return iss


def total_issues(iss: dict) -> int:
    """Issue count used for before/after charts. Missing values excluded to avoid double counting
    with price problems; missing values are reported separately."""
    pi = iss.get("price_issues", {})
    return (iss.get("duplicate_rows", 0) + iss.get("non_iso_dates", 0) + iss.get("invalid_dates", 0)
            + sum(pi.values()) + iss.get("inconsistent_text", 0) + iss.get("orphan_customer_ids", 0))


# ---------------------------------------------------------------- cleaning
def run_cleaning(df_original, operations=None, price_ranges=None, customer_ids=None) -> dict:
    """Return {'clean_df', 'log', 'summary'}. The input DataFrame is never modified."""
    ops = list(OPERATIONS) if operations is None else [o for o in OPERATIONS if o in operations]
    df = df_original.copy()
    roles = detect_columns(df)
    log, flags = [], {}   # flags: name -> boolean Series (aligned to df.index)

    def add(op, n, outcome, detail):
        log.append({"operation": OPERATIONS.get(op, op), "key": op, "records_affected": int(n),
                    "outcome": outcome, "detail": detail})

    mb = missing_counts(df_original)
    ib = detect_issues(df_original, customer_ids, price_ranges)

    if "text" in ops:
        changed = 0
        for c in df.columns:
            new = df[c].map(_clean_space)
            changed += int((new != df[c]).sum())
            df[c] = new
        for c, m in _cat_maps(roles):
            new = df[c].map(lambda x, m=m: _canon(x, m))
            changed += int((new != df[c]).sum())
            df[c] = new
        add("text", changed, "corrected", "Trimmed whitespace; standardized status / city / payment-method spellings.")

    if "area" in ops:
        changed = 0
        for c in roles["area"]:
            new = df[c].map(_canon_area)
            changed += int((new != df[c]).sum())
            df[c] = new
        add("area", changed, "corrected", "Mapped area spellings, case and spacing to canonical names (dictionary-based).")

    if "dates" in ops:
        changed = invalid = 0
        for c in roles["date"]:
            parsed = df[c].map(parse_date_value)
            sample = df[c].astype(str)
            fmt = "%Y-%m-%d %H:%M:%S" if sample.str.contains(r"\d:\d").any() else "%Y-%m-%d"
            new = parsed.map(lambda d: "" if d is None or pd.isna(d) else d.strftime(fmt))
            was_blank = _blank(df[c])
            bad = (new == "") & ~was_blank
            flags[f"invalid_date:{c}"] = bad
            invalid += int(bad.sum())
            changed += int(((new != df[c]) & (new != "")).sum())
            df[c] = new
        add("dates", changed, "corrected", "Converted to YYYY-MM-DD (day-first for slash dates).")
        if invalid:
            add("dates", invalid, "flagged_unresolved", "Unparseable dates were blanked and flagged.")

    if "prices" in ops:
        changed = flagged = 0
        for c in roles["price"]:
            res = df[c].map(parse_price_value)
            nums, reason = res.map(lambda t: t[0]), res.map(lambda t: t[1])
            new = nums.map(lambda x: "" if x is None or pd.isna(x) else (str(int(x)) if float(x).is_integer() else str(x)))
            changed += int(((new != df[c]) & (reason == "ok")).sum())
            bad = reason.isin(["negative", "sentinel", "non_numeric"])
            flagged += int(bad.sum())
            flags[f"invalid_price:{c}"] = bad
            flags[f"missing_price:{c}"] = reason == "missing"
            df[c] = new
            if price_ranges and "service_id" in df.columns:
                lo = df["service_id"].map(lambda s: price_ranges.get(s, (None, None))[0])
                hi = df["service_id"].map(lambda s: price_ranges.get(s, (None, None))[1])
                v = pd.to_numeric(df[c], errors="coerce")
                flags[f"out_of_catalogue_range:{c}"] = (v < lo) | (v > hi)
        add("prices", changed, "corrected", "Removed 'PKR'/commas; stored valid amounts as plain numbers.")
        add("prices", flagged, "flagged_unresolved",
            "Negative, placeholder (9,999,999) or non-numeric prices set to blank (unknown); real prices are NOT invented.")

    if "missing" in ops:
        any_blank = pd.concat([_blank(df[c]) for c in df.columns], axis=1).any(axis=1)
        for c in roles["email"]:
            flags[f"missing_{c}"] = _blank(df[c])
        add("missing", int(any_blank.sum()), "flagged_unresolved",
            "Rows containing a blank value; kept as missing (never guessed). Price/email gaps are marked in dq_flags.")

    if customer_ids is not None and "customer_id" in df.columns:
        orphan = ~df["customer_id"].isin(customer_ids)
        flags["orphan_customer_id"] = orphan
        add("orphan", orphan.sum(), "flagged_unresolved", "customer_id not found in the customers file; rows kept but flagged.")

    if "duplicates" in ops:
        dup = df.duplicated(keep="first")
        # keep flags aligned with the surviving rows
        flags = {k: v[~dup] for k, v in flags.items()}
        df = df[~dup]
        add("duplicates", int(dup.sum()), "removed", "Exact duplicate rows removed (first occurrence kept).")

    if flags:
        fl = pd.DataFrame(flags).loc[df.index]
        df = df.copy()
        df["dq_flags"] = fl.apply(lambda r: ";".join(k for k, v in r.items() if bool(v)), axis=1)
    df = df.reset_index(drop=True)

    base = df.drop(columns=["dq_flags"], errors="ignore")
    ia = detect_issues(base, customer_ids, price_ranges)
    ma = missing_counts(base)
    return {"clean_df": df, "log": log,
            "summary": build_summary(df, log, mb, ma, ib, ia, len(df_original), ops)}


def build_summary(clean, log, mb, ma, ib, ia, n_before, ops):
    total = lambda outcome: sum(e["records_affected"] for e in log if e["outcome"] == outcome)
    flagged_rows = int((clean["dq_flags"] != "").sum()) if "dq_flags" in clean else 0
    return {
        "records_before": n_before, "records_after": len(clean),
        "duplicates_removed": sum(e["records_affected"] for e in log if e["key"] == "duplicates"),
        "missing_before": sum(mb.values()), "missing_after": sum(ma.values()),
        "missing_by_column_before": mb, "missing_by_column_after": ma,
        "values_standardized": total("corrected"),
        "invalid_values_flagged": sum(e["records_affected"] for e in log
                                      if e["outcome"] == "flagged_unresolved" and e["key"] in ("prices", "dates")),
        "orphan_rows_flagged": sum(e["records_affected"] for e in log if e["key"] == "orphan"),
        "records_with_flags": flagged_rows,
        "records_without_flags": len(clean) - flagged_rows,
        "issues_before": ib, "issues_after": ia,
        "issue_total_before": total_issues(ib), "issue_total_after": total_issues(ia),
        "operations_run": ops,
        "operations_performed": len(ops),
        "log": log,
    }
