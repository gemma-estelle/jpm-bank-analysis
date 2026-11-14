"""Shared project settings. Change banks or dates here, not inside the scripts."""

# Anchor bank + peers. CIKs verified against SEC EDGAR filings (Nov 2026).
BANKS = {
    "JPM": {"name": "JPMorgan Chase & Co.",          "cik": "0000019617", "group": "anchor"},
    "BAC": {"name": "Bank of America Corp.",         "cik": "0000070858", "group": "money_center"},
    "C":   {"name": "Citigroup Inc.",                "cik": "0000831001", "group": "money_center"},
    "WFC": {"name": "Wells Fargo & Company",         "cik": "0000072971", "group": "money_center"},
    "USB": {"name": "U.S. Bancorp",                  "cik": "0000036104", "group": "regional"},
    "PNC": {"name": "PNC Financial Services Group",  "cik": "0000713676", "group": "regional"},
    "GS":  {"name": "Goldman Sachs Group, Inc.",     "cik": "0000886982", "group": "cib"},
    "MS":  {"name": "Morgan Stanley",                "cik": "0000895421", "group": "cib"},
}

# Analysis window: pre-hike baseline -> 2022-23 hikes -> 2024+ cuts
START_PERIOD = "2019-12-31"   # 2019 Q4
END_PERIOD = None             # None = latest quarter filed

# SEC requires a User-Agent with a real name + email on every request.
# Each teammate should put their own here (or set the SEC_USER_AGENT env var).
SEC_USER_AGENT = "UF FinTech Project Gemma Davies gemmadavies@ufl.edu"

RAW_DIR = "data/raw"
CLEAN_DIR = "data/clean"
