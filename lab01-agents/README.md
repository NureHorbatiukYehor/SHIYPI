# lab01-agents

Лабораторна робота № 1 «Побудова AI-агента: власний цикл Observe, Reason, Act, Evaluate і реалізація на Google ADK». Варіант 2: принципи SOLID.

- `manual-agent/` — власний агент без фреймворку (стан, JSON-контракт рішення, валідатор, диспетчер, цикл з MAX_STEPS і MAX_LLM_CALLS, трасування `traces/*.json`, базова лінія one-shot, тести).
- `adk-agent/` — той самий агент на Google ADK 2.x (інструменти `lookup_principle`, `get_violation_example`; Gemini або локальна модель Ollama через LiteLLM).
- `AGENT-CARD.md` — паспорт агента.

## Запуск

```bash
# власний агент
cd manual-agent
cp .env.example .env   # вписати GEMINI_API_KEY
uv sync
uv run python main.py "Як пов'язані OCP, LSP і DIP?"
uv run python main.py "Що таке SOLID?" --mode oneshot
uv run pytest -q

# ADK-агент
cd ../adk-agent
cp .env.example .env   # вписати GEMINI_API_KEY, закоментувати GOOGLE_*
agents-cli install
agents-cli playground
agents-cli run "Чим відрізняються SRP і ISP?"
agents-cli lint

# локальна модель (потрібен Ollama з qwen3:8b)
MODEL_BACKEND=ollama agents-cli playground
```

Ключ API зберігається лише у файлах `.env`, які ігноруються Git.
