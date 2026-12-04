"""Loopback-only, in-memory fixture for the withdrawal browser regression."""
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["DATABASE_URL"] = "sqlite://"
os.environ.pop("TEST_POSTGRES_URL", None)

import uvicorn
from test_student_withdrawals import StudentWithdrawalTests
from app.models.users import OrganizationMember
from app.routers import acadmic_session, classes

fixture = StudentWithdrawalTests()
fixture.setUp()
fixture.db.add(OrganizationMember(id=1, user_id=1, organization_id=1, role="admin"))
fixture.db.commit()
fixture.app.include_router(acadmic_session.router)
fixture.app.include_router(classes.router)


@fixture.app.get("/__withdrawal_test_fixture__")
def identity():
    return {"disposable": True, "module": "student-withdrawals"}


@fixture.app.get("/auth/me")
def current_user():
    return {"id": 1, "org_id": 1, "org_role": "admin", "full_name": "Test Admin"}


if __name__ == "__main__":
    try:
        uvicorn.run(fixture.app, host="127.0.0.1", port=8320)
    finally:
        fixture.tearDown()
