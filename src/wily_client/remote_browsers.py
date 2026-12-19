"""The composition root of remote browsers: a workspace key, the wily server, nothing on this machine.

`Wily` drives the desktop app here; `RemoteBrowsers` starts browsers on the wily server and needs neither the app
nor a local browser — only a workspace key with the `browsers` scope (https://wily.bot/docs/remote-browsers/).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from wily_client.common.infrastructure.server_api import SERVER_TIMEOUT, ServerApi
from wily_client.remote_browser_context.applications.remote_browser import RemoteBrowserApplication
from wily_client.remote_browser_context.infrastructure.adapters.server_api import RemoteBrowserServerApiAdapter

if TYPE_CHECKING:
    from types import TracebackType

    import httpx


class RemoteBrowsers(RemoteBrowserApplication):
    """Remote browsers of a workspace, reached with its key (`api_key=`, or `WILY_API_KEY`).

    ```python
    from playwright.sync_api import sync_playwright
    from wily_client import RemoteBrowsers

    with RemoteBrowsers() as remote, remote.session() as browser, sync_playwright() as p:
        page = p.chromium.connect_over_cdp(browser.connect_url).contexts[0].pages[0]
        page.goto('https://example.com')
    ```

    `base_url` (or `WILY_API_URL`) points at another wily server; `transport` replaces the network, for tests.
    """

    def __init__(
        self,
        api_key: str | None = None,
        *,
        base_url: str | None = None,
        timeout: httpx.Timeout = SERVER_TIMEOUT,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._api = ServerApi(api_key, base_url=base_url, timeout=timeout, transport=transport)
        super().__init__(RemoteBrowserServerApiAdapter(self._api))

    def __repr__(self) -> str:
        return f'RemoteBrowsers({self._api.base_url!r})'

    def close_client(self) -> None:
        """Closes the HTTP connections; the browsers themselves live on (close them with `close(id)`)."""
        self._api.close()

    def __enter__(self) -> RemoteBrowsers:
        return self

    def __exit__(self, exc_type: type[BaseException] | None, exc: BaseException | None, tb: TracebackType | None) -> None:
        self.close_client()
