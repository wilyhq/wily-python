# Remote browsers

`RemoteBrowsers` starts browsers on the wily server and hands their CDP endpoint to Playwright, Puppeteer or an
AI agent. It needs neither the desktop app nor a browser on this machine — only a **workspace key** with the
`browsers` scope (app.wily.bot → Settings → Workspace keys; the secret `wily_sk_…` is shown once). Remote browsers
are in beta and off by default: a workspace administrator turns them on.

```python
from playwright.sync_api import sync_playwright
from wily_client import RemoteBrowsers

with RemoteBrowsers() as remote:                        # the key from WILY_API_KEY, or RemoteBrowsers('wily_sk_…')
    with remote.session(timeout_s=300) as browser, sync_playwright() as pw:
        page = pw.chromium.connect_over_cdp(browser.connect_url).contexts[0].pages[0]
        page.goto('https://example.com')
        print(page.title())
    # the browser is closed here, by an exception too
```

`Wily` and `RemoteBrowsers` are separate: `Wily.connect()` finds the app on this machine, `RemoteBrowsers` talks to
api.wily.bot. A script may use both — for example, create a cloud profile with `Wily`, then wear it remotely.

## Operations

| call | what it does |
|---|---|
| `create(**fields)` | starts a browser and waits until it runs (`wait=False` returns it `pending`); its `connect_url` and `live_url` are set |
| `session(**fields)` | the same for a `with` block, closed on the way out |
| `get(id)` | one browser: `status`, `end_reason`, `expires_at`, `browser_ms`, … — without the URLs |
| `list(status=None)` | the workspace's browsers, newest first, every page; `status='live'` — pending, running and closing |
| `close(id, wait=False)` | ends it now (`released`); closing an ended one is fine. `wait=True` returns it ended |
| `close_all()` | closes every live browser of the workspace — the cleanup after a crashed script |
| `extend(id, timeout_s)` | `timeout_s` more seconds from now, within the workspace's ceiling for a browser's whole life |
| `reconnect(id)` | a new token: new `connect_url` and `live_url`; the old ones stop working and their client is cut off |
| `pages(id)` | open tabs `{id, url, title}`, as the server last saw them (a few seconds behind) |
| `navigations(id)` | every main-frame navigation, newest first, kept 14 days, without query strings |
| `usage()` | browsers live now and minutes this month, against the workspace's limits |

`create` takes the fields of `BrowserRequest`, checked before anything is sent:

| field | default | |
|---|---|---|
| `timeout_s` | 300 | 60 at least; the workspace's ceiling is 1800 unless an administrator changed it |
| `viewport` | `{'width': 1920, 'height': 1080}` | sides of 1…7680 px |
| `metadata` | `{}` | your own labels, up to 4 KB of JSON; shown in `list` and `get` |
| `profile_id` | — | a cloud profile of the workspace to wear: its fingerprint and newest cookies |
| `persist_profile` | `False` | with `profile_id`: at a regular end the cookies become the profile's newest state |
| `os` | `'windows11'` | without `profile_id`: the one-time persona's OS (`windows10`, `macos`, `linux`); `'none'` — the bare core |
| `proxy_url` | — | your own proxy: `socks5://user:pass@host:port`, `http://…` or `https://…`; not saved anywhere |
| `proxy_id` | — | a proxy saved in the workspace, instead of `proxy_url` |

Without `profile_id` every browser wears a **one-time persona**: a fresh fingerprint of `os` (screen, GPU, fonts,
user agent), its time zone, language and position from the address sites see, and nothing saved — its cookies go
with it, as with a quick profile of an antidetect browser. `browser.persona` says what it wears (`one_time`,
`profile`, `none`) and `browser.os` which OS. Keep state between runs only when you need it: a cloud profile with
`profile_id` and `persist_profile=True` (see `docs/examples/remote_profile.py`).

Without a proxy a remote browser goes out from the server's own address, a data centre one: many sites answer it
with a captcha. With `proxy_url` the login reaches the server's forwarder only, never the browser, and is wiped
when the browser ends. WebRTC's UDP goes through a SOCKS5 proxy (UDP ASSOCIATE) and is blocked over HTTP, so a
page never sees the server's address. A profile with its own proxy goes out through it; with `profile_id`, the
time zone, language and position follow the exit of whichever proxy the browser uses — so a profile set to take
its geo from the proxy matches the exit by itself. See `docs/examples/remote_proxy.py`.

## The life of a browser

`pending` (the server starts it, about a second) → `running` → `releasing` (closing, a few seconds) → `completed`,
`timed_out` or `failed`; `end_reason` says why: `released`, `timeout`, `idle`, `crashed`, `admin_stopped`, `limit`.

- It is charged by the minute from `running` to its end. Close it; do not leave it to `timeout_s`.
- Without a client for 60 s it ends as `idle`. Disconnecting and coming back sooner with the same `connect_url`
  finds its tabs as they were.
- One CDP client at a time. A second connection is refused (WebSocket close code `4409`); `4401` — the token is
  wrong, replaced or the browser is not running; `4410` — the browser has ended.
- In Playwright, `browser.close()` on a CDP connection only disconnects; in Puppeteer use `disconnect()`. The
  browser itself ends with `RemoteBrowsers.close(id)`.

## Profiles: stay signed in

A remote browser can wear a **cloud** profile of the workspace: it starts with the profile's fingerprint (OS,
screen, fonts, user agent) and its newest cookies. With `persist_profile=True` its cookies are written back at a
regular end (not after a crash) — the next remote browser, or the desktop app, starts signed in:

```python
browser = remote.create(profile_id=profile_id, persist_profile=True)
...                                            # sign in
remote.close(browser.id, wait=True)            # cookies are written at the end: wait before reusing the profile
```

While a browser wears a profile, the profile is held: opening it in the app or in another remote browser is a
`ConflictError` with `reason == 'profile_in_use'`. A local profile, or one with a proxy, is refused
(`UsageError`, `reason == 'browser_profile_unsupported'`).

## Watching: live view

`browser.live_url` is a page with the browser's screen that takes clicks and keys. Open it, or put it in an
`<iframe>` of any https page; watching does not take the CDP client's place, so a script keeps driving while a
person looks — or a person finishes a step a script should not. Both URLs carry the browser's token: treat them as
passwords. They stop working when the browser ends or after `reconnect`. They are hidden from `repr` of
`RemoteBrowser` and `Connection`.

## Files

A download the browser starts by itself stays on the server, in the browser's own directory, and is deleted with
it. Fetch a file through the page instead — `page.request.get(url)` sends the browser's cookies and returns the bytes
to your script ([remote_download.py](examples/remote_download.py)).

## Limits and errors

| | default | when reached |
|---|---|---|
| browsers at once | 2 | `LimitError`, `details['kind'] == 'browsers_concurrent'` — wait for one to close |
| new browsers per minute | 10 | `LimitError`, `kind == 'browser_rate'` |
| browser minutes a month | 1200 | `LimitError`, `kind == 'browser_minutes'`; running browsers are not cut off |
| one browser's life | 1800 s | `ConflictError`, `reason == 'browser_timeout_limit'`, `details['left_s']` |
| the server is full | — | `UnavailableError`, `reason == 'browser_capacity'` — retry in a minute |

Every server error keeps the server's own code in `reason` and its `details`; `DeniedError` with
`reason == 'browsers_not_enabled'` means the workspace has no access yet — ask its administrator.

The browser cannot reach private or loopback addresses or the wily server itself; some domains are blocked and fail
with `ERR_NAME_NOT_RESOLVED`. CDP methods that reach the machine rather than the page (closing or crashing the
browser, system info, tracing into a file) are refused.

## Examples

| script | Browserbase scenario it matches |
|---|---|
| [remote_quickstart.py](examples/remote_quickstart.py) | create a session, connect Playwright, screenshot and PDF |
| [remote_reconnect.py](examples/remote_reconnect.py) | keep-alive: disconnect and return, take over with a new token, extend |
| [remote_parallel.py](examples/remote_parallel.py) | concurrency: a pool within the workspace's limit, waiting out `LimitError` |
| [remote_profile.py](examples/remote_profile.py) | contexts: a persisted sign-in, plus the profile's fingerprint |
| [remote_live_view.py](examples/remote_live_view.py) | live view embedded in a page, a person in the loop |
| [remote_download.py](examples/remote_download.py) | downloads: a file through the page, with its cookies |
| [remote_inspect.py](examples/remote_inspect.py) | observability: live browsers, tabs, navigation log, usage, cleanup |
| [remote_agent.py](examples/remote_agent.py) | an AI agent (browser-use) in a remote browser |
