# Test Plan: Todo API

## Unit Tests

- 单元测试：Todo 序列化和反序列化。
- 单元测试：空标题校验。
- 单元测试：不存在 ID 的错误。

## Integration Tests

- 创建、更新、查询、删除主链路。
- 写入 JSON 后重新创建 service 并读取数据。

## Manual Demo Tests

- 手工在 Python REPL 中创建 TodoService。
- 手工创建、更新、删除一个 Todo。
