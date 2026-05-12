import json
import threading
import urllib.request
from pathlib import Path

import pytest

from aicoding.agent.config import RuntimeConfig, agent_data_dir
from aicoding.agent.events import AgentEvent, EventLogger
from aicoding.agent.executor import RunResult
from aicoding.agent.web import create_agent_ui_server


class FakeWebExecutor:
    def __init__(self, workspace: Path, config: RuntimeConfig) -> None:
        self.workspace = workspace
        self.config = config

    def run(self, task: str, *, run_id: str | None = None) -> RunResult:
        assert run_id is not None
        run_dir = agent_data_dir(self.workspace) / "runs" / run_id
        events_path = run_dir / "events.jsonl"
        report_path = run_dir / "report.md"
        logger = EventLogger(events_path)
        logger.write(AgentEvent("plan", "fake plan", {"items": ["read", "final"]}))
        logger.write(AgentEvent("tool_call", "Calling read_file", {"tool": "read_file"}))
        logger.write(AgentEvent("final", f"done: {task}"))
        report_path.write_text("# Report\n", encoding="utf-8")
        return RunResult(
            run_id=run_id,
            final=f"done: {task}",
            events_path=events_path,
            report_path=report_path,
            steps=1,
        )


def test_agent_web_ui_serves_assets_status_and_events(tmp_path: Path) -> None:
    try:
        server = create_agent_ui_server(
            tmp_path,
            RuntimeConfig(),
            host="127.0.0.1",
            port=0,
            executor_factory=lambda workspace, config: FakeWebExecutor(workspace, config),
        )
    except PermissionError as exc:
        pytest.skip(f"socket binding is not permitted in this sandbox: {exc}")
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        html = urllib.request.urlopen(f"{base_url}/", timeout=3).read().decode("utf-8")
        status = json.loads(
            urllib.request.urlopen(f"{base_url}/api/status", timeout=3).read().decode("utf-8")
        )
        workspace_request = urllib.request.Request(
            f"{base_url}/api/workspaces",
            data=json.dumps({"name": "web-task", "requirement": "做一个 CLI 工具"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        workspace_payload = json.loads(
            urllib.request.urlopen(workspace_request, timeout=3).read().decode("utf-8")
        )
        request = urllib.request.Request(
            f"{base_url}/api/runs",
            data=json.dumps({"task": "hello agent", "workspace": "web-task"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        run_payload = json.loads(urllib.request.urlopen(request, timeout=3).read().decode("utf-8"))
        events = (
            urllib.request.urlopen(f"{base_url}{run_payload['events_url']}", timeout=5)
            .read()
            .decode("utf-8")
        )
    finally:
        server.shutdown()
        server.server_close()

    assert "AI Coding Agent" in html
    assert status["mode"] == "plan-execute-replan"
    assert status["timeout_seconds"] == 300
    assert status["max_tokens"] == 4096
    assert status["context_window"] == 32768
    assert workspace_payload["workspace"] == "web-task"
    assert (tmp_path / "web-task" / "original_requirement.md").exists()
    assert (tmp_path / "web-task" / "00_problem_brief.md").exists()
    assert len(run_payload["run_id"]) == 12
    assert "fake plan" in events
    assert "done: hello agent" in events
