"""Against the real wily server (make test-real-server WILY_API_KEY=…): one browser through its whole life.

It spends about a browser-minute of the key's workspace, so it never runs by itself: `WILY_REAL_SERVER=1` and a
key with the `browsers` scope are both required. `WILY_API_URL` points it at another server.
"""

from __future__ import annotations

import os

import pytest

from wily_client import BrowserStatus, ConflictError, RemoteBrowsers

pytestmark = [
    pytest.mark.real_server,
    pytest.mark.skipif(
        not (os.environ.get('WILY_REAL_SERVER') and os.environ.get('WILY_API_KEY')),
        reason='needs WILY_REAL_SERVER=1 and WILY_API_KEY (make test-real-server)',
    ),
]


def test_one_browser_through_its_life() -> None:
    with RemoteBrowsers() as remote:
        before = remote.usage()
        browser = remote.create(timeout_s=60, metadata={'test': 'wily-python real_server'})
        try:
            assert browser.status == BrowserStatus.RUNNING
            assert browser.connect_url.startswith('wss://')
            assert browser.id in {b.id for b in remote.list('live')}
            assert remote.reconnect(browser.id).connect_url != browser.connect_url
            assert remote.extend(browser.id, 60).timeout_s >= 60  # noqa: PLR2004
            assert isinstance(remote.pages(browser.id), list)
        finally:
            ended = remote.close(browser.id, wait=True)
        assert ended is not None and ended.end_reason == 'released'
        with pytest.raises(ConflictError):
            remote.pages(browser.id)
        assert remote.usage().concurrent.limit == before.concurrent.limit
