from datetime import date, datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload
from sqlalchemy.exc import IntegrityError
from app.services.fee_locks import lock_financial_organization
from app.models.attendance import Attendance
from app.models.fee_yearly_discount import FeeYearlyDiscount

from app.db.session import get_db
from app.models.academic_session import AcademicSession
from app.models.classroom import Classroom, Grade
from app.models.student_enrollment import StudentEnrollment
from app.models.student_fee import StudentFee
from app.models.students import Student
from app.models.student_withdrawal import StudentWithdrawal, StudentWithdrawalAudit, StudentWithdrawalClearance
from app.routers.auth import get_current_user
from app.schemas.student_withdrawal import ClearanceUpdate, WithdrawalCreate, WithdrawalReverse

router = APIRouter(prefix="/students", tags=["Student Withdrawals"])


def admin(user):
    if user.org_role != "admin":
        raise HTTPException(403, "Only school administrators can manage withdrawals")


def balances_for(db, org_id, student_ids):
    if not student_ids:
        return {}
    discounts = db.query(FeeYearlyDiscount.student_fee_id.label("fee_id"),
                         func.sum(FeeYearlyDiscount.amount).label("amount")).group_by(FeeYearlyDiscount.student_fee_id).subquery()
    rows = db.query(StudentFee.student_id, StudentFee.session_id,
                    func.sum(StudentFee.final_amount - StudentFee.paid_amount - func.coalesce(discounts.c.amount, 0))).outerjoin(
                        discounts, discounts.c.fee_id == StudentFee.id).filter(
                            StudentFee.organization_id == org_id, StudentFee.student_id.in_(student_ids)).group_by(
                                StudentFee.student_id, StudentFee.session_id).all()
    return {(sid, session): float(amount) for sid, session, amount in rows}


def serialize(db, row, balances=None):
    student, enrollment = row.student, row.enrollment
    classroom = enrollment.classroom
    return {
        "id": row.id, "student_id": student.id, "student_name": f"{student.first_name} {student.last_name or ''}".strip(),
        "admission_no": student.admission_no, "enrollment_id": enrollment.id,
        "session_id": enrollment.session_id, "session_name": enrollment.session.name,
        "classroom_id": enrollment.classroom_id,
        "class_name": f"{classroom.grade.name} {classroom.section}" if classroom else None,
        "withdrawal_date": row.withdrawal_date, "last_attendance_date": row.last_attendance_date,
        "reason": row.reason, "destination_school": row.destination_school, "remarks": row.remarks,
        "status": row.status, "outstanding_balance": (balances or {}).get((student.id, enrollment.session_id), 0),
        "approved_by": row.approved_by, "approved_at": row.approved_at,
        "reversed_by": row.reversed_by, "reversed_at": row.reversed_at, "reversal_reason": row.reversal_reason,
        "clearance": {
            "fee_cleared": row.clearance.fee_cleared, "library_cleared": row.clearance.library_cleared,
            "documents_cleared": row.clearance.documents_cleared,
            "administrative_remarks": row.clearance.administrative_remarks,
            "checked_by": row.clearance.checked_by, "checked_at": row.clearance.checked_at,
        },
    }


def get_withdrawal(db, withdrawal_id, org_id, lock=False):
    row = db.query(StudentWithdrawal).options(
        joinedload(StudentWithdrawal.student), joinedload(StudentWithdrawal.enrollment).joinedload(StudentEnrollment.session),
        joinedload(StudentWithdrawal.enrollment).joinedload(StudentEnrollment.classroom).joinedload(Classroom.grade),
        joinedload(StudentWithdrawal.clearance),
    ).filter(StudentWithdrawal.id == withdrawal_id, StudentWithdrawal.organization_id == org_id)
    if lock:
        row = row.populate_existing().with_for_update(of=StudentWithdrawal)
    row = row.first()
    if row is None:
        raise HTTPException(404, "Withdrawal not found")
    return row


@router.get("/withdrawals")
def list_withdrawals(page: int = Query(1, ge=1), limit: int = Query(20, ge=1, le=100), search: str | None = None,
                     session_id: int | None = None, classroom_id: int | None = None, reason: str | None = None,
                     status: str | None = Query(None, pattern="^(withdrawn|reversed)$"),
                     date_from: date | None = None, date_to: date | None = None,
                     db: Session = Depends(get_db), user=Depends(get_current_user)):
    admin(user)
    if date_from and date_to and date_from > date_to:
        raise HTTPException(422, "Start date must be on or before end date")
    q = db.query(StudentWithdrawal).join(StudentWithdrawal.student).join(StudentWithdrawal.enrollment).filter(
        StudentWithdrawal.organization_id == user.org_id)
    if search:
        term = f"%{search.strip()}%"
        q = q.filter(or_((Student.first_name + " " + func.coalesce(Student.last_name, "")).ilike(term), Student.admission_no.ilike(term)))
    if session_id: q = q.filter(StudentEnrollment.session_id == session_id)
    if classroom_id: q = q.filter(StudentEnrollment.classroom_id == classroom_id)
    if reason: q = q.filter(StudentWithdrawal.reason == reason)
    if status: q = q.filter(StudentWithdrawal.status == status)
    if date_from: q = q.filter(StudentWithdrawal.withdrawal_date >= date_from)
    if date_to: q = q.filter(StudentWithdrawal.withdrawal_date <= date_to)
    total = q.count()
    items = q.options(joinedload(StudentWithdrawal.student), joinedload(StudentWithdrawal.enrollment).joinedload(StudentEnrollment.session),
        joinedload(StudentWithdrawal.enrollment).joinedload(StudentEnrollment.classroom).joinedload(Classroom.grade),
        joinedload(StudentWithdrawal.clearance)).order_by(StudentWithdrawal.withdrawal_date.desc(), StudentWithdrawal.id.desc()).offset((page - 1) * limit).limit(limit).all()
    counts = db.query(StudentWithdrawal.status, func.count(func.distinct(StudentWithdrawal.student_id))).filter(StudentWithdrawal.organization_id == user.org_id).group_by(StudentWithdrawal.status).all()
    active_session = db.query(AcademicSession).filter_by(organization_id=user.org_id, is_active=True).first()
    current_count = db.query(func.count(StudentWithdrawal.id)).join(StudentEnrollment).filter(
        StudentWithdrawal.organization_id == user.org_id, StudentEnrollment.session_id == (active_session.id if active_session else -1), StudentWithdrawal.status == "withdrawn").scalar()
    balances = balances_for(db, user.org_id, [row.student_id for row in items])
    return {"items": [serialize(db, row, balances) for row in items], "total": total, "page": page,
            "total_pages": max(1, (total + limit - 1) // limit), "summary": {
                "total_withdrawn": sum(n for state, n in counts if state == "withdrawn"),
                "current_session": current_count or 0, "pending": 0,
                "transfers": db.query(func.count(StudentWithdrawal.id)).filter(StudentWithdrawal.organization_id == user.org_id,
                    StudentWithdrawal.status == "withdrawn", StudentWithdrawal.reason == "Transfer to another school").scalar() or 0}}


@router.get("/withdrawals/eligible-students")
def eligible_students(session_id: int | None = None, classroom_id: int | None = None, search: str | None = None, page: int = Query(1, ge=1), limit: int = Query(20, ge=1, le=100),
                      db: Session = Depends(get_db), user=Depends(get_current_user)):
    admin(user)
    q = db.query(Student, StudentEnrollment, Classroom, Grade, AcademicSession).join(StudentEnrollment, StudentEnrollment.student_id == Student.id).join(
        Classroom, Classroom.id == StudentEnrollment.classroom_id).join(Grade, Grade.id == Classroom.grade_id).join(AcademicSession, AcademicSession.id == StudentEnrollment.session_id).filter(
            Student.organization_id == user.org_id, Classroom.organization_id == user.org_id, AcademicSession.organization_id == user.org_id,
            Grade.organization_id == user.org_id, Classroom.academic_year_id == StudentEnrollment.session_id,
            Student.is_active.is_(True), StudentEnrollment.is_active.is_(True), StudentEnrollment.withdrawal_date.is_(None))
    if session_id: q = q.filter(StudentEnrollment.session_id == session_id)
    if classroom_id is not None:
        q = q.filter(StudentEnrollment.classroom_id == classroom_id)
    if search:
        term = f"%{search.strip()}%"; q = q.filter(or_((Student.first_name + " " + func.coalesce(Student.last_name, "")).ilike(term), Student.admission_no.ilike(term)))
    total = q.count()
    records = q.order_by(Student.first_name, Student.last_name, StudentEnrollment.id).offset((page - 1) * limit).limit(limit).all()
    balances = balances_for(db, user.org_id, [s.id for s, *_ in records])
    return {"items": [{"student_id": s.id, "student_name": f"{s.first_name} {s.last_name or ''}".strip(), "admission_no": s.admission_no,
        "roll_number": e.roll_number,
        "enrollment_id": e.id, "session_id": e.session_id, "session_name": sess.name, "classroom_id": c.id,
        "class_name": f"{g.name} {c.section}", "outstanding_balance": balances.get((s.id, e.session_id), 0)} for s, e, c, g, sess in records], "total": total, "page": page, "total_pages": max(1, (total + limit - 1) // limit)}


@router.get("/withdrawals/{withdrawal_id}")
def withdrawal_detail(withdrawal_id: int, db: Session = Depends(get_db), user=Depends(get_current_user)):
    admin(user); row = get_withdrawal(db, withdrawal_id, user.org_id)
    result = serialize(db, row, balances_for(db, user.org_id, [row.student_id]))
    result["audit"] = [{"id": e.id, "action": e.action, "details": e.details, "actor_id": e.actor_id, "created_at": e.created_at} for e in row.events]
    return result


@router.post("/{student_id}/withdrawal", status_code=201)
def create_withdrawal(student_id: int, data: WithdrawalCreate, db: Session = Depends(get_db), user=Depends(get_current_user)):
    admin(user)
    try:
        lock_financial_organization(db, user.org_id)
        enrollment = db.query(StudentEnrollment).join(Student, Student.id == StudentEnrollment.student_id).join(
            AcademicSession, AcademicSession.id == StudentEnrollment.session_id).join(Classroom, Classroom.id == StudentEnrollment.classroom_id).join(Grade, Grade.id == Classroom.grade_id).filter(
            StudentEnrollment.id == data.enrollment_id, StudentEnrollment.student_id == student_id,
            Student.organization_id == user.org_id, Classroom.organization_id == user.org_id, AcademicSession.organization_id == user.org_id,
            Grade.organization_id == user.org_id, Classroom.academic_year_id == StudentEnrollment.session_id,
        ).populate_existing().with_for_update(of=StudentEnrollment).first()
        if not enrollment: raise HTTPException(404, "Student enrollment not found")
        if not enrollment.is_active or enrollment.withdrawal_date: raise HTTPException(409, "Enrollment is already inactive or withdrawn")
        if data.withdrawal_date < enrollment.enrollment_date: raise HTTPException(422, "Withdrawal date cannot be before enrollment")
        if not enrollment.student.is_active:
            raise HTTPException(409, "Student profile is inactive")
        if not enrollment.session.start_date <= data.withdrawal_date <= enrollment.session.end_date:
            raise HTTPException(422, "Withdrawal date must be within the enrollment session")
        if data.last_attendance_date and data.last_attendance_date < enrollment.enrollment_date:
            raise HTTPException(422, "Last attendance cannot be before enrollment")
        if db.query(Attendance.id).filter(Attendance.student_id == student_id, Attendance.session_id == enrollment.session_id,
                                         Attendance.date > data.withdrawal_date).first():
            raise HTTPException(409, "Attendance exists after this withdrawal date")
        if db.query(StudentWithdrawal.id).filter_by(enrollment_id=enrollment.id, status="withdrawn").first(): raise HTTPException(409, "A withdrawal already exists for this enrollment")
        row = StudentWithdrawal(organization_id=user.org_id, student_id=student_id, enrollment_id=enrollment.id,
            withdrawal_date=data.withdrawal_date, last_attendance_date=data.last_attendance_date, reason=data.reason.strip(),
            destination_school=data.destination_school, remarks=data.remarks, status="withdrawn", approved_by=user.id)
        enrollment.withdrawal_date = data.withdrawal_date
        enrollment.is_active = False
        db.add(row); db.flush()
        db.add(StudentWithdrawalClearance(withdrawal_id=row.id))
        db.add(StudentWithdrawalAudit(withdrawal_id=row.id, organization_id=user.org_id, actor_id=user.id,
            action="created", details=f"Withdrawal recorded for {data.withdrawal_date.isoformat()}"))
        db.commit()
        return {"id": row.id, "message": "Withdrawal recorded"}
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Withdrawal conflicted with another operation") from exc
    except HTTPException:
        db.rollback(); raise
    except Exception:
        db.rollback(); raise


@router.post("/withdrawals/{withdrawal_id}/reverse")
def reverse_withdrawal(withdrawal_id: int, data: WithdrawalReverse, db: Session = Depends(get_db), user=Depends(get_current_user)):
    admin(user)
    try:
        lock_financial_organization(db, user.org_id)
        row = get_withdrawal(db, withdrawal_id, user.org_id, lock=True)
        if row.status != "withdrawn": raise HTTPException(409, "Withdrawal has already been reversed")
        enrollment = db.query(StudentEnrollment).filter_by(id=row.enrollment_id, student_id=row.student_id).with_for_update().first()
        if enrollment.is_active or enrollment.withdrawal_date != row.withdrawal_date:
            raise HTTPException(409, "Enrollment changed since withdrawal")
        conflict = db.query(StudentEnrollment.id).filter(StudentEnrollment.student_id == row.student_id,
            StudentEnrollment.session_id == enrollment.session_id, StudentEnrollment.id != enrollment.id,
            StudentEnrollment.is_active.is_(True)).first()
        if conflict: raise HTTPException(409, "Another active enrollment exists for this session")
        enrollment.is_active = True; enrollment.withdrawal_date = None
        row.status = "reversed"; row.reversed_by = user.id; row.reversed_at = datetime.now(timezone.utc); row.reversal_reason = data.reversal_reason.strip()
        db.add(StudentWithdrawalAudit(withdrawal_id=row.id, organization_id=user.org_id, actor_id=user.id,
            action="reversed", details=row.reversal_reason))
        db.commit(); return {"message": "Withdrawal reversed"}
    except HTTPException:
        db.rollback(); raise
    except Exception:
        db.rollback(); raise


@router.get("/withdrawals/{withdrawal_id}/clearance")
def get_clearance(withdrawal_id: int, db: Session = Depends(get_db), user=Depends(get_current_user)):
    admin(user); row = get_withdrawal(db, withdrawal_id, user.org_id); return row.clearance


@router.patch("/withdrawals/{withdrawal_id}/clearance")
def update_clearance(withdrawal_id: int, data: ClearanceUpdate, db: Session = Depends(get_db), user=Depends(get_current_user)):
    admin(user)
    try:
        lock_financial_organization(db, user.org_id)
        row = get_withdrawal(db, withdrawal_id, user.org_id, lock=True)
        clearance = row.clearance
        if data.fee_cleared and balances_for(db, user.org_id, [row.student_id]).get((row.student_id, row.enrollment.session_id), 0) > 0:
            raise HTTPException(409, "Outstanding fees must be settled before fee clearance")
        clearance.fee_cleared = data.fee_cleared; clearance.library_cleared = data.library_cleared
        clearance.documents_cleared = data.documents_cleared; clearance.administrative_remarks = data.administrative_remarks
        clearance.checked_by = user.id; clearance.checked_at = datetime.now(timezone.utc)
        db.add(StudentWithdrawalAudit(withdrawal_id=row.id, organization_id=user.org_id, actor_id=user.id,
            action="clearance_updated", details="Clearance statuses updated"))
        db.commit(); db.refresh(clearance); return clearance
    except Exception:
        db.rollback(); raise
