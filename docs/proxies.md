# Proxies — `wily.proxies`

## Exit OS surveys

`concurrency=1` sets the probe pool size (1–32). Increase it for faster sampling;
each slot opens a fresh connection per probe and waits one second before its next probe.
Provider URL requires `concurrency=1`. Reports retain this setting; N remains the total
attempt budget, not N per slot. Cancellation stops pool refills and retains partial counts.

`survey_start(ProxySurveyRequest(...))` starts bounded sampling through the proxy from
the running app. Approve provider traffic first. Supply exactly one `proxy_id` or `draft`,
`method='fixed'|'session_id'|'provider_url'`, and `sample_count` (default 100, 1–10,000).
Session mode needs exactly one explicit `{session}` marker. Provider URL requires a saved
isolated proxy, one closed associated profile and `confirmed=True`. Reuse `request_id`
when retrying a launch; never blindly repeat a provider operation with an unknown outcome.

`surveys()`, `survey_get(run_id)`, `survey_cancel(run_id)` and
`survey_export(run_id, 'json'|'csv')` return the app's JSON envelopes. The last ten reports
are local. Cancellation keeps a partial result. Reports contain no credentials or IPs.
Percentages use responses including Unknown, excluding connection failures. Linux/Android
and Apple stay ambiguous; an IP is not a physical device and may expose a gateway signature.
Saved proxy settings and profile OS are not changed.

Proxies belong to the account's workspace: the app keeps them on api.wily.bot, so a proxy made here shows in the app,
in the web console and on every device signed in to the same account.

| call | does |
|---|---|
| `list()` | every proxy of the workspace → `list[Proxy]` |
| `get(id)` / `find(name)` | one proxy, by id or by its exact name |
| `create(draft)` / `create(**fields)` | a new proxy → `Proxy` |
| `update(id, **fields)` | change only the fields given → `Proxy` |
| `delete(id)` | delete it |
| `check(id)` | check a saved proxy from the server → `ProxyCheck` (exit IP, country, latency) |
| `check_draft(draft)` | the same before saving |
| `check_local(id)` / `check_draft_local(draft)` | probe from this machine, return `{'report': journal}` |
| `import_text(text, dry_run=True)` | a pasted list, one per line; dry run by default |
| `session(id, request)` / `session(id, **fields)` | low-level reserve/accept/cancel/rotate lifecycle; prefer profile preparation |

`SessionControl` configures `method` (`none`, `session_id`, `provider_url`), URL
`scope` (`profile`, `shared`, `unknown`), and `cooldown_seconds`. Credential templates
use the explicit `{session}` marker. `NetworkPolicy` belongs to the profile, not
the proxy: OS matching and connection recovery are independent.

`profiles.prepare_network(id)` checks a closed profile without starting its browser.
`force=True` requests a new session and requires `confirmed=True`; set confirmation
only after the person approves a possible IP change. A provider URL may affect
other clients outside Wily. Shared/unknown URLs never rotate automatically.
`profiles.cancel_network(id)` stops further preparation, but a provider request
already sent may finish. Never automatically replay pending/unknown control requests.
For low-level operations, reuse `operation_id` for the same operation's retries and
never log returned session IDs or credentials.

```python
from wily_client import ProxyDraft, ProxyProtocol, Wily

with Wily.connect() as wily:
    proxy = wily.proxies.create(ProxyDraft(
        name='de-1', protocol=ProxyProtocol.SOCKS5, host='gate.example.net', port=1080,
        username='customer-{session}', password='secret', country='de',
    ))
    check = wily.proxies.check(proxy.id)
    print(check.ok, check.exit_ip, check.exit_country)
```

## Validation

`ProxyDraft` and `ProxyChanges` are pydantic models, and `create(**fields)` builds one. Everything is checked
before the call leaves the script, and a bad value raises `pydantic.ValidationError` naming the field:

| field | rule |
|---|---|
| `name` | 1–200 characters, trimmed |
| `protocol` | `http`, `https`, `socks5` |
| `host` | no spaces, `/`, `:` or `@` |
| `port` | 1–65535 |
| `country` | two letters, upper-cased for you (`de` → `DE`) |
| `kind` | `residential`, `mobile`, `datacenter`, `isp`, `unknown` |
| `rotate_url` | an http(s) URL |
| anything else | refused: a typo in a field name is an error, not a silently ignored key |

`update` sends only the fields you pass: `update(id, notes='x')` changes the notes and nothing else.

The server check and local check are different network paths. Local checks return the complete
diagnostic report (`summary`, `events`, `check_id`), or `report: None` when a draft cannot be parsed.
The report may contain connection details: save or share it only deliberately.

## The `Proxy` object

`id`, `name`, `protocol`, `host`, `port`, `username`, `password`, `kind`, `country`, `notes`, `last_check`,
`profiles_count`, `has_rotate_url`, `usage_30d_bytes`, `created_at`, `updated_at`, and:

- `alive` — the last check's verdict, `None` if it was never checked;
- `url()` — `socks5://user:pass@host:port` with the login escaped, for httpx, requests or Playwright;
  `url(with_credentials=False)` for a log line. A login or password with `{session}` is a template the server
  fills per profile, so `url()` raises `ValueError` on it: connecting with the template as is lands on a session no
  profile uses. Take the filled address of a profile from `wily.profiles.proxy(profile_id).upstream`
  ([profiles.md](profiles.md#the-profiles-proxy-from-python)).

`password` is plaintext, as the account stores it (vendors put the country and the session in it). It is hidden from
`repr(proxy)`; do not log `proxy.model_dump()` whole.

Fields the app adds later are ignored rather than refused, so a newer app does not break an older script.

### Local diagnostic timing

`check_local(id)` and `check_draft_local(...)` still return the original dictionary
with a nullable `report`. For opt-in typed access, use
`DiagnosticReport.model_validate(result['report'])` after checking it is not `None`.
The report's optional `timing` uses monotonic microseconds observed on this computer,
not server timings. Each attempt has its own phases; overlapping intervals must not
be summed. A null offset/duration means unavailable, not zero. Older journals have
no timing. Country/city in `summary` belong to this echo result, not configured geo;
server `ProxyCheck` also exposes nullable `exit_city`.
