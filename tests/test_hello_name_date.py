from __future__ import annotations

import pytest

from hello_name_date import main, run_pipeline


def test_pipeline_builds_message_from_context() -> None:
    context = run_pipeline({"name": " Daniel ", "date": "2026-07-27"})

    assert context == {
        "name": "Daniel",
        "date": "2026-07-27",
        "message": "Bonjour Daniel, nous sommes le 2026-07-27.",
    }


def test_pipeline_uses_default_name_when_blank() -> None:
    context = run_pipeline({"name": " ", "date": "2026-07-27"})

    assert context["name"] == "monde"
    assert context["message"] == "Bonjour monde, nous sommes le 2026-07-27."


def test_main_prints_message(capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = main(["Alice", "--date", "2026-07-27"])

    assert exit_code == 0
    assert capsys.readouterr().out == "Bonjour Alice, nous sommes le 2026-07-27.\n"
