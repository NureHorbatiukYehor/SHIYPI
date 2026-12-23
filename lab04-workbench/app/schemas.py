"""Контракти даних між агентами: кожен агент повертає JSON за схемою."""

from typing import Literal

from pydantic import BaseModel, Field

Technique = Literal[
    "equivalence_class",
    "boundary_value",
    "decision_table",
    "state_transition",
    "error_guessing",
]


Priority = Literal["High", "Medium", "Low"]


class Rule(BaseModel):
    id: str = Field(description="Rule identifier: R1, R2, R3 and so on, without gaps")
    text: str = Field(description="One atomic, testable rule taken from the requirement")
    limits: list[str] = Field(
        description="Numeric or enumerated limits of the rule, for example '8..64 characters'; "
        "empty list if the requirement gives none"
    )


class RequirementSpec(BaseModel):
    feature: str = Field(description="Short name of the feature under test")
    rules: list[Rule] = Field(description="1-8 atomic rules")
    assumptions: list[str] = Field(
        description="Facts missing in the requirement that a tester has to assume or ask about, "
        "and related team decisions with their [[Note#Heading]] source"
    )


class TestCase(BaseModel):
    __test__ = False  # це схема даних, а не тест pytest

    id: str = Field(description="Unique identifier with the prefix given in the instruction")
    rule_ids: list[str] = Field(description="Identifiers of the rules this case verifies")
    technique: Technique = Field(description="Test design technique that produced the case")
    title: str = Field(description="What exactly is verified")
    priority: Priority = Field(
        description="High: the main function, money, access or data loss; "
        "Medium: boundary or invalid data with a workaround; Low: rare or cosmetic behaviour"
    )
    preconditions: str = Field(description="State of the system before the step; '-' if none")
    input: str = Field(description="Concrete input data or action, never a vague description")
    expected: str = Field(description="One observable expected result")


class EquivalenceClass(BaseModel):
    rule_id: str = Field(description="Rule the class belongs to")
    description: str = Field(description="Set of inputs the system must treat in the same way")
    valid: bool = Field(description="true for a valid class, false for an invalid one")


class TestDesign(BaseModel):
    __test__ = False

    equivalence_classes: list[EquivalenceClass] = Field(description="Valid and invalid classes for the rules")
    test_cases: list[TestCase] = Field(description="4-10 systematic test cases")


class EdgeSuite(BaseModel):
    test_cases: list[TestCase] = Field(description="3-6 edge test cases")


class CaseCheck(BaseModel):
    case_id: str = Field(description="Identifier of the checked test case")
    recount: str = Field(
        description="Own recount of the input against the rule: actual length, sum, date difference, "
        "for example 'Abcdef1 = 7 символів, R1 вимагає 8..64'"
    )
    problem: Literal["ok", "wrong_input", "wrong_expected", "invented_fact", "vague", "duplicate"]
    fix: str = Field(description="What the author must change; '-' if the problem is ok")


class Verdict(BaseModel):
    case_checks: list[CaseCheck] = Field(description="Exactly one check for every test case of the suite")
    missing: list[str] = Field(
        description="Limits or rules without a case on the limit or just outside it; empty list if none"
    )
    decision: Literal["APPROVE", "REVISE"]
