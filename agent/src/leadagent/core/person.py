"""Does the customer ask for a person or a call? A question of its own to the model (DIP-71, docs/09, 9.12).

The word lists of the profile find the usual wordings only. Here the model is asked twice: a short question about every
message, and after "yes" a stricter one; both must agree. The texts are those of the measurement: a change needs a new one.
In whole dialogues a "yes" is wrong too often to stop the agent, so it only offers the manager; the word "менеджер" then calls him.
"""

from __future__ import annotations

import json
import re

from leadagent.core.phrases import _NO_CALL_RE
from leadagent.llm.base import ChatMessage, LLMClient

SCHEMA = {"type": "object", "properties": {"person": {"type": "boolean"}}, "required": ["person"]}
SHORT = (
    "Клиент магазина просит сейчас, чтобы с ним поговорил или связался живой человек? false, если он только упоминает людей, звонок или связь, просит не звонить или пишет о товаре. Ответ: {\"person\": true или false}"
)
SHORT_EXAMPLES = [
    ("набери меня", True),
    ("менеджер обещал скидку", False),
    ("маған адам керек", True),
    ("звондамаңыз, жазыңыз", False),
    ("дайте номер, позвоню", True),
    ("это робот?", False),
]
STRICT = (
    "Ты определяешь, просит ли клиент магазина, чтобы с ним поговорил или связался живой человек: позвонить ему, дать номер для звонка, соединить с сотрудником. Сообщения на русском или казахском, бывают с ошибками и латиницей.\n"
    "true: просит об этом сейчас.\n"
    "false: только упоминает менеджера, мастера или звонок; просит не звонить; оставляет свой номер; сам позвонит потом; спрашивает, бот ли это; просит цену или счёт для другого человека; спрашивает о товаре.\n"
    "Ответ: {\"person\": true или false}"
)
STRICT_EXAMPLES = [
    ("Агент: Какой объём нужен?\nКлиент: Переведите на менеджера", True),
    ("Агент: В какой город?\nКлиент: менеджер вчера обещал скидку", False),
    ("Агент: Қанша керек?\nКлиент: Маған қоңырау шалыңызшы", True),
    ("Агент: Какой срок?\nКлиент: звонить не надо, напишите цену", False),
    ("Агент: Какой объём нужен?\nКлиент: Это робот пишет?", False),
    ("Агент: Қай қалаға?\nКлиент: Бастыққа прайс керек", False),
    ("Агент: Какой срок?\nКлиент: ваш сотрудник обещал привезти", False),
]

PERSON_OFFER = {"ru": "Если нужен менеджер, напишите «менеджер» — он подключится.",
                "kk": "Менеджер керек болса, «менеджер» деп жазыңыз — ол қосылады."}


def worth_asking(text: str, phone: str | None) -> bool:
    """False for "Не звоните" and for "Анна 8 701 123 45 67", the answer to the question about the phone."""
    words = re.findall(r"[^\W\d_]{2,}", text)
    return bool(words) and not _NO_CALL_RE.search(text) and not (phone and len(words) <= 3)


def _messages(system: str, examples: list[tuple[str, bool]], user: str) -> list[ChatMessage]:
    messages = [ChatMessage("system", system)]
    for said, person in examples:
        messages += [ChatMessage("user", said), ChatMessage("assistant", json.dumps({"person": person}))]
    return [*messages, ChatMessage("user", user)]


async def asks_for_person(llm: LLMClient, text: str, before: str, timeout_s: float) -> tuple[bool, int]:
    """(both answers are "yes", milliseconds). `before` is the last question of the agent. An error means "no"."""
    said, spent = " ".join(text.split())[:400], 0
    for messages in (_messages(SHORT, SHORT_EXAMPLES, said),
                     _messages(STRICT, STRICT_EXAMPLES, f"Агент: {before}\nКлиент: {said}")):
        result = await llm.generate(messages, SCHEMA, timeout_s)
        spent += result.latency_ms
        try:
            person = result.ok and json.loads(result.text)["person"] is True
        except (ValueError, KeyError, TypeError):
            person = False
        if not person:
            return False, spent
    return True, spent
