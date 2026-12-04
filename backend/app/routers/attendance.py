# app/routers/attendance.py
from datetime import date
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.routers.auth import get_current_user
from app.models.classroom import Classroom
from app.models.attendance import Attendance
from app.models.students import Student
from app.models.student_enrollment import StudentEnrollment
from app.schemas.attendence import AttendanceCreate
from app.models.users import OrganizationMember
from app.dependencies import get_active_session
router = APIRouter(prefix="/attendance", tags=["Attendance"])


# -------------------------------------------------------------------
# HELPERS
# -------------------------------------------------------------------
def validate_teacher_class(user_id: int, class_id: int, db: Session):
    """Raise 403 if the teacher (by user_id) is not assigned to the given class."""
    assigned = (
        db.query(Classroom)
        .join(OrganizationMember, Classroom.class_teacher_member_id == OrganizationMember.id)
        .filter(
            Classroom.id == class_id,
            OrganizationMember.user_id == user_id,
        )
        .first()
    )
    if not assigned:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not assigned to this class")


def get_enrolled_students(class_id: int, db: Session) -> List[Student]:
    """Return all actively enrolled students for a class."""
    return (
        db.query(Student)
        .join(StudentEnrollment, Student.id == StudentEnrollment.student_id)
        .filter(
            StudentEnrollment.classroom_id == class_id,
            StudentEnrollment.is_active == True,
        )
        .all()
    )


# -------------------------------------------------------------------
# MARK / UPDATE ATTENDANCE
# -------------------------------------------------------------------
@router.post("", status_code=status.HTTP_200_OK)
def mark_attendance(
    data: List[AttendanceCreate],
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
    active_session=Depends(get_active_session)
):
    if not data:
        raise HTTPException(400, "No attendance data provided")
    if current_user.org_role not in {"admin", "manager", "teacher"}:
        raise HTTPException(403, "Attendance write access required")
    from app.services.fee_locks import lock_financial_organization
    try:
        lock_financial_organization(db, current_user.org_id)
        # Validate the whole batch before touching any records.
        seen = set()
        for record in data:
            key = (record.student_id, record.class_id, record.date)
            if key in seen:
                raise HTTPException(422, "Duplicate student attendance in batch")
            seen.add(key)
            classroom = db.query(Classroom).filter_by(id=record.class_id, organization_id=current_user.org_id,
                                                      academic_year_id=active_session.id).first()
            if not classroom:
                raise HTTPException(404, "Class not found")
            if current_user.org_role == "teacher":
                validate_teacher_class(current_user.id, record.class_id, db)
            enrollment = db.query(StudentEnrollment).join(Student).filter(
                Student.id == record.student_id, Student.organization_id == current_user.org_id,
                StudentEnrollment.classroom_id == record.class_id, StudentEnrollment.session_id == active_session.id,
            ).populate_existing().first()
            if not enrollment:
                raise HTTPException(404, "Student is not enrolled in this class and session")
            if not enrollment.enrollment_date <= record.date <= active_session.end_date:
                raise HTTPException(422, "Attendance date is outside enrollment")
            if record.date < active_session.start_date:
                raise HTTPException(422, "Attendance date is outside academic session")
            if enrollment.withdrawal_date and record.date > enrollment.withdrawal_date:
                raise HTTPException(409, "Attendance cannot be recorded after the student's withdrawal date")
            if not enrollment.is_active and not enrollment.withdrawal_date:
                raise HTTPException(409, "Attendance cannot be recorded for an inactive enrollment")
        for record in data:
            existing = db.query(Attendance).filter_by(student_id=record.student_id, class_id=record.class_id,
                                                       date=record.date, session_id=active_session.id).first()
            if existing:
                existing.status = record.status
            else:
                db.add(Attendance(student_id=record.student_id, class_id=record.class_id,
                                  date=record.date, session_id=active_session.id, status=record.status))
        db.commit()
        return {"message": "Attendance saved successfully"}
    except Exception:
        db.rollback()
        raise


# -------------------------------------------------------------------
# GET ATTENDANCE (or student list if none recorded yet)
# -------------------------------------------------------------------
@router.get("", status_code=status.HTTP_200_OK)
def get_attendance(
    class_id: int,
    attendance_date: date,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
    active_session=Depends(get_active_session)
):
    classroom = db.query(Classroom).filter_by(id=class_id, organization_id=current_user.org_id,
                                              academic_year_id=active_session.id).first()
    if not classroom:
        raise HTTPException(404, "Class not found")
    if current_user.org_role == "teacher" :
        validate_teacher_class(current_user.id, class_id, db)

    records = (
        db.query(Attendance, Student)
        .join(Student, Attendance.student_id == Student.id)
        .filter(
            Attendance.class_id == class_id,
            Attendance.date == attendance_date,
            Attendance.session_id==active_session.id
        )
        .all()
    )

    if records:
        return [
            {
                "student_id": student.id,
                "name": f"{student.first_name} {student.last_name}",
                "date": attendance.date,
                "status": attendance.status,
            }
            for attendance, student in records
        ]

    # No attendance recorded yet — return enrolled students with default status
    from sqlalchemy import or_
    students = db.query(Student).join(StudentEnrollment).filter(
        Student.organization_id == current_user.org_id,
        StudentEnrollment.classroom_id == class_id,
        StudentEnrollment.session_id == active_session.id,
        StudentEnrollment.enrollment_date <= attendance_date,
        or_(StudentEnrollment.withdrawal_date.is_(None), StudentEnrollment.withdrawal_date >= attendance_date),
        or_(StudentEnrollment.is_active.is_(True), StudentEnrollment.withdrawal_date.is_not(None)),
    ).all()
    return [
        {
            "student_id": s.id,
            "name": f"{s.first_name} {s.last_name}",
            "date": attendance_date,
            "status": "present",
        }
        for s in students
    ]
