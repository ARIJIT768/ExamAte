import pytest
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_academics_endpoints(makaut_data):
    client = APIClient()

    uni_res = client.get("/api/academics/universities/")
    assert uni_res.status_code == 200
    assert any(u["code"] == "MAKAUT" for u in uni_res.data["results"])

    course_id = str(makaut_data["course"].id)
    sem_id = str(makaut_data["semester"].id)

    courses_res = client.get("/api/academics/courses/")
    assert courses_res.status_code == 200
    assert len(courses_res.data["results"]) >= 1

    sems_res = client.get(f"/api/academics/semesters/?course={course_id}")
    assert sems_res.status_code == 200
    assert len(sems_res.data["results"]) == 8

    subj_res = client.get(f"/api/academics/subjects/?semester={sem_id}")
    assert subj_res.status_code == 200
    codes = [s["code"] for s in subj_res.data["results"]]
    assert "PCC-CS301" in codes

    pat_res = client.get("/api/academics/exam-patterns/")
    assert pat_res.status_code == 200
    assert pat_res.data["results"][0]["external_marks"] == 70
