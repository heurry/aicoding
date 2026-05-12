"""Tool registry and workspace-scoped tools."""

from __future__ import annotations

import fnmatch
import json
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from .config import ToolsConfig


@dataclass(frozen=True)
class ToolResult:
    success: bool
    output: str = ""
    data: dict[str, Any] = field(default_factory=dict)
    error: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "output": self.output,
            "data": self.data,
            "error": self.error,
        }


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    parameters_schema: dict[str, Any]
    execute: Callable[[dict[str, Any]], ToolResult]

    def as_openai_tool(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters_schema,
            },
        }


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, ToolSpec] = {}

    def register(self, tool: ToolSpec) -> None:
        self._tools[tool.name] = tool

    def get(self, name: str) -> ToolSpec:
        try:
            return self._tools[name]
        except KeyError as exc:
            raise KeyError(f"Unknown tool: {name}") from exc

    def execute(self, name: str, args: dict[str, Any]) -> ToolResult:
        try:
            return self.get(name).execute(args)
        except Exception as exc:  # noqa: BLE001 - tool failures must be captured for replanning
            return ToolResult(success=False, error=str(exc))

    def openai_tools(self) -> list[dict[str, Any]]:
        return [tool.as_openai_tool() for tool in self._tools.values()]

    def names(self) -> list[str]:
        return sorted(self._tools)


def build_workspace_tools(workspace: Path, config: ToolsConfig) -> ToolRegistry:
    workspace_tools = WorkspaceTools(workspace.resolve(), config)
    registry = ToolRegistry()
    registry.register(
        ToolSpec(
            name="list_files",
            description="List files under the workspace.",
            parameters_schema=_schema({"pattern": "Optional glob pattern, default **/*."}),
            execute=workspace_tools.list_files,
        )
    )
    registry.register(
        ToolSpec(
            name="read_file",
            description="Read a UTF-8 text file from the workspace.",
            parameters_schema=_schema({"path": "Workspace-relative file path."}, required=["path"]),
            execute=workspace_tools.read_file,
        )
    )
    registry.register(
        ToolSpec(
            name="search_text",
            description="Search for a literal text pattern in workspace files.",
            parameters_schema=_schema(
                {"pattern": "Literal text to search.", "glob": "Optional glob pattern."},
                required=["pattern"],
            ),
            execute=workspace_tools.search_text,
        )
    )
    registry.register(
        ToolSpec(
            name="write_file",
            description="Write a UTF-8 text file inside the workspace when writes are enabled.",
            parameters_schema=_schema(
                {"path": "Workspace-relative file path.", "content": "Full file content."},
                required=["path", "content"],
            ),
            execute=workspace_tools.write_file,
        )
    )
    registry.register(
        ToolSpec(
            name="apply_patch",
            description="Apply a simple unified patch using git apply when writes are enabled.",
            parameters_schema=_schema({"patch": "Patch content accepted by git apply."}, required=["patch"]),
            execute=workspace_tools.apply_patch,
        )
    )
    registry.register(
        ToolSpec(
            name="run_tests",
            description="Run the configured test command when shell execution is enabled.",
            parameters_schema=_schema({"command": "Optional test command override."}),
            execute=workspace_tools.run_tests,
        )
    )
    registry.register(
        ToolSpec(
            name="git_diff",
            description="Show the current workspace git diff.",
            parameters_schema=_schema({}),
            execute=workspace_tools.git_diff,
        )
    )
    return registry


class WorkspaceTools:
    def __init__(self, workspace: Path, config: ToolsConfig) -> None:
        self.workspace = workspace
        self.config = config

    def list_files(self, args: dict[str, Any]) -> ToolResult:
        pattern = str(args.get("pattern") or "**/*")
        files = [
            str(path.relative_to(self.workspace))
            for path in sorted(self.workspace.glob(pattern))
            if path.is_file() and ".aicoding" not in path.parts and ".git" not in path.parts
        ]
        return ToolResult(success=True, output="\n".join(files), data={"files": files})

    def read_file(self, args: dict[str, Any]) -> ToolResult:
        path = self._safe_path(str(args["path"]))
        if not path.exists() or not path.is_file():
            return ToolResult(success=False, error=f"File not found: {args['path']}")
        return ToolResult(success=True, output=path.read_text(encoding="utf-8"), data={"path": str(path)})

    def search_text(self, args: dict[str, Any]) -> ToolResult:
        pattern = str(args["pattern"])
        glob = str(args.get("glob") or "**/*")
        matches: list[dict[str, Any]] = []
        for path in sorted(self.workspace.glob(glob)):
            if not path.is_file() or ".aicoding" in path.parts or ".git" in path.parts:
                continue
            try:
                lines = path.read_text(encoding="utf-8").splitlines()
            except UnicodeDecodeError:
                continue
            for line_number, line in enumerate(lines, start=1):
                if pattern in line:
                    matches.append(
                        {
                            "path": str(path.relative_to(self.workspace)),
                            "line": line_number,
                            "text": line,
                        }
                    )
        output = "\n".join(f"{m['path']}:{m['line']}: {m['text']}" for m in matches)
        return ToolResult(success=True, output=output, data={"matches": matches})

    def write_file(self, args: dict[str, Any]) -> ToolResult:
        if not self.config.allow_write:
            return ToolResult(success=False, error="write_file is disabled by tools.allow_write")
        path = self._safe_path(str(args["path"]))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(str(args["content"]), encoding="utf-8")
        return ToolResult(success=True, output=f"Wrote {path.relative_to(self.workspace)}")

    def apply_patch(self, args: dict[str, Any]) -> ToolResult:
        if not self.config.allow_write:
            return ToolResult(success=False, error="apply_patch is disabled by tools.allow_write")
        patch = str(args["patch"])
        return self._run(["git", "apply", "-"], input_text=patch)

    def run_tests(self, args: dict[str, Any]) -> ToolResult:
        if not self.config.allow_shell:
            return ToolResult(success=False, error="run_tests is disabled by tools.allow_shell")
        command = str(args.get("command") or self.config.test_command)
        if _is_dangerous_shell(command):
            return ToolResult(success=False, error=f"Refusing dangerous command: {command}")
        completed = subprocess.run(
            command,
            cwd=self.workspace,
            shell=True,
            text=True,
            capture_output=True,
            timeout=120,
            check=False,
        )
        output = (completed.stdout + completed.stderr).strip()
        return ToolResult(
            success=completed.returncode == 0,
            output=output,
            data={"returncode": completed.returncode, "command": command},
            error="" if completed.returncode == 0 else f"Command failed with {completed.returncode}",
        )

    def git_diff(self, args: dict[str, Any]) -> ToolResult:
        _ = args
        return self._run(["git", "diff", "--"], input_text=None)

    def _run(self, command: list[str], *, input_text: str | None) -> ToolResult:
        completed = subprocess.run(
            command,
            cwd=self.workspace,
            input=input_text,
            text=True,
            capture_output=True,
            timeout=120,
            check=False,
        )
        output = (completed.stdout + completed.stderr).strip()
        return ToolResult(
            success=completed.returncode == 0,
            output=output,
            data={"returncode": completed.returncode, "command": command},
            error="" if completed.returncode == 0 else f"Command failed with {completed.returncode}",
        )

    def _safe_path(self, relative_path: str) -> Path:
        path = (self.workspace / relative_path).resolve()
        if not path.is_relative_to(self.workspace):
            raise ValueError(f"Path escapes workspace: {relative_path}")
        return path


def _schema(properties: dict[str, str], *, required: list[str] | None = None) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": {
            name: {"type": "string", "description": description}
            for name, description in properties.items()
        },
        "required": required or [],
        "additionalProperties": False,
    }


def _is_dangerous_shell(command: str) -> bool:
    dangerous = ["rm -rf", "git reset --hard", "mkfs", "shutdown", "curl ", "wget "]
    return any(fnmatch.fnmatch(command, f"*{pattern}*") for pattern in dangerous)
