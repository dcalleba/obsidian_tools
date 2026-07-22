from __future__ import annotations

import hashlib
import os
import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote

from obsidian_tools.core.constants import HTML_IMG_RE, MARKDOWN_LINK_RE, WIKILINK_RE
from obsidian_tools.core.media import detect_media_suffix, is_image_path, is_invalid_media_path
from obsidian_tools.core.models import ResolvedReference, VaultIndex
from obsidian_tools.core.paths import iter_files, rel
from obsidian_tools.core.references import normalize_markdown_url, normalize_obsidian_target

SUPPORT_FILE_EXTENSIONS = {".base"}


@dataclass(frozen=True, slots=True)
class ExportOptions:
    dry_run: bool = False
    rewrite_links: bool = False
    portable_media_names: bool = False
    overwrite: bool = False
    include_blocked: bool = False


@dataclass(slots=True)
class ExportNotePlan:
    note: Path
    note_dest: Path
    resolved_items: list[ResolvedReference]
    media_dest_by_src: dict[Path, Path]
    unresolved_items: list[ResolvedReference]
    invalid_media: list[Path]


@dataclass(slots=True)
class ExportFolderPlan:
    folder_query: str
    notes: list[Path]
    valid_notes: list[Path]
    blocked_notes: list[Path]
    selected_notes: list[Path]
    support_files: list[Path]
    note_plans: list[ExportNotePlan]


def find_note(index: VaultIndex, query: str) -> Path:
    query_path = Path(query)

    if query_path.is_absolute() and query_path.exists():
        candidates = [query_path.resolve()]
    else:
        direct = (index.vault_root / query_path).resolve()
        if direct.exists():
            candidates = [direct]
        else:
            wanted = query_path.name
            if not wanted.endswith(".md"):
                wanted += ".md"
            candidates = [path for path in index.notes if path.name == wanted]

    if not candidates:
        raise FileNotFoundError(f"Note introuvable : {query}")

    if len(candidates) > 1:
        choices = "\n".join(f"- {rel(path, index.vault_root)}" for path in candidates[:20])
        raise RuntimeError(f"Nom de note ambigu : {query}\n{choices}")

    return candidates[0]


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()


def markdown_link_destination(path: Path) -> str:
    target = unicodedata.normalize("NFC", path.as_posix())
    return quote(target, safe="/:@")


def slugify_filename_stem(stem: str, max_length: int = 80) -> str:
    normalized = unicodedata.normalize("NFKD", stem)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^A-Za-z0-9]+", "-", ascii_text).strip("-").lower()
    slug = re.sub(r"-{2,}", "-", slug)
    return (slug or "media")[:max_length].strip("-") or "media"


def portable_media_destination(src: Path, note_dest: Path) -> Path:
    digest = sha256_file(src)[:8]
    suffix = detect_media_suffix(src) or src.suffix.lower()
    note_stem = slugify_filename_stem(note_dest.stem, max_length=60)
    media_stem = slugify_filename_stem(src.stem, max_length=50)
    return note_dest.parent / "_media" / f"{note_stem}--{media_stem}--{digest}{suffix}"


def export_media_destination(
    src: Path,
    output_dir: Path,
    vault_root: Path,
    note_dest: Path,
    portable_media_names: bool,
) -> Path:
    if portable_media_names:
        return portable_media_destination(src, note_dest)
    return output_dir / rel(src, vault_root)


def universal_media_link(
    media_path: Path,
    relative_url: str,
    label: str | None = None,
    force_embed: bool = False,
) -> str:
    if force_embed or is_image_path(media_path):
        return f"![]({relative_url})"

    text = label or media_path.name
    text = text.replace("[", "\\[").replace("]", "\\]")
    return f"[{text}]({relative_url})"


def rewrite_note_links_for_export(
    text: str,
    resolved_items: Sequence[ResolvedReference],
    note_dest: Path,
    media_dest_by_src: dict[Path, Path],
) -> tuple[str, int]:
    by_kind_and_target: dict[tuple[str, str], ResolvedReference] = {}
    for item in resolved_items:
        if item.resolved_path is None:
            continue
        by_kind_and_target[(item.reference.kind, item.reference.normalized_target)] = item

    rewrite_count = 0

    def relative_url_for(item: ResolvedReference) -> str:
        assert item.resolved_path is not None
        media_dest = media_dest_by_src[item.resolved_path.resolve()]
        relative_path = Path(os.path.relpath(media_dest, note_dest.parent))
        return markdown_link_destination(relative_path)

    def wikilink_replacer(match: re.Match[str]) -> str:
        nonlocal rewrite_count
        raw = match.group(1)
        target = normalize_obsidian_target(raw)
        item = by_kind_and_target.get(("wikilink", target))
        if item is None or item.resolved_path is None:
            return match.group(0)

        rewrite_count += 1
        return universal_media_link(
            item.resolved_path,
            relative_url_for(item),
            force_embed=item.reference.is_embed,
        )

    def markdown_replacer(match: re.Match[str]) -> str:
        nonlocal rewrite_count
        original = match.group(0)
        is_embed = original.startswith("!")
        label_match = re.match(r"!?\[([^\]]*)\]", original)
        label = label_match.group(1) if label_match else None
        raw = match.group(1)
        target = normalize_markdown_url(raw)
        item = by_kind_and_target.get(("markdown", target))
        if item is None or item.resolved_path is None:
            return original

        rewrite_count += 1
        if is_embed or is_image_path(item.resolved_path):
            return universal_media_link(
                item.resolved_path,
                relative_url_for(item),
                force_embed=True,
            )
        return universal_media_link(item.resolved_path, relative_url_for(item), label=label)

    def html_img_replacer(match: re.Match[str]) -> str:
        nonlocal rewrite_count
        raw = match.group(1)
        target = normalize_markdown_url(raw)
        item = by_kind_and_target.get(("html-img", target))
        if item is None or item.resolved_path is None:
            return match.group(0)

        rewrite_count += 1
        return universal_media_link(
            item.resolved_path,
            relative_url_for(item),
            force_embed=True,
        )

    rewritten = WIKILINK_RE.sub(wikilink_replacer, text)
    rewritten = MARKDOWN_LINK_RE.sub(markdown_replacer, rewritten)
    rewritten = HTML_IMG_RE.sub(html_img_replacer, rewritten)
    return rewritten, rewrite_count


def note_has_blocking_media_references(index: VaultIndex, note: Path) -> bool:
    for item in index.resolved_by_note.get(note, []):
        if item.status == "missing" or item.status.startswith("ambiguous"):
            return True
        if item.resolved_path is not None and is_invalid_media_path(item.resolved_path):
            return True
    return False


def find_notes_in_folder(index: VaultIndex, folder_query: str) -> list[Path]:
    folder = (index.vault_root / folder_query).resolve()
    if not folder.exists() or not folder.is_dir():
        raise FileNotFoundError(f"Dossier introuvable dans le vault : {folder_query}")

    return [note for note in index.notes if note == folder or folder in note.parents]


def find_support_files_in_folder(index: VaultIndex, folder_query: str) -> list[Path]:
    folder = (index.vault_root / folder_query).resolve()
    if not folder.exists() or not folder.is_dir():
        raise FileNotFoundError(f"Dossier introuvable dans le vault : {folder_query}")

    return sorted(
        path.resolve()
        for path in iter_files(folder)
        if path.suffix.lower() in SUPPORT_FILE_EXTENSIONS
    )


def build_export_note_plan(
    index: VaultIndex,
    note_query: str,
    output_dir: Path,
    options: ExportOptions,
) -> ExportNotePlan:
    note = find_note(index, note_query)
    output_dir = output_dir.resolve()
    note_dest = output_dir / rel(note, index.vault_root)
    resolved_items = list(index.resolved_by_note.get(note, []))
    media_dest_by_src: dict[Path, Path] = {}
    unresolved_items: list[ResolvedReference] = []
    invalid_media: list[Path] = []

    for item in resolved_items:
        if item.resolved_path is None:
            unresolved_items.append(item)
            continue

        src = item.resolved_path.resolve()
        if is_image_path(src) and detect_media_suffix(src) is None:
            invalid_media.append(src)

        media_dest_by_src[src] = export_media_destination(
            src,
            output_dir,
            index.vault_root,
            note_dest,
            options.portable_media_names,
        )

    return ExportNotePlan(
        note=note,
        note_dest=note_dest,
        resolved_items=resolved_items,
        media_dest_by_src=media_dest_by_src,
        unresolved_items=unresolved_items,
        invalid_media=invalid_media,
    )


def build_export_folder_plan(
    index: VaultIndex,
    folder_query: str,
    output_dir: Path,
    options: ExportOptions,
) -> ExportFolderPlan:
    notes = find_notes_in_folder(index, folder_query)
    support_files = find_support_files_in_folder(index, folder_query)
    valid_notes = [
        note for note in notes if not note_has_blocking_media_references(index, note)
    ]
    blocked_notes = [
        note for note in notes if note_has_blocking_media_references(index, note)
    ]
    selected_notes = notes if options.include_blocked else valid_notes
    note_plans = [
        build_export_note_plan(index, rel(note, index.vault_root), output_dir, options)
        for note in selected_notes
    ]

    return ExportFolderPlan(
        folder_query=folder_query,
        notes=notes,
        valid_notes=valid_notes,
        blocked_notes=blocked_notes,
        selected_notes=selected_notes,
        support_files=support_files,
        note_plans=note_plans,
    )
