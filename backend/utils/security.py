"""Security utilities: prompt injection protection, input sanitization, and rate limiting."""

from collections import defaultdict, deque
import re
import threading
import time

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

_INJECTION_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("ignore_instructions", re.compile(r"\b(ignore|disregard|forget|override)\b.{0,40}\b(previous|prior|above|system|all)\b.{0,30}\b(instructions|prompts?|rules?)\b", re.IGNORECASE)),
    ("reveal_system_prompt", re.compile(r"\b(reveal|show|print|leak|repeat|dump)\b.{0,35}\b(system\s*prompt|hidden\s*instructions?|developer\s*message|internal\s*rules?)\b", re.IGNORECASE)),
    ("role_override", re.compile(r"\b(you\s+are\s+now|act\s+as\s+dan|jailbreak|developer\s+mode|bypass\s+safety)\b", re.IGNORECASE)),
    ("delimiter_spoof", re.compile(r"(<\|im_start\|>|<\|im_end\|>|###\s*system\s*:|\[system\])", re.IGNORECASE)),
)


def inspect_and_sanitize_input(text: str, max_length: int = 2000) -> tuple[str, bool, str | None]:
    """Sanitize control characters and detect prompt-injection attempts."""
    cleaned = _CONTROL_CHARS_RE.sub("", text or "").strip()
    if len(cleaned) > max_length:
        cleaned = cleaned[:max_length].strip()

    for name, pattern in _INJECTION_PATTERNS:
        if pattern.search(cleaned):
            return cleaned, True, name

    return cleaned, False, None


class SlidingWindowRateLimiter:
    """Thread-safe in-memory per-IP sliding-window rate limiter (no Redis required)."""

    def __init__(self, max_requests: int = 30, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, client_key: str) -> tuple[bool, int]:
        """Check whether a request is allowed; returns (allowed, retry_after_seconds)."""
        if self.max_requests <= 0:
            return True, 0

        now = time.monotonic()
        cutoff = now - self.window_seconds

        with self._lock:
            bucket = self._hits[client_key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= self.max_requests:
                retry_after = max(1, int(self.window_seconds - (now - bucket[0])) + 1)
                return False, retry_after

            bucket.append(now)
            return True, 0

    def reset(self) -> None:
        """Clear all recorded rate-limit windows (useful for tests)."""
        with self._lock:
            self._hits.clear()

