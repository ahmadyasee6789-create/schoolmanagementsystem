"""Store manual subscription periods and sales leads."""
from alembic import op
import sqlalchemy as sa

revision = "s48ad470f276"
down_revision = "r37fc369e165"
branch_labels = None
depends_on = None

DATES = ("trial_start_at", "subscription_start_at", "subscription_end_at")


def upgrade():
    for name in DATES:
        op.add_column("organizations", sa.Column(name, sa.DateTime()))
    op.execute("UPDATE organizations SET trial_start_at = created_at WHERE trial_ends_at IS NOT NULL")
    # Legacy activation wrote the paid deadline into the trial column.
    op.execute("""UPDATE organizations SET subscription_end_at = trial_ends_at,
        trial_ends_at = created_at + interval '3 days'
        WHERE status IN ('active', 'suspended') AND plan <> 'trial' AND trial_ends_at IS NOT NULL""")
    op.create_table(
        "sales_leads",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("tenant_id", sa.Integer(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, unique=True),
        *[sa.Column(name, sa.String(), nullable=False) for name in ("school_name", "contact_person", "email", "source", "status")],
        sa.Column("phone", sa.String()),
        sa.Column("notes", sa.Text()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("status IN ('new','contacted','interested','negotiation','converted','closed')"),
    )
    op.execute("ALTER TABLE sales_leads ENABLE ROW LEVEL SECURITY")
    op.execute("""INSERT INTO sales_leads (tenant_id, school_name, contact_person, email, source, status, created_at)
        SELECT DISTINCT ON (o.id) o.id, o.name, u.full_name, u.email, 'existing_school',
            CASE WHEN o.plan <> 'trial' THEN 'converted' ELSE 'new' END, o.created_at
        FROM organizations o JOIN organization_members m ON m.organization_id = o.id
        JOIN users u ON u.id = m.user_id WHERE m.role = 'admin' ORDER BY o.id, m.id""")


def downgrade():
    op.drop_table("sales_leads")
    op.execute("UPDATE organizations SET trial_ends_at = subscription_end_at WHERE subscription_end_at IS NOT NULL")
    for name in reversed(DATES):
        op.drop_column("organizations", name)
