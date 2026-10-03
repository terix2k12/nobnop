"""Loading and validating nobnop's JSON config file."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path
from typing import Any

import jsonschema


class ConfigError(Exception):
    """Raised for any problem with a config file: malformed JSON, schema
    violations, or semantic issues the schema can't express (duplicate ids,
    a source with nothing to sync)."""


@dataclass(frozen=True)
class PathMapping:
    source: str
    target: str


@dataclass(frozen=True)
class SourceConfig:
    id: str
    basepath: str
    folders: list[PathMapping] = field(default_factory=list)
    files: list[PathMapping] = field(default_factory=list)


@dataclass(frozen=True)
class TargetConfig:
    id: str
    basepath: str


@dataclass(frozen=True)
class NobnopConfig:
    sources: list[SourceConfig]
    targets: list[TargetConfig]

    def get_source(self, source_id: str) -> SourceConfig:
        for source in self.sources:
            if source.id == source_id:
                return source
        raise ConfigError(f"Unknown source id: {source_id!r}")

    def get_target(self, target_id: str) -> TargetConfig:
        for target in self.targets:
            if target.id == target_id:
                return target
        raise ConfigError(f"Unknown target id: {target_id!r}")


def _load_schema() -> dict[str, Any]:
    schema_text = resources.files("nobnop").joinpath("config.schema.json").read_text()
    return json.loads(schema_text)


def _parse_mappings(raw: list[dict[str, str]]) -> list[PathMapping]:
    return [PathMapping(source=item["source"], target=item["target"]) for item in raw]


def load_config(path: Path) -> NobnopConfig:
    """Read, schema-validate, and semantically validate a nobnop config file."""
    try:
        raw_text = Path(path).read_text()
    except OSError as exc:
        raise ConfigError(f"Could not read config file {path}: {exc}") from exc

    try:
        raw = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise ConfigError(f"Config file {path} is not valid JSON: {exc}") from exc

    try:
        jsonschema.validate(raw, _load_schema())
    except jsonschema.ValidationError as exc:
        raise ConfigError(f"Config file {path} failed validation: {exc.message}") from exc

    sources = [
        SourceConfig(
            id=item["id"],
            basepath=item["basepath"],
            folders=_parse_mappings(item.get("folders", [])),
            files=_parse_mappings(item.get("files", [])),
        )
        for item in raw["sources"]
    ]
    targets = [TargetConfig(id=item["id"], basepath=item["basepath"]) for item in raw["targets"]]

    _validate_semantics(sources, targets)

    return NobnopConfig(sources=sources, targets=targets)


def _validate_semantics(sources: list[SourceConfig], targets: list[TargetConfig]) -> None:
    source_ids = [s.id for s in sources]
    if len(source_ids) != len(set(source_ids)):
        raise ConfigError(f"Duplicate source id(s) in config: {_duplicates(source_ids)}")

    target_ids = [t.id for t in targets]
    if len(target_ids) != len(set(target_ids)):
        raise ConfigError(f"Duplicate target id(s) in config: {_duplicates(target_ids)}")

    for source in sources:
        if not source.folders and not source.files:
            raise ConfigError(
                f"Source {source.id!r} has neither 'folders' nor 'files' — nothing to sync"
            )


def _duplicates(ids: list[str]) -> list[str]:
    seen: set[str] = set()
    dupes: list[str] = []
    for item in ids:
        if item in seen and item not in dupes:
            dupes.append(item)
        seen.add(item)
    return dupes
