# Design: Todo API

## Technical Stack

- Python standard library.
- `dataclasses` for the domain model.
- JSON file for local persistence.
- pytest for tests.

## Module Design

- `Todo`：领域模型。
- `TodoService`：CRUD 和持久化。
- `TodoNotFound`：资源不存在错误。

## Data Structure

```json
{"id": 1, "title": "write tests", "completed": false}
```
