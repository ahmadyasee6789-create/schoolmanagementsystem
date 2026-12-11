"""Preserve payroll history, link employment, and protect unique periods."""
from alembic import op
import sqlalchemy as sa

revision = "o14fa036b832"
down_revision = "n03e9b25a721"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    # Keep the legacy writer from changing the rows between preflight and DDL.
    op.execute("LOCK TABLE staff_salaries, salary_payments IN SHARE ROW EXCLUSIVE MODE")
    duplicates = bind.execute(sa.text("SELECT employee_id, session_id, month, year, count(*) FROM salary_payments GROUP BY employee_id, session_id, month, year HAVING count(*) > 1 LIMIT 20")).all()
    if duplicates:
        raise RuntimeError(f"Duplicate payroll periods require manual financial review; no rows changed: {duplicates}")
    overlap = bind.execute(sa.text("SELECT a.id, b.id FROM staff_salaries a JOIN staff_salaries b ON a.employee_id=b.employee_id AND a.id<b.id AND a.effective_from<=COALESCE(b.effective_to, 'infinity'::date) AND b.effective_from<=COALESCE(a.effective_to, 'infinity'::date) LIMIT 20")).all()
    if overlap:
        raise RuntimeError(f"Overlapping salary structures require manual review: {overlap}")
    op.create_unique_constraint("uq_member_id_org", "organization_members", ["id", "organization_id"])
    op.add_column("employees", sa.Column("organization_member_id", sa.Integer(), nullable=True))
    op.create_unique_constraint("uq_employee_member", "employees", ["organization_member_id"])
    op.create_foreign_key("fk_employee_member_org", "employees", "organization_members", ["organization_member_id", "organization_id"], ["id", "organization_id"], ondelete="RESTRICT")
    op.create_check_constraint("ck_employee_link_has_org", "employees", "organization_member_id IS NULL OR organization_id IS NOT NULL")
    op.create_unique_constraint("uq_payroll_employee_period", "salary_payments", ["organization_id", "employee_id", "session_id", "month", "year"])
    op.add_column("salary_payments", sa.Column("payment_reference", sa.String(100), nullable=True))
    op.add_column("salary_payments", sa.Column("payment_notes", sa.String(2000), nullable=True))
    op.add_column("salary_payments", sa.Column("recorded_by", sa.Integer(), nullable=True))
    op.add_column("salary_payments", sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=True))
    op.create_foreign_key("fk_payroll_recorder", "salary_payments", "users", ["recorded_by"], ["id"], ondelete="RESTRICT")
    op.create_table("payroll_audit",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("payment_id", sa.Integer(), sa.ForeignKey("salary_payments.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("actor_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("action", sa.String(30), nullable=False),
        sa.Column("details", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    for table in ("employees", "staff_salaries", "salary_payments", "payroll_audit"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON TABLE {table} FROM PUBLIC")
        op.execute(f"REVOKE ALL ON SEQUENCE {table}_id_seq FROM PUBLIC")
        for role in ("anon", "authenticated"):
            op.execute(f"DO $access$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='{role}') THEN REVOKE ALL ON TABLE {table} FROM {role}; REVOKE ALL ON SEQUENCE {table}_id_seq FROM {role}; END IF; END $access$")


def downgrade():
    raise RuntimeError("Payroll audit history and member links must be preserved. Use a reviewed forward migration.")
