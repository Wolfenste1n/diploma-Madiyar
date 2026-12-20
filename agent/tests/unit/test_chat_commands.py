from __future__ import annotations

import uuid

from sqlalchemy import func, select

from leadagent.channels.base import InboundMessage
from leadagent.container import Container
from leadagent.core.customer_commands import MANAGER_REQUEST, handle_customer_command
from leadagent.core.manager_commands import handle_command, short
from leadagent.db.models import Contact, Conversation
from leadagent.llm.scripted import ScriptedLLM, make_output
from tests.conftest import say, sent


def _cmd(text: str, chat: str = "u1") -> InboundMessage:
    return InboundMessage(channel="telegram", chat_id=chat, message_id=uuid.uuid4().hex, text=text, name="Ерлан")


async def _run(c: Container, text: str, chat: str = "u1") -> str | None:
    return await handle_customer_command(_cmd(text, chat), c.sessionmaker, c.engine)


async def test_new_closes_the_conversation_and_starts_a_clean_one(container: Container) -> None:
    first = await say(container, "Нужен пеноплекс 50 мм")
    assert await _run(container, "/new") == ""
    async with container.sessionmaker() as s:
        old = await s.get(Conversation, first.conversation_id)
        assert old is not None and old.state == "Closed"
        active = (await s.execute(select(func.count()).select_from(Conversation)
                                  .where(Conversation.state == "New"))).scalar_one()
    assert active == 1
    nxt = await say(container, "Здравствуйте")
    assert nxt.conversation_id != first.conversation_id


async def test_stop_and_continue(container: Container, llm: ScriptedLLM) -> None:
    llm.answers = [make_output("Какая марка нужна?", intent="buy")]
    await say(container, "Нужна мембрана")
    before = len(sent(container))
    assert "остановлен" in (await _run(container, "/stop") or "")
    r = await say(container, "Алло?")
    assert "paused" in r.flags and len(sent(container)) == before
    assert "Продолжаем" in (await _run(container, "/continue") or "")


async def test_manager_command_is_passed_to_the_agent_as_a_request() -> None:
    inbound = _cmd("/manager")
    assert await handle_customer_command(inbound, None, None) is None  # type: ignore[arg-type]
    assert inbound.text == MANAGER_REQUEST


async def test_delete_removes_contact_and_history(container: Container) -> None:
    await say(container, "Нужен геотекстиль")
    assert "удалены" in (await _run(container, "/delete") or "")
    async with container.sessionmaker() as s:
        assert (await s.execute(select(func.count()).select_from(Contact))).scalar_one() == 0


async def test_unknown_command_shows_help(container: Container) -> None:
    assert "/new" in (await _run(container, "/what") or "")
    assert await _run(container, "просто текст") is None


async def test_manager_sees_chats_and_card(container: Container, llm: ScriptedLLM) -> None:
    llm.answers = [make_output("Какой объём нужен?", intent="buy")]
    r = await say(container, "Нужен пеноплекс 50 мм")
    code = short(r.conversation_id)  # type: ignore[arg-type]
    chats = await handle_command("/chats", container.sessionmaker, container.engine)
    assert code in chats and "Ерлан" in chats
    card = await handle_command(f"/chat {code}", container.sessionmaker, container.engine)
    assert "Клиент: Нужен пеноплекс 50 мм" in card
    assert "остановлен" in await handle_command(f"/stop {code}", container.sessionmaker, container.engine)
    assert "включён" in await handle_command(f"/continue {code}", container.sessionmaker, container.engine)
    assert "удалён" in await handle_command(f"/delete {code}", container.sessionmaker, container.engine)
    assert "не найден" in await handle_command(f"/chat {code}", container.sessionmaker, container.engine)
