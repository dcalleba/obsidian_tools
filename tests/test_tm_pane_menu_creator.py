from __future__ import annotations

import stat

import pytest

from tm_pane_menu_creator import (
    RESET_OBSIDIAN_COMMAND,
    build_menu_script,
    create_menu_script,
    run_pipeline,
    script_name_from_title,
    step_build_script_text,
    step_prepare_script_names,
    step_prepare_title,
    slugify_title,
    tmuxinator_pane_line,
)


def test_slugify_title_removes_accents_and_spaces() -> None:
    assert slugify_title("Démo Python") == "demo_python"


def test_script_name_from_title_uses_tm_prefix_and_menu_suffix() -> None:
    assert script_name_from_title("Py Test") == "tm_py_test-menu"


def test_build_menu_script_uses_obsidian_menu_skeleton() -> None:
    script = build_menu_script("Py Test")

    assert script.startswith("#!/bin/zsh\n")
    assert "source ~/scripts/fzf_menu.zsh" in script
    assert "script_path=$0" in script
    assert "entries=$(cat <<'EOF'" in script
    assert 'fzf_menu_run "MENU PY TEST" "Py Test > " "$entries" "direct" "$script_path"' in script
    assert "zed ~/scripts/tm_py_test-menu" in script
    assert f"TM15 Reset Obsidian | {RESET_OBSIDIAN_COMMAND}" in script
    assert "tmuxinator start obsidian --no-attach" in script
    assert "tmux switch-client -t Obsidian" in script


def test_pipeline_prepares_context_step_by_step(tmp_path) -> None:
    context = run_pipeline(
        {"title": " Py Test ", "scripts_dir": tmp_path, "dry_run": True},
        (
            step_prepare_title,
            step_prepare_script_names,
            step_build_script_text,
        ),
    )

    assert context["title"] == "Py Test"
    assert context["script_name"] == "tm_py_test-menu"
    assert context["output_path"] == tmp_path / "tm_py_test-menu"
    assert "fzf_menu_run" in context["script_text"]


def test_create_menu_script_writes_executable_file(tmp_path) -> None:
    output_path = create_menu_script("Py Test", tmp_path)

    assert output_path == tmp_path / "tm_py_test-menu"
    assert output_path.read_text(encoding="utf-8").startswith("#!/bin/zsh")
    assert output_path.stat().st_mode & stat.S_IXUSR


def test_create_menu_script_refuses_to_overwrite_without_force(tmp_path) -> None:
    output_path = tmp_path / "tm_py_test-menu"
    output_path.write_text("existing", encoding="utf-8")

    with pytest.raises(FileExistsError):
        create_menu_script("Py Test", tmp_path)


def test_create_menu_script_dry_run_does_not_check_existing_file(tmp_path) -> None:
    output_path = tmp_path / "tm_py_test-menu"
    output_path.write_text("existing", encoding="utf-8")

    assert create_menu_script("Py Test", tmp_path, dry_run=True) == output_path
    assert output_path.read_text(encoding="utf-8") == "existing"


def test_tmuxinator_pane_line_uses_real_non_home_path(tmp_path) -> None:
    output_path = tmp_path / "tm_py_test-menu"

    assert tmuxinator_pane_line(output_path) == str(output_path)
