from __future__ import annotations

import time
from contextlib import contextmanager, suppress
from typing import TYPE_CHECKING, Any

from wily_client.common.domains.errors import ConflictError, NotFoundError, UnavailableError
from wily_client.profile_context.domains.dto.profile import ProfileChanges, ProfileDraft, ProfileFilter
from wily_client.profile_context.domains.value_objects.profile import RunningBrowser

PROXY_SWITCH = '--proxy-server='

if TYPE_CHECKING:
    import builtins
    from collections.abc import Iterator

    from wily_client.profile_context.applications.gateway import BrowserGateway, DevToolsGateway, ProcessGateway, ProfileGateway
    from wily_client.profile_context.domains.entities.profile import Folder, Profile
    from wily_client.profile_context.domains.value_objects.profile import DevTools, Launch, ProfileProxy


class ProfileApplication:
    """`wily.profiles`: browser profiles — list, create, change, trash, and launch on this machine."""

    def __init__(
        self, gateway: ProfileGateway, devtools: DevToolsGateway, browser: BrowserGateway, processes: ProcessGateway
    ) -> None:
        self._gateway = gateway
        self._devtools = devtools
        self._browser = browser
        self._processes = processes

    def list(self, profile_filter: ProfileFilter | None = None, **fields: Any) -> builtins.list[Profile]:
        return self._gateway.list(profile_filter or ProfileFilter(**fields))

    def get(self, profile_id: str) -> Profile:
        return self._gateway.get(profile_id)

    def find(self, name: str) -> Profile:
        """The one profile with this exact name (outside the trash)."""
        found = [p for p in self._gateway.list(ProfileFilter(q=name)) if p.name == name]
        if len(found) != 1:
            raise NotFoundError(f'{len(found)} profiles are named {name!r}')
        return found[0]

    def create(self, draft: ProfileDraft | None = None, **fields: Any) -> Profile:
        return self._gateway.create(draft or ProfileDraft(**fields))

    def update(self, profile: Profile | str, changes: ProfileChanges | None = None, **fields: Any) -> Profile:
        """Pass the `Profile` from `get` to refuse a change made elsewhere since (`If-Match`), or just its id."""
        if isinstance(profile, str):
            profile_id, etag = profile, None
        else:
            profile_id, etag = profile.id, profile.etag
        return self._gateway.update(profile_id, changes or ProfileChanges(**fields), etag)

    def delete(self, profile_id: str) -> None:
        """Moves the profile to the trash; `restore` brings it back."""
        self._gateway.delete(profile_id)

    def restore(self, profile_id: str) -> Profile:
        return self._gateway.restore(profile_id)

    def clone(self, profile_id: str, *, cookies: bool = False) -> Profile:
        return self._gateway.clone(profile_id, cookies)

    def batch(self, body: dict[str, Any]) -> dict[str, Any]:
        return self._gateway.batch(body)

    def defaults(self) -> dict[str, Any]:
        return self._gateway.defaults()

    def set_defaults(self, **fields: Any) -> dict[str, Any]:
        return self._gateway.set_defaults(fields)

    def stop_by_id(self, profile_id: str) -> dict[str, Any]:
        """Ask the app to stop this local run even when CDP is unavailable."""
        return self._gateway.stop_by_id(profile_id)

    def launch(self, profile_id: str) -> Launch:
        """Starts the profile's browser here, through its proxy. Needs an installed core and a sign-in."""
        return self._gateway.launch(profile_id)

    def proxy(self, profile_id: str) -> ProfileProxy | None:
        """The profile's proxy as the app connects to it, or `None` without one: `proxy_server` — what its running
        browser goes through; `upstream` — the provider's address with this profile's login, `{session}` filled, so a
        direct connection gets the browser's exit. The server journals each read of the login."""
        return self._gateway.proxy(profile_id)

    def prepare_network(self, profile_id: str, *, confirmed: bool = False, force: bool = False) -> dict[str, Any]:
        """Check a closed profile's exit. Confirm only after the person approves a possible IP change.

        `force=True` requests a new session even when healthy. A provider URL may affect a shared exit.
        """
        return self._gateway.prepare_network(profile_id, confirmed, force)

    def network_status(self, profile_id: str) -> dict[str, Any]:
        return self._gateway.network_status(profile_id)

    def cancel_network(self, profile_id: str) -> dict[str, Any]:
        """Stop preparation; an already sent provider control request may still finish."""
        return self._gateway.cancel_network(profile_id)

    def devtools(self, launch: Launch, timeout: float = 30.0, interval: float = 0.2) -> DevTools:
        """The CDP endpoint of a launched browser, once it has written it — for Playwright or Puppeteer."""
        deadline = time.monotonic() + timeout
        while (found := self._devtools.read(launch.user_data_dir)) is None:
            if time.monotonic() >= deadline:
                raise UnavailableError(f'the browser of {launch.profile_id} wrote no DevTools port in {timeout} s')
            time.sleep(interval)
        return found

    def attach(self, profile_id: str) -> RunningBrowser:
        """The running browser of a profile on this machine: its CDP endpoint, its proxy, its pid.

        Works for a profile started by a script or from the app's window alike. Raises `ConflictError` when
        the profile's browser does not run here (it may run on another device: `get(id).running`).
        """
        user_data_dir = self._devtools.user_data_dir(profile_id)
        found = self._devtools.read(user_data_dir)
        if found is None or not self._browser.alive(found):
            raise ConflictError(f'the browser of profile {profile_id} does not run on this machine')
        process = self._processes.find_browser(user_data_dir)
        args = process[1] if process else []
        proxy = next((a.split('=', 1)[1] for a in args if a.startswith(PROXY_SWITCH)), None)
        return RunningBrowser(
            profile_id=profile_id,
            pid=process[0] if process else None,
            user_data_dir=user_data_dir,
            devtools=found,
            proxy_server=proxy,
        )

    def stop(self, launch: Launch | RunningBrowser, timeout: float = 30.0, interval: float = 0.5) -> Profile:
        """Closes the profile's browser (CDP `Browser.close`) and waits until the app reports it stopped.

        The app has no stop route yet, so this is what a person closing the window does: Chromium writes
        its cookies, the app saves the profile's state and releases its session.
        """
        found = launch.devtools if isinstance(launch, RunningBrowser) else self._devtools.read(launch.user_data_dir)
        if found is not None:
            with suppress(OSError):  # already gone: then only the wait below matters
                self._browser.send(found, 'Browser.close')
        deadline = time.monotonic() + timeout
        while (profile := self._gateway.get(launch.profile_id)).running:
            if time.monotonic() >= deadline:
                raise UnavailableError(f'{launch.profile_id} still runs {timeout} s after Browser.close')
            time.sleep(interval)
        return profile

    @contextmanager
    def running(self, profile_id: str, timeout: float = 30.0) -> Iterator[DevTools]:
        """Launch, hand over the CDP endpoint, stop on the way out — even if the block raised.

        ```python
        with wily.profiles.running(profile.id) as devtools:
            browser = playwright.chromium.connect_over_cdp(devtools.http_url)
        ```
        """
        launch = self.launch(profile_id)
        try:
            yield self.devtools(launch, timeout=timeout)
        finally:
            self.stop(launch, timeout=timeout)

    def folders(self) -> builtins.list[Folder]:
        return self._gateway.folders()

    def create_folder(self, name: str) -> Folder:
        return self._gateway.create_folder(name)

    def delete_folder(self, folder_id: str) -> None:
        self._gateway.delete_folder(folder_id)

    def rename_folder(self, folder_id: str, name: str) -> Folder:
        return self._gateway.rename_folder(folder_id, name)

    def cookies(self, profile_id: str, *, values: bool = False) -> dict[str, Any]:
        return self._gateway.cookies(profile_id, values)

    def import_cookies(
        self, profile_id: str, cookies: builtins.list[dict[str, Any]], *, replace: bool = False
    ) -> dict[str, Any]:
        return self._gateway.import_cookies(profile_id, cookies, replace)

    def delete_cookies(self, profile_id: str, cookies: builtins.list[dict[str, Any]]) -> dict[str, Any]:
        return self._gateway.delete_cookies(profile_id, cookies)

    def clear_cookies(self, profile_id: str) -> dict[str, Any]:
        return self._gateway.clear_cookies(profile_id)

    def export_cookies(self, profile_id: str) -> dict[str, Any]:
        return self._gateway.export_cookies(profile_id)

    def snapshots(self, profile_id: str) -> dict[str, Any]:
        return self._gateway.snapshots(profile_id)

    def restore_snapshot(self, profile_id: str, snapshot_id: str) -> dict[str, Any]:
        return self._gateway.restore_snapshot(profile_id, snapshot_id)

    def state_access(self, profile_id: str, *, page: int = 1, limit: int = 20) -> dict[str, Any]:
        return self._gateway.state_access(profile_id, page, limit)

    def import_text(self, text: str, *, dry_run: bool = True) -> dict[str, Any]:
        return self._gateway.import_text(text, dry_run)

    def bulk(self, action: str, ids: builtins.list[str], **fields: Any) -> dict[str, Any]:
        return self._gateway.bulk(action, ids, **fields)
