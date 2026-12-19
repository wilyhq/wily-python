# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "wily-client @ git+https://github.com/wilyhq/wily-python",
#     "playwright>=1.40",
# ]
# ///
"""Files from a remote browser: fetch them through the page, with its cookies, into this machine.

    uv run docs/examples/remote_download.py

A download the remote browser starts by itself stays on the server, in the browser's own directory, and is
deleted with it — a `downloadPath` you set is redirected there. So a script takes a file the way the page would:
`page.request` sends the request from the browser's context (its cookies, its session) and hands the bytes here.
"""

from pathlib import Path
from urllib.parse import urljoin

from playwright.sync_api import sync_playwright

from wily_client import RemoteBrowsers

PAGE = 'https://www.rfc-editor.org/rfc/rfc9110.html'
FILE = 'rfc9110.txt'  # the plain-text edition beside it: a file a site hands out after its page


def main() -> None:
    out = Path('remote-download')
    out.mkdir(exist_ok=True)
    with RemoteBrowsers() as remote, remote.session(timeout_s=120) as browser, sync_playwright() as pw:
        page = pw.chromium.connect_over_cdp(browser.connect_url).contexts[0].pages[0]
        page.goto(PAGE)  # on a real site: sign in, open the report, find its link — then fetch it like this
        response = page.request.get(urljoin(page.url, FILE))
        if not response.ok:
            raise SystemExit(f'{response.status} for {FILE}')
        target = out / FILE
        target.write_bytes(response.body())
        print(f'{response.status} {response.headers.get("content-type")}: {target} ({target.stat().st_size} bytes)')


if __name__ == '__main__':
    main()
