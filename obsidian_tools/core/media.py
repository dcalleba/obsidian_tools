from __future__ import annotations

from pathlib import Path

from obsidian_tools.core.constants import IMAGE_EXTENSIONS


def is_image_path(path: Path) -> bool:
    return path.suffix.lower() in IMAGE_EXTENSIONS


def detect_media_suffix(path: Path) -> str | None:
    try:
        header = path.read_bytes()[:32]
    except OSError:
        return None

    if header.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if header.startswith((b"GIF87a", b"GIF89a")):
        return ".gif"
    if header.startswith(b"RIFF") and header[8:12] == b"WEBP":
        return ".webp"
    if header.startswith(b"BM"):
        return ".bmp"
    if b"<svg" in header.lower() or header.lstrip().startswith(b"<?xml"):
        return ".svg"
    if header.startswith(b"%PDF-"):
        return ".pdf"
    return None


def is_invalid_media_path(path: Path) -> bool:
    return is_image_path(path) and detect_media_suffix(path) is None

