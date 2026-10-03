from nobnop.cli import main


def test_find_duplicates_flag_scans_target_without_source(sample_config_path, target_tree, capsys):
    (target_tree / "a.jpg").write_bytes(b"dup-content")
    (target_tree / "b.jpg").write_bytes(b"dup-content")

    exit_code = main(
        ["--config", str(sample_config_path), "--find-duplicates", "--target-id", "test-target"]
    )

    assert exit_code == 0
    out = capsys.readouterr().out
    assert "[duplicate]" in out
