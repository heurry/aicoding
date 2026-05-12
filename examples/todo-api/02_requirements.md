# Requirements: Todo API

## Functional Requirements

- FR-001 用户可以创建非空标题的 Todo。
- FR-002 用户可以查询列表和单个 Todo。
- FR-003 用户可以更新标题和完成状态。
- FR-004 用户可以删除 Todo。
- FR-005 数据可以保存到本地 JSON 文件。

## Error Handling

- 空标题返回 `ValueError`。
- 不存在的 ID 返回 `TodoNotFound`。
