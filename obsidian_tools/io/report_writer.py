from __future__ import annotations

import json
from pathlib import Path

from obsidian_tools.core.diagnosis import build_diagnosis
from obsidian_tools.core.export_analysis import (
    blocked_notes_markdown,
    exportable_notes_markdown,
)
from obsidian_tools.core.markdown import markdown_table
from obsidian_tools.core.models import VaultIndex


def write_diagnosis_json(diagnosis: dict[str, object], output: Path) -> None:
    output.write_text(
        json.dumps(diagnosis, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def write_json_report(report: dict[str, object], output: Path) -> None:
    output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def write_markdown_report(path: Path, title: str, body: str) -> None:
    path.write_text(f"# {title}\n\n{body.rstrip()}\n", encoding="utf-8")


def write_exportable_notes_report(index: VaultIndex, output: Path, limit: int | None) -> None:
    write_markdown_report(
        output,
        "Notes exportables",
        exportable_notes_markdown(index, limit),
    )


def write_blocked_notes_report(index: VaultIndex, output: Path) -> None:
    write_markdown_report(
        output,
        "Notes bloquées à corriger ou jeter",
        blocked_notes_markdown(index),
    )


def write_markdown_reports(index: VaultIndex, output_dir: Path, limit: int) -> list[Path]:
    diagnosis = build_diagnosis(index, None)
    output_dir.mkdir(parents=True, exist_ok=True)
    written_paths: list[Path] = []

    summary = diagnosis["summary"]
    assert isinstance(summary, dict)

    path = output_dir / "00_resume.md"
    write_markdown_report(
        path,
        "Résumé du diagnostic Obsidian",
        "\n".join(
            [
                f"- Vault : `{diagnosis['vault']}`",
                f"- Notes Markdown : {summary['notes']}",
                f"- Fichiers médias : {summary['media']}",
                f"- Médias référencés : {summary['referenced_media']}",
                f"- Médias orphelins : {summary['orphan_media']}",
                f"- Références manquantes : {summary['missing_references']}",
                f"- Références ambiguës : {summary['ambiguous_references']}",
                f"- Références vers médias invalides : {summary['invalid_media_references']}",
                "",
                "## Références manquantes par dossier",
                markdown_table(
                    ("Dossier", "Nombre"), diagnosis["missing_by_folder"].items()
                ),
                "",
                "## Références manquantes par catégorie",
                markdown_table(
                    ("Catégorie", "Nombre"),
                    diagnosis["missing_by_category"].items(),
                ),
                "",
                "## Médias orphelins par dossier",
                markdown_table(
                    ("Dossier", "Nombre"), diagnosis["orphan_by_folder"].items()
                ),
            ]
        ),
    )
    written_paths.append(path)

    missing_refs = diagnosis["missing_references"]
    path = output_dir / "01_references_manquantes.md"
    write_markdown_report(
        path,
        "Références manquantes",
        markdown_table(
            ("Catégorie", "Type", "Note", "Cible"),
            (
                (item["category"], item["kind"], item["note"], item["raw"])
                for item in missing_refs
            ),
        ),
    )
    written_paths.append(path)

    grouped_missing_lines = []
    current_category = None
    for item in sorted(
        missing_refs,
        key=lambda entry: (entry["category"], entry["note"], entry["raw"]),
    ):
        if item["category"] != current_category:
            current_category = item["category"]
            grouped_missing_lines.extend(["", f"## {current_category}", ""])
        grouped_missing_lines.append(f"- `{item['note']}` -> `{item['raw']}`")

    path = output_dir / "02_references_manquantes_par_categorie.md"
    write_markdown_report(
        path,
        "Références manquantes par catégorie",
        "\n".join(grouped_missing_lines).strip(),
    )
    written_paths.append(path)

    orphan_lines = []
    current_folder = None
    for media in diagnosis["orphan_media"]:
        folder = media.split("/", 1)[0] if "/" in media else "(racine)"
        if folder != current_folder:
            current_folder = folder
            orphan_lines.extend(["", f"## {current_folder}", ""])
        orphan_lines.append(f"- `{media}`")

    path = output_dir / "03_medias_orphelins.md"
    write_markdown_report(
        path,
        "Médias orphelins",
        "\n".join(orphan_lines).strip(),
    )
    written_paths.append(path)

    ambiguous_lines = []
    for item in diagnosis["ambiguous_references"]:
        ambiguous_lines.append(f"## {item['note']}")
        ambiguous_lines.append("")
        ambiguous_lines.append(f"- Référence : `{item['raw']}`")
        ambiguous_lines.append(f"- Choix actuel : `{item['chosen']}`")
        ambiguous_lines.append("- Candidats :")
        for candidate in item["candidates"]:
            ambiguous_lines.append(f"  - `{candidate}`")
        ambiguous_lines.append("")

    path = output_dir / "04_references_ambigues.md"
    write_markdown_report(
        path,
        "Références ambiguës",
        "\n".join(ambiguous_lines).strip() or "Aucune référence ambiguë.",
    )
    written_paths.append(path)

    invalid_media_refs = diagnosis["invalid_media_references"]
    path = output_dir / "04b_medias_invalides.md"
    write_markdown_report(
        path,
        "Médias invalides",
        markdown_table(
            ("Note", "Référence", "Fichier résolu"),
            (
                (item["note"], item["raw"], item["resolved"])
                for item in invalid_media_refs
            ),
        )
        if invalid_media_refs
        else "Aucun média invalide détecté.",
    )
    written_paths.append(path)

    suspicious = [
        item
        for item in missing_refs
        if item["category"]
        in {"chemin-parent-relatif", "chemin-point-relatif", "parentheses-suspectes"}
    ]
    path = output_dir / "05_chemins_suspects.md"
    write_markdown_report(
        path,
        "Chemins suspects",
        markdown_table(
            ("Catégorie", "Note", "Cible"),
            ((item["category"], item["note"], item["raw"]) for item in suspicious),
        ),
    )
    written_paths.append(path)

    path = output_dir / "06_a_traiter_en_premier.md"
    write_markdown_report(
        path,
        "À traiter en premier",
        "\n".join(
            [
                "Ces éléments sont les premiers exemples du diagnostic. Ils servent de liste de départ pour améliorer le résolveur ou corriger quelques notes à la main.",
                "",
                markdown_table(
                    ("Catégorie", "Type", "Note", "Cible"),
                    (
                        (item["category"], item["kind"], item["note"], item["raw"])
                        for item in missing_refs[:limit]
                    ),
                ),
            ]
        ),
    )
    written_paths.append(path)

    path = output_dir / "07_notes_exportables.md"
    write_markdown_report(path, "Notes exportables", exportable_notes_markdown(index, None))
    written_paths.append(path)

    path = output_dir / "08_notes_bloquees_a_corriger_ou_jeter.md"
    write_markdown_report(
        path,
        "Notes bloquées à corriger ou jeter",
        blocked_notes_markdown(index),
    )
    written_paths.append(path)

    return written_paths
