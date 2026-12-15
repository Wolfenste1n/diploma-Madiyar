from __future__ import annotations

import hashlib
import hmac
import json
from datetime import datetime, timedelta

import httpx
import pytest
import respx

from leadagent.channels.base import InboundMessage, OutboundMessage
from leadagent.channels.telegram import (
    TelegramClient,
    TelegramError,
    TelegramPoller,
    TelegramSender,
    parse_update,
)
from leadagent.channels.whatsapp import (
    WhatsAppError,
    WhatsAppSender,
    parse_webhook,
    verify_signature,
    verify_subscription,
    window_open,
)

TG = "https://api.telegram.org/botTOKEN"


def tg_update(update_id: int, **message: object) -> dict:
    base = {"message_id": 10 + update_id, "date": 1765000000, "chat": {"id": 555, "type": "private"},
            "from": {"id": 555, "is_bot": False, "first_name": "Ерлан", "last_name": "К."}}
    base.update(message)
    return {"update_id": update_id, "message": base}


# ----------------------------------------------------------------------------- Telegram


def test_parse_text_update() -> None:
    msg = parse_update(tg_update(1, text="Нужен котёл"))
    assert msg is not None
    assert (msg.channel, msg.chat_id, msg.message_id, msg.text, msg.name) == ("telegram", "555", "555:11", "Нужен котёл", "Ерлан К.")
    assert msg.sent_at is not None


def test_parse_own_contact_and_foreign_contact() -> None:
    own = parse_update(tg_update(2, contact={"phone_number": "+77011234567", "user_id": 555}))
    assert own is not None and own.kind == "contact" and own.phone == "+77011234567"
    assert "+77011234567" in own.text
    foreign = parse_update(tg_update(3, contact={"phone_number": "+77770000000", "user_id": 999}))
    assert foreign is not None and foreign.phone is None


def test_parse_photo_group_and_bot() -> None:
    photo = parse_update(tg_update(4, photo=[{"file_id": "x"}], caption="вот такой радиатор"))
    assert photo is not None and photo.kind == "unsupported" and photo.text == "вот такой радиатор"
    group = tg_update(5, text="hi")
    group["message"]["chat"]["type"] = "group"
    assert parse_update(group) is None
    bot = tg_update(6, text="hi")
    bot["message"]["from"]["is_bot"] = True
    assert parse_update(bot) is None
    assert parse_update({"update_id": 7, "edited_message": {}}) is None


@respx.mock
async def test_sender_payloads() -> None:
    route = respx.post(f"{TG}/sendMessage").mock(return_value=httpx.Response(200, json={"ok": True, "result": {"message_id": 99}}))
    sender = TelegramSender(TelegramClient("TOKEN"))
    mid = await sender.send(OutboundMessage(chat_id="555", text="Оставьте номер", ask_phone=True))
    assert mid == "555:99"  # Telegram numbers messages per chat
    body = json.loads(route.calls[0].request.content)
    assert body["reply_markup"]["keyboard"][0][0]["request_contact"] is True
    await sender.send(OutboundMessage(chat_id="555", text="x" * 5000))
    body = json.loads(route.calls[1].request.content)
    assert len(body["text"]) == 4096 and body["reply_markup"] == {"remove_keyboard": True}


@respx.mock
async def test_api_error_is_raised() -> None:
    respx.post(f"{TG}/sendMessage").mock(return_value=httpx.Response(
        429, json={"ok": False, "error_code": 429, "description": "Too Many Requests", "parameters": {"retry_after": 3}}))
    with pytest.raises(TelegramError, match="retry_after=3"):
        await TelegramClient("TOKEN").call("sendMessage", {"chat_id": 1, "text": "x"})


@respx.mock
async def test_poller_moves_offset_and_persists(tmp_path) -> None:  # type: ignore[no-untyped-def]
    respx.post(f"{TG}/getUpdates").mock(side_effect=[
        httpx.Response(200, json={"ok": True, "result": [tg_update(100, text="a"), tg_update(101, text="b")]}),
        httpx.Response(200, json={"ok": True, "result": []}),
    ])
    got: list[InboundMessage] = []

    async def handle(m: InboundMessage) -> None:
        got.append(m)

    offset_file = tmp_path / "offset.txt"
    poller = TelegramPoller(TelegramClient("TOKEN"), handle, poll_timeout=1, offset_file=str(offset_file))
    assert await poller.poll_once() == 2
    assert [m.text for m in got] == ["a", "b"]
    assert poller.offset == 102 and offset_file.read_text() == "102"
    await poller.poll_once()
    sent_offset = json.loads(respx.calls[-1].request.content)["offset"]
    assert sent_offset == 102
    again = TelegramPoller(TelegramClient("TOKEN"), handle, offset_file=str(offset_file))
    assert again.offset == 102


# ----------------------------------------------------------------------------- WhatsApp


def wa_payload(*messages: dict) -> dict:
    return {"object": "whatsapp_business_account", "entry": [{"id": "1", "changes": [{"field": "messages", "value": {
        "messaging_product": "whatsapp", "metadata": {"phone_number_id": "PNID"},
        "contacts": [{"wa_id": "77011234567", "profile": {"name": "Айгуль"}}],
        "messages": list(messages)}}]}]}


def test_signature() -> None:
    body = b'{"a":1}'
    sig = "sha256=" + hmac.new(b"secret", body, hashlib.sha256).hexdigest()
    assert verify_signature("secret", body, sig)
    assert not verify_signature("secret", body + b" ", sig)
    assert not verify_signature("secret", body, None)
    assert not verify_signature("", body, sig)


def test_subscription_check() -> None:
    ok = {"hub.mode": "subscribe", "hub.verify_token": "t", "hub.challenge": "123"}
    assert verify_subscription(ok, "t") == "123"
    assert verify_subscription({**ok, "hub.verify_token": "x"}, "t") is None
    assert verify_subscription(ok, None) is None


def test_parse_webhook_messages() -> None:
    payload = wa_payload(
        {"from": "77011234567", "id": "wamid.1", "timestamp": "1765000000", "type": "text", "text": {"body": "Есть бойлер?"}},
        {"from": "77011234567", "id": "wamid.2", "timestamp": "1765000001", "type": "image", "image": {"caption": "вот"}},
        {"from": "77011234567", "id": "wamid.3", "timestamp": "1765000002", "type": "interactive",
         "interactive": {"type": "button_reply", "button_reply": {"id": "y", "title": "Да"}}},
    )
    msgs = parse_webhook(payload)
    assert [m.kind for m in msgs] == ["text", "unsupported", "text"]
    assert msgs[0].name == "Айгуль" and msgs[0].phone == "+77011234567" and msgs[0].text == "Есть бойлер?"
    assert msgs[1].text == "вот" and msgs[2].text == "Да"


def test_status_updates_are_ignored() -> None:
    payload = {"entry": [{"changes": [{"value": {"statuses": [{"id": "wamid.9", "status": "delivered"}]}}]}]}
    assert parse_webhook(payload) == []


@respx.mock
async def test_whatsapp_sender() -> None:
    url = "https://graph.facebook.com/v23.0/PNID/messages"
    route = respx.post(url).mock(return_value=httpx.Response(200, json={"messages": [{"id": "wamid.out"}]}))
    sender = WhatsAppSender("TOKEN", "PNID")
    assert await sender.send(OutboundMessage(chat_id="77011234567", text="Здравствуйте")) == "wamid.out"
    req = route.calls[0].request
    assert req.headers["Authorization"] == "Bearer TOKEN"
    body = json.loads(req.content)
    assert body["to"] == "77011234567" and body["text"]["body"] == "Здравствуйте"
    await sender.typing("77011234567", reply_to="wamid.1")
    assert json.loads(route.calls[1].request.content)["typing_indicator"] == {"type": "text"}


@respx.mock
async def test_whatsapp_error() -> None:
    respx.post("https://graph.facebook.com/v23.0/PNID/messages").mock(
        return_value=httpx.Response(400, json={"error": {"code": 131047, "message": "Re-engagement message"}}))
    with pytest.raises(WhatsAppError, match="131047"):
        await WhatsAppSender("TOKEN", "PNID").send(OutboundMessage(chat_id="1", text="x"))


def test_service_window() -> None:
    now = datetime(2026, 12, 10, 12, 0)
    assert window_open(now - timedelta(hours=23), now)
    assert not window_open(now - timedelta(hours=25), now)
    assert not window_open(None, now)
