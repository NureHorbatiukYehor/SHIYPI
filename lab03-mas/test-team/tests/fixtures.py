"""Готові відповіді агентів для тестів."""

REQUEST = "Пароль користувача має містити від 8 до 64 символів і хоча б одну цифру."

ANALYST = "requirements analyst"
DESIGNER = "test design engineer"
HUNTER = "exploratory tester"
LEAD = "QA lead"


def case(
    case_id: str, rules: list[str], value: str, expected: str, technique: str = "boundary_value"
) -> dict:
    return {
        "id": case_id,
        "rule_ids": rules,
        "technique": technique,
        "title": f"Перевірка {value}",
        "preconditions": "-",
        "input": value,
        "expected": expected,
    }


SPEC = {
    "feature": "Пароль",
    "rules": [
        {"id": "R1", "text": "Довжина пароля від 8 до 64 символів", "limits": ["8..64"]},
        {"id": "R2", "text": "Пароль містить хоча б одну цифру", "limits": ["1 цифра"]},
    ],
    "assumptions": ["Дозволені символи не визначено"],
}
DESIGN = {
    "equivalence_classes": [{"rule_id": "R1", "description": "довжина 8..64", "valid": True}],
    "test_cases": [
        case("TC-01", ["R1"], "abcdef1, 7 символів", "пароль відхилено"),
        case("TC-02", ["R1"], "abcdefg1, 8 символів", "пароль прийнято"),
        case("TC-03", ["R1"], "a x 64 і цифра 1, 65 символів", "пароль відхилено"),
        case("TC-04", ["R2"], "abcdefgh без цифр", "пароль відхилено", "equivalence_class"),
    ],
}
EDGE = {
    "test_cases": [
        case("EC-01", ["R1"], "8 пробілів", "поведінку уточнити за припущенням", "error_guessing"),
        case("EC-02", ["R2"], "abcdefg٣ з арабською цифрою", "пароль оброблено однозначно", "error_guessing"),
        case("EC-03", ["R1"], "дві однакові форми одночасно", "збережено один пароль", "state_transition"),
    ]
}


def verdict(decision: str, missing: list[str] | None = None, **problems: str) -> dict:
    """Вердикт із перевіркою кожного тест-кейса; problems: TC_02="wrong_input"."""
    ids = [str(c["id"]) for c in [*DESIGN["test_cases"], *EDGE["test_cases"]]]
    checks = [
        {
            "case_id": i,
            "recount": "перераховано",
            "problem": problems.get(i.replace("-", "_"), "ok"),
            "fix": "-",
        }
        for i in ids
    ]
    return {"case_checks": checks, "missing": missing or [], "decision": decision}


APPROVE = verdict("APPROVE")
REVISE = verdict("REVISE", missing=["R1: рівно 64 символи"])
