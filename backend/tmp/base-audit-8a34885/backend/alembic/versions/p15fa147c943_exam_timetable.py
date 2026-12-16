"""Add tenant-scoped examination timetable entries."""
from alembic import op
import sqlalchemy as sa


revision = "p15fa147c943"
down_revision = "o14fa036b832"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("classrooms", sa.Column("capacity", sa.Integer(), nullable=True))
    op.add_column("classrooms", sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False))
    op.create_check_constraint("ck_classroom_capacity_positive", "classrooms", "capacity IS NULL OR capacity > 0")
    op.drop_constraint("unique_grade_section", "classrooms", type_="unique")
    op.create_unique_constraint("unique_grade_section", "classrooms", ["grade_id", "organization_id", "section", "academic_year_id"])

    op.create_unique_constraint(
        "uq_exam_paper_id_exam", "exam_papers", ["id", "exam_id"]
    )
    op.create_table(
        "exam_timetable_entries",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("organization_id", sa.Integer(), nullable=False),
        sa.Column("exam_id", sa.Integer(), nullable=False),
        sa.Column("exam_paper_id", sa.Integer(), nullable=False),
        sa.Column("exam_date", sa.Date(), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=False),
        sa.Column("duration_minutes", sa.Integer(), nullable=False),
        sa.Column("room", sa.String(length=120), nullable=True),
        sa.Column("invigilator_member_id", sa.Integer(), nullable=True),
        sa.Column("instructions", sa.String(length=2000), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"],
                                name="fk_timetable_organization", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["exam_id", "organization_id"], ["exams.id", "exams.organization_id"],
                                name="fk_timetable_exam_owner", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["exam_paper_id", "exam_id"], ["exam_papers.id", "exam_papers.exam_id"],
                                name="fk_timetable_paper_exam", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["invigilator_member_id", "organization_id"],
                                ["organization_members.id", "organization_members.organization_id"],
                                name="fk_timetable_invigilator_owner", ondelete="RESTRICT"),
        sa.UniqueConstraint("exam_paper_id", name="uq_timetable_entry_paper"),
        sa.CheckConstraint("end_time > start_time", name="ck_timetable_time_order"),
        sa.CheckConstraint("duration_minutes > 0", name="ck_timetable_duration_positive"),
    )
    op.create_index("ix_timetable_org_exam_date", "exam_timetable_entries",
                    ["organization_id", "exam_date", "start_time"])
    op.execute("ALTER TABLE exam_timetable_entries ENABLE ROW LEVEL SECURITY")
    op.execute("REVOKE ALL ON TABLE exam_timetable_entries FROM PUBLIC")
    op.execute("REVOKE ALL ON SEQUENCE exam_timetable_entries_id_seq FROM PUBLIC")
    op.execute("""DO $access$
    BEGIN
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='anon') THEN
            REVOKE ALL ON TABLE exam_timetable_entries FROM anon;
            REVOKE ALL ON SEQUENCE exam_timetable_entries_id_seq FROM anon;
        END IF;
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='authenticated') THEN
            REVOKE ALL ON TABLE exam_timetable_entries FROM authenticated;
            REVOKE ALL ON SEQUENCE exam_timetable_entries_id_seq FROM authenticated;
        END IF;
    END $access$""")


def downgrade():
    raise RuntimeError("Examination timetable schedules must be preserved; use a reviewed forward migration.")
