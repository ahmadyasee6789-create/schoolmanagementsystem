"""One atomic Redis token bucket per request category and verified identity."""
from dataclasses import dataclass
import hashlib
import logging
import os
from time import monotonic

from fastapi import HTTPException, Request
from jose import JWTError
from redis import RedisError

from app.db.redis import redis_client
from app.security import decode_token
from app.services.api_cache import flag, namespace

logger = logging.getLogger("uvicorn.error.schoolix.rate_limit")
_last_failure = {}


@dataclass(frozen=True)
class Policy:
    capacity: int
    window_seconds: int
    fail_closed: bool = False


POLICIES = {
    "login": Policy(20, 60, True),
    "refresh": Policy(120, 60, True),
    "password": Policy(5, 300, True),
    "public": Policy(60, 60),
    "general": Policy(300, 60),
    "expensive": Policy(60, 60),
    "files": Policy(20, 60),
    "admin": Policy(100, 60),
}

TOKEN_BUCKET = """
local now_parts = redis.call('TIME')
local now = tonumber(now_parts[1]) + tonumber(now_parts[2]) / 1000000
local capacity = tonumber(ARGV[1])
local window = tonumber(ARGV[2])
local rate = capacity / window
local values = redis.call('HMGET', KEYS[1], 'tokens', 'updated')
local tokens = tonumber(values[1]) or capacity
local updated = tonumber(values[2]) or now
tokens = math.min(capacity, tokens + math.max(0, now-updated)*rate)
local allowed = 0
local retry_after = 0
if tokens >= 1 then
    allowed = 1
    tokens = tokens - 1
else
    retry_after = math.max(1, math.ceil((1-tokens)/rate))
end
redis.call('HSET', KEYS[1], 'tokens', tostring(tokens), 'updated', tostring(now))
redis.call('EXPIRE', KEYS[1], window)
return {allowed, retry_after}
"""


def policy_for(category):
    default = POLICIES[category]
    prefix = f"REDIS_RATE_{category.upper()}"
    capacity = int(os.getenv(f"{prefix}_LIMIT", str(default.capacity)))
    window = int(os.getenv(f"{prefix}_WINDOW", str(default.window_seconds)))
    if not (1 <= capacity <= 100000 and 1 <= window <= 86400):
        raise RuntimeError(f"Invalid rate limit configuration for {category}")
    return Policy(capacity, window, default.fail_closed)


def validate_rate_configuration():
    namespace()
    for category in POLICIES:
        policy_for(category)
    if flag("REDIS_RATE_LIMIT_ENABLED"):
        allowed = {item.strip() for item in os.getenv("FORWARDED_ALLOW_IPS", "127.0.0.1").split(",")}
        if allowed.intersection({"*", "0.0.0.0/0", "::/0"}):
            raise RuntimeError("IP rate limiting requires a restricted FORWARDED_ALLOW_IPS proxy allowlist")
        if os.getenv("RAILWAY_ENVIRONMENT_ID") and not os.getenv("FORWARDED_ALLOW_IPS"):
            logger.warning("Railway proxy allowlist not configured; verify resolved client IPs before enabling IP quotas")


def route_category(method, path):
    path = path.removeprefix("/api").rstrip("/")
    if path in {"/school-requests", "/organization/invitations/accept"}:
        return None  # Existing shared, stricter request limiter remains in force.
    if path == "/auth/signup":
        return None  # Public signup is already disabled.
    if path == "/auth/login":
        return "login"
    if path == "/auth/refresh":
        return "refresh"
    if path == "/auth/change-password" or path.endswith("/reset-password"):
        return "password"
    if path == "/auth/signup-policy":
        return "public"
    if ("/import/" in path or path.endswith("/export") or "/voucher" in path
            or path.endswith("/receipt") or path.startswith("/dmc/") or path == "/organization/logo"):
        return "files"
    if (path.startswith("/reports/") or path in {"/dashboard/stats", "/fees/collection/preview", "/fees/ledger"}
            or path.startswith("/promotion/preview") or "/generate" in path):
        return "expensive"
    if (path.startswith(("/superadmin", "/employees", "/organization/invitations"))
            or (method not in {"GET", "HEAD"} and path.startswith("/organization/"))):
        return "admin"
    return "general"


def request_identity(request, category):
    # Uvicorn resolves the client using its configured trusted proxy allowlist.
    # Never consume X-Forwarded-For or similar headers directly.
    host = request.client.host if request.client else "unknown"
    if category not in {"login", "refresh", "public"}:
        scheme, _, token = request.headers.get("authorization", "").partition(" ")
        if scheme.lower() == "bearer" and token and len(token) <= 8192:
            try:
                claims = decode_token(token, "access")
                # The signed account ID is globally unique. Keep its quota across
                # tenant/role changes and refreshed tokens lacking tenant claims.
                return f"user:{claims['user_id']}"
            except JWTError:
                pass
    return "ip:" + hashlib.sha256(host.encode()).hexdigest()


def enforce_api_rate_limit(request: Request):
    if not flag("REDIS_RATE_LIMIT_ENABLED"):
        return
    route = request.scope.get("route")
    category = route_category(request.method, getattr(route, "path", request.url.path))
    if category is None:
        return
    policy = policy_for(category)
    identity = request_identity(request, category)
    key = f"{namespace()}:rate:{category}:{identity}"
    try:
        allowed, retry_after = redis_client.eval(TOKEN_BUCKET, 1, key, policy.capacity, policy.window_seconds)
    except RedisError:
        now = monotonic()
        if now - _last_failure.get(category, float("-inf")) >= 60:
            _last_failure[category] = now
            logger.warning("API rate limiter unavailable category=%s fail_closed=%s", category, policy.fail_closed)
        if policy.fail_closed:
            raise HTTPException(503, "Service temporarily unavailable. Please try again later.",
                                headers={"Retry-After": "5"}) from None
        return
    if not int(allowed):
        logger.info("API rate limit exceeded category=%s", category)
        raise HTTPException(429, "Too many requests. Please try again later.",
                            headers={"Retry-After": str(max(1, int(retry_after)))})
