-- Cohort retention, churn and revenue-at-risk queries for the UCI Online Retail II data.
--
-- Table in scope: transactions(invoice, stock_code, description, quantity,
-- invoice_date, unit_price, revenue, customer_id, country, invoice_month)
-- built by 02_cohort_analysis.py from data/clean_transactions.csv.gz.
--
-- invoice_month is a 'YYYY-MM' string. Month arithmetic uses
-- year*12 + month, which turns calendar months into a comparable integer.
--
-- Each query is separated by a line starting with "-- name:". The Python runner
-- executes them in order and writes each result to tables/<name>.csv.


-- name: cohort_sizes
-- One row per signup cohort: the month of a customer's first observed purchase.
-- The 2009-12 cohort is left-truncated: those customers were already buying when
-- the data window opens, so they are not a true acquisition cohort.
WITH first_purchase AS (
    SELECT customer_id, MIN(invoice_month) AS cohort_month
    FROM transactions
    GROUP BY customer_id
)
SELECT cohort_month, COUNT(*) AS customers
FROM first_purchase
GROUP BY cohort_month
ORDER BY cohort_month;


-- name: retention_matrix
-- Active customers per cohort per month offset. month_index 0 is the signup month.
-- Cells are only produced where the data window actually covers that month, so the
-- matrix is triangular: recent cohorts have fewer observed months.
WITH first_purchase AS (
    SELECT customer_id, MIN(invoice_month) AS cohort_month
    FROM transactions
    GROUP BY customer_id
),
activity AS (
    SELECT DISTINCT customer_id, invoice_month FROM transactions
),
sizes AS (
    SELECT cohort_month, COUNT(*) AS cohort_size
    FROM first_purchase
    GROUP BY cohort_month
)
SELECT
    f.cohort_month,
    (CAST(substr(a.invoice_month, 1, 4) AS INTEGER) * 12 + CAST(substr(a.invoice_month, 6, 2) AS INTEGER))
      - (CAST(substr(f.cohort_month, 1, 4) AS INTEGER) * 12 + CAST(substr(f.cohort_month, 6, 2) AS INTEGER))
      AS month_index,
    COUNT(DISTINCT a.customer_id) AS active_customers,
    s.cohort_size
FROM first_purchase f
JOIN activity a ON a.customer_id = f.customer_id
JOIN sizes s ON s.cohort_month = f.cohort_month
GROUP BY f.cohort_month, month_index
ORDER BY f.cohort_month, month_index;


-- name: monthly_summary
-- Active customers, invoices, revenue and new customers per calendar month.
WITH first_purchase AS (
    SELECT customer_id, MIN(invoice_month) AS cohort_month
    FROM transactions
    GROUP BY customer_id
)
SELECT
    t.invoice_month,
    COUNT(DISTINCT t.customer_id) AS active_customers,
    COUNT(DISTINCT t.invoice) AS invoices,
    ROUND(SUM(t.revenue), 2) AS revenue,
    (SELECT COUNT(*) FROM first_purchase f WHERE f.cohort_month = t.invoice_month) AS new_customers
FROM transactions t
GROUP BY t.invoice_month
ORDER BY t.invoice_month;


-- name: churn_90d
-- 90-day churn: of the customers who bought in month M, the share who bought in
-- none of M+1, M+2, M+3. The last three months are censored (no full 90 days of
-- data ahead of them) and are trimmed by the Python runner.
WITH activity AS (
    SELECT DISTINCT customer_id, invoice_month FROM transactions
),
idx AS (
    SELECT
        customer_id,
        invoice_month,
        CAST(substr(invoice_month, 1, 4) AS INTEGER) * 12 + CAST(substr(invoice_month, 6, 2) AS INTEGER) AS m
    FROM activity
),
flag AS (
    SELECT
        a.customer_id,
        a.invoice_month,
        CASE WHEN EXISTS (
            SELECT 1 FROM idx b
            WHERE b.customer_id = a.customer_id
              AND b.m BETWEEN a.m + 1 AND a.m + 3
        ) THEN 1 ELSE 0 END AS returned_90d
    FROM idx a
)
SELECT
    invoice_month,
    COUNT(*) AS customers_at_risk,
    SUM(1 - returned_90d) AS churned,
    ROUND(1.0 * SUM(1 - returned_90d) / COUNT(*), 4) AS churn_rate_90d
FROM flag
GROUP BY invoice_month
ORDER BY invoice_month;


-- name: ltv_by_cohort
-- Revenue per customer in the first 12 months after signup, by cohort.
-- Only cohorts with a full 12 months of data are meaningful; the runner trims the rest.
WITH fp AS (
    SELECT customer_id, MIN(invoice_month) AS cohort_month
    FROM transactions
    GROUP BY customer_id
),
rev AS (
    SELECT
        f.cohort_month,
        f.customer_id,
        SUM(t.revenue) AS revenue_12m
    FROM fp f
    JOIN transactions t ON t.customer_id = f.customer_id
    WHERE (CAST(substr(t.invoice_month, 1, 4) AS INTEGER) * 12 + CAST(substr(t.invoice_month, 6, 2) AS INTEGER))
        - (CAST(substr(f.cohort_month, 1, 4) AS INTEGER) * 12 + CAST(substr(f.cohort_month, 6, 2) AS INTEGER))
        BETWEEN 0 AND 11
    GROUP BY f.cohort_month, f.customer_id
)
SELECT
    cohort_month,
    COUNT(*) AS customers,
    ROUND(AVG(revenue_12m), 2) AS arpc_12m_mean,
    ROUND(SUM(revenue_12m), 2) AS revenue_12m_total
FROM rev
GROUP BY cohort_month
ORDER BY cohort_month;


-- name: customer_value
-- Per customer: 12-month revenue to 2011-11-30 and days since last purchase.
-- Feeds the median and the concentration numbers, and the recency buckets.
WITH trailing AS (
    SELECT customer_id, SUM(revenue) AS revenue_12m
    FROM transactions
    WHERE invoice_date >= '2010-12-01'
    GROUP BY customer_id
),
last_purchase AS (
    SELECT customer_id, MAX(invoice_date) AS last_purchase_at
    FROM transactions
    GROUP BY customer_id
),
lifetime AS (
    SELECT customer_id, SUM(revenue) AS revenue_lifetime, COUNT(DISTINCT invoice) AS invoices
    FROM transactions
    GROUP BY customer_id
)
SELECT
    t.customer_id,
    ROUND(t.revenue_12m, 2) AS revenue_12m,
    ROUND(l.revenue_lifetime, 2) AS revenue_lifetime,
    l.invoices,
    lp.last_purchase_at,
    CAST(julianday('2011-11-30') - julianday(lp.last_purchase_at) AS INTEGER) AS days_since_last_purchase
FROM trailing t
JOIN last_purchase lp ON lp.customer_id = t.customer_id
JOIN lifetime l ON l.customer_id = t.customer_id
ORDER BY t.revenue_12m DESC;


-- name: repeat_within_12m
-- Share of each cohort that bought again at any point in months 1 to 12 after
-- signup, next to the share still active in month 12 itself. The gap between the
-- two is the seasonal buying pattern: customers come back, just not every month.
WITH fp AS (
    SELECT customer_id, MIN(invoice_month) AS cohort_month
    FROM transactions
    GROUP BY customer_id
),
activity AS (
    SELECT customer_id, invoice_month FROM transactions GROUP BY customer_id, invoice_month
),
offsets AS (
    SELECT
        f.cohort_month,
        f.customer_id,
        (CAST(substr(a.invoice_month, 1, 4) AS INTEGER) * 12 + CAST(substr(a.invoice_month, 6, 2) AS INTEGER))
          - (CAST(substr(f.cohort_month, 1, 4) AS INTEGER) * 12 + CAST(substr(f.cohort_month, 6, 2) AS INTEGER))
          AS month_index
    FROM fp f
    JOIN activity a ON a.customer_id = f.customer_id
),
summary AS (
    SELECT
        cohort_month,
        customer_id,
        MAX(CASE WHEN month_index BETWEEN 1 AND 12 THEN 1 ELSE 0 END) AS bought_again_12m,
        MAX(CASE WHEN month_index = 12 THEN 1 ELSE 0 END) AS active_month_12
    FROM offsets
    GROUP BY cohort_month, customer_id
)
SELECT
    cohort_month,
    COUNT(*) AS customers,
    ROUND(AVG(bought_again_12m) * 100, 1) AS repeat_rate_12m_pct,
    ROUND(AVG(active_month_12) * 100, 1) AS active_in_month_12_pct
FROM summary
GROUP BY cohort_month
ORDER BY cohort_month;
