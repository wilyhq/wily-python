from __future__ import annotations

from datetime import datetime  # noqa: TC003 — pydantic resolves the annotation at runtime
from typing import Any

from pydantic import Field

from wily_client.common.domains.model import Entity
from wily_client.remote_browser_context.domains.constants.remote_browser import ENDED, LIVE, BrowserStatus, EndReason
from wily_client.remote_browser_context.domains.value_objects.remote_browser import Connection, Creator, Viewport


class RemoteBrowser(Entity):
    """A browser on the wily server (`BrowserOut` of https://api.wily.bot/api/openapi.json).

    `connection` is set by `create` and `reconnect` only: the server does not repeat the token in `get` or `list`.
    An unknown status or end reason from a newer server stays a plain string rather than failing the script.
    """

    workspace_id: str
    status: BrowserStatus | str
    end_reason: EndReason | str | None = None
    created_at: datetime
    started_at: datetime | None = None
    ended_at: datetime | None = None
    expires_at: datetime | None = None
    timeout_s: int
    viewport: Viewport
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_by: Creator | None = None
    browser_ms: int = 0
    profile_id: str | None = None
    persist_profile: bool = False
    proxy_id: str | None = None
    # The proxy it goes out through, as `scheme://host:port` — the server never returns the login.
    proxy: str | None = None
    # What it wears: `profile`, a `one_time` persona (a fresh fingerprint, nothing saved), or `none` — the bare core.
    persona: str = 'none'
    # The OS its fingerprint claims; None — the bare core (Linux).
    os: str | None = None
    connection: Connection | None = Field(default=None, repr=False)

    @property
    def live(self) -> bool:
        """Still taking up a place: pending, running or closing."""
        return self.status in LIVE

    @property
    def running(self) -> bool:
        return self.status == BrowserStatus.RUNNING

    @property
    def ended(self) -> bool:
        return self.status in ENDED

    @property
    def connect_url(self) -> str:
        """The CDP WebSocket; `ConflictError`-free shortcut for `connection.connect_url` after `create`."""
        if self.connection is None:
            raise AttributeError('no connect_url: get a new one with RemoteBrowsers.reconnect(browser_id)')
        return self.connection.connect_url

    @property
    def live_url(self) -> str | None:
        return self.connection.live_url if self.connection else None
