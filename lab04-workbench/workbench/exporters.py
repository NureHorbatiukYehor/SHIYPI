"""Перетворення набору тест-кейсів на артефакт етапу тестування і нотатку бази знань."""

import csv
import io
import json
import re
from datetime import date
from pathlib import Path

PRIORITIES = ("High", "Medium", "Low")
TESTRAIL_COLUMNS = (
    "Title", "Section", "Type", "Priority", "Preconditions", "Steps", "Expected Result", "References",
)  # fmt: skip


def filter_cases(cases: list[dict], priorities: list[str] | None = None) -> list[dict]:
    """Тест-кейси вибраних пріоритетів, спершу найважливіші. None означає всі пріоритети."""
    chosen = PRIORITIES if priorities is None else priorities
    selected = [c for c in cases if c["priority"] in chosen]
    return sorted(selected, key=lambda c: PRIORITIES.index(c["priority"]))


def to_testrail_csv(cases: list[dict], feature: str) -> str:
    """CSV для майстра імпорту TestRail: один рядок є одним тест-кейсом шаблону Test Case (Text)."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(TESTRAIL_COLUMNS)
    for case in cases:
        preconditions = "" if case["preconditions"].strip() == "-" else case["preconditions"]
        title = f"{case['id']} {case['title']}"[:250]  # поле Title у TestRail коротше за 250 символів
        writer.writerow([
            title, feature, "Functional", case["priority"], preconditions, case["input"],
            case["expected"], ", ".join(case["rule_ids"]),
        ])  # fmt: skip
    return buffer.getvalue()


def slugify(title: str) -> str:
    """Безпечне ім'я файла: літери, цифри, пробіли і дефіси."""
    cleaned = re.sub(r"[^\w\s-]", "", title).strip()
    return re.sub(r"\s+", " ", cleaned)[:80].strip() or "Тест-кейси"


def to_vault_note(report: str, run_id: str, reviewer: str) -> str:
    """Нотатка з властивостями Obsidian. json.dumps екранує лапки, тому ім'я не зламає YAML."""
    return (
        "---\ntags: [тест-кейси, generated, approved]\n"
        f'source: "workbench run {run_id}"\n'
        f"approved_by: {json.dumps(reviewer, ensure_ascii=False)}\n"
        f"updated: {date.today().isoformat()}\n---\n{report}\n"
    )


def save_to_vault(vault: Path, note_text: str, title: str, folder: str = "Inbox") -> Path:
    """Пише нотатку лише всередині сховища і ніколи не перезаписує наявну."""
    target_dir = (vault / folder).resolve()
    if not target_dir.is_relative_to(vault.resolve()):
        raise ValueError("folder outside the vault")
    target_dir.mkdir(parents=True, exist_ok=True)
    base, number = slugify(title), 1
    while True:
        path = target_dir / (f"{base}.md" if number == 1 else f"{base} ({number}).md")
        try:
            with path.open("x", encoding="utf-8") as file:  # "x" не відкриє наявний файл
                file.write(note_text)
            return path
        except FileExistsError:
            number += 1
