from __future__ import annotations

from datetime import datetime  # noqa: TC003 — pydantic resolves the annotation at runtime

from pydantic import Field

from wily_client.common.domains.model import ValueObject


class Viewport(ValueObject):
    width: int
    height: int


class Creator(ValueObject):
    """Who started the browser: a person in the web app (`user`) or a workspace key (`key`)."""

    kind: str
    id: str


class Connection(ValueObject):
    """Where to reach a running browser. Both URLs carry the same token: it opens this browser only, until it is
    replaced (`reconnect`) or the browser ends — keep it out of logs, so it is hidden from `repr`.

    - `connect_url` — the CDP WebSocket for `chromium.connect_over_cdp` or Puppeteer; one client at a time.
    - `live_url` — a page with the browser's screen that takes clicks and keys, for a person or an `<iframe>`;
      watching does not take the CDP client's place.
    """

    connect_url: str = Field(repr=False)
    live_url: str | None = Field(default=None, repr=False)


class BrowserPage(ValueObject):
    """An open tab, as the server last saw it (refreshed within a few seconds)."""

    id: str
    url: str
    title: str


class Navigation(ValueObject):
    """A main-frame navigation, kept 14 days. `url` has no query or fragment; `blocked` — the host is not allowed."""

    browser_id: str
    at: datetime
    url: str
    host: str
    blocked: bool


class Used(ValueObject):
    used: int
    limit: int

    @property
    def left(self) -> int:
        return max(self.limit - self.used, 0)


class BrowsersUsage(ValueObject):
    """The workspace's remote browsers against its grant: live now, and whole minutes this month. Limits are 0 when
    the product is off for the workspace."""

    concurrent: Used
    minutes: Used
