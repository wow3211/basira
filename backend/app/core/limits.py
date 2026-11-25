"""Small in-memory usage limits that protect the shared quotas.

The free Alpha Vantage plan allows about 25 requests a day for the whole
site, and every AI regeneration costs money. Without a limit, one signed-in
user could use all of it. Admins are not limited. The counters live in
memory, so they reset when the server restarts - enough for this project,
and it needs no extra table or service.
"""

from __future__ import annotations

import threading
import time

from fastapi import HTTPException, status

_lock = threading.Lock()
_events: dict[tuple[str, str], list[float]] = {}

DAY = 24 * 60 * 60

# action -> (max per window, window seconds, cooldown seconds between two uses)
RULES = {
    "refresh": (10, DAY, 0),        # fetching a stock from the data provider
    "regenerate": (5, DAY, 20),     # rewriting an AI text with force=true
    "chat": (20, DAY, 3),           # questions to the Basira assistant
}
LOGIN_MAX, LOGIN_WINDOW = 8, 15 * 60  # failed sign-ins per email


def _recent(key: tuple[str, str], window: int, now: float) -> list[float]:
    items = [t for t in _events.get(key, []) if now - t < window]
    _events[key] = items
    return items


# With a paid Alpha Vantage plan there is no daily cap to protect.
PREMIUM_REFRESH_LIMIT = 50


def check_user_limit(user, action: str) -> None:
    """Raise 429 when a normal user passed the daily limit or is in the
    cooldown of `action`; otherwise record the use. Admins always pass."""
    if getattr(user, "is_admin", False):
        return
    limit, window, cooldown = RULES[action]
    if action == "refresh":
        from app.config import settings

        if settings.alpha_vantage_premium:
            limit = PREMIUM_REFRESH_LIMIT
    now = time.monotonic()
    with _lock:
        items = _recent((str(user.id), action), window, now)
        if items and now - items[-1] < cooldown:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Please wait a moment before trying again.",
            )
        if len(items) >= limit:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="You reached today's limit for this action. Please try again tomorrow.",
            )
        items.append(now)


def login_blocked(email: str) -> bool:
    with _lock:
        return len(_recent((email.lower(), "login_fail"), LOGIN_WINDOW, time.monotonic())) >= LOGIN_MAX


def record_login_failure(email: str) -> None:
    now = time.monotonic()
    with _lock:
        _recent((email.lower(), "login_fail"), LOGIN_WINDOW, now).append(now)


def clear_login_failures(email: str) -> None:
    with _lock:
        _events.pop((email.lower(), "login_fail"), None)


def reset() -> None:
    """Used by the tests."""
    with _lock:
        _events.clear()
