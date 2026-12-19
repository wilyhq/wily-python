# Errors

Every error the app returns is `{"error": {"code", "exit_code", "message"}}` — the same contract as
`wily … --json` — and the library raises the class for its code. All of them derive from `WilyError`, which has
`code`, `exit_code`, `message` and the HTTP `status`.

| class | code | exit | what to do |
|---|---|---|---|
| `UsageError` | `usage` | 2 | fix the call |
| `AuthRequiredError` | `auth_required` | 3 | sign in: `wily login`, or `wily.app.login_device()` |
| `NetworkError` | `network` | 4 | the app cannot reach api.wily.bot; try later |
| `NotFoundError` | `not_found` | 5 | no such object (or an older app without this route) |
| `ConflictError` | `conflict` | 6 | wrong state: already running, in the trash, changed elsewhere, no core installed |
| `DeniedError` | `denied` | 7 | sign-in refused, cancelled or expired: start again; do not retry in a loop |
| `UnsupportedError` | `unsupported` | 8 | the app or server lacks the feature: update the app |
| `UnavailableError` | `unavailable` | 9 | the app is not running or does not answer: start it, or `wily serve` |
| `LeaseRequiredError` | `lease_required` | 10 | the device's access lease expired: go online, or sign in with a device code |
| `LimitError` | `limit` | 1 | a workspace limit of the wily server (HTTP 429): `details` has `kind`, `used`, `limit`, `hint` |
| `WilyError` | `failure` | 1 | anything else; read `message` |

`RemoteBrowsers` talks to the wily server, not the app: its errors map by HTTP status to the same classes
(401 `AuthRequiredError` — the key is wrong or expired, 403 `DeniedError`, 404 `NotFoundError`, 409 `ConflictError`,
422 `UsageError`, 429 `LimitError`, 503 `UnavailableError`, unreachable `NetworkError`). The server's own code is in
`reason` (`browsers_not_enabled`, `profile_in_use`, `browser_capacity`, …) and its extra fields in `details`;
both are empty for errors of the app. See [remote browsers](remote-browsers.md#limits-and-errors).

Values a script passes are checked before sending, so a wrong port or protocol raises
`pydantic.ValidationError`, not one of the above.

```python
from wily_client import AuthRequiredError, UnavailableError, Wily

try:
    with Wily.connect() as wily:
        proxies = wily.proxies.list()
except UnavailableError:
    print('start the wily app first')
except AuthRequiredError:
    print('sign in first: wily login')
```

## Starting Desktop and installing a core

If Desktop is stopped, `UnavailableError` explains how to start it on this OS: open Wily with `open -a wily` on macOS, open Wily from Start on Windows, or keep `wily serve` running in a separate terminal on Linux if the CLI is installed.

If profile launch reports no installed core, open **Browser cores → Download** in Desktop. From the CLI, run `wily --local cores list`, then `wily --local cores install <id>` with a compatible ID from the list. Wait for installation before launching again. This remains a `ConflictError`.
