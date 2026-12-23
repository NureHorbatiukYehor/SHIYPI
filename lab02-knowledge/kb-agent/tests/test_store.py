import chromadb
import pytest

from kb.embedder import HashEmbedder
from kb.indexer import index_vault
from kb.store import EmbedderMismatch, KnowledgeStore
from tests.conftest import NOTES_IN_FIXTURE


def test_index_then_search(vault, store):
    report = index_vault(vault, store)
    assert report.added == NOTES_IN_FIXTURE and store.count() == report.chunks
    hits = store.search("стани Closed Open Half-Open запобіжника", k=3)
    assert hits[0].path == "Тактики доступності/Circuit Breaker.md"


def test_incremental_reindex(vault, store):
    first = index_vault(vault, store)
    again = index_vault(vault, store)
    assert (again.unchanged, again.chunks, again.added) == (NOTES_IN_FIXTURE, 0, 0)
    note = vault / "Стилі" / "Модульний моноліт.md"
    note.write_text(note.read_text(encoding="utf-8") + "\nНовий абзац.\n", encoding="utf-8")
    (vault / "Тактики доступності" / "Circuit Breaker.md").unlink()
    report = index_vault(vault, store)
    assert (report.updated, report.deleted, report.unchanged) == (1, 1, NOTES_IN_FIXTURE - 2)
    assert "Тактики доступності/Circuit Breaker.md" not in store.indexed_hashes()
    assert store.count() < first.chunks


def test_shortened_note_leaves_no_stale_chunks(vault, store):
    index_vault(vault, store)
    note = vault / "Стилі" / "Модульний моноліт.md"
    note.write_text("---\ntags: [стиль]\n---\n# Модульний моноліт\n\nКоротко.\n",
                    encoding="utf-8")
    index_vault(vault, store)
    ids = store.col.get(where={"path": "Стилі/Модульний моноліт.md"})["ids"]
    assert ids == ["Стилі/Модульний моноліт.md::0"]


def test_tag_filter(vault, store):
    index_vault(vault, store)
    hits = store.search("рішення команди", k=5, tag="рішення")
    assert hits and all(h.path.startswith("Рішення MedBook/") for h in hits)


def test_embedder_mismatch_is_detected(tmp_path):
    client = chromadb.PersistentClient(path=str(tmp_path / "db"))
    KnowledgeStore(HashEmbedder(dim=256), "kb_one", client=client)
    with pytest.raises(EmbedderMismatch):
        KnowledgeStore(HashEmbedder(dim=128), "kb_one", client=client)
