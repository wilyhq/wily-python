# /// script
# requires-python = ">=3.11"
# dependencies = ["wily-client @ git+https://github.com/wilyhq/wily-python"]
# ///
"""Read local survey history without starting paid traffic."""

from wily_client import Wily

with Wily.connect() as wily:
    for report in wily.proxies.surveys().get('surveys', []):
        print(report['run_id'], report['state'], report['responses'], report['failures'])
