"""Download raw XBRL company facts from the SEC for one bank or all banks.

Usage (run from the repo root):
    python pipeline/pull_sec.py --ticker JPM
    python pipeline/pull_sec.py --all

Saves data/raw/<TICKER>_companyfacts.json. Raw files are not edited by hand;
cleaning happens in pipeline/clean.py (Phase 2).
"""
import argparse
import json
import os
import sys
import time

import requests

sys.path.insert(0, os.path.dirname(__file__))
from config import BANKS, RAW_DIR, SEC_USER_AGENT  # noqa: E402

URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"


def pull(ticker: str) -> str:
    ticker = ticker.upper()
    if ticker not in BANKS:
        raise SystemExit(f"{ticker} is not in config.BANKS. Add it there first.")
    agent = os.environ.get("SEC_USER_AGENT", SEC_USER_AGENT)
    if "your_email" in agent:
        raise SystemExit("Set your name/email in pipeline/config.py (SEC_USER_AGENT) first.")

    resp = requests.get(URL.format(cik=BANKS[ticker]["cik"]),
                        headers={"User-Agent": agent}, timeout=60)
    resp.raise_for_status()

    os.makedirs(RAW_DIR, exist_ok=True)
    path = os.path.join(RAW_DIR, f"{ticker}_companyfacts.json")
    with open(path, "w") as f:
        json.dump(resp.json(), f)
    print(f"{ticker}: saved {path}")
    return path


def main():
    p = argparse.ArgumentParser(description=__doc__)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--ticker", help="One ticker from config.BANKS, e.g. JPM")
    g.add_argument("--all", action="store_true", help="Pull every bank in config.BANKS")
    args = p.parse_args()

    tickers = list(BANKS) if args.all else [args.ticker]
    for t in tickers:
        pull(t)
        time.sleep(0.2)  # stay well under SEC's 10 requests/second limit


if __name__ == "__main__":
    main()
