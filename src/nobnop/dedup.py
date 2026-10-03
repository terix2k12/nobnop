"""Duplicate image/audio/video detection within the backup target.

Scope is target-only (per project decision): sources are only "slices", so
the target is the one place that accumulates a full picture worth
deduplicating. Detection is report-only -- it never skips or alters a copy.
"""

from __future__ import annotations

from pathlib import Path

from nobnop.hashing import hash_file, is_media_file
from nobnop.manifest import Manifest, ManifestEntry

_EXCLUDED_DIR_NAME = ".nobnop"


def scan_target_media(target_basepath: Path, manifest: Manifest) -> dict[str, ManifestEntry]:
    """Walk the target tree and return a fresh {relpath: ManifestEntry} map
    for every media file found, reusing the manifest's cached hash whenever
    a file's size and mtime haven't changed since it was last hashed.
    """
    target_basepath = Path(target_basepath)
    entries: dict[str, ManifestEntry] = {}

    for path in sorted(target_basepath.rglob("*")):
        if _EXCLUDED_DIR_NAME in path.relative_to(target_basepath).parts:
            continue
        if not path.is_file() or not is_media_file(path):
            continue

        relpath = path.relative_to(target_basepath).as_posix()
        stat = path.stat()
        cached = manifest.entries.get(relpath)

        if cached is not None and cached.size == stat.st_size and cached.mtime_ns == stat.st_mtime_ns:
            entries[relpath] = cached
        else:
            entries[relpath] = ManifestEntry(
                hash=hash_file(path), size=stat.st_size, mtime_ns=stat.st_mtime_ns
            )

    return entries


def find_duplicates(entries: dict[str, ManifestEntry]) -> dict[str, list[str]]:
    """Group media entries by hash, keeping only groups with more than one path."""
    by_hash: dict[str, list[str]] = {}
    for relpath, entry in entries.items():
        by_hash.setdefault(entry.hash, []).append(relpath)

    return {h: sorted(paths) for h, paths in by_hash.items() if len(paths) > 1}
