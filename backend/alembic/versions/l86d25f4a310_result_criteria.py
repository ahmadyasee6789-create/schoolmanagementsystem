"""Tenant configurable examination result criteria and compulsory subjects."""
from alembic import op
import sqlalchemy as sa

revision = "l86d25f4a310"
down_revision = "k75d14e6f308"
branch_labels = None
depends_on = None


def upgrade():
    if op.get_bind().dialect.name != "postgresql" or op.get_context().as_sql:
        raise RuntimeError("Requires a reviewed online PostgreSQL migration")
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.add_column("subjects", sa.Column("code", sa.String(length=50), nullable=True))
    op.add_column("subjects", sa.Column("is_compulsory", sa.Boolean(), server_default=sa.false(), nullable=False))
    op.create_table(
        "result_criteria",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("tenant_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("pass_percentage", sa.Numeric(5, 2), nullable=False, server_default="50"),
        sa.Column("promotion_percentage", sa.Numeric(5, 2), nullable=True, server_default="50"),
        sa.Column("allowed_failed_subjects", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("require_compulsory_subjects_pass", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("tenant_id", name="uq_result_criteria_tenant"),
        sa.CheckConstraint("pass_percentage >= 0 AND pass_percentage <= 100", name="ck_result_criteria_pass_pct"),
        sa.CheckConstraint("promotion_percentage IS NULL OR (promotion_percentage >= 0 AND promotion_percentage <= 100)", name="ck_result_criteria_promotion_pct"),
        sa.CheckConstraint("allowed_failed_subjects >= 0", name="ck_result_criteria_failed_subjects"),
    )
    op.execute("""
        INSERT INTO result_criteria (tenant_id, pass_percentage, promotion_percentage,
            allowed_failed_subjects, require_compulsory_subjects_pass)
        SELECT id, 50, 50, 0, TRUE FROM organizations
        ON CONFLICT (tenant_id) DO NOTHING
    """)


def downgrade():
    if op.get_bind().dialect.name != "postgresql" or op.get_context().as_sql:
        raise RuntimeError("Requires a reviewed online PostgreSQL migration")
    op.drop_table("result_criteria")
    op.drop_column("subjects", "is_compulsory")
    op.drop_column("subjects", "code")
