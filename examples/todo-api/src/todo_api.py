from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


class TodoNotFound(LookupError):
    pass


@dataclass(frozen=True)
class Todo:
    id: int
    title: str
    completed: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "title": self.title, "completed": self.completed}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Todo":
        return cls(id=int(data["id"]), title=str(data["title"]), completed=bool(data["completed"]))


class TodoService:
    def __init__(self, storage_path: str | Path | None = None) -> None:
        self.storage_path = Path(storage_path) if storage_path else None
        self._todos: dict[int, Todo] = {}
        self._next_id = 1
        self._load()

    def create(self, title: str) -> Todo:
        title = self._normalize_title(title)
        todo = Todo(id=self._next_id, title=title)
        self._todos[todo.id] = todo
        self._next_id += 1
        self._save()
        return todo

    def list_todos(self) -> list[Todo]:
        return [self._todos[todo_id] for todo_id in sorted(self._todos)]

    def get(self, todo_id: int) -> Todo:
        try:
            return self._todos[todo_id]
        except KeyError as exc:
            raise TodoNotFound(f"Todo {todo_id} not found") from exc

    def update(
        self,
        todo_id: int,
        *,
        title: str | None = None,
        completed: bool | None = None,
    ) -> Todo:
        current = self.get(todo_id)
        next_title = current.title if title is None else self._normalize_title(title)
        next_completed = current.completed if completed is None else completed
        updated = Todo(id=current.id, title=next_title, completed=next_completed)
        self._todos[todo_id] = updated
        self._save()
        return updated

    def delete(self, todo_id: int) -> None:
        self.get(todo_id)
        del self._todos[todo_id]
        self._save()

    def _load(self) -> None:
        if not self.storage_path or not self.storage_path.exists():
            return
        data = json.loads(self.storage_path.read_text(encoding="utf-8"))
        todos = [Todo.from_dict(item) for item in data]
        self._todos = {todo.id: todo for todo in todos}
        self._next_id = max(self._todos, default=0) + 1

    def _save(self) -> None:
        if not self.storage_path:
            return
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        data = [todo.to_dict() for todo in self.list_todos()]
        self.storage_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    @staticmethod
    def _normalize_title(title: str) -> str:
        title = title.strip()
        if not title:
            raise ValueError("Todo title must not be empty")
        return title
