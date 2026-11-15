# Metric Dictionary

One definition for every number we use, so both sub-teams calculate things the same way.
The code that does the math is in `pipeline/metrics.py`. **If you change a formula, change it in both places.**

**Files**
- `data/clean/bank_financials.csv`: base metrics from SEC filings (`clean.py`)
- `data/clean/bank_ratios.csv`: the ratios below (`metrics.py`)
- `data/clean/rates.csv`: Fed funds, 2-year Treasury and rate-cycle phase by quarter (`fetch_fred.py`)

---

## Conventions

| Rule | Definition |
|---|---|
| Units | Dollar amounts in **USD millions**. Ratios in **percent** (1.95 = 1.95%), except deposit beta, which is a plain ratio |
| Periods | Calendar quarters; `period_end` is the quarter-end date |
| Flows vs. balances | Income-statement items are **3-month** amounts. Balance-sheet items are **quarter-end** values |
| Q4 | Q4 flow = full-year 10-K amount − (Q1 + Q2 + Q3) |
| Average balance | `avg(X)` = (prior quarter-end X + this quarter-end X) ÷ 2. So 2021 Q1, the first quarter in the data, has no average (and no cost of deposits). Year-over-year growth starts in 2022 Q1 |
| Annualizing | Quarterly flow × 4 |
| Restatements | If a period was filed more than once, the most recent filing wins |

---

## Base metrics (`bank_financials.csv`)

| Metric | Type | What it is | XBRL tag(s), in priority order |
|---|---|---|---|
| `total_deposits` | Balance | All customer deposits (interest-bearing + noninterest-bearing) | `Deposits` |
| `total_loans` | Balance | Loans before the allowance for credit losses | `FinancingReceivableExcludingAccruedInterestBeforeAllowanceForCreditLoss`, `NotesReceivableGross`, … |
| `cash_and_due_from_banks` | Balance | Physical cash + balances due from other banks | `CashAndDueFromBanks` |
| `deposits_with_banks` | Balance | Interest-earning deposits at the Fed and other banks | `InterestBearingDepositsInBanks` |
| `cash_total` | Balance | `cash_and_due_from_banks` + `deposits_with_banks` | derived |
| `afs_securities` | Balance | Available-for-sale debt securities (fair value) | `DebtSecuritiesAvailableForSaleExcludingAccruedInterest`, `AvailableForSaleSecuritiesDebtSecurities` |
| `htm_securities` | Balance | Held-to-maturity debt securities (amortized cost) | `DebtSecuritiesHeldToMaturityExcludingAccruedInterestAfterAllowanceForCreditLoss`, `HeldToMaturitySecurities` |
| `securities_total` | Balance | `afs_securities` + `htm_securities` | derived |
| `interest_expense_deposits` | Flow | Interest paid to depositors | `InterestExpenseDeposits` |
| `total_interest_expense` | Flow | All interest expense (deposits, debt, repo, etc.) | `InterestExpenseOperating`, `InterestExpense` |
| `net_interest_income` | Flow | Interest income − interest expense (NII) | `InterestIncomeExpenseNet` |
| `noninterest_income` | Flow | Fees, trading, investment banking, card income, etc. | `NoninterestIncome` |
| `noninterest_expense` | Flow | Compensation, technology, occupancy, etc. | `NoninterestExpense` |

---

## Ratios (`bank_ratios.csv`)

### Deposit pricing

**Cost of deposits** (`cost_of_deposits`, % annualized)
```
cost_of_deposits = (interest_expense_deposits × 4) ÷ avg(total_deposits) × 100
```
What the bank pays, on average, for every dollar of deposits. This is an *all-in* cost, because it includes noninterest-bearing deposits, which cost nothing. Expect it to read lower than the "rate paid on interest-bearing deposits" figure in earnings decks.

**Deposit beta** (`deposit_beta_hiking`, `deposit_beta_easing`, ratio)
```
deposit_beta = (cost_of_deposits_t − cost_of_deposits_base) ÷ (fed_funds_t − fed_funds_base)
```
How much of the Fed's rate change the bank passed on to depositors, measured *cumulatively* from the start of each cycle:
- **Hiking cycle:** base = 2021 Q4 (the last quarter before the March 2022 first hike), measured through 2024 Q2
- **Easing cycle:** base = 2024 Q2 (the last quarter before the September 2024 first cut)

A beta of 0.30 means the bank passed through 30% of the Fed's move. In a hiking cycle, a lower beta is better for NII. Values are only shown once Fed funds has moved at least 50bp from the base, because smaller moves make the ratio swing wildly. Fed funds is the quarterly average of FRED series FEDFUNDS.

**Deposit beta vs. the 2-year Treasury** (`deposit_beta_hiking_2y`, `deposit_beta_easing_2y`, ratio)
```
deposit_beta_2y = (cost_of_deposits_t − cost_of_deposits_base) ÷ (dgs2_t − dgs2_base)
```
Same cycles and base quarters, measured against the 2-year Treasury yield (FRED series DGS2, quarterly average), which reflects where markets expect rates to go. Compare it with the Fed funds beta to see whether banks priced deposits off the Fed's actual moves or off expectations. The easing version is noisy: the 2-year rose again during 2026, so some quarters move less than 50bp from the base and are left blank.

**Deposit interest share** (`deposit_interest_share`, %)
```
deposit_interest_share = interest_expense_deposits ÷ total_interest_expense × 100
```
How much of the bank's total interest bill comes from deposits rather than debt and wholesale funding.

### Liquidity and balance sheet

**Loan-to-deposit ratio** (`loan_to_deposit`, %)
```
loan_to_deposit = total_loans ÷ total_deposits × 100
```
How much of the deposit base is lent out. Lower means more liquidity and less reliance on wholesale funding, but also less loan income.

**Liquidity ratio** (`liquidity_ratio`, %)
```
liquidity_ratio = (cash_total + securities_total) ÷ total_deposits × 100
```
Cash and securities available to cover deposit outflows. This is our simple version, *not* the regulatory LCR.

**Deposit growth, YoY** (`deposit_growth_yoy`, %)
```
deposit_growth_yoy = total_deposits_t ÷ total_deposits_(t−4) − 1, × 100
```

### Earnings and efficiency

**Efficiency ratio** (`efficiency_ratio`, %)
```
efficiency_ratio = noninterest_expense ÷ (net_interest_income + noninterest_income) × 100
```
Cents of expense per dollar of revenue; lower is better. JPM calls this its "overhead ratio," but JPM uses *managed* (tax-equivalent) revenue, so its reported number is slightly lower than ours.

**NII growth** (`nii_growth_qoq`, `nii_growth_yoy`, %)
```
nii_growth_qoq = NII_t ÷ NII_(t−1) − 1, × 100
nii_growth_yoy = NII_t ÷ NII_(t−4) − 1, × 100
```

---

## JPM reference values

These come from our own pipeline. Use them as a sanity check if you change any code.

| Ratio | 2021 Q4 (pre-hike) | 2024 Q3 (peak rates) | 2026 Q3 (latest) |
|---|---|---|---|
| Cost of deposits | 0.02% | 2.14% | 1.66% |
| Loan-to-deposit | 41.0% | 52.9% | 53.8% |
| Liquidity ratio | 57.4% | 44.0% | 41.3% |
| Efficiency ratio | 61.1% | 52.9% | 54.4% |
| Deposit interest share | 9.0% | 47.8% | 43.8% |

**One-time items to know about** (they make single quarters look unusual):
- **2023 Q2:** JPM acquired First Republic, so loans and loan-to-deposit step up
- **2023 Q4:** the FDIC special assessment raised expenses (efficiency ratio 63.5%)
- **2024 Q2:** JPM booked a one-time gain on Visa shares, which raised noninterest income (efficiency ratio 47.2%)

---

## Not included (yet)

- **Net interest margin (NIM)** needs average interest-earning assets, which isn't a standard XBRL tag. Add it from the earnings supplements if a model needs it.
- **Rate paid on interest-bearing deposits only** needs average interest-bearing deposit balances, which come from the 10-K average-balance tables.
