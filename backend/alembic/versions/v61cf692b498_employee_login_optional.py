"""Allow payroll-only employees without login accounts."""
from alembic import op
import sqlalchemy as sa

revision = "v61cf692b498"
down_revision = "u60cf692b498"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("employees", sa.Column("login_enabled", sa.Boolean(), nullable=False, server_default=sa.true()))


def downgrade():
    op.drop_column("employees", "login_enabled")
