import io
import time

import jwt
import pytest
from sqlalchemy import func, select

import config
import worker
from app import create_app
from db import engine, order_items, orders, users

HEADER = "order_id,order_date,region,customer_email,product_sku,quantity,unit_price,status\n"
GOOD = "T-1,2026-01-05,West,a@example.com,SKU-0001,2,10.50,completed\n"


@pytest.fixture(autouse=True)
def upload_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "UPLOAD_DIR", tmp_path)
    monkeypatch.setattr(worker, "UPLOAD_DIR", tmp_path)


def auth(role):
    with engine.connect() as conn:
        user_id = conn.scalar(select(users.c.id).where(users.c.role == role))
    token = jwt.encode({"user_id": str(user_id), "token_type": "access",
                        "exp": time.time() + 60}, config.JWT_SECRET, algorithm="HS256")
    return {"Authorization": f"Bearer {token}"}


def upload(body, role="analyst"):
    client = create_app().test_client()
    response = client.post("/ingest/uploads", headers=auth(role),
                           data={"file": (io.BytesIO((HEADER + body).encode()), "s.csv")})
    assert response.status_code == 202
    assert worker.run_once()
    return client, client.get(f"/ingest/uploads/{response.json['id']}", headers=auth(role)).json


def count(table):
    with engine.connect() as conn:
        return conn.scalar(select(func.count()).select_from(table))


def test_bad_rows_reported_and_good_rows_load():
    bad = GOOD.replace("T-1", "T-2").replace("West", "East")
    client, job = upload(GOOD + bad)
    assert (job["status"], job["loaded_rows"], job["failed_rows"]) == ("completed", 1, 1)
    report = client.get(f"/ingest/uploads/{job['id']}/errors.csv", headers=auth("analyst"))
    assert "not your assigned region" in report.text


def test_reupload_does_not_duplicate():
    upload(GOOD)
    before = count(orders), count(order_items)
    upload(GOOD)
    assert (count(orders), count(order_items)) == before


def test_analyst_cannot_take_over_another_regions_order():
    east = GOOD.replace("T-1", "T-9").replace("West", "East")
    upload(east, role="admin")
    _, job = upload(GOOD.replace("T-1", "T-9"))
    assert (job["loaded_rows"], job["failed_rows"]) == (0, 1)


def test_bad_header_fails_the_job():
    client = create_app().test_client()
    response = client.post("/ingest/uploads", headers=auth("analyst"),
                           data={"file": (io.BytesIO(b"a,b\n1,2\n"), "x.csv")})
    worker.run_once()
    url = f"/ingest/uploads/{response.json['id']}"
    assert client.get(url, headers=auth("analyst")).json["status"] == "failed"


def test_auth_rules():
    client = create_app().test_client()
    assert client.get("/ingest/uploads").status_code == 401
    assert client.get("/ingest/uploads", headers=auth("manager")).status_code == 403
