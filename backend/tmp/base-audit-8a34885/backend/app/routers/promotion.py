from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from app.db.session import get_db
from app.routers.auth import get_current_user
from app.dependencies import get_active_session
from app.services.exam_evaluation import evaluate_result
from app.models.result_criteria import ResultCriteria
from app.models.academic_session import AcademicSession
from app.models.student_enrollment import StudentEnrollment
from app.models.exams import Exam, ExamPaper, ExamResult, Term
from app.models.classroom import Classroom, Grade

router = APIRouter(
    prefix="/promotion",
    tags=["Promotion"]
)

# -----------------------------------------------------------
# PREVIEW PROMOTION
# -----------------------------------------------------------

from app.models.students import Student  # add this import
def validate_promotion_exam(
    db: Session,
    exam_id: int,
    org_id: int,
    session_id: int,
):
    exam = (
        db.query(Exam)
        .join(Term, Exam.term_id == Term.id)
        .filter(
            Exam.id == exam_id,
            Exam.organization_id == org_id,
            Term.organization_id == org_id,
            Term.academic_year_id == session_id,
        )
        .first()
    )

    if exam is None:
        raise HTTPException(
            status_code=404,
            detail="Exam not found in the active session",
        )

    return exam


def eligible_for_promotion(evaluation, criteria):
    threshold = criteria["promotion_percentage"] if isinstance(criteria, dict) else criteria.promotion_percentage
    return evaluation["result"] == "PASSED" and (
        threshold is None or evaluation["percentage"] >= threshold
    )


def get_student_evaluation(
    db: Session,
    enrollment: StudentEnrollment,
    exam_id: int,
    criteria,
):
    papers = (
        db.query(ExamPaper)
        .filter(
            ExamPaper.exam_id == exam_id,
            ExamPaper.classroom_id == enrollment.classroom_id,
        )
        .all()
    )

    if not papers:
        return None

    subjects = []

    for paper in papers:
        result = (
            db.query(ExamResult)
            .filter(
                ExamResult.exam_paper_id == paper.id,
                ExamResult.student_enrollment_id == enrollment.id,
            )
            .first()
        )

        # Missing marks: not eligible for promotion
        if result is None or result.obtained_marks is None:
            return None

        subjects.append({
            "name": paper.subject.name,
            "total": paper.total_marks,
            "obtained": result.obtained_marks,
            "pass": paper.pass_marks,
            "is_compulsory": paper.subject.is_compulsory,
        })
    return evaluate_result(subjects, criteria, [s["name"] for s in subjects if s["is_compulsory"]])
@router.get("/preview/{classroom_id}")
def preview_promotion(
    classroom_id: int,
    exam_id:int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
    active_session=Depends(get_active_session)
):
    classroom = db.query(Classroom).filter(
        Classroom.id == classroom_id,
        Classroom.organization_id == current_user.org_id
    ).first()

    if not classroom:
        raise HTTPException(404, "Classroom not found")
    validate_promotion_exam(
    db=db,
    exam_id=exam_id,
    org_id=current_user.org_id,
    session_id=active_session.id,
)
    criteria = db.query(ResultCriteria).filter_by(tenant_id=current_user.org_id).first()
    if criteria is None:
        criteria = {"pass_percentage": 50, "promotion_percentage": 50, "allowed_failed_subjects": 0, "require_compulsory_subjects_pass": True}

    enrollments = db.query(StudentEnrollment).options(joinedload(StudentEnrollment.student)).filter(
        StudentEnrollment.classroom_id == classroom_id,
        StudentEnrollment.session_id == active_session.id,
        StudentEnrollment.is_active == True
    ).all()

    if not enrollments:
        raise HTTPException(404, "No students found")

    passed_students = []
    failed_students = []
    no_result_students = []

    papers = db.query(ExamPaper).options(joinedload(ExamPaper.subject)).filter(
        ExamPaper.exam_id == exam_id,
        ExamPaper.classroom_id == classroom_id,
    ).all()
    marks = {
        (enrollment_id, paper_id): obtained
        for enrollment_id, paper_id, obtained in db.query(
            ExamResult.student_enrollment_id, ExamResult.exam_paper_id, ExamResult.obtained_marks,
        ).filter(
            ExamResult.student_enrollment_id.in_([enrollment.id for enrollment in enrollments]),
            ExamResult.exam_paper_id.in_([paper.id for paper in papers]),
        )
    }

    for enrollment in enrollments:
        student = enrollment.student
        student_info = {
            "student_id": enrollment.student_id,
            "name": f"{student.first_name} {student.last_name}" if student else "Unknown",
            "admission_no": student.admission_no if student else "",
        }

        # Check if any results exist at all
       

       

        subjects = [{"name": paper.subject.name, "total": paper.total_marks,
                     "obtained": marks.get((enrollment.id, paper.id)), "pass": paper.pass_marks}
                    for paper in papers]
        evaluation = (evaluate_result(subjects, criteria, [paper.subject.name for paper in papers if paper.subject.is_compulsory]) if subjects and
                      all(subject["obtained"] is not None for subject in subjects) else None)

        if  evaluation is None:
            no_result_students.append(student_info)
            continue

        student_info["percentage"] = evaluation["percentage"]
        student_info["failed_count"] = evaluation["failed_count"]
        student_info["result"] = evaluation["result"]

        if eligible_for_promotion(evaluation, criteria):
            passed_students.append(student_info)
        else:
            failed_students.append(student_info)
            
       

    return {
        "classroom_id": classroom_id,
        "total_students": len(enrollments),
        "passed_students": passed_students,
        "failed_students": failed_students,
        "no_result_students": no_result_students,
    }

# -----------------------------------------------------------
# PROMOTE STUDENTS
# -----------------------------------------------------------

@router.post("/class/{classroom_id}")
def promote_students(
    classroom_id: int,
    exam_id: int,
    next_session_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
    active_session=Depends(get_active_session)
):

    if current_user.org_role not in {"admin", "manager"}:
        raise HTTPException(403, "School administrator or manager access is required for promotion")
    if next_session_id == active_session.id or not db.query(AcademicSession.id).filter_by(
        id=next_session_id, organization_id=current_user.org_id
    ).first():
        raise HTTPException(400, "Choose another academic session in this school")

    # Serialize promotion requests for the same source class.
    classroom = db.query(Classroom).filter(
        Classroom.id == classroom_id,
        Classroom.academic_year_id == active_session.id,
        Classroom.organization_id == current_user.org_id
    ).with_for_update().first()

    if not classroom:
        raise HTTPException(404, "Classroom not found")
    validate_promotion_exam(
    db=db,
    exam_id=exam_id,
    org_id=current_user.org_id,
    session_id=active_session.id,
)

    criteria = db.query(ResultCriteria).filter_by(tenant_id=current_user.org_id).first()
    if criteria is None:
        criteria = {"pass_percentage": 50, "promotion_percentage": 50, "allowed_failed_subjects": 0, "require_compulsory_subjects_pass": True}

    # 2️⃣ Get current grade
    current_grade = db.query(Grade).filter(
        Grade.id == classroom.grade_id, Grade.organization_id == current_user.org_id
    ).first()
    if current_grade is None:
        raise HTTPException(409, "The source class has no valid grade")

    # Use the next grade that the school actually set up in the target session.
    # Seeded grades may be unused, and custom grade sequences may have gaps.
    next_classroom = db.query(Classroom).join(
        Grade, Grade.id == Classroom.grade_id
    ).filter(
        Classroom.organization_id == current_user.org_id,
        Classroom.academic_year_id == next_session_id,
        Classroom.section == classroom.section,
        Grade.organization_id == current_user.org_id,
        Grade.display_order > current_grade.display_order,
    ).order_by(Grade.display_order, Grade.id, Classroom.id).first()

    if not next_classroom:
        raise HTTPException(
            400,
            "No next grade found. Students may already be in the final grade."
        )

    # 5️⃣ Get students in current class
    enrollments = db.query(StudentEnrollment).filter(
        StudentEnrollment.classroom_id == classroom_id,
        StudentEnrollment.session_id == active_session.id,
        StudentEnrollment.is_active == True
    ).order_by(StudentEnrollment.roll_number.asc()).all()

    if not enrollments:
        raise HTTPException(404, "No students found")

    promoted = 0
    failed = 0
    rolls = db.query(StudentEnrollment.roll_number).filter(
        StudentEnrollment.classroom_id == next_classroom.id,
        StudentEnrollment.session_id == next_session_id
    )
    next_roll = max((int(value) for value, in rolls if value and value.isascii() and value.isdigit()), default=0) + 1

    for enrollment in enrollments:

        # 6️⃣ Check pass / fail
        evaluation = get_student_evaluation(db, enrollment, exam_id, criteria)
        if evaluation is None:
            failed += 1
            continue
        if eligible_for_promotion(evaluation, criteria):

            # 7️⃣ Create new enrollment
            new_enrollment = StudentEnrollment(
                student_id=enrollment.student_id,
                classroom_id=next_classroom.id,
                session_id=next_session_id,
                roll_number=str(next_roll),
                is_active=True
            )

            db.add(new_enrollment)

            # deactivate old enrollment
            enrollment.is_active = False
            next_roll += 1
            promoted += 1

        else:
            failed += 1

    db.commit()

    return {
        "message": "Promotion completed successfully",
        "from_classroom": classroom_id,
        "to_classroom": next_classroom.id,
        "promoted_students": promoted,
        "failed_students": failed,
        "total_students": len(enrollments)
    }
