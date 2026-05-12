from pathlib import Path

from aicoding.agent.config import AgentConfig, RuntimeConfig
from aicoding.agent.executor import AgentExecutor
from aicoding.agent.llm_client import ChatResult
from aicoding.agent.memory import MemoryStore


class FakeLLM:
    def __init__(self, outputs: list[str]) -> None:
        self.outputs = outputs
        self.calls = 0

    def chat(self, messages, *, tools=None, temperature=0.2):  # noqa: ANN001
        _ = messages, tools, temperature
        output = self.outputs[self.calls]
        self.calls += 1
        return ChatResult(content=output, raw={"choices": []})


class CapturingLLM(FakeLLM):
    def __init__(self, outputs: list[str]) -> None:
        super().__init__(outputs)
        self.seen_tools = []

    def chat(self, messages, *, tools=None, temperature=0.2):  # noqa: ANN001
        self.seen_tools.append(tools)
        return super().chat(messages, tools=tools, temperature=temperature)


def test_agent_executor_runs_json_action_loop(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text("agent context", encoding="utf-8")
    llm = CapturingLLM(
        [
            '{"thought":"read context","action":{"tool":"read_file","args":{"path":"README.md"}}}',
            '{"thought":"done","final":"完成读取上下文"}',
        ]
    )
    config = RuntimeConfig(agent=AgentConfig(max_steps=3, session_id="test-session"))

    result = AgentExecutor(tmp_path, config, llm=llm).run("读取 README")

    assert result.final == "完成读取上下文"
    assert result.events_path.exists()
    assert result.report_path.exists()
    assert "read_file" in result.events_path.read_text(encoding="utf-8")
    assert "完成读取上下文" in result.report_path.read_text(encoding="utf-8")
    assert "读取 README" in MemoryStore(tmp_path).summarize("test-session")
    assert llm.seen_tools == [None, None]


def test_agent_executor_records_invalid_json_as_error(tmp_path: Path) -> None:
    llm = FakeLLM(["not json"])
    config = RuntimeConfig(agent=AgentConfig(max_steps=1))

    result = AgentExecutor(tmp_path, config, llm=llm).run("bad output")

    assert result.final.startswith("Agent run failed")
    assert "error" in result.events_path.read_text(encoding="utf-8")


def test_agent_executor_retries_invalid_json_action(tmp_path: Path) -> None:
    llm = FakeLLM(["not json", '{"thought":"fixed","final":"ok"}'])
    config = RuntimeConfig(agent=AgentConfig(max_steps=2))

    result = AgentExecutor(tmp_path, config, llm=llm).run("recover")

    assert result.final == "ok"
    events = result.events_path.read_text(encoding="utf-8")
    assert "Invalid JSON Action at step 1" in events
    assert llm.calls == 2


def test_agent_executor_prefers_native_tool_calls(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text("native tool call", encoding="utf-8")

    class NativeToolLLM:
        def __init__(self) -> None:
            self.calls = 0

        def chat(self, messages, *, tools=None, temperature=0.2):  # noqa: ANN001
            _ = messages, tools, temperature
            self.calls += 1
            if self.calls == 1:
                return ChatResult(
                    content="",
                    raw={"choices": []},
                    tool_calls=[
                        {
                            "function": {
                                "name": "read_file",
                                "arguments": '{"path": "README.md"}',
                            }
                        }
                    ],
                )
            return ChatResult(content='{"thought":"done","final":"ok"}', raw={"choices": []})

    result = AgentExecutor(
        tmp_path,
        RuntimeConfig(agent=AgentConfig(max_steps=3, enable_native_tool_call=True)),
        llm=NativeToolLLM(),
    ).run("read")

    assert result.final == "ok"
    assert "native tool_call" in result.events_path.read_text(encoding="utf-8")
