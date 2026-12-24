# Zippto Night Owl — Full Analytical Report

*(Replace bracketed placeholders with the exact figures from `outputs/data_quality_log.md`, `outputs/answer_table.md`, and `outputs/*.csv` after running `python src/run_pipeline.py`, then export to PDF or a public Google Doc.)*

## 1. Executive Summary
- Verdict: **[Decision]**
- Core takeaway from unit economics (**M2**): **[Key insight]**
- Core takeaway from experiment (**M4**): **[Key insight]**

## 2. Data Quality & Cleaning Audit (M1)
Paste contents of `outputs/data_quality_log.md`.

## 3. Unit Economics Build-Up (M2)
Paste summary from `outputs/unit_economics_by_band.csv` and `outputs/unit_economics_by_city_band.csv`.
Include waterfall: `GMV -> (-Refunds) -> (-Discounts) -> (+Delivery Fee) = Net Revenue -> (-Rider Cost) -> (-Packaging) -> (-Night Store Fixed Cost incl. zero-order store-nights) = Contribution Margin`.

## 4. Answers to the 12 Business Questions (M3)
Paste contents of `outputs/answer_table.md`.

## 5. Free-Delivery Experiment Readout (M4)
- **Randomization / SRM check:** `[n_free_delivery]` vs `[n_control]`, chi-square p = `[p_srm]`.
- **Primary & secondary outcomes:** Conversion, night orders/user, frequency given conversion, margin/user with 95% CIs and p-values.
- **Novelty effect check:** Weekly orders & lift trajectory from `outputs/experiment_weekly_trend.csv`.

## 6. Bonus Analyses (+30 pts)
- **Daytime halo effect:** Summarize `outputs/bonus_daytime_halo.csv`.
- **4-week night demand forecast:** Summarize `outputs/bonus_4week_forecast.csv`.
- **"Ask the Data" chat:** Live in the Streamlit dashboard (`app.py`, Tab 4).

## 7. CFO Memo (M6)
See `reports/CFO_MEMO.md`.

## 8. AI Judgment (M7)
See `reports/AI_JUDGMENT.md`.
