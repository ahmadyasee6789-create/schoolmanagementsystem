"""Transactional per-school revision markers for authorized Redis reads."""
from alembic import op
import sqlalchemy as sa

revision = "y94fa925e721"
down_revision = "x83ef814d610"
branch_labels = None
depends_on = None


# Each tuple gives the column used to resolve the owning school and the cache
# domains affected. Deferred constraint triggers publish revisions on commit.
SOURCES = {
    "organizations": ("id", "dashboard", "exam_options"),
    "organization_members": ("organization_id", "dashboard"),
    "students": ("organization_id", "dashboard"),
    "student_enrollments": ("session_id", "dashboard"),
    "attendances": ("session_id", "dashboard"),
    "classrooms": ("organization_id", "dashboard", "exam_options"),
    "grades": ("organization_id", "dashboard", "exam_options"),
    "academic_sessions": ("organization_id", "dashboard", "exam_options"),
    "terms": ("organization_id", "dashboard", "exam_options"),
    "exams": ("organization_id", "dashboard", "exam_options"),
    "exam_papers": ("exam_id", "dashboard", "exam_options"),
    "exam_timetable_entries": ("organization_id", "dashboard"),
    "subjects": ("organization_id", "exam_options"),
    "fee_transactions": ("organization_id", "dashboard"),
    "expenses": ("organization_id", "dashboard"),
    "salary_payments": ("organization_id", "dashboard"),
}


def install_revision_triggers(operations):
    operations.execute("""
        CREATE FUNCTION schoolix_advance_cache_revision() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog AS $$
        DECLARE
            source_ids integer[] := ARRAY[]::integer[];
            school_ids integer[] := ARRAY[]::integer[];
            source_id integer;
            school_id integer;
            domain_index integer;
            school_exists boolean;
        BEGIN
            IF TG_OP <> 'INSERT' THEN
                IF TG_ARGV[0] = 'session_id' THEN
                    source_ids := array_append(source_ids, OLD.session_id);
                ELSIF TG_ARGV[0] = 'exam_id' THEN
                    source_ids := array_append(source_ids, OLD.exam_id);
                ELSIF TG_ARGV[0] = 'id' THEN
                    source_ids := array_append(source_ids, OLD.id);
                ELSE
                    source_ids := array_append(source_ids, OLD.organization_id);
                END IF;
            END IF;
            IF TG_OP <> 'DELETE' THEN
                IF TG_ARGV[0] = 'session_id' THEN
                    source_ids := array_append(source_ids, NEW.session_id);
                ELSIF TG_ARGV[0] = 'exam_id' THEN
                    source_ids := array_append(source_ids, NEW.exam_id);
                ELSIF TG_ARGV[0] = 'id' THEN
                    source_ids := array_append(source_ids, NEW.id);
                ELSE
                    source_ids := array_append(source_ids, NEW.organization_id);
                END IF;
            END IF;
            FOREACH source_id IN ARRAY source_ids LOOP
                school_id := NULL;
                IF TG_ARGV[0] = 'session_id' THEN
                    EXECUTE format('SELECT organization_id FROM %I.academic_sessions WHERE id = $1', TG_TABLE_SCHEMA)
                        INTO school_id USING source_id;
                ELSIF TG_ARGV[0] = 'exam_id' THEN
                    EXECUTE format('SELECT organization_id FROM %I.exams WHERE id = $1', TG_TABLE_SCHEMA)
                        INTO school_id USING source_id;
                ELSE
                    school_id := source_id;
                END IF;
                IF school_id IS NOT NULL THEN
                    school_ids := array_append(school_ids, school_id);
                END IF;
            END LOOP;
            FOR school_id IN SELECT DISTINCT unnest(school_ids) ORDER BY 1 LOOP
                EXECUTE format('SELECT EXISTS (SELECT 1 FROM %I.organizations WHERE id = $1)', TG_TABLE_SCHEMA)
                    INTO school_exists USING school_id;
                IF NOT school_exists THEN
                    IF TG_TABLE_NAME = 'organizations' THEN
                        EXECUTE format('DELETE FROM %I.schoolix_cache_revisions WHERE organization_id = $1', TG_TABLE_SCHEMA)
                            USING school_id;
                    END IF;
                    CONTINUE;
                END IF;
                FOR domain_index IN 1..TG_NARGS-1 LOOP
                    EXECUTE format('INSERT INTO %I.schoolix_cache_revisions AS current_revision
                            (organization_id, scope, revision, transaction_id)
                        VALUES ($1, $2, gen_random_uuid()::text, txid_current())
                        ON CONFLICT (organization_id, scope) DO UPDATE SET
                            revision = EXCLUDED.revision, transaction_id = EXCLUDED.transaction_id
                        WHERE current_revision.transaction_id <> EXCLUDED.transaction_id', TG_TABLE_SCHEMA)
                        USING school_id, TG_ARGV[domain_index];
                END LOOP;
            END LOOP;
            RETURN NULL;
        END $$
    """)
    operations.execute("REVOKE ALL ON FUNCTION schoolix_advance_cache_revision() FROM PUBLIC")
    for role in ("anon", "authenticated"):
        operations.execute(f"""DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{role}') THEN
            REVOKE ALL ON FUNCTION schoolix_advance_cache_revision() FROM {role}; END IF; END $$""")
    for table, arguments in SOURCES.items():
        args = ", ".join(f"'{arg}'" for arg in arguments)
        events = "INSERT OR DELETE" if table == "organizations" else "INSERT OR UPDATE OR DELETE"
        operations.execute(f"""CREATE CONSTRAINT TRIGGER schoolix_cache_revision
            AFTER {events} ON {table}
            DEFERRABLE INITIALLY DEFERRED FOR EACH ROW
            EXECUTE FUNCTION schoolix_advance_cache_revision({args})""")


def upgrade():
    op.create_table("schoolix_cache_revisions",
        sa.Column("organization_id", sa.Integer(), primary_key=True),
        sa.Column("scope", sa.String(32), primary_key=True),
        sa.Column("revision", sa.String(36), nullable=False),
        sa.Column("transaction_id", sa.BigInteger(), nullable=False),
    )
    op.execute("ALTER TABLE schoolix_cache_revisions ENABLE ROW LEVEL SECURITY")
    op.execute("REVOKE ALL ON TABLE schoolix_cache_revisions FROM PUBLIC")
    for role in ("anon", "authenticated"):
        op.execute(f"""DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{role}') THEN
            REVOKE ALL ON TABLE schoolix_cache_revisions FROM {role}; END IF; END $$""")
    install_revision_triggers(op)
    op.execute("""INSERT INTO schoolix_cache_revisions (organization_id, scope, revision, transaction_id)
        SELECT id, scope, gen_random_uuid()::text, txid_current()
        FROM organizations CROSS JOIN (VALUES ('dashboard'), ('exam_options')) AS domains(scope)""")


def downgrade():
    for table in SOURCES:
        op.execute(f"DROP TRIGGER schoolix_cache_revision ON {table}")
    op.execute("DROP FUNCTION schoolix_advance_cache_revision()")
    op.drop_table("schoolix_cache_revisions")
