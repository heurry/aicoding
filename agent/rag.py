"""Lightweight local RAG index backed by SQLite."""

from __future__ import annotations

import json
import math
import re
import sqlite3
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from .config import WorkspaceConfig, agent_data_dir

TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_\-\u4e00-\u9fff]+")
TEXT_EXTENSIONS = {
    ".md",
    ".py",
    ".toml",
    ".txt",
    ".yaml",
    ".yml",
    ".json",
    ".log",
}


@dataclass(frozen=True)
class SearchResult:
    path: str
    chunk: str
    score: float


class RAGIndex:
    def __init__(self, workspace: Path, config: WorkspaceConfig) -> None:
        self.workspace = workspace.resolve()
        self.config = config
        self.path = agent_data_dir(self.workspace) / "index.sqlite"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def index_workspace(self) -> int:
        chunks = list(iter_workspace_chunks(self.workspace, self.config))
        with sqlite3.connect(self.path) as conn:
            conn.execute("DELETE FROM chunks")
            conn.executemany(
                "INSERT INTO chunks(path, chunk, tokens) VALUES (?, ?, ?)",
                [
                    (
                        chunk_path,
                        chunk,
                        json.dumps(tokenize(chunk), ensure_ascii=False),
                    )
                    for chunk_path, chunk in chunks
                ],
            )
            conn.commit()
        return len(chunks)

    def query(self, text: str, *, limit: int = 5) -> list[SearchResult]:
        query_tokens = Counter(tokenize(text))
        if not query_tokens:
            return []
        results: list[SearchResult] = []
        with sqlite3.connect(self.path) as conn:
            for path, chunk, raw_tokens in conn.execute("SELECT path, chunk, tokens FROM chunks"):
                chunk_tokens = Counter(json.loads(raw_tokens))
                score = cosine(query_tokens, chunk_tokens)
                if score > 0:
                    results.append(SearchResult(path=path, chunk=chunk, score=score))
        return sorted(results, key=lambda item: item.score, reverse=True)[:limit]

    def _init_db(self) -> None:
        with sqlite3.connect(self.path) as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS chunks ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT,"
                "path TEXT NOT NULL,"
                "chunk TEXT NOT NULL,"
                "tokens TEXT NOT NULL)"
            )
            conn.commit()


def iter_workspace_chunks(workspace: Path, config: WorkspaceConfig) -> Iterable[tuple[str, str]]:
    for include in config.include:
        root = (workspace / include).resolve()
        if root.is_file():
            paths = [root]
        else:
            paths = sorted(root.rglob("*")) if root.exists() else []
        for path in paths:
            if not should_index(path, workspace, config):
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            relative = str(path.relative_to(workspace))
            for chunk in split_text(text):
                yield relative, chunk


def should_index(path: Path, workspace: Path, config: WorkspaceConfig) -> bool:
    if not path.is_file() or path.suffix not in TEXT_EXTENSIONS:
        return False
    relative_parts = path.relative_to(workspace).parts
    return not any(excluded in relative_parts for excluded in config.exclude)


def split_text(text: str, *, max_chars: int = 1200) -> list[str]:
    paragraphs = [part.strip() for part in text.split("\n\n") if part.strip()]
    chunks: list[str] = []
    current = ""
    for paragraph in paragraphs or [text]:
        if len(current) + len(paragraph) + 2 <= max_chars:
            current = f"{current}\n\n{paragraph}".strip()
        else:
            if current:
                chunks.append(current)
            current = paragraph[:max_chars]
    if current:
        chunks.append(current)
    return chunks


def tokenize(text: str) -> list[str]:
    return [match.group(0).lower() for match in TOKEN_PATTERN.finditer(text)]


def cosine(left: Counter[str], right: Counter[str]) -> float:
    common = set(left) & set(right)
    numerator = sum(left[token] * right[token] for token in common)
    left_norm = math.sqrt(sum(value * value for value in left.values()))
    right_norm = math.sqrt(sum(value * value for value in right.values()))
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return numerator / (left_norm * right_norm)
