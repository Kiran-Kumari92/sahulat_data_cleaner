"""Charts. Matplotlib = static PNG exports; Plotly = interactive dashboard figures."""
from pathlib import Path
import pandas as pd
from src.analyzer import PALETTE, add_numeric_view, area_counts, category_counts, with_service_category
from src.data_cleaner import detect_columns

QUALITY_LABELS = [("duplicate_rows", "Duplicate rows"), ("non_iso_dates", "Non-ISO dates"),
                  ("invalid_dates", "Invalid dates"), ("inconsistent_text", "Inconsistent text"),
                  ("orphan_customer_ids", "Orphan customer IDs")]


def quality_table(summary: dict) -> pd.DataFrame:
    """Before/after issue counts per category (only categories that exist)."""
    ib, ia = summary["issues_before"], summary["issues_after"]
    rows = [(lab, ib.get(k, 0), ia.get(k, 0)) for k, lab in QUALITY_LABELS if k in ib]
    pb, pa = sum(ib["price_issues"].values()), sum(ia["price_issues"].values())
    rows.append(("Invalid prices", pb, pa))
    df = pd.DataFrame(rows, columns=["issue", "Before cleaning", "After cleaning"])
    return df[(df["Before cleaning"] > 0) | (df["After cleaning"] > 0)].reset_index(drop=True)


def _plt():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False})
    return plt


def save_static_charts(clean, summary, out_dir, services=None) -> list:
    """Create PNG charts. Returns list of dicts(path, title, insight). Raises on failure."""
    plt = _plt()
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    res = []
    num = add_numeric_view(clean)
    roles = detect_columns(clean)

    # 1 quality before vs after
    q = quality_table(summary)
    if len(q):
        fig, ax = plt.subplots(figsize=(9, 5)); x = range(len(q)); w = 0.38
        ax.bar([i - w/2 for i in x], q["Before cleaning"], w, label="Before cleaning", color=PALETTE["navy"])
        ax.bar([i + w/2 for i in x], q["After cleaning"], w, label="After cleaning", color=PALETTE["green"])
        ax.set_xticks(list(x)); ax.set_xticklabels(q["issue"], rotation=20, ha="right")
        ax.set_ylabel("Number of records / values"); ax.set_title("Data-quality issues: before vs after cleaning"); ax.legend()
        fig.tight_layout(); p = out / "1_quality_before_after.png"; fig.savefig(p, dpi=150); plt.close(fig)
        res.append({"path": str(p), "title": "Data-quality issues before vs after",
                    "insight": f"Detected issues dropped from {summary['issue_total_before']:,} to {summary['issue_total_after']:,}; the remainder are flagged, not guessed."})
    # 2 area distribution
    a = area_counts(clean)
    if a is not None:
        a = a.sort_values("records")
        fig, ax = plt.subplots(figsize=(9, 5.5))
        ax.barh(a["area"], a["records"], color=PALETTE["green"])
        ax.set_xlabel("Number of records"); ax.set_ylabel("Area"); ax.set_title("Records by area (after standardization)")
        fig.tight_layout(); p = out / "2_area_distribution.png"; fig.savefig(p, dpi=150); plt.close(fig)
        top = a.iloc[-1]
        res.append({"path": str(p), "title": "Records by area", "insight": f"{top['area']} leads with {top['records']:,} records; {len(a)} distinct areas remain after standardization."})
    # 3 price distribution
    if roles["price"]:
        c = roles["price"][0]; v = num[c].dropna()
        if len(v):
            fig, ax = plt.subplots(figsize=(9, 5))
            ax.hist(v, bins=40, color=PALETTE["navy"], edgecolor="white")
            ax.axvline(v.median(), color=PALETTE["green"], lw=2, label=f"Median: PKR {v.median():,.0f}")
            ax.set_xlabel("Price (PKR)"); ax.set_ylabel("Number of records"); ax.set_title("Distribution of valid prices"); ax.legend()
            fig.tight_layout(); p = out / "3_price_distribution.png"; fig.savefig(p, dpi=150); plt.close(fig)
            res.append({"path": str(p), "title": "Price distribution", "insight": f"Half of the {len(v):,} valid prices are below PKR {v.median():,.0f}; placeholders and negatives were excluded."})
    # 4 category / status
    col, cc = category_counts(clean)
    if cc is not None:
        fig, ax = plt.subplots(figsize=(9, 5))
        ax.bar(cc[col], cc["records"], color=PALETTE["green"])
        ax.set_xlabel(col.replace("_", " ").title()); ax.set_ylabel("Number of records"); ax.set_title(f"Records by {col.replace('_', ' ')}")
        fig.tight_layout(); p = out / "4_category_distribution.png"; fig.savefig(p, dpi=150); plt.close(fig)
        res.append({"path": str(p), "title": f"Records by {col}", "insight": f"'{cc.iloc[0][col]}' is the largest group with {cc.iloc[0]['records']:,} records."})
    # 5 price by service category
    joined = with_service_category(num, services)
    if "category" in joined.columns and roles["price"]:
        c = roles["price"][0]; g = joined.groupby("category")[c].median().sort_values()
        if len(g):
            fig, ax = plt.subplots(figsize=(9, 5))
            ax.barh(g.index, g.values, color=PALETTE["navy"])
            ax.set_xlabel("Median price (PKR)"); ax.set_ylabel("Service category"); ax.set_title("Median price by service category")
            fig.tight_layout(); p = out / "5_price_by_category.png"; fig.savefig(p, dpi=150); plt.close(fig)
            res.append({"path": str(p), "title": "Median price by service category", "insight": f"{g.index[-1]} has the highest median price (PKR {g.values[-1]:,.0f})."})
    if not res:
        raise ValueError("No charts could be generated for the available columns.")
    return res


# ---------------- Plotly (dashboard) ----------------
def plotly_layout(fig, title):
    fig.update_layout(title=dict(text=title, font=dict(size=16, color=PALETTE["navy"])),
                      font=dict(family="Inter, Segoe UI, sans-serif", color=PALETTE["text"]),
                      plot_bgcolor="white", paper_bgcolor="white", margin=dict(l=20, r=20, t=60, b=20),
                      legend=dict(orientation="h", y=-0.2))
    fig.update_xaxes(gridcolor="#E2E8F0"); fig.update_yaxes(gridcolor="#E2E8F0")
    return fig
