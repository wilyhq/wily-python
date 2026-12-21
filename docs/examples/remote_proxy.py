# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "wily-client @ git+https://github.com/wilyhq/wily-python",
#     "playwright>=1.40",
# ]
# ///
"""A remote browser through your own proxy: the address, zone and languages a site sees, and what WebRTC shows.

    export WILY_API_KEY=wily_sk_…   # Settings → Workspace keys, scope `browsers`
    export WILY_PROXY_URL='socks5://user:pass@proxy.example.com:1080'   # your provider's proxy
    uv run docs/examples/remote_proxy.py [profile-id]

The proxy is set on the browser itself, on the server: its login never reaches the browser, and a SOCKS5 proxy
carries WebRTC's UDP as well, so no page learns the server's own address. With a cloud profile whose geo comes
from the proxy, its time zone and languages follow the proxy's exit.
"""

import os
import sys

from playwright.sync_api import sync_playwright

from wily_client import RemoteBrowsers

SEEN = r"""async () => {
  const ips = new Set();
  const pc = new RTCPeerConnection({ iceServers: [{ urls: 'stun:stun.l.google.com:19302' }] });
  pc.createDataChannel('x');
  pc.onicecandidate = (e) => {
    const m = e.candidate && / ([0-9a-f.:]+) \d+ typ srflx/.exec(e.candidate.candidate);
    if (m) ips.add(m[1]);
  };
  await pc.setLocalDescription(await pc.createOffer());
  await new Promise((ok) => setTimeout(ok, 4000));
  pc.close();
  return { zone: Intl.DateTimeFormat().resolvedOptions().timeZone, languages: navigator.languages, webrtc: [...ips] };
}"""


def main(profile_id: str | None) -> None:
    proxy_url = os.environ['WILY_PROXY_URL']
    with (
        RemoteBrowsers() as remote,
        sync_playwright() as pw,
        remote.session(timeout_s=120, proxy_url=proxy_url, profile_id=profile_id) as browser,
    ):
        print('browser', browser.id, 'through', browser.proxy)
        page = pw.chromium.connect_over_cdp(browser.connect_url).contexts[0].pages[0]
        exit_ = page.goto('https://ipinfo.io/json').json()
        print(f'exit: {exit_["ip"]} {exit_.get("city")}, {exit_.get("country")}, zone {exit_.get("timezone")}')
        page.goto('https://example.com')
        seen = page.evaluate(SEEN)
        print(f'page sees: zone {seen["zone"]}, languages {seen["languages"]}, WebRTC {seen["webrtc"] or "none"}')


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else None)
