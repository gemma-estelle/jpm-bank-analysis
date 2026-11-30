"""Rerun Models 3 and 4 and print the numbers used in the CIB deck."""
import pandas as pd
from models.commercial_cib.deposit_pricing import run as run_model3
from models.commercial_cib.liquidity_forecast import run as run_model4

pd.set_option("display.width", 200)
pd.set_option("display.max_columns", None)

# ---- Model 3: deposit pricing (renames match the shared tables to Anvita's names)
rates = pd.read_csv("data/clean/rates.csv").rename(
    columns={"fed_funds": "fed_funds_avg", "dgs2": "ust_2y_avg"})
fin = pd.read_csv("data/clean/bank_financials.csv").replace(
    {"metric": {"interest_expense_deposits": "int_exp_deposits"}})
m3 = run_model3({"bank_financials": fin, "rates": rates})

print("\n=== MODEL 3: deposit betas (Anvita's slides 8 and 10) ===")
cols = ["bank", "phase", "cumulative_beta", "best_lag_qtrs", "r_squared"]
print(m3[cols].round(2).to_string(index=False))

# ---- Model 4: liquidity forecast (uses the summary.csv Model 3 just saved)
m4 = run_model4()
end = m4["table"].loc["2027Q3"]

print("\n=== MODEL 4: liquidity ratio at Q3 2027, % (slides 14, 15, 21) ===")
print(end.pivot(index="bank", columns="scenario", values="liquidity_ratio"))

print("\n=== MODEL 4: cost of deposits at Q3 2027, % (slides 16, 21) ===")
print(end.pivot(index="bank", columns="scenario", values="cost_of_deposits").round(2))

print("\n=== Loan-to-deposit at Q3 2027, flat, % (slides 15, 17, 21) ===")
print(end[end["scenario"] == "flat"].set_index("bank")["loan_to_deposit"])

print("\n=== JPM annual deposit interest vs. flat (slides 16, 17) ===")
jpm = end[end["bank"] == "JPM"].set_index("scenario")
flat = jpm.loc["flat", "cost_of_deposits"]
for s in ["cut", "hike"]:
    gap = (jpm.loc[s, "cost_of_deposits"] - flat) / 100
    dollars = gap * jpm.loc[s, "deposits"] / 1000  # deposits are in $M, so this is $B
    print(f"  {s}: {dollars:+.1f}B a year")

print("\n=== Today's liquidity ratio (slides 14, 15) ===")
for line in m4["takeaways"]:
    print(" ", line)