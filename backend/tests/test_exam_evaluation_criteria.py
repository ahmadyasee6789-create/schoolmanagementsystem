import unittest

from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.models.result_criteria import ResultCriteria
import test_exam_result_entry as fixture
from app.routers import result_criteria
from app.routers import subjects as subject_routes
from app.services.exam_evaluation import calculate_student_result


class ResultCriteriaCalculationTests(unittest.TestCase):
    def setUp(self):
        self.criteria = {
            "pass_percentage": 50,
            "promotion_percentage": 50,
            "allowed_failed_subjects": 0,
            "require_compulsory_subjects_pass": True,
        }

    def test_failed_compulsory_subject_fails_despite_high_overall(self):
        marks = [
            {"name": "English Dictation", "total": 100, "obtained": 60, "pass": 50},
            {"name": "Urdu Dictation", "total": 100, "obtained": 40, "pass": 50},
            {"name": "Mathematics", "total": 100, "obtained": 100, "pass": 50},
        ]
        result = calculate_student_result(marks, self.criteria, ["English Dictation", "Urdu Dictation"])
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(result["overallPercentage"], 66.67)
        self.assertEqual(result["failedSubjects"], 1)
        self.assertEqual(result["failedCompulsorySubjects"], ["Urdu Dictation"])
        self.assertIn("Failed compulsory subject", result["remarks"])

    def test_school_can_allow_failed_subjects_and_disable_compulsory_rule(self):
        marks = [{"name": "Mathematics", "total": 100, "obtained": 40, "pass": 50},
                 {"name": "Science", "total": 100, "obtained": 80, "pass": 50}]
        criteria = {**self.criteria, "allowed_failed_subjects": 1, "require_compulsory_subjects_pass": False}
        self.assertEqual(calculate_student_result(marks, criteria, ["Mathematics"])["status"], "PASS")

    def test_result_is_incomplete_when_marks_are_missing(self):
        marks = [{"name": "Math", "total": 100, "obtained": None, "pass": 50}]
        self.assertEqual(calculate_student_result(marks, self.criteria)["status"], "INCOMPLETE")


class ResultCriteriaApiTests(unittest.TestCase):
    def setUp(self):
        fixture.ExamResultEntryTests.setUp(self)
        self.actor.org_role = "admin"
        self.app = FastAPI()
        self.app.include_router(result_criteria.router)
        self.app.include_router(subject_routes.router)
        self.app.dependency_overrides[result_criteria.get_db] = lambda: self.db
        self.app.dependency_overrides[result_criteria.get_current_user] = lambda: self.actor
        self.app.dependency_overrides[subject_routes.get_db] = lambda: self.db
        self.app.dependency_overrides[subject_routes.get_current_user] = lambda: self.actor
        self.app.dependency_overrides[subject_routes.get_active_session] = lambda: self.session
        self.client = TestClient(self.app)
        self.addCleanup(self.client.close)

    def test_read_creates_one_tenant_default_and_update_is_scoped(self):
        response = self.client.get("/result-criteria")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(float(response.json()["pass_percentage"]), 50)
        self.assertEqual(self.db.query(ResultCriteria).count(), 1)
        updated = self.client.put("/result-criteria", json={
            "pass_percentage": 65, "promotion_percentage": None, "allowed_failed_subjects": 1,
            "require_compulsory_subjects_pass": False,
        })
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(float(self.db.query(ResultCriteria).filter_by(tenant_id=1).one().pass_percentage), 65)
        other = ResultCriteria(tenant_id=2, pass_percentage=50, promotion_percentage=50,
                               allowed_failed_subjects=0, require_compulsory_subjects_pass=True)
        self.db.add(other); self.db.commit()
        self.assertEqual(float(self.db.query(ResultCriteria).filter_by(tenant_id=2).one().pass_percentage), 50)

    def test_only_admins_can_change_criteria_and_values_are_validated(self):
        self.actor.org_role = "teacher"
        payload = {"pass_percentage": 50, "promotion_percentage": 50, "allowed_failed_subjects": 0,
                   "require_compulsory_subjects_pass": True}
        self.assertEqual(self.client.put("/result-criteria", json=payload).status_code, 403)
        self.actor.org_role = "admin"
        for invalid in ({**payload, "pass_percentage": 101}, {**payload, "promotion_percentage": -1},
                        {**payload, "allowed_failed_subjects": -1}):
            self.assertEqual(self.client.put("/result-criteria", json=invalid).status_code, 422)

    def test_subject_compulsory_flag_and_code_are_saved_with_tenant_scope(self):
        created = self.client.post("/subjects", json={"name": "Urdu Dictation", "code": "URD-D", "is_compulsory": True})
        self.assertEqual(created.status_code, 200)
        self.assertTrue(created.json()["is_compulsory"])
        self.assertEqual(created.json()["code"], "URD-D")
        subject_id = created.json()["id"]
        updated = self.client.put(f"/subjects/{subject_id}", json={"is_compulsory": False})
        self.assertEqual(updated.status_code, 200)
        self.assertFalse(updated.json()["is_compulsory"])


if __name__ == "__main__":
    unittest.main()
