"""Baseline SQL statement counts for synthetic multi-session collections."""
from datetime import date
from decimal import Decimal
import unittest

from sqlalchemy import event

import test_fee_multi as fixtures
from app.models.academic_session import AcademicSession
from app.models.student_fee import StudentFee
from app.services.fee_collection import collect_fee_payment


class CollectionQueryCounts(unittest.TestCase):
    preview = fixtures.MultiFeeTests.preview
    confirm = fixtures.MultiFeeTests.confirm

    def setUp(self):
        fixtures.MultiFeeTests.setUp(self)
        self.db.add(AcademicSession(id=3, organization_id=1, name="2025-26",
                                    start_date=date(2025, 4, 1), end_date=date(2026, 3, 31)))
        self.db.add(StudentFee(id=2, organization_id=1, student_id=1, class_id=1, session_id=3,
                               month="April", billing_period=date(2025, 4, 1), monthly_fee=Decimal("700"),
                               total_amount=Decimal("700"), final_amount=Decimal("700")))
        self.db.commit()
        collect_fee_payment(self.db, self.actor, 2, Decimal("100"), "past-session-payment")
        collect_fee_payment(self.db, self.actor, 1, Decimal("100"), "current-session-payment")

    def measure(self, months):
        counts = []
        def count(_conn, _cursor, _statement, _parameters, _context, _many):
            counts.append(1)
        self.db.expunge_all()
        event.listen(self.engine, "before_cursor_execute", count)
        try:
            request, preview = self.preview(months, period_type="custom", amount="100.00")
            preview_count = len(counts)
            counts.clear()
            result = self.confirm(request, preview, "baseline-query-count")
            confirm_count = len(counts)
        finally:
            event.remove(self.engine, "before_cursor_execute", count)
        self.assertEqual(len(preview["obligations"]), len(months))
        self.assertEqual(result["cash_received"], "100.00")
        print(f"\nfee query counts months={len(months)} preview={preview_count} confirm={confirm_count}")

    def test_one_month(self):
        self.measure(["2026-05"])

    def test_six_months(self):
        self.measure([f"2026-{month:02d}" for month in range(5, 11)])

    def test_twelve_months(self):
        self.measure([f"2026-{month:02d}" for month in range(4, 13)] + ["2027-01", "2027-02", "2027-03"])


if __name__ == "__main__":
    unittest.main()
