"""Run ONE worker: at startup it requeues jobs left 'processing' by a crash."""
import logging
import time

from sqlalchemy import select, update

import importer
import reports
from config import UPLOAD_DIR
from db import engine, report_jobs, uploads

log = logging.getLogger("worker")


def requeue_stale():
    with engine.begin() as conn:
        for jobs in (uploads, report_jobs):
            conn.execute(update(jobs).where(jobs.c.status == "processing")
                         .values(status="pending"))


def run_once():
    """Claim and process the oldest pending upload. Returns False if there is none."""
    with engine.begin() as conn:
        upload_id = conn.scalar(
            select(uploads.c.id).where(uploads.c.status == "pending")
            .order_by(uploads.c.id).limit(1).with_for_update(skip_locked=True))
        if upload_id is None:
            return False
        importer.set_upload(conn, upload_id, status="processing")
    try:
        importer.process(engine, upload_id, UPLOAD_DIR / f"{upload_id}.csv")
    except Exception as error:
        log.exception("Upload %s failed", upload_id)
        reason = str(error) if isinstance(error, importer.FileError) else "Unexpected error"
        with engine.begin() as conn:
            importer.record_errors(conn, upload_id, [(0, reason)])
            importer.set_upload(conn, upload_id, status="failed")
    return True


def run_report_once():
    with engine.begin() as conn:
        job = conn.execute(
            select(report_jobs).where(report_jobs.c.status == "pending")
            .order_by(report_jobs.c.id).limit(1).with_for_update(skip_locked=True)).first()
        if job is None:
            return False
        conn.execute(update(report_jobs).where(report_jobs.c.id == job.id)
                     .values(status="processing"))
    try:
        result = {"status": "completed", "file_path": reports.generate(job)}
    except Exception:
        log.exception("Report %s failed", job.id)
        result = {"status": "failed"}
    with engine.begin() as conn:
        conn.execute(update(report_jobs).where(report_jobs.c.id == job.id).values(**result))
    return True


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    requeue_stale()
    log.info("Worker started")
    while True:
        worked = [run_once(), run_report_once()]  # one of each, so neither starves
        if not any(worked):
            time.sleep(2)
