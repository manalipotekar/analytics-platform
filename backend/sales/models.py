from django.db import models
from django.db.models import Q
from django.db.models.functions import Now


class Customer(models.Model):
    email = models.EmailField(unique=True)

    class Meta:
        db_table = "customers"


class Product(models.Model):
    sku = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=120)
    category = models.CharField(max_length=60)
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        db_table = "products"


class OrderStatus(models.TextChoices):
    PENDING = "pending"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class Order(models.Model):
    external_id = models.CharField(max_length=64, unique=True)
    customer = models.ForeignKey(Customer, models.PROTECT)
    region = models.ForeignKey("accounts.Region", models.PROTECT)
    order_date = models.DateField()
    status = models.CharField(max_length=10, choices=OrderStatus)
    created_at = models.DateTimeField(db_default=Now())

    class Meta:
        db_table = "orders"
        indexes = [
            models.Index(fields=["region", "-order_date", "-id"], name="orders_region_date_idx"),
            models.Index(fields=["-order_date", "-id"], name="orders_date_idx"),
        ]
        constraints = [models.CheckConstraint(
            condition=Q(status__in=OrderStatus.values), name="orders_status_valid")]


class OrderItem(models.Model):
    order = models.ForeignKey(Order, models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, models.PROTECT)
    quantity = models.PositiveIntegerField()
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        db_table = "order_items"
        constraints = [
            models.UniqueConstraint(fields=["order", "product"], name="order_items_order_product_uniq"),
            models.CheckConstraint(condition=Q(quantity__gt=0), name="order_items_qty_positive"),
            models.CheckConstraint(condition=Q(unit_price__gte=0), name="order_items_price_nonneg"),
        ]
