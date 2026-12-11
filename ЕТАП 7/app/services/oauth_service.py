import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode

import httpx

from app.config import settings
from app.errors import ApiError
from app.models.entities import User
from app.repositories.auth_repository import AuthRepository
from app.repositories.user_repository import UserRepository
from app.schemas.auth import TokenPair
from app.services.auth_service import AuthService

GOOGLE_AUTHORIZATION_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_ENDPOINT = "https://openidconnect.googleapis.com/v1/userinfo"


class OAuthService:
    def __init__(
        self,
        users: UserRepository,
        auth_repository: AuthRepository,
        auth_service: AuthService,
        http_client: httpx.AsyncClient,
    ) -> None:
        self.users = users
        self.auth_repository = auth_repository
        self.auth_service = auth_service
        self.http_client = http_client

    def start_google(self) -> str:
        client_id, _, redirect_uri = self._configuration()
        state = secrets.token_urlsafe(32)
        now = datetime.now(UTC).replace(tzinfo=None)
        self.auth_repository.create_oauth_state(
            self._hash_state(state),
            now + timedelta(minutes=10),
        )
        return (
            GOOGLE_AUTHORIZATION_ENDPOINT
            + "?"
            + urlencode(
                {
                    "client_id": client_id,
                    "redirect_uri": redirect_uri,
                    "response_type": "code",
                    "scope": "openid email profile",
                    "state": state,
                }
            )
        )

    async def finish_google(self, *, code: str, state: str) -> TokenPair:
        client_id, client_secret, redirect_uri = self._configuration()
        if not self.auth_repository.consume_oauth_state(
            self._hash_state(state),
            datetime.now(UTC).replace(tzinfo=None),
        ):
            raise ApiError(400, "Bad Request", "OAuth state is invalid or expired")

        try:
            token_response = await self.http_client.post(
                GOOGLE_TOKEN_ENDPOINT,
                data={
                    "code": code,
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "redirect_uri": redirect_uri,
                    "grant_type": "authorization_code",
                },
            )
            token_response.raise_for_status()
            token_data = token_response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise ApiError(502, "Bad Gateway", "Google token exchange failed") from exc

        access_token = (
            token_data.get("access_token") if isinstance(token_data, dict) else None
        )
        if not isinstance(access_token, str) or not access_token:
            raise ApiError(
                502,
                "Bad Gateway",
                "Google returned an invalid token response",
            )

        try:
            profile_response = await self.http_client.get(
                GOOGLE_USERINFO_ENDPOINT,
                headers={"Authorization": f"Bearer {access_token}"},
            )
            profile_response.raise_for_status()
            profile = profile_response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise ApiError(502, "Bad Gateway", "Google profile lookup failed") from exc

        if not isinstance(profile, dict):
            raise ApiError(502, "Bad Gateway", "Google returned an invalid profile")
        subject = profile.get("sub")
        email = profile.get("email")
        if (
            not isinstance(subject, str)
            or not subject
            or not isinstance(email, str)
            or not email
            or profile.get("email_verified") is not True
        ):
            raise ApiError(
                401,
                "Unauthorized",
                "Google account must provide a verified email address",
            )

        user = self.auth_repository.get_oauth_user("google", subject)
        if user is None:
            user = self.users.get_by_email(email.lower())
            if user is None:
                full_name = profile.get("name")
                user = self.users.add(
                    User(
                        email=email.lower(),
                        full_name=full_name if isinstance(full_name, str) else email,
                        role="client",
                        password_hash=None,
                    )
                )
            user = self.auth_repository.add_oauth_identity(user, "google", subject)

        return self.auth_service.issue_token_pair(user)

    @staticmethod
    def _hash_state(state: str) -> str:
        return hashlib.sha256(state.encode("utf-8")).hexdigest()

    @staticmethod
    def _configuration() -> tuple[str, str, str]:
        client_id = settings.google_oauth_client_id
        client_secret = settings.google_oauth_client_secret
        redirect_uri = settings.google_oauth_redirect_uri
        if not client_id or not client_secret or not redirect_uri:
            raise ApiError(
                503,
                "Service Unavailable",
                "Google OAuth is not configured",
            )
        return client_id, client_secret, redirect_uri
