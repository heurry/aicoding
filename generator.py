"""Workspace generation logic."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from shutil import copy2

from .templates import PROMPT_DIR, WORKSPACE_TEMPLATES, render_template


@dataclass(frozen=True)
class GeneratedFile:
    path: Path
    kind: str


def build_context(project_name: str, requirement: str = "") -> dict[str, str]:
    return {
        "created_at": date.today().isoformat(),
        "project_name": project_name,
        "requirement": requirement.strip() or "在这里粘贴面试官给出的原始需求。",
    }


def assert_not_exists(path: Path) -> None:
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite existing file: {path}")


def write_text_file(path: Path, content: str) -> GeneratedFile:
    assert_not_exists(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return GeneratedFile(path=path, kind="file")


def copy_prompt_files(target: Path) -> list[GeneratedFile]:
    generated: list[GeneratedFile] = []
    if not PROMPT_DIR.exists():
        return generated

    for source in sorted(PROMPT_DIR.rglob("*.md")):
        relative = source.relative_to(PROMPT_DIR)
        destination = target / "prompts" / relative
        assert_not_exists(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        copy2(source, destination)
        generated.append(GeneratedFile(path=destination, kind="prompt"))
    return generated


def create_workspace(
    target: Path,
    *,
    project_name: str | None = None,
    requirement: str = "",
    include_original_requirement: bool = False,
) -> list[GeneratedFile]:
    target = target.resolve()
    context = build_context(project_name or target.name, requirement)
    target.mkdir(parents=True, exist_ok=True)

    generated: list[GeneratedFile] = []
    if include_original_requirement:
        original = "# Original Requirement\n\n" f"{requirement.strip()}\n"
        generated.append(write_text_file(target / "original_requirement.md", original))

    for output_name, template_name in WORKSPACE_TEMPLATES:
        generated.append(write_text_file(target / output_name, render_template(template_name, context)))

    (target / "src").mkdir(exist_ok=True)
    generated.extend(copy_prompt_files(target))
    return generated
