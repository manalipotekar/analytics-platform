"""Creates a throwaway database, lets Django build the schema, then drops it."""
import os
import subprocess
import sys
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import URL, create_engine, text

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")
os.environ["DB_NAME"] = "analytics_ingest_test"  # before config is imported

admin = create_engine(URL.create(
    "postgresql+psycopg", username=os.environ["DB_USER"], password=os.environ["DB_PASSWORD"],
    host=os.getenv("DB_HOST", "localhost"), port=int(os.getenv("DB_PORT", "5432")),
    database="postgres"), isolation_level="AUTOCOMMIT")


def admin_sql(sql):
    with admin.connect() as conn:
        conn.execute(text(sql))


def pytest_sessionstart(session):
    admin_sql("DROP DATABASE IF EXISTS analytics_ingest_test WITH (FORCE)")
    admin_sql("CREATE DATABASE analytics_ingest_test")
    subprocess.run([sys.executable, "manage.py", "migrate", "-v0"], cwd=ROOT / "backend", check=True)
    subprocess.run([sys.executable, "manage.py", "seed", "--orders", "1"],
                   cwd=ROOT / "backend", check=True)


def pytest_sessionfinish(session):
    from db import engine
    engine.dispose()
    admin_sql("DROP DATABASE IF EXISTS analytics_ingest_test WITH (FORCE)")
