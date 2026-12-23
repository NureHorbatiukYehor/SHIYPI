# lab02-knowledge

Лабораторна робота 2: база знань Obsidian (варіант 2 «Архітектурні стилі й тактики якості»),
векторний індекс Chroma і дії агента `search_knowledge`, `read_note`.

- `kb-agent/` — проєкт: індексатор, пошук, оцінювання, дії агента, тести.
- `Звіт ЛР2 Горбатюк ПЗПІ-23-2.docx` — звіт.
- `KB-CARD.md` — паспорт бази знань 1.0.0.
- Сховище Obsidian `kb-vault` подається окремим ZIP-архівом.

## Запуск (WSL / Linux)

```bash
cd kb-agent
cp .env.example .env            # вписати шлях до сховища і GEMINI_API_KEY
uv sync
uv run python -m kb.check_vault # вимоги до сховища і статистика фрагментів
uv run python -m kb.indexer     # інкрементна індексація (--rebuild — заново)
uv run chroma browse obsidian_kb --path ./chroma_data
uv run python -m kb.search "Чим heartbeat відрізняється від ping/echo?"
uv run python -m eval.eval_retrieval -k 4
uv run pytest -q
uv run python main.py "Які тактики підвищують доступність мікросервісної системи?"   # агент
uv run python main.py "..." --mode rag        # наївний RAG
uv run python main.py "..." --mode oneshot    # один виклик LLM
uv run python -m eval.citations traces/trace_*.json
uv run python experiment.py                   # 5 запитів A-E x 3 режими
```
