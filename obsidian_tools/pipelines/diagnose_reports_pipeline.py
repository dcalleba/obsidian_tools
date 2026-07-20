from __future__ import annotations

from obsidian_tools.context import AppContext
from obsidian_tools.core.diagnosis import build_diagnosis
from obsidian_tools.core.models import VaultIndex
from obsidian_tools.io.report_writer import write_diagnosis_json, write_markdown_reports
from obsidian_tools.io.vault_reader import build_vault_index, validate_vault
from obsidian_tools.pipelines.runner import PipelineData, run_pipeline


def build_diagnosis_payload(data: PipelineData, context: AppContext) -> PipelineData:
    index = data.payload.get("index")
    if not isinstance(index, VaultIndex):
        data.errors.append("Impossible de construire le diagnostic : index absent")
        return data

    data.payload["diagnosis"] = build_diagnosis(index, context.limit)
    data.messages.append("Diagnostic construit")
    return data


def write_diagnosis_json_if_requested(
    data: PipelineData,
    context: AppContext,
) -> PipelineData:
    if context.output_path is None:
        return data

    diagnosis = data.payload.get("diagnosis")
    if not isinstance(diagnosis, dict):
        data.errors.append("Impossible d'écrire le diagnostic JSON : payload absent")
        return data

    write_diagnosis_json(diagnosis, context.output_path)
    data.payload["diagnosis_output_path"] = context.output_path
    data.messages.append(f"Diagnostic JSON écrit : {context.output_path}")
    return data


def write_markdown_reports_step(data: PipelineData, context: AppContext) -> PipelineData:
    index = data.payload.get("index")
    if not isinstance(index, VaultIndex):
        data.errors.append("Impossible d'écrire les rapports Markdown : index absent")
        return data
    if context.output_dir is None:
        data.errors.append("Impossible d'écrire les rapports Markdown : output_dir absent")
        return data

    written_paths = write_markdown_reports(index, context.output_dir, context.limit or 100)
    data.payload["written_paths"] = written_paths
    data.messages.append(f"Rapports Markdown écrits dans : {context.output_dir}")
    return data


def run_diagnose_pipeline(context: AppContext) -> PipelineData:
    return run_pipeline(
        context=context,
        steps=[
            validate_vault,
            build_vault_index,
            build_diagnosis_payload,
            write_diagnosis_json_if_requested,
        ],
    )


def run_markdown_reports_pipeline(context: AppContext) -> PipelineData:
    return run_pipeline(
        context=context,
        steps=[
            validate_vault,
            build_vault_index,
            build_diagnosis_payload,
            write_markdown_reports_step,
        ],
    )

