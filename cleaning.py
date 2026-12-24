"""M1 Data Quality & Cleaning Pipeline for Zippto Night Owl.

Handles every planted real-world issue mentioned in the brief:
1. Exact & order_id duplicate rows
2. City spelling / casing normalization
3. Mixed UTC and IST timestamps (critical for the 00:00-04:00 IST night window)
4. Refunds stored as negative rows / separate refund rows
5. Test / internal / QA orders
6. Delivered status filtering (separate flag so raw/refund audits stay intact)
"""
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
import re
import numpy as np
import pandas as pd

from src.data_loader import find_col


IST_TZ = "Asia/Kolkata"
LAUNCH_TS_IST = pd.Timestamp("2026-09-28 00:00:00", tz=IST_TZ)

CITY_NORMALIZATION_MAP = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "bangaluru": "Bengaluru",
    "bengalore": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "mum": "Mumbai",
    "mumbay": "Mumbai",
    "delhi": "Delhi",
    "new delhi": "Delhi",
    "delhi ncr": "Delhi",
    "ncr": "Delhi",
    "del": "Delhi",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
    "hydrabad": "Hyderabad",
    "hyderbad": "Hyderabad",
    "pune": "Pune",
    "pun": "Pune",
    "chennai": "Chennai",
    "madras": "Chennai",
    "kolkata": "Kolkata",
    "calcutta": "Kolkata",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "noida": "Noida",
}


@dataclass
class CleaningIssue:
    issue: str
    rows_affected: int
    fix_applied: str
    notes: str = ""


@dataclass
class CleaningResult:
    orders_clean: pd.DataFrame
    refunds_clean: pd.DataFrame
    issues: List[CleaningIssue] = field(default_factory=list)
    raw_row_count: int = 0
    raw_utc_row_count: int = 0
    duplicate_rows_removed: int = 0
    delivered_order_count: int = 0


def normalize_city(val) -> Optional[str]:
    if pd.isna(val):
        return None
    s = re.sub(r"\s+", " ", str(val).strip().lower())
    s = re.sub(r"[^a-z\s]", "", s).strip()
    if s in CITY_NORMALIZATION_MAP:
        return CITY_NORMALIZATION_MAP[s]
    return s.title() if s else None


def detect_utc_and_convert_to_ist(
    series: pd.Series,
    tz_col: Optional[pd.Series] = None,
) -> Tuple[pd.Series, pd.Series]:
    """Return (timestamp_ist, is_utc_raw_mask).

    Detects UTC rows via explicit timezone column if present, or ISO 'Z' / '+00:00' suffix.
    Naive timestamps without UTC indicators are localized as IST.
    """
    raw_str = series.astype(str).str.strip()
    is_utc = raw_str.str.endswith("Z") | raw_str.str.contains(r"\+00:?00|UTC", case=False, regex=True)

    if tz_col is not None:
        tz_flag = tz_col.astype(str).str.strip().str.upper().isin({"UTC", "GMT", "Z", "+00:00"})
        is_utc = is_utc | tz_flag

    parsed_utc = pd.to_datetime(raw_str.where(is_utc), errors="coerce", utc=True)
    ts_from_utc = parsed_utc.dt.tz_convert(IST_TZ)

    parsed_ist_naive = pd.to_datetime(raw_str.where(~is_utc), errors="coerce")
    if parsed_ist_naive.dt.tz is None:
        ts_from_ist = parsed_ist_naive.dt.tz_localize(IST_TZ, ambiguous="NaT", nonexistent="shift_forward")
    else:
        ts_from_ist = parsed_ist_naive.dt.tz_convert(IST_TZ)

    combined = ts_from_utc.fillna(ts_from_ist)
    return combined, is_utc.fillna(False)


def clean_orders(raw_orders: pd.DataFrame) -> CleaningResult:
    """Apply all M1 cleaning steps and record exact before/after counts."""
    df = raw_orders.copy()
    raw_count = len(df)
    issues: List[CleaningIssue] = []

    # Resolve key columns dynamically to handle minor naming variations
    order_id_col = find_col(df, ("order_id", "id"))
    user_id_col = find_col(df, ("customer_id", "user_id"))
    city_col = find_col(df, ("city", "city_name"))
    ts_col = find_col(df, ("order_time", "created_at", "order_ts", "placed_at", "timestamp"))
    tz_col = find_col(df, ("timezone", "tz", "ts_tz"))
    status_col = find_col(df, ("status", "order_status"))
    gmv_col = find_col(df, ("gmv", "order_value", "gross_amount", "subtotal", "item_total"))
    discount_col = find_col(df, ("discount", "promo_discount", "discount_amount"))
    fee_col = find_col(df, ("delivery_fee", "shipping_fee", "fee_charged"))
    refund_flag_col = find_col(df, ("is_refund", "refund_flag", "row_type", "record_type"))
    test_flag_col = find_col(df, ("is_test", "test_order", "is_internal"))
    promised_col = find_col(df, ("promised_minutes", "sla_minutes", "promised_mins"))
    actual_col = find_col(df, ("delivered_minutes", "delivery_minutes", "actual_minutes", "delivery_time"))

    # Standardize working column names
    if ts_col is None:
        raise ValueError(f"Could not identify order timestamp column in: {list(df.columns)}")

    # 1. Mixed UTC and IST timestamps (check BEFORE deduplication to see raw UTC count)
    ts_ist, is_utc_mask = detect_utc_and_convert_to_ist(
        df[ts_col],
        df[tz_col] if tz_col else None,
    )
    df["order_ts_ist"] = ts_ist
    df["is_utc_raw"] = is_utc_mask
    utc_count = int(is_utc_mask.sum())
    issues.append(CleaningIssue(
        issue="Mixed UTC and IST timestamps",
        rows_affected=utc_count,
        fix_applied="Converted UTC rows (+05:30) into Asia/Kolkata (IST) before hour-band classification",
        notes="Critical for the 00:00-04:00 IST night window.",
    ))

    # 2. Identify & separate negative/refund rows BEFORE removing invalid orders
    is_refund_row = pd.Series(False, index=df.index)
    if gmv_col:
        gmv_num = pd.to_numeric(df[gmv_col], errors="coerce").fillna(0.0)
        is_refund_row = is_refund_row | (gmv_num < 0)
    if refund_flag_col:
        rf_str = df[refund_flag_col].astype(str).str.lower()
        is_refund_row = is_refund_row | rf_str.isin({"true", "1", "yes", "refund", "refunded"})
    if status_col:
        st_str = df[status_col].astype(str).str.lower()
        is_refund_row = is_refund_row | st_str.str.contains("refund", na=False)

    refunds_df = df[is_refund_row].copy()
    if len(refunds_df) > 0:
        issues.append(CleaningIssue(
            issue="Refunds recorded as negative/separate rows",
            rows_affected=int(len(refunds_df)),
            fix_applied="Split refund rows into a dedicated refunds table and matched back via order_id as positive refunded_gmv",
            notes="Prevents double-counting or negative GMV skew in order counts.",
        ))
    df = df[~is_refund_row].copy()

    # 3. Exact & order_id duplicate removal
    before_dup = len(df)
    if order_id_col:
        df = df.drop_duplicates(subset=[order_id_col], keep="first")
    else:
        df = df.drop_duplicates(keep="first")
    dup_removed = before_dup - len(df)
    issues.append(CleaningIssue(
        issue="Duplicate order rows",
        rows_affected=int(dup_removed),
        fix_applied=f"Deduplicated on `{order_id_col or 'all columns'}` keeping first valid occurrence",
    ))

    # 4. Test / QA / internal orders
    is_test = pd.Series(False, index=df.index)
    if test_flag_col:
        is_test = is_test | df[test_flag_col].astype(str).str.lower().isin({"true", "1", "yes", "test"})
    if user_id_col:
        is_test = is_test | df[user_id_col].astype(str).str.lower().str.contains(r"test|qa|internal|demo", regex=True, na=False)
    if city_col:
        is_test = is_test | df[city_col].astype(str).str.lower().str.contains(r"test|sandbox", regex=True, na=False)
    test_count = int(is_test.sum())
    df = df[~is_test].copy()
    issues.append(CleaningIssue(
        issue="Test / internal / QA orders",
        rows_affected=test_count,
        fix_applied="Removed rows flagged as test/QA/internal by flag, user_id, or city",
    ))

    # 5. City spelling normalization
    if city_col:
        raw_cities = df[city_col].astype(str).str.strip()
        df["city_clean"] = df[city_col].apply(normalize_city)
        changed_cities = int((raw_cities != df["city_clean"].fillna("")).sum())
        issues.append(CleaningIssue(
            issue="Inconsistent city spellings / casing",
            rows_affected=changed_cities,
            fix_applied="Standardized aliases, typos, and whitespace (e.g., bangalore/BLR -> Bengaluru)",
        ))
    else:
        df["city_clean"] = "Unknown"

    # Derive standard numeric & time columns
    df["gmv"] = pd.to_numeric(df[gmv_col], errors="coerce").fillna(0.0) if gmv_col else 0.0
    df["discount"] = pd.to_numeric(df[discount_col], errors="coerce").fillna(0.0).abs() if discount_col else 0.0
    df["delivery_fee"] = pd.to_numeric(df[fee_col], errors="coerce").fillna(0.0) if fee_col else 0.0

    # Attach refund amounts per order_id
    if len(refunds_df) > 0 and order_id_col and gmv_col:
        refunds_df["refund_amount"] = pd.to_numeric(refunds_df[gmv_col], errors="coerce").fillna(0.0).abs()
        ref_agg = refunds_df.groupby(order_id_col, as_index=False)["refund_amount"].sum()
        df = df.merge(ref_agg, on=order_id_col, how="left")
        df["refund_amount"] = df["refund_amount"].fillna(0.0)
    else:
        df["refund_amount"] = 0.0

    df["net_gmv"] = df["gmv"] - df["refund_amount"]
    df["order_date_ist"] = df["order_ts_ist"].dt.date
    df["order_hour_ist"] = df["order_ts_ist"].dt.hour
    df["is_night"] = (df["order_hour_ist"] >= 0) & (df["order_hour_ist"] < 4)
    df["hour_band"] = np.where(df["is_night"], "Night (00:00-04:00)", "Day (04:00-24:00)")
    df["since_launch"] = df["order_ts_ist"] >= LAUNCH_TS_IST
    df["week_start"] = df["order_ts_ist"].dt.tz_convert(IST_TZ).dt.to_period("W-SUN").apply(lambda p: p.start_time.date() if pd.notna(p) else None)

    # On-time indicator
    if promised_col and actual_col:
        prom = pd.to_numeric(df[promised_col], errors="coerce")
        act = pd.to_numeric(df[actual_col], errors="coerce")
        df["is_on_time"] = (act <= prom).astype(float)
    else:
        df["is_on_time"] = np.nan

    # Delivered status flag
    if status_col:
        st_lower = df[status_col].astype(str).str.lower().str.strip()
        df["is_delivered"] = st_lower.isin({"delivered", "completed", "complete", "success"})
    else:
        df["is_delivered"] = True

    delivered_count = int(df["is_delivered"].sum())
    non_delivered = int((~df["is_delivered"]).sum())
    issues.append(CleaningIssue(
        issue="Non-delivered / cancelled orders",
        rows_affected=non_delivered,
        fix_applied="Flagged `is_delivered`; excluded from delivered KPIs & 12 business questions per brief",
    ))

    # Rename canonical ID columns for downstream consistency
    if order_id_col and order_id_col != "order_id":
        df = df.rename(columns={order_id_col: "order_id"})
    if user_id_col and user_id_col != "customer_id":
        df = df.rename(columns={user_id_col: "customer_id"})

    return CleaningResult(
        orders_clean=df,
        refunds_clean=refunds_df,
        issues=issues,
        raw_row_count=raw_count,
        raw_utc_row_count=utc_count,
        duplicate_rows_removed=dup_removed,
        delivered_order_count=delivered_count,
    )


def format_dq_markdown(result: CleaningResult) -> str:
    lines = [
        "# M1: Data Quality & Cleaning Log",
        "",
        f"- **Raw order rows (before cleaning):** {result.raw_row_count:,}",
        f"- **Raw rows with UTC timestamps:** {result.raw_utc_row_count:,}",
        f"- **Duplicate order rows removed:** {result.duplicate_rows_removed:,}",
        f"- **Cleaned delivered orders (all 16 weeks):** {result.delivered_order_count:,}",
        "",
        "| Issue | Rows Affected | Fix Applied | Notes |",
        "|---|---:|---|---|",
    ]
    for item in result.issues:
        lines.append(
            f"| {item.issue} | {item.rows_affected:,} | {item.fix_applied} | {item.notes} |"
        )
    return "\n".join(lines) + "\n"
