import csv
from datetime import date

from sqlalchemy import select

import config
from csvsafe import safe_cell
from db import customers, engine, order_items, orders, products, regions, users

HEADER = ["order_id", "order_date", "region", "customer_email", "product_sku",
          "quantity", "unit_price", "status", "line_total"]


def generate(job):
    """Write the CSV for a report job and return its file name."""
    with engine.connect() as conn:
        user = conn.execute(select(users.c.role, users.c.region_id, users.c.is_active)
                            .where(users.c.id == job.user_id)).one()
    if not user.is_active:
        raise PermissionError("User is inactive")

    f = dict(job.filters)
    # Checked again here: the role or region may have changed since the request.
    if user.role == "analyst":
        f["region"] = user.region_id

    query = (select(orders.c.external_id, orders.c.order_date, regions.c.name, customers.c.email,
                    products.c.sku, order_items.c.quantity, order_items.c.unit_price,
                    orders.c.status,
                    (order_items.c.quantity * order_items.c.unit_price).label("line_total"))
             .select_from(order_items)
             .join(orders, orders.c.id == order_items.c.order_id)
             .join(regions, regions.c.id == orders.c.region_id)
             .join(customers, customers.c.id == orders.c.customer_id)
             .join(products, products.c.id == order_items.c.product_id)
             .order_by(orders.c.order_date, orders.c.id))
    if "region" in f:
        query = query.where(orders.c.region_id == f["region"])
    if "status" in f:
        query = query.where(orders.c.status == f["status"])
    if "date_from" in f:
        query = query.where(orders.c.order_date >= date.fromisoformat(f["date_from"]))
    if "date_to" in f:
        query = query.where(orders.c.order_date <= date.fromisoformat(f["date_to"]))

    config.REPORT_DIR.mkdir(parents=True, exist_ok=True)
    name = f"report-{job.id}.csv"
    partial = config.REPORT_DIR / f"{name}.part"
    with engine.connect() as conn, partial.open("w", newline="", encoding="utf-8") as out:
        writer = csv.writer(out)
        writer.writerow(HEADER)
        # Server-side cursor: rows arrive in batches, so memory stays flat.
        for row in conn.execution_options(yield_per=2000).execute(query):
            writer.writerow([safe_cell(value) for value in row])
    partial.replace(config.REPORT_DIR / name)  # never expose a half-written file
    return name
