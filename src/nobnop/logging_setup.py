"""Logging setup: one logfile per source, named YYYY-MM-DD-nobnop.log,
written into the source's basefolder. Appended across multiple runs on the
same day (the filename has only day granularity), with a run-start
separator line.
"""

from __future__ import annotations

import logging
from datetime import date
from pathlib import Path

LOGGER_NAME = "nobnop"


def log_path_for(source_basepath: Path) -> Path:
    return Path(source_basepath) / f"{date.today():%Y-%m-%d}-nobnop.log"


def setup_logging(source_basepath: Path, *, level: int = logging.INFO) -> Path:
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(level)

    # Avoid stacking duplicate handlers if setup_logging is called more than
    # once in the same process (e.g. across TUI screens).
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()

    path = log_path_for(source_basepath)
    path.parent.mkdir(parents=True, exist_ok=True)

    handler = logging.FileHandler(path, mode="a")
    handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    logger.addHandler(handler)

    logger.info("=" * 20 + " nobnop run starting " + "=" * 20)
    return path
