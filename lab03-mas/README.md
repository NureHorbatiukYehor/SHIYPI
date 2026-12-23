# lab03-mas

Лабораторна робота 3, варіант 2: мультиагентна система «Генерація тест-кейсів за вимогою» на Google ADK 2.x.
Чотири LLM-агенти працюють у графі `Workflow` з паралельними гілками, обмеженими циклами доопрацювання і детермінованими перевірками.

- `test-team/app/` містить граф, агентів, схеми, детерміновані вузли і базову лінію.
- `test-team/tests/unit/` містить тести з підмінною моделлю, які не звертаються до мережі.
- `test-team/eval/` містить запити, скрипт експерименту, результати і бланк сліпої оцінки.
- `MAS-CARD.md` є паспортом системи версії 1.0.0.

## Запуск у WSL або Linux

```bash
cd test-team
cp .env.example .env                     # вписати GEMINI_API_KEY
agents-cli install
uv run pytest -q tests/unit              # без ключа і мережі
uv run python run_cli.py "вимога"        # команда агентів
uv run python run_cli.py "вимога" --mode solo
agents-cli playground                    # http://localhost:8080
uv run python -m eval.run_experiment     # 5 запитів, обидві системи
uv run python -m eval.blind make         # бланк сліпої оцінки
uv run python -m eval.blind summary      # підрахунок після заповнення scores.csv
```
