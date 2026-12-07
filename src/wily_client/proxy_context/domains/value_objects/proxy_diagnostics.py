"""Opt-in models for local diagnostic JSON; raw check methods retain their dict API."""

from typing import Any, Literal

from pydantic import Field

from wily_client.common.domains.model import ValueObject


class DiagnosticPhase(ValueObject):
    phase: str
    start_offset_us: int | None = Field(default=None, ge=0)
    duration_us: int | None = Field(ge=0)
    state: Literal['running', 'ok', 'failed', 'unavailable', 'not_applicable', 'skipped']
    reason_code: str | None


class DiagnosticAttempt(ValueObject):
    attempt_id: str
    connection_id: str
    purpose: Literal['echo', 'stun'] | None = None
    phases: list[DiagnosticPhase]


class DiagnosticTiming(ValueObject):
    schema_version: Literal[1]
    clock: Literal['monotonic']
    vantage: Literal['local']
    total_duration_us: int | None = Field(ge=0)
    truncated: bool = False
    attempts: list[DiagnosticAttempt]


class DiagnosticLocation(ValueObject):
    """Exit geography from the same echo result, as carried by the report summary."""

    exit_ip: str | None = None
    exit_country: str | None = None
    exit_city: str | None = None


class DiagnosticPart(ValueObject):
    status: str
    exit_ip: str | None = None
    latency_ms: int | None = None
    error_code: str | None = None


class DiagnosticSummary(DiagnosticLocation):
    origin: str | None = None
    status: str | None = None
    echo: DiagnosticPart | None = None
    stun: dict[str, Any] | None = None
    complete: bool | None = None


class DiagnosticReport(ValueObject):
    """Parse result['report'] explicitly; timing is absent in legacy journals."""

    check_id: str
    schema_version: int | None = None
    timezone: str | None = None
    started_at_utc: str | None = None
    finished_at_utc: str | None = None
    proxy: dict[str, Any] | None = None
    summary: DiagnosticSummary | None = None
    truncated: bool | None = None
    events: list[dict[str, Any]] = Field(default_factory=list)
    timing: DiagnosticTiming | None = None
