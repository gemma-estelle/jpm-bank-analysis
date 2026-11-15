"""Model 4: Liquidity forecast. Owner: Sasha (Team B: Commercial / CIB).

Question: where are deposits and liquidity heading over the next 4 quarters if rates are
flat, cut, or hiked?

STARTER: run() already returns each bank's latest liquidity and loan-to-deposit ratios.
TODO (Sasha): project deposits and deposit costs per scenario using the easing betas from
Model 3 (deposit_pricing) and recent deposit growth, recompute the ratios, chart the paths,
and write 3 takeaways.
"""
from pipeline.load import ALL_BANKS, load_ratios

SPEC = {
    "name": "liquidity_forecast",
    "description": "Projects each bank's deposits, liquidity ratio and loan-to-deposit ratio "
                   "over the next 4 quarters under different Fed funds scenarios.",
    "params": {
        "banks": "list of tickers; default all 5",
        "scenarios": "dict of name -> Fed funds change over 4 quarters in percentage points; "
                     "default {'flat': 0, 'cut': -1.0, 'hike': 0.5}",
        "quarters": "how many quarters ahead; default 4",
    },
    "returns": "table of projected ratios per bank, scenario and quarter, a chart path, 3 takeaways",
}

DEFAULT_SCENARIOS = {"flat": 0.0, "cut": -1.0, "hike": 0.5}


def run(params: dict) -> dict:
    banks = params.get("banks", ALL_BANKS)
    r = load_ratios(banks)
    if len(banks) == 1:
        r = r.assign(bank=banks[0]).set_index("bank", append=True).swaplevel()
    latest = r.groupby(level="bank").tail(1)
    rows = [{"bank": b, "period_end": d,
             "liquidity_ratio": round(float(x.liquidity_ratio), 1),
             "loan_to_deposit": round(float(x.loan_to_deposit), 1)}
            for (b, d), x in latest.iterrows()]
    return {"table": rows, "chart": None, "takeaways": []}  # TODO: scenarios, chart, takeaways
