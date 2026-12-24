# CFO Decision Memo — Zippto Night Owl (00:00–04:00 IST)

**To:** Chief Financial Officer, Zippto
**From:** Data Analytics Team
**Date:** [Insert Date, e.g. 27 December 2026]
**Subject:** Recommendation on Midnight–4 AM Delivery Program & Free-Delivery Waiver

---

## Decision

**[CHOOSE ONE AFTER RUNNING PIPELINE: e.g., Targeted Scale & Re-price / Pause Free Delivery / Keep Only in Profitable Cities / Sunset]**

Keep/pause/modify Zippto Night Owl in **[City List]** and **[eliminate / introduce a minimum-order threshold of ₹X on]** the free-delivery waiver starting **[Effective Date]**.

## Three Pieces of Evidence

1. **Unit Economics (M2 — Including Zero-Order Store-Nights):**
   - Night contribution margin per order is **₹[Q6 Night Margin]** vs. **₹[Q6 Day Margin]** for day orders.
   - Across cities, **[Worst City from Q7]** burns the most cash (**₹[Value]/order**), whereas **[Best City]** performs closest to breakeven (**₹[Value]/order**).
   - Fixed night store costs across empty store-nights account for **₹[Amount]/order** of drag.

2. **Demand & Repeat Habit (M3 — Q3, Q5, Q8, Q9):**
   - Night orders represent **[Q3]%** of post-launch volume, with an AOV of **₹[Q4 Night]** vs. **₹[Q4 Day]** during the day.
   - Night repeat rate is **[Q8]%** (customers placing 2+ night orders since 28 Sep 2026 IST).
   - Operational reliability & leakage: On-time % is **[Q5 Night]%** (vs. **[Q5 Day]%** day) and refund rate is **[Q9 Night]%** (vs. **[Q9 Day]%** day).

3. **Free-Delivery Experiment Readout (M4 — Q12):**
   - SRM / randomization check: **p = [SRM p-value]** across **[N_treat]** free-delivery vs. **[N_ctrl]** control users.
   - Lift in night orders per assigned user: **[Lift %]** (**95% CI: [low, high]**, **p = [p-value]**).
   - Impact on contribution margin per user: **₹[Margin Diff]** (**95% CI: [low, high]**). Weekly trend check indicates **[sustained lift / novelty decay after Week X]**.

## Key Risks & Mitigations

- **Demand Erosion Risk:** Ending free delivery may reduce night volume by ~**[X]%**; mitigate via a minimum cart threshold rather than a flat fee hike.
- **Halo Effect Uncertainty:** If night users place incremental daytime orders (see Bonus analysis), shutting down Night Owl entirely could reduce high-margin daytime revenue.
- **Novelty / Seasonality Risk:** 8 weeks post-launch may still reflect initial curiosity or festive peaks; re-audit at Week 12 before permanent store shutdowns.
