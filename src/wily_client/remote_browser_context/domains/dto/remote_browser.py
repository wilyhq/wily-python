from __future__ import annotations

import json
from typing import Any, Literal

from pydantic import Field, field_validator, model_validator

from wily_client.common.domains.model import DataTransferObject
from wily_client.remote_browser_context.domains.constants.remote_browser import (
    METADATA_MAX_BYTES,
    PAGE_LIMIT_MAX,
    BrowserStatus,
)

# What the server accepts (`checked` of its create rules): 60 s at least, sides of 1…7680 px.
TIMEOUT_MIN_S = 60
VIEWPORT_MIN = 1
VIEWPORT_MAX = 7680


class BrowserRequest(DataTransferObject):
    """A new remote browser (`BrowserIn`). Every field may be left out: 300 s, 1920×1080, a clean browser.

    - `timeout_s` — how long it lives, from 60 s; the workspace caps it (`browser_timeout_max_s`, 1800 by default).
    - `profile_id` — a cloud profile of the workspace to wear: its fingerprint and newest cookies. A local profile
      is refused (`browser_profile_unsupported`); open elsewhere — `ConflictError`. A profile with its own proxy
      goes out through it, and its time zone, language and position follow that proxy's exit.
    - `persist_profile` — with `profile_id`: at a regular end the browser's cookies become the profile's newest
      state, so the next browser (or the desktop app) starts signed in.
    - `metadata` — your own labels, up to 4 KB of JSON.

    - `proxy_url` — your own proxy, not saved anywhere: `socks5://user:pass@host:port`, `http://…` or
      `https://…`. The login reaches the server's forwarder only, never the browser, and is wiped when the browser
      ends. WebRTC's UDP goes through a SOCKS5 proxy and is blocked over HTTP. With `profile_id`, its time zone,
      language and position follow this proxy's exit.
    - `os` — without `profile_id`: the one-time persona's OS — `windows11` (the default), `windows10`, `macos`,
      `linux`. Each browser gets a fresh fingerprint of it (screen, GPU, fonts, user agent) and its time zone,
      language and position from the address sites see; nothing is saved. `none` — the bare core, a Linux server.
    - `proxy_id` — a proxy saved in the workspace instead. One of the two; without either, a browser goes out
      from the server's own address.
    """

    timeout_s: int | None = Field(default=None, ge=TIMEOUT_MIN_S)
    viewport: dict[str, int] | None = None
    metadata: dict[str, Any] | None = None
    profile_id: str | None = None
    persist_profile: bool | None = None
    proxy_id: str | None = None
    # Not SecretStr: the body is dumped as JSON, and a SecretStr would go out masked. Kept out of repr.
    proxy_url: str | None = Field(default=None, repr=False)
    os: Literal['windows11', 'windows10', 'macos', 'linux', 'none'] | None = None

    @field_validator('viewport')
    @classmethod
    def _viewport(cls, value: dict[str, int] | None) -> dict[str, int] | None:
        if value is None:
            return value
        if set(value) != {'width', 'height'}:
            raise ValueError('viewport is {"width": …, "height": …}')
        if not all(VIEWPORT_MIN <= v <= VIEWPORT_MAX for v in value.values()):
            raise ValueError(f'viewport sides are {VIEWPORT_MIN}…{VIEWPORT_MAX} px')
        return value

    @field_validator('metadata')
    @classmethod
    def _metadata(cls, value: dict[str, Any] | None) -> dict[str, Any] | None:
        if value is not None and len(json.dumps(value, ensure_ascii=False).encode()) > METADATA_MAX_BYTES:
            raise ValueError(f'metadata is at most {METADATA_MAX_BYTES} bytes of JSON')
        return value

    @model_validator(mode='after')
    def _os_without_profile(self) -> BrowserRequest:
        if self.os and self.profile_id:
            raise ValueError("os is for a browser without profile_id: the profile's own OS is worn")
        return self

    @model_validator(mode='after')
    def _one_proxy(self) -> BrowserRequest:
        if self.proxy_id and self.proxy_url:
            raise ValueError('one proxy: proxy_id or proxy_url, not both')
        return self

    @model_validator(mode='after')
    def _persist_needs_profile(self) -> BrowserRequest:
        if self.persist_profile and not self.profile_id:
            raise ValueError('persist_profile needs profile_id: a clean browser has no profile to save into')
        return self


class BrowserListRequest(DataTransferObject):
    """`status='live'` — pending, running and closing together; or one `BrowserStatus`."""

    status: BrowserStatus | str | None = None
    limit: int = Field(default=20, ge=1, le=PAGE_LIMIT_MAX)

    @field_validator('status')
    @classmethod
    def _status(cls, value: BrowserStatus | str | None) -> BrowserStatus | str | None:
        if value is None or value == 'live':
            return value
        return BrowserStatus(value)
