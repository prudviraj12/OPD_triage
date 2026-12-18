"""Smart intake: patient date of birth, emergency requests, field provenance and device readings.

Additive and reversible. Existing rows are untouched: date_of_birth is nullable and
identity_status defaults to 'registered'.

Revision ID: 0004
Revises: 0003
"""
from alembic import op
import sqlalchemy as sa

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade():
    # Plain ADD COLUMN (no table rebuild): visits reference patients, and SQLite rebuilds of a
    # referenced table are unsafe with foreign keys enabled. merged_into_id is enforced in the ORM.
    op.add_column("patients", sa.Column("date_of_birth", sa.Date()))
    op.add_column("patients", sa.Column("identity_status", sa.String(20), nullable=False, server_default="registered"))
    op.add_column("patients", sa.Column("merged_into_id", sa.Integer()))
    if op.get_bind().dialect.name == "postgresql":
        op.create_foreign_key("fk_patients_merged_into_id", "patients", "patients", ["merged_into_id"], ["id"])

    op.create_table(
        "emergency_requests",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("reference", sa.String(16), nullable=False, unique=True),
        sa.Column("source", sa.String(20), nullable=False),
        sa.Column("open_key", sa.String(64)),
        sa.Column("request_key", sa.String(36), unique=True),
        sa.Column("requester_key", sa.String(64)),
        sa.Column("conditions", sa.JSON(), nullable=False),
        sa.Column("location", sa.String(120), nullable=False),
        sa.Column("repeat_count", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("last_pressed_at", sa.DateTime(), nullable=False),
        sa.Column("first_seen_at", sa.DateTime()),
        sa.Column("acknowledged_at", sa.DateTime()),
        sa.Column("acknowledged_by", sa.Integer(), sa.ForeignKey("users.id")),
        sa.Column("visit_id", sa.Integer(), sa.ForeignKey("visits.id")),
        sa.Column("resolved_at", sa.DateTime()),
        sa.Column("resolution", sa.String(30)),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id")),
    )
    op.create_index("ux_emergency_requests_open_key", "emergency_requests", ["open_key"], unique=True)
    op.create_index("ix_emergency_requests_state", "emergency_requests", ["acknowledged_at", "created_at"])
    op.create_index("ix_emergency_requests_created_at", "emergency_requests", ["created_at"])
    op.create_index("ix_emergency_requests_visit_id", "emergency_requests", ["visit_id"])
    op.create_index("ix_emergency_requests_requester_key", "emergency_requests", ["requester_key"])

    op.create_table(
        "intake_field_sources",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("intake_id", sa.Integer(), sa.ForeignKey("intakes.id"), nullable=False),
        sa.Column("field", sa.String(40), nullable=False),
        sa.Column("source", sa.String(20), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("confidence", sa.Float()),
        sa.Column("verified_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_intake_field_sources_intake_id", "intake_field_sources", ["intake_id"])

    op.create_table(
        "device_readings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("device_id", sa.String(64), nullable=False),
        sa.Column("device_type", sa.String(30), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("value", sa.Float(), nullable=False),
        sa.Column("unit", sa.String(12), nullable=False),
        sa.Column("raw_value", sa.Float(), nullable=False),
        sa.Column("raw_unit", sa.String(12), nullable=False),
        sa.Column("measured_at", sa.DateTime(), nullable=False),
        sa.Column("received_at", sa.DateTime(), nullable=False),
        sa.Column("synthetic", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(12), nullable=False),
        sa.Column("reviewed_by", sa.Integer(), sa.ForeignKey("users.id")),
        sa.Column("reviewed_at", sa.DateTime()),
        sa.Column("submitted_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
    )
    op.create_index("ix_device_readings_device_id", "device_readings", ["device_id"])
    op.create_index("ix_device_readings_received_at", "device_readings", ["received_at"])


def downgrade():
    op.drop_index("ix_device_readings_received_at", table_name="device_readings")
    op.drop_index("ix_device_readings_device_id", table_name="device_readings")
    op.drop_table("device_readings")
    op.drop_index("ix_intake_field_sources_intake_id", table_name="intake_field_sources")
    op.drop_table("intake_field_sources")
    for name in ("ix_emergency_requests_requester_key", "ix_emergency_requests_visit_id", "ix_emergency_requests_created_at",
                 "ix_emergency_requests_state", "ux_emergency_requests_open_key"):
        op.drop_index(name, table_name="emergency_requests")
    op.drop_table("emergency_requests")
    if op.get_bind().dialect.name == "postgresql":
        op.drop_constraint("fk_patients_merged_into_id", "patients", type_="foreignkey")
    for key in ("merged_into_id", "identity_status", "date_of_birth"):
        op.drop_column("patients", key)
