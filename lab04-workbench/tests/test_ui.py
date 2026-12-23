"""Тести інтерфейсу Streamlit без браузера."""

from streamlit.testing.v1 import AppTest

from streamlit_app import MAX_TEAM_RUNS, TABS
from tests.fixtures import CITATION, QUESTION, REQUEST

SAVE = "Зберегти в Obsidian"


def start(service=None) -> AppTest:
    at = AppTest.from_file("../streamlit_app.py", default_timeout=60)
    if service:
        at.session_state["service"] = service  # підмінний сервіс замість Gemini
    return at.run()


def button(at: AppTest, label: str):
    return next(b for b in at.button if b.label == label)


def run_team(service, request: str = REQUEST) -> AppTest:
    at = start(service)
    at.text_area[0].input(request)
    return button(at, "Запустити команду").click().run()


def test_three_tabs_and_no_errors(service):
    at = start(service)
    assert not at.exception and [t.label for t in at.tabs] == TABS


def test_chat_keeps_history_and_shows_sources(service):
    at = start(service)
    at.chat_input[0].set_value(QUESTION).run()
    at.chat_input[0].set_value(QUESTION).run()
    assert not at.exception and [m.name for m in at.chat_message] == ["user", "assistant"] * 2
    text = at.chat_message[1].markdown[0].value
    assert f"[{CITATION}](obsidian://open?vault=demo-vault" in text and "Фрагменти, знайдені агентом" in text


def test_team_run_and_human_approval(service):
    at = run_team(service)
    assert not at.exception and len(at.table[0].value) == 7
    assert button(at, SAVE).disabled
    at.text_input[0].input("Іваненко").run()
    assert button(at, SAVE).disabled  # самого імені замало
    at.checkbox[0].check().run()
    button(at, SAVE).click().run()
    assert any("Збережено в базі знань" in s.value for s in at.success)
    assert len(list((service.vault / "Inbox").glob("*.md"))) == 1
    assert SAVE not in [b.label for b in at.button]


def test_priority_filter(service):
    at = run_team(service)
    at.multiselect[0].set_value(["Low"]).run()
    assert list(at.table[0].value["ID"]) == ["EC\u201102"]
    at.multiselect[0].set_value([]).run()
    assert not at.exception and len(at.table) == 0


def test_short_request_shows_reason(service):
    at = run_team(service, "логін")
    assert any("Запит відхилено" in w.value for w in at.warning) and len(at.table) == 0


def test_run_limit_disables_button(service):
    at = start(service)
    at.session_state["team_runs"] = MAX_TEAM_RUNS
    at.run()
    assert button(at, "Запустити команду").disabled


def test_run_from_history_can_be_rated_and_reopened(service):
    run = service.run_team(REQUEST)
    at = start(service)
    at.selectbox[0].set_value(run.run_id).run()
    at.feedback[0].set_value(1).run()
    assert service.history.get(run.run_id)["rating"] == 1
    button(at, "Відкрити набір для експорту і збереження").click().run()
    assert not at.exception and len(at.table[0].value) == 7


def test_api_failure_is_reported_without_details(make_service):
    at = run_team(make_service(script={"nobody": [{}]}))
    assert not at.exception and "Запуск не вдався" in at.error[0].value
    assert "no scripted reply" not in at.error[0].value


def test_missing_configuration_is_reported():
    at = start()
    assert not at.exception and "Не вдалося запустити сервіс" in at.error[0].value
