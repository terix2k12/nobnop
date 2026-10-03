import json

import pytest

from nobnop.config import ConfigError, load_config


def test_valid_config_roundtrip(sample_config_path):
    config = load_config(sample_config_path)
    assert [s.id for s in config.sources] == ["test-source"]
    assert [t.id for t in config.targets] == ["test-target"]
    assert config.get_source("test-source").folders[0].target == "Photos"


def test_missing_basepath_is_rejected(tmp_path):
    bad = {
        "sources": [{"id": "s1", "folders": [{"source": "a", "target": "b"}]}],
        "targets": [{"id": "t1", "basepath": "/tmp"}],
    }
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(bad))
    with pytest.raises(ConfigError):
        load_config(path)


def test_folder_entry_missing_target_is_rejected(tmp_path):
    bad = {
        "sources": [{"id": "s1", "basepath": "/tmp", "folders": [{"source": "a"}]}],
        "targets": [{"id": "t1", "basepath": "/tmp"}],
    }
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(bad))
    with pytest.raises(ConfigError):
        load_config(path)


def test_duplicate_source_ids_are_rejected(tmp_path):
    bad = {
        "sources": [
            {"id": "dup", "basepath": "/tmp/a", "folders": [{"source": "x", "target": "y"}]},
            {"id": "dup", "basepath": "/tmp/b", "folders": [{"source": "x", "target": "y"}]},
        ],
        "targets": [{"id": "t1", "basepath": "/tmp"}],
    }
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(bad))
    with pytest.raises(ConfigError):
        load_config(path)


def test_source_with_no_folders_or_files_is_rejected(tmp_path):
    bad = {
        "sources": [{"id": "s1", "basepath": "/tmp"}],
        "targets": [{"id": "t1", "basepath": "/tmp"}],
    }
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(bad))
    with pytest.raises(ConfigError):
        load_config(path)


def test_invalid_json_is_rejected(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text("{not json")
    with pytest.raises(ConfigError):
        load_config(path)
