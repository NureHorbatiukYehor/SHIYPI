"""Оркестрація: цикл Observe -> Reason -> Validate -> Act -> Update -> Evaluate."""

import os
import time
from collections.abc import Callable

from .environment import get_violation_example, lookup_principle
from .errors import DecisionError
from .reasoning import get_decision
from .state import AgentState
from .validator import validate_decision

# 6 кроків: найдовший штатний запит (порівняння трьох принципів) потребує
# 3 lookup + finish = 4 кроки; ще 2 кроки - запас на виправлення помилки рішення.
MAX_STEPS = int(os.getenv("MAX_STEPS", "6"))
# Просунуте завдання 18: окремий ліміт звернень до моделі (вартість).
MAX_LLM_CALLS = int(os.getenv("MAX_LLM_CALLS", "8"))

# Функцію рішень передають параметром: у тестах її замінює сценарій без LLM
DecideFn = Callable[[str, list[str], int, int], dict]

ACTIONS: dict[str, Callable[[str], str]] = {
    "lookup_principle": lookup_principle,
    "get_violation_example": get_violation_example,
}


def execute_action(decision: dict, state: AgentState) -> str | None:
    """Dispatcher: перетворює перевірене рішення на виклик Python-функції."""
    action = decision["action"]
    args = decision["arguments"]
    if action in ACTIONS:
        state.actions += 1
        return ACTIONS[action](args["name"])
    if action == "finish":
        state.final_answer = args["answer"]
        state.finished = True
        state.stop_reason = "finish"
        return None
    raise DecisionError(f"no handler for action {action!r}")


def print_step(record: dict) -> None:
    print(f"\nSTEP {record['step']}")
    print(f"  ACTION:      {record['action']} {record['arguments'] or ''}")
    if record.get("decision_summary"):
        print(f"  DECISION:    {record['decision_summary']}")
    if record["observation"] is not None:
        print(f"  OBSERVATION: {record['observation']}")


def _stop(state: AgentState, reason: str, message: str) -> None:
    state.finished = True
    state.stop_reason = reason
    state.final_answer = message


def run_agent(goal: str, decide: DecideFn = get_decision,
              max_steps: int = MAX_STEPS,
              max_llm_calls: int = MAX_LLM_CALLS,
              verbose: bool = True) -> AgentState:
    state = AgentState(goal=goal)

    while not state.finished:
        # EVALUATE (бюджет): ліміти перевіряють до нового виклику LLM
        if state.step >= max_steps:
            _stop(state, "max_steps",
                  f"Агент зупинився: вичерпано ліміт кроків ({max_steps}) "
                  "без фінальної відповіді.")
            break
        if state.llm_calls >= max_llm_calls:
            _stop(state, "max_llm_calls",
                  f"Агент зупинився: вичерпано ліміт викликів моделі ({max_llm_calls}).")
            break

        state.step += 1
        record: dict = {"step": state.step}
        decision: dict | None = None
        started = time.perf_counter()
        try:
            state.llm_calls += 1                       # OBSERVE + REASON
            decision = decide(state.goal, state.observations, state.step, max_steps)
            validate_decision(decision)                # VALIDATE
            observation = execute_action(decision, state)   # ACT
            record.update(action=decision["action"],
                          arguments=decision["arguments"],
                          decision_summary=decision.get("decision_summary", ""))
        except DecisionError as exc:
            # Помилка стає спостереженням, і модель отримує шанс виправитися
            observation = f"ERROR: {exc}"
            record.update(action="rejected", arguments=None,
                          decision_summary="", rejected=decision)

        record["observation"] = observation
        record["seconds"] = round(time.perf_counter() - started, 2)
        state.trace.append(record)
        if observation is not None:
            state.observations.append(observation)     # UPDATE STATE
        if verbose:
            print_step(record)

    return state
