import pytest
from exams.models import ViolationLog

pytestmark = pytest.mark.django_db


def make_attempt(auth_client, student, exam):
    client = auth_client(student)
    data = client.post(f"/api/exams/{exam.id}/start/", {}, format="json").data
    q = data["questions"][0]
    client.post(f"/api/exams/attempts/{data['attempt_id']}/save-answer/",
                {"question_id": q["id"], "selected_option_id": q["options"][0]["id"]}, format="json")
    ViolationLog.objects.create(attempt_id=data["attempt_id"], violation_type="TAB_SWITCH",
                                severity_weight=2, details="<b>tab</b> & switch")
    client.post(f"/api/exams/attempts/{data['attempt_id']}/submit/")
    return data["attempt_id"]


def url(attempt_id):
    return f"/api/exams/attempts/{attempt_id}/report/pdf/"


def test_student_downloads_own_pdf(auth_client, student, exam):
    attempt_id = make_attempt(auth_client, student, exam)
    res = auth_client(student).get(url(attempt_id))
    assert res.status_code == 200
    assert res["Content-Type"] == "application/pdf"
    body = b"".join(res.streaming_content)
    assert body.startswith(b"%PDF") and len(body) > 1500


def test_teacher_can_download_any_pdf(auth_client, student, teacher, exam):
    attempt_id = make_attempt(auth_client, student, exam)
    assert auth_client(teacher).get(url(attempt_id)).status_code == 200


def test_other_student_cannot_download_pdf(auth_client, student, student2, exam):
    attempt_id = make_attempt(auth_client, student, exam)
    assert auth_client(student2).get(url(attempt_id)).status_code == 403


def test_pdf_needs_login(api_client, auth_client, student, exam):
    attempt_id = make_attempt(auth_client, student, exam)
    assert api_client.get(url(attempt_id)).status_code == 401
