"""Reserve a certificate operation once, including across worker restarts."""

import sqlalchemy as sa
from alembic import op

revision = "0017"
down_revision = "0016"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("admin_audit_log", sa.Column("operation_key", sa.String(64)))
    op.create_index(
        "ix_admin_audit_log_operation_key", "admin_audit_log", ["operation_key"], unique=True
    )


def downgrade():
    db = op.get_bind()
    if db.dialect.name == "postgresql":
        db.execute(sa.text("LOCK TABLE admin_audit_log IN ACCESS EXCLUSIVE MODE"))
    if db.scalar(sa.text("SELECT 1 FROM admin_audit_log WHERE operation_key IS NOT NULL LIMIT 1")):
        raise RuntimeError("Certificate reservations exist. Use the paired restore procedure.")
    op.drop_index("ix_admin_audit_log_operation_key", table_name="admin_audit_log")
    op.drop_column("admin_audit_log", "operation_key")
