import os
import redis
from redis.backoff import NoBackoff
from redis.retry import Retry

REDIS_URL = os.getenv(
    "REDIS_URL",
    "redis://localhost:6379/0"
)

redis_client = redis.Redis.from_url(
    REDIS_URL,
    decode_responses=True,
    socket_connect_timeout=float(os.getenv("REDIS_CONNECT_TIMEOUT", "0.3")),
    socket_timeout=float(os.getenv("REDIS_SOCKET_TIMEOUT", "0.5")),
    max_connections=int(os.getenv("REDIS_MAX_CONNECTIONS", "32")),
    retry=Retry(NoBackoff(), 0),
    health_check_interval=30,
)
