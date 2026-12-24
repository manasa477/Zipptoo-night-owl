# Zippto Night Owl: Are Late-Night Orders Making or Losing Money?

**India AI Open — Round 2 (Data Analyst · Gen AI Build)**
Deadline: Sun 27 Dec 2026, 11:59 PM IST

This repository is a complete, end-to-end submission package for the **Zippto Night Owl** case study. It covers every mandatory requirement (**M1–M7**), the **12 business questions**, the **live Streamlit dashboard**, and **all 3 bonus analyses** (daytime halo effect, 4-week night demand forecast, and "Ask the Data" chat).

> **Note on Data Grounding:** Raw dataset files are excluded from Git (see `.gitignore`) or placed locally in `data/raw/`. No synthetic or fabricated numbers are hardcoded anywhere in this repository—every metric, table, chart, and answer populates directly from the official dataset when you run the pipeline.

---

## Project Structure

```text
zippto-night-owl/
├── data/
│   ├── raw/                     # Drop extracted zippto_night_owl_v1_1.zip files here
│   └── processed/               # Generated cleaned parquet/CSV tables
├── sql/
│   └── zippto_analysis.sql      # Complete DuckDB/PostgreSQL queries for all 12 questions
├── src/
│   ├── __init__.py
│   ├── data_loader.py           # Auto-discovers raw CSV/XLSX tables & inspects schemas
│   ├── cleaning.py              # M1: Duplicates, city spelling, UTC->IST, negative refunds, test orders
│   ├── analytics.py             # M2 Unit Economics, M3 12 Questions, M4 Experiment, Bonus Halo & Forecast
│   └── run_pipeline.py          # Single command runner -> generates outputs & report drafts
├── outputs/                     # Generated JSON/CSV metrics, answer_table.md, data_quality_log.md
├── reports/
│   ├── REPORT.md                # Full technical & business report (export to PDF / Google Doc)
│   ├── CFO_MEMO.md              # M6: 1-page executive memo for the CFO
│   └── AI_JUDGMENT.md           # M7: Honest, specific AI judgment log
├── docs/
│   └── WALKTHROUGH_PREP.md      # Prep notes for the 3 judge walkthrough questions
├── app.py                       # M5: Interactive Streamlit dashboard + Bonus "Ask the Data" chat
├── requirements.txt
└── .gitignore
```

---

## Quick Start (5 Minutes)

### 1. Setup Environment
```bash
python -m venv .venv
source .venv/bin/activate        # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Add the Official Dataset
Extract `zippto_night_owl_v1_1.zip` into `data/raw/` (so files like `orders.csv`, `customers.csv`, `stores.csv`, `riders.csv`, `experiment_assignment.csv`, and cost sheet CSV/XLSX live directly inside `data/raw/`).

### 3. Run the Full Analysis Pipeline
```bash
python src/run_pipeline.py
```
This will:
- Print exact table schemas and row counts so you can verify column mapping.
- Clean the data (**M1**) and write `outputs/data_quality_log.md` with before/after counts.
- Compute unit economics (**M2**) by hour band and city, including **store-nights with zero orders**.
- Answer all **12 business questions** (**M3**) and save `outputs/answer_table.md` and `outputs/metrics.json`.
- Run the **free-delivery A/B experiment readout** (**M4**): SRM/randomization check, conversion, frequency, AOV, contribution margin, Welch t-tests, 95% CIs, and weekly novelty check.
- Run **Bonus** analyses: daytime halo effect & 4-week night demand forecast.
- Save cleaned datasets into `data/processed/` for the dashboard.

### 4. Launch the Live Dashboard (M5 + Bonus Chat)
```bash
streamlit run app.py
```

### 5. Deploy Publicly for Submission
1. **GitHub:** Push this folder to a **public** GitHub repository created after the brief unlocked.
2. **Streamlit Community Cloud:** Connect your repo at `share.streamlit.io`, set main file path to `app.py`, and deploy.
   - *Tip:* If your raw CSVs are too large for GitHub, upload a compact aggregated/processed file (`data/processed/dashboard_orders.parquet` or `.csv.gz`) or commit only the processed file with Git LFS / cloud URL.
3. **Report Doc (Public Link):** Update `reports/CFO_MEMO.md`, `reports/REPORT.md`, and `reports/AI_JUDGMENT.md` with the exact numbers printed in `outputs/answer_table.md` and `outputs/data_quality_log.md`, then export as a public PDF in your repo or a public Google Doc.

---

## Core Requirements Checklist

- [x] **M1 Data quality:** Full cleaning pipeline & before/after audit log (`src/cleaning.py`, `outputs/data_quality_log.md`)
- [x] **M2 Unit economics:** GMV → net revenue after discounts → rider, packaging & night store cost (incl. zero-order store-nights)
- [x] **M3 12 questions:** Python computation + corresponding SQL queries (`sql/zippto_analysis.sql`, `outputs/answer_table.md`)
- [x] **M4 Experiment readout:** SRM/randomization check, conversion, frequency, AOV, margin, p-values, 95% CIs, weekly novelty trend
- [x] **M5 Dashboard:** Orders, GMV, AOV, margin/order, repeat rate, on-time %, filters (city, hour band, week, experiment group) + drill-down
- [x] **M6 CFO memo:** 1-page decision memo template (`reports/CFO_MEMO.md`)
- [x] **M7 AI judgment:** Honest, specific AI usage, verification & failure case (`reports/AI_JUDGMENT.md`)
- [x] **Bonus (+30 pts):** Daytime halo analysis, 4-week night demand forecast, and "Ask the Data" chat tab in Streamlit
