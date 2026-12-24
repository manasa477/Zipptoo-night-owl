"""M2 Unit Economics, M3 12 Business Questions, M4 Experiment Readout & Bonus Analyses."""
from typing import Dict, Any, Optional
import numpy as np
import pandas as pd
from scipy import stats


def _safe_div(num: float, den: float) -> float:
    return float(num) / float(den) if den and den != 0 else np.nan


def compute_unit_economics(
    orders_deliv: pd.DataFrame,
    night_store_cost_total: float = 0.0,
    rider_cost_per_order_col: Optional[str] = None,
    packaging_cost_per_order: float = 0.0,
) -> Dict[str, pd.DataFrame]:
    """Build M2 contribution margin bridge:
    GMV -> Net Revenue (GMV - refunds - discounts + delivery_fee)
        -> minus rider cost, packaging cost, and night store cost (incl. zero-order store-nights).
    """
    df = orders_deliv.copy()

    if rider_cost_per_order_col and rider_cost_per_order_col in df.columns:
        df["rider_cost"] = pd.to_numeric(df[rider_cost_per_order_col], errors="coerce").fillna(0.0)
    elif "rider_cost" not in df.columns:
        df["rider_cost"] = 0.0

    if "packaging_cost" not in df.columns:
        df["packaging_cost"] = packaging_cost_per_order

    df["net_revenue"] = df["gmv"] - df["refund_amount"] - df["discount"] + df["delivery_fee"]
    df["pre_store_margin"] = df["net_revenue"] - df["rider_cost"] - df["packaging_cost"]

    # Allocate night store fixed cost across night orders (since launch)
    night_mask = df["is_night"] & df["since_launch"]
    n_night = int(night_mask.sum())
    df["allocated_night_store_cost"] = 0.0
    if n_night > 0 and night_store_cost_total > 0:
        df.loc[night_mask, "allocated_night_store_cost"] = night_store_cost_total / n_night

    df["contribution_margin"] = df["pre_store_margin"] - df["allocated_night_store_cost"]

    sl = df[df["since_launch"]].copy()

    by_band = (
        sl.groupby("hour_band", as_index=False)
        .agg(
            orders=("order_id", "count"),
            gmv=("gmv", "sum"),
            refunds=("refund_amount", "sum"),
            discounts=("discount", "sum"),
            delivery_fee=("delivery_fee", "sum"),
            net_revenue=("net_revenue", "sum"),
            rider_cost=("rider_cost", "sum"),
            packaging_cost=("packaging_cost", "sum"),
            night_store_cost=("allocated_night_store_cost", "sum"),
            contribution_margin=("contribution_margin", "sum"),
        )
    )
    by_band["margin_per_order"] = by_band["contribution_margin"] / by_band["orders"].replace(0, np.nan)
    by_band["aov"] = by_band["gmv"] / by_band["orders"].replace(0, np.nan)

    by_city_band = (
        sl.groupby(["city_clean", "hour_band"], as_index=False)
        .agg(
            orders=("order_id", "count"),
            gmv=("gmv", "sum"),
            net_revenue=("net_revenue", "sum"),
            contribution_margin=("contribution_margin", "sum"),
            on_time_pct=("is_on_time", "mean"),
        )
    )
    by_city_band["margin_per_order"] = by_city_band["contribution_margin"] / by_city_band["orders"].replace(0, np.nan)
    by_city_band["on_time_pct"] = by_city_band["on_time_pct"] * 100.0

    return {
        "orders_with_margin": df,
        "by_band": by_band,
        "by_city_band": by_city_band,
    }


def run_experiment_readout(
    orders_with_margin: pd.DataFrame,
    assignment_df: pd.DataFrame,
    user_col: str = "customer_id",
    group_col: str = "group",
) -> Dict[str, Any]:
    """M4 Experiment readout: SRM check, conversion, frequency, AOV, margin, CIs & novelty."""
    exp = assignment_df.copy()
    exp[group_col] = exp[group_col].astype(str).str.strip().str.lower()

    # Standardize group labels
    exp["variant"] = np.where(
        exp[group_col].str.contains("treat|free|test|var"),
        "free_delivery",
        "control",
    )

    counts = exp["variant"].value_counts()
    n_treat = int(counts.get("free_delivery", 0))
    n_ctrl = int(counts.get("control", 0))
    chi2_srm, p_srm = (np.nan, np.nan)
    if n_treat > 0 and n_ctrl > 0:
        chi2_srm, p_srm = stats.chisquare([n_treat, n_ctrl])

    # Night orders since launch per assigned user
    night_sl = orders_with_margin[
        orders_with_margin["since_launch"]
        & orders_with_margin["is_night"]
        & orders_with_margin["is_delivered"]
    ].copy()

    user_agg = (
        night_sl.groupby(user_col, as_index=False)
        .agg(
            night_orders=("order_id", "count"),
            night_gmv=("gmv", "sum"),
            night_margin=("contribution_margin", "sum"),
        )
    )
    panel = exp[[user_col, "variant"]].drop_duplicates().merge(user_agg, on=user_col, how="left")
    panel["night_orders"] = panel["night_orders"].fillna(0.0)
    panel["night_gmv"] = panel["night_gmv"].fillna(0.0)
    panel["night_margin"] = panel["night_margin"].fillna(0.0)
    panel["converted"] = (panel["night_orders"] > 0).astype(float)

    def _welch_ci(col: str, subset_mask=None) -> Dict[str, float]:
        sub = panel if subset_mask is None else panel[subset_mask]
        a = sub.loc[sub["variant"] == "free_delivery", col].dropna().values
        b = sub.loc[sub["variant"] == "control", col].dropna().values
        if len(a) < 2 or len(b) < 2:
            return {"treat_mean": np.nan, "ctrl_mean": np.nan, "diff": np.nan, "lift_pct": np.nan, "p_value": np.nan, "ci_low": np.nan, "ci_high": np.nan}
        m_a, m_b = float(np.mean(a)), float(np.mean(b))
        diff = m_a - m_b
        se = float(np.sqrt(np.var(a, ddof=1) / len(a) + np.var(b, ddof=1) / len(b)))
        t_stat, p_val = stats.ttest_ind(a, b, equal_var=False)
        ci_low, ci_high = diff - 1.96 * se, diff + 1.96 * se
        return {
            "treat_mean": m_a,
            "ctrl_mean": m_b,
            "diff": diff,
            "lift_pct": _safe_div(diff, m_b) * 100.0,
            "p_value": float(p_val),
            "ci_low": float(ci_low),
            "ci_high": float(ci_high),
        }

    # Weekly novelty effect check
    night_with_grp = night_sl.merge(exp[[user_col, "variant"]].drop_duplicates(), on=user_col, how="inner")
    weekly = (
        night_with_grp.groupby(["week_start", "variant"], as_index=False)
        .agg(night_orders=("order_id", "count"), gmv=("gmv", "sum"))
        .sort_values("week_start")
    )

    return {
        "n_free_delivery": n_treat,
        "n_control": n_ctrl,
        "srm_chi2": float(chi2_srm) if pd.notna(chi2_srm) else None,
        "srm_p_value": float(p_srm) if pd.notna(p_srm) else None,
        "conversion": _welch_ci("converted"),
        "orders_per_user": _welch_ci("night_orders"),
        "margin_per_user": _welch_ci("night_margin"),
        "freq_given_converted": _welch_ci("night_orders", panel["converted"] == 1.0),
        "weekly_trend": weekly,
    }


def compute_12_questions(
    cleaning_res,
    orders_with_margin: pd.DataFrame,
    exp_res: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Answer all 12 official business questions on cleaned, delivered orders."""
    deliv = orders_with_margin[orders_with_margin["is_delivered"]].copy()
    sl = deliv[deliv["since_launch"]].copy()

    night_sl = sl[sl["is_night"]]
    day_sl = sl[~sl["is_night"]]

    q2_city_net_gmv = (
        sl.groupby("city_clean", as_index=False)["net_gmv"]
        .sum()
        .sort_values("net_gmv", ascending=False)
        .to_dict(orient="records")
    )

    city_night_margin = (
        night_sl.groupby("city_clean", as_index=False)
        .agg(orders=("order_id", "count"), margin=("contribution_margin", "sum"))
    )
    if len(city_night_margin) > 0:
        city_night_margin["margin_per_order"] = city_night_margin["margin"] / city_night_margin["orders"]
        worst_row = city_night_margin.sort_values("margin_per_order", ascending=True).iloc[0]
        q7_worst_city = f"{worst_row['city_clean']} ({worst_row['margin_per_order']:.2f} INR/order)"
    else:
        q7_worst_city = "N/A"

    # Q8 Night repeat rate
    cust_night_counts = night_sl.groupby("customer_id")["order_id"].count()
    q8_repeat_rate = _safe_div(int((cust_night_counts >= 2).sum()), len(cust_night_counts)) * 100.0

    # Q12
    q12 = None
    if exp_res and exp_res.get("orders_per_user"):
        q12 = exp_res["orders_per_user"]

    return {
        "Q1_delivered_orders_all_16w": int(len(deliv)),
        "Q2_net_gmv_by_city_ranked": q2_city_net_gmv,
        "Q3_night_order_share_pct": round(_safe_div(len(night_sl), len(sl)) * 100.0, 2),
        "Q4_aov_night": round(float(night_sl["gmv"].mean()), 2) if len(night_sl) else None,
        "Q4_aov_day": round(float(day_sl["gmv"].mean()), 2) if len(day_sl) else None,
        "Q5_on_time_night_pct": round(float(night_sl["is_on_time"].mean() * 100.0), 2) if night_sl["is_on_time"].notna().any() else None,
        "Q5_on_time_day_pct": round(float(day_sl["is_on_time"].mean() * 100.0), 2) if day_sl["is_on_time"].notna().any() else None,
        "Q6_margin_per_order_night": round(float(night_sl["contribution_margin"].mean()), 2) if len(night_sl) else None,
        "Q6_margin_per_order_day": round(float(day_sl["contribution_margin"].mean()), 2) if len(day_sl) else None,
        "Q7_worst_margin_city_night": q7_worst_city,
        "Q8_night_repeat_rate_pct": round(q8_repeat_rate, 2) if pd.notna(q8_repeat_rate) else None,
        "Q9_refund_rate_night_pct": round(_safe_div(night_sl["refund_amount"].sum(), night_sl["gmv"].sum()) * 100.0, 2),
        "Q9_refund_rate_day_pct": round(_safe_div(day_sl["refund_amount"].sum(), day_sl["gmv"].sum()) * 100.0, 2),
        "Q10_duplicate_rows_removed": int(cleaning_res.duplicate_rows_removed),
        "Q11_raw_utc_rows": int(cleaning_res.raw_utc_row_count),
        "Q12_experiment_night_orders_per_user": q12,
    }


def bonus_daytime_halo(orders_deliv: pd.DataFrame) -> Dict[str, Any]:
    """Bonus 1: Do night users order more during the day too? (Pre/Post comparison)."""
    df = orders_deliv.copy()
    night_users = set(df.loc[df["since_launch"] & df["is_night"], "customer_id"].dropna().unique())
    df["is_night_user"] = df["customer_id"].isin(night_users)
    day_df = df[~df["is_night"]].copy()

    summary = (
        day_df.groupby(["since_launch", "is_night_user"], as_index=False)
        .agg(
            users=("customer_id", "nunique"),
            day_orders=("order_id", "count"),
            day_gmv=("gmv", "sum"),
        )
    )
    summary["day_orders_per_user"] = summary["day_orders"] / summary["users"].replace(0, np.nan)
    return {"night_user_count": len(night_users), "halo_table": summary}


def bonus_4week_forecast(orders_deliv: pd.DataFrame) -> pd.DataFrame:
    """Bonus 2: Simple weekly night order forecast (4 weeks ahead) using Holt linear trend / fallback MA."""
    night_w = (
        orders_deliv[orders_deliv["since_launch"] & orders_deliv["is_night"]]
        .groupby("week_start", as_index=False)["order_id"]
        .count()
        .rename(columns={"order_id": "night_orders"})
        .sort_values("week_start")
    )
    if len(night_w) < 3:
        return pd.DataFrame(columns=["week_start", "forecast_night_orders", "model"])

    y = night_w["night_orders"].astype(float).values
    try:
        from statsmodels.tsa.holtwinters import Holt
        fit = Holt(y, damped_trend=True).fit(optimized=True)
        preds = np.maximum(0, fit.forecast(4))
        model_name = "Damped Holt Linear Trend"
    except Exception:
        preds = np.repeat(np.mean(y[-3:]), 4)
        model_name = "3-Week Moving Average"

    last_date = pd.to_datetime(night_w["week_start"].iloc[-1])
    future_dates = [(last_date + pd.Timedelta(weeks=i)).date() for i in range(1, 5)]
    return pd.DataFrame({
        "week_start": future_dates,
        "forecast_night_orders": np.round(preds, 1),
        "model": model_name,
    })
