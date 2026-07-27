#!/usr/bin/env python3
"""Trie les titres Markdown et les listes de taches d'une note Obsidian."""

from __future__ import annotations

import argparse
import re
import sys
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Sequence

HEADING_RE = re.compile(r"^(?P<marks>#{1,6})\s+(?P<title>.*?)\s*$")
TASK_RE = re.compile(
    r"^(?P<prefix>\s*[-*+]\s+\[[ xX]\]\s+)"
    r"(?P<label>.*?)(?P<newline>\r?\n?)$"
)
CHECKED_TASK_RE = re.compile(r"^\s*[-*+]\s+\[[xX]\]\s+")
DEFAULT_COURSES_DIR = Path("/Users/danielcallebaut/OBSI_COCKPIT/05 Courses")
DEFAULT_SOURCE_NAME = "Delhaize.md"
SELECTION_COPY_NAME = "Delhaize_select.md"
COURSES_COPY_NAME = "Delhaize_courses.md"


@dataclass
class MarkdownNode:
    level: int
    heading_line: str | None = None
    title: str = ""
    content: list[str] = field(default_factory=list)
    children: list["MarkdownNode"] = field(default_factory=list)


def normalize_sort_text(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text)
    without_accents = "".join(
        character for character in normalized if not unicodedata.combining(character)
    )
    return without_accents.casefold().strip()


def natural_sort_key(text: str) -> tuple[tuple[int, int | str], ...]:
    normalized = normalize_sort_text(text)
    parts = re.split(r"(\d+)", normalized)
    key: list[tuple[int, int | str]] = []
    for part in parts:
        if not part:
            continue
        if part.isdigit():
            key.append((0, int(part)))
        else:
            key.append((1, part))
    return tuple(key)


def task_sort_key(line: str) -> tuple[tuple[int, int | str], ...]:
    match = TASK_RE.match(line)
    if not match:
        return natural_sort_key(line)
    return natural_sort_key(match.group("label"))


def sort_task_runs(lines: list[str]) -> list[str]:
    sorted_lines: list[str] = []
    index = 0

    while index < len(lines):
        if not TASK_RE.match(lines[index]):
            sorted_lines.append(lines[index])
            index += 1
            continue

        start = index
        while index < len(lines) and TASK_RE.match(lines[index]):
            index += 1
        sorted_lines.extend(sorted(lines[start:index], key=task_sort_key))

    return sorted_lines


def parse_markdown_tree(text: str) -> MarkdownNode:
    root = MarkdownNode(level=0)
    stack = [root]

    for line in text.splitlines(keepends=True):
        match = HEADING_RE.match(line.rstrip("\r\n"))
        if not match:
            stack[-1].content.append(line)
            continue

        level = len(match.group("marks"))
        while stack[-1].level >= level:
            stack.pop()

        node = MarkdownNode(level=level, heading_line=line, title=match.group("title"))
        stack[-1].children.append(node)
        stack.append(node)

    return root


def render_markdown_tree(node: MarkdownNode) -> list[str]:
    lines: list[str] = []
    if node.heading_line is not None:
        lines.append(node.heading_line)

    lines.extend(sort_task_runs(node.content))

    for child in sorted(
        node.children,
        key=lambda child_node: natural_sort_key(child_node.title),
    ):
        lines.extend(render_markdown_tree(child))

    return lines


def render_checked_tasks_tree(node: MarkdownNode) -> list[str]:
    content = [line for line in node.content if CHECKED_TASK_RE.match(line)]

    child_lines: list[str] = []
    for child in node.children:
        child_lines.extend(render_checked_tasks_tree(child))

    if node.heading_line is None:
        return content + child_lines

    if not content and not child_lines:
        return []

    return [node.heading_line] + sort_task_runs(content) + child_lines


def sort_markdown_tasks_text(text: str) -> str:
    tree = parse_markdown_tree(text)
    return "".join(render_markdown_tree(tree))


def selected_courses_text(text: str) -> str:
    tree = parse_markdown_tree(text)
    return "".join(render_checked_tasks_tree(tree))


def selection_copy_path(source_file: Path) -> Path:
    return source_file.with_name(SELECTION_COPY_NAME)


def courses_copy_path(source_file: Path) -> Path:
    return source_file.with_name(COURSES_COPY_NAME)


def default_source_path() -> Path:
    return DEFAULT_COURSES_DIR / DEFAULT_SOURCE_NAME


def default_selection_path() -> Path:
    return DEFAULT_COURSES_DIR / SELECTION_COPY_NAME


def default_input_path(file_arg: Path | None, courses: bool, select: bool) -> Path:
    if file_arg is not None:
        return file_arg
    if courses and not select:
        return default_selection_path()
    return default_source_path()


def sort_markdown_file(
    path: Path,
    write: bool = False,
    select: bool = False,
) -> tuple[str, bool, Path | None]:
    markdown_file = path.expanduser().resolve()
    if not markdown_file.is_file():
        raise FileNotFoundError(f"Fichier Markdown introuvable : {markdown_file}")
    if markdown_file.suffix.lower() != ".md":
        raise ValueError(f"Le fichier doit avoir l'extension .md : {markdown_file}")

    original = markdown_file.read_text(encoding="utf-8")
    sorted_text = sort_markdown_tasks_text(original)
    changed = sorted_text != original

    if write and changed:
        markdown_file.write_text(sorted_text, encoding="utf-8")

    selected_file = None
    if select:
        selected_file = selection_copy_path(markdown_file)
        selected_file.write_text(sorted_text, encoding="utf-8")

    return sorted_text, changed, selected_file


def create_courses_file(path: Path) -> tuple[str, Path]:
    source_file = path.expanduser().resolve()
    if not source_file.is_file():
        raise FileNotFoundError(f"Fichier Markdown introuvable : {source_file}")
    if source_file.suffix.lower() != ".md":
        raise ValueError(f"Le fichier doit avoir l'extension .md : {source_file}")

    courses_text = selected_courses_text(source_file.read_text(encoding="utf-8"))
    courses_file = courses_copy_path(source_file)
    courses_file.write_text(courses_text, encoding="utf-8")
    return courses_text, courses_file


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Trie une note Markdown par titres ascendants, puis trie les listes "
            "de taches Markdown sous chaque titre."
        )
    )
    parser.add_argument(
        "file",
        nargs="?",
        type=Path,
        help=(
            "Fichier .md a traiter. Defaut : "
            "/Users/danielcallebaut/OBSI_COCKPIT/05 Courses/Delhaize.md "
            "ou Delhaize_select.md avec --courses seul."
        ),
    )
    parser.add_argument(
        "--write",
        action="store_true",
        help="Ecrit le resultat dans le fichier. Par defaut, affiche sur stdout.",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Retourne 1 si le fichier n'est pas deja trie, sans l'ecrire.",
    )
    parser.add_argument(
        "--select",
        action="store_true",
        help="Trie le fichier source et cree une copie Delhaize_select.md.",
    )
    parser.add_argument(
        "--courses",
        action="store_true",
        help=(
            "Cree Delhaize_courses.md avec les categories et produits coches "
            "du fichier source."
        ),
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.write and args.check:
        parser.error("--write et --check ne peuvent pas etre utilises ensemble")
    if args.select and args.check:
        parser.error("--select et --check ne peuvent pas etre utilises ensemble")
    if args.courses and args.check:
        parser.error("--courses et --check ne peuvent pas etre utilises ensemble")

    input_file = default_input_path(
        args.file,
        courses=args.courses,
        select=args.select,
    )

    try:
        sorted_text, changed, selected_file = sort_markdown_file(
            input_file,
            write=args.write or args.select,
            select=args.select,
        )
    except (OSError, UnicodeError, ValueError) as exc:
        print(f"Erreur : {exc}", file=sys.stderr)
        return 2

    if args.check:
        if changed:
            print(f"A trier : {input_file}", file=sys.stderr)
            return 1
        print(f"Deja trie : {input_file}")
        return 0

    courses_file = None
    if args.courses:
        courses_source = selected_file if selected_file is not None else input_file
        try:
            _, courses_file = create_courses_file(courses_source)
        except (OSError, UnicodeError, ValueError) as exc:
            print(f"Erreur : {exc}", file=sys.stderr)
            return 2

    if args.write:
        status = "Trie" if changed else "Deja trie"
        print(f"{status} : {input_file}")
        if selected_file is not None:
            print(f"Copie selection : {selected_file}")
        if courses_file is not None:
            print(f"Page courses : {courses_file}")
        return 0

    if selected_file is not None:
        status = "Trie" if changed else "Deja trie"
        print(f"{status} : {input_file}")
        print(f"Copie selection : {selected_file}")
        if courses_file is not None:
            print(f"Page courses : {courses_file}")
        return 0

    if courses_file is not None:
        print(f"Page courses : {courses_file}")
        return 0

    print(sorted_text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
