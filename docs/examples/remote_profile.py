# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "wily-client @ git+https://github.com/wilyhq/wily-python",
#     "playwright>=1.40",
# ]
# ///
"""A remote browser that wears a wily profile: its fingerprint, and the cookies it left last time.

    uv run docs/examples/remote_profile.py <profile-id>

Sign in once, stay signed in: the first browser runs with `persist_profile=True`, so at its regular end its
cookies become the profile's newest state. The second browser starts from them, read-only — the profile is not
changed by it. The desktop app opening the same profile later finds the same cookies.

The profile must be a cloud one (not local) and without a proxy for now; create it in the app or with
`Wily.profiles.create(local=False)`. While a browser wears it, the profile is held: opening it in the app, or in a
second remote browser, is a `ConflictError` (`profile_in_use`).
"""

import sys
import time

from playwright.sync_api import sync_playwright

from wily_client import RemoteBrowsers

COOKIES = 'https://httpbin.org/cookies'


def main(profile_id: str) -> None:
    stamp = str(int(time.time()))
    with RemoteBrowsers() as remote, sync_playwright() as pw:
        # 1. Work as the profile and keep what the site set.
        browser = remote.create(profile_id=profile_id, persist_profile=True, timeout_s=120)
        try:
            page = pw.chromium.connect_over_cdp(browser.connect_url).contexts[0].pages[0]
            print('wearing the profile:', page.evaluate('navigator.userAgent'))
            page.goto(f'{COOKIES}/set?wily_sdk_example={stamp}')  # stands in for a sign-in
        finally:
            remote.close(browser.id, wait=True)  # the cookies are written at the end: wait for it before reusing

        # 2. A new browser, the same profile: the cookie is there.
        with remote.session(profile_id=profile_id, timeout_s=60) as again:
            page = pw.chromium.connect_over_cdp(again.connect_url).contexts[0].pages[0]
            page.goto(COOKIES)
            kept = page.evaluate('JSON.parse(document.body.innerText).cookies')
            print('cookies the second browser sent:', kept)
            print('signed in again:', kept.get('wily_sdk_example') == stamp)


if __name__ == '__main__':
    if len(sys.argv) != 2:  # noqa: PLR2004
        raise SystemExit('usage: remote_profile.py <profile-id>')
    main(sys.argv[1])
