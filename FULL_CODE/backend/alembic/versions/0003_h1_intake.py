"""Add official intake fields and department names while retaining historical references."""

from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    from backend.app.services.assessments.catalog import DEPARTMENTS

    op.add_column("intakes", sa.Column("age_months", sa.Integer()))
    op.add_column("intakes", sa.Column("pregnant", sa.String(10)))
    op.add_column("intakes", sa.Column("arrival_mode", sa.String(30)))
    conn = op.get_bind()
    existing = set(conn.execute(sa.text("SELECT name FROM departments")).scalars())
    for name in DEPARTMENTS:
        if name not in existing:
            conn.execute(
                sa.text("INSERT INTO departments (name) VALUES (:name)"), {"name": name}
            )


def downgrade():
    for key in ("arrival_mode", "pregnant", "age_months"):
        op.drop_column("intakes", key)
