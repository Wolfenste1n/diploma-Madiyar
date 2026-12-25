from __future__ import annotations

import hashlib
import hmac
import json
import uuid
from datetime import timedelta
from pathlib import Path

import httpx
import pytest
from sqlalchemy import func, select

from leadagent.api import create_app
from leadagent.config import Settings
from leadagent.container import Container
from leadagent.core.manager_commands import handle_command, short
from leadagent.crm.mock import MockCRM
from leadagent.db.models import Conversation, Lead, Message
from leadagent.jobs.followup import run_followups
from leadagent.jobs.retention import run_retention
from leadagent.llm.scripted import ScriptedLLM, make_output
from leadagent.queue import MemoryQueue
from leadagent.retrieval.embed import HashEmbedder
from leadagent.retrieval.ingest import ingest
from leadagent.retrieval.store import KnowledgeStore
from leadagent.timeutil import utcnow
from leadagent.worker import Worker
from tests.conftest import ROOT, say, sent

ADMIN = {"X-Admin-Token": "secret"}


@pytest.fixture
async def client(settings: Settings, container: Container):  # type: ignore[no-untyped-def]
    app = create_app(settings, container)
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as cl:
            yield cl


# ----------------------------------------------------------------------------- API


async def test_health(client: httpx.AsyncClient) -> None:
    r = await client.get("/health")
    body = r.json()
    assert r.status_code == 200 and body["status"] == "ok"
    assert body["database"]["status"] == "ok" and body["knowledge_base"]["status"] == "ok"
    deep = (await client.get("/health?deep=true")).json()
    assert deep["crm"]["status"] == "ok"


async def test_chat_needs_token_and_works(client: httpx.AsyncClient, llm: ScriptedLLM) -> None:
    assert (await client.post("/chat", json={"text": "привет"})).status_code == 401
    assert (await client.post("/chat", json={"text": "привет"}, headers={"X-Admin-Token": "bad"})).status_code == 401
    llm.answers = [make_output("Здравствуйте! Что ищете?")]
    r = await client.post("/chat", json={"text": "привет", "chat_id": "web1"}, headers=ADMIN)
    assert r.status_code == 200
    body = r.json()
    assert body["reply"] == "Здравствуйте! Что ищете?" and body["state"] == "Collecting"
    assert body["trace_id"]


async def test_chat_validation(client: httpx.AsyncClient) -> None:
    assert (await client.post("/chat", json={"text": ""}, headers=ADMIN)).status_code == 422
    assert (await client.post("/chat", json={"text": "x" * 4001}, headers=ADMIN)).status_code == 422


def _signed(payload: dict, secret: str = "app-secret") -> tuple[bytes, dict[str, str]]:
    raw = json.dumps(payload).encode()
    sig = "sha256=" + hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
    return raw, {"X-Hub-Signature-256": sig, "Content-Type": "application/json"}


async def test_whatsapp_verify(client: httpx.AsyncClient) -> None:
    ok = await client.get("/webhooks/whatsapp", params={"hub.mode": "subscribe", "hub.verify_token": "verify-me",
                                                        "hub.challenge": "42"})
    assert ok.status_code == 200 and ok.text == "42"
    bad = await client.get("/webhooks/whatsapp", params={"hub.mode": "subscribe", "hub.verify_token": "no",
                                                         "hub.challenge": "42"})
    assert bad.status_code == 403


async def test_whatsapp_webhook_enqueues_once(client: httpx.AsyncClient, container: Container) -> None:
    payload = {"entry": [{"changes": [{"value": {
        "contacts": [{"wa_id": "77011234567", "profile": {"name": "Айгуль"}}],
        "messages": [{"from": "77011234567", "id": "wamid.A", "timestamp": "1765000000", "type": "text",
                      "text": {"body": "Есть смесители?"}}]}}]}]}
    raw, headers = _signed(payload)
    r = await client.post("/webhooks/whatsapp", content=raw, headers=headers)
    assert r.status_code == 200 and r.json()["accepted"] == 1
    again = await client.post("/webhooks/whatsapp", content=raw, headers=headers)
    assert again.json()["accepted"] == 0  # same wamid delivered twice
    assert isinstance(container.queue, MemoryQueue) and container.queue.qsize() == 1
    raw2, _ = _signed(payload, secret="wrong")
    bad = await client.post("/webhooks/whatsapp", content=raw2, headers={"X-Hub-Signature-256": "sha256=00"})
    assert bad.status_code == 401


async def test_handoff_endpoints(client: httpx.AsyncClient, container: Container) -> None:
    r = await say(container, "позовите менеджера")
    cid = str(r.conversation_id)
    lst = (await client.get("/conversations?state=Handoff", headers=ADMIN)).json()
    assert [c["id"] for c in lst] == [cid]
    rep = await client.post(f"/handoff/{cid}/reply", json={"text": "Здравствуйте, это Арман"}, headers=ADMIN)
    assert rep.status_code == 200 and sent(container)[-1] == "Здравствуйте, это Арман"
    rel = await client.post(f"/handoff/{cid}/release", headers=ADMIN)
    assert rel.json() == {"state": "Collecting"}
    again = await client.post(f"/handoff/{cid}/release", headers=ADMIN)
    assert again.status_code == 409
    missing = await client.post(f"/handoff/{uuid.uuid4()}/release", headers=ADMIN)
    assert missing.status_code == 404


async def test_metrics(client: httpx.AsyncClient, container: Container, llm: ScriptedLLM) -> None:
    llm.answers = [make_output("Здравствуйте!", intent="buy"), "not json", "still not json"]
    await say(container, "добрый день")
    await say(container, "?", chat="u2")
    assert (await client.get("/metrics")).status_code == 401
    m = (await client.get("/metrics", headers=ADMIN)).json()
    assert m["llm_calls"] == 2
    assert m["schema_valid_rate"] == 0.5 and m["first_try_rate"] == 0.5
    assert m["conversations_by_state"] == {"Collecting": 1, "Handoff": 1}  # two bad outputs -> manager
    assert m["handoffs_by_reason"] == {"invalid_output": 1}


async def test_kb_reload(client: httpx.AsyncClient) -> None:
    assert (await client.post("/kb/reload")).status_code == 401
    r = (await client.post("/kb/reload", headers=ADMIN)).json()
    # HashEmbedder does not understand meaning, so smoke checks may fail; the old version must stay live.
    assert "errors" in r
    health = await client.get("/health")
    assert health.json()["knowledge_base"]["status"] == "ok"


async def test_demo_page(client: httpx.AsyncClient) -> None:
    r = await client.get("/")
    assert r.status_code == 200 and "<html" in r.text.lower()


# ----------------------------------------------------------------------------- manager commands


async def test_manager_commands(container: Container) -> None:
    assert (await handle_command("/list", container.sessionmaker, container.engine)).startswith("Нет чатов")
    r = await say(container, "хочу поговорить с живым человеком")
    code = short(r.conversation_id)  # type: ignore[arg-type]
    listing = await handle_command("/list@leadbot", container.sessionmaker, container.engine)
    assert code in listing and "telegram" in listing
    assert "Напишите текст" in await handle_command(f"/r {code}", container.sessionmaker, container.engine)
    assert "Отправлено" in await handle_command(f"/r {code} Добрый день!", container.sessionmaker, container.engine)
    assert sent(container)[-1] == "Добрый день!"
    assert "возвращён" in await handle_command(f"/release {code}", container.sessionmaker, container.engine)
    assert "Нельзя" in await handle_command(f"/release {code}", container.sessionmaker, container.engine)
    assert "закрыт" in await handle_command(f"/close {code}", container.sessionmaker, container.engine)
    assert "не найден" in await handle_command(f"/close {code}", container.sessionmaker, container.engine)
    assert "не найден" in await handle_command("/close zzzz", container.sessionmaker, container.engine)
    assert "Команды" in await handle_command("/help", container.sessionmaker, container.engine)


# ----------------------------------------------------------------------------- jobs


async def _age(container: Container, cid: uuid.UUID, hours: float) -> None:
    async with container.sessionmaker() as s:
        conv = await s.get(Conversation, cid)
        assert conv is not None
        conv.last_inbound_at = utcnow() - timedelta(hours=hours)
        await s.commit()


async def test_reminder_in_the_language_of_the_customer(container: Container, llm: ScriptedLLM) -> None:
    container.rules.followup_text_kk = "Сіз {item} сұраған едіңіз. Керек пе?"
    llm.answers = [make_output("Түсіндім.", intent="buy", product_category="radiators", product_details="радиатор, размер уточнит менеджер")]
    await say(container, "Сәлеметсіз бе, радиатор керек")
    async with container.sessionmaker() as s:
        conv = (await s.execute(select(Conversation))).scalar_one()
        lead = (await s.execute(select(Lead))).scalar_one()
        lead.fields = {**lead.fields, "product_details": "радиатор, размер уточнит менеджер"}
        conv.last_inbound_at = utcnow() - timedelta(hours=30)
        await s.commit()
    assert (await run_followups(container))["reminded"] == 1
    assert sent(container)[-1] == "Сіз радиатор сұраған едіңіз. Керек пе?"


async def test_followup_then_close(container: Container, llm: ScriptedLLM, crm: MockCRM) -> None:
    llm.answers = [make_output("В какой город доставка?", intent="buy", product_category="boilers")]
    r = await say(container, "нужен котёл")
    cid = r.conversation_id
    assert cid is not None
    assert (await run_followups(container))["reminded"] == 0  # too early
    await _age(container, cid, 25)
    stats = await run_followups(container)
    assert stats["reminded"] == 1
    assert "котл" in sent(container)[-1].lower() or "Котл" in sent(container)[-1]
    async with container.sessionmaker() as s:
        conv = await s.get(Conversation, cid)
        assert conv is not None and conv.state == "Silent"
        conv.followup_sent_at = utcnow() - timedelta(hours=60)
        await s.commit()
    stats = await run_followups(container)
    assert stats["closed"] == 1
    assert len(crm.leads) == 1 and not crm.notifications  # partial lead synced quietly
    assert (await run_followups(container)) == {"reminded": 0, "silent_without_message": 0, "closed": 0}


async def test_whatsapp_followup_respects_window(container: Container, llm: ScriptedLLM) -> None:
    llm.answers = [make_output("Какой смеситель нужен?", intent="buy", product_category="mixers"),
                   make_output("Какой смеситель нужен?", intent="buy", product_category="mixers")]
    a = await say(container, "смеситель", chat="77010000001", channel="whatsapp", phone="+77010000001")
    b = await say(container, "смеситель", chat="77010000002", channel="whatsapp", phone="+77010000002")
    assert a.conversation_id and b.conversation_id
    await _age(container, a.conversation_id, 22.5)  # inside 24 h: reminder allowed
    await _age(container, b.conversation_id, 30)    # window closed: no free-form message
    stats = await run_followups(container)
    assert stats == {"reminded": 1, "silent_without_message": 1, "closed": 0}


async def test_customer_answer_after_reminder_resumes(container: Container, llm: ScriptedLLM) -> None:
    llm.answers = [make_output("Город?", intent="buy", product_category="pipes_fittings"),
                   make_output("Принято, оставьте номер", intent="buy", city="Астана")]
    r = await say(container, "трубы ппр")
    assert r.conversation_id
    await _age(container, r.conversation_id, 30)
    await run_followups(container)
    r2 = await say(container, "Астана")
    assert r2.state == "Collecting" and r2.conversation_id == r.conversation_id


async def test_retention_keeps_active_chats(container: Container, llm: ScriptedLLM) -> None:
    llm.answers = [make_output("Ок")]
    await say(container, "привет", chat="active")
    r = await say(container, "менеджера позовите", chat="closed")
    assert r.conversation_id
    await container.engine.close_by_manager(r.conversation_id)
    future = utcnow() + timedelta(days=100)
    async with container.sessionmaker() as s:  # this customer still writes
        conv = (await s.execute(select(Conversation).where(Conversation.id != r.conversation_id))).scalar_one()
        conv.last_inbound_at = future - timedelta(days=1)
        await s.commit()
    stats = await run_retention(container, days=90, now=future)
    assert stats["messages_deleted"] >= 2
    async with container.sessionmaker() as s:
        left = (await s.execute(select(func.count()).select_from(Message))).scalar_one()
        assert left >= 2  # the active chat keeps its messages


# ----------------------------------------------------------------------------- worker


async def test_worker_processes_queue(container: Container, llm: ScriptedLLM) -> None:
    from leadagent.channels.base import InboundMessage
    from leadagent.core.service import accept_inbound

    llm.answers = [make_output("Здравствуйте!")]
    ok = await accept_inbound(container.sessionmaker, container.queue,
                              InboundMessage(channel="telegram", chat_id="w1", message_id="m1", text="привет"))
    assert ok
    worker = Worker(container)
    got = await container.queue.get(timeout=0.1)
    assert got is not None
    job, token = got
    await worker.process(job)
    await container.queue.ack(token)
    assert worker.processed == 1 and sent(container)[-1].startswith("Здравствуйте!")
    assert sent(container)[-1].endswith("?")  # the next question is added when the model asked nothing


async def test_worker_gives_up_after_attempts(container: Container, monkeypatch: pytest.MonkeyPatch) -> None:
    async def boom(message_id: uuid.UUID) -> None:
        raise RuntimeError("database is gone")

    monkeypatch.setattr(container.engine, "handle_message", boom)
    worker = Worker(container)
    await worker.process({"kind": "inbound", "message_id": str(uuid.uuid4()), "attempts": 2})
    assert worker.failed == 1
    assert "не смог ответить клиенту" in container.notifier.sent[-1]


# ----------------------------------------------------------------------------- ingest


def _write_kb(path: Path, rows: str, faq: str = "## Доставка\nДоставка по Астане бесплатно от 50 000 тг.\n") -> Path:
    path.mkdir(parents=True, exist_ok=True)
    (path / "price_list.csv").write_text(rows, encoding="utf-8")
    (path / "faq.md").write_text(faq, encoding="utf-8")
    return path


async def test_ingest_rejects_bad_rows(tmp_path: Path) -> None:
    kb = _write_kb(tmp_path / "kb", "Артикул;Наименование;Категория;Цена;Наличие\n"
                                    "A1;Радиатор 500/80;radiators;abc;да\n"
                                    ";Без артикула;radiators;100;да\n")
    store = KnowledgeStore.connect()
    report = await ingest(kb, store, HashEmbedder(), alias="kb_test", categories={"radiators": "Радиаторы"},
                          min_pass_rate=0.0)
    assert not report.ok and report.errors
    assert await store.alias_target("kb_test") is None


async def test_ingest_switches_alias_and_keeps_two_versions(tmp_path: Path) -> None:
    kb = _write_kb(tmp_path / "kb", "Артикул;Наименование;Категория;Цена;Наличие\n"
                                    "A1;Радиатор алюминиевый 500/80;radiators;3 200;да\n"
                                    "B2;Котёл газовый 24 кВт;boilers;185000;нет\n")
    store = KnowledgeStore.connect()
    cats = {"radiators": "Радиаторы", "boilers": "Котлы"}
    for v in ("v1", "v2", "v3"):
        rep = await ingest(kb, store, HashEmbedder(), alias="kb_test", categories=cats, min_pass_rate=0.0, version=v)
        assert rep.ok, rep.errors
    assert await store.alias_target("kb_test") == "kb_vv3"
    assert await store.collections("kb_v") == ["kb_vv2", "kb_vv3"]


async def test_ingest_failed_smoke_keeps_live_version(tmp_path: Path) -> None:
    kb = _write_kb(tmp_path / "kb", "Артикул;Наименование;Категория;Цена;Наличие\n"
                                    "A1;Радиатор алюминиевый 500/80;radiators;3200;да\n")
    store = KnowledgeStore.connect()
    cats = {"radiators": "Радиаторы"}
    assert (await ingest(kb, store, HashEmbedder(), alias="kb_test", categories=cats, min_pass_rate=0.0,
                         version="good")).ok
    (kb / "smoke.yaml").write_text("- q: 'что-то совсем другое'\n  expect: 'слово которого нет'\n", encoding="utf-8")
    rep = await ingest(kb, store, HashEmbedder(), alias="kb_test", categories=cats, version="bad")
    assert not rep.ok
    assert await store.alias_target("kb_test") == "kb_vgood"
    assert "kb_vbad" not in await store.collections("kb_v")


async def test_ingest_xlsx(tmp_path: Path) -> None:
    from openpyxl import Workbook

    kb = tmp_path / "kb"
    kb.mkdir()
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.append(["Артикул", "Наименование", "Категория", "Цена, тг"])  # no unit and no stock column
    ws.append(["X1", "Смеситель для кухни", "Смесители", 12500])
    wb.save(kb / "price.xlsx")
    rep = await ingest(kb, KnowledgeStore.connect(), HashEmbedder(), alias="kb_x",
                       categories={"mixers": "Смесители"}, min_pass_rate=0.0)
    assert rep.ok and rep.products == 1


async def test_demo_kb_loads_cleanly() -> None:
    rep = await ingest(ROOT / "data" / "kb_demo", KnowledgeStore.connect(), HashEmbedder(), alias="kb_demo",
                       categories={k: k for k in ["radiators", "boilers", "water_heaters", "pipes_fittings",
                                                  "pumps", "mixers", "sanitary", "heating_other", "other"]}, min_pass_rate=0.0)
    assert rep.ok and rep.products >= 30 and rep.faq >= 5 and not rep.errors


async def test_ingest_skips_readme_and_lock_files(tmp_path: Path) -> None:
    kb = _write_kb(tmp_path / "kb", "name;category;price\nКран шаровой 1/2;pipes_fittings;2400\n")
    (kb / "README.md").write_text("Put files here.\n", encoding="utf-8")
    (kb / "~$price.xlsx").write_bytes(b"lock")
    rep = await ingest(kb, KnowledgeStore.connect(), HashEmbedder(), alias="kb_r",
                       categories={"pipes_fittings": "Трубы"}, min_pass_rate=0.0)
    assert rep.ok, rep.errors
    assert {s["source"] for s in rep.sources} == {"faq.md", "price_list.csv"}


async def test_manager_reply_error_is_reported(container: Container, monkeypatch: pytest.MonkeyPatch) -> None:
    r = await say(container, "позовите менеджера")
    code = short(r.conversation_id)  # type: ignore[arg-type]

    async def refuse(*args, **kwargs):  # type: ignore[no-untyped-def]
        raise RuntimeError("131047 Re-engagement message")

    monkeypatch.setattr(container.engine, "manager_reply", refuse)
    answer = await handle_command(f"/r {code} Здравствуйте", container.sessionmaker, container.engine)
    assert "Не удалось" in answer and "131047" in answer


def test_prod_refuses_default_admin_token(tmp_path: Path) -> None:
    from tests.conftest import make_settings

    with pytest.raises(RuntimeError, match="ADMIN_TOKEN"):
        create_app(make_settings(tmp_path, app_env="prod", admin_token="change-me"))
    create_app(make_settings(tmp_path, app_env="prod", admin_token="a" * 32))
