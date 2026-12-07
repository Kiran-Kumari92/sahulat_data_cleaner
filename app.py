"""SAHULAT DATA INTELLIGENCE - Streamlit dashboard.  Run: streamlit run app.py"""
import hashlib
import json
import tempfile
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.analyzer import PALETTE, add_numeric_view, area_counts, category_counts, generate_insights, profile_columns, with_service_category
from src.data_cleaner import OP_HELP, OPERATIONS, detect_columns, detect_issues, run_cleaning, total_issues
from src.data_loader import DataLoadError, load_csv
from src.exporter import build_zip, report_dict, summary_table
from src.visualizer import plotly_layout, quality_table, save_static_charts

ROOT = Path(__file__).resolve().parent
SAMPLE = ROOT / "data" / "original" / "bookings_messy.csv"
CUSTOMERS = ROOT / "data" / "original" / "customers_messy.csv"
SERVICES = ROOT / "data" / "original" / "services_reference.csv"
NAV = [("Dashboard Overview", "📊"), ("Dataset Explorer", "🗂️"), ("Data Cleaning", "🧹"),
       ("Analytics & Insights", "📈"), ("Data Quality Report", "✅"), ("Export Center", "📦"), ("About Project", "ℹ️")]

st.set_page_config(page_title="Sahulat Data Intelligence", page_icon="🟢", layout="wide")

CSS = f"""
<style>
.stApp {{ background:{PALETTE['bg']}; }}
#MainMenu, footer, header[data-testid="stHeader"] {{ visibility:hidden; height:0; }}
.block-container {{ padding-top:1.2rem; padding-bottom:3rem; max-width:1250px; }}
section[data-testid="stSidebar"] {{ background:{PALETTE['navy']}; }}
section[data-testid="stSidebar"] * {{ color:#E2E8F0; }}
section[data-testid="stSidebar"] .stRadio label {{ padding:6px 10px; border-radius:8px; }}
section[data-testid="stSidebar"] .stRadio label:hover {{ background:rgba(255,255,255,.08); }}
.brand {{ font-size:1.25rem; font-weight:800; color:#fff; letter-spacing:.3px; }}
.brand span {{ color:#4ADE80; }}
.brand-sub {{ font-size:.75rem; color:#94A3B8; margin-bottom:1rem; }}
.hdr {{ background:#fff; border:1px solid #E2E8F0; border-radius:14px; padding:16px 22px; margin-bottom:18px;
        display:flex; justify-content:space-between; align-items:center; box-shadow:0 1px 3px rgba(20,43,67,.06); flex-wrap:wrap; gap:10px; }}
.hdr h1 {{ margin:0; font-size:1.45rem; color:{PALETTE['navy']}; }}
.hdr p {{ margin:2px 0 0; color:{PALETTE['muted']}; font-size:.9rem; }}
.pill {{ display:inline-block; padding:4px 12px; border-radius:999px; font-size:.78rem; font-weight:600; }}
.pill.ok {{ background:{PALETTE['light_green']}; color:{PALETTE['green']}; }}
.pill.warn {{ background:#FEF3C7; color:#92400E; }}
.pill.off {{ background:#E2E8F0; color:{PALETTE['muted']}; }}
.ds {{ color:{PALETTE['muted']}; font-size:.82rem; margin-right:8px; }}
.kpi {{ min-height:118px; background:#fff; border:1px solid #E2E8F0; border-radius:14px; padding:16px 18px; box-shadow:0 1px 3px rgba(20,43,67,.06); height:100%; }}
.kpi .l {{ color:{PALETTE['muted']}; font-size:.78rem; font-weight:600; text-transform:uppercase; letter-spacing:.4px; }}
.kpi .v {{ color:{PALETTE['navy']}; font-size:1.7rem; font-weight:800; margin-top:4px; }}
.kpi .s {{ color:{PALETTE['muted']}; font-size:.75rem; }}
.kpi.g {{ border-top:3px solid {PALETTE['green']}; }} .kpi.n {{ border-top:3px solid {PALETTE['navy']}; }} .kpi.a {{ border-top:3px solid {PALETTE['amber']}; }}
.card {{ background:#fff; border:1px solid #E2E8F0; border-radius:14px; padding:16px 20px; margin-bottom:14px; box-shadow:0 1px 3px rgba(20,43,67,.06); }}
.card h4 {{ margin:0 0 6px; color:{PALETTE['navy']}; }}
.insight {{ background:{PALETTE['light_green']}; border-left:4px solid {PALETTE['green']}; padding:10px 14px; border-radius:8px; color:{PALETTE['text']}; font-size:.9rem; margin:-4px 0 16px; }}
.empty {{ text-align:center; background:#fff; border:2px dashed #CBD5E1; border-radius:16px; padding:48px 20px; }}
.empty h3 {{ color:{PALETTE['navy']}; }} .empty p {{ color:{PALETTE['muted']}; }}
.stButton>button, .stDownloadButton>button {{ border-radius:10px; font-weight:600; border:1px solid #CBD5E1; }}
.stButton>button[kind="primary"], .stDownloadButton>button[kind="primary"] {{ background:{PALETTE['green']}; border-color:{PALETTE['green']}; color:#fff; }}
</style>"""
st.markdown(CSS, unsafe_allow_html=True)

# ---------------------------------------------------------------- state
DEFAULTS = {"df": None, "name": None, "key": None, "result": None, "ops_used": [], "preview": None,
            "charts": None, "activity": []}
for k, v in DEFAULTS.items():
    st.session_state.setdefault(k, v)


@st.cache_data(show_spinner=False)
def reference_data():
    ids, ranges, services = None, None, None
    try:
        ids = set(load_csv(CUSTOMERS)["customer_id"])
    except Exception:
        pass
    try:
        services = pd.read_csv(SERVICES)
        ranges = {r.service_id: (r.min_price_pkr, r.max_price_pkr) for r in services.itertuples()}
    except Exception:
        pass
    return ids, ranges, services


def set_dataset(df, name):
    """Install a dataset and reset everything derived from the previous one."""
    key = hashlib.md5(pd.util.hash_pandas_object(df, index=False).values.tobytes()).hexdigest()
    if key == st.session_state.key:
        return
    st.session_state.update(df=df, name=name, key=key, result=None, ops_used=[], preview=None, charts=None,
                            activity=[f"Loaded {name} ({len(df):,} rows)"])


def header(title, desc):
    name, df, res = st.session_state.name, st.session_state.df, st.session_state.result
    if df is None:
        pill = '<span class="pill off">No dataset</span>'
    elif res is None:
        pill = '<span class="pill warn">Loaded · not cleaned</span>'
    else:
        pill = '<span class="pill ok">Cleaned</span>'
    st.markdown(f'<div class="hdr"><div><h1>{title}</h1><p>{desc}</p></div>'
                f'<div><span class="ds">Dataset: <b>{name or "—"}</b></span>{pill}</div></div>', unsafe_allow_html=True)


def kpi(col, label, value, sub="", cls="n"):
    col.markdown(f'<div class="kpi {cls}"><div class="l">{label}</div><div class="v">{value}</div><div class="s">{sub}</div></div>', unsafe_allow_html=True)


def empty_state():
    st.markdown('<div class="empty"><h3>No dataset loaded yet</h3><p>Upload a messy Sahulat CSV, or load the bundled sample, to begin.<br>'
                'Flow: Upload → Explore problems → Choose operations → Preview → Clean → Review → Download.</p></div>', unsafe_allow_html=True)
    st.write("")
    loader_widgets("empty")


def loader_widgets(prefix):
    c1, c2 = st.columns([2, 1])
    up = c1.file_uploader("Upload a CSV", type=["csv"], key=f"up_{prefix}")
    if up is not None:
        try:
            set_dataset(load_csv(up), up.name)
            st.success(f"Loaded {up.name}")
        except DataLoadError as exc:
            st.error(str(exc))
    c2.write(""); c2.write("")
    if c2.button("Load bundled sample (bookings_messy.csv)", key=f"s_{prefix}", type="primary"):
        try:
            set_dataset(load_csv(SAMPLE), "bookings_messy.csv")
            st.rerun()
        except DataLoadError as exc:
            st.error(str(exc))


def current_issues():
    ids, ranges, _ = reference_data()
    return detect_issues(st.session_state.df, ids, ranges)


def static_chart_files():
    """Create PNG charts once per cleaning result."""
    res = st.session_state.result
    if st.session_state.charts is None:
        _, _, services = reference_data()
        out = Path(tempfile.mkdtemp()) / "charts"
        st.session_state.charts = save_static_charts(res["clean_df"], res["summary"], out, services)
    return st.session_state.charts


# ---------------------------------------------------------------- sidebar
with st.sidebar:
    st.markdown('<div class="brand">SAHULAT <span>DATA</span> INTELLIGENCE</div><div class="brand-sub">Smart Data Cleaning & Analytics Platform</div>', unsafe_allow_html=True)
    page = st.radio("Navigation", [f"{i}  {n}" for n, i in NAV], label_visibility="collapsed").split("  ", 1)[1]
    st.markdown("---")
    st.caption("Synthetic competition data. Original files are never modified.")

df, res = st.session_state.df, st.session_state.result

# ================================================================ OVERVIEW
if page == "Dashboard Overview":
    header("Dashboard Overview", "Live data-quality health of the loaded dataset")
    if df is None:
        empty_state()
    else:
        iss = current_issues()
        s = res["summary"] if res else None
        c = st.columns(6)
        kpi(c[0], "Total records", f"{len(df):,}", "original file", "n")
        kpi(c[1], "Cleaned records", f"{s['records_after']:,}" if s else "—", "after cleaning" if s else "run cleaning", "g")
        kpi(c[2], "Duplicates detected", f"{iss['duplicate_rows']:,}", "exact duplicate rows", "a")
        kpi(c[3], "Missing values", f"{iss['missing_values']:,}", "blank cells (original)", "a")
        kpi(c[4], "Data-quality issues", f"{(s['issue_total_before'] if s else total_issues(iss)):,}",
            f"{s['issue_total_after']:,} remain" if s else "detected", "a")
        kpi(c[5], "Operations performed", f"{s['operations_performed']}" if s else "0", "of 6 available", "g")
        st.write("")
        l, r = st.columns([3, 2])
        with l:
            if s:
                q = quality_table(s).melt("issue", var_name="Stage", value_name="Count")
                fig = px.bar(q, y="issue", x="Count", color="Stage", barmode="group", orientation="h",
                             color_discrete_map={"Before cleaning": PALETTE["navy"], "After cleaning": PALETTE["green"]})
                fig.update_yaxes(title=None); fig.update_xaxes(title="Records / values")
                st.plotly_chart(plotly_layout(fig, "Before vs after cleaning"), width='stretch')
            else:
                st.markdown('<div class="card"><h4>Before vs after</h4>Run the cleaning pipeline to see the comparison.</div>', unsafe_allow_html=True)
        with r:
            st.markdown(f'<div class="card"><h4>Dataset summary</h4>Rows: <b>{len(df):,}</b><br>Columns: <b>{df.shape[1]}</b><br>'
                        f'Columns: {", ".join(df.columns[:8])}{"…" if df.shape[1] > 8 else ""}</div>', unsafe_allow_html=True)
            act = "".join(f"<li>{a}</li>" for a in st.session_state.activity[-6:][::-1])
            st.markdown(f'<div class="card"><h4>Recent cleaning activity</h4><ul style="margin:0;padding-left:18px">{act}</ul></div>', unsafe_allow_html=True)
        st.markdown("##### Key insights")
        if res:
            _, _, services = reference_data()
            for t in generate_insights(res["clean_df"], res["summary"], services):
                st.markdown(f'<div class="insight">{t}</div>', unsafe_allow_html=True)
        else:
            st.info(f"Detected so far: {iss['duplicate_rows']} duplicate rows, {iss['non_iso_dates']} non-ISO dates, "
                    f"{sum(iss['price_issues'].values())} price problems, {iss['inconsistent_text']} inconsistent text values. Go to **Data Cleaning**.")

# ================================================================ EXPLORER
elif page == "Dataset Explorer":
    header("Dataset Explorer", "Upload, search and profile the original and cleaned data")
    with st.expander("Upload or replace dataset", expanded=df is None):
        loader_widgets("exp")
    df = st.session_state.df
    if df is None:
        empty_state()
    else:
        views = ["Original"] + (["Cleaned"] if res else [])
        view = st.radio("Dataset version", views, horizontal=True)
        data = df if view == "Original" else res["clean_df"]
        t1, t2, t3, t4 = st.tabs(["Preview & search", "Columns & missing values", "Duplicates", "Summaries"])
        with t1:
            q = st.text_input("Search any column", "")
            fcols = st.multiselect("Filter columns shown", list(data.columns), default=list(data.columns))
            view_df = data
            if q:
                mask = data.astype(str).apply(lambda col: col.str.contains(q, case=False, regex=False)).any(axis=1)
                view_df = data[mask]
            catcols = [c for c in data.columns if 1 < data[c].nunique() <= 20]
            if catcols:
                fc = st.selectbox("Filter by category column", ["(none)"] + catcols)
                if fc != "(none)":
                    vals = st.multiselect(f"{fc} values", sorted(data[fc].unique()))
                    if vals:
                        view_df = view_df[view_df[fc].isin(vals)]
            st.caption(f"{len(view_df):,} of {len(data):,} rows")
            st.dataframe(view_df[fcols].head(1000) if fcols else view_df.head(1000), width='stretch', height=380)
        with t2:
            prof = profile_columns(data.drop(columns=["dq_flags"], errors="ignore"))
            st.dataframe(prof, width='stretch', hide_index=True)
            m = prof[prof["missing"] > 0]
            if len(m):
                fig = px.bar(m, x="column", y="missing", color_discrete_sequence=[PALETTE["green"]], hover_data=["missing_%"])
                st.plotly_chart(plotly_layout(fig, "Missing values by column"), width='stretch')
            else:
                st.success("No missing values in this version of the data.")
        with t3:
            base = data.drop(columns=["dq_flags"], errors="ignore")
            dups = base[base.duplicated(keep=False)].sort_values(list(base.columns[:1]))
            st.write(f"**{int(base.duplicated().sum())}** duplicate rows beyond the first occurrence ({len(dups)} rows involved).")
            if len(dups):
                st.dataframe(dups.head(500), width='stretch', height=300)
        with t4:
            base = data.drop(columns=["dq_flags"], errors="ignore")
            numv = add_numeric_view(base)
            pc = detect_columns(base)["price"]
            if pc:
                st.write("**Numeric summary**"); st.dataframe(numv[pc].describe().T, width='stretch')
            cat = [c for c in base.columns if 1 < base[c].nunique() <= 20]
            if cat:
                pick = st.selectbox("Categorical summary", cat)
                st.dataframe(base[pick].value_counts().rename_axis(pick).reset_index(name="count"), width='stretch', hide_index=True)

# ================================================================ CLEANING
elif page == "Data Cleaning":
    header("Data Cleaning", "Select operations, preview impact, then apply")
    if df is None:
        empty_state()
    else:
        ids, ranges, services = reference_data()
        if st.session_state.preview is None:
            with st.spinner("Scanning dataset for each operation…"):
                pv = {}
                for op in OPERATIONS:
                    r = run_cleaning(df, [op], ranges, ids)
                    pv[op] = [e for e in r["log"] if e["key"] == op]
                st.session_state.preview = pv
        pv = st.session_state.preview
        st.markdown("##### Choose operations")
        chosen = []
        for op, label in OPERATIONS.items():
            entries = pv[op]
            parts = [f"{e['records_affected']:,} {e['outcome'].replace('_', ' ')}" for e in entries]
            c1, c2 = st.columns([1, 3])
            if c1.checkbox(label, value=True, key=f"op_{op}"):
                chosen.append(op)
            c2.markdown(f"<div style='font-size:.88rem;color:{PALETTE['muted']}'>{OP_HELP[op]}<br><b style='color:{PALETTE['navy']}'>Preview: {' · '.join(parts)}</b></div>", unsafe_allow_html=True)
        if st.checkbox("Show a sample of changes before applying (original → cleaned)", value=False):
            if chosen:
                trial = run_cleaning(df, chosen, ranges, ids)["clean_df"]
                cols = [c for c in df.columns if c in trial.columns]
                merged = df.reset_index(drop=True).drop_duplicates(subset=[df.columns[0]]).merge(
                    trial, on=df.columns[0], suffixes=("_original", "_cleaned"))
                diff = pd.Series(False, index=merged.index)
                for c in cols[1:]:
                    diff |= merged[f"{c}_original"] != merged[f"{c}_cleaned"]
                sample = merged[diff].head(8)
                if len(sample):
                    st.dataframe(sample[[df.columns[0]] + [f"{c}_{t}" for c in cols[1:] for t in ("original", "cleaned")
                                                           if merged[f"{c}_original"].ne(merged[f"{c}_cleaned"]).any()]],
                                 width="stretch")
                else:
                    st.info("Selected operations would not change any cell values (they may only remove or flag rows).")
            else:
                st.info("Select at least one operation.")
        if res and set(st.session_state.ops_used) == set(chosen):
            st.info("These exact operations were already applied; clicking again would only reproduce the same result.")
        if st.button("🧹 CLEAN DATA", type="primary", disabled=not chosen):
            prog = st.progress(0, text="Starting…")
            try:
                for i, op in enumerate(chosen):
                    prog.progress(int(100 * (i + 1) / (len(chosen) + 1)), text=f"Preparing: {OPERATIONS[op]}")
                result = run_cleaning(df, chosen, ranges, ids)   # always from ORIGINAL df: no double cleaning
                prog.progress(100, text="Done")
                st.session_state.update(result=result, ops_used=chosen, charts=None)
                st.session_state.activity.append(f"Cleaned with {len(chosen)} operation(s): {result['summary']['records_before']:,} → {result['summary']['records_after']:,} rows")
                st.success("Cleaning complete. Results below; all pages now show the updated metrics.")
                res = result
            except Exception as exc:
                st.error(f"Cleaning failed: {exc}")
        if res:
            st.markdown("##### Results")
            out = pd.DataFrame(res["log"])[["operation", "records_affected", "outcome", "detail"]]
            out["outcome"] = out["outcome"].map({"corrected": "✅ corrected", "removed": "🗑️ removed", "flagged_unresolved": "⚠️ flagged / unresolved"})
            st.dataframe(out, width='stretch', hide_index=True)
            st.caption("Flagged values were NOT fixed: they are kept as missing and listed in the dq_flags column.")

# ================================================================ ANALYTICS
elif page == "Analytics & Insights":
    header("Analytics & Insights", "Interactive charts built from the actual data")
    if df is None:
        empty_state()
    elif res is None:
        st.warning("Run the cleaning pipeline first so charts reflect cleaned data."); 
    else:
        clean, s = res["clean_df"], res["summary"]
        _, _, services = reference_data()
        num = add_numeric_view(clean.drop(columns=["dq_flags"], errors="ignore"))
        roles = detect_columns(clean)
        q = quality_table(s)
        fig = go.Figure()
        fig.add_bar(x=q["issue"], y=q["Before cleaning"], name="Before cleaning", marker_color=PALETTE["navy"])
        fig.add_bar(x=q["issue"], y=q["After cleaning"], name="After cleaning", marker_color=PALETTE["green"])
        fig.update_layout(barmode="group", xaxis_title="Issue type", yaxis_title="Records / values")
        st.plotly_chart(plotly_layout(fig, "1. Data-quality issues: before vs after"), width='stretch')
        st.markdown(f'<div class="insight">Detected issues fell from {s["issue_total_before"]:,} to {s["issue_total_after"]:,}. Remaining items are flagged, not guessed.</div>', unsafe_allow_html=True)
        a = area_counts(clean)
        if a is not None:
            fig = px.bar(a.sort_values("records"), x="records", y="area", orientation="h", color_discrete_sequence=[PALETTE["green"]])
            fig.update_layout(xaxis_title="Number of records", yaxis_title="Area")
            st.plotly_chart(plotly_layout(fig, "2. Records by area"), width='stretch')
            t = a.iloc[0]
            st.markdown(f'<div class="insight">{t["area"]} has the most records: {t["records"]:,} ({100*t["records"]/len(clean):.1f}%). {len(a)} distinct areas after standardization.</div>', unsafe_allow_html=True)
        if roles["price"]:
            pc = roles["price"][0]; v = num[pc].dropna()
            if len(v):
                fig = px.histogram(num.dropna(subset=[pc]), x=pc, nbins=40, color_discrete_sequence=[PALETTE["navy"]])
                fig.add_vline(x=v.median(), line_color=PALETTE["green"], annotation_text=f"Median {v.median():,.0f}")
                fig.update_layout(xaxis_title="Price (PKR)", yaxis_title="Number of records")
                st.plotly_chart(plotly_layout(fig, "3. Price distribution (valid prices only)"), width='stretch')
                st.markdown(f'<div class="insight">Median price is PKR {v.median():,.0f}; {len(v):,} valid prices analysed ({int(num[pc].isna().sum()):,} unknown excluded).</div>', unsafe_allow_html=True)
        col, cc = category_counts(clean)
        if cc is not None:
            fig = px.pie(cc, names=col, values="records", hole=.55, color_discrete_sequence=[PALETTE["green"], PALETTE["navy"], "#4ADE80", "#64748B", "#D97706"])
            st.plotly_chart(plotly_layout(fig, f"4. Records by {col}"), width='stretch')
            st.markdown(f'<div class="insight">"{cc.iloc[0][col]}" is the most common {col} ({100*cc.iloc[0]["records"]/len(clean):.1f}%).</div>', unsafe_allow_html=True)
        joined = with_service_category(num, services)
        if "category" in joined.columns and roles["price"]:
            g = joined.groupby("category")[roles["price"][0]].median().reset_index()
            fig = px.bar(g.sort_values(roles["price"][0]), x=roles["price"][0], y="category", orientation="h", color_discrete_sequence=[PALETTE["navy"]])
            fig.update_layout(xaxis_title="Median price (PKR)", yaxis_title="Service category")
            st.plotly_chart(plotly_layout(fig, "5. Median price by service category"), width='stretch')
            top = g.sort_values(roles["price"][0]).iloc[-1]
            st.markdown(f'<div class="insight">{top["category"]} has the highest median price (PKR {top[roles["price"][0]]:,.0f}).</div>', unsafe_allow_html=True)
        mb, ma = s["missing_by_column_before"], s["missing_by_column_after"]
        md = pd.DataFrame({"column": list(mb), "Before": list(mb.values()), "After": [ma.get(k, 0) for k in mb]})
        md = md[(md.Before > 0) | (md.After > 0)]
        if len(md):
            fig = px.bar(md.melt("column", var_name="Stage", value_name="Missing"), x="column", y="Missing", color="Stage", barmode="group",
                         color_discrete_map={"Before": PALETTE["navy"], "After": PALETTE["green"]})
            st.plotly_chart(plotly_layout(fig, "6. Missing values by column"), width='stretch')
            st.markdown(f'<div class="insight">Missing values went from {s["missing_before"]:,} to {s["missing_after"]:,}. They can rise because invalid prices (negative / placeholder) are set to unknown rather than invented.</div>', unsafe_allow_html=True)

# ================================================================ REPORT
elif page == "Data Quality Report":
    header("Data Quality Report", "What was fixed, removed and left unresolved")
    if res is None:
        (empty_state() if df is None else st.warning("Run the cleaning pipeline to generate the report."))
    else:
        s = res["summary"]
        c = st.columns(4)
        kpi(c[0], "Original records", f"{s['records_before']:,}", "", "n")
        kpi(c[1], "Cleaned records", f"{s['records_after']:,}", "", "g")
        kpi(c[2], "Duplicates removed", f"{s['duplicates_removed']:,}", "records removed", "a")
        kpi(c[3], "Operations performed", s["operations_performed"], "", "g")
        st.write("")
        c = st.columns(4)
        kpi(c[0], "Values corrected", f"{s['values_standardized']:,}", "standardized / converted", "g")
        kpi(c[1], "Invalid values flagged", f"{s['invalid_values_flagged']:,}", "set to missing, unresolved", "a")
        kpi(c[2], "Orphan IDs flagged", f"{s['orphan_rows_flagged']:,}", "kept, unresolved", "a")
        kpi(c[3], "Missing values", f"{s['missing_before']:,} → {s['missing_after']:,}", "before → after", "n")
        st.markdown("##### Corrected vs removed vs unresolved")
        lg = pd.DataFrame(s["log"])
        lg["category"] = lg["outcome"].map({"corrected": "Corrected", "removed": "Removed", "flagged_unresolved": "Unresolved (flagged)"})
        fig = px.bar(lg, x="operation", y="records_affected", color="category", color_discrete_map={"Corrected": PALETTE["green"], "Removed": PALETTE["navy"], "Unresolved (flagged)": PALETTE["amber"]})
        fig.update_layout(xaxis_title=None, yaxis_title="Records affected")
        st.plotly_chart(plotly_layout(fig, "Cleaning outcomes by operation"), width='stretch')
        st.dataframe(lg[["operation", "records_affected", "category", "detail"]], width='stretch', hide_index=True)
        st.markdown("##### Issues before vs after")
        st.dataframe(quality_table(s), width='stretch', hide_index=True)
        st.markdown(f'<div class="insight">Remaining after cleaning: {s["issue_total_after"]} detected issues and {s["records_with_flags"]:,} flagged records. '
                    f'{s["records_without_flags"]:,} records have no flags. Missing values can increase because invalid prices become unknown.</div>', unsafe_allow_html=True)
        _, _, services = reference_data()
        ins = generate_insights(res["clean_df"], s, services)
        st.download_button("Generate & download report (JSON)", json.dumps(report_dict(st.session_state.name, s, ins), indent=2, default=str),
                           file_name="sahulat_quality_report.json", mime="application/json", type="primary")

# ================================================================ EXPORT
elif page == "Export Center":
    header("Export Center", "Download cleaned data, reports and charts")
    if df is None:
        empty_state()
    else:
        stem = Path(st.session_state.name).stem.replace("_messy", "")
        c1, c2 = st.columns(2)
        with c1:
            st.markdown('<div class="card"><h4>Original CSV</h4>The untouched uploaded dataset.</div>', unsafe_allow_html=True)
            st.download_button("Download original CSV", df.to_csv(index=False), f"{stem}_original.csv", "text/csv")
        with c2:
            st.markdown('<div class="card"><h4>Cleaned CSV</h4>Cleaned data including the dq_flags column.</div>', unsafe_allow_html=True)
            if res:
                st.download_button("Download cleaned CSV", res["clean_df"].to_csv(index=False), f"{stem}_cleaned.csv", "text/csv", type="primary")
            else:
                st.button("Download cleaned CSV", disabled=True, help="Run cleaning first")
        c3, c4 = st.columns(2)
        with c3:
            st.markdown('<div class="card"><h4>Data-quality report (JSON)</h4>Full statistics, cleaning log and insights.</div>', unsafe_allow_html=True)
            if res:
                _, _, services = reference_data()
                ins = generate_insights(res["clean_df"], res["summary"], services)
                rj = json.dumps(report_dict(st.session_state.name, res["summary"], ins), indent=2, default=str)
                st.download_button("Download report JSON", rj, f"{stem}_quality_report.json", "application/json")
            else:
                st.button("Download report JSON", disabled=True, help="Run cleaning first")
        with c4:
            st.markdown('<div class="card"><h4>Summary report (CSV)</h4>Key before/after metrics in one table.</div>', unsafe_allow_html=True)
            if res:
                st.download_button("Download summary CSV", summary_table(res["summary"]).to_csv(index=False), f"{stem}_summary.csv", "text/csv")
            else:
                st.button("Download summary CSV", disabled=True, help="Run cleaning first")
        st.markdown('<div class="card"><h4>Charts (PNG) and complete results (ZIP)</h4>Static PNG charts and one ZIP with everything above.</div>', unsafe_allow_html=True)
        if res:
            try:
                with st.spinner("Rendering charts…"):
                    charts = static_chart_files()
                cols = st.columns(3)
                for i, ch in enumerate(charts):
                    with open(ch["path"], "rb") as f:
                        cols[i % 3].download_button(f"PNG: {ch['title']}", f.read(), Path(ch["path"]).name, "image/png", key=f"png{i}")
                files = {f"{stem}_original.csv": df.to_csv(index=False).encode(), f"{stem}_cleaned.csv": res["clean_df"].to_csv(index=False).encode(),
                         f"{stem}_quality_report.json": rj.encode(), f"{stem}_summary.csv": summary_table(res["summary"]).to_csv(index=False).encode()}
                for ch in charts:
                    files[f"charts/{Path(ch['path']).name}"] = Path(ch["path"]).read_bytes()
                st.download_button("📦 Download complete results (ZIP)", build_zip(files), f"{stem}_results.zip", "application/zip", type="primary")
            except Exception as exc:
                st.error(f"Chart export failed: {exc}")
        else:
            st.info("Charts and the ZIP become available after cleaning.")

# ================================================================ ABOUT
else:
    header("About Project", "Sahulat Python AI & Data Science challenge — Data Cleaning track")
    st.markdown("""
<div class="card"><h4>Problem</h4>Sahulat is a proposed Pakistani super app for booking, paying for and tracking everyday services. Its booking data arrives with duplicates, mixed date formats, missing or invalid prices, inconsistent spellings and orphan references, which makes reports unreliable.</div>
<div class="card"><h4>Solution</h4>This platform loads a messy CSV, detects problems, applies transparent cleaning rules, reports exactly what was corrected, removed or left unresolved, and exports clean data plus reports. Missing prices are never invented.</div>
<div class="card"><h4>Built with</h4>Python · Pandas · NumPy · Plotly · Matplotlib · Streamlit. Runs fully offline; no external APIs.</div>
<div class="card"><h4>Data & AI assistance</h4>All data is synthetic and supplied for the competition. The code was developed with AI coding assistance (Claude) and reviewed by the author.</div>
""", unsafe_allow_html=True)
