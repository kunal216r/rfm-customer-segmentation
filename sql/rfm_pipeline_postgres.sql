-- ============================================================================
-- RFM segmentation pipeline - PostgreSQL dialect
-- ----------------------------------------------------------------------------
-- Requires a fact_sales table: order_id, order_date, customer_id, revenue.
-- Tested syntax targets PostgreSQL 13+.
-- ============================================================================

DROP VIEW IF EXISTS v_segment_summary;
DROP VIEW IF EXISTS v_rfm_segments;
DROP VIEW IF EXISTS v_rfm_scored;
DROP VIEW IF EXISTS v_customer_rfm;

CREATE TABLE IF NOT EXISTS params (snapshot_date DATE NOT NULL);
TRUNCATE params;
INSERT INTO params (snapshot_date) VALUES (DATE '2026-12-01');

CREATE OR REPLACE VIEW v_customer_rfm AS
SELECT
    customer_id,
    MIN(order_date)                                        AS first_purchase,
    MAX(order_date)                                        AS last_purchase,
    COUNT(DISTINCT order_id)                               AS frequency,
    ROUND(SUM(revenue)::numeric, 2)                        AS monetary,
    ((SELECT snapshot_date FROM params) - MAX(order_date)) AS recency_days
FROM fact_sales
GROUP BY customer_id;

CREATE OR REPLACE VIEW v_rfm_scored AS
WITH ranked AS (
    SELECT
        *,
        NTILE(5) OVER (ORDER BY recency_days ASC, customer_id ASC) AS r_bucket,
        NTILE(5) OVER (ORDER BY frequency   ASC, customer_id ASC) AS f_score,
        NTILE(5) OVER (ORDER BY monetary    ASC, customer_id ASC) AS m_score
    FROM v_customer_rfm
)
SELECT *, 6 - r_bucket AS r_score
FROM ranked;

CREATE OR REPLACE VIEW v_rfm_segments AS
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
    customer_id, first_purchase, last_purchase, recency_days, frequency, monetary,
    r_score, f_score, m_score,
    CONCAT(r_score, f_score, m_score) AS rfm_score,
    r_score + f_score + m_score       AS rfm_sum,
    segment,
    CASE WHEN m_score >= 4 THEN 'High'
         WHEN m_score  = 3 THEN 'Medium'
         ELSE 'Low' END               AS value_tier
FROM labeled;

CREATE OR REPLACE VIEW v_segment_summary AS
SELECT
    segment,
    COUNT(*)                                   AS customers,
    ROUND(AVG(recency_days)::numeric, 1)       AS avg_recency_days,
    ROUND(AVG(frequency)::numeric, 2)          AS avg_frequency,
    ROUND(SUM(monetary), 2)                    AS revenue,
    ROUND(AVG(monetary), 2)                    AS avg_monetary,
    ROUND(SUM(monetary) / SUM(SUM(monetary)) OVER (), 4) AS revenue_share
FROM v_rfm_segments
GROUP BY segment;

-- MySQL 8 note:
--   * Use DATEDIFF((SELECT snapshot_date FROM params), MAX(order_date)) for recency.
--   * NTILE(5) OVER (...) is supported in MySQL 8.0+.
--   * MySQL has no CREATE OR REPLACE VIEW: DROP VIEW IF EXISTS then CREATE VIEW.
--
-- SQL Server note:
--   * Use DATEDIFF(day, MAX(order_date), (SELECT snapshot_date FROM params)).
--   * Use CREATE OR ALTER VIEW (SQL Server 2016 SP1+) or DROP/CREATE.
--   * Use CONCAT(r_score, f_score, m_score) (implicitly casts to strings).
