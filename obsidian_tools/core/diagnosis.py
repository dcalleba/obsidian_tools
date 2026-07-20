from __future__ import annotations

from collections import Counter
from urllib.parse import urlparse

from obsidian_tools.core.media import is_invalid_media_path
from obsidian_tools.core.models import VaultIndex
from obsidian_tools.core.paths import rel, top_folder


def referenced_media(index: VaultIndex) -> set:
    used = set()
    for resolved_refs in index.resolved_by_note.values():
        for item in resolved_refs:
            if item.resolved_path is not None and item.status != "external":
                used.add(item.resolved_path.resolve())
    return used


def classify_missing_target(target: str, raw: str) -> str:
    parsed = urlparse(target)

    if parsed.scheme or parsed.netloc:
        return "url-ou-chemin-externe"
    if target.startswith("../"):
        return "chemin-parent-relatif"
    if target.startswith("./"):
        return "chemin-point-relatif"
    if target.startswith("/"):
        return "chemin-absolu-local"
    if "%" in raw:
        return "url-encode"
    if target.startswith("path/to/"):
        return "exemple-ou-placeholder"
    if target.count("(") != target.count(")") or raw.count("(") != raw.count(")"):
        return "parentheses-suspectes"
    if "/" not in target:
        return "nom-seul"
    return "autre-chemin"


def build_diagnosis(index: VaultIndex, limit: int | None) -> dict[str, object]:
    used = referenced_media(index)
    orphan = sorted(set(index.media) - used)
    missing = [
        item
        for refs in index.resolved_by_note.values()
        for item in refs
        if item.status == "missing"
    ]
    ambiguous = [
        item
        for refs in index.resolved_by_note.values()
        for item in refs
        if item.status.startswith("ambiguous")
    ]
    invalid_media = [
        item
        for refs in index.resolved_by_note.values()
        for item in refs
        if item.resolved_path is not None and is_invalid_media_path(item.resolved_path)
    ]

    missing_by_folder = Counter(
        top_folder(item.reference.source_note, index.vault_root) for item in missing
    )
    missing_by_kind = Counter(item.reference.kind for item in missing)
    missing_by_category = Counter(
        classify_missing_target(item.reference.normalized_target, item.reference.raw)
        for item in missing
    )
    orphan_by_folder = Counter(
        rel(path, index.vault_root).split("/", 1)[0]
        if "/" in rel(path, index.vault_root)
        else "(racine)"
        for path in orphan
    )
    sample_limit = limit if limit is not None else 50

    return {
        "vault": index.vault_root.as_posix(),
        "summary": {
            "notes": len(index.notes),
            "media": len(index.media),
            "referenced_media": len(used),
            "orphan_media": len(orphan),
            "missing_references": len(missing),
            "ambiguous_references": len(ambiguous),
            "invalid_media_references": len(invalid_media),
        },
        "missing_by_folder": dict(missing_by_folder.most_common()),
        "missing_by_kind": dict(missing_by_kind.most_common()),
        "missing_by_category": dict(missing_by_category.most_common()),
        "orphan_by_folder": dict(orphan_by_folder.most_common()),
        "missing_samples": [
            {
                "note": rel(item.reference.source_note, index.vault_root),
                "raw": item.reference.raw,
                "target": item.reference.normalized_target,
                "kind": item.reference.kind,
                "category": classify_missing_target(
                    item.reference.normalized_target, item.reference.raw
                ),
            }
            for item in missing[:sample_limit]
        ],
        "missing_references": [
            {
                "note": rel(item.reference.source_note, index.vault_root),
                "raw": item.reference.raw,
                "target": item.reference.normalized_target,
                "kind": item.reference.kind,
                "category": classify_missing_target(
                    item.reference.normalized_target, item.reference.raw
                ),
            }
            for item in missing
        ],
        "orphan_media": [rel(path, index.vault_root) for path in orphan],
        "invalid_media_references": [
            {
                "note": rel(item.reference.source_note, index.vault_root),
                "raw": item.reference.raw,
                "resolved": rel(item.resolved_path, index.vault_root)
                if item.resolved_path
                else None,
            }
            for item in invalid_media
        ],
        "ambiguous_samples": [
            {
                "note": rel(item.reference.source_note, index.vault_root),
                "raw": item.reference.raw,
                "target": item.reference.normalized_target,
                "chosen": rel(item.resolved_path, index.vault_root)
                if item.resolved_path
                else None,
                "candidates": [
                    rel(candidate, index.vault_root) for candidate in item.candidates
                ],
            }
            for item in ambiguous[:sample_limit]
        ],
        "ambiguous_references": [
            {
                "note": rel(item.reference.source_note, index.vault_root),
                "raw": item.reference.raw,
                "target": item.reference.normalized_target,
                "chosen": rel(item.resolved_path, index.vault_root)
                if item.resolved_path
                else None,
                "candidates": [
                    rel(candidate, index.vault_root) for candidate in item.candidates
                ],
            }
            for item in ambiguous
        ],
    }

