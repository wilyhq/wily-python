"""What a script sends to create or change a proxy. Pydantic checks every value before the call goes out."""

from __future__ import annotations

from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, HttpUrl, StringConstraints, model_validator

from wily_client.common.domains.model import DataTransferObject
from wily_client.proxy_context.domains.constants.proxy import ProxyKind, ProxyProtocol

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Host = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=253, pattern=r'^[^\s/:@]+$')]
Port = Annotated[int, Field(ge=1, le=65535)]
Country = Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True, pattern=r'^[A-Za-z]{2}$')]
Secret = Annotated[str, StringConstraints(max_length=1000)]


class SurveyCredentials(DataTransferObject):
    username: Secret = Field(repr=False)
    password: Secret = Field(repr=False)


class ProxySurveyRequest(DataTransferObject):
    """Bounded paid traffic. Provider URL requires an explicitly confirmed saved isolated proxy."""

    proxy_id: UUID | None = None
    draft: ProxyDraft | None = Field(default=None, repr=False)
    credential_template: SurveyCredentials | None = Field(default=None, repr=False)
    method: Literal['fixed', 'session_id', 'provider_url'] = 'session_id'
    sample_count: Annotated[int, Field(ge=1, le=10000)] = 100
    concurrency: Annotated[int, Field(ge=1, le=32)] = 1
    confirmed: bool = False
    request_id: UUID | None = None

    @model_validator(mode='after')
    def valid_source(self) -> ProxySurveyRequest:
        if (self.proxy_id is None) == (self.draft is None):
            raise ValueError('Provide exactly one of proxy_id and draft')
        if self.method == 'provider_url' and (self.proxy_id is None or not self.confirmed):
            raise ValueError('Provider URL requires a saved proxy and confirmed=True')
        if self.method == 'provider_url' and self.concurrency != 1:
            raise ValueError('Provider URL requires concurrency=1')
        return self


class SessionControl(DataTransferObject):
    method: Literal['none', 'session_id', 'provider_url'] = 'none'
    scope: Literal['profile', 'shared', 'unknown'] = 'unknown'
    cooldown_seconds: Annotated[int, Field(ge=5, le=3600)] = 30


class ProxySessionRequest(DataTransferObject):
    action: Literal['reserve', 'accept', 'cancel', 'rotate', 'rotate-shared']
    profile_id: UUID
    operation_id: UUID
    confirmed: bool = False


class ProxyDraft(DataTransferObject):
    """A new proxy (`ProxyIn` of https://api.wily.bot/api/openapi.json).

    `{session}` in the login or password is kept as written.
    """

    name: Name
    protocol: ProxyProtocol
    host: Host
    port: Port
    username: Secret | None = None
    password: Secret | None = Field(default=None, repr=False)
    kind: ProxyKind | None = None
    country: Country | None = None
    rotate_url: HttpUrl | None = None
    notes: str | None = None
    session_control: SessionControl | None = None


class ProxyChanges(DataTransferObject):
    """A change: only the fields set here are sent, the rest stay as they are."""

    name: Name | None = None
    protocol: ProxyProtocol | None = None
    host: Host | None = None
    port: Port | None = None
    username: Secret | None = None
    password: Secret | None = Field(default=None, repr=False)
    kind: ProxyKind | None = None
    country: Country | None = None
    rotate_url: HttpUrl | None = None
    notes: str | None = None
    session_control: SessionControl | None = None


class ProxyImport(DataTransferObject):
    """A pasted list, one proxy per line. `dry_run=True` only parses and reports."""

    text: Annotated[str, StringConstraints(min_length=1)]
    dry_run: bool = True
