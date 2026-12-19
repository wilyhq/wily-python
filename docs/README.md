# wily-client documentation

Using the library:

Start with [the agent guide](agents.md) when automating a task: read-only preflight, method selection,
permissions, browser ownership and recovery.

1. [Install](install.md) — the library, and the app it talks to.
2. [Connecting](connecting.md) — how `Wily.connect()` finds the app on macOS, Windows and Linux.
3. [Proxies](proxies.md) — `wily.proxies`.
4. [Profiles](profiles.md) — `wily.profiles`: folders, safe updates, launching, Playwright.
5. [Remote browsers](remote-browsers.md) — `RemoteBrowsers`: browsers on the wily server, with a workspace key.
6. [Errors](errors.md) — one class per error code, and what each asks of you.
7. [Examples](examples/README.md) — scripts to copy; each runs with `uv run docs/examples/<script>.py`, see [how](examples/README.md):

   | script | shows |
   |---|---|
   | [quickstart.py](examples/quickstart.py) | is the app running, who is signed in |
   | [sign_in.py](examples/sign_in.py) | device-code sign-in for a headless box or an agent |
   | [proxies.py](examples/proxies.py) | create, check, change, list, delete, import |
   | [profiles.py](examples/profiles.py) | folders, create with a proxy, update with ETag, clone, trash |
   | [launch_playwright.py](examples/launch_playwright.py) | launch a profile, drive it with Playwright over CDP, stop it |
   | [attach_running.py](examples/attach_running.py) | a profile already running: its CDP endpoint and proxy, Playwright, stop |
   | [launch_playwright_short.py](examples/launch_playwright_short.py) | the same in one `with wily.profiles.running(...)` block |
   | [remote_quickstart.py](examples/remote_quickstart.py) and seven more `remote_*.py` | browsers on the wily server: see [remote browsers](remote-browsers.md#examples) |

Working on the library:

- [Development](development.md) — every gate through `make`, on all three OSes; CI; releasing.
- [Architecture](architecture/OVERVIEW.md) — contexts, layers, ports and adapters, and the checks that hold them.
