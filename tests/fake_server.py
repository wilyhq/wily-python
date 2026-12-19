"""A fake wily server: the remote-browser routes of api.wily.bot, kept in memory, behind a real HTTP port.

Answers copy the server's shapes (`BrowserCreatedOut`, `BrowserOut`, `PaginatedResponse`, the `errors` envelope
with `details`) from https://api.wily.bot/api/openapi.json. A new browser is `pending` until it is read once, then
`running` — the server's own start takes about a second, and the library has to wait through it. A closed one is
`releasing` until it is read once more, as on the server.
"""

from __future__ import annotations

import json
import re
import threading
import uuid
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import TYPE_CHECKING, Any
from urllib.parse import parse_qs, urlsplit

if TYPE_CHECKING:
    from collections.abc import Callable

NOW = '2026-12-19T10:00:00Z'
KEY = 'wily_sk_test_' + 'x' * 32
WORKSPACE = '119bc0b2-0000-4000-8000-000000000000'
Answer = tuple[int, Any]


def errors(
    status: int, code: str, message: str, details: dict[str, Any] | None = None, field_name: str | None = None
) -> Answer:
    body: dict[str, Any] = {
        'errors': [{'message': message, 'error_code': code, 'status_code': status, 'field_name': field_name}]
    }
    if details is not None:
        body['details'] = details
    return status, body


@dataclass
class FakeServer:
    concurrent_limit: int = 2
    start_fails: bool = False
    profiles: set[str] = field(default_factory=set)
    browsers: dict[str, dict[str, Any]] = field(default_factory=dict)
    tokens: dict[str, str] = field(default_factory=dict)
    requests: list[tuple[str, str, Any]] = field(default_factory=list)
    lock: threading.Lock = field(default_factory=threading.Lock)

    def route(self, method: str, path: str, query: dict[str, str], body: Any) -> Answer:
        routes: list[tuple[str, str, Callable[..., Answer]]] = [
            ('POST', r'/api/v1/browsers', self.create),
            ('GET', r'/api/v1/browsers', self.list_browsers),
            ('GET', r'/api/v1/usage', self.usage),
            ('GET', r'/api/v1/browsers/(?P<id>[^/]+)', self.get),
            ('DELETE', r'/api/v1/browsers/(?P<id>[^/]+)', self.delete),
            ('POST', r'/api/v1/browsers/(?P<id>[^/]+)/extend', self.extend),
            ('POST', r'/api/v1/browsers/(?P<id>[^/]+)/connect', self.connect),
            ('GET', r'/api/v1/browsers/(?P<id>[^/]+)/pages', self.pages),
            ('GET', r'/api/v1/browsers/(?P<id>[^/]+)/navigations', self.navigations),
        ]
        for m, pattern, handler in routes:
            match = re.fullmatch(pattern, path)
            if m == method and match:
                with self.lock:
                    return handler(query=query, body=body, **match.groupdict())
        return 404, {'detail': 'Not Found'}

    # --- the routes

    def create(self, query: dict[str, str], body: Any) -> Answer:  # noqa: ARG002 — every route takes the same arguments
        if body.get('proxy_id'):
            return errors(422, 'browser_option_unsupported', '`proxy_id` is not supported yet', field_name='proxy_id')
        if body.get('profile_id') and body['profile_id'] not in self.profiles:
            return errors(404, 'profile_not_found', 'Profile not found')
        live = sum(1 for b in self.browsers.values() if b['status'] in {'pending', 'running', 'releasing'})
        if live >= self.concurrent_limit:
            details = {'kind': 'browsers_concurrent', 'used': live, 'limit': self.concurrent_limit, 'hint': 'close one'}
            return errors(429, 'browser_limit', 'Too many browsers at once', details)
        browser_id = str(uuid.uuid4())
        viewport = body.get('viewport') or {'width': 1920, 'height': 1080}
        self.browsers[browser_id] = {
            'id': browser_id,
            'workspace_id': WORKSPACE,
            'status': 'pending',
            'end_reason': None,
            'created_at': NOW,
            'started_at': None,
            'ended_at': None,
            'expires_at': None,
            'timeout_s': body.get('timeout_s') or 300,
            'viewport': viewport,
            'metadata': body.get('metadata') or {},
            'created_by': {'kind': 'key', 'id': str(uuid.uuid4())},
            'browser_ms': 0,
            'profile_id': body.get('profile_id'),
            'persist_profile': bool(body.get('persist_profile')),
        }
        return 201, {**self.browsers[browser_id], **self._urls(browser_id)}

    def get(self, id: str, query: dict[str, str], body: Any) -> Answer:  # noqa: A002, ARG002 — the path's own name
        browser = self.browsers.get(id)
        if browser is None:
            return errors(404, 'browser_not_found', 'Browser not found')
        if browser['status'] == 'releasing':
            browser.update(status='completed', end_reason='released', ended_at=NOW)
        if browser['status'] == 'pending':  # the core started between two reads
            if self.start_fails:
                browser.update(status='failed', end_reason='crashed', ended_at=NOW)
            else:
                browser.update(status='running', started_at=NOW, expires_at=NOW)
        return 200, browser

    def list_browsers(self, query: dict[str, str], body: Any) -> Answer:  # noqa: ARG002
        status = query.get('status')
        wanted = {'pending', 'running', 'releasing'} if status == 'live' else {status} if status else None
        items = [b for b in reversed(self.browsers.values()) if wanted is None or b['status'] in wanted]
        page, limit = int(query.get('page', 1)), int(query.get('limit', 20))
        chunk = items[(page - 1) * limit : page * limit]
        return 200, {'data': chunk, 'meta': {'pagination': {'count': len(items), 'page': page, 'limit': limit}}}

    def delete(self, id: str, query: dict[str, str], body: Any) -> Answer:  # noqa: A002, ARG002
        browser = self.browsers.get(id)
        if browser is None:
            return errors(404, 'browser_not_found', 'Browser not found')
        if browser['status'] in {'pending', 'running'}:  # the worker ends it a moment later, as the server's does
            browser.update(status='releasing')
        return 204, None

    def extend(self, id: str, query: dict[str, str], body: Any) -> Answer:  # noqa: A002, ARG002
        browser = self.browsers[id]
        if browser['status'] != 'running':
            return errors(409, 'browser_not_running', 'The browser is not running')
        if browser['timeout_s'] + body['timeout_s'] > 1800:  # noqa: PLR2004 — the default ceiling
            left = 1800 - browser['timeout_s']
            return errors(409, 'browser_timeout_limit', 'Past the ceiling', {'left_s': left})
        browser['timeout_s'] += body['timeout_s']
        return 200, browser

    def connect(self, id: str, query: dict[str, str], body: Any) -> Answer:  # noqa: A002, ARG002
        if self.browsers[id]['status'] != 'running':
            return errors(409, 'browser_not_running', 'The browser is not running')
        return 200, self._urls(id)

    def pages(self, id: str, query: dict[str, str], body: Any) -> Answer:  # noqa: A002, ARG002
        if self.browsers[id]['status'] != 'running':
            return errors(409, 'browser_not_running', 'The browser is not running')
        return 200, [{'id': 'A1B2', 'url': 'https://example.com/', 'title': 'Example Domain'}]

    def navigations(self, id: str, query: dict[str, str], body: Any) -> Answer:  # noqa: A002, ARG002
        hosts = ['example.com', 'example.org', 'bank.example']
        items = [
            {'browser_id': id, 'workspace_id': WORKSPACE, 'at': NOW, 'url': f'https://{h}/', 'host': h, 'blocked': i == 2}  # noqa: PLR2004
            for i, h in enumerate(hosts)
        ]
        page, limit = int(query.get('page', 1)), int(query.get('limit', 50))
        chunk = items[(page - 1) * limit : page * limit]
        return 200, {'data': chunk, 'meta': {'pagination': {'count': len(items), 'page': page, 'limit': limit}}}

    def usage(self, query: dict[str, str], body: Any) -> Answer:  # noqa: ARG002
        live = sum(1 for b in self.browsers.values() if b['status'] in {'pending', 'running', 'releasing'})
        return 200, {
            'render': {'used': 0, 'limit': 100},
            'browsers': {'concurrent': {'used': live, 'limit': self.concurrent_limit}, 'minutes': {'used': 3, 'limit': 1200}},
        }

    def _urls(self, browser_id: str) -> dict[str, str]:
        token = 'wily_ct_' + uuid.uuid4().hex
        self.tokens[browser_id] = token
        return {
            'connect_url': f'wss://connect.example/v1/browsers/{browser_id}?token={token}',
            'live_url': f'https://connect.example/v1/browsers/{browser_id}/live?token={token}',
        }


@dataclass
class Running:
    url: str
    stop: Callable[[], None]


def serve(server: FakeServer) -> Running:
    class Handler(BaseHTTPRequestHandler):
        def _answer(self) -> None:
            if self.headers.get('Authorization') != f'Bearer {KEY}':
                status, body = errors(401, 'not_authenticated', 'Not authenticated')
            else:
                parts = urlsplit(self.path)
                query = {k: v[-1] for k, v in parse_qs(parts.query).items()}
                length = int(self.headers.get('Content-Length') or 0)
                payload = json.loads(self.rfile.read(length)) if length else None
                server.requests.append((self.command, parts.path, payload))
                status, body = server.route(self.command, parts.path, query, payload or {})
            data = b'' if body is None else json.dumps(body).encode()
            self.send_response(status)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        do_GET = do_POST = do_DELETE = _answer  # noqa: N815 — http.server's own names

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002 — http.server's own signature
            pass

    http = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    threading.Thread(target=http.serve_forever, kwargs={'poll_interval': 0.02}, daemon=True).start()

    def stop() -> None:
        http.shutdown()
        http.server_close()

    return Running(f'http://127.0.0.1:{http.server_address[1]}', stop)
