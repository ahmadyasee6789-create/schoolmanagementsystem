"""Add smart timetable rules, holidays and subject priority."""

from alembic import op
import sqlalchemy as sa

revision = "q26fb258d054"
down_revision = "p15fa147c943"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("subjects", sa.Column("timetable_priority", sa.String(6), nullable=False, server_default="medium"))
    op.create_check_constraint("ck_subject_timetable_priority", "subjects",
                               "timetable_priority IN ('low', 'medium', 'high')")
    op.create_table(
        "exam_generation_rules",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id"), nullable=False, unique=True),
        sa.Column("exams_per_day", sa.Integer(), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("exam_duration_minutes", sa.Integer(), nullable=False),
        sa.Column("break_minutes", sa.Integer(), nullable=False),
        sa.Column("avoid_friday", sa.Boolean(), nullable=False),
        sa.Column("avoid_sunday", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_table(
        "school_holidays",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.UniqueConstraint("organization_id", "day", name="uq_school_holiday_day"),
    )
    for table in ("exam_generation_rules", "school_holidays"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON TABLE {table} FROM PUBLIC")
        for role in ("anon", "authenticated"):
            op.execute(f"""DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{role}') THEN
                       REVOKE ALL ON TABLE {table} FROM {role}; END IF; END $$""")


def downgrade():
    op.drop_table("school_holidays")
    op.drop_table("exam_generation_rules")
    op.drop_constraint("ck_subject_timetable_priority", "subjects", type_="check")
    op.drop_column("subjects", "timetable_priority")
