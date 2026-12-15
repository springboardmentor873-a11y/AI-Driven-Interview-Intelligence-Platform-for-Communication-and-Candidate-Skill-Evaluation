"""Optional Redis JSON cache with graceful no-op fallback when Redis is unavailable."""
import json
import logging
from .config import settings

log = logging.getLogger("smarthire.cache")
_client = None


def _get_client():
    global _client
    if not settings.redis_url:
        return None
    if _client is None:
        try:
            import redis
            _client = redis.Redis.from_url(settings.redis_url, decode_responses=True, socket_connect_timeout=1.0, socket_timeout=1.0)
        except Exception as e:
            log.debug("Redis unavailable: %s", e)
            return None
    return _client


def redis_ping() -> bool:
    c = _get_client()
    if not c:
        return False
    try:
        return bool(c.ping())
    except Exception:
        return False


def cache_get(key: str):
    c = _get_client()
    if not c:
        return None
    try:
        raw = c.get(key)
        return json.loads(raw) if raw else None
    except Exception:
        return None


def cache_set(key: str, val, ttl_seconds: int = 120):
    c = _get_client()
    if not c:
        return
    try:
        c.setex(key, ttl_seconds, json.dumps(val, default=str))
    except Exception:
        pass


def cache_delete_prefix(prefix: str):
    c = _get_client()
    if not c:
        return
    try:
        keys = list(c.scan_iter(match=f"{prefix}*", count=100))
        if keys:
            c.delete(*keys)
    except Exception:
        pass
