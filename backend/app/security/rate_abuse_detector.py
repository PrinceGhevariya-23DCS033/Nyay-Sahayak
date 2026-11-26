"""
Module 2 — Security: Rate Abuse Detector
Guards against cost-exhaustion and cache-bypass abuse patterns.
Gracefully degrades when Redis is unavailable.
"""
from __future__ import annotations

import hashlib
import logging
import time
from collections import defaultdict
from typing import Dict, Optional, Tuple

from app.core.config import get_settings
from app.security.audit_logger import audit_logger

settings = get_settings()
logger = logging.getLogger(__name__)

# In-memory fallback when Redis is unavailable
_IN_MEMORY: Dict[str, list] = defaultdict(list)

try:
    if settings.REDIS_ENABLED:
        import redis as redis_lib
        _redis = redis_lib.from_url(settings.REDIS_URL, decode_responses=True, socket_timeout=2)
        _redis.ping()
        _REDIS_OK = True
        logger.info("Rate limiter: Redis connected at %s", settings.REDIS_URL)
    else:
        _REDIS_OK = False
        logger.info("Rate limiter: Redis disabled. Using in-memory fallback.")
except Exception as exc:
    _REDIS_OK = False
    logger.warning("Rate limiter: Redis unavailable (%s). Using in-memory fallback.", exc)


def _sliding_window_check(key: str, limit: int, window_seconds: int = 60) -> Tuple[bool, int]:
    """
    Returns (allowed, remaining).
    Uses Redis sliding window if available, else in-memory list.
    """
    now = time.time()

    if _REDIS_OK:
        try:
            pipe = _redis.pipeline()
            pipe.zremrangebyscore(key, 0, now - window_seconds)
            pipe.zadd(key, {str(now): now})
            pipe.zcard(key)
            pipe.expire(key, window_seconds * 2)
            results = pipe.execute()
            count = results[2]
            return count <= limit, max(0, limit - count)
        except Exception as exc:
            logger.warning("Redis rate limit check failed: %s", exc)

    # In-memory fallback
    timestamps = _IN_MEMORY[key]
    _IN_MEMORY[key] = [t for t in timestamps if now - t < window_seconds]
    _IN_MEMORY[key].append(now)
    count = len(_IN_MEMORY[key])
    return count <= limit, max(0, limit - count)


class RateAbuseDetector:
    """
    Per-user, per-IP, per-endpoint rate limiting.
    Also detects near-duplicate cache-bypass attempts and oversized inputs.
    """

    def check_rate_limit(
        self,
        endpoint: str,
        user_id: Optional[int] = None,
        ip: Optional[str] = None,
        request_id: str = "",
    ) -> Tuple[bool, str]:
        """
        Returns (allowed, reason).
        """
        limits = {
            "guidance": settings.RATE_LIMIT_GUIDANCE_PER_MIN,
            "search": settings.RATE_LIMIT_SEARCH_PER_MIN,
            "chat": settings.RATE_LIMIT_CHAT_PER_MIN,
        }
        limit = limits.get(endpoint, 20)

        # Per-user limit
        if user_id:
            key = f"rl:user:{user_id}:{endpoint}"
            allowed, remaining = _sliding_window_check(key, limit)
            if not allowed:
                audit_logger.rate_abuse(
                    f"Per-user rate limit exceeded on {endpoint}",
                    ip, user_id, request_id
                )
                return False, f"Rate limit exceeded. Please wait before sending another request."

        # Per-IP limit (slightly higher)
        if ip:
            key = f"rl:ip:{ip}:{endpoint}"
            allowed, remaining = _sliding_window_check(key, limit * 2)
            if not allowed:
                audit_logger.rate_abuse(
                    f"Per-IP rate limit exceeded on {endpoint}",
                    ip, user_id, request_id
                )
                return False, "Too many requests from this IP. Please try again shortly."

        return True, ""

    def detect_cache_bypass(
        self,
        query: str,
        user_id: Optional[int],
        ip: Optional[str],
        request_id: str,
    ) -> bool:
        """
        Detects near-duplicate queries designed to bypass cache.
        Uses a hash of the normalized query.
        """
        norm = " ".join(query.lower().split())
        q_hash = hashlib.sha256(norm.encode()).hexdigest()[:16]
        key = f"rl:qhash:{user_id or ip}:{q_hash}"

        now = time.time()
        if _REDIS_OK:
            try:
                count = _redis.incr(key)
                if count == 1:
                    _redis.expire(key, 120)  # 2-minute window
                if count > 10:
                    audit_logger.rate_abuse(
                        "Near-duplicate cache-bypass pattern", ip, user_id, request_id
                    )
                    return True
            except Exception:
                pass
        return False

    def check_input_size(self, text: str, max_chars: int = 10000) -> Tuple[bool, str]:
        if len(text) > max_chars:
            return False, f"Input exceeds maximum allowed length ({max_chars} chars)."
        return True, ""


rate_abuse_detector = RateAbuseDetector()
