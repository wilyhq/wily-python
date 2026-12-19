# CLAUDE.md

Rules for agents and people working on `wily-client`, the public Python library for the wily desktop app.
This repository is **public**: nothing private goes into code, docs, commits or issues — no internal hosts,
GitLab paths, customer names or tokens.

## Where things are

- `docs/agents.md` — the operating guide for agents **using** the SDK. Read it before touching a real account
  or a browser; repository tests do not require either.
- `docs/` — the user guides and `docs/examples/`; `docs/development.md` — the gates; `docs/architecture/OVERVIEW.md`
  — where code goes. **Read OVERVIEW before adding a module**: the layer decides where it lives.
- `src/wily_client/` — contexts `app_context`, `proxy_context`, `profile_context`, `remote_browser_context`, shared
  kernel `common`; composition roots `client.py` (`Wily`, the app) and `remote_browsers.py` (`RemoteBrowsers`, the
  server).
- `tests/fake_app.py` — the fake app every test talks to through a real door; `tests/fake_server.py` — the fake
  wily server for `RemoteBrowsers`, over real HTTP. `make test-real-server` runs one browser on the real server and
  spends its minutes: only with a key meant for it.

## Gates

`make check` before every push; CI repeats it on Linux, macOS and Windows. No `# noqa`/`# ty: ignore` without the
reason on the same line. A new public name goes into `wily_client/__init__.py` and `__all__`.

## Three operating systems

Business operations cannot exist only in the desktop UI: when a profile action needs UI to be
tested, expose and test it through the local API, this client, the TypeScript client and `wily` CLI.
Use isolated fixtures, not a person's profiles. GUI tests remain necessary for clicks and layout.

Everything must work on macOS, Windows and Linux. Before using a path, a socket, a process call or a shell command,
ask what it does on the other two. Windows code is guarded with `if sys.platform == 'win32'` (`make typecheck` checks the
branches of all three OSes from any machine). Makefile recipes stay POSIX shell, run from Git Bash on Windows.

Consistency between the OSes is held by the suite, not by review: a test that talks to the app takes the `wily`
fixture, which runs it over every door of the OS (Unix socket or named pipe, and TCP); `test_real_app.py` does the same
against a real `wily serve`. A change about a door — naming, reading, timeouts — comes with a test that runs on each.

## Validation is pydantic's

Rules on values a script sends live on the DTO as pydantic constraints and validators — not in applications, not
in adapters. A rule copied from the app (launch switches) names its source.

## Docs move with the code

A change to the public API changes, in the same commit: the guide in `docs/`, the example, and the matching page of
https://wily.bot/docs/libraries/python/ (kept in the wily site's sources).
