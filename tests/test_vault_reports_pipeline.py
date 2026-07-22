from __future__ import annotations

import json

from obsidian_tools.context import AppContext
from obsidian_tools.core.constants import DEFAULT_MEDIA_EXTENSIONS
from obsidian_tools.pipelines.vault_reports_pipeline import (
    run_blocked_notes_pipeline,
    run_exportable_notes_pipeline,
    run_json_report_pipeline,
    run_missing_pipeline,
    run_orphans_pipeline,
    run_summary_pipeline,
)


def build_sample_vault(tmp_path):
    vault = tmp_path / "vault"
    vault.mkdir()
    (vault / "note.md").write_text(
        "Image OK ![[image.png]]\nImage absente ![[missing.png]]\n",
        encoding="utf-8",
    )
    (vault / "image.png").write_bytes(b"\x89PNG\r\n\x1a\npayload")
    (vault / "orphan.pdf").write_bytes(b"%PDF-1.4\n")
    return vault


def context_for(vault, **kwargs):
    return AppContext(
        vault_root=vault,
        media_extensions=set(DEFAULT_MEDIA_EXTENSIONS),
        **kwargs,
    )


def test_summary_pipeline_returns_counts(tmp_path):
    vault = build_sample_vault(tmp_path)

    result = run_summary_pipeline(context_for(vault))

    assert result.ok
    assert result.payload["summary"] == {
        "notes": 1,
        "media": 2,
        "referenced_media": 1,
        "orphan_media": 1,
        "missing_references": 1,
        "ambiguous_references": 0,
    }


def test_json_report_pipeline_writes_report(tmp_path):
    vault = build_sample_vault(tmp_path)
    output = tmp_path / "report.json"

    result = run_json_report_pipeline(context_for(vault, output_path=output))

    assert result.ok
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert payload["summary"]["notes"] == 1
    assert payload["orphan_media"] == ["orphan.pdf"]


def test_orphans_and_missing_pipelines_return_limited_data_source(tmp_path):
    vault = build_sample_vault(tmp_path)

    orphans = run_orphans_pipeline(context_for(vault, limit=1))
    missing = run_missing_pipeline(context_for(vault, limit=1))

    assert orphans.ok
    assert missing.ok
    assert orphans.payload["orphans"] == ["orphan.pdf"]
    assert missing.payload["missing"] == ["note.md -> missing.png"]


def test_exportable_and_blocked_pipelines_write_reports(tmp_path):
    vault = build_sample_vault(tmp_path)
    exportable_output = tmp_path / "exportable.md"
    blocked_output = tmp_path / "blocked.md"

    exportable = run_exportable_notes_pipeline(
        context_for(vault, output_path=exportable_output, limit=None)
    )
    blocked = run_blocked_notes_pipeline(context_for(vault, output_path=blocked_output))

    assert exportable.ok
    assert blocked.ok
    assert "Notes bloquées" in exportable_output.read_text(encoding="utf-8")
    assert "missing.png" in blocked_output.read_text(encoding="utf-8")

