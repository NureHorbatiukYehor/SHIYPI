"""Частина В: запускає 5 запитів (A-E) на one-shot і власному агенті.

uv run python experiment.py --repeats 3
Результати: experiments/manual_results.json, трасування агента - traces/.
"""

import argparse
import json
import time
from pathlib import Path

from agent.loop import run_agent
from baseline import one_shot_answer
from main import save_trace

QUERIES = [
    ("A", "Розкажи про принцип підстановки Лісков"),
    ("B", "Чим відрізняються SRP і ISP?"),
    ("C", "Як пов'язані OCP, LSP і DIP?"),
    ("D", "Опиши закон Деметри (Law of Demeter)"),
    ("E", "Що таке SOLID?"),
    ("F", "Поясни LSP і наведи приклад його порушення"),  # обидві дії (завдання 17)
]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--pause", type=float, default=4.0, help="пауза між запусками, с (ліміт 429)")
    parser.add_argument("--only", default="", help="наприклад 'AB' - лише ці типи")
    args = parser.parse_args()

    out = Path("experiments")
    out.mkdir(exist_ok=True)
    path = out / "manual_results.json"
    results = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []

    for qtype, query in QUERIES:
        if args.only and qtype not in args.only:
            continue
        for rep in range(1, args.repeats + 1):
            started = time.perf_counter()
            answer = one_shot_answer(query)
            results.append({"type": qtype, "query": query, "system": "one-shot", "repeat": rep,
                            "llm_calls": 1, "actions": 0, "trajectory": [],
                            "seconds": round(time.perf_counter() - started, 2),
                            "answer": answer})
            time.sleep(args.pause)

            started = time.perf_counter()
            state = run_agent(query, verbose=False)
            seconds = time.perf_counter() - started
            trace = save_trace(state, seconds)
            results.append({"type": qtype, "query": query, "system": "manual-agent", "repeat": rep,
                            "llm_calls": state.llm_calls, "actions": state.actions,
                            "trajectory": [f"{r['action']}({(r['arguments'] or {}).get('name', '')})"
                                           for r in state.trace],
                            "stop_reason": state.stop_reason, "trace_file": str(trace),
                            "seconds": round(seconds, 2), "answer": state.final_answer})
            print(f"{qtype} r{rep}: one-shot done, agent {state.stop_reason} "
                  f"steps={state.step} calls={state.llm_calls} {seconds:.1f}s")
            path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
            time.sleep(args.pause + 1)  # trace file name has 1-second resolution


if __name__ == "__main__":
    main()
