"""Browser UI and HTTP API for local agent runs."""

from __future__ import annotations

import json
import mimetypes
import threading
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from pathlib import Path
from typing import Callable
from urllib.parse import urlparse
from uuid import uuid4

from .config import RuntimeConfig, agent_data_dir
from .events import AgentEvent
from .executor import AgentExecutor, RunResult
from ..generator import create_workspace

ExecutorFactory = Callable[[Path, RuntimeConfig], AgentExecutor]


def serve_agent_ui(
    workspace: Path,
    config: RuntimeConfig,
    *,
    host: str = "127.0.0.1",
    port: int = 8766,
    executor_factory: ExecutorFactory | None = None,
) -> None:
    server = create_agent_ui_server(
        workspace,
        config,
        host=host,
        port=port,
        executor_factory=executor_factory,
    )
    server.serve_forever()


def create_agent_ui_server(
    workspace: Path,
    config: RuntimeConfig,
    *,
    host: str = "127.0.0.1",
    port: int = 8766,
    executor_factory: ExecutorFactory | None = None,
) -> ThreadingHTTPServer:
    workspace = workspace.resolve()
    factory = executor_factory or (lambda path, runtime_config: AgentExecutor(path, runtime_config))
    states: dict[str, dict[str, str]] = {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler API
            parsed = urlparse(self.path)
            if parsed.path == "/":
                self._send_asset("index.html", "text/html; charset=utf-8")
                return
            if parsed.path.startswith("/assets/"):
                self._send_asset(parsed.path.removeprefix("/assets/"))
                return
            if parsed.path == "/api/status":
                self._send_json(
                    {
                        "workspace": str(workspace),
                        "mode": config.agent.mode,
                        "model": config.llm.model,
                        "timeout_seconds": config.llm.timeout_seconds,
                        "max_tokens": config.llm.max_tokens,
                        "context_window": config.llm.context_window,
                        "native_tool_call": config.agent.enable_native_tool_call,
                        "allow_write": config.tools.allow_write,
                        "allow_shell": config.tools.allow_shell,
                    }
                )
                return
            if parsed.path.startswith("/api/runs/") and parsed.path.endswith("/events"):
                run_id = parsed.path.split("/")[3]
                self._stream_events(run_id)
                return
            self._send_json({"error": "not found"}, status=HTTPStatus.NOT_FOUND)

        def do_POST(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler API
            if self.path != "/api/runs":
                if self.path == "/api/workspaces":
                    self._create_workspace()
                    return
                self._send_json({"error": "not found"}, status=HTTPStatus.NOT_FOUND)
                return
            try:
                body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
                payload = json.loads(body.decode("utf-8") or "{}")
                task = str(payload.get("task") or "").strip()
                run_workspace = _resolve_child_workspace(workspace, payload.get("workspace"))
            except (ValueError, json.JSONDecodeError) as exc:
                self._send_json({"error": f"invalid request: {exc}"}, status=HTTPStatus.BAD_REQUEST)
                return
            if not task:
                self._send_json({"error": "task is required"}, status=HTTPStatus.BAD_REQUEST)
                return
            run_id = uuid4().hex[:12]
            states[run_id] = {"status": "running", "task": task, "workspace": str(run_workspace)}
            _write_bootstrap_event(run_workspace, run_id, task)
            thread = threading.Thread(
                target=_run_agent,
                args=(factory, run_workspace, config, task, run_id, states),
                daemon=True,
            )
            thread.start()
            self._send_json({"run_id": run_id, "events_url": f"/api/runs/{run_id}/events"})

        def _stream_events(self, run_id: str) -> None:
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            run_workspace = Path(states.get(run_id, {}).get("workspace", str(workspace)))
            events_path = _events_path(run_workspace, run_id)
            seen = 0
            for _ in range(900):
                if events_path.exists():
                    lines = events_path.read_text(encoding="utf-8").splitlines()
                    for line in lines[seen:]:
                        self.wfile.write(f"event: agent\ndata: {line}\n\n".encode("utf-8"))
                    seen = len(lines)
                    if any('"type": "final"' in line for line in lines):
                        break
                if states.get(run_id, {}).get("status") == "failed":
                    break
                self.wfile.flush()
                time.sleep(0.5)
            self.wfile.flush()

        def _create_workspace(self) -> None:
            try:
                body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
                payload = json.loads(body.decode("utf-8") or "{}")
                name = str(payload.get("name") or "").strip()
                requirement = str(payload.get("requirement") or "").strip()
                target = _resolve_new_workspace(workspace, name)
            except (ValueError, json.JSONDecodeError) as exc:
                self._send_json({"error": f"invalid request: {exc}"}, status=HTTPStatus.BAD_REQUEST)
                return
            if not requirement:
                self._send_json({"error": "requirement is required"}, status=HTTPStatus.BAD_REQUEST)
                return
            if target.exists():
                self._send_json(
                    {"error": f"workspace already exists: {target.relative_to(workspace)}"},
                    status=HTTPStatus.CONFLICT,
                )
                return
            try:
                generated = create_workspace(
                    target,
                    project_name=target.name,
                    requirement=requirement,
                    include_original_requirement=True,
                )
            except FileExistsError as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.CONFLICT)
                return
            files = [str(item.path.relative_to(target)) for item in generated]
            self._send_json(
                {
                    "name": target.name,
                    "workspace": str(target.relative_to(workspace)),
                    "path": str(target),
                    "files": files,
                },
                status=HTTPStatus.CREATED,
            )

        def _send_asset(self, name: str, content_type: str | None = None) -> None:
            if "/" in name or "\\" in name:
                self._send_json({"error": "invalid asset"}, status=HTTPStatus.BAD_REQUEST)
                return
            try:
                content = resources.files("aicoding.agent.web_assets").joinpath(name).read_bytes()
            except FileNotFoundError:
                self._send_json({"error": "asset not found"}, status=HTTPStatus.NOT_FOUND)
                return
            content_type = content_type or mimetypes.guess_type(name)[0] or "application/octet-stream"
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)

        def _send_json(self, payload: dict[str, object], status: HTTPStatus = HTTPStatus.OK) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: object) -> None:  # noqa: A002
            return

    return ThreadingHTTPServer((host, port), Handler)


def _run_agent(
    factory: ExecutorFactory,
    workspace: Path,
    config: RuntimeConfig,
    task: str,
    run_id: str,
    states: dict[str, dict[str, str]],
) -> None:
    try:
        result: RunResult = factory(workspace, config).run(task, run_id=run_id)
        states[run_id] = {
            "status": "done",
            "task": task,
            "report": str(result.report_path),
        }
    except Exception as exc:  # noqa: BLE001 - web API must surface failed agent runs
        states[run_id] = {"status": "failed", "task": task, "error": str(exc)}
        _append_event(workspace, run_id, AgentEvent("error", f"Agent UI run failed: {exc}"))
        _append_event(workspace, run_id, AgentEvent("final", f"Agent UI run failed: {exc}"))


def _write_bootstrap_event(workspace: Path, run_id: str, task: str) -> None:
    _append_event(workspace, run_id, AgentEvent("queued", "Run queued from web UI", {"run_id": run_id, "task": task}))


def _append_event(workspace: Path, run_id: str, event: AgentEvent) -> None:
    path = _events_path(workspace, run_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as file:
        file.write(event.to_json() + "\n")


def _events_path(workspace: Path, run_id: str) -> Path:
    return agent_data_dir(workspace) / "runs" / run_id / "events.jsonl"


def _resolve_new_workspace(root: Path, name: str) -> Path:
    if not name:
        raise ValueError("name is required")
    relative = Path(name)
    if relative.is_absolute() or any(part in {"", ".", ".."} for part in relative.parts):
        raise ValueError("workspace name must be a safe relative path")
    target = (root / relative).resolve()
    if not target.is_relative_to(root):
        raise ValueError("workspace path escapes root")
    return target


def _resolve_child_workspace(root: Path, value: object) -> Path:
    if value is None or str(value).strip() == "":
        return root
    target = _resolve_new_workspace(root, str(value).strip())
    if not target.exists() or not target.is_dir():
        raise ValueError(f"workspace does not exist: {value}")
    return target
