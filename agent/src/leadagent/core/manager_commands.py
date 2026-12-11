"""Commands a manager can send to the bot from their own Telegram chat.

/list                  chats waiting for a manager
/r <code> <text>       answer the customer through the bot
/release <code>        give the chat back to the agent
/close <code>          close the chat (lead is done)

<code> is the first 8 characters of the conversation id, shown in notifications.
"""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from leadagent.core.engine import Engine
from leadagent.core.state_machine import FINAL_STATES, InvalidTransition, State
from leadagent.db.models import Contact, Conversation

HELP = ("Команды: /list — чаты, ждущие менеджера; /r <код> <текст> — ответить клиенту; "
        "/release <код> — вернуть чат агенту; /close <код> — закрыть чат.")


def short(conv_id: uuid.UUID) -> str:
    return str(conv_id)[:8]


async def _find(s: AsyncSession, code: str) -> Conversation | None:
    convs = (await s.execute(select(Conversation).where(Conversation.state.not_in([st.value for st in FINAL_STATES])))).scalars().all()
    matches = [c for c in convs if str(c.id).startswith(code.lower())]
    return matches[0] if len(matches) == 1 else None


async def handle_command(text: str, sessionmaker: async_sessionmaker[AsyncSession], engine: Engine) -> str:
    parts = text.strip().split(maxsplit=2)
    if not parts:
        return HELP
    cmd = parts[0].lower().split("@")[0]
    if cmd == "/list":
        async with sessionmaker() as s:
            rows = (await s.execute(
                select(Conversation, Contact).join(Contact, Contact.id == Conversation.contact_id)
                .where(Conversation.state == State.HANDOFF.value).order_by(Conversation.updated_at.desc()).limit(20)
            )).all()
        if not rows:
            return "Нет чатов, ожидающих менеджера."
        return "\n".join(f"{short(c.id)} — {ct.channel}, {ct.name or ct.external_chat_id}, {ct.phone or 'без телефона'}"
                         for c, ct in rows)
    if cmd in {"/r", "/release", "/close"}:
        if len(parts) < 2:
            return HELP
        async with sessionmaker() as s:
            conv = await _find(s, parts[1])
        if conv is None:
            return f"Чат с кодом {parts[1]} не найден или код неоднозначен."
        try:
            if cmd == "/r":
                if len(parts) < 3:
                    return "Напишите текст ответа: /r <код> <текст>"
                await engine.manager_reply(conv.id, parts[2])
                return f"Отправлено клиенту ({short(conv.id)})."
            if cmd == "/release":
                await engine.release(conv.id)
                return f"Чат {short(conv.id)} возвращён агенту."
            await engine.close_by_manager(conv.id)
            return f"Чат {short(conv.id)} закрыт."
        except InvalidTransition as exc:
            return f"Нельзя выполнить: {exc}"
        except Exception as exc:  # e.g. WhatsApp refuses messages 24 h after the customer's last message
            return f"Не удалось выполнить ({exc.__class__.__name__}): {str(exc)[:200]}"
    return HELP
