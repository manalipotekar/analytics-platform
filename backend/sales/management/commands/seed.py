import os

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from accounts.models import Region, Role, User
from sales.models import Order

# Order i gets 1 + i % 4 items (average 2.5), so 200,000 orders = 500,000 items.
SEED_SQL = [
    """INSERT INTO products (sku, name, category, unit_price)
       SELECT 'SKU-' || lpad(g::text, 4, '0'), 'Product ' || g,
              (ARRAY['Hardware','Software','Services','Accessories'])[1 + g %% 4],
              round((5 + random() * 495)::numeric, 2)
       FROM generate_series(1, 200) g ON CONFLICT (sku) DO NOTHING""",
    """INSERT INTO customers (email)
       SELECT 'customer' || g || '@example.com'
       FROM generate_series(1, 5000) g ON CONFLICT (email) DO NOTHING""",
    """WITH c AS (SELECT array_agg(id ORDER BY id) ids FROM customers),
            r AS (SELECT array_agg(id ORDER BY id) ids FROM regions)
       INSERT INTO orders (external_id, customer_id, region_id, order_date, status)
       SELECT 'SEED-' || g,
              c.ids[1 + floor(random() * cardinality(c.ids))::int],
              r.ids[1 + floor(random() * cardinality(r.ids))::int],
              current_date - floor(random() * 730)::int,
              CASE WHEN g %% 20 = 0 THEN 'cancelled'
                   WHEN g %% 10 = 1 THEN 'pending' ELSE 'completed' END
       FROM generate_series(1, %(orders)s) g, c, r""",
    """WITH p AS (SELECT array_agg(id ORDER BY id) ids,
                         array_agg(unit_price ORDER BY id) prices FROM products),
            o AS (SELECT id, split_part(external_id, '-', 2)::int n
                  FROM orders WHERE external_id LIKE 'SEED-%%')
       INSERT INTO order_items (order_id, product_id, quantity, unit_price)
       SELECT o.id, p.ids[1 + (o.n * 7 + k) %% cardinality(p.ids)],
              1 + floor(random() * 10)::int,
              p.prices[1 + (o.n * 7 + k) %% cardinality(p.ids)]
       FROM o CROSS JOIN p CROSS JOIN LATERAL generate_series(0, o.n %% 4) k""",
]


class Command(BaseCommand):
    help = "Seed reference data, demo users and sample orders."

    def add_arguments(self, parser):
        parser.add_argument("--orders", type=int, default=200_000)

    @transaction.atomic
    def handle(self, *args, **options):
        password = os.getenv("SEED_PASSWORD")
        if not password:
            raise CommandError("Set SEED_PASSWORD in .env")
        if Order.objects.filter(external_id__startswith="SEED-").exists():
            raise CommandError("Already seeded. Nothing changed.")

        regions = {n: Region.objects.get_or_create(name=n)[0]
                   for n in ("North", "South", "East", "West")}
        for name, role, region in [("admin", Role.ADMIN, None),
                                   ("manager", Role.MANAGER, None),
                                   ("analyst", Role.ANALYST, regions["West"])]:
            if not User.objects.filter(username=name).exists():
                admin = role == Role.ADMIN
                User.objects.create_user(name, f"{name}@example.com", password, role=role,
                                         region=region, is_staff=admin, is_superuser=admin)

        with connection.cursor() as cursor:
            for sql in SEED_SQL:
                cursor.execute(sql, {"orders": options["orders"]})
            cursor.execute("REFRESH MATERIALIZED VIEW daily_sales")
        self.stdout.write(self.style.SUCCESS(f"Seeded {options['orders']} orders."))
