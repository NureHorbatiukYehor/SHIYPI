from kb.chunker import chunk_note, split_sections
from kb.vault import Note

BODY = """# Тема

Вступ до теми.

## Перший розділ

Текст першого розділу з [[Посилання|підписом]].

### Підрозділ

Текст підрозділу.

## Другий розділ

```python
# це коментар у коді, а не заголовок
x = 1
```
"""


def test_split_by_headings_keeps_heading_path():
    sections = split_sections(BODY)
    headings = [h for h, _ in sections]
    assert headings == ["Тема", "Тема > Перший розділ",
                        "Тема > Перший розділ > Підрозділ", "Тема > Другий розділ"]
    assert "# це коментар у коді" in sections[-1][1]


def test_chunks_have_stable_ids_and_context():
    note = Note(path="Тест/Тема.md", title="Тема", body=BODY, tags=["тест"])
    chunks = chunk_note(note)
    assert [c.id for c in chunks] == [f"Тест/Тема.md::{i}" for i in range(4)]
    second = chunks[1]
    assert second.embed_text.startswith("Нотатка: Тема\nРозділ: Тема > Перший розділ\nТеги: тест")
    assert "[[" not in second.embed_text and "підписом" in second.embed_text
    assert "[[Посилання|підписом]]" in second.text


def test_long_section_is_split_on_paragraphs():
    paragraphs = "\n\n".join(f"Абзац {i}. " + "слово " * 40 for i in range(6))
    note = Note(path="a.md", title="A", body=f"## Довгий\n\n{paragraphs}")
    chunks = chunk_note(note, max_chars=600)
    assert len(chunks) > 1
    assert all(len(c.text) <= 600 for c in chunks)
    assert all(c.heading == "Довгий" for c in chunks)
