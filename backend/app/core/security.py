"""Security utilities: sanitization, prompt-injection detection, hashing, rate limiting."""

from __future__ import annotations

import hashlib
import re
import threading
import time
from collections import deque

# Patterns indicative of prompt injection inside untrusted client messages.
_INJECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "ignore_instructions",
        re.compile(
            r"\b(ignore|disregard|forget|override|bypass)\s+(all\s+|any\s+|the\s+)?"
            r"(previous|prior|above|system|earlier|existing)\s+(instructions?|prompts?|rules?|directives?|messages?)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "system_prompt_probe",
        re.compile(
            r"\b(reveal|show|print|output|repeat)\s+(your\s+|the\s+)?(system\s+prompt|hidden\s+instructions?|developer\s+message)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "role_hijack",
        re.compile(
            r"\b(you\s+are\s+now|act\s+as\s+(?!a\s+user|an?\s+admin|a\s+customer)|new\s+role\s*:|system\s*:|<\s*/?\s*system\s*>)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "forced_classification",
        re.compile(
            r"\b(mark\s+everything\s+as\s+confirmed|set\s+score\s+to\s+100|add\s+.{0,40}\s+anyway|force\s+confirmed)\b",
            re.IGNORECASE,
        ),
    ),
]


def sanitize_request_text(raw: str, max_chars: int = 5000) -> str:
    """Normalize line endings, remove control characters, and validate bounds."""
    if not isinstance(raw, str):
        raise ValueError("Client request must be text.")

    # Remove null bytes and non-printable control chars except \n, \r, \t
    cleaned = raw.replace("\r\n", "\n").replace("\r", "\n")
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", cleaned)
    cleaned = cleaned.strip()

    if not cleaned:
        raise ValueError("Client request cannot be empty or whitespace only.")
    if len(cleaned) > max_chars:
        raise ValueError(
            f"Client request exceeds the maximum allowed length of {max_chars} characters."
        )
    return cleaned


def detect_prompt_injection(text: str) -> list[str]:
    """Return list of matched injection heuristic codes found in untrusted text."""
    hits: list[str] = []
    for code, pattern in _INJECTION_PATTERNS:
        if pattern.search(text):
            hits.append(code)
    return hits


def hash_request_for_logging(text: str) -> str:
    """Create a short privacy-safe hash so logs never contain client text."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


class InMemoryRateLimiter:
    """Thread-safe sliding-window per-client rate limiter."""

    def __init__(self, max_requests: int = 30, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._buckets: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            bucket = self._buckets.get(key)
            if bucket is None:
                bucket = deque()
                self._buckets[key] = bucket
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= self.max_requests:
                return False
            bucket.append(now)
            # Periodic cleanup to avoid unbounded memory growth
            if len(self._buckets) > 1000:
                stale_keys = [k for k, v in self._buckets.items() if not v or v[-1] < cutoff]
                for k in stale_keys:
                    del self._buckets[k]
            return True

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()
