from __future__ import annotations

from typing import TYPE_CHECKING, Any
from urllib.parse import quote

from wily_client.common.domains.errors import ConflictError, NotFoundError, UnsupportedError
from wily_client.common.infrastructure.local_api import LONG_TIMEOUT, NO_ROUTE
from wily_client.profile_context.domains.entities.profile import Folder, Profile
from wily_client.profile_context.domains.value_objects.profile import Launch, ProfileProxy

if TYPE_CHECKING:
    import builtins

    from wily_client.common.infrastructure.local_api import LocalApi
    from wily_client.profile_context.domains.dto.profile import ProfileChanges, ProfileDraft, ProfileFilter


def _path(profile_id: str, tail: str = '') -> str:
    return f'/v1/profiles/{quote(profile_id, safe="")}{tail}'


def _profile(answer: dict[str, Any]) -> Profile:
    return Profile.model_validate({**answer['profile'], 'etag': answer.get('etag')})


class ProfileLocalApiAdapter:
    def __init__(self, api: LocalApi) -> None:
        self._api = api

    def list(self, profile_filter: ProfileFilter) -> builtins.list[Profile]:
        answer = self._api.call('GET', '/v1/profiles', params=profile_filter.to_body())
        return [Profile.model_validate(p) for p in answer.get('profiles', [])]

    def get(self, profile_id: str) -> Profile:
        return _profile(self._api.call('GET', _path(profile_id)))

    def create(self, draft: ProfileDraft) -> Profile:
        return _profile(self._api.call('POST', '/v1/profiles', json={'local': True, **draft.to_body()}))

    def update(self, profile_id: str, changes: ProfileChanges, if_match: str | None) -> Profile:
        headers = {'If-Match': if_match} if if_match else None
        return _profile(self._api.call('PATCH', _path(profile_id), json=changes.to_body(), headers=headers))

    def delete(self, profile_id: str) -> None:
        self._api.call('DELETE', _path(profile_id))

    def restore(self, profile_id: str) -> Profile:
        return _profile(self._api.call('POST', _path(profile_id, '/restore')))

    def clone(self, profile_id: str, cookies: bool = False) -> Profile:
        return _profile(self._api.call('POST', _path(profile_id, '/clone'), json={'cookies': cookies}))

    def batch(self, body: dict[str, Any]) -> dict[str, Any]:
        return self._api.call('POST', '/v1/profiles/batch', json=body)

    def defaults(self) -> dict[str, Any]:
        return self._api.call('GET', '/v1/profile-defaults')

    def set_defaults(self, fields: dict[str, Any]) -> dict[str, Any]:
        return self._api.call('PUT', '/v1/profile-defaults', json=fields)

    def stop_by_id(self, profile_id: str) -> dict[str, Any]:
        return self._api.call('POST', _path(profile_id, '/stop'), timeout=LONG_TIMEOUT)

    def launch(self, profile_id: str) -> Launch:
        try:
            d = self._api.call('POST', _path(profile_id, '/launch'), timeout=LONG_TIMEOUT)
        except ConflictError as e:
            if not e.message.startswith('no browser core is installed for this machine'):
                raise
            raise ConflictError(
                f'{e.message}. Open Desktop → Browser cores and select Download for a core for this machine, '
                'or run `wily --local cores list` and `wily --local cores install <id>` with an ID from that list. '
                'Wait for installation to finish, then launch the profile again.',
                status=e.status,
            ) from e
        return Launch.model_validate({**d, **(d.get('launched') or {})})

    def proxy(self, profile_id: str) -> ProfileProxy | None:
        try:
            d = self._api.call('GET', _path(profile_id, '/proxy'))
        except NotFoundError as e:
            if e.message.startswith(NO_ROUTE):
                raise UnsupportedError('this app has no GET /v1/profiles/{id}/proxy: update it', status=404) from e
            raise
        proxy = d.get('proxy')
        if not proxy:
            return None
        fields = {**proxy, 'proxy_id': proxy['id'], 'profile_id': d['profile_id'], 'running': d['running']}
        return ProfileProxy.model_validate(fields)

    def prepare_network(self, profile_id: str, confirmed: bool, force: bool) -> dict[str, Any]:
        return self._api.call(
            'POST', _path(profile_id, '/network/prepare'), json={'confirmed': confirmed, 'force': force}, timeout=LONG_TIMEOUT
        )

    def network_status(self, profile_id: str) -> dict[str, Any]:
        return self._api.call('GET', _path(profile_id, '/network'))

    def cancel_network(self, profile_id: str) -> dict[str, Any]:
        return self._api.call('POST', _path(profile_id, '/network/cancel'))

    def folders(self) -> builtins.list[Folder]:
        return [Folder.model_validate(f) for f in self._api.call('GET', '/v1/profile-folders').get('folders', [])]

    def create_folder(self, name: str) -> Folder:
        return Folder.model_validate(self._api.call('POST', '/v1/profile-folders', json={'name': name})['folder'])

    def delete_folder(self, folder_id: str) -> None:
        self._api.call('DELETE', f'/v1/profile-folders/{quote(folder_id, safe="")}')

    def rename_folder(self, folder_id: str, name: str) -> Folder:
        path = f'/v1/profile-folders/{quote(folder_id, safe="")}'
        return Folder.model_validate(self._api.call('PATCH', path, json={'name': name})['folder'])

    def cookies(self, profile_id: str, values: bool) -> dict[str, Any]:
        return self._api.call('GET', _path(profile_id, '/cookies'), params={'values': values})

    def import_cookies(self, profile_id: str, cookies: builtins.list[dict[str, Any]], replace: bool) -> dict[str, Any]:
        return self._api.call('POST', _path(profile_id, '/cookies/import'), json={'cookies': cookies, 'replace': replace})

    def delete_cookies(self, profile_id: str, cookies: builtins.list[dict[str, Any]]) -> dict[str, Any]:
        return self._api.call('POST', _path(profile_id, '/cookies/delete'), json={'cookies': cookies})

    def clear_cookies(self, profile_id: str) -> dict[str, Any]:
        return self._api.call('DELETE', _path(profile_id, '/cookies'))

    def export_cookies(self, profile_id: str) -> dict[str, Any]:
        return self._api.call('GET', _path(profile_id, '/cookies/export'))

    def snapshots(self, profile_id: str) -> dict[str, Any]:
        return self._api.call('GET', _path(profile_id, '/snapshots'))

    def restore_snapshot(self, profile_id: str, snapshot_id: str) -> dict[str, Any]:
        return self._api.call('POST', _path(profile_id, f'/snapshots/{quote(snapshot_id, safe="")}/restore'))

    def state_access(self, profile_id: str, page: int, limit: int) -> dict[str, Any]:
        return self._api.call('GET', _path(profile_id, '/state-access'), params={'page': page, 'limit': limit})

    def import_text(self, text: str, dry_run: bool) -> dict[str, Any]:
        return self._api.call('POST', '/v1/profiles/import', json={'text': text, 'dry_run': dry_run})

    def bulk(self, action: str, ids: builtins.list[str], **fields: Any) -> dict[str, Any]:
        return self._api.call('POST', '/v1/profiles/bulk', json={'action': action, 'ids': ids, **fields})
