from datetime import date
from typing import Annotated, List
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status


from sqlalchemy.orm import Session,joinedload
from app.db.session import get_db
from app.routers.auth import get_current_user
from app.services.staff_permissions import teacher_class_scope
from app.models.users import User,OrganizationMember
from app.models.classroom import Classroom, Grade
from app.models.attendance import Attendance
from app.models.academic_session import AcademicSession
from app.schemas.attendence import AttendanceCreate
from app.schemas.auth import CurrentUser
from app.schemas.classroom import AssignTeacherRequest, ClassroomCreate, ClassroomUpdate
from app.models.student_enrollment import StudentEnrollment
from app.models.exams import ClassSubject, ExamPaper
from app.models.fee_structure import FeeStructure
from app.models.student_fee import StudentFee


router=APIRouter(prefix="/classes", tags=["Classes"])


@router.get("")
def get_classes(
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
    session_id: Annotated[int | None, Query(gt=0)] = None,
):
    # Authentication already loaded this user's organization membership.
    if current_user.org_id is None:
        raise HTTPException(status_code=403, detail="User not part of any organization")
    if session_id is not None and db.query(AcademicSession.id).filter_by(
        id=session_id, organization_id=current_user.org_id,
    ).first() is None:
        raise HTTPException(404, "Academic session not found")

    # Query classrooms with teacher info
    query=(
        db.query(Classroom)
        .options(
            joinedload(Classroom.grade),
            joinedload(Classroom.enrollments),
            joinedload(Classroom.class_teacher).joinedload(OrganizationMember.user),
        ).filter(Classroom.organization_id==current_user.org_id)
    )
    if session_id is not None:
        query = query.filter(Classroom.academic_year_id == session_id)
    if current_user.org_role == "teacher":
        query = query.filter(teacher_class_scope(current_user))
    classes = query.all()
    

    result = []
    for c in classes:
        teacher = c.class_teacher.user if c.class_teacher else None
        result.append({
            "id": c.id,
            "grade_id": c.grade_id,
            "grade_name": c.grade.name if c.grade else None,          # from grade relationship
            "section": c.section,
            "class_name": f"{c.grade.name} " if c.grade else c.section,
            "teacher_id": c.class_teacher_member_id if teacher else None,
            "teacher_name": teacher.full_name if teacher else None,
            "capacity": c.capacity,
            "is_active": c.is_active,
            "student_count": sum(1 for enrollment in c.enrollments if enrollment.is_active),
        })
    return result



    



@router.post("/{class_id}/assign-teacher")
def assign_teacher(
    class_id: int,
    payload: AssignTeacherRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Get admin membership
    membership = db.query(OrganizationMember).filter(
        OrganizationMember.user_id == current_user.id,
        OrganizationMember.organization_id == current_user.org_id,
    ).first()

    if not membership or membership.role not in {"admin", "manager"}:
        raise HTTPException(status_code=403, detail="Only admin can assign teachers")

    # Validate teacher
    teacher = db.query(OrganizationMember).filter(
        OrganizationMember.user_id == payload.teacher_id,
        OrganizationMember.organization_id == membership.organization_id,
        OrganizationMember.role == "teacher",
    ).first()

    if not teacher:
        raise HTTPException(status_code=404, detail="Invalid teacher")

    # Get class
    classroom = db.query(Classroom).filter(
        Classroom.id == class_id,
        Classroom.organization_id == membership.organization_id,
    ).first()

    if not classroom:
        raise HTTPException(status_code=404, detail="Class not found")

    # ✅ Assign teacher
    classroom.class_teacher_member_id =teacher.id
    db.commit()
    db.refresh(classroom)

    return {
        "message": "Teacher assigned successfully",
        "class_id": classroom.id,
        "teacher_member_id": classroom.class_teacher_member_id,
        "teacher_user_id": teacher.user_id,
    }


@router.put("/{class_id}")
def update_classroom(
    class_id: int,
    payload: ClassroomUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    membership = db.query(OrganizationMember).filter_by(
        user_id=current_user.id, organization_id=current_user.org_id,
    ).first()
    if not membership or membership.role not in {"admin", "manager"}:
        raise HTTPException(403, "Only school administrators can update classrooms")
    classroom = db.query(Classroom).filter_by(id=class_id, organization_id=membership.organization_id).first()
    if not classroom:
        raise HTTPException(404, "Classroom not found")
    changes = payload.model_dump(exclude_unset=True)
    if "section" in changes and changes["section"] is not None:
        section = changes["section"].strip().upper()
        if not section:
            raise HTTPException(422, "Section name is required")
        duplicate = db.query(Classroom.id).filter(
            Classroom.organization_id == membership.organization_id,
            Classroom.academic_year_id == classroom.academic_year_id,
            Classroom.grade_id == classroom.grade_id,
            Classroom.section == section,
            Classroom.id != classroom.id,
        ).first()
        if duplicate:
            raise HTTPException(409, "That section already exists in this grade and academic year")
        classroom.section = section
    if "capacity" in changes:
        capacity = changes["capacity"]
        current_count = db.query(StudentEnrollment.id).filter(
            StudentEnrollment.classroom_id == classroom.id, StudentEnrollment.is_active.is_(True)
        ).count()
        if capacity is not None and capacity < current_count:
            raise HTTPException(409, f"Capacity cannot be lower than the {current_count} currently enrolled students")
        classroom.capacity = capacity
    if changes.get("is_active") is not None:
        classroom.is_active = changes["is_active"]
    db.commit()
    return {"id": classroom.id, "section": classroom.section, "capacity": classroom.capacity,
            "is_active": classroom.is_active, "message": "Classroom updated"}


@router.delete("/{class_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_classroom(
    class_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    membership = db.query(OrganizationMember).filter_by(
        user_id=current_user.id, organization_id=current_user.org_id,
    ).first()
    if not membership or membership.role not in {"admin", "manager"}:
        raise HTTPException(403, "Only school administrators can delete classrooms")
    classroom = db.query(Classroom).filter_by(id=class_id, organization_id=membership.organization_id).first()
    if not classroom:
        raise HTTPException(404, "Classroom not found")
    has_history = any((
        db.query(StudentEnrollment.id).filter_by(classroom_id=class_id).first(),
        db.query(Attendance.id).filter_by(class_id=class_id).first(),
        db.query(ClassSubject.id).filter_by(classroom_id=class_id).first(),
        db.query(ExamPaper.id).filter_by(classroom_id=class_id).first(),
        db.query(FeeStructure.id).filter_by(class_id=class_id).first(),
        db.query(StudentFee.id).filter_by(class_id=class_id).first(),
    ))
    if has_history:
        raise HTTPException(409, "This classroom has student or academic history. Deactivate it instead of deleting it.")
    db.delete(classroom)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
def validate_teacher_class(teacher_id, class_id, db:Session):
    exists = db.query(Classroom).filter(
        Classroom.id == class_id,
        Classroom.class_teacher_member_id == teacher_id
    ).first()

    if not exists:
        raise HTTPException(403, "Not assigned to this class")
