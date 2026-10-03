from pathlib import Path

from nobnop.hashing import hash_file, is_media_file


def test_hash_is_deterministic(tmp_path):
    f = tmp_path / "a.jpg"
    f.write_bytes(b"hello world")
    assert hash_file(f) == hash_file(f)


def test_different_content_gives_different_hash(tmp_path):
    a = tmp_path / "a.jpg"
    b = tmp_path / "b.jpg"
    a.write_bytes(b"content a")
    b.write_bytes(b"content b")
    assert hash_file(a) != hash_file(b)


def test_identical_content_gives_identical_hash(tmp_path):
    a = tmp_path / "a.jpg"
    b = tmp_path / "b.jpg"
    a.write_bytes(b"same content")
    b.write_bytes(b"same content")
    assert hash_file(a) == hash_file(b)


def test_is_media_file_extension_matrix():
    assert is_media_file(Path("photo.JPG"))
    assert is_media_file(Path("song.mp3"))
    assert is_media_file(Path("clip.MKV"))
    assert not is_media_file(Path("notes.txt"))
    assert not is_media_file(Path("archive.zip"))
