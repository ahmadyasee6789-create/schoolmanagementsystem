import unittest
from datetime import date, datetime, timezone
from types import SimpleNamespace
from unittest.mock import patch
from fastapi import HTTPException

from app.services.business_time import business_today
from app.services.fee_collection import collect_fee_payment


class BusinessDateTests(unittest.TestCase):
    def test_karachi_midnight_and_new_year(self):
        for instant, expected in [
            (datetime(2026, 12, 31, 18, 59, tzinfo=timezone.utc), date(2026, 12, 31)),
            (datetime(2026, 12, 31, 19, 1, tzinfo=timezone.utc), date(2027, 1, 1)),
        ]:
            with self.subTest(instant=instant), patch("app.services.business_time.datetime") as clock:
                clock.now.side_effect = lambda zone: instant.astimezone(zone)
                self.assertEqual(business_today(), expected)

    def test_payment_without_receiver_rejected(self):
        actor = SimpleNamespace(id=None, org_id=1, org_role="admin")
        with self.assertRaises(HTTPException) as failure:
            collect_fee_payment(None, actor, 1, "1.00", "test-key-123")
        self.assertEqual(failure.exception.status_code, 422)
