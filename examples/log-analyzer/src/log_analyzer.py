from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, TypedDict


class LogParseError(ValueError):
    pass


class Analysis(TypedDict):
    total: int
    by_level: dict[str, int]
    by_service: dict[str, int]
    errors: list[str]


@dataclass(frozen=True)
class LogRecord:
    timestamp: str
    level: str
    service: str
    message: str


LOG_PATTERN = re.compile(
    r"^(?P<timestamp>\S+)\s+"
    r"(?P<level>DEBUG|INFO|WARN|ERROR)\s+"
    r"(?P<service>[A-Za-z0-9_.-]+)\s+"
    r"(?P<message>.+)$"
)


def parse_line(line: str) -> LogRecord:
    match = LOG_PATTERN.match(line.strip())
    if not match:
        raise LogParseError(f"Invalid log line: {line.rstrip()}")
    return LogRecord(**match.groupdict())


def analyze_lines(lines: Iterable[str]) -> Analysis:
    records = [parse_line(line) for line in lines if line.strip()]
    by_level = Counter(record.level for record in records)
    by_service = Counter(record.service for record in records)
    errors = [record.message for record in records if record.level == "ERROR"]
    return {
        "total": len(records),
        "by_level": dict(sorted(by_level.items())),
        "by_service": dict(sorted(by_service.items())),
        "errors": errors,
    }


def analyze_file(path: str | Path) -> Analysis:
    return analyze_lines(Path(path).read_text(encoding="utf-8").splitlines())


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze fixed-format log files.")
    parser.add_argument("path", help="Log file path.")
    args = parser.parse_args()
    print(json.dumps(analyze_file(args.path), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
