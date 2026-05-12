"""Structural checks for generated interview workspaces."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class Level(str, Enum):
    OK = "OK"
    WARN = "WARN"
    FAIL = "FAIL"


@dataclass(frozen=True)
class CheckResult:
    level: Level
    message: str


REQUIRED_FILES: tuple[str, ...] = (
    "00_problem_brief.md",
    "01_mvp_scope.md",
    "02_requirements.md",
    "03_design.md",
    "04_tasks.md",
    "05_test_plan.md",
    "06_review_checklist.md",
    "07_final_report.md",
)


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return ""


def check_workspace(path: Path) -> list[CheckResult]:
    results: list[CheckResult] = []
    path = path.resolve()

    if not path.exists():
        return [CheckResult(Level.FAIL, f"Workspace does not exist: {path}")]
    if not path.is_dir():
        return [CheckResult(Level.FAIL, f"Workspace is not a directory: {path}")]

    for filename in REQUIRED_FILES:
        file_path = path / filename
        if file_path.exists():
            results.append(CheckResult(Level.OK, f"{filename} exists"))
        else:
            results.append(CheckResult(Level.FAIL, f"{filename} missing"))

    tasks_path = path / "04_tasks.md"
    if tasks_path.exists():
        tasks = _read_text(tasks_path)
        if "验收标准" in tasks or "Acceptance Criteria" in tasks:
            results.append(CheckResult(Level.OK, "tasks include acceptance criteria"))
        else:
            results.append(CheckResult(Level.WARN, "tasks should include acceptance criteria"))

    test_plan_path = path / "05_test_plan.md"
    if test_plan_path.exists():
        test_plan = _read_text(test_plan_path)
        if "单元测试" in test_plan and "手工" in test_plan:
            results.append(CheckResult(Level.OK, "test plan covers automated and manual checks"))
        else:
            results.append(CheckResult(Level.WARN, "test plan should cover automated and manual checks"))

    final_report_path = path / "07_final_report.md"
    if final_report_path.exists():
        final_report = _read_text(final_report_path)
        if "已知限制" in final_report or "Known Limitations" in final_report:
            results.append(CheckResult(Level.OK, "final report includes known limitations"))
        else:
            results.append(CheckResult(Level.WARN, "final report should include known limitations"))

    return results


def has_failures(results: list[CheckResult]) -> bool:
    return any(result.level == Level.FAIL for result in results)
