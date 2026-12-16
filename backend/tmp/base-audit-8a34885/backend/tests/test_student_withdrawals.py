import unittest
import os
from datetime import date, timedelta
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

import app.models
from app.db.base import Base
from app.models.academic_session import AcademicSession
from app.models.classroom import Classroom, Grade
from app.models.student_enrollment import StudentEnrollment
from app.models.student_withdrawal import StudentWithdrawal, StudentWithdrawalAudit
from app.models.students import Student
from app.models.users import Organization, User
from app.routers import student_withdrawals
from app.routers import attendance, students
from app.dependencies import get_active_session
from app.models.attendance import Attendance
from unittest.mock import patch


class StudentWithdrawalTests(unittest.TestCase):
    def setUp(self):
        if os.environ.get("TEST_POSTGRES_URL"):
            from test_fee_postgres import isolated_postgres_engine
            self.engine = isolated_postgres_engine(self)
        else:
            self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
            event.listen(self.engine, "connect", lambda connection, _: connection.execute("PRAGMA foreign_keys=ON"))
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.db.add_all([Organization(id=1, name="School"), Organization(id=2, name="Other"),
                         User(id=1, full_name="Admin", email="admin@test.local")])
        self.db.flush()
        self.db.add_all([
            AcademicSession(id=1, name="2026", organization_id=1, is_active=True, start_date=date.today()-timedelta(days=180), end_date=date.today()+timedelta(days=180)),
            Grade(id=1, organization_id=1, name="Grade 5"),
            Student(id=1, organization_id=1, admission_no="ADM-1", first_name="Amina", last_name="Khan", is_active=True),
            Student(id=2, organization_id=2, admission_no="OTHER-1", first_name="Other", last_name="Student", is_active=True),
        ])
        self.db.flush()
        self.db.add(Classroom(id=1, organization_id=1, grade_id=1, section="A", academic_year_id=1))
        self.db.flush()
        self.db.add_all([
            StudentEnrollment(id=1, student_id=1, session_id=1, classroom_id=1, enrollment_date=date.today()-timedelta(days=60), is_active=True),
            StudentEnrollment(id=2, student_id=2, session_id=1, classroom_id=1, enrollment_date=date.today()-timedelta(days=60), is_active=True),
        ])
        self.db.commit()
        self.actor = SimpleNamespace(id=1, org_id=1, org_role="admin")
        self.app = FastAPI()
        self.app.include_router(student_withdrawals.router)
        self.app.include_router(students.router)
        self.app.include_router(attendance.router)
        self.app.dependency_overrides[get_active_session] = lambda: self.db.get(AcademicSession, 1)
        self.app.dependency_overrides[student_withdrawals.get_db] = lambda: self.db
        self.app.dependency_overrides[student_withdrawals.get_current_user] = lambda: self.actor
        self.client = TestClient(self.app)

    def tearDown(self):
        self.client.close(); self.db.close(); self.engine.dispose()

    def payload(self, enrollment=1):
        return {"enrollment_id": enrollment, "withdrawal_date": date.today().isoformat(),
                "last_attendance_date": (date.today()-timedelta(days=1)).isoformat(), "reason": "Relocation"}

    def test_create_is_atomic_and_writes_audit_and_clearance(self):
        response = self.client.post("/students/1/withdrawal", json=self.payload())
        self.assertEqual(response.status_code, 201, response.text)
        enrollment = self.db.get(StudentEnrollment, 1)
        self.assertFalse(enrollment.is_active)
        self.assertEqual(enrollment.withdrawal_date, date.today())
        self.assertEqual(self.db.query(StudentWithdrawal).count(), 1)
        self.assertEqual(self.db.query(StudentWithdrawalAudit).one().action, "created")

    def test_duplicate_withdrawal_is_rejected(self):
        self.assertEqual(self.client.post("/students/1/withdrawal", json=self.payload()).status_code, 201)
        response = self.client.post("/students/1/withdrawal", json=self.payload())
        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.db.query(StudentWithdrawal).count(), 1)

    def test_non_admin_and_cross_tenant_student_are_denied(self):
        self.actor.org_role = "teacher"
        self.assertEqual(self.client.post("/students/1/withdrawal", json=self.payload()).status_code, 403)
        self.actor.org_role = "admin"
        self.assertEqual(self.client.post("/students/2/withdrawal", json=self.payload(2)).status_code, 404)

    def test_reverse_preserves_record_and_requires_reason(self):
        created = self.client.post("/students/1/withdrawal", json=self.payload()).json()
        response = self.client.post(f"/students/withdrawals/{created['id']}/reverse", json={"reversal_reason": "Enrollment restored"})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertTrue(self.db.get(StudentEnrollment, 1).is_active)
        self.assertEqual(self.db.query(StudentWithdrawal).count(), 1)
        self.assertEqual(self.db.query(StudentWithdrawalAudit).count(), 2)

    def test_register_details_and_clearance_are_tenant_scoped(self):
        created = self.client.post("/students/1/withdrawal", json=self.payload()).json()
        register = self.client.get("/students/withdrawals", params={"page": 1, "limit": 10})
        self.assertEqual(register.status_code, 200, register.text)
        self.assertEqual(register.json()["summary"]["total_withdrawn"], 1)
        detail = self.client.get(f"/students/withdrawals/{created['id']}")
        self.assertEqual(detail.status_code, 200, detail.text)
        self.assertEqual(detail.json()["outstanding_balance"], 0)
        clearance = self.client.patch(f"/students/withdrawals/{created['id']}/clearance", json={
            "fee_cleared": True, "library_cleared": False, "documents_cleared": True,
            "administrative_remarks": "Reviewed"})
        self.assertEqual(clearance.status_code, 200, clearance.text)
        self.assertTrue(clearance.json()["fee_cleared"])
        self.assertEqual(self.client.get("/students/withdrawals/999").status_code, 404)

    def test_future_withdrawal_date_is_rejected(self):
        body = self.payload(); body["withdrawal_date"] = (date.today()+timedelta(days=1)).isoformat()
        self.assertEqual(self.client.post("/students/1/withdrawal", json=body).status_code, 422)

    def test_full_name_search_filters_pagination_and_date_range(self):
        self.client.post("/students/1/withdrawal", json=self.payload())
        for params, count in [
            ({"search": "Amina Khan"}, 1), ({"classroom_id": 999}, 0),
            ({"session_id": 999}, 0), ({"reason": "Relocation"}, 1),
            ({"status": "reversed"}, 0), ({"page": 2, "limit": 1}, 0),
        ]:
            response = self.client.get("/students/withdrawals", params=params)
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(len(response.json()["items"]), count)
        self.assertEqual(self.client.get("/students/withdrawals", params={"date_from": "2026-02-01", "date_to": "2026-01-01"}).status_code, 422)

    def test_whitespace_reasons_and_missing_fields_rejected(self):
        for field in ("reason", "withdrawal_date", "enrollment_id"):
            body = self.payload()
            del body[field]
            self.assertEqual(self.client.post("/students/1/withdrawal", json=body).status_code, 422)
        body = self.payload(); body["reason"] = "   "
        self.assertEqual(self.client.post("/students/1/withdrawal", json=body).status_code, 422)

    def test_total_withdrawn_counts_students_once_across_sessions(self):
        today = date.today()
        self.db.add(AcademicSession(id=2, organization_id=1, name="Previous",
            start_date=today-timedelta(days=365), end_date=today-timedelta(days=181), is_active=False))
        self.db.flush()
        self.db.add(Classroom(id=2, organization_id=1, grade_id=1, section="B", academic_year_id=2))
        self.db.flush()
        self.db.add(StudentEnrollment(id=3, student_id=1, classroom_id=2, session_id=2,
            enrollment_date=today-timedelta(days=300), is_active=True))
        self.db.commit()
        body = self.payload()
        body.update(enrollment_id=3, withdrawal_date=(today-timedelta(days=200)).isoformat(),
                    last_attendance_date=(today-timedelta(days=201)).isoformat())
        self.assertEqual(self.client.post("/students/1/withdrawal", json=body).status_code, 201)
        self.assertEqual(self.client.post("/students/1/withdrawal", json=self.payload()).status_code, 201)
        result = self.client.get("/students/withdrawals").json()
        self.assertEqual(result["total"], 2)
        self.assertEqual(result["summary"]["total_withdrawn"], 1)

    def test_rewithdrawal_after_reversal_retains_both_records(self):
        first = self.client.post("/students/1/withdrawal", json=self.payload()).json()["id"]
        url = f"/students/withdrawals/{first}/reverse"
        self.assertEqual(self.client.post(url, json={"reversal_reason": "   "}).status_code, 422)
        self.assertEqual(self.client.post(url, json={"reversal_reason": "Restored"}).status_code, 200)
        self.assertEqual(self.client.post(url, json={"reversal_reason": "Again"}).status_code, 409)
        self.assertEqual(self.client.post("/students/1/withdrawal", json=self.payload()).status_code, 201)
        self.assertEqual(self.db.query(StudentWithdrawal).count(), 2)

    def test_active_class_and_eligible_lists_exclude_withdrawn_profile_accessible(self):
        self.client.post("/students/1/withdrawal", json=self.payload())
        self.assertEqual(self.client.get("/students/by-class/1").json(), [])
        self.assertEqual(self.client.get("/students/withdrawals/eligible-students").json()["items"], [])
        self.assertEqual(self.client.get("/students/1/details").status_code, 200)

    def test_all_endpoints_deny_other_tenant_and_roles(self):
        wid = self.client.post("/students/1/withdrawal", json=self.payload()).json()["id"]
        self.actor.org_id = 2
        for method, url, body in [
            ("get", f"/students/withdrawals/{wid}", None),
            ("get", f"/students/withdrawals/{wid}/clearance", None),
            ("post", f"/students/withdrawals/{wid}/reverse", {"reversal_reason": "Attempt"}),
            ("patch", f"/students/withdrawals/{wid}/clearance", {"fee_cleared": True}),
        ]:
            response = getattr(self.client, method)(url, **({"json": body} if body else {}))
            self.assertEqual(response.status_code, 404, response.text)
        self.assertEqual(self.client.get("/students/withdrawals").json()["total"], 0)
        for role in ("teacher", "manager", "accountant"):
            self.actor.org_role = role
            self.assertEqual(self.client.get("/students/withdrawals").status_code, 403)
            self.assertEqual(self.client.get("/students/withdrawals/eligible-students").status_code, 403)
            self.assertEqual(self.client.post(f"/students/withdrawals/{wid}/reverse", json={"reversal_reason": "Attempt"}).status_code, 403)

    def test_attendance_boundary_edit_and_mixed_batch_rollback(self):
        today = date.today()
        self.client.post("/students/1/withdrawal", json=self.payload())
        def row(day):
            return {"student_id": 1, "class_id": 1, "date": day.isoformat(), "status": "present"}
        url = "/attendance"
        self.assertEqual(self.client.post(url, json=[row(today-timedelta(days=2)), row(today)]).status_code, 200)
        self.assertEqual(self.db.query(Attendance).count(), 2)
        edited = row(today); edited["status"] = "absent"
        self.assertEqual(self.client.post(url, json=[edited]).status_code, 200)
        before = self.db.query(Attendance).count()
        response = self.client.post(url, json=[row(today-timedelta(days=3)), row(today+timedelta(days=1))])
        self.assertEqual(response.status_code, 409, response.text)
        self.assertEqual(self.db.query(Attendance).count(), before)
        history = self.client.get(url, params={"class_id": 1, "attendance_date": (today-timedelta(days=4)).isoformat()})
        self.assertEqual(history.json()[0]["student_id"], 1)
        self.actor.org_id = 2
        self.assertEqual(self.client.get(url, params={"class_id": 1, "attendance_date": today.isoformat()}).status_code, 404)

    def test_backdate_cannot_conflict_with_recorded_attendance(self):
        self.db.add(Attendance(student_id=1, class_id=1, session_id=1, date=date.today(), status="present"))
        self.db.commit()
        body = self.payload(); body["withdrawal_date"] = (date.today()-timedelta(days=1)).isoformat()
        self.assertEqual(self.client.post("/students/1/withdrawal", json=body).status_code, 409)
        self.assertTrue(self.db.get(StudentEnrollment, 1).is_active)

    def test_failed_commit_rolls_back_withdrawal_and_enrollment(self):
        with patch.object(self.db, "commit", side_effect=RuntimeError("Synthetic commit failure")):
            with self.assertRaises(RuntimeError):
                self.client.post("/students/1/withdrawal", json=self.payload())
        self.assertEqual(self.db.query(StudentWithdrawal).count(), 0)
        self.assertTrue(self.db.get(StudentEnrollment, 1).is_active)

    def test_absent_authentication_is_rejected(self):
        self.app.dependency_overrides.pop(student_withdrawals.get_current_user)
        self.assertIn(self.client.get("/students/withdrawals").status_code, (401, 403))

    def test_financial_history_balance_and_future_generation(self):
        from test_fee_multi import MultiFeeTests
        from app.models.student_fee import StudentFee
        from app.models.fee_transection import FeeTransaction
        from app.models.fee_allocation import FeeAllocation
        from app.services.monthly_fees import get_or_create_monthly_fee
        from app.schemas.student_withdrawal import WithdrawalCreate
        from fastapi import HTTPException
        fixture = MultiFeeTests()
        fixture.setUp()
        try:
            fixture.actor.org_role = "admin"
            fixture.collect(["2026-05"], amount="300.00")
            models = [StudentFee, FeeTransaction, FeeAllocation]
            def snapshot():
                return [[{c.name: getattr(row, c.name) for c in model.__table__.columns} for row in fixture.db.query(model).order_by(model.id)] for model in models]
            before = snapshot()
            initial_balance = student_withdrawals.balances_for(fixture.db, 1, [1])
            enrollment = fixture.db.query(StudentEnrollment).one()
            cutoff = date(2026, 5, 15)
            student_withdrawals.create_withdrawal(1, WithdrawalCreate(
                enrollment_id=enrollment.id, withdrawal_date=cutoff, last_attendance_date=cutoff,
                reason="Relocation"), fixture.db, fixture.actor)
            self.assertEqual(snapshot(), before)
            self.assertEqual(student_withdrawals.balances_for(fixture.db, 1, [1]), initial_balance)
            with self.assertRaises(HTTPException):
                get_or_create_monthly_fee(fixture.db, org_id=1, student_id=1, session_id=1, period=date(2026, 6, 1))
            fixture.db.rollback()
            self.assertEqual(snapshot(), before)
        finally:
            fixture.doCleanups()

    def test_yearly_discount_balance_matches_existing_fee_history(self):
        from test_fee_multi import MultiFeeTests
        from app.services.fee_reads import student_fee_history
        fixture = MultiFeeTests()
        fixture.setUp()
        try:
            fixture.actor.org_role = "admin"
            months = [f"2026-{m:02d}" for m in range(4, 13)] + ["2027-01", "2027-02", "2027-03"]
            fixture.collect(months, period_type="yearly", yearly_discount_percent="10.00", amount="7830.00")
            balances = student_withdrawals.balances_for(fixture.db, 1, [1])
            history = student_fee_history(fixture.db, fixture.actor, 1, 1)
            self.assertEqual(balances[(1, 1)], float(history["sessions"][0]["outstanding"]))
        finally:
            fixture.doCleanups()

    def test_withdrawal_preserves_saved_exam_results_and_historical_enrollments(self):
        from test_student_details import StudentDetailsTests
        from app.models.exams import Exam, ExamPaper, ExamResult
        from app.schemas.student_withdrawal import WithdrawalCreate
        fixture = StudentDetailsTests()
        fixture.setUp()
        try:
            fixture.seed_results()
            def snapshot():
                return [[{c.name: getattr(row, c.name) for c in model.__table__.columns}
                         for row in fixture.db.query(model).order_by(model.id)] for model in (Exam, ExamPaper, ExamResult)]
            before = snapshot()
            student_withdrawals.create_withdrawal(1, WithdrawalCreate(enrollment_id=1,
                withdrawal_date=date(2026, 10, 15), reason="Relocation"), fixture.db, fixture.current_user)
            self.assertEqual(snapshot(), before)
            self.assertEqual(fixture.client.get("/exam-results/student/1").json()[0]["obtained_marks"], 87)
            history = fixture.client.get("/students/1/enrollments")
            self.assertEqual(history.status_code, 200, history.text)
            self.assertEqual(len(history.json()), 2)
        finally:
            fixture.tearDown()

    @unittest.skipUnless(os.environ.get("TEST_POSTGRES_URL"), "PostgreSQL required for concurrent row locking")
    def test_simultaneous_duplicate_withdrawals(self):
        from concurrent.futures import ThreadPoolExecutor
        from app.schemas.student_withdrawal import WithdrawalCreate
        from fastapi import HTTPException
        from threading import Barrier
        barrier = Barrier(2)
        def withdraw():
            with Session(self.engine) as db:
                barrier.wait(timeout=10)
                try:
                    student_withdrawals.create_withdrawal(1, WithdrawalCreate(**self.payload()), db, self.actor)
                    return 201
                except HTTPException as error:
                    return error.status_code
        with ThreadPoolExecutor(max_workers=2) as workers:
            results = list(workers.map(lambda _: withdraw(), range(2)))
        self.assertEqual(sorted(results), [201, 409])
        self.assertEqual(self.db.query(StudentWithdrawal).count(), 1)

    @unittest.skipUnless(os.environ.get("TEST_POSTGRES_URL"), "PostgreSQL required for actual migrations")
    def test_migration_upgrade_and_downgrade_preserve_enrollments(self):
        from alembic.operations import Operations
        from alembic.migration import MigrationContext
        from test_fee_postgres_migration import revision_module
        from sqlalchemy import text
        self.db.close()
        with self.engine.begin() as connection:
            with Operations.context(MigrationContext.configure(connection)):
                correction = revision_module("n03e9b25a721")
                initial = revision_module("m92c8a14f610")
                correction.downgrade()
                initial.downgrade()
                initial.upgrade()
                correction.upgrade()
            self.assertEqual(connection.execute(text("SELECT count(*) FROM student_enrollments")).scalar(), 2)
            for table in ("student_withdrawals", "student_withdrawal_clearances", "student_withdrawal_audit"):
                self.assertTrue(connection.execute(text("SELECT relrowsecurity FROM pg_class WHERE oid = to_regclass(:name)"), {"name": table}).scalar())
            connection.execute(text("""INSERT INTO student_withdrawals
                (organization_id, student_id, enrollment_id, withdrawal_date, reason, approved_by)
                VALUES (1, 1, 1, CURRENT_DATE, 'Preserved history', 1)"""))
            with Operations.context(MigrationContext.configure(connection)):
                with self.assertRaisesRegex(RuntimeError, "discard withdrawal history"):
                    initial.downgrade()


if __name__ == "__main__":
    unittest.main()
