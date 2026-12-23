"""Обробка юзабіліті-оцінювання: шкала SUS, час і помилки.

uv run python -m eval.sus eval/usability.csv
Стовпці: participant, uc1_s, uc2_s, uc4_s, manual_uc2_s, errors, notes, q1..q10
"""

import csv
import statistics
import sys


def sus_score(answers: list[int]) -> float:
    """Непарні твердження позитивні: відповідь - 1. Парні негативні: 5 - відповідь."""
    if len(answers) != 10 or not all(1 <= a <= 5 for a in answers):
        raise ValueError("потрібно 10 відповідей від 1 до 5")
    return 2.5 * sum(a - 1 if i % 2 == 0 else 5 - a for i, a in enumerate(answers))


def main(path: str) -> None:
    with open(path, encoding="utf-8-sig") as file:
        rows = list(csv.DictReader(file))
    blank = [r["participant"] for r in rows if not all(r[f"q{i}"].strip() for i in range(1, 11))]
    if blank:
        sys.exit(f"Немає всіх відповідей: {', '.join(blank)}")
    scores = [sus_score([int(r[f"q{i}"]) for i in range(1, 11)]) for r in rows]
    for row, score in zip(rows, scores, strict=True):
        print(f"{row['participant']}: SUS {score:.1f}, помилок {row['errors'] or '?'}")
    print(f"\nSUS: середнє {statistics.mean(scores):.1f}, n = {len(scores)}")
    for column, name in (
        ("uc1_s", "UC1"), ("uc2_s", "UC2"), ("uc4_s", "UC4"), ("manual_uc2_s", "UC2 вручну"),
    ):  # fmt: skip
        values = [float(r[column]) for r in rows if r[column].strip()]
        if values:
            print(f"{name}: середній час {statistics.mean(values):.0f} с, n = {len(values)}")


if __name__ == "__main__":
    main(sys.argv[1])
