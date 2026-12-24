"""Commands a customer can send in the chat with the bot.

/start, /new   start a new conversation (the bot forgets the current inquiry), welcome and price list
/stop          pause the bot in this chat
/continue      resume the bot
/manager       ask for a manager
/delete        delete the chat history and the contact's data from the bot
/help          list of commands
"""

from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from leadagent.channels.base import InboundMessage
from leadagent.core.engine import Engine
from leadagent.core.state_machine import FINAL_STATES, State
from leadagent.db.models import Contact, Conversation, ManagerNote

HELP = ("Команды:\n"
        "/new — начать новый диалог с чистого листа\n"
        "/stop — остановить бота в этом чате\n"
        "/continue — продолжить диалог\n"
        "/manager — позвать менеджера\n"
        "/delete — удалить переписку и мои данные из бота\n"
        "/help — эта подсказка")

# Commands shown in the Telegram menu for customers.
MENU = [("new", "Начать новый диалог"), ("manager", "Позвать менеджера"), ("stop", "Остановить бота"),
        ("continue", "Продолжить диалог"), ("delete", "Удалить переписку"), ("help", "Команды")]

MANAGER_REQUEST = "Позовите менеджера"


async def _contact_conv(s: AsyncSession, channel: str, chat_id: str) -> tuple[Contact | None, Conversation | None]:
    contact = (await s.execute(select(Contact).where(
        Contact.channel == channel, Contact.external_chat_id == chat_id))).scalar_one_or_none()
    if contact is None:
        return None, None
    conv = (await s.execute(select(Conversation).where(
        Conversation.contact_id == contact.id, Conversation.state.not_in([st.value for st in FINAL_STATES]))
        .order_by(Conversation.started_at.desc()).limit(1))).scalar_one_or_none()
    return contact, conv


async def handle_customer_command(inbound: InboundMessage, sessionmaker: async_sessionmaker[AsyncSession],
                                  engine: Engine) -> str | None:
    """Returns the reply text; "" if the command already answered (welcome); None if the message
    is not a command and goes to the agent as usual (inbound.text may be rewritten, e.g. /manager)."""
    text = (inbound.text or "").strip()
    if not text.startswith("/"):
        return None
    cmd = text.split()[0].lower().split("@")[0]
    if cmd in {"/start", "/new"}:
        await engine.start_new(inbound.channel, inbound.chat_id, inbound.name)
        return ""
    if cmd == "/manager":
        inbound.text = MANAGER_REQUEST
        return None
    async with sessionmaker() as s:
        contact, conv = await _contact_conv(s, inbound.channel, inbound.chat_id)
        if cmd == "/stop":
            if conv is None:
                return "Активного диалога нет. Чтобы начать, отправьте /new."
            conv.auto_reply = False
            await s.commit()
            return "Бот остановлен в этом чате. Продолжить — /continue, начать заново — /new."
        if cmd == "/continue":
            if conv is None:
                return "Активного диалога нет. Чтобы начать, отправьте /new."
            if conv.state == State.HANDOFF.value:
                return "Ваш вопрос сейчас у менеджера, он ответит здесь. Начать заново с ботом — /new."
            conv.auto_reply = True
            await s.commit()
            return "Продолжаем. Напишите, какой материал вас интересует."
        if cmd == "/delete":
            if contact is not None:
                for conv_id in (await s.execute(select(Conversation.id).where(Conversation.contact_id == contact.id))).scalars().all():
                    await s.execute(delete(ManagerNote).where(ManagerNote.text.contains(f"/r {str(conv_id)[:8]}")))
                if contact.phone:
                    await s.execute(delete(ManagerNote).where(ManagerNote.text.contains(contact.phone)))
                # ON DELETE CASCADE removes conversations, messages, the lead and traces.
                await s.execute(delete(Contact).where(Contact.id == contact.id))
                await s.commit()
            return "Переписка и ваши данные удалены из бота. Чтобы начать заново, отправьте /new."
    return HELP
