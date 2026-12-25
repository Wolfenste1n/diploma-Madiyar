"""Commands a manager can send to the bot from their own Telegram chat.

/list                  chats waiting for a manager
/chats                 last conversations (all states)
/chat <code>           lead card and the last messages of a conversation
/r <code> <text>       answer the customer through the bot
/release <code>        give the chat back to the agent
/stop <code>           pause the agent in the chat; /continue <code> resumes it
/close <code>          close the chat (lead is done)
/delete <code>         delete the conversation

<code> is the first 8 characters of the conversation id, shown in notifications.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from leadagent.core.engine import Engine
from leadagent.core.state_machine import FINAL_STATES, InvalidTransition, State
from leadagent.db.models import Contact, Conversation, Lead, ManagerNote, Message

HELP = ("Команды менеджера:\n"
        "/chats — последние диалоги\n"
        "/list — чаты, ждущие менеджера\n"
        "/chat <код> — карточка заявки и переписка\n"
        "/r <код> <текст> — ответить клиенту от имени компании\n"
        "/release <код> — вернуть чат боту\n"
        "/stop <код> — остановить бота в чате, /continue <код> — включить\n"
        "/close <код> — закрыть заявку\n"
        "/delete <код> — удалить диалог\n"
        "/managers — кто получает заявки, /kick <цифры> — отключить менеджера\n"
        "Код — 8 символов номера диалога из уведомления или /chats, целиком.")

MENU = [("chats", "Последние диалоги"), ("list", "Ждут менеджера"), ("chat", "Карточка и переписка: /chat <код>"),
        ("r", "Ответить: /r <код> <текст>"), ("release", "Вернуть чат боту"), ("stop", "Остановить бота в чате"),
        ("continue", "Включить бота в чате"), ("close", "Закрыть заявку"), ("delete", "Удалить диалог"),
        ("help", "Команды")]

STATE_RU = {"New": "новый", "Collecting": "сбор данных", "Confirming": "подтверждение", "Handoff": "у менеджера",
            "Silent": "молчит", "Done": "заявка принята", "Closed": "закрыт"}
FIELD_RU = {"product_category": "Категория", "product_details": "Что нужно", "quantity": "Объём", "city": "Город",
            "urgency": "Срок", "phone": "Телефон", "name": "Имя", "company": "Компания", "budget": "Бюджет",
            "intent": "Намерение", "fulfilment": "Доставка"}


CODE_LENGTH = 8


def short(conv_id: uuid.UUID) -> str:
    return str(conv_id)[:CODE_LENGTH]


async def _find(s: AsyncSession, code: str, active_only: bool = True) -> Conversation | None:
    q = select(Conversation)
    if active_only:
        q = q.where(Conversation.state.not_in([st.value for st in FINAL_STATES]))
    convs = (await s.execute(q)).scalars().all()
    if len(code) < CODE_LENGTH:
        return None  # "/r 40 мешков есть" must not reach the customer whose code starts with 40
    matches = [c for c in convs if str(c.id).startswith(code.lower())]
    return matches[0] if len(matches) == 1 else None


def _when(dt: datetime | None) -> str:
    if dt is None:
        return ""
    return dt.replace(tzinfo=UTC).astimezone(ZoneInfo("Asia/Almaty")).strftime("%d.%m %H:%M")


async def _chats(s: AsyncSession) -> str:
    rows = (await s.execute(
        select(Conversation, Contact, Lead).join(Contact, Contact.id == Conversation.contact_id)
        .outerjoin(Lead, Lead.conversation_id == Conversation.id)
        .order_by(Conversation.updated_at.desc()).limit(15))).all()
    if not rows:
        return "Диалогов пока нет."
    lines = []
    for c, ct, lead in rows:
        f = (lead.fields if lead else None) or {}
        what = f.get("product_details") or f.get("product_category") or "—"
        cls = lead.qualification if lead else "—"
        lines.append(f"{short(c.id)} · {STATE_RU.get(c.state, c.state)} · {cls} · {ct.name or ct.external_chat_id} · "
                     f"{ct.phone or 'без тел.'} · {str(what)[:40]} · {_when(c.updated_at)}"
                     + ("" if c.auto_reply or c.state in {"Handoff", "Closed", "Done"} else " · бот на паузе"))
    return "\n".join(lines)


async def _chat(s: AsyncSession, conv: Conversation) -> str:
    contact = await s.get(Contact, conv.contact_id)
    lead = (await s.execute(select(Lead).where(Lead.conversation_id == conv.id))).scalar_one_or_none()
    head = [f"Диалог {short(conv.id)} · {STATE_RU.get(conv.state, conv.state)} · "
            f"{contact.name if contact else ''} {contact.phone if contact and contact.phone else ''}".strip()]
    if lead is not None:
        head.append(f"Класс: {lead.qualification}")
        for k, v in (lead.fields or {}).items():
            if v not in (None, "", []):
                head.append(f"{FIELD_RU.get(k, k)}: {v}")
    msgs = (await s.execute(select(Message).where(Message.conversation_id == conv.id, Message.kind != "joined")
                            .order_by(Message.created_at.desc()).limit(12))).scalars().all()
    who = {"in": "Клиент", "out": "Бот"}
    body = [f"{'Менеджер' if m.kind in ('manager', 'manager_app') else who.get(m.direction, m.direction)}: "
            f"{(m.body or '')[:300]}" for m in reversed(msgs)]
    return "\n".join(head) + "\n\n" + "\n".join(body)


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
    if cmd == "/chats":
        async with sessionmaker() as s:
            return await _chats(s)
    if cmd in {"/chat", "/delete", "/stop", "/continue"}:
        if len(parts) < 2:
            return HELP
        async with sessionmaker() as s:
            conv = await _find(s, parts[1], active_only=cmd in {"/stop", "/continue"})
            if conv is None:
                return f"Диалог с кодом {parts[1]} не найден. Нужны все 8 символов кода из уведомления или /chats."
            if cmd == "/chat":
                return await _chat(s, conv)
            if cmd == "/delete":
                code = short(conv.id)
                contact_id = conv.contact_id
                await s.execute(delete(ManagerNote).where(ManagerNote.text.contains(f"/r {code}")))
                await s.execute(delete(Conversation).where(Conversation.id == conv.id))
                others = (await s.execute(select(Conversation.id).where(Conversation.contact_id == contact_id).limit(1))).first()
                if others is None:  # nothing else is left of this customer: the name and the phone go too
                    phone = (await s.execute(select(Contact.phone).where(Contact.id == contact_id))).scalar_one_or_none()
                    if phone:
                        await s.execute(delete(ManagerNote).where(ManagerNote.text.contains(phone)))
                    await s.execute(delete(Contact).where(Contact.id == contact_id))
                await s.commit()
                return f"Диалог {code} удалён (в Битрикс24 запись остаётся)."
            if conv.state == State.HANDOFF.value:
                return "Чат у менеджера: верните его боту командой /release."
            conv.auto_reply = cmd == "/continue"
            await s.commit()
            return f"Бот в чате {short(conv.id)} " + ("включён." if conv.auto_reply else "остановлен.")
    if cmd in {"/r", "/release", "/close"}:
        if len(parts) < 2:
            return HELP
        async with sessionmaker() as s:
            conv = await _find(s, parts[1], active_only=cmd != "/r")  # an accepted request may be answered too
        if conv is None:
            return f"Чат с кодом {parts[1]} не найден. Нужны все 8 символов кода из уведомления или /chats."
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
