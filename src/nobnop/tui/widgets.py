"""Helper for populating a Textual Tree from a directory."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from textual.widgets import Tree


def build_tree(tree: Tree, root: Path, relpaths: Iterable[str]) -> None:
    """Populate `tree` with the contents of `root/relpath` for each
    configured relpath. Eager (non-lazy) walk -- fine for the modest tree
    sizes expected in v1; revisit if real backups prove huge.
    """
    tree.clear()
    tree.root.data = root
    for relpath in sorted(set(relpaths)):
        entry_path = root / relpath
        if not entry_path.exists():
            tree.root.add_leaf(f"{relpath}  (missing)", data=entry_path)
            continue
        node = tree.root.add(relpath, data=entry_path)
        if entry_path.is_dir():
            _add_children(node, entry_path)
        else:
            node.allow_expand = False


def _add_children(node, path: Path) -> None:
    try:
        children = sorted(path.iterdir(), key=lambda p: (p.is_file(), p.name.lower()))
    except OSError:
        return
    for child in children:
        if child.is_dir():
            child_node = node.add(child.name, data=child)
            _add_children(child_node, child)
        else:
            node.add_leaf(child.name, data=child)
