# Profiles — `wily.profiles`

A profile is one browser identity: its OS, proxy, time zone, language, WebRTC mode, cookies. Profiles belong to the
account; launching one starts a real browser on **this** machine.

| call | does |
|---|---|
| `list(q=…, folder_id=…, tag=…, proxy_id=…, trash=…)` | profiles, filtered → `list[Profile]` |
| `get(id)` / `find(name)` | one profile; `get` also carries its `etag` |
| `create(**fields)` | a new **local** profile by default; `local=False` explicitly chooses cloud |
| `update(profile_or_id, **fields)` | change only the fields given |
| `delete(id)` / `restore(id)` | to the trash and back |
| `clone(id, cookies=False)` | a copy; `cookies=True` carries saved state |
| `batch(body)` / `defaults()` / `set_defaults(**fields)` | bulk creation and new-profile defaults |
| `stop_by_id(id)` | ask the app to stop a local run (without CDP) |
| `prepare_network(id, confirmed=False, force=False)` | check the closed profile's exit and select a candidate under its network policy |
| `network_status(id)` / `cancel_network(id)` | inspect or cancel preparation on this device |
| `launch(id)` | start its browser here → `Launch` |
| `devtools(launch)` | wait for the browser's CDP endpoint → `DevTools` |
| `stop(launch)` | close the browser and wait until the app has stopped the profile |
| `running(id)` | context manager: launch, yield `DevTools`, stop — even if the block raised |
| `attach(id)` | a profile already running here (from the app's window or another script) → `RunningBrowser`: CDP, proxy, pid |
| `proxy(id)` | its proxy as the app connects to it → `ProfileProxy`: the forwarder the browser uses, and the provider address with `{session}` filled |
| `folders()` / `create_folder(name)` / `rename_folder(id, name)` / `delete_folder(id)` | folders |
| `cookies(id, values=False)` / `export_cookies(id)` | cookie metadata or values (value reads are audited) |
| `import_cookies(id, cookies, replace=False)` / `delete_cookies(id, keys)` / `clear_cookies(id)` | change saved cookies |
| `snapshots(id)` / `restore_snapshot(id, snapshot_id)` / `state_access(id, page=1, limit=20)` | saved state and access journal |
| `import_text(csv, dry_run=True)` / `bulk(action, ids, **fields)` | CSV preview/import and mass changes |

## Create

```python
from wily_client import ProfileOs, WebrtcMode, Wily

with Wily.connect() as wily:
    proxy = wily.proxies.find('de-1')
    profile = wily.profiles.create(
        name='shop-de-1', os=ProfileOs.WINDOWS11, proxy_id=proxy.id, webrtc=WebrtcMode.PROXY,
        tags=['shop'], start_url='https://wily.bot/', launch_args=['--start-maximized'],
    )
```

Checked by pydantic before sending (`ProfileDraft`, `ProfileChanges`):

| field | rule |
|---|---|
| `os` | `macos`, `windows11`, `windows10`, `linux` |
| `webrtc` | `proxy` (WebRTC shows the proxy's exit), `off`, `real` |
| `proxy_id`, `folder_id` | a UUID |
| `start_url` | http:// or https:// only |
| `timezone` | an IANA name, `Europe/Berlin` |
| `locale` | `de`, `de-DE` |
| `languages` | ordered 1–10 BCP 47 tags (`['de-DE', 'en-US']`); `None` resets to automatic |
| `core` | installed/catalog core id; only changes the profile's selected browser core |
| `local` | `True`: state on this device; `False`: cloud state (subject to quota) |
| `launch_args` | at most 50 switches like `--start-maximized`, each ≤ 200 characters; switches wily sets itself or that open the browser to others (`--remote-debugging-*`, `--proxy-*`, `--user-data-dir`, `--headless`, `--user-agent`, `--lang`, …) are refused |
| `bookmarks` | at most 500 `{url, title, folder}` |
| unknown field | refused |

## Change without losing someone else's change

A profile can be edited from several devices. Pass the `Profile` you read to `update`, and the app refuses the write
(`ConflictError`) if the profile changed since:

```python
current = wily.profiles.get(profile_id)
try:
    wily.profiles.update(current, notes='warmed up')
except ConflictError:
    ...  # read it again, merge, retry
```

`update(profile_id, …)` with a bare id writes unconditionally.

## Browser core and storage

```python
current = wily.profiles.get(profile_id)
updated = wily.profiles.update(current, core='wily-159-0045-mac-arm64')
assert updated.core == 'wily-159-0045-mac-arm64'
# Only after explicitly accepting permanent deletion of cloud snapshots:
local = wily.profiles.update(updated, local=True)
assert local.local is True
```

`local=True` on an existing cloud profile permanently deletes its server snapshots, cookies and
site state; it does not transfer them to the device. `local=False` checks cloud profile quota.
Read a fresh profile and pass its ETag on every change; test on a synthetic profile, never a
person's active profile.

## State and mass changes

`cookies(id)` returns names and domains; `cookies(id, values=True)` and `export_cookies(id)`
return values and are audited. `import_cookies(id, cookies, replace=True)` replaces the entire
set; without `replace` it merges. `delete_cookies` takes `[{"name": ..., "domain": ..., "path": "/"}]`;
`clear_cookies` deletes all cookies. `snapshots(id)` lists saved states; `restore_snapshot`
makes an earlier state current. `state_access(id)` shows who read the state. All responses are
the API's JSON dictionaries; inspect them before applying any destructive change.

`import_text(csv)` only previews by default; use `dry_run=False` to create. `bulk` accepts
`move` (`folder_id`), `add_tags`/`remove_tags` (`tags`), `set_proxy` (`proxy_id`), `trash`,
or `restore`, with a list of IDs. Test on synthetic profiles first.

## Launch, drive with Playwright, stop

Three steps — a browser window opens on this machine, Playwright drives it over CDP, the profile stops:

```python
launch = wily.profiles.launch(profile.id)   # 1. the app starts the browser through the profile's proxy
try:
    devtools = wily.profiles.devtools(launch)   # 2. its CDP endpoint, once the browser has opened it
    with sync_playwright() as pw:
        browser = pw.chromium.connect_over_cdp(devtools.http_url)
        page = browser.contexts[0].new_page()   # the profile's own context: its cookies and proxy
        page.goto('https://wily.bot/')
finally:
    wily.profiles.stop(launch)                  # 3. close the browser, wait until the profile is stopped
```

Or in one block, stopping on the way out whatever happens inside:

```python
with wily.profiles.running(profile.id) as devtools, sync_playwright() as pw:
    page = pw.chromium.connect_over_cdp(devtools.http_url).contexts[0].new_page()
    page.goto('https://wily.bot/')
```

**Stopping.** The local API also provides `POST /v1/profiles/{id}/stop` (and the CLI accepts an id).
The SDK's existing `stop(launch)` does what closing the window does: it sends the browser
CDP `Browser.close`, Chromium writes its cookies and exits, and the app saves the profile's state and releases its
session; `stop` returns once the app reports the profile stopped. Playwright's own `browser.close()` is **not** a
stop: on a browser it did not start, it only disconnects, and the window stays open.

## A profile that is already running

`attach(id)` finds a profile's browser running on this machine, whoever started it — the app's window, another
script — and returns `RunningBrowser`:

| field | what |
|---|---|
| `devtools` | the CDP endpoint (`http_url` for Playwright, `ws_url`) |
| `proxy_server` | what the browser connects through: the proxy (`http://host:port`, `socks5://…`) or, for a proxy with a login, the app's local forwarder `http://127.0.0.1:<port>` — usable from this machine without the password, with the same exit as the browser |
| `pid` | the browser's main process |
| `user_data_dir` | the profile's browser data, `<data dir>/profiles/<id>` |

```python
running = wily.profiles.attach(profile.id)      # ConflictError if it does not run on this machine
browser = pw.chromium.connect_over_cdp(running.devtools.http_url)
httpx.get('https://api.ipify.org', proxy=running.proxy_server)   # the same exit IP as the browser
wily.profiles.stop(running)                      # optional: stop it
```


How attachment is found: the CDP port from `DevToolsActivePort` in the profile's
data directory, confirmed by an answer on that port (the file outlives the browser); the proxy from the
`--proxy-server` switch of the browser process that has the profile's `--user-data-dir` (`psutil`, all three OSes).
Checked against `wily serve` 0.1.6 on macOS with a proxy that has a login (24.11.2026). Script:
[examples/attach_running.py](examples/attach_running.py).

### The profile's proxy, from Python

`wily.profiles.proxy(profile_id)` — the profile's proxy as the app connects to it, or `None` without one. Two ways to
leave through the same exit as the profile's browser:

| field | what it is |
|---|---|
| `proxy_server` | what the running browser goes through: for a proxy with a login, the app's local forwarder `http://127.0.0.1:<port>` — no password needed; `None` while the profile does not run in this app |
| `upstream` | the provider's address with this profile's login and password, `{session}` already filled by the server — the same sticky session as the browser, running or not. It carries the password: hidden from `repr`, never log it |
| `running`, `proxy_id`, `name` | whether it runs in this app, and which proxy |

```python
proxy = wily.profiles.proxy(profile.id)
httpx.get('https://api.ipify.org', proxy=proxy.proxy_server)   # through the app, while the browser runs
httpx.get('https://api.ipify.org', proxy=proxy.upstream)       # straight to the provider, same exit
```

Measured on 24.11.2026 with a SOAX proxy whose login has `{session}`: the forwarder, `upstream` and the browser's own
page all left from one IP; `upstream` was the same before the launch and during it. Each read of `upstream` for a
stopped profile is a read of the proxy's login, which the server journals. Needs a wily app newer than 0.1.6
(`GET /v1/profiles/{id}/proxy`); an older one raises `UnsupportedError`. `Proxy.url()` refuses a `{session}` template
for this reason ([proxies.md](proxies.md#validation)).

**What a page can see.** Driving a browser over CDP is visible to a page unless the core hides it, and wily.bot
checks exactly this (measured on wily.bot, 24.11.2026):

| core | what a page sees |
|---|---|
| stock Chromium / Chrome for Testing (`cft-…`) | `navigator.webdriver` is `true` — the app starts the browser with `--remote-debugging-port=0`, which stock Chromium treats as ChromeDriver mode; Playwright's `Runtime.enable` shows in the window and in workers; verdict «automated» |
| wily's Chromium (`chromium-159`) | none of the above: connecting, `goto` and `evaluate` leave no automation finding |

Input still shows on every core today: a CDP click into a cross-site frame and Playwright's scroll-into-view are
told apart from a hand (medium findings; being closed in wily's core). Use the stock core for tests, wily's core for
work, and check with `launch.warnings` which one actually started — a profile whose core is not installed runs on
another one.

- Connect with `connect_over_cdp`, not Playwright's own `launch`: that one adds its own switches and is detectable.
- Open your own tab (`context.new_page()`) rather than `context.pages[0]`: Chromium 159 lists browser-UI targets
  (`chrome://omnibox-popup…`) among the pages.

`launch` needs a signed-in app and an installed browser core for this OS (`wily cores install <id>`); otherwise it
raises `ConflictError` naming what is missing. A profile running on another device raises `ConflictError`
(`profile_in_use`). `launch.warnings` lists what the app adjusted. Closing the browser window ends the profile's
session; the app saves its cookies.

`Launch`: `profile_id`, `core`, `pid`, `executable`, `user_data_dir`, `session_id`, `proxy_server` (newer than 0.1.6), `warnings`.
`DevTools`: `port`, `http_url` (Playwright `connect_over_cdp`, Puppeteer `browserURL`), `ws_url`.

Full scripts: [examples/launch_playwright.py](examples/launch_playwright.py) (the three steps) and
[examples/launch_playwright_short.py](examples/launch_playwright_short.py) (`running`). Both were run against
`wily serve` 0.1.6 on macOS with a signed-in account (24.11.2026).
