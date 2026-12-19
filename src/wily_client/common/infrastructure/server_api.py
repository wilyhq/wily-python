"""The HTTP client to the wily server itself (api.wily.bot), for products a script reaches without the desktop app.

`LocalApi` talks to the app on this machine; `ServerApi` talks to the server with a workspace key
(`wily_sk_…`, Settings → Workspace keys) — remote browsers today, other server products later. The key goes in
`Authorization: Bearer`, never in a URL, and never into `repr` or a log line.

The server answers an error as `{"errors": [{"message", "error_code", "status_code", "field_name"}], "details"}`;
`_error` turns it into the `WilyError` of its HTTP status, with the server's code in `reason`.
"""

from __future__ import annotations

import logging
import os
from typing import TYPE_CHECKING, Any

import httpx

from wily_client.common.domains.errors import UsageError, WilyError, error_for

if TYPE_CHECKING:
    from collections.abc import Mapping
    from types import TracebackType

log = logging.getLogger('wily_client')

SERVER_URL = 'https://api.wily.bot'
API_KEY_ENV = 'WILY_API_KEY'
SERVER_URL_ENV = 'WILY_API_URL'
SERVER_TIMEOUT = httpx.Timeout(30.0, connect=10.0)

# The class a status means when the server's own code is not one this library knows better.
_BY_STATUS = {
    400: 'usage',
    401: 'auth_required',
    403: 'denied',
    404: 'not_found',
    409: 'conflict',
    422: 'usage',
    429: 'limit',
    502: 'unavailable',
    503: 'unavailable',
    504: 'unavailable',
}


def resolve_key(api_key: str | None) -> str:
    key = api_key or os.environ.get(API_KEY_ENV, '')
    if not key:
        raise UsageError(
            f'no workspace key: pass api_key=… or set {API_KEY_ENV}. '
            'Create one at https://app.wily.bot/settings#keys with the scope this product needs'
        )
    return key


class ServerApi:
    def __init__(
        self,
        api_key: str | None = None,
        *,
        base_url: str | None = None,
        timeout: httpx.Timeout = SERVER_TIMEOUT,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.base_url = (base_url or os.environ.get(SERVER_URL_ENV) or SERVER_URL).rstrip('/')
        self._http = httpx.Client(
            base_url=f'{self.base_url}/api/v1',
            transport=transport,
            headers={'User-Agent': 'wily-client-python', 'Authorization': f'Bearer {resolve_key(api_key)}'},
            timeout=timeout,
        )

    def __repr__(self) -> str:
        return f'ServerApi({self.base_url!r})'

    def call(self, method: str, path: str, *, json: Any = None, params: Mapping[str, Any] | None = None) -> Any:
        """The answer's JSON (an object or a list), `None` for an empty answer; an error answer raises."""
        clean = {k: v for k, v in (params or {}).items() if v is not None}
        try:
            response = self._http.request(method, path, json=json, params=clean)
        except httpx.TimeoutException as e:
            raise error_for('unavailable', f'{self.base_url} did not answer {method} {path} in time: {e}') from e
        except httpx.TransportError as e:
            raise error_for('network', f'cannot reach {self.base_url}: {e}') from e
        log.debug('%s %s -> %s', method, path, response.status_code)
        if response.is_error:
            raise _error(response)
        return response.json() if response.content else None

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> ServerApi:
        return self

    def __exit__(self, exc_type: type[BaseException] | None, exc: BaseException | None, tb: TracebackType | None) -> None:
        self.close()


def _error(response: httpx.Response) -> WilyError:
    try:
        body = response.json()
    except ValueError:
        body = {}
    body = body if isinstance(body, dict) else {}
    first = (body.get('errors') or [{}])[0]
    message = first.get('message') or response.text or response.reason_phrase
    if first.get('field_name'):
        message = f'{first["field_name"]}: {message}'
    details = body.get('details') if isinstance(body.get('details'), dict) else None
    if details and details.get('hint'):
        message = f'{message} ({details["hint"]})'
    code = _BY_STATUS.get(response.status_code, 'failure')
    return error_for(code, message, status=response.status_code, reason=first.get('error_code'), details=details)
