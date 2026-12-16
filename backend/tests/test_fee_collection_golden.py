"""Golden collection output from the unmodified HEAD collection services."""
import json
import os
from datetime import date
from pathlib import Path
from unittest.mock import patch
import unittest

import test_fee_collection_query_counts as baseline
from app.models.student_fee import StudentFee
from app.models.fee_transection import FeeTransaction
from app.services.fee_reads import receipt_info

FIXTURE = Path(__file__).parent / "fixtures" / "fee_collection_golden.json"


class CollectionGolden(baseline.CollectionQueryCounts):
    # Only this scenario is collected from this class.
    test_one_month = test_six_months = test_twelve_months = None

    def setUp(self):
        with patch("app.services.fee_collection.business_today", return_value=date(2026, 12, 1)):
            super().setUp()

    def test_golden(self):
        results = {}
        for count in (1, 6, 12):
            if count != 1:
                self.doCleanups()
                self.setUp()
            months = (["2026-05"] if count == 1 else
                      [f"2026-{m:02d}" for m in range(5, 11)] if count == 6 else
                      [f"2026-{m:02d}" for m in range(4, 13)] + ["2027-01", "2027-02", "2027-03"])
            with patch("app.services.multi_fee_collection.business_today", return_value=date(2026, 12, 1)), \
                 patch("app.services.fee_collection.business_today", return_value=date(2026, 12, 1)):
                advance, advance_preview = self.preview([], period_type="advance_only", amount="50.00", retain_excess_as_credit=True)
                self.confirm(advance, advance_preview, "golden-advance-key")
                request, preview = self.preview(months, period_type="custom", amount="100.00", credit_amount="25.00")
                result = self.confirm(request, preview, "golden-collection-key")
            fees = self.db.query(StudentFee).order_by(StudentFee.id).all()
            payments = self.db.query(FeeTransaction).order_by(FeeTransaction.id).all()
            results[str(count)] = {"preview": preview, "confirm": result,
                "receipt": receipt_info(self.db, self.actor, result["transaction_id"]),
                "fee_balances": [{"id": f.id, "paid": str(f.paid_amount), "status": f.status} for f in fees],
                "payments": [{"id": p.id, "amount": str(p.amount), "receipt_no": p.receipt_no} for p in payments]}
        if os.getenv("WRITE_FEE_GOLDEN") == "1":
            FIXTURE.parent.mkdir(parents=True, exist_ok=True)
            FIXTURE.write_text(json.dumps(results, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        self.assertEqual(results, json.loads(FIXTURE.read_text(encoding="utf-8")))
