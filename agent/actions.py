"""JSON action parsing for models without native tool calling."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any


class ActionParseError(ValueError):
    pass


@dataclass(frozen=True)
class AgentAction:
    thought: str
    tool: str | None
    args: dict[str, Any] = field(default_factory=dict)
    final: str | None = None


def parse_action(text: str) -> AgentAction:
    payload = _extract_json(text)
    if "content" in payload and "action" not in payload and "final" not in payload:
        content = payload["content"]
        if isinstance(content, str):
            return parse_action(content)
    if "final" in payload:
        return AgentAction(thought=str(payload.get("thought", "")), tool=None, final=str(payload["final"]))
    action = payload.get("action") or {}
    return AgentAction(
        thought=str(payload.get("thought", "")),
        tool=action.get("tool"),
        args=action.get("args") or {},
    )


def _extract_json(text: str) -> dict[str, Any]:
    text = _strip_code_fence(text.strip())
    candidates = [text]
    balanced = _extract_balanced_object(text)
    if balanced and balanced != text:
        candidates.append(balanced)
    last_error: json.JSONDecodeError | None = None
    for candidate in candidates:
        try:
            payload = json.loads(candidate)
            break
        except json.JSONDecodeError as exc:
            last_error = exc
    else:
        detail = f": {last_error.msg}" if last_error else ""
        raise ActionParseError(f"Model output is not valid JSON Action{detail}") from last_error
    if not isinstance(payload, dict):
        raise ActionParseError("JSON Action must be an object")
    return payload


def _strip_code_fence(text: str) -> str:
    if not text.startswith("```"):
        return text
    lines = text.splitlines()
    if lines[0].startswith("```"):
        lines = lines[1:]
    if lines and lines[-1].startswith("```"):
        lines = lines[:-1]
    return "\n".join(lines).strip()


def _extract_balanced_object(text: str) -> str | None:
    start = text.find("{")
    if start < 0:
        return None
    depth = 0
    in_string = False
    escape = False
    for index, char in enumerate(text[start:], start=start):
        if in_string:
            if escape:
                escape = False
            elif char == "\\":
                escape = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return text[start : index + 1]
    return None
