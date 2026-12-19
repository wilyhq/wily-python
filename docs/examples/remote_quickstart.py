# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "wily-client @ git+https://github.com/wilyhq/wily-python",
#     "playwright>=1.40",
# ]
# ///
"""A browser on the wily server: start it, drive it with Playwright over CDP, close it.

    export WILY_API_KEY=wily_sk_…   # Settings → Workspace keys, scope `browsers`
    uv run docs/examples/remote_quickstart.py https://example.com

No wily app and no `playwright install`: the browser runs on the server, Playwright only speaks CDP to it.
The `session` block closes the browser on the way out, by an error too — a browser is charged by the minute
until it ends, so never leave one to its timeout.
"""

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

from wily_client import RemoteBrowsers


def main(url: str) -> None:
    out = Path('remote-quickstart')
    out.mkdir(exist_ok=True)
    with RemoteBrowsers() as remote:
        with remote.session(timeout_s=120, metadata={'example': 'quickstart'}) as browser, sync_playwright() as pw:
            print('browser', browser.id, 'is', browser.status)
            cdp = pw.chromium.connect_over_cdp(browser.connect_url)
            page = cdp.contexts[0].pages[0]  # the browser opens with one tab
            page.goto(url)
            print('title:', page.title())
            page.screenshot(path=out / 'page.png', full_page=True)
            page.pdf(path=out / 'page.pdf')  # works: the remote browser is headless
            print('saved', out / 'page.png', 'and', out / 'page.pdf')
            print('tabs the server sees:', [p.url for p in remote.pages(browser.id)])
        print('closed; minutes this month:', remote.usage().minutes.used)


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'https://example.com')
