import pytest

from todo_api import Todo, TodoNotFound, TodoService


def test_todo_round_trip() -> None:
    todo = Todo(id=1, title="write tests", completed=True)

    assert Todo.from_dict(todo.to_dict()) == todo


def test_crud_workflow() -> None:
    service = TodoService()

    todo = service.create("write tests")
    updated = service.update(todo.id, completed=True)

    assert updated.completed is True
    assert service.get(todo.id).title == "write tests"
    assert service.list_todos() == [updated]

    service.delete(todo.id)

    assert service.list_todos() == []
    with pytest.raises(TodoNotFound):
        service.get(todo.id)


def test_rejects_empty_title() -> None:
    service = TodoService()

    with pytest.raises(ValueError, match="must not be empty"):
        service.create("   ")


def test_persistence_round_trip(tmp_path) -> None:
    storage_path = tmp_path / "todos.json"
    service = TodoService(storage_path)
    todo = service.create("persist me")

    loaded = TodoService(storage_path)

    assert loaded.get(todo.id).title == "persist me"
