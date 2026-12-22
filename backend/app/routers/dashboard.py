from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func, extract, cast, Date, case, literal, select, union_all
from datetime import date

from app.db.session import get_db
from app.models.users import User, OrganizationMember
from app.models.students import Student
from app.models.classroom import Classroom, Grade
from app.models.fee_transection import FeeTransaction
from app.models.expenses import Expense
from app.models.student_enrollment import StudentEnrollment
from app.models.salary_payments import SalaryPayment
from app.models.student_fee import StudentFee
from app.routers.auth import get_current_user
from app.dependencies import get_active_session
from app.financial_permissions import has_financial_permission
from app.routers.classes import validate_teacher_class
from app.models.attendance import Attendance
from app.models.exams import Exam, ExamPaper, ExamTimetableEntry, Term
from app.services.dashboard_attendance import dashboard_attendance_summary
from app.services import api_cache, dashboard_attendance
from app.services.business_time import business_today
from app.services.dashboard_timing import measure_dashboard
router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


def redact_dashboard_financials(response, current_user):
    """Keep the dashboard shape without exposing amounts to nonfinancial roles."""
    if has_financial_permission(current_user, "view_fees"):
        return response
    financials = response.get("financials", {})
    return {
        **response,
        "financials": {
            "year": financials.get("year"),
            "revenue": {"yearTotal": 0},
            "expenses": {
                "yearTotal": 0, "salaryYearTotal": 0,
                "pendingSalaryTotal": 0, "combinedYearTotal": 0,
            },
            "net": {"yearTotal": 0},
            "monthlyComparison": [
                {"month": item["month"], "revenue": 0, "expense": 0,
                 "salary": 0, "total_expense": 0, "net": 0}
                for item in financials.get("monthlyComparison", [])
            ],
        },
    }


@router.get("/stats")
@measure_dashboard
def get_dashboard_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    active_session=Depends(get_active_session)
):
    # ── Validate membership ───────────────────────────────────────────
    membership_query = db.query(OrganizationMember).filter(
        OrganizationMember.user_id == current_user.id,
        OrganizationMember.organization_id == current_user.org_id,
    )
    revision = None
    if api_cache.cache_enabled():
        row = membership_query.add_columns(
            api_cache.revision_query(current_user.org_id, "dashboard").scalar_subquery()
        ).first()
        membership, revision = row if row else (None, None)
    else:
        membership = membership_query.first()

    if not membership:
        raise HTTPException(status_code=403, detail="User does not belong to any school")

    org_id = membership.organization_id
    # Financial charts use the Karachi calendar year within the active academic session.
    current_year = business_today().year
    exam_today = date.today()
    attendance_context = dashboard_attendance.school_day_context(org_id, active_session)
    key = None
    if revision and membership.role == current_user.org_role:
        key = api_cache.cache_key("dashboard", revision, current_user,
            member_id=membership.id, session_id=active_session.id, session_name=active_session.name,
            year=current_year, exam_today=exam_today, attendance_context=attendance_context)
        cached = api_cache.read_cache(key)
        if cached is not None and all(isinstance(cached.get(field), dict) for field in ("overview", "attendance", "financials")):
            return redact_dashboard_financials(cached, current_user)

    # ── School overview ───────────────────────────────────────────────

    teacher_count = db.query(func.count(OrganizationMember.id)).filter(
        OrganizationMember.organization_id == org_id,
        OrganizationMember.role == "teacher"
    ).scalar_subquery()
    class_ids = select(Classroom.id).where(
        Classroom.organization_id == org_id,
        Classroom.academic_year_id == active_session.id,
    ).correlate(None)
    if membership.role == "teacher":
        class_ids = class_ids.where(Classroom.class_teacher_member_id == membership.id)
    class_count = select(func.count()).select_from(class_ids.subquery()).scalar_subquery()

    upcoming_exams_query = db.query(func.count(ExamTimetableEntry.id)).join(
        Exam, ExamTimetableEntry.exam_id == Exam.id
    ).join(Term, Exam.term_id == Term.id).filter(
        ExamTimetableEntry.organization_id == org_id,
        Exam.organization_id == org_id,
        Term.organization_id == org_id,
        Term.academic_year_id == active_session.id,
        Exam.is_published.is_(True),
        ExamTimetableEntry.exam_date >= exam_today,
    )
    if membership.role == "teacher":
        upcoming_exams_query = upcoming_exams_query.join(
            ExamPaper, ExamTimetableEntry.exam_paper_id == ExamPaper.id
        ).filter(ExamPaper.classroom_id.in_(class_ids))
    # Independent scalar aggregates share one round trip without multiplying rows.
    total_students, active_students, total_teachers, total_classes, upcoming_exams = db.query(
        func.count(StudentEnrollment.id),
        func.coalesce(func.sum(case((
            Student.is_active.is_(True) & StudentEnrollment.is_active.is_(True), 1
        ), else_=0)), 0),
        teacher_count,
        class_count,
        upcoming_exams_query.scalar_subquery(),
    ).select_from(StudentEnrollment).join(Student).filter(
        StudentEnrollment.classroom_id.in_(class_ids),
        StudentEnrollment.session_id == active_session.id,
        Student.organization_id == org_id,
    ).one()
    attendance_summary = dashboard_attendance_summary(
        db, org_id=org_id, active_session=active_session, class_ids=class_ids,
        context=attendance_context,
    )

    spc_query = (
    db.query(
        Grade.name.label("grade_name"),
        Classroom.section.label("class_name"),
        func.count(StudentEnrollment.id).label("student_count")
    )
    .join(Classroom, Classroom.grade_id == Grade.id)
    .join(StudentEnrollment, StudentEnrollment.classroom_id == Classroom.id)
    .join(Student, Student.id == StudentEnrollment.student_id)
    .filter(Classroom.organization_id == org_id, Classroom.academic_year_id == active_session.id,
            StudentEnrollment.session_id == active_session.id, Student.organization_id == org_id,
            Grade.organization_id == org_id)
)

    if membership.role == "teacher":
      spc_query = spc_query.filter(
        Classroom.class_teacher_member_id == membership.id
    )

    students_per_class = (
    spc_query
    .group_by(Grade.name, Grade.display_order, Classroom.section)
    .order_by(Grade.display_order, Classroom.section)
    .all()
)

    # ── Revenue — fee transactions (current year) ─────────────────────
    revenue_query = (
    db.query(
        extract("month", FeeTransaction.payment_date).label("month"),
        func.coalesce(func.sum(FeeTransaction.amount), 0).label("amount"),
        literal("revenue").label("kind"),
    )
    .filter(
        FeeTransaction.organization_id == org_id,
        FeeTransaction.session_id == active_session.id,
        extract("year", FeeTransaction.payment_date) == current_year
    )
    .group_by(extract("month", FeeTransaction.payment_date))
)

    # ── Operational expenses (current year) ───────────────────────────
    expense_query = (
        db.query(
            extract("month", cast(Expense.expense_date, Date)).label("month"),
            func.coalesce(func.sum(Expense.amount), 0).label("amount"),
            literal("expense").label("kind"),
        )
        .filter(
            Expense.organization_id == org_id,
            Expense.academic_year_id == active_session.id,
            extract("year", cast(Expense.expense_date, Date)) == current_year
        )
        .group_by("month")
    )

    # ── Salary payments — paid only (current year) ────────────────────
    salary_query = (
        db.query(
            SalaryPayment.month.label("month"),
            func.coalesce(func.sum(SalaryPayment.net_amount), 0).label("amount"),
            SalaryPayment.status.label("kind"),
        )
        .filter(
            SalaryPayment.organization_id == org_id,
            SalaryPayment.session_id == active_session.id,
            SalaryPayment.status.in_(("paid", "pending")),
            SalaryPayment.year == current_year
        )
        .group_by(SalaryPayment.month, SalaryPayment.status)
    )

    # Aggregate each financial table independently, then return the small monthly
    # result sets in a single statement. Unprivileged roles already receive zeros.
    revenue_dict = {}
    expense_dict = {}
    salary_dict = {}
    pending_salary_total = 0
    if has_financial_permission(current_user, "view_fees"):
        financial_rows = union_all(
            revenue_query.statement, expense_query.statement, salary_query.statement,
        ).subquery()
        for month, amount, kind in db.query(financial_rows).order_by(financial_rows.c.month).all():
            if kind == "pending":
                pending_salary_total += amount
            elif kind == "paid":
                salary_dict[int(month)] = float(amount)
            elif kind == "revenue":
                revenue_dict[int(month)] = float(amount)
            else:
                expense_dict[int(month)] = float(amount)

    # ── Total paid salaries this year ─────────────────────────────────
    total_year_salary = sum(salary_dict.values())

    # ── Normalized 12-month structure ─────────────────────────────────
    monthly_comparison = []
    total_year_revenue = 0
    total_year_expense = 0  # operational only
    total_year_total_expense = 0  # operational + salaries

    for month in range(1, 13):
        revenue = revenue_dict.get(month, 0)
        expense = expense_dict.get(month, 0)
        salary  = salary_dict.get(month, 0)
        total_exp = expense + salary
        net = revenue - total_exp

        total_year_revenue       += revenue
        total_year_expense       += expense
        total_year_total_expense += total_exp

        monthly_comparison.append({
            "month":   month,
            "revenue": revenue,
            "expense": expense,           # operational expenses only
            "salary":  salary,            # salary payouts
            "total_expense": total_exp,   # expense + salary combined
            "net":     net                # revenue - (expense + salary)
        })

    net_year_total = total_year_revenue - total_year_total_expense

    # ── Response ──────────────────────────────────────────────────────
    response= {
        "overview": {
            "students": {
                "total":    total_students,
                "active":   active_students,
                "inactive": total_students - active_students,
            },
            "faculty":  total_teachers,
            "classes":  total_classes,
            "upcomingExams": upcoming_exams,
            "activeAcademicYear": active_session.name,
            "studentsPerClass": [
                # ✅ Combine them server-side before sending
{"class": f"{row.grade_name} {row.class_name}", "students": row.student_count}
for row in students_per_class
            ],
     },
        "attendance": attendance_summary,

        "financials": {
            "year": current_year,

            "revenue": {
                "yearTotal": round(total_year_revenue, 2),
            },

            "expenses": {
                "yearTotal":          round(total_year_expense, 2),        # operational
                "salaryYearTotal":    round(total_year_salary, 2),         # paid salaries
                "pendingSalaryTotal": round(float(pending_salary_total), 2), # unpaid
                "combinedYearTotal":  round(total_year_total_expense, 2),  # both combined
            },

            "net": {
                "yearTotal": round(net_year_total, 2),  # revenue - (expenses + salaries)
            },

            "monthlyComparison": monthly_comparison,
        },
    }
    response = redact_dashboard_financials(response, current_user)
    api_cache.write_cache(key, response, api_cache.DASHBOARD_TTL)
    return response
