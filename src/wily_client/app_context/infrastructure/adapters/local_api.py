from __future__ import annotations

from typing import TYPE_CHECKING, Any
from urllib.parse import quote

from wily_client.app_context.domains.value_objects.app import AuthStatus, DeviceCode, Health, User
from wily_client.common.domains.errors import NotFoundError, UnsupportedError
from wily_client.common.infrastructure.local_api import LONG_TIMEOUT

if TYPE_CHECKING:
    from wily_client.common.infrastructure.local_api import LocalApi


class AppLocalApiAdapter:
    def __init__(self, api: LocalApi) -> None:
        self._api = api

    def health(self) -> Health:
        return Health.model_validate(self._api.call('GET', '/v1/health'))

    def auth_status(self) -> AuthStatus:
        d = self._api.call('GET', '/v1/auth/status')
        return AuthStatus.model_validate({**d, 'raw': d})

    def whoami(self) -> User:
        d = self._api.call('GET', '/v1/auth/whoami')
        return User.model_validate(d.get('user', d))

    def login_device(self) -> DeviceCode:
        return DeviceCode.model_validate(self._api.call('POST', '/v1/auth/device'))

    def logout(self) -> None:
        self._api.call('POST', '/v1/auth/logout')

    def openapi(self) -> dict[str, Any]:
        try:
            return self._api.call('GET', '/openapi.json')
        except NotFoundError as e:
            raise UnsupportedError('this app has no /openapi.json: update it past 0.1.6', status=404) from e

    def workspace(self) -> dict[str, Any]:
        return self._api.call('GET', '/v1/workspace')['workspace']

    def core_changelog(self, core_id: str) -> list[str]:
        return self._api.call('GET', f'/v1/cores/{quote(core_id, safe="")}/changelog')['entries']

    def cores(self) -> dict[str, Any]:
        return self._api.call('GET', '/v1/cores')

    def core_channel(self, name: str, enabled: bool) -> dict[str, Any]:
        return self._api.call('PUT', f'/v1/cores/channels/{quote(name, safe="")}', json={'enabled': enabled})

    def install_core(self, core_id: str) -> dict[str, Any]:
        return self._api.call('POST', f'/v1/cores/{quote(core_id, safe="")}/install', timeout=LONG_TIMEOUT)

    def remove_core(self, core_id: str) -> dict[str, Any]:
        return self._api.call('DELETE', f'/v1/cores/{quote(core_id, safe="")}')

    def settings(self) -> dict[str, Any]:
        return self._api.call('GET', '/v1/settings')

    def set_setting(self, key: str, value: str | None) -> dict[str, Any]:
        path = f'/v1/settings/{quote(key, safe="")}'
        return self._api.call('DELETE', path) if value is None else self._api.call('PUT', path, json={'value': value})

    def sync_settings(self) -> dict[str, Any]:
        return self._api.call('POST', '/v1/settings/sync')

    def devices(self) -> dict[str, Any]:
        return self._api.call('GET', '/v1/devices')

    def rename_device(self, device_id: str, name: str) -> dict[str, Any]:
        return self._api.call('PATCH', f'/v1/devices/{quote(device_id, safe="")}', json={'name': name})

    def revoke_device(self, device_id: str) -> dict[str, Any]:
        return self._api.call('DELETE', f'/v1/devices/{quote(device_id, safe="")}')

    def refresh_cores(self) -> dict[str, Any]:
        return self._api.call('POST', '/v1/cores/refresh')

    def core_status(self, core_id: str) -> dict[str, Any]:
        return self._api.call('GET', f'/v1/cores/{quote(core_id, safe="")}')

    def launch_core(self, core_id: str, options: dict[str, Any]) -> dict[str, Any]:
        return self._api.call('POST', f'/v1/cores/{quote(core_id, safe="")}/launch', json=options)

    def check_update(self, channel: str | None) -> dict[str, Any]:
        return self._api.call('GET', '/v1/update/check', params={'channel': channel})

    def apply_update(self, channel: str | None) -> dict[str, Any]:
        return self._api.call('POST', '/v1/update/apply', json={'channel': channel}, timeout=LONG_TIMEOUT)
