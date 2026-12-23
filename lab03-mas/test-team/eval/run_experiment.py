"""Експеримент: команда агентів проти одного агента на тих самих вимогах.

uv run python -m eval.run_experiment    -> eval/results.csv, eval/raw/*.json

Готові запуски з eval/raw повторно не виконуються, тож після помилки 429 або 503
скрипт можна запустити ще раз, і він продовжить з місця зупинки.
"""

import asyncio
import csv
import json
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()  # до імпорту app: app.agent читає GEMINI_MODEL під час імпорту

from app.baseline import solo_state  # noqa: E402
from app.nodes import DESIGN_SIZE, EDGE_SIZE, spec_issues, suite_issues  # noqa: E402
from run_cli import run_once  # noqa: E402

HERE = Path(__file__).parent


def final_state(system: str, result: dict) -> dict:
    return solo_state(result["state"]["solo"]) if system == "solo" else result["state"]


def metrics(system: str, result: dict) -> dict:
    """Детерміновані ознаки якості результату і вартість запуску."""
    state = final_state(system, result)
    rule_ids = {r["id"] for r in state["spec"]["rules"]}
    issues = [
        *spec_issues(state["spec"]),
        *suite_issues(state["test_design"]["test_cases"], "TC", DESIGN_SIZE, rule_ids),
        *suite_issues(state["edge_cases"]["test_cases"], "EC", EDGE_SIZE, rule_ids),
    ]
    cases = state["suite"]
    return {
        "rules": len(rule_ids),
        "cases": len(cases),
        "boundary_cases": sum(c["technique"] == "boundary_value" for c in cases),
        "techniques": len({c["technique"] for c in cases}),
        "format_issues": len(issues),
        "uncovered_rules": len(state["coverage"]["uncovered_rules"]),
        "duplicates": len(state["coverage"]["duplicates"]),
        "assumptions": len(state["spec"]["assumptions"]),
        "rounds": state["round"],
        "stop_reason": state["stop_reason"],
        "llm_calls": sum(result["llm_calls"].values()),
        "tokens": sum(result["tokens"].values()),
        "seconds": result["seconds"],
    }


async def experiment(team, solo, requests: list[dict], raw: Path, pause: float = 5.0) -> list[dict]:
    raw.mkdir(parents=True, exist_ok=True)
    rows = []
    for item in requests:
        for system, agent in (("team", team), ("solo", solo)):
            path = raw / f"{item['id']}_{system}.json"
            if path.exists():
                result = json.loads(path.read_text(encoding="utf-8"))
            else:
                result = await run_once(agent, item["request"])
                metrics(system, result)  # неповний результат не зберігаємо
                path.write_text(
                    json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
                )
                await asyncio.sleep(pause)  # пауза між запусками: ліміти безкоштовного рівня
            rows.append({"id": item["id"], "system": system, **metrics(system, result)})
            print(rows[-1], flush=True)
    return rows


def main() -> None:
    from app.agent import build_model, build_workflow
    from app.baseline import build_solo_agent

    model = build_model()
    requests = json.loads((HERE / "requests.json").read_text(encoding="utf-8"))
    rows = asyncio.run(experiment(build_workflow(model), build_solo_agent(model), requests, HERE / "raw"))
    with open(HERE / "results.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    for system in ("team", "solo"):
        part = [r for r in rows if r["system"] == system]
        means = {
            k: round(sum(r[k] for r in part) / len(part), 1)
            for k in ("cases", "boundary_cases", "llm_calls", "tokens", "seconds")
        }
        print(f"mean {system}: {means}")


if __name__ == "__main__":
    main()
