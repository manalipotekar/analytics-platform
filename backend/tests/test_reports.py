from accounts.models import Region, User
from ops.models import ReportJob
from tests.test_api import data, login  # noqa: F401


def test_analyst_report_is_forced_to_own_region():
    other = Region.objects.get(name="East").id
    response = login("analyst").post("/api/reports/", {"region": other}, format="json")
    assert response.status_code == 202
    assert response.data["filters"]["region"] == User.objects.get(username="analyst").region_id


def test_download_is_private_and_revoked_on_region_change(settings, tmp_path):
    settings.REPORT_DIR = tmp_path
    (tmp_path / "r.csv").write_text("order_id\n")
    analyst = User.objects.get(username="analyst")
    job = ReportJob.objects.create(user=analyst, filters={"region": analyst.region_id},
                                   status="completed", file_path="r.csv")
    url = f"/api/reports/{job.id}/download/"
    assert login("analyst").get(url).status_code == 200
    assert login("manager").get(url).status_code == 404
    analyst.region = Region.objects.get(name="East")
    analyst.save()
    assert login("analyst").get(url).status_code == 404
