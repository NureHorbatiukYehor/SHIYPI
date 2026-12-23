"""Робоче місце тестувальника: база знань і команда агентів для етапу тестування.

Запуск: uv run streamlit run streamlit_app.py
"""

import pandas as pd
import streamlit as st

from workbench.exporters import PRIORITIES, filter_cases, slugify
from workbench.service import Answer, TeamRun, WorkbenchService, build_service

MAX_TEAM_RUNS = 10  # захист квоти: запусків команди за сесію
MAX_REQUEST_CHARS = 2000
TABS = ["Питання до бази знань", "Команда агентів", "Історія і метрики"]
PRIORITY_LABELS = {"High": "Високий", "Medium": "Середній", "Low": "Низький"}
STOP_LABELS = {
    "approved": "схвалено рецензентом",
    "max_rounds": "вичерпано раунди, лишилися зауваження",
    "rejected": "запит відхилено",
}
NODE_LABELS = {
    "intake": "Перевірка запиту",
    "retrieve_context": "Пошук рішень команди в базі знань",
    "requirement_analyst": "Аналітик розділив вимогу на правила",
    "spec_check": "Перевірка правил",
    "test_designer": "Тест-дизайнер написав систематичні тест-кейси",
    "edge_case_hunter": "Шукач крайніх випадків написав нетипові тест-кейси",
    "design_check": "Перевірка формату тест-дизайнера",
    "edge_check": "Перевірка формату шукача крайніх випадків",
    "merge_suite": "Об'єднання наборів і підрахунок покриття",
    "qa_lead": "Рецензент перевірив кожен тест-кейс",
    "gate": "Рішення",
    "publish": "Формування звіту",
    "reject": "Запит відхилено",
}
HISTORY_LABELS = {
    "id": None,
    "kind": "Тип",
    "created": "Час",
    "input": st.column_config.TextColumn("Запит", width="medium"),
    "model": "Модель",
    "llm_calls": "Виклики",
    "tokens": "Токени",
    "seconds": "Секунди",
    "stop_reason": "Результат",
    "rating": "Оцінка",
    "saved_path": "Нотатка",
}
ROUTE_LABELS = {"ok": "прийнято", "fix": "на виправлення", "revise": "на доопрацювання", "publish": "готово"}


@st.cache_resource(show_spinner="Підключаю базу знань…")
def cached_service() -> WorkbenchService:
    return build_service()


def get_service() -> WorkbenchService | None:
    if "service" in st.session_state:  # тести і демонстраційний режим підставляють свій сервіс
        return st.session_state["service"]
    try:
        return cached_service()
    except Exception as exc:  # немає ключа, індексу чи сховища
        st.error(f"Не вдалося запустити сервіс: {exc}")
        st.info(
            "Перевірте у файлі .env змінні GEMINI_API_KEY, OBSIDIAN_VAULT і CHROMA_PATH. "
            "Індекс будує команда uv run python -m kb.indexer."
        )
        return None


def show_failure(exc: Exception) -> None:
    """Текст винятку не показуємо: у ньому можуть бути деталі запиту до API."""
    st.error(
        f"Запуск не вдався: {type(exc).__name__}. Найчастіше причиною є ліміт або перевантаження "
        "Gemini API. Зачекайте хвилину і повторіть."
    )


def rating_widget(service: WorkbenchService, run_id: str, place: str) -> None:
    row = service.history.get(run_id)
    st.caption("Чи корисний результат?")
    rating = st.feedback("thumbs", key=f"rate_{place}_{run_id}", default=row["rating"])
    if rating is not None and rating != row["rating"]:
        service.rate(run_id, positive=bool(rating))


# --- база знань ---


def answer_markdown(service: WorkbenchService, answer: Answer) -> str:
    text = service.link_citations(answer.text, answer.sources)
    if answer.sources:
        links = "\n".join(f"- [{s['label']}]({s['url']})" for s in answer.sources)
        text += f"\n\n**Фрагменти, знайдені агентом:**\n{links}"
    if answer.invalid_citations:
        text += "\n\n:material/warning: Посилання без підтвердження: " + ", ".join(answer.invalid_citations)
    return text


def ask_tab(service: WorkbenchService) -> None:
    state = st.session_state
    if not state.messages:
        st.caption(
            "Запитайте про рішення команди, з яких беруть очікувані результати тестів. "
            "Посилання у відповіді відкривають нотатку в Obsidian."
        )
    for message in state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if message.get("run_id"):
                rating_widget(service, message["run_id"], "chat")
    question = st.chat_input("Наприклад: скільки живе запис у кеші розкладу?", max_chars=500)
    if not question or not question.strip():
        return
    with st.status("Агент шукає в базі знань…") as status:

        def log(event: dict) -> None:
            if event["tools"]:
                status.write("Виклик інструмента: " + ", ".join(event["tools"]))

        try:
            answer = service.ask(question.strip(), on_event=log)
        except Exception as exc:
            status.update(label="Помилка", state="error")
            show_failure(exc)
            return
    state.messages.append({"role": "user", "content": question})
    state.messages.append(
        {"role": "assistant", "content": answer_markdown(service, answer), "run_id": answer.run_id}
    )
    st.rerun()


# --- команда агентів ---


def run_form(service: WorkbenchService) -> None:
    state = st.session_state
    with st.form("team_form"):
        request = st.text_area(
            "Вимога, яку треба протестувати",
            height=110,
            max_chars=MAX_REQUEST_CHARS,
            placeholder="Пацієнт може скасувати запис до лікаря не пізніше ніж за 24 години до прийому.",
        )
        submitted = st.form_submit_button(
            "Запустити команду", type="primary", disabled=state.team_runs >= MAX_TEAM_RUNS
        )
    if state.team_runs >= MAX_TEAM_RUNS:
        st.warning(f"Досягнуто ліміту: {MAX_TEAM_RUNS} запусків за сесію.")
    if not submitted or state.team_runs >= MAX_TEAM_RUNS:
        return
    if not request.strip():
        st.warning("Введіть текст вимоги.")
        return
    state.team_runs += 1
    state.run_id = None
    with st.status("Команда працює, зазвичай це триває одну-дві хвилини…", expanded=True) as status:

        def show(event: dict) -> None:
            label = NODE_LABELS.get(event["node"])
            if label:
                route = ROUTE_LABELS.get(event["route"], "")
                status.write(f"{event['t']:.0f} с. {label}" + (f": {route}" if route else ""))

        try:
            run = service.run_team(request.strip(), on_event=show)
        except Exception as exc:
            status.update(label="Помилка", state="error")
            show_failure(exc)
            return
        state.run_id = run.run_id
        status.update(label="Команда завершила роботу", state="complete", expanded=False)


def cases_block(run: TeamRun) -> None:
    st.subheader("Тест-кейси")
    chosen = st.multiselect(
        "Пріоритет",
        PRIORITIES,
        default=PRIORITIES,
        format_func=PRIORITY_LABELS.get,
        key=f"priorities_{run.run_id}",
    )
    cases = filter_cases(run.cases, chosen)
    st.caption(f"Показано {len(cases)} з {len(run.cases)}. У файл CSV потрапляють лише показані тест-кейси.")
    if cases:
        frame = pd.DataFrame(
            {
                "ID": [c["id"].replace("-", "\u2011") for c in cases],  # нерозривний дефіс
                "Пріоритет": [PRIORITY_LABELS[c["priority"]] for c in cases],
                "Правила": [", ".join(c["rule_ids"]) for c in cases],
                "Що перевіряємо": [c["title"] for c in cases],
                "Передумови": [c["preconditions"] for c in cases],
                "Вхід": [c["input"] for c in cases],
                "Очікуваний результат": [c["expected"] for c in cases],
            }
        )
        st.table(frame, hide_index=True)
    left, right = st.columns(2)
    name = slugify(run.feature)
    left.download_button(
        "Завантажити CSV для TestRail",
        run.csv(chosen),
        file_name=f"{name}.csv",
        mime="text/csv",
        disabled=not cases,
        on_click="ignore",
    )
    right.download_button(
        "Завантажити звіт .md",
        run.report,
        file_name=f"{name}.md",
        mime="text/markdown",
        on_click="ignore",
    )


def approval_block(service: WorkbenchService, run: TeamRun) -> None:
    st.subheader("Перевірка людиною")
    if run.saved_path:
        st.success(f"Збережено в базі знань: {run.saved_path}. Щоб пошук її знайшов, оновіть індекс.")
        return
    reviewer = st.text_input("Ваше ім'я", key=f"reviewer_{run.run_id}")
    confirmed = st.checkbox(
        "Я перевірив або перевірила вхідні дані та очікувані результати", key=f"confirmed_{run.run_id}"
    )
    ready = confirmed and bool(reviewer.strip())
    if not ready:
        st.caption("Щоб зберегти набір, введіть ім'я і підтвердьте перевірку.")
    if st.button("Зберегти в Obsidian", disabled=not ready):
        try:
            service.save_suite(run.run_id, reviewer, confirmed)
        except (ValueError, OSError) as exc:
            st.error(f"Не збережено: {exc}")
            return
        st.rerun()


def team_tab(service: WorkbenchService) -> None:
    run_form(service)
    run_id = st.session_state.get("run_id")
    if not run_id:
        return
    run = service.load_team_run(run_id)
    if not run.cases:
        st.warning(run.report)
        return
    st.header(run.feature)
    st.caption(f"Вимога: {run.request}")
    cols = st.columns(4)
    cols[0].metric("Раундів рецензування", run.state.get("round") or 0)
    cols[1].metric("Викликів моделі", run.llm_calls)
    cols[2].metric("Токенів", run.tokens)
    cols[3].metric("Час, с", round(run.seconds, 1))
    st.markdown(f"**Результат:** {STOP_LABELS.get(run.stop_reason, run.stop_reason)}")
    st.markdown(service.link_citations(run.spec_text.replace("## ", "#### "), run.sources))
    if run.invalid_citations:
        st.warning("Посилання без підтвердження: " + ", ".join(run.invalid_citations))
    cases_block(run)
    with st.expander("Рішення рецензента"):
        st.markdown(run.decision_text.replace("## Рішення", ""))
    approval_block(service, run)
    rating_widget(service, run.run_id, "team")


# --- історія ---


def history_tab(service: WorkbenchService) -> None:
    for kind, title in (("team", "Команда агентів"), ("ask", "Питання до бази знань")):
        summary = service.history.summary(kind)
        st.markdown(f"**{title}**")
        cols = st.columns(6)  # однакова сітка для обох типів запусків
        cols[0].metric("Запусків", summary["runs"])
        cols[1].metric("Помилок", summary["errors"])
        cols[2].metric("Викликів моделі", round(summary["avg_calls"] or 0, 1), help="Середнє за запуск")
        cols[3].metric("Час, с", round(summary["avg_seconds"] or 0, 1), help="Середнє за запуск")
        share = summary["positive_share"]
        cols[4].metric(
            "Корисних", "-" if share is None else f"{share:.0%}", help=f"Оцінено: {summary['rated']}"
        )
        if kind == "team":
            cols[5].metric("Збережено", summary["saved"])
    rows = service.history.list()
    if not rows:
        st.caption("Запусків ще немає.")
        return
    frame = pd.DataFrame(rows)
    st.dataframe(frame, hide_index=True, column_config=HISTORY_LABELS)
    st.download_button(
        "Експорт CSV", frame.to_csv(index=False), file_name="runs.csv", mime="text/csv", on_click="ignore"
    )
    st.subheader("Відкрити запуск")
    names = {r["id"]: f"{r['created'].replace('T', ' ')}  {r['input'][:80]}" for r in rows}
    run_id = st.selectbox(
        "Запуск", list(names), format_func=names.get, index=None, placeholder="Виберіть запуск"
    )
    if not run_id:
        return
    row = service.history.get(run_id)
    if row["stop_reason"] == "error":
        st.warning(f"Запуск завершився помилкою {row['details'].get('error', '')}.")
        return
    if row["kind"] == "team":

        def reopen() -> None:
            st.session_state.run_id = run_id
            st.toast("Набір відкрито у вкладці «Команда агентів».")

        st.button("Відкрити набір для експорту і збереження", on_click=reopen)
    st.markdown(row["output"])
    rating_widget(service, run_id, "history")


def main(demo: bool = False) -> None:
    st.set_page_config(
        page_title="Робоче місце тестувальника", page_icon=":material/fact_check:", layout="wide"
    )
    service = get_service()
    if service is None:
        st.stop()
    state = st.session_state
    state.setdefault("messages", [])
    state.setdefault("team_runs", 0)
    if demo:
        st.info("Демонстраційний режим: відповіді заготовлено заздалегідь, модель не викликається.")
    ask, team, history = st.tabs(TABS)
    with ask:
        ask_tab(service)
    with team:
        team_tab(service)
    with history:
        history_tab(service)
    # Бічну панель малюємо останньою, щоб лічильник уже враховував поточний запуск
    with st.sidebar:
        st.header("Робоче місце тестувальника")
        st.caption("Етап життєвого циклу: тестування")
        st.metric("Запусків команди за сесію", f"{state.team_runs} з {MAX_TEAM_RUNS}")
        st.caption(f"Сховище Obsidian: {service.vault_name or 'не налаштовано'}")


if __name__ == "__main__":
    main()
