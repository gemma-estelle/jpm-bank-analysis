"""Download raw XBRL company facts from the SEC for one bank or all banks.

Owner: Anvita. Usage (run from the repo root):
    python pipeline/pull_sec.py --ticker JPM
    python pipeline/pull_sec.py --all

Needs your name + email for the SEC (they require it on every request), in the
git-ignored .env file at the repo root:
    SEC_USER_AGENT=First Last your_email@ufl.edu

Saves data/raw/<TICKER>_companyfacts.json (untouched; cleaning happens in clean.py)
and prints each bank's latest reported quarter, so you know when new filings are in.
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

sys.path.insert(0, os.path.dirname(__file__))
from config import BANKS, END_PERIOD, RAW_DIR  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
RETRY_CODES = {429, 500, 502, 503, 504}   # rate limit + temporary server errors
MAX_TRIES = 4


def user_agent() -> str:
    load_dotenv(ROOT / ".env")
    agent = os.getenv("SEC_USER_AGENT", "").strip()
    if not agent or "@" not in agent:
        raise SystemExit("Add SEC_USER_AGENT=First Last your_email@ufl.edu to the .env file "
                         "at the repo root (the SEC requires a real name and email).")
    return agent


def fetch(url: str, agent: str) -> dict:
    """GET with retries: waits 2s, 4s, 8s between tries on rate limits, server errors, timeouts."""
    for attempt in range(1, MAX_TRIES + 1):
        try:
            resp = requests.get(url, headers={"User-Agent": agent}, timeout=60)
            if resp.status_code not in RETRY_CODES:
                resp.raise_for_status()
                return resp.json()
            reason = f"HTTP {resp.status_code}"
        except (requests.ConnectionError, requests.Timeout) as e:
            reason = type(e).__name__
        if attempt == MAX_TRIES:
            raise SystemExit(f"SEC request failed after {MAX_TRIES} tries ({reason}): {url}")
        wait = 2 ** attempt
        print(f"  {reason}, retrying in {wait}s...")
        time.sleep(wait)


def latest_quarter(data: dict) -> tuple[str, str]:
    """Latest period end and filing date reported for total deposits (10-Q/10-K)."""
    facts = data.get("facts", {}).get("us-gaap", {}).get("Deposits", {}).get("units", {}).get("USD", [])
    facts = [f for f in facts if f.get("form") in ("10-Q", "10-K")]
    if not facts:
        return "unknown", "unknown"
    last = max(facts, key=lambda f: (f["end"], f["filed"]))
    return last["end"], last["filed"]


def pull(ticker: str, agent: str) -> None:
    ticker = ticker.upper()
    if ticker not in BANKS:
        raise SystemExit(f"{ticker} is not in config.BANKS. Add it there first.")
    data = fetch(URL.format(cik=BANKS[ticker]["cik"]), agent)

    out = ROOT / RAW_DIR / f"{ticker}_companyfacts.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data))

    end, filed = latest_quarter(data)
    note = ""
    if END_PERIOD and end != "unknown" and end > END_PERIOD:
        note = f"  <- newer than END_PERIOD ({END_PERIOD}); update config.py to include it"
    print(f"{ticker}: saved {out.relative_to(ROOT)} | latest quarter {end} (filed {filed}){note}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--ticker", help="One ticker from config.BANKS, e.g. JPM")
    g.add_argument("--all", action="store_true", help="Pull every bank in config.BANKS")
    args = p.parse_args()

    agent = user_agent()
    for t in (list(BANKS) if args.all else [args.ticker]):
        pull(t, agent)
        time.sleep(0.2)  # stay well under SEC's 10 requests/second limit


if __name__ == "__main__":
    main()
