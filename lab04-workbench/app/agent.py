"""Команда тестування з ЛР 3 і вузол контексту з бази знань ЛР 2."""

import os
from collections.abc import Callable

from google.adk import Context, Event, Workflow
from google.adk.models import Gemini
from google.adk.models.base_llm import BaseLlm
from google.adk.workflow import JoinNode
from google.genai import types

from .agents import build_agents
from .nodes import design_check, edge_check, gate, intake, merge_suite, publish, reject, spec_check

KbSearch = Callable[[str], str]


def gemini() -> Gemini:
    """Модель читаємо під час виклику, коли .env уже завантажено."""
    return Gemini(
        model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
        retry_options=types.HttpRetryOptions(attempts=5, initial_delay=5, max_delay=60),
    )


def build_workflow(model: BaseLlm | str, kb_search: KbSearch | None = None) -> Workflow:
    a = build_agents(model)
    suites = JoinNode(name="suites")  # чекає на перевірені набори з обох гілок

    def retrieve_context(ctx: Context, node_input) -> Event:
        """Детермінований пошук: рішення команди з бази знань потрапляють до аналітика."""
        request = ctx.state["request"]
        ctx.state["kb_context"] = kb_search(request) if kb_search else "NOT_FOUND: no knowledge base"
        return Event(output=request)

    return Workflow(
        name="test_team",
        max_concurrency=2,  # не більше двох вузлів одночасно: ліміти безкоштовного рівня
        edges=[
            ("START", intake),
            (intake, {"ok": retrieve_context, "reject": reject}),
            (retrieve_context, a["analyst"], spec_check),
            (spec_check, {"ok": (a["designer"], a["hunter"]), "fix": a["analyst"], "reject": reject}),
            (a["designer"], design_check),
            (a["hunter"], edge_check),
            (design_check, {"ok": suites, "fix": a["designer"]}),
            (edge_check, {"ok": suites, "fix": a["hunter"]}),
            (suites, merge_suite, a["lead"], gate),
            (gate, {"revise": (a["designer"], a["hunter"]), "publish": publish}),
        ],
    )
