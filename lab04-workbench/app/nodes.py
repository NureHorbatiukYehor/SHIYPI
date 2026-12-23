"""Детерміновані вузли графа: перевірки, злиття і маршрутизація без LLM."""

import re

from google.adk import Context, Event

MAX_ROUNDS = 3  # скільки наборів тест-кейсів може переглянути qa_lead
MAX_FORMAT_ATTEMPTS = 2  # скільки разів автор здає результат за один раунд
MIN_REQUEST_CHARS = 20
MAX_REQUEST_CHARS = 2000
MAX_RULES = 8
DESIGN_SIZE = (4, 10)
EDGE_SIZE = (3, 6)
PLACEHOLDERS = {"", "-", "n/a", "none", "tbd", "todo", "...", "?"}


def as_text(node_input) -> str:
    """Перше повідомлення графа надходить як types.Content, а не рядок."""
    if hasattr(node_input, "parts"):
        return "".join(p.text or "" for p in node_input.parts or [])
    return str(node_input or "")


# --- чисті функції перевірки: їх викликають вузли, експеримент і модульні тести ---


def spec_issues(spec: dict) -> list[str]:
    """Правила існують, пронумеровані підряд і мають текст."""
    rules = spec.get("rules") or []
    issues = []
    if not 1 <= len(rules) <= MAX_RULES:
        issues.append(f"Потрібно від 1 до {MAX_RULES} правил, отримано {len(rules)}.")
    expected = [f"R{i}" for i in range(1, len(rules) + 1)]
    actual = [r.get("id", "") for r in rules]
    if actual != expected:
        issues.append(f"Ідентифікатори правил мають бути {expected}, отримано {actual}.")
    issues += [f"Правило {r.get('id')} не має тексту." for r in rules if not r.get("text", "").strip()]
    return issues


def suite_issues(cases: list[dict], prefix: str, size: tuple[int, int], rule_ids: set[str]) -> list[str]:
    """Обов'язкова перевірка варіанта: вхід, очікуваний результат, унікальні ідентифікатори."""
    issues = []
    low, high = size
    if not low <= len(cases) <= high:
        issues.append(f"Потрібно від {low} до {high} тест-кейсів, отримано {len(cases)}.")
    seen = set()
    for number, case in enumerate(cases, 1):
        case_id = str(case.get("id", "")).strip()
        label = case_id or f"№{number}"
        if not re.fullmatch(rf"{prefix}-\d{{2}}", case_id):
            issues.append(f"{label}: ідентифікатор має вигляд {prefix}-01.")
        if case_id in seen:
            issues.append(f"{label}: ідентифікатор повторюється.")
        seen.add(case_id)
        for field, name in (("input", "вхідних даних"), ("expected", "очікуваного результату")):
            if str(case.get(field, "")).strip().lower() in PLACEHOLDERS:
                issues.append(f"{label}: немає {name}.")
        refs = case.get("rule_ids") or []
        if not refs:
            issues.append(f"{label}: не вказано жодного правила.")
        unknown = [r for r in refs if r not in rule_ids]
        if unknown:
            issues.append(f"{label}: правил {', '.join(unknown)} немає у специфікації.")
    return issues


def coverage_of(spec: dict, cases: list[dict]) -> dict:
    """Покриття правил і повтори входу, порахування яких не варто довіряти моделі."""
    rules = [r["id"] for r in spec.get("rules") or []]
    by_rule = {r: [c["id"] for c in cases if r in (c.get("rule_ids") or [])] for r in rules}
    first: dict[tuple, str] = {}  # регістр зберігаємо: Abcdefg1 і abcdefg1 є різними паролями
    duplicates = []
    for case in cases:
        key = tuple(" ".join(str(case.get(f, "")).split()) for f in ("preconditions", "input"))
        if key in first:
            duplicates.append([first[key], case["id"]])
        else:
            first[key] = case["id"]
    return {
        "by_rule": by_rule,
        "uncovered_rules": [r for r, ids in by_rule.items() if not ids],
        "duplicates": duplicates,
    }


# --- вузли графа ---


def intake(ctx: Context, node_input) -> Event:
    """Перевіряє вимогу користувача і готує стан."""
    text = as_text(node_input).strip()
    ctx.state["round"] = 1
    ctx.state["spec_attempts"] = 0
    ctx.state["design_attempts"] = 0
    ctx.state["edge_attempts"] = 0
    ctx.state["spec_feedback"] = ""
    ctx.state["designer_feedback"] = ""
    ctx.state["hunter_feedback"] = ""
    ctx.state["history"] = []
    if len(text) < MIN_REQUEST_CHARS:
        return Event(route="reject", output="Опишіть вимогу щонайменше одним реченням.")
    if len(text) > MAX_REQUEST_CHARS:
        return Event(route="reject", output=f"Вимога довша за {MAX_REQUEST_CHARS} символів; скоротіть її.")
    ctx.state["request"] = text
    return Event(route="ok", output=text)


def spec_check(ctx: Context, node_input) -> Event:
    """Без пронумерованих правил решта команди не має на що посилатися."""
    ctx.state["spec_attempts"] = attempts = ctx.state["spec_attempts"] + 1
    spec = node_input or {}
    issues = spec_issues(spec)
    if not issues:
        return Event(route="ok", output=spec)
    if attempts < MAX_FORMAT_ATTEMPTS:
        ctx.state["spec_feedback"] = " ".join(issues)
        return Event(route="fix", output=issues)
    return Event(route="reject", output="Не вдалося виділити правила з вимоги. " + " ".join(issues))


def _check_suite(
    ctx: Context, suite: dict, prefix: str, size: tuple[int, int], keys: tuple[str, str, str]
) -> Event:
    attempts_key, feedback_key, issues_key = keys
    ctx.state[attempts_key] = attempts = ctx.state[attempts_key] + 1
    rule_ids = {r["id"] for r in ctx.state["spec"]["rules"]}
    issues = suite_issues(suite.get("test_cases") or [], prefix, size, rule_ids)
    ctx.state[issues_key] = issues
    if issues and attempts < MAX_FORMAT_ATTEMPTS:
        ctx.state[feedback_key] = "Виправ формат: " + " ".join(issues)
        return Event(route="fix", output=issues)
    return Event(route="ok", output=suite)  # на останній спробі порушення лише фіксуємо


def design_check(ctx: Context, node_input) -> Event:
    """Повертає невалідний набір test_designer, не чіпаючи сусідню гілку."""
    keys = ("design_attempts", "designer_feedback", "design_issues")
    return _check_suite(ctx, node_input or {}, "TC", DESIGN_SIZE, keys)


def edge_check(ctx: Context, node_input) -> Event:
    """Те саме для edge_case_hunter."""
    keys = ("edge_attempts", "hunter_feedback", "edge_issues")
    return _check_suite(ctx, node_input or {}, "EC", EDGE_SIZE, keys)


def merge_suite(ctx: Context, node_input) -> Event:
    """Об'єднує набори двох авторів і рахує покриття правил."""
    cases = [
        *(ctx.state["test_design"].get("test_cases") or []),
        *(ctx.state["edge_cases"].get("test_cases") or []),
    ]
    coverage = coverage_of(ctx.state["spec"], cases)
    ctx.state["suite"] = cases
    ctx.state["coverage"] = coverage
    return Event(output=coverage)


def split_comments(verdict: dict) -> tuple[list[str], list[str]]:
    """Розподіляє зауваження між авторами за префіксом тест-кейса."""
    designer, hunter = [], []
    for check in verdict.get("case_checks") or []:
        if check["problem"] != "ok":
            target = hunter if check["case_id"].startswith("EC") else designer
            target.append(f"{check['case_id']}, {check['problem']}: {check['recount']}. {check['fix']}")
    designer += [f"Додай тест-кейс: {m}" for m in verdict.get("missing") or []]
    return designer, hunter


def gate(ctx: Context, node_input) -> Event:
    """Рішення qa_lead, факти коду і ліміт раундів визначають маршрут."""
    verdict = node_input or {}
    coverage = ctx.state["coverage"]
    current = ctx.state["round"]
    designer, hunter = split_comments(verdict)
    checked = {c["case_id"] for c in verdict.get("case_checks") or []}
    unchecked = [c["id"] for c in ctx.state["suite"] if c["id"] not in checked]
    # APPROVE не приймаємо, якщо він суперечить зауваженням самого рецензента або фактам коду
    approved = verdict.get("decision") == "APPROVE" and not designer and not hunter
    clean = not coverage["uncovered_rules"] and not coverage["duplicates"]
    ctx.state["history"] = [
        *ctx.state["history"],
        {
            "round": current,
            "decision": verdict.get("decision"),
            "cases": len(ctx.state["suite"]),
            "uncovered_rules": coverage["uncovered_rules"],
            "duplicates": coverage["duplicates"],
            "unchecked": unchecked,
            "designer_comments": designer,
            "hunter_comments": hunter,
        },
    ]
    if approved and clean:
        ctx.state["stop_reason"] = "approved"
        return Event(route="publish", output=verdict)
    if current >= MAX_ROUNDS:
        ctx.state["stop_reason"] = "max_rounds"
        return Event(route="publish", output=verdict)

    if coverage["uncovered_rules"]:
        designer.append("Додай тест-кейси для правил " + ", ".join(coverage["uncovered_rules"]) + ".")
    for pair in coverage["duplicates"]:
        target = hunter if pair[1].startswith("EC") else designer
        target.append(f"{pair[1]} дублює {pair[0]}, заміни його.")
    nothing = "Зауважень немає, поверни попередню версію без змін."
    ctx.state["designer_feedback"] = "; ".join(designer) or nothing
    ctx.state["hunter_feedback"] = "; ".join(hunter) or nothing
    ctx.state["round"] = current + 1
    ctx.state["design_attempts"] = 0
    ctx.state["edge_attempts"] = 0
    return Event(route="revise", output=verdict)


def _cell(value) -> str:
    return " ".join(str(value).split()).replace("|", "\\|")


def render_spec(state: dict) -> str:
    """Правила, припущення і класи еквівалентності."""
    spec = state.get("spec") or {}
    classes = (state.get("test_design") or {}).get("equivalence_classes") or []
    lines = ["## Правила"]
    for rule in spec.get("rules") or []:
        limits = f" Межі: {', '.join(rule['limits'])}." if rule.get("limits") else ""
        lines.append(f"- **{rule['id']}** {rule['text']}{limits}")
    lines += ["", "## Припущення", *[f"- {a}" for a in spec.get("assumptions") or ["немає"]]]
    lines += ["", "## Класи еквівалентності"]
    lines += [
        f"- {c['rule_id']}, {'валідний' if c['valid'] else 'невалідний'}: {c['description']}" for c in classes
    ]
    return "\n".join(lines)


def render_cases(cases: list[dict]) -> str:
    """Таблиця тест-кейсів у Markdown."""
    lines = [
        "## Тест-кейси",
        "| ID | Пріоритет | Правила | Техніка | Що перевіряємо | Передумови | Вхід | Очікуваний результат |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for case in cases:
        cells = [case["id"], case["priority"], ", ".join(case["rule_ids"]), case["technique"], case["title"]]
        cells += [case["preconditions"], case["input"], case["expected"]]
        lines.append("| " + " | ".join(_cell(c) for c in cells) + " |")
    return "\n".join(lines)


def render_decision(state: dict) -> str:
    """Вердикт рецензента і невиконані зауваження."""
    coverage = state.get("coverage") or {}
    verdict = state.get("verdict") or {}
    uncovered = coverage.get("uncovered_rules") or []
    lines = [
        "## Рішення",
        f"- Вердикт qa_lead: {verdict.get('decision', 'немає')}",
        f"- Раундів рецензування: {state.get('round', 1)}",
        f"- Причина зупинки: {state.get('stop_reason', 'невідома')}",
        f"- Правила без тест-кейсів: {', '.join(uncovered) or 'немає'}",
    ]
    if state.get("stop_reason") == "max_rounds":
        left = [c for part in split_comments(verdict) for c in part]
        lines += ["", "Невиконані зауваження:", *[f"- {c}" for c in left]]
    problems = [*(state.get("design_issues") or []), *(state.get("edge_issues") or [])]
    if problems:
        lines += ["", "Порушення формату:", *[f"- {p}" for p in problems]]
    return "\n".join(lines)


def render_report(state: dict) -> str:
    """Збирає підсумковий Markdown зі стану сесії."""
    title = f"# Тест-кейси: {(state.get('spec') or {}).get('feature', 'без назви')}"
    parts = [title, render_spec(state), render_cases(state.get("suite") or []), render_decision(state)]
    return "\n\n".join(parts)


def publish(ctx: Context, node_input) -> Event:
    """Звіт формує код зі стану, тому модель не може змінити перевірені дані."""
    report = render_report(ctx.state.to_dict())
    ctx.state["report"] = report
    return Event(message=report, output=report)


def reject(ctx: Context, node_input) -> Event:
    ctx.state["stop_reason"] = "rejected"
    return Event(message=f"Запит відхилено: {node_input}", output=None)
