"""Model 2: Strategy scorecard. Owner: Gemma (Team A: FP&A / Strategy).

Question: did JPM deliver what it promised, and how does it compare with its peers?

STARTER: run() already returns JPM's guidance record per year and metric: first guide,
final guide, how many updates, the actual, and whether it beat the first guide.
TODO (Gemma): add ROTCE vs. the 17% target, peer ranks on efficiency, loan-to-deposit and
liquidity for the latest quarter, the guidance-path chart, and 3 takeaways.
"""
from pipeline.load import load_guidance

SPEC = {
    "name": "strategy_scorecard",
    "description": "Scores whether JPM delivered what it guided to (NII, expense, ROTCE target) "
                   "and ranks it against BofA, Wells Fargo, PNC and Truist.",
    "params": {
        "years": "list of fiscal years; default [2022, 2023, 2024, 2025, 2026]",
        "metrics": "guidance metrics to score; default ['total_nii', 'nii_ex_markets', "
                   "'adjusted_expense', 'rotce_target_pct']",
    },
    "returns": "table of first guide, final guide, updates, actual and beat/miss per year and metric, "
               "a chart path, 3 takeaways",
}


def run(params: dict) -> dict:
    years = params.get("years", [2022, 2023, 2024, 2025, 2026])
    metrics = params.get("metrics", ["total_nii", "nii_ex_markets", "adjusted_expense", "rotce_target_pct"])
    g = load_guidance()
    g = g[g.fiscal_year.isin(years) & g.metric.isin(metrics)].sort_values("date_given")
    rows = []
    for (fy, m), x in g.groupby(["fiscal_year", "metric"]):
        actual = x.actual_value.dropna()
        a = float(actual.iloc[0]) if len(actual) else None
        first = float(x.guidance_value.iloc[0])
        rows.append({"fiscal_year": int(fy), "metric": m, "first_guide": first,
                     "final_guide": float(x.guidance_value.iloc[-1]), "updates": len(x),
                     "actual": a, "beat_first_guide": (a > first) if a is not None else None})
    return {"table": rows, "chart": None, "takeaways": []}  # TODO: ROTCE, peer ranks, chart, takeaways
