"""Preserve intake retries and successive emergency signals.

Revision ID: 0002
Revises: 0001
"""
from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

NAMING = {"uq": "uq_%(table_name)s_%(column_0_name)s"}


def upgrade():
    op.add_column("visits", sa.Column("creation_key", sa.String(36)))
    op.add_column("visits", sa.Column("creation_digest", sa.String(64)))
    op.create_index("ux_visits_creation_key", "visits", ["creation_key"], unique=True)
    existing_unique = (
        "emergency_alerts_intake_id_key" if op.get_bind().dialect.name == "postgresql" else "uq_emergency_alerts_intake_id"
    )
    with op.batch_alter_table("emergency_alerts", naming_convention=NAMING) as batch:
        batch.drop_constraint(existing_unique, type_="unique")
        batch.create_index("ix_emergency_alerts_intake_id", ["intake_id"])


def downgrade():
    with op.batch_alter_table("emergency_alerts", naming_convention=NAMING) as batch:
        batch.drop_index("ix_emergency_alerts_intake_id")
        batch.create_unique_constraint("uq_emergency_alerts_intake_id", ["intake_id"])
    op.drop_index("ux_visits_creation_key", table_name="visits")
    op.drop_column("visits", "creation_digest")
    op.drop_column("visits", "creation_key")
