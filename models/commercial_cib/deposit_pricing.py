"""Model 3: Deposit pricing. Owner: Anvita (Team B: Commercial / CIB).

Question: how much of the Fed's moves did each bank pass on to depositors, and why did
pass-through on cuts lag pass-through on hikes?

STARTER: run() already returns each bank's latest hiking and easing betas so the plumbing works.
TODO (Anvita): betas by rate phase, the cost-of-deposits vs. Fed funds chart with phases shaded,
and 3 takeaways (e.g. why Wells Fargo's easing beta is the lowest).
"""
from pipeline.load import ALL_BANKS, load_ratios

SPEC = {
    "name": "deposit_pricing",
    "description": "Deposit betas by bank: how much of the Fed's rate moves each bank passed on "
                   "to depositors in the hiking and easing cycles, vs. Fed funds or the 2-year Treasury.",
    "params": {
        "banks": "list of tickers; default all 5 (JPM, BAC, WFC, PNC, TFC)",
        "rate": "'fed_funds' or 'dgs2' (2-year Treasury); default 'fed_funds'",
    },
    "returns": "table of hiking and easing betas per bank, a chart path, 3 takeaway sentences",
}


def run(params: dict) -> dict:
    banks = params.get("banks", ALL_BANKS)
    suffix = "_2y" if params.get("rate", "fed_funds") == "dgs2" else ""
    r = load_ratios(banks)
    if len(banks) == 1:
        r = r.assign(bank=banks[0]).set_index("bank", append=True).swaplevel()
    rows = []
    for bank, g in r.groupby(level="bank"):
        hike = g[f"deposit_beta_hiking{suffix}"].dropna()
        ease = g[f"deposit_beta_easing{suffix}"].dropna()
        rows.append({"bank": bank,
                     "hiking_beta": round(float(hike.iloc[-1]), 3) if len(hike) else None,
                     "easing_beta": round(float(ease.iloc[-1]), 3) if len(ease) else None})
    return {"table": rows, "chart": None, "takeaways": []}  # TODO: chart + takeaways
