"""Середовище агента: перевірені відомості про принципи SOLID (варіант 2).

Детермінований код без LLM. Джерела фактів:
[1] R. C. Martin. Agile Software Development: Principles, Patterns, and
    Practices. Prentice Hall, 2002 (розділи 8-12: SRP, OCP, LSP, DIP, ISP).
[2] R. C. Martin. Clean Architecture. Prentice Hall, 2017 (розділ 7:
    формулювання SRP через «актора», приклад Employee).
[3] B. Meyer. Object-Oriented Software Construction. Prentice Hall, 1988
    (першоджерело принципу відкритості/закритості).
[4] B. Liskov, J. Wing. A Behavioral Notion of Subtyping. ACM TOPLAS 16(6),
    1994 (формальне визначення LSP).
[5] R. C. Martin. The Dependency Inversion Principle. C++ Report, 1996.
"""

PRINCIPLES: dict[str, str] = {
    "srp": (
        "Single Responsibility Principle (принцип єдиної відповідальності): "
        "клас повинен мати лише одну причину для змін [1]. У книзі Clean "
        "Architecture Р. Мартін уточнює: модуль має відповідати перед одним "
        "і тільки одним актором, тобто групою користувачів, що вимагають змін [2]."
    ),
    "ocp": (
        "Open/Closed Principle (принцип відкритості/закритості): програмні "
        "сутності мають бути відкритими для розширення, але закритими для "
        "модифікації. Сформульований Б. Мейєром у 1988 році [3]; Р. Мартін "
        "реалізує його через абстракції та поліморфізм, щоб нова поведінка "
        "додавалася новим кодом без зміни наявного [1]."
    ),
    "lsp": (
        "Liskov Substitution Principle (принцип підстановки Лісков): об'єкти "
        "підтипу мають заміняти об'єкти базового типу без порушення "
        "коректності програми [1]. За Лісков і Вінг (1994), підтип не може "
        "посилювати передумови, послаблювати постумови і має зберігати "
        "інваріанти базового типу [4]."
    ),
    "isp": (
        "Interface Segregation Principle (принцип розділення інтерфейсу): "
        "клієнти не повинні залежати від методів, якими вони не користуються. "
        "«Товсті» інтерфейси розділяють на кілька вузьких, кожен для своєї "
        "групи клієнтів [1]."
    ),
    "dip": (
        "Dependency Inversion Principle (принцип інверсії залежностей): модулі "
        "верхнього рівня не повинні залежати від модулів нижнього рівня - обидва "
        "мають залежати від абстракцій; абстракції не повинні залежати від "
        "деталей, деталі мають залежати від абстракцій [5], [1]."
    ),
}

# Друга дія (просунуте завдання 17): канонічні приклади порушень з книг Р. Мартіна.
VIOLATIONS: dict[str, str] = {
    "srp": (
        "Клас Employee має методи calculatePay() (потрібен бухгалтерії), "
        "reportHours() (потрібен відділу кадрів) і save() (потрібен "
        "адміністраторам БД): три актори - три причини для змін [2]. "
        "Виправлення: винести кожну відповідальність в окремий клас."
    ),
    "ocp": (
        "Функція DrawAllShapes перебирає фігури через switch за типом "
        "(Circle, Square); додавання нового типу фігури вимагає змінювати цю "
        "функцію [1]. Виправлення: абстрактний клас Shape з методом Draw() і "
        "поліморфний виклик."
    ),
    "lsp": (
        "Клас Square успадковує Rectangle; SetWidth() у квадраті змінює і "
        "висоту, тому код, що очікує Rectangle (після SetWidth(5) і "
        "SetHeight(4) площа 20), отримує інший результат [1]. Виправлення: "
        "не будувати ієрархію Square-Rectangle на успадкуванні."
    ),
    "isp": (
        "Клас Door успадковує TimerClient, щоб таймер міг викликати TimeOut(), "
        "тому цей метод отримують усі двері, а не лише TimedDoor [1]. "
        "Виправлення: Door не залежить від TimerClient, а TimedDoor реалізує "
        "обидва інтерфейси окремо або використовує адаптер."
    ),
    "dip": (
        "Клас Button напряму викликає методи класу Lamp, тому кнопку не "
        "можна використати для іншого пристрою, наприклад двигуна [5]. "
        "Виправлення: Button залежить від абстракції ButtonClient, яку "
        "реалізує Lamp."
    ),
}

ALIASES: dict[str, str] = {
    "single-responsibility": "srp",
    "single-responsibility-principle": "srp",
    "open-closed": "ocp",
    "open-closed-principle": "ocp",
    "open/closed": "ocp",
    "liskov": "lsp",
    "liskov-substitution": "lsp",
    "liskov-substitution-principle": "lsp",
    "interface-segregation": "isp",
    "interface-segregation-principle": "isp",
    "dependency-inversion": "dip",
    "dependency-inversion-principle": "dip",
}

NOT_FOUND = "NOT_FOUND"


def normalize_name(name: str) -> str:
    """Зводить ' S.R.P ', 'Open Closed', 'liskov_substitution' до ключа ('srp', 'ocp', 'lsp')."""
    key = name.strip().lower().replace(".", "").replace("_", "-").replace(" ", "-")
    return ALIASES.get(key, key)


def lookup_principle(name: str) -> str:
    """Return verified information about one SOLID principle.

    Use it when the user asks about a specific SOLID principle:
    srp, ocp, lsp, isp or dip (full names such as "open-closed" also work).
    Call it once per principle.

    Args:
        name: identifier of the principle, for example "srp" or "dip".

    Returns:
        "<id>: <description>" or a line starting with NOT_FOUND.
    """
    key = normalize_name(name)
    if key not in PRINCIPLES:
        return f"{NOT_FOUND}: no verified information about '{name}'."
    return f"{key}: {PRINCIPLES[key]}"


def get_violation_example(name: str) -> str:
    """Return a verified textbook example of code that violates one SOLID principle.

    Use it when the user asks for an example of a violation, a code smell or
    how breaking a principle looks in practice. Accepts the same identifiers
    as lookup_principle: srp, ocp, lsp, isp, dip.

    Args:
        name: identifier of the principle, for example "lsp".

    Returns:
        "<id> violation: <example and fix>" or a line starting with NOT_FOUND.
    """
    key = normalize_name(name)
    if key not in VIOLATIONS:
        return f"{NOT_FOUND}: no verified violation example for '{name}'."
    return f"{key} violation: {VIOLATIONS[key]}"


def list_principles() -> str:
    """Return identifiers of all principles known to the environment."""
    return ", ".join(sorted(PRINCIPLES))
