import pytest

from agent.errors import DecisionError
from agent.validator import validate_decision


@pytest.mark.parametrize("decision", [
    {"action": "search_knowledge", "arguments": {"query": "кешування"}},
    {"action": "search_knowledge", "arguments": {"query": "кешування", "tag": "продуктивність"}},
    {"action": "search_knowledge", "arguments": {"query": "кешування", "tag": None}},
    {"action": "read_note", "arguments": {"path": "Тактики продуктивності/Кешування.md"}},
    {"action": "finish", "arguments": {"answer": "Відповідь [[Кешування]]"}},
])
def test_valid_decisions(decision):
    validate_decision(decision)


@pytest.mark.parametrize("decision, message", [
    ({"action": "delete_note", "arguments": {"path": "x"}}, "unknown action"),
    ({"action": "write_note", "arguments": {"path": "x"}}, "unknown action"),
    ({"action": "search_knowledge", "arguments": "кеш"}, "must be a JSON object"),
    ({"action": "search_knowledge", "arguments": {}}, "missing arguments"),
    ({"action": "read_note", "arguments": {"path": "x", "mode": "w"}}, "unexpected arguments"),
    ({"action": "finish", "arguments": {"answer": "  "}}, "non-empty string"),
    ("not a dict", "JSON object"),
])
def test_invalid_decisions_are_rejected(decision, message):
    with pytest.raises(DecisionError, match=message):
        validate_decision(decision)
