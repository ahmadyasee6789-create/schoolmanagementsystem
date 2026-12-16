"""Class-wide marks entry against synthetic fixtures and the existing API services."""
from datetime import date
from types import SimpleNamespace
import unittest

from fastapi import HTTPException
from sqlalchemy import event

import test_fee_integrity as fixture
from app.models.exams import Exam, ExamPaper, ExamResult, GradeScale, Subject, Term
from app.models.student_enrollment import StudentEnrollment
from app.models.result_criteria import ResultCriteria
from app.models.academic_session import AcademicSession
from app.models.classroom import Classroom, Grade
from app.services.exam_result_sheets import saved_result_groups
from app.models.students import Student
from app.routers.exams_results import create_exam_result, create_exam_results_bulk, get_exam_results
from app.routers.promotion import preview_promotion, promote_students
from app.schemas.exam_result import ExamResultCreate


class ExamResultEntryTests(unittest.TestCase):
    def setUp(self):
        fixture.FeeIntegrityTests.setUp(self)
        self.db.add(Term(id=1, name="Term 1", academic_year_id=1, organization_id=1))
        self.db.flush()
        self.exam = Exam(id=1, name="Final", start_date=date(2026, 10, 1), end_date=date(2026, 10, 7),
                         term_id=1, organization_id=1)
        self.db.add(self.exam)
        self.db.add_all(Subject(id=i, name=f"Subject {i}", organization_id=1, session_id=1) for i in range(1, 5))
        self.db.add_all(Student(id=i, first_name=f"Student {i}", admission_no=f"TEST-{i}", organization_id=1)
                        for i in range(2, 5))
        self.db.flush()
        self.db.add_all(ExamPaper(id=i, exam_id=1, classroom_id=1, subject_id=i, total_marks=100, pass_marks=40)
                        for i in range(1, 5))
        self.db.add_all(StudentEnrollment(student_id=i, session_id=1, classroom_id=1) for i in range(2, 5))
        self.db.commit()
        self.enrollments = {row.student_id: row.id for row in self.db.query(StudentEnrollment).all()}

    def mark(self, paper, student, value):
        return ExamResultCreate(exam_paper_id=paper, student_enrollment_id=self.enrollments[student], obtained_marks=value)

    def bulk(self, *marks):
        return create_exam_results_bulk(list(marks), self.db, self.actor, self.session)

    def test_bulk_reuses_result_and_reports_only_the_invalid_cell_as_failed(self):
        enrollment = self.enrollments[1]
        existing = ExamResult(exam_paper_id=1, student_enrollment_id=enrollment, obtained_marks=20)
        missing = ExamResult(exam_paper_id=2, student_enrollment_id=enrollment, obtained_marks=None)
        self.db.add_all([existing, missing])
        self.db.commit()
        self.assertEqual([result.id for result in get_exam_results(1, self.db, self.actor, self.session)], [existing.id])

        response = self.bulk(self.mark(1, 1, 41), self.mark(2, 1, 0), self.mark(3, 1, 101))
        self.assertEqual({result.id: result.obtained_marks for result in response["succeeded"]}, {existing.id: 41, missing.id: 0})
        self.assertEqual([row["index"] for row in response["failed"]], [2])
        self.assertEqual(self.db.query(ExamResult).count(), 2)

    def test_locked_exam_rejects_bulk_and_single_writes(self):
        self.bulk(self.mark(1, 1, 35))
        self.exam.is_locked = True
        self.db.commit()
        response = self.bulk(self.mark(1, 1, 40), self.mark(2, 1, 48))
        self.assertEqual(response["succeeded"], [])
        self.assertEqual([row["error"] for row in response["failed"]], ["Exam is locked"] * 2)
        with self.assertRaises(HTTPException) as raised:
            create_exam_result(self.mark(2, 1, 48), self.db, self.actor, self.session)
        self.assertEqual(raised.exception.status_code, 409)
        self.assertEqual(self.db.query(ExamResult).one().obtained_marks, 35)

    def test_exam_results_loads_papers_and_tenant_grades_in_two_queries(self):
        self.db.add_all([
            GradeScale(organization_id=1, min_percentage=40, max_percentage=80, grade="B", gpa=3),
            GradeScale(organization_id=1, min_percentage=80, max_percentage=100, grade="A", gpa=4),
            GradeScale(organization_id=2, min_percentage=0, max_percentage=100, grade="Other"),
        ])
        self.db.commit()
        self.bulk(*(self.mark(paper, 1, value) for paper, value in enumerate((39, 40, 80, 100), 1)))
        self.db.expunge_all()
        statements = []

        def record(_conn, _cursor, statement, _parameters, _context, _many):
            statements.append(statement)

        event.listen(self.engine, "before_cursor_execute", record)
        try:
            results = get_exam_results(1, self.db, self.actor, SimpleNamespace(id=1))
        finally:
            event.remove(self.engine, "before_cursor_execute", record)
        self.assertEqual(len(statements), 2)
        self.assertEqual({r.obtained_marks: (r.grade, r.gpa) for r in results},
                         {39: (None, None), 40: ("B", 3), 80: ("A", 4), 100: ("A", 4)})

    def test_existing_promotion_preview_returns_shared_overall_evaluation(self):
        rows = [(40, 40, 40, 40), (39, 39, 40, 41), (39, 39, 39, 90), (90,)]
        response = self.bulk(*(self.mark(paper, student, value)
                               for student, marks in enumerate(rows, 1) for paper, value in enumerate(marks, 1)))
        self.assertEqual(response["failed"], [])
        summary = preview_promotion(1, 1, self.db, self.actor, self.session)
        self.assertEqual(summary["passed_students"], [])
        self.assertEqual({r["student_id"]: (r["percentage"], r["failed_count"]) for r in summary["failed_students"]},
                         {1: (40.0, 0), 2: (39.75, 2), 3: (51.75, 3)})
        self.assertEqual([row["student_id"] for row in summary["no_result_students"]], [4])

    def test_student_can_pass_exam_below_promotion_cutoff(self):
        self.db.add(ResultCriteria(tenant_id=1, pass_percentage=50, promotion_percentage=60))
        self.db.commit()
        for student, score in [(1, 55), (2, 60), (3, 49)]:
            self.bulk(*(self.mark(paper, student, score) for paper in range(1, 5)))
        preview = preview_promotion(1, 1, self.db, self.actor, self.session)
        report = saved_result_groups(self.db, 1, self.session.id, exam_id=1)
        grades = {r["student_id"]: r["result"] for r in report}
        self.assertEqual(grades, {1: "PASSED", 2: "PASSED", 3: "FAILED", 4: "INCOMPLETE"})
        self.assertEqual([r["student_id"] for r in preview["passed_students"]], [2])
        held = {r["student_id"]: r["result"] for r in preview["failed_students"]}
        self.assertEqual(held, {1: grades[1], 3: grades[3]})
        self.actor.org_role = "admin"
        self.db.add(AcademicSession(id=3, name="Next year", start_date=date(2027, 4, 1),
                                    end_date=date(2028, 3, 31), organization_id=1))
        self.db.add(Grade(id=3, organization_id=1, name="Next grade", display_order=1))
        self.db.flush()
        self.db.add(Classroom(organization_id=1, grade_id=3, section="A", academic_year_id=3))
        self.db.commit()
        outcome = promote_students(1, 1, 3, self.db, self.actor, self.session)
        self.assertEqual(outcome["promoted_students"], 1)
        self.assertEqual(self.db.query(StudentEnrollment).filter_by(session_id=3).one().student_id, 2)

    def test_school_with_five_seeded_grade_slots_promotes_to_next_configured_grade(self):
        self.actor.org_role = "admin"
        for paper in range(1, 5):
            self.bulk(self.mark(paper, 2, 75))

        self.db.query(Grade).filter_by(id=1, organization_id=1).update({"display_order": 1})
        self.db.add(AcademicSession(id=3, name="Next year", start_date=date(2027, 4, 1),
                                    end_date=date(2028, 3, 31), organization_id=1))
        configured_grades = [
            Grade(id=3, organization_id=1, name="Grade 3", display_order=3),
            Grade(id=4, organization_id=1, name="Grade 4", display_order=5),
            Grade(id=5, organization_id=1, name="Grade 5", display_order=7),
            Grade(id=6, organization_id=1, name="Grade 6", display_order=9),
        ]
        self.db.add_all(configured_grades)
        self.db.flush()
        self.db.add_all(Classroom(organization_id=1, grade_id=grade.id, section="A", academic_year_id=3)
                        for grade in configured_grades)
        self.db.commit()

        outcome = promote_students(1, 1, 3, self.db, self.actor, self.session)

        promoted_enrollment = self.db.query(StudentEnrollment).filter_by(student_id=2, session_id=3).one()
        self.assertEqual(outcome["promoted_students"], 1)
        self.assertEqual(promoted_enrollment.classroom.grade_id, 3)
