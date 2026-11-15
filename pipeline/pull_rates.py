"""Download the effective Fed funds rate (FRED series FEDFUNDS) as quarterly averages.

Usage (run from the repo root):
    python pipeline/pull_rates.py

Output: data/clean/fed_funds_quarterly.csv  (period_end, fed_funds_pct)
Needed for deposit beta in pipeline/metrics.py.
"""
import io
import os
import sys

import pandas as pd
import requests

sys.path.insert(0, os.path.dirname(__file__))
from config import CLEAN_DIR  # noqa: E402

URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=FEDFUNDS"


def main():
    resp = requests.get(URL, timeout=60)
    resp.raise_for_status()
    df = pd.read_csv(io.StringIO(resp.text))
    date_col = df.columns[0]          # "observation_date" (older files: "DATE")
    df[date_col] = pd.to_datetime(df[date_col])
    df["FEDFUNDS"] = pd.to_numeric(df["FEDFUNDS"], errors="coerce")
    df = df[df[date_col] >= "2018-01-01"].set_index(date_col)

    q = df["FEDFUNDS"].resample("QE").agg(["mean", "count"])
    q = q[q["count"] == 3]            # only complete quarters (all 3 months published)
    out = pd.DataFrame({"period_end": q.index.strftime("%Y-%m-%d"),
                        "fed_funds_pct": q["mean"].round(3).values})

    os.makedirs(CLEAN_DIR, exist_ok=True)
    path = os.path.join(CLEAN_DIR, "fed_funds_quarterly.csv")
    out.to_csv(path, index=False)
    print(f"Saved {path} ({out.period_end.iloc[0]} to {out.period_end.iloc[-1]})")


if __name__ == "__main__":
    main()
