from pathlib import Path

import pytest

from nobnop.rsync_runner import build_rsync_command, parse_itemize_line, run_rsync

FORBIDDEN_SUBSTRINGS = [
    "--delete",
    "--remove-source-files",
]


@pytest.mark.parametrize("is_dir", [True, False])
@pytest.mark.parametrize("dry_run", [True, False])
def test_build_rsync_command_never_deletes(is_dir, dry_run):
    cmd = build_rsync_command(Path("/src/a"), Path("/dst/b"), is_dir=is_dir, dry_run=dry_run)
    joined = " ".join(cmd)
    for forbidden in FORBIDDEN_SUBSTRINGS:
        assert forbidden not in joined


def test_directory_mapping_gets_trailing_slashes():
    cmd = build_rsync_command(Path("/src/a"), Path("/dst/b"), is_dir=True)
    assert cmd[-2] == "/src/a/"
    assert cmd[-1] == "/dst/b/"


def test_file_mapping_has_no_trailing_slash():
    cmd = build_rsync_command(Path("/src/a.txt"), Path("/dst/b.txt"), is_dir=False)
    assert cmd[-2] == "/src/a.txt"
    assert cmd[-1] == "/dst/b.txt"


def test_dry_run_flag_present_only_when_requested():
    assert "--dry-run" in build_rsync_command(Path("a"), Path("b"), is_dir=False, dry_run=True)
    assert "--dry-run" not in build_rsync_command(Path("a"), Path("b"), is_dir=False, dry_run=False)


@pytest.mark.parametrize(
    "line,expected",
    [
        (">f+++++++++ photo.jpg", ("photo.jpg", True)),
        ("<f+++++++++ photo.jpg", ("photo.jpg", True)),
        ("cd+++++++++ subdir/", ("subdir/", False)),
        (".f....og... unchanged.txt", ("unchanged.txt", False)),
        ("sent 123 bytes  received 45 bytes", None),
        ("", None),
    ],
)
def test_parse_itemize_line(line, expected):
    assert parse_itemize_line(line) == expected


def test_run_rsync_reports_failure_for_missing_source(tmp_path):
    cmd = build_rsync_command(tmp_path / "does-not-exist", tmp_path / "dst", is_dir=False)
    result = run_rsync(cmd)
    assert not result.ok
    assert result.returncode != 0
