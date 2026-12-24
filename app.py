"""M5: Zippto Night Owl Interactive Dashboard + Bonus 'Ask the Data' Chat."""
from pathlib import Path
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(
    page_title="Zippto Night Owl Analytics",
    page_icon="🦉",
    layout="wide",
)

ROOT = Path(__file__).resolve().parent
DATA_PATH = ROOT / "data" / "processed" / "dashboard_orders.parquet"
FORECAST_PATH = ROOT / "outputs" / "bonus_4week_forecast.csv"


@st.cache_data
def load_data():
    if not DATA_PATH.exists():
        return None
    df = pd.read_parquet(DATA_PATH)
    df["order_date_ist"] = pd.to_datetime(df["order_date_ist"])
    df["week_start"] = df["week_start"].astype(str)
    return df


df = load_data()
st.title("🦉 Zippto Night Owl: Late-Night Profitability Dashboard")
st.caption("India AI Open · Round 2 — Unit Economics, Experiment Readout & Operational Drill-Down")

if df is None:
    st.warning(
        "No processed dataset found yet at `data/processed/dashboard_orders.parquet`. "
        "Extract the official Zippto dataset into `data/raw/` and run `python src/run_pipeline.py` first."
    )
    st.stop()

# Sidebar Filters (M5 requirement: city, hour band, week, experiment group)
st.sidebar.header("Filters")
only_delivered = st.sidebar.checkbox("Delivered orders only", value=True)
only_launch = st.sidebar.checkbox("Since launch (≥ 28 Sep 2026 IST)", value=True)

cities = sorted(df["city_clean"].dropna().unique())
sel_cities = st.sidebar.multiselect("City", cities, default=cities)

bands = sorted(df["hour_band"].dropna().unique())
sel_bands = st.sidebar.multiselect("Hour Band", bands, default=bands)

weeks = sorted(df["week_start"].dropna().unique())
sel_weeks = st.sidebar.multiselect("Week Start", weeks, default=weeks)

exp_groups = sorted(df["experiment_group"].fillna("unassigned").astype(str).unique())
sel_exp = st.sidebar.multiselect("Experiment Group", exp_groups, default=exp_groups)

mask = (
    df["city_clean"].isin(sel_cities)
    & df["hour_band"].isin(sel_bands)
    & df["week_start"].isin(sel_weeks)
    & df["experiment_group"].fillna("unassigned").astype(str).isin(sel_exp)
)
if only_delivered:
    mask &= df["is_delivered"]
if only_launch:
    mask &= df["since_launch"]

fdf = df[mask].copy()

if fdf.empty:
    st.info("No rows match the selected filters.")
    st.stop()

# Top KPI Cards
orders_cnt = len(fdf)
gmv_sum = fdf["gmv"].sum()
aov = fdf["gmv"].mean()
margin_po = fdf["contribution_margin"].mean()
on_time = fdf["is_on_time"].mean() * 100.0 if fdf["is_on_time"].notna().any() else np.nan
user_cnts = fdf.groupby("customer_id")["order_id"].count()
repeat_rate = (user_cnts >= 2).mean() * 100.0 if len(user_cnts) else np.nan

k1, k2, k3, k4, k5, k6 = st.columns(6)
k1.metric("Orders", f"{orders_cnt:,}")
k2.metric("Gross GMV (₹)", f"{gmv_sum:,.0f}")
k3.metric("AOV (₹)", f"{aov:,.2f}")
k4.metric("Margin / Order (₹)", f"{margin_po:,.2f}")
k5.metric("Repeat Rate", f"{repeat_rate:.1f}%" if pd.notna(repeat_rate) else "N/A")
k6.metric("On-Time %", f"{on_time:.1f}%" if pd.notna(on_time) else "N/A")

tab1, tab2, tab3, tab4 = st.tabs(["Unit Economics", "Weekly Trends & Drill-Down", "Forecast (Bonus)", "Ask the Data (Bonus)"])

with tab1:
    c1, c2 = st.columns(2)
    city_ue = (
        fdf.groupby(["city_clean", "hour_band"], as_index=False)
        .agg(orders=("order_id", "count"), margin_per_order=("contribution_margin", "mean"), aov=("gmv", "mean"))
    )
    fig1 = px.bar(
        city_ue,
        x="city_clean",
        y="margin_per_order",
        color="hour_band",
        barmode="group",
        title="Contribution Margin per Order by City & Hour Band (₹)",
    )
    c1.plotly_chart(fig1, use_container_width=True)

    fig2 = px.bar(
        city_ue,
        x="city_clean",
        y="orders",
        color="hour_band",
        barmode="group",
        title="Order Volume by City & Hour Band",
    )
    c2.plotly_chart(fig2, use_container_width=True)

    st.subheader("City × Hour Band Drill-Down Table")
    st.dataframe(city_ue.sort_values(["city_clean", "hour_band"]), use_container_width=True)

with tab2:
    wk = (
        fdf.groupby(["week_start", "hour_band"], as_index=False)
        .agg(orders=("order_id", "count"), gmv=("gmv", "sum"), margin_per_order=("contribution_margin", "mean"))
        .sort_values("week_start")
    )
    st.plotly_chart(
        px.line(wk, x="week_start", y="orders", color="hour_band", markers=True, title="Weekly Orders Trend"),
        use_container_width=True,
    )
    st.plotly_chart(
        px.line(wk, x="week_start", y="margin_per_order", color="hour_band", markers=True, title="Weekly Margin / Order Trend (₹)"),
        use_container_width=True,
    )

with tab3:
    st.subheader("4-Week Night Demand Forecast")
    if FORECAST_PATH.exists():
        fc = pd.read_csv(FORECAST_PATH)
        st.dataframe(fc, use_container_width=True)
        if not fc.empty:
            st.plotly_chart(
                px.bar(fc, x="week_start", y="forecast_night_orders", title="Projected Night Orders (Next 4 Weeks)"),
                use_container_width=True,
            )
    else:
        st.info("Run `python src/run_pipeline.py` to generate the 4-week forecast.")

with tab4:
    st.subheader("Ask the Data (Rule-Based Safe Query Assistant)")
    st.caption("Queries run deterministically over the currently filtered dataframe — zero hallucinated numbers.")
    prompt = st.text_input("Ask a question (e.g., 'worst city margin', 'night share', 'aov by band', 'repeat rate', 'refund rate'):")
    if prompt:
        q = prompt.lower()
        if "worst" in q or "city" in q and "margin" in q:
            res = fdf.groupby("city_clean")["contribution_margin"].mean().sort_values()
            st.write(f"**Lowest margin city:** {res.index[0]} (₹{res.iloc[0]:.2f}/order)")
            st.dataframe(res.rename("margin_per_order"))
        elif "share" in q or "percent" in q and "night" in q:
            share = 100.0 * fdf["is_night"].mean()
            st.write(f"**Night order share (current filter):** {share:.2f}%")
        elif "aov" in q:
            st.dataframe(fdf.groupby("hour_band")["gmv"].mean().rename("aov_gmv"))
        elif "repeat" in q:
            rc = fdf.groupby("customer_id")["order_id"].count()
            st.write(f"**Repeat rate (2+ orders, current filter):** {(rc >= 2).mean() * 100:.2f}%")
        elif "refund" in q:
            rr = 100.0 * fdf["refund_amount"].sum() / max(fdf["gmv"].sum(), 1e-9)
            st.write(f"**Refund rate (current filter):** {rr:.2f}%")
        else:
            st.write("Try asking about: **worst city margin**, **night share**, **aov**, **repeat rate**, or **refund rate**.")
