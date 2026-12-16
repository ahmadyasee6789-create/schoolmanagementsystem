"""Add employee profile and account lifecycle fields."""
from alembic import op
import sqlalchemy as sa

revision = "u60cf692b498"
down_revision = "t59be581a387"
branch_labels = None
depends_on = None


def upgrade():
    roles = op.create_table("employee_roles", sa.Column("name", sa.String(20), primary_key=True))
    op.bulk_insert(roles, [{"name": name} for name in ("admin", "manager", "accountant", "teacher")])
    op.add_column("employees", sa.Column("government_id", sa.String(40)))
    op.add_column("employees", sa.Column("address", sa.String(500)))
    op.add_column("employees", sa.Column("profile_photo", sa.Text()))
    for field in ("created_at", "updated_at"):
        op.add_column("employees", sa.Column(field, sa.DateTime(), nullable=False, server_default=sa.func.now()))
    op.add_column("users", sa.Column("last_login", sa.DateTime()))
    op.add_column("users", sa.Column("must_change_password", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("users", sa.Column("credential_version", sa.Integer(), nullable=False, server_default="0"))


def downgrade():
    for field in ("credential_version", "must_change_password", "last_login"):
        op.drop_column("users", field)
    for field in ("updated_at", "created_at", "profile_photo", "address", "government_id"):
        op.drop_column("employees", field)
    op.drop_table("employee_roles")
