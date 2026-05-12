from pathlib import Path

import pytest

from aicoding.generator import build_context, create_workspace
from aicoding.templates import WORKSPACE_TEMPLATES, list_template_names, render_template


def test_all_workspace_templates_render() -> None:
    context = build_context("Demo Project", "实现一个 Todo API")

    for _, template_name in WORKSPACE_TEMPLATES:
        rendered = render_template(template_name, context)

        assert rendered.startswith("#")
        assert "Demo Project" in rendered


def test_problem_brief_preserves_chinese_and_english_requirements() -> None:
    context = build_context("Demo", "Build a Todo API，并支持本地持久化")

    rendered = render_template("problem_brief.md.j2", context)

    assert "Build a Todo API" in rendered
    assert "本地持久化" in rendered


def test_template_names_are_discoverable() -> None:
    names = list_template_names()

    assert "problem_brief" in names
    assert "tasks" in names
    assert "test_plan" in names


def test_create_workspace_refuses_to_overwrite_generated_files(tmp_path: Path) -> None:
    workspace = tmp_path / "demo"
    create_workspace(workspace, project_name="demo")

    with pytest.raises(FileExistsError):
        create_workspace(workspace, project_name="demo")
