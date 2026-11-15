"""Calculate the shared ratios from bank_financials.csv.

Usage (run from the repo root, after clean.py; pull_rates.py too for deposit beta):
    python pipeline/metrics.py

Output: data/clean/bank_ratios.csv
    bank, period_end, metric, value, unit

Every formula here is written up in docs/metric_dictionary.md. If you change a
formula, change it in both places so the two sub-teams stay in sync.
"""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from config import CLEAN_DIR  # noqa: E402

# Deposit beta is measured from the quarter before each rate cycle began
HIKING_BASE = "2021-12-31"   # last quarter before the Mar 2022 first hike
EASING_BASE = "2024-06-30"   # last quarter before the Sep 2024 first cut
MIN_RATE_MOVE = 0.50         # skip beta until fed funds has moved >= 50bp (avoids divide-by-tiny)


def avg(s: pd.Series) -> pd.Series:
    """Average balance = (prior quarter-end + this quarter-end) / 2."""
    return (s + s.shift(1)) / 2


def beta(cost: pd.Series, ff: pd.Series, base: str, end: str | None = None) -> pd.Series:
    if base not in cost.index or base not in ff.index:
        return pd.Series(dtype=float)
    window = cost.index[(cost.index > base) & ((cost.index <= end) if end else True)]
    d_cost = cost[window] - cost[base]
    d_ff = ff.reindex(window) - ff[base]
    out = d_cost / d_ff
    return out[d_ff.abs() >= MIN_RATE_MOVE]


def bank_ratios(w: pd.DataFrame, ff: pd.Series | None) -> dict:
    """w: one bank, index = period_end, columns = metrics (USD millions)."""
    r = {}
    revenue = w["net_interest_income"] + w["noninterest_income"]

    r["cost_of_deposits"] = (w["interest_expense_deposits"] * 4 / avg(w["total_deposits"]) * 100, "% annualized")
    r["loan_to_deposit"] = (w["total_loans"] / w["total_deposits"] * 100, "%")
    r["efficiency_ratio"] = (w["noninterest_expense"] / revenue * 100, "%")
    r["liquidity_ratio"] = ((w["cash_total"] + w["securities_total"]) / w["total_deposits"] * 100, "%")
    r["deposit_interest_share"] = (w["interest_expense_deposits"] / w["total_interest_expense"] * 100, "%")
    r["nii_growth_qoq"] = (w["net_interest_income"].pct_change(1, fill_method=None) * 100, "%")
    r["nii_growth_yoy"] = (w["net_interest_income"].pct_change(4, fill_method=None) * 100, "%")
    r["deposit_growth_yoy"] = (w["total_deposits"].pct_change(4, fill_method=None) * 100, "%")

    if ff is not None:
        cost = r["cost_of_deposits"][0]
        r["deposit_beta_hiking"] = (beta(cost, ff, HIKING_BASE, EASING_BASE), "ratio")
        r["deposit_beta_easing"] = (beta(cost, ff, EASING_BASE), "ratio")
    return r


def main():
    fin = pd.read_csv(os.path.join(CLEAN_DIR, "bank_financials.csv"))
    ff_path = os.path.join(CLEAN_DIR, "fed_funds_quarterly.csv")
    ff = None
    if os.path.exists(ff_path):
        ff = pd.read_csv(ff_path).set_index("period_end")["fed_funds_pct"]
    else:
        print("Note: no fed_funds_quarterly.csv yet, so deposit beta is skipped. Run pipeline/pull_rates.py.")

    rows = []
    for bank, g in fin.groupby("bank"):
        w = g.pivot_table(index="period_end", columns="metric", values="value").sort_index()
        for metric, (series, unit) in bank_ratios(w, ff).items():
            for period, val in series.dropna().items():
                rows.append(dict(bank=bank, period_end=period, metric=metric, value=round(val, 3), unit=unit))

    out = pd.DataFrame(rows).sort_values(["bank", "metric", "period_end"])
    path = os.path.join(CLEAN_DIR, "bank_ratios.csv")
    out.to_csv(path, index=False)
    print(f"Saved {path}: {out['bank'].nunique()} bank(s), {out['metric'].nunique()} ratios")


if __name__ == "__main__":
    main()
