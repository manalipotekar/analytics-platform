from django.core.management.base import BaseCommand
from django.db import connection, transaction

QUERIES = [
    ("Analyst order list", "orders_region_date_idx",
     "SELECT * FROM orders WHERE region_id = (SELECT min(id) FROM regions) "
     "ORDER BY order_date DESC, id DESC LIMIT 25"),
    ("All-regions order list", "orders_date_idx",
     "SELECT * FROM orders ORDER BY order_date DESC, id DESC LIMIT 25"),
]


class Command(BaseCommand):
    help = "EXPLAIN ANALYZE with and without each index. Development only: it locks orders."

    def handle(self, *args, **options):
        with connection.cursor() as cursor:
            cursor.execute("ANALYZE orders")
            for title, index, sql in QUERIES:
                for label, drop in (("WITHOUT", True), ("WITH", False)):
                    # DDL is transactional in PostgreSQL, so the drop is rolled back.
                    with transaction.atomic():
                        if drop:
                            cursor.execute(f"DROP INDEX {index}")
                        cursor.execute("EXPLAIN (ANALYZE, BUFFERS) " + sql)
                        plan = "\n".join(row[0] for row in cursor.fetchall())
                        transaction.set_rollback(True)
                    self.stdout.write(f"\n=== {title} {label} {index} ===\n{plan}")
