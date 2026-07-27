#!/usr/bin/env python3
"""Cree un script de pane tmux/fzf a partir du squelette Obsidian."""

from __future__ import annotations

import argparse
import re
import stat
import unicodedata
from pathlib import Path
from string import Template
from typing import Sequence


DEFAULT_SCRIPTS_DIR = Path("~/scripts")

MENU_TEMPLATE = Template(
    """#!/bin/zsh

set -e
source ~/scripts/fzf_menu.zsh
script_path=$$0

entries=$$(cat <<'EOF'
AA10 zed pane ${script_name} | zed ~/scripts/${script_name}
TM10 zed Fenêtre tmuxinator obsidian | zed ~/.config/tmuxinator/obsidian.yml
TM90 Liste des tmuxinators | tmuxinator list
TM94 Liste des tmux ouverts | tmux ls
TM99 Kill All Sessions Tmux | tmux kill-session
EOF
)

fzf_menu_run "${menu_title}" "${prompt} > " "$$entries" "direct" "$$script_path"
"""
)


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
    script_name = script_name_from_title(title)
    menu_label = title.strip()
    return MENU_TEMPLATE.substitute(
        script_name=script_name,
        menu_title=f"MENU {menu_label.upper()}",
        prompt=menu_label,
    )


def create_menu_script(
    title: str,
    scripts_dir: Path = DEFAULT_SCRIPTS_DIR,
    *,
    force: bool = False,
    dry_run: bool = False,
) -> Path:
    script_name = script_name_from_title(title)
    output_path = scripts_dir.expanduser() / script_name

    if dry_run:
        return output_path

    if output_path.exists() and not force:
        raise FileExistsError(f"{output_path} existe deja; utilisez --force pour remplacer")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(build_menu_script(title), encoding="utf-8")
    output_path.chmod(output_path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return output_path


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
