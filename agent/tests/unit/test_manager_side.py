"""What a manager does in the chat, who a manager is, and how long data are kept."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import func, select

from leadagent.container import Container
from leadagent.core.manager_access import MAX_ATTEMPTS, ManagerAccess
from leadagent.core.manager_commands import handle_command
from leadagent.db.models import Contact, Conversation, Handoff, Lead, Message
from leadagent.jobs.retention import run_retention
from leadagent.llm.scripted import ScriptedLLM, make_output
from leadagent.timeutil import utcnow
from tests.conftest import say, sent
from tests.unit.test_dialogue_fixes import ready, shop  # noqa: F401

Shop = tuple[Container, ScriptedLLM]


async def reply(c: Container, conversation_id: object, text: str) -> str:
    return await handle_command(f"/r {str(conversation_id)[:8]} {text}", c.sessionmaker, c.engine)


async def test_bot_is_silent_after_the_managers_answer(shop: Shop) -> None:  # noqa: F811
    c, llm = shop
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="пеноплекс 50 мм")] * 2
    r = await say(c, "Нужен пеноплекс 50 мм")
    assert (await reply(c, r.conversation_id, "Здравствуйте, сколько нужно?")).startswith("Отправлено")
    n = len(sent(c))
    r = await say(c, "30 пачек")
    assert r.state == "Handoff" and len(sent(c)) == n
    assert "30 пачек" in c.notifier.sent[-1] and f"/r {str(r.conversation_id)[:8]}" in c.notifier.sent[-1]


async def test_time_to_return_counts_from_the_managers_last_answer(shop: Shop) -> None:  # noqa: F811
    c, llm = shop
    r = await say(c, "Позовите менеджера")
    async with c.sessionmaker() as s:
        (await s.execute(select(Handoff))).scalar_one().created_at -= timedelta(hours=6)
        await s.commit()
    await reply(c, r.conversation_id, "Посчитаю и напишу")
    r = await say(c, "Хорошо, жду")
    assert r.state == "Handoff" and "handoff_released_by_time" not in r.flags


async def test_manager_can_go_on_after_the_request_is_accepted(shop: Shop) -> None:  # noqa: F811
    c, llm = shop
    await ready(c, llm)
    done = await say(c, "Да")
    assert (await reply(c, done.conversation_id, "Доставка во вторник, подойдёт?")).startswith("Отправлено")
    n = len(sent(c))
    r = await say(c, "Нужен ещё счёт")
    assert r.conversation_id == done.conversation_id and len(sent(c)) == n and "Нужен ещё счёт" in c.notifier.sent[-1]


async def test_part_of_a_code_is_refused(shop: Shop) -> None:  # noqa: F811
    c, llm = shop
    r = await say(c, "Позовите менеджера")
    n = len(sent(c))
    code = str(r.conversation_id)
    assert "8 символов" in await handle_command(f"/r {code[:2]} мешков есть", c.sessionmaker, c.engine)
    assert "8 символов" in await handle_command(f"/delete {code[:1]}", c.sessionmaker, c.engine)
    assert len(sent(c)) == n


async def test_delete_removes_the_name_and_the_phone(shop: Shop) -> None:  # noqa: F811
    c, _ = shop
    r = await say(c, "Позовите менеджера, 87015556677")
    await handle_command(f"/delete {str(r.conversation_id)[:8]}", c.sessionmaker, c.engine)
    async with c.sessionmaker() as s:
        assert (await s.execute(select(func.count()).select_from(Contact))).scalar_one() == 0


async def test_note_has_the_code_for_an_answer(shop: Shop) -> None:  # noqa: F811
    c, _ = shop
    r = await say(c, "Позовите менеджера")
    assert f"/r {str(r.conversation_id)[:8]}" in c.notifier.sent[-1]


def test_login_is_limited_and_can_be_taken_back(tmp_path: Path) -> None:
    now = [0.0]
    a = ManagerAccess("100", "long-enough-code", tmp_path / "m.txt", clock=lambda: now[0])
    for _ in range(MAX_ATTEMPTS):
        assert not a.login("7001", "guess")
    assert not a.login("7001", "long-enough-code")   # too many attempts from this chat
    assert a.login("7002", "long-enough-code")       # another chat is not locked out
    now[0] = 3601
    assert a.login("7001", "long-enough-code")
    assert ManagerAccess("100", "long-enough-code", tmp_path / "m.txt").ids == {"100", "7001", "7002"}
    assert "отключён" in a.kick("7001") and "7001" not in a.ids
    assert "в настройках" in a.kick("0100") or "4 цифры" in a.kick("0100")
    assert a.ids == {"100", "7002"} and not a.logout("100")


def test_short_code_switches_login_off(tmp_path: Path) -> None:
    a = ManagerAccess("", "1234", tmp_path / "m.txt")
    assert not a.login("1", "1234") and not a.ids


@pytest.mark.parametrize("days_ago", [100, 1])
async def test_abandoned_chats_are_cleaned_too(shop: Shop, days_ago: int) -> None:  # noqa: F811
    c, _ = shop
    await say(c, "Позовите менеджера")  # stays in Handoff, nobody closes it
    async with c.sessionmaker() as s:
        conv = (await s.execute(select(Conversation))).scalar_one()
        conv.last_inbound_at = utcnow() - timedelta(days=days_ago)
        for m in (await s.execute(select(Message))).scalars():
            m.created_at = utcnow() - timedelta(days=100)
        await s.commit()
    assert bool((await run_retention(c, days=90))["messages_deleted"]) == (days_ago == 100)


async def test_personal_data_of_old_customers_is_erased(shop: Shop) -> None:  # noqa: F811
    c, llm = shop
    await ready(c, llm)
    await say(c, "Да")
    await say(c, "Нужен пеноплекс", chat="new")
    async with c.sessionmaker() as s:
        old = (await s.execute(select(Conversation).join(Contact).where(Contact.external_chat_id == "u1"))).scalar_one()
        old.last_inbound_at = old.started_at = utcnow() - timedelta(days=400)
        await s.commit()
    assert (await run_retention(c))["people_erased"] == 1 and (await run_retention(c))["people_erased"] == 0
    async with c.sessionmaker() as s:
        people = {x.external_chat_id: (x.name, x.phone) for x in (await s.execute(select(Contact))).scalars()}
        lead = (await s.execute(select(Lead).where(Lead.conversation_id == old.id))).scalar_one()
    gone = [v for k, v in people.items() if k.startswith("erased-")]
    assert "u1" not in people and gone == [(None, None)] and people["new"][0] == "Ерлан"
    assert "phone" not in lead.fields and "name" not in lead.fields and lead.fields["quantity"]
