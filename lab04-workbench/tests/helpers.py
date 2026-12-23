"""Збирання сервісу з підмінними моделями і лексичними ембедингами."""

import shutil
from pathlib import Path

import chromadb

from app.agent import build_workflow
from app.kb_assistant import build_kb_assistant
from kb.embedder import HashEmbedder
from kb.indexer import index_vault
from kb.store import KnowledgeStore
from kb.tools import KnowledgeTools
from tests.fixtures import KB_ANSWER, team_script
from tests.scripted import ScriptedLlm, ToolCallingLlm
from workbench.service import WorkbenchService
from workbench.storage import HistoryStore


def build_fake_service(
    folder: Path, script: dict | None = None, answer: str = KB_ANSWER, delay: float = 0.0
) -> WorkbenchService:
    """Усі дані лежать у folder: справжні сховище, індекс і журнал не зачіпаються."""
    vault = folder / "demo-vault"
    shutil.copytree(Path(__file__).parent / "vault", vault)
    client = chromadb.PersistentClient(path=str(folder / "chroma"))
    store = KnowledgeStore(HashEmbedder(), "test_kb", client=client)
    index_vault(vault, store)
    tools = KnowledgeTools(store, vault, top_k=3, max_distance=0.9)
    team = ScriptedLlm(script or team_script(), delay=delay)
    assistant = ToolCallingLlm(model="scripted", answer=answer, delay=delay)
    return WorkbenchService(
        build_workflow(team, kb_search=tools.search_knowledge),
        build_kb_assistant(assistant, tools),
        HistoryStore(folder / "history.db"),
        vault,
        vault.name,
    )
