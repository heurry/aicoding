"""Small local SSE server for agent event streams."""

from __future__ import annotations

import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .config import agent_data_dir


def serve_latest_events(workspace: Path, host: str = "127.0.0.1", port: int = 8765) -> None:
    root = agent_data_dir(workspace.resolve()) / "runs"

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802 - required by BaseHTTPRequestHandler
            if self.path != "/events":
                self.send_response(404)
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            seen = 0
            for _ in range(600):
                events_path = _latest_events_path(root)
                if events_path and events_path.exists():
                    lines = events_path.read_text(encoding="utf-8").splitlines()
                    for line in lines[seen:]:
                        self.wfile.write(f"event: message\ndata: {line}\n\n".encode("utf-8"))
                    seen = len(lines)
                self.wfile.flush()
                time.sleep(1)

        def log_message(self, format: str, *args: object) -> None:  # noqa: A002
            return

    ThreadingHTTPServer((host, port), Handler).serve_forever()


def _latest_events_path(root: Path) -> Path | None:
    if not root.exists():
        return None
    runs = sorted((path for path in root.iterdir() if path.is_dir()), key=lambda path: path.name)
    if not runs:
        return None
    return runs[-1] / "events.jsonl"
