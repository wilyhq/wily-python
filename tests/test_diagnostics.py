import pytest
from pydantic import ValidationError

from wily_client import DiagnosticReport, DiagnosticTiming, ProxyCheck


def test_legacy_and_geo() -> None:
    report = DiagnosticReport.model_validate({'check_id': 'synthetic', 'future': True})
    assert report.timing is None
    assert ProxyCheck(status='ok', exit_city='Example City').exit_city == 'Example City'
    report = DiagnosticReport.model_validate(
        {'check_id': 'synthetic', 'summary': {'exit_ip': '203.0.113.1', 'exit_country': 'DE', 'exit_city': None}}
    )
    assert report.summary is not None
    assert report.summary.exit_ip == '203.0.113.1'
    assert report.summary.exit_city is None


def test_partial_timing() -> None:
    timing = DiagnosticTiming.model_validate(
        {
            'schema_version': 1,
            'clock': 'monotonic',
            'vantage': 'local',
            'total_duration_us': 12,
            'attempts': [
                {
                    'attempt_id': 'echo',
                    'connection_id': 'echo',
                    'phases': [
                        {'phase': 'proxy_tcp', 'start_offset_us': 0, 'duration_us': 0, 'state': 'ok', 'reason_code': None},
                        {
                            'phase': 'remote_dns',
                            'start_offset_us': None,
                            'duration_us': None,
                            'state': 'unavailable',
                            'reason_code': 'inside_proxy_tunnel',
                        },
                    ],
                }
            ],
        }
    )
    assert timing.attempts[0].phases[0].duration_us == 0
    assert timing.attempts[0].phases[1].duration_us is None
    with pytest.raises(ValidationError):
        DiagnosticTiming.model_validate({**timing.model_dump(), 'total_duration_us': -1})
    assert DiagnosticTiming.model_validate({**timing.model_dump(), 'total_duration_us': None}).total_duration_us is None
