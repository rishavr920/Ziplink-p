import time
import uuid
from fastapi import Request, HTTPException
from starlette.status import HTTP_429_TOO_MANY_REQUESTS
from app.utils.logger import logger

class RedisRateLimiter:
    def __init__(self, window_seconds: int = 900, max_requests: int = 100):
        """
        Sliding Window Rate Limiter using Redis Sorted Sets (ZSET).
        
        Args:
            window_seconds (int): Time frame size in seconds. Default 15 mins (900s).
            max_requests (int): Maximum request limit in the window. Default 100.
        """
        self.window_seconds = window_seconds
        self.max_requests = max_requests

    async def __call__(self, request: Request):
        # We import redis_client dynamically to ensure it's loaded after DB init
        from app.database import redis_client

        if redis_client is None:
            logger.warning("Redis client is uninitialized. Rate limiting bypassed (fail-open).")
            return

        client_ip = request.client.host if request.client else "unknown"
        # Create a unique key per client IP and path
        key = f"rate_limit:{client_ip}:{request.url.path}"
        
        now = time.time()
        clear_before = now - self.window_seconds
        
        try:
            # Execute pipeline atomically to reduce round-trips
            async with redis_client.pipeline(transaction=True) as pipe:
                # 1. Remove elements older than sliding window threshold
                pipe.zremrangebyscore(key, 0, clear_before)
                # 2. Add current request token to the sorted set
                request_id = f"{now}:{uuid.uuid4()}"
                pipe.zadd(key, {request_id: now})
                # 3. Get total count of elements within current window
                pipe.zcard(key)
                # 4. Refresh key TTL so it deletes itself if the client goes inactive
                pipe.expire(key, self.window_seconds)
                
                # Execute pipeline commands
                _, _, request_count, _ = await pipe.execute()
                
            if request_count > self.max_requests:
                logger.warning(
                    f"Rate limit exceeded for IP {client_ip} on {request.url.path}. "
                    f"Requests: {request_count}/{self.max_requests}"
                )
                raise HTTPException(
                    status_code=HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many requests, please try again later."
                )
                
        except HTTPException:
            raise
        except Exception as err:
            logger.error(f"Rate limiting failure: {err}. Bypassing (fail-open).")
            return

# Instantiated rate limiter (100 requests per 15 mins)
limiter = RedisRateLimiter(window_seconds=900, max_requests=100)
