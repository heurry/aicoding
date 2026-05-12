"""Template and prompt discovery helpers."""

from __future__ import annotations

from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

PACKAGE_ROOT = Path(__file__).resolve().parent


def _find_resource_root() -> Path:
    for candidate in (PACKAGE_ROOT, PACKAGE_ROOT.parent):
        if (candidate / "templates").is_dir() and (candidate / "prompts").is_dir():
            return candidate
    return PACKAGE_ROOT


PROJECT_ROOT = _find_resource_root()
TEMPLATE_DIR = PROJECT_ROOT / "templates"
PROMPT_DIR = PROJECT_ROOT / "prompts"
COMMON_PROMPT_TOOL = "common"
KNOWN_PROMPT_TOOLS: tuple[str, ...] = (
    COMMON_PROMPT_TOOL,
    "codex",
    "claude-code",
    "cursor",
)

WORKSPACE_TEMPLATES: tuple[tuple[str, str], ...] = (
    ("00_problem_brief.md", "problem_brief.md.j2"),
    ("01_mvp_scope.md", "mvp_scope.md.j2"),
    ("02_requirements.md", "requirements.md.j2"),
    ("03_design.md", "design.md.j2"),
    ("04_tasks.md", "tasks.md.j2"),
    ("05_test_plan.md", "test_plan.md.j2"),
    ("06_review_checklist.md", "review_checklist.md.j2"),
    ("07_final_report.md", "final_report.md.j2"),
)


def template_environment() -> Environment:
    return Environment(
        loader=FileSystemLoader(str(TEMPLATE_DIR)),
        autoescape=False,
        keep_trailing_newline=True,
        trim_blocks=True,
        lstrip_blocks=True,
        undefined=StrictUndefined,
    )


def render_template(template_name: str, context: dict[str, object]) -> str:
    return template_environment().get_template(template_name).render(**context)


def list_template_names() -> list[str]:
    if not TEMPLATE_DIR.exists():
        return []
    names = []
    for path in TEMPLATE_DIR.glob("*.md.j2"):
        names.append(path.name.removesuffix(".md.j2"))
    return sorted(names)


def list_prompt_tools() -> list[str]:
    tools = set(KNOWN_PROMPT_TOOLS)
    if PROMPT_DIR.exists():
        tools.update(path.name for path in PROMPT_DIR.iterdir() if path.is_dir())
    return sorted(tools)


def list_prompt_names(tool: str) -> list[str]:
    if tool not in list_prompt_tools():
        return []

    names: set[str] = set()
    common_dir = PROMPT_DIR / COMMON_PROMPT_TOOL
    if common_dir.exists():
        names.update(path.stem for path in common_dir.glob("*.md"))

    tool_dir = PROMPT_DIR / tool
    if tool_dir.exists():
        names.update(path.stem for path in tool_dir.glob("*.md"))
    return sorted(names)


def resolve_prompt_path(tool: str, name: str) -> Path:
    if tool not in list_prompt_tools():
        available = ", ".join(list_prompt_tools()) or "none"
        raise FileNotFoundError(f"Prompt tool '{tool}' not found. Available: {available}")

    names = (name, name.replace("_", "-"), name.replace("-", "_"))
    tool_dirs = [PROMPT_DIR / tool]
    if tool != COMMON_PROMPT_TOOL:
        tool_dirs.append(PROMPT_DIR / COMMON_PROMPT_TOOL)

    candidates = [tool_dir / f"{prompt_name}.md" for tool_dir in tool_dirs for prompt_name in names]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    available = ", ".join(list_prompt_names(tool)) or "none"
    raise FileNotFoundError(f"Prompt '{name}' for tool '{tool}' not found. Available: {available}")
