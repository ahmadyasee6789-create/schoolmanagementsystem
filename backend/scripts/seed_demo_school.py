"""Seed one synthetic Schoolix demo tenant in an explicitly disposable DB.

Safety: the script accepts only a SQLite file named demo/test or loopback
PostgreSQL database whose name contains demo/test. It refuses hosted databases.
"""
from __future__ import annotations

import os
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from urllib.parse import unquote, urlparse

from dotenv import load_dotenv


DEMO_ORG_NAME = "Demo Model School"
DEMO_OWNER_EMAIL = "demo-owner@example.com"
LEGACY_OWNER_EMAIL = "demo-owner@schoolix.invalid"
DEMO_OWNER_PASSWORD = "SchoolixDemoOnly2026!"
SESSION_NAME = "2026-2027"
START = date(2026, 4, 1)
END = date(2027, 3, 31)


def safe_database_url(value: str | None) -> bool:
    if not value:
        return False
    url = urlparse(value)
    if url.scheme.startswith("sqlite"):
        filename = Path(unquote(url.path or "")).name.lower()
        return filename != ":memory:" and ("demo" in filename or "test" in filename)
    database = unquote(url.path.lstrip("/")).lower()
    return url.scheme.startswith(("postgres", "postgresql")) and url.hostname in {
        "localhost", "127.0.0.1", "::1"
    } and ("demo" in database or "test" in database)


def main() -> None:
    load_dotenv(override=False)
    database_url = os.environ.get("DATABASE_URL")
    if os.environ.get("ALLOW_DEMO_SEED") != "1":
        raise SystemExit("Refusing to seed: set ALLOW_DEMO_SEED=1 explicitly.")
    if not safe_database_url(database_url):
        raise SystemExit("Refusing to seed: DATABASE_URL must point to a disposable local database named with 'demo' or 'test'.")

    # Delay application and database imports until after both safety checks.
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session
    from app.models import (  # noqa: PLC0415
        AcademicSession, Attendance, ClassSubject, Classroom, Employee, Exam,
        ExamPaper, ExamResult, Expense, ExpenseCategory, FeeAllocation,
        FeeStructure, FeeTransaction, Organization, OrganizationMember,
        Student, StudentEnrollment, StudentFee, Subject, User,
    )
    from app.models.classroom import Grade  # noqa: PLC0415
    from app.models.exams import Term  # noqa: PLC0415
    from app.utils.hash import hash_password  # noqa: PLC0415

    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with Session(engine, autoflush=False) as db:
            seed(db, Organization, User, OrganizationMember, AcademicSession, Grade,
                 Classroom, Employee, Student, StudentEnrollment, Subject,
                 ClassSubject, FeeStructure, StudentFee, FeeTransaction,
                 FeeAllocation, Term, Exam, ExamPaper, ExamResult, Attendance,
                 ExpenseCategory, Expense, hash_password)
    finally:
        engine.dispose()


def seed(db, Organization, User, OrganizationMember, AcademicSession, Grade,
         Classroom, Employee, Student, StudentEnrollment, Subject, ClassSubject,
         FeeStructure, StudentFee, FeeTransaction, FeeAllocation, Term, Exam,
         ExamPaper, ExamResult, Attendance, ExpenseCategory, Expense, hash_password) -> None:
    try:
        owner = db.query(User).filter_by(email=DEMO_OWNER_EMAIL).one_or_none()
        legacy_owner = db.query(User).filter_by(email=LEGACY_OWNER_EMAIL).one_or_none()
        if owner is None and legacy_owner is not None:
            legacy_member = db.query(OrganizationMember).filter_by(user_id=legacy_owner.id).one_or_none()
            legacy_org = db.get(Organization, legacy_member.organization_id) if legacy_member else None
            if legacy_org is None or legacy_org.name != DEMO_ORG_NAME or legacy_member.role != "admin":
                raise RuntimeError("The legacy demo owner is not the Demo Model School administrator.")
            legacy_owner.email = DEMO_OWNER_EMAIL
            db.flush()
            owner = legacy_owner
        owner_member = None
        if owner:
            owner_member = db.query(OrganizationMember).filter_by(user_id=owner.id).one_or_none()
        org = db.get(Organization, owner_member.organization_id) if owner_member else None
        name_match = db.query(Organization).filter_by(name=DEMO_ORG_NAME).all()
        if org is None and name_match:
            raise RuntimeError("A school named Demo Model School already exists without the demo seed marker; refusing to alter it.")
        if org is None:
            org = Organization(name=DEMO_ORG_NAME, status="active", plan="demo")
            db.add(org)
            db.flush()
            owner = User(full_name="Demo School Administrator", email=DEMO_OWNER_EMAIL,
                         hashed_password=hash_password(DEMO_OWNER_PASSWORD), is_superadmin=False, is_active=True)
            db.add(owner)
            db.flush()
            owner_member = OrganizationMember(user_id=owner.id, organization_id=org.id, role="admin")
            db.add(owner_member)
            db.flush()
        elif owner_member is None or org is None or org.name != DEMO_ORG_NAME:
            raise RuntimeError("The reserved demo owner identity is already associated with another organization.")

        session = db.query(AcademicSession).filter_by(organization_id=org.id, name=SESSION_NAME).one_or_none()
        if session is None:
            session = AcademicSession(name=SESSION_NAME, start_date=START, end_date=END,
                                      organization_id=org.id, is_active=True)
            db.add(session)
            db.flush()

        teacher_names = [
            "Ayesha Khan", "Fatima Ahmed", "Hira Malik", "Sana Iqbal", "Mariam Shah",
            "Zainab Raza", "Iqra Hussain", "Noor Fatima", "Amna Tariq", "Mehwish Ali",
            "Usman Khalid", "Hamza Javed", "Bilal Qureshi", "Saad Mahmood", "Omar Farooq",
            "Danish Akram", "Hassan Rafiq", "Adeel Siddiqui", "Nida Saleem", "Rabia Aslam",
            "Kiran Yousaf", "Farhan Aziz",
        ]
        teacher_members = []
        for index, full_name in enumerate(teacher_names, 1):
            email = f"demo.teacher.{index:02d}@schoolix.invalid"
            user = db.query(User).filter_by(email=email).one_or_none()
            if user is None:
                user = User(full_name=full_name, email=email, hashed_password=None, is_active=True)
                db.add(user)
                db.flush()
            member = db.query(OrganizationMember).filter_by(user_id=user.id, organization_id=org.id).one_or_none()
            if member is None:
                member = OrganizationMember(user_id=user.id, organization_id=org.id, role="teacher")
                db.add(member)
                db.flush()
            employee = db.query(Employee).filter_by(organization_id=org.id, organization_member_id=member.id).one_or_none()
            if employee is None:
                db.add(Employee(organization_id=org.id, organization_member_id=member.id,
                                full_name=full_name, role="Teacher", joining_date=START, status="active"))
            teacher_members.append(member)

        grades = []
        classrooms = []
        fees_by_class = [Decimal("6500"), Decimal("7000"), Decimal("7500"), Decimal("8000"), Decimal("8500")]
        for grade_number in range(1, 6):
            grade_name = f"Grade {grade_number}"
            grade = db.query(Grade).filter_by(organization_id=org.id, name=grade_name).one_or_none()
            if grade is None:
                grade = Grade(organization_id=org.id, name=grade_name, display_order=grade_number)
                db.add(grade)
                db.flush()
            grades.append(grade)
            for section in ("A", "B"):
                classroom = db.query(Classroom).filter_by(organization_id=org.id, grade_id=grade.id,
                    section=section, academic_year_id=session.id).one_or_none()
                if classroom is None:
                    classroom = Classroom(organization_id=org.id, grade_id=grade.id, section=section,
                        capacity=35, academic_year_id=session.id,
                        class_teacher_member_id=teacher_members[((grade_number - 1) * 2 + (section == "B")) % len(teacher_members)].id)
                    db.add(classroom)
                    db.flush()
                classrooms.append(classroom)
                structure = db.query(FeeStructure).filter_by(organization_id=org.id, class_id=classroom.id, session_id=session.id).one_or_none()
                if structure is None:
                    db.add(FeeStructure(organization_id=org.id, class_id=classroom.id, session_id=session.id,
                        admission_fee=Decimal("5000"), monthly_fee=fees_by_class[grade_number - 1],
                        exam_fee=Decimal("1000"), rates_finalized=True))

        subject_names = ["English", "Mathematics", "Science", "Urdu", "Islamiyat", "Computer Studies", "Social Studies"]
        subjects = []
        for index, subject_name in enumerate(subject_names, 1):
            subject = db.query(Subject).filter_by(organization_id=org.id, session_id=session.id, name=subject_name).one_or_none()
            if subject is None:
                subject = Subject(organization_id=org.id, session_id=session.id, name=subject_name,
                                  code=f"DMS-{index:02d}", is_compulsory=True)
                db.add(subject)
                db.flush()
            subjects.append(subject)
        for classroom_index, classroom in enumerate(classrooms):
            for subject_index, subject in enumerate(subjects):
                row = db.query(ClassSubject).filter_by(classroom_id=classroom.id, subject_id=subject.id).one_or_none()
                if row is None:
                    db.add(ClassSubject(classroom_id=classroom.id, subject_id=subject.id,
                        teacher_member_id=teacher_members[(classroom_index + subject_index) % len(teacher_members)].id))

        first_names = ["Aariz", "Areeba", "Abdullah", "Aiman", "Ali", "Anaya", "Arham", "Ayesha", "Daniyal", "Eman", "Hamza", "Hania", "Ibrahim", "Inaya", "Musa", "Mahnoor", "Rayan", "Rimsha", "Saad", "Zoya", "Taha", "Laiba", "Hassan", "Maira", "Zain", "Noor"]
        surnames = ["Khan", "Ahmed", "Malik", "Hussain", "Iqbal", "Raza", "Sheikh", "Farooq", "Javed", "Qureshi", "Siddiqui", "Tariq"]
        guardians = ["Mohammad Khan", "Imran Ahmed", "Usman Malik", "Khalid Hussain", "Tariq Iqbal", "Farooq Raza"]
        students = []
        for index in range(1, 301):
            full_first = first_names[(index * 7) % len(first_names)]
            surname = surnames[(index * 5) % len(surnames)]
            student = db.query(Student).filter_by(organization_id=org.id, admission_no=f"DMS-{index:04d}").one_or_none()
            if student is None:
                student = Student(organization_id=org.id, admission_no=f"DMS-{index:04d}",
                    first_name=full_first, last_name=surname, gender="female" if index % 2 == 0 else "male",
                    date_of_birth=date(2010 + index % 8, (index % 12) + 1, (index % 27) + 1),
                    admission_date=date(2026, 4, 1), is_active=True, father_name=guardians[index % len(guardians)])
                db.add(student)
                db.flush()
            students.append(student)
            classroom = classrooms[((index - 1) // 30) % len(classrooms)]
            enrollment = db.query(StudentEnrollment).filter_by(student_id=student.id, session_id=session.id).one_or_none()
            if enrollment is None:
                db.add(StudentEnrollment(student_id=student.id, session_id=session.id, classroom_id=classroom.id,
                    roll_number=f"{((index - 1) % 30) + 1:02d}", enrollment_date=date(2026, 4, 1),
                    discount_percent=Decimal("0.00"), is_active=True))

        db.flush()

        # Terms and exams support both saved-result and upcoming-exam showcases.
        term_names = ["Mid-Year Term", "Final Term"]
        terms = []
        for name in term_names:
            term = db.query(Term).filter_by(organization_id=org.id, academic_year_id=session.id, name=name).one_or_none()
            if term is None:
                term = Term(name=name, academic_year_id=session.id, organization_id=org.id)
                db.add(term)
                db.flush()
            terms.append(term)
        exams = []
        for name, start, end, term, published in [
            ("Mid-Year Assessment", date(2026, 10, 12), date(2026, 10, 23), terms[0], True),
            ("Final Term Examinations", date(2027, 2, 15), date(2027, 2, 26), terms[1], False),
        ]:
            exam = db.query(Exam).filter_by(organization_id=org.id, name=name, term_id=term.id).one_or_none()
            if exam is None:
                exam = Exam(name=name, start_date=start, end_date=end, weightage=0.5,
                            is_published=published, is_locked=published, organization_id=org.id, term_id=term.id)
                db.add(exam)
                db.flush()
            exams.append(exam)
        papers = {}
        for exam_index, exam in enumerate(exams):
            for classroom in classrooms:
                for subject_index, subject in enumerate(subjects):
                    paper = db.query(ExamPaper).filter_by(exam_id=exam.id, classroom_id=classroom.id, subject_id=subject.id).one_or_none()
                    if paper is None:
                        paper = ExamPaper(exam_id=exam.id, classroom_id=classroom.id, subject_id=subject.id,
                                          total_marks=100, pass_marks=40)
                        db.add(paper)
                        db.flush()
                    papers[(exam_index, classroom.id, subject.id)] = paper

        for enrollment in db.query(StudentEnrollment).filter_by(session_id=session.id).all():
            classroom = db.get(Classroom, enrollment.classroom_id)
            if not classroom:
                continue
            for subject_index, subject in enumerate(subjects):
                paper = papers[(0, classroom.id, subject.id)]
                if db.query(ExamResult).filter_by(exam_paper_id=paper.id, student_enrollment_id=enrollment.id).one_or_none() is None:
                    db.add(ExamResult(exam_paper_id=paper.id, student_enrollment_id=enrollment.id,
                                      obtained_marks=54 + ((enrollment.id * 13 + subject_index * 7) % 45)))

        # Recent three months of school-day attendance, with plausible variation.
        enrollments = {row.student_id: row for row in db.query(StudentEnrollment).filter_by(session_id=session.id).all()}
        existing_attendance = {(row.student_id, row.class_id, row.date) for row in db.query(Attendance).filter(
            Attendance.session_id == session.id, Attendance.date >= date(2026, 9, 1), Attendance.date <= date(2026, 11, 30)
        ).all()}
        day = date(2026, 9, 1)
        while day <= date(2026, 11, 30):
            if day.weekday() < 5:
                for student in students:
                    enrollment = enrollments[student.id]
                    key = (student.id, enrollment.classroom_id, day)
                    if key not in existing_attendance:
                        selector = (student.id + day.day) % 20
                        status = "absent" if selector == 0 else "late" if selector in (1, 2) else "present"
                        db.add(Attendance(student_id=student.id, class_id=enrollment.classroom_id,
                                          session_id=session.id, date=day, status=status))
                        existing_attendance.add(key)
            day += timedelta(days=1)

        # Academic-year fee snapshots plus monthly transaction and allocation history.
        month_names = ("April", "May", "June", "July", "August", "September", "October", "November", "December", "January", "February", "March")
        for student_index, student in enumerate(students, 1):
            enrollment = db.query(StudentEnrollment).filter_by(student_id=student.id, session_id=session.id).one()
            classroom = db.get(Classroom, enrollment.classroom_id)
            structure = db.query(FeeStructure).filter_by(organization_id=org.id, class_id=classroom.id, session_id=session.id).one()
            for month_index, month_name in enumerate(month_names):
                year = 2026 if month_index < 9 else 2027
                period = date(year, (month_index % 12) + 1, 1)
                fee = db.query(StudentFee).filter_by(organization_id=org.id, student_id=student.id,
                    session_id=session.id, billing_period=period).one_or_none()
                admission_fee = Decimal("5000.00") if month_index == 0 else Decimal("0.00")
                exam_fee = Decimal("1000.00") if month_index in (5, 11) else Decimal("0.00")
                total = structure.monthly_fee + admission_fee + exam_fee
                if fee is None:
                    fee = StudentFee(organization_id=org.id, student_id=student.id, class_id=classroom.id,
                        session_id=session.id, month=month_name, billing_period=period,
                        admission_fee=admission_fee, monthly_fee=structure.monthly_fee, exam_fee=exam_fee,
                        total_amount=total, discount_percent=Decimal("0.00"), discount_amount=Decimal("0.00"),
                        final_amount=total, paid_amount=Decimal("0.00"), status="unpaid")
                    db.add(fee)
                    db.flush()
                # Seed historic transactions through November 2026. Stable receipt
                # IDs make reruns safe and keep amounts tied to the fee snapshot.
                if year == 2026 and month_index <= 7 and (student_index + month_index) % 5 != 0:
                    receipt = f"DMS-2026-{student_index:04d}-{month_index + 1:02d}"
                    payment = db.query(FeeTransaction).filter_by(organization_id=org.id, receipt_no=receipt).one_or_none()
                    if payment is None:
                        cash = fee.final_amount if (student_index + month_index) % 4 else (fee.final_amount * Decimal("0.65")).quantize(Decimal("0.01"))
                        payment = FeeTransaction(student_fee_id=fee.id, organization_id=org.id,
                            student_id=student.id, session_id=session.id, amount=cash, payment_date=period + timedelta(days=5),
                            receipt_no=receipt, created_by=owner.id, idempotency_key=None,
                            paid_amount_after=cash, fee_status_after="paid" if cash == fee.final_amount else "partial")
                        db.add(payment)
                        db.flush()
                        db.add(FeeAllocation(organization_id=org.id, student_id=student.id, session_id=session.id,
                            transaction_id=payment.id, student_fee_id=fee.id, amount=cash))
                        fee.paid_amount = cash
                        fee.status = "paid" if cash == fee.final_amount else "partial"

        category_names = ["Teaching Resources", "Utilities", "Transport", "Maintenance", "Activities"]
        categories = []
        for name in category_names:
            category = db.query(ExpenseCategory).filter_by(organization_id=org.id, name=name).one_or_none()
            if category is None:
                category = ExpenseCategory(organization_id=org.id, name=name)
                db.add(category)
                db.flush()
            categories.append(category)
        for month_index in range(12):
            year = 2026 if month_index < 9 else 2027
            month = (month_index % 12) + 1
            expense_date = date(year, month, 10)
            for category_index, category in enumerate(categories):
                description = f"Demo {category.name.lower()} expense {year}-{month:02d}"
                existing = db.query(Expense.id).filter_by(organization_id=org.id, academic_year_id=session.id,
                    category_id=category.id, description=description, expense_date=expense_date.isoformat()).first()
                if existing is None:
                    amount = Decimal(18000 + month_index * 1250 + category_index * 3600)
                    db.add(Expense(organization_id=org.id, academic_year_id=session.id, category_id=category.id,
                                   description=description, amount=amount, expense_date=expense_date.isoformat(), created_by=owner.id))

        db.commit()
        print(f"Seeded {DEMO_ORG_NAME}: 300 students, 10 classrooms, {len(teacher_names)} teachers, attendance, exams, fee history and expenses.")
    except Exception:
        db.rollback()
        raise


if __name__ == "__main__":
    main()
