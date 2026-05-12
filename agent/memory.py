"""SQLite-backed session memory for local agent runs."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from .config import agent_data_dir


@dataclass(frozen=True)
class MemoryItem:
    session_id: str
    kind: str
    content: str
    created_at: str


class MemoryStore:
    def __init__(self, workspace: Path) -> None:
        self.path = agent_data_dir(workspace.resolve()) / "memory.sqlite"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def add(self, session_id: str, kind: str, content: str) -> None:
        with sqlite3.connect(self.path) as conn:
            conn.execute(
                "INSERT INTO memories(session_id, kind, content, created_at) VALUES (?, ?, ?, ?)",
                (session_id, kind, content, _now()),
            )
            conn.commit()

    def list(self, session_id: str, *, limit: int = 20) -> list[MemoryItem]:
        with sqlite3.connect(self.path) as conn:
            rows = conn.execute(
                "SELECT session_id, kind, content, created_at FROM memories "
                "WHERE session_id = ? ORDER BY id DESC LIMIT ?",
                (session_id, limit),
            ).fetchall()
        return [MemoryItem(*row) for row in rows]

    def summarize(self, session_id: str, *, limit: int = 10) -> str:
        items = list(reversed(self.list(session_id, limit=limit)))
        if not items:
            return "无历史记忆。"
        return "\n".join(f"- [{item.kind}] {item.content}" for item in items)

    def _init_db(self) -> None:
        with sqlite3.connect(self.path) as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS memories ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT,"
                "session_id TEXT NOT NULL,"
                "kind TEXT NOT NULL,"
                "content TEXT NOT NULL,"
                "created_at TEXT NOT NULL)"
            )
            conn.commit()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
