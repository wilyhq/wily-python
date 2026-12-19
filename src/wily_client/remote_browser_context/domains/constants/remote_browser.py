from __future__ import annotations

from enum import StrEnum


class BrowserStatus(StrEnum):
    """Where a remote browser is in its life: `pending` → `running` → `releasing` → one of the three ends."""

    PENDING = 'pending'
    RUNNING = 'running'
    RELEASING = 'releasing'
    COMPLETED = 'completed'
    TIMED_OUT = 'timed_out'
    FAILED = 'failed'


class EndReason(StrEnum):
    """Why a browser ended: closed by a script, its `timeout_s` ran out, no client for 60 s, and so on."""

    RELEASED = 'released'
    TIMEOUT = 'timeout'
    IDLE = 'idle'
    CRASHED = 'crashed'
    ADMIN_STOPPED = 'admin_stopped'
    LIMIT = 'limit'


LIVE = frozenset({BrowserStatus.PENDING, BrowserStatus.RUNNING, BrowserStatus.RELEASING})
ENDED = frozenset({BrowserStatus.COMPLETED, BrowserStatus.TIMED_OUT, BrowserStatus.FAILED})
METADATA_MAX_BYTES = 4096
PAGE_LIMIT_MAX = 100
