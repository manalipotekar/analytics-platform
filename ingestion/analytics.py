import pandas as pd
from sqlalchemy import text

from db import engine

WHERE = """
  (CAST(:region AS bigint) IS NULL OR d.region_id = CAST(:region AS bigint))
  AND (CAST(:start AS date) IS NULL OR d.sale_date >= CAST(:start AS date))
  AND (CAST(:end AS date) IS NULL OR d.sale_date <= CAST(:end AS date))
"""

# CTE, then LAG for month-on-month growth.
TREND = f"""
WITH monthly AS (
    SELECT CAST(date_trunc('month', d.sale_date) AS date) AS month, SUM(d.revenue) AS revenue
    FROM daily_sales d WHERE {WHERE} GROUP BY 1
)
SELECT month, revenue,
       ROUND(100 * (revenue - LAG(revenue) OVER w) / NULLIF(LAG(revenue) OVER w, 0), 1) AS growth
FROM monthly WINDOW w AS (ORDER BY month) ORDER BY month
"""

# Window over an aggregate: each region's share of the total.
REGIONS = f"""
SELECT r.name AS region, SUM(d.revenue) AS revenue,
       ROUND(100 * SUM(d.revenue) / SUM(SUM(d.revenue)) OVER (), 1) AS share
FROM daily_sales d JOIN regions r ON r.id = d.region_id
WHERE {WHERE} GROUP BY r.name ORDER BY revenue DESC
"""

PRODUCTS = f"""
WITH totals AS (
    SELECT d.product_id, SUM(d.revenue) AS revenue
    FROM daily_sales d WHERE {WHERE} GROUP BY d.product_id
), ranked AS (
    SELECT product_id, revenue, RANK() OVER (ORDER BY revenue DESC) AS position FROM totals
)
SELECT p.name AS product, x.revenue, x.position
FROM ranked x JOIN products p ON p.id = x.product_id
WHERE x.position <= 10 ORDER BY x.position
"""


def query(sql, region=None, start=None, end=None):
    with engine.connect() as conn:
        frame = pd.read_sql(text(sql), conn, params={"region": region, "start": start, "end": end})
    for column in ("revenue", "growth", "share"):
        if column in frame:
            frame[column] = frame[column].astype(float)  # for plotting only
    return frame
