from django.urls import path

from apps.accounts import views_auth as v

urlpatterns = [
    path("login/", v.login_view, name="auth-login"),
    path("refresh/", v.refresh_view, name="auth-refresh"),
    path("logout/", v.logout_view, name="auth-logout"),
    path("password-reset/", v.password_reset_request, name="auth-password-reset"),
    path("password-reset/confirm/", v.password_reset_confirm, name="auth-password-reset-confirm"),
    path("me/", v.me_view, name="auth-me"),
    path("change-password/", v.change_password, name="auth-change-password"),
    path("mfa/setup/", v.mfa_setup, name="auth-mfa-setup"),
    path("mfa/enable/", v.mfa_enable, name="auth-mfa-enable"),
    path("mfa/disable/", v.mfa_disable, name="auth-mfa-disable"),
]
