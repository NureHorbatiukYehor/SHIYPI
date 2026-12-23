import pytest

from agent.errors import DecisionError
from agent.reasoning import parse_decision
from agent.validator import validate_decision


def test_valid_lookup():
    validate_decision({"action": "lookup_principle", "arguments": {"name": "srp"}})


def test_valid_second_action():
    validate_decision({"action": "get_violation_example", "arguments": {"name": "lsp"}})


@pytest.mark.parametrize("decision", [
    {"action": "delete_files", "arguments": {}},                  # дії немає у whitelist
    {"action": "lookup_principle", "arguments": {}},              # бракує аргументу
    {"action": "lookup_principle", "arguments": {"name": 42}},    # хибний тип
    {"action": "lookup_principle", "arguments": {"name": "  "}},  # порожній рядок
    {"action": "lookup_principle", "arguments": {"name": "srp", "path": "/"}},  # зайвий
    {"action": "finish"},                                         # немає arguments
])
def test_invalid_decisions(decision):
    with pytest.raises(DecisionError):
        validate_decision(decision)


def test_invalid_json_is_decision_error():
    with pytest.raises(DecisionError):
        parse_decision("Мабуть, варто знайти SRP...")
