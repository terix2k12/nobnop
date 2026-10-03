import re
from pathlib import Path

from rich.text import Text
from textual.widgets import Tree

from nobnop import hashing
from nobnop.hashing import hash_file
from nobnop.tui.widgets import _leaf_label, build_tree


def _tree_for(root: Path, relpaths: list[str]) -> Tree:
    tree = Tree("root")
    build_tree(tree, root, relpaths)
    return tree


def _leaf_labels(node) -> dict[str, str]:
    return {str(child.data.name): str(child.label) for child in node.children}


def test_non_media_leaf_label_unchanged(tmp_path):
    (tmp_path / "notes.txt").write_bytes(b"hello")
    tree = _tree_for(tmp_path, ["."])
    labels = _leaf_labels(tree.root)
    assert labels["notes.txt"] == "notes.txt"


def test_media_leaf_label_has_date_and_hash(tmp_path):
    photo = tmp_path / "photo.jpg"
    photo.write_bytes(b"jpeg-bytes")
    tree = _tree_for(tmp_path, ["."])
    labels = _leaf_labels(tree.root)
    label = labels["photo.jpg"]

    assert label.startswith("photo.jpg  [")
    match = re.search(r"\[(\d{4}-\d{2}-\d{2} \d{2}:\d{2}) · ([0-9a-f]{12})\]$", label)
    assert match is not None, label
    assert match.group(2) == hash_file(photo)[:12]


def test_hash_is_cached_across_rebuilds(tmp_path, monkeypatch):
    photo = tmp_path / "photo.jpg"
    photo.write_bytes(b"jpeg-bytes")

    calls = []
    original = hashing.hash_file

    def counting_hash_file(path, **kwargs):
        calls.append(path)
        return original(path, **kwargs)

    monkeypatch.setattr("nobnop.tui.widgets.hash_file", counting_hash_file)

    _tree_for(tmp_path, ["."])
    _tree_for(tmp_path, ["."])

    assert len(calls) == 1


def test_unreadable_media_file_falls_back_to_name(tmp_path, monkeypatch):
    photo = tmp_path / "photo.jpg"
    photo.write_bytes(b"jpeg-bytes")

    def raising_stat(*args, **kwargs):
        raise OSError("permission denied")

    monkeypatch.setattr(Path, "stat", raising_stat)

    assert _leaf_label(photo) == "photo.jpg"


def test_file_mapping_with_nested_target_renders_as_folder_tree(tmp_path):
    (tmp_path / "Photos").mkdir()
    (tmp_path / "Photos" / "guy1.jpg").write_bytes(b"jpeg-bytes")

    tree = _tree_for(tmp_path, ["Photos/guy1.jpg"])

    photos_node = tree.root.children[0]
    assert str(photos_node.label) == "Photos"
    assert photos_node.allow_expand

    leaf = photos_node.children[0]
    assert str(leaf.label).startswith("guy1.jpg  [")  # hash/date applied, same as any other leaf


def test_two_file_mappings_under_the_same_folder_share_one_node(tmp_path):
    (tmp_path / "Photos").mkdir()
    (tmp_path / "Photos" / "guy1.jpg").write_bytes(b"jpeg-bytes-1")
    (tmp_path / "Photos" / "guy2.jpg").write_bytes(b"jpeg-bytes-2")

    tree = _tree_for(tmp_path, ["Photos/guy1.jpg", "Photos/guy2.jpg"])

    assert len(tree.root.children) == 1  # one shared "Photos" node, not two
    photos_node = tree.root.children[0]
    assert {str(c.data.name) for c in photos_node.children} == {"guy1.jpg", "guy2.jpg"}


def _style_of(node) -> str:
    label = node.label
    return label.style if isinstance(label, Text) else ""


def test_uncovered_entries_are_shown_and_dimmed(tmp_path):
    (tmp_path / "Pictures").mkdir()
    (tmp_path / "Pictures" / "holiday.jpg").write_bytes(b"jpeg-bytes")
    (tmp_path / "Unrelated").mkdir()
    (tmp_path / "random.txt").write_bytes(b"hi")

    tree = _tree_for(tmp_path, ["Pictures"])

    by_name = {str(c.data.name): c for c in tree.root.children}
    assert set(by_name) == {"Pictures", "Unrelated", "random.txt"}  # nothing hidden

    assert _style_of(by_name["Pictures"]) == ""  # covered: no dim style
    assert _style_of(by_name["Unrelated"]) == "dim"
    assert _style_of(by_name["random.txt"]) == "dim"

    pictures_leaf = by_name["Pictures"].children[0]
    assert _style_of(pictures_leaf) == ""
    assert str(pictures_leaf.label).startswith("holiday.jpg  [")


def test_uncovered_folder_is_listed_only_one_level_deep(tmp_path):
    (tmp_path / "Pictures").mkdir()
    (tmp_path / "Unrelated" / "deep").mkdir(parents=True)
    (tmp_path / "Unrelated" / "deep" / "secret.txt").write_bytes(b"hi")

    tree = _tree_for(tmp_path, ["Pictures"])

    by_name = {str(c.data.name): c for c in tree.root.children}
    unrelated = by_name["Unrelated"]
    assert {str(c.data.name) for c in unrelated.children} == {"deep"}

    deep_node = unrelated.children[0]
    assert len(deep_node.children) == 0  # not walked any further
    assert not deep_node.allow_expand  # and the UI can't be asked to either


def test_covered_folders_expand_but_uncovered_ones_stay_collapsed(tmp_path):
    (tmp_path / "Pictures" / "2024").mkdir(parents=True)
    (tmp_path / "Pictures" / "2024" / "holiday.jpg").write_bytes(b"jpeg-bytes")
    (tmp_path / "Unrelated").mkdir()

    tree = _tree_for(tmp_path, ["Pictures"])

    by_name = {str(c.data.name): c for c in tree.root.children}
    pictures = by_name["Pictures"]
    assert pictures.is_expanded  # covered, and auto-expanded

    nested = pictures.children[0]
    assert str(nested.data.name) == "2024"
    assert nested.is_expanded  # covered subfolders stay expanded too, however deep

    assert not by_name["Unrelated"].is_expanded  # inactive: collapsed by default
    assert tree.root.is_expanded  # the tree itself still opens so the top level is visible
