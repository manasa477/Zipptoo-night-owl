-- =============================================================================
-- Zippto Night Owl: Complete SQL Queries for All 12 Business Questions (M3)
-- Dialect: DuckDB / PostgreSQL compatible
-- Definitions:
--   Night = order_ts_ist hour in (0, 1, 2, 3)  [00:00 to 04:00 IST]
--   Since launch = order_ts_ist >= TIMESTAMP '2026-09-28 00:00:00+05:30'
--   Answer scope = cleaned, delivered orders
-- =============================================================================

-- Q1: How many delivered orders are there after cleaning (all 16 weeks)?
SELECT
    COUNT(*) AS delivered_orders_all_16w
FROM orders_clean
WHERE is_delivered = TRUE;

-- Q2: Net GMV (GMV minus refunds) by city since launch, ranked.
SELECT
    city_clean AS city,
    COUNT(*) AS orders,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(SUM(refund_amount), 2) AS total_refunds,
    ROUND(SUM(gmv - refund_amount), 2) AS net_gmv,
    RANK() OVER (ORDER BY SUM(gmv - refund_amount) DESC) AS city_rank
FROM orders_clean
WHERE is_delivered = TRUE
  AND since_launch = TRUE
GROUP BY city_clean
ORDER BY net_gmv DESC;

-- Q3: Share of orders since launch that are night orders (%).
SELECT
    ROUND(
        100.0 * SUM(CASE WHEN is_night THEN 1 ELSE 0 END) / COUNT(*),
        2
    ) AS night_order_share_pct
FROM orders_clean
WHERE is_delivered = TRUE
  AND since_launch = TRUE;

-- Q4: Average order value (GMV) of night and of day orders since launch.
SELECT
    hour_band,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS aov_gmv
FROM orders_clean
WHERE is_delivered = TRUE
  AND since_launch = TRUE
GROUP BY hour_band
ORDER BY hour_band;

-- Q5: On-time % (delivered within promised minutes) for night and day orders since launch.
SELECT
    hour_band,
    ROUND(100.0 * AVG(CASE WHEN is_on_time = 1 THEN 1.0 ELSE 0.0 END), 2) AS on_time_pct
FROM orders_clean
WHERE is_delivered = TRUE
  AND since_launch = TRUE
  AND is_on_time IS NOT NULL
GROUP BY hour_band
ORDER BY hour_band;

-- Q6: Contribution margin per order for night and day orders since launch
-- (net revenue after discounts, minus rider, packaging and night store cost,
--  including store-nights with no orders).
WITH store_nights AS (
    -- Cross join all active night stores with every calendar night since launch
    -- so zero-order store-nights are included in fixed store costs.
    SELECT
        SUM(night_fixed_cost) AS total_night_store_cost
    FROM store_night_costs
    WHERE night_date >= DATE '2026-09-28'
),
orders_agg AS (
    SELECT
        hour_band,
        COUNT(*) AS orders,
        SUM(gmv - refund_amount - discount + delivery_fee) AS net_revenue,
        SUM(rider_cost) AS rider_cost,
        SUM(packaging_cost) AS packaging_cost
    FROM orders_clean
    WHERE is_delivered = TRUE
      AND since_launch = TRUE
    GROUP BY hour_band
)
SELECT
    o.hour_band,
    o.orders,
    ROUND(o.net_revenue, 2) AS net_revenue,
    ROUND(o.rider_cost, 2) AS rider_cost,
    ROUND(o.packaging_cost, 2) AS packaging_cost,
    CASE
        WHEN o.hour_band LIKE 'Night%' THEN ROUND(COALESCE(sn.total_night_store_cost, 0), 2)
        ELSE 0.0
    END AS night_store_cost,
    ROUND(
        (
            o.net_revenue - o.rider_cost - o.packaging_cost
            - CASE WHEN o.hour_band LIKE 'Night%' THEN COALESCE(sn.total_night_store_cost, 0) ELSE 0.0 END
        ) / NULLIF(o.orders, 0),
        2
    ) AS contribution_margin_per_order
FROM orders_agg o
CROSS JOIN store_nights sn
ORDER BY o.hour_band;

-- Q7: Which city has the most negative contribution margin per night order?
SELECT
    city_clean AS city,
    COUNT(*) AS night_orders,
    ROUND(AVG(contribution_margin), 2) AS avg_margin_per_night_order
FROM orders_clean
WHERE is_delivered = TRUE
  AND since_launch = TRUE
  AND is_night = TRUE
GROUP BY city_clean
ORDER BY avg_margin_per_night_order ASC
LIMIT 1;

-- Q8: Night repeat rate: of customers with a night order since launch, what % placed 2 or more?
WITH user_night AS (
    SELECT
        customer_id,
        COUNT(*) AS night_order_cnt
    FROM orders_clean
    WHERE is_delivered = TRUE
      AND since_launch = TRUE
      AND is_night = TRUE
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS total_night_customers,
    SUM(CASE WHEN night_order_cnt >= 2 THEN 1 ELSE 0 END) AS repeat_night_customers,
    ROUND(
        100.0 * SUM(CASE WHEN night_order_cnt >= 2 THEN 1 ELSE 0 END) / COUNT(*),
        2
    ) AS night_repeat_rate_pct
FROM user_night;

-- Q9: Refund rate (refunded GMV as % of GMV) for night and day orders since launch.
SELECT
    hour_band,
    ROUND(SUM(refund_amount), 2) AS refunded_gmv,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(100.0 * SUM(refund_amount) / NULLIF(SUM(gmv), 0), 2) AS refund_rate_pct
FROM orders_clean
WHERE is_delivered = TRUE
  AND since_launch = TRUE
GROUP BY hour_band
ORDER BY hour_band;

-- Q10: How many duplicate order rows did you remove?
SELECT
    COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_order_rows_removed
FROM raw_orders_non_refund;

-- Q11: How many raw rows have timestamps in UTC?
SELECT
    COUNT(*) AS raw_utc_timestamp_rows
FROM raw_orders
WHERE is_utc_raw = TRUE;

-- Q12: Experiment: night orders per assigned user in free-delivery vs control since launch, and % lift.
WITH user_night_orders AS (
    SELECT
        customer_id,
        COUNT(*) AS night_orders
    FROM orders_clean
    WHERE is_delivered = TRUE
      AND since_launch = TRUE
      AND is_night = TRUE
    GROUP BY customer_id
),
assigned AS (
    SELECT
        e.customer_id,
        CASE
            WHEN LOWER(e.experiment_group) LIKE '%free%' OR LOWER(e.experiment_group) LIKE '%treat%' THEN 'free_delivery'
            ELSE 'control'
        END AS variant,
        COALESCE(u.night_orders, 0) AS night_orders
    FROM experiment_assignment e
    LEFT JOIN user_night_orders u
        ON e.customer_id = u.customer_id
),
agg AS (
    SELECT
        variant,
        COUNT(*) AS assigned_users,
        SUM(night_orders) AS total_night_orders,
        AVG(night_orders) AS night_orders_per_user
    FROM assigned
    GROUP BY variant
)
SELECT
    variant,
    assigned_users,
    total_night_orders,
    ROUND(night_orders_per_user, 4) AS night_orders_per_user,
    ROUND(
        100.0 * (
            night_orders_per_user
            - LAG(night_orders_per_user) OVER (ORDER BY variant)
        ) / NULLIF(LAG(night_orders_per_user) OVER (ORDER BY variant), 0),
        2
    ) AS lift_vs_control_pct
FROM agg
ORDER BY variant;
