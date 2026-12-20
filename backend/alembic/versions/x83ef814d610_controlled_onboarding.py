"""Extend existing sales leads for controlled school onboarding."""
from alembic import op
import sqlalchemy as sa
revision = "x83ef814d610"
down_revision = "w72df703c509"
branch_labels = None
depends_on = None

def upgrade():
    op.alter_column("sales_leads", "tenant_id", existing_type=sa.Integer(), nullable=True)
    op.add_column("sales_leads", sa.Column("city", sa.String(120)))
    op.add_column("sales_leads", sa.Column("student_count", sa.Integer()))
    op.add_column("sales_leads", sa.Column("message", sa.Text()))
    op.add_column("sales_leads", sa.Column("request_key", sa.String(64)))
    op.create_unique_constraint("uq_sales_lead_request_key", "sales_leads", ["request_key"])

def downgrade():
    raise RuntimeError("Preserve school requests; review data before reversing this migration")
