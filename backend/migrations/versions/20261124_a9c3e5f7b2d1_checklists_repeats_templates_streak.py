"""checklists, repeating stickers, sticker templates, clean-days streak

Revision ID: a9c3e5f7b2d1
Revises: f5b1c8d2e4a7
Create Date: 2026-11-24
"""

import sqlalchemy as sa
from alembic import op

from app.models import UTCDateTime

revision = "a9c3e5f7b2d1"
down_revision = "f5b1c8d2e4a7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "recurrences",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("owner_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("urgent", sa.Boolean(), nullable=False),
        sa.Column("important", sa.Boolean(), nullable=False),
        sa.Column("personal", sa.Boolean(), nullable=False),
        sa.Column("recipient_ids", sa.JSON(), nullable=False),
        sa.Column("checklist", sa.JSON(), nullable=False),
        sa.Column("deadline_days", sa.Integer(), nullable=True),
        sa.Column("freq", sa.String(length=10), nullable=False),
        sa.Column("every", sa.Integer(), nullable=False),
        sa.Column("weekdays", sa.String(length=7), nullable=False),
        sa.Column("monthday", sa.Integer(), nullable=True),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("next_date", sa.Date(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("error", sa.String(length=64), nullable=True),
        sa.Column("last_sticker_id", sa.Integer(), nullable=True),
        sa.Column("created_at", UTCDateTime(), nullable=False),
    )
    op.create_index("ix_recurrences_owner_id", "recurrences", ["owner_id"])
    op.create_index("ix_recurrences_next_date", "recurrences", ["next_date"])
    with op.batch_alter_table("recurrences") as b:
        b.create_foreign_key("fk_recurrences_last_sticker_id_stickers", "stickers", ["last_sticker_id"], ["id"], ondelete="SET NULL")

    with op.batch_alter_table("stickers") as b:
        b.add_column(sa.Column("recurrence_id", sa.Integer(), nullable=True))
        b.create_foreign_key("fk_stickers_recurrence_id_recurrences", "recurrences", ["recurrence_id"], ["id"], ondelete="SET NULL")
        b.create_index("ix_stickers_recurrence_id", ["recurrence_id"])

    op.create_table(
        "checklist_items",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("sticker_id", sa.Integer(), sa.ForeignKey("stickers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("text", sa.String(length=300), nullable=False),
        sa.Column("done", sa.Boolean(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("done_at", UTCDateTime(), nullable=True),
        sa.Column("done_by_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
    )
    op.create_index("ix_checklist_items_sticker_id", "checklist_items", ["sticker_id"])

    op.create_table(
        "sticker_templates",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("owner_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("urgent", sa.Boolean(), nullable=False),
        sa.Column("important", sa.Boolean(), nullable=False),
        sa.Column("personal", sa.Boolean(), nullable=False),
        sa.Column("recipient_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("checklist", sa.JSON(), nullable=False),
        sa.Column("deadline_days", sa.Integer(), nullable=True),
        sa.Column("created_at", UTCDateTime(), nullable=False),
    )
    op.create_index("ix_sticker_templates_owner_id", "sticker_templates", ["owner_id"])

    with op.batch_alter_table("users") as b:
        b.add_column(sa.Column("streak_count", sa.Integer(), nullable=False, server_default="0"))
        b.add_column(sa.Column("streak_best", sa.Integer(), nullable=False, server_default="0"))
        b.add_column(sa.Column("streak_last", sa.Date(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("users") as b:
        b.drop_column("streak_last")
        b.drop_column("streak_best")
        b.drop_column("streak_count")
    op.drop_index("ix_sticker_templates_owner_id", table_name="sticker_templates")
    op.drop_table("sticker_templates")
    op.drop_index("ix_checklist_items_sticker_id", table_name="checklist_items")
    op.drop_table("checklist_items")
    with op.batch_alter_table("stickers") as b:
        b.drop_index("ix_stickers_recurrence_id")
        b.drop_constraint("fk_stickers_recurrence_id_recurrences", type_="foreignkey")
        b.drop_column("recurrence_id")
    op.drop_index("ix_recurrences_next_date", table_name="recurrences")
    op.drop_index("ix_recurrences_owner_id", table_name="recurrences")
    op.drop_table("recurrences")
