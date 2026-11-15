"""Build JPM's guidance-vs-actual table (starting point for the Strategy model).

Usage (run from the repo root, after clean.py):
    python pipeline/guidance.py

Inputs
    data/manual/jpm_guidance_raw.csv     every full-year guidance number JPM gave, one row each
                                         (hand-collected from earnings calls / Investor Days, with source links)
    data/manual/jpm_actuals_manual.csv   actuals that aren't in SEC XBRL (NII ex-Markets, adjusted expense, ROTCE)
    data/clean/bank_financials.csv       total NII actuals come from here (sum of the 4 quarters)

Output
    data/clean/jpm_guidance.csv          each guidance row + actual + miss/beat
    (printed) summary: first guide vs. final guide vs. actual for each year and metric

To add a new guidance update: append a row to jpm_guidance_raw.csv and rerun.
"""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from config import CLEAN_DIR  # noqa: E402

MANUAL_DIR = "data/manual"


def sec_actuals() -> pd.DataFrame:
    """Full-year total NII (USD bn) from bank_financials, only for years with all 4 quarters."""
    fin = pd.read_csv(os.path.join(CLEAN_DIR, "bank_financials.csv"))
    nii = fin[(fin.bank == "JPM") & (fin.metric == "net_interest_income")].copy()
    nii["fiscal_year"] = nii.period_end.str[:4].astype(int)
    g = nii.groupby("fiscal_year")["value"].agg(["sum", "count"])
    g = g[g["count"] == 4]
    return pd.DataFrame({"fiscal_year": g.index, "metric": "total_nii",
                         "actual_value": (g["sum"] / 1000).round(1).values,
                         "actual_source": "bank_financials.csv (SEC 10-K/10-Q, reported basis)"})


def main():
    guide = pd.read_csv(os.path.join(MANUAL_DIR, "jpm_guidance_raw.csv"))
    manual = pd.read_csv(os.path.join(MANUAL_DIR, "jpm_actuals_manual.csv")).rename(
        columns={"source_url": "actual_source", "notes": "actual_notes"})
    actuals = pd.concat([sec_actuals(), manual], ignore_index=True)

    df = guide.merge(actuals[["fiscal_year", "metric", "actual_value", "actual_source"]],
                     on=["fiscal_year", "metric"], how="left")
    df["actual_minus_guide"] = (df.actual_value - df.guidance_value).round(1)
    df["actual_vs_guide_pct"] = (df.actual_minus_guide / df.guidance_value * 100).round(1)
    # sequence of guidance within each year/metric: 1 = first guide given
    df = df.sort_values(["fiscal_year", "metric", "date_given"])
    df["guide_number"] = df.groupby(["fiscal_year", "metric"]).cumcount() + 1
    df["change_vs_prior_guide"] = df.groupby(["fiscal_year", "metric"])["guidance_value"].diff().round(1)

    cols = ["date_given", "event", "fiscal_year", "metric", "guide_number", "guidance_value",
            "change_vs_prior_guide", "actual_value", "actual_minus_guide", "actual_vs_guide_pct",
            "verified", "notes", "source_url", "actual_source"]
    out = df[cols].sort_values(["date_given", "metric"])
    path = os.path.join(CLEAN_DIR, "jpm_guidance.csv")
    out.to_csv(path, index=False)
    print(f"Saved {path}: {len(out)} guidance rows\n")

    # Summary: first vs final guide vs actual
    s = df.groupby(["fiscal_year", "metric"]).agg(
        first_guide=("guidance_value", "first"), final_guide=("guidance_value", "last"),
        n_updates=("guidance_value", "size"), actual=("actual_value", "first")).reset_index()
    s["actual_vs_first_pct"] = ((s.actual - s.first_guide) / s.first_guide * 100).round(1)
    print("USD bn (ROTCE in %). Total NII actual is reported basis; JPM guides on a managed basis (~$0.5bn higher).")
    print(s.to_string(index=False))


if __name__ == "__main__":
    main()
