"""One way for every model to read the shared data.

    from pipeline.load import load_financials, load_ratios, load_rates, load_guidance

    fin = load_financials("JPM")              # grid: one row per quarter, one column per metric
    fin = load_financials(["JPM", "BAC"])     # several banks: index is (bank, period_end)
    ratios = load_ratios()                    # all 5 banks
    rates = load_rates()                      # one row per quarter: fed_funds, dgs2, phase
    guide = load_guidance()                   # JPM guidance vs. actuals, one row per update

Models never read data/ files directly and never change them: a missing metric is
added in clean.py or metrics.py, so all four models stay on the same numbers.
"""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "clean"
ALL_BANKS = ["JPM", "BAC", "WFC", "PNC", "TFC"]


def _grid(path: Path, banks) -> pd.DataFrame:
    df = pd.read_csv(path)
    if banks is not None:
        banks = [banks] if isinstance(banks, str) else list(banks)
        df = df[df.bank.isin(banks)]
    else:
        banks = sorted(df.bank.unique())
    wide = df.pivot_table(index=["bank", "period_end"], columns="metric", values="value").sort_index()
    wide.columns.name = None
    return wide.droplevel("bank") if len(banks) == 1 else wide


def load_financials(banks=None) -> pd.DataFrame:
    """bank_financials.csv as a grid, USD millions. banks: a ticker, a list, or None for all."""
    return _grid(CLEAN / "bank_financials.csv", banks)


def load_ratios(banks=None) -> pd.DataFrame:
    """bank_ratios.csv as a grid. Percents are in % (1.95 = 1.95%); betas are plain ratios."""
    return _grid(CLEAN / "bank_ratios.csv", banks)


def load_rates() -> pd.DataFrame:
    """rates.csv indexed by period_end: fed_funds, dgs2 (both %), d_fed_funds, phase."""
    return pd.read_csv(CLEAN / "rates.csv").set_index("period_end")


def load_guidance() -> pd.DataFrame:
    """jpm_guidance.csv: one row per guidance update, with the actual where the year is done."""
    return pd.read_csv(CLEAN / "jpm_guidance.csv")
