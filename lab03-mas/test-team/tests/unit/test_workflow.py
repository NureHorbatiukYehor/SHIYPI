"""Тести оркестрації графа на підмінній моделі."""

import asyncio

from app.agent import build_workflow
from app.nodes import MAX_FORMAT_ATTEMPTS, MAX_ROUNDS
from run_cli import run_once
from tests.fixtures import (
    ANALYST,
    APPROVE,
    DESIGN,
    DESIGNER,
    EDGE,
    HUNTER,
    LEAD,
    REQUEST,
    REVISE,
    SPEC,
    verdict,
)
from tests.scripted import ScriptedLlm


def run(request=REQUEST, **replies):
    script = {ANALYST: [SPEC], DESIGNER: [DESIGN], HUNTER: [EDGE], LEAD: [APPROVE]}
    names = {"analyst": ANALYST, "designer": DESIGNER, "hunter": HUNTER, "lead": LEAD}
    script.update({names[k]: v for k, v in replies.items()})
    model = ScriptedLlm(script)
    return asyncio.run(run_once(build_workflow(model), request)), model


def routes(result, node):
    return [s["route"] for s in result["trace"] if s["node"].startswith(node + "@") and s["route"]]


def test_approved_on_first_round():
    result, model = run()
    state = result["state"]
    assert state["stop_reason"] == "approved" and state["round"] == 1
    assert sorted(model.calls) == sorted([ANALYST, DESIGNER, HUNTER, LEAD])
    assert result["llm_calls"] == {
        "requirement_analyst": 1,
        "test_designer": 1,
        "edge_case_hunter": 1,
        "qa_lead": 1,
    }
    assert "| TC-01 |" in state["report"] and "| EC-03 |" in state["report"]


def test_agents_see_only_their_data():
    _, model = run()
    prompts = dict(model.prompts)
    assert REQUEST in prompts[ANALYST]
    assert (
        "Довжина пароля" in prompts[DESIGNER] and "EC-01" not in prompts[DESIGNER].split("Your previous")[1]
    )
    assert "TC-04" in prompts[LEAD] and "EC-03" in prompts[LEAD] and "uncovered_rules" in prompts[LEAD]


def test_revise_loop_then_approve():
    result, model = run(lead=[REVISE, APPROVE])
    assert result["state"]["round"] == 2 and result["state"]["stop_reason"] == "approved"
    assert model.calls.count(DESIGNER) == model.calls.count(HUNTER) == 2
    assert model.calls.count(ANALYST) == 1
    second = [p for m, p in model.prompts if m == DESIGNER][1]
    assert "рівно 64 символи" in second and "TC-04" in second


def test_loop_is_bounded():
    result, model = run(lead=[REVISE])
    assert result["state"]["stop_reason"] == "max_rounds"
    assert model.calls.count(LEAD) == MAX_ROUNDS
    assert "Невиконані зауваження" in result["state"]["report"]


def test_bad_suite_returns_only_to_its_author():
    bad = {**DESIGN, "test_cases": [{**c, "expected": ""} for c in DESIGN["test_cases"]]}
    result, model = run(designer=[bad, DESIGN])
    assert model.calls.count(DESIGNER) == 2
    assert model.calls.count(HUNTER) == 1 and model.calls.count(LEAD) == 1
    assert routes(result, "design_check") == ["fix", "ok"]
    assert "немає очікуваного результату" in [p for m, p in model.prompts if m == DESIGNER][1]
    assert result["state"]["design_issues"] == []


def test_format_loop_is_bounded():
    duplicated = {"test_cases": [{**c, "id": "EC-01"} for c in EDGE["test_cases"]]}
    result, model = run(hunter=[duplicated])
    assert model.calls.count(HUNTER) == MAX_FORMAT_ATTEMPTS
    assert "Порушення формату" in result["state"]["report"]


def test_code_overrides_approve_when_rule_is_uncovered():
    partial = {**DESIGN, "test_cases": [{**c, "rule_ids": ["R1"]} for c in DESIGN["test_cases"]]}
    edge = {"test_cases": [{**c, "rule_ids": ["R1"]} for c in EDGE["test_cases"]]}
    result, model = run(designer=[partial, DESIGN], hunter=[edge])
    assert routes(result, "gate") == ["revise", "publish"]
    assert "Додай тест-кейси для правил R2" in [p for m, p in model.prompts if m == DESIGNER][1]


def test_code_overrides_approve_that_contradicts_own_checks():
    result, model = run(lead=[verdict("APPROVE", TC_02="wrong_input", EC_01="vague"), APPROVE])
    assert routes(result, "gate") == ["revise", "publish"]
    designer = [p for m, p in model.prompts if m == DESIGNER][1]
    hunter = [p for m, p in model.prompts if m == HUNTER][1]
    assert "TC-02, wrong_input" in designer and "EC-01, vague" not in designer
    assert "EC-01, vague" in hunter and "TC-02, wrong_input" not in hunter


def test_bad_spec_is_fixed_then_rejected():
    empty = {**SPEC, "rules": []}
    result, model = run(analyst=[empty, SPEC])
    assert result["state"]["stop_reason"] == "approved" and model.calls.count(ANALYST) == 2
    result, model = run(analyst=[empty])
    assert result["state"]["stop_reason"] == "rejected"
    assert model.calls == [ANALYST] * MAX_FORMAT_ATTEMPTS


def test_wrong_request_is_rejected_without_llm():
    for request in ("пароль", "а" * 2001):
        result, model = run(request=request)
        assert model.calls == [] and result["llm_calls"] == {}
        assert any("Запит відхилено" in s["text"] for s in result["trace"])
