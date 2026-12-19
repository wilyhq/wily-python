# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "wily-client @ git+https://github.com/wilyhq/wily-python",
# ]
# ///
"""What the workspace's remote browsers are doing: who is live, their tabs, where they went, what is left.

    uv run docs/examples/remote_inspect.py               # look only
    uv run docs/examples/remote_inspect.py --close-all   # and close every live browser (a cleanup after a crash)

The list is the whole workspace's — a colleague's browsers too. The navigation log keeps scheme, host and path of
every main-frame navigation for 14 days (no query strings); `blocked` marks a host the server refused.
"""

import sys
from itertools import islice

from wily_client import RemoteBrowsers


def main(close_all: bool) -> None:
    with RemoteBrowsers() as remote:
        usage = remote.usage()
        print(f'live {usage.concurrent.used}/{usage.concurrent.limit}, minutes {usage.minutes.used}/{usage.minutes.limit}')
        for browser in remote.list('live'):
            print(f'\n{browser.id}  {browser.status}  since {browser.started_at}  until {browser.expires_at}')
            print(f'  by {browser.created_by}  metadata {browser.metadata}')
            if browser.running:
                for page in remote.pages(browser.id):
                    print(f'  tab  {page.url}  {page.title!r}')
            for nav in islice(remote.navigations(browser.id), 10):
                print(f'  {nav.at:%H:%M:%S}  {"BLOCKED " if nav.blocked else ""}{nav.url}')
        print('\nlast ended:')
        for browser in islice((b for b in remote.list() if b.ended), 5):
            print(f'  {browser.id}  {browser.end_reason}  {browser.browser_ms / 1000:.0f} s')
        if close_all:
            print('\nclosed:', remote.close_all() or 'nothing was live')


if __name__ == '__main__':
    main('--close-all' in sys.argv[1:])
