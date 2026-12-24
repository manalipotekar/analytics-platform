from django.db import migrations

CREATE = """
CREATE MATERIALIZED VIEW daily_sales AS
SELECT o.order_date AS sale_date, o.region_id, i.product_id,
       SUM(i.quantity * i.unit_price) AS revenue, SUM(i.quantity) AS units
FROM orders o JOIN order_items i ON i.order_id = o.id
WHERE o.status = 'completed'
GROUP BY o.order_date, o.region_id, i.product_id;
-- A unique index is required for REFRESH ... CONCURRENTLY.
CREATE UNIQUE INDEX daily_sales_uniq ON daily_sales (sale_date, region_id, product_id);
"""


class Migration(migrations.Migration):
    dependencies = [("sales", "0002_order_indexes")]
    operations = [migrations.RunSQL(CREATE, "DROP MATERIALIZED VIEW daily_sales")]
