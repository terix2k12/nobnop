from nobnop.manifest import Manifest, ManifestEntry, load_manifest, manifest_path, save_manifest


def test_load_missing_manifest_returns_empty(target_tree):
    manifest = load_manifest(target_tree)
    assert manifest.entries == {}


def test_save_and_load_roundtrip(target_tree):
    manifest = Manifest(entries={"Photos/a.jpg": ManifestEntry(hash="abc123", size=42, mtime_ns=999)})
    save_manifest(target_tree, manifest)

    reloaded = load_manifest(target_tree)
    assert reloaded.entries == manifest.entries
    assert reloaded.hash_algorithm == manifest.hash_algorithm


def test_manifest_stored_under_dot_nobnop(target_tree):
    save_manifest(target_tree, Manifest())
    path = manifest_path(target_tree)
    assert path == target_tree / ".nobnop" / "manifest.json"
    assert path.exists()


def test_save_is_atomic_no_leftover_tmp_file(target_tree):
    save_manifest(target_tree, Manifest(entries={"a": ManifestEntry("h", 1, 1)}))
    tmp_files = list((target_tree / ".nobnop").glob("*.tmp"))
    assert tmp_files == []
