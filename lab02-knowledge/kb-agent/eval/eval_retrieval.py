"""Оцінювання пошуку: hit@k, MRR і калібрування порогу відстані.

Запуск: uv run python -m eval.eval_retrieval [-k 4] [--threshold 0.45]
Результат записується в eval/results.json, таблиця калібрування — у
eval/calibration.md.
"""
import argparse
import json
from pathlib import Path

from kb.store import KnowledgeStore

SET_PATH = Path(__file__).with_name("retrieval_set.json")


def evaluate(store: KnowledgeStore, cases: list[dict], k: int,
             max_distance: float) -> dict:
    rows, hits_at_k, reciprocal = [], 0, 0.0
    in_scope = [c for c in cases if c["expected"]]
    false_accepts = 0
    for case in cases:
        hits = store.search(case["query"], k)
        paths = [h.path for h in hits]
        best = hits[0].distance if hits else None
        correct = None                     # відстань першої правильної нотатки
        if case["expected"]:
            ranks = [paths.index(p) + 1 for p in case["expected"] if p in paths]
            rank = min(ranks) if ranks else None
            hits_at_k += rank is not None
            reciprocal += 1 / rank if rank else 0.0
            if rank:
                correct = hits[rank - 1].distance
        else:                              # запит поза базою знань
            rank = None
            false_accepts += best is not None and best <= max_distance
        rows.append({"query": case["query"], "expected": case["expected"],
                     "top": paths[:3], "rank": rank,
                     "best_distance": round(best, 3) if best is not None else None,
                     "correct_distance": round(correct, 3) if correct is not None else None})
    n = len(in_scope) or 1
    return {"k": k, "hit_at_k": round(hits_at_k / n, 3), "mrr": round(reciprocal / n, 3),
            "out_of_scope_accepted": false_accepts, "max_distance": max_distance,
            "rows": rows}


def calibrate(rows: list[dict]) -> dict:
    """Межі для порогу: правильні результати мають пройти, запити поза базою — ні.

    Поріг обирають між max(відстань правильного результату) і
    min(найкраща відстань запиту поза базою). Якщо проміжку немає,
    діапазони перетинаються і поріг не розділяє їх без помилок.
    """
    correct = [r["correct_distance"] for r in rows if r["correct_distance"] is not None]
    outside = [r["best_distance"] for r in rows
               if not r["expected"] and r["best_distance"] is not None]
    upper_in = max(correct) if correct else None
    lower_out = min(outside) if outside else None
    gap = (upper_in is not None and lower_out is not None and upper_in < lower_out)
    return {"max_correct_distance": upper_in, "min_out_of_scope_distance": lower_out,
            "separable": gap,
            "suggested_threshold": round((upper_in + lower_out) / 2, 3) if gap else None}


def sweep(rows: list[dict], thresholds: list[float]) -> list[dict]:
    """Для кожного порогу: скільки правильних результатів пройде і скільки хибних прийнять."""
    result = []
    for t in thresholds:
        passed = sum(1 for r in rows if r["correct_distance"] is not None
                     and r["correct_distance"] <= t)
        false = sum(1 for r in rows if not r["expected"] and r["best_distance"] is not None
                    and r["best_distance"] <= t)
        result.append({"threshold": t, "correct_passed": passed, "false_accepts": false})
    return result


def calibration_table(report: dict, threshold: float) -> str:
    lines = ["| Запит | Тип | Ранг правильної нотатки | Найкраща відстань | "
             "Відстань правильної | Нижче порогу? |",
             "|---|---|---|---|---|---|"]
    for r in report["rows"]:
        kind = "у базі" if r["expected"] else "поза базою"
        dist = r["correct_distance"] if r["expected"] else r["best_distance"]
        below = "так" if dist is not None and dist <= threshold else "ні"
        lines.append(f"| {r['query']} | {kind} | {r['rank'] or '—'} | "
                     f"{r['best_distance']} | {r['correct_distance'] or '—'} | {below} |")
    return "\n".join(lines)


def main() -> None:
    from kb.config import load_config
    from kb.embedder import GeminiEmbedder

    parser = argparse.ArgumentParser()
    parser.add_argument("-k", type=int, default=4)
    parser.add_argument("--threshold", type=float, help="поріг замість KB_MAX_DISTANCE")
    args = parser.parse_args()
    cfg = load_config()
    threshold = args.threshold if args.threshold is not None else cfg.max_distance
    store = KnowledgeStore(GeminiEmbedder(cfg.embed_model, cfg.embed_dim),
                           cfg.collection, cfg.chroma_path)
    report = evaluate(store, json.loads(SET_PATH.read_text(encoding="utf-8")),
                      args.k, threshold)
    report["calibration"] = calibrate(report["rows"])
    report["sweep"] = sweep(report["rows"], [x / 100 for x in range(20, 81, 5)])
    print(f"{'rank':>4} {'best':>6} {'corr':>6}  query")
    for r in report["rows"]:
        print(f"{str(r['rank']):>4} {r['best_distance']!s:>6} "
              f"{r['correct_distance']!s:>6}  {r['query']}")
    print(f"\nhit@{report['k']} = {report['hit_at_k']}, MRR = {report['mrr']}, "
          f"out-of-scope accepted at {threshold}: {report['out_of_scope_accepted']}")
    print(f"calibration: {report['calibration']}")
    print("threshold sweep:")
    for s in report["sweep"]:
        print(f"  {s['threshold']:.2f}: correct passed {s['correct_passed']}, "
              f"false accepts {s['false_accepts']}")
    Path("eval/results.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    Path("eval/calibration.md").write_text(
        calibration_table(report, threshold) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
