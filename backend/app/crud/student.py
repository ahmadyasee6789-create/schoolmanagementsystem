# app/crud/student.py
from typing import Optional

from sqlalchemy.orm import Session, aliased, joinedload
from sqlalchemy.exc import IntegrityError
from sqlalchemy import or_
from fastapi import Depends, HTTPException
from datetime import datetime
from decimal import Decimal
from app.models.students import Student
from app.models.student_enrollment import StudentEnrollment
from app.models.classroom import Classroom, Grade
from app.models.student_fee import StudentFee
from app.models.fee_transection import FeeTransaction
from app.models.academic_session import AcademicSession
from app.schemas.student import DiscountPercent, StudentCreate, StudentUpdate
from app.services.fee_locks import lock_financial_organization
from pydantic import TypeAdapter, ValidationError



# --------------------------------------------------
# CREATE STUDENT
# --------------------------------------------------
from sqlalchemy import func

# --------------------------------------------------
# CREATE STUDENT
# --------------------------------------------------
from datetime import datetime
from sqlalchemy import func


def create_student(db: Session, student: StudentCreate, org_id: int) -> Student:
    """Create a student record with auto-generated admission number."""

    current_year = datetime.now().year
    prefix = f"ADM-{current_year}-"

    # Get the latest admission number for this organization/year
    last_student = (
        db.query(Student)
        .filter(
            Student.organization_id == org_id,
            Student.admission_no.ilike(f"{prefix}%"),
        )
        .order_by(Student.id.desc())
        .first()
    )

    if last_student and last_student.admission_no:
        try:
            last_number = int(last_student.admission_no.split("-")[-1])
            next_number = last_number + 1
        except (ValueError, IndexError):
            next_number = 1
    else:
        next_number = 1

    admission_no = f"{prefix}{next_number:05d}"

    db_student = Student(
        organization_id=org_id,
        admission_no=admission_no,
        first_name=student.first_name,
        last_name=student.last_name,
        gender=student.gender,
        date_of_birth=student.date_of_birth,
        phone=student.phone,
        email=student.email,
        father_name=student.father_name,
        father_phone=student.father_phone,
        mother_name=student.mother_name,
        guardian_name=student.guardian_name,
        guardian_phone=student.guardian_phone,
        is_active=True,
    )

    db.add(db_student)
    db.flush()
    db.refresh(db_student)

    return db_student


# --------------------------------------------------
# ENROLL STUDENT
# --------------------------------------------------
def enroll_student(
    db: Session,
    student_id: int,
    classroom_id: int,
    session_id: int,
    enrollment_date,
    discount_percent: Decimal = Decimal("0"),
    roll_number: Optional[str] = None,
) -> StudentEnrollment:

    try:
        discount_percent = TypeAdapter(DiscountPercent).validate_python(discount_percent)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail="Discount must be between 0 and 100 with at most two decimal places") from exc

    # Get existing roll numbers for this class/session
    existing_roll_numbers = (
        db.query(StudentEnrollment.roll_number)
        .filter(
            StudentEnrollment.classroom_id == classroom_id,
            StudentEnrollment.session_id == session_id,
            StudentEnrollment.roll_number.isnot(None),
        )
        .all()
    )

    # Convert string roll numbers to integers
    numeric_roll_numbers = []

    for (existing_roll_number,) in existing_roll_numbers:
        try:
            numeric_roll_numbers.append(int(existing_roll_number))
        except (TypeError, ValueError):
            continue

    # Generate next roll number
    next_roll_number = (
        max(numeric_roll_numbers) + 1
        if numeric_roll_numbers
        else 1
    )

    enrollment = StudentEnrollment(
        student_id=student_id,
        classroom_id=classroom_id,
        session_id=session_id,
        enrollment_date=enrollment_date,
        is_active=True,
        roll_number=roll_number if roll_number is not None else str(next_roll_number),
        discount_percent=discount_percent,
    )

    db.add(enrollment)
    db.flush()
    db.refresh(enrollment)

    return enrollment


# --------------------------------------------------
# GET STUDENTS (paginated, with enrollment info)
# --------------------------------------------------
def get_students(
    db: Session,
    org_id: int,
    active_session,
    member,
    page: int = 1,
    limit: int = 10,
    search: Optional[str] = None,
    grade_name: Optional[str] = None,
):
    """Return a page of students enriched with their current active enrollment."""
    
    active_enrollment = (
        db.query(
            StudentEnrollment.student_id,
            StudentEnrollment.roll_number,
            StudentEnrollment.discount_percent,
            StudentEnrollment.session_id,
            Classroom.section.label("section"),
            Grade.name.label("grade_name"),
        )
        .join(Classroom, StudentEnrollment.classroom_id == Classroom.id)
        .join(Grade, Classroom.grade_id == Grade.id)
        .filter(
    StudentEnrollment.is_active == True,
    *( [Classroom.class_teacher_member_id == member.id] if member.role == "teacher" else [] )
)
        .subquery()
    )

    query = (
        db.query(
            Student,
            active_enrollment.c.grade_name,
            active_enrollment.c.section,
            active_enrollment.c.roll_number,
            active_enrollment.c.discount_percent,
        )
        .join(
            active_enrollment,
            (Student.id == active_enrollment.c.student_id) &
            (active_enrollment.c.session_id == active_session.id)
        )
        .filter(Student.organization_id == org_id)
    )
    
    if member.role == "teacher":
        teacher_class_ids = [
            c.id for c in db.query(Classroom).filter(
                Classroom.organization_id == org_id,
                Classroom.class_teacher_member_id == member.id
            ).all()
        ]
        query = query.filter(
            active_enrollment.c.student_id.in_(
                db.query(StudentEnrollment.student_id).filter(
                    StudentEnrollment.classroom_id.in_(teacher_class_ids),
                    StudentEnrollment.is_active == True
                )
            )
        )

    if search:
        query = query.filter(
            or_(
                Student.first_name.ilike(f"%{search}%"),
                Student.last_name.ilike(f"%{search}%"),
                Student.admission_no.ilike(f"%{search}%"),
            )
        )

    if grade_name:
        query = query.filter(active_enrollment.c.grade_name == grade_name)

    total = query.count()
    rows = query.offset((page - 1) * limit).limit(limit).all()

    return [
        {
            "id": s.id,
            "organization_id": s.organization_id,
            "first_name": s.first_name,
            "last_name": s.last_name,
            "admission_no": s.admission_no,
            "gender": s.gender,
            "date_of_birth": s.date_of_birth,
            "phone": s.phone,
            "email": s.email,
            "father_name": s.father_name,
            "father_phone": s.father_phone,
            "mother_name": s.mother_name,
            "guardian_name": s.guardian_name,
            "guardian_phone": s.guardian_phone,
            "is_active": s.is_active,
            "grade_name": grade_name_val,
            "section": section,
            "roll_number": roll_number,
            "discount_percent": 0 if member.role == "teacher" else discount_percent,
        }
        for s, grade_name_val, section, roll_number, discount_percent in rows
    ], total


# --------------------------------------------------
# GET BY ID
# --------------------------------------------------
def get_student_by_id(db: Session, student_id: int, org_id: int) -> Optional[Student]:
    return (
        db.query(Student)
        .filter(Student.id == student_id, Student.organization_id == org_id)
        .first()
    )
def get_student_details(
    db: Session,
    student_id: int,
    org_id: int,
    session_id: Optional[int],
):
    student = (
        db.query(Student)
        .filter(
            Student.id == student_id,
            Student.organization_id == org_id,
        )
        .first()
    )

    if not student:
        return None

    if session_id is None:
        return student, None

    enrollment = (
        db.query(StudentEnrollment)
        .options(
            joinedload(StudentEnrollment.classroom).joinedload(Classroom.grade),
            joinedload(StudentEnrollment.session),
        )
        .filter(
            StudentEnrollment.student_id == student.id,
            StudentEnrollment.session_id == session_id,
        )
        .first()
    )

    return student, enrollment


# --------------------------------------------------
# UPDATE STUDENT
# --------------------------------------------------
def update_student(
    db: Session, student_id: int, student: StudentUpdate, org_id: int
) -> Optional[Student]:
    discount = student.enrollment_discount
    try:
        if discount is not None:
            # Match fee generation's ordering so new charges see either the old
            # policy or the confirmed new policy, never a partially saved edit.
            lock_financial_organization(db, org_id)
            db_student = db.query(Student).filter(
                Student.id == student_id, Student.organization_id == org_id,
            ).populate_existing().with_for_update().first()
        else:
            db_student = get_student_by_id(db, student_id, org_id)
        if not db_student:
            db.rollback()
            return None

        if discount is not None:
            session = db.query(AcademicSession).filter(
                AcademicSession.id == discount.session_id,
                AcademicSession.organization_id == org_id,
            ).first()
            enrollment = db.query(StudentEnrollment).filter(
                StudentEnrollment.id == discount.enrollment_id,
                StudentEnrollment.student_id == student_id,
                StudentEnrollment.session_id == discount.session_id,
            ).populate_existing().with_for_update().first()
            if session is None or enrollment is None:
                raise HTTPException(404, "Student enrollment not found for this academic session")
            if enrollment.classroom_id is not None:
                classroom = db.query(Classroom).join(Grade).filter(
                    Classroom.id == enrollment.classroom_id,
                    Classroom.organization_id == org_id,
                    Classroom.academic_year_id == discount.session_id,
                    Grade.organization_id == org_id,
                ).first()
                if classroom is None:
                    raise HTTPException(409, "Enrollment classroom ownership needs review before changing the discount")
            current_discount = enrollment.discount_percent or Decimal("0")
            if current_discount != discount.expected_discount_percent:
                raise HTTPException(409, "The enrollment discount changed since this form was opened. Reload the profile and confirm the current discount.")
            # Only the enrollment policy changes. Issued charges, including
            # pre-generated future months, retain their original snapshots.
            enrollment.discount_percent = discount.discount_percent

        for field, value in student.model_dump(exclude_unset=True, exclude={"enrollment_discount"}).items():
            setattr(db_student, field, value)

        db.commit()
        db.refresh(db_student)
        return db_student
    except Exception:
        db.rollback()
        raise


# --------------------------------------------------
# DELETE STUDENT
# --------------------------------------------------
def delete_student(db: Session, student_id: int, org_id: int) -> bool:
    student = db.query(Student).filter(
        Student.id == student_id, Student.organization_id == org_id,
    ).with_for_update().first()
    if not student:
        return False

    try:
        if (db.query(StudentFee.id).filter(StudentFee.student_id == student_id).first() is not None
                or db.query(FeeTransaction.id).filter(FeeTransaction.student_id == student_id).first() is not None):
            raise HTTPException(status_code=409, detail="Students with fee history cannot be deleted. Mark the student inactive instead.")
        db.query(StudentEnrollment).filter(
            StudentEnrollment.student_id == student_id
        ).delete()
        db.delete(student)
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Student history prevents deletion. Mark the student inactive instead.") from exc
    return True
