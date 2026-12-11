"""Attribute legacy fee receipts to a disabled system user."""
from alembic import op
import sqlalchemy as sa

revision = "t59be581a387"
down_revision = "s48ad470f276"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    # Fail on a pre-existing account rather than assigning unknown users' receipts to it.
    email = "legacy-fee-receiver@system.invalid"
    if bind.execute(sa.text("SELECT 1 FROM users WHERE email = :email"), {"email": email}).first():
        raise RuntimeError("Reserved legacy fee receiver email already exists")
    receiver = bind.execute(sa.text("INSERT INTO users (full_name, email, hashed_password, is_active, is_superadmin, created_at) VALUES ('Legacy fee receiver', :email, NULL, false, false, CURRENT_TIMESTAMP) RETURNING id"), {"email": email}).scalar_one()
    bind.execute(sa.text("UPDATE fee_transactions SET created_by = :receiver WHERE created_by IS NULL"), {"receiver": receiver})
    op.alter_column("fee_transactions", "created_by", existing_type=sa.Integer(), nullable=False)


def downgrade():
    # Preserve attributed records and the disabled account on downgrade.
    op.alter_column("fee_transactions", "created_by", existing_type=sa.Integer(), nullable=True)
