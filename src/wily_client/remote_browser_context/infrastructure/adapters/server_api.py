from __future__ import annotations

from typing import TYPE_CHECKING, Any
from urllib.parse import quote

from wily_client.remote_browser_context.domains.entities.remote_browser import RemoteBrowser
from wily_client.remote_browser_context.domains.value_objects.remote_browser import (
    BrowserPage,
    BrowsersUsage,
    Connection,
    Navigation,
)

if TYPE_CHECKING:
    import builtins

    from wily_client.common.infrastructure.server_api import ServerApi
    from wily_client.remote_browser_context.domains.dto.remote_browser import BrowserListRequest, BrowserRequest


def _path(browser_id: str, tail: str = '') -> str:
    return f'/browsers/{quote(browser_id, safe="")}{tail}'


def _browser(data: dict[str, Any]) -> RemoteBrowser:
    """`BrowserCreatedOut` carries the URLs beside the browser's fields; the entity keeps them in `connection`."""
    connection = Connection.model_validate(data) if data.get('connect_url') else None
    return RemoteBrowser.model_validate({**data, 'connection': connection})


def _count(data: dict[str, Any]) -> int:
    return int(((data.get('meta') or {}).get('pagination') or {}).get('count', 0))


class RemoteBrowserServerApiAdapter:
    def __init__(self, api: ServerApi) -> None:
        self._api = api

    def create(self, request: BrowserRequest) -> RemoteBrowser:
        return _browser(self._api.call('POST', '/browsers', json=request.to_body()))

    def get(self, browser_id: str) -> RemoteBrowser:
        return _browser(self._api.call('GET', _path(browser_id)))

    def list_page(self, request: BrowserListRequest, page: int) -> tuple[builtins.list[RemoteBrowser], int]:
        params = {'status': request.status, 'limit': request.limit, 'page': page}
        data = self._api.call('GET', '/browsers', params=params)
        return [_browser(b) for b in data.get('data', [])], _count(data)

    def close(self, browser_id: str) -> None:
        self._api.call('DELETE', _path(browser_id))

    def extend(self, browser_id: str, timeout_s: int) -> RemoteBrowser:
        return _browser(self._api.call('POST', _path(browser_id, '/extend'), json={'timeout_s': timeout_s}))

    def reconnect(self, browser_id: str) -> Connection:
        return Connection.model_validate(self._api.call('POST', _path(browser_id, '/connect')))

    def pages(self, browser_id: str) -> builtins.list[BrowserPage]:
        return [BrowserPage.model_validate(p) for p in self._api.call('GET', _path(browser_id, '/pages')) or []]

    def navigations_page(self, browser_id: str, page: int, limit: int) -> tuple[builtins.list[Navigation], int]:
        data = self._api.call('GET', _path(browser_id, '/navigations'), params={'page': page, 'limit': limit})
        return [Navigation.model_validate(n) for n in data.get('data', [])], _count(data)

    def usage(self) -> BrowsersUsage:
        return BrowsersUsage.model_validate(self._api.call('GET', '/usage')['browsers'])
