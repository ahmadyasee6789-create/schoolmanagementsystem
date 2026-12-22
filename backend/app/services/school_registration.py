"""Policy and shared anti-abuse controls for the existing public signup route."""
import hashlib
import logging

from fastapi import HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from redis import RedisError

from app.db.redis import redis_client
from app.services.api_cache import namespace

logger = logging.getLogger(__name__)

SIGNUP_LIMIT = 5
SIGNUP_WINDOW = 900
SIGNUP_LIMIT_SCRIPT = """
local count = redis.call('INCR', KEYS[1])
if count == 1 then redis.call('EXPIRE', KEYS[1], ARGV[1]) end
return {count, redis.call('TTL', KEYS[1])}
"""


def signup_enabled():
    # Organizations are provisioned only by Super Admin after approval.
    return False


def signup_policy():
    return dict(enabled=signup_enabled(), trial_days=3, password_min_length=8, password_max_length=128,
                email_verification_supported=False, school_contact_fields=[])


def require_signup_access(request: Request):
    if not signup_enabled():
        raise HTTPException(403, 'Public school registration is currently unavailable. Contact the service administrator.')
    require_request_access(request)


def require_request_access(request: Request):
    # Never trust arbitrary X-Forwarded-For. Uvicorn's trusted proxy settings
    # must resolve the actual client before this dependency runs.
    host = request.client.host if request.client else 'unknown'
    key = namespace() + ':rate:school-request:ip:' + hashlib.sha256(host.encode('utf-8')).hexdigest()
    try:
        count, ttl = redis_client.eval(SIGNUP_LIMIT_SCRIPT, 1, key, SIGNUP_WINDOW)
    except RedisError:
        logger.warning("School request limiter unavailable; rejecting requests")
        raise HTTPException(503, 'School registration is temporarily unavailable. Please try again later.') from None
    if int(count) > SIGNUP_LIMIT:
        raise HTTPException(429, 'Too many registration attempts. Please try again later.',
                            headers={'Retry-After': str(max(1, int(ttl)))})


class AuthValidationRoute(APIRoute):
    """Do not echo passwords or registration bodies in validation errors."""
    def get_route_handler(self):
        handler = super().get_route_handler()
        if self.endpoint.__name__ not in {
            "signup", "login", "change_password", "create_employee",
            "update_employee", "reset_employee_password", "accept_invite",
        }:
            return handler

        async def safe_signup(request):
            try:
                return await handler(request)
            except RequestValidationError as exc:
                detail = [{key: error[key] for key in ('type', 'loc', 'msg')} for error in exc.errors()]
                raise HTTPException(422, detail=detail) from None
        return safe_signup
