# Walkthrough Prep Guide (From Evaluation Checklist)

The brief states the walkthrough will ask you about **three specific topics**. Prepare crisp 60-second answers backed by your actual numbers:

## 1. A Cleaning Decision (M1)
- **Strongest example:** Mixed **UTC vs. IST timestamps**.
  - **Why it matters:** A `20:00 UTC` order is actually **`01:30 IST` the next day** — right inside the `00:00–04:00 IST` night window. Leaving it in UTC misclassifies it as a day order, shifts launch-date cutoff (`28 Sep 2026 00:00 IST`), and distorts night share, AOV, and unit economics.
  - **Backup examples:** Splitting negative refund rows before deduplicating (so you don't drop valid orders or double-count GMV); normalizing city aliases (`bangalore` / `BLR` → `Bengaluru`).

## 2. How You Computed Margin (M2)
Walk through the exact bridge line by line:
1. Start with **Gross GMV** (delivered, non-test, deduplicated orders).
2. Subtract **refunds** and **promo discounts**, add **delivery fee collected** → **Net Revenue**.
3. Subtract **rider cost** (matched by hour band from the cost sheet) and **packaging cost**.
4. Subtract **night store fixed costs** across **ALL store-nights since launch — including store-nights with zero orders** (using a `CROSS JOIN` of active night stores × calendar nights).
5. Divide total contribution margin by delivered order count → **Contribution Margin per Order**.

## 3. Whether the Experiment Result Could Be Wrong (M4)
Mention concrete threats to internal & external validity:
- **Sample Ratio Mismatch (SRM):** Check `chi2` p-value (`p < 0.01` signals logging/assignment bug).
- **Novelty effect:** Early weeks often show inflated trial; check if lift shrinks in Weeks 5–8.
- **SUTVA / Spillover:** Household members or friends in the same city sharing accounts/referrals, or free-delivery surge reducing rider availability (hurting control on-time %!).
- **Censoring / Selection:** Only 8 weeks post-launch; habit formation or churn may take longer to stabilize.
- **Zero-order / refund distortion:** If free delivery pulls lower-value or higher-refund orders, order lift can be positive while **margin per user** is negative.
