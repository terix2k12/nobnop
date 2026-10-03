"""Rename detection.

A single run has no reference point of its own, so this relies on the
manifest's hashes from prior runs (see manifest.py). Since nobnop never
deletes anything, a detected rename means both the old- and new-named copies
now exist on the target -- this is a report, not a merge/move.
"""

from __future__ import annotations

from dataclasses import dataclass

from nobnop.manifest import ManifestEntry


@dataclass(frozen=True)
class RenameEvent:
    new_path: str
    old_paths: list[str]
    hash: str


def build_hash_index(entries: dict[str, ManifestEntry]) -> dict[str, set[str]]:
    index: dict[str, set[str]] = {}
    for relpath, entry in entries.items():
        index.setdefault(entry.hash, set()).add(relpath)
    return index


def detect_renames(
    old_by_hash: dict[str, set[str]],
    transferred: dict[str, str],
) -> list[RenameEvent]:
    """transferred maps the relpath of each file copied this run to its
    content hash. A transferred file whose hash already existed under a
    different path in old_by_hash is reported as a likely rename.
    """
    events: list[RenameEvent] = []
    for new_path, file_hash in sorted(transferred.items()):
        old_paths = sorted(p for p in old_by_hash.get(file_hash, set()) if p != new_path)
        if old_paths:
            events.append(RenameEvent(new_path=new_path, old_paths=old_paths, hash=file_hash))
    return events
