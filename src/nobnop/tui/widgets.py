"""Helper for populating a Textual Tree from a directory."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
from pathlib import Path

from rich.text import Text
from textual.widgets import Tree

from nobnop.hashing import hash_file, is_media_file

_HASH_DISPLAY_LEN = 12
_hash_cache: dict[tuple[str, int, int], str] = {}
_UNCOVERED_STYLE = "dim"


def build_tree(tree: Tree, root: Path, relpaths: Iterable[str]) -> None:
    """Populate `tree` with everything actually present under `root`, not
    just the paths `relpaths` configures -- so the tree never hides real
    files/folders. Anything outside what the config covers is dimmed.

    A folder `relpaths` configures (and the path leading to a configured
    file) is walked fully, same as before, and stays expanded by default.
    Anything NOT covered ("inactive") is still listed -- but only one level
    deep, not recursed into further, and collapsed by default: you see that
    something is there without it being dumped open, and expanding it by
    hand still only reveals that one level, not everything inside it. This
    keeps an unrelated, possibly huge basepath (e.g. a whole home
    directory) from turning an eager walk into walking the entire disk.
    """
    relpaths = set(relpaths)
    ancestors, folder_roots = _covered_roots(root, relpaths)

    tree.clear()
    tree.root.data = root
    _add_children(tree.root, root, ancestors, folder_roots, shallow=False)
    tree.root.expand()

    for relpath in sorted(relpaths):
        entry_path = root / relpath
        if not entry_path.exists():
            tree.root.add_leaf(f"{relpath}  (missing)", data=entry_path)


def _covered_roots(root: Path, relpaths: set[str]) -> tuple[set[Path], set[Path]]:
    """ancestors: exact paths on the way to a configured entry (rendered
    normally but not necessarily fully recursed themselves).
    folder_roots: configured folder targets -- everything inside them,
    however deep, counts as covered.
    """
    ancestors: set[Path] = set()
    folder_roots: set[Path] = set()
    for relpath in relpaths:
        entry_path = root / relpath
        current = root
        for part in Path(relpath).parts or (relpath,):  # Path(".").parts is ()
            current = current / part
            ancestors.add(current)
        if entry_path.is_dir():
            folder_roots.add(entry_path)
    return ancestors, folder_roots


def _is_covered(path: Path, ancestors: set[Path], folder_roots: set[Path]) -> bool:
    if path in ancestors:
        return True
    return any(path.is_relative_to(folder_root) for folder_root in folder_roots)


def _add_children(
    node, path: Path, ancestors: set[Path], folder_roots: set[Path], *, shallow: bool
) -> None:
    try:
        children = sorted(path.iterdir(), key=lambda p: (p.is_file(), p.name.lower()))
    except OSError:
        return
    for child in children:
        covered = _is_covered(child, ancestors, folder_roots)
        if child.is_dir():
            child_node = node.add(_styled(child.name, covered=covered), data=child, expand=covered)
            if covered:
                _add_children(child_node, child, ancestors, folder_roots, shallow=False)
            elif not shallow:
                _add_children(child_node, child, ancestors, folder_roots, shallow=True)
            else:
                child_node.allow_expand = False
        else:
            node.add_leaf(_styled(_leaf_label(child), covered=covered), data=child)


def _styled(label: str, *, covered: bool) -> str | Text:
    return label if covered else Text(label, style=_UNCOVERED_STYLE)


def _leaf_label(child: Path) -> str:
    if not is_media_file(child):
        return child.name
    try:
        stat = child.stat()
    except OSError:
        return child.name
    edited = datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M")
    digest = _cached_hash(child, stat.st_size, stat.st_mtime_ns)
    if digest is None:
        return f"{child.name}  [{edited}]"
    return f"{child.name}  [{edited} · {digest}]"


def _cached_hash(child: Path, size: int, mtime_ns: int) -> str | None:
    key = (str(child), size, mtime_ns)
    cached = _hash_cache.get(key)
    if cached is not None:
        return cached
    try:
        digest = hash_file(child)[:_HASH_DISPLAY_LEN]
    except OSError:
        return None
    _hash_cache[key] = digest
    return digest
