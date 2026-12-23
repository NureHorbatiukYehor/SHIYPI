"""Модульні тести інструментів ADK-агента (без звернень до моделі)."""

from app.environment import NOT_FOUND, get_violation_example, lookup_principle


def test_lookup_existing():
    assert lookup_principle("dip").startswith("dip:")


def test_lookup_missing():
    assert lookup_principle("law of demeter").startswith(NOT_FOUND)


def test_violation_example():
    assert get_violation_example("srp").startswith("srp violation:")


def test_agent_has_both_tools():
    from app.agent import root_agent

    names = {getattr(t, "__name__", getattr(t, "name", "")) for t in root_agent.tools}
    assert {"lookup_principle", "get_violation_example"} <= names
