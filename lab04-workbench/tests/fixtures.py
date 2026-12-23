"""Готові відповіді агентів для тестів і демонстраційного режиму."""

REQUEST = (
    "Пацієнт переглядає вільні слоти лікаря на вибраний день. "
    "Зміна розкладу з'являється в перегляді не пізніше ніж за 60 секунд."
)
QUESTION = "Скільки живе запис у кеші розкладу?"
CITATION = "ADR-002 Кешування розкладу лікарів#Рішення щодо кешу розкладу"
KB_ANSWER = f"Запис у кеші розкладу живе 60 секунд [[{CITATION}]]."

# Фрагменти системних інструкцій, за якими підмінна модель впізнає агента
ANALYST = "requirements analyst"
DESIGNER = "test design engineer"
HUNTER = "exploratory tester"
LEAD = "QA lead"


def case(case_id, rules, technique, priority, title, preconditions, value, expected) -> dict:
    return {
        "id": case_id,
        "rule_ids": rules,
        "technique": technique,
        "priority": priority,
        "title": title,
        "preconditions": preconditions,
        "input": value,
        "expected": expected,
    }


SPEC = {
    "feature": "Перегляд розкладу лікаря",
    "rules": [
        {"id": "R1", "text": "Пацієнт бачить вільні слоти лікаря на вибраний день.", "limits": []},
        {
            "id": "R2",
            "text": "Зміна розкладу з'являється в перегляді не пізніше ніж за 60 секунд.",
            "limits": ["60 секунд"],
        },
    ],
    "assumptions": [
        f"Розклад кешується, запис кешу живе 60 секунд [[{CITATION}]].",
        "Вимога не каже, що показувати, якщо вільних слотів немає.",
    ],
}
DESIGN = {
    "equivalence_classes": [
        {"rule_id": "R1", "description": "день, на який є вільні слоти", "valid": True},
        {"rule_id": "R2", "description": "зміні розкладу більше ніж 60 секунд", "valid": True},
    ],
    "test_cases": [
        case("TC-01", ["R1"], "equivalence_class", "High", "Перегляд дня з вільними слотами",
             "На 15.01.2027 вільні слоти 09:00 і 10:00", "Відкрити розклад лікаря на 15.01.2027",
             "Показано рівно два слоти: 09:00 і 10:00"),
        case("TC-02", ["R2"], "boundary_value", "High", "Зміна видима через 60 секунд",
             "Слот 10:00 закрито о 12:00:00", "Оновити розклад о 12:01:00", "Слота 10:00 у переліку немає"),
        case("TC-03", ["R2"], "boundary_value", "High", "Зміна видима через 61 секунду",
             "Слот 10:00 закрито о 12:00:00", "Оновити розклад о 12:01:01", "Слота 10:00 у переліку немає"),
        case("TC-04", ["R1"], "equivalence_class", "Medium", "День без вільних слотів",
             "На 16.01.2027 усі слоти зайняті", "Відкрити розклад лікаря на 16.01.2027",
             "Перелік слотів порожній"),
    ],
}  # fmt: skip
EDGE = {
    "test_cases": [
        case("EC-01", ["R1", "R2"], "state_transition", "High", "Бронювання слота, який щойно зайняли",
             "Пацієнт А бачить слот 09:00, пацієнт Б щойно його забронював", "Пацієнт А бронює слот 09:00",
             "Запис для пацієнта А не створено"),
        case("EC-02", ["R1"], "error_guessing", "Low", "Перегляд дня в минулому",
             "Сьогодні 15.01.2027", "Відкрити розклад лікаря на 14.01.2027", "Вільних слотів не показано"),
        case("EC-03", ["R2"], "error_guessing", "Medium", "Дві зміни поспіль",
             "Слот 10:00 закрито о 12:00:00 і знову відкрито о 12:00:10", "Оновити розклад о 12:01:10",
             "Слот 10:00 є в переліку"),
    ]
}  # fmt: skip


def verdict(decision: str, missing: list[str] | None = None) -> dict:
    ids = [c["id"] for c in [*DESIGN["test_cases"], *EDGE["test_cases"]]]
    checks = [{"case_id": i, "recount": "перераховано", "problem": "ok", "fix": "-"} for i in ids]
    return {"case_checks": checks, "missing": missing or [], "decision": decision}


APPROVE = verdict("APPROVE")
REVISE = verdict("REVISE", missing=["R2: рівно 60 секунд"])


def team_script(**replies: list) -> dict[str, list]:
    """Сценарій усієї команди; replies замінює відповіді окремих агентів."""
    script = {"analyst": [SPEC], "designer": [DESIGN], "hunter": [EDGE], "lead": [APPROVE], **replies}
    return {
        ANALYST: script["analyst"],
        DESIGNER: script["designer"],
        HUNTER: script["hunter"],
        LEAD: script["lead"],
    }
