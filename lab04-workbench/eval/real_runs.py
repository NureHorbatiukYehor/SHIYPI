"""Справжні запуски через сервісний шар: ті самі методи, які викликає інтерфейс.

uv run python -m eval.real_runs
Після ліміту API команду можна повторити: успішні запити вдруге не виконуються.
"""

import csv
import json
import os
import sys
from pathlib import Path

from workbench.service import build_service

OUT = Path("experiments")
FAILURES_TO_STOP = 2  # після двох відмов поспіль далі витрачати квоту немає сенсу


def main() -> None:
    service = build_service()
    requests = json.loads(Path("eval/requests.json").read_text(encoding="utf-8"))
    done = {(r["kind"], r["input"]) for r in service.history.list(1000) if r["stop_reason"] != "error"}
    methods = {"team": service.run_team, "ask": service.ask}
    failures = 0
    for kind, texts in requests.items():
        for text in texts:
            if (kind, text) in done or failures >= FAILURES_TO_STOP:
                continue
            try:
                run_id = methods[kind](text).run_id
            except Exception as exc:
                failures += 1
                message = str(exc).replace(os.environ["GEMINI_API_KEY"], "***")
                print(f"{kind} FAILED {type(exc).__name__}: {message[:300]}", flush=True)
                continue
            failures = 0
            row = service.history.get(run_id)
            print(
                f"{kind} {run_id} {row['stop_reason']} calls={row['llm_calls']} tokens={row['tokens']} "
                f"{row['seconds']} s, {row['model']} | {text[:60]}",
                flush=True,
            )
    rows = service.history.list(1000)
    (OUT / "reports").mkdir(parents=True, exist_ok=True)
    with (OUT / "runs.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    for row in rows:
        if row["stop_reason"] == "error":
            continue
        full = service.history.get(row["id"])
        stem = OUT / "reports" / f"{row['kind']}_{row['id']}"
        stem.with_suffix(".md").write_text(f"> {full['input']}\n\n{full['output']}\n", encoding="utf-8")
        stem.with_suffix(".json").write_text(
            json.dumps(full["details"], ensure_ascii=False, indent=1), encoding="utf-8"
        )
        if row["kind"] == "team" and row["stop_reason"] != "rejected":
            data = service.load_team_run(row["id"]).csv()
            stem.with_suffix(".csv").write_text(data, encoding="utf-8", newline="")
    print({kind: service.history.summary(kind) for kind in requests})
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
