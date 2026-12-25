"""Telegram Bot API: long polling for incoming updates and a sender.

Long polling needs no public address, so the home server can stay behind the
router without open ports. Only one poller may run per bot token.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

from leadagent.channels.base import InboundMessage, OutboundMessage

log = logging.getLogger(__name__)

MAX_TEXT = 4096


MAX_UPDATE_ATTEMPTS = 3


class TelegramError(RuntimeError):
    """`code` is Telegram's error code; without it the request did not get an answer (network)."""

    def __init__(self, message: str, code: int | None = None) -> None:
        super().__init__(message)
        self.code = code

    @property
    def permanent(self) -> bool:
        """The same request will fail again: the customer blocked the bot, the chat does not exist."""
        return self.code in (400, 403, 404)


def _is_outage(exc: Exception) -> bool:
    """The network, the database or the queue is down: the update must wait, it is not at fault."""
    from redis.exceptions import RedisError
    from sqlalchemy.exc import DataError, DBAPIError, IntegrityError, ProgrammingError

    if isinstance(exc, TelegramError):
        return not exc.permanent
    if isinstance(exc, (DataError, IntegrityError, ProgrammingError)):
        return False
    # PostgreSQL that is starting or overloaded answers with asyncpg's own errors, not wrapped by SQLAlchemy.
    return isinstance(exc, (OSError, DBAPIError, RedisError)) or type(exc).__module__.split(".")[0] == "asyncpg"


class TelegramClient:
    def __init__(self, token: str, *, api_base: str = "https://api.telegram.org",
                 http: httpx.AsyncClient | None = None) -> None:
        if not token:
            raise ValueError("TELEGRAM_BOT_TOKEN is not set")
        self.base = f"{api_base.rstrip('/')}/bot{token}"
        self._http = http or httpx.AsyncClient(timeout=httpx.Timeout(10.0, read=60.0))

    async def call(self, method: str, payload: dict[str, Any], timeout: float | None = None) -> Any:
        try:
            resp = await self._http.post(f"{self.base}/{method}", json=payload,
                                         timeout=httpx.USE_CLIENT_DEFAULT if timeout is None else timeout)
        except httpx.HTTPError as exc:
            raise TelegramError(f"{method}: {exc.__class__.__name__}") from exc
        data = resp.json() if resp.content else {}
        if not data.get("ok"):
            retry = (data.get("parameters") or {}).get("retry_after")
            raise TelegramError(f"{method}: {data.get('error_code')} {data.get('description')}"
                                + (f" retry_after={retry}" if retry else ""), code=data.get("error_code"))
        return data.get("result")

    async def call_file(self, method: str, data: dict[str, Any], field: str, path: str) -> Any:
        """Upload a file (multipart/form-data), e.g. sendDocument."""
        content = Path(path).read_bytes()
        try:
            resp = await self._http.post(f"{self.base}/{method}", data=data,
                                         files={field: (Path(path).name, content)}, timeout=60.0)
        except httpx.HTTPError as exc:
            raise TelegramError(f"{method}: {exc.__class__.__name__}") from exc
        payload = resp.json() if resp.content else {}
        if not payload.get("ok"):
            raise TelegramError(f"{method}: {payload.get('error_code')} {payload.get('description')}",
                                code=payload.get("error_code"))
        return payload.get("result")

    async def get_updates(self, offset: int | None, timeout: int = 25) -> list[dict[str, Any]]:
        payload: dict[str, Any] = {"timeout": timeout, "allowed_updates": ["message"]}
        if offset is not None:
            payload["offset"] = offset
        return await self.call("getUpdates", payload, timeout=timeout + 10) or []

    async def delete_webhook(self) -> None:
        await self.call("deleteWebhook", {"drop_pending_updates": False})

    async def get_me(self) -> dict[str, Any]:
        return await self.call("getMe", {})

    async def close(self) -> None:
        await self._http.aclose()


class TelegramSender:
    channel = "telegram"

    def __init__(self, client: TelegramClient) -> None:
        self.client = client

    async def send(self, msg: OutboundMessage) -> str | None:
        payload: dict[str, Any] = {"chat_id": msg.chat_id, "text": msg.text[:MAX_TEXT]}
        if msg.ask_phone:
            payload["reply_markup"] = {
                "keyboard": [[{"text": "Отправить номер", "request_contact": True}]],
                "one_time_keyboard": True,
                "resize_keyboard": True,
            }
        elif msg.choices:
            rows: list[list[dict[str, str]]] = []
            row: list[dict[str, str]] = []
            for choice in msg.choices:
                row.append({"text": choice[:64]})
                if len(row) == 3 or len(" ".join(c["text"] for c in row)) > 24:
                    rows, row = [*rows, row], []
            payload["reply_markup"] = {"keyboard": [*rows, row] if row else rows, "one_time_keyboard": True, "resize_keyboard": True}
        else:
            payload["reply_markup"] = {"remove_keyboard": True}
        result = await self.client.call("sendMessage", payload)
        if not isinstance(result, dict) or result.get("message_id") is None:
            return None
        # Telegram numbers messages per chat, so the chat id is part of the stored id.
        return f"{msg.chat_id}:{result['message_id']}"

    async def send_document(self, chat_id: str, path: str, caption: str = "") -> str | None:
        data = {"chat_id": chat_id}
        if caption:
            data["caption"] = caption[:1024]
        result = await self.client.call_file("sendDocument", data, "document", path)
        return f"{chat_id}:{result['message_id']}" if isinstance(result, dict) and "message_id" in result else None

    async def copy_message(self, chat_id: str, from_chat_id: str, message_id: int) -> None:
        await self.client.call("copyMessage", {"chat_id": chat_id, "from_chat_id": from_chat_id, "message_id": message_id})

    async def typing(self, chat_id: str, reply_to: str | None = None) -> None:
        try:
            await self.client.call("sendChatAction", {"chat_id": chat_id, "action": "typing"})
        except TelegramError as exc:
            log.debug("typing indicator failed: %s", exc)


def parse_update(update: dict[str, Any]) -> InboundMessage | None:
    """Turn a Telegram update into an InboundMessage. Returns None for updates we ignore."""
    msg = update.get("message")
    if not msg:
        return None
    chat = msg.get("chat") or {}
    if chat.get("type") != "private":
        return None
    sender = msg.get("from") or {}
    if sender.get("is_bot"):
        return None
    name = " ".join(p for p in [sender.get("first_name"), sender.get("last_name")] if p) or None
    base = dict(
        channel="telegram",
        chat_id=str(chat["id"]),
        message_id=f"{chat['id']}:{msg['message_id']}",  # message ids are unique only inside one chat
        name=name,
        sent_at=datetime.fromtimestamp(msg.get("date", 0), UTC).replace(tzinfo=None) if msg.get("date") else None,
        raw={"update_id": update.get("update_id")},
    )
    if "text" in msg:
        return InboundMessage(text=msg["text"], kind="text", **base)  # type: ignore[arg-type]
    if "contact" in msg:
        contact = msg["contact"]
        own = contact.get("user_id") in (None, sender.get("id"))
        phone = contact.get("phone_number") if own else None
        text = f"Мой номер: {phone}" if phone else ""
        return InboundMessage(text=text, kind="contact", phone=phone, **base)  # type: ignore[arg-type]
    caption = msg.get("caption") or ""
    if any(k in msg for k in ("sticker", "voice", "video_note", "animation", "audio")):
        return InboundMessage(text=caption, kind="media", **base)  # type: ignore[arg-type]  # not a specification
    return InboundMessage(text=caption, kind="unsupported", **base)  # type: ignore[arg-type]


class TelegramPoller:
    """Reads updates with getUpdates and hands each message to `handle`."""

    def __init__(self, client: TelegramClient, handle: Callable[[InboundMessage], Awaitable[Any]], *,
                 poll_timeout: int = 25, offset_file: str | None = "data/telegram_offset.txt") -> None:
        self.client = client
        self.handle = handle
        self.poll_timeout = poll_timeout
        self.offset_path = Path(offset_file) if offset_file else None
        self.offset: int | None = self._load_offset()
        self._stop = asyncio.Event()
        self._failures: dict[int, int] = {}

    def _load_offset(self) -> int | None:
        if self.offset_path and self.offset_path.exists():
            try:
                return int(self.offset_path.read_text().strip())
            except ValueError:
                return None
        return None

    def _save_offset(self) -> None:
        if self.offset_path and self.offset is not None:
            self.offset_path.parent.mkdir(parents=True, exist_ok=True)
            self.offset_path.write_text(str(self.offset))

    def stop(self) -> None:
        self._stop.set()

    async def poll_once(self) -> int:
        updates = await self.client.get_updates(self.offset, timeout=self.poll_timeout)
        for update in updates:
            update_id = int(update["update_id"])
            try:
                inbound = parse_update(update)
                if inbound is not None:
                    await self.handle(inbound)
            except Exception as exc:
                # One bad update (the customer blocked the bot, data the database rejects) must not stop
                # the messages of everybody else. An outage is different: then the update waits.
                tries = self._failures[update_id] = self._failures.get(update_id, 0) + 1
                skip = isinstance(exc, TelegramError) and exc.permanent
                if not skip and (_is_outage(exc) or tries < MAX_UPDATE_ATTEMPTS):
                    raise
                log.error("telegram update %s skipped after %d attempts: %s: %s", update_id, tries,
                          exc.__class__.__name__, str(exc).split("\n")[0][:200])
            self._failures.pop(update_id, None)
            self.offset = update_id + 1
            self._save_offset()
        return len(updates)

    async def run(self) -> None:
        await self.client.delete_webhook()
        log.info("telegram polling started")
        delay = 1.0
        while not self._stop.is_set():
            try:
                await self.poll_once()
                delay = 1.0
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # network, Telegram or database error: wait and try again
                log.warning("telegram polling error: %s: %s (retry in %.0fs)", exc.__class__.__name__, exc, delay)
                await asyncio.sleep(delay)
                delay = min(delay * 2, 60)
