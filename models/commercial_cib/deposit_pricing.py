"""
Model 3: Deposit Pricing 

The question this model answers: When the Fed moved rates, how much of that move did each bank pass on to its depositors?

Deposit beta = change in cost of deposits / change in Fed funds
    A beta of 0.40 means the bank passed on 40% of the Fed's move.
    Low beta in a hiking cycle = the bank kept more of the higher rates as profit.

Contract (same for every model in the project):
    run(inputs, params) -> pd.DataFrame
    - Reads only from the shared tables. Never fetches data itself.
    - params has defaults, so run(inputs) works on its own.
    - Saves its outputs to outputs/deposit_pricing/.

Inputs:
    inputs["bank_financials"]: bank, period_end, metric, value, unit, source
        (uses metrics int_exp_deposits and total_deposits)
    inputs["rates"]: period_end, fed_funds_avg, ust_2y_avg (quarterly, in percent)

Outputs:
    Output 1 (time series): bank, period_end, cost_of_deposits, fed_funds_avg
    Output 2 (summary):     bank, phase, cumulative_beta, regression_beta, best_lag_qtrs
    run() returns Output 2, since that's what Models 1 and 4 need.
    Both are saved as CSVs.
"""

import os
import warnings

import numpy as np
import pandas as pd


# ---------------------------------------------------------------------------
# Default settings. Anything passed in params overrides these.
# ---------------------------------------------------------------------------
DEFAULT_PARAMS = {
    "banks": None,  # None = use every bank in the data. Or a list like ["JPM", "BAC"]
    "phases": {
        "hiking": ("2022Q1", "2023Q3"),
        "cutting": ("2024Q3", "2026Q3"),
    },
    "max_lag_qtrs": 2,  # test lags of 0, 1 and 2 quarters
    "min_ff_change": 0.25,  # skip cumulative beta if Fed funds moved less than this (in % points)
    "output_dir": os.path.join("outputs", "deposit_pricing"),
    "save": True,
}


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------
def run(inputs: dict, params: dict = None) -> pd.DataFrame:
    # Step 0: merge the user's params on top of the defaults
    p = {**DEFAULT_PARAMS, **(params or {})}

    bank_financials = inputs["bank_financials"].copy()
    rates = prepare_rates(inputs["rates"])

    # Step 1: cost of deposits for every bank and quarter (Output 1)
    time_series = build_time_series(bank_financials, rates, p["banks"])

    # Step 2: betas for every bank and phase (Output 2)
    summary = build_summary(
        time_series, rates, p["phases"], p["max_lag_qtrs"], p["min_ff_change"]
    )

    # Step 3: save both tables
    if p["save"]:
        os.makedirs(p["output_dir"], exist_ok=True)
        time_series.to_csv(os.path.join(p["output_dir"], "time_series.csv"), index=False)
        summary.to_csv(os.path.join(p["output_dir"], "summary.csv"), index=False)

    return summary


# ---------------------------------------------------------------------------
# Step 1 helpers: build the cost of deposits time series
# ---------------------------------------------------------------------------
def prepare_rates(rates: pd.DataFrame) -> pd.DataFrame:
    """Add a 'quarter' column (like 2023Q2) and check the units are in percent."""
    rates = rates.copy()
    rates["quarter"] = pd.to_datetime(rates["period_end"]).dt.to_period("Q")
    rates = rates.sort_values("quarter").drop_duplicates("quarter", keep="last")

    # Fed funds was above 5% in 2023. If the max is tiny, the data is in decimals (0.053).
    if rates["fed_funds_avg"].max() < 1:
        warnings.warn(
            "fed_funds_avg looks like decimals (e.g. 0.053), not percent (5.3). "
            "Converting to percent so it matches cost_of_deposits."
        )
        rates["fed_funds_avg"] = rates["fed_funds_avg"] * 100
        if "ust_2y_avg" in rates.columns:
            rates["ust_2y_avg"] = rates["ust_2y_avg"] * 100

    return rates


def build_time_series(bank_financials, rates, banks=None) -> pd.DataFrame:
    """
    Output 1. For each bank and quarter:
        cost_of_deposits (%) = (quarterly int_exp_deposits x 4) / average deposits x 100
        average deposits     = (last quarter's deposits + this quarter's deposits) / 2
    """
    df = bank_financials[bank_financials["metric"].isin(["int_exp_deposits", "total_deposits"])].copy()
    if banks:
        df = df[df["bank"].isin(banks)]
    if df.empty:
        raise ValueError("No int_exp_deposits / total_deposits rows found. Check metric names and bank tickers.")

    df["quarter"] = pd.to_datetime(df["period_end"]).dt.to_period("Q")

    # If the same bank/quarter/metric shows up twice (e.g. a restated number), keep the last one
    dupes = df.duplicated(["bank", "quarter", "metric"], keep="last")
    if dupes.any():
        warnings.warn(f"{dupes.sum()} duplicate bank/quarter/metric rows found. Keeping the last of each.")
        df = df[~dupes]

    # Long table -> wide table: one row per bank+quarter, one column per metric
    wide = (
        df.pivot(index=["bank", "quarter"], columns="metric", values="value")
        .reset_index()
        .sort_values(["bank", "quarter"])
    )

    # Last quarter's deposits, but only if it really is the quarter right before
    wide["prev_deposits"] = wide.groupby("bank")["total_deposits"].shift(1)
    prev_quarter = wide.groupby("bank")["quarter"].shift(1)
    is_consecutive = (wide["quarter"] - prev_quarter).apply(
        lambda d: getattr(d, "n", None) == 1
    )
    wide.loc[~is_consecutive, "prev_deposits"] = np.nan

    wide["avg_deposits"] = (wide["prev_deposits"] + wide["total_deposits"]) / 2
    wide["cost_of_deposits"] = wide["int_exp_deposits"] * 4 / wide["avg_deposits"] * 100

    # Join the Fed funds rate for the same quarter
    wide = wide.merge(rates[["quarter", "fed_funds_avg"]], on="quarter", how="left")
    wide["period_end"] = wide["quarter"].dt.end_time.dt.normalize()

    sanity_check_cost_of_deposits(wide)

    # Required columns first, then extras that help you check the math
    cols = ["bank", "period_end", "cost_of_deposits", "fed_funds_avg",
            "quarter", "int_exp_deposits", "total_deposits", "avg_deposits"]
    out = wide[cols].copy()
    out["quarter"] = out["quarter"].astype(str)
    return out.reset_index(drop=True)


def sanity_check_cost_of_deposits(wide: pd.DataFrame) -> None:
    """
    Big banks' cost of deposits stayed under about 3% even at the 2023 peak.
    A much higher number usually means interest expense is year-to-date
    (SEC 10-Qs report Q2 as 6 months and Q3 as 9 months) instead of one quarter.
    """
    too_high = wide[wide["cost_of_deposits"] > 6]
    if not too_high.empty:
        examples = too_high[["bank", "quarter", "cost_of_deposits"]].head(5).to_string(index=False)
        warnings.warn(
            "Some cost_of_deposits values are above 6%. Check that int_exp_deposits is "
            "quarterly, not year-to-date:\n" + examples
        )
    negative = wide[wide["cost_of_deposits"] < 0]
    if not negative.empty:
        warnings.warn(f"{len(negative)} negative cost_of_deposits values. Check the raw data.")


# ---------------------------------------------------------------------------
# Step 2 helpers: betas by bank and phase
# ---------------------------------------------------------------------------
def build_summary(time_series, rates, phases, max_lag_qtrs, min_ff_change) -> pd.DataFrame:
    ts = time_series.copy()
    ts["quarter"] = pd.PeriodIndex(ts["quarter"], freq="Q")
    ff_by_quarter = rates.set_index("quarter")["fed_funds_avg"]

    rows = []
    for bank, bank_data in ts.groupby("bank"):
        for phase_name, (start, end) in phases.items():
            rows.append(
                beta_for_phase(bank, bank_data, phase_name, start, end,
                               ff_by_quarter, max_lag_qtrs, min_ff_change)
            )

    summary = pd.DataFrame(rows)

    # Peer comparison: rank within each phase (1 = lowest beta = kept the most margin)
    summary["peer_median_beta"] = summary.groupby("phase")["cumulative_beta"].transform("median")
    summary["rank_in_phase"] = summary.groupby("phase")["cumulative_beta"].rank(method="min")

    return summary


def beta_for_phase(bank, bank_data, phase_name, start, end,
                   ff_by_quarter, max_lag_qtrs, min_ff_change) -> dict:
    start_q, end_q = pd.Period(start, "Q"), pd.Period(end, "Q")
    g = bank_data[(bank_data["quarter"] >= start_q) & (bank_data["quarter"] <= end_q)]
    g = g.dropna(subset=["cost_of_deposits", "fed_funds_avg"]).sort_values("quarter")

    row = {
        "bank": bank, "phase": phase_name,
        "cumulative_beta": np.nan, "regression_beta": np.nan, "best_lag_qtrs": np.nan,
        "r_squared": np.nan, "start_used": None, "end_used": None, "n_quarters": len(g),
        "note": "",
    }
    if len(g) < 2:
        row["note"] = "not enough quarters of data in this phase"
        return row

    first, last = g.iloc[0], g.iloc[-1]
    row["start_used"], row["end_used"] = str(first["quarter"]), str(last["quarter"])
    if last["quarter"] < end_q:
        row["note"] = f"data ends at {last['quarter']}, before phase end {end_q}. "

    # --- Cumulative beta: total change in cost / total change in Fed funds ---
    d_cost = last["cost_of_deposits"] - first["cost_of_deposits"]
    d_ff = last["fed_funds_avg"] - first["fed_funds_avg"]
    if abs(d_ff) >= min_ff_change:
        row["cumulative_beta"] = d_cost / d_ff
    else:
        row["note"] += "Fed funds barely moved, so cumulative beta skipped. "

    # --- Regression beta + lag ---
    # For each lag k, fit: cost_of_deposits(this quarter) = a + beta x fed_funds(k quarters ago)
    # The lag with the best fit (highest R-squared) is best_lag_qtrs.
    best = None
    for lag in range(max_lag_qtrs + 1):
        x = np.array([ff_by_quarter.get(q - lag, np.nan) for q in g["quarter"]], dtype=float)
        y = g["cost_of_deposits"].to_numpy(dtype=float)
        ok = ~np.isnan(x) & ~np.isnan(y)
        if ok.sum() < 3 or np.std(x[ok]) == 0:
            continue
        slope, intercept = np.polyfit(x[ok], y[ok], 1)
        predicted = intercept + slope * x[ok]
        ss_res = np.sum((y[ok] - predicted) ** 2)
        ss_tot = np.sum((y[ok] - y[ok].mean()) ** 2)
        r2 = 1 - ss_res / ss_tot if ss_tot > 0 else np.nan
        if best is None or r2 > best["r2"]:
            best = {"lag": lag, "slope": slope, "r2": r2}

    if best:
        row["regression_beta"] = best["slope"]
        row["best_lag_qtrs"] = best["lag"]
        row["r_squared"] = best["r2"]
    else:
        row["note"] += "too few quarters for a regression. "

    row["note"] = row["note"].strip()
    return row
