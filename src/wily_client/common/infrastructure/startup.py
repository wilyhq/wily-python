"""How to start the local service on the SDK host."""

import sys


def startup_hint(platform: str = sys.platform) -> str:
    if platform == 'darwin':
        return 'On macOS, run `open -a wily`. Alternatively, keep `wily serve` running in another terminal.'
    if platform == 'win32':
        return (
            'On Windows, open Wily from Start or run wily-desktop.exe from its installation folder. '
            'Alternatively, keep `wily serve` running in another terminal.'
        )
    return 'On Linux, if the Wily CLI is installed, run `wily serve` in another terminal and leave it running.'
