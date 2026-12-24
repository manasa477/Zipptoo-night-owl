"""End-to-end runner for the Zippto Night Owl submission pipeline."""
import json
from pathlib import Path
import pandas as pd

from src.data_loader import discover_raw_tables, pick_table, print_schema_summary, find_col
from src.cleaning import clean_orders, format_dq_markdown
from src.analytics import (
    compute_unit_economics,
    run_experiment_readout,
    compute_12_questions,
    bonus_daytime_halo,
    bonus_4week_forecast,
)

ROOT = Path(__file__).resolve().parent.parent
PROC_DIR = ROOT / "data" / "processed"
OUT_DIR = ROOT / "outputs"


def write_answer_table_md(answers: dict, path: Path) -> None:
    lines = [
        "# M3: The 12 Business Questions — Answer Table",
        "",
        "*(All answers computed on cleaned, delivered orders. Night = 00:00–04:00 IST. Since launch = >= 2026-09-28 00:00 IST.)*",
        "",
        "| # | Question | Computed Answer | SQL Query Reference |",
        "|---:|---|---|---|",
        f"| 1 | Delivered orders after cleaning (all 16 weeks) | {answers['Q1_delivered_orders_all_16w']:,} | `sql/zippto_analysis.sql` → Q1 |",
        f"| 2 | Net GMV (GMV - refunds) by city since launch, ranked | {answers['Q2_net_gmv_by_city_ranked']} | `sql/zippto_analysis.sql` → Q2 |",
        f"| 3 | Share of orders since launch that are night orders (%) | {answers['Q3_night_order_share_pct']}% | `sql/zippto_analysis.sql` → Q3 |",
        f"| 4 | AOV (GMV) of night and day orders since launch | Night: {answers['Q4_aov_night']} / Day: {answers['Q4_aov_day']} | `sql/zippto_analysis.sql` → Q4 |",
        f"| 5 | On-time % for night and day orders since launch | Night: {answers['Q5_on_time_night_pct']}% / Day: {answers['Q5_on_time_day_pct']}% | `sql/zippto_analysis.sql` → Q5 |",
        f"| 6 | Contribution margin/order (night vs day, since launch) | Night: {answers['Q6_margin_per_order_night']} / Day: {answers['Q6_margin_per_order_day']} | `sql/zippto_analysis.sql` → Q6 |",
        f"| 7 | City with most negative contribution margin/night order | {answers['Q7_worst_margin_city_night']} | `sql/zippto_analysis.sql` → Q7 |",
        f"| 8 | Night repeat rate (% with 2+ night orders since launch) | {answers['Q8_night_repeat_rate_pct']}% | `sql/zippto_analysis.sql` → Q8 |",
        f"| 9 | Refund rate (refunded GMV % of GMV) night vs day | Night: {answers['Q9_refund_rate_night_pct']}% / Day: {answers['Q9_refund_rate_day_pct']}% | `sql/zippto_analysis.sql` → Q9 |",
        f"| 10 | Duplicate order rows removed | {answers['Q10_duplicate_rows_removed']:,} | `sql/zippto_analysis.sql` → Q10 |",
        f"| 11 | Raw rows with timestamps in UTC | {answers['Q11_raw_utc_rows']:,} | `sql/zippto_analysis.sql` → Q11 |",
        f"| 12 | Experiment: night orders/assigned user (free vs control) & % lift | {answers['Q12_experiment_night_orders_per_user']} | `sql/zippto_analysis.sql` → Q12 |",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    PROC_DIR.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    tables = discover_raw_tables()
    print_schema_summary(tables)

    raw_orders = pick_table(tables, ("orders", "order"))
    if raw_orders is None:
        raise ValueError("Could not find an orders table in data/raw/.")

    print("[1/5] Running M1 data quality & cleaning...")
    cleaning_res = clean_orders(raw_orders)
    (OUT_DIR / "data_quality_log.md").write_text(format_dq_markdown(cleaning_res), encoding="utf-8")

    # Optional: join cost sheet & experiment table if present
    orders_df = cleaning_res.orders_clean.copy()
    exp_df = pick_table(tables, ("experiment", "assignment", "ab_test"))
    cost_df = pick_table(tables, ("cost",))

    rider_col = find_col(orders_df, ("rider_cost", "delivery_cost"))
    print("[2/5] Running M2 unit economics...")
    ue = compute_unit_economics(
        orders_df[orders_df["is_delivered"]].copy(),
        night_store_cost_total=0.0,  # TODO: pass total store-night cost from cost sheet after verifying schema
        rider_cost_per_order_col=rider_col,
    )
    if cost_df is not None:
        print(f"    NOTE: Cost sheet loaded ({list(cost_df.columns)}). Wire exact rider/packaging/store-night join once schema is confirmed.")

    exp_res = None
    if exp_df is not None:
        print("[3/5] Running M4 experiment readout...")
        u_col = find_col(exp_df, ("customer_id", "user_id")) or "customer_id"
        g_col = find_col(exp_df, ("group", "variant", "treatment", "arm")) or "group"
        if u_col != "customer_id":
            exp_df = exp_df.rename(columns={u_col: "customer_id"})
        exp_res = run_experiment_readout(ue["orders_with_margin"], exp_df, "customer_id", g_col)
        exp_res["weekly_trend"].to_csv(OUT_DIR / "experiment_weekly_trend.csv", index=False)
        # Attach experiment group to processed orders for dashboard filtering
        exp_map = exp_df[["customer_id", g_col]].drop_duplicates().rename(columns={g_col: "experiment_group"})
        orders_out = ue["orders_with_margin"].merge(exp_map, on="customer_id", how="left")
    else:
        orders_out = ue["orders_with_margin"].copy()
        orders_out["experiment_group"] = "unassigned"

    print("[4/5] Computing M3 12 business questions...")
    answers = compute_12_questions(cleaning_res, orders_out, exp_res)
    write_answer_table_md(answers, OUT_DIR / "answer_table.md")
    (OUT_DIR / "metrics.json").write_text(json.dumps(answers, indent=2, default=str), encoding="utf-8")
    ue["by_band"].to_csv(OUT_DIR / "unit_economics_by_band.csv", index=False)
    ue["by_city_band"].to_csv(OUT_DIR / "unit_economics_by_city_band.csv", index=False)

    print("[5/5] Running Bonus analyses & exporting processed data...")
    halo = bonus_daytime_halo(orders_out)
    halo["halo_table"].to_csv(OUT_DIR / "bonus_daytime_halo.csv", index=False)
    fcst = bonus_4week_forecast(orders_out)
    fcst.to_csv(OUT_DIR / "bonus_4week_forecast.csv", index=False)

    # Save cleaned dashboard dataset (Parquet is compact & fast for Streamlit Cloud)
    cols_keep = [
        c for c in [
            "order_id", "customer_id", "city_clean", "order_ts_ist", "order_date_ist",
            "order_hour_ist", "hour_band", "is_night", "since_launch", "week_start",
            "experiment_group", "gmv", "discount", "refund_amount", "net_gmv",
            "delivery_fee", "net_revenue", "rider_cost", "packaging_cost",
            "allocated_night_store_cost", "contribution_margin", "is_on_time", "is_delivered"
        ] if c in orders_out.columns
    ]
    orders_out[cols_keep].to_parquet(PROC_DIR / "dashboard_orders.parquet", index=False)

    print("\nDone! Generated:")
    print(f"  - {OUT_DIR / 'data_quality_log.md'}")
    print(f"  - {OUT_DIR / 'answer_table.md'}")
    print(f"  - {OUT_DIR / 'unit_economics_by_band.csv'}")
    print(f"  - {OUT_DIR / 'unit_economics_by_city_band.csv'}")
    print(f"  - {OUT_DIR / 'bonus_daytime_halo.csv'}")
    print(f"  - {OUT_DIR / 'bonus_4week_forecast.csv'}")
    print(f"  - {PROC_DIR / 'dashboard_orders.parquet'}")


if __name__ == "__main__":
    main()
