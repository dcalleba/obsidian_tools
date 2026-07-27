#!/usr/bin/env python3
"""Cree un script de pane tmux/fzf a partir du squelette Obsidian."""

from __future__ import annotations

import argparse
import re
import stat
import unicodedata
from pathlib import Path
from string import Template
from typing import Any, Callable, Sequence


DEFAULT_SCRIPTS_DIR = Path("~/scripts")
Context = dict[str, Any]
PipelineStep = Callable[[Context], Context]
RESET_OBSIDIAN_COMMAND = (
    'old=Obsidian_reset_$(date +%s); '
    'tmux rename-session -t Obsidian "$old" 2>/dev/null; '
    "tmuxinator start obsidian --no-attach; "
    "tmux switch-client -t Obsidian 2>/dev/null || tmux attach-session -t Obsidian; "
    'tmux kill-session -t "$old" 2>/dev/null'
)

MENU_TEMPLATE = Template(
    """#!/bin/zsh

set -e
source ~/scripts/fzf_menu.zsh
script_path=$$0

entries=$$(cat <<'EOF'
AA10 zed pane ${script_name} | zed ~/scripts/${script_name}
TM10 zed Fenêtre tmuxinator obsidian | zed ~/.config/tmuxinator/obsidian.yml
TM15 Reset Obsidian | ${reset_obsidian_command}
TM90 Liste des tmuxinators | tmuxinator list
TM94 Liste des tmux ouverts | tmux ls
TM99 Kill All Sessions Tmux | tmux kill-session
EOF
)

fzf_menu_run "${menu_title}" "${prompt} > " "$$entries" "direct" "$$script_path"
"""
)


def run_pipeline(context: Context, steps: Sequence[PipelineStep]) -> Context:
    for step in steps:
        context = step(context)
    return context


def slugify_title(title: str) -> str:
    normalized = unicodedata.normalize("NFKD", title.strip())
    ascii_title = normalized.encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^A-Za-z0-9]+", "_", ascii_title).strip("_").lower()
    if not slug:
        raise ValueError("titre vide ou invalide")
    return slug


def script_name_from_title(title: str) -> str:
    return f"tm_{slugify_title(title)}-menu"


def build_menu_script(title: str) -> str:
    context = run_pipeline(
        {"title": title, "scripts_dir": DEFAULT_SCRIPTS_DIR, "dry_run": True},
        (
            step_prepare_title,
            step_prepare_script_names,
            step_build_script_text,
        ),
    )
    return str(context["script_text"])


def step_prepare_title(context: Context) -> Context:
    title = str(context.get("title", "")).strip()
    if not title:
        raise ValueError("titre vide ou invalide")
    context["title"] = title
    return context


def step_prepare_script_names(context: Context) -> Context:
    title = str(context["title"])
    script_name = script_name_from_title(title)
    scripts_dir = Path(context.get("scripts_dir", DEFAULT_SCRIPTS_DIR)).expanduser()

    context["script_name"] = script_name
    context["output_path"] = scripts_dir / script_name
    context["menu_title"] = f"MENU {title.upper()}"
    context["prompt"] = title
    return context


def step_build_script_text(context: Context) -> Context:
    context["script_text"] = MENU_TEMPLATE.substitute(
        script_name=context["script_name"],
        menu_title=context["menu_title"],
        prompt=context["prompt"],
        reset_obsidian_command=RESET_OBSIDIAN_COMMAND,
    )
    return context


def step_check_existing_file(context: Context) -> Context:
    if context.get("dry_run"):
        return context

    output_path = Path(context["output_path"])
    if output_path.exists() and not context.get("force"):
        raise FileExistsError(f"{output_path} existe deja; utilisez --force pour remplacer")
    return context


def step_write_script_file(context: Context) -> Context:
    if context.get("dry_run"):
        return context

    output_path = Path(context["output_path"])
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(str(context["script_text"]), encoding="utf-8")
    output_path.chmod(output_path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return context


def create_menu_script(
    title: str,
    scripts_dir: Path = DEFAULT_SCRIPTS_DIR,
    *,
    force: bool = False,
    dry_run: bool = False,
) -> Path:
    context = run_pipeline(
        {
            "title": title,
            "scripts_dir": scripts_dir,
            "force": force,
            "dry_run": dry_run,
        },
        (
            step_prepare_title,
            step_prepare_script_names,
            step_build_script_text,
            step_check_existing_file,
            step_write_script_file,
        ),
    )
    return Path(context["output_path"])


def tmuxinator_pane_line(output_path: Path) -> str:
    home = Path.home()
    try:
        relative_path = output_path.resolve().relative_to(home)
    except ValueError:
        return str(output_path)
    return f"~/{relative_path}"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Cree un script ~/scripts/tm_<titre>-menu base sur le squelette "
            "tm_obsidian-menu."
        )
    )
    parser.add_argument(
        "title",
        nargs="?",
        help="Titre de la pane/menu. Si absent, il est demande en interactif.",
    )
    parser.add_argument(
        "--scripts-dir",
        type=Path,
        default=DEFAULT_SCRIPTS_DIR,
        help="Dossier de creation. Defaut : ~/scripts.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Remplace le script s'il existe deja.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Affiche le chemin cible et le contenu sans creer le fichier.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    title = args.title
    if title is None:
        title = input("Titre de la pane/menu : ")

    try:
        output_path = create_menu_script(
            title,
            args.scripts_dir,
            force=args.force,
            dry_run=args.dry_run,
        )
    except (FileExistsError, ValueError) as error:
        parser.error(str(error))

    if args.dry_run:
        print(f"Chemin cible : {output_path}")
        print()
        print(build_menu_script(title), end="")
        return 0

    print(f"Pane menu creee : {output_path}")
    print(f"Ligne tmuxinator a ajouter : {tmuxinator_pane_line(output_path)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
