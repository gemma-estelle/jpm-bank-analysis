"""Shared project settings. Change banks or dates here, not inside the scripts."""

# Anchor bank + peers. CIKs verified against SEC EDGAR filings (Nov 2026).
BANKS = {
    "JPM": {"name": "JPMorgan Chase & Co.",          "cik": "0000019617", "group": "anchor"},
    "BAC": {"name": "Bank of America Corp.",         "cik": "0000070858", "group": "money_center"},
    "WFC": {"name": "Wells Fargo & Company",         "cik": "0000072971", "group": "money_center"},
    "PNC": {"name": "PNC Financial Services Group",  "cik": "0000713676", "group": "super_regional"},
    "TFC": {"name": "Truist Financial Corp.",        "cik": "0000092230", "group": "super_regional"},
}

# Analysis window: pre-hike baseline -> 2022-23 hikes -> 2024+ cuts
START_PERIOD = "2021-03-31"   # 2021 Q1: rates near zero
END_PERIOD = "2026-09-30"     # 2026 Q3: latest quarter banks have reported

# Your SEC name + email now lives in the git-ignored .env file (SEC_USER_AGENT=...), see pull_sec.py

RAW_DIR = "data/raw"
CLEAN_DIR = "data/clean"
