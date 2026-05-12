import pytest

from aicoding.agent.actions import ActionParseError, parse_action


def test_parse_action_extracts_balanced_json_from_extra_text() -> None:
    action = parse_action('模型输出：{"thought":"read","action":{"tool":"read_file","args":{"path":"README.md"}}}')

    assert action.thought == "read"
    assert action.tool == "read_file"
    assert action.args == {"path": "README.md"}


def test_parse_action_unwraps_content_payload() -> None:
    action = parse_action('{"content":"\\n\\n{\\"thought\\":\\"done\\",\\"final\\":\\"ok\\"}"}')

    assert action.final == "ok"


def test_parse_action_rejects_truncated_json() -> None:
    with pytest.raises(ActionParseError):
        parse_action('{"thought":"write","action":{"tool":"write_file","args":{"content":"too long"')
