# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "wily-client @ git+https://github.com/wilyhq/wily-python",
# ]
# ///
"""Proxies: create, check, change, list, delete."""

from wily_client import DiagnosticReport, ProxyDraft, ProxyKind, ProxyProtocol, Wily


def main() -> None:
    with Wily.connect() as wily:
        # Values are checked by pydantic before anything is sent: a port of 0 or a country of
        # 'Germany' raises pydantic.ValidationError here, not an answer from the app.
        draft = ProxyDraft(
            name='de-residential-1',
            protocol=ProxyProtocol.SOCKS5,
            host='gate.example.net',
            port=1080,
            username='customer-{session}',
            password='secret',
            kind=ProxyKind.RESIDENTIAL,
            country='de',
        )
        check = wily.proxies.check_draft(draft)  # before saving
        print('exit', check.exit_ip, check.exit_country, check.latency_ms, 'ms')
        local = wily.proxies.check_draft_local(draft)
        if local['report'] is not None:
            report = DiagnosticReport.model_validate(local['report'])
            print('local check', report.summary)
            if report.timing is not None:
                print('local total', report.timing.total_duration_us, 'us')
                for attempt in report.timing.attempts:
                    for phase in attempt.phases:
                        print(attempt.attempt_id, phase.phase, phase.duration_us, phase.state)

        proxy = wily.proxies.create(draft)
        print('journal', wily.proxies.check_local(proxy.id)['report']['check_id'])
        proxy = wily.proxies.update(proxy.id, notes='bought 2026-11')  # only `notes` is sent
        print(proxy.name, proxy.url(with_credentials=False))

        for p in wily.proxies.list():
            print(f'{p.name:24} {p.protocol.value:7} {p.country or "--"} alive={p.alive}')

        wily.proxies.delete(proxy.id)

        # A pasted list, one per line; the default only parses and reports.
        print(wily.proxies.import_text('socks5://u:p@1.2.3.4:1080\nhttp://5.6.7.8:3128'))


if __name__ == '__main__':
    main()
