"""Підмінні моделі: відповідають за сценарієм, без мережі і ключа."""

import asyncio
import copy
import json
from collections.abc import AsyncGenerator

from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types


def _reply(*parts: types.Part) -> LlmResponse:
    return LlmResponse(content=types.Content(role="model", parts=list(parts)))


class ScriptedLlm(BaseLlm):
    """script: {фрагмент системної інструкції: [відповідь1, відповідь2, ...]}.

    Агента впізнаємо за його інструкцією, тому порядок паралельних
    викликів не впливає на результат. Остання відповідь повторюється.
    """

    script: dict[str, list] = {}
    prompts: list[tuple[str, str]] = []
    delay: float = 0.0  # у демонстраційному режимі показує хід роботи

    def __init__(self, script: dict[str, list], delay: float = 0.0):
        super().__init__(model="scripted", script=copy.deepcopy(script), prompts=[], delay=delay)

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:
        instruction = str(llm_request.config.system_instruction or "")
        await asyncio.sleep(self.delay)
        for marker, replies in self.script.items():
            if marker in instruction:
                self.prompts.append((marker, instruction))
                reply = replies.pop(0) if len(replies) > 1 else replies[0]
                yield _reply(types.Part(text=json.dumps(reply, ensure_ascii=False)))
                return
        raise AssertionError(f"no scripted reply for instruction: {instruction[:80]}")


class ToolCallingLlm(BaseLlm):
    """На питання викликає search_knowledge, а після результату інструмента відповідає текстом answer."""

    answer: str = ""
    query: str = ""  # порожній рядок означає пошук за текстом питання
    delay: float = 0.0

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:
        await asyncio.sleep(self.delay)
        last = llm_request.contents[-1].parts[0]
        if last.function_response:
            yield _reply(types.Part(text=self.answer))
        else:
            call = types.FunctionCall(name="search_knowledge", args={"query": self.query or last.text})
            yield _reply(types.Part(function_call=call))
