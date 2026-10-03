import json
from pathlib import Path

import pytest


@pytest.fixture
def source_tree(tmp_path: Path) -> Path:
    source = tmp_path / "source"
    (source / "Pictures").mkdir(parents=True)
    (source / "Documents").mkdir(parents=True)

    (source / "Pictures" / "holiday.jpg").write_bytes(b"jpeg-bytes-holiday")
    (source / "Pictures" / "holiday-copy.jpg").write_bytes(b"jpeg-bytes-holiday")  # dup content
    (source / "Documents" / "notes.txt").write_bytes(b"some notes")
    return source


@pytest.fixture
def target_tree(tmp_path: Path) -> Path:
    target = tmp_path / "target"
    target.mkdir(parents=True)
    return target


@pytest.fixture
def sample_config_path(tmp_path: Path, source_tree: Path, target_tree: Path) -> Path:
    config = {
        "sources": [
            {
                "id": "test-source",
                "basepath": str(source_tree),
                "folders": [{"source": "Pictures", "target": "Photos"}],
                "files": [{"source": "Documents/notes.txt", "target": "Misc/notes.txt"}],
            }
        ],
        "targets": [{"id": "test-target", "basepath": str(target_tree)}],
    }
    path = tmp_path / "config.json"
    path.write_text(json.dumps(config))
    return path
