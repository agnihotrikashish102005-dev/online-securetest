import pytest
from exams.models import ExamAttempt, Answer, ViolationLog, Option

pytestmark = pytest.mark.django_db


def start(client, exam):
    return client.post(f"/api/exams/{exam.id}/start/", {}, format="json")


# ---------- login zaroori hai ----------
def test_exam_list_needs_login(api_client, exam):
    assert api_client.get("/api/exams/").status_code == 401


def test_student_can_list_exams(auth_client, student, exam):
    res = auth_client(student).get("/api/exams/")
    assert res.status_code == 200
    assert res.data[0]["title"] == "Python Basics"


# ---------- role checks ----------
def test_student_cannot_create_course(auth_client, student):
    res = auth_client(student).post("/api/exams/courses/", {"title": "X", "code": "X1"}, format="json")
    assert res.status_code == 403


def test_teacher_can_create_course(auth_client, teacher):
    res = auth_client(teacher).post("/api/exams/courses/", {"title": "DSA", "code": "DS1"}, format="json")
    assert res.status_code == 201
    assert res.data["instructor"] == teacher.id


def test_student_cannot_list_questions_with_answers(auth_client, student, exam):
    assert auth_client(student).get("/api/exams/questions/").status_code == 403


def test_teacher_cannot_start_exam(auth_client, teacher, exam):
    assert start(auth_client(teacher), exam).status_code == 403


# ---------- student flow ----------
def test_student_starts_exam_without_seeing_correct_answers(auth_client, student, exam):
    res = start(auth_client(student), exam)
    assert res.status_code == 200
    assert res.data["attempt_id"]
    assert "is_correct" not in str(res.data["questions"])
    attempt = ExamAttempt.objects.get(pk=res.data["attempt_id"])
    assert attempt.student == student


def test_save_and_submit_gives_result(auth_client, student, exam):
    client = auth_client(student)
    data = start(client, exam).data
    q = data["questions"][0]
    correct = Option.objects.get(question_id=q["id"], is_correct=True)
    save = client.post(f"/api/exams/attempts/{data['attempt_id']}/save-answer/",
                       {"question_id": q["id"], "selected_option_id": correct.id}, format="json")
    assert save.status_code == 200
    res = client.post(f"/api/exams/attempts/{data['attempt_id']}/submit/")
    assert res.status_code == 200
    assert res.data["result"]["total_score"] == 2.0
    assert res.data["result"]["student_name"] == "Asha Verma"


# ---------- dusre ka attempt nahi chhoo sakte ----------
def test_cannot_save_answer_on_other_students_attempt(auth_client, student, student2, exam):
    attempt_id = start(auth_client(student), exam).data["attempt_id"]
    q_id = exam.questions.first().id
    res = auth_client(student2).post(f"/api/exams/attempts/{attempt_id}/save-answer/",
                                     {"question_id": q_id}, format="json")
    assert res.status_code == 403
    assert Answer.objects.count() == 0


def test_cannot_submit_other_students_attempt(auth_client, student, student2, exam):
    attempt_id = start(auth_client(student), exam).data["attempt_id"]
    res = auth_client(student2).post(f"/api/exams/attempts/{attempt_id}/submit/")
    assert res.status_code == 403
    assert ExamAttempt.objects.get(pk=attempt_id).status == ExamAttempt.STATUS_IN_PROGRESS


def test_audit_report_owner_and_teacher_only(auth_client, student, student2, teacher, exam):
    attempt_id = start(auth_client(student), exam).data["attempt_id"]
    url = f"/api/exams/attempts/{attempt_id}/audit-report/"
    assert auth_client(student).get(url).status_code == 200
    assert auth_client(teacher).get(url).status_code == 200
    assert auth_client(student2).get(url).status_code == 403


# ---------- violation logging (student ya FastAPI service key) ----------
def test_log_violation_needs_login_or_key(api_client, auth_client, student, exam):
    attempt_id = start(auth_client(student), exam).data["attempt_id"]
    res = api_client.post(f"/api/exams/attempts/{attempt_id}/log-violation/",
                          {"violation_type": "TAB_SWITCH", "severity_weight": 2}, format="json")
    assert res.status_code == 401


def test_log_violation_with_service_key(api_client, auth_client, student, exam, settings):
    settings.SERVICE_API_KEY = "test-key"
    attempt_id = start(auth_client(student), exam).data["attempt_id"]
    res = api_client.post(f"/api/exams/attempts/{attempt_id}/log-violation/",
                          {"violation_type": "TAB_SWITCH", "severity_weight": 2},
                          format="json", HTTP_X_SERVICE_KEY="test-key")
    assert res.status_code == 200
    assert res.data["current_score"] == 2
    assert ViolationLog.objects.filter(attempt_id=attempt_id).count() == 1


def test_log_violation_with_wrong_service_key(api_client, auth_client, student, exam, settings):
    settings.SERVICE_API_KEY = "test-key"
    attempt_id = start(auth_client(student), exam).data["attempt_id"]
    res = api_client.post(f"/api/exams/attempts/{attempt_id}/log-violation/",
                          {"violation_type": "TAB_SWITCH"}, format="json", HTTP_X_SERVICE_KEY="bad")
    assert res.status_code == 401


def test_empty_service_key_setting_is_not_a_backdoor(api_client, auth_client, student, exam, settings):
    settings.SERVICE_API_KEY = ""
    attempt_id = start(auth_client(student), exam).data["attempt_id"]
    res = api_client.post(f"/api/exams/attempts/{attempt_id}/log-violation/",
                          {"violation_type": "TAB_SWITCH"}, format="json", HTTP_X_SERVICE_KEY="")
    assert res.status_code == 401


def test_violation_limit_auto_submits(auth_client, student, exam, settings):
    settings.SERVICE_API_KEY = "test-key"
    client = auth_client(student)
    attempt_id = start(client, exam).data["attempt_id"]
    res = client.post(f"/api/exams/attempts/{attempt_id}/log-violation/",
                      {"violation_type": "MULTIPLE_FACES", "severity_weight": 10}, format="json")
    assert res.status_code == 200
    assert res.data["auto_submitted"] is True
    attempt = ExamAttempt.objects.get(pk=attempt_id)
    assert attempt.status in (ExamAttempt.STATUS_AUTO_SUBMITTED, ExamAttempt.STATUS_EVALUATED)
    assert "Violation limit" in attempt.auto_submit_reason