from __future__ import annotations

import time
from typing import TYPE_CHECKING, Any

from wily_client.common.domains.errors import DeniedError

if TYPE_CHECKING:
    from wily_client.app_context.applications.gateway import AppGateway
    from wily_client.app_context.domains.value_objects.app import AuthStatus, DeviceCode, Health, User


class AppApplication:
    """`wily.app`: the app itself and the sign-in on this machine."""

    def __init__(self, gateway: AppGateway) -> None:
        self._gateway = gateway

    def health(self) -> Health:
        return self._gateway.health()

    def auth_status(self) -> AuthStatus:
        return self._gateway.auth_status()

    def whoami(self) -> User:
        return self._gateway.whoami()

    def login_device(self) -> DeviceCode:
        """Starts a device-code sign-in. Show the person the link and code; `wait_signed_in` waits for it."""
        return self._gateway.login_device()

    def wait_signed_in(self, timeout: float = 600.0, interval: float = 2.0) -> AuthStatus:
        deadline = time.monotonic() + timeout
        while True:
            status = self._gateway.auth_status()
            if status.signed_in:
                return status
            if status.device_login_state in {'denied', 'expired', 'failed'}:
                raise DeniedError(f'device sign-in ended: {status.device_login_state}')
            if time.monotonic() >= deadline:
                raise DeniedError('device sign-in was not confirmed in time')
            time.sleep(interval)

    def logout(self) -> None:
        self._gateway.logout()

    def openapi(self) -> dict[str, Any]:
        """The local API's own OpenAPI schema (apps after 0.1.6)."""
        return self._gateway.openapi()

    def workspace(self) -> dict[str, Any]:
        return self._gateway.workspace()

    def core_changelog(self, core_id: str) -> list[str]:
        return self._gateway.core_changelog(core_id)

    def cores(self) -> dict[str, Any]:
        return self._gateway.cores()

    def core_channel(self, name: str, enabled: bool) -> dict[str, Any]:
        return self._gateway.core_channel(name, enabled)

    def install_core(self, core_id: str) -> dict[str, Any]:
        return self._gateway.install_core(core_id)

    def remove_core(self, core_id: str) -> dict[str, Any]:
        return self._gateway.remove_core(core_id)

    def settings(self) -> dict[str, Any]:
        return self._gateway.settings()

    def set_setting(self, key: str, value: str | None) -> dict[str, Any]:
        return self._gateway.set_setting(key, value)

    def sync_settings(self) -> dict[str, Any]:
        return self._gateway.sync_settings()

    def devices(self) -> dict[str, Any]:
        return self._gateway.devices()

    def rename_device(self, device_id: str, name: str) -> dict[str, Any]:
        return self._gateway.rename_device(device_id, name)

    def revoke_device(self, device_id: str) -> dict[str, Any]:
        return self._gateway.revoke_device(device_id)

    def refresh_cores(self) -> dict[str, Any]:
        return self._gateway.refresh_cores()

    def core_status(self, core_id: str) -> dict[str, Any]:
        return self._gateway.core_status(core_id)

    def launch_core(self, core_id: str, **options: Any) -> dict[str, Any]:
        return self._gateway.launch_core(core_id, options)

    def check_update(self, channel: str | None = None) -> dict[str, Any]:
        return self._gateway.check_update(channel)

    def apply_update(self, channel: str | None = None) -> dict[str, Any]:
        return self._gateway.apply_update(channel)
