from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import unquote, urlparse

from obsidian_tools.core.constants import (
    FRONTMATTER_RE,
    HTML_IMG_RE,
    MARKDOWN_LINK_RE,
    WIKILINK_RE,
)
from obsidian_tools.core.models import Reference


def normalize_obsidian_target(raw: str) -> str:
    target = raw.strip()

    if "|" in target:
        target = target.split("|", 1)[0]
    if "#" in target:
        target = target.split("#", 1)[0]

    return unquote(target.strip())


def normalize_markdown_url(raw: str) -> str:
    target = raw.strip().strip("<>")

    if target.startswith("file://"):
        parsed = urlparse(target)
        target = unquote(parsed.path)
    elif re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", target):
        return target

    if "#" in target:
        target = target.split("#", 1)[0]

    return unquote(target.strip())


def is_probably_media_target(target: str, media_extensions: set[str]) -> bool:
    if not target:
        return False

    parsed = urlparse(target)
    if parsed.scheme in {"http", "https", "mailto"} or parsed.netloc:
        return False

    return Path(target).suffix.lower() in media_extensions


def extract_frontmatter_references(
    note: Path,
    text: str,
    media_extensions: set[str],
) -> list[Reference]:
    match = FRONTMATTER_RE.match(text)
    if not match:
        return []

    refs: list[Reference] = []
    for token in re.findall(r"[\w ./\\@()\-]+\.[A-Za-z0-9]{2,5}", match.group(1)):
        target = normalize_obsidian_target(token)
        if is_probably_media_target(target, media_extensions):
            refs.append(
                Reference(
                    source_note=note,
                    raw=token,
                    normalized_target=target,
                    is_embed=False,
                    kind="frontmatter",
                )
            )
    return refs


def extract_references(
    note: Path,
    text: str,
    media_extensions: set[str],
) -> list[Reference]:
    refs: list[Reference] = []

    for match in WIKILINK_RE.finditer(text):
        raw_target = match.group(1)
        normalized = normalize_obsidian_target(raw_target)
        if is_probably_media_target(normalized, media_extensions):
            refs.append(
                Reference(
                    source_note=note,
                    raw=raw_target,
                    normalized_target=normalized,
                    is_embed=match.group(0).startswith("!"),
                    kind="wikilink",
                )
            )

    for match in MARKDOWN_LINK_RE.finditer(text):
        raw_target = match.group(1)
        normalized = normalize_markdown_url(raw_target)
        if is_probably_media_target(normalized, media_extensions):
            refs.append(
                Reference(
                    source_note=note,
                    raw=raw_target,
                    normalized_target=normalized,
                    is_embed=match.group(0).startswith("!"),
                    kind="markdown",
                )
            )

    for match in HTML_IMG_RE.finditer(text):
        raw_target = match.group(1)
        normalized = normalize_markdown_url(raw_target)
        if is_probably_media_target(normalized, media_extensions):
            refs.append(
                Reference(
                    source_note=note,
                    raw=raw_target,
                    normalized_target=normalized,
                    is_embed=True,
                    kind="html-img",
                )
            )

    refs.extend(extract_frontmatter_references(note, text, media_extensions))
    return refs

