# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "wily-client @ git+https://github.com/wilyhq/wily-python",
#     "playwright>=1.40",
# ]
# ///
"""Many pages, few browsers: a pool as wide as the workspace allows, waiting when the limit is reached.

    uv run docs/examples/remote_parallel.py https://example.com https://example.org https://www.iana.org

A workspace runs a few browsers at once (2 by default): `usage().concurrent.left` says how many are free now.
Each worker thread keeps one browser for many pages — starting a browser costs a second and a place in the
per-minute rate, a page costs nothing. `LimitError` (another script took the place) and `UnavailableError`
(the server is full) are waited out rather than failed.
"""

import sys
import time
from concurrent.futures import ThreadPoolExecutor
from queue import Empty, Queue

from playwright.sync_api import sync_playwright

from wily_client import LimitError, RemoteBrowser, RemoteBrowsers, UnavailableError

RETRY_S = 15


def start(remote: RemoteBrowsers, attempts: int = 8) -> RemoteBrowser:
    for _ in range(attempts):
        try:
            return remote.create(timeout_s=300, metadata={'example': 'parallel'})
        except (LimitError, UnavailableError) as e:
            print(f'no place yet ({e.reason}): retrying in {RETRY_S} s')
            time.sleep(RETRY_S)
    raise RuntimeError('no browser after all attempts')


def worker(remote: RemoteBrowsers, urls: Queue[str]) -> list[tuple[str, str]]:
    done: list[tuple[str, str]] = []
    browser = start(remote)
    try:
        with sync_playwright() as pw:  # one Playwright per thread: its sync API is not shared between threads
            page = pw.chromium.connect_over_cdp(browser.connect_url).contexts[0].pages[0]
            while True:
                try:
                    url = urls.get_nowait()
                except Empty:
                    return done
                page.goto(url, wait_until='domcontentloaded')
                done.append((url, page.title()))
    finally:
        remote.close(browser.id)


def main(urls: list[str]) -> None:
    queue: Queue[str] = Queue()
    for url in urls:
        queue.put(url)
    with RemoteBrowsers() as remote:
        width = max(1, min(remote.usage().concurrent.left, len(urls)))
        print(f'{len(urls)} pages over {width} browsers')
        with ThreadPoolExecutor(width) as pool:
            results = [r for f in [pool.submit(worker, remote, queue) for _ in range(width)] for r in f.result()]
    for url, title in results:
        print(f'{url}  →  {title}')


if __name__ == '__main__':
    main(sys.argv[1:] or ['https://example.com', 'https://example.org', 'https://www.iana.org/help/example-domains'])
