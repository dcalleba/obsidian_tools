from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class AppContext:
    vault_root: Path | None = None
    output_path: Path | None = None
    output_dir: Path | None = None
    media_extensions: set[str] | None = None
    limit: int | None = None
    dry_run: bool = False
    rewrite_links: bool = False
    portable_media_names: bool = False
    overwrite: bool = False
    include_blocked: bool = False
