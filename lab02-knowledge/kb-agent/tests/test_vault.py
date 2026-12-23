import pytest

from kb.vault import iter_notes, parse_note, resolve_note_path, strip_wikilinks
from tests.conftest import NOTES_IN_FIXTURE


def test_properties_tags_and_links(vault):
    note = parse_note(vault, vault / "Тактики продуктивності" / "Кешування.md")
    assert note.path == "Тактики продуктивності/Кешування.md"
    assert note.tags == ["продуктивність", "тактика", "дані"]
    assert "Cache-aside" in note.aliases
    assert {"Теорема CAP", "Балансування навантаження",
            "ADR-002 Кешування розкладу лікарів"} <= set(note.links)
    assert note.properties["updated"] == "2026-12-21"
    assert len(note.content_hash) == 64


def test_service_folders_are_skipped(vault):
    paths = [n.path for n in iter_notes(vault)]
    assert len(paths) == NOTES_IN_FIXTURE
    assert not any(p.startswith(("_templates", ".obsidian")) for p in paths)


def test_strip_wikilinks():
    text = "Див. [[Кешування]], [[Теорема CAP#Що саме означають C, A і P|CAP]]."
    assert strip_wikilinks(text) == "Див. Кешування, CAP."


def test_resolve_by_path_and_by_title(vault):
    by_path = resolve_note_path(vault, "Стилі/Модульний моноліт.md")
    by_title = resolve_note_path(vault, "[[модульний моноліт#Коли обирати]]")
    assert by_path == by_title


@pytest.mark.parametrize("bad", ["../../etc/passwd", "../outside", "/etc/passwd",
                                 "Стилі/../../secret", "_templates/Нотатка",
                                 ".obsidian/app.json"])
def test_path_outside_vault_is_rejected(vault, bad):
    with pytest.raises(ValueError):
        resolve_note_path(vault, bad)


def test_missing_note(vault):
    with pytest.raises(FileNotFoundError):
        resolve_note_path(vault, "Неіснуюча нотатка")
