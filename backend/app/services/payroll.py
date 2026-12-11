"""Monthly payroll: one full-month rate; no implicit proration or bank transfer."""
import calendar
import json
from decimal import Decimal
from fastapi import HTTPException
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from app.models.employee import Employee
from app.models.staff_salary import StaffSalary
from app.models.salary_payments import SalaryPayment, PayrollAudit
from datetime import date


def employee_for(db, org_id, employee_id):
    row = db.query(Employee).filter_by(id=employee_id, organization_id=org_id).populate_existing().first()
    if not row:
        raise HTTPException(404, "Employee not found")
    return row


def period_bounds(month, year, session, org_id):
    if not 1 <= month <= 12 or not 2000 <= year <= 2100:
        raise HTTPException(422, "Invalid payroll period")
    start, end = date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1])
    if session.organization_id != org_id or start < session.start_date or end > session.end_date:
        raise HTTPException(422, "Payroll month must fall entirely within the selected academic session")
    return start, end


def check_structure(db, org_id, employee_id, start, end, exclude=None):
    if end and end < start:
        raise HTTPException(422, "Effective to precedes effective from")
    q = db.query(StaffSalary).filter(StaffSalary.organization_id == org_id,
        StaffSalary.employee_id == employee_id,
        StaffSalary.effective_from <= (end or date.max),
        or_(StaffSalary.effective_to.is_(None), StaffSalary.effective_to >= start))
    if exclude is not None:
        q = q.filter(StaffSalary.id != exclude)
    if q.first():
        raise HTTPException(409, "Salary periods overlap; close the previous period before adding another")


def amounts(base, bonus=Decimal("0"), deductions=Decimal("0")):
    values = [Decimal(str(v)) for v in (base, bonus, deductions)]
    if any(not v.is_finite() or v < 0 or v > Decimal("99999999.99") or v != v.quantize(Decimal("0.01")) for v in values):
        raise HTTPException(422, "Invalid salary amount")
    gross = values[0] + values[1]
    net = gross - values[2]
    if not 0 <= net <= Decimal("99999999.99") or gross > Decimal("99999999.99"):
        raise HTTPException(422, "Salary payment must have a valid nonnegative net amount")
    return net


def audit(db, user, payment, action, details):
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Payroll record conflicts with an existing record") from exc
    db.add(PayrollAudit(organization_id=user.org_id, payment_id=payment.id,
        actor_id=user.id, action=action, details=json.dumps(details, default=str)))


def generate(db, user, employee, session, month, year):
    start, end = period_bounds(month, year, session, user.org_id)
    if employee.status != "active":
        raise HTTPException(409, "Employee is inactive")
    if employee.joining_date and employee.joining_date > start:
        raise HTTPException(409, "Joining date requires a proration decision for this month")
    if db.query(SalaryPayment).filter_by(organization_id=user.org_id, employee_id=employee.id,
            session_id=session.id, month=month, year=year).first():
        raise HTTPException(409, "Salary already generated")
    structures = db.query(StaffSalary).filter(StaffSalary.organization_id == user.org_id,
        StaffSalary.employee_id == employee.id, StaffSalary.effective_from <= end,
        or_(StaffSalary.effective_to.is_(None), StaffSalary.effective_to >= start)).all()
    if len(structures) != 1:
        raise HTTPException(409, "Exactly one salary structure must cover the entire month")
    rate = structures[0]
    if rate.pay_frequency != "monthly" or rate.effective_from > start or (rate.effective_to and rate.effective_to < end):
        raise HTTPException(409, "A monthly salary structure covering the full month is required; proration is not configured")
    payment = SalaryPayment(organization_id=user.org_id, employee_id=employee.id, salary_id=rate.id,
        session_id=session.id, month=month, year=year, gross_amount=rate.base_salary,
        bonus=Decimal("0"), deductions=Decimal("0"), net_amount=amounts(rate.base_salary), status="pending")
    db.add(payment)
    return payment
