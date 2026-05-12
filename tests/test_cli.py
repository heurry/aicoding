from pathlib import Path

from typer.testing import CliRunner

from aicoding.cli import app


runner = CliRunner()


def test_init_creates_workspace(tmp_path: Path) -> None:
    workspace = tmp_path / "demo"

    result = runner.invoke(app, ["init", str(workspace)])

    assert result.exit_code == 0, result.output
    assert (workspace / "00_problem_brief.md").exists()
    assert (workspace / "07_final_report.md").exists()
    assert (workspace / "prompts" / "common" / "implement-task.md").exists()
    assert (workspace / "prompts" / "common" / "final-report.md").exists()
    assert (workspace / "src").is_dir()


def test_new_saves_original_requirement(tmp_path: Path) -> None:
    workspace = tmp_path / "task"

    result = runner.invoke(app, ["new", "实现一个 Todo API", "--name", str(workspace)])

    assert result.exit_code == 0, result.output
    assert "实现一个 Todo API" in (workspace / "original_requirement.md").read_text(
        encoding="utf-8"
    )
    assert "实现一个 Todo API" in (workspace / "00_problem_brief.md").read_text(encoding="utf-8")


def test_existing_file_is_not_overwritten(tmp_path: Path) -> None:
    workspace = tmp_path / "demo"
    workspace.mkdir()
    protected = workspace / "00_problem_brief.md"
    protected.write_text("keep me", encoding="utf-8")

    result = runner.invoke(app, ["init", str(workspace)])

    assert result.exit_code == 1
    assert protected.read_text(encoding="utf-8") == "keep me"


def test_template_list_outputs_template_names() -> None:
    result = runner.invoke(app, ["template", "list"])

    assert result.exit_code == 0, result.output
    assert "problem_brief" in result.output
    assert "final_report" in result.output


def test_prompt_outputs_common_prompt_by_default() -> None:
    result = runner.invoke(app, ["prompt", "implement-task"])

    assert result.exit_code == 0, result.output
    assert "现在只实现指定任务" in result.output
    assert "T-001" in result.output


def test_prompt_supports_tool_specific_fallback_to_common() -> None:
    result = runner.invoke(app, ["prompt", "codex", "implement-task"])

    assert result.exit_code == 0, result.output
    assert "现在只实现指定任务" in result.output


def test_prompt_outputs_final_report_prompt() -> None:
    result = runner.invoke(app, ["prompt", "final-report"])

    assert result.exit_code == 0, result.output
    assert "最终交付报告" in result.output
    assert "07_final_report.md" in result.output


def test_check_complete_workspace_passes(tmp_path: Path) -> None:
    workspace = tmp_path / "demo"
    init_result = runner.invoke(app, ["init", str(workspace)])
    assert init_result.exit_code == 0, init_result.output

    result = runner.invoke(app, ["check", str(workspace)])

    assert result.exit_code == 0, result.output
    assert "[OK] 00_problem_brief.md exists" in result.output


def test_check_missing_workspace_fails(tmp_path: Path) -> None:
    workspace = tmp_path / "missing"

    result = runner.invoke(app, ["check", str(workspace)])

    assert result.exit_code == 1
    assert "[FAIL] Workspace does not exist" in result.output


def test_agent_config_init_and_index(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text("local codex agent", encoding="utf-8")

    config_result = runner.invoke(app, ["agent", "config", "init", "--workspace", str(tmp_path)])
    index_result = runner.invoke(app, ["agent", "index", "--workspace", str(tmp_path)])

    assert config_result.exit_code == 0, config_result.output
    assert (tmp_path / "aicoding-agent.yaml").exists()
    assert index_result.exit_code == 0, index_result.output
    assert (tmp_path / ".aicoding" / "agent" / "index.sqlite").exists()


def test_agent_ui_help() -> None:
    result = runner.invoke(app, ["agent", "ui", "--help"])

    assert result.exit_code == 0, result.output
    assert "browser UI" in result.output
