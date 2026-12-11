from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from app.db.session import get_db
from app.schemas.employee import EmployeeCreate, EmployeeUpdate, EmployeeResponse
from app.routers.auth import get_current_user
from app.models import OrganizationMember, User, Employee
from app.services.fee_locks import lock_financial_organization

router = APIRouter(prefix="/employees", tags=["Employees"])

def access(user, write=False):
    roles = {"admin"} if write else {"admin", "manager", "accountant"}
    if not user.org_id or user.org_role not in roles:
        raise HTTPException(403, "Employee management permission required")

def find(db, user, employee_id):
    row = db.query(Employee).filter_by(id=employee_id, organization_id=user.org_id).first()
    if row is None:
        raise HTTPException(404, "Employee not found")
    return row

def validate(db, user, values, employee_id=None):
    member_id = values.get("organization_member_id")
    if member_id is not None:
        member = db.query(OrganizationMember).join(User).filter(
            OrganizationMember.id == member_id, OrganizationMember.organization_id == user.org_id,
            User.is_active.is_(True)).first()
        if not member:
            raise HTTPException(404, "Active organization member not found")
        if db.query(Employee).filter(Employee.organization_member_id == member_id, Employee.id != employee_id).first():
            raise HTTPException(409, "Member already linked to an employee")
    if values.get("email") and db.query(Employee).filter(Employee.organization_id == user.org_id,
            Employee.email == values["email"], Employee.id != employee_id).first():
        raise HTTPException(409, "Employee email already exists")

def save(db, row):
    try:
        db.commit()
        db.refresh(row)
        return row
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Employee conflicts with an existing record")

@router.get("", response_model=list[EmployeeResponse])
def get_employees(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    access(current_user)
    return db.query(Employee).filter_by(organization_id=current_user.org_id).order_by(Employee.full_name, Employee.id).all()

@router.get("/member-options")
def member_options(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    access(current_user, True)
    return [{"id": m.id, "full_name": u.full_name, "role": m.role} for m, u in db.query(OrganizationMember, User).join(User).filter(
        OrganizationMember.organization_id == current_user.org_id, User.is_active.is_(True)).all()]

@router.get("/{employee_id}", response_model=EmployeeResponse)
def get_employee(employee_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    access(current_user)
    return find(db, current_user, employee_id)

@router.post("", response_model=EmployeeResponse, status_code=201)
def create_employee(payload: EmployeeCreate, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    access(current_user, True)
    lock_financial_organization(db, current_user.org_id)
    values = payload.model_dump()
    validate(db, current_user, values)
    row = Employee(organization_id=current_user.org_id, **values)
    db.add(row)
    return save(db, row)

@router.put("/{employee_id}", response_model=EmployeeResponse)
def update_employee(employee_id: int, payload: EmployeeUpdate, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    access(current_user, True)
    lock_financial_organization(db, current_user.org_id)
    row = find(db, current_user, employee_id)
    values = payload.model_dump(exclude_unset=True)
    validate(db, current_user, values, row.id)
    for field, value in values.items():
        setattr(row, field, value)
    return save(db, row)

@router.delete("/{employee_id}", status_code=204)
def delete_employee(employee_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    access(current_user, True)
    lock_financial_organization(db, current_user.org_id)
    row = find(db, current_user, employee_id)
    row.status = "inactive"
    save(db, row)
