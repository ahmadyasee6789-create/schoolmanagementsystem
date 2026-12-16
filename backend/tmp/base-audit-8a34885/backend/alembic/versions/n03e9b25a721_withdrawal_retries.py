"""Allow another withdrawal after reversal while preserving every event."""
from alembic import op
import sqlalchemy as sa

revision = "n03e9b25a721"
down_revision = "m92c8a14f610"
branch_labels = None
depends_on = None


def upgrade():
    op.drop_constraint("uq_withdrawal_enrollment", "student_withdrawals", type_="unique")
    op.create_index("uq_withdrawal_active_enrollment", "student_withdrawals",
                    ["enrollment_id"], unique=True, postgresql_where=sa.text("status = 'withdrawn'"))
    # Match the existing backend-only financial and examination tables.
    for table in ("student_withdrawals", "student_withdrawal_clearances", "student_withdrawal_audit"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON TABLE {table} FROM PUBLIC")
        op.execute(f"REVOKE ALL ON SEQUENCE {table}_id_seq FROM PUBLIC")
        op.execute(f"""DO $access$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='anon') THEN
                REVOKE ALL ON TABLE {table} FROM anon;
                REVOKE ALL ON SEQUENCE {table}_id_seq FROM anon;
            END IF;
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN
                REVOKE ALL ON TABLE {table} FROM authenticated;
                REVOKE ALL ON SEQUENCE {table}_id_seq FROM authenticated;
            END IF;
        END $access$""")


def downgrade():
    # PostgreSQL rejects this restoration if repeated withdrawals exist.
    # That failure preserves the records for explicit operator review.
    op.create_unique_constraint("uq_withdrawal_enrollment", "student_withdrawals", ["enrollment_id"])
    op.drop_index("uq_withdrawal_active_enrollment", table_name="student_withdrawals")
