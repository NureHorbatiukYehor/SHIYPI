"""Сервіс без мережі: підмінні моделі, лексичні ембединги, тимчасова база."""

import pytest

from app.agent import build_workflow
from tests.fixtures import ANALYST, APPROVE, CITATION, QUESTION, REQUEST, REVISE, SPEC, team_script
from tests.scripted import ScriptedLlm
from workbench.runner import run_agent


def test_team_gets_context_from_knowledge_base(service):
    events = []
    run = service.run_team(REQUEST, on_event=events.append)
    nodes = [e["node"] for e in events]
    assert nodes.index("intake") < nodes.index("retrieve_context") < nodes.index("requirement_analyst")
    assert run.state["kb_context"].startswith("<fragment") and len(run.cases) == 7
    assert run.stop_reason == "approved" and run.llm_calls == 4


def test_only_analyst_sees_knowledge_base():
    model = ScriptedLlm(team_script())
    fragment = '<fragment source="[[A#B]]" path="A.md">60 секунд</fragment>'
    run_agent(build_workflow(model, kb_search=lambda query: fragment), REQUEST)
    prompts = dict(model.prompts)
    assert fragment in prompts[ANALYST]
    assert not any(fragment in text for marker, text in prompts.items() if marker != ANALYST)


def test_ask_returns_sources_and_links(service):
    answer = service.ask(QUESTION)
    assert CITATION in [s["label"] for s in answer.sources] and answer.invalid_citations == []
    text = service.link_citations(answer.text, answer.sources)
    assert f"[{CITATION}](obsidian://open?vault=demo-vault&file=" in text and "[[" not in text


def test_unknown_citation_is_reported(make_service):
    answer = make_service(answer="Так [[Вигадана нотатка#Розділ]].").ask(QUESTION)
    assert answer.invalid_citations == ["Вигадана нотатка#Розділ"]


def test_revise_loop_works_with_context(make_service):
    run = make_service(script=team_script(lead=[REVISE, APPROVE])).run_team(REQUEST)
    assert run.state["round"] == 2 and run.llm_calls == 7 and run.stop_reason == "approved"


def test_run_is_restored_from_history(service):
    run = service.run_team(REQUEST)
    restored = service.load_team_run(run.run_id)
    assert restored == run and restored.csv(["Low"]).count("EC-02") == 1


def test_save_requires_human_and_happens_once(service):
    run = service.run_team(REQUEST)
    for reviewer, confirmed in (("Іваненко", False), ("  ", True)):
        with pytest.raises(ValueError):
            service.save_suite(run.run_id, reviewer, confirmed)
    assert not (service.vault / "Inbox").exists()
    path = service.save_suite(run.run_id, "Іваненко", True)
    assert path.parent.name == "Inbox" and 'approved_by: "Іваненко"' in path.read_text(encoding="utf-8")
    assert service.history.get(run.run_id)["saved_path"].startswith("Inbox/")
    with pytest.raises(ValueError):
        service.save_suite(run.run_id, "Іваненко", True)


def test_rejected_request_cannot_be_saved(service):
    run = service.run_team("логін")
    assert run.stop_reason == "rejected" and run.llm_calls == 0 and run.cases == []
    with pytest.raises(ValueError):
        service.save_suite(run.run_id, "Іваненко", True)


def test_failure_is_logged(make_service):
    service = make_service(script={"nobody": [SPEC]})
    with pytest.raises(Exception):  # noqa: B017
        service.run_team(REQUEST)
    assert service.history.summary("team")["errors"] == 1
