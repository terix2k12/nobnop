"""Safe rsync invocation.

CRITICAL: nobnop must never delete files. No function in this module accepts
a parameter that could add --delete*, or --remove-source-files to the
generated command -- that is enforced structurally, not just by convention,
and is covered by a regression test in tests/test_rsync_runner.py.
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

_BASE_FLAGS = ["-a", "--human-readable", "--itemize-changes"]

# rsync's itemize-changes format: YXcstpoguax path
# The leading char 'Y' identifies the update type; '<' or '>' mean a transfer
# happened (into or out of the destination). '.' means no change was needed.
_ITEMIZE_RE = re.compile(r"^(?P<flags>\S{11}) (?P<path>.+)$")


@dataclass(frozen=True)
class RsyncResult:
    cmd: list[str]
    returncode: int
    stdout: str
    stderr: str

    @property
    def ok(self) -> bool:
        return self.returncode == 0


def build_rsync_command(
    source_path: Path,
    target_path: Path,
    *,
    is_dir: bool,
    dry_run: bool = False,
) -> list[str]:
    """Build an rsync command that copies source_path into target_path.

    Directories get trailing slashes so contents land inside target_path
    rather than nested one level deeper. Never includes any flag capable of
    deleting or moving source data.
    """
    cmd = ["rsync", *_BASE_FLAGS]
    if dry_run:
        cmd.append("--dry-run")

    if is_dir:
        cmd.append(f"{source_path}/")
        cmd.append(f"{target_path}/")
    else:
        cmd.append(str(source_path))
        cmd.append(str(target_path))

    return cmd


def run_rsync(cmd: list[str]) -> RsyncResult:
    proc = subprocess.run(cmd, capture_output=True, text=True)
    return RsyncResult(cmd=cmd, returncode=proc.returncode, stdout=proc.stdout, stderr=proc.stderr)


def parse_itemize_line(line: str) -> tuple[str, bool] | None:
    """Parse one line of rsync --itemize-changes output.

    Returns (relative_path, was_transferred) or None for lines that aren't
    itemized change entries (e.g. summary lines).
    """
    match = _ITEMIZE_RE.match(line.rstrip("\n"))
    if match is None:
        return None
    flags = match.group("flags")
    path = match.group("path")
    was_transferred = flags[0] in "<>"
    return path, was_transferred
