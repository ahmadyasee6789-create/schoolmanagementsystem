import os
import unittest
from datetime import date
from types import SimpleNamespace
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
import app.models
from app.db.base import Base
from app.models.users import Organization, OrganizationMember, Role, User
from app.models.employee import Employee
from app.models.staff_salary import StaffSalary
from app.models.salary_payments import SalaryPayment, PayrollAudit
from app.models.academic_session import AcademicSession
from app.routers import auth, employees, payroll
from app.routers.auth import get_current_user
from app.db.session import get_db
from app.dependencies import get_active_session
from app.schemas.payroll import SalaryGenerate, SalaryPay
from app.utils.hash import hash_password


class PayrollTests(unittest.TestCase):
    def setUp(self):
        if os.environ.get("TEST_POSTGRES_URL"):
            from test_fee_postgres import isolated_postgres_engine
            self.engine = isolated_postgres_engine(self)
        else:
            self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
            event.listen(self.engine, "connect", lambda c, _: c.execute("PRAGMA foreign_keys=ON"))
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.db.add_all(Role(name=name) for name in ("admin", "manager", "accountant", "teacher"))
        self.addCleanup(self.engine.dispose); self.addCleanup(self.db.close)
        self.db.add_all([Organization(id=1, name="School"), Organization(id=2, name="Other"),
            User(id=1, full_name="Admin", email="admin@example.com"), User(id=2, full_name="Teacher", email="teacher@example.com"),
            User(id=3, full_name="Other Teacher", email="other@example.com")])
        self.db.flush()
        self.db.add_all([OrganizationMember(id=11, user_id=2, organization_id=1, role="teacher"),
            OrganizationMember(id=22, user_id=3, organization_id=2, role="teacher"),
            OrganizationMember(id=23, user_id=1, organization_id=1, role="admin"),
            AcademicSession(id=1, organization_id=1, name="2026", start_date=date(2026,1,1), end_date=date(2026,12,31), is_active=True),
            Employee(id=1, organization_id=1, full_name="Staff", role="teacher", status="active"),
            Employee(id=2, organization_id=2, full_name="Other staff", role="teacher", status="active")])
        self.db.commit()
        if self.engine.dialect.name == "postgresql":
            self.db.execute(text("SELECT setval(pg_get_serial_sequence('employees', 'id'), (SELECT max(id) FROM employees))"))
            self.db.execute(text("SELECT setval(pg_get_serial_sequence('users', 'id'), (SELECT max(id) FROM users))"))
            self.db.execute(text("SELECT setval(pg_get_serial_sequence('organization_members', 'id'), (SELECT max(id) FROM organization_members))"))
            self.db.commit()
        self.actor = SimpleNamespace(id=1, org_id=1, org_role="admin")
        self.session = self.db.get(AcademicSession, 1)
        app = FastAPI(); app.include_router(employees.router); app.include_router(payroll.router)
        app.dependency_overrides[get_db] = lambda: self.db
        app.dependency_overrides[get_current_user] = lambda: self.actor
        app.dependency_overrides[get_active_session] = lambda: self.session
        self.client = TestClient(app); self.addCleanup(self.client.close)

    def structure(self, **changes):
        payload = dict(employee_id=1, base_salary="1000.25", effective_from="2026-01-01", effective_to="2026-12-31")
        payload.update(changes)
        return self.client.post("/payroll/staff-salary", json=payload)

    def generate(self, employee_id=1, month=1):
        return self.client.post("/payroll/generate", json=dict(employee_id=employee_id, month=month, year=2026))

    def pay(self, payment_id, **changes):
        payload = dict(payment_method="cash", payment_reference="CASH-001", paid_date="2026-02-01", bonus="20.25", deductions="10.50")
        payload.update(changes)
        return self.client.post(f"/payroll/pay/{payment_id}", json=payload)

    def employee_profile(self, **changes):
        return dict(full_name="School Staff", role="teacher", phone="03000000000",
                    government_id="TEST-001", address="Sample address", joining_date="2026-01-01",
                    email="staff@example.com") | changes

    def test_employee_credentials_and_directory_permissions(self):
        app = FastAPI()
        app.include_router(auth.router)
        app.include_router(employees.router)
        app.dependency_overrides[get_db] = lambda: self.db
        admin_password = "School directory admin password"
        self.db.get(User, 1).hashed_password = hash_password(admin_password)
        self.db.commit()

        with patch.dict(os.environ, {"SECRET_KEY": "test-key-for-employee-management-1234567890"}), TestClient(app) as client:
            def login(email, password):
                result = client.post("/auth/login", json={"email": email, "password": password})
                self.assertEqual(result.status_code, 200, result.text)
                data = result.json()
                return data, {"Authorization": "Bearer " + data["access_token"]}

            _, admin = login("admin@example.com", admin_password)
            response = client.post("/employees", json=self.employee_profile(role="accountant"), headers=admin)
            self.assertEqual(response.status_code, 201, response.text)
            created = response.json()
            employee_id = created["employee"]["id"]
            temporary = created["temporary_password"]
            credentials, initial = login("staff@example.com", temporary)
            self.assertTrue(credentials["user"]["must_change_password"])
            self.assertEqual(client.get("/employees/access", headers=initial).status_code, 403)
            permanent = "New password for office account"
            change = client.post("/auth/change-password", headers=initial, json={
                "current_password": temporary, "new_password": permanent,
            })
            self.assertEqual(change.status_code, 204, change.text)
            self.assertEqual(client.post("/auth/refresh", json={"refresh_token": credentials["refresh_token"]}).status_code, 401)
            _, accountant = login("staff@example.com", permanent)
            self.assertEqual(client.get("/employees/directory", headers=accountant).status_code, 403)
            directory = client.get("/employees/directory?search=school&role=accountant&status=active", headers=admin)
            self.assertEqual(directory.json()["total"], 1)
            reset = client.post(f"/employees/{employee_id}/reset-password", headers=admin, json={
                "current_password": admin_password,
            })
            self.assertEqual(reset.status_code, 200, reset.text)
            self.assertEqual(client.get("/auth/me", headers=accountant).status_code, 401)
            self.assertEqual(client.delete(f"/employees/{employee_id}", headers=admin).status_code, 204)
            self.assertEqual(client.post("/auth/login", json={
                "email": "staff@example.com", "password": reset.json()["temporary_password"],
            }).status_code, 401)

    def test_employee_lifecycle_preserves_history(self):
        created = self.client.post("/employees", json=self.employee_profile())
        self.assertEqual(created.status_code, 201, created.text)
        eid = created.json()["employee"]["id"]
        self.assertEqual(self.client.get(f"/employees/{eid}").status_code, 200)
        self.assertEqual(self.client.get("/employees/9999").status_code, 404)
        self.structure(); payment = self.generate().json()
        self.assertEqual(self.client.delete("/employees/1").status_code, 204)
        self.assertEqual(self.generate(month=2).status_code, 409)
        self.assertEqual(len(self.client.get("/payroll/staff/1").json()), 1)
        self.assertEqual(self.client.put("/employees/1", json=self.employee_profile(email="returning@example.com")).status_code, 200)
        self.assertEqual(self.generate(month=2).status_code, 200)
        self.assertIsNotNone(self.db.get(SalaryPayment, payment["id"]))

    def test_member_link_scope_and_unique(self):
        self.assertEqual(self.client.put("/employees/1", json=self.employee_profile(email="other@example.com")).status_code, 409)
        self.assertEqual(self.client.put("/employees/1", json=self.employee_profile(email="teacher@example.com")).status_code, 200)
        self.assertEqual(self.db.get(OrganizationMember,11).role, "teacher")
        duplicate = self.client.post("/employees", json=self.employee_profile(email="teacher@example.com"))
        self.assertEqual(duplicate.status_code, 409)
        from app.models.classroom import Classroom, Grade
        grade = Grade(organization_id=1, name="Grade 5")
        self.db.add(grade)
        self.db.flush()
        classroom = Classroom(organization_id=1, academic_year_id=1, grade_id=grade.id,
                              section="A", class_teacher_member_id=11)
        self.db.add(classroom)
        self.db.commit()
        self.assertEqual(self.client.delete("/employees/1").status_code, 204)
        self.db.refresh(classroom)
        self.assertEqual(classroom.class_teacher_member_id, 11)
        self.assertIsNotNone(self.db.get(OrganizationMember,11))
        self.assertIsNotNone(self.db.get(User,2))

    def test_teacher_and_finance_employee_permissions(self):
        for role in ["teacher", "viewer", "accountant", "manager"]:
            self.actor.org_role=role
            self.assertEqual(self.client.post("/employees", json=dict(full_name="No",role="staff")).status_code,403)
            self.assertEqual(self.client.put("/employees/1",json={"status":"inactive"}).status_code,403)
            self.assertEqual(self.client.delete("/employees/1").status_code,403)
        self.actor.org_role="teacher"
        self.assertEqual(self.client.get("/employees").status_code,403)
        self.assertEqual(self.client.get("/payroll/staff-salaries").status_code,403)
        self.assertEqual(self.generate().status_code,403)
        self.assertEqual(self.pay(1).status_code,403)

    def test_cross_tenant_all_writes_and_reads(self):
        self.assertEqual(self.client.get("/employees/2").status_code,404)
        self.assertEqual(self.client.put("/employees/2", json=self.employee_profile(status="inactive")).status_code, 404)
        self.assertEqual(self.client.delete("/employees/2").status_code,404)
        self.assertEqual(self.structure(employee_id=2).status_code,404)
        self.assertEqual(self.generate(employee_id=2).status_code,404)
        self.structure(); row=self.generate().json(); sid=row['salary_id']
        self.actor.org_id=2
        self.assertEqual(self.client.get('/payroll/staff-salaries').json(),[])
        self.assertEqual(self.client.put(f'/payroll/staff-salary/{sid}',json={'base_salary':'5'}).status_code,404)
        self.assertEqual(self.pay(row['id']).status_code,404)
        self.assertEqual(self.client.get(f"/payroll/payments/{row['id']}/audit").status_code,404)
        self.assertEqual(self.client.get('/payroll/staff/1').status_code,404)

    def test_structure_validation_and_update(self):
        self.assertEqual(self.structure(base_salary="-1").status_code,422)
        self.assertEqual(self.structure(effective_to="2025-01-01").status_code,422)
        self.assertEqual(self.structure(pay_frequency="weekly").status_code,422)
        row=self.structure().json()
        self.assertEqual(self.structure(effective_from="2026-02-01").status_code,409)
        update=self.client.put(f"/payroll/staff-salary/{row['id']}",json={"base_salary":"1200.50"})
        self.assertEqual(update.status_code,200,update.text)
        self.assertEqual(self.generate().json()['gross_amount'],1200.5)
        self.assertEqual(self.client.put(f"/payroll/staff-salary/{row['id']}",json={"base_salary":"2000"}).status_code,409)
        self.assertEqual(self.client.delete(f"/payroll/staff-salary/{row['id']}").status_code,409)

    def test_effective_selection_and_full_month_policy(self):
        self.structure(effective_to="2026-06-30")
        self.structure(base_salary="2000", effective_from="2026-07-01")
        self.assertEqual(self.generate(month=6).json()['gross_amount'],1000.25)
        self.assertEqual(self.generate(month=7).json()['gross_amount'],2000)

    def test_future_expired_and_midmonth_rates_rejected(self):
        self.structure(effective_from="2026-02-15",effective_to="2026-03-10")
        for month in [1,2,3,4]:
            self.assertEqual(self.generate(month=month).status_code,409)
        self.assertEqual(self.client.post('/payroll/generate-all?month=2&year=2026').json()['count'],0)

    def test_bulk_duplicate_and_scope(self):
        self.structure()
        first=self.client.post('/payroll/generate-all?month=1&year=2026').json()
        self.assertEqual(first['count'],1)
        self.assertEqual(self.generate().status_code,409)
        again=self.client.post('/payroll/generate-all?month=1&year=2026').json()
        self.assertEqual(again['count'],0); self.assertEqual(len(again['skipped']),1)
        self.assertEqual(self.db.query(SalaryPayment).count(),1)
        self.assertEqual(self.client.post('/payroll/generate-all?month=1&year=2027').status_code,422)

    def test_payment_record_audit_and_correction(self):
        self.structure(); pid=self.generate().json()['id']
        paid=self.pay(pid)
        self.assertEqual(paid.status_code,200,paid.text)
        self.assertEqual(paid.json()['net_amount'],1010)
        self.assertEqual(paid.json()['recorded_by'],1)
        self.assertEqual(paid.json()['payment_reference'],'CASH-001')
        self.assertEqual(self.pay(pid).status_code,409)
        reversed=self.client.post(f'/payroll/payments/{pid}/reverse',json={'reason':'Wrong reference recorded'})
        self.assertEqual(reversed.status_code,200,reversed.text)
        self.assertEqual(self.pay(pid,payment_reference='CASH-002').status_code,200)
        events=self.client.get(f'/payroll/payments/{pid}/audit').json()
        self.assertEqual([e['action'] for e in events],['generated','paid','reversed','paid'])
        self.assertIn('CASH-001',events[2]['details'])

    def test_invalid_payment_leaves_pending(self):
        self.structure(); pid=self.generate().json()['id']
        for changes in [{'deductions':'2000'},{'bonus':'NaN'},{'payment_reference':' '},{'paid_date':'2100-01-01'},{'payment_method':'invalid'}]:
            self.assertEqual(self.pay(pid,**changes).status_code,422)
            self.db.rollback()
        self.assertEqual(self.db.get(SalaryPayment,pid).status,'pending')
        self.assertEqual(self.db.query(PayrollAudit).count(),1)

    def test_deactivation_does_not_hide_prior_session_debt(self):
        self.structure(); pid=self.generate().json()['id']
        self.client.delete('/employees/1')
        self.assertEqual(self.pay(pid).status_code,200)
        self.assertEqual(len(self.client.get('/payroll/staff/1').json()),1)

    @unittest.skipUnless(os.environ.get('TEST_POSTGRES_URL'),'PostgreSQL locking required')
    def test_concurrent_generation(self):
        self.structure(); barrier=Barrier(2)
        def create(_):
            with Session(self.engine) as db:
                session=db.get(AcademicSession,1)
                barrier.wait(timeout=10)
                try:
                    payroll.generate_salary(SalaryGenerate(employee_id=1,month=1,year=2026),db,self.actor,session)
                    return 200
                except HTTPException as exc: return exc.status_code
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(create,range(2))),[200,409])
        self.assertEqual(self.db.query(SalaryPayment).count(),1)

    @unittest.skipUnless(os.environ.get('TEST_POSTGRES_URL'),'PostgreSQL locking required')
    def test_concurrent_payment(self):
        self.structure(); pid=self.generate().json()['id']; barrier=Barrier(2)
        def pay(_):
            with Session(self.engine) as db:
                barrier.wait(timeout=10)
                try:
                    payroll.pay_salary(pid,SalaryPay(payment_method='cash',payment_reference='CONCURRENT'),db,self.actor)
                    return 200
                except HTTPException as exc: return exc.status_code
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(pay,range(2))),[200,409])
        self.assertEqual(self.db.query(PayrollAudit).filter_by(action='paid').count(),1)

    @unittest.skipUnless(os.environ.get('TEST_POSTGRES_URL'),'PostgreSQL migration required')
    def test_populated_migration_and_duplicate_preflight(self):
        from alembic.operations import Operations
        from alembic.migration import MigrationContext
        from test_fee_postgres_migration import revision_module
        self.structure(); self.generate(); self.db.close()
        with self.engine.begin() as c:
            c.execute(text('DROP TABLE payroll_audit'))
            c.execute(text('ALTER TABLE salary_payments DROP CONSTRAINT uq_payroll_employee_period, DROP COLUMN payment_reference, DROP COLUMN payment_notes, DROP COLUMN recorded_by, DROP COLUMN recorded_at'))
            c.execute(text('ALTER TABLE employees DROP COLUMN organization_member_id CASCADE'))
            c.execute(text('ALTER TABLE organization_members DROP CONSTRAINT uq_member_id_org'))
            migration=revision_module('o14fa036b832')
            c.execute(text("INSERT INTO salary_payments (organization_id,employee_id,salary_id,session_id,month,year,gross_amount,net_amount,status) SELECT organization_id,employee_id,salary_id,session_id,month,year,gross_amount,net_amount,status FROM salary_payments"))
            with Operations.context(MigrationContext.configure(c)):
                with self.assertRaisesRegex(RuntimeError,'Duplicate payroll'): migration.upgrade()
            c.execute(text('DELETE FROM salary_payments WHERE id=(SELECT max(id) FROM salary_payments)'))
            with Operations.context(MigrationContext.configure(c)): migration.upgrade()
            self.assertEqual(c.execute(text('SELECT count(*) FROM salary_payments')).scalar(),1)
            self.assertEqual(str(c.execute(text('SELECT gross_amount FROM salary_payments')).scalar()),'1000.25')
            self.assertTrue(c.execute(text("SELECT relrowsecurity FROM pg_class WHERE oid=to_regclass('payroll_audit')")).scalar())
            with Operations.context(MigrationContext.configure(c)):
                with self.assertRaisesRegex(RuntimeError,'preserved'): migration.downgrade()
