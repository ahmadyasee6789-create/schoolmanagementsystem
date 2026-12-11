from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from app.db.session import get_db
from app.routers.auth import get_current_user
from app.dependencies import get_active_session
from app.financial_permissions import require_financial_permission
from app.models.employee import Employee
from app.models.staff_salary import StaffSalary
from app.models.salary_payments import SalaryPayment, PayrollAudit
from app.schemas.payroll import StaffSalaryCreate, StaffSalaryUpdate, StaffSalaryResponse, SalaryGenerate, SalaryPay, SalaryPaymentResponse, PaymentReversal
from app.services.fee_locks import lock_financial_organization
from app.services import payroll as service


def require_payroll_access(current_user=Depends(get_current_user)):
    require_financial_permission(current_user, "view_fees")

router = APIRouter(prefix="/payroll", tags=["Payroll"], dependencies=[Depends(require_payroll_access)])


def commit(db):
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Payroll record conflicts with an existing record; reload before retrying")


def salary_for(db, user, salary_id):
    row = db.query(StaffSalary).filter_by(id=salary_id, organization_id=user.org_id).populate_existing().first()
    if not row:
        raise HTTPException(404, "Salary structure not found")
    return row


@router.get("/salaries", response_model=list[SalaryPaymentResponse])
def get_all_salaries(month: int, year: int, db: Session = Depends(get_db), current_user=Depends(get_current_user), active_session=Depends(get_active_session)):
    return db.query(SalaryPayment).filter_by(organization_id=current_user.org_id, month=month, year=year, session_id=active_session.id).all()


@router.get("/staff-salaries", response_model=list[StaffSalaryResponse])
def get_all_staff_salaries(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return db.query(StaffSalary).filter_by(organization_id=current_user.org_id).order_by(StaffSalary.effective_from.desc()).all()


@router.post("/staff-salary", response_model=StaffSalaryResponse, status_code=201)
def create_staff_salary(payload: StaffSalaryCreate, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    lock_financial_organization(db, current_user.org_id)
    employee = service.employee_for(db, current_user.org_id, payload.employee_id)
    if employee.status != "active":
        raise HTTPException(409, "Employee is inactive")
    service.check_structure(db, current_user.org_id, employee.id, payload.effective_from, payload.effective_to)
    row = StaffSalary(organization_id=current_user.org_id, **payload.model_dump())
    db.add(row)
    commit(db)
    return row


@router.put("/staff-salary/{salary_id}", response_model=StaffSalaryResponse)
def update_staff_salary(salary_id: int, payload: StaffSalaryUpdate, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    lock_financial_organization(db, current_user.org_id)
    row = salary_for(db, current_user, salary_id)
    values = payload.model_dump(exclude_unset=True)
    used = db.query(SalaryPayment).filter_by(salary_id=row.id).all()
    if used and any(key in values and values[key] != getattr(row, key) for key in ("base_salary", "pay_frequency")):
        raise HTTPException(409, "Used salary amounts are immutable; close this period and create a new structure")
    end = values.get("effective_to", row.effective_to)
    if end and any(service.period_bounds(p.month, p.year, p.session, current_user.org_id)[1] > end for p in used):
        raise HTTPException(409, "End date would exclude previously generated payroll")
    service.check_structure(db, current_user.org_id, row.employee_id, row.effective_from, end, row.id)
    for key, value in values.items():
        setattr(row, key, value)
    commit(db)
    return row


@router.delete("/staff-salary/{salary_id}")
def delete_staff_salary(salary_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    salary_for(db, current_user, salary_id)
    raise HTTPException(409, "Salary history is preserved; close the effective period instead of deleting")


@router.post("/generate", response_model=SalaryPaymentResponse)
def generate_salary(payload: SalaryGenerate, db: Session = Depends(get_db), current_user=Depends(get_current_user), active_session=Depends(get_active_session)):
    lock_financial_organization(db, current_user.org_id)
    row = service.generate(db, current_user, service.employee_for(db, current_user.org_id, payload.employee_id), active_session, payload.month, payload.year)
    audit_generation(db, current_user, row)
    commit(db)
    return row


@router.post("/generate-all")
def generate_all_salaries(month: int, year: int, db: Session = Depends(get_db), current_user=Depends(get_current_user), active_session=Depends(get_active_session)):
    lock_financial_organization(db, current_user.org_id)
    service.period_bounds(month, year, active_session, current_user.org_id)
    employees = db.query(Employee).filter_by(organization_id=current_user.org_id, status="active").populate_existing().all()
    count, skipped = 0, []
    for employee in employees:
        try:
            row = service.generate(db, current_user, employee, active_session, month, year)
        except HTTPException as exc:
            skipped.append({"employee_id": employee.id, "reason": exc.detail})
            continue
        audit_generation(db, current_user, row)
        count += 1
    commit(db)
    return {"message": f"Generated {count} payroll records; skipped {len(skipped)}", "count": count, "skipped": skipped}


def audit_generation(db, user, row):
    service.audit(db, user, row, "generated", {
        "base_salary": row.gross_amount, "month": row.month, "year": row.year,
    })


def payment_for(db, user, payment_id):
    row = db.query(SalaryPayment).filter_by(id=payment_id, organization_id=user.org_id).populate_existing().with_for_update().first()
    if not row:
        raise HTTPException(404, "Salary payment not found")
    return row


@router.post("/pay/{payment_id}", response_model=SalaryPaymentResponse)
def pay_salary(payment_id: int, payload: SalaryPay, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    lock_financial_organization(db, current_user.org_id)
    row = payment_for(db, current_user, payment_id)
    if row.status != "pending":
        raise HTTPException(409, "Only pending salary payments can be recorded")
    row.net_amount = service.amounts(row.gross_amount, payload.bonus or 0, payload.deductions or 0)
    row.bonus, row.deductions = payload.bonus or 0, payload.deductions or 0
    row.payment_method, row.paid_date = payload.payment_method, payload.paid_date
    row.payment_reference, row.payment_notes = payload.payment_reference.strip(), payload.payment_notes
    if not row.payment_reference:
        raise HTTPException(422, "Payment reference is required")
    row.recorded_by, row.recorded_at = current_user.id, datetime.now(timezone.utc)
    row.status = "paid"
    service.audit(db, current_user, row, "paid", {**payload.model_dump(), "base_salary": row.gross_amount, "net_amount": row.net_amount, "manual_record": True})
    commit(db)
    return row


@router.post("/payments/{payment_id}/reverse", response_model=SalaryPaymentResponse)
def reverse_payment(payment_id: int, payload: PaymentReversal, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    if current_user.org_role != "admin":
        raise HTTPException(403, "Admin approval required for payment correction")
    lock_financial_organization(db, current_user.org_id)
    row = payment_for(db, current_user, payment_id)
    if row.status != "paid":
        raise HTTPException(409, "Only paid records can be reversed")
    if not payload.reason.strip():
        raise HTTPException(422, "Correction reason is required")
    service.audit(db, current_user, row, "reversed", {"reason": payload.reason, "reference": row.payment_reference,
        "paid_date": row.paid_date, "method": row.payment_method, "net_amount": row.net_amount, "recorded_by": row.recorded_by, "notes": row.payment_notes})
    row.status = "pending"
    row.paid_date = row.payment_reference = row.payment_method = row.payment_notes = row.recorded_by = row.recorded_at = None
    commit(db)
    return row


@router.get("/payments/{payment_id}/audit")
def payment_audit(payment_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    if not db.query(SalaryPayment).filter_by(id=payment_id, organization_id=current_user.org_id).first():
        raise HTTPException(404, "Salary payment not found")
    return db.query(PayrollAudit).filter_by(payment_id=payment_id, organization_id=current_user.org_id).order_by(PayrollAudit.id).all()


@router.get("/staff/{employee_id}", response_model=list[SalaryPaymentResponse])
def staff_salary_history(employee_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    service.employee_for(db, current_user.org_id, employee_id)
    return db.query(SalaryPayment).filter_by(employee_id=employee_id, organization_id=current_user.org_id).order_by(SalaryPayment.year.desc(), SalaryPayment.month.desc()).all()


@router.get("/pending", response_model=list[SalaryPaymentResponse])
def pending_salaries(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return db.query(SalaryPayment).filter_by(organization_id=current_user.org_id, status="pending").all()
