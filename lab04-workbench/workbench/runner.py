"""Запуск ADK-агента або графа з передачею подій в інтерфейс."""

import asyncio
import time
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field

from google.adk import Workflow
from google.adk.runners import InMemoryRunner
from google.genai import types

OnEvent = Callable[[dict], None]
USER = "tester"


@dataclass
class RunResult:
    state: dict
    trace: list[dict]
    final_text: str
    tool_outputs: list[str] = field(default_factory=list)
    llm_calls: dict[str, int] = field(default_factory=dict)
    models: list[str] = field(default_factory=list)  # яка модель справді відповіла
    tokens: int = 0
    seconds: float = 0.0


async def run_agent_async(
    agent, text: str, on_event: OnEvent | None = None, app_name: str = "workbench"
) -> RunResult:
    runner = InMemoryRunner(agent=agent, app_name=app_name)
    session = await runner.session_service.create_session(app_name=app_name, user_id=USER)
    trace, tool_outputs, calls, models = [], [], defaultdict(int), set()
    tokens, final_text = 0, ""
    started = time.perf_counter()
    message = types.Content(role="user", parts=[types.Part(text=text)])
    async for event in runner.run_async(user_id=USER, session_id=session.id, new_message=message):
        parts = event.content.parts if event.content and event.content.parts else []
        event_text = "".join(p.text or "" for p in parts)
        tools = [p.function_call.name for p in parts if p.function_call]
        for p in parts:
            if p.function_response and p.function_response.response:
                tool_outputs.append(str(p.function_response.response.get("result", "")))
        # Події вузлів-функцій мають автором сам граф, тому викликами моделі їх не вважаємо
        from_graph = isinstance(agent, Workflow) and event.author == agent.name
        from_model = (event_text or tools) and event.author != "user" and not from_graph
        if event.usage_metadata or from_model:
            calls[event.author] += 1
        if event.usage_metadata:
            tokens += event.usage_metadata.total_token_count or 0
        if event.model_version:
            models.add(event.model_version)
        if event_text:
            final_text = event_text
        node = (event.node_info.path or "").split("/")[-1] if event.node_info else ""
        record = {
            "t": round(time.perf_counter() - started, 2),
            "author": event.author,
            "node": node.split("@")[0],
            "route": event.actions.route if event.actions else None,
            "tools": tools,
            "text": event_text[:300],
        }
        trace.append(record)
        if on_event:
            on_event(record)
    session = await runner.session_service.get_session(app_name=app_name, user_id=USER, session_id=session.id)
    return RunResult(
        state=dict(session.state),
        trace=trace,
        final_text=final_text,
        tool_outputs=tool_outputs,
        llm_calls=dict(calls),
        models=sorted(models),
        tokens=tokens,
        seconds=round(time.perf_counter() - started, 2),
    )


def run_agent(agent, text: str, on_event: OnEvent | None = None) -> RunResult:
    """Синхронна обгортка: Streamlit виконує скрипт без циклу подій asyncio."""
    return asyncio.run(run_agent_async(agent, text, on_event))
