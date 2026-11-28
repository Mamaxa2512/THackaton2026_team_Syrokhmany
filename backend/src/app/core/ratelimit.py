"""A small in-memory sliding-window limiter.

The state lives in the process, so limits are per worker. That is acceptable
for the single-container MVP; a shared store can replace it later without
changing the call sites.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta

from app.core.clock import Clock
from app.core.errors import RateLimited


@dataclass(frozen=True)
class RateLimitRule:
    limit: int
    window: timedelta


CODE_PER_EMAIL = RateLimitRule(limit=5, window=timedelta(minutes=15))
CODE_PER_IP = RateLimitRule(limit=20, window=timedelta(minutes=15))
SESSION_PER_EMAIL = RateLimitRule(limit=10, window=timedelta(minutes=15))
# Password guessing is the risk; code sign-in is bounded at issuance and by
# the 8-digit space. Kept generous because a venue NAT can put hundreds of
# attendees behind one address: this is a brake, not a hard quota.
PASSWORD_SESSION_PER_IP = RateLimitRule(limit=60, window=timedelta(minutes=15))
CALENDAR_OAUTH_PER_USER = RateLimitRule(limit=10, window=timedelta(minutes=15))
CALENDAR_OAUTH_PER_IP = RateLimitRule(limit=20, window=timedelta(minutes=15))
CALENDAR_CALLBACK_PER_IP = RateLimitRule(limit=30, window=timedelta(minutes=15))
CALENDAR_SYNC_PER_USER = RateLimitRule(limit=20, window=timedelta(minutes=15))


class RateLimiter:
    def __init__(self, clock: Clock) -> None:
        self._clock = clock
        self._hits: dict[str, list[datetime]] = {}

    def check(self, *, key: str, rule: RateLimitRule) -> None:
        now = self._clock.now()
        hits = [hit for hit in self._hits.get(key, []) if now - hit < rule.window]
        if len(hits) >= rule.limit:
            self._hits[key] = hits
            raise RateLimited("Too many requests. Try again later.")
        hits.append(now)
        self._hits[key] = hits

    def reset(self) -> None:
        self._hits.clear()
