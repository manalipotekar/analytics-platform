"""SQLAlchemy Core descriptions of the tables Django owns. Never create or alter them here."""
from sqlalchemy import Column, Date, Integer, MetaData, Numeric, String, Table, create_engine

from sqlalchemy.dialects.postgresql import JSONB

from config import database_url

engine = create_engine(database_url(), pool_pre_ping=True)
meta = MetaData()


def table(name, *columns):
    return Table(name, meta, Column("id", Integer, primary_key=True), *columns)


users = table("users", Column("role", String), Column("region_id", Integer), Column("is_active"))
regions = table("regions", Column("name", String))
customers = table("customers", Column("email", String))
products = table("products", Column("sku", String))
orders = table("orders", Column("external_id", String), Column("customer_id", Integer),
               Column("region_id", Integer), Column("order_date", Date), Column("status", String))
order_items = table("order_items", Column("order_id", Integer), Column("product_id", Integer),
                    Column("quantity", Integer), Column("unit_price", Numeric(12, 2)))
uploads = table("uploads", Column("user_id", Integer), Column("filename", String),
                Column("status", String), Column("total_rows", Integer),
                Column("loaded_rows", Integer), Column("failed_rows", Integer),
                Column("created_at"))
report_jobs = table("report_jobs", Column("user_id", Integer), Column("filters", JSONB),
                    Column("status", String), Column("file_path", String))
upload_errors = table("upload_errors", Column("upload_id", Integer),
                      Column("row_number", Integer), Column("reason", String))
