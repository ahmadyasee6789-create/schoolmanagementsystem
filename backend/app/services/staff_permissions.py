from fastapi import HTTPException
from app.models.classroom import Classroom
from app.models.student_enrollment import StudentEnrollment
from app.models.users import OrganizationMember


def require_staff_route(user, method, path):
    path = path.removeprefix("/api").rstrip("/")
    resource = path.split("/")[1] if "/" in path else ""
    read = method in {"GET", "HEAD"}
    role = user.org_role
    if role == "manager":
        allowed = (
            resource in {"students", "classes", "grades", "attendance", "promotion"}
            or (read and resource in {"dashboard", "reports", "sessions", "terms", "subjects",
                                     "exams", "exam-papers", "exam-results", "exam-timetable",
                                     "timetables", "grade-scales", "result-criteria"})
            or (read and path in {"/organization/team", "/employees"})
        )
    elif role == "accountant":
        allowed = (
            resource in {"fee", "fees", "fee-structure"}
            or path in {"/reports/fees", "/reports/options"}
            or (read and resource in {"classes", "grades", "sessions", "students"} and "/withdrawal" not in path)
            or (read and path == "/organization/profile")
        )
    elif role == "teacher":
        allowed = (
            (read and resource in {"classes", "grades", "sessions", "terms", "subjects", "students",
                                   "exams", "exam-papers", "exam-results", "exam-timetable",
                                   "timetables", "grade-scales", "result-criteria"})
            or resource == "attendance"
            or (method == "POST" and path in {"/exam-results", "/exam-results/bulk"})
        ) and "/withdrawal" not in path
    else:
        return
    if not allowed:
        raise HTTPException(403, "Your school role cannot access this operation")


def teacher_class_scope(user):
    memberships = OrganizationMember.__table__.select().with_only_columns(OrganizationMember.id).where(
        OrganizationMember.user_id == user.id,
        OrganizationMember.organization_id == user.org_id,
    )
    return Classroom.class_teacher_member_id.in_(memberships)


def require_teacher_class(db, user, classroom_id):
    if user.org_role == "teacher" and not db.query(Classroom.id).filter(
        Classroom.id == classroom_id,
        Classroom.organization_id == user.org_id,
        teacher_class_scope(user),
    ).first():
        raise HTTPException(403, "This classroom is outside your assignments")


def require_teacher_student(db, user, student_id):
    if user.org_role == "teacher" and not db.query(StudentEnrollment.id).join(Classroom).filter(
        StudentEnrollment.student_id == student_id,
        StudentEnrollment.is_active.is_(True),
        Classroom.organization_id == user.org_id,
        teacher_class_scope(user),
    ).first():
        raise HTTPException(404, "Student not found")
