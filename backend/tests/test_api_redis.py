"""Cache and distributed limiter tests; external services must be disposable/loopback."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal
import os
import statistics
from threading import Barrier
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit
from uuid import uuid4

from alembic.migration import MigrationContext
from alembic.operations import Operations
from fastapi import Depends, FastAPI, Request
from fastapi.testclient import TestClient
from redis import Redis, RedisError
from sqlalchemy import event
from sqlalchemy.orm import Session

import test_fee_integrity as fixture
from app.models.academic_session import AcademicSession
from app.models.attendance import Attendance
from app.models.cache_revision import cache_revisions
from app.models.classroom import Classroom
from app.models.exams import Exam, Term
from app.models.fee_transection import FeeTransaction
from app.models.students import Student
from app.models.student_enrollment import StudentEnrollment
from app.models.users import Organization, OrganizationMember, User
from app.routers import auth, dashboard, exam_timetable
from app.services import api_cache, api_rate_limit
from app.services.business_time import business_today
from app.services.fee_collection import collect_fee_payment
from app.utils.hash import create_access_token


class MemoryRedis:
    def __init__(self):
        self.values = {}
        self.now = 0

    def get(self, key):
        item = self.values.get(key)
        return item[0] if item and item[1] > self.now else None

    def set(self, key, value, ex):
        self.values[key] = (value, self.now + ex)


def make_test_redis():
    url = os.getenv("TEST_REDIS_URL")
    if not url:
        return None
    parsed = urlsplit(url)
    if parsed.scheme != "redis" or parsed.hostname not in {"127.0.0.1", "::1"} or not parsed.port:
        raise ValueError("TEST_REDIS_URL must identify a disposable, literal loopback Redis instance")
    return Redis.from_url(url, decode_responses=True, socket_connect_timeout=2, socket_timeout=2)


class CacheTests(unittest.TestCase):
    def setUp(self):
        fixture.FeeIntegrityTests.setUp(self)
        self.addCleanup(patch.stopall)
        patch.dict(os.environ, {"REDIS_CACHE_ENABLED": "1", "SCHOOLIX_REDIS_NAMESPACE": uuid4().hex}).start()
        patch.object(api_cache, "_ready", True).start()
        patch.object(api_cache, "_retry_after", 0).start()
        self.redis = make_test_redis() or MemoryRedis()
        if isinstance(self.redis, Redis):
            self.addCleanup(self.redis.close)
        patch.object(api_cache, "redis_client", self.redis).start()
        self.actor.org_role = "admin"
        self.db.add(OrganizationMember(id=1, user_id=1, organization_id=1, role="admin"))
        self.db.add(User(id=2, full_name="Other admin", email="other-admin@example.invalid"))
        self.db.flush()
        self.db.add(OrganizationMember(id=2, user_id=2, organization_id=2, role="admin"))
        self.db.add(FeeTransaction(organization_id=1, student_id=1, session_id=1, amount=Decimal("1700.25"),
                                   payment_date=business_today(), receipt_no="CACHE-FIXTURE", created_by=1))
        self.db.commit()
        if self.engine.dialect.name == "postgresql":
            from importlib.util import spec_from_file_location, module_from_spec
            from pathlib import Path
            path = Path(__file__).resolve().parents[1] / "alembic/versions/y94fa925e721_api_cache_revisions.py"
            spec = spec_from_file_location("cache_revision_migration", path)
            migration = module_from_spec(spec)
            spec.loader.exec_module(migration)
            with self.engine.begin() as connection:
                cache_revisions.drop(connection)
                with Operations.context(MigrationContext.configure(connection)):
                    migration.upgrade()
            api_cache.initialize_cache(self.engine)
            self.assertTrue(api_cache.cache_enabled())
        else:
            for org in (1, 2):
                for scope in ("dashboard", "exam_options"):
                    self.db.execute(cache_revisions.insert().values(organization_id=org, scope=scope,
                                    revision=uuid4().hex, transaction_id=0))
            self.db.commit()
        self.session = self.db.get(AcademicSession, 1)
        self.session.name

    def stats(self, actor=None, session=None):
        return dashboard.get_dashboard_stats(self.db, actor or self.actor, session or self.session)

    def count_call(self, fn):
        statements = []
        def capture(*args):
            statements.append(args[2])
        event.listen(self.engine, "before_cursor_execute", capture)
        start = time.perf_counter()
        try:
            value = fn()
        finally:
            event.remove(self.engine, "before_cursor_execute", capture)
        return value, len(statements), (time.perf_counter() - start) * 1000

    def test_dashboard_hit_miss_scope_and_query_count(self):
        with patch.object(api_cache, "_ready", False):
            uncached, baseline_count, _ = self.count_call(self.stats)
        first, miss_count, _ = self.count_call(self.stats)
        second, hit_count, _ = self.count_call(self.stats)
        self.assertEqual((baseline_count, miss_count, hit_count), (5, 5, 1))
        self.assertEqual(uncached, first)
        self.assertEqual(first, second)
        other = SimpleNamespace(id=2, org_id=2, org_role="admin")
        self.assertEqual(self.stats(other, self.db.get(AcademicSession, 2))["overview"]["students"]["total"], 0)
        unauthorized = SimpleNamespace(id=2, org_id=1, org_role="admin")
        from fastapi import HTTPException
        with self.assertRaises(HTTPException) as rejected:
            self.stats(unauthorized)
        self.assertEqual(rejected.exception.status_code, 403)

    def test_cache_role_change_and_revision_key_parameters(self):
        self.assertEqual(self.stats()["financials"]["revenue"]["yearTotal"], 1700.25)
        admin_key = api_cache.cache_key("dashboard", "revision", self.actor, session=1)
        teacher = SimpleNamespace(id=1, org_id=1, org_role="teacher")
        self.assertNotEqual(admin_key, api_cache.cache_key("dashboard", "revision", teacher, session=1))
        self.assertNotEqual(admin_key, api_cache.cache_key("dashboard", "revision", self.actor, session=2))
        self.db.get(OrganizationMember, 1).role = "teacher"
        self.db.commit()
        self.session.name
        result, queries, _ = self.count_call(lambda: self.stats(teacher))
        self.assertEqual(queries, 4)
        self.assertEqual(result["financials"]["revenue"]["yearTotal"], 0)
        self.assertEqual(result["overview"]["classes"], 0)
        cached, queries, _ = self.count_call(lambda: self.stats(teacher))
        self.assertEqual((cached, queries), (result, 1))

    def test_cache_expiration_and_redis_outage(self):
        key = api_cache.cache_key("dashboard", "test", self.actor)
        api_cache.write_cache(key, {"count": 1}, 1)
        self.assertEqual(api_cache.read_cache(key), {"count": 1})
        if isinstance(self.redis, MemoryRedis):
            self.redis.now += 1
        else:
            time.sleep(1.05)
        self.assertIsNone(api_cache.read_cache(key))
        with patch.object(self.redis, "get", side_effect=RedisError("offline")), patch.object(self.redis, "set") as write:
            result, queries, _ = self.count_call(self.stats)
            self.assertEqual(queries, 5)
            self.assertEqual(result["overview"]["students"]["total"], 1)
            write.assert_not_called()

    def test_exam_options_publication_and_normalized_scope(self):
        self.db.add(Term(id=1, organization_id=1, academic_year_id=1, name="Autumn"))
        self.db.flush()
        self.db.add(Exam(id=1, organization_id=1, term_id=1, name="Draft", start_date=date(2026, 12, 1),
                         end_date=date(2026, 12, 3), is_published=False))
        self.db.commit()
        with patch.object(api_cache, "_ready", False):
            _, uncached_count, _ = self.count_call(lambda: exam_timetable.get_options(None, self.db, self.actor))
        first, miss_count, _ = self.count_call(lambda: exam_timetable.get_options(None, self.db, self.actor))
        second, count, _ = self.count_call(lambda: exam_timetable.get_options(None, self.db, self.actor))
        self.assertEqual((uncached_count, miss_count, count), (3, 4, 1))
        self.assertEqual(first.model_dump(mode="json"), second.model_dump(mode="json"))
        manager = SimpleNamespace(id=1, org_id=1, org_role="manager")
        self.assertEqual(exam_timetable.get_options(None, self.db, manager).exams, [])

    def test_database_commit_fence_rollback_and_stale_repopulation(self):
        if self.engine.dialect.name != "postgresql":
            self.skipTest("Transactional invalidation requires PostgreSQL")
        def revision(session, org=1, scope="dashboard"):
            return session.execute(api_cache.revision_query(org, scope)).scalar_one()
        with patch.object(api_cache, "write_cache", wraps=api_cache.write_cache) as write:
            self.stats()
            old_key, old_response, ttl = write.call_args.args
        original = revision(self.db)
        other = revision(self.db, 2)
        options = revision(self.db, scope="exam_options")
        with Session(self.engine) as writer:
            writer.get(Student, 1).is_active = False
            writer.flush()
            self.assertEqual(revision(self.db), original)
            writer.rollback()
            self.assertEqual(revision(self.db), original)
            writer.get(Student, 1).is_active = False
            writer.commit()
        self.assertNotEqual(revision(self.db), original)
        self.assertEqual(revision(self.db, 2), other)
        self.assertEqual(revision(self.db, scope="exam_options"), options)
        # A delayed reader may still finish writing a response under the old
        # revision. Subsequent readers resolve the committed revision in SQL.
        api_cache.write_cache(old_key, old_response, ttl)
        latest, queries, _ = self.count_call(self.stats)
        self.assertEqual(queries, 5)
        self.assertEqual(latest["overview"]["students"]["active"], 0)
        self.assertEqual(self.count_call(self.stats)[1], 1)
        with Session(self.engine) as writer:
            writer.get(Classroom, 1).section = "B"
            writer.commit()
        self.assertNotEqual(revision(self.db, scope="exam_options"), options)

    def test_http_auth_and_subscription_checks_still_run_on_hit(self):
        app = FastAPI()
        app.include_router(dashboard.router)
        app.dependency_overrides[auth.get_db] = lambda: self.db
        with patch.dict(os.environ, {"SECRET_KEY": "cache-test-key-with-enough-entropy-123456789abcdef"}), TestClient(app) as client:
            token = create_access_token({"user_id": 1})
            headers = {"Authorization": f"Bearer {token}"}
            first = client.get("/dashboard/stats", headers=headers)
            self.assertEqual(first.status_code, 200, first.text)
            self.assertEqual(client.get("/dashboard/stats", headers=headers).json(), first.json())
            with patch.object(self.redis, "get", side_effect=RedisError("offline")):
                self.assertEqual(client.get("/dashboard/stats", headers=headers).json(), first.json())
            self.assertEqual(client.get("/dashboard/stats").status_code, 401)
            self.db.get(OrganizationMember, 1).role = "teacher"
            self.db.commit()
            self.assertEqual(client.get("/dashboard/stats", headers=headers).status_code, 403)
            self.db.get(OrganizationMember, 1).role = "admin"
            self.db.get(Organization, 1).status = "suspended"
            self.db.commit()
            self.assertEqual(client.get("/dashboard/stats", headers=headers).status_code, 403)
            self.db.get(User, 1).is_active = False
            self.db.commit()
            self.assertEqual(client.get("/dashboard/stats", headers=headers).status_code, 401)

    def test_financial_attendance_enrollment_and_exam_writes_invalidate(self):
        if self.engine.dialect.name != "postgresql":
            self.skipTest("Transactional invalidation requires PostgreSQL")
        def read(scope):
            return self.db.execute(api_cache.revision_query(1, scope)).scalar_one()
        for change in (
            lambda: self.db.add(Attendance(student_id=1, class_id=1, session_id=1, date=date.today(), status="present")),
            lambda: self.db.query(StudentEnrollment).filter_by(student_id=1).update({"is_active": False}),
            lambda: self.db.query(FeeTransaction).filter_by(receipt_no="CACHE-FIXTURE").update({"amount": Decimal("1800.25")}),
            lambda: self.db.query(OrganizationMember).filter_by(id=1).update({"role": "manager"}),
        ):
            before, lookup_before = read("dashboard"), read("exam_options")
            change()
            self.db.commit()
            self.assertNotEqual(read("dashboard"), before)
            self.assertEqual(read("exam_options"), lookup_before)
        self.db.add(Term(id=1, organization_id=1, academic_year_id=1, name="Final"))
        self.db.flush()
        self.db.add(Exam(id=1, organization_id=1, term_id=1, name="Exam", start_date=date(2026,12,1), end_date=date(2026,12,3)))
        self.db.commit()
        before, lookup_before = read("dashboard"), read("exam_options")
        self.db.get(Exam, 1).is_published = True
        self.db.commit()
        self.assertNotEqual(read("dashboard"), before)
        self.assertNotEqual(read("exam_options"), lookup_before)

    def test_real_payment_commit_and_idempotent_replay(self):
        if self.engine.dialect.name != "postgresql":
            self.skipTest("Transactional invalidation requires PostgreSQL")
        self.assertEqual(self.stats()["financials"]["revenue"]["yearTotal"], 1700.25)
        before = self.db.execute(api_cache.revision_query(1, "dashboard")).scalar_one()
        result = collect_fee_payment(self.db, self.actor, 1, Decimal("100.10"), "cache-payment-test-1")
        after = self.db.execute(api_cache.revision_query(1, "dashboard")).scalar_one()
        self.assertNotEqual(before, after)
        self.assertEqual(self.stats()["financials"]["revenue"]["yearTotal"], 1800.35)
        replay = collect_fee_payment(self.db, self.actor, 1, Decimal("100.10"), "cache-payment-test-1")
        self.assertEqual(replay, result)
        self.assertEqual(self.db.execute(api_cache.revision_query(1, "dashboard")).scalar_one(), after)

    def test_concurrent_commits_and_readers_use_independent_sessions(self):
        if self.engine.dialect.name != "postgresql":
            self.skipTest("Transactional invalidation requires PostgreSQL")
        self.stats()
        barrier = Barrier(2, timeout=5)
        def update(model, field, value):
            with Session(self.engine) as db:
                setattr(db.get(model, 1), field, value)
                db.flush()
                barrier.wait()
                db.commit()
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(update, Student, "is_active", False),
                       pool.submit(update, Classroom, "section", "B")]
            for future in futures:
                future.result(timeout=20)
        result = self.stats()
        self.assertEqual(result["overview"]["students"]["active"], 0)
        self.assertEqual(result["overview"]["studentsPerClass"][0]["class"], "Test Grade B")

    def test_new_organization_receives_own_revision_rows(self):
        if self.engine.dialect.name != "postgresql":
            self.skipTest("Transactional invalidation requires PostgreSQL")
        self.db.add(Organization(id=3, name="New fixture school"))
        self.db.commit()
        for scope in ("dashboard", "exam_options"):
            self.assertIsNotNone(self.db.execute(api_cache.revision_query(3, scope)).scalar_one_or_none())
        self.db.delete(self.db.get(Organization, 3))
        self.db.commit()
        self.assertIsNone(self.db.execute(api_cache.revision_query(3, "dashboard")).scalar_one_or_none())

    def test_real_redis_route_benchmark(self):
        if not isinstance(self.redis, Redis):
            self.skipTest("Run with a disposable TEST_REDIS_URL")
        with patch.object(api_cache, "_ready", False):
            baseline = [self.count_call(self.stats) for _ in range(15)]
        miss = self.count_call(self.stats)
        hits = [self.count_call(self.stats) for _ in range(15)]
        overhead = []
        limiter_overhead = []
        limiter_key = f"{api_cache.namespace()}:rate:benchmark:{uuid4().hex}"
        for _ in range(15):
            start = time.perf_counter()
            self.redis.ping()
            overhead.append((time.perf_counter() - start) * 1000)
            start = time.perf_counter()
            self.redis.eval(api_rate_limit.TOKEN_BUCKET, 1, limiter_key, 100, 60)
            limiter_overhead.append((time.perf_counter() - start) * 1000)
        self.assertTrue(all(item[0] == baseline[0][0] and item[1] == 1 for item in hits))
        print(f"Redis benchmark ({self.engine.dialect.name}): uncached queries={baseline[0][1]}, "
              f"median={statistics.median(item[2] for item in baseline):.2f}ms; miss queries={miss[1]}, "
              f"time={miss[2]:.2f}ms; hit queries=1, median={statistics.median(item[2] for item in hits):.2f}ms; "
              f"Redis ping median={statistics.median(overhead):.2f}ms; limiter median={statistics.median(limiter_overhead):.2f}ms; "
              f"15 hits / 16 cache reads")
        app = FastAPI(dependencies=[Depends(api_rate_limit.enforce_api_rate_limit)])
        app.include_router(dashboard.router)
        def get_db():
            with Session(self.engine) as session:
                yield session
        app.dependency_overrides[auth.get_db] = get_db
        with patch.dict(os.environ, {"REDIS_RATE_LIMIT_ENABLED": "1", "SECRET_KEY": "benchmark-test-key-1234567890-abcdef"}), \
                patch.object(api_rate_limit, "redis_client", self.redis), TestClient(app) as client:
            headers = {"Authorization": f"Bearer {create_access_token({'user_id': 1})}"}
            for label, enabled in (("uncached", False), ("cached", True)):
                with patch.object(api_cache, "_ready", enabled):
                    self.assertEqual(client.get("/dashboard/stats", headers=headers).status_code, 200)
                    samples = [self.count_call(lambda: client.get("/dashboard/stats", headers=headers)) for _ in range(10)]
                    self.assertTrue(all(response.status_code == 200 for response, _, _ in samples))
                    print(f"HTTP benchmark ({label}): SQL={samples[0][1]}, median={statistics.median(item[2] for item in samples):.2f}ms")


class RateLimitTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(patch.stopall)
        patch.dict(os.environ, {"REDIS_RATE_LIMIT_ENABLED": "1", "SCHOOLIX_REDIS_NAMESPACE": uuid4().hex,
                                "SECRET_KEY": "test-only-key-for-rate-testing-1234567890-abcdef"}).start()
        app = FastAPI(dependencies=[Depends(api_rate_limit.enforce_api_rate_limit)])
        app.include_router(auth.router)
        app.include_router(dashboard.router)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def test_429_retry_after_and_existing_authentication(self):
        with patch.object(api_rate_limit.redis_client, "eval", return_value=[0, 7]):
            response = self.client.post("/auth/login", json={})
            self.assertEqual(response.status_code, 429)
            self.assertEqual(response.headers["Retry-After"], "7")
            self.assertIn("detail", response.json())
        with patch.object(api_rate_limit.redis_client, "eval", return_value=[1, 0]):
            self.assertEqual(self.client.get("/dashboard/stats").status_code, 401)

    def test_all_registered_api_routes_have_rate_policy_or_existing_gate(self):
        from fastapi.routing import APIRoute
        from app.main import app
        excluded = {"/auth/signup", "/school-requests", "/organization/invitations/accept"}
        for route in app.routes:
            if isinstance(route, APIRoute):
                for method in route.methods:
                    category = api_rate_limit.route_category(method, route.path)
                    self.assertTrue(category in api_rate_limit.POLICIES or route.path in excluded, route.path)
                    self.assertIn(api_rate_limit.enforce_api_rate_limit, [d.call for d in route.dependant.dependencies])

    def test_failure_policy_and_no_spoofed_forwarded_ip(self):
        with patch.object(api_rate_limit.redis_client, "eval", side_effect=RedisError("offline")):
            self.assertEqual(self.client.post("/auth/login", json={}).status_code, 503)
            self.assertEqual(self.client.get("/dashboard/stats").status_code, 401)
        def request(headers):
            return Request({"type": "http", "method": "GET", "path": "/dashboard/stats", "headers": headers,
                            "client": ("127.0.0.1", 123)})
        self.assertEqual(api_rate_limit.request_identity(request([]), "general"),
                         api_rate_limit.request_identity(request([(b"x-forwarded-for", b"8.8.8.8")]), "general"))
        token = create_access_token({"user_id": 5})
        self.assertEqual(api_rate_limit.request_identity(request([(b"authorization", f"Bearer {token}".encode())]), "general"), "user:5")

    def test_wildcard_proxy_configuration_is_rejected(self):
        with patch.dict(os.environ, {"FORWARDED_ALLOW_IPS": "*"}):
            with self.assertRaises(RuntimeError):
                api_rate_limit.validate_rate_configuration()

    def test_atomic_token_bucket_on_real_redis(self):
        client = make_test_redis()
        if client is None:
            self.skipTest("Run with a disposable TEST_REDIS_URL")
        self.addCleanup(client.close)
        second_client = make_test_redis()
        self.addCleanup(second_client.close)
        key = f"{api_cache.namespace()}:rate:test:{uuid4().hex}"
        with ThreadPoolExecutor(max_workers=12) as pool:
            results = list(pool.map(lambda i: (client if i % 2 == 0 else second_client).eval(api_rate_limit.TOKEN_BUCKET, 1, key, 5, 60), range(20)))
        self.assertEqual(sum(int(result[0]) for result in results), 5)
        self.assertTrue(all(result[1] > 0 for result in results if not result[0]))
        self.assertEqual(client.eval(api_rate_limit.TOKEN_BUCKET, 1, key + ':other-user', 5, 60)[0], 1)
        with patch.object(api_rate_limit, "redis_client", client), patch.dict(os.environ, {"REDIS_RATE_LOGIN_LIMIT": "2"}):
            self.assertEqual(self.client.post("/auth/login", json={}).status_code, 422)
            self.assertEqual(self.client.post("/auth/login", json={}).status_code, 422)
            self.assertEqual(self.client.post("/auth/login", json={}).status_code, 429)
