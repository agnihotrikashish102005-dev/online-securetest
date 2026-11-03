import pytest
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import User
from exams.models import Course, Exam, Question, Option


@pytest.fixture
def api_client():
    """Bina login wala client."""
    return APIClient()


@pytest.fixture
def auth_client():
    """auth_client(user) -> us user ke JWT token wala client."""
    def make(user):
        client = APIClient()
        token = RefreshToken.for_user(user).access_token
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        return client
    return make


@pytest.fixture
def student(db):
    return User.objects.create_user(username="stud1", password="password123",
                                    role=User.ROLE_STUDENT, first_name="Asha", last_name="Verma")


@pytest.fixture
def student2(db):
    return User.objects.create_user(username="stud2", password="password123", role=User.ROLE_STUDENT)


@pytest.fixture
def teacher(db):
    return User.objects.create_user(username="teach1", password="password123", role=User.ROLE_TEACHER)


@pytest.fixture
def admin_user(db):
    return User.objects.create_user(username="admin1", password="password123", role=User.ROLE_ADMIN)


@pytest.fixture
def exam(db, teacher):
    course = Course.objects.create(title="Python", code="PY101", instructor=teacher)
    exam = Exam.objects.create(title="Python Basics", course=course, duration_minutes=30,
                               total_marks=10, passing_marks=4, max_violation_score=10,
                               created_by=teacher)
    q = Question.objects.create(course=course, question_text="2 + 2 ?", marks=2.0, negative_marks=0.5)
    Option.objects.create(question=q, option_text="4", is_correct=True)
    Option.objects.create(question=q, option_text="5", is_correct=False)
    exam.questions.add(q)
    return exam