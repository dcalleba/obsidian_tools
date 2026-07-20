from __future__ import annotations

from pathlib import Path

from obsidian_tools.context import AppContext
from obsidian_tools.pipelines.diagnose_reports_pipeline import (
    run_diagnose_pipeline,
    run_markdown_reports_pipeline,
)
from obsidian_tools.pipelines.runner import PipelineData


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

