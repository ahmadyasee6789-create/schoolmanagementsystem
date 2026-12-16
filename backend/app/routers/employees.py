from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import Employee, OrganizationMember, User
from app.models.users import Role
from app.routers.auth import get_current_user
from app.schemas.employee import (
    EmployeeCreate, EmployeeDetail, EmployeePage, EmployeeReset, EmployeeResponse,
    EmployeeRole, EmployeeSaved, EmployeeStatus, EmployeeUpdate,
)
from app.services.employee_passwords import temporary_password
from app.services.fee_locks import lock_financial_organization
from app.services.school_registration import AuthValidationRoute
from app.utils.hash import verify_password

router = APIRouter(prefix="/employees", tags=["Employees"], route_class=AuthValidationRoute)


def directory_admin(user=Depends(get_current_user)):
    if not user.org_id or user.org_role != "admin":
        raise HTTPException(403, "Employee management requires a school administrator")
    return user


def lock_directory(db, actor):
    lock_financial_organization(db, actor.org_id)
    active_admin = db.query(OrganizationMember.id).join(User).filter(
        OrganizationMember.organization_id == actor.org_id,
        OrganizationMember.role == "admin",
        OrganizationMember.user_id == actor.id,
        User.is_active.is_(True),
        User.must_change_password.is_(False),
    ).first()
    if not active_admin:
        raise HTTPException(403, "Employee management requires an active administrator")


def find(db, actor, employee_id):
    row = db.query(Employee).filter_by(id=employee_id, organization_id=actor.org_id).first()
    if row is None:
        raise HTTPException(404, "Employee not found")
    return row


def account_for(db, row, *, lock=False):
    if not row.organization_member_id:
        return None, None
    member = db.query(OrganizationMember).filter_by(
        id=row.organization_member_id, organization_id=row.organization_id,
    ).one()
    if member.user_id is None:
        return member, None
    query = db.query(User).filter_by(id=member.user_id)
    if lock:
        query = query.with_for_update()
    return member, query.one()


def require_manageable_account(db, actor, account, role, status, *, reset=False):
    if account.is_superadmin or db.query(OrganizationMember.id).filter_by(user_id=account.id).count() > 1:
        raise HTTPException(409, "This account must be managed by its existing account owner")
    if account.id == actor.id and (reset or role != "admin" or status != "active"):
        raise HTTPException(409, "You cannot reset or remove your own administrator access here")


def describe(row, account, member=None):
    summary = EmployeeResponse.model_validate(row).model_dump()
    if member and member.role in {"admin", "manager", "accountant", "teacher"}:
        summary["role"] = member.role
    return EmployeeDetail(
        **summary,
        government_id=row.government_id,
        address=row.address,
        profile_photo=row.profile_photo,
        created_at=row.created_at,
        updated_at=row.updated_at,
        last_login=account.last_login if account else None,
        has_login=bool(row.login_enabled and account and account.hashed_password and account.is_active),
    )


def commit(db):
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "An account or employee already uses this email") from None


def reject_duplicate_email(db, model, email, exclude_id=None, organization_id=None):
    query = db.query(model.id).filter(func.lower(model.email) == email)
    if organization_id is not None:
        query = query.filter(model.organization_id == organization_id)
    if exclude_id is not None:
        query = query.filter(model.id != exclude_id)
    if query.first():
        raise HTTPException(409, "An account or employee already uses this email")


@router.get("", response_model=list[EmployeeResponse])
def payroll_employee_options(db: Session = Depends(get_db), user=Depends(get_current_user)):
    if not user.org_id or user.org_role not in {"admin", "manager", "accountant"}:
        raise HTTPException(403, "Payroll permission required")
    return db.query(Employee).filter_by(organization_id=user.org_id).order_by(Employee.full_name, Employee.id).all()


@router.get("/access", status_code=204)
def employee_access(user=Depends(directory_admin)):
    return Response(status_code=204)


@router.get("/directory", response_model=EmployeePage)
def employee_directory(
    search: str = Query("", max_length=150),
    role: EmployeeRole | None = None,
    status: EmployeeStatus | None = None,
    page: int = Query(1, ge=1, le=10000),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    user=Depends(directory_admin),
):
    rows = db.query(Employee).filter_by(organization_id=user.org_id)
    if search.strip():
        term = search.strip().lower()
        rows = rows.filter(or_(*(func.lower(field).contains(term, autoescape=True)
                                 for field in (Employee.full_name, Employee.email, Employee.phone))))
    if role:
        rows = rows.outerjoin(OrganizationMember, Employee.organization_member_id == OrganizationMember.id)
        rows = rows.filter(func.lower(func.coalesce(OrganizationMember.role, Employee.role)) == role)
    if status:
        rows = rows.filter(Employee.status == status)
    return {"total": rows.count(), "items": rows.order_by(Employee.full_name, Employee.id)
            .offset((page - 1) * page_size).limit(page_size).all()}


@router.get("/{employee_id}", response_model=EmployeeDetail)
def get_employee(employee_id: int, response: Response, db: Session = Depends(get_db), user=Depends(directory_admin)):
    response.headers["Cache-Control"] = "no-store"
    row = find(db, user, employee_id)
    member, account = account_for(db, row)
    return describe(row, account, member)


def save_employee(db, actor, payload, row):
    if db.get(Role, payload.role) is None:
        if payload.role != "staff":
            raise HTTPException(422, "This employee role is unavailable")
    if payload.login_enabled and payload.role == "staff":
        raise HTTPException(422, "Payroll-only staff cannot have login access")
    if payload.login_enabled and not payload.email:
        raise HTTPException(422, "Email is required when login access is enabled")
    member, account = account_for(db, row, lock=True)
    if row.id and member is None:
        existing = db.query(OrganizationMember).join(User).filter(
            OrganizationMember.organization_id == actor.org_id,
            func.lower(User.email) == payload.email,
        ).first()
        if existing:
            if db.query(Employee.id).filter_by(organization_member_id=existing.id).first():
                raise HTTPException(409, "This login is already linked to an employee")
            member = existing
            account = db.query(User).filter_by(id=existing.user_id).with_for_update().one()
    password = None
    values = payload.model_dump(exclude={"temporary_password"})
    if payload.email:
        reject_duplicate_email(db, Employee, payload.email, row.id, actor.org_id)
        reject_duplicate_email(db, User, payload.email, account.id if account else None)
    if not payload.login_enabled:
        if account:
            account.is_active = False
            account.credential_version = (account.credential_version or 0) + 1
        values = payload.model_dump(exclude={"temporary_password"})
        for key, value in values.items():
            setattr(row, key, value)
        db.add(row)
        db.flush()
        result = EmployeeSaved(employee=describe(row, account, member), temporary_password=None)
        commit(db)
        return result
    if account:
        require_manageable_account(db, actor, account, payload.role, payload.status)
        if payload.temporary_password and account.hashed_password and row.organization_member_id:
            raise HTTPException(422, "Use Reset password for an existing login")
        if account.is_active != (payload.status == "active"):
            account.credential_version = (account.credential_version or 0) + 1
    else:
        account = User()
        db.add(account)
    account.full_name = payload.full_name
    account.email = payload.email
    account.is_active = payload.status == "active"
    if not account.hashed_password:
        password = temporary_password(account, payload.temporary_password)
    try:
        db.flush()
        if not member:
            member = OrganizationMember(organization_id=actor.org_id, user_id=account.id, role=payload.role)
            db.add(member)
        member.user_id = account.id
        member.role = payload.role
        db.flush()
        row.organization_member_id = member.id
        for key, value in values.items():
            setattr(row, key, value)
        db.add(row)
        db.flush()
        result = EmployeeSaved(employee=describe(row, account, member), temporary_password=password)
        commit(db)
        return result
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "An account or employee already uses this email") from None


@router.post("", response_model=EmployeeSaved, status_code=201)
def create_employee(payload: EmployeeCreate, response: Response, db: Session = Depends(get_db), user=Depends(directory_admin)):
    response.headers["Cache-Control"] = "no-store"
    lock_directory(db, user)
    return save_employee(db, user, payload, Employee(organization_id=user.org_id))


@router.put("/{employee_id}", response_model=EmployeeSaved)
def update_employee(employee_id: int, payload: EmployeeUpdate, response: Response,
                    db: Session = Depends(get_db), user=Depends(directory_admin)):
    response.headers["Cache-Control"] = "no-store"
    lock_directory(db, user)
    return save_employee(db, user, payload, find(db, user, employee_id))


@router.post("/{employee_id}/reset-password")
def reset_employee_password(employee_id: int, payload: EmployeeReset, response: Response,
                            db: Session = Depends(get_db), user=Depends(directory_admin)):
    response.headers["Cache-Control"] = "no-store"
    lock_directory(db, user)
    admin = db.get(User, user.id)
    if not verify_password(payload.current_password, admin.hashed_password):
        raise HTTPException(403, "Your current password is incorrect")
    row = find(db, user, employee_id)
    member, account = account_for(db, row, lock=True)
    if not account or not account.hashed_password:
        raise HTTPException(409, "Create the employee login by editing the employee first")
    require_manageable_account(db, user, account, member.role, row.status, reset=True)
    password = temporary_password(account)
    commit(db)
    return {"temporary_password": password}


@router.delete("/{employee_id}", status_code=204)
def delete_employee(employee_id: int, db: Session = Depends(get_db), user=Depends(directory_admin)):
    lock_directory(db, user)
    row = find(db, user, employee_id)
    member, account = account_for(db, row, lock=True)
    if account:
        require_manageable_account(db, user, account, member.role, "inactive")
        account.is_active = False
        account.credential_version = (account.credential_version or 0) + 1
    row.status = "inactive"
    commit(db)
    return Response(status_code=204)
