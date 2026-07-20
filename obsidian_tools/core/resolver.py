from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from collections.abc import Sequence
from pathlib import Path

from obsidian_tools.core.models import Reference, ResolvedReference


def build_media_index(media_files: Sequence[Path]) -> dict[str, list[Path]]:
    by_name: dict[str, list[Path]] = defaultdict(list)
    for path in media_files:
        for name in {
            path.name,
            unicodedata.normalize("NFC", path.name),
            unicodedata.normalize("NFD", path.name),
        }:
            by_name[name].append(path)
    return dict(by_name)


def resolve_reference(
    vault_root: Path,
    ref: Reference,
    media_by_name: dict[str, list[Path]],
) -> ResolvedReference:
    target = ref.normalized_target

    if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", target):
        return ResolvedReference(ref, None, (), "external")

    target_path = Path(target)

    if target_path.is_absolute() and target_path.exists():
        resolved = target_path.resolve()
        return ResolvedReference(ref, resolved, (resolved,), "resolved-absolute")

    relative_to_note = (ref.source_note.parent / target_path).resolve()
    if relative_to_note.exists():
        return ResolvedReference(
            ref,
            relative_to_note,
            (relative_to_note,),
            "resolved-relative-to-note",
        )

    relative_to_vault = (vault_root / target_path).resolve()
    if relative_to_vault.exists():
        return ResolvedReference(
            ref,
            relative_to_vault,
            (relative_to_vault,),
            "resolved-relative-to-vault",
        )

    basename = target_path.name
    candidate_names = {
        basename,
        unicodedata.normalize("NFC", basename),
        unicodedata.normalize("NFD", basename),
    }
    candidates = sorted(
        {p.resolve() for name in candidate_names for p in media_by_name.get(name, [])}
    )

    if len(candidates) == 1:
        return ResolvedReference(ref, candidates[0], tuple(candidates), "resolved-by-name")

    if len(candidates) > 1:
        source_parts = ref.source_note.parent.resolve().parts

        def score(path: Path) -> tuple[int, int]:
            media_parts = path.parent.resolve().parts
            common = sum(1 for left, right in zip(source_parts, media_parts) if left == right)
            distance = abs(len(source_parts) - len(media_parts))
            return common, -distance

        best = sorted(candidates, key=score, reverse=True)[0]
        return ResolvedReference(ref, best, tuple(candidates), "ambiguous-chosen-nearest")

    return ResolvedReference(ref, None, (), "missing")

