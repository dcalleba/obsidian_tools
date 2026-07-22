from __future__ import annotations

import shutil
from pathlib import Path

from obsidian_tools.core.exporting import (
    ExportFolderPlan,
    ExportNotePlan,
    ExportOptions,
    rewrite_note_links_for_export,
)
from obsidian_tools.core.paths import rel
from obsidian_tools.io.vault_reader import read_text_lossy


def safe_copy(
    src: Path,
    dst: Path,
    options: ExportOptions,
    messages: list[str],
) -> bool:
    if dst.exists() and not options.overwrite:
        action = "DRY-RUN skip existing" if options.dry_run else "SKIP existing"
        messages.append(f"{action} {dst}")
        return False

    if options.dry_run:
        action = "DRY-RUN overwrite" if dst.exists() else "DRY-RUN copy"
        messages.append(f"{action} {src} -> {dst}")
        return False

    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    return True


def export_note_plan(
    plan: ExportNotePlan,
    vault_root: Path,
    options: ExportOptions,
) -> dict[str, object]:
    messages: list[str] = []
    copied: set[Path] = set()
    skipped: set[Path] = set()
    handled: set[Path] = set()

    note_copied = safe_copy(plan.note, plan.note_dest, options, messages)

    for item in plan.unresolved_items:
        messages.append(
            f"WARN unresolved {item.status}: "
            f"{rel(plan.note, vault_root)} -> {item.reference.raw}"
        )

    for invalid_path in plan.invalid_media:
        messages.append(
            f"WARN media illisible ou format non reconnu : {rel(invalid_path, vault_root)}"
        )

    for src, media_dest in plan.media_dest_by_src.items():
        if src in handled:
            continue
        if safe_copy(src, media_dest, options, messages):
            copied.add(src)
        else:
            skipped.add(src)
        handled.add(src)

    rewrite_count = 0
    if options.rewrite_links:
        if options.dry_run:
            messages.append(f"DRY-RUN rewrite links in {plan.note_dest}")
        elif not note_copied:
            messages.append(
                f"SKIP rewrite links in existing note without --overwrite: {plan.note_dest}"
            )
        else:
            original_text = read_text_lossy(plan.note)
            rewritten_text, rewrite_count = rewrite_note_links_for_export(
                original_text,
                plan.resolved_items,
                plan.note_dest,
                plan.media_dest_by_src,
            )
            plan.note_dest.write_text(rewritten_text, encoding="utf-8")
            messages.append(f"Liens réécrits dans la copie : {rewrite_count}")

    messages.append(f"Note exportée : {rel(plan.note, vault_root)}")
    messages.append(f"Médias copiés : {len(copied)}")
    if skipped:
        messages.append(f"Médias ignorés car déjà existants : {len(skipped)}")

    return {
        "messages": messages,
        "note_copied": note_copied,
        "copied_media": copied,
        "skipped_media": skipped,
        "rewrite_count": rewrite_count,
    }


def export_support_files(
    files: list[Path],
    output_dir: Path,
    vault_root: Path,
    options: ExportOptions,
    messages: list[str],
) -> int:
    copied = 0
    for src in files:
        dst = output_dir / rel(src, vault_root)
        if safe_copy(src, dst, options, messages):
            copied += 1
    return copied


def export_folder_plan(
    plan: ExportFolderPlan,
    output_dir: Path,
    vault_root: Path,
    options: ExportOptions,
) -> dict[str, object]:
    messages: list[str] = []
    total_media = 0

    for note_plan in plan.note_plans:
        result = export_note_plan(note_plan, vault_root, options)
        messages.extend(result["messages"])
        total_media += len(
            {
                item.resolved_path
                for item in note_plan.resolved_items
                if item.resolved_path is not None
            }
        )

    copied_support_files = export_support_files(
        plan.support_files,
        output_dir.resolve(),
        vault_root,
        options,
        messages,
    )

    return {
        "messages": messages,
        "total_media": total_media,
        "copied_support_files": copied_support_files,
    }

