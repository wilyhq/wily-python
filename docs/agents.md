# Agent guide: using the Python SDK

For agents automating Wily, not modifying the library. Contributors must first read
[AGENTS.md](../AGENTS.md) → [CLAUDE.md](../CLAUDE.md), then
[development](development.md) and [architecture](architecture/OVERVIEW.md).

## Scope and preflight

Python 3.11+. The SDK connects to an **already running** Wily desktop app or `wily serve`.
It does not install/start the app, install a browser core, or bypass account sign-in.
Proxies and profiles belong to the signed-in workspace; their mutations affect real data.
See [installation](install.md) and [connecting](connecting.md).

Run the read-only example first:

```sh
uv run docs/examples/quickstart.py
```

In an existing environment with the SDK installed:

```python
from wily_client import Wily

with Wily.connect() as wily:
    health = wily.app.health()
    status = wily.app.auth_status()
    print(health.app, health.version, status.signed_in)
```

This sequence verifies discovery, reachability and local sign-in state without creating records or
launching a browser. Use `whoami()` only when you need to verify the account; do not put personal
account information into public logs.

If unavailable, ask the operator to start Wily; do not start a competing app instance automatically.
If signed out, ask for authorization before starting device login. The person must confirm the code:
`login_device()` → show its verification link/code → `wait_signed_in(timeout=code.expires_in)`.
The app polls the authorization server; the SDK polls local status. Never call `logout()` as a probe.

## Choose the operation

All methods below are under a connected `wily`. Full signatures and validation rules remain in
the linked guides; do not invent routes or fields.

| Task | Method | Guide / runnable example |
|---|---|---|
| Verify connection and account | `app.health()`, `app.auth_status()`, `app.whoami()` | [quickstart.py](examples/quickstart.py) |
| Authorize this machine | `app.login_device()`, `app.wait_signed_in()` | [sign_in.py](examples/sign_in.py) |
| Read the app's API contract | `app.openapi()` | [connecting](connecting.md) |
| Locate an existing proxy | `proxies.list()`, `get(id)`, `find(exact_name)` | [proxies](proxies.md) |
| Check a provider before saving | `proxies.check_draft(draft)` | [proxies.py](examples/proxies.py) |
| Create/change/delete a proxy | `proxies.create()`, `update()`, `delete()` | [proxies.py](examples/proxies.py) |
| Parse a pasted proxy list without saving | `proxies.import_text(text)` | [proxies](proxies.md) |
| Locate an existing profile | `profiles.list(...)`, `get(id)`, `find(exact_name)` | [profiles](profiles.md) |
| Safely change a profile | `current = profiles.get(id)` → `profiles.update(current, ...)` | [profiles.py](examples/profiles.py) |
| Clone, trash or restore | `profiles.clone(id)`, `delete(id)`, `restore(id)` | [profiles](profiles.md) |
| Manage folders | `profiles.folders()`, `create_folder()`, `delete_folder()` | [profiles.py](examples/profiles.py) |
| Launch and own a browser lifetime | `with profiles.running(id) as devtools:` | [launch_playwright_short.py](examples/launch_playwright_short.py) |
| Launch/CDP/stop explicitly | `profiles.launch()`, `devtools()`, `stop()` | [launch_playwright.py](examples/launch_playwright.py) |
| Attach without launching | `profiles.attach(id)` | [attach_running.py](examples/attach_running.py) |
| Get a profile's server-resolved proxy | `profiles.proxy(id)` | [profiles](profiles.md#the-profiles-proxy-from-python) |

`find` requires exactly one exact-name match; it raises `NotFoundError` for both zero and multiple
matches. Inspect `list()` and ask which id to use when ambiguous. Never select the first row.
A failed `find` alone is not proof that no matching object exists.

## Permissions and safe defaults

- Search before creating a record. Only create when the user's task calls for it; do not silently
  reuse or modify a merely similar record.
- Keep imports in their default `dry_run=True`. Saving with `dry_run=False` requires authorization
  for that write, not just for parsing.
- An explicit user request can authorize a mutation. If its object, workspace, scope or destructive
  effect is unclear, stop and ask. Do not delete/trash/restore/clone records or change folders as
  incidental cleanup. Delete/trash is still a mutation even when reversible.
- `check`/`check_draft` can contact the provider/server; they are not offline validation.
  Constructing a pydantic DTO validates locally without a request.
- `proxies.py` and `profiles.py` mutate real account data. Never use them as smoke tests.
  Library tests use a fake app; see [development](development.md#tests).

## Browser ownership and cleanup

- `running(id)` launches a browser and attempts to stop it on exit, including when work raises.
  Use it only when the task authorizes a launch and you own that lifetime.
- `attach(id)` discovers a browser already running **on this machine**. It does not launch one.
  Do not stop it unless the user authorized that; the attach example leaves it running unless
  `--stop` is passed.
- Closing `Wily` only closes the SDK's HTTP client. It does not stop browsers.
- Playwright's `browser.close()` on a CDP connection disconnects Playwright; it is not Wily's stop.
  `profiles.stop()` sends CDP `Browser.close` and waits for the app's stopped state.
- Connect Playwright with `connect_over_cdp(devtools.http_url)` to Wily's existing browser and
  context; do not call Playwright's `launch()`. Open a new tab instead of taking the first
  existing browser/UI tab. No `playwright install` is needed for Wily's browser.

If cleanup fails, report it and re-read profile state; do not declare a browser stopped or kill
unrelated OS processes to force that outcome.

### Remote browsers

`RemoteBrowsers` needs a workspace key (`WILY_API_KEY`), not the app. Every browser it starts takes one of the
workspace's few places and is charged by the minute until it ends, so: use `session(...)` or close in `finally`;
check `usage()` before starting several; never start browsers merely to test the key (`usage()` does that). A
browser in `list('live')` that this script did not start belongs to a colleague — do not close it, and do not run
`close_all()` unless the person asked for a cleanup. `connect_url` and `live_url` carry a token: never log them.

## Secrets and contract details

- Never log discovery tokens, proxy passwords, credential-bearing URLs or complete request DTOs.
  `Proxy.password` and `ProfileProxy.upstream` are hidden from `repr`, **not** from arbitrary
  serialization. Do not log `model_dump()` or `to_body()` wholesale.
- For a safe proxy address, use `proxy.url(with_credentials=False)`. `{session}` credentials are
  templates; use `profiles.proxy(profile_id).upstream` for the server-filled provider URL.
  Treat that URL as a password. Reads of the profile's upstream credentials are journaled by the
  server; do not request them unless the task needs them.
- Public Python names and wire fields use `snake_case`. Timeouts/poll intervals are in **seconds**
  (the TypeScript counterpart uses milliseconds). Responses use datetime/Path values where modeled.
- DTOs reject unknown request fields and validate before I/O; response models ignore unknown fields.
  Omitted update fields stay unchanged; explicitly supplied `None` is sent as JSON null.
- Passing the freshly read `Profile` to `update` sends its ETag. Passing an id alone is unconditional:
  do not use that to bypass a concurrency conflict.

## Error recovery and retries

See [errors](errors.md) for every class and code.

| Failure | Next action |
|---|---|
| `pydantic.ValidationError` | Fix input/schema mismatch; do not retry the same invalid request |
| `UnavailableError` | Check app/discovery; a timed-out write may already have succeeded |
| `AuthRequiredError` / `LeaseRequiredError` | Ask for authorized sign-in / restore online access; do not loop login |
| `DeniedError` | Stop the authorization flow; do not retry it without the person's decision |
| `NotFoundError` | Check id/name/ambiguity; do not automatically create a replacement |
| `ConflictError` | Re-read state; for ETag conflicts merge the requested change, never blindly overwrite |
| `UnsupportedError` | Explain the missing feature/app update; do not invent an alternative endpoint |
| `NetworkError` | Consider a bounded retry for reads; reconcile uncertain writes first |

Do not blindly repeat create, clone, import-save or launch after a timeout/disconnect: the app may have
completed the operation. Read back the known id/state or search for the result first. If you cannot
determine the outcome unambiguously, ask the user instead of risking duplicate records or browsers.
Do not promise that transport failures mean a write was rolled back.
