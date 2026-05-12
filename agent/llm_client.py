"""OpenAI-compatible vLLM client."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Iterable, Iterator

from .config import LLMConfig


@dataclass(frozen=True)
class ChatResult:
    content: str
    raw: dict[str, Any]
    tool_calls: list[dict[str, Any]] = field(default_factory=list)


class LLMClientError(RuntimeError):
    pass


class VLLMClient:
    def __init__(self, config: LLMConfig) -> None:
        self.config = config

    def chat(
        self,
        messages: list[dict[str, str]],
        *,
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.2,
    ) -> ChatResult:
        payload = self.build_payload(messages, tools=tools, temperature=temperature, stream=False)
        raw = self._post_json("/chat/completions", payload)
        return parse_chat_result(raw)

    def stream_chat(
        self,
        messages: list[dict[str, str]],
        *,
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.2,
    ) -> Iterator[str]:
        payload = self.build_payload(messages, tools=tools, temperature=temperature, stream=True)
        yield from self._post_stream("/chat/completions", payload)

    def build_payload(
        self,
        messages: list[dict[str, str]],
        *,
        tools: list[dict[str, Any]] | None,
        temperature: float,
        stream: bool,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": self.config.model,
            "messages": messages,
            "temperature": temperature,
            "stream": stream,
        }
        max_tokens = self._safe_max_tokens(messages)
        if max_tokens > 0:
            payload["max_tokens"] = max_tokens
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
        return payload

    def _post_json(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        request = self._build_request(path, payload)
        try:
            with urllib.request.urlopen(request, timeout=self.config.timeout_seconds) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise LLMClientError(_http_error_message("vLLM request failed", exc)) from exc
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise LLMClientError(f"vLLM request failed: {exc}") from exc

    def _post_stream(self, path: str, payload: dict[str, Any]) -> Iterator[str]:
        request = self._build_request(path, payload)
        try:
            with urllib.request.urlopen(request, timeout=self.config.timeout_seconds) as response:
                yield from parse_sse_chunks(response)
        except urllib.error.HTTPError as exc:
            raise LLMClientError(_http_error_message("vLLM stream failed", exc)) from exc
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise LLMClientError(f"vLLM stream failed: {exc}") from exc

    def _build_request(self, path: str, payload: dict[str, Any]) -> urllib.request.Request:
        url = self.config.base_url.rstrip("/") + path
        body = json.dumps(payload).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.config.api_key}",
        }
        return urllib.request.Request(url, data=body, headers=headers, method="POST")

    def _safe_max_tokens(self, messages: list[dict[str, str]]) -> int:
        requested = self.config.max_tokens
        if requested <= 0 or self.config.context_window <= 0:
            return requested
        estimated_input = estimate_message_tokens(messages)
        # Leave a small buffer for chat template/tool metadata that the client
        # cannot count exactly without the model tokenizer.
        available = self.config.context_window - estimated_input - 256
        if available <= 0:
            return min(requested, 256)
        return max(1, min(requested, available))


def parse_chat_result(raw: dict[str, Any]) -> ChatResult:
    try:
        message = raw["choices"][0]["message"]
    except (KeyError, IndexError, TypeError) as exc:
        raise LLMClientError("Invalid chat completion response") from exc
    return ChatResult(
        content=message.get("content") or "",
        raw=raw,
        tool_calls=message.get("tool_calls") or [],
    )


def estimate_message_tokens(messages: list[dict[str, str]]) -> int:
    """Return a conservative token estimate without depending on a tokenizer."""

    total = 0
    for message in messages:
        total += 4
        total += _estimate_text_tokens(str(message.get("role", "")))
        total += _estimate_text_tokens(str(message.get("content", "")))
    return total + 8


def _estimate_text_tokens(text: str) -> int:
    if not text:
        return 0
    ascii_chars = 0
    non_ascii_chars = 0
    for char in text:
        if ord(char) < 128:
            ascii_chars += 1
        else:
            non_ascii_chars += 1
    return (ascii_chars + 3) // 4 + non_ascii_chars


def _http_error_message(prefix: str, exc: urllib.error.HTTPError) -> str:
    body = exc.read().decode("utf-8", errors="replace").strip()
    if body:
        return f"{prefix}: HTTP {exc.code} {exc.reason}: {body}"
    return f"{prefix}: HTTP {exc.code} {exc.reason}"


def parse_sse_chunks(lines: Iterable[bytes]) -> Iterator[str]:
    for raw_line in lines:
        line = raw_line.decode("utf-8").strip()
        if not line or not line.startswith("data:"):
            continue
        data = line.removeprefix("data:").strip()
        if data == "[DONE]":
            break
        payload = json.loads(data)
        delta = payload.get("choices", [{}])[0].get("delta", {})
        content = delta.get("content")
        if content:
            yield content
