from __future__ import annotations

from obsidian_tools.context import AppContext
from obsidian_tools.core.constants import DEFAULT_MEDIA_EXTENSIONS
from obsidian_tools.pipelines.export_pipeline import (
    run_export_folder_pipeline,
    run_export_note_pipeline,
)


def context_for(vault, output, **kwargs):
    return AppContext(
        vault_root=vault,
        output_dir=output,
        media_extensions=set(DEFAULT_MEDIA_EXTENSIONS),
        **kwargs,
    )


def test_export_note_copies_note_and_media_with_rewritten_link(tmp_path):
    vault = tmp_path / "vault"
    output = tmp_path / "export"
    vault.mkdir()
    (vault / "note.md").write_text("Image ![[image.png]]\n", encoding="utf-8")
    (vault / "image.png").write_bytes(b"\x89PNG\r\n\x1a\npayload")

    result = run_export_note_pipeline(
        context_for(vault, output, rewrite_links=True),
        "note.md",
    )

    assert result.ok
    assert (output / "note.md").read_text(encoding="utf-8") == "Image ![](image.png)\n"
    assert (output / "image.png").exists()


def test_export_note_dry_run_does_not_copy(tmp_path):
    vault = tmp_path / "vault"
    output = tmp_path / "export"
    vault.mkdir()
    (vault / "note.md").write_text("Image ![[image.png]]\n", encoding="utf-8")
    (vault / "image.png").write_bytes(b"\x89PNG\r\n\x1a\npayload")

    result = run_export_note_pipeline(
        context_for(vault, output, dry_run=True, rewrite_links=True),
        "note.md",
    )

    assert result.ok
    assert not (output / "note.md").exists()
    assert any("DRY-RUN copy" in message for message in result.messages)
    assert any("DRY-RUN rewrite links" in message for message in result.messages)


def test_export_note_portable_media_name_starts_with_note_title(tmp_path):
    vault = tmp_path / "vault"
    output = tmp_path / "export"
    vault.mkdir()
    (vault / "Ma note spéciale.md").write_text(
        "Image ![[Capture écran.png]]\n",
        encoding="utf-8",
    )
    (vault / "Capture écran.png").write_bytes(b"\x89PNG\r\n\x1a\npayload")

    result = run_export_note_pipeline(
        context_for(vault, output, rewrite_links=True, portable_media_names=True),
        "Ma note spéciale.md",
    )

    assert result.ok
    media_files = list((output / "_media").iterdir())
    assert len(media_files) == 1
    assert media_files[0].name.startswith("ma-note-speciale--capture-ecran--")
    exported_text = (output / "Ma note spéciale.md").read_text(encoding="utf-8")
    assert "![](_media/ma-note-speciale--capture-ecran--" in exported_text


def test_export_folder_skips_blocked_notes_and_copies_support_files(tmp_path):
    vault = tmp_path / "vault"
    output = tmp_path / "export"
    folder = vault / "folder"
    folder.mkdir(parents=True)
    (folder / "valid.md").write_text("Image ![[image.png]]\n", encoding="utf-8")
    (folder / "blocked.md").write_text("Image ![[missing.png]]\n", encoding="utf-8")
    (folder / "view.base").write_text("support\n", encoding="utf-8")
    (vault / "image.png").write_bytes(b"\x89PNG\r\n\x1a\npayload")

    result = run_export_folder_pipeline(
        context_for(vault, output, rewrite_links=True),
        "folder",
    )

    assert result.ok
    assert (output / "folder" / "valid.md").exists()
    assert not (output / "folder" / "blocked.md").exists()
    assert (output / "folder" / "view.base").exists()
    assert any("Notes bloquées : 1" == message for message in result.messages)


def test_export_folder_include_blocked_exports_blocked_notes(tmp_path):
    vault = tmp_path / "vault"
    output = tmp_path / "export"
    folder = vault / "folder"
    folder.mkdir(parents=True)
    (folder / "blocked.md").write_text("Image ![[missing.png]]\n", encoding="utf-8")

    result = run_export_folder_pipeline(
        context_for(vault, output, include_blocked=True),
        "folder",
    )

    assert result.ok
    assert (output / "folder" / "blocked.md").exists()
