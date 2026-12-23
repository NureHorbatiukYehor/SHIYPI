"""Артефакт етапу і запис у сховище."""

import csv
import io

import frontmatter
import pytest

from tests.fixtures import DESIGN, EDGE
from workbench.exporters import TESTRAIL_COLUMNS, filter_cases, save_to_vault, to_testrail_csv, to_vault_note

CASES = [*DESIGN["test_cases"], *EDGE["test_cases"]]


def read(text: str) -> list[dict]:
    return list(csv.DictReader(io.StringIO(text)))


def test_testrail_csv_keeps_special_characters():
    tricky = {**CASES[0], "input": 'Ввести "a,b"\nі натиснути Enter', "preconditions": "-"}
    rows = read(to_testrail_csv([tricky, CASES[1]], "Розклад"))
    assert tuple(rows[0]) == TESTRAIL_COLUMNS and len(rows) == 2
    assert rows[0]["Steps"] == tricky["input"] and rows[0]["Preconditions"] == ""
    assert rows[0]["Section"] == "Розклад" and rows[0]["Priority"] == "High"
    assert rows[1]["Expected Result"] == CASES[1]["expected"] and rows[1]["References"] == "R2"


def test_priority_filter_sorts_by_importance():
    assert [c["id"] for c in filter_cases(CASES, ["Low"])] == ["EC-02"]
    order = [c["priority"] for c in filter_cases(CASES)]
    assert len(order) == 7 and order == sorted(order, key=["High", "Medium", "Low"].index)
    assert filter_cases(CASES, []) == []


def test_vault_note_is_never_overwritten(tmp_path):
    first = save_to_vault(tmp_path, "перша", "Тест/кейси: ..\\розклад")
    second = save_to_vault(tmp_path, "друга", "Тест/кейси: ..\\розклад")
    assert first != second and first.parent == second.parent == tmp_path / "Inbox"
    assert first.read_text(encoding="utf-8") == "перша"
    with pytest.raises(ValueError):
        save_to_vault(tmp_path, "x", "y", folder="../outside")


def test_reviewer_name_cannot_break_properties():
    note = frontmatter.loads(to_vault_note("# Звіт", "abc", 'О\'Ніл "QA"\ntags: [зламано]'))
    assert note["approved_by"] == 'О\'Ніл "QA"\ntags: [зламано]'
    assert note["tags"] == ["тест-кейси", "generated", "approved"]
