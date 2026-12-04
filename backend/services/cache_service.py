"""In-memory TTL cache for repeated FAQ queries to reduce latency and Gemini quota usage."""

from collections import OrderedDict
import hashlib
import threading
import time
from typing import Any


class TTLCache:
    """Thread-safe bounded LRU cache with per-entry TTL expiration."""

    def __init__(self, max_size: int = 256, ttl_seconds: int = 300) -> None:
        self.max_size = max(1, max_size)
        self.ttl_seconds = max(1, ttl_seconds)
        self._store: OrderedDict[str, tuple[float, Any]] = OrderedDict()
        self._lock = threading.Lock()

    @staticmethod
    def build_key(normalized_query: str, intent: str, history_tail: list[dict[str, str]]) -> str:
        """Build a deterministic cache key incorporating query, intent, and last turn."""
        last_turn = history_tail[-1]["content"][:120] if history_tail else ""
        raw = f"{intent}::{normalized_query}::{last_turn}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def get(self, key: str) -> Any | None:
        """Return cached value if present and unexpired, else None."""
        now = time.monotonic()
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                return None
            expires_at, value = entry
            if now >= expires_at:
                del self._store[key]
                return None
            self._store.move_to_end(key)
            return value

    def set(self, key: str, value: Any) -> None:
        """Store value with TTL eviction and LRU bounding."""
        expires_at = time.monotonic() + self.ttl_seconds
        with self._lock:
            if key in self._store:
                self._store.move_to_end(key)
            self._store[key] = (expires_at, value)
            while len(self._store) > self.max_size:
                self._store.popitem(last=False)

    def clear(self) -> None:
        """Invalidate all cached entries (e.g., after KB updates)."""
        with self._lock:
            self._store.clear()

