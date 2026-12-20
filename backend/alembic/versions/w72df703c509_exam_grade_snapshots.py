"""Freeze grading bands for finalized examinations and audit changes."""
from alembic import op
import sqlalchemy as sa

revision = "w72df703c509"
down_revision = "v61cf692b498"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("exams", sa.Column("grade_scale_snapshot", sa.JSON(), nullable=True))
    op.execute("""UPDATE exams e SET grade_scale_snapshot = COALESCE(
        (SELECT json_agg(json_build_object('grade', g.grade, 'min_percentage', g.min_percentage,
         'max_percentage', g.max_percentage, 'gpa', g.gpa) ORDER BY g.min_percentage DESC, g.id)
         FROM grade_scales g WHERE g.organization_id = e.organization_id), '[]'::json)
        WHERE e.is_locked IS TRUE OR e.is_published IS TRUE OR EXISTS
        (SELECT 1 FROM exam_reopen_snapshots s WHERE s.exam_id = e.id AND s.organization_id = e.organization_id)""")
    op.create_table("exam_grade_scale_audit",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("organization_id", sa.Integer(), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("exam_id", sa.Integer(), nullable=False),
        sa.Column("actor_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("reason", sa.String(1000), nullable=False),
        sa.Column("before_scale", sa.JSON(), nullable=False),
        sa.Column("after_scale", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["exam_id", "organization_id"], ["exams.id", "exams.organization_id"], ondelete="RESTRICT"))


def downgrade():
    raise RuntimeError("Grade history cannot safely be discarded by downgrade")
