from sqlalchemy import select

from app import create_app
from db import engine, regions
from test_ingestion import GOOD, auth, upload, upload_dir  # noqa: F401


def cookie_client(role):
    client = create_app().test_client()
    client.set_cookie("access_token", auth(role)["Authorization"].split()[1])
    return client


def test_dashboard_needs_the_cookie():
    assert create_app().test_client().get("/dash/").status_code == 401
    assert cookie_client("manager").get("/dash/").status_code == 200


def test_callback_ignores_an_analysts_requested_region():
    upload(GOOD.replace("T-1", "D-1"))
    upload(GOOD.replace("T-1", "D-2").replace("West", "East"), role="admin")
    with engine.connect() as conn:
        east = conn.scalar(select(regions.c.id).where(regions.c.name == "East"))
    ids = ("trend", "by-region", "products")
    body = {
        "output": "..trend.figure...by-region.figure...products.figure..",
        "outputs": [{"id": i, "property": "figure"} for i in ids],
        "inputs": [{"id": "dates", "property": "start_date", "value": None},
                   {"id": "dates", "property": "end_date", "value": None},
                   {"id": "region", "property": "value", "value": east}],
        "changedPropIds": [],
    }
    response = cookie_client("analyst").post("/dash/_dash-update-component", json=body)
    figure = response.json["response"]["by-region"]["figure"]
    assert list(figure["data"][0]["x"]) == ["West"]
