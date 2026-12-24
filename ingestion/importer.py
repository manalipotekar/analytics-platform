import re
from datetime import date
from decimal import Decimal, InvalidOperation

import pandas as pd
from sqlalchemy import delete, insert, select, text, update
from sqlalchemy.dialects.postgresql import insert as pg_insert

from config import MAX_ROWS
from db import (customers, order_items, orders, products, regions, upload_errors, uploads, users)

COLUMNS = ["order_id", "order_date", "region", "customer_email",
           "product_sku", "quantity", "unit_price", "status"]
STATUSES = {"pending", "completed", "cancelled"}
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
CHUNK = 1000


class FileError(Exception):
    """The whole file is unusable."""


def read_csv(path):
    try:
        frame = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig",
                            skip_blank_lines=False, index_col=False)
    except (ValueError, UnicodeDecodeError) as error:
        raise FileError(f"Could not read the CSV: {error}") from error
    missing = [c for c in COLUMNS if c not in frame.columns]
    if missing:
        raise FileError(f"Missing columns: {', '.join(missing)}")
    if len(frame) > MAX_ROWS:
        raise FileError(f"More than {MAX_ROWS} rows")
    return frame[COLUMNS].fillna("")


def parse_row(row, region_ids, product_ids, user):
    """Return clean values, or raise ValueError with a reason."""
    r = {k: v.strip() for k, v in row.items()}
    if any("\x00" in v for v in r.values()):
        raise ValueError("Row contains a NUL character")
    if not 0 < len(r["order_id"]) <= 64:
        raise ValueError("order_id must be 1-64 characters")
    try:
        order_date = date.fromisoformat(r["order_date"])
    except ValueError:
        raise ValueError("order_date must be YYYY-MM-DD") from None
    region_id = region_ids.get(r["region"].lower())
    if region_id is None:
        raise ValueError("Unknown region")
    if user.role == "analyst" and region_id != user.region_id:
        raise ValueError("Region is not your assigned region")
    email = r["customer_email"].lower()
    if len(email) > 254 or not EMAIL.match(email):
        raise ValueError("Invalid customer_email")
    if r["product_sku"] not in product_ids:
        raise ValueError("Unknown product_sku")
    if not re.fullmatch(r"[0-9]{1,7}", r["quantity"]) or not 0 < int(r["quantity"]) <= 1_000_000:
        raise ValueError("quantity must be a whole number from 1 to 1000000")
    try:
        price = Decimal(r["unit_price"])
        valid = price.is_finite() and 0 <= price < Decimal("1e10") and price == round(price, 2)
    except InvalidOperation:
        valid = False
    if not valid:
        raise ValueError("unit_price must be 0 or more, with at most 2 decimals")
    status = r["status"].lower()
    if status not in STATUSES:
        raise ValueError("status must be pending, completed or cancelled")
    return {"external_id": r["order_id"], "order_date": order_date, "region_id": region_id,
            "email": email, "product_id": product_ids[r["product_sku"]],
            "quantity": int(r["quantity"]), "unit_price": price, "status": status}


def validate(frame, region_ids, product_ids, user):
    good, bad, headers = [], [], {}
    for index, row in enumerate(frame.to_dict("records")):
        line = index + 2  # line 1 is the header
        if not any(row.values()):
            continue
        try:
            clean = parse_row(row, region_ids, product_ids, user)
            header = tuple(clean[k] for k in ("order_date", "region_id", "email", "status"))
            if headers.setdefault(clean["external_id"], header) != header:
                raise ValueError("Conflicts with an earlier row of the same order_id")
            good.append((line, clean))
        except ValueError as error:
            bad.append((line, str(error)))
    return good, bad


def load_chunk(conn, chunk, user):
    """Upsert one chunk. Returns (loaded count, rejected rows)."""
    ids = {r["external_id"] for _, r in chunk}
    existing = dict(conn.execute(select(orders.c.external_id, orders.c.region_id)
                                 .where(orders.c.external_id.in_(ids)).with_for_update()).all())
    rows, rejected = [], []
    for line, r in chunk:
        # An analyst must not overwrite another region's order by reusing its ID.
        if user.role == "analyst" and existing.get(r["external_id"], user.region_id) != user.region_id:
            rejected.append((line, "order_id belongs to another region"))
        else:
            rows.append(r)
    if not rows:
        return 0, rejected

    emails = sorted({r["email"] for r in rows})
    conn.execute(pg_insert(customers).values([{"email": e} for e in emails])
                 .on_conflict_do_nothing(index_elements=["email"]))
    customer_ids = dict(conn.execute(select(customers.c.email, customers.c.id)
                                     .where(customers.c.email.in_(emails))).all())

    heads = {r["external_id"]: {"external_id": r["external_id"], "region_id": r["region_id"],
                                "customer_id": customer_ids[r["email"]],
                                "order_date": r["order_date"], "status": r["status"]}
             for r in rows}
    stmt = pg_insert(orders).values(list(heads.values()))
    changed = ("customer_id", "region_id", "order_date", "status")
    conn.execute(stmt.on_conflict_do_update(
        index_elements=["external_id"], set_={c: stmt.excluded[c] for c in changed}))
    order_ids = dict(conn.execute(select(orders.c.external_id, orders.c.id)
                                  .where(orders.c.external_id.in_(heads))).all())

    # Last line wins: one statement cannot upsert the same (order, product) twice.
    items = {(order_ids[r["external_id"]], r["product_id"]): r for r in rows}
    stmt = pg_insert(order_items).values([
        {"order_id": o, "product_id": p, "quantity": r["quantity"], "unit_price": r["unit_price"]}
        for (o, p), r in items.items()])
    conn.execute(stmt.on_conflict_do_update(
        index_elements=["order_id", "product_id"],
        set_={c: stmt.excluded[c] for c in ("quantity", "unit_price")}))
    return len(rows), rejected


def record_errors(conn, upload_id, errors):
    if errors:
        conn.execute(insert(upload_errors), [
            {"upload_id": upload_id, "row_number": n, "reason": why} for n, why in errors])


def set_upload(conn, upload_id, **values):
    conn.execute(update(uploads).where(uploads.c.id == upload_id).values(**values))


def refresh_daily_sales(engine):
    # CONCURRENTLY keeps dashboards readable during the refresh.
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        conn.execute(text("REFRESH MATERIALIZED VIEW CONCURRENTLY daily_sales"))


def process(engine, upload_id, path):
    with engine.begin() as conn:
        user = conn.execute(
            select(users.c.role, users.c.region_id, users.c.is_active)
            .join_from(uploads, users, uploads.c.user_id == users.c.id)
            .where(uploads.c.id == upload_id)).one()
        region_ids = {name.lower(): i for name, i in
                      conn.execute(select(regions.c.name, regions.c.id))}
        product_ids = dict(conn.execute(select(products.c.sku, products.c.id)).all())
        conn.execute(delete(upload_errors).where(upload_errors.c.upload_id == upload_id))

    if not user.is_active or user.role not in ("admin", "analyst"):
        raise FileError("The uploader no longer has permission to upload")
    frame = read_csv(path)
    good, bad = validate(frame, region_ids, product_ids, user)
    loaded, failed = 0, len(bad)
    with engine.begin() as conn:
        record_errors(conn, upload_id, bad)
        set_upload(conn, upload_id, total_rows=len(good) + len(bad),
                   loaded_rows=0, failed_rows=failed)

    try:
        for start in range(0, len(good), CHUNK):
            with engine.begin() as conn:  # commit per chunk so progress is visible
                count, rejected = load_chunk(conn, good[start:start + CHUNK], user)
                loaded, failed = loaded + count, failed + len(rejected)
                record_errors(conn, upload_id, rejected)
                set_upload(conn, upload_id, loaded_rows=loaded, failed_rows=failed)
    finally:
        if loaded:  # also after a partial failure, since earlier chunks are committed
            refresh_daily_sales(engine)
    with engine.begin() as conn:
        set_upload(conn, upload_id, status="completed")
