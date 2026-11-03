import pytest
from accounts.models import User

pytestmark = pytest.mark.django_db

REGISTER = "/api/auth/register/"
LOGIN = "/api/auth/login/"
ME = "/api/auth/me/"
USERS = "/api/auth/users/"


def register_payload(**extra):
    data = {"username": "newstud", "email": "n@x.com", "first_name": "Ravi", "last_name": "Sharma",
            "password": "strongpass1"}
    data.update(extra)
    return data


def test_register_saves_student_with_name_and_returns_tokens(api_client):
    res = api_client.post(REGISTER, register_payload(), format="json")
    assert res.status_code == 201
    assert res.data["tokens"]["access"] and res.data["tokens"]["refresh"]
    user = User.objects.get(username="newstud")
    assert (user.first_name, user.last_name) == ("Ravi", "Sharma")
    assert user.check_password("strongpass1")


def test_register_cannot_pick_admin_role(api_client):
    res = api_client.post(REGISTER, register_payload(role="ADMIN"), format="json")
    assert res.status_code == 201
    assert User.objects.get(username="newstud").role == User.ROLE_STUDENT


def test_register_rejects_short_password(api_client):
    res = api_client.post(REGISTER, register_payload(password="short"), format="json")
    assert res.status_code == 400


def test_login_success_returns_tokens(api_client, student):
    res = api_client.post(LOGIN, {"username": "stud1", "password": "password123"}, format="json")
    assert res.status_code == 200
    assert res.data["user"]["role"] == "STUDENT"
    assert res.data["tokens"]["access"]


def test_login_wrong_password_fails(api_client, student):
    res = api_client.post(LOGIN, {"username": "stud1", "password": "wrong"}, format="json")
    assert res.status_code == 400


def test_me_requires_token(api_client):
    assert api_client.get(ME).status_code == 401


def test_me_returns_current_user(auth_client, student):
    res = auth_client(student).get(ME)
    assert res.status_code == 200
    assert res.data["user"]["username"] == "stud1"


def test_user_list_blocked_for_student(auth_client, student):
    assert auth_client(student).get(USERS).status_code == 403


def test_user_list_allowed_for_teacher(auth_client, teacher, student):
    res = auth_client(teacher).get(USERS)
    assert res.status_code == 200
    assert len(res.data) >= 2