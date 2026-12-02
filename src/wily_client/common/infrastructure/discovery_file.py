"""Reads `desktop.json`. No file means no app is running (the app removes it on a clean exit)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from pydantic import ValidationError

from wily_client.common.domains.door import Discovery
from wily_client.common.domains.errors import UnavailableError
from wily_client.common.infrastructure.startup import startup_hint

if TYPE_CHECKING:
    from pathlib import Path


def read_discovery(path: Path) -> Discovery:
    try:
        text = path.read_text(encoding='utf-8')
    except FileNotFoundError:
        raise UnavailableError(f'the wily app is not running (no discovery file at {path}). {startup_hint()}') from None
    except OSError as e:
        raise UnavailableError(f'cannot read {path}: {e}') from e
    try:
        return Discovery.model_validate_json(text)
    except ValidationError as e:
        raise UnavailableError(f'{path} is not a discovery file: {e.error_count()} bad field(s)') from e
