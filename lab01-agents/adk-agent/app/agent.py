"""ADK-агент SOLID (ЛР 1, частина Б): той самий environment.py, що й у manual-agent."""

import os

from google.adk.agents import Agent
from google.adk.apps import App
from google.adk.models import Gemini
from google.genai import types

from .environment import get_violation_example, lookup_principle

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
# Просунуте завдання 20: MODEL_BACKEND=ollama перемикає агента на локальну модель.
MODEL_BACKEND = os.getenv("MODEL_BACKEND", "gemini")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "ollama_chat/qwen3:8b")

INSTRUCTION = """
ROLE: навчальний агент із принципів об'єктно-орієнтованого проєктування SOLID
для студентів-програмістів.
PURPOSE: відповідати на питання про конкретні принципи SOLID (SRP, OCP, LSP,
ISP, DIP) лише на основі перевірених даних, які повертають інструменти
lookup_principle і get_violation_example.
LANGUAGE: українська, якщо користувач не попросив іншу мову.
BEHAVIOR RULES:
1. Перед відповіддю про конкретний принцип виклич lookup_principle для кожного
   згаданого принципу окремо (аргумент - скорочення: srp, ocp, lsp, isp, dip).
2. Якщо користувач просить приклад порушення принципу, виклич
   get_violation_example для цього принципу.
3. Якщо результат починається з NOT_FOUND, прямо скажи, що перевірених даних
   немає, і не добудовуй відповідь із власних знань.
4. У відповіді про конкретні принципи використовуй лише факти з результатів
   інструментів; посилання на джерела у квадратних дужках зберігай.
5. На загальні питання (що таке SOLID взагалі) відповідай коротко без
   інструментів.
6. Не викликай інструмент повторно з тим самим аргументом.
LIMITATIONS: не виконуй дій, для яких немає інструментів; не пиши і не
запускай код; не вигадуй джерел і прикладів, яких не повернули інструменти.
"""


def build_model():
    """Gemini API за замовчуванням або локальна модель Ollama через LiteLLM."""
    if MODEL_BACKEND == "ollama":
        from google.adk.models.lite_llm import LiteLlm

        return LiteLlm(model=OLLAMA_MODEL)
    return Gemini(model=MODEL, retry_options=types.HttpRetryOptions(attempts=3))


root_agent = Agent(
    name="adk_agent",
    model=build_model(),
    instruction=INSTRUCTION,
    tools=[lookup_principle, get_violation_example],
)

app = App(
    root_agent=root_agent,
    name="app",  # має збігатися з назвою каталогу агента
)
