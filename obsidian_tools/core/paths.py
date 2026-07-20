from __future__ import annotations

import os
from collections.abc import Iterable
from pathlib import Path


def is_hidden_or_obsidian_internal(path: Path, vault_root: Path) -> bool:
    try:
        relative = path.relative_to(vault_root)
    except ValueError:
        return True

    parts = relative.parts
    return any(part.startswith(".") for part in parts) or ".obsidian" in parts


def iter_files(vault_root: Path) -> Iterable[Path]:
    for root, dirs, files in os.walk(vault_root):
        root_path = Path(root)
        dirs[:] = [name for name in dirs if not name.startswith(".") and name != ".obsidian"]

        for filename in files:
            path = root_path / filename
            if not is_hidden_or_obsidian_internal(path, vault_root):
                yield path


def rel(path: Path, root: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def top_folder(path: Path, root: Path) -> str:
    relative = rel(path, root)
    return relative.split("/", 1)[0] if "/" in relative else "(racine)"

