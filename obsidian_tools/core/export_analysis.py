from __future__ import annotations

from collections import Counter
from pathlib import Path
from urllib.parse import quote

from obsidian_tools.core.diagnosis import referenced_media
from obsidian_tools.core.markdown import markdown_table
from obsidian_tools.core.media import is_invalid_media_path
from obsidian_tools.core.models import VaultIndex
from obsidian_tools.core.paths import rel, top_folder


def analyze_exportable_notes(index: VaultIndex) -> dict[str, list[dict[str, object]]]:
    exportable_with_media: list[dict[str, object]] = []
    exportable_without_media: list[dict[str, object]] = []
    blocked: list[dict[str, object]] = []

    for note in index.notes:
        items = index.resolved_by_note.get(note, [])
        media_items = [item for item in items if item.status != "external"]
        resolved_items = [item for item in media_items if item.resolved_path is not None]
        missing_items = [item for item in media_items if item.status == "missing"]
        ambiguous_items = [
            item for item in media_items if item.status.startswith("ambiguous")
        ]
        invalid_media_items = [
            item
            for item in resolved_items
            if item.resolved_path is not None
            and is_invalid_media_path(item.resolved_path)
        ]

        payload = {
            "note": rel(note, index.vault_root),
            "media_count": len(resolved_items),
            "missing_count": len(missing_items),
            "ambiguous_count": len(ambiguous_items),
            "invalid_media_count": len(invalid_media_items),
        }

        if missing_items or ambiguous_items or invalid_media_items:
            blocked.append(payload)
        elif resolved_items:
            exportable_with_media.append(payload)
        else:
            exportable_without_media.append(payload)

    return {
        "exportable_with_media": exportable_with_media,
        "exportable_without_media": exportable_without_media,
        "blocked": blocked,
    }


def blocked_note_details(index: VaultIndex) -> list[dict[str, object]]:
    blocked: list[dict[str, object]] = []

    for note in index.notes:
        items = [
            item
            for item in index.resolved_by_note.get(note, [])
            if item.status != "external"
        ]
        missing_items = [item for item in items if item.status == "missing"]
        ambiguous_items = [item for item in items if item.status.startswith("ambiguous")]
        invalid_media_items = [
            item
            for item in items
            if item.resolved_path is not None
            and is_invalid_media_path(item.resolved_path)
        ]

        if not (missing_items or ambiguous_items or invalid_media_items):
            continue

        blocked.append(
            {
                "note": rel(note, index.vault_root),
                "folder": top_folder(note, index.vault_root),
                "missing": missing_items,
                "ambiguous": ambiguous_items,
                "invalid": invalid_media_items,
            }
        )

    return sorted(blocked, key=lambda item: str(item["note"]).lower())


def obsidian_open_uri(index: VaultIndex, note_rel: str) -> str:
    vault_name = index.vault_root.name
    return (
        f"obsidian://open?vault={quote(vault_name, safe='')}"
        f"&file={quote(note_rel, safe='')}"
    )


def markdown_link_label(text: str) -> str:
    return text.replace("\\", "\\\\").replace("[", "\\[").replace("]", "\\]")


def markdown_uri_link(label: str, uri: str) -> str:
    return f"[{markdown_link_label(label)}]({uri})"


def blocked_notes_markdown(index: VaultIndex) -> str:
    blocked = blocked_note_details(index)
    by_folder = Counter(str(item["folder"]) for item in blocked)
    total_missing = sum(len(item["missing"]) for item in blocked)
    total_ambiguous = sum(len(item["ambiguous"]) for item in blocked)
    total_invalid = sum(len(item["invalid"]) for item in blocked)

    lines: list[str] = [
        "Liste de travail pour corriger ou jeter les notes non exportables dans le vault source.",
        "",
        f"- Vault source : `{index.vault_root}`",
        f"- Notes bloquées : {len(blocked)}",
        f"- Références manquantes : {total_missing}",
        f"- Références ambiguës : {total_ambiguous}",
        f"- Médias invalides : {total_invalid}",
        "",
        "## Par dossier",
        "",
        markdown_table(("Dossier", "Notes bloquées"), by_folder.most_common()),
        "",
        "## Notes à traiter",
        "",
    ]

    current_folder = None
    for item in blocked:
        folder = str(item["folder"])
        note = str(item["note"])
        note_path = Path(index.vault_root) / note
        note_uri = obsidian_open_uri(index, note)

        if folder != current_folder:
            current_folder = folder
            lines.extend(["", f"### {folder}", ""])

        lines.append(f"- [ ] {markdown_uri_link(note, note_uri)}")
        lines.append(f"  - Fichier source : `{note_path}`")

        if item["missing"]:
            lines.append("  - Références manquantes :")
            for ref in item["missing"]:
                lines.append(f"    - `{ref.reference.raw}`")

        if item["ambiguous"]:
            lines.append("  - Références ambiguës :")
            for ref in item["ambiguous"]:
                lines.append(f"    - `{ref.reference.raw}`")
                if ref.resolved_path is not None:
                    lines.append(
                        f"      - choix actuel : `{rel(ref.resolved_path, index.vault_root)}`"
                    )
                for candidate in ref.candidates:
                    lines.append(
                        f"      - candidat : `{rel(candidate, index.vault_root)}`"
                    )

        if item["invalid"]:
            lines.append("  - Médias invalides :")
            for ref in item["invalid"]:
                resolved = ref.resolved_path
                resolved_rel = (
                    rel(resolved, index.vault_root)
                    if resolved is not None
                    else "(introuvable)"
                )
                lines.append(f"    - `{ref.reference.raw}` -> `{resolved_rel}`")

    if not blocked:
        lines.append("Aucune note bloquée.")

    return "\n".join(lines).strip()


def exportable_notes_markdown(index: VaultIndex, limit: int | None = None) -> str:
    groups = analyze_exportable_notes(index)
    exportable_with_media = groups["exportable_with_media"]
    exportable_without_media = groups["exportable_without_media"]
    blocked = groups["blocked"]

    def limited(rows: list[dict[str, object]]) -> list[dict[str, object]]:
        return rows if limit is None else rows[:limit]

    sections = [
        f"- Notes exportables avec médias : {len(exportable_with_media)}",
        f"- Notes exportables sans média : {len(exportable_without_media)}",
        f"- Notes bloquées par références manquantes, ambiguës ou médias invalides : {len(blocked)}",
        "",
        "## Exportables avec médias",
        markdown_table(
            ("Médias", "Note"),
            (
                (item["media_count"], item["note"])
                for item in limited(exportable_with_media)
            ),
        ),
        "",
        "## Exportables sans média",
        markdown_table(
            ("Note",),
            ((item["note"],) for item in limited(exportable_without_media)),
        ),
        "",
        "## Bloquées",
        markdown_table(
            ("Manquantes", "Ambiguës", "Médias invalides", "Médias résolus", "Note"),
            (
                (
                    item["missing_count"],
                    item["ambiguous_count"],
                    item["invalid_media_count"],
                    item["media_count"],
                    item["note"],
                )
                for item in limited(blocked)
            ),
        ),
    ]

    if limit is not None:
        sections.extend(["", f"_Chaque liste est limitée à {limit} lignes._"])

    return "\n".join(sections)

