import pytest
from django.core.management import CommandError, call_command
from django.db import IntegrityError

from accounts.models import Region, User
from sales.models import Order, OrderItem

pytestmark = pytest.mark.django_db


def test_analyst_requires_region():
    with pytest.raises(IntegrityError):
        User.objects.create_user("a", password="x", role="analyst")


def test_superuser_is_admin():
    assert User.objects.create_superuser("root", "r@example.com", "x").role == "admin"


def test_seed_counts(monkeypatch):
    monkeypatch.setenv("SEED_PASSWORD", "test-only-password")
    call_command("seed", orders=100)
    assert Region.objects.count() == 4
    assert Order.objects.count() == 100
    assert OrderItem.objects.count() == 250
    with pytest.raises(CommandError):
        call_command("seed", orders=100)


def test_duplicate_order_id_rejected(monkeypatch):
    monkeypatch.setenv("SEED_PASSWORD", "test-only-password")
    call_command("seed", orders=1)
    first = Order.objects.get()
    with pytest.raises(IntegrityError):
        Order.objects.create(external_id=first.external_id, customer=first.customer,
                             region=first.region, order_date=first.order_date, status="pending")
