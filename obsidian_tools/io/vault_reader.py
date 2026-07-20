from __future__ import annotations

from pathlib import Path

from obsidian_tools.context import AppContext
from obsidian_tools.core.models import Reference, ResolvedReference, VaultIndex
from obsidian_tools.core.paths import iter_files
from obsidian_tools.core.references import extract_references
from obsidian_tools.core.resolver import build_media_index, resolve_reference
from obsidian_tools.pipelines.runner import PipelineData


def read_text_lossy(path: Path) -> str:
    for encoding in ("utf-8", "utf-8-sig", "cp1252", "latin-1"):
        try:
            return path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    return path.read_text(encoding="utf-8", errors="replace")


def validate_vault(data: PipelineData, context: AppContext) -> PipelineData:
    if context.vault_root is None:
        data.errors.append("Vault manquant.")
        return data

    vault_root = context.vault_root.expanduser().resolve()
    if not vault_root.exists() or not vault_root.is_dir():
        data.errors.append(f"Vault invalide : {vault_root}")
        return data

    data.payload["vault_root"] = vault_root
    return data


def build_vault_index(data: PipelineData, context: AppContext) -> PipelineData:
    vault_root = data.payload.get("vault_root")
    if not isinstance(vault_root, Path):
        data.errors.append("Impossible d'indexer le vault : vault_root absent")
        return data

    media_extensions = context.media_extensions or set()
    files = list(iter_files(vault_root))
    notes = sorted(path.resolve() for path in files if path.suffix.lower() == ".md")
    media = sorted(
        path.resolve() for path in files if path.suffix.lower() in media_extensions
    )
    media_by_name = build_media_index(media)

    references_by_note: dict[Path, list[Reference]] = {}
    resolved_by_note: dict[Path, list[ResolvedReference]] = {}

    for note in notes:
        text = read_text_lossy(note)
        refs = extract_references(note, text, media_extensions)
        resolved = [resolve_reference(vault_root, ref, media_by_name) for ref in refs]
        references_by_note[note] = refs
        resolved_by_note[note] = resolved

    index = VaultIndex(
        vault_root=vault_root,
        notes=notes,
        media=media,
        media_by_name=media_by_name,
        references_by_note=references_by_note,
        resolved_by_note=resolved_by_note,
    )
    data.payload["index"] = index
    data.messages.append(
        f"Index construit : {len(notes)} notes, {len(media)} fichiers médias"
    )
    return data

