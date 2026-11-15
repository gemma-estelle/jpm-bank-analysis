"""Pull Fed funds and the 2-year Treasury from FRED as quarterly averages.

Written by Tarini. Usage (run from the repo root):
    python pipeline/fetch_fred.py

Needs a free FRED API key in a .env file at the repo root:
    FRED_API_KEY=your_key_here
(.env is git-ignored, so the key never goes to GitHub.)

Output: data/clean/rates.csv
    period_end, fed_funds, dgs2, d_fed_funds, phase
Raw series are also saved to data/raw/.
"""
import os
from pathlib import Path

# Fixes the Mac "certificate verify failed" error
try:
    import certifi
    os.environ["SSL_CERT_FILE"] = certifi.where()
except ImportError:
    pass

import pandas as pd
from dotenv import load_dotenv
from fredapi import Fred

SERIES = {"fed_funds": "FEDFUNDS", "dgs2": "DGS2"}
START = "2021-01-01"
LAST_QUARTER_END = "2026-09-30"  # Q3 2026

# Rate-cycle phases, by quarter-end (from the Fed funds path itself)
PHASES = [
    ("near_zero", "2021-03-31", "2021-12-31"),  # rates ~0.1%
    ("hiking",    "2022-03-31", "2023-09-30"),  # first hike Mar 2022, last Jul 2023
    ("hold",      "2023-12-31", "2024-06-30"),  # flat at ~5.33%
    ("cutting",   "2024-09-30", "2099-12-31"),  # first cut Sep 2024
]

ROOT = Path(__file__).resolve().parents[1]      # repo root (this file is in pipeline/)
RAW_DIR = ROOT / "data" / "raw"
CLEAN_DIR = ROOT / "data" / "clean"
RAW_DIR.mkdir(parents=True, exist_ok=True)
CLEAN_DIR.mkdir(parents=True, exist_ok=True)

load_dotenv(ROOT / ".env")
api_key = os.getenv("FRED_API_KEY")
if not api_key:
    raise SystemExit("FRED_API_KEY not found. Put FRED_API_KEY=... in a .env file at the repo root.")

fred = Fred(api_key=api_key)

quarterly = {}
for name, series_id in SERIES.items():
    s = fred.get_series(series_id, observation_start=START)
    s.name = name
    s.to_frame().to_csv(RAW_DIR / f"{series_id.lower()}_raw.csv", index_label="date")
    try:
        quarterly[name] = s.resample("QE").mean()
    except ValueError:  # older pandas
        quarterly[name] = s.resample("Q").mean()

rates = pd.DataFrame(quarterly)
rates.index.name = "period_end"
rates = rates.loc[:LAST_QUARTER_END].round(4)
rates["d_fed_funds"] = rates["fed_funds"].diff().round(4)

ends = rates.index.strftime("%Y-%m-%d")
rates["phase"] = ""
for phase, first, last in PHASES:
    rates.loc[(ends >= first) & (ends <= last), "phase"] = phase

out = CLEAN_DIR / "rates.csv"
rates.reset_index().to_csv(out, index=False)
print(f"Saved {out.relative_to(ROOT)}: {len(rates)} quarters, "
      f"{rates.index.min().date()} to {rates.index.max().date()}")
print(rates)
