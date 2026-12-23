"""Компонент прийняття рішень: LLM як політика policy(state) -> action."""

import json
import os

from dotenv import load_dotenv
from google import genai
from google.genai import types

from .errors import DecisionError

load_dotenv()

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

AGENT_INSTRUCTION = """
You are the decision component of a small educational AI agent about the
SOLID principles of object-oriented design. You do not chat.
On every call you choose exactly one action.

Available actions:
1. lookup_principle
   Use it when verified information about a SOLID principle is needed.
   Arguments: {"name": string}   one of "srp", "ocp", "lsp", "isp", "dip"
2. get_violation_example
   Use it when the goal asks for an example of violating a principle.
   Arguments: {"name": string}   one of "srp", "ocp", "lsp", "isp", "dip"
3. finish
   Use it when the verified observations are enough to reach the goal,
   or when the environment reported that the information does not exist.
   Arguments: {"answer": string}   final answer in Ukrainian

Return valid JSON only:
{"action": "lookup_principle | get_violation_example | finish",
 "arguments": {...},
 "decision_summary": "one short sentence: why this action"}

Rules:
- Use only facts from VERIFIED OBSERVATIONS in the final answer.
- If an observation starts with NOT_FOUND, say the information is missing; do not invent it.
- If an observation starts with ERROR, fix your previous decision.
- Do not repeat a lookup that is already present in the observations.
- For a general question that needs no specific principle data, finish at once.
- decision_summary is one sentence; do not reveal hidden chain-of-thought.
"""

AVAILABLE_ACTIONS = "lookup_principle, get_violation_example, finish"

_client: genai.Client | None = None


def get_client() -> genai.Client:
    """Лінива ініціалізація: тести без мережі імпортують модуль без ключа."""
    global _client
    if _client is None:
        _client = genai.Client()  # читає GEMINI_API_KEY з оточення
    return _client


def build_observation(goal: str, observations: list[str], step: int, max_steps: int) -> str:
    """OBSERVE: формує те, що бачить модель на поточному кроці."""
    known = "\n".join(f"- {item}" for item in observations) or "None yet."
    return (
        f"GOAL:\n{goal}\n\n"
        f"CURRENT STEP: {step} of {max_steps}\n\n"
        f"VERIFIED OBSERVATIONS:\n{known}\n\n"
        f"AVAILABLE ACTIONS: {AVAILABLE_ACTIONS}\n"
        "Choose the next action."
    )


def parse_decision(text: str | None) -> dict:
    """Перетворює текст відповіді моделі на словник або піднімає DecisionError."""
    try:
        decision = json.loads(text)
    except (json.JSONDecodeError, TypeError) as exc:
        raise DecisionError(f"invalid JSON from model: {exc}") from exc
    if not isinstance(decision, dict):
        raise DecisionError("decision must be a JSON object")
    return decision


def get_decision(goal: str, observations: list[str], step: int, max_steps: int) -> dict:
    """REASON: один виклик LLM повертає одне структуроване рішення."""
    prompt = build_observation(goal, observations, step, max_steps)
    response = get_client().models.generate_content(
        model=MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=AGENT_INSTRUCTION,
            response_mime_type="application/json",
        ),
    )
    return parse_decision(response.text)
