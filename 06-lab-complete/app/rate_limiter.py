import time
from fastapi import HTTPException, status
from app.config import settings
from app.redis_client import r

def check_rate_limit(key: str) -> None:
    limit = settings.rate_limit_per_minute
    now = time.time()
    redis_key = f"rate_limit:{key}"
    
    try:
        # Xóa các request cũ hơn 60s
        r.zremrangebyscore(redis_key, 0, now - 60)
        # Đếm số request hiện tại trong 60s
        count = r.zcard(redis_key)
        if count >= limit:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded. Try again in 60 seconds.",
                headers={"Retry-After": "60"}
            )
        # Ghi nhận request hiện tại với member duy nhất (tránh đè key khi tới cùng microsecond)
        member = f"{now}:{time.time_ns()}"
        r.zadd(redis_key, {member: now})
        r.expire(redis_key, 60)
    except HTTPException:
        raise
    except Exception:
        pass
