import redis
from app.config import settings

def get_redis_client():
    url = settings.redis_url
    if not url:
        return None
    try:
        return redis.from_url(
            url,
            decode_responses=True,
            socket_connect_timeout=1.0,
            socket_timeout=1.0
        )
    except Exception:
        return None

class RedisProxy:
    def __getattr__(self, name):
        client = get_redis_client()
        if client is None:
            raise redis.ConnectionError("Redis client is not available or URL not configured")
        return getattr(client, name)

r = RedisProxy()

def redis_healthy() -> bool:
    try:
        client = get_redis_client()
        if client is None:
            return False
        return bool(client.ping())
    except Exception:
        return False
