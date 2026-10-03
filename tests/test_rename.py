from nobnop.rename import build_hash_index, detect_renames


def test_build_hash_index_groups_paths_by_hash():
    from nobnop.manifest import ManifestEntry

    entries = {
        "a.jpg": ManifestEntry(hash="h1", size=1, mtime_ns=1),
        "b.jpg": ManifestEntry(hash="h1", size=1, mtime_ns=1),
        "c.jpg": ManifestEntry(hash="h2", size=1, mtime_ns=1),
    }
    index = build_hash_index(entries)
    assert index == {"h1": {"a.jpg", "b.jpg"}, "h2": {"c.jpg"}}


def test_detect_renames_flags_new_path_with_known_hash_at_old_path():
    old_by_hash = {"h1": {"Photos/old-name.jpg"}}
    transferred = {"Photos/new-name.jpg": "h1"}

    events = detect_renames(old_by_hash, transferred)

    assert len(events) == 1
    assert events[0].new_path == "Photos/new-name.jpg"
    assert events[0].old_paths == ["Photos/old-name.jpg"]
    assert events[0].hash == "h1"


def test_no_false_positive_when_path_unchanged():
    old_by_hash = {"h1": {"Photos/same-name.jpg"}}
    transferred = {"Photos/same-name.jpg": "h1"}

    assert detect_renames(old_by_hash, transferred) == []


def test_no_event_for_genuinely_new_content():
    old_by_hash = {"h1": {"Photos/old.jpg"}}
    transferred = {"Photos/brand-new.jpg": "h2"}

    assert detect_renames(old_by_hash, transferred) == []


def test_ambiguous_case_reports_all_old_candidates():
    old_by_hash = {"h1": {"Photos/dup-a.jpg", "Photos/dup-b.jpg"}}
    transferred = {"Photos/new.jpg": "h1"}

    events = detect_renames(old_by_hash, transferred)

    assert len(events) == 1
    assert events[0].old_paths == ["Photos/dup-a.jpg", "Photos/dup-b.jpg"]
