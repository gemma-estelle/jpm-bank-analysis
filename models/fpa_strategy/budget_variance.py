"""Model 1: Budget variance. Owner: Tarini (Team A: FP&A / Strategy).

Question: why did JPM's NII come in above its January guidance, and how much was due to
rates vs. growth in balances?

HOW IT WORKS (plain English)
1. GAP: actual full-year NII minus JPM's first guide of the year (from load_guidance).
2. SPLIT THE YEAR-OVER-YEAR CHANGE IN NII into causes, using the rate/volume formula:
       rate effect   = (change in rate)    x last year's average balance
       volume effect = (change in balance) x last year's rate
       mix           = (change in rate) x (change in balance)   (the overlap)
   Done on two sides of the bank:
       - what it EARNS (interest income on loans + securities + cash at other banks), and
       - what it PAYS depositors (interest expense on deposits).
   What JPM pays on everything else it borrows (repo, debt, etc.) is counted in the RATE effect,
   because we have no balances for those liabilities and their cost moves with market rates.
   What is left over (the rate x balance overlap on both sides) is "other".
   This split is exact: the pieces add up to the real change in NII.
3. LINE THE PIECES UP AGAINST THE GAP. First Republic was bought in May 2023, after the
   January guide, so all of its NII is "beat" by definition. The rest of the gap is shared
   across rate / volume / other in the same proportions as the actual year-over-year change.
   THIS STEP IS AN APPROXIMATION: it assumes the January plan had the same mix of drivers
   as what really happened. Stretch goal: replace it with the rate path JPM assumed in January.

ASSUMPTIONS TO TELL THE TEAM
- Average balance = average of the four quarter-end balances (we don't have daily averages).
- Non-deposit funding cost is treated as a rate effect (see step 2). Part of it is really
  balance growth, but we can't separate it with the data we have.
- A shift from cash into loans shows up inside the rate effect (higher average yield), because we
  have no interest income by asset class.
- Earning assets = total loans + securities + deposits with banks. This leaves out trading
  assets and reverse repos, so the "yield" is a proxy and some of the rate effect is really mix.
- Cost of deposits = deposit interest / average TOTAL deposits (same definition as the team's
  cost_of_deposits ratio).
- First Republic NII defaults to $3.0B for 2023. That is JPM's own raise to its 2023 NII guide at
  Investor Day (May 2023), from jpm_guidance.csv. Replace it with the real quarterly
  contribution once the research question is answered.
- JPM's first TOTAL NII guide for 2022 was given in October 2022, not January, so the 2022
  "gap" is not a January-plan variance. It is shown but left out of the headline stats.
"""
from pathlib import Path

import pandas as pd

from pipeline.load import load_financials, load_guidance

try:  # rates are only used for context columns; the model still runs without them
    from pipeline.load import load_rates
except ImportError:  # pragma: no cover
    load_rates = None

SPEC = {
    "name": "budget_variance",
    "description": "Explains the gap between JPM's first full-year NII guidance and actual NII, "
                   "split into the effect of interest rates vs. the effect of balance growth.",
    "params": {
        "bank": "bank ticker; default 'JPM' (guidance data only exists for JPM)",
        "years": "list of fiscal years; default [2022, 2023, 2024, 2025] (years with full actuals)",
        "metric": "'total_nii' or 'nii_ex_markets'; default 'total_nii'. The rate/volume split "
                  "only runs for total_nii (the SEC data has total NII only)",
        "guide": "'first' (January commitment) or 'latest' (last update of the year); default 'first'",
        "first_republic_nii_bn": "dict like {2023: 3.0}: NII added by First Republic, shown as its "
                                 "own bar. Default {2023: 3.0}. Pass {} to not separate it",
        "rate_series": "'fed_funds' or 'dgs2', used for the rate context columns; default 'fed_funds'",
        "chart_year": "year to draw the waterfall for; default = year with the largest gap",
    },
    "returns": "dict with table (list of rows), chart (path to PNG), takeaways (3 sentences)",
}

OUT_DIR = Path("outputs") / "budget_variance"
DEFAULT_FIRST_REPUBLIC = {2023: 3.0}
MIN_CHANGE_BN = 0.5  # if NII barely changed, sharing out the gap is meaningless


def rate_volume(rate0, rate1, bal0, bal1):
    """Split the change in (rate x balance) into rate, volume and mix. Parts add up exactly."""
    rate_effect = (rate1 - rate0) * bal0
    volume_effect = (bal1 - bal0) * rate0
    mix = (rate1 - rate0) * (bal1 - bal0)
    return rate_effect, volume_effect, mix


def _annual_table(bank):
    """One row per full calendar year: average balances, rates and totals (USD millions)."""
    f = load_financials(bank).copy()
    dates = f["period_end"] if "period_end" in f.columns else f.index
    f["year"] = pd.DatetimeIndex(pd.to_datetime(dates)).year
    f["earning_assets"] = (f["total_loans"] + f["securities_total"]
                           + f["deposits_with_banks"].fillna(0))
    a = f.groupby("year").agg(
        quarters=("net_interest_income", "size"),
        nii=("net_interest_income", "sum"),
        dep_interest=("interest_expense_deposits", "sum"),
        total_interest_expense=("total_interest_expense", "sum"),
        avg_deposits=("total_deposits", "mean"),
        avg_assets=("earning_assets", "mean"),
    )
    a["interest_income"] = a["nii"] + a["total_interest_expense"]
    a["dep_cost"] = a["dep_interest"] / a["avg_deposits"]
    a["asset_yield"] = a["interest_income"] / a["avg_assets"]
    return a[a["quarters"] == 4]  # full years only


def _split_year(a, fy, first_republic_bn):
    """Exact split of this year's change in NII vs. last year, in USD billions."""
    p, c = a.loc[fy - 1], a.loc[fy]
    ast_r, ast_v, ast_m = rate_volume(p.asset_yield, c.asset_yield, p.avg_assets, c.avg_assets)
    dep_r, dep_v, dep_m = rate_volume(p.dep_cost, c.dep_cost, p.avg_deposits, c.avg_deposits)
    other_cost = ((c.total_interest_expense - c.dep_interest)
                  - (p.total_interest_expense - p.dep_interest))
    k = 1000.0  # millions -> billions
    # Interest paid on deposits is a cost, so its effects SUBTRACT from NII.
    return {
        "change_bn": (c.nii - p.nii) / k,
        "rate_assets_bn": ast_r / k,         # earning more per dollar of assets
        "rate_deposits_bn": -dep_r / k,      # paying depositors more per dollar (negative)
        "rate_other_funding_bn": -other_cost / k,  # paying more on borrowings, repo, etc. (negative)
        "rate_bn": (ast_r - dep_r - other_cost) / k,
        "volume_bn": (ast_v - dep_v) / k - first_republic_bn,  # growth, with First Republic carved out
        "first_republic_bn": first_republic_bn,
        "other_bn": (ast_m - dep_m) / k,                        # rate x balance overlap
    }


def _rate_context(series):
    """Average policy rate per year, from the shared rates table (optional)."""
    if load_rates is None:
        return {}
    try:
        r = load_rates().copy()
        dates = r["period_end"] if "period_end" in r.columns else r.index
        r["year"] = pd.DatetimeIndex(pd.to_datetime(dates)).year
        return r.groupby("year")[series].mean().to_dict()
    except Exception:
        return {}


def _waterfall(row, path):
    """Draw: first guide -> rates -> balance growth -> (First Republic) -> other -> actual."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return None
    ink, muted, surface = "#0b0b0b", "#52514e", "#fcfcfb"
    total_c, guide_c = "#3a3936", "#9a9893"
    steps = [("Interest rates", row["gap_rate_bn"], "#2a78d6"),
             ("Balance growth", row["gap_volume_bn"], "#eb6834")]
    if row["gap_first_republic_bn"]:
        steps.append(("First Republic", row["gap_first_republic_bn"], "#1baf7a"))
    steps.append(("Other", row["gap_other_bn"], "#c3c2b7"))
    labels = ["January guide"] + [s[0] for s in steps] + ["Actual"]

    fig, ax = plt.subplots(figsize=(9, 5.2), facecolor=surface)
    ax.set_facecolor(surface)
    level = row["guide_bn"]
    floor = (min(row["guide_bn"], row["actual_bn"]) // 10) * 10 - 10
    w = 0.62
    ax.bar(0, level - floor, bottom=floor, width=w, color=guide_c)
    ax.text(0, level + 0.5, f"${level:.1f}B", ha="center", va="bottom", color=ink, fontsize=10)
    x = 1
    for name, val, color in steps:
        bottom = level if val >= 0 else level + val
        ax.bar(x, abs(val), bottom=bottom, width=w, color=color)
        ax.plot([x - 1 + w / 2, x - w / 2], [level, level], color=muted, lw=0.8)
        top = max(level, level + val)
        ax.text(x, top + 0.5, f"{val:+.1f}", ha="center", va="bottom", color=ink, fontsize=10)
        level += val
        x += 1
    ax.plot([x - 1 + w / 2, x - w / 2], [level, level], color=muted, lw=0.8)
    ax.bar(x, row["actual_bn"] - floor, bottom=floor, width=w, color=total_c)
    ax.text(x, row["actual_bn"] + 0.5, f"${row['actual_bn']:.1f}B", ha="center", va="bottom",
            color=ink, fontsize=10)
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels, color=ink, fontsize=10)
    ax.set_ylim(floor, max(row["guide_bn"], row["actual_bn"]) * 1.06)
    ax.set_ylabel("Net interest income ($B)", color=muted)
    ax.tick_params(axis="y", colors=muted)
    ax.grid(axis="y", color="#e4e3df", lw=0.6)
    ax.set_axisbelow(True)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color("#c3c2b7")
    fy = int(row["fiscal_year"])
    fig.suptitle(f"{fy}: JPM's NII beat its January guide by ${row['gap_bn']:.1f}B",
                 x=0.07, ha="left", fontsize=14, color=ink)
    ax.set_title(f"Axis starts at ${floor:.0f}B. Rate/volume split is an approximation "
                 f"(see model notes).", loc="left", fontsize=9, color=muted)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    fig.savefig(path, dpi=160, facecolor=surface)
    plt.close(fig)
    return str(path)


def _takeaways(rows):
    """Three plain-English sentences built from the numbers."""
    jan = [r for r in rows if r["january_guide"]]
    if not jan:
        return []
    out = []
    big = max(jan, key=lambda r: abs(r["gap_bn"]))
    out.append(f"{big['fiscal_year']} was the biggest miss to plan: JPM guided "
               f"${big['guide_bn']:.1f}B in January and delivered ${big['actual_bn']:.1f}B "
               f"({big['gap_bn']:+.1f}B, {big['gap_pct']:+.1f}%).")
    if big.get("gap_rate_bn") is not None:
        parts = {"interest rates": big["gap_rate_bn"], "balance growth": big["gap_volume_bn"],
                 "other": big["gap_other_bn"]}
        if big["gap_first_republic_bn"]:
            parts["First Republic"] = big["gap_first_republic_bn"]
        top = max(parts, key=lambda k: parts[k])
        text = ", ".join(f"{k} {v:+.1f}B" for k, v in parts.items())
        note = ""
        if big["gap_volume_bn"] < 0 and big["gap_first_republic_bn"]:
            note = " Other balance changes were negative because cash and deposits ran down."
        out.append(f"Of that {big['gap_bn']:+.1f}B, roughly: {text}. The biggest piece was {top}.{note} "
                   f"(Approximation: assumes the January plan had the same driver mix as the actual year.)")
    beats = [r for r in jan if r["gap_bn"] > 0]
    avg = sum(r["gap_pct"] for r in jan) / len(jan)
    out.append(f"JPM beat its January total-NII guide in {len(beats)} of {len(jan)} years "
               f"({', '.join(str(r['fiscal_year']) for r in jan)}), by {avg:.1f}% on average. "
               f"It tends to guide low.")
    return out


def run(params: dict) -> dict:
    years = params.get("years", [2022, 2023, 2024, 2025])
    metric = params.get("metric", "total_nii")
    bank = params.get("bank", "JPM")
    which = params.get("guide", "first")
    fr_by_year = params.get("first_republic_nii_bn", DEFAULT_FIRST_REPUBLIC)
    rate_series = params.get("rate_series", "fed_funds")

    g = load_guidance()
    g = g[(g.metric == metric) & g.fiscal_year.isin(years)].sort_values("date_given")
    annual = _annual_table(bank) if metric == "total_nii" else None
    rates = _rate_context(rate_series)

    rows = []
    for fy, x in g.groupby("fiscal_year"):
        fy = int(fy)
        pick = x.iloc[0] if which == "first" else x.iloc[-1]
        actual = x.actual_value.dropna()
        row = {"fiscal_year": fy, "guide_date": str(pick.date_given)[:10],
               "january_guide": pd.to_datetime(pick.date_given).month == 1,
               "guide_bn": float(pick.guidance_value),
               "actual_bn": float(actual.iloc[0]) if len(actual) else None}
        if row["actual_bn"] is None:
            rows.append(row)
            continue
        row["gap_bn"] = round(row["actual_bn"] - row["guide_bn"], 1)
        row["gap_pct"] = round(100 * row["gap_bn"] / row["guide_bn"], 1)
        if fy in rates and fy - 1 in rates:
            row["avg_rate_pct"] = round(rates[fy], 2)
            row["rate_change_pp"] = round(rates[fy] - rates[fy - 1], 2)

        if annual is not None and fy in annual.index and fy - 1 in annual.index:
            s = _split_year(annual, fy, float(fr_by_year.get(fy, 0.0)))
            for k, v in s.items():
                row["yoy_" + k] = round(v, 2)
            fr = s["first_republic_bn"]
            resid_change = s["change_bn"] - fr
            if abs(resid_change) >= MIN_CHANGE_BN:
                scale = (row["gap_bn"] - fr) / resid_change  # share of the actual change that was a surprise
                row["surprise_share_of_change"] = round(scale, 2)
                row["gap_rate_bn"] = round(s["rate_bn"] * scale, 1)
                row["gap_volume_bn"] = round(s["volume_bn"] * scale, 1)
                row["gap_first_republic_bn"] = round(fr, 1)
                row["gap_other_bn"] = round(row["gap_bn"] - row["gap_rate_bn"]
                                            - row["gap_volume_bn"] - row["gap_first_republic_bn"], 1)
        rows.append(row)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(OUT_DIR / "budget_variance_table.csv", index=False)

    split = [r for r in rows if r.get("gap_rate_bn") is not None and r["january_guide"]]
    chart = None
    if split:
        for r in split:  # one waterfall per year
            _waterfall(r, OUT_DIR / f"waterfall_{r['fiscal_year']}.png")
        year = params.get("chart_year")
        target = next((r for r in split if r["fiscal_year"] == year), None) \
            or max(split, key=lambda r: abs(r["gap_bn"]))
        chart = str(OUT_DIR / f"waterfall_{target['fiscal_year']}.png")
    return {"table": rows, "chart": chart,
            "takeaways": _takeaways([r for r in rows if r.get("gap_bn") is not None])}

