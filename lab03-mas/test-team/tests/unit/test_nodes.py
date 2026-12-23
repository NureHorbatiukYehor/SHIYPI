"""Модульні тести детермінованих функцій."""

import pytest

from app.nodes import DESIGN_SIZE, coverage_of, render_report, spec_issues, suite_issues
from tests.fixtures import DESIGN, EDGE, SPEC

RULES = {"R1", "R2"}


def test_valid_data_has_no_issues():
    assert spec_issues(SPEC) == []
    assert suite_issues(DESIGN["test_cases"], "TC", DESIGN_SIZE, RULES) == []


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"input": " "}, "немає вхідних даних"),
        ({"expected": "TBD"}, "немає очікуваного результату"),
        ({"id": "TC-02"}, "повторюється"),
        ({"id": "case1"}, "має вигляд TC-01"),
        ({"rule_ids": []}, "жодного правила"),
        ({"rule_ids": ["R9"]}, "R9 немає у специфікації"),
    ],
)
def test_suite_issues(change, message):
    cases = [{**DESIGN["test_cases"][0], **change}, *DESIGN["test_cases"][1:]]
    issues = suite_issues(cases, "TC", DESIGN_SIZE, RULES)
    assert len(issues) == 1 and message in issues[0]


def test_suite_size_limits():
    assert "отримано 0" in suite_issues([], "TC", DESIGN_SIZE, RULES)[0]


def test_spec_rules_are_numbered_in_order():
    rules = [SPEC["rules"][1], SPEC["rules"][0]]
    assert "Ідентифікатори правил" in spec_issues({**SPEC, "rules": rules})[0]


def test_coverage_finds_gaps_and_duplicates():
    first = DESIGN["test_cases"][0]
    copy = {**first, "id": "EC-01", "expected": "інший результат", "input": f" {first['input']}  "}
    result = coverage_of(SPEC, [first, copy])
    assert result["uncovered_rules"] == ["R2"]
    assert result["duplicates"] == [["TC-01", "EC-01"]]
    other_case = {**first, "id": "TC-02", "input": str(first["input"]).upper()}
    assert coverage_of(SPEC, [first, other_case])["duplicates"] == []


def test_report_escapes_table_cells():
    cases = [{**DESIGN["test_cases"][0], "input": "a|b\nc"}]
    report = render_report({"spec": SPEC, "test_design": DESIGN, "edge_cases": EDGE, "suite": cases})
    assert "a\\|b c" in report
