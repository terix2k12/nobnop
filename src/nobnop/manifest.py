"""Persisted per-target state, enabling dedup-hash caching and rename
detection across runs. Lives on the physical backup target itself
(<target_basepath>/.nobnop/manifest.json), since a target drive carries its
own history independent of whichever source/config produced it.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

HASH_ALGORITHM = "blake2b"
_MANIFEST_RELPATH = Path(".nobnop") / "manifest.json"


@dataclass(frozen=True)
class ManifestEntry:
    hash: str
    size: int
    mtime_ns: int


@dataclass
class Manifest:
    hash_algorithm: str = HASH_ALGORITHM
    entries: dict[str, ManifestEntry] = field(default_factory=dict)


def manifest_path(target_basepath: Path) -> Path:
    return Path(target_basepath) / _MANIFEST_RELPATH


def load_manifest(target_basepath: Path) -> Manifest:
    path = manifest_path(target_basepath)
    if not path.exists():
        return Manifest()

    raw = json.loads(path.read_text())
    entries = {
        relpath: ManifestEntry(hash=item["hash"], size=item["size"], mtime_ns=item["mtime_ns"])
        for relpath, item in raw.get("entries", {}).items()
    }
    return Manifest(hash_algorithm=raw.get("hash_algorithm", HASH_ALGORITHM), entries=entries)


def save_manifest(target_basepath: Path, manifest: Manifest) -> None:
    path = manifest_path(target_basepath)
    path.parent.mkdir(parents=True, exist_ok=True)

    raw = {
        "hash_algorithm": manifest.hash_algorithm,
        "entries": {
            relpath: {"hash": entry.hash, "size": entry.size, "mtime_ns": entry.mtime_ns}
            for relpath, entry in manifest.entries.items()
        },
    }

    tmp_path = path.with_suffix(".json.tmp")
    tmp_path.write_text(json.dumps(raw, indent=2, sort_keys=True))
    os.replace(tmp_path, path)
