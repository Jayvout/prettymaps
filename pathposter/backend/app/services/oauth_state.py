import redis

from app.config import settings

_redis = redis.from_url(settings.redis_url, decode_responses=True)
_PREFIX = "oauth_state:"
_TTL_SECONDS = 600


def save_state(state: str) -> None:
    _redis.setex(f"{_PREFIX}{state}", _TTL_SECONDS, "1")


def consume_state(state: str) -> bool:
    key = f"{_PREFIX}{state}"
    if not _redis.get(key):
        return False
    _redis.delete(key)
    return True
