"""Read-only journal source configuration."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Mapping

from .constants import CONTROL_JOURNALS, MAX_CONFIG_BYTES

_SOURCE_ID_PATTERN = re.compile(r"^S\d{5,20}$")
_CONFIG_KEYS = frozenset({"include_sources", "exclude_sources"})
_MAX_CUSTOM_SOURCES = 100


class JournalConfigurationError(ValueError):
    """Raised when the optional local journal configuration is invalid."""


def default_config_path(environ: Mapping[str, str] | None = None) -> Path:
    environment = os.environ if environ is None else environ
    configured_path = environment.get(
        "CONTROL_SCIENCE_LITERATURE_MCP_CONFIG", ""
    ).strip()
    if configured_path:
        return Path(configured_path).expanduser()

    appdata = environment.get("APPDATA", "").strip()
    if appdata:
        return Path(appdata) / "control-science-literature-mcp" / "journals.json"

    config_home = environment.get("XDG_CONFIG_HOME", "").strip()
    if config_home:
        return Path(config_home) / "control-science-literature-mcp" / "journals.json"

    return (
        Path.home()
        / ".config"
        / "control-science-literature-mcp"
        / "journals.json"
    )


def effective_source_ids(config_path: Path | None = None) -> tuple[str, ...]:
    source_ids = list(CONTROL_JOURNALS.values())
    path = default_config_path() if config_path is None else config_path

    if not path.exists():
        return tuple(source_ids)
    if not path.is_file():
        raise JournalConfigurationError("Journal configuration path must be a file.")
    if path.stat().st_size > MAX_CONFIG_BYTES:
        raise JournalConfigurationError("Journal configuration is too large.")

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise JournalConfigurationError("Journal configuration could not be read.") from exc
    except json.JSONDecodeError as exc:
        raise JournalConfigurationError("Journal configuration is not valid JSON.") from exc

    if not isinstance(data, dict):
        raise JournalConfigurationError("Journal configuration must be a JSON object.")

    unknown_keys = set(data) - _CONFIG_KEYS
    if unknown_keys:
        raise JournalConfigurationError("Journal configuration contains unsupported keys.")

    include_sources = _source_ids(data.get("include_sources", []), "include_sources")
    exclude_sources = set(_source_ids(data.get("exclude_sources", []), "exclude_sources"))

    for source_id in include_sources:
        if source_id not in source_ids:
            source_ids.append(source_id)

    source_ids = [source_id for source_id in source_ids if source_id not in exclude_sources]
    if not source_ids:
        raise JournalConfigurationError(
            "Journal configuration cannot remove every configured source."
        )

    return tuple(source_ids)


def _source_ids(value: object, field_name: str) -> tuple[str, ...]:
    if not isinstance(value, list):
        raise JournalConfigurationError(f"{field_name} must be a JSON array.")
    if len(value) > _MAX_CUSTOM_SOURCES:
        raise JournalConfigurationError(f"{field_name} has too many source IDs.")

    source_ids: list[str] = []
    for source_id in value:
        if not isinstance(source_id, str) or not _SOURCE_ID_PATTERN.fullmatch(source_id):
            raise JournalConfigurationError(
                f"{field_name} must only contain OpenAlex source IDs."
            )
        if source_id not in source_ids:
            source_ids.append(source_id)
    return tuple(source_ids)
