from __future__ import annotations

from obsidian_tools.context import AppContext
from obsidian_tools.core.export_analysis import blocked_notes_markdown, exportable_notes_markdown
from obsidian_tools.core.models import VaultIndex
from obsidian_tools.core.paths import rel
from obsidian_tools.core.vault_reports import (
    build_json_report,
    build_summary,
    missing_references,
    orphan_media,
)
from obsidian_tools.io.report_writer import (
    write_blocked_notes_report,
    write_exportable_notes_report,
    write_json_report,
)
from obsidian_tools.io.vault_reader import build_vault_index, validate_vault
from obsidian_tools.pipelines.runner import PipelineData, run_pipeline


def _index_from_data(data: PipelineData) -> VaultIndex | None:
    index = data.payload.get("index")
    return index if isinstance(index, VaultIndex) else None


def build_summary_payload(data: PipelineData, _context: AppContext) -> PipelineData:
    index = _index_from_data(data)
    if index is None:
        data.errors.append("Impossible de construire le résumé : index absent")
        return data

    data.payload["summary"] = build_summary(index)
    return data


def build_json_report_payload(data: PipelineData, _context: AppContext) -> PipelineData:
    index = _index_from_data(data)
    if index is None:
        data.errors.append("Impossible de construire le rapport JSON : index absent")
        return data

    data.payload["json_report"] = build_json_report(index)
    return data


def write_json_report_step(data: PipelineData, context: AppContext) -> PipelineData:
    if context.output_path is None:
        data.errors.append("Impossible d'écrire le rapport JSON : output_path absent")
        return data

    report = data.payload.get("json_report")
    if not isinstance(report, dict):
        data.errors.append("Impossible d'écrire le rapport JSON : payload absent")
        return data

    write_json_report(report, context.output_path)
    data.payload["report_output_path"] = context.output_path
    return data


def build_orphans_payload(data: PipelineData, _context: AppContext) -> PipelineData:
    index = _index_from_data(data)
    if index is None:
        data.errors.append("Impossible de lister les médias orphelins : index absent")
        return data

    data.payload["orphans"] = [rel(path, index.vault_root) for path in orphan_media(index)]
    return data


def build_missing_payload(data: PipelineData, _context: AppContext) -> PipelineData:
    index = _index_from_data(data)
    if index is None:
        data.errors.append("Impossible de lister les références manquantes : index absent")
        return data

    data.payload["missing"] = [
        f"{rel(item.reference.source_note, index.vault_root)} -> {item.reference.raw}"
        for item in missing_references(index)
    ]
    return data


def build_exportable_markdown_payload(data: PipelineData, context: AppContext) -> PipelineData:
    index = _index_from_data(data)
    if index is None:
        data.errors.append("Impossible de construire la liste exportable : index absent")
        return data

    data.payload["exportable_markdown"] = exportable_notes_markdown(index, context.limit)
    return data


def write_exportable_report_step(data: PipelineData, context: AppContext) -> PipelineData:
    index = _index_from_data(data)
    if index is None:
        data.errors.append("Impossible d'écrire la liste exportable : index absent")
        return data
    if context.output_path is None:
        data.errors.append("Impossible d'écrire la liste exportable : output_path absent")
        return data

    write_exportable_notes_report(index, context.output_path, context.limit)
    data.payload["exportable_output_path"] = context.output_path
    return data


def build_blocked_markdown_payload(data: PipelineData, _context: AppContext) -> PipelineData:
    index = _index_from_data(data)
    if index is None:
        data.errors.append("Impossible de construire la liste bloquée : index absent")
        return data

    data.payload["blocked_markdown"] = blocked_notes_markdown(index)
    return data


def write_blocked_report_step(data: PipelineData, context: AppContext) -> PipelineData:
    index = _index_from_data(data)
    if index is None:
        data.errors.append("Impossible d'écrire la liste bloquée : index absent")
        return data
    if context.output_path is None:
        data.errors.append("Impossible d'écrire la liste bloquée : output_path absent")
        return data

    write_blocked_notes_report(index, context.output_path)
    data.payload["blocked_output_path"] = context.output_path
    return data


def run_summary_pipeline(context: AppContext) -> PipelineData:
    return run_pipeline(context, [validate_vault, build_vault_index, build_summary_payload])


def run_json_report_pipeline(context: AppContext) -> PipelineData:
    return run_pipeline(
        context,
        [
            validate_vault,
            build_vault_index,
            build_json_report_payload,
            write_json_report_step,
        ],
    )


def run_orphans_pipeline(context: AppContext) -> PipelineData:
    return run_pipeline(context, [validate_vault, build_vault_index, build_orphans_payload])


def run_missing_pipeline(context: AppContext) -> PipelineData:
    return run_pipeline(context, [validate_vault, build_vault_index, build_missing_payload])


def run_exportable_notes_pipeline(context: AppContext) -> PipelineData:
    return run_pipeline(
        context,
        [
            validate_vault,
            build_vault_index,
            build_exportable_markdown_payload,
            write_exportable_report_step,
        ],
    )


def run_blocked_notes_pipeline(context: AppContext) -> PipelineData:
    return run_pipeline(
        context,
        [
            validate_vault,
            build_vault_index,
            build_blocked_markdown_payload,
            write_blocked_report_step,
        ],
    )

