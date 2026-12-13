"""0.4: other systems and mail as senders, LDAP sign-in, weekly review, delegate reminders, sticker source

Revision ID: c7e2f4a1b8d3
Revises: b4d7e1a9c3f2
Create Date: 2026-12-14
"""

import sqlalchemy as sa
from alembic import op

from app.models import UTCDateTime

revision = "c7e2f4a1b8d3"
down_revision = "b4d7e1a9c3f2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("is_bot", sa.Boolean(), server_default=sa.false(), nullable=False))
    op.add_column("users", sa.Column("auth_source", sa.String(length=8), server_default="local", nullable=False))
    op.add_column("users", sa.Column("review_at", sa.Date(), nullable=True))
    op.add_column("stickers", sa.Column("source", sa.String(length=40), nullable=True))
    op.add_column("stickers", sa.Column("nudged_at", UTCDateTime(), nullable=True))
    op.create_table(
        "hooks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=60), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False, unique=True),
        sa.Column("bot_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("urgent", sa.Boolean(), nullable=False),
        sa.Column("important", sa.Boolean(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.Column("last_used_at", UTCDateTime(), nullable=True),
        sa.Column("count", sa.Integer(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("hooks")
    op.drop_column("stickers", "nudged_at")
    op.drop_column("stickers", "source")
    op.drop_column("users", "review_at")
    op.drop_column("users", "auth_source")
    op.drop_column("users", "is_bot")
