"""`RemoteBrowsers` against a fake wily server over real HTTP: the wire shapes, the waiting, the errors, the secrets."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from fake_server import KEY, FakeServer, serve
from pydantic import ValidationError

from wily_client import (
    AuthRequiredError,
    BrowserStatus,
    ConflictError,
    LimitError,
    NotFoundError,
    RemoteBrowsers,
    UnavailableError,
    UsageError,
)

if TYPE_CHECKING:
    from collections.abc import Iterator


@pytest.fixture
def server() -> FakeServer:
    return FakeServer()


@pytest.fixture
def remote(server: FakeServer) -> Iterator[RemoteBrowsers]:
    running = serve(server)
    with RemoteBrowsers(KEY, base_url=running.url) as r:
        yield r
    running.stop()


def test_create_waits_until_running_and_keeps_the_urls(remote: RemoteBrowsers, server: FakeServer) -> None:
    browser = remote.create(timeout_s=120, metadata={'job': 'test'})
    assert browser.status == BrowserStatus.RUNNING
    assert browser.running and browser.live and not browser.ended
    assert browser.connect_url.startswith('wss://') and server.tokens[browser.id] in browser.connect_url
    assert browser.live_url and browser.live_url.endswith(server.tokens[browser.id])
    assert server.requests[0] == ('POST', '/api/v1/browsers', {'timeout_s': 120, 'metadata': {'job': 'test'}})


def test_no_wait_returns_the_pending_browser(remote: RemoteBrowsers) -> None:
    browser = remote.create(wait=False)
    assert browser.status == BrowserStatus.PENDING
    assert remote.wait_running(browser.id).running


def test_secrets_stay_out_of_repr(remote: RemoteBrowsers, server: FakeServer) -> None:
    browser = remote.create()
    token = server.tokens[browser.id]
    assert token not in repr(browser)
    assert token not in repr(browser.connection)
    assert KEY not in repr(remote)


def test_session_closes_on_the_way_out_even_after_an_error(remote: RemoteBrowsers, server: FakeServer) -> None:
    with pytest.raises(RuntimeError), remote.session() as browser:
        raise RuntimeError
    assert server.browsers[browser.id]['status'] == 'releasing'
    assert remote.get(browser.id).end_reason == 'released'


def test_a_browser_that_fails_to_start_raises_and_is_closed(remote: RemoteBrowsers, server: FakeServer) -> None:
    server.start_fails = True
    with pytest.raises(UnavailableError, match='crashed'):
        remote.create()
    assert server.requests[-1][0] == 'DELETE'


def test_the_concurrent_limit_is_a_limit_error_with_details(remote: RemoteBrowsers) -> None:
    remote.create()
    remote.create()
    with pytest.raises(LimitError) as caught:
        remote.create()
    assert caught.value.status == 429
    assert caught.value.reason == 'browser_limit'
    assert caught.value.details['kind'] == 'browsers_concurrent'
    assert 'close one' in caught.value.message


def test_list_walks_every_page_and_filters_live(remote: RemoteBrowsers) -> None:
    first = remote.create()
    second = remote.create()
    remote.close(first.id)
    assert len(list(remote.list(page_size=1))) == 2
    assert [b.id for b in remote.list('running')] == [second.id]
    assert {b.id for b in remote.list('live')} == {first.id, second.id}  # closing still takes a place
    assert len(list(remote.list('releasing'))) == 1


def test_close_all_skips_those_already_closing(remote: RemoteBrowsers) -> None:
    a, b = remote.create(), remote.create()
    remote.close(a.id)
    assert remote.close_all() == [b.id]
    assert all(remote.get(x.id).ended for x in (a, b))
    assert remote.usage().concurrent.used == 0


def test_close_can_wait_until_the_browser_ended(remote: RemoteBrowsers) -> None:
    browser = remote.create()
    assert remote.close(browser.id) is None
    ended = remote.close(browser.id, wait=True)
    assert ended is not None and ended.ended and ended.browser_ms >= 0


def test_close_twice_is_fine_and_unknown_is_not_found(remote: RemoteBrowsers) -> None:
    browser = remote.create()
    remote.close(browser.id)
    remote.close(browser.id)
    with pytest.raises(NotFoundError):
        remote.get('00000000-0000-0000-0000-000000000000')


def test_extend_past_the_ceiling_says_how_much_is_left(remote: RemoteBrowsers) -> None:
    browser = remote.create(timeout_s=600)
    assert remote.extend(browser.id, 300).timeout_s == 900
    with pytest.raises(ConflictError) as caught:
        remote.extend(browser.id, 1200)
    assert caught.value.reason == 'browser_timeout_limit'
    assert caught.value.details == {'left_s': 900}


def test_reconnect_replaces_the_token(remote: RemoteBrowsers, server: FakeServer) -> None:
    browser = remote.create()
    connection = remote.reconnect(browser.id)
    assert connection.connect_url != browser.connect_url
    assert server.tokens[browser.id] in connection.connect_url


def test_pages_navigations_and_usage(remote: RemoteBrowsers) -> None:
    browser = remote.create()
    assert remote.pages(browser.id)[0].title == 'Example Domain'
    navigations = list(remote.navigations(browser.id, page_size=2))
    assert [n.host for n in navigations] == ['example.com', 'example.org', 'bank.example']
    assert navigations[-1].blocked
    usage = remote.usage()
    assert (usage.concurrent.used, usage.concurrent.left, usage.minutes.limit) == (1, 1, 1200)
    remote.close(browser.id)
    with pytest.raises(ConflictError):
        remote.pages(browser.id)


def test_a_profile_of_the_workspace_is_sent_and_kept(remote: RemoteBrowsers, server: FakeServer) -> None:
    server.profiles.add('p-1')
    browser = remote.create(profile_id='p-1', persist_profile=True)
    assert (browser.profile_id, browser.persist_profile) == ('p-1', True)
    with pytest.raises(NotFoundError):
        remote.create(profile_id='p-2')


@pytest.mark.parametrize(
    'fields',
    [
        {'timeout_s': 10},
        {'viewport': {'width': 0, 'height': 600}},
        {'viewport': {'w': 800, 'h': 600}},
        {'metadata': {'blob': 'x' * 5000}},
        {'persist_profile': True},
        {'proxy_id': 'p', 'proxy_url': 'socks5://proxy.example.com:1080'},
        {'os': 'macos', 'profile_id': 'p'},
        {'os': 'beos'},
    ],
)
def test_bad_requests_fail_before_sending(remote: RemoteBrowsers, server: FakeServer, fields: dict) -> None:
    with pytest.raises(ValidationError):
        remote.create(**fields)
    assert server.requests == []


def test_a_wrong_key_is_auth_required(server: FakeServer) -> None:
    running = serve(server)
    with RemoteBrowsers('wily_sk_wrong', base_url=running.url) as remote, pytest.raises(AuthRequiredError):
        remote.usage()
    running.stop()


def test_no_key_is_a_usage_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv('WILY_API_KEY', raising=False)
    with pytest.raises(UsageError, match='WILY_API_KEY'):
        RemoteBrowsers()


def test_the_key_comes_from_the_environment(server: FakeServer, monkeypatch: pytest.MonkeyPatch) -> None:
    running = serve(server)
    monkeypatch.setenv('WILY_API_KEY', KEY)
    monkeypatch.setenv('WILY_API_URL', running.url)
    with RemoteBrowsers() as remote:
        assert remote.usage().concurrent.limit == 2
    running.stop()


def test_an_unreachable_server_is_a_network_error() -> None:
    from wily_client import NetworkError  # noqa: PLC0415 — only this test needs it

    with RemoteBrowsers(KEY, base_url='http://127.0.0.1:9') as remote, pytest.raises(NetworkError):
        remote.usage()
