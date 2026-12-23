"""Базова лінія, метрики і сліпий бланк на підмінній моделі."""

import asyncio
import json

from app.agent import build_workflow
from app.baseline import build_solo_agent
from eval import blind, run_experiment
from tests.fixtures import ANALYST, APPROVE, DESIGN, DESIGNER, EDGE, HUNTER, LEAD, REQUEST, SPEC
from tests.scripted import ScriptedLlm

ITEMS = [{"id": "Q1", "request": REQUEST, "checklist": ["7, 8, 64, 65"]}]


def test_experiment_blind_sheet_and_summary(tmp_path, monkeypatch, capsys):
    # маркер базової лінії стоїть першим: її інструкція згадує всі ролі
    script = {
        "whole testing team": [{"spec": SPEC, "test_design": DESIGN, "edge_cases": EDGE}],
        ANALYST: [SPEC],
        DESIGNER: [DESIGN],
        HUNTER: [EDGE],
        LEAD: [APPROVE],
    }
    model = ScriptedLlm(script)
    systems = (build_workflow(model), build_solo_agent(model))
    rows = asyncio.run(run_experiment.experiment(*systems, ITEMS, tmp_path / "raw", pause=0))
    assert [r["llm_calls"] for r in rows] == [4, 1]
    assert rows[0]["cases"] == rows[1]["cases"] == 7
    assert rows[0]["format_issues"] == rows[1]["format_issues"] == 0

    made = len(model.calls)
    asyncio.run(run_experiment.experiment(*systems, ITEMS, tmp_path / "raw", pause=0))
    assert len(model.calls) == made  # готові запуски взято з диска

    (tmp_path / "requests.json").write_text(json.dumps(ITEMS), encoding="utf-8")
    monkeypatch.setattr(blind, "HERE", tmp_path)
    monkeypatch.setattr(blind, "BLIND", tmp_path / "blind")
    blind.make(seed=1)
    sheet = (tmp_path / "blind" / "sheet.md").read_text(encoding="utf-8")
    assert "team" not in sheet and "solo" not in sheet and "Причина зупинки" not in sheet
    scores = tmp_path / "blind" / "scores.csv"
    scores.write_text("variant;score;comment\nQ1-A;2;\nQ1-B;1;\n", encoding="utf-8")
    blind.summary()
    assert "mean team" in capsys.readouterr().out
