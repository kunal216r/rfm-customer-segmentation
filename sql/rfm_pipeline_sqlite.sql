-- ============================================================================
-- RFM segmentation pipeline - SQLite dialect
-- ----------------------------------------------------------------------------
-- Prerequisite: a table named fact_sales with columns
--   order_id, order_date, customer_id, revenue
-- Build it from data/transactions.csv (src/run_sql.py does this automatically).
--
-- Scoring: NTILE(5) window functions. Recency is inverted so 5 = most recent.
-- Segment grid: Recency (R) x Frequency (F). Monetary (M) sets the value tier
-- and is used in dashboards, so a high-spend customer who is going quiet still
-- lands in "At Risk" / "Cannot Lose Them".
--
-- Snapshot date controls recency. Change the INSERT below when you re-run.
-- ============================================================================

DROP VIEW IF EXISTS v_segment_summary;
DROP VIEW IF EXISTS v_rfm_segments;
DROP VIEW IF EXISTS v_rfm_scored;
DROP VIEW IF EXISTS v_customer_rfm;

CREATE TABLE IF NOT EXISTS params (snapshot_date TEXT NOT NULL);
DELETE FROM params;
INSERT INTO params (snapshot_date) VALUES ('2026-12-01');

-- 1. One row per customer: R, F and M at the snapshot date ----------------
CREATE VIEW v_customer_rfm AS
SELECT
    customer_id,
    MIN(order_date)                                   AS first_purchase,
    MAX(order_date)                                   AS last_purchase,
    COUNT(DISTINCT order_id)                          AS frequency,
    ROUND(SUM(revenue), 2)                            AS monetary,
    CAST(
        julianday((SELECT snapshot_date FROM params))
        - julianday(MAX(order_date)) AS INTEGER
    )                                                 AS recency_days
FROM fact_sales
GROUP BY customer_id;

-- 2. Quintile scores (1-5) -------------------------------------------------
CREATE VIEW v_rfm_scored AS
WITH ranked AS (
    SELECT
        *,
        NTILE(5) OVER (ORDER BY recency_days ASC, customer_id ASC) AS r_bucket,
        NTILE(5) OVER (ORDER BY frequency   ASC, customer_id ASC) AS f_score,
        NTILE(5) OVER (ORDER BY monetary    ASC, customer_id ASC) AS m_score
    FROM v_customer_rfm
)
SELECT
    *,
    6 - r_bucket AS r_score          -- most recent 20% => 5
FROM ranked;

-- 3. Map R x F to an actionable segment -----------------------------------
CREATE VIEW v_rfm_segments AS
WITH labeled AS (
    SELECT
        *,
        CASE
            WHEN r_score = 5 AND f_score = 1 THEN 'New Customers'
            WHEN r_score = 5 AND f_score = 2 THEN 'New Customers'
            WHEN r_score = 5 AND f_score = 3 THEN 'Potential Loyalist'
            WHEN r_score = 5 AND f_score = 4 THEN 'Loyal Customers'
            WHEN r_score = 5 AND f_score = 5 THEN 'Champions'

            WHEN r_score = 4 AND f_score = 1 THEN 'Promising'
            WHEN r_score = 4 AND f_score = 2 THEN 'Potential Loyalist'
            WHEN r_score = 4 AND f_score = 3 THEN 'Potential Loyalist'
            WHEN r_score = 4 AND f_score = 4 THEN 'Loyal Customers'
            WHEN r_score = 4 AND f_score = 5 THEN 'Champions'

            WHEN r_score = 3 AND f_score = 1 THEN 'About to Sleep'
            WHEN r_score = 3 AND f_score = 2 THEN 'Customers Needing Attention'
            WHEN r_score = 3 AND f_score = 3 THEN 'Customers Needing Attention'
            WHEN r_score = 3 AND f_score = 4 THEN 'Loyal Customers'
            WHEN r_score = 3 AND f_score = 5 THEN 'Champions'

            WHEN r_score = 2 AND f_score = 1 THEN 'Hibernating'
            WHEN r_score = 2 AND f_score = 2 THEN 'Hibernating'
            WHEN r_score = 2 AND f_score = 3 THEN 'At Risk'
            WHEN r_score = 2 AND f_score = 4 THEN 'At Risk'
            WHEN r_score = 2 AND f_score = 5 THEN 'Cannot Lose Them'

            WHEN r_score = 1 AND f_score = 1 THEN 'Lost'
            WHEN r_score = 1 AND f_score = 2 THEN 'Lost'
            WHEN r_score = 1 AND f_score = 3 THEN 'Lost'
            WHEN r_score = 1 AND f_score = 4 THEN 'Cannot Lose Them'
            WHEN r_score = 1 AND f_score = 5 THEN 'Cannot Lose Them'
        END AS segment
    FROM v_rfm_scored
)
SELECT
    customer_id,
    first_purchase,
    last_purchase,
    recency_days,
    frequency,
    monetary,
    r_score,
    f_score,
    m_score,
    CAST(r_score AS TEXT) || CAST(f_score AS TEXT) || CAST(m_score AS TEXT) AS rfm_score,
    r_score + f_score + m_score                                              AS rfm_sum,
    segment,
    CASE
        WHEN m_score >= 4 THEN 'High'
        WHEN m_score  = 3 THEN 'Medium'
        ELSE 'Low'
    END AS value_tier
FROM labeled;

-- 4. Segment scorecard ----------------------------------------------------
CREATE VIEW v_segment_summary AS
SELECT
    segment,
    COUNT(*)                                   AS customers,
    ROUND(AVG(recency_days), 1)                AS avg_recency_days,
    ROUND(AVG(frequency), 2)                   AS avg_frequency,
    ROUND(SUM(monetary), 2)                    AS revenue,
    ROUND(AVG(monetary), 2)                    AS avg_monetary,
    ROUND(
        SUM(monetary) * 1.0 / SUM(SUM(monetary)) OVER (), 4
    )                                          AS revenue_share
FROM v_rfm_segments
GROUP BY segment;

-- Handy checks:
-- SELECT * FROM v_segment_summary ORDER BY revenue DESC;
-- SELECT segment, COUNT(*) FROM v_rfm_segments GROUP BY segment;
