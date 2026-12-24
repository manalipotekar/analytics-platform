import csv

from sqlalchemy import insert, select

import config
import worker
from db import engine, regions, report_jobs, users
from test_ingestion import GOOD, upload, upload_dir  # noqa: F401


def test_report_is_region_scoped_and_formula_safe(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "REPORT_DIR", tmp_path)
    upload(GOOD.replace("T-1", "R-1").replace("a@example.com", "=x@example.com"))
    upload(GOOD.replace("T-1", "R-2").replace("West", "East"), role="admin")
    with engine.begin() as conn:
        user_id = conn.scalar(select(users.c.id).where(users.c.role == "analyst"))
        east = conn.scalar(select(regions.c.id).where(regions.c.name == "East"))
        job_id = conn.scalar(insert(report_jobs).values(
            user_id=user_id, filters={"region": east}).returning(report_jobs.c.id))
    assert worker.run_report_once()
    with (tmp_path / f"report-{job_id}.csv").open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert {row["region"] for row in rows} == {"West"}
    assert "'=x@example.com" in {row["customer_email"] for row in rows}
