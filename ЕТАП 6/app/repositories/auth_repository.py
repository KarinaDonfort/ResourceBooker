from datetime import datetime

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.models.entities import RefreshToken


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
