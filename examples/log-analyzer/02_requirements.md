# Requirements: Log Analyzer

## Functional Requirements

- FR-001 解析合法日志行。
- FR-002 统计总日志数。
- FR-003 按 level 统计。
- FR-004 按 service 统计。
- FR-005 输出 ERROR message。

## Error Handling

- 非法行抛出 `LogParseError`。
- CLI 找不到文件时由 argparse 和文件系统错误暴露。
