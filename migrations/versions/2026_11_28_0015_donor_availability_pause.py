"""Keep explicit donor availability pauses separate from cooldown state."""
from alembic import op
import sqlalchemy as sa

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("donor_details", sa.Column("availability_paused", sa.Boolean(), nullable=False,
                                            server_default=sa.false()))


def downgrade() -> None:
    op.drop_column("donor_details", "availability_paused")
