"""Model 1: Budget variance. Owner: Tarini (Team A: FP&A / Strategy).

Question: why did JPM's NII come in above its January guidance, and how much was due to
rates vs. growth in balances?

STARTER: run() already returns, per year, JPM's first total-NII guide, the actual, and the gap.
TODO (Tarini): split each year's change in deposit interest expense into a rate effect
(change in cost x last year's average deposits) and a volume effect (change in average deposits
x last year's cost), build the waterfall chart (first guide -> effects -> actual), 3 takeaways.
"""
from pipeline.load import load_guidance

SPEC = {
    "name": "budget_variance",
    "description": "Explains the gap between JPM's first full-year NII guidance and actual NII, "
                   "split into the effect of interest rates vs. the effect of balance growth.",
    "params": {
        "years": "list of fiscal years; default [2022, 2023, 2024, 2025] (years with full actuals)",
        "metric": "'total_nii' or 'nii_ex_markets'; default 'total_nii'",
    },
    "returns": "table of first guide, actual, gap and its rate/volume parts per year, "
               "a waterfall chart path, 3 takeaways",
}


def run(params: dict) -> dict:
    years = params.get("years", [2022, 2023, 2024, 2025])
    metric = params.get("metric", "total_nii")
    g = load_guidance()
    g = g[(g.metric == metric) & g.fiscal_year.isin(years)].sort_values("date_given")
    rows = []
    for fy, x in g.groupby("fiscal_year"):
        first, actual = x.iloc[0], x.actual_value.dropna()
        rows.append({"fiscal_year": int(fy), "first_guide_bn": float(first.guidance_value),
                     "actual_bn": float(actual.iloc[0]) if len(actual) else None,
                     "gap_bn": round(float(actual.iloc[0]) - float(first.guidance_value), 1) if len(actual) else None})
    return {"table": rows, "chart": None, "takeaways": []}  # TODO: rate/volume split, chart, takeaways
