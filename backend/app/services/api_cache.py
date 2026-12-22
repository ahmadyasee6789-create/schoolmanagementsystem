"""Cache-aside for explicitly approved, already-authorized aggregate reads."""
import hashlib
import json
import logging
import os
import re
from time import monotonic

from redis import RedisError
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError

from app.db.redis import redis_client
from app.models.cache_revision import cache_revisions

logger = logging.getLogger("uvicorn.error.schoolix.cache")
DASHBOARD_TTL = 30
EXAM_OPTIONS_TTL = 120
MAX_CACHE_BYTES = 128 * 1024
_ready = False
_last_failure = float("-inf")
_retry_after = 0.0


def namespace():
    environment = os.getenv("SCHOOLIX_REDIS_NAMESPACE") or os.getenv("RAILWAY_ENVIRONMENT_ID") or "local"
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", environment):
        raise RuntimeError("SCHOOLIX_REDIS_NAMESPACE must be an environment identifier")
    return f"schoolix:{environment}:v1"


def flag(name, default="0"):
    return os.getenv(name, default).lower() in {"1", "true", "yes"}


def initialize_cache(engine):
    """Keep caching disabled until the database's transactional revision triggers exist."""
    global _ready
    _ready = False
    if not flag("REDIS_CACHE_ENABLED"):
        return
    if engine.dialect.name != "postgresql":
        logger.warning("API caching disabled: PostgreSQL revision triggers required")
        return
    try:
        with engine.connect() as connection:
            connection.execute(select(cache_revisions.c.revision).limit(1))
            installed = connection.execute(text("""
                SELECT count(*) FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid
                JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname = current_schema()
                AND t.tgname = 'schoolix_cache_revision' AND t.tgenabled IN ('O', 'A')
                AND c.relname IN ('organizations', 'organization_members', 'students', 'student_enrollments',
                    'attendances', 'classrooms', 'grades', 'academic_sessions', 'terms', 'exams', 'exam_papers',
                    'exam_timetable_entries', 'subjects', 'fee_transactions', 'expenses', 'salary_payments')
            """)).scalar_one()
            _ready = installed == 16
    except SQLAlchemyError:
        logger.warning("API caching disabled: revision schema unavailable")
    if not _ready:
        logger.warning("API caching disabled: missing enabled revision triggers")


def cache_enabled():
    return _ready and flag("REDIS_CACHE_ENABLED") and monotonic() >= _retry_after


def revision_query(org_id, scope):
    return select(cache_revisions.c.revision).where(
        cache_revisions.c.organization_id == org_id,
        cache_revisions.c.scope == scope,
    )


def cache_key(scope, revision, user, **parameters):
    if not revision or not user.org_id:
        return None
    normalized = json.dumps({"parameters": parameters, "role": user.org_role, "user": user.id},
                            sort_keys=True, separators=(",", ":"), default=str)
    fingerprint = hashlib.sha256(normalized.encode()).hexdigest()
    return f"{namespace()}:cache:org:{user.org_id}:{scope}:{revision}:{fingerprint}"


def _log_failure():
    global _last_failure, _retry_after
    now = monotonic()
    _retry_after = now + 5
    if now - _last_failure >= 60:
        _last_failure = now
        logger.warning("API cache unavailable; using database")


def read_cache(key):
    if key is None or monotonic() < _retry_after:
        return None
    try:
        raw = redis_client.get(key)
        value = json.loads(raw) if raw and len(raw.encode()) <= MAX_CACHE_BYTES else None
        outcome = "hit" if isinstance(value, dict) else "miss"
        if flag("REDIS_CACHE_LOG_HITS"):
            logger.info("api_cache %s", outcome)
        else:
            logger.debug("api_cache %s", outcome)
        return value if isinstance(value, dict) else None
    except (RedisError, ValueError, TypeError, UnicodeError):
        _log_failure()
        return None


def write_cache(key, value, ttl):
    if key is None or monotonic() < _retry_after:
        return
    try:
        raw = json.dumps(value, allow_nan=False, separators=(",", ":"))
        if len(raw.encode()) <= MAX_CACHE_BYTES:
            redis_client.set(key, raw, ex=ttl)
    except (RedisError, ValueError, TypeError):
        _log_failure()
