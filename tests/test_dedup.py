from nobnop import dedup
from nobnop.hashing import hash_file
from nobnop.manifest import Manifest


def _write(path, content: bytes):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)


def test_find_duplicates_only_groups_media_with_matching_hash(target_tree):
    _write(target_tree / "Photos" / "a.jpg", b"same")
    _write(target_tree / "Photos" / "b.jpg", b"same")
    _write(target_tree / "Music" / "song.mp3", b"unique")
    _write(target_tree / "Docs" / "x.txt", b"same")  # same content, but not media
    _write(target_tree / "Docs" / "y.txt", b"same")

    entries = dedup.scan_target_media(target_tree, Manifest())
    duplicates = dedup.find_duplicates(entries)

    assert len(duplicates) == 1
    (paths,) = duplicates.values()
    assert paths == ["Photos/a.jpg", "Photos/b.jpg"]


def test_scan_reuses_cached_hash_when_unchanged(target_tree, monkeypatch):
    photo = target_tree / "Photos" / "a.jpg"
    _write(photo, b"content")

    call_count = {"n": 0}
    real_hash_file = hash_file

    def counting_hash_file(path, **kwargs):
        call_count["n"] += 1
        return real_hash_file(path, **kwargs)

    monkeypatch.setattr(dedup, "hash_file", counting_hash_file)

    first_pass = dedup.scan_target_media(target_tree, Manifest())
    assert call_count["n"] == 1

    manifest = Manifest(entries=first_pass)
    second_pass = dedup.scan_target_media(target_tree, manifest)
    assert call_count["n"] == 1  # cached, not rehashed
    assert second_pass == first_pass


def test_scan_rehashes_when_file_changes(target_tree):
    photo = target_tree / "Photos" / "a.jpg"
    _write(photo, b"content")
    manifest = Manifest(entries=dedup.scan_target_media(target_tree, Manifest()))

    _write(photo, b"different content, different size")
    rescanned = dedup.scan_target_media(target_tree, manifest)

    assert rescanned["Photos/a.jpg"].hash != manifest.entries["Photos/a.jpg"].hash
