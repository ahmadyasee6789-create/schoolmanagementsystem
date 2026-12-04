"""Add tenant-scoped student withdrawal, clearance and audit records."""
from alembic import op
import sqlalchemy as sa

revision = "m92c8a14f610"
down_revision = "l86d25f4a310"
branch_labels = None
depends_on = None


def upgrade():
    if op.get_bind().dialect.name != "postgresql" or op.get_context().as_sql:
        raise RuntimeError("Requires a reviewed online PostgreSQL migration")
    op.create_unique_constraint("uq_enrollment_id_student", "student_enrollments", ["id", "student_id"])
    op.create_table(
        "student_withdrawals",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("organization_id", sa.Integer(), nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("enrollment_id", sa.Integer(), nullable=False),
        sa.Column("withdrawal_date", sa.Date(), nullable=False),
        sa.Column("last_attendance_date", sa.Date(), nullable=True),
        sa.Column("reason", sa.String(100), nullable=False),
        sa.Column("destination_school", sa.String(255), nullable=True),
        sa.Column("remarks", sa.Text(), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="withdrawn"),
        sa.Column("approved_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("reversed_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("reversed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reversal_reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("enrollment_id", name="uq_withdrawal_enrollment"),
        sa.ForeignKeyConstraint(["student_id", "organization_id"], ["students.id", "students.organization_id"], name="fk_withdrawal_student_org", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["enrollment_id", "student_id"], ["student_enrollments.id", "student_enrollments.student_id"], name="fk_withdrawal_enrollment_student", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], name="fk_withdrawal_org", ondelete="RESTRICT"),
        sa.CheckConstraint("status IN ('withdrawn', 'reversed')", name="ck_withdrawal_status"),
    )
    op.create_index("ix_student_withdrawals_org", "student_withdrawals", ["organization_id"])
    op.create_index("ix_student_withdrawals_org_date", "student_withdrawals", ["organization_id", "withdrawal_date"])
    op.create_table(
        "student_withdrawal_clearances",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("withdrawal_id", sa.Integer(), sa.ForeignKey("student_withdrawals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("fee_cleared", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("library_cleared", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("documents_cleared", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("administrative_remarks", sa.Text(), nullable=True),
        sa.Column("checked_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("withdrawal_id", name="uq_withdrawal_clearance"),
    )
    op.create_table(
        "student_withdrawal_audit",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("withdrawal_id", sa.Integer(), sa.ForeignKey("student_withdrawals.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("actor_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("action", sa.String(40), nullable=False),
        sa.Column("details", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_student_withdrawal_audit_withdrawal_id", "student_withdrawal_audit", ["withdrawal_id"])
    op.create_index("ix_student_withdrawal_audit_organization_id", "student_withdrawal_audit", ["organization_id"])


def downgrade():
    if op.get_bind().dialect.name != "postgresql" or op.get_context().as_sql:
        raise RuntimeError("Requires a reviewed online PostgreSQL migration")
    if op.get_bind().execute(sa.text("SELECT EXISTS (SELECT 1 FROM student_withdrawals)")).scalar():
        raise RuntimeError("Downgrade would discard withdrawal history; use a reviewed recovery procedure")
    op.drop_table("student_withdrawal_audit")
    op.drop_table("student_withdrawal_clearances")
    op.drop_table("student_withdrawals")
    op.drop_constraint("uq_enrollment_id_student", "student_enrollments", type_="unique")
