"""Тести циклу без звернень до API: рішення моделі підміняє сценарій."""

from agent.loop import run_agent


def scripted(decisions):
    queue = iter(decisions)

    def decide(goal, observations, step, max_steps):
        return next(queue)

    return decide


def test_lookup_then_finish():
    decide = scripted([
        {"action": "lookup_principle", "arguments": {"name": "isp"},
         "decision_summary": "Потрібні дані про ISP."},
        {"action": "finish", "arguments": {"answer": "ISP розділяє інтерфейси."},
         "decision_summary": "Даних достатньо."},
    ])
    state = run_agent("Що таке ISP?", decide=decide, verbose=False)
    assert state.stop_reason == "finish"
    assert state.llm_calls == 2
    assert state.actions == 1
    assert state.observations[0].startswith("isp:")


def test_two_actions_in_one_run():
    decide = scripted([
        {"action": "lookup_principle", "arguments": {"name": "lsp"}},
        {"action": "get_violation_example", "arguments": {"name": "lsp"}},
        {"action": "finish", "arguments": {"answer": "Square/Rectangle."}},
    ])
    state = run_agent("LSP з прикладом порушення", decide=decide, verbose=False)
    assert state.actions == 2
    assert state.observations[1].startswith("lsp violation:")


def test_stops_at_max_steps():
    def endless(goal, observations, step, max_steps):
        return {"action": "lookup_principle", "arguments": {"name": "srp"}}

    state = run_agent("Зациклитися", decide=endless, max_steps=3, verbose=False)
    assert state.stop_reason == "max_steps"
    assert state.step == 3


def test_stops_at_max_llm_calls():
    def endless(goal, observations, step, max_steps):
        return {"action": "lookup_principle", "arguments": {"name": "srp"}}

    state = run_agent("Зациклитися", decide=endless, max_steps=10,
                      max_llm_calls=2, verbose=False)
    assert state.stop_reason == "max_llm_calls"
    assert state.llm_calls == 2


def test_invalid_action_becomes_observation():
    decide = scripted([
        {"action": "rm_rf", "arguments": {}},
        {"action": "finish", "arguments": {"answer": "ok"}},
    ])
    state = run_agent("Тест", decide=decide, verbose=False)
    assert state.observations[0].startswith("ERROR: unknown action")
    assert state.stop_reason == "finish"
