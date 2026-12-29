import pytest
from rest_framework.test import APIClient

from accounts.models import User


@pytest.mark.django_db
def test_registration_login_refresh_profile_password_logout(makaut_data):
    client = APIClient()

    # 1. Register new student
    reg_payload = {
        "full_name": "Ananya Sen",
        "email": "ananya@makaut.edu",
        "password": "ExamMatePass99!",
        "confirm_password": "ExamMatePass99!",
        "college_name": "IEM Kolkata",
        "university": str(makaut_data["university"].id),
        "course": str(makaut_data["course"].id),
        "current_semester": str(makaut_data["semester"].id),
        "enrollment_id": "231001055",
    }
    res = client.post("/api/auth/register/", reg_payload, format="json")
    assert res.status_code == 201
    assert "access" in res.data and "refresh" in res.data
    assert res.data["user"]["email"] == "ananya@makaut.edu"
    assert "password" not in res.data["user"]

    user = User.objects.get(email="ananya@makaut.edu")
    assert user.password != "ExamMatePass99!"
    assert user.check_password("ExamMatePass99!")

    # 2. Duplicate email rejected
    dup = client.post("/api/auth/register/", reg_payload, format="json")
    assert dup.status_code == 400

    # 3. Login with email
    login_res = client.post(
        "/api/auth/login/",
        {"email": "ananya@makaut.edu", "password": "ExamMatePass99!"},
        format="json",
    )
    assert login_res.status_code == 200
    access = login_res.data["access"]
    refresh = login_res.data["refresh"]

    # 4. Protected profile access
    unauth = APIClient()
    assert unauth.get("/api/auth/profile/").status_code == 401

    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    prof_res = client.get("/api/auth/profile/")
    assert prof_res.status_code == 200
    assert prof_res.data["profile"]["college_name"] == "IEM Kolkata"

    # 5. Profile edit
    patch_res = client.patch(
        "/api/auth/profile/",
        {"full_name": "Ananya Sen Gupta", "enrollment_id": "231001099"},
        format="json",
    )
    assert patch_res.status_code == 200
    assert patch_res.data["full_name"] == "Ananya Sen Gupta"

    # 6. Refresh token
    ref_res = APIClient().post("/api/auth/refresh/", {"refresh": refresh}, format="json")
    assert ref_res.status_code == 200
    new_refresh = ref_res.data.get("refresh", refresh)

    # 7. Change password
    pw_res = client.post(
        "/api/auth/change-password/",
        {
            "old_password": "ExamMatePass99!",
            "new_password": "NewStrongPass88!",
            "confirm_password": "NewStrongPass88!",
        },
        format="json",
    )
    assert pw_res.status_code == 200

    # 8. Logout blacklists refresh token
    out_res = client.post("/api/auth/logout/", {"refresh": new_refresh}, format="json")
    assert out_res.status_code == 200
    reused = APIClient().post("/api/auth/refresh/", {"refresh": new_refresh}, format="json")
    assert reused.status_code == 401
