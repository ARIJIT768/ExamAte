from io import BytesIO
from pathlib import Path

import pymupdf
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from rest_framework.test import APIClient

from academics.models import Course, Semester, Subject, University
from accounts.models import StudentProfile, User


@pytest.fixture(autouse=True)
def test_settings_override(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"
    settings.MEDIA_ROOT.mkdir(parents=True, exist_ok=True)
    settings.CELERY_TASK_ALWAYS_EAGER = True
    settings.CELERY_TASK_EAGER_PROPAGATES = True
    # Keep unit tests isolated from live external API credentials in .env
    settings.CLOUDFLARE_ACCOUNT_ID = ""
    settings.CLOUDFLARE_AI_TOKEN = ""
    settings.GEMINI_API_KEY = ""
    settings.OPENROUTER_API_KEY = ""
    settings.COHERE_API_KEY = ""


@pytest.fixture
def makaut_data(db):
    call_command("seed_makaut")
    uni = University.objects.get(code="MAKAUT")
    course = Course.objects.get(code="BTECH-CSE")
    sem3 = Semester.objects.get(course=course, number=3)
    dsa = Subject.objects.get(semester=sem3, code="PCC-CS301")
    coa = Subject.objects.get(semester=sem3, code="PCC-CS302")
    return {"university": uni, "course": course, "semester": sem3, "dsa": dsa, "coa": coa}


def make_student(email: str, full_name: str, makaut_data: dict, password: str = "StrongPass123!") -> User:
    user = User.objects.create_user(email=email, password=password, full_name=full_name, role="student")
    StudentProfile.objects.create(
        user=user,
        university=makaut_data["university"],
        college_name="Heritage Institute of Technology",
        course=makaut_data["course"],
        current_semester=makaut_data["semester"],
        semester_number=3,
    )
    return user


@pytest.fixture
def student_a(makaut_data):
    return make_student("student_a@makaut.edu", "Student A", makaut_data)


@pytest.fixture
def student_b(makaut_data):
    return make_student("student_b@makaut.edu", "Student B", makaut_data)


@pytest.fixture
def student_c(makaut_data):
    return make_student("student_c@makaut.edu", "Student C", makaut_data)


def auth_client(user: User) -> APIClient:
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def build_text_pdf_bytes(text_pages: list[str]) -> bytes:
    doc = pymupdf.open()
    for page_text in text_pages:
        page = doc.new_page()
        page.insert_text((72, 72), page_text, fontsize=11)
    data = doc.tobytes()
    doc.close()
    return data


def build_image_only_pdf_bytes() -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    # Draw vector shape only — zero extractable text characters
    page.draw_rect(pymupdf.Rect(50, 50, 200, 200), color=(0, 0, 1), fill=(0.9, 0.9, 1))
    data = doc.tobytes()
    doc.close()
    return data


def make_uploaded_pdf(filename: str, content_bytes: bytes) -> SimpleUploadedFile:
    return SimpleUploadedFile(filename, content_bytes, content_type="application/pdf")


def deterministic_embedding(text: str) -> list[float]:
    """Deterministic unit-ish 8-dim embedding based on academic keywords for repeatable tests."""
    lower = text.lower()
    vec = [
        1.0 if "avl" in lower or "tree" in lower or "rotation" in lower else 0.1,
        1.0 if "graph" in lower or "bfs" in lower or "dfs" in lower or "mst" in lower else 0.1,
        1.0 if "microprocessor" in lower or "alu" in lower or "cpu" in lower else 0.1,
        1.0 if "makaut" in lower or "semester" in lower else 0.2,
        1.0 if "secret" in lower or "private" in lower else 0.1,
        0.3,
        0.2,
        0.1,
    ]
    return vec
