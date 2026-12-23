"""Запуск scripts/run_experiment.py зі стійкішою політикою повторів для Gemini.

Під час ЛР Gemini API часто повертав 503 UNAVAILABLE ("high demand").
Лаунчер не змінює app/agent.py: перед запуском він замінює модель
root_agent на Gemini з довшою політикою повторів (8 спроб, 5-60 с) і
дописує до кожного рядка результатів кількість повторів ("retries").

uv run python scripts/run_with_retry.py --repeats 3 --pause 6
"""

import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from dotenv import load_dotenv

load_dotenv()

import run_experiment  # noqa: E402
from google.adk.models import Gemini  # noqa: E402
from google.genai import errors, types  # noqa: E402

from app.agent import MODEL, MODEL_BACKEND, root_agent  # noqa: E402

if MODEL_BACKEND != "ollama":
    root_agent.model = Gemini(
        model=MODEL,
        retry_options=types.HttpRetryOptions(
            attempts=8, initial_delay=5, max_delay=60, exp_base=2, jitter=1
        ),
    )

_failures = {"n": 0}
_orig_raise = errors.APIError.raise_for_response.__func__
_orig_raise_async = errors.APIError.raise_for_async_response.__func__
RETRYABLE = (408, 429, 500, 502, 503, 504, 529)


def _counting_raise(cls, response):
    try:
        return _orig_raise(cls, response)
    except errors.APIError as exc:
        if exc.code in RETRYABLE:
            _failures["n"] += 1
        raise


async def _counting_raise_async(cls, response):
    try:
        return await _orig_raise_async(cls, response)
    except errors.APIError as exc:
        if exc.code in RETRYABLE:
            _failures["n"] += 1
        raise


errors.APIError.raise_for_response = classmethod(_counting_raise)
errors.APIError.raise_for_async_response = classmethod(_counting_raise_async)

retries_log: list[int] = []
_orig_run_one = run_experiment.run_one


async def _run_one(runner, query):
    before = _failures["n"]
    try:
        return await _orig_run_one(runner, query)
    finally:
        retries_log.append(_failures["n"] - before)


run_experiment.run_one = _run_one


def _results_path() -> Path:
    tag = ""
    if "--tag" in sys.argv:
        tag = sys.argv[sys.argv.index("--tag") + 1]
    return Path("experiments") / (
        f"adk_results_{tag}.json" if tag else "adk_results.json"
    )


if __name__ == "__main__":
    path = _results_path()
    n_before = len(json.loads(path.read_text(encoding="utf-8"))) if path.exists() else 0
    asyncio.run(run_experiment.main())
    rows = json.loads(path.read_text(encoding="utf-8"))
    for row, retries in zip(rows[n_before:], retries_log, strict=False):
        row["retries"] = retries
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    print("retries per run:", retries_log)
