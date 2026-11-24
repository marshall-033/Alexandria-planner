"""profile photos

Revision ID: b4d7e1a9c3f2
Revises: a9c3e5f7b2d1
Create Date: 2026-11-24
"""

import sqlalchemy as sa
from alembic import op

revision = "b4d7e1a9c3f2"
down_revision = "a9c3e5f7b2d1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("avatar_rev", sa.Integer(), nullable=True))
    op.create_table(
        "user_avatars",
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("mime", sa.String(length=16), nullable=False),
        sa.Column("data", sa.LargeBinary(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("user_avatars")
    op.drop_column("users", "avatar_rev")
