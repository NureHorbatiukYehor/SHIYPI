"""Сліпа ручна оцінка: бланк без назв систем і підрахунок після заповнення.

uv run python -m eval.blind make       -> eval/blind/sheet.md, scores.csv, key.json
uv run python -m eval.blind summary    -> середні бали; key.json до цього не відкривати
"""

import csv
import json
import random
import sys

from app.nodes import render_suite
from eval.run_experiment import HERE, final_state

BLIND = HERE / "blind"
RUBRIC = """Шкала від 0 до 2:
- 2: усі пункти чекліста покрито, фактів не вигадано, кожен тест-кейс можна виконати без уточнень;
- 1: бракує одного або двох пунктів чи є дрібні неточності;
- 0: бракує важливих перевірок або очікувані результати суперечать вимозі."""


def make(seed: int | None = None) -> None:
    scores = BLIND / "scores.csv"
    if scores.exists():
        raise SystemExit("scores.csv вже існує; видаліть теку eval/blind, щоб почати заново")
    BLIND.mkdir(exist_ok=True)
    rng = random.Random(seed)
    key, parts, rows = {}, ["# Бланк сліпої оцінки", "", RUBRIC], []
    for item in json.loads((HERE / "requests.json").read_text(encoding="utf-8")):
        systems = ["team", "solo"]
        rng.shuffle(systems)
        parts += ["", f"# {item['id']}", "", f"Вимога: {item['request']}", "", "Чекліст:"]
        parts += [f"- {point}" for point in item["checklist"]]
        for label, system in zip("AB", systems, strict=True):
            result = json.loads((HERE / "raw" / f"{item['id']}_{system}.json").read_text(encoding="utf-8"))
            key[f"{item['id']}-{label}"] = system
            rows.append([f"{item['id']}-{label}", "", ""])
            body = render_suite(final_state(system, result)).replace("# ", "### ").replace("####", "###")
            parts += ["", f"## Варіант {item['id']}-{label}", "", body]
    (BLIND / "sheet.md").write_text("\n".join(parts), encoding="utf-8")
    (BLIND / "key.json").write_text(json.dumps(key, indent=2), encoding="utf-8")
    with open(scores, "w", newline="", encoding="utf-8-sig") as f:
        csv.writer(f).writerows([["variant", "score", "comment"], *rows])
    print(f"saved: {BLIND}")


def summary() -> None:
    key = json.loads((BLIND / "key.json").read_text(encoding="utf-8"))
    totals: dict[str, list[int]] = {"team": [], "solo": []}
    with open(BLIND / "scores.csv", encoding="utf-8-sig") as f:
        text = f.read()
    delimiter = ";" if ";" in text.splitlines()[0] else ","  # Excel зберігає CSV з крапкою з комою
    for row in csv.DictReader(text.splitlines(), delimiter=delimiter):
        if row["score"].strip() not in {"0", "1", "2"}:
            raise SystemExit(f"{row['variant']}: оцінка має бути 0, 1 або 2")
        totals[key[row["variant"]]].append(int(row["score"]))
        print(f"{row['variant']}  {key[row['variant']]}  {row['score']}  {row['comment']}")
    for system, values in totals.items():
        print(f"mean {system}: {sum(values) / len(values):.1f}")


if __name__ == "__main__":
    {"make": make, "summary": summary}[sys.argv[1]]()
