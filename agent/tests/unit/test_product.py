"""Product features: CRM statuses as the dialogue goes, disclosure, WhatsApp app takeover, channel parity."""
from __future__ import annotations

import hashlib
import hmac
import json
from pathlib import Path

import httpx
import respx

from leadagent.api import create_app
from leadagent.channels.whatsapp import parse_echoes
from leadagent.config import Settings
from leadagent.container import Container
from leadagent.core.rules import Rules
from leadagent.crm.base import LeadCard
from leadagent.crm.bitrix24 import Bitrix24CRM
from leadagent.crm.mock import MockCRM
from leadagent.llm.scripted import ScriptedLLM, make_output
from tests.conftest import ROOT, say, sent

HOOK = "https://demo.bitrix24.kz/rest/1/abc"


def _card(stage: str) -> LeadCard:
    return LeadCard(key="whatsapp:7701:abcd", title="WhatsApp: Цемент (WARM)", qualification="WARM",
                    phone="+77011234567", stage=stage)


# ----------------------------------------------------------------------------- CRM statuses


@respx.mock
async def test_bitrix_status_follows_dialogue_until_manager_moves_it() -> None:
    respx.post(f"{HOOK}/crm.lead.list").mock(return_value=httpx.Response(200, json={"result": []}))
    add = respx.post(f"{HOOK}/crm.lead.add").mock(return_value=httpx.Response(200, json={"result": 10}))
    crm = Bitrix24CRM(HOOK, backoff_s=0)
    assert await crm.upsert_lead(_card("Collecting")) == "10"
    assert json.loads(add.calls[0].request.content)["fields"]["STATUS_ID"] == "IN_PROCESS"

    get = respx.post(f"{HOOK}/crm.lead.get").mock(side_effect=[
        httpx.Response(200, json={"result": {"ID": "10", "STATUS_ID": "IN_PROCESS", "PHONE": [{"VALUE": "+77011234567"}]}}),
        httpx.Response(200, json={"result": {"ID": "10", "STATUS_ID": "CONVERTED"}}),
    ])
    upd = respx.post(f"{HOOK}/crm.lead.update").mock(return_value=httpx.Response(200, json={"result": True}))
    await crm.upsert_lead(_card("Done"), crm_lead_id="10")
    assert json.loads(upd.calls[0].request.content)["fields"]["STATUS_ID"] == "PROCESSED"
    await crm.upsert_lead(_card("Collecting"), crm_lead_id="10")   # manager already converted the lead
    assert "STATUS_ID" not in json.loads(upd.calls[1].request.content)["fields"]
    assert get.call_count == 2


@respx.mock
async def test_custom_status_map_and_off() -> None:
    respx.post(f"{HOOK}/crm.lead.list").mock(return_value=httpx.Response(200, json={"result": []}))
    add = respx.post(f"{HOOK}/crm.lead.add").mock(return_value=httpx.Response(200, json={"result": 1}))
    await Bitrix24CRM(HOOK, status_map={"Handoff": "UC_MANAGER"}, backoff_s=0).upsert_lead(_card("Handoff"))
    await Bitrix24CRM(HOOK, status_map={}, backoff_s=0).upsert_lead(_card("Handoff"))
    assert json.loads(add.calls[0].request.content)["fields"]["STATUS_ID"] == "UC_MANAGER"
    assert "STATUS_ID" not in json.loads(add.calls[1].request.content)["fields"]


async def test_progressive_sync_keeps_crm_current(container: Container, llm: ScriptedLLM, crm: MockCRM) -> None:
    container.engine.progressive_crm = True
    llm.answers = [
        make_output("Здравствуйте! Что вас интересует?"),
        make_output("Какой котёл нужен?", intent="buy", product_category="boilers"),
        make_output("Какой котёл нужен?", intent="buy", product_category="boilers"),
    ]
    await say(container, "Здравствуйте")
    assert crm.leads == {}                       # a greeting is not a lead yet
    await say(container, "Нужен котёл")
    (card,) = crm.leads.values()
    assert card["stage"] == "Collecting" and card["fields"]["product_category"] == "boilers"
    assert crm.notifications == []               # progress updates do not disturb the manager
    calls = crm.calls
    await say(container, "ну")                   # nothing new learned, but the conversation in the card is current
    assert crm.calls == calls + 1 and crm.notifications == []
    await say(container, "позовите менеджера")
    (card,) = crm.leads.values()
    assert card["stage"] == "Handoff" and len(crm.notifications) == 1


# ----------------------------------------------------------------------------- disclosure


async def test_first_reply_says_an_assistant_answers(container: Container, llm: ScriptedLLM) -> None:
    rules = Rules.load(ROOT / "config" / "qualification.yaml")
    container.rules.messages.update({k: rules.msg(k) for k in ("ai_disclosure", "ai_disclosure_kk")})
    llm.answers = [make_output("Здравствуйте! Что ищете?"), make_output("Какой именно?", intent="buy",
                                                                       product_category="boilers")]
    await say(container, "Добрый день")
    await say(container, "котёл")
    first, second = sent(container, "telegram")[-2:]
    assert first.startswith("Вам отвечает виртуальный помощник") and first.endswith("Что ищете?")
    assert "виртуальный помощник" not in second
    llm.answers = [make_output("Сәлеметсіз бе!")]
    await say(container, "Сәлеметсіз бе, радиатор керек", chat="kk1")
    assert sent(container, "telegram")[-1].startswith("Сізге Altay Santeh Opt виртуалды көмекшісі")


# ----------------------------------------------------------------------------- WhatsApp app takeover


def _echo(to: str, mid: str, body: str) -> dict:
    return {"entry": [{"changes": [{"field": "smb_message_echoes", "value": {
        "messaging_product": "whatsapp", "metadata": {"phone_number_id": "PNID"},
        "message_echoes": [{"from": "77170000000", "to": to, "id": mid, "timestamp": "1765000000",
                            "type": "text", "text": {"body": body}}]}}]}]}


def test_parse_echoes() -> None:
    assert parse_echoes(_echo("77011112233", "wamid.E1", "Добрый день, это Арман")) == [
        ("77011112233", "wamid.E1", "Добрый день, это Арман")]
    assert parse_echoes({"entry": [{"changes": [{"field": "messages", "value": {}}]}]}) == []


async def test_manager_reply_from_app_stops_the_agent(settings: Settings, container: Container,
                                                      llm: ScriptedLLM) -> None:
    llm.answers = [make_output("Какой котёл нужен?", intent="buy", product_category="boilers")]
    r = await say(container, "Нужен котёл", chat="77011112233", channel="whatsapp", phone="+77011112233")
    assert r.state == "Collecting"
    app = create_app(settings, container)
    raw = json.dumps(_echo("77011112233", "wamid.E1", "Здравствуйте, я менеджер Арман")).encode()
    sig = "sha256=" + hmac.new(b"app-secret", raw, hashlib.sha256).hexdigest()
    async with (app.router.lifespan_context(app),
                httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as cl):
        for _ in range(2):  # the same echo twice
            resp = await cl.post("/webhooks/whatsapp", content=raw,
                                 headers={"X-Hub-Signature-256": sig, "Content-Type": "application/json"})
            assert resp.status_code == 200
    before = len(sent(container, "whatsapp"))
    r2 = await say(container, "А когда привезёте?", chat="77011112233", channel="whatsapp", phone="+77011112233")
    assert r2.state == "Handoff" and r2.reply is None
    assert len(sent(container, "whatsapp")) == before   # the agent stays silent, the manager leads


# ----------------------------------------------------------------------------- channel parity


async def test_same_dialogue_same_result_in_telegram_and_whatsapp(container: Container, llm: ScriptedLLM,
                                                                  crm: MockCRM) -> None:
    def script() -> list:
        return [make_output("Куда доставить?", intent="buy", product_category="boilers",
                            product_details="газовый котёл 24 кВт"),
                make_output("Оставьте номер?", intent="buy", city="Астана", fulfilment="delivery")]

    results = {}
    for channel, chat, phone in (("telegram", "tg1", None), ("whatsapp", "77015550000", "+77015550000")):
        llm.answers = script()
        await say(container, "Нужен газовый котёл 24 кВт", chat=chat, channel=channel, phone=phone)
        r = await say(container, "Астана, доставка", chat=chat, channel=channel, phone=phone)
        if channel == "telegram":
            llm.answers = [make_output("Спасибо", intent="buy")]
            r = await say(container, "87015550000", chat=chat, channel=channel)
        results[channel] = r
    tg, wa = results["telegram"], results["whatsapp"]
    assert tg.state == wa.state == "Confirming"
    for f in ("intent", "product_category", "product_details", "city", "fulfilment", "phone"):
        assert tg.fields[f] == wa.fields[f], f
    assert tg.reply == wa.reply                      # the same confirmation card in both messengers


def test_quantity_from_text() -> None:
    r = Rules.load(ROOT / "profiles" / "building_materials" / "qualification.yaml")
    assert r.quantity_in("Нужен цемент М500, 40 мешков") == "40 мешков"
    assert r.quantity_in("газоблок 600×300×200, 2 куба") == "2 куба"
    assert r.quantity_in("арматура 12 мм, 1,5 тонны") == "1.5 тонны"
    assert r.quantity_in("радиатор на 10 секций") == ""          # a parameter, not an amount
    assert r.quantity_in("2 шт и 3 мешка") == ""                 # several amounts: not guessed


async def test_building_materials_profile_dialogue(tmp_path: Path) -> None:
    from leadagent.channels.base import CollectingSender
    from leadagent.container import build_container
    from leadagent.core.engine import EngineOptions
    from leadagent.db.session import create_all
    from leadagent.queue import MemoryQueue
    from leadagent.retrieval.embed import HashEmbedder
    from leadagent.retrieval.ingest import ingest
    from leadagent.retrieval.store import KnowledgeStore
    from tests.conftest import make_settings

    prof = ROOT / "profiles" / "building_materials"
    settings = make_settings(tmp_path, qualification_config=str(prof / "qualification.yaml"), kb_dir=str(prof / "kb"))
    llm = ScriptedLLM([
        make_output("Здравствуйте! Цемент М500 есть, 3 400 тг за мешок. Куда привезти?", intent="buy",
                    product_category="cement_mixes", product_details="цемент М500"),
        make_output("Принято.", intent="buy", city="Косшы"),
    ])
    crm = MockCRM()
    c = build_container(settings, llm=llm, embedder=HashEmbedder(), store=KnowledgeStore.connect(), crm=crm,
                        queue=MemoryQueue(), senders={"whatsapp": CollectingSender("whatsapp")},
                        options=EngineOptions(llm_timeout_s=5))
    if not settings.is_sqlite():
        from leadagent.db.models import Base
        async with c.db_engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
    await create_all(c.db_engine)
    rep = await ingest(prof / "kb", c.store, c.embedder, alias=settings.kb_alias, categories=c.rules.categories,
                       min_pass_rate=0.0, version="t")
    assert rep.ok and rep.products > 20
    r1 = await say(c, "Нужен цемент М500, 40 мешков", chat="77019990011", channel="whatsapp", phone="+77019990011")
    assert r1.fields["quantity"] == "40 мешков" and r1.fields["phone"] == "+77019990011"
    assert not any(f.startswith("blocked:") for f in r1.flags), r1.flags     # the price is in the price list
    assert "Вам отвечает виртуальный помощник СтройДемо" in sent(c, "whatsapp")[0]
    r2 = await say(c, "В Косшы, доставка манипулятором", chat="77019990011", channel="whatsapp",
                   phone="+77019990011")
    assert r2.state == "Confirming" and r2.fields["fulfilment"] == "delivery"
    assert "40 мешков" in (r2.reply or "")
    await c.close()


async def test_two_telegram_chats_with_the_same_message_numbers(container: Container, llm: ScriptedLLM) -> None:
    """Telegram numbers messages inside each chat, so chat A and chat B both have a message 1."""
    from leadagent.channels.telegram import parse_update
    from leadagent.core.service import store_inbound

    llm.answers = [make_output("Какой котёл нужен?", intent="buy", product_category="boilers") for _ in range(2)]
    for chat in (1001, 1002):
        update = {"update_id": chat, "message": {"message_id": 1, "date": 1765000000, "text": "Нужен котёл",
                                                 "chat": {"id": chat, "type": "private"},
                                                 "from": {"id": chat, "is_bot": False, "first_name": "Ерлан"}}}
        inbound = parse_update(update)
        assert inbound is not None
        async with container.sessionmaker() as s:
            msg = await store_inbound(s, inbound)
            await s.commit()
        assert msg is not None, f"message of chat {chat} was dropped as a duplicate"
        result = await container.engine.handle_message(msg.id)
        assert result.reply
    assert len(container.senders["telegram"].sent) == 2  # type: ignore[attr-defined]


async def test_redelivered_message_is_ignored(container: Container, llm: ScriptedLLM, crm: MockCRM) -> None:
    """A channel that delivers the same update twice must not get a second reply or a second lead."""
    from leadagent.channels.telegram import parse_update
    from leadagent.core.service import accept_inbound, redeliver_last

    llm.answers = [make_output("Какой котёл нужен?", intent="buy", product_category="boilers")]
    update = {"update_id": 7, "message": {"message_id": 5, "date": 1765000000, "text": "Нужен котёл",
                                          "chat": {"id": 2001, "type": "private"},
                                          "from": {"id": 2001, "is_bot": False, "first_name": "Ерлан"}}}
    inbound = parse_update(update)
    assert inbound is not None
    message_id = await accept_inbound(container.sessionmaker, container.queue, inbound)
    assert message_id is not None
    await container.engine.handle_message(message_id)
    assert len(container.senders["telegram"].sent) == 1  # type: ignore[attr-defined]
    assert await accept_inbound(container.sessionmaker, container.queue, inbound) is None  # same update again

    report = await redeliver_last(container.sessionmaker, container.queue, "telegram", "2001")
    assert report["ignored"] is True
    assert report["messages_before"] == report["messages_after"]
    assert report["leads_before"] == report["leads_after"] == 1
    assert len(container.senders["telegram"].sent) == 1  # type: ignore[attr-defined]
