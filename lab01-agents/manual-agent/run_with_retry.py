"""Запуск experiment.py зі стійкішою політикою повторів для Gemini API.

Під час виконання ЛР сервіс Gemini часто повертав 503 UNAVAILABLE
("high demand"). Стандартні 3 швидкі спроби SDK не рятували, і один 503
зривав увесь експеримент. Цей лаунчер не змінює код агента: він лише
підміняє клієнт у agent.reasoning на клієнт із довшою політикою повторів
і рахує, скільки повторів знадобилося кожному запуску (поле "retries").
Секунди запуску з retries > 0 включають очікування між повторами.

uv run python run_with_retry.py --repeats 3 --pause 6 --only BCEF
"""

import json
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

load_dotenv(".env")

import agent.reasoning as reasoning  # noqa: E402
import experiment  # noqa: E402

RETRY = types.HttpRetryOptions(attempts=8, initial_delay=5, max_delay=60, exp_base=2, jitter=1)
reasoning._client = genai.Client(http_options=types.HttpOptions(retry_options=RETRY))

# Лічильник відповідей 429/5xx (кожна така відповідь означає один повтор)
_failures = {"n": 0}
_orig_raise = errors.APIError.raise_for_response.__func__


def _counting_raise(cls, response):
    try:
        return _orig_raise(cls, response)
    except errors.APIError as exc:
        if exc.code in (408, 429, 500, 502, 503, 504, 529):
            _failures["n"] += 1
        raise


errors.APIError.raise_for_response = classmethod(_counting_raise)

retries_log: list[int] = []


def _wrap(fn):
    def inner(*args, **kwargs):
        before = _failures["n"]
        try:
            return fn(*args, **kwargs)
        finally:
            retries_log.append(_failures["n"] - before)
    return inner


experiment.one_shot_answer = _wrap(experiment.one_shot_answer)
experiment.run_agent = _wrap(experiment.run_agent)

if __name__ == "__main__":
    path = Path("experiments/manual_results.json")
    n_before = len(json.loads(path.read_text(encoding="utf-8"))) if path.exists() else 0
    experiment.main()
    rows = json.loads(path.read_text(encoding="utf-8"))
    for row, retries in zip(rows[n_before:], retries_log):
        row["retries"] = retries
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    print("retries per run:", retries_log)
