import shutil

import pytest

from nobnop.config import load_config
from nobnop.pipeline import run_dedup_scan, run_sync

pytestmark = pytest.mark.skipif(shutil.which("rsync") is None, reason="requires the rsync binary")


def test_sync_copies_files_and_never_deletes_extras(sample_config_path, target_tree):
    config = load_config(sample_config_path)

    extra = target_tree / "Photos" / "already-here.jpg"
    extra.parent.mkdir(parents=True, exist_ok=True)
    extra.write_bytes(b"pre-existing target file, unrelated to source")

    summary = run_sync(config, "test-source", "test-target")

    assert summary.ok
    assert (target_tree / "Photos" / "holiday.jpg").exists()
    assert (target_tree / "Misc" / "notes.txt").exists()
    assert extra.exists()  # never deleted, even though absent from source


def test_sync_reports_duplicate_media(sample_config_path, target_tree):
    config = load_config(sample_config_path)

    run_sync(config, "test-source", "test-target")

    events = []
    run_sync(config, "test-source", "test-target", on_event=events.append)

    duplicate_events = [e for e in events if e.kind == "duplicate"]
    assert duplicate_events, "expected a duplicate report for holiday.jpg / holiday-copy.jpg"


def test_sync_detects_rename_and_keeps_both_copies(sample_config_path, source_tree, target_tree):
    config = load_config(sample_config_path)
    run_sync(config, "test-source", "test-target")

    dup_as_rename = source_tree / "Pictures" / "holiday-renamed.jpg"
    (source_tree / "Pictures" / "holiday-copy.jpg").rename(dup_as_rename)

    events = []
    summary = run_sync(config, "test-source", "test-target", on_event=events.append)

    assert summary.ok
    assert (target_tree / "Photos" / "holiday-copy.jpg").exists()  # old copy retained
    assert (target_tree / "Photos" / "holiday-renamed.jpg").exists()  # new copy also present
    rename_events = [e for e in events if e.kind == "rename"]
    assert rename_events


def test_dry_run_changes_nothing_on_disk(sample_config_path, target_tree):
    config = load_config(sample_config_path)

    summary = run_sync(config, "test-source", "test-target", dry_run=True)

    assert summary.ok
    assert summary.transferred  # rsync reported what it would transfer
    assert not any(target_tree.rglob("*.jpg"))  # but nothing was actually written


def test_dry_run_still_reports_existing_duplicates(sample_config_path, target_tree):
    config = load_config(sample_config_path)

    existing = target_tree / "Photos"
    existing.mkdir(parents=True)
    (existing / "a.jpg").write_bytes(b"duplicate-content")
    (existing / "b.jpg").write_bytes(b"duplicate-content")

    events = []
    summary = run_sync(config, "test-source", "test-target", dry_run=True, on_event=events.append)

    assert summary.ok
    duplicate_events = [e for e in events if e.kind == "duplicate"]
    assert duplicate_events, "duplicate scan should run even on a dry-run"
    assert not (target_tree / ".nobnop" / "manifest.json").exists()  # still no writes


def test_sync_finished_summary_always_states_counts(sample_config_path):
    config = load_config(sample_config_path)

    events = []
    run_sync(config, "test-source", "test-target", on_event=events.append)

    info_events = [e for e in events if e.kind == "info"]
    finished = info_events[-1]
    assert "duplicate group(s)" in finished.message
    assert "0 rename(s) detected" in finished.message  # no prior manifest -> no renames yet


def test_run_dedup_scan_reports_duplicates_with_no_source_or_transfer(sample_config_path, target_tree):
    config = load_config(sample_config_path)
    (target_tree / "a.jpg").write_bytes(b"dup-content")
    (target_tree / "b.jpg").write_bytes(b"dup-content")

    events = []
    summary = run_dedup_scan(config, "test-target", on_event=events.append)

    assert summary.duplicates
    assert not summary.transferred  # nothing copied -- scan only
    duplicate_events = [e for e in events if e.kind == "duplicate"]
    assert duplicate_events
    assert (target_tree / ".nobnop" / "manifest.json").exists()  # cache persisted


def test_logfile_created_with_expected_name(sample_config_path, source_tree):
    from datetime import date

    config = load_config(sample_config_path)
    summary = run_sync(config, "test-source", "test-target")

    expected = source_tree / f"{date.today():%Y-%m-%d}-nobnop.log"
    assert summary.log_path == expected
    assert expected.exists()
