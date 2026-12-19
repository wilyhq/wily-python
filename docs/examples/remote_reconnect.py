# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "wily-client @ git+https://github.com/wilyhq/wily-python",
#     "playwright>=1.40",
# ]
# ///
"""A long job on one remote browser: leave and come back, take it over with a new token, give it more time.

    uv run docs/examples/remote_reconnect.py

1. Playwright disconnects; the browser keeps running and keeps its tabs. Coming back within 60 s with the same
   `connect_url` finds them as they were (after 60 s without a client the server closes it: `idle`).
2. `reconnect` issues a new token: the old `connect_url` stops working and a client holding it is cut off —
   the way to hand the browser to another process, or to recover from a URL that leaked into a log.
3. `extend` adds seconds from now, within the workspace's ceiling for one browser's whole life.
"""

from playwright.sync_api import sync_playwright

from wily_client import ConflictError, RemoteBrowsers


def main() -> None:
    with RemoteBrowsers() as remote, remote.session(timeout_s=120) as browser, sync_playwright() as pw:
        first = pw.chromium.connect_over_cdp(browser.connect_url)
        first.contexts[0].pages[0].goto('https://example.com/')
        first.close()  # over CDP this only disconnects: the remote browser stays
        print('disconnected; the browser is still', remote.get(browser.id).status)

        again = pw.chromium.connect_over_cdp(browser.connect_url)
        print('back on the same tab:', again.contexts[0].pages[0].url)
        again.close()

        connection = remote.reconnect(browser.id)
        print('new token issued; the old connect_url is dead now')
        taken = pw.chromium.connect_over_cdp(connection.connect_url)
        print('taken over:', taken.contexts[0].pages[0].title())

        longer = remote.extend(browser.id, 300)
        print('expires at', longer.expires_at, f'({longer.timeout_s} s in all)')
        try:
            remote.extend(browser.id, 24 * 3600)
        except ConflictError as e:
            print('a day more is past the ceiling:', e.reason, e.details)
        taken.close()


if __name__ == '__main__':
    main()
