# JPM Rate-Cycle Analysis — UF FinTech Track

How did JPMorgan Chase perform as rate expectations shifted, compared with its peers? We build Python models on public SEC filings covering **deposit pricing, liquidity and strategic execution**. A later phase will compare these models with AI agents.

**Team**
- Finance/FP&A + Strategy: _names_
- Commercial / Corporate & Investment Bank: _names_

---

## Banks

| Ticker | Bank | SEC CIK | Group |
|---|---|---|---|
| **JPM** | JPMorgan Chase & Co. | 0000019617 | Anchor |
| BAC | Bank of America Corp. | 0000070858 | Money-center peer |
| WFC | Wells Fargo & Company | 0000072971 | Money-center peer |
| PNC | PNC Financial Services Group | 0000713676 | Super-regional peer |
| TFC | Truist Financial Corp. | 0000092230 | Super-regional peer |

The list of banks lives in `pipeline/config.py`. To add or drop a bank, edit it there.

## Date range

**2021 Q1 → 2026 Q3**, quarterly. That covers one full rate cycle:
1. Rates near zero (2021)
2. Fast hikes (2022–2023)
3. A long hold at the peak (mid-2023 to mid-2024)
4. Cuts (late 2024 onward)

## Data source

We use the [SEC EDGAR XBRL API](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) (`companyfacts` endpoint). It's free and needs no API key, but SEC requires a User-Agent with your name and email on every request. If the SEC API gets blocked, the backup is FMP's free tier.

---

## Repo layout

```
data/
  raw/          SEC downloads, untouched (git-ignored; re-create with pull_sec.py)
  clean/        bank_financials.csv  (bank, period_end, metric, value)
                jpm_guidance.csv     (JPM guidance vs. actuals)
pipeline/       config.py, pull_sec.py, clean.py
models/
  fpa_strategy/     FP&A + Strategy sub-team models
  commercial_cib/   Commercial / CIB sub-team models
outputs/        charts and tables for the presentations
docs/           metric_dictionary.md (formulas for every metric)
```

## How to run

```bash
# 1. Set up (one time)
git clone <repo-url>
cd jpm-bank-analysis
pip install -r requirements.txt

# 2. Create a .env file at the repo root (git-ignored, never pushed) with:
#      SEC_USER_AGENT=First Last your_email@ufl.edu
#      FRED_API_KEY=your_32_character_fred_key

# 3. Pull raw SEC data
python pipeline/pull_sec.py --ticker JPM     # one bank
python pipeline/pull_sec.py --all            # every bank in config

# 4. Clean into the shared table
python pipeline/clean.py --ticker JPM        # or --all

# 5. Fed funds rate (for deposit beta) + ratios
python pipeline/fetch_fred.py               # needs FRED_API_KEY=... in a .env file (free key: fred.stlouisfed.org)
python pipeline/metrics.py                   # -> data/clean/bank_ratios.csv
```

Every metric and ratio is defined in [`docs/metric_dictionary.md`](docs/metric_dictionary.md).

## JPM guidance table (Strategy model input)

```bash
python pipeline/guidance.py                  # -> data/clean/jpm_guidance.csv
```

- `data/manual/jpm_guidance_raw.csv` has every full-year guidance number JPM gave (2022–2026): NII, NII ex-Markets, adjusted expense, and the 17% ROTCE target. There's one row per update, each with its event, date and source link.
- `data/manual/jpm_actuals_manual.csv` holds actuals that aren't in SEC XBRL data (NII ex-Markets, adjusted expense, ROTCE). Total NII actuals come from `bank_financials.csv`.
- Rows marked `verified = check` need confirming against JPM's own earnings deck.
- **To add a new update**, append a row to `jpm_guidance_raw.csv` and rerun.

## Shared data contract

Every model reads from `data/clean/bank_financials.csv`:

| Column | Example | Notes |
|---|---|---|
| `bank` | JPM | Ticker |
| `period_end` | 2024-03-31 | Quarter-end date |
| `metric` | total_deposits | Names are defined in `docs/metric_dictionary.md` |
| `value` | 1234.5 | USD millions (example value only) |

Don't edit this file by hand. Change `pipeline/clean.py` and rerun it.

## Working together

- Pull before you start: `git pull`
- Keep your work in your sub-team's `models/` folder
- Commit small and often, with clear messages (e.g. `add deposit beta chart`)

## Models (Phase 2)

Each model is one file in `models/fpa_strategy/` or `models/commercial_cib/`, built the same way so an AI agent can call it later:

- `SPEC`: a plain-language description of the model, its params (with defaults) and what it returns
- `run(params) -> {"table": [...], "chart": path, "takeaways": [...]}`
- Data comes only through `pipeline/load.py`; models never read or change `data/` files themselves

| Model | File | Owner |
|---|---|---|
| Budget variance | `models/fpa_strategy/budget_variance.py` | Tarini |
| Strategy scorecard | `models/fpa_strategy/strategy_scorecard.py` | Gemma |
| Deposit pricing | `models/commercial_cib/deposit_pricing.py` | Anvita |
| Liquidity forecast | `models/commercial_cib/liquidity_forecast.py` | Sasha |

```bash
python3 -m models          # lists every model and runs each with its defaults
```

