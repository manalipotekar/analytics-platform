import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import URL

HERE = Path(__file__).resolve().parent
load_dotenv(HERE.parent / ".env")

JWT_SECRET = os.environ["JWT_SECRET"]
UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", HERE / "uploads"))
REPORT_DIR = Path(os.getenv("REPORT_DIR", HERE.parent / "reports"))
MAX_UPLOAD_BYTES = 5 * 1024 * 1024
MAX_ROWS = 100_000


def database_url():
    return URL.create(
        "postgresql+psycopg",
        username=os.environ["DB_USER"], password=os.environ["DB_PASSWORD"],
        host=os.getenv("DB_HOST", "localhost"), port=int(os.getenv("DB_PORT", "5432")),
        database=os.environ["DB_NAME"],
    )
