"""Store class timetable settings, periods, loads and weekly lessons."""
from alembic import op
import sqlalchemy as sa

revision = "r37fc369e165"
down_revision = "q26fb258d054"
branch_labels = None
depends_on = None


def fk(name, table, **kwargs):
    return sa.Column(name, sa.Integer(), sa.ForeignKey(table + ".id"), nullable=False, **kwargs)


def upgrade():
    op.create_table("class_timetable_settings", fk("organization_id", "organizations", primary_key=True),
                    sa.Column("working_days", sa.JSON(), nullable=False))
    op.create_table("periods", sa.Column("id", sa.Integer(), primary_key=True), fk("organization_id", "organizations"),
                    sa.Column("name", sa.String(80), nullable=False), sa.Column("start_time", sa.Time(), nullable=False),
                    sa.Column("end_time", sa.Time(), nullable=False), sa.Column("sort_order", sa.Integer(), nullable=False),
                    sa.Column("is_break", sa.Boolean(), nullable=False),
                    sa.CheckConstraint("start_time < end_time", name="ck_period_times"))
    op.create_table("subject_weekly_load", fk("organization_id", "organizations", primary_key=True),
                    fk("classroom_id", "classrooms", primary_key=True), fk("subject_id", "subjects", primary_key=True),
                    sa.Column("periods_per_week", sa.Integer(), nullable=False),
                    sa.CheckConstraint("periods_per_week > 0", name="ck_weekly_load_positive"))
    op.create_table("class_timetables", sa.Column("id", sa.Integer(), primary_key=True),
                    fk("organization_id", "organizations"), fk("classroom_id", "classrooms"),
                    fk("period_id", "periods"), fk("teacher_id", "organization_members"), fk("subject_id", "subjects"),
                    sa.Column("day_of_week", sa.Integer(), nullable=False), sa.Column("generated", sa.Boolean(), nullable=False),
                    sa.CheckConstraint("day_of_week BETWEEN 0 AND 6", name="ck_class_timetable_day"),
                    sa.UniqueConstraint("classroom_id", "day_of_week", "period_id", name="uq_class_timetable_slot"))
    for table in ("periods", "class_timetables"):
        op.create_index(f"ix_{table}_organization_id", table, ["organization_id"])
    for table in ("class_timetable_settings", "periods", "subject_weekly_load", "class_timetables"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON TABLE {table} FROM PUBLIC")
        for role in ("anon", "authenticated"):
            op.execute(f"""DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{role}') THEN
                         REVOKE ALL ON TABLE {table} FROM {role}; END IF; END $$""")


def downgrade():
    for table in ("class_timetables", "subject_weekly_load", "periods", "class_timetable_settings"):
        op.drop_table(table)
