import pytest
from django.core.cache import cache
from django.core.management import call_command
from rest_framework.test import APIClient

from accounts.models import User
from sales.models import Order

PASSWORD = "Test-only-pass-123"


@pytest.fixture(autouse=True)
def data(db, monkeypatch):
    cache.clear()  # resets the login throttle
    monkeypatch.setenv("SEED_PASSWORD", PASSWORD)
    call_command("seed", orders=80)


def login(username):
    client = APIClient()
    response = client.post("/api/auth/login/", {"username": username, "password": PASSWORD})
    assert response.status_code == 200
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")
    return client


def test_anonymous_rejected():
    assert APIClient().get("/api/orders/").status_code == 401


def test_login_sets_httponly_cookies():
    response = APIClient().post("/api/auth/login/", {"username": "admin", "password": PASSWORD})
    assert "refresh" not in response.data
    assert response.cookies["refresh_token"]["httponly"]
    assert response.cookies["access_token"]["httponly"]


def test_analyst_sees_only_own_region():
    client = login("analyst")
    region = User.objects.get(username="analyst").region_id
    mine = Order.objects.filter(region_id=region)
    other = Order.objects.exclude(region_id=region).first()
    assert client.get("/api/orders/").data["count"] == mine.count()
    assert client.get(f"/api/orders/?region={other.region_id}").data["count"] == 0
    assert client.get(f"/api/orders/{other.id}/").status_code == 404


def test_manager_sees_all_with_totals():
    response = login("manager").get("/api/orders/?page_size=5")
    assert response.data["count"] == 80
    assert len(response.data["results"]) == 5
    assert float(response.data["results"][0]["total"]) > 0


def test_bad_filter_is_400():
    assert login("admin").get("/api/orders/?date_from=nope").status_code == 400


def test_only_admin_manages_users():
    assert login("manager").get("/api/users/").status_code == 403
    admin = login("admin")
    body = {"username": "new", "password": PASSWORD + "x", "role": "analyst"}
    assert admin.post("/api/users/", body).status_code == 400
    body["role"] = "manager"
    assert admin.post("/api/users/", body).status_code == 201


def test_refresh_rotates_and_logout_revokes():
    client = APIClient()
    client.post("/api/auth/login/", {"username": "admin", "password": PASSWORD})
    old = client.cookies["refresh_token"].value
    assert client.post("/api/auth/refresh/").status_code == 200
    new = client.cookies["refresh_token"].value
    assert new != old
    assert client.post("/api/auth/logout/").status_code == 204
    for token in (old, new):
        client.cookies["refresh_token"] = token
        assert client.post("/api/auth/refresh/").status_code == 401


def test_kpis_count_completed_orders_in_own_region():
    region = User.objects.get(username="analyst").region_id
    expected = Order.objects.filter(region_id=region, status="completed").count()
    assert login("analyst").get("/api/kpis/").data["orders"] == expected
