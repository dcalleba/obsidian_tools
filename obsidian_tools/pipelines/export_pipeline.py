from __future__ import annotations

from pathlib import Path

from obsidian_tools.context import AppContext
from obsidian_tools.core.exporting import (
    ExportOptions,
    build_export_folder_plan,
    build_export_note_plan,
)
from obsidian_tools.core.models import VaultIndex
from obsidian_tools.core.paths import rel
from obsidian_tools.io.export_writer import export_folder_plan, export_note_plan
from obsidian_tools.io.vault_reader import build_vault_index, validate_vault
from obsidian_tools.pipelines.runner import PipelineData, run_pipeline


def export_options_from_context(context: AppContext) -> ExportOptions:
    return ExportOptions(
        dry_run=context.dry_run,
        rewrite_links=context.rewrite_links,
        portable_media_names=context.portable_media_names,
        overwrite=context.overwrite,
        include_blocked=context.include_blocked,
    )


def add_export_note_intro(data: PipelineData, context: AppContext) -> PipelineData:
    data.messages.append("Mode export copie : les fichiers sources ne sont pas modifiés.")
    if context.dry_run:
        data.messages.append("Simulation active : aucune copie ne sera effectuée.")
    if context.rewrite_links:
        data.messages.append(
            "Réécriture active : les liens de la copie seront convertis en Markdown universel."
        )
    if context.portable_media_names:
        data.messages.append(
            "Noms médias portables : les médias copiés seront renommés en ASCII dans _media/."
        )
    if context.overwrite:
        data.messages.append(
            "Écrasement actif : les fichiers existants dans la sortie pourront être remplacés."
        )
    data.messages.append("")
    return data


def add_export_folder_intro(data: PipelineData, context: AppContext) -> PipelineData:
    data.messages.append("Export de dossier en mode copie : les fichiers sources ne sont pas modifiés.")
    if context.dry_run:
        data.messages.append("Simulation active : aucune copie ne sera effectuée.")
    if context.rewrite_links:
        data.messages.append(
            "Réécriture active : les liens des copies seront convertis en Markdown universel."
        )
    if context.portable_media_names:
        data.messages.append(
            "Noms médias portables : les médias copiés seront renommés en ASCII dans _media/."
        )
    if context.overwrite:
        data.messages.append(
            "Écrasement actif : les fichiers existants dans la sortie pourront être remplacés."
        )
    data.messages.append("")
    return data


def build_export_note_plan_step(data: PipelineData, context: AppContext) -> PipelineData:
    index = data.payload.get("index")
    note_query = data.payload.get("note_query")
    if not isinstance(index, VaultIndex):
        data.errors.append("Impossible de préparer l'export : index absent")
        return data
    if not isinstance(note_query, str):
        data.errors.append("Impossible de préparer l'export : note absente")
        return data
    if context.output_dir is None:
        data.errors.append("Impossible de préparer l'export : output_dir absent")
        return data

    try:
        plan = build_export_note_plan(
            index,
            note_query,
            context.output_dir,
            export_options_from_context(context),
        )
    except (FileNotFoundError, RuntimeError) as exc:
        data.errors.append(str(exc))
        return data

    data.payload["export_note_plan"] = plan
    return data


def write_export_note_step(data: PipelineData, context: AppContext) -> PipelineData:
    index = data.payload.get("index")
    plan = data.payload.get("export_note_plan")
    if not isinstance(index, VaultIndex) or plan is None:
        data.errors.append("Impossible d'exécuter l'export : plan absent")
        return data

    result = export_note_plan(plan, index.vault_root, export_options_from_context(context))
    data.payload["export_note_result"] = result
    data.messages.extend(result["messages"])
    return data


def build_export_folder_plan_step(data: PipelineData, context: AppContext) -> PipelineData:
    index = data.payload.get("index")
    folder_query = data.payload.get("folder_query")
    if not isinstance(index, VaultIndex):
        data.errors.append("Impossible de préparer l'export de dossier : index absent")
        return data
    if not isinstance(folder_query, str):
        data.errors.append("Impossible de préparer l'export de dossier : dossier absent")
        return data
    if context.output_dir is None:
        data.errors.append("Impossible de préparer l'export de dossier : output_dir absent")
        return data

    try:
        plan = build_export_folder_plan(
            index,
            folder_query,
            context.output_dir,
            export_options_from_context(context),
        )
    except FileNotFoundError as exc:
        data.errors.append(str(exc))
        return data

    data.payload["export_folder_plan"] = plan
    data.messages.append(f"Dossier source : {folder_query}")
    data.messages.append(f"Notes trouvées : {len(plan.notes)}")
    data.messages.append(f"Notes valides : {len(plan.valid_notes)}")
    data.messages.append(f"Notes bloquées : {len(plan.blocked_notes)}")
    data.messages.append(f"Notes exportées : {len(plan.selected_notes)}")
    data.messages.append(f"Fichiers .base trouvés : {len(plan.support_files)}")
    data.messages.append("")
    return data


def write_export_folder_step(data: PipelineData, context: AppContext) -> PipelineData:
    index = data.payload.get("index")
    plan = data.payload.get("export_folder_plan")
    if not isinstance(index, VaultIndex) or plan is None:
        data.errors.append("Impossible d'exécuter l'export de dossier : plan absent")
        return data
    if context.output_dir is None:
        data.errors.append("Impossible d'exécuter l'export de dossier : output_dir absent")
        return data

    result = export_folder_plan(
        plan,
        context.output_dir,
        index.vault_root,
        export_options_from_context(context),
    )
    data.payload["export_folder_result"] = result
    data.messages.extend(result["messages"])

    if plan.blocked_notes and not context.include_blocked:
        data.messages.append("")
        data.messages.append("Notes ignorées car non valides :")
        for note in plan.blocked_notes[:50]:
            data.messages.append(f"- {rel(note, index.vault_root)}")
        if len(plan.blocked_notes) > 50:
            data.messages.append(f"... {len(plan.blocked_notes) - 50} autres")

    data.messages.append("")
    data.messages.append(
        "Export terminé : "
        f"{len(plan.selected_notes)} notes, "
        f"{result['total_media']} médias référencés copiables, "
        f"{result['copied_support_files']} fichiers .base copiés."
    )
    return data


def run_export_note_pipeline(
    context: AppContext,
    note_query: str,
) -> PipelineData:
    return run_pipeline(
        context,
        [
            add_export_note_intro,
            validate_vault,
            build_vault_index,
            build_export_note_plan_step,
            write_export_note_step,
        ],
        initial_data=PipelineData(payload={"note_query": note_query}),
    )


def run_export_folder_pipeline(
    context: AppContext,
    folder_query: str,
) -> PipelineData:
    return run_pipeline(
        context,
        [
            add_export_folder_intro,
            validate_vault,
            build_vault_index,
            build_export_folder_plan_step,
            write_export_folder_step,
        ],
        initial_data=PipelineData(payload={"folder_query": folder_query}),
    )

