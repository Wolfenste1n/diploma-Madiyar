"""One customer cannot keep the model busy, and failed logins do not stay unnoticed (docs/26: LLM10, A09)."""

from __future__ import annotations

from datetime import timedelta

import httpx
import pytest
from sqlalchemy import select, update

from leadagent.api import create_app
from leadagent.container import Container
from leadagent.core.manager_access import LoginAlarm
from leadagent.db.models import Message
from leadagent.llm.scripted import ScriptedLLM, make_output
from tests.conftest import say, sent


@pytest.fixture
def limited(container: Container, llm: ScriptedLLM) -> Container:
    container.engine.options.max_messages_per_hour = 3
    llm.responder = lambda _: make_output("Принял.", intent="buy", product_category="radiators")
    return container


async def test_over_the_limit_the_model_is_not_asked_and_the_manager_is_called_once(limited: Container, llm: ScriptedLLM) -> None:
    for i in range(3):
        assert "too_many" not in (await say(limited, f"радиатор {i}")).flags
    asked, answers, notes = len(llm.calls), len(sent(limited)), len(limited.notifier.sent)
    r = await say(limited, "ещё радиатор")
    assert "too_many" in r.flags and "менеджер" in (r.reply or "")
    for i in range(5):
        r = await say(limited, f"и ещё {i}")
        assert r.reply is None and "too_many" in r.flags
    assert len(llm.calls) == asked
    assert len(sent(limited)) == answers + 1 and len(limited.notifier.sent) == notes + 1
    assert "/r " in limited.notifier.sent[-1]
    async with limited.sessionmaker() as s:  # nothing the customer wrote is lost
        bodies = (await s.execute(select(Message.body).where(Message.direction == "in", Message.processed_at.is_not(None)))).scalars().all()
    assert len(bodies) == 9


async def test_other_customers_are_answered(limited: Container) -> None:
    for i in range(5):
        await say(limited, f"радиатор {i}", chat="busy")
    assert "too_many" not in (await say(limited, "радиатор", chat="other")).flags


async def test_after_an_hour_the_agent_answers_again(limited: Container) -> None:
    for i in range(5):
        await say(limited, f"радиатор {i}")
    async with limited.sessionmaker() as s:
        for row in (await s.execute(select(Message.id, Message.created_at))).all():
            await s.execute(update(Message).where(Message.id == row.id).values(created_at=row.created_at - timedelta(minutes=61)))
        await s.commit()
    r = await say(limited, "10 секций")
    assert r.reply and "too_many" not in r.flags


async def test_a_new_dialogue_does_not_reset_the_limit(limited: Container) -> None:
    for i in range(3):
        await say(limited, f"радиатор {i}")
    await limited.engine.start_new("telegram", "u1")
    assert "too_many" in (await say(limited, "радиатор")).flags


async def test_chat_with_the_manager_has_no_limit(limited: Container) -> None:
    await say(limited, "Позовите менеджера")
    notes = len(limited.notifier.sent)
    for i in range(6):
        assert "too_many" not in (await say(limited, f"вопрос {i}")).flags
    assert len(limited.notifier.sent) == notes + 6


async def test_kazakh_customer_is_told_in_kazakh(limited: Container) -> None:
    for text in ("радиатор керек", "қанша тұрады?", "маған он секция керек"):
        await say(limited, text)
    assert "менеджерді шақырдым" in ((await say(limited, "тағы керек еді")).reply or "")


async def test_no_limit_when_switched_off(container: Container, llm: ScriptedLLM) -> None:
    assert container.engine.options.max_messages_per_hour == 0  # evaluation and tests
    assert container.settings.max_messages_per_hour == 60       # the service


def test_alarm_after_several_failures_once_an_hour() -> None:
    now = [0.0]
    alarm = LoginAlarm(limit=3, clock=lambda: now[0])
    assert [alarm.failed() for _ in range(5)] == [0, 0, 3, 0, 0]
    now[0] = 1800.0
    assert alarm.failed() == 0
    now[0] = 3700.0  # the hour after the note is over, failures go on
    assert alarm.failed() == 0
    assert [alarm.failed(), alarm.failed()] == [3, 0]


def test_rare_mistakes_are_not_an_alarm() -> None:
    now = [0.0]
    alarm = LoginAlarm(limit=3, clock=lambda: now[0])
    for _ in range(10):
        now[0] += 2000.0
        assert alarm.failed() == 0


async def test_wrong_admin_token_is_reported_to_the_managers(container: Container) -> None:
    app = create_app(container.settings, container)
    async with app.router.lifespan_context(app), httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        for _ in range(4):
            assert (await client.get("/metrics")).status_code == 401  # no token at all: a mistake, not an attempt
        assert not container.notifier.sent
        for i in range(4):
            assert (await client.get("/metrics", headers={"X-Admin-Token": f"guess{i}"})).status_code == 401
        assert len(container.notifier.sent) == 1 and "ADMIN_TOKEN" in container.notifier.sent[0] and "guess" not in container.notifier.sent[0]
        assert (await client.get("/metrics", headers={"X-Admin-Token": "secret"})).status_code == 200
