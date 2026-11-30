"""Starting point for liquidity forecast model"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from pipeline.load import load_financials, load_ratios, load_rates

OUTPUTS = Path(__file__).resolve().parents[2] / "outputs"


def get_model3_betas(bank):
    """Hiking and cutting betas from Model 3 (deposit pricing)."""
    summary = pd.read_csv(OUTPUTS / "deposit_pricing" / "summary.csv")
    rows = summary[summary["bank"] == bank].set_index("phase")
    return rows.loc["hiking", "cumulative_beta"], rows.loc["cutting", "cumulative_beta"]


def get_starting_point(bank):
    fin = load_financials(bank)
    ratios = load_ratios(bank)
    rates = load_rates()

    last = fin.index[-1]
    dep_growth = fin["total_deposits"].pct_change().tail(4).mean()
    loan_growth = fin["total_loans"].pct_change().tail(4).mean()

    # how deposit growth has reacted to rate moves, 2021-2026
    growth_hist = fin["total_deposits"].pct_change()
    rate_moves = rates["d_fed_funds"].reindex(growth_hist.index)
    both = growth_hist.notna() & rate_moves.notna()
    dep_sensitivity, _ = np.polyfit(rate_moves[both], growth_hist[both], 1)

    # deposit betas come from Model 3 so both decks use the same numbers
    beta_hiking, beta_easing = get_model3_betas(bank)

    return {
        "bank": bank,
        "period_end": last,
        "deposits": fin.loc[last, "total_deposits"],
        "loans": fin.loc[last, "total_loans"],
        "liquid": fin.loc[last, "cash_total"] + fin.loc[last, "securities_total"],
        "cost_of_deposits": ratios.loc[last, "cost_of_deposits"],
        "beta_easing": beta_easing,
        "beta_hiking": beta_hiking,
        "dep_growth": dep_growth,
        "loan_growth": loan_growth,
        "fed_funds": rates.loc[last, "fed_funds"],
        "dep_sensitivity": dep_sensitivity,
    }


# The rate scenarios
def build_rate_path(scenario, start_ff, n_quarters=4):
    """Fed funds level for each future quarter. Moves 25bp per quarter."""
    moves = {"flat": 0.0, "cut": -0.25, "hike": 0.25}
    step = moves[scenario]

    path = []
    level = start_ff
    for q in range(n_quarters):
        level = level + step
        path.append(round(level, 4))
    return path


# The projection loop
def project(start, rate_path):
    """Roll the balance sheet forward one quarter at a time."""
    deposits = start["deposits"]
    loans = start["loans"]
    liquid = start["liquid"]
    cost = start["cost_of_deposits"]
    prev_ff = start["fed_funds"]

    first = pd.Period(start["period_end"], freq="Q") + 1
    quarters = pd.period_range(first, periods=len(rate_path), freq="Q")

    rows = []
    for quarter, ff in zip(quarters, rate_path):
        change = ff - prev_ff
        beta = start["beta_easing"] if change < 0 else start["beta_hiking"]
        cost = max(cost + beta * change, 0)

        dep_growth = start["dep_growth"] + start["dep_sensitivity"] * change
        new_deposits = deposits * (1 + dep_growth)
        new_loans = loans * (1 + start["loan_growth"])
        liquid = liquid + (new_deposits - deposits) - (new_loans - loans)
        deposits, loans = new_deposits, new_loans

        rows.append({
            "quarter": str(quarter),
            "fed_funds": ff,
            "cost_of_deposits": round(cost, 3),
            "deposits": round(deposits),
            "loans": round(loans),
            "liquid": round(liquid),
            "loan_to_deposit": round(loans / deposits * 100, 1),
            "liquidity_ratio": round(liquid / deposits * 100, 1),
        })
        prev_ff = ff

    return pd.DataFrame(rows).set_index("quarter")


# The chart
def make_chart(bank, results):
    """Plot the last 8 quarters of actuals, then each scenario's forecast."""
    history = load_ratios(bank)["liquidity_ratio"].tail(8)
    history.index = pd.PeriodIndex(history.index, freq="Q").astype(str)

    fig, ax = plt.subplots(figsize=(9, 5))
    ax.plot(history.index, history.values, color="black", marker="o", label="Actual")

    colors = {"flat": "gray", "cut": "tab:green", "hike": "red"}
    for scenario, table in results.items():
        # start each line at the last actual point so the lines connect
        x = [history.index[-1]] + list(table.index)
        y = [history.values[-1]] + list(table["liquidity_ratio"])
        ax.plot(x, y, color=colors[scenario], linestyle="--", marker="o", label=scenario.title())

    ax.axvline(history.index[-1], color="lightgray", linewidth=1)
    ax.set_title(f"{bank}: liquidity ratio, actual and 4-quarter forecast")
    ax.set_ylabel("(Cash + securities) / deposits, %")
    ax.tick_params(axis="x", rotation=45)
    ax.legend()
    fig.tight_layout()

    path = OUTPUTS / f"liquidity_forecast_{bank}.png"
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


# Shared entry point
def run(params=None):
    """Run every bank and scenario. Returns {"table", "chart", "takeaways"}."""
    params = params or {}
    banks = params.get("banks", ["JPM", "BAC", "WFC", "PNC", "TFC"])
    scenarios = params.get("scenarios", ["flat", "cut", "hike"])
    n_quarters = params.get("n_quarters", 4)

    tables = []
    charts = []
    takeaways = []

    for bank in banks:
        start = get_starting_point(bank)
        results = {}
        for scenario in scenarios:
            path = build_rate_path(scenario, start["fed_funds"], n_quarters)
            table = project(start, path)
            results[scenario] = table

            labeled = table.copy()
            labeled.insert(0, "scenario", scenario)
            labeled.insert(0, "bank", bank)
            tables.append(labeled)

        charts.append(make_chart(bank, results))
        today = round(start["liquid"] / start["deposits"] * 100, 1)
        ends = {s: results[s]["liquidity_ratio"].iloc[-1] for s in scenarios}
        ending = ", ".join(f"{s} {v}%" for s, v in ends.items())
        takeaways.append(f"{bank}: liquidity ratio {today}% today; in 4 quarters: {ending}")

    full_table = pd.concat(tables)
    full_table.to_csv(OUTPUTS / "liquidity_forecast.csv")

    return {"table": full_table, "chart": charts, "takeaways": takeaways}


if __name__ == "__main__":
    pd.set_option("display.width", 200)
    pd.set_option("display.max_columns", None)
    output = run()

    last_quarter = output["table"].index[-1]
    print(output["table"].loc[last_quarter])
    print()
    for line in output["takeaways"]:
        print(line)
    print("\nCharts:", *output["chart"], sep="\n  ")