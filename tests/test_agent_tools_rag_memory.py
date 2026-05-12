from pathlib import Path

from aicoding.agent.config import ToolsConfig, WorkspaceConfig
from aicoding.agent.memory import MemoryStore
from aicoding.agent.rag import RAGIndex, split_text, tokenize
from aicoding.agent.tools import build_workspace_tools


def test_workspace_tools_read_search_and_write_guard(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text("hello agent\nsecond line", encoding="utf-8")
    registry = build_workspace_tools(tmp_path, ToolsConfig())

    listed = registry.execute("list_files", {})
    read = registry.execute("read_file", {"path": "README.md"})
    searched = registry.execute("search_text", {"pattern": "agent"})
    write = registry.execute("write_file", {"path": "out.txt", "content": "blocked"})

    assert listed.success is True
    assert "README.md" in listed.output
    assert read.output == "hello agent\nsecond line"
    assert searched.data["matches"][0]["line"] == 1
    assert write.success is False
    assert "disabled" in write.error


def test_workspace_tools_reject_path_escape(tmp_path: Path) -> None:
    registry = build_workspace_tools(tmp_path, ToolsConfig())

    result = registry.execute("read_file", {"path": "../outside.txt"})

    assert result.success is False
    assert "escapes workspace" in result.error


def test_rag_index_returns_ranked_context(tmp_path: Path) -> None:
    (tmp_path / "a.md").write_text("incremental sync dry run files", encoding="utf-8")
    (tmp_path / "b.md").write_text("todo api create delete", encoding="utf-8")
    index = RAGIndex(tmp_path, WorkspaceConfig())

    count = index.index_workspace()
    results = index.query("sync dry run", limit=1)

    assert count == 2
    assert results[0].path == "a.md"
    assert results[0].score > 0


def test_text_chunking_and_tokenization() -> None:
    chunks = split_text("hello world\n\nsecond paragraph", max_chars=20)

    assert chunks == ["hello world", "second paragraph"]
    assert tokenize("Hello 增量-sync") == ["hello", "增量-sync"]


def test_memory_store_summarizes_session(tmp_path: Path) -> None:
    store = MemoryStore(tmp_path)

    store.add("s1", "goal", "实现增量同步")
    store.add("s1", "decision", "默认关闭写入")

    summary = store.summarize("s1")

    assert "[goal] 实现增量同步" in summary
    assert "[decision] 默认关闭写入" in summary
