"""Run orchestration. Deliberately TUI-independent so it's unit-testable
headlessly and reusable by both the TUI and the --no-tui CLI path.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from nobnop.config import NobnopConfig, SourceConfig
from nobnop.dedup import find_duplicates, scan_target_media
from nobnop.hashing import hash_file
from nobnop.logging_setup import setup_logging
from nobnop.manifest import ManifestEntry, load_manifest, save_manifest
from nobnop.rename import RenameEvent, build_hash_index, detect_renames
from nobnop.rsync_runner import build_rsync_command, parse_itemize_line, run_rsync

logger = logging.getLogger("nobnop")


@dataclass(frozen=True)
class Event:
    kind: str  # "info" | "transfer" | "error" | "duplicate" | "rename"
    message: str


@dataclass
class RunSummary:
    transferred: list[str] = field(default_factory=list)
    duplicates: dict[str, list[str]] = field(default_factory=dict)
    renames: list[RenameEvent] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    log_path: Path | None = None

    @property
    def ok(self) -> bool:
        return not self.errors


def _make_emitter(on_event: Callable[[Event], None] | None) -> Callable[[str, str], None]:
    def emit(kind: str, message: str) -> None:
        logger.log(logging.ERROR if kind == "error" else logging.INFO, "[%s] %s", kind, message)
        if on_event is not None:
            on_event(Event(kind=kind, message=message))

    return emit


def resolve_single_mapping(source: SourceConfig, selected_relpath: str) -> tuple[str, str, bool] | None:
    """Find which configured folder/file mapping covers `selected_relpath`
    (a path relative to the source's basepath, e.g. one picked in the TUI
    tree) and return the (source_relpath, target_relpath, is_dir) tuple
    needed to sync just that one item -- or None if nothing in the config
    covers it (an "inactive" item).
    """
    source_basepath = Path(source.basepath)
    selected = source_basepath / selected_relpath

    for mapping in source.folders:
        folder_root = source_basepath / mapping.source
        if selected == folder_root or selected.is_relative_to(folder_root):
            rel = selected.relative_to(folder_root)
            target_relpath = mapping.target if str(rel) == "." else (Path(mapping.target) / rel).as_posix()
            return (selected_relpath, target_relpath, selected.is_dir())

    for mapping in source.files:
        if selected == source_basepath / mapping.source:
            return (selected_relpath, mapping.target, False)

    return None


def run_sync(
    config: NobnopConfig,
    source_id: str,
    target_id: str,
    *,
    dry_run: bool = False,
    only_source_relpath: str | None = None,
    on_event: Callable[[Event], None] | None = None,
) -> RunSummary:
    source = config.get_source(source_id)
    target = config.get_target(target_id)

    source_basepath = Path(source.basepath)
    target_basepath = Path(target.basepath)

    log_path = setup_logging(source_basepath)
    summary = RunSummary(log_path=log_path)
    emit = _make_emitter(on_event)

    if only_source_relpath is not None:
        mapping = resolve_single_mapping(source, only_source_relpath)
        if mapping is None:
            emit("error", f"{only_source_relpath} is not covered by the config -- nothing to sync")
            summary.errors.append(f"{only_source_relpath}: not covered by config")
            return summary
        mappings = [mapping]
        emit(
            "info",
            f"Starting sync: source={source.id} target={target.id} dry_run={dry_run} "
            f"only={only_source_relpath}",
        )
    else:
        mappings = [(m.source, m.target, True) for m in source.folders] + [
            (m.source, m.target, False) for m in source.files
        ]
        emit("info", f"Starting sync: source={source.id} target={target.id} dry_run={dry_run}")

    manifest = load_manifest(target_basepath)
    old_by_hash = build_hash_index(manifest.entries)

    transferred_hashes: dict[str, str] = {}

    for mapping_source, mapping_target, is_dir in mappings:
        src_path = source_basepath / mapping_source
        dst_path = target_basepath / mapping_target
        dst_path.parent.mkdir(parents=True, exist_ok=True)
        if is_dir:
            dst_path.mkdir(parents=True, exist_ok=True)

        cmd = build_rsync_command(src_path, dst_path, is_dir=is_dir, dry_run=dry_run)
        result = run_rsync(cmd)

        if not result.ok:
            error_msg = f"{mapping_source} -> {mapping_target}: {result.stderr.strip()}"
            summary.errors.append(error_msg)
            emit("error", f"rsync failed for {error_msg}")
            continue

        for line in result.stdout.splitlines():
            parsed = parse_itemize_line(line)
            if parsed is None:
                continue
            relpath_in_mapping, was_transferred = parsed
            if not was_transferred:
                continue

            target_relpath = (
                (Path(mapping_target) / relpath_in_mapping).as_posix() if is_dir else mapping_target
            )
            summary.transferred.append(target_relpath)
            emit("transfer", target_relpath)

            if not dry_run:
                full_path = target_basepath / target_relpath
                if full_path.is_file():
                    transferred_hashes[target_relpath] = hash_file(full_path)

    media_entries = scan_target_media(target_basepath, manifest)
    summary.duplicates = find_duplicates(media_entries)
    for file_hash, paths in summary.duplicates.items():
        emit("duplicate", f"hash {file_hash[:12]}: {', '.join(paths)}")

    summary.renames = detect_renames(old_by_hash, transferred_hashes)
    for rename in summary.renames:
        emit(
            "rename",
            f"RENAMED (likely): {', '.join(rename.old_paths)} -> {rename.new_path}",
        )

    if not dry_run:
        manifest.entries.update(media_entries)
        for relpath, file_hash in transferred_hashes.items():
            stat = (target_basepath / relpath).stat()
            manifest.entries[relpath] = ManifestEntry(
                hash=file_hash, size=stat.st_size, mtime_ns=stat.st_mtime_ns
            )
        save_manifest(target_basepath, manifest)

    emit(
        "info",
        f"Sync finished: {len(summary.transferred)} transferred, {len(summary.errors)} errors, "
        f"{len(summary.duplicates)} duplicate group(s), {len(summary.renames)} rename(s) detected",
    )
    return summary


def run_dedup_scan(
    config: NobnopConfig,
    target_id: str,
    *,
    on_event: Callable[[Event], None] | None = None,
) -> RunSummary:
    """Scan a target's existing media files for duplicates only -- no
    source, no rsync transfer. Mirrors dedup.py's own target-only scope.
    """
    target = config.get_target(target_id)
    target_basepath = Path(target.basepath)

    log_path = setup_logging(target_basepath)
    summary = RunSummary(log_path=log_path)
    emit = _make_emitter(on_event)

    emit("info", f"Starting duplicate scan: target={target.id}")

    manifest = load_manifest(target_basepath)
    media_entries = scan_target_media(target_basepath, manifest)
    summary.duplicates = find_duplicates(media_entries)
    for file_hash, paths in summary.duplicates.items():
        emit("duplicate", f"hash {file_hash[:12]}: {', '.join(paths)}")

    manifest.entries.update(media_entries)
    save_manifest(target_basepath, manifest)

    emit(
        "info",
        f"Duplicate scan finished: {len(summary.duplicates)} duplicate group(s) detected",
    )
    return summary
