#!/usr/bin/env python3
"""Petit pipeline qui construit un message avec un nom et une date."""

from __future__ import annotations

import argparse
from datetime import date
from typing import Any, Callable, Sequence

Context = dict[str, Any]
PipelineStep = Callable[[Context], Context]


def step_prepare_name(context: Context) -> Context:
    name = str(context.get("name", "")).strip()
    context["name"] = name or "monde"
    return context


def step_prepare_date(context: Context) -> Context:
    raw_date = context.get("date")
    if raw_date is None:
        context["date"] = date.today().isoformat()
        return context

    context["date"] = date.fromisoformat(str(raw_date)).isoformat()
    return context


def step_build_message(context: Context) -> Context:
    context["message"] = f"Bonjour {context['name']}, nous sommes le {context['date']}."
    return context


def run_pipeline(context: Context, steps: Sequence[PipelineStep] | None = None) -> Context:
    pipeline = steps or (
        step_prepare_name,
        step_prepare_date,
        step_build_message,
    )

    for step in pipeline:
        context = step(context)
    return context


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Construit un message bonjour/date avec un pipeline step by step "
            "base sur un dictionnaire de contexte."
        )
    )
    parser.add_argument(
        "name",
        nargs="?",
        default="monde",
        help="Nom a saluer. Defaut : monde.",
    )
    parser.add_argument(
        "--date",
        dest="message_date",
        help="Date ISO YYYY-MM-DD. Defaut : date du jour.",
    )
    parser.add_argument(
        "--show-context",
        action="store_true",
        help="Affiche aussi le dictionnaire final du pipeline.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        context = run_pipeline({"name": args.name, "date": args.message_date})
    except ValueError as error:
        parser.error(f"date invalide : {error}")

    print(context["message"])
    if args.show_context:
        print(context)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
