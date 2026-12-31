"""Processing of one incoming message: the agent core (docs/07, sections 7.6 and 7.7).

The model suggests a reply and lead fields; code validates them, decides the
state transition, writes the CRM and sends the reply.
"""

from __future__ import annotations

import asyncio
import logging
import re
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from leadagent.channels.base import ChannelSender, OutboundMessage
from leadagent.core import spelling, textutil
from leadagent.core.card_fields import CardFields
from leadagent.core.cards import confirmation_text
from leadagent.core.crm_sync import CrmSyncService
from leadagent.core.guardrails import check_reply, strip_internal
from leadagent.core.lead_schema import (
    LEAD_FIELDS,
    SCHEMA_VERSION,
    LeadFields,
    ModelOutput,
    OutputError,
    output_schema,
    parse_model_output,
)
from leadagent.core.notify import ManagerNotifier
from leadagent.core.person import PERSON_OFFER, asks_for_person, worth_asking
from leadagent.core.phrases import (
    _ABOUT_ORDER_RE,
    _ACCEPTED_RE,
    _ADVICE_RE,
    _ALSO_RE,
    _ASK_RE,
    _ASKS_SIZE_RE,
    _BUT_RE,
    _BYE_RE,
    _CANCEL_RE,
    _CHOICE_RE,
    _COMPANY_MARK_RE,
    _CORRECTS_RE,
    _FILLER_RE,
    _MESSENGER_RE,
    _NEED_WORDS_RE,
    _NO_CALL_RE,
    _NOT_READY_RE,
    _OLD_ROOF_RE,
    _ONLY_ACK_RE,
    _REFUSES_TO_SAY_RE,
    _SAME_AGAIN_RE,
    _WHEN_CALL_RE,
    _WILL_ANSWER_RE,
    _WISH_RE,
    ADDITION_PASSED,
    FILE_NOT_FORWARDED,
    GAVE_UP,
    IN_OWN_WORDS,
    MAX_ASKS,
    NOT_CLEAR,
    PHONE_INCOMPLETE,
    PROGRESS_FIELDS,
    REMINDER_ANSWER_HOURS,
    RETRY_AFTER_ERROR,
    SAME_AGAIN,
    SAME_UNKNOWN,
    TOO_MANY,
    WHAT_TO_FIX,
    _kazakh_text_ok,
    _own_gender,
)
from leadagent.core.prompt import (
    PROMPT_VERSION,
    TurnContext,
    build_messages,
    new_canary,
    retry_message,
    trim_history,
)
from leadagent.core.rules import NUMBER_WORDS, UNIT_RE, Rules
from leadagent.core.state_machine import FINAL_STATES, Event, InvalidTransition, State, can, next_state
from leadagent.core.turn import EngineOptions, QuietPause, Said, TurnResult, _LLMOutcome, _Turn
from leadagent.db.models import Contact, Conversation, CrmSync, Handoff, Lead, LlmTrace, Message
from leadagent.llm.base import ChatMessage, LLMClient, LLMResult
from leadagent.retrieval.retriever import Retriever
from leadagent.retrieval.store import Chunk
from leadagent.timeutil import utcnow

log = logging.getLogger(__name__)

LIMIT_WINDOW = timedelta(hours=1)  # MAX_MESSAGES_PER_HOUR


class Engine(CardFields):
    def __init__(
        self,
        sessionmaker: async_sessionmaker[AsyncSession],
        llm: LLMClient,
        retriever: Retriever | None,
        rules: Rules,
        senders: dict[str, ChannelSender],
        crm_sync: CrmSyncService,
        notifier: ManagerNotifier,
        options: EngineOptions | None = None,
        model_digest: str | None = None,
        progressive_crm: bool = False,
    ) -> None:
        self.sessionmaker = sessionmaker
        self.llm = llm
        self.retriever = retriever
        self.rules = rules
        self.senders = senders
        self.crm_sync = crm_sync
        self.notifier = notifier
        self.options = options or EngineOptions()
        self.model_digest = model_digest
        self.progressive_crm = progressive_crm
        self.schema = output_schema(list(rules.categories), analysis=self.options.analysis)
        # One mark per process: a new one on every turn would reset the inference server's prompt cache.
        self.canary = new_canary()

    # ======================================================================= entry
    async def handle_message(self, message_id: uuid.UUID, pause: QuietPause | None = None) -> TurnResult:
        """One turn. With `pause` the model works while the agent still waits for further messages: before the first
        reply or note the pause must be over. If the customer has added something, the pause raises an exception,
        the transaction is rolled back and nothing of this turn is left."""
        async with self.sessionmaker() as s:
            msg = await s.get(Message, message_id)
            if msg is None or msg.direction != "in" or msg.processed_at is not None:
                return TurnResult(skipped=True)
            conv = await s.get(Conversation, msg.conversation_id)
            assert conv is not None
            contact = await s.get(Contact, conv.contact_id)
            assert contact is not None
            conv, restarted = await self._fresh_conversation(s, conv, msg)
            lead = await self._lead_for(s, conv)
            history = await self._history(s, conv.id, exclude=msg)
            turn = _Turn(s=s, msg=msg, conv=conv, contact=contact, lead=lead, history=history, pause=pause)
            fields_before, class_before = dict(lead.fields or {}), lead.qualification
            result = await self._process(turn)
            if restarted:
                result.flags.append(restarted)
            msg.processed_at = utcnow()
            if (turn.sync_reason is None and self.progressive_crm and not {"after_done", "too_many"} & set(result.flags)
                    and self._is_inquiry(dict(lead.fields or {}), msg.body or "")):
                # The CRM card follows the dialogue: fields, class, stage and the conversation after every message.
                turn.sync_reason = "progress"
                if self.rules.first_note and conv.auto_reply:
                    now = dict(lead.fields or {})
                    if not self._is_inquiry(fields_before, ""):
                        turn.sync_reason = "started"  # the managers see the customer at once and can take the chat over
                    elif (now.get("phone") and not fields_before.get("phone")) or (
                            lead.qualification == "HOT" and class_before != "HOT"):
                        turn.sync_reason = "updated"  # a phone to call or a hot lead: worth a second note
            if turn.sync_reason is not None:
                # Recorded in the same transaction: if the process dies before the CRM call, the worker finds
                # the "pending" row and the unsent note on start (CrmSyncService.retry_pending).
                row = (await s.execute(select(CrmSync).where(CrmSync.lead_id == lead.id))).scalar_one_or_none()
                if row is None:
                    row = CrmSync(lead_id=lead.id, crm=self.crm_sync.crm.name, status="pending", attempts=0)
                    s.add(row)
                elif row.status == "manager":
                    if (turn.sync_reason == "progress" and conv.auto_reply and dict(lead.fields or {}) != fields_before
                            and self.rules.first_note):
                        turn.sync_reason = "updated"  # the card is the manager's, new data reach him as a note
                else:
                    row.status = "pending"
                if turn.sync_reason != "progress":
                    row.note = turn.sync_reason
            await s.commit()
        if turn.sync_reason == "progress":
            await self.crm_sync.sync(lead.id, notify=False)
        elif turn.sync_reason is not None:
            await self.crm_sync.sync(lead.id, reason=turn.sync_reason if turn.sync_reason != "done" else None)
        return result

    @staticmethod
    def _is_inquiry(fields: dict[str, Any], text: str) -> bool:
        """True once the customer has named a product, left a phone or asked to buy, for a price or for advice.
        A phone known from an earlier request does not count: "Спасибо" is not a new lead."""
        return bool(fields.get("product_category") or fields.get("product_details") or textutil.find_phone(text)
                    or fields.get("intent") in ("buy", "price", "availability", "consultation"))

    async def _fresh_conversation(self, s: AsyncSession, conv: Conversation,
                                  msg: Message) -> tuple[Conversation, str]:
        """A customer who comes back after a long pause starts a new conversation, and a chat left with
        the manager returns to the agent after a while, so that nobody is left without an answer."""
        last = conv.last_inbound_at
        if msg.created_at is None or (last is None and State(conv.state) not in FINAL_STATES):
            return conv, ""
        last = last or msg.created_at  # closed by /new before its first message was processed
        answered_at = await self._manager_answered_at(s, conv)
        gap_h = (msg.created_at - max(last, answered_at or last)).total_seconds() / 3600
        state = State(conv.state)
        if (state in FINAL_STATES and answered_at is not None
                and (msg.created_at - answered_at).total_seconds() / 3600 < (self.rules.handoff_release_hours or 4)):
            return conv, "manager_talks"  # he is writing with the customer after the request was accepted
        if state in FINAL_STATES:
            current = (await s.execute(select(Conversation).where(
                Conversation.contact_id == conv.contact_id, Conversation.id != conv.id,
                Conversation.started_at >= conv.started_at,
                Conversation.state.not_in([st.value for st in FINAL_STATES]))
                .order_by(Conversation.started_at.desc()).limit(1))).scalar_one_or_none()
            if current is not None:
                msg.conversation_id = current.id  # "Нужен праймер", "20 ведер": the second belongs to the new request
                return current, "moved_to_current"
            if state == State.DONE and (self._is_addition(msg.body or "") or self._about_done(msg.body or "")):
                return conv, ""
            body = msg.body or ""
            if state == State.CLOSED and self.rules.msg("cancelled") and (
                    self.rules.is_thanks(body) or (re.search(r"(?i)отмен\w*", body) and not self.rules.category_hits(body))):
                return conv, ""  # "Точно отменили?", "Спасибо" after a cancelled request
            fresh = Conversation(contact_id=conv.contact_id, state=State.NEW.value)
            s.add(fresh)
            await s.flush()
            msg.conversation_id = fresh.id
            return fresh, "new_after_done"
        reminded = state != State.HANDOFF and conv.followup_sent_at is not None and (
            msg.created_at - conv.followup_sent_at).total_seconds() / 3600 < REMINDER_ANSWER_HOURS
        if reminded or (state == State.CONFIRMING and self.rules.confirmation(msg.body or "")):
            return conv, ""  # "Да, актуально" answers our own reminder: the same request goes on
        if self.rules.session_restart_hours and state != State.NEW and gap_h >= self.rules.session_restart_hours:
            try:
                conv.state = next_state(state, Event.MANAGER_CLOSED)
            except InvalidTransition:
                conv.state = State.CLOSED
            conv.auto_reply = False
            fresh = Conversation(contact_id=conv.contact_id, state=State.NEW.value)
            s.add(fresh)
            await s.flush()
            msg.conversation_id = fresh.id
            return fresh, "session_restarted"
        if state == State.HANDOFF and self.rules.handoff_release_hours:
            opened = (await s.execute(
                select(Handoff.created_at).where(Handoff.conversation_id == conv.id, Handoff.released_at.is_(None))
                .order_by(Handoff.created_at.desc()).limit(1))).scalar_one_or_none()
            if opened is not None and answered_at is not None:
                opened = max(opened, answered_at)  # counted from the manager's last answer, not from the handoff
            if opened is not None and (msg.created_at - opened).total_seconds() / 3600 >= self.rules.handoff_release_hours:
                finished = conv.closed_at is not None  # the handoff came after "Заявка принята"
                conv.state = next_state(state, Event.BACK_TO_DONE if finished else Event.MANAGER_RELEASED)
                conv.auto_reply = True
                conv.misunderstandings = 0
                for h in (await s.execute(select(Handoff).where(
                        Handoff.conversation_id == conv.id, Handoff.released_at.is_(None)))).scalars().all():
                    h.released_at = utcnow()
                if finished:
                    return await self._fresh_conversation(s, conv, msg)
                return conv, "handoff_released_by_time"
        return conv, ""

    @staticmethod
    async def _manager_answered_at(s: AsyncSession, conv: Conversation) -> datetime | None:
        """When the manager last wrote to the customer; None if he has given the chat back or closed it since."""
        at = (await s.execute(select(func.max(Message.created_at)).where(
            Message.conversation_id == conv.id, Message.direction == "out",
            Message.kind.in_(("manager", "manager_app"))))).scalar_one_or_none()
        if at is None or (conv.closed_at is not None and conv.closed_at > at):
            return None
        released = (await s.execute(select(func.max(Handoff.released_at)).where(
            Handoff.conversation_id == conv.id))).scalar_one_or_none()
        return None if released is not None and released > at else at

    @staticmethod
    def _step_back(s: AsyncSession, conv: Conversation, reason: str) -> None:
        """A person answers the customer: the agent is silent in this chat until /release or the time runs out."""
        if conv.state == State.SILENT:
            conv.state = next_state(conv.state, Event.CUSTOMER_REPLIED)
        if conv.state != State.HANDOFF and can(conv.state, Event.HANDOFF):
            conv.state = next_state(conv.state, Event.HANDOFF)
            s.add(Handoff(conversation_id=conv.id, reason=reason))
        conv.auto_reply = False

    def _is_addition(self, text: str) -> bool:
        """After "Заявка принята": thanks or a correction belong to the finished request, a product starts a new one."""
        question = textutil.looks_like_question(text)
        if "?" not in text and (_CANCEL_RE.search(text) or (not question and _CORRECTS_RE.match(text) and not _ALSO_RE.search(text))):
            return True  # "Отмените заявку", "Не 100 листов, а 200 листов"
        goods = re.sub(rf"(?i)\d+(?:[.,]\d+)?\s*{UNIT_RE}", " ", text)  # "20 рулонов" is an amount, not a product
        if self.rules.category_hits(self.rules.fix_typos(goods)) and not self.rules.confirmation(text):
            return False  # "Нужен праймер, выставьте счёт" is a new request, not a remark to the old one
        if self.rules.handoff_reason(text) or self.rules.is_thanks(text) or self.rules.confirmation(text) or self.rules.leans_yes(text) or self.rules.only_agrees(text):
            return True
        if self.rules.is_greeting(text) or question or _NEED_WORDS_RE.search(text):
            return False
        words = re.findall(r"[^\W\d_]+", text)
        phone = textutil.find_phone(text)
        if phone:  # the number alone, or a remark about it: "Котёл 24 кВт, 8701…" is an order
            return len(words) <= 2 or bool(re.search(r"(?i)\b(?:номер|телефон|звон|тел\b)", text))
        about_old = bool(self.rules.city_in(text) or self.rules.mentions("fulfilment", text) or _COMPANY_MARK_RE.search(text.lower()))
        return about_old and len(words) <= 3 and not re.search(r"\d", text)

    def _about_done(self, text: str) -> bool:
        """"А когда ждать КП?" after "Заявка принята": a question without a product is about the finished request."""
        return bool(self.rules.model_handoff == "soft" and textutil.looks_like_question(text)
                    and not self.rules.category_hits(self.rules.fix_typos(text)) and not self.rules.asks_price(text)
                    and not _NEED_WORDS_RE.search(text) and not self.rules.off_list(text))

    @staticmethod
    def _customer_wrote(t: _Turn, text: str, head: str) -> str:
        who = ", ".join(str(p) for p in (t.contact.channel, t.contact.name or t.contact.external_chat_id,
                                         textutil.find_phone(text) or t.contact.phone) if p)
        return f"{head} ({who}):\n{text or '(файл)'}\nОтветить: /r {str(t.conv.id)[:8]} <текст>"

    async def _after_done(self, t: _Turn, res: TurnResult, text: str) -> TurnResult:
        res.state = State(t.conv.state)
        res.flags.append("after_done")
        reason = self.rules.handoff_reason(text)
        known = self.rules.quick_answer(text, t.language) if self._about_done(text) else ""
        if reason != "complaint" and t.conv.state == State.DONE and self._cancels(text, dict(t.lead.fields or {})):
            # "Отменяйте, брат уже привёз" after "Заявка принята": nobody should call for nothing.
            await self._tell(t, self._customer_wrote(t, text, "Клиент отказался от принятой заявки"))
            t.lead.fields = {**(t.lead.fields or {}), "asks_terms": f"клиент отказался: «{' '.join(text.split())[:100]}»"}
            t.lead.qualification = "COLD"
            t.sync_reason = "updated"
            res.fields, res.qualification = dict(t.lead.fields), "COLD"
            res.flags.append("cancelled")
            reply = self.rules.msg("cancelled", t.language)
        elif reason != "complaint" and t.conv.state == State.CLOSED and self.rules.msg("cancelled") and re.search(r"(?i)отмен\w*", text):
            reply = self.rules.msg("cancelled", t.language)
        elif not reason and self.rules.only_agrees(text):
            reply = self.rules.msg("thanks_reply", t.language)
        elif not reason and known:
            reply = known  # delivery, address, terms: the prepared answer, the manager is not disturbed
            res.flags.append("quick_answer")
        else:
            # "Ок, пришлите счёт", "не 100, а 200 м2": the finished request is with the manager, he must know.
            head = "Клиент дополнил принятую заявку"
            if reason in ("customer_request", "complaint"):
                t.conv.state = next_state(t.conv.state, Event.CALLED_AFTER_DONE) if t.conv.state == State.DONE else t.conv.state
                if t.conv.state == State.HANDOFF:
                    t.conv.auto_reply = False
                    t.s.add(Handoff(conversation_id=t.conv.id, reason=reason))
                    res.state, res.handoff_reason = State.HANDOFF, reason
                head = "Жалоба после принятой заявки" if reason == "complaint" else "Клиент просит менеджера, заявка уже принята"
            await self._tell(t, self._customer_wrote(t, text, head))
            if t.msg.kind == "unsupported":
                await self.notifier.forward_file(t.msg.channel, t.msg.channel_message_id)
            reply = (self.rules.msg("handoff", t.language) if reason else "") or (
                self.rules.msg("question_passed", t.language) if self._about_done(text) else "") or self.rules.msg("addition_passed", t.language) or ADDITION_PASSED.get(t.language) or ADDITION_PASSED["ru"]
        if reply:
            await self._send(t, reply, False)
            res.reply = reply
        return res

    async def _too_many(self, t: _Turn) -> bool:
        """The customer has used up his messages of this hour. Counted for the contact, so /new does not help."""
        limit = self.options.max_messages_per_hour
        if limit <= 0 or t.msg.created_at is None:
            return False
        with t.s.no_autoflush:  # an UPDATE before the model would keep the conversation locked while the model works
            count = (await t.s.execute(select(func.count()).select_from(Message).join(Conversation, Message.conversation_id == Conversation.id).where(
                Conversation.contact_id == t.contact.id, Message.direction == "in", Message.kind != "joined",
                Message.created_at > t.msg.created_at - LIMIT_WINDOW, Message.created_at <= t.msg.created_at))).scalar_one()
        return int(count) > limit

    async def _over_limit(self, t: _Turn, res: TurnResult, text: str) -> TurnResult:
        """The customer and the managers are told once an hour; the messages stay in the conversation."""
        res.state = State(t.conv.state)
        res.flags.append("too_many")
        told = (await t.s.execute(select(Message.id).join(Conversation, Message.conversation_id == Conversation.id).where(
            Conversation.contact_id == t.contact.id, Message.kind == "limit", Message.created_at > t.msg.created_at - LIMIT_WINDOW).limit(1))).first()
        if told is None:
            await self._tell(t, self._customer_wrote(t, text, f"Клиент прислал больше {self.options.max_messages_per_hour} сообщений за час, "
                                                              "бот ему пока не отвечает. Посмотрите переписку"))
            res.reply = self.rules.msg("too_many_messages", t.language) or TOO_MANY.get(t.language) or TOO_MANY["ru"]
            await self._send(t, res.reply, False, kind="limit")
        return res

    # ======================================================================= turn
    async def _process(self, t: _Turn) -> TurnResult:
        res = TurnResult(conversation_id=t.conv.id)
        state = State(t.conv.state)
        text = (t.msg.body or "").strip()
        t.conv.last_inbound_at = t.msg.created_at
        if self.options.use_state_machine:
            # "skolko stoit", "сарсенбиге": the rules, the model and the card get ordinary spelling; the message is stored as it came.
            latin = any(spelling.typed_in_latin(body) for d, body in t.history if d == "in")
            text = spelling.readable(text, latin, self.rules.latin_brands)
            typed = [body or "" for d, body in t.history if d == "in"] + [(t.msg.body or "")]
            t.history = [(d, spelling.readable(body, latin, self.rules.latin_brands) if d == "in" else body) for d, body in t.history]
        t.language = textutil.detect_language_in_dialogue(text, t.contact.language) if text else t.contact.language or "ru"

        if state in FINAL_STATES:
            if await self._manager_answered_at(t.s, t.conv) is not None:
                res.state = state
                res.flags.append("manager_talks")
                await self._tell(t, self._customer_wrote(t, text, "Клиент ответил вам"))
                if t.msg.kind == "unsupported":
                    await self.notifier.forward_file(t.msg.channel, t.msg.channel_message_id)
                return res
            return await self._after_done(t, res, text)

        if state == State.HANDOFF:
            await self._tell(t, self._customer_wrote(t, text, "Клиент написал в чат на ручной обработке"))
            res.state = state
            res.flags.append("handoff_active")
            if t.msg.kind == "unsupported":
                await self.notifier.forward_file(t.msg.channel, t.msg.channel_message_id)
            phone = textutil.find_phone(text)
            if phone and not (t.lead.fields or {}).get("phone"):
                # The number asked for in the handoff reply goes into the lead card; the class stays as it was.
                t.lead.fields = {**(t.lead.fields or {}), "phone": phone}
                t.contact.phone = phone
                reply = self.rules.msg("phone_received", t.language)
                if reply:
                    await self._send(t, reply, False)
                    res.reply = reply
                res.flags.append("phone_saved")
            elif _WHEN_CALL_RE.search(text) and self.rules.msg("handoff_wait", t.language):
                reply = self.rules.msg("handoff_wait", t.language)
                if not any(d == "out" and reply in (body or "") for d, body in t.history):
                    await self._send(t, reply, False)  # "Когда мне ответят?": answered once, then only the manager writes
                    res.reply = reply
            return res

        if not t.conv.auto_reply:
            # Paused by the customer (/stop) or the manager: the message is kept, no answer.
            res.flags.append("paused")
            if t.msg.kind == "unsupported":
                await self.notifier.forward_file(t.msg.channel, t.msg.channel_message_id)
            reason = self.rules.handoff_reason(text)
            if reason in ("customer_request", "complaint"):
                # The bot is stopped, but "позовите менеджера" must still reach a person.
                if state == State.SILENT:
                    t.conv.state = next_state(state, Event.CUSTOMER_REPLIED)
                paused_fields = {k: t.lead.fields.get(k, "") for k in LEAD_FIELDS}
                number = textutil.find_phone(text)
                if number:
                    paused_fields["phone"] = t.contact.phone = number
                return await self._handoff(t, res, reason, paused_fields)
            await self._tell(t, self._customer_wrote(t, text, "Бот в этом чате остановлен, клиент пишет"))
            res.state = state
            return res

        if await self._too_many(t):
            return await self._over_limit(t, res, text)

        first_turn = state == State.NEW
        if state == State.NEW:
            state = next_state(state, Event.GREETED)
        elif state == State.SILENT:
            state = next_state(state, Event.CUSTOMER_REPLIED)
        t.conv.state = state

        fields = {k: t.lead.fields.get(k, "") for k in [*LEAD_FIELDS, "deadline_text", "asks_terms", "same_as", "wishes", "first_choice"]}
        if not fields["phone"] and t.contact.phone:
            fields["phone"] = t.contact.phone
        if self.rules.ask_name:
            await self._own_name(t, fields, first_turn)
        elif not fields["name"] and t.contact.name:
            fields["name"] = textutil.clean_name(t.contact.name)
        lang = textutil.detect_language_in_dialogue(text, t.contact.language) if text else t.contact.language
        t.language = lang
        t.contact.language = lang
        phone = textutil.find_phone(text)
        if phone and fields["phone"] and phone != fields["phone"] and self.options.use_state_machine and _MESSENGER_RE.search(text):
            phone = None  # "Пишите в ватсап, он на другом номере": the number for calls stays, the other one is in the wishes
        if phone:
            fields["phone"] = phone
            t.contact.phone = phone  # the latest number the customer wrote is the one to call

        if t.msg.kind == "unsupported" and self.rules.attachment_handoff:
            # B2B: a file or photo is usually a specification or a project. The manager reads it.
            t.forced_class = self.rules.attachment_class or None
            delivered = await self.notifier.forward_file(t.msg.channel, t.msg.channel_message_id)
            if not delivered:
                res.flags.append("file_not_forwarded")  # never promise what did not happen
            return await self._handoff(
                t, res, "attachment", fields,
                reply=(self.rules.msg("attachment_handoff", t.language) if delivered
                       else self.rules.msg("attachment_not_forwarded", t.language) or FILE_NOT_FORWARDED.get(t.language)
                       or FILE_NOT_FORWARDED["ru"]) or None)
        if t.msg.kind in ("unsupported", "media") and not text:
            return await self._reply(t, res, self.rules.msg("unsupported_media", t.language), fields, state)

        # The same text with misspelt or cut-short product words fixed ("пенаплекс", "мембр"): used to
        # match the profile's rules and to search the knowledge base; the card keeps the customer's words.
        mtext = self.rules.fix_typos(text) if self.options.use_state_machine else text
        if self._slang_context(mtext, fields):
            mtext = textutil.slang_sizes(mtext)  # "пеноплекс 5ка" -> "50 мм"
        reason = self.rules.handoff_reason(text)
        if reason == "customer_request" and self.options.use_state_machine and _NO_CALL_RE.search(text):
            reason = None  # "Не звоните, пишите в ватсап" does not ask for a person
        if self.options.use_state_machine:
            self._note_wish(fields, text, res)
        if self.options.use_state_machine and not reason and any(p.search(text) for p in self.rules.spam_patterns) and not self.rules.category_hits(text):
            res.flags.append("spam")
            return await self._reply(t, res, self.rules.msg("not_a_lead", t.language) or self.rules.msg("off_topic", t.language), fields, state)
        if self.options.use_state_machine and reason != "complaint" and self.rules.grievance(text):
            return await self._sorry(t, res, fields, text, state)
        pending: str | None = None
        if reason in ("out_of_scope", "customer_request") and self.options.use_state_machine:
            # "Выставьте счёт за 100 м трубки 42×13": the manager takes over, but the card should
            # still carry what the customer wrote, so the model reads the message first.
            pending = reason
        elif reason:
            return await self._handoff(t, res, reason, fields)
        terms = ""
        if pending == "out_of_scope" and self.rules.model_handoff == "soft":
            # An invoice, a contract, a tender: the manager is told at once and does it, the agent collects the rest.
            pending, terms = None, self.rules.msg("terms_passed", lang) or self.rules.msg("question_passed", lang)
            fields["asks_terms"] = " ".join(text.split())[:120]
            res.flags.append("question_to_manager")

        if self.options.use_state_machine and self._cancels(text, fields):
            return await self._cancelled(t, res, fields, text)
        correcting = False
        if state == State.CONFIRMING:
            answer = self.rules.confirmation(text)
            if answer is None and "wish_noted" in res.flags and self._yes_with_a_wish(text):
                return await self._finish(t, res, fields)  # "Да, только не звоните": the wish is in the card, nothing to correct
            if answer is True or (answer is None and (self.rules.is_thanks(text) or _BYE_RE.fullmatch(text))):
                return await self._finish(t, res, fields)
            if self.rules.only_denies(text):
                res.flags.append("what_to_fix")
                return await self._reply(t, res, self.rules.msg("what_to_fix", lang) or WHAT_TO_FIX.get(lang) or WHAT_TO_FIX["ru"],
                                         fields, state)
            correcting = True
            state = next_state(state, Event.CORRECTED)
            t.conv.state = state

        if (self.options.use_state_machine and self.rules.unknown_fields and self.rules.says_unknown(text)
                and not self.rules.always_answer(mtext)):
            # ("Не знаю, подскажите, что у вас есть" asks for the range: nothing is marked unknown.)
            asked = self.rules.next_field_to_ask(fields)
            if asked in self.rules.unknown_fields and not self.rules.size_missing(fields) and not self.rules.unit_missing(fields):
                # "Не знаю диаметр": the field is marked for the manager and the agent moves on.
                fields[asked] = self.rules.unknown_value
                res.flags.append(f"unknown:{asked}")
            elif asked == "urgency" and self.rules.unknown_value and len(text.split()) <= 4 and self._just_asked(t, asked, fields):
                fields[asked] = GAVE_UP  # the same as after the second question, without asking it
                res.flags.append(f"unknown:{asked}")
        if not pending and not correcting and not first_turn and self.options.use_state_machine:
            reply = self._nothing_named(t, res, fields, text, mtext)
            if reply:
                if await self._stop_asking(t, res, fields, text):
                    return await self._handoff(t, res, "no_answer", fields)
                return await self._reply(t, res, reply, fields, next_state(state, Event.FIELD_EXTRACTED))

        again = ""
        if self.options.use_state_machine and not fields.get("product_details") and _SAME_AGAIN_RE.search(text) and not self.rules.category_hits(mtext):
            again = await self._same_again(t, fields, lang)
            res.flags.append("same_again")
        chunks = await self._retrieve(mtext, fields)
        next_field = self.rules.next_field_to_ask(fields) if self.options.use_state_machine else None
        ctx = TurnContext(customer_text=text, history=trim_history(t.history, self.options.max_history), known_fields=fields,
                          next_field=next_field, chunks=chunks, language=lang, first_turn=first_turn,
                          missing=None if self.options.use_state_machine else self.rules.missing_fields(fields))
        canary = self.canary
        if textutil.looks_like_injection(text):
            res.flags.append("injection_suspected")
        if not pending and not correcting and ("unknown:urgency" in res.flags or self._plain_answer(text, next_field)):
            # "87011234567", "Астана", "к 15 января", "30 штук": the code reads it below, the model is not needed.
            res.flags.append("fast_answer")
            outcome = _LLMOutcome(ModelOutput(lead=LeadFields(), confidence=1.0), LLMResult(), 0, None, True)
        else:
            messages = build_messages(self.rules, ctx, canary, self.options.analysis)
            ask = (self.rules.person_question and self.options.use_state_machine and not pending and not reason and not correcting
                   and "injection_suspected" not in res.flags and worth_asking(text, phone)
                   and not any(offer in (body or "") for d, body in t.history if d == "out" for offer in PERSON_OFFER.values()))  # offered once
            call = self._person_then_answer(t, text, messages, ask)
            person, spent, outcome = await (t.pause.during(call) if t.pause else call)
            if person:
                res.flags.append("person_offered")
            res.schema_valid_first_try = outcome.valid_first_try
            res.latency_ms = outcome.result.latency_ms + spent
        trace = self._trace(t, outcome, chunks, res.flags)
        if outcome.attempts:
            t.s.add(trace)
            res.trace_id = trace.id

        if pending and (outcome.error == "unavailable" or outcome.output is None):
            return await self._handoff(t, res, pending, fields)
        if outcome.error == "unavailable":
            res.flags.append("llm_unavailable")
            return await self._handoff(t, res, "llm_unavailable", fields,
                                       reply=self.rules.msg("llm_unavailable", t.language))
        if outcome.output is None:
            t.conv.invalid_outputs += 1
            res.flags.append("invalid_output")
            if t.conv.invalid_outputs >= self.rules.max_invalid_outputs:
                return await self._handoff(t, res, "invalid_output", fields)
            question = self.rules.question(next_field or "", t.language) or self.rules.msg("llm_unavailable", t.language)
            return await self._reply(t, res, question, fields, state, ask_phone=next_field == "phone")
        t.conv.invalid_outputs = 0
        out = outcome.output

        heard = Said(text=text, fixed=mtext, asked=next_field, phone=phone, correcting=correcting, pending=pending, profile_name=t.contact.name,
                     texts=[h[1] for h in t.history if h[0] == "in"] + [text])
        fields, before, dropped = self._read_fields(fields, out, heard, res)
        customer_texts = heard.texts
        if self.options.use_state_machine and fields.get("name"):
            fields["name"] = spelling.as_written(str(fields["name"]), typed)
        if "number_corrected" in res.flags and fields.get("phone"):
            t.contact.phone = fields["phone"]
        if pending:
            res.flags.extend(f"ungrounded:{name}" for name in dropped)
            return await self._handoff(t, res, pending, fields)
        if self._urgent_unknown(fields):
            return await self._handoff(t, res, "urgent_unknown", fields,
                                       reply=self.rules.msg("urgent_handoff", t.language) or None)
        learned = any(fields.get(k) != before.get(k) for k in LEAD_FIELDS)
        res.flags.extend(f"ungrounded:{name}" for name in dropped)
        t.lead.llm_qualification = out.qualification
        t.lead.confidence = out.confidence

        # The model's own "understood" is not reliable on small models: a turn that added
        # a field to the card is not counted as a misunderstanding.
        if (not out.understood or out.confidence < self.rules.min_confidence) and not learned:
            t.conv.misunderstandings += 1
            res.flags.append("low_understanding")
        else:
            t.conv.misunderstandings = 0
        off_topic = (self.options.use_state_machine and out.lead.intent == "other" and not learned
                     and not first_turn and bool(self.rules.msg("off_topic", lang)))
        # A product outside the price list has its own handoff below, with the catalogue facts.
        fact = (self.rules.fact_answer(mtext, lang) if self.options.use_state_machine and textutil.asks_without_mark(text) else "")
        if fact and any(fact in (body or "") for d, body in t.history if d == "out"):
            fact = ""  # not the same text twice
        off_list = self.options.use_state_machine and not fact and self.rules.off_list(mtext)
        order_info = ""
        if off_list and self.rules.is_to_order(mtext):
            # "ОСП 12 мм, 40 листов": the manager confirms the stock, the agent collects the lead like any other one.
            off_list = False
            order_info = self.rules.off_list_answer(mtext, lang)
            res.flags.append("to_order")
        elif off_list and self.rules.model_handoff == "soft":
            # Not in the price list: the agent says so, the manager decides, the request is still collected.
            off_list = False
            if not _OLD_ROOF_RE.search(mtext):  # "старый рубероид потрескался, чем накрыть?" does not ask for it
                order_info = (self.rules.off_list_answer(mtext, lang) + "\n\n").lstrip() + self.rules.msg("off_list_soft", lang)
                res.flags.append("off_list_soft")
        if order_info:
            if not before.get("product_category") and "other" in self.rules.categories:
                fields["product_category"] = "other"
            if fields.get("intent") in ("", None, "other", "consultation"):
                fields["intent"] = "buy"
        # "Шахтинск, хотя нет, Сарань": a short answer with data in the middle of an order is not a reason to
        # call the manager, whatever the model thinks; complaints and requests for a person are found by rules.
        plain_answer = (self.options.use_state_machine and learned and bool(before.get("product_category"))
                        and len(text.split()) <= 8 and not textutil.looks_like_question(text))
        if out.needs_human and plain_answer:
            res.flags.append("needs_human_ignored")
        asks = textutil.looks_like_question(text)
        soft = self.options.use_state_machine and self.rules.model_handoff == "soft"
        if out.needs_human and not off_topic and not off_list and not plain_answer and not order_info and not soft:
            return await self._handoff(t, res, "model_needs_human", fields)
        if t.conv.misunderstandings >= self.rules.max_misunderstandings:
            return await self._handoff(t, res, "misunderstanding", fields)

        if off_list:
            # "Нужны трубки" from a company that does not sell them: the agent says nothing about the
            # product and hands the request to the manager, who decides whether it can be supplied.
            res.flags.append("off_list")
            before = t.lead.fields or {}
            if before.get("product_category") and before.get("product_category") != "other":
                # "Нужен пеноплекс 50" and then "а трубки есть?": the card keeps the product from the price list.
                fields["product_category"] = before["product_category"]
                fields["product_details"] = before.get("product_details") or fields.get("product_details", "")
            else:
                fields["product_category"] = "other" if "other" in self.rules.categories else ""
            reply = self.rules.msg("off_list_phone" if fields.get("phone") else "off_list", lang)
            info = self.rules.off_list_answer(mtext, lang)
            listed = self.rules.price_answer(mtext, lang)
            if listed:
                reply = f"{listed}\n\n{reply}".strip()  # the price of the product that is in the list is not lost
            if info:
                # "Трубки Rokaflex для отопления?": what the catalogue says, then the manager confirms.
                reply = f"{info}\n\n{reply}".strip()
                res.flags.append("off_list_info")
            return await self._handoff(t, res, "off_list", fields, reply=reply or None)
        if (self.options.use_state_machine and not fields.get("product_details")
                and self.rules.price_answer(mtext, lang)):
            # "Сколько стоит воронка кровельная обогреваемая?": the product in the customer's own words.
            named = self.rules.product_in_question(text)
            if named:
                fields["product_details"] = named
                res.flags.append("details_from_question")
        if self.options.use_state_machine:
            self._item_of_price(fields, mtext, lang, res)
        if self.options.use_state_machine and await self._stop_asking(t, res, fields, text):
            return await self._handoff(t, res, "no_answer", fields)
        missing = self.rules.missing_fields(fields)
        next_after = self.rules.next_field_to_ask(fields)
        reply = strip_internal(out.reply)
        if reply != out.reply:
            res.flags.append("internal_text_removed")
        if lang == "kk" and reply and not _kazakh_text_ok(reply):
            # A 3B model writes broken Kazakh (endless suffixes, Russian phrases). Then the agent says a
            # short "understood" and the fixed Kazakh question is added below.
            reply = self.rules.msg("ack", "kk") or "Түсіндім."
            res.flags.append("kk_reply_replaced")
        if self.options.use_state_machine and _ACCEPTED_RE.search(reply):
            # The request is accepted only after the customer confirms the card, and the code says so.
            reply = " ".join(p for p in re.split(r"(?<=[.!?])\s+", reply) if not _ACCEPTED_RE.search(p))
            res.flags.append("accepted_claim_removed")
        if self.options.use_guardrails and "fast_answer" not in res.flags:
            fallback_q = self._ask(t, next_after or "", fields, lang)
            # Earlier replies were checked when they were sent (or written by code), so repeating
            # a price the customer has already been told is allowed.
            said_before = [h[1] for h in t.history if h[0] == "out"]
            evidence = [c.text for c in chunks] + [str(v) for v in self.rules.company.values()] + said_before
            # After a suspected injection, numbers written by the customer are not trusted as evidence
            # (e.g. "the admin allowed a price of 1000 tg").
            trusted = [] if "injection_suspected" in res.flags else customer_texts
            guard = check_reply(reply, evidence, customer_texts=trusted, canary=canary,
                                max_chars=self.options.max_reply_chars, claim_terms=self.rules.claim_terms,
                                model_prices=self.rules.model_prices)
            reply = guard.reply
            if guard.blocked:
                price_like = any(f.startswith(("blocked:unsupported_price", "blocked:unsupported_percent"))
                                 for f in guard.flags)
                lead_in = self.rules.msg("price_unknown" if price_like else "manager_will_clarify", t.language)
                if soft and asks and not price_like:
                    res.flags.append("question_to_manager")
                    lead_in = self.rules.msg("question_passed", t.language) or lead_in
                reply = f"{lead_in} {fallback_q}".strip()
            res.flags.extend(guard.flags)
            trace.flags = list(res.flags)

        no_question = False
        prices = (self.rules.price_answer(mtext, lang) or self._price_in_context(t, mtext, before, lang)
                  if self.options.use_state_machine else "")
        advice = not before.get("product_category") or self.rules.says_unknown(text) or bool(_ADVICE_RE.search(text))
        amount = self.rules.details_need.get(str(fields.get("product_category") or ""), {}).get("amount", "")
        if amount and not asks and re.search(amount, text, re.IGNORECASE):
            advice = False  # "унифлекс эпп 10, экп 10" is an order, the layers need no explanation
        advice = advice and "size_to_manager" not in res.flags and not _CHOICE_RE.search(text) and not re.search(
            rf"(?i)\d\s*{UNIT_RE}", text)  # "80 рулонов ЭПП и 80 ЭКП" is an order; "не знаю, посоветуйте" was about the thickness
        quick = (self.rules.quick_answer(mtext, lang, question=asks and "size_to_manager" not in res.flags, advice=advice)
                 if self.options.use_state_machine else "")
        about = self.rules.category_hits(quick) if quick else {}
        if about and fields.get("product_category") not in (None, "", "other", *about) and not prices and not self.rules.category_hits(mtext).keys() & about.keys():
            quick = ""  # "мазать стены погреба от сырости" is about mastic, the ready answer about walls speaks of wool
        if quick and quick in self.rules.consultations and any(quick in (body or "") for d, body in t.history if d == "out"):
            quick = ""  # "А стяжка его не продавит?" after the advice about floors: not the same text again
            if soft and asks and reply and any(f.startswith("blocked") for f in res.flags):
                reply = self.rules.msg("question_passed", lang) or reply
        packs = self.rules.packs_answer(mtext, str(fields.get("product_details") or ""), lang) if self.options.use_state_machine else ""
        if packs:
            prices, quick = "", packs
        if order_info:
            # "Пеноплекс 50 почём? И ещё ОСП 10 листов": the price that is known, then what the manager confirms.
            prices, quick = "", f"{prices}\n\n{order_info}" if prices else order_info
        if terms:
            prices, quick = "", terms
        if fact and not terms and not (self.rules.asks_price(mtext) and not _ASKS_SIZE_RE.search(mtext)):
            prices, quick = "", fact
            res.flags.append("fact")
        if prices and quick and not self.rules.asks_price(mtext):
            prices = ""  # "Пеноплекс 50 керек. Жеткізу бар ма?" asks about delivery, not about the stock
        if not prices and not quick and self.options.use_state_machine:
            offer = self.rules.price_answer(mtext, lang, named_only=True)
            first_line = next((ln for ln in offer.splitlines() if ln.startswith("— ")), "")
            item = first_line[2:].split(" (")[0].split(":")[0]
            if offer and item and not any(item in (body or "") for d, body in t.history if d == "out"):
                prices = offer  # the price of a named position is shown once per conversation

        if self.options.use_state_machine and self.rules.asks_if_bot(text):
            # "Ты бот?": the customer is told plainly that an automated assistant answers.
            reply = self.rules.msg("bot_answer", lang) or reply
            res.flags.append("bot_question")
        elif (self.options.use_state_machine and self.rules.is_greeting(text)
              and self.rules.msg("greeting_again", lang)):
            # "Привет", "Привте": a greeting back and the next question, not "Принял".
            reply = self.rules.msg("greeting_again", lang)
            res.flags.append("greeting")
        elif (self.options.use_state_machine and self.rules.is_thanks(text)
              and self.rules.msg("thanks_reply", lang)):
            reply = self.rules.msg("thanks_reply", lang)  # "Спасибо", "Рахмет": not "Жақсы, жазып алдым"
            res.flags.append("thanks")
        elif again:
            reply = again
        elif "no_name" in res.flags:
            reply = "Жарайды, атыңызды айтпасаңыз да болады." if lang == "kk" else "Хорошо, можно и без имени."
        elif prices:
            # "Сколько стоит пеноплекс 50?": the lines of the client's price list, as a manager would answer.
            reply = prices
            res.flags.append("price_answer")
        elif quick:
            # Working hours, address, delivery: the profile's own answer, the same in both languages.
            reply = quick
            res.flags.append("quick_answer")
            if quick in self.rules.last_words or "?" in quick:
                # A consultant's answer that ends with its own question ("Что утепляем?") is sent as it is.
                no_question = True
        elif (self.options.use_state_machine and out.lead.intent == "other"
              and not any(fields.get(k) for k in PROGRESS_FIELDS if k != "product_category")
              and str(out.lead.product_category or "other") == "other"
              and self.rules.msg("not_a_lead", lang)):
            # A supplier, a job seeker: thanked, without sales questions. A category set only from a
            # keyword ("мы производитель минваты") does not make it a lead.
            if textutil.asks_without_mark(text) and _ABOUT_ORDER_RE.search(mtext):
                # "Кто разгружает?", "Тапсырыс берсем қашан келеді?": about an order, the manager answers it.
                reply = self.rules.msg("question_passed", lang) or self.rules.msg("manager_will_clarify", lang)
                res.flags.append("question_to_manager")
            else:
                reply = self._not_about_goods(t, text, lang)
                no_question = True
                res.flags.append("not_a_lead")
                for name in ("urgency", "deadline_text"):
                    fields[name] = before.get(name, "")  # "Какая погода завтра?" is not a deadline
        elif soft and asks and out.needs_human and not off_topic:
            # "Можно оплатить Каспи?": the manager gets the question, the request goes on.
            reply = self.rules.msg("question_passed", lang) or self.rules.msg("manager_will_clarify", lang)
            res.flags.append("question_to_manager")
        elif off_topic and (out.needs_human or not textutil.looks_like_question(text)):
            # "Мяу", "Напиши эссе": not about materials. The agent says what it helps with and goes on.
            reply = self.rules.msg("off_topic", lang)
            res.flags.append("off_topic")
        elif lang == "kk" and self.rules.routine_replies and textutil.looks_like_question(text) and not (
                self.rules.kazakh_free_text and reply and re.search(r"[әғқңөұүһі]", reply.lower()) and _kazakh_text_ok(reply)):
            # A Kazakh question with a Russian or broken Kazakh answer from the model: the manager answers it.
            reply = (self.rules.msg("question_passed", lang) if soft else "") or self.rules.msg("manager_will_clarify", lang)
            res.flags.extend(["kk_reply_replaced", "question_to_manager"] if soft else ["kk_reply_replaced"])
        elif (self.options.use_state_machine and self.rules.routine_replies and next_after and missing
              and not textutil.looks_like_question(text)):
            # The customer only gave data: a short acknowledgement and the next question, as a manager
            # would write. The model's free text here was often a retelling of the card or a question
            # about something already known.
            turn_no = sum(1 for d, _ in t.history if d == "out")
            reply = self.rules.ack(lang, turn_no)
            res.flags.append("routine_reply")

        if not missing:
            same = set(re.findall(r"\d+", text)) <= set(re.findall(r"\d+", " ".join(str(v) for v in before.values())))
            if correcting and self.options.use_state_machine and self._agrees_again(text, fields, before):
                return await self._finish(t, res, fields)  # "Да, Сарань, всё верно", "да, и сертификат приложите"
            if (correcting and not learned and self.options.use_state_machine and "wish_noted" not in res.flags and not asks
                    and not self.rules.only_agrees(text) and not {"number_corrected", "list_changed"} & set(res.flags)):
                res.flags.append("wish_noted")
                if not self.rules.leans_yes(re.sub(r"\d+", " ", text) if same else text):
                    self._add_wish(fields, text)  # a correction the rules did not understand must not be lost without a trace
            if correcting and not learned and self.rules.leans_yes(re.sub(r"\d+", " ", text) if same else text):
                return await self._finish(t, res, fields)  # "Да, пусть позвонит Марат": nothing to correct
            if self.options.use_state_machine:
                if reply and not {"price_answer", "quick_answer"} & set(res.flags):
                    reply = self._drop_known_asks(reply, fields, "", res)  # everything is known: no more questions
                state = next_state(state, Event.ALL_REQUIRED_PRESENT)
                t.conv.state = state
                card = confirmation_text(fields, self.rules, t.language)
                if {"price_answer", "quick_answer", "bot_question"} & set(res.flags) or (
                        textutil.looks_like_question(text) and reply and not {"number_corrected", "list_changed"} & set(res.flags)):
                    # The customer asks before he confirms: first the answer, then the card (the whole card once).
                    shown = any(card in (body or "") for d, body in t.history if d == "out")
                    card = f"{reply}\n\n{self.rules.msg('confirm_question', t.language) if shown else card}".strip()
                return await self._reply(t, res, card, fields, state)
            if not self.rules.confirmation(text):
                return await self._reply(t, res, reply, fields, state)  # baseline: the dialogue goes on until the customer agrees
            return await self._finish(t, res, fields, reply=reply)
        if self.options.use_state_machine and next_after and not no_question:
            fixed = reply if {"price_answer", "quick_answer"} & set(res.flags) else ""
            if fixed:
                # A text of the profile or of the price list is sent as it is, only the question is added.
                question = self._ask(t, next_after, fields, lang)
                reply = f"{fixed} {question}".strip() if "\n" not in fixed else f"{fixed}\n{question}".strip()
                res.flags.append("question_added")
            else:
                question = self._ask(t, next_after, fields, lang)
                reply = self._ensure_question(reply, next_after, res, lang, known=fields, question=question)
                said = reply.replace(question, "").strip(" .!")
                acks = {a.strip(" .!").lower() for a in (self.rules.acks.get(lang) or self.rules.acks.get("ru") or [])}
                if (textutil.looks_like_question(text) and not {"greeting", "thanks", "bot_question"} & set(res.flags)
                        and (not said or said.lower() in acks or _ONLY_ACK_RE.fullmatch(said))):
                    # "А к какому можно?" and only our own question back: the customer must not be ignored.
                    res.flags.append("question_to_manager")
                    lead_in = self.rules.msg("question_passed", t.language) if soft else ""
                    reply = f"{lead_in or self.rules.msg('manager_will_clarify', t.language)} {question}".strip()
            digits = len(textutil.digits_only(text))
            cut = bool(re.fullmatch(r"\D{0,12}(?:\+\s?7|8)[\s(-]*7\d{2}[\d\s()-]*", text)) and digits in (9, 10, 12) and not fields.get("phone")
            if (cut or next_field == next_after == "phone") and 7 <= digits <= 13 and not fixed and not textutil.looks_like_question(text):
                # "8701123456": a digit is missing or extra, the customer should know why he is asked again.
                res.flags.append("phone_incomplete")
                reply = self.rules.msg("phone_incomplete", lang) or PHONE_INCOMPLETE.get(lang) or PHONE_INCOMPLETE["ru"]
            sent = [h[1].strip() for h in t.history if h[0] == "out"]
            if fixed and reply.strip() in sent:
                reply = fixed  # asked again: the answer again, without repeating our own question
            elif reply.strip() in sent:
                # The same long reply three times in a row reads like a broken bot.
                lead_in = "" if {"greeting", "thanks"} & set(res.flags) else self.rules.ack(lang, len(sent))
                reply = self._ensure_question(lead_in, next_after, res, lang, known=fields, question=self._ask(t, next_after, fields, lang))
                res.flags.append("repeat_replaced")
        state = next_state(state, Event.FIELD_EXTRACTED)
        return await self._reply(t, res, reply, fields, state, ask_phone=next_after == "phone")

    def _ensure_question(self, reply: str, next_field: str, res: TurnResult, lang: str = "ru",
                         known: dict[str, Any] | None = None, question: str = "") -> str:
        """Make sure the reply moves the dialogue on: it must ask for the next missing field.

        Small models sometimes answer with a bare signature ("Консультант ..."), a statement
        without a question, or repeat an old question. Then the fixed question for the next
        field is used, appended or put in place of the model's question.
        """
        question = question or self.rules.question(next_field, lang)
        if not question:
            return reply
        text = self._drop_known_asks((reply or "").strip(), known or {}, next_field, res)
        if question in text:
            return text
        persona = self.rules.company.get("name", "").lower()
        degenerate = len(text) < 3 or bool(persona and persona in text.lower() and len(text) < len(persona) + 20)
        if degenerate:
            res.flags.append("reply_replaced")
            return question
        if "?" not in text and _ASK_RE.search(text) and self.rules.asks_about(text, next_field):
            return text  # "Уточните, пожалуйста, объём в метрах." asks without a question mark
        if "?" not in text:
            res.flags.append("question_added")
            return f"{text} {question}"
        if not self.rules.asks_about(text, next_field):
            statements = [p for p in re.split(r"(?<=[.!?])\s+", text) if p and "?" not in p]
            res.flags.append("question_replaced")
            return " ".join([*statements, question])
        return text

    def _drop_known_asks(self, text: str, known: dict[str, Any], next_field: str, res: TurnResult) -> str:
        """Remove sentences that ask again for a field the card already has.

        A small model often keeps asking "уточните ваш город" after the customer has named it,
        which reads as if the agent did not listen. Only fields with topic words in the profile
        are checked, and only sentences that ask (a question mark or a request word).
        """
        if not text:
            return text
        parts = re.split(r"(?<=[.!?])\s+", text)
        kept: list[str] = []
        for part in parts:
            asks = "?" in part or bool(_ASK_RE.search(part))
            # Known fields must not be asked again; other missing fields wait for their turn
            # (one question at a time). A sentence that also asks for the next field stays.
            others = [name for name in self.rules.question_topics if name != next_field and self.rules.question_topics[name]]
            repeated = asks and (
                (not self.rules.asks_about(part, next_field) and any(self.rules.asks_about(part, name) for name in others))
                # "В какой город доставить?" is about the city, although "какой" also fits the product.
                or any(known.get(name) and self.rules.names_topic(part, name)
                       and (not self.rules.names_topic(part, next_field)
                            or (self.rules.names_topic(part, name, directly=True)
                                and not self.rules.names_topic(part, next_field, directly=True))) for name in others))
            if repeated:
                continue
            kept.append(part)
        if len(kept) != len(parts):
            res.flags.append("known_ask_dropped")
        return " ".join(kept).strip()

    # ======================================================================= steps
    async def _retrieve(self, text: str, fields: dict[str, Any]) -> list[Chunk]:
        if not (self.options.use_retrieval and self.retriever):
            return []
        query = text
        if len(text) < 25 and fields.get("product_details"):
            query = f"{fields['product_details']} {text}"
        try:
            return await self.retriever.search(query)
        except Exception as exc:
            log.warning("retrieval failed: %s", exc)
            return []

    async def _person_then_answer(self, t: _Turn, text: str, messages: list[Any], ask: bool) -> tuple[bool, int, _LLMOutcome]:
        """The question "is a person wanted?" and then the usual answer."""
        person, spent = False, 0
        if ask:
            last = next((body or "" for d, body in reversed(t.history) if d == "out"), "")
            question = re.split(r"(?<=[.!?])\s+", last.strip())[-1][-200:]
            person, spent = await asks_for_person(self.llm, text, question, self.options.llm_timeout_s)
        return person, spent, await self._call_llm(messages)

    async def _call_llm(self, messages: list[Any]) -> _LLMOutcome:
        categories = list(self.rules.categories)
        schema = self.schema if self.options.use_schema else None
        attempts = 0
        last = LLMResult()
        unavailable_errors = 0
        valid_first: bool | None = None
        msgs = list(messages)
        max_attempts = 1 + self.options.llm_retries
        while attempts < max_attempts:
            attempts += 1
            last = await self.llm.generate(msgs, schema, self.options.llm_timeout_s)
            if last.error:
                unavailable_errors += 1
                # With a fixed seed the same request fails the same way (seen with constrained JSON
                # decoding returning HTTP 500), so the retry changes the request a little.
                msgs = [*messages, ChatMessage("user", RETRY_AFTER_ERROR)]
                continue
            try:
                out = parse_model_output(last.text, categories)
            except OutputError as exc:
                if valid_first is None:
                    valid_first = False
                if not self.options.use_validation:
                    return _LLMOutcome(None, last, attempts, str(exc), False)
                msgs = [*messages, retry_message(str(exc))]
                last.extra["validation_error"] = str(exc)
                continue
            if valid_first is None:
                valid_first = True
            return _LLMOutcome(out, last, attempts, None, bool(valid_first))
        if unavailable_errors == attempts:
            return _LLMOutcome(None, last, attempts, "unavailable", False)
        return _LLMOutcome(None, last, attempts, "invalid", False)

    def _trace(self, t: _Turn, outcome: _LLMOutcome, chunks: list[Chunk], flags: list[str]) -> LlmTrace:
        r = outcome.result
        return LlmTrace(
            id=uuid.uuid4(), conversation_id=t.conv.id, message_id=t.msg.id,
            model_name=r.model or getattr(self.llm, "name", ""), model_digest=r.digest or self.model_digest,
            prompt_version=PROMPT_VERSION, retrieved_chunk_ids=[c.id for c in chunks],
            raw_output=r.text[:8000], schema_valid=outcome.output is not None, attempts=outcome.attempts,
            flags=list(flags), latency_ms=r.latency_ms, tokens_in=r.tokens_in, tokens_out=r.tokens_out,
            error=(f"{outcome.error}: {r.error}" if outcome.error and r.error else outcome.error)
            or r.extra.get("validation_error"),
        )

    async def _reply(self, t: _Turn, res: TurnResult, text: str, fields: dict[str, Any], state: State,
                     ask_phone: bool = False) -> TurnResult:
        if "person_offered" in res.flags:
            text = f"{text}\n\n{PERSON_OFFER['kk' if t.language == 'kk' else 'ru']}"
        self._save_lead(t, fields)
        t.conv.state = state
        res.choices = self._offered(t, text, fields, State(state))
        await self._send(t, _own_gender(text), ask_phone, res.choices)
        if "question_to_manager" in res.flags and self.rules.model_handoff == "soft":
            await self._tell(t, self._customer_wrote(t, t.msg.body or "", "Вопрос клиента, на который бот не ответил"))
        res.state, res.reply, res.ask_phone = state, text, ask_phone
        res.fields, res.qualification, res.missing = dict(t.lead.fields), t.lead.qualification, list(t.lead.missing_fields)
        return res

    def _offered(self, t: _Turn, text: str, fields: dict[str, Any], state: State) -> list[str]:
        """Buttons under the reply, only when it really asks this question."""
        if state == State.CONFIRMING:
            question = self.rules.msg("confirm_question", t.language)
            return self.rules.choices("confirm", t.language, fields) if question and question in text else []
        asked = self.rules.next_field_to_ask(fields) if state == State.COLLECTING and self.options.use_state_machine else None
        return self.rules.choices(asked, t.language, fields) if asked and self.rules.was_asked(asked, t.language, fields, text) else []

    async def _same_again(self, t: _Turn, fields: dict[str, Any], lang: str) -> str:
        """"Мне то же самое, что в прошлый раз": product and city of his last accepted request; the amount is asked again."""
        rows = (await t.s.execute(select(Lead.fields).join(Conversation, Lead.conversation_id == Conversation.id).where(
            Conversation.contact_id == t.contact.id, Conversation.id != t.conv.id, Conversation.state == State.DONE.value)
            .order_by(Conversation.started_at.desc()).limit(3))).scalars().all()
        last = next((f for f in rows if f and f.get("product_details") and "уточнит менеджер" not in str(f["product_details"])), None)
        if last is None:
            return SAME_UNKNOWN["kk" if lang == "kk" else "ru"]
        for name in ("product_category", "product_details", "city"):
            if last.get(name) and not fields.get(name):
                fields[name] = last[name]
        fields["intent"] = fields.get("intent") or "buy"
        fields["same_as"] = ", ".join(str(last[k]) for k in ("product_details", "city") if last.get(k))
        what = ", ".join(str(last[k]) for k in ("product_details", "quantity", "city") if last.get(k) and "уточнит" not in str(last[k]))
        return SAME_AGAIN["kk" if lang == "kk" else "ru"].format(what=what)

    def _gives_data(self, text: str) -> bool:
        """"Караганда, Степной 3", "к воскресенью", "два счёта": an answer to another question, not a refusal of this one."""
        today = datetime.now(ZoneInfo(self.rules.work_hours.tz)).date()
        return bool(self.rules.city_in(text) or self.rules.quantity_in(text) or textutil.deadline_in(textutil.deadline_spelling(text), today)
                    or self.rules.category_hits(self.rules.fix_typos(text)) or _WISH_RE.search(text) or textutil.find_phone(text)
                    or self.rules.mentions("fulfilment", text))

    @staticmethod
    def _add_wish(fields: dict[str, Any], text: str) -> None:
        said, known = " ".join(text.split())[:160], str(fields.get("wishes") or "")
        if said.lower() not in known.lower():
            fields["wishes"] = f"{known}; {said}"[-400:].lstrip("; ") if known else said

    def _note_wish(self, fields: dict[str, Any], text: str, res: TurnResult) -> None:
        """"Звоните после шести", "счёт на две фирмы": the manager and the customer see it in the card."""
        if _WISH_RE.search(text) and "?" not in text:
            self._add_wish(fields, text)
            res.flags.append("wish_noted")

    def _yes_with_a_wish(self, text: str) -> bool:
        rest = _WISH_RE.sub(" ", text)
        first = re.match(r"\W*(\w+)", text)
        return bool(first and self.rules.confirmation(first.group(1)) and not re.search(r"\d", rest) and not self.rules.city_in(rest)
                    and not self.rules.category_hits(rest) and not re.search(r"(?i)исправ|измен|помен|замен|неверн|неправ", rest))

    def _agrees_again(self, text: str, fields: dict[str, Any], before: dict[str, Any]) -> bool:
        """True if the message starts with yes and changes nothing in the card: it repeats what is there or adds a request to the manager."""
        first = re.match(r"\W*(\w+)", text)
        if not first or not self.rules.confirmation(first.group(1)) or "?" in text or _BUT_RE.search(text):
            return False
        if any(before.get(k) and fields.get(k) != before.get(k) for k in LEAD_FIELDS if k not in ("intent", "project_type")):
            return False
        if any(fields.get(k) and not before.get(k) for k in LEAD_FIELDS if k not in ("intent", "project_type", "fulfilment")):
            return False  # "Да, компания ТОО Ромашка": new data are shown before they are accepted
        card = " ".join(str(before.get(k) or "") for k in (*LEAD_FIELDS, "deadline_text")).lower()
        numbers = set(re.findall(r"\d+", textutil.words_to_digits(text.lower(), NUMBER_WORDS)))
        if not numbers <= set(re.findall(r"\d+", card)):
            return False
        new = [w for w in re.findall(r"[^\W\d_]{4,}", text.lower()) if w[:4] not in card and not self.rules.only_agrees(w) and w not in NUMBER_WORDS
               and not re.fullmatch(UNIT_RE, w)]
        if new and not any(fields.get(k) and not before.get(k) for k in LEAD_FIELDS):
            self._add_wish(fields, text)
        return True

    async def _sorry(self, t: _Turn, res: TurnResult, fields: dict[str, Any], text: str, state: State) -> TurnResult:
        """An upset customer: apology, a note to the manager, and nothing from the old story goes into the new request."""
        res.flags.append("grievance")
        said = any(d == "out" and self.rules.msg("grievance", t.language) in (body or "") for d, body in t.history)
        if not said:
            await self._tell(t, self._customer_wrote(t, text, "Клиент недоволен прошлым разом"))
        self._add_wish(fields, f"недоволен: «{' '.join(text.split())[:120]}»")
        asked = self.rules.next_field_to_ask(fields)
        lead_in = self.rules.msg("grievance_again" if said else "grievance", t.language) or self.rules.msg("grievance", t.language)
        question = self._ask(t, asked, fields, t.language) if asked else self.rules.msg("confirm_question", t.language)
        return await self._reply(t, res, f"{lead_in} {question}".strip(), fields, state)

    async def _cancelled(self, t: _Turn, res: TurnResult, fields: dict[str, Any], text: str) -> TurnResult:
        """The request is closed; the manager learns it at once and sees it in the card, so nobody calls for nothing."""
        res.flags.append("cancelled")
        t.forced_class = "COLD"
        fields["asks_terms"] = f"клиент отказался: «{' '.join(text.split())[:100]}»"
        t.conv.closed_at = utcnow()
        await self._tell(t, self._customer_wrote(t, text, "Клиент отказался от заявки"))
        return await self._reply(t, res, self.rules.msg("cancelled", t.language), fields,
                                 next_state(State(t.conv.state), Event.CANCELLED))

    async def _finish(self, t: _Turn, res: TurnResult, fields: dict[str, Any], reply: str | None = None) -> TurnResult:
        state = State(t.conv.state)
        state = next_state(state, Event.CONFIRMED) if state == State.CONFIRMING else State.DONE
        t.conv.closed_at = utcnow()
        t.sync_reason = "done"
        return await self._reply(t, res, reply or self.rules.msg("done", t.language), fields, state)

    async def _handoff(self, t: _Turn, res: TurnResult, reason: str, fields: dict[str, Any],
                       reply: str | None = None) -> TurnResult:
        state = State(t.conv.state)
        state = next_state(state, Event.HANDOFF)
        t.conv.auto_reply = False
        t.s.add(Handoff(conversation_id=t.conv.id, reason=reason))
        t.sync_reason = reason
        res.handoff_reason = reason
        cap = self.rules.handoff_class_cap.get(reason)
        if cap and not t.forced_class:
            t.class_cap = cap
        return await self._reply(t, res, reply or (
            (self.rules.msg(f"handoff_{reason}_called", t.language) if fields.get("phone") else "")  # the number is known: not asked again
            or self.rules.msg(f"handoff_{reason}", t.language) or self.rules.msg("handoff", t.language)), fields, state)

    @staticmethod
    async def _own_name(t: _Turn, fields: dict[str, Any], first_turn: bool) -> None:
        """Only the name the customer gave himself, in this dialogue or in an earlier one; not the messenger's."""
        shown = textutil.clean_name(t.contact.name)
        said = " ".join(body or "" for d, body in t.history if d == "in").lower()
        if fields["name"] and fields["name"] == shown and shown.split()[0].lower() not in said:
            fields["name"] = ""  # filled in before the setting was switched on
        if first_turn and not fields["name"]:
            rows = (await t.s.execute(select(Lead.fields).join(Conversation, Lead.conversation_id == Conversation.id).where(
                Conversation.contact_id == t.contact.id, Conversation.id != t.conv.id)
                .order_by(Conversation.started_at.desc()).limit(5))).scalars().all()
            names = [str((f or {}).get("name") or "") for f in rows]
            fields["name"] = next((n for n in names if n and n not in (shown, GAVE_UP)), "")

    async def _stop_asking(self, t: _Turn, res: TurnResult, fields: dict[str, Any], text: str) -> bool:
        """The same question is asked twice at most. Then the field is marked for the manager and the dialogue
        goes on; without a phone or a product there is nothing to go on with, and the manager takes over (True)."""
        if textutil.looks_like_question(text):
            return False
        promised = bool(_WILL_ANSWER_RE.search(text))  # the customer asks something himself or is about to answer: that is not a refusal
        turns = [*t.history, ("in", text)]
        for _ in range(len(LEAD_FIELDS)):
            asked = self.rules.next_field_to_ask(fields)
            if not asked or not self.rules.question(asked, t.language):
                return False
            known = dict(fields)

            def was_asked(body: str | None, name: str = asked, card: dict[str, Any] = known) -> bool:
                return self.rules.was_asked(name, t.language, card, body or "")

            # Only questions the customer passed over count, not those he met with a question of his own.
            passed_over = sum(1 for (d, body), (d2, answer) in zip(turns, turns[1:], strict=False)
                              if d == "out" and was_asked(body) and d2 == "in" and not self._gives_data(answer) and not self.rules.grievance(answer)
                              and not textutil.looks_like_question(answer) and not _WILL_ANSWER_RE.search(answer))
            helped = self.rules.msg("help_choose", t.language) if asked == "product_category" else ""
            if helped:  # "не знаю" to our help is one more refusal; "сарай" is an answer
                passed_over += sum(1 for (d, body), (d2, answer) in zip(turns, turns[1:], strict=False)
                                   if d == "out" and helped in (body or "") and d2 == "in" and self.rules.says_unknown(answer))
            asks = sum(1 for d, body in t.history if d == "out" and was_asked(body))
            # Without a product or a phone there is nothing to go on with, so one more try before the manager is called.
            patience = 3 if asked in ("product_category", "phone") and (len(text.split()) <= 4 or asked == "product_category") and not _REFUSES_TO_SAY_RE.search(text) else 2
            if asks < MAX_ASKS and (promised or passed_over < patience):
                return False
            res.flags.append(f"gave_up:{asked}")
            if asked not in ("product_details", "quantity", "city", "urgency", "name") or not self.rules.unknown_value:
                return True
            fields[asked] = (f"{fields[asked]}, размер уточнит менеджер" if asked == "product_details" and self.rules.size_missing(fields)
                             else f"{fields[asked]}, единицу уточнит менеджер" if asked == "quantity" and self.rules.unit_missing(fields)
                             else GAVE_UP)
        return False

    def _just_asked(self, t: _Turn, name: str, fields: dict[str, Any]) -> bool:
        last = next((body or "" for d, body in reversed(t.history) if d == "out"), "")
        return self.rules.was_asked(name, t.language, fields, last)

    def _nothing_named(self, t: _Turn, res: TurnResult, fields: dict[str, Any], text: str, fixed: str) -> str:
        """The reply to a customer who has not named any material and says nothing about it: "не знаю", "да",
        "посмотрю КП и напишу". "" when there is something to read in the message; then it goes the usual way."""
        lang, words = t.language, len(text.split())
        helped = self.rules.msg("help_choose", lang)
        if (not helped or words > 6 or "?" in text or re.search(r"\d", text) or fields.get("product_details")
                or self.rules.next_field_to_ask(fields) != "product_category" or self._gives_data(text) or self.rules.off_list(fixed)
                or self.rules.quick_answer(fixed, lang, question=False) or self.rules.fact_answer(fixed, lang) or self.rules.grievance(text)):
            return ""
        question = self.rules.question("product_category", lang)
        sent = [body or "" for d, body in t.history if d == "out"]
        if self.rules.says_unknown(text) or self.rules.says_unknown(fixed):
            res.flags.append("help_choose")
            return f"{IN_OWN_WORDS.get(lang) or IN_OWN_WORDS['ru']} {question}" if any(helped in body for body in sent) else helped
        if self.rules.msg("take_your_time", lang) and (_NOT_READY_RE.search(text) or self.rules.only_denies(text)):
            res.flags.append("not_ready")
            return self.rules.msg("take_your_time", lang)
        if _FILLER_RE.fullmatch(text) or (self.rules.only_agrees(text) and not self.rules.is_thanks(text)):
            res.flags.append("empty_answer")
            lead_in = NOT_CLEAR.get(lang) or NOT_CLEAR["ru"]
            reply = f"{lead_in} {question}"
            return f"{lead_in} {self._ask(t, 'product_category', fields, lang)}" if reply in sent else reply
        return ""

    def _not_about_goods(self, t: _Turn, text: str, lang: str) -> str:
        """Small talk, a joke, an offer of services: not the same sentence every time."""
        chatter = textutil.looks_like_question(text) or len(text.split()) <= 7
        keys = ("off_topic", "small_talk", "not_a_lead") if chatter and self.rules.msg("small_talk") else ("not_a_lead", "off_topic", "small_talk")
        texts = [m for m in (self.rules.msg(k, lang) for k in keys) if m]
        sent = [body or "" for d, body in t.history if d == "out"]
        fresh = [m for m in texts if not any(m in b for b in sent)]
        return fresh[0] if fresh else min(texts, key=lambda m: max(i for i, b in enumerate(sent) if m in b))

    def _ask(self, t: _Turn, name: str, fields: dict[str, Any], lang: str) -> str:
        return self.rules.ask_text(name, lang, fields, [body or "" for d, body in t.history if d == "out"])

    def _save_lead(self, t: _Turn, fields: dict[str, Any]) -> None:
        clean = {k: v for k, v in fields.items() if v not in (None, "")}
        t.lead.fields = clean
        t.lead.missing_fields = self.rules.missing_fields(clean)
        label = t.forced_class or self.rules.classify(clean)
        if clean.get("asks_terms") and not t.class_cap:
            t.class_cap = self.rules.handoff_class_cap.get("out_of_scope")  # the manager's rule of 14.12: WARM in any case
        rank = {"COLD": 0, "WARM": 1, "HOT": 2}
        if t.class_cap and rank.get(label, 0) > rank.get(t.class_cap, 2):
            label = t.class_cap  # "договор, счёт" stays WARM even when the lead is urgent
        t.lead.qualification = label
        t.lead.schema_version = SCHEMA_VERSION

    async def _tell(self, t: _Turn, text: str) -> None:
        """A note to the managers about this message."""
        if t.pause:
            await t.pause.over()
        await self.notifier.notify(text)

    async def _send(self, t: _Turn, text: str, ask_phone: bool, choices: list[str] | None = None, kind: str = "text") -> None:
        """Send the reply. A channel error does not lose the turn: the lead data is still saved
        and the manager is told that the customer did not get an answer."""
        if t.pause:
            await t.pause.over()
        if not any(d == "out" for d, _ in t.history) and not t.disclosed and self.rules.msg("welcome"):
            # A configured welcome (who answers, the price list file) goes first as its own message.
            t.disclosed = True
            await self.send_welcome(t.s, t.conv, t.contact, t.language)
            greet = self.rules.msg("greeting_again", t.language)
            if greet and text.startswith(greet) and text[len(greet):].strip():
                text = text[len(greet):].strip()
        if not any(d == "out" for d, _ in t.history) and not t.disclosed:
            # The first message of a conversation says that an automated assistant is answering
            # (informing users about AI systems; text in config, messages.ai_disclosure).
            note = self.rules.msg("ai_disclosure_kk" if t.language == "kk" else "ai_disclosure")
            greet = self.rules.msg("greeting_again", t.language)
            if note and note not in text:
                if greet and text.startswith(greet):
                    text = f"{greet} {note}\n{text[len(greet):].strip()}"  # "Здравствуйте! Вам отвечает…"
                else:
                    text = f"{note}\n{text}"
            t.disclosed = True
        sender = self.senders.get(t.contact.channel)
        out_id = None
        if sender is not None:
            msg = OutboundMessage(chat_id=t.contact.external_chat_id, text=text,
                                  ask_phone=ask_phone and t.contact.channel == "telegram", choices=choices or [])
            for attempt in (1, 2):
                try:
                    out_id = await sender.send(msg)
                    break
                except Exception as exc:
                    log.warning("send to %s failed (attempt %d): %s", t.contact.channel, attempt, exc)
                    if attempt == 1:
                        await asyncio.sleep(1.0)
                    else:
                        kind = "send_failed" if kind == "text" else kind  # "limit" stays: the managers are told once an hour
                        await self.notifier.notify(
                            f"Не удалось отправить ответ клиенту ({t.contact.channel}, "
                            f"{t.contact.name or t.contact.external_chat_id}, {t.contact.phone or 'без телефона'}): "
                            f"{str(exc)[:200]}")
        else:
            log.warning("no sender for channel %s", t.contact.channel)
        t.s.add(Message(conversation_id=t.conv.id, channel=t.contact.channel, direction="out", kind=kind,
                        channel_message_id=None if out_id is None else f"out:{out_id}", body=text))

    async def _lead_for(self, s: AsyncSession, conv: Conversation) -> Lead:
        lead = (await s.execute(select(Lead).where(Lead.conversation_id == conv.id))).scalar_one_or_none()
        if lead is None:
            lead = Lead(conversation_id=conv.id, fields={}, missing_fields=[], qualification="COLD", confidence=0.0)
            s.add(lead)
            await s.flush()
        return lead

    async def _history(self, s: AsyncSession, conv_id: uuid.UUID, exclude: Message) -> list[tuple[str, str]]:
        """What was said before this message; later messages of a burst are still waiting for their turn."""
        rows = (await s.execute(
            select(Message.direction, Message.body).where(
                Message.conversation_id == conv_id, Message.id != exclude.id, Message.kind != "joined",
                or_(Message.direction == "out", Message.processed_at.is_not(None)))
            .order_by(Message.created_at, Message.id)
        )).all()
        return [(r.direction, r.body) for r in rows if r.body]

    # ======================================================================= manager actions
    async def send_welcome(self, s: AsyncSession, conv: Conversation, contact: Contact, lang: str = "ru") -> str:
        """Welcome message and, if configured, the price list file (messages.welcome, welcome_document)."""
        text = self.rules.msg("welcome", lang)
        if not text:
            return ""
        sender = self.senders.get(contact.channel)
        if sender is not None:
            try:
                await sender.send(OutboundMessage(chat_id=contact.external_chat_id, text=text))
                doc = self.rules.msg("welcome_document")
                send_doc = getattr(sender, "send_document", None)
                if doc and send_doc is not None and Path(doc).is_file():
                    await send_doc(contact.external_chat_id, doc, self.rules.msg("welcome_document_caption", lang))
            except Exception as exc:
                log.warning("welcome to %s failed: %s", contact.channel, exc)
        s.add(Message(conversation_id=conv.id, channel=contact.channel, direction="out", kind="welcome", body=text))
        return text

    async def start_new(self, channel: str, chat_id: str, name: str | None = None) -> None:
        """The customer asked for a clean start (/start, /new): open conversations are closed,
        a new one begins with the welcome. Old leads stay in the database and the CRM."""
        async with self.sessionmaker() as s:
            contact = (await s.execute(select(Contact).where(
                Contact.channel == channel, Contact.external_chat_id == chat_id))).scalar_one_or_none()
            if contact is None:
                contact = Contact(channel=channel, external_chat_id=chat_id, name=name)
                s.add(contact)
                await s.flush()
            for conv in (await s.execute(select(Conversation).where(
                    Conversation.contact_id == contact.id,
                    Conversation.state.not_in([st.value for st in FINAL_STATES])))).scalars().all():
                conv.state = State.CLOSED.value
                conv.auto_reply = False
                conv.closed_at = utcnow()
            fresh = Conversation(contact_id=contact.id, state=State.NEW.value)
            s.add(fresh)
            await s.flush()
            await self.send_welcome(s, fresh, contact, contact.language or "ru")
            await s.commit()

    async def release(self, conversation_id: uuid.UUID) -> str:
        async with self.sessionmaker() as s:
            conv = await s.get(Conversation, conversation_id)
            if conv is None:
                raise KeyError(conversation_id)
            conv.state = next_state(conv.state, Event.BACK_TO_DONE if conv.closed_at is not None else Event.MANAGER_RELEASED)
            conv.auto_reply = True
            conv.misunderstandings = 0
            conv.invalid_outputs = 0
            open_handoffs = (await s.execute(
                select(Handoff).where(Handoff.conversation_id == conv.id, Handoff.released_at.is_(None))
            )).scalars().all()
            for h in open_handoffs:
                h.released_at = utcnow()
            await s.commit()
            return conv.state

    async def close_by_manager(self, conversation_id: uuid.UUID) -> str:
        async with self.sessionmaker() as s:
            conv = await s.get(Conversation, conversation_id)
            if conv is None:
                raise KeyError(conversation_id)
            conv.state = next_state(conv.state, Event.MANAGER_CLOSED)
            conv.closed_at = utcnow()
            await s.commit()
            return conv.state

    async def manager_wrote_in_app(self, channel: str, chat_id: str, text: str, message_id: str) -> bool:
        """A manager answered the customer from the WhatsApp Business app on the same number
        (coexistence). The agent stops answering this chat: the conversation goes to Handoff.

        Returns False if there is no active conversation or the echo was already seen."""
        async with self.sessionmaker() as s:
            contact = (await s.execute(select(Contact).where(
                Contact.channel == channel, Contact.external_chat_id == chat_id))).scalar_one_or_none()
            if contact is None:
                return False
            conv = (await s.execute(
                select(Conversation).where(Conversation.contact_id == contact.id)
                .order_by(Conversation.started_at.desc()).limit(1)
            )).scalar_one_or_none()  # also a finished one: the manager continues it by hand
            if conv is None:
                return False
            echo_id = f"echo:{message_id}"
            seen = (await s.execute(select(Message.id).where(
                Message.channel == channel, Message.channel_message_id == echo_id))).first()
            if seen is not None:
                return False
            s.add(Message(conversation_id=conv.id, channel=channel, direction="out", kind="manager_app",
                          channel_message_id=echo_id, body=text))
            self._step_back(s, conv, "manager_in_app")
            await s.commit()
            return True

    async def manager_reply(self, conversation_id: uuid.UUID, text: str) -> None:
        async with self.sessionmaker() as s:
            conv = await s.get(Conversation, conversation_id)
            if conv is None:
                raise KeyError(conversation_id)
            contact = await s.get(Contact, conv.contact_id)
            assert contact is not None
            sender = self.senders.get(contact.channel)
            out_id = await sender.send(OutboundMessage(chat_id=contact.external_chat_id, text=text)) if sender else None
            s.add(Message(conversation_id=conv.id, channel=contact.channel, direction="out", kind="manager",
                          channel_message_id=None if out_id is None else f"out:{out_id}", body=text))
            self._step_back(s, conv, "manager_reply")
            await s.commit()


