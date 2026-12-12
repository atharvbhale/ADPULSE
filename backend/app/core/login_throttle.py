"""Process-local login throttling for the single-API-container deployment.

For horizontally scaled deployments, replace this with a shared Redis or database
rate-limit store before increasing API replica count.
"""
from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

WINDOW_SECONDS = 300
MAX_FAILURES = 10
MAX_TRACKED_KEYS = 20_000
_LOCK = threading.Lock()
_FAILURES: dict[str, deque[float]] = defaultdict(deque)


def _keys(ip_address: str, email: str) -> tuple[str, str]:
    return (f"ip:{ip_address}", f"email:{email.casefold()}")


def retry_after(ip_address: str, email: str, *, now: float | None = None) -> int | None:
    current = time.monotonic() if now is None else now
    with _LOCK:
        retry_values = []
        for key in _keys(ip_address, email):
            attempts = _FAILURES[key]
            while attempts and current - attempts[0] >= WINDOW_SECONDS:
                attempts.popleft()
            if len(attempts) >= MAX_FAILURES:
                retry_values.append(max(1, int(WINDOW_SECONDS - (current - attempts[0]))))
        return max(retry_values) if retry_values else None


def record_failure(ip_address: str, email: str, *, now: float | None = None) -> None:
    current = time.monotonic() if now is None else now
    with _LOCK:
        # Bound process memory under distributed login spray. Entries expire
        # after the observation window; no external store is needed for the
        # supported single-container deployment.
        if len(_FAILURES) >= MAX_TRACKED_KEYS:
            expired = [
                key for key, attempts in _FAILURES.items()
                if not attempts or current - attempts[-1] >= WINDOW_SECONDS
            ]
            for key in expired:
                _FAILURES.pop(key, None)
            if len(_FAILURES) >= MAX_TRACKED_KEYS:
                oldest = sorted(
                    _FAILURES.items(),
                    key=lambda item: item[1][-1] if item[1] else float("-inf"),
                )[: max(1, MAX_TRACKED_KEYS // 20)]
                for key, _ in oldest:
                    _FAILURES.pop(key, None)
        for key in _keys(ip_address, email):
            attempts = _FAILURES[key]
            while attempts and current - attempts[0] >= WINDOW_SECONDS:
                attempts.popleft()
            attempts.append(current)


def clear_failures(ip_address: str, email: str) -> None:
    with _LOCK:
        for key in _keys(ip_address, email):
            _FAILURES.pop(key, None)


def reset_for_tests() -> None:
    with _LOCK:
        _FAILURES.clear()
