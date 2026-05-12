from pathlib import Path
from urllib.error import HTTPError

from aicoding.agent.config import LLMConfig, load_config, write_default_config
from aicoding.agent.llm_client import (
    ChatResult,
    VLLMClient,
    _http_error_message,
    estimate_message_tokens,
    parse_chat_result,
    parse_sse_chunks,
)


def test_default_config_round_trip(tmp_path: Path) -> None:
    path = tmp_path / "aicoding-agent.yaml"

    write_default_config(path)
    config = load_config(path)

    assert config.llm.base_url == "http://127.0.0.1:8000/v1"
    assert config.llm.timeout_seconds == 300
    assert config.llm.max_tokens == 4096
    assert config.llm.context_window == 32768
    assert config.agent.max_steps == 8
    assert config.agent.enable_native_tool_call is False
    assert config.tools.allow_write is False


def test_vllm_payload_includes_max_tokens() -> None:
    client = VLLMClient(LLMConfig(max_tokens=512))

    payload = client.build_payload(
        [{"role": "user", "content": "hello"}],
        tools=None,
        temperature=0.2,
        stream=False,
    )

    assert payload["max_tokens"] == 512


def test_vllm_payload_caps_max_tokens_to_context_window() -> None:
    client = VLLMClient(LLMConfig(max_tokens=30000, context_window=32768))

    payload = client.build_payload(
        [{"role": "user", "content": "x" * 12000}],
        tools=None,
        temperature=0.2,
        stream=False,
    )

    assert payload["max_tokens"] < 30000
    assert payload["max_tokens"] + estimate_message_tokens([{"role": "user", "content": "x" * 12000}]) < 32768


def test_parse_chat_result_reads_content_and_tool_calls() -> None:
    raw = {
        "choices": [
            {
                "message": {
                    "content": "hello",
                    "tool_calls": [{"id": "1", "function": {"name": "read_file"}}],
                }
            }
        ]
    }

    result = parse_chat_result(raw)

    assert result == ChatResult(content="hello", raw=raw, tool_calls=raw["choices"][0]["message"]["tool_calls"])


def test_parse_sse_chunks_yields_content() -> None:
    chunks = [
        b'data: {"choices":[{"delta":{"content":"he"}}]}\n\n',
        b'data: {"choices":[{"delta":{"content":"llo"}}]}\n\n',
        b"data: [DONE]\n\n",
    ]

    assert list(parse_sse_chunks(chunks)) == ["he", "llo"]


def test_http_error_message_includes_response_body() -> None:
    error = HTTPError(
        url="http://127.0.0.1:8000/v1/chat/completions",
        code=404,
        msg="Not Found",
        hdrs={},
        fp=BytesBody(b'{"error":{"message":"model does not exist"}}'),
    )

    message = _http_error_message("vLLM request failed", error)

    assert "HTTP 404" in message
    assert "model does not exist" in message


class BytesBody:
    def __init__(self, body: bytes) -> None:
        self.body = body

    def read(self) -> bytes:
        return self.body

    def close(self) -> None:
        return None
