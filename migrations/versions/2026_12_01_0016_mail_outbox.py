"""Add the transactional mail outbox."""

import sqlalchemy as sa
from alembic import op

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "mail_deliveries",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("operation", sa.String(200), nullable=False, unique=True),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("refs", sa.JSON(), nullable=False),
        sa.Column("review_id", sa.String(36)),
        sa.Column("group_id", sa.String(36)),
        sa.Column("state", sa.String(16), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("due", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_mail_due", "mail_deliveries", ["state", "due"])
    op.create_index("ix_mail_deliveries_group_id", "mail_deliveries", ["group_id"])


def downgrade():
    connection = op.get_bind()
    if connection.dialect.name == "postgresql":
        connection.execute(sa.text("LOCK TABLE mail_deliveries IN ACCESS EXCLUSIVE MODE"))
    if connection.scalar(sa.text("SELECT 1 FROM mail_deliveries LIMIT 1")):
        raise RuntimeError(
            "The mail outbox contains delivery records. Use the paired restore procedure."
        )
    op.drop_table("mail_deliveries")
