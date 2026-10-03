"""Media-file detection and content hashing."""

from __future__ import annotations

import hashlib
from pathlib import Path

IMAGE_EXTS = frozenset(
    {
        ".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tiff", ".tif", ".heic",
        ".heif", ".webp", ".raw", ".cr2", ".cr3", ".nef", ".arw", ".dng",
        ".orf", ".rw2",
    }
)
AUDIO_EXTS = frozenset(
    {
        ".mp3", ".flac", ".wav", ".aac", ".ogg", ".oga", ".m4a", ".wma",
        ".aiff", ".opus", ".ape", ".alac",
    }
)
VIDEO_EXTS = frozenset(
    {
        ".mp4", ".mov", ".avi", ".mkv", ".wmv", ".webm", ".m4v", ".mts",
        ".m2ts", ".3gp", ".flv", ".mpg", ".mpeg",
    }
)
MEDIA_EXTS = IMAGE_EXTS | AUDIO_EXTS | VIDEO_EXTS


def is_media_file(path: Path) -> bool:
    return path.suffix.lower() in MEDIA_EXTS


def hash_file(path: Path, *, chunk_size: int = 1 << 20) -> str:
    """Streaming BLAKE2b hash of a file's contents."""
    digest = hashlib.blake2b(digest_size=32)
    with open(path, "rb") as fh:
        while chunk := fh.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()
