from datetime import UTC, datetime

from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.models.entities import OAuthIdentity, OAuthState, RefreshToken, User


class AuthRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def add_refresh_token(self, token: RefreshToken) -> None:
        self.db.add(token)
        self.db.commit()

    def rotate_refresh_token(
        self,
        *,
        old_jti: str,
        user_id: int,
        now: datetime,
        replacement: RefreshToken,
    ) -> bool:
        result = self.db.execute(
            update(RefreshToken)
            .where(
                RefreshToken.jti == old_jti,
                RefreshToken.user_id == user_id,
                RefreshToken.revoked_at.is_(None),
                RefreshToken.expires_at > now,
            )
            .values(revoked_at=now)
        )
        if result.rowcount != 1:
            self.db.rollback()
            return False
        self.db.add(replacement)
        self.db.commit()
        return True

    def revoke_refresh_token(
        self,
        *,
        jti: str,
        user_id: int,
        now: datetime,
    ) -> bool:
        result = self.db.execute(
            update(RefreshToken)
            .where(
                RefreshToken.jti == jti,
                RefreshToken.user_id == user_id,
                RefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        self.db.commit()
        return result.rowcount == 1

    def create_oauth_state(self, state_hash: str, expires_at: datetime) -> None:
        self.db.execute(
            delete(OAuthState).where(
                (OAuthState.expires_at <= datetime.now(UTC).replace(tzinfo=None))
                | (OAuthState.consumed_at.is_not(None))
            )
        )
        self.db.add(OAuthState(state_hash=state_hash, expires_at=expires_at))
        self.db.commit()

    def consume_oauth_state(self, state_hash: str, now: datetime) -> bool:
        result = self.db.execute(
            update(OAuthState)
            .where(
                OAuthState.state_hash == state_hash,
                OAuthState.consumed_at.is_(None),
                OAuthState.expires_at > now,
            )
            .values(consumed_at=now)
        )
        self.db.commit()
        return result.rowcount == 1

    def get_oauth_user(self, provider: str, subject: str) -> User | None:
        return self.db.scalar(
            select(User)
            .join(OAuthIdentity)
            .where(
                OAuthIdentity.provider == provider,
                OAuthIdentity.subject == subject,
            )
        )

    def add_oauth_identity(self, user: User, provider: str, subject: str) -> User:
        self.db.add(OAuthIdentity(provider=provider, subject=subject, user_id=user.id))
        try:
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            existing = self.get_oauth_user(provider, subject)
            if existing is None:
                raise ApiError(
                    409,
                    "Conflict",
                    "OAuth identity is already linked to another account",
                ) from exc
            return existing
        return user
