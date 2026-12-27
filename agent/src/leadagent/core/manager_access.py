"""Who is a manager in Telegram: accounts from the settings plus those who logged in with a code."""

from __future__ import annotations

import hmac
import logging
import time
from collections import defaultdict
from collections.abc import Callable
from pathlib import Path

from leadagent.core.notify import manager_ids

log = logging.getLogger(__name__)

MIN_CODE = 8          # a shorter code can be guessed in hours, so /login stays off
MAX_ATTEMPTS = 5      # wrong codes from one chat ...
ATTEMPT_WINDOW_S = 3600.0


class LoginAlarm:
    """Several failed logins within an hour, from whatever chats or addresses: the managers are told, once an hour."""

    def __init__(self, limit: int = 3, window_s: float = ATTEMPT_WINDOW_S, clock: Callable[[], float] = time.monotonic) -> None:
        self.limit, self.window_s, self._clock = limit, window_s, clock
        self._failed: list[float] = []
        self._told: float | None = None

    def failed(self) -> int:
        """Counts one more failure. Returns their number when it is time to tell the managers, otherwise 0."""
        now = self._clock()
        self._failed = [t for t in self._failed if now - t < self.window_s][-999:] + [now]
        if len(self._failed) < self.limit or (self._told is not None and now - self._told < self.window_s):
            return 0
        self._told = now
        return len(self._failed)


class ManagerAccess:
    def __init__(self, fixed: str | int | None, code: str, path: Path, clock: Callable[[], float] = time.monotonic) -> None:
        self.fixed = set(manager_ids(fixed))  # from the settings: always allowed, cannot be removed from the chat
        self.path = path
        self.code = code if len(code) >= MIN_CODE else ""
        if code and not self.code:
            log.error("MANAGER_LOGIN_CODE is shorter than %d characters: /login is switched off", MIN_CODE)
        self._clock = clock
        self._wrong: defaultdict[str, list[float]] = defaultdict(list)
        self.ids = self.fixed | (set(manager_ids(path.read_text())) if path.is_file() else set())

    def _save(self) -> bool:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(",".join(sorted(self.ids - self.fixed)))
            return True
        except OSError as exc:
            log.error("the list of managers was not saved: %s", exc)
            return False

    def login(self, chat_id: str, code: str) -> bool:
        """The limit is per chat: a common one would let a stranger lock the managers out."""
        now = self._clock()
        self._wrong[chat_id] = [t for t in self._wrong[chat_id] if now - t < ATTEMPT_WINDOW_S]
        if not self.code or len(self._wrong[chat_id]) >= MAX_ATTEMPTS:
            return False
        if not hmac.compare_digest(code.encode(), self.code.encode()):
            self._wrong[chat_id].append(now)
            log.warning("wrong manager code from chat ***%s (%d)", chat_id[-3:], len(self._wrong[chat_id]))
            return False
        self._wrong.pop(chat_id, None)
        self.ids.add(chat_id)
        self._save()
        return True

    def logout(self, chat_id: str) -> bool:
        """False for an account from the settings: it would go on getting the notes."""
        if chat_id in self.fixed:
            return False
        self.ids.discard(chat_id)
        self._save()
        return True

    def listing(self) -> str:
        return "Менеджеры бота:\n" + "\n".join(
            f"***{i[-4:]}" + (" (из настроек)" if i in self.fixed else "") for i in sorted(self.ids))

    def kick(self, tail: str) -> str:
        found = [i for i in self.ids if len(tail) >= 4 and i.endswith(tail)]
        if len(found) != 1:
            return "Укажите последние 4 цифры номера из /managers: /kick <цифры>"
        if found[0] in self.fixed:
            return "Этот менеджер задан в настройках сервера, убрать его можно только там."
        self.logout(found[0])
        return f"Менеджер ***{tail} отключён. Смените код входа MANAGER_LOGIN_CODE, если он его знает."
