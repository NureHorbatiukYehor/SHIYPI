"""Експеримент кроку 13: п'ять запитів типів A-E у трьох режимах.

Запуск: uv run python experiment.py [--only ABCDE] [--modes oneshot,rag,agent]
Результати дописуються в experiments/results.json; трасування агента — у traces/.
Правильність (0-2) і галюцинації оцінюються вручну за нотатками сховища.
"""
import argparse
import json
import time
from pathlib import Path

from agent.loop import run_agent
from baseline import one_shot_answer, rag_answer
from eval.citations import check_citations
from kb.tools import build_tools
from main import save_trace

QUERIES = Path("experiments/queries.json")
RESULTS = Path("experiments/results.json")


def run_one(mode: str, query: str, tools) -> dict:
    tools.store.embedder.calls = 0
    started = time.perf_counter()
    row: dict = {"mode": mode}
    if mode == "oneshot":
        answer = one_shot_answer(query)
        row.update(llm_calls=1, embedding_calls=0, citations=check_citations(answer, []))
    elif mode == "rag":
        answer, fragments = rag_answer(query, tools)
        row.update(llm_calls=1, embedding_calls=tools.store.embedder.calls,
                   citations=check_citations(answer, [fragments]))
    else:
        state = run_agent(query, tools, verbose=False)
        answer = state.final_answer or ""
        observations = [r["observation"] for r in state.trace if r["observation"]]
        seconds = time.perf_counter() - started
        row.update(llm_calls=state.llm_calls, embedding_calls=tools.store.embedder.calls,
                   steps=state.step, stop_reason=state.stop_reason,
                   actions=[(r["action"], r["arguments"]) for r in state.trace],
                   citations=check_citations(answer, observations),
                   trace=str(save_trace(state, tools.store.embedder.calls, seconds)))
    row["seconds"] = round(time.perf_counter() - started, 2)
    row["answer"] = answer
    return row


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", default="ABCDE")
    parser.add_argument("--modes", default="oneshot,rag,agent")
    args = parser.parse_args()
    tools = build_tools()
    results = json.loads(RESULTS.read_text(encoding="utf-8")) if RESULTS.exists() else []
    for case in json.loads(QUERIES.read_text(encoding="utf-8")):
        if case["type"] not in args.only:
            continue
        for mode in args.modes.split(","):
            try:
                row = run_one(mode, case["query"], tools)
            except Exception as exc:          # 503 після всіх повторів: фіксуємо і йдемо далі
                row = {"mode": mode, "error": f"{type(exc).__name__}: {exc}"[:300]}
            row = {"type": case["type"], "query": case["query"], **row}
            results.append(row)
            RESULTS.write_text(json.dumps(results, ensure_ascii=False, indent=2),
                               encoding="utf-8")
            print(f"{case['type']} {mode:8} llm={row.get('llm_calls')} "
                  f"emb={row.get('embedding_calls')} t={row.get('seconds')}s "
                  f"cit={row.get('citations')} {row.get('error', '')}")


if __name__ == "__main__":
    main()
