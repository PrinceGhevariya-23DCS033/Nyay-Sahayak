import time
from threading import Lock
from typing import Any, Optional

from app.core.config import get_settings

settings = get_settings()

_CACHE: dict[tuple[str, str, str], tuple[float, Any]] = {}
_CACHE_LOCK = Lock()


def get_cached(task_type: str, model: str, cache_key_text: str) -> Optional[Any]:
	key = (task_type, model, cache_key_text)
	now = time.time()

	with _CACHE_LOCK:
		cached = _CACHE.get(key)
		if not cached:
			return None

		expires_at, value = cached
		if expires_at < now:
			_CACHE.pop(key, None)
			return None

		return value


def set_cached(task_type: str, model: str, cache_key_text: str, value: Any) -> None:
	key = (task_type, model, cache_key_text)
	expires_at = time.time() + settings.LLM_CACHE_TTL_SECONDS

	with _CACHE_LOCK:
		_CACHE[key] = (expires_at, value)
