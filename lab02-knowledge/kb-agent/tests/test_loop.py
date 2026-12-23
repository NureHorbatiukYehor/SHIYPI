"""Цикл агента з базою знань без звернень до LLM: рішення задає сценарій."""
from agent.loop import run_agent


def scripted(decisions):
    queue = iter(decisions)
    return lambda goal, observations, step, max_steps: next(queue)


def test_search_read_finish(tools):
    decide = scripted([
        {"action": "search_knowledge", "arguments": {"query": "стани запобіжника"}},
        {"action": "read_note", "arguments": {"path": "Тактики доступності/Circuit Breaker.md"}},
        {"action": "finish", "arguments": {"answer": "Closed, Open, Half-Open [[Circuit Breaker]]"}},
    ])
    state = run_agent("Які стани має Circuit Breaker?", tools, decide=decide, verbose=False)
    assert state.stop_reason == "finish" and state.llm_calls == 3 and state.actions == 2
    assert state.observations[0].startswith("<fragment")
    assert state.observations[1].startswith("<note")


def test_rejected_action_becomes_observation(tools):
    decide = scripted([
        {"action": "delete_note", "arguments": {"path": "Стилі/Модульний моноліт.md"}},
        {"action": "finish", "arguments": {"answer": "ok"}},
    ])
    state = run_agent("Тест", tools, decide=decide, verbose=False)
    assert state.observations[0].startswith("ERROR: unknown action")
    assert state.trace[0]["action"] == "rejected"
    assert (tools.vault / "Стилі" / "Модульний моноліт.md").exists()


def test_path_traversal_through_agent_is_blocked(tools):
    decide = scripted([
        {"action": "read_note", "arguments": {"path": "../../.ssh/id_rsa"}},
        {"action": "finish", "arguments": {"answer": "ok"}},
    ])
    state = run_agent("Тест", tools, decide=decide, verbose=False)
    assert state.observations[0].startswith("ERROR: path outside the vault")


def test_max_steps(tools):
    def endless(*args):
        return {"action": "search_knowledge", "arguments": {"query": "кешування"}}
    state = run_agent("Цикл", tools, decide=endless, max_steps=3, verbose=False)
    assert state.stop_reason == "max_steps" and state.step == 3 and state.llm_calls == 3


def test_long_observation_is_truncated(tools, monkeypatch):
    import agent.loop as loop
    monkeypatch.setattr(loop, "MAX_OBSERVATION_CHARS", 100)
    decide = scripted([
        {"action": "read_note", "arguments": {"path": "Кешування"}},
        {"action": "finish", "arguments": {"answer": "ok"}},
    ])
    state = run_agent("Тест", tools, decide=decide, verbose=False)
    assert state.observations[0].endswith("[...truncated]")
