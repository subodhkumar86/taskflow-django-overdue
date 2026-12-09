import hashlib
from dataclasses import dataclass
from typing import Optional, Tuple

from django.conf import settings
from django.utils import timezone
from rest_framework import authentication, exceptions

from .models import AppUser, PersonalAccessToken


@dataclass
class SystemActor:
    id: int = 0
    name: str = "System Service"
    email: str = "system@taskflow.local"
    role: str = AppUser.ROLE_ADMIN

    @property
    def is_authenticated(self) -> bool:
        return True

    @property
    def is_admin(self) -> bool:
        return self.role == AppUser.ROLE_ADMIN


class ServiceOrSanctumAuthentication(authentication.BaseAuthentication):
    """
    Authenticates requests via either:
    1. Internal Laravel-to-Django service key (`X-Service-Key` + optional `X-Actor-Id`), OR
    2. Laravel Sanctum Bearer token (`Authorization: Bearer <id>|<plain_token>`) verified
       directly against the shared `personal_access_tokens` MySQL table.
    """

    def authenticate_header(self, request) -> str:
        return "Bearer"

    def authenticate(self, request) -> Optional[Tuple[object, str]]:
        service_key = request.headers.get("X-Service-Key")
        if service_key:
            return self._authenticate_internal_service(request, service_key)

        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            raw_token = auth_header[7:].strip()
            return self._authenticate_sanctum_token(raw_token)

        return None

    def _authenticate_internal_service(self, request, service_key: str) -> Tuple[object, str]:
        expected_key = getattr(settings, "INTERNAL_SERVICE_KEY", "")
        if not expected_key or service_key != expected_key:
            raise exceptions.AuthenticationFailed("Invalid internal service key.")

        actor_id = request.headers.get("X-Actor-Id")
        if actor_id:
            try:
                actor = AppUser.objects.get(pk=int(actor_id))
                return (actor, "internal-service")
            except (ValueError, AppUser.DoesNotExist):
                raise exceptions.AuthenticationFailed("Unknown actor referenced in X-Actor-Id.")

        return (SystemActor(), "internal-service")

    def _authenticate_sanctum_token(self, raw_token: str) -> Tuple[AppUser, str]:
        if not raw_token:
            raise exceptions.AuthenticationFailed("Empty Bearer token.")

        token_id = None
        plain_secret = raw_token

        if "|" in raw_token:
            parts = raw_token.split("|", 1)
            try:
                token_id = int(parts[0])
            except ValueError:
                raise exceptions.AuthenticationFailed("Malformed Sanctum token.")
            plain_secret = parts[1]

        hashed = hashlib.sha256(plain_secret.encode("utf-8")).hexdigest()

        query = PersonalAccessToken.objects.filter(token=hashed)
        if token_id is not None:
            query = query.filter(pk=token_id)

        token_record = query.first()
        if not token_record:
            raise exceptions.AuthenticationFailed("Invalid or expired Bearer token.")

        if token_record.expires_at and token_record.expires_at < timezone.now():
            raise exceptions.AuthenticationFailed("Bearer token has expired.")

        try:
            user = AppUser.objects.get(pk=token_record.tokenable_id)
        except AppUser.DoesNotExist:
            raise exceptions.AuthenticationFailed("Token owner not found.")

        return (user, "sanctum-bearer")
