"""Add a composite index for filtered booking history queries.

Revision ID: 20261211_0002
Revises: 20261211_0001
"""

from typing import Sequence, Union

from alembic import op

revision: str = "20261211_0002"
down_revision: Union[str, None] = "20261211_0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index(
        "ix_bookings_resource_status_start_at",
        "bookings",
        ["resource_id", "status", "start_at", "id"],
    )


def downgrade() -> None:
    op.drop_index("ix_bookings_resource_status_start_at", table_name="bookings")
