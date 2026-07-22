from __future__ import annotations

from pathlib import Path

from obsidian_tools.context import AppContext
from obsidian_tools.pipelines.diagnose_reports_pipeline import (
    run_diagnose_pipeline,
    run_markdown_reports_pipeline,
)
from obsidian_tools.pipelines.export_pipeline import (
    run_export_folder_pipeline,
    run_export_note_pipeline,
)
from obsidian_tools.pipelines.runner import PipelineData
from obsidian_tools.pipelines.vault_reports_pipeline import (
    run_blocked_notes_pipeline,
    run_exportable_notes_pipeline,
    run_json_report_pipeline,
    run_missing_pipeline,
    run_orphans_pipeline,
    run_summary_pipeline,
)


def print_counter(title: str, values: dict[str, int], limit: int) -> None:
    print(title)
    print("-" * len(title))
    for key, count in list(values.items())[:limit]:
        print(f"{key}: {count}")
    if len(values) > limit:
        print(f"... {len(values) - limit} autres")
    print()


def print_pipeline_errors(result: PipelineData) -> None:
    for error in result.errors:
        print(f"Erreur : {error}")


def print_diagnosis(diagnosis: dict[str, object]) -> None:
    summary = diagnosis["summary"]
    assert isinstance(summary, dict)

    print("Diagnostic du vault")
    print("-------------------")
    print(f"Notes Markdown       : {summary['notes']}")
    print(f"Fichiers médias      : {summary['media']}")
    print(f"Médias référencés    : {summary['referenced_media']}")
    print(f"Médias orphelins     : {summary['orphan_media']}")
    print(f"Références manquantes: {summary['missing_references']}")
    print(f"Références ambiguës  : {summary['ambiguous_references']}")
    print(f"Médias invalides     : {summary['invalid_media_references']}")
    print()

    print_counter(
        "Références manquantes par dossier",
        diagnosis["missing_by_folder"],
        20,
    )
    print_counter("Références manquantes par type", diagnosis["missing_by_kind"], 20)
    print_counter(
        "Références manquantes par catégorie",
        diagnosis["missing_by_category"],
        20,
    )
    print_counter("Médias orphelins par dossier", diagnosis["orphan_by_folder"], 20)

    print("Exemples de références manquantes")
    print("---------------------------------")
    for item in diagnosis["missing_samples"]:
        print(f"{item['note']} -> {item['raw']} [{item['category']}]")
    print()

    print("Exemples de références ambiguës")
    print("-------------------------------")
    for item in diagnosis["ambiguous_samples"]:
        print(f"{item['note']} -> {item['raw']}")
        print(f"  choisi: {item['chosen']}")
        print(f"  candidats: {len(item['candidates'])}")
    print()


def run_diagnose_command(
    vault_root: Path,
    media_extensions: set[str],
    output: Path | None,
    limit: int,
) -> int:
    context = AppContext(
        vault_root=vault_root,
        output_path=output,
        media_extensions=media_extensions,
        limit=limit,
    )
    result = run_diagnose_pipeline(context)
    if not result.ok:
        print_pipeline_errors(result)
        return 2

    diagnosis = result.payload.get("diagnosis")
    if not isinstance(diagnosis, dict):
        print("Erreur : diagnostic absent")
        return 2

    print_diagnosis(diagnosis)
    output_path = result.payload.get("diagnosis_output_path")
    if output_path is not None:
        print(f"Diagnostic JSON écrit : {output_path}")
    return 0


def run_markdown_reports_command(
    vault_root: Path,
    media_extensions: set[str],
    output_dir: Path,
    limit: int,
) -> int:
    context = AppContext(
        vault_root=vault_root,
        output_dir=output_dir,
        media_extensions=media_extensions,
        limit=limit,
    )
    result = run_markdown_reports_pipeline(context)
    if not result.ok:
        print_pipeline_errors(result)
        return 2

    print(f"Rapports Markdown écrits dans : {output_dir}")
    return 0


def run_summary_command(vault_root: Path, media_extensions: set[str]) -> int:
    context = AppContext(vault_root=vault_root, media_extensions=media_extensions)
    result = run_summary_pipeline(context)
    if not result.ok:
        print_pipeline_errors(result)
        return 2

    summary = result.payload.get("summary")
    if not isinstance(summary, dict):
        print("Erreur : résumé absent")
        return 2

    print("Résumé du vault")
    print("---------------")
    print(f"Notes Markdown       : {summary['notes']}")
    print(f"Fichiers médias      : {summary['media']}")
    print(f"Médias référencés    : {summary['referenced_media']}")
    print(f"Médias orphelins     : {summary['orphan_media']}")
    print(f"Références manquantes: {summary['missing_references']}")
    print(f"Références ambiguës  : {summary['ambiguous_references']}")
    return 0


def run_report_command(
    vault_root: Path,
    media_extensions: set[str],
    output: Path,
) -> int:
    context = AppContext(
        vault_root=vault_root,
        media_extensions=media_extensions,
        output_path=output,
    )
    result = run_json_report_pipeline(context)
    if not result.ok:
        print_pipeline_errors(result)
        return 2

    print(f"Rapport écrit : {output}")
    return 0


def print_limited_lines(
    lines: list[str],
    limit: int | None,
    overflow_message: str,
) -> None:
    selected = lines if limit is None else lines[:limit]
    for line in selected:
        print(line)
    if limit is not None and len(lines) > limit:
        print(overflow_message.format(count=len(lines) - limit))


def run_orphans_command(
    vault_root: Path,
    media_extensions: set[str],
    limit: int | None,
) -> int:
    context = AppContext(
        vault_root=vault_root,
        media_extensions=media_extensions,
        limit=limit,
    )
    result = run_orphans_pipeline(context)
    if not result.ok:
        print_pipeline_errors(result)
        return 2

    lines = result.payload.get("orphans")
    if not isinstance(lines, list):
        print("Erreur : liste des médias orphelins absente")
        return 2
    print_limited_lines(lines, limit, "... {count} autres médias orphelins")
    return 0


def run_missing_command(
    vault_root: Path,
    media_extensions: set[str],
    limit: int | None,
) -> int:
    context = AppContext(
        vault_root=vault_root,
        media_extensions=media_extensions,
        limit=limit,
    )
    result = run_missing_pipeline(context)
    if not result.ok:
        print_pipeline_errors(result)
        return 2

    lines = result.payload.get("missing")
    if not isinstance(lines, list):
        print("Erreur : liste des références manquantes absente")
        return 2
    print_limited_lines(lines, limit, "... {count} autres références manquantes")
    return 0


def run_exportable_notes_command(
    vault_root: Path,
    media_extensions: set[str],
    output: Path,
    limit: int | None,
) -> int:
    context = AppContext(
        vault_root=vault_root,
        media_extensions=media_extensions,
        output_path=output,
        limit=limit,
    )
    result = run_exportable_notes_pipeline(context)
    if not result.ok:
        print_pipeline_errors(result)
        return 2

    print(f"Liste des notes exportables écrite : {output}")
    return 0


def run_blocked_notes_command(
    vault_root: Path,
    media_extensions: set[str],
    output: Path,
) -> int:
    context = AppContext(
        vault_root=vault_root,
        media_extensions=media_extensions,
        output_path=output,
    )
    result = run_blocked_notes_pipeline(context)
    if not result.ok:
        print_pipeline_errors(result)
        return 2

    print(f"Liste des notes bloquées écrite : {output}")
    return 0


def print_pipeline_messages(result: PipelineData) -> None:
    for message in result.messages:
        print(message)


def run_export_note_command(
    vault_root: Path,
    media_extensions: set[str],
    note: str,
    output_dir: Path,
    dry_run: bool,
    rewrite_links: bool,
    portable_media_names: bool,
    overwrite: bool,
) -> int:
    context = AppContext(
        vault_root=vault_root,
        output_dir=output_dir,
        media_extensions=media_extensions,
        dry_run=dry_run,
        rewrite_links=rewrite_links,
        portable_media_names=portable_media_names,
        overwrite=overwrite,
    )
    result = run_export_note_pipeline(context, note)
    if not result.ok:
        print_pipeline_errors(result)
        return 2

    print_pipeline_messages(result)
    return 0


def run_export_folder_command(
    vault_root: Path,
    media_extensions: set[str],
    folder: str,
    output_dir: Path,
    dry_run: bool,
    rewrite_links: bool,
    include_blocked: bool,
    portable_media_names: bool,
    overwrite: bool,
) -> int:
    context = AppContext(
        vault_root=vault_root,
        output_dir=output_dir,
        media_extensions=media_extensions,
        dry_run=dry_run,
        rewrite_links=rewrite_links,
        include_blocked=include_blocked,
        portable_media_names=portable_media_names,
        overwrite=overwrite,
    )
    result = run_export_folder_pipeline(context, folder)
    if not result.ok:
        print_pipeline_errors(result)
        return 2

    print_pipeline_messages(result)
    return 0
