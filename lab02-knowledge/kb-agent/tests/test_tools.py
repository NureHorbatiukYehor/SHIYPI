from kb.tools import KnowledgeTools


def test_search_returns_fragments_with_sources(tools):
    result = tools.search_knowledge("стани запобіжника Circuit Breaker")
    assert result.startswith("<fragment")
    assert 'source="[[Circuit Breaker#' in result
    assert "[[Повторні" not in result.split('">', 1)[1]   # вікі-посилання в тексті прибрано


def test_threshold_gives_not_found(tools):
    strict = KnowledgeTools(tools.store, tools.vault, max_distance=0.01)
    result = strict.search_knowledge("рецепт борщу")
    assert result.startswith("NOT_FOUND") and "best distance" in result


def test_read_note_and_errors(tools):
    full = tools.read_note("Кешування")
    assert full.startswith('<note source="[[Кешування]]"')
    assert 'path="Тактики продуктивності/Кешування.md"' in full
    assert tools.read_note("Неіснуюча").startswith("NOT_FOUND")
    assert tools.read_note("../../.ssh/id_rsa").startswith("ERROR")
    assert tools.read_note("_templates/Нотатка").startswith("ERROR")


def test_read_note_is_truncated(tools):
    short = KnowledgeTools(tools.store, tools.vault, max_note_chars=200)
    assert short.read_note("Кешування").endswith("[...truncated]\n</note>")
