"""Agent event primitives and JSONL logging."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class AgentEvent:
    type: str
    message: str
    data: dict[str, Any] = field(default_factory=dict)
    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds")
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": self.type,
            "message": self.message,
            "data": self.data,
            "timestamp": self.timestamp,
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False)

    def to_sse(self) -> str:
        return f"event: {self.type}\ndata: {self.to_json()}\n\n"


class EventLogger:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def write(self, event: AgentEvent) -> None:
        with self.path.open("a", encoding="utf-8") as file:
            file.write(event.to_json() + "\n")


def read_events(path: Path) -> list[AgentEvent]:
    if not path.exists():
        return []
    events: list[AgentEvent] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        payload = json.loads(line)
        events.append(
            AgentEvent(
                type=payload["type"],
                message=payload["message"],
                data=payload.get("data", {}),
                timestamp=payload["timestamp"],
            )
        )
    return events
