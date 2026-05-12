# Problem Brief: Log Analyzer

## Background

面试官希望通过一个文本处理任务考察解析、统计、边界条件和 CLI 设计。

## Core Problem

读取结构化日志行，统计日志级别和服务分布，并提取错误信息。

## Inputs

- 文本日志文件。
- 每行格式：`timestamp LEVEL service message`。

## Outputs

- 总行数。
- 按日志级别统计。
- 按服务统计。
- ERROR 信息列表。
