def test_swagger_docs_are_public(api_client):
    assert api_client.get("/api/docs/").status_code == 200


def test_openapi_schema_lists_main_endpoints(api_client):
    res = api_client.get("/api/schema/")
    assert res.status_code == 200
    body = res.content.decode()
    for path in ("/api/auth/login/", "/api/exams/", "/api/exams/attempts/{attempt_id}/submit/"):
        assert path in body


def test_ensure_admin_command_creates_admin_once(db, monkeypatch):
    from django.core.management import call_command
    from accounts.models import User
    monkeypatch.setenv("ADMIN_USERNAME", "siteadmin")
    monkeypatch.setenv("ADMIN_PASSWORD", "a-strong-pass-1")
    call_command("ensure_admin")
    call_command("ensure_admin")
    admin = User.objects.get(username="siteadmin")
    assert admin.role == User.ROLE_ADMIN and admin.is_superuser
    assert admin.check_password("a-strong-pass-1")
    assert User.objects.filter(username="siteadmin").count() == 1
