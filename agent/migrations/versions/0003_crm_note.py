"""crm_sync.note and next_try_at, and the table of notes to the managers that Telegram has not taken yet

Revision ID: 0003
Revises: 0002
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("crm_sync", sa.Column("note", sa.String(40)))
    op.add_column("crm_sync", sa.Column("next_try_at", sa.DateTime()))
    op.create_table(
        "manager_note",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("working_hours", sa.Boolean(), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("next_try_at", sa.DateTime(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("manager_note")
    op.drop_column("crm_sync", "next_try_at")
    op.drop_column("crm_sync", "note")
