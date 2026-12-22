"""Synthetic SQLite measurements for fee management routes."""
from datetime import date
from decimal import Decimal
from time import perf_counter
import unittest
from sqlalchemy import event
import test_fee_integrity as fixture
from app.models.students import Student
from app.models.student_enrollment import StudentEnrollment
from app.routers import student_fee as routes

class FeeManagementPerformance(unittest.TestCase):
    def setUp(self):
        fixture.FeeIntegrityTests.setUp(self)

    def measure(self, function):
        queries = []
        def count(*args): queries.append(1)
        event.listen(self.engine, "before_cursor_execute", count)
        started = perf_counter()
        try:
            result = function()
        finally:
            elapsed = (perf_counter() - started) * 1000
            event.remove(self.engine, "before_cursor_execute", count)
        return result, len(queries), elapsed

    def test_generation_and_single_collection_measurements(self):
        for sid in range(2, 31):
            self.db.add(Student(id=sid, organization_id=1, first_name="Synthetic", admission_no=f"PERF-{sid}"))
            self.db.flush()
            self.db.add(StudentEnrollment(student_id=sid, classroom_id=1, session_id=1, is_active=True,
                         enrollment_date=date(2026, 4, 1), discount_percent=Decimal("12.50")))
        self.db.commit()
        generate = lambda: routes.generate_monthly_fees(1, "2026-05", False, self.db, self.actor, self.session)
        first, first_count, first_ms = self.measure(generate)
        repeated, repeated_count, repeated_ms = self.measure(generate)
        result, collect_count, collect_ms = self.measure(lambda: fixture.FeeIntegrityTests.pay(self))
        self.assertIn("30 fees generated", first["message"])
        self.assertIn("0 fees generated", repeated["message"])
        self.assertEqual(result["paid_amount"], "250.25")
        self.assertLessEqual(repeated_count, 6)
        print(f"fee management new_generation queries={first_count} ms={first_ms:.2f}; repeat_generation queries={repeated_count} ms={repeated_ms:.2f}; collect queries={collect_count} ms={collect_ms:.2f}")
