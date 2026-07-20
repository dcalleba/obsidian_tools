from __future__ import annotations

import json

from obsidian_tools.context import AppContext
from obsidian_tools.core.constants import DEFAULT_MEDIA_EXTENSIONS
from obsidian_tools.pipelines.diagnose_reports_pipeline import (
    run_diagnose_pipeline,
    run_markdown_reports_pipeline,
)


def test_diagnose_pipeline_builds_diagnosis_and_writes_json(tmp_path):
    vault = tmp_path / "vault"
    vault.mkdir()
    (vault / "note.md").write_text(
        "Image OK ![[image.png]]\nImage absente ![[missing.png]]\n",
        encoding="utf-8",
    )
    (vault / "image.png").write_bytes(b"\x89PNG\r\n\x1a\npayload")
    (vault / "orphan.pdf").write_bytes(b"%PDF-1.4\n")
    output = tmp_path / "diagnosis.json"

    result = run_diagnose_pipeline(
        AppContext(
            vault_root=vault,
            output_path=output,
            media_extensions=set(DEFAULT_MEDIA_EXTENSIONS),
            limit=10,
        )
    )

    assert result.ok
    diagnosis = result.payload["diagnosis"]
    assert diagnosis["summary"]["notes"] == 1
    assert diagnosis["summary"]["media"] == 2
    assert diagnosis["summary"]["referenced_media"] == 1
    assert diagnosis["summary"]["orphan_media"] == 1
    assert diagnosis["summary"]["missing_references"] == 1
    assert output.exists()
    assert json.loads(output.read_text(encoding="utf-8"))["summary"]["notes"] == 1


def test_markdown_reports_pipeline_writes_expected_reports(tmp_path):
    vault = tmp_path / "vault"
    output_dir = tmp_path / "diagnostics"
    vault.mkdir()
    (vault / "note.md").write_text("Image absente ![[missing.png]]\n", encoding="utf-8")

    result = run_markdown_reports_pipeline(
        AppContext(
            vault_root=vault,
            output_dir=output_dir,
            media_extensions=set(DEFAULT_MEDIA_EXTENSIONS),
            limit=5,
        )
    )

    assert result.ok
    assert (output_dir / "00_resume.md").exists()
    assert (output_dir / "08_notes_bloquees_a_corriger_ou_jeter.md").exists()
    assert "missing.png" in (output_dir / "01_references_manquantes.md").read_text(
        encoding="utf-8"
    )

