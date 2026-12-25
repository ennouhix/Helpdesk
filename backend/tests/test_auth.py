import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from tests.conftest import PASSWORD


@pytest.mark.django_db
def test_login_ok_and_me(api, requester_user):
    resp = api.post("/api/v1/auth/login/", {"email": requester_user.email, "password": PASSWORD}, format="json")
    assert resp.status_code == 200
    assert "access" in resp.data and "refresh" in resp.data
    assert resp.data["user"]["email"] == requester_user.email
    api.credentials(HTTP_AUTHORIZATION=f"Bearer {resp.data['access']}")
    me = api.get("/api/v1/auth/me/")
    assert me.status_code == 200
    assert "ticket.view_own" in me.data["permissions"]


@pytest.mark.django_db
def test_login_bad_password(api, requester_user):
    resp = api.post("/api/v1/auth/login/", {"email": requester_user.email, "password": "wrong"}, format="json")
    assert resp.status_code == 401


@pytest.mark.django_db
def test_inactive_user_cannot_login(api, requester_user):
    requester_user.is_active = False
    requester_user.save()
    resp = api.post("/api/v1/auth/login/", {"email": requester_user.email, "password": PASSWORD}, format="json")
    assert resp.status_code == 403


@pytest.mark.django_db
def test_refresh_rotates_token(api, requester_user):
    login = api.post("/api/v1/auth/login/", {"email": requester_user.email, "password": PASSWORD}, format="json")
    old_refresh = login.data["refresh"]
    r1 = api.post("/api/v1/auth/refresh/", {"refresh": old_refresh}, format="json")
    assert r1.status_code == 200 and r1.data["access"]
    # l'ancien jeton est blacklisté après rotation
    r2 = api.post("/api/v1/auth/refresh/", {"refresh": old_refresh}, format="json")
    assert r2.status_code == 401


@pytest.mark.django_db
def test_password_reset_flow(api, requester_user):
    resp = api.post("/api/v1/auth/password-reset/", {"email": requester_user.email}, format="json")
    assert resp.status_code == 200
    from django.contrib.auth.tokens import default_token_generator
    from django.utils.encoding import force_bytes
    from django.utils.http import urlsafe_base64_encode

    uid = urlsafe_base64_encode(force_bytes(requester_user.pk))
    token = default_token_generator.make_token(requester_user)
    confirm = api.post("/api/v1/auth/password-reset/confirm/", {"uid": uid, "token": token, "password": "Nouveau@2026!x"}, format="json")
    assert confirm.status_code == 200
    requester_user.refresh_from_db()
    assert requester_user.check_password("Nouveau@2026!x")


@pytest.mark.django_db
def test_password_reset_unknown_email_generic(api):
    resp = api.post("/api/v1/auth/password-reset/", {"email": "nobody@test.local"}, format="json")
    assert resp.status_code == 200


@pytest.mark.django_db
def test_requester_cannot_manage_users(requester_client):
    resp = requester_client.post("/api/v1/users/", {"email": "x@test.local", "role": "agent_l1", "password": "Motdepasse@2026!"}, format="json")
    assert resp.status_code == 403


@pytest.mark.django_db
def test_admin_can_create_and_deactivate_user(admin_client, admin_user):
    resp = admin_client.post("/api/v1/users/", {"email": "new@test.local", "first_name": "New", "role": "agent_l2", "password": "Motdepasse@2026!"}, format="json")
    assert resp.status_code == 201, resp.data
    uid = resp.data["id"]
    user = User.objects.get(pk=uid)
    assert user.check_password("Motdepasse@2026!")
    detail = admin_client.get(f"/api/v1/users/{uid}/")
    assert detail.status_code == 200
    # un admin ne peut pas se désactiver lui-même
    self_del = admin_client.delete(f"/api/v1/users/{admin_user.pk}/")
    assert self_del.status_code == 400
    deact = admin_client.delete(f"/api/v1/users/{uid}/")
    assert deact.status_code == 204
    user.refresh_from_db()
    assert user.is_active is False


@pytest.mark.django_db
def test_mfa_setup_enable_and_login_requires_otp(admin_client, admin_user):
    from apps.accounts.totp import totp_now

    setup = admin_client.post("/api/v1/auth/mfa/setup/")
    assert setup.status_code == 200
    secret = setup.data["secret"]
    code = totp_now(secret)
    enable = admin_client.post("/api/v1/auth/mfa/enable/", {"code": code}, format="json")
    assert enable.status_code == 200
    admin_user.refresh_from_db()
    assert admin_user.mfa_enabled is True
    api = APIClient()
    no_otp = api.post("/api/v1/auth/login/", {"email": admin_user.email, "password": PASSWORD}, format="json")
    assert no_otp.status_code == 401 and no_otp.data.get("mfa_required") is True
    with_otp = api.post("/api/v1/auth/login/", {"email": admin_user.email, "password": PASSWORD, "otp": totp_now(secret)}, format="json")
    assert with_otp.status_code == 200
