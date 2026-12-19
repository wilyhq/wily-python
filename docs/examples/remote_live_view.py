# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "wily-client @ git+https://github.com/wilyhq/wily-python",
#     "playwright>=1.40",
# ]
# ///
"""Watch a remote browser and hand it to a person: `live_url` in an iframe, then the script carries on.

    uv run docs/examples/remote_live_view.py

`live_url` is a page with the browser's screen that takes clicks and keys. It embeds in an iframe of any https
page or opens on its own, and watching does not take the CDP client's place — Playwright keeps driving while a
person looks. Here a person finishes a step a script should not (a sign-in, a confirmation), presses Enter,
and the script reads where they left the page.

The URL carries the browser's token: treat it as a password. It dies with the browser or on `reconnect`.
"""

import html
import webbrowser
from pathlib import Path

from playwright.sync_api import sync_playwright

from wily_client import RemoteBrowsers

EMBED = """<!doctype html><meta charset="utf-8"><title>wily remote browser</title>
<style>body{margin:0;font:14px system-ui}p{margin:8px}iframe{width:100vw;height:calc(100vh - 40px);border:0}</style>
<p>The remote browser, live. Click and type in it; then press Enter in the terminal.</p>
<iframe src="%s" allow="clipboard-read; clipboard-write"></iframe>
"""


def main() -> None:
    with RemoteBrowsers() as remote, remote.session(timeout_s=600) as browser, sync_playwright() as pw:
        page = pw.chromium.connect_over_cdp(browser.connect_url).contexts[0].pages[0]
        page.goto('https://www.wikipedia.org/')

        embed = Path('remote-live-view.html')  # a local page with the iframe; keep it as private as the URL
        embed.write_text(EMBED % html.escape(browser.live_url or '', quote=True), encoding='utf-8')
        embed.chmod(0o600)
        webbrowser.open(embed.resolve().as_uri())
        input('Search for something in the live view, then press Enter here… ')

        print('the person left the page at', page.url, '—', page.title())
        embed.unlink()


if __name__ == '__main__':
    main()
