from __future__ import annotations

from pathlib import Path

from obsidian_tools.core.diagnosis import referenced_media
from obsidian_tools.core.models import ResolvedReference, VaultIndex
from obsidian_tools.core.paths import rel


def build_summary(index: VaultIndex) -> dict[str, int]:
    used = referenced_media(index)
    orphan = set(index.media) - used
    missing_count = len(missing_references(index))
    ambiguous_count = len(ambiguous_references(index))

    return {
        "notes": len(index.notes),
        "media": len(index.media),
        "referenced_media": len(used),
        "orphan_media": len(orphan),
        "missing_references": missing_count,
        "ambiguous_references": ambiguous_count,
    }


def orphan_media(index: VaultIndex) -> list[Path]:
    used = referenced_media(index)
    return sorted(set(index.media) - used)


def missing_references(index: VaultIndex) -> list[ResolvedReference]:
    return [
        item
        for refs in index.resolved_by_note.values()
        for item in refs
        if item.status == "missing"
    ]


def ambiguous_references(index: VaultIndex) -> list[ResolvedReference]:
    return [
        item
        for refs in index.resolved_by_note.values()
        for item in refs
        if item.status.startswith("ambiguous")
    ]


def build_json_report(index: VaultIndex) -> dict[str, object]:
    used = referenced_media(index)
    orphan = orphan_media(index)
    missing = []
    ambiguous = []
    notes_payload = []

    for note in index.notes:
        resolved_items = index.resolved_by_note.get(note, [])
        note_payload = {
            "note": rel(note, index.vault_root),
            "media": [],
        }
        for item in resolved_items:
            if item.status == "missing":
                missing.append(item)
            if item.status.startswith("ambiguous"):
                ambiguous.append(item)

            note_payload["media"].append(
                {
                    "raw": item.reference.raw,
                    "target": item.reference.normalized_target,
                    "kind": item.reference.kind,
                    "status": item.status,
                    "resolved": rel(item.resolved_path, index.vault_root)
                    if item.resolved_path
                    else None,
                    "candidates": [rel(candidate, index.vault_root) for candidate in item.candidates],
                }
            )
        notes_payload.append(note_payload)

    return {
        "vault": index.vault_root.as_posix(),
        "summary": {
            "notes": len(index.notes),
            "media": len(index.media),
            "referenced_media": len(used),
            "orphan_media": len(orphan),
            "missing_references": len(missing),
            "ambiguous_references": len(ambiguous),
        },
        "orphan_media": [rel(path, index.vault_root) for path in orphan],
        "notes": notes_payload,
    }

