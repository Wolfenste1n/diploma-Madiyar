"""crm_sync.fingerprint: what the CRM card looked like after the agent's last write

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("crm_sync", sa.Column("fingerprint", sa.String(64)))


def downgrade() -> None:
    op.drop_column("crm_sync", "fingerprint")
