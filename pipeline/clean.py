"""Turn raw SEC company-facts JSON into the shared bank_financials table.

Usage (run from the repo root, after pull_sec.py):
    python pipeline/clean.py --ticker JPM
    python pipeline/clean.py --all

Output: data/clean/bank_financials.csv
    bank, period_end, metric, value (USD millions), source_tag, form, filed

How it works
- Balance-sheet items (deposits, loans, cash, securities) are point-in-time
  ("instant") values at each quarter end.
- Income-statement items (NII, expenses...) are flows. 10-Qs report the
  3-month quarter directly; 10-Ks only report the full year, so
  Q4 = full year - (Q1 + Q2 + Q3).
- When a period was reported more than once (later filings repeat it,
  sometimes restated), the most recently filed number wins.
- Each metric has a list of XBRL tags in priority order. Banks sometimes
  switch tags over time; for each quarter we use the first tag that has a value.
"""
import argparse
import json
import os
import sys
from datetime import date

import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from config import BANKS, CLEAN_DIR, END_PERIOD, RAW_DIR, START_PERIOD  # noqa: E402

# metric name -> (kind, [us-gaap tags in priority order])
METRICS = {
    # --- balance sheet (instant) ---
    "total_deposits":          ("instant", ["Deposits"]),
    "total_loans":             ("instant", ["FinancingReceivableExcludingAccruedInterestBeforeAllowanceForCreditLoss",
                                            "NotesReceivableGross",  # JPM 2020 Q1-Q2; matches the tag above where both exist
                                            "LoansAndLeasesReceivableNetOfDeferredIncome",
                                            "LoansAndLeasesReceivableGrossCarryingAmount"]),
    "cash_and_due_from_banks": ("instant", ["CashAndDueFromBanks"]),
    "deposits_with_banks":     ("instant", ["InterestBearingDepositsInBanks"]),
    "afs_securities":          ("instant", ["DebtSecuritiesAvailableForSaleExcludingAccruedInterest",
                                            "AvailableForSaleSecuritiesDebtSecurities",
                                            "AvailableForSaleSecurities"]),
    "htm_securities":          ("instant", ["DebtSecuritiesHeldToMaturityExcludingAccruedInterestAfterAllowanceForCreditLoss",
                                            "HeldToMaturitySecurities"]),
    # --- income statement (flow, quarterly) ---
    "interest_expense_deposits": ("flow", ["InterestExpenseDeposits"]),
    "total_interest_expense":    ("flow", ["InterestExpenseOperating", "InterestExpense"]),
    "net_interest_income":       ("flow", ["InterestIncomeExpenseNet"]),
    "noninterest_income":        ("flow", ["NoninterestIncome"]),
    "noninterest_expense":       ("flow", ["NoninterestExpense"]),
}

# If none of a metric's tags has a value for a quarter, add up these parts instead
# (Truist reports total deposits only in its 10-K; its 10-Qs split them in two).
SUM_FALLBACKS = {
    "total_deposits": ["InterestBearingDepositLiabilities", "NoninterestBearingDepositLiabilities"],
}

# Hand-entered values for quarters a bank doesn't report in SEC summary data
# (e.g. Wells Fargo's total loans after mid-2022). Used only where the SEC data has a gap.
MANUAL_PATH = "data/manual/manual_financials.csv"   # bank, period_end, metric, value, source

# Simple sums built from the metrics above (only when every part exists)
DERIVED = {
    "cash_total":       ["cash_and_due_from_banks", "deposits_with_banks"],
    "securities_total": ["afs_securities", "htm_securities"],
}


def _days(start: str, end: str) -> int:
    return (date.fromisoformat(end) - date.fromisoformat(start)).days


def _is_quarter_end(d: str) -> bool:
    return d[5:] in ("03-31", "06-30", "09-30", "12-31")


def _latest(facts):
    """Keep one fact per (start, end): the most recently filed."""
    best = {}
    for f in facts:
        key = (f.get("start"), f["end"])
        if key not in best or f["filed"] > best[key]["filed"]:
            best[key] = f
    return list(best.values())


def instant_series(facts):
    out = {}
    for f in _latest([f for f in facts if "start" not in f]):
        if _is_quarter_end(f["end"]):
            out[f["end"]] = (f["val"], f["form"], f["filed"])
    return out


def flow_series(facts):
    facts = _latest([f for f in facts if "start" in f])
    quarters, annual = {}, {}
    for f in facts:
        n = _days(f["start"], f["end"])
        if 80 <= n <= 100 and _is_quarter_end(f["end"]):
            quarters[f["end"]] = (f["val"], f["form"], f["filed"])
        elif 350 <= n <= 380 and f["end"].endswith("12-31"):
            annual[f["end"]] = (f["val"], f["form"], f["filed"])

    # Build Q4 = full year - Q1 - Q2 - Q3 where Q4 isn't reported directly
    for end, (val, form, filed) in annual.items():
        if end in quarters:
            continue
        y = end[:4]
        parts = [f"{y}-03-31", f"{y}-06-30", f"{y}-09-30"]
        if all(p in quarters for p in parts):
            q4 = val - sum(quarters[p][0] for p in parts)
            quarters[end] = (q4, f"{form} (FY-9M)", filed)
    return quarters


def clean_bank(ticker: str) -> pd.DataFrame:
    path = os.path.join(RAW_DIR, f"{ticker}_companyfacts.json")
    if not os.path.exists(path):
        raise SystemExit(f"{path} not found. Run: python pipeline/pull_sec.py --ticker {ticker}")
    with open(path) as fh:
        gaap = json.load(fh)["facts"].get("us-gaap", {})

    rows = []
    for metric, (kind, tags) in METRICS.items():
        chosen = {}  # period_end -> row; first tag in the list wins per period
        for tag in tags:
            usd = gaap.get(tag, {}).get("units", {}).get("USD")
            if not usd:
                continue
            series = instant_series(usd) if kind == "instant" else flow_series(usd)
            for end, (val, form, filed) in series.items():
                chosen.setdefault(end, dict(bank=ticker, period_end=end, metric=metric,
                                            value=val / 1e6, source_tag=tag, form=form, filed=filed))
        if metric in SUM_FALLBACKS:
            parts = []
            for tag in SUM_FALLBACKS[metric]:
                usd = gaap.get(tag, {}).get("units", {}).get("USD")
                parts.append(instant_series(usd) if usd and kind == "instant" else (flow_series(usd) if usd else {}))
            for end in set.intersection(*(set(s) for s in parts)) if parts else []:
                if end not in chosen:
                    chosen[end] = dict(bank=ticker, period_end=end, metric=metric,
                                       value=sum(s[end][0] for s in parts) / 1e6,
                                       source_tag="sum: " + " + ".join(SUM_FALLBACKS[metric]),
                                       form=parts[0][end][1], filed=max(s[end][2] for s in parts))
        if not chosen:
            print(f"  WARNING {ticker}: no data found for {metric} (tags tried: {', '.join(tags)})")
        rows.extend(chosen.values())

    df = pd.DataFrame(rows)

    # Manual values fill only the gaps the SEC data leaves
    if os.path.exists(MANUAL_PATH):
        man = pd.read_csv(MANUAL_PATH, dtype={"period_end": str})
        man = man[man.bank == ticker]
        have = set(zip(df.metric, df.period_end))
        add = man[[(m, d) not in have for m, d in zip(man.metric, man.period_end)]]
        if len(add):
            df = pd.concat([df, pd.DataFrame(dict(bank=ticker, period_end=add.period_end, metric=add.metric,
                                                  value=add.value.astype(float),
                                                  source_tag="manual: " + add.source.astype(str),
                                                  form="manual", filed=""))], ignore_index=True)

    # Derived totals
    wide = df.pivot_table(index="period_end", columns="metric", values="value")
    for name, parts in DERIVED.items():
        if all(p in wide for p in parts):
            cols = wide[parts].copy()
            if name == "securities_total":   # a quarter with no HTM reported = no HTM held
                cols["htm_securities"] = cols["htm_securities"].fillna(0)
            s = cols.dropna().sum(axis=1)
            df = pd.concat([df, pd.DataFrame(dict(bank=ticker, period_end=s.index, metric=name,
                                                  value=s.values, source_tag="derived: " + " + ".join(parts),
                                                  form="", filed=""))])

    # Date window
    df = df[df["period_end"] >= START_PERIOD]
    if END_PERIOD:
        df = df[df["period_end"] <= END_PERIOD]
    return df


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--ticker", help="One ticker, e.g. JPM")
    g.add_argument("--all", action="store_true", help="Every bank with a raw file in data/raw")
    args = p.parse_args()

    tickers = [t for t in BANKS if os.path.exists(os.path.join(RAW_DIR, f"{t}_companyfacts.json"))] \
        if args.all else [args.ticker.upper()]

    out_path = os.path.join(CLEAN_DIR, "bank_financials.csv")
    # Keep other banks already in the file; replace the ones we just cleaned
    existing = pd.read_csv(out_path, dtype=str) if os.path.exists(out_path) else pd.DataFrame()
    if not existing.empty:
        existing = existing[~existing["bank"].isin(tickers)]
        existing["value"] = existing["value"].astype(float)

    frames = [existing] + [clean_bank(t) for t in tickers]
    df = pd.concat(frames, ignore_index=True)
    df = df.sort_values(["bank", "metric", "period_end"]).reset_index(drop=True)
    df["value"] = df["value"].round(1)

    os.makedirs(CLEAN_DIR, exist_ok=True)
    df.to_csv(out_path, index=False)
    for t in tickers:
        sub = df[df["bank"] == t]
        print(f"{t}: {sub['period_end'].nunique()} quarters, {sub['metric'].nunique()} metrics "
              f"({sub['period_end'].min()} to {sub['period_end'].max()})")
    print(f"Saved {out_path}")


if __name__ == "__main__":
    main()
