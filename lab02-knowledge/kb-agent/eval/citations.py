"""Перевірка обґрунтованості: чи кожне посилання [[...]] у відповіді
веде на джерело, яке агент справді отримав у спостереженнях.

Запуск: uv run python -m eval.citations traces/trace_....json [ще трасування]
"""
import json
import re
import sys

CITATION = re.compile(r"\[\[([^\]]+)\]\]")
SOURCE = re.compile(r'source="\[\[([^\]]+)\]\]"')


def check_citations(answer: str, observations: list[str]) -> dict:
    cited = CITATION.findall(answer or "")
    sources = {s for obs in observations for s in SOURCE.findall(obs or "")}
    titles = {s.split("#")[0] for s in sources}
    # посилання на нотатку без розділу теж зараховуємо, якщо нотатку отримано
    valid = [c for c in cited if c in sources or c.split("#")[0] in titles]
    return {"cited": len(cited), "valid": len(valid),
            "invalid": sorted(set(cited) - set(valid)),
            "grounded": bool(cited) and len(valid) == len(cited)}


def main() -> None:
    for name in sys.argv[1:]:
        data = json.loads(open(name, encoding="utf-8").read())
        observations = [r["observation"] for r in data["trace"] if r["observation"]]
        result = check_citations(data["final_answer"], observations)
        if len(sys.argv) > 2:
            print(name)
        print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
