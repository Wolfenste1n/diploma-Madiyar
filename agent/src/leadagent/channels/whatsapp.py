"""WhatsApp Business Platform (Cloud API): webhook parsing, signature check and sender.

Replies are free-form text inside the 24-hour customer service window. Outside
the window only approved templates can be sent; the follow-up job therefore
skips WhatsApp chats whose window has closed.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx

from leadagent.channels.base import InboundMessage, OutboundMessage

log = logging.getLogger(__name__)

SERVICE_WINDOW = timedelta(hours=24)
MAX_TEXT = 4096


class WhatsAppError(RuntimeError):
    pass


def verify_signature(app_secret: str, raw_body: bytes, header: str | None) -> bool:
    """Check X-Hub-Signature-256 ("sha256=<hex>") against the app secret."""
    if not app_secret or not header or not header.startswith("sha256="):
        return False
    expected = hmac.new(app_secret.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header.removeprefix("sha256="))


def verify_subscription(params: dict[str, str], verify_token: str | None) -> str | None:
    """Answer Meta's GET verification request. Returns the challenge or None."""
    if (verify_token and params.get("hub.mode") == "subscribe"
            and hmac.compare_digest(params.get("hub.verify_token", ""), verify_token)):
        return params.get("hub.challenge", "")
    return None


def parse_webhook(payload: dict[str, Any]) -> list[InboundMessage]:
    out: list[InboundMessage] = []
    for entry in payload.get("entry") or []:
        for change in entry.get("changes") or []:
            value = change.get("value") or {}
            names = {c.get("wa_id"): (c.get("profile") or {}).get("name") for c in value.get("contacts") or []}
            for msg in value.get("messages") or []:
                wa_id = str(msg.get("from", ""))
                ts = msg.get("timestamp")
                base = dict(
                    channel="whatsapp",
                    chat_id=wa_id,
                    message_id=str(msg.get("id")),
                    name=names.get(wa_id),
                    phone="+" + wa_id if wa_id.isdigit() else None,
                    sent_at=datetime.fromtimestamp(int(ts), UTC).replace(tzinfo=None) if ts else None,
                    raw={"type": msg.get("type")},
                )
                mtype = msg.get("type")
                if mtype == "text":
                    out.append(InboundMessage(text=(msg.get("text") or {}).get("body", ""), **base))  # type: ignore[arg-type]
                elif mtype == "interactive":
                    inter = msg.get("interactive") or {}
                    reply = inter.get("button_reply") or inter.get("list_reply") or {}
                    out.append(InboundMessage(text=reply.get("title", ""), **base))  # type: ignore[arg-type]
                elif mtype == "button":
                    out.append(InboundMessage(text=(msg.get("button") or {}).get("text", ""), **base))  # type: ignore[arg-type]
                else:
                    caption = ((msg.get(mtype) or {}) if mtype else {}).get("caption", "")
                    out.append(InboundMessage(text=caption, kind="unsupported", **base))  # type: ignore[arg-type]
    return out


class WhatsAppSender:
    channel = "whatsapp"

    def __init__(self, token: str, phone_number_id: str, *, api_version: str = "v23.0",
                 graph_base: str = "https://graph.facebook.com", http: httpx.AsyncClient | None = None) -> None:
        if not token or not phone_number_id:
            raise ValueError("WHATSAPP_TOKEN and WHATSAPP_PHONE_NUMBER_ID must be set")
        self.url = f"{graph_base.rstrip('/')}/{api_version}/{phone_number_id}/messages"
        self.token = token
        self._http = http or httpx.AsyncClient(timeout=20)

    async def _post(self, payload: dict[str, Any]) -> dict[str, Any]:
        try:
            resp = await self._http.post(self.url, json=payload, headers={"Authorization": f"Bearer {self.token}"})
        except httpx.HTTPError as exc:
            raise WhatsAppError(exc.__class__.__name__) from exc
        data = resp.json() if resp.content else {}
        if resp.status_code != 200:
            err = data.get("error") or {}
            raise WhatsAppError(f"http {resp.status_code}: {err.get('code')} {err.get('message')}")
        return data

    async def send(self, msg: OutboundMessage) -> str | None:
        text = msg.text[:MAX_TEXT]
        data = await self._post({
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": msg.chat_id,
            "type": "text",
            "text": {"preview_url": False, "body": text},
        })
        messages = data.get("messages") or [{}]
        return messages[0].get("id")

    async def typing(self, chat_id: str, reply_to: str | None = None) -> None:
        """Mark the customer's message as read and show the typing indicator."""
        if not reply_to:
            return
        try:
            await self._post({"messaging_product": "whatsapp", "status": "read", "message_id": reply_to,
                              "typing_indicator": {"type": "text"}})
        except WhatsAppError as exc:
            log.debug("typing indicator failed: %s", exc)


def window_open(last_inbound_at: datetime | None, now: datetime) -> bool:
    return last_inbound_at is not None and now - last_inbound_at < SERVICE_WINDOW


def parse_echoes(payload: dict[str, Any]) -> list[tuple[str, str, str]]:
    """Messages a manager sent from the WhatsApp Business app on a coexistence number
    (webhook field "smb_message_echoes"). Returns (customer wa_id, message id, text)."""
    out: list[tuple[str, str, str]] = []
    for entry in payload.get("entry") or []:
        for change in entry.get("changes") or []:
            if change.get("field") != "smb_message_echoes":
                continue
            value = change.get("value") or {}
            for m in value.get("message_echoes") or []:
                to, mid = str(m.get("to") or ""), str(m.get("id") or "")
                if not to or not mid:
                    continue
                kind = m.get("type") or "text"
                body = ((m.get("text") or {}).get("body") if kind == "text"
                        else (m.get(kind) or {}).get("caption") or f"[{kind}]")
                out.append((to, mid, str(body or "")))
    return out
