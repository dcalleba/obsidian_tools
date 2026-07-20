from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class Reference:
    source_note: Path
    raw: str
    normalized_target: str
    is_embed: bool
    kind: str


@dataclass(frozen=True, slots=True)
class ResolvedReference:
    reference: Reference
    resolved_path: Path | None
    candidates: tuple[Path, ...]
    status: str


@dataclass(slots=True)
class VaultIndex:
    vault_root: Path
    notes: list[Path]
    media: list[Path]
    media_by_name: dict[str, list[Path]]
    references_by_note: dict[Path, list[Reference]]
    resolved_by_note: dict[Path, list[ResolvedReference]]


@dataclass(frozen=True, slots=True)
class ShellCommandEntry:
    command: str
    timestamp: dt.datetime | None
    inferred_cwd: Path | None
    family: str
    project: str

