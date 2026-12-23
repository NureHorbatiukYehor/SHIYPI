"""Частина В для ADK-агента: ті самі запити, підрахунок викликів моделі й інструментів.

uv run python scripts/run_experiment.py --repeats 3
MODEL_BACKEND=ollama uv run python scripts/run_experiment.py --tag ollama
Результати: experiments/adk_results[_<tag>].json
"""

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dotenv import load_dotenv

load_dotenv()

from google.adk.runners import InMemoryRunner  # noqa: E402
from google.genai import types  # noqa: E402

from app.agent import MODEL, MODEL_BACKEND, OLLAMA_MODEL, root_agent  # noqa: E402

QUERIES = [
    ("A", "Розкажи про принцип підстановки Лісков"),
    ("B", "Чим відрізняються SRP і ISP?"),
    ("C", "Як пов'язані OCP, LSP і DIP?"),
    ("D", "Опиши закон Деметри (Law of Demeter)"),
    ("E", "Що таке SOLID?"),
    ("F", "Поясни LSP і наведи приклад його порушення"),
]


async def run_one(runner: InMemoryRunner, query: str) -> dict:
    session = await runner.session_service.create_session(
        app_name=runner.app_name, user_id="lab"
    )
    started = time.perf_counter()
    llm_calls, tools, answer = 0, [], ""
    async for event in runner.run_async(
        user_id="lab",
        session_id=session.id,
        new_message=types.Content(role="user", parts=[types.Part(text=query)]),
    ):
        if event.author == root_agent.name and not event.partial:
            # подію з результатами інструментів ADK теж підписує іменем агента,
            # але це не виклик моделі
            if not event.get_function_responses():
                llm_calls += 1
            for call in event.get_function_calls():
                tools.append(f"{call.name}({(call.args or {}).get('name', '')})")
            if event.is_final_response() and event.content and event.content.parts:
                answer = "".join(p.text or "" for p in event.content.parts)
    return {
        "llm_calls": llm_calls,
        "actions": len(tools),
        "trajectory": tools,
        "seconds": round(time.perf_counter() - started, 2),
        "answer": answer,
    }


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--pause", type=float, default=4.0)
    parser.add_argument("--only", default="")
    parser.add_argument("--tag", default="")
    args = parser.parse_args()

    runner = InMemoryRunner(agent=root_agent, app_name="app")
    model = OLLAMA_MODEL if MODEL_BACKEND == "ollama" else MODEL
    out = Path("experiments")
    out.mkdir(exist_ok=True)
    path = out / (f"adk_results_{args.tag}.json" if args.tag else "adk_results.json")
    results = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    for qtype, query in QUERIES:
        if args.only and qtype not in args.only:
            continue
        for rep in range(1, args.repeats + 1):
            try:
                row = await run_one(runner, query)
            except Exception as exc:  # фіксуємо відмову, а не ховаємо її
                row = {"error": f"{type(exc).__name__}: {exc}"}
            row.update(
                type=qtype, query=query, system="adk-agent", model=model, repeat=rep
            )
            results.append(row)
            print(
                qtype,
                rep,
                row.get("trajectory"),
                row.get("llm_calls"),
                row.get("seconds"),
                row.get("error", ""),
            )
            path.write_text(
                json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            await asyncio.sleep(args.pause)


if __name__ == "__main__":
    asyncio.run(main())
