from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import uuid4

from wily_client import NetworkPolicy, SessionControl, Wily

if TYPE_CHECKING:
    from fake_app import FakeApp


def test_network_policy_and_session_lifecycle_cross_the_real_local_door(wily: Wily, fake: FakeApp) -> None:
    proxy = wily.proxies.create(
        name='Synthetic',
        protocol='http',
        host='proxy.example',
        port=8080,
        username='user-session-{session}',
        password='synthetic',
        session_control=SessionControl(method='session_id'),
    )
    profile = wily.profiles.create(
        name='Synthetic', proxy_id=proxy.id, network_policy=NetworkPolicy(os_matching='rotate_for_match', recovery='ask')
    )
    assert profile.network_policy['os_matching'] == 'rotate_for_match'
    assert proxy.session_control['method'] == 'session_id'
    assert wily.profiles.network_status(profile.id)['state'] == 'idle'
    assert wily.profiles.prepare_network(profile.id, confirmed=True, force=True)['changed']
    assert fake.requests[-1][3] == {'confirmed': True, 'force': True}
    assert wily.profiles.cancel_network(profile.id)['state'] == 'cancelling'
    operation = str(uuid4())
    answer = wily.proxies.session(proxy.id, action='reserve', profile_id=profile.id, operation_id=operation)
    assert answer['session']['reservation_id'] == operation
    assert fake.requests[-1][1].endswith('/sessions/reserve')
