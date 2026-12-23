"""Цикл агента ЛР 1, у якому середовищем стала база знань.

Observe -> Reason -> Validate -> Act -> Update -> Evaluate.
"""

import os
import time
from collections.abc import Callable

from kb.tools import KnowledgeTools

from .errors import DecisionError
from .reasoning import get_decision
from .state import AgentState
from .validator import validate_decision

# 8 кроків: порівняння трьох тем потребує трьох пошуків, можливо читання
# нотатки і finish (5 кроків); ще 3 кроки - запас на переформулювання
# запиту після NOT_FOUND і виправлення відхиленого рішення.
MAX_STEPS = int(os.getenv("MAX_STEPS", "8"))
# З ЛР 1 (просунуте завдання 18): окремий ліміт звернень до моделі.
MAX_LLM_CALLS = int(os.getenv("MAX_LLM_CALLS", "10"))
MAX_OBSERVATION_CHARS = 6000   # довгі спостереження обрізаємо: економія токенів

# Функцію рішень передають параметром: у тестах її замінює сценарій без LLM
DecideFn = Callable[[str, list[str], int, int], dict]


def execute_action(decision: dict, state: AgentState,
                   tools: KnowledgeTools) -> str | None:
    """Dispatcher: перевірене рішення -> виклик методу бази знань."""
    action, args = decision["action"], decision["arguments"]
    if action == "search_knowledge":
        state.actions += 1
        return tools.search_knowledge(args["query"], args.get("tag"))
    if action == "read_note":
        state.actions += 1
        return tools.read_note(args["path"])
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
        first = record["observation"].splitlines()[0][:110]
        print(f"  OBSERVATION: {first} ... ({len(record['observation'])} chars)")


def _stop(state: AgentState, reason: str, message: str) -> None:
    state.finished = True
    state.stop_reason = reason
    state.final_answer = message


def run_agent(goal: str, tools: KnowledgeTools, decide: DecideFn = get_decision,
              max_steps: int = MAX_STEPS, max_llm_calls: int = MAX_LLM_CALLS,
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
            state.llm_calls += 1                                  # OBSERVE + REASON
            decision = decide(state.goal, state.observations, state.step, max_steps)
            validate_decision(decision)                           # VALIDATE
            observation = execute_action(decision, state, tools)  # ACT
            record.update(action=decision["action"],
                          arguments=decision["arguments"],
                          decision_summary=decision.get("decision_summary", ""))
        except DecisionError as exc:
            # Помилка стає спостереженням, і модель отримує шанс виправитися
            observation = f"ERROR: {exc}"
            record.update(action="rejected", arguments=None,
                          decision_summary="", rejected=decision)

        if observation is not None and len(observation) > MAX_OBSERVATION_CHARS:
            observation = observation[:MAX_OBSERVATION_CHARS] + "\n[...truncated]"
        record["observation"] = observation
        record["seconds"] = round(time.perf_counter() - started, 2)
        state.trace.append(record)
        if observation is not None:
            state.observations.append(observation)                # UPDATE STATE
        if verbose:
            print_step(record)

    return state
