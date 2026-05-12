# Todo API Example

这是一个面试任务示例，展示如何把“实现 Todo API”拆成需求、MVP、设计、任务、测试和交付报告。

## Run Tests

```bash
PYTHONPATH=examples/todo-api/src pytest examples/todo-api/tests
```

## Demo

```python
from todo_api import TodoService

service = TodoService()
todo = service.create("write tests")
service.update(todo.id, completed=True)
print(service.list_todos())
```
