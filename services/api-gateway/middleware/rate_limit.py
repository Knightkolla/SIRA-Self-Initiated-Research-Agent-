"""
Rate limiting middleware
"""
from fastapi import Request, Response, HTTPException
from starlette.middleware.base import BaseHTTPMiddleware
import redis.asyncio as redis
import time
import structlog

from core.config import settings

logger = structlog.get_logger()


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Rate limiting middleware using Redis"""
    
    def __init__(self, app):
        super().__init__(app)
        self.redis_client = None
    
    async def dispatch(self, request: Request, call_next):
        # Initialize Redis client if not already done
        if self.redis_client is None:
            try:
                self.redis_client = redis.from_url(settings.REDIS_URL)
            except Exception as e:
                logger.warning("Redis not available for rate limiting", error=str(e))
                return await call_next(request)
        
        # Skip rate limiting for health checks
        if request.url.path in ["/health", "/", "/docs", "/redoc", "/openapi.json"]:
            return await call_next(request)
        
        # Get client IP
        client_ip = request.client.host
        key = f"rate_limit:{client_ip}"
        
        try:
            # Check current request count
            current_requests = await self.redis_client.get(key)
            
            if current_requests is None:
                # First request in window
                await self.redis_client.setex(key, settings.RATE_LIMIT_WINDOW, 1)
            else:
                current_count = int(current_requests)
                if current_count >= settings.RATE_LIMIT_REQUESTS:
                    raise HTTPException(
                        status_code=429,
                        detail="Rate limit exceeded. Please try again later."
                    )
                # Increment counter
                await self.redis_client.incr(key)
        
        except HTTPException:
            raise
        except Exception as e:
            logger.warning("Rate limiting error", error=str(e))
            # Continue without rate limiting if Redis fails
        
        response = await call_next(request)
        return response