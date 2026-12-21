from __future__ import annotations

import contextlib
import time
from typing import TYPE_CHECKING, Any

from wily_client.common.domains.errors import UnavailableError, WilyError
from wily_client.remote_browser_context.domains.constants.remote_browser import PAGE_LIMIT_MAX, BrowserStatus
from wily_client.remote_browser_context.domains.dto.remote_browser import BrowserListRequest, BrowserRequest

if TYPE_CHECKING:
    import builtins
    from collections.abc import Callable, Iterator

    from wily_client.remote_browser_context.applications.gateway import RemoteBrowserGateway
    from wily_client.remote_browser_context.domains.entities.remote_browser import RemoteBrowser
    from wily_client.remote_browser_context.domains.value_objects.remote_browser import (
        BrowserPage,
        BrowsersUsage,
        Connection,
        Navigation,
    )

# The server starts a core in about a second and gives up on one after 30 s; a little more covers the network.
START_WAIT_S = 45.0
POLL_S = 0.5
# The server ends a released browser within 5 s (browsers-api FR-4).
CLOSE_WAIT_S = 15.0


class RemoteBrowserApplication:
    """Browsers on the wily server: start one, connect Playwright or Puppeteer to its `connect_url`, close it.

    A browser is charged by the minute from `running` until it ends: close it (`close`, or the `session` block)
    rather than leaving it to its `timeout_s`.
    """

    def __init__(
        self,
        gateway: RemoteBrowserGateway,
        *,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._gateway = gateway
        self._sleep = sleep
        self._clock = clock

    def create(
        self, request: BrowserRequest | None = None, *, wait: bool = True, wait_timeout: float = START_WAIT_S, **fields: Any
    ) -> RemoteBrowser:
        """A new browser, `running` and with its `connect_url` — or, with `wait=False`, as soon as it is accepted.

        Fields are those of `BrowserRequest`: `timeout_s`, `viewport`, `metadata`, `profile_id`, `persist_profile`,
        `proxy_url`, `proxy_id`, `os`.
        A browser that fails to start raises `UnavailableError` and is closed; so is one still not running after
        `wait_timeout` seconds.
        """
        browser = self._gateway.create(request or BrowserRequest(**fields))
        if not wait:
            return browser
        try:
            started = self.wait_running(browser.id, timeout=wait_timeout)
        except WilyError:
            with contextlib.suppress(WilyError):
                self._gateway.close(browser.id)
            raise
        return started.model_copy(update={'connection': browser.connection})

    def wait_running(self, browser_id: str, *, timeout: float = START_WAIT_S) -> RemoteBrowser:
        """Polls until the browser runs; an end on the way raises `UnavailableError` with the server's reason."""
        deadline = self._clock() + timeout
        while True:
            browser = self._gateway.get(browser_id)
            if browser.status == BrowserStatus.RUNNING:
                return browser
            if browser.ended:
                raise UnavailableError(f'browser {browser_id} ended before running: {browser.end_reason}')
            if self._clock() >= deadline:
                raise UnavailableError(f'browser {browser_id} is still {browser.status} after {timeout} s')
            self._sleep(POLL_S)

    @contextlib.contextmanager
    def session(self, request: BrowserRequest | None = None, **fields: Any) -> Iterator[RemoteBrowser]:
        """A running browser for the `with` block, closed on the way out — by an exception too.

        ```python
        with remote.session(timeout_s=600) as browser:
            cdp = playwright.chromium.connect_over_cdp(browser.connect_url)
        ```
        """
        browser = self.create(request, **fields)
        try:
            yield browser
        finally:
            self.close(browser.id)

    def get(self, browser_id: str) -> RemoteBrowser:
        return self._gateway.get(browser_id)

    def list(self, status: BrowserStatus | str | None = None, *, page_size: int = 20) -> Iterator[RemoteBrowser]:
        """The workspace's browsers, newest first, page after page. `status='live'` — those still taking a place."""
        request = BrowserListRequest(status=status, limit=page_size)
        page, seen = 1, 0
        while True:
            items, count = self._gateway.list_page(request, page)
            yield from items
            seen += len(items)
            if not items or seen >= count:
                return
            page += 1

    def close(self, browser_id: str, *, wait: bool = False, timeout: float = CLOSE_WAIT_S) -> RemoteBrowser | None:
        """Ends the browser (`released`); its minutes stop counting at once. Closing one that has ended is fine.

        The server answers before the browser is gone: it is `releasing` for a few seconds. `wait=True` returns
        it ended — for a script that reuses its profile next, or reads its final `browser_ms`.
        """
        self._gateway.close(browser_id)
        if not wait:
            return None
        deadline = self._clock() + timeout
        while not (browser := self._gateway.get(browser_id)).ended:
            if self._clock() >= deadline:
                raise UnavailableError(f'browser {browser_id} is still {browser.status} after {timeout} s')
            self._sleep(POLL_S)
        return browser

    def close_all(self) -> builtins.list[str]:
        """Closes every browser of the workspace not already closing — a cleanup after a crash. Returns their ids."""
        ids = [b.id for b in self.list('live', page_size=PAGE_LIMIT_MAX) if b.status != BrowserStatus.RELEASING]
        for browser_id in ids:
            self._gateway.close(browser_id)
        return ids

    def extend(self, browser_id: str, timeout_s: int) -> RemoteBrowser:
        """`timeout_s` more seconds from now. Past the workspace's ceiling — `ConflictError`, `details['left_s']`."""
        return self._gateway.extend(browser_id, timeout_s)

    def reconnect(self, browser_id: str) -> Connection:
        """A new `connect_url` and `live_url` for a running browser. The old token stops working, and a client
        still holding it is cut off — the way to take a browser over from a script that leaked or lost its URL."""
        return self._gateway.reconnect(browser_id)

    def pages(self, browser_id: str) -> builtins.list[BrowserPage]:
        """Its open tabs, as the server last saw them; a browser that is not running — `ConflictError`."""
        return self._gateway.pages(browser_id)

    def navigations(self, browser_id: str, *, page_size: int = 50) -> Iterator[Navigation]:
        """Every main-frame navigation of the browser, newest first (kept 14 days)."""
        page, seen = 1, 0
        while True:
            items, count = self._gateway.navigations_page(browser_id, page, page_size)
            yield from items
            seen += len(items)
            if not items or seen >= count:
                return
            page += 1

    def usage(self) -> BrowsersUsage:
        """Browsers live now and minutes this month, against the workspace's limits."""
        return self._gateway.usage()
