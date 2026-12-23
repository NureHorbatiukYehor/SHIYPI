"""Сервісний шар: усе, що вміє робоче місце, без залежності від інтерфейсу."""

import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote

from app.nodes import render_decision, render_spec

from .exporters import filter_cases, save_to_vault, to_testrail_csv, to_vault_note
from .runner import OnEvent, RunResult, run_agent
from .storage import HistoryStore

SOURCE = re.compile(r'source="\[\[([^\]]+)\]\]" path="([^"]+)"')
CITATION = re.compile(r"\[\[([^\]]+)\]\]")
STATE_KEYS = (
    "spec", "test_design", "suite", "verdict", "coverage", "round", "history", "stop_reason",
    "design_issues", "edge_issues", "kb_context",
)  # fmt: skip


def find_sources(texts: list[str]) -> dict[str, str]:
    """Фрагменти, які справді повернув пошук: {«Нотатка#Розділ»: шлях}."""
    return {label: path for text in texts for label, path in SOURCE.findall(text)}


def unknown_citations(text: str, sources: dict[str, str]) -> list[str]:
    """Посилання на нотатки, яких пошук не повертав."""
    notes = {label.split("#")[0] for label in sources}
    return sorted({c for c in CITATION.findall(text) if c.split("#")[0] not in notes})


@dataclass
class Answer:
    run_id: str
    text: str
    sources: list[dict]
    invalid_citations: list[str]


@dataclass
class TeamRun:
    run_id: str
    request: str
    report: str
    state: dict
    stop_reason: str
    llm_calls: int
    tokens: int
    seconds: float
    sources: list[dict]
    invalid_citations: list[str]
    saved_path: str = ""

    @property
    def feature(self) -> str:
        return (self.state.get("spec") or {}).get("feature", "")

    @property
    def cases(self) -> list[dict]:
        return self.state.get("suite") or []

    @property
    def spec_text(self) -> str:
        return render_spec(self.state)

    @property
    def decision_text(self) -> str:
        return render_decision(self.state)

    def csv(self, priorities: list[str] | None = None) -> str:
        return to_testrail_csv(filter_cases(self.cases, priorities), self.feature)


class WorkbenchService:
    def __init__(
        self, team_agent, kb_agent, history: HistoryStore, vault: Path | None = None, vault_name: str = ""
    ):
        self.team_agent, self.kb_agent = team_agent, kb_agent
        self.history, self.vault, self.vault_name = history, vault, vault_name

    # --- посилання на нотатки ---

    def obsidian_url(self, path: str) -> str:
        """URI, що відкриває нотатку в застосунку Obsidian."""
        return f"obsidian://open?vault={quote(self.vault_name, safe='')}&file={quote(path, safe='')}"

    def _links(self, sources: dict[str, str]) -> list[dict]:
        return [{"label": k, "path": p, "url": self.obsidian_url(p)} for k, p in sources.items()]

    @staticmethod
    def link_citations(text: str, sources: list[dict]) -> str:
        """[[Нотатка#Розділ]] перетворює на посилання, якщо нотатку справді знайдено."""
        by_label = {s["label"]: s["url"] for s in sources}
        by_note = {s["label"].split("#")[0]: s["url"] for s in sources}

        def link(match: re.Match) -> str:
            url = by_label.get(match[1]) or by_note.get(match[1].split("#")[0])
            return f"[{match[1]}]({url})" if url else match[0]

        return CITATION.sub(link, text)

    # --- сценарії використання ---

    def _run(self, kind: str, agent, text: str, on_event: OnEvent | None) -> RunResult:
        try:
            return run_agent(agent, text, on_event)
        except Exception as exc:  # відмову API теж видно в журналі
            self.history.add(kind, text, stop_reason="error", details={"error": type(exc).__name__})
            raise

    def ask(self, question: str, on_event: OnEvent | None = None) -> Answer:
        """UC1: відповідь з бази знань з перевіреними джерелами."""
        result = self._run("ask", self.kb_agent, question, on_event)
        found = find_sources(result.tool_outputs)
        invalid = unknown_citations(result.final_text, found)
        run_id = self.history.add(
            "ask", question, result.final_text, sum(result.llm_calls.values()), result.tokens,
            result.seconds, "answered", ", ".join(result.models),
            details={"sources": found, "invalid": invalid, "tool_calls": len(result.tool_outputs)},
        )  # fmt: skip
        return Answer(run_id, result.final_text, self._links(found), invalid)

    def run_team(self, request: str, on_event: OnEvent | None = None) -> TeamRun:
        """UC2: команда агентів готує набір тест-кейсів."""
        result = self._run("team", self.team_agent, request, on_event)
        state = {k: result.state.get(k) for k in STATE_KEYS}
        run_id = self.history.add(
            "team", request, result.state.get("report") or result.final_text,
            sum(result.llm_calls.values()), result.tokens, result.seconds,
            result.state.get("stop_reason", ""), ", ".join(result.models),
            details={"state": state, "llm_calls": result.llm_calls, "trace": result.trace},
        )  # fmt: skip
        return self.load_team_run(run_id)

    def load_team_run(self, run_id: str) -> TeamRun:
        """Відкриває запуск із журналу, тому результат не зникає після оновлення сторінки."""
        row = self.history.get(run_id)
        if not row or row["kind"] != "team":
            raise KeyError(run_id)
        state = row["details"].get("state") or {}
        found = find_sources([state.get("kb_context") or ""])
        return TeamRun(
            run_id, row["input"], row["output"] or "", state, row["stop_reason"], row["llm_calls"],
            row["tokens"], row["seconds"], self._links(found),
            unknown_citations(row["output"] or "", found), row["saved_path"] or "",
        )  # fmt: skip

    def save_suite(self, run_id: str, reviewer: str, confirmed: bool) -> Path:
        """UC4: людина підтвердила набір, і він стає нотаткою в Inbox."""
        if not self.vault:
            raise RuntimeError("vault is not configured")
        if not confirmed:
            raise ValueError("Набір треба перевірити і підтвердити.")
        if not reviewer.strip():
            raise ValueError("Вкажіть ім'я рецензента.")
        run = self.load_team_run(run_id)
        if not run.cases:
            raise ValueError("У запуску немає тест-кейсів.")
        if run.saved_path:
            raise ValueError("Цей набір уже збережено.")
        note = to_vault_note(run.report, run_id, reviewer.strip())
        path = save_to_vault(self.vault, note, f"Тест-кейси {run.feature}")
        self.history.mark_saved(run_id, path.relative_to(self.vault.resolve()).as_posix())
        return path

    def rate(self, run_id: str, positive: bool) -> None:
        """UC5: оцінка користувача."""
        self.history.rate(run_id, int(positive))


def build_service() -> WorkbenchService:
    """Робоча конфігурація з .env: Gemini, Chroma, сховище Obsidian, SQLite."""
    import os

    from dotenv import load_dotenv

    load_dotenv()

    from app.agent import build_workflow, gemini
    from app.kb_assistant import build_kb_assistant
    from kb.tools import build_tools

    if not os.getenv("GEMINI_API_KEY"):
        raise RuntimeError("Задайте GEMINI_API_KEY у файлі .env")
    tools = build_tools()
    if not tools.store.count():
        raise RuntimeError("Індекс бази знань порожній")
    return WorkbenchService(
        build_workflow(gemini(), kb_search=tools.search_knowledge),
        build_kb_assistant(gemini(), tools),
        HistoryStore(os.getenv("WORKBENCH_DB", "workbench.db")),
        tools.vault,
        os.getenv("OBSIDIAN_VAULT_NAME", tools.vault.name),
    )
