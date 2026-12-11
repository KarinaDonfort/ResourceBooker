from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
from jwt.exceptions import PyJWTError
from pwdlib import PasswordHash
from sqlalchemy.orm import Session

from app.config import settings
from app.errors import ApiError
from app.models.entities import RefreshToken, User
from app.repositories.auth_repository import AuthRepository
from app.repositories.user_repository import UserRepository
from app.schemas.auth import LoginRequest, RegisterRequest, TokenPair

password_hash = PasswordHash.recommended()
ALGORITHM = "HS256"


class AuthService:
    def __init__(
        self,
        db: Session,
        users: UserRepository,
        refresh_tokens: AuthRepository,
    ) -> None:
        self.db = db
        self.users = users
        self.refresh_tokens = refresh_tokens

    def register(self, data: RegisterRequest) -> User:
        if self.users.get_by_email(str(data.email)) is not None:
            raise ApiError(409, "Conflict", "A user with this email already exists")
        user = User(
            email=str(data.email),
            full_name=data.full_name,
            role="client",
            password_hash=password_hash.hash(data.password.get_secret_value()),
        )
        return self.users.add(user)

    def login(self, data: LoginRequest) -> TokenPair:
        user = self.users.get_by_email(str(data.email))
        if (
            user is None
            or user.password_hash is None
            or not password_hash.verify(
                data.password.get_secret_value(),
                user.password_hash,
            )
        ):
            raise ApiError(401, "Unauthorized", "Invalid email or password")
        return self._issue_token_pair(user)

    def refresh(self, token: str) -> TokenPair:
        claims = self._decode(token, expected_type="refresh")
        user = self.get_token_user(claims)
        now = self._now()
        replacement = self._build_refresh_token(user.id, now)
        if not self.refresh_tokens.rotate_refresh_token(
            old_jti=str(claims["jti"]),
            user_id=user.id,
            now=now,
            replacement=replacement,
        ):
            raise ApiError(401, "Unauthorized", "Refresh token was revoked or expired")
        return self._build_pair(user, replacement, access_now=now)

    def logout(self, token: str) -> None:
        claims = self._decode(token, expected_type="refresh")
        user = self.get_token_user(claims)
        revoked = self.refresh_tokens.revoke_refresh_token(
            jti=str(claims["jti"]),
            user_id=user.id,
            now=self._now(),
        )
        if not revoked:
            raise ApiError(401, "Unauthorized", "Refresh token is already revoked")

    def decode_access_token(self, token: str) -> dict[str, object]:
        return self._decode(token, expected_type="access")

    def get_token_user(self, claims: dict[str, object]) -> User:
        return self._get_token_user(claims)

    def _issue_token_pair(self, user: User) -> TokenPair:
        now = self._now()
        refresh_token = self._build_refresh_token(user.id, now)
        self.refresh_tokens.add_refresh_token(refresh_token)
        return self._build_pair(user, refresh_token, access_now=now)

    def _build_refresh_token(
        self,
        user_id: int,
        now: datetime,
    ) -> RefreshToken:
        jti = str(uuid4())
        expires_at = now + timedelta(days=settings.jwt_refresh_token_days)
        return RefreshToken(
            jti=jti,
            user_id=user_id,
            expires_at=expires_at,
            created_at=now,
        )

    def _build_pair(
        self,
        user: User,
        refresh_token: RefreshToken,
        *,
        access_now: datetime,
    ) -> TokenPair:
        access_expires_at = access_now + timedelta(
            minutes=settings.jwt_access_token_minutes
        )
        refresh_jwt = self._encode(
            user_id=user.id,
            token_type="refresh",
            jti=refresh_token.jti,
            issued_at=refresh_token.created_at,
            expires_at=refresh_token.expires_at,
        )
        access_jwt = self._encode(
            user_id=user.id,
            token_type="access",
            jti=str(uuid4()),
            issued_at=access_now,
            expires_at=access_expires_at,
        )
        return TokenPair(
            access_token=access_jwt,
            refresh_token=refresh_jwt,
            expires_in=settings.jwt_access_token_minutes * 60,
        )

    @staticmethod
    def _now() -> datetime:
        return datetime.now(UTC).replace(tzinfo=None)

    @staticmethod
    def _encode(
        *,
        user_id: int,
        token_type: str,
        jti: str,
        issued_at: datetime,
        expires_at: datetime,
    ) -> str:
        return jwt.encode(
            {
                "sub": str(user_id),
                "type": token_type,
                "jti": jti,
                "iat": issued_at,
                "exp": expires_at,
            },
            settings.jwt_secret_key,
            algorithm=ALGORITHM,
        )

    @staticmethod
    def _decode(token: str, *, expected_type: str) -> dict[str, object]:
        try:
            claims = jwt.decode(
                token,
                settings.jwt_secret_key,
                algorithms=[ALGORITHM],
                options={"require": ["exp", "iat", "sub", "type", "jti"]},
            )
        except PyJWTError as exc:
            raise ApiError(401, "Unauthorized", "Invalid or expired token") from exc
        if claims.get("type") != expected_type:
            raise ApiError(401, "Unauthorized", "Invalid token type")
        return claims

    def _get_token_user(self, claims: dict[str, object]) -> User:
        subject = claims.get("sub")
        if not isinstance(subject, str) or not subject.isdigit():
            raise ApiError(401, "Unauthorized", "Invalid token subject")
        user = self.users.get_by_id(int(subject))
        if user is None:
            raise ApiError(401, "Unauthorized", "Token user no longer exists")
        return user
