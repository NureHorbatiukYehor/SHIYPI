"""Перевірка сховища на вимоги ЛР 2 і статистика фрагментів.

Запуск: python -m kb.check_vault [шлях_до_сховища] [--chunk-chars 1200]
Перевіряє: >= 15 нотаток у 3-5 папках; властивості tags, source, updated;
>= 2 розділи другого рівня; >= 1 вікі-посилання; посилання ведуть на наявні
нотатки; у графі немає ізольованих нотаток.
"""

import argparse
import re
import statistics
import sys
from pathlib import Path

from .chunker import chunk_note, split_sections
from .vault import Note, iter_notes

H2 = re.compile(r"^##\s+\S", re.MULTILINE)
REQUIRED_PROPS = ("tags", "source", "updated")


def check(notes: list[Note]) -> list[str]:
    problems: list[str] = []
    titles = {n.title.lower() for n in notes}
    folders = {n.path.split("/")[0] for n in notes if "/" in n.path}
    if len(notes) < 15:
        problems.append(f"нотаток {len(notes)}, потрібно >= 15")
    if not 3 <= len(folders) <= 5:
        problems.append(f"папок {len(folders)}, потрібно 3-5")
    linked: set[str] = set()
    for n in notes:
        for prop in REQUIRED_PROPS:
            if not n.properties.get(prop) or n.properties[prop] in ("[]", ""):
                problems.append(f"{n.path}: немає властивості {prop}")
        if len(H2.findall(n.body)) < 2:
            problems.append(f"{n.path}: менше двох розділів ##")
        if not n.links:
            problems.append(f"{n.path}: немає вікі-посилань")
        for link in n.links:
            if link.lower() not in titles:
                problems.append(f"{n.path}: посилання на відсутню нотатку [[{link}]]")
            linked.add(link.lower())
            linked.add(n.title.lower())
    for n in notes:
        if n.title.lower() not in linked:
            problems.append(f"{n.path}: ізольована нотатка")
    return problems


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("vault", nargs="?")
    parser.add_argument("--chunk-chars", type=int, default=1200)
    args = parser.parse_args()
    if args.vault:
        vault = Path(args.vault).resolve()
    else:
        from .config import load_config

        vault = load_config().vault_path
    notes = list(iter_notes(vault))
    folders: dict[str, int] = {}
    for n in notes:
        folders[n.path.split("/")[0]] = folders.get(n.path.split("/")[0], 0) + 1
    print(f"vault: {vault}")
    for folder, count in sorted(folders.items()):
        print(f"  {folder}: {count}")
    sections = [len(t) for n in notes for _, t in split_sections(n.body)]
    chunks = [c for n in notes for c in chunk_note(n, args.chunk_chars)]
    sizes = [len(c.text) for c in chunks]
    print(f"notes: {len(notes)}, links: {sum(len(n.links) for n in notes)}")
    print(
        f"sections: {len(sections)}, length min/median/max: "
        f"{min(sections)}/{int(statistics.median(sections))}/{max(sections)} chars"
    )
    print(
        f"chunks at chunk_chars={args.chunk_chars}: {len(chunks)}, length "
        f"min/median/max: {min(sizes)}/{int(statistics.median(sizes))}/{max(sizes)}; "
        f"sections split into several chunks: "
        f"{sum(1 for s in sections if s > args.chunk_chars)}"
    )
    problems = check(notes)
    for p in problems:
        print("PROBLEM:", p)
    print("OK" if not problems else f"{len(problems)} problem(s)")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
