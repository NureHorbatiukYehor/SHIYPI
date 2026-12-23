"""Мультиагентна система «Генерація тест-кейсів за вимогою» на графі ADK 2.x."""

import os

from google.adk import Workflow
from google.adk.apps import App
from google.adk.models import Gemini
from google.adk.models.base_llm import BaseLlm
from google.adk.workflow import JoinNode
from google.genai import types

from .agents import build_agents
from .nodes import design_check, edge_check, gate, intake, merge_suite, publish, reject, spec_check

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")


def build_model() -> Gemini:
    return Gemini(
        model=MODEL, retry_options=types.HttpRetryOptions(attempts=5, initial_delay=5, max_delay=60)
    )


def build_workflow(model: BaseLlm | str) -> Workflow:
    a = build_agents(model)
    suites = JoinNode(name="suites")  # чекає на перевірені набори з обох гілок
    return Workflow(
        name="test_team",
        max_concurrency=2,  # не більше двох вузлів одночасно: ліміти безкоштовного рівня
        edges=[
            ("START", intake),
            (intake, {"ok": a["analyst"], "reject": reject}),
            (a["analyst"], spec_check),
            (spec_check, {"ok": (a["designer"], a["hunter"]), "fix": a["analyst"], "reject": reject}),
            (a["designer"], design_check),
            (a["hunter"], edge_check),
            (design_check, {"ok": suites, "fix": a["designer"]}),
            (edge_check, {"ok": suites, "fix": a["hunter"]}),
            (suites, merge_suite, a["lead"], gate),
            (gate, {"revise": (a["designer"], a["hunter"]), "publish": publish}),
        ],
    )


root_agent = build_workflow(build_model())

app = App(root_agent=root_agent, name="app")
