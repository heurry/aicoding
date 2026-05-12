import pytest

from log_analyzer import LogParseError, analyze_lines, parse_line


def test_parse_line() -> None:
    record = parse_line("2026-05-11T10:00:00Z INFO api request-start")

    assert record.level == "INFO"
    assert record.service == "api"
    assert record.message == "request-start"


def test_parse_line_rejects_invalid_input() -> None:
    with pytest.raises(LogParseError):
        parse_line("not a valid log")


def test_analyze_lines() -> None:
    result = analyze_lines(
        [
            "2026-05-11T10:00:00Z INFO api request-start",
            "2026-05-11T10:00:01Z WARN api slow-request",
            "2026-05-11T10:00:02Z ERROR worker failed-job",
        ]
    )

    assert result == {
        "total": 3,
        "by_level": {"ERROR": 1, "INFO": 1, "WARN": 1},
        "by_service": {"api": 2, "worker": 1},
        "errors": ["failed-job"],
    }
