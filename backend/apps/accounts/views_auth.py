from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import User
from apps.accounts.serializers import MeSerializer
from apps.accounts.totp import generate_secret, provisioning_uri, verify
from apps.audit import services as audit
from apps.core.utils import client_ip


def _tokens_for(user):
    refresh = RefreshToken.for_user(user)
    refresh["role"] = user.role
    return {"access": str(refresh.access_token), "refresh": str(refresh)}


class LoginThrottle(ScopedRateThrottle):
    scope = "login"


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([LoginThrottle])
def login_view(request):
    email = str(request.data.get("email", "")).strip().lower()
    password = request.data.get("password", "")
    otp = request.data.get("otp", "")
    if not email or not password:
        return Response({"detail": "Email et mot de passe requis."}, status=status.HTTP_400_BAD_REQUEST)
    user = User.objects.filter(email=email).first()
    if not user or not user.check_password(password):
        audit.log(None, "auth.login_failed", "user", email, {"reason": "bad_credentials"}, client_ip(request))
        return Response({"detail": "Identifiants invalides."}, status=status.HTTP_401_UNAUTHORIZED)
    if not user.is_active:
        return Response({"detail": "Ce compte est désactivé."}, status=status.HTTP_403_FORBIDDEN)
    if user.mfa_enabled:
        if not otp:
            return Response({"mfa_required": True, "detail": "Code d'authentification à deux facteurs requis."}, status=status.HTTP_401_UNAUTHORIZED)
        if not verify(user.mfa_secret, otp):
            audit.log(user, "auth.mfa_failed", "user", user.pk, {}, client_ip(request))
            return Response({"mfa_required": True, "detail": "Code MFA invalide."}, status=status.HTTP_401_UNAUTHORIZED)
    tokens = _tokens_for(user)
    audit.log(user, "auth.login", "user", user.pk, {}, client_ip(request))
    me = MeSerializer(user).data
    return Response({**tokens, "user": me})


@api_view(["POST"])
@permission_classes([AllowAny])
def refresh_view(request):
    token = request.data.get("refresh")
    if not token:
        return Response({"detail": "Jeton de rafraîchissement requis."}, status=status.HTTP_400_BAD_REQUEST)
    try:
        old = RefreshToken(token)
        user = User.objects.filter(pk=old["user_id"], is_active=True).first()
        if not user:
            return Response({"detail": "Compte introuvable ou désactivé."}, status=status.HTTP_401_UNAUTHORIZED)
        old.blacklist()
        return Response(_tokens_for(user))
    except TokenError:
        return Response({"detail": "Jeton invalide ou expiré."}, status=status.HTTP_401_UNAUTHORIZED)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def logout_view(request):
    token = request.data.get("refresh")
    if token:
        try:
            RefreshToken(token).blacklist()
        except TokenError:
            pass
    audit.log(request.user, "auth.logout", "user", request.user.pk, {}, client_ip(request))
    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([LoginThrottle])
def password_reset_request(request):
    email = str(request.data.get("email", "")).strip().lower()
    user = User.objects.filter(email=email, is_active=True).first()
    if user:
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        token = default_token_generator.make_token(user)
        link = f"{settings.FRONTEND_URL}/login?reset_uid={uid}&reset_token={token}"
        send_mail(
            "Réinitialisation de votre mot de passe",
            f"Bonjour,\n\nUtilisez ce lien pour définir un nouveau mot de passe (valide 24 h) :\n{link}\n\nSi vous n'êtes pas à l'origine de cette demande, ignorez ce message.",
            settings.DEFAULT_FROM_EMAIL,
            [user.email],
            fail_silently=True,
        )
        audit.log(None, "auth.password_reset_requested", "user", user.pk, {}, client_ip(request))
    # réponse générique pour ne pas divulguer l'existence du compte
    return Response({"detail": "Si un compte existe pour cet email, un lien a été envoyé."})


@api_view(["POST"])
@permission_classes([AllowAny])
def password_reset_confirm(request):
    uid = request.data.get("uid", "")
    token = request.data.get("token", "")
    new_password = request.data.get("password", "")
    try:
        user = User.objects.get(pk=force_str(urlsafe_base64_decode(uid)))
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        return Response({"detail": "Lien invalide."}, status=status.HTTP_400_BAD_REQUEST)
    if not default_token_generator.check_token(user, token):
        return Response({"detail": "Lien invalide ou expiré."}, status=status.HTTP_400_BAD_REQUEST)
    from django.contrib.auth.password_validation import validate_password
    from django.core.exceptions import ValidationError

    try:
        validate_password(new_password, user)
    except ValidationError as exc:
        return Response({"detail": " ".join(exc.messages)}, status=status.HTTP_400_BAD_REQUEST)
    user.set_password(new_password)
    user.save(update_fields=["password"])
    audit.log(user, "auth.password_reset", "user", user.pk, {}, client_ip(request))
    return Response({"detail": "Mot de passe mis à jour."})


@api_view(["GET", "PATCH"])
@permission_classes([IsAuthenticated])
def me_view(request):
    user = request.user
    if request.method == "PATCH":
        allowed = ["first_name", "last_name", "phone", "job_title"]
        for field in allowed:
            if field in request.data:
                setattr(user, field, str(request.data.get(field) or "").strip())
        user.save(update_fields=allowed)
    return Response(MeSerializer(user).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def change_password(request):
    user = request.user
    current = request.data.get("current_password", "")
    new = request.data.get("new_password", "")
    if not user.check_password(current):
        return Response({"detail": "Mot de passe actuel incorrect."}, status=status.HTTP_400_BAD_REQUEST)
    from django.contrib.auth.password_validation import validate_password
    from django.core.exceptions import ValidationError

    try:
        validate_password(new, user)
    except ValidationError as exc:
        return Response({"detail": " ".join(exc.messages)}, status=status.HTTP_400_BAD_REQUEST)
    user.set_password(new)
    user.save(update_fields=["password"])
    audit.log(user, "auth.password_changed", "user", user.pk, {}, client_ip(request))
    return Response({"detail": "Mot de passe modifié."})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def mfa_setup(request):
    user = request.user
    if user.mfa_enabled:
        return Response({"detail": "MFA déjà activée."}, status=status.HTTP_400_BAD_REQUEST)
    secret = generate_secret()
    user.mfa_secret = secret
    user.save(update_fields=["mfa_secret"])
    return Response({"secret": secret, "otpauth_uri": provisioning_uri(secret, user.email)})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def mfa_enable(request):
    user = request.user
    code = request.data.get("code", "")
    if not user.mfa_secret or not verify(user.mfa_secret, code):
        return Response({"detail": "Code invalide."}, status=status.HTTP_400_BAD_REQUEST)
    user.mfa_enabled = True
    user.save(update_fields=["mfa_enabled"])
    audit.log(user, "auth.mfa_enabled", "user", user.pk, {}, client_ip(request))
    return Response({"detail": "MFA activée.", "mfa_enabled": True})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def mfa_disable(request):
    user = request.user
    code = request.data.get("code", "")
    password = request.data.get("password", "")
    if not user.check_password(password) or (user.mfa_enabled and not verify(user.mfa_secret, code)):
        return Response({"detail": "Mot de passe ou code invalide."}, status=status.HTTP_400_BAD_REQUEST)
    user.mfa_enabled = False
    user.mfa_secret = ""
    user.save(update_fields=["mfa_enabled", "mfa_secret"])
    audit.log(user, "auth.mfa_disabled", "user", user.pk, {}, client_ip(request))
    return Response({"detail": "MFA désactivée.", "mfa_enabled": False})
