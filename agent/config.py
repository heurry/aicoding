"""Configuration for the local agent runtime."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

CONFIG_FILENAME = "aicoding-agent.yaml"
AGENT_DIR = ".aicoding/agent"

DEFAULT_CONFIG_TEXT = """# AI Coding Interview Kit local agent config
llm:
  base_url: http://127.0.0.1:8000/v1
  model: Qwen/Qwen2.5-Coder-7B-Instruct
  api_key: EMPTY
  timeout_seconds: 300
  max_tokens: 4096
  context_window: 32768
agent:
  mode: plan-execute-replan
  max_steps: 8
  session_id: default
  enable_native_tool_call: false
workspace:
  include: ["."]
  exclude: [".git", ".aicoding", "__pycache__", ".pytest_cache", ".ruff_cache", "dist", "build"]
tools:
  allow_write: false
  allow_shell: false
  test_command: "PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 pytest"
"""


@dataclass(frozen=True)
class LLMConfig:
    base_url: str = "http://127.0.0.1:8000/v1"
    model: str = "Qwen/Qwen2.5-Coder-7B-Instruct"
    api_key: str = "EMPTY"
    timeout_seconds: int = 300
    max_tokens: int = 4096
    context_window: int = 32768


@dataclass(frozen=True)
class AgentConfig:
    mode: str = "plan-execute-replan"
    max_steps: int = 8
    session_id: str = "default"
    enable_native_tool_call: bool = False


@dataclass(frozen=True)
class WorkspaceConfig:
    include: list[str] = field(default_factory=lambda: ["."])
    exclude: list[str] = field(
        default_factory=lambda: [
            ".git",
            ".aicoding",
            "__pycache__",
            ".pytest_cache",
            ".ruff_cache",
            "dist",
            "build",
        ]
    )


@dataclass(frozen=True)
class ToolsConfig:
    allow_write: bool = False
    allow_shell: bool = False
    test_command: str = "PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 pytest"


@dataclass(frozen=True)
class RuntimeConfig:
    llm: LLMConfig = field(default_factory=LLMConfig)
    agent: AgentConfig = field(default_factory=AgentConfig)
    workspace: WorkspaceConfig = field(default_factory=WorkspaceConfig)
    tools: ToolsConfig = field(default_factory=ToolsConfig)


def default_config_path(workspace: Path) -> Path:
    return workspace / CONFIG_FILENAME


def agent_data_dir(workspace: Path) -> Path:
    return workspace / AGENT_DIR


def write_default_config(path: Path, *, overwrite: bool = False) -> Path:
    if path.exists() and not overwrite:
        raise FileExistsError(f"Config already exists: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(DEFAULT_CONFIG_TEXT, encoding="utf-8")
    return path


def load_config(path: Path) -> RuntimeConfig:
    if not path.exists():
        return RuntimeConfig()
    data = _parse_simple_yaml(path.read_text(encoding="utf-8"))
    return RuntimeConfig(
        llm=LLMConfig(**_section(data, "llm")),
        agent=AgentConfig(**_section(data, "agent")),
        workspace=WorkspaceConfig(**_section(data, "workspace")),
        tools=ToolsConfig(**_section(data, "tools")),
    )


def _section(data: dict[str, dict[str, Any]], name: str) -> dict[str, Any]:
    return data.get(name, {})


def _parse_simple_yaml(text: str) -> dict[str, dict[str, Any]]:
    """Parse the small YAML subset emitted by DEFAULT_CONFIG_TEXT.

    This intentionally avoids a PyYAML dependency. It supports top-level sections
    and two-space indented scalar/list values.
    """

    result: dict[str, dict[str, Any]] = {}
    current: str | None = None
    for raw_line in text.splitlines():
        line = raw_line.split("#", 1)[0].rstrip()
        if not line:
            continue
        if not line.startswith(" ") and line.endswith(":"):
            current = line[:-1].strip()
            result[current] = {}
            continue
        if current is None or not line.startswith("  ") or ":" not in line:
            continue
        key, raw_value = line.strip().split(":", 1)
        result[current][key.strip()] = _parse_value(raw_value.strip())
    return result


def _parse_value(value: str) -> Any:
    if value.lower() == "true":
        return True
    if value.lower() == "false":
        return False
    if value.startswith("[") and value.endswith("]"):
        body = value[1:-1].strip()
        if not body:
            return []
        return [_parse_value(item.strip()) for item in body.split(",")]
    if value.startswith('"') and value.endswith('"'):
        return value[1:-1]
    if value.startswith("'") and value.endswith("'"):
        return value[1:-1]
    if value.isdigit():
        return int(value)
    return value
