"""Processing of one incoming message: the agent core (docs/07, sections 7.6 and 7.7).

The model suggests a reply and lead fields; code validates them, decides the
state transition, writes the CRM and sends the reply.
"""

from __future__ import annotations

import asyncio
import logging
import re
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from leadagent.channels.base import ChannelSender, OutboundMessage
from leadagent.core import textutil
from leadagent.core.cards import confirmation_text
from leadagent.core.crm_sync import CrmSyncService
from leadagent.core.guardrails import check_reply, strip_internal
from leadagent.core.lead_schema import (
    LEAD_FIELDS,
    SCHEMA_VERSION,
    ModelOutput,
    OutputError,
    output_schema,
    parse_model_output,
)
from leadagent.core.notify import ManagerNotifier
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
from leadagent.db.models import Contact, Conversation, CrmSync, Handoff, Lead, LlmTrace, Message
from leadagent.llm.base import ChatMessage, LLMClient, LLMResult
from leadagent.retrieval.retriever import Retriever
from leadagent.retrieval.store import Chunk
from leadagent.timeutil import utcnow

log = logging.getLogger(__name__)

# Fields whose value must be supported by the customer's words (rules.grounded).
GROUNDED_FIELDS = {"urgency", "project_type", "fulfilment", "city", "quantity", "budget"}
_GREETINGS = {"салем", "сәлем", "салам", "привет", "здравствуйте", "здрасте", "добрый день", "добрый вечер",
              "доброе утро", "сәлеметсіз бе", "сәлеметсіз", "ассалаумағалейкум", "қайырлы күн", "қайырлы таң",
              "қайырлы кеш", "hello", "hi"}
_RU_IN_KK = ("коммерческ", "предложени", "толщ", "уточн", "пожалуйста", "необходим", "поставк", "заявк")
# Words a small model mixes into Kazakh from Kyrgyz or Russian ("болсо", "бул", "менен").
_NOT_KK = {"болсо", "бул", "менен", "кылып", "жана", "эмес", "үчүн", "керек болсо", "принял", "записал"}


def _first_word_of_sentence(name: str, customer_texts: list[str]) -> bool:
    """True if a one-word "name" is only the first word of a longer message ("Шатырға мембрана керек, 250 м2").
    A name given alone or set off by a comma ("Ақерке, пеноплекс керек") stays."""
    if len(name.split()) != 1:
        return False
    for text in customer_texts:
        words = text.split()
        if len(words) >= 4 and words[0].strip(".!").lower() == name.lower():
            return True
    return False


def _kazakh_text_ok(text: str) -> bool:
    """Rough check of a Kazakh reply from a small model: no overlong words, no suffix loops
    ("өлшеміңіздіңіздіңізге"), not too many Russian phrases, no sentence said twice."""
    words = re.findall(r"[а-яёәғқңөұүһі]+", text.lower())
    if not words:
        return True
    if any(len(w) > 20 for w in words):
        return False
    if any(re.search(r"(\w{3,})\1{2,}", w) or re.search(r"(іңіз|ңіз|дің|ның)\w*\1\w*\1", w) for w in words):
        return False
    if sum(1 for w in words if w.startswith(_RU_IN_KK)) > 1:
        return False
    if any(w in _NOT_KK for w in words):
        return False
    sentences = [s.strip().lower() for s in re.split(r"[.!?]+", text) if len(s.strip()) > 15]
    return len(sentences) == len(set(sentences))


# Words that are never a person's name ("Ты бот" was taken as a name).
# "Нужен", "керек": the request itself, not a part of what is needed.
_NEED_WORDS_RE = re.compile(r"(?<![\w-])(?:нужен|нужна|нужно|нужны|надо|керек|қажет)(?![\w-])", re.IGNORECASE)

# "Кеңсеңіз" (your office), "Шатырға" (for the roof), "ТОО Энергосервис": words of the message, not a name.
_NOT_A_NAME_RE = re.compile(r"(?i)(ңіз|ңыз|ғыз|ныз|ніз)\b|\b(тоо|ип|жшс|ао|ооо|llp)\b")

_NOT_NAMES = {"ты", "вы", "бот", "я", "да", "нет", "ок", "это", "менеджер", "клиент", "здесь", "тут", "иә", "жоқ", "сен", "сіз"}
# Words that say nothing about the product in "what is needed".
_DETAIL_FILLER = {"нужен", "нужна", "нужно", "нужны", "керек", "для", "под", "или", "это", "тенге", "тг", "цена", "стоимость",
                  "метр", "метров", "метра", "штук", "шт", "дана", "толщина", "толщиной", "диаметр", "размер", "мм"}
_COMPANY_MARK_RE = re.compile(r"\b(тоо|ип|ооо|ао|llp|жшс|компани\w*|фирм\w*|организаци\w*)\b|«", re.IGNORECASE)
_NEXT_WEEK_RE = re.compile(r"(?i)следующ\w*\s+недел|через\s+(?:неделю|недельку|\d+\s+недел|две\s+недели|пару\s+недель)|келесі\s+апта")
# "Через три дня", "через пару дней", "үш күннен кейін": within a week.
_SOON_RE = re.compile(r"(?i)через\s+(?:(?:[1-7]|один|два|три|четыре|пять|шесть|семь|пару|несколько)\s+)?(?:день|дня|дней)\b"
                      r"|(?:[1-7]|бір|екі|үш|төрт|бес|алты|жеті|бірнеше)\s+күн(?:нен|де|\s+ішінде)")
# Sizes in the customer's own words: "50 мм", "28 на 13", "диаметр 32", "қалыңдығы 19 мм".
_SIZE_RE = re.compile(r"(?i)(?:наружн\w*\s+)?(?:диаметр\w*|толщин\w*|қалыңдығ\w*)\s+(?:трубы\s+|изоляции\s+)?\d+(?:[.,]\d+)?(?:\s*(?:мм|mm))?"
                      r"|\d+(?:[.,]\d+)?\s*(?:на|[xх×*])\s*\d+(?:[.,]\d+)?(?:\s*(?:мм|mm))?"
                      r"|\d+(?:[.,]\d+)?\s*(?:мм|mm|мкм|микрон\w*)(?!\w)")
_SIZE_WORD_RE = re.compile(r"(?i)размер|диаметр|толщин|өлшем|қалыңдығ")
_ASK_RE = re.compile(r"\b(уточните|укажите|подскажите|напишите|оставьте|сообщите|назовите)\b", re.IGNORECASE)
RETRY_AFTER_ERROR = "Ответь ещё раз, коротко: один JSON-объект по схеме, reply — одно-два предложения."
# A lead is created in the CRM (progressive mode) once one of these is known; greetings alone are not leads.
PROGRESS_FIELDS = ("product_category", "product_details", "phone")
# Enum fields that code may fill from clear cue words when the model missed them.
CUE_FIELDS = ("fulfilment", "urgency", "project_type")


@dataclass
class EngineOptions:
    """Switches used by the evaluation (baseline B2 and ablations A1/A2)."""

    use_retrieval: bool = True
    use_state_machine: bool = True
    use_validation: bool = True
    use_guardrails: bool = True
    use_schema: bool = True            # A2: False = no constrained JSON, the reply is parsed from free text
    llm_timeout_s: float = 30.0
    llm_retries: int = 1
    max_history: int = 6
    analysis: bool = False             # a short private analysis before the reply (JSON field "analysis")
    max_reply_chars: int = 700


@dataclass
class TurnResult:
    conversation_id: uuid.UUID | None = None
    state: str = ""
    reply: str | None = None
    ask_phone: bool = False
    fields: dict[str, Any] = field(default_factory=dict)
    qualification: str = ""
    missing: list[str] = field(default_factory=list)
    handoff_reason: str | None = None
    flags: list[str] = field(default_factory=list)
    trace_id: uuid.UUID | None = None
    skipped: bool = False
    schema_valid_first_try: bool | None = None
    latency_ms: int = 0


@dataclass
class _LLMOutcome:
    output: ModelOutput | None
    result: LLMResult
    attempts: int
    error: str | None
    valid_first_try: bool


class Engine:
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
    async def handle_message(self, message_id: uuid.UUID) -> TurnResult:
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
            history = await self._history(s, conv.id, exclude=msg.id)
            turn = _Turn(s=s, msg=msg, conv=conv, contact=contact, lead=lead, history=history)
            fields_before, class_before = dict(lead.fields or {}), lead.qualification
            result = await self._process(turn)
            if restarted:
                result.flags.append(restarted)
            msg.processed_at = utcnow()
            if turn.sync_reason is None and self.progressive_crm and self._is_inquiry(dict(lead.fields or {})):
                # The CRM card follows the dialogue: fields, class, stage and the conversation after every message.
                turn.sync_reason = "progress"
                if self.rules.first_note and conv.auto_reply:
                    now = dict(lead.fields or {})
                    if not self._is_inquiry(fields_before):
                        turn.sync_reason = "started"  # the managers see the customer at once and can take the chat over
                    elif (now.get("phone") and not fields_before.get("phone")) or (
                            lead.qualification == "HOT" and class_before != "HOT"):
                        turn.sync_reason = "updated"  # a phone to call or a hot lead: worth a second note
            if turn.sync_reason is not None:
                # Recorded in the same transaction: if the process dies before the CRM call,
                # the worker finds this "pending" row on start and sends the lead (CrmSyncService.retry_pending).
                exists = (await s.execute(select(CrmSync.id).where(CrmSync.lead_id == lead.id))).first()
                if exists is None:
                    s.add(CrmSync(lead_id=lead.id, crm=self.crm_sync.crm.name, status="pending", attempts=0))
            await s.commit()
        if turn.sync_reason == "progress":
            await self.crm_sync.sync(lead.id, notify=False)
        elif turn.sync_reason is not None:
            await self.crm_sync.sync(lead.id, reason=turn.sync_reason if turn.sync_reason != "done" else None)
        return result

    @staticmethod
    def _is_inquiry(fields: dict[str, Any]) -> bool:
        """True once the customer has named a product, left a phone or asked to buy, for a price or for advice."""
        return any(fields.get(k) for k in PROGRESS_FIELDS) or fields.get("intent") in (
            "buy", "price", "availability", "consultation")

    async def _fresh_conversation(self, s: AsyncSession, conv: Conversation,
                                  msg: Message) -> tuple[Conversation, str]:
        """A customer who comes back after a long pause starts a new conversation, and a chat left with
        the manager returns to the agent after a while, so that nobody is left without an answer."""
        last = conv.last_inbound_at
        if last is None or msg.created_at is None:
            return conv, ""
        gap_h = (msg.created_at - last).total_seconds() / 3600
        state = State(conv.state)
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
            if opened is not None and (msg.created_at - opened).total_seconds() / 3600 >= self.rules.handoff_release_hours:
                conv.state = next_state(state, Event.MANAGER_RELEASED)
                conv.auto_reply = True
                conv.misunderstandings = 0
                for h in (await s.execute(select(Handoff).where(
                        Handoff.conversation_id == conv.id, Handoff.released_at.is_(None)))).scalars().all():
                    h.released_at = utcnow()
                return conv, "handoff_released_by_time"
        return conv, ""

    # ======================================================================= turn
    async def _process(self, t: _Turn) -> TurnResult:
        res = TurnResult(conversation_id=t.conv.id)
        state = State(t.conv.state)
        text = (t.msg.body or "").strip()
        t.conv.last_inbound_at = t.msg.created_at

        if state == State.HANDOFF:
            await self.notifier.notify(
                f"Клиент написал в чат на ручной обработке ({t.contact.channel}, {t.contact.name or t.contact.external_chat_id}):\n{text}")
            res.state = state
            res.flags.append("handoff_active")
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
            return res

        if not t.conv.auto_reply:
            # Paused by the customer (/stop) or the manager: the message is kept, no answer.
            res.state = state
            res.flags.append("paused")
            return res

        first_turn = state == State.NEW
        if state == State.NEW:
            state = next_state(state, Event.GREETED)
        elif state == State.SILENT:
            state = next_state(state, Event.CUSTOMER_REPLIED)
        t.conv.state = state

        fields = {k: t.lead.fields.get(k, "") for k in LEAD_FIELDS}
        if not fields["phone"] and t.contact.phone:
            fields["phone"] = t.contact.phone
        if not fields["name"] and t.contact.name:
            fields["name"] = textutil.clean_name(t.contact.name)
        lang = textutil.detect_language_in_dialogue(text, t.contact.language) if text else t.contact.language
        t.language = lang
        t.contact.language = lang
        phone = textutil.find_phone(text)
        if phone:
            fields["phone"] = phone
            t.contact.phone = phone  # the latest number the customer wrote is the one to call

        if t.msg.kind == "unsupported" and self.rules.attachment_handoff:
            # B2B: a file or photo is usually a specification or a project. The manager reads it.
            t.forced_class = self.rules.attachment_class or None
            return await self._handoff(t, res, "attachment", fields,
                                       reply=self.rules.msg("attachment_handoff", t.language) or None)
        if t.msg.kind == "unsupported" and not text:
            return await self._reply(t, res, self.rules.msg("unsupported_media", t.language), fields, state)

        # The same text with misspelt or cut-short product words fixed ("пенаплекс", "мембр"): used to
        # match the profile's rules and to search the knowledge base; the card keeps the customer's words.
        mtext = self.rules.fix_typos(text) if self.options.use_state_machine else text
        reason = self.rules.handoff_reason(text)
        pending: str | None = None
        if reason in ("out_of_scope", "customer_request") and self.options.use_state_machine:
            # "Выставьте счёт за 100 м трубки 42×13": the manager takes over, but the card should
            # still carry what the customer wrote, so the model reads the message first.
            pending = reason
        elif reason:
            return await self._handoff(t, res, reason, fields)

        if state == State.CONFIRMING:
            answer = self.rules.confirmation(text)
            if answer is True:
                return await self._finish(t, res, fields)
            state = next_state(state, Event.CORRECTED)
            t.conv.state = state

        if (self.options.use_state_machine and self.rules.unknown_fields and self.rules.says_unknown(text)
                and not self.rules.always_answer(mtext)):
            # ("Не знаю, подскажите, что у вас есть" asks for the range: nothing is marked unknown.)
            asked = self.rules.next_field_to_ask(fields)
            if asked in self.rules.unknown_fields:
                # "Не знаю диаметр": the field is marked for the manager and the agent moves on.
                fields[asked] = self.rules.unknown_value
                res.flags.append(f"unknown:{asked}")

        chunks = await self._retrieve(mtext, fields)
        next_field = self.rules.next_field_to_ask(fields) if self.options.use_state_machine else None
        ctx = TurnContext(customer_text=text, history=trim_history(t.history, self.options.max_history), known_fields=fields,
                          next_field=next_field, chunks=chunks, language=lang, first_turn=first_turn)
        canary = self.canary
        messages = build_messages(self.rules, ctx, canary, self.options.analysis)
        if textutil.looks_like_injection(text):
            res.flags.append("injection_suspected")

        outcome = await self._call_llm(messages)
        res.schema_valid_first_try = outcome.valid_first_try
        res.latency_ms = outcome.result.latency_ms
        trace = self._trace(t, outcome, chunks, res.flags)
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

        customer_texts = [h[1] for h in t.history if h[0] == "in"] + [text]
        if self.options.use_state_machine:
            # "пенаплекс 50": the corrected word counts as the customer's own ("Пеноплекс 50 мм" in the card).
            customer_texts += [f for f in (self.rules.fix_typos(x) for x in customer_texts) if f not in customer_texts]
        before = dict(fields)
        fields, dropped = self._merge(fields, out, customer_texts)
        if self.options.use_state_machine and (self.rules.is_greeting(text) or self.rules.is_thanks(text)):
            fields, dropped = dict(before), []  # "Привет" says nothing about the order, whatever the model filled in
        if self.options.use_state_machine:
            # Simple choices the customer stated with clear words ("заберу сам", "сегодня") are taken by
            # code when the model missed them; only one matching value counts, otherwise nothing is set.
            for name in CUE_FIELDS:
                if not fields.get(name):
                    value = self.rules.cue_value(name, text)
                    if value:
                        fields[name] = value
                        res.flags.append(f"cue:{name}")
            if not fields.get("urgency") and _SOON_RE.search(text):
                fields["urgency"] = "this_week"
                res.flags.append("cue:urgency")
            stated = bool(self.rules.cue_value("urgency", text) or _SOON_RE.search(text))
            later = before.get("urgency") == "planning" and not stated and any(
                _NEXT_WEEK_RE.search(x) for x in customer_texts)
            if fields.get("urgency") == "this_week" and (_NEXT_WEEK_RE.search(text) or later):
                # "На следующей неделе" is not "this week": the model reads "неделя" and picks this_week,
                # also on the next turns, when it reads the history again.
                fields["urgency"] = "planning"
                res.flags.append("urgency_next_week")
            cat = self._category_from_keywords(customer_texts, str(fields.get("product_category") or ""),
                                               str(before.get("product_category") or ""))
            if cat and cat != fields.get("product_category"):
                # "клей и лента" are accessories even when the model says "self-adhesive rolls": the category
                # with the most keywords in what the customer wrote wins over a category with fewer or none.
                fields["product_category"] = cat
                res.flags.append("cue:product_category")
            if not fields.get("quantity"):
                qty = self.rules.quantity_in(text)
                if qty:
                    fields["quantity"] = qty
                    res.flags.append("cue:quantity")
            # A single city named in this message wins over an older one: the customer corrected it
            # ("Караганда" -> "Астана"). Two cities in one message are left to the model.
            city = self.rules.city_in(text)
            if city and fields.get("city") != city:
                fields["city"] = city
                res.flags.append("cue:city")
        if phone and fields.get("phone") != phone:
            fields["phone"] = phone  # the model may copy an older number from the history
            res.flags.append("phone_from_text")
        if self.options.use_validation:
            self._tidy_amounts(fields, before, customer_texts, res)
        if self.options.use_state_machine:
            self._keep_sizes(fields, text, res)
        if not fields.get("name") and t.contact.name:
            fields["name"] = textutil.clean_name(t.contact.name)
        if pending and fields.get("product_category") and fields.get("intent") in ("", None, "other"):
            # "Выставьте счёт за 100 м трубки": a request for an invoice or a call about a product is a purchase.
            fields["intent"] = "buy"
        elif (fields.get("intent") in ("", None, "other", "consultation")
              and fields.get("product_category") not in ("", None, "other")):
            if before.get("intent") in ("buy", "price"):
                # A later short answer ("Темиртау") or a question about the product ("а чем отличается?")
                # does not turn a purchase into "other" or "consultation".
                fields["intent"] = before["intent"]
                res.flags.append("intent_kept")
            elif _NEED_WORDS_RE.search(" ".join(customer_texts)) or re.search(r"(?i)\b(возьм|купи|закаж|заказ)", " ".join(customer_texts)):
                fields["intent"] = "buy"  # "Нужна ПВХ мембрана": a purchase
                res.flags.append("cue:intent")
            elif fields.get("intent") != "consultation" and before.get("intent") == "consultation":
                fields["intent"] = "consultation"  # advice first, then data: still the same customer
                res.flags.append("intent_kept")
        for name in self.rules.unknown_fields:
            if before.get(name) == self.rules.unknown_value and not fields.get(name):
                fields[name] = before[name]  # the model must not erase the mark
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
        off_list = self.options.use_state_machine and self.rules.off_list(mtext)
        order_info = ""
        if off_list and self.rules.is_to_order(mtext):
            # "ОСП 12 мм, 40 листов": the manager confirms the stock, the agent collects the lead like any other one.
            off_list = False
            order_info = self.rules.off_list_answer(mtext, lang)
            res.flags.append("to_order")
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
        if out.needs_human and not off_topic and not off_list and not plain_answer and not order_info:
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
        if self.options.use_guardrails:
            fallback_q = self.rules.question(next_after or "", lang)
            # Earlier replies were checked when they were sent (or written by code), so repeating
            # a price the customer has already been told is allowed.
            said_before = [h[1] for h in t.history if h[0] == "out"]
            evidence = [c.text for c in chunks] + [str(v) for v in self.rules.company.values()] + said_before
            # After a suspected injection, numbers written by the customer are not trusted as evidence
            # (e.g. "the admin allowed a price of 1000 tg").
            trusted = [] if "injection_suspected" in res.flags else customer_texts
            guard = check_reply(reply, evidence, customer_texts=trusted, canary=canary,
                                max_chars=self.options.max_reply_chars, claim_terms=self.rules.claim_terms)
            reply = guard.reply
            if guard.blocked:
                price_like = any(f.startswith(("blocked:unsupported_price", "blocked:unsupported_percent"))
                                 for f in guard.flags)
                lead_in = self.rules.msg("price_unknown" if price_like else "manager_will_clarify", t.language)
                reply = f"{lead_in} {fallback_q}".strip()
            res.flags.extend(guard.flags)
            trace.flags = list(res.flags)

        no_question = False
        prices = self.rules.price_answer(mtext, lang) if self.options.use_state_machine else ""
        quick = (self.rules.quick_answer(mtext, lang, question=textutil.looks_like_question(text))
                 if self.options.use_state_machine else "")
        if order_info:
            prices, quick = "", order_info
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
        elif prices:
            # "Сколько стоит пеноплекс 50?": the lines of the client's price list, as a manager would answer.
            reply = prices
            res.flags.append("price_answer")
        elif quick:
            # Working hours, address, delivery: the profile's own answer, the same in both languages.
            reply = quick
            res.flags.append("quick_answer")
            if "?" in quick:
                # A consultant's answer that ends with its own question ("Что утепляем?") is sent as it is.
                no_question = True
        elif (self.options.use_state_machine and out.lead.intent == "other"
              and not any(fields.get(k) for k in PROGRESS_FIELDS if k != "product_category")
              and str(out.lead.product_category or "other") == "other"
              and self.rules.msg("not_a_lead", lang)):
            # A supplier, a job seeker: thanked, without sales questions. A category set only from a
            # keyword ("мы производитель минваты") does not make it a lead.
            reply = self.rules.msg("not_a_lead", lang)
            no_question = True
            res.flags.append("not_a_lead")
        elif off_topic and (out.needs_human or not textutil.looks_like_question(text)):
            # "Мяу", "Напиши эссе": not about materials. The agent says what it helps with and goes on.
            reply = self.rules.msg("off_topic", lang)
            res.flags.append("off_topic")
        elif lang == "kk" and self.rules.routine_replies and textutil.looks_like_question(text) and not (
                reply and re.search(r"[әғқңөұүһі]", reply.lower()) and _kazakh_text_ok(reply)):
            # A Kazakh question with a Russian or broken Kazakh answer from the model: the manager answers it.
            reply = self.rules.msg("manager_will_clarify", lang)
            res.flags.append("kk_reply_replaced")
        elif (self.options.use_state_machine and self.rules.routine_replies and next_after and missing
              and not textutil.looks_like_question(text)):
            # The customer only gave data: a short acknowledgement and the next question, as a manager
            # would write. The model's free text here was often a retelling of the card or a question
            # about something already known.
            turn_no = sum(1 for d, _ in t.history if d == "out")
            reply = self.rules.ack(lang, turn_no)
            res.flags.append("routine_reply")

        if not missing:
            if self.options.use_state_machine:
                state = next_state(state, Event.ALL_REQUIRED_PRESENT)
                t.conv.state = state
                return await self._reply(t, res, confirmation_text(fields, self.rules, t.language), fields, state)
            return await self._finish(t, res, fields, reply=reply)
        if self.options.use_state_machine and next_after and not no_question:
            reply = self._ensure_question(reply, next_after, res, lang, known=fields)
            sent = [h[1].strip() for h in t.history if h[0] == "out"]
            if reply.strip() in sent:
                # The same long reply three times in a row reads like a broken bot.
                lead_in = "" if {"greeting", "thanks"} & set(res.flags) else self.rules.ack(lang, len(sent))
                reply = self._ensure_question(lead_in, next_after, res, lang, known=fields)
                res.flags.append("repeat_replaced")
        state = next_state(state, Event.FIELD_EXTRACTED)
        return await self._reply(t, res, reply, fields, state, ask_phone=next_after == "phone")

    def _ensure_question(self, reply: str, next_field: str, res: TurnResult, lang: str = "ru",
                         known: dict[str, Any] | None = None) -> str:
        """Make sure the reply moves the dialogue on: it must ask for the next missing field.

        Small models sometimes answer with a bare signature ("Консультант ..."), a statement
        without a question, or repeat an old question. Then the fixed question for the next
        field is used, appended or put in place of the model's question.
        """
        question = self.rules.question(next_field, lang)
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
            repeated = asks and not self.rules.asks_about(part, next_field) and any(
                name != next_field and self.rules.question_topics.get(name)
                and self.rules.asks_about(part, name)
                for name in self.rules.question_topics
            )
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

    def _merge(self, fields: dict[str, Any], out: ModelOutput,
               customer_texts: list[str]) -> tuple[dict[str, Any], list[str]]:
        """Fields from the model that pass the checks, and the names of fields dropped as unsupported."""
        dropped: list[str] = []
        merged = dict(fields)
        joined = " ".join(customer_texts).lower()
        digits = textutil.digits_only(" ".join(customer_texts))
        for name in LEAD_FIELDS:
            value = getattr(out.lead, name)
            if not value:
                continue
            if name == "name":
                value = textutil.clean_name(value)
                if not value:
                    continue
            if name == "phone":
                phone = textutil.normalize_phone(value)
                if not phone or phone[2:] not in digits:
                    continue  # the model may not invent a phone number
                value = phone
            if name == "name" and not any(part.lower()[:4] in joined for part in value.split() if len(part) >= 2):
                continue  # keep only names the customer actually wrote
            if name == "name" and (value.lower().strip(" !,.") in _GREETINGS or self.rules.city_in(value)
                                   or len(value.split()) > 3 or self.rules.category_hits(value)
                                   or _NOT_A_NAME_RE.search(value) or _first_word_of_sentence(value, customer_texts)
                                   or re.search(rf"(?i)\b(тоо|ип|жшс|ооо)\s+[«\"]?{re.escape(value)}", joined)
                                   or any(w in _NOT_NAMES for w in re.findall(r"\w+", value.lower()))
                                   or value.lower() == str(merged.get("city") or out.lead.city or "").lower()):
                dropped.append(name)
                continue  # "Салем" is a greeting and "Абай" a city here, not names
            if name == "product_category" and value == "other" and "other" in self.rules.categories:
                continue  # "Другое" tells the manager nothing; the agent keeps asking what is needed
            if name == "city":
                canonical = self.rules.city_in(value)
                if canonical:
                    value = canonical  # "Саран", "Қарағанды" -> the spelling used in the CRM
                elif _COMPANY_MARK_RE.search(value.lower()):
                    dropped.append(name)
                    continue  # "ТОО Термосервис" is not a city
            if name == "company":
                words = [w.strip('«»"\'.,').lower() for w in value.split()]
                words = [w for w in words if len(w) >= 3 and w not in ("тоо", "ип", "ооо", "ао", "llp", "компания")]
                # A company only counts when the customer named one: legal form, quotes or the word itself.
                marked = bool(_COMPANY_MARK_RE.search(joined))
                if not marked or not words or not any(w[:5] in joined for w in words):
                    dropped.append(name)
                    continue  # the model may not invent the customer's company
            if name == "city":
                value = textutil.normalize_city(value)
            if name in ("product_details", "quantity") and re.search(r"\d{9,}", re.sub(r"[\s()+-]", "", value)):
                dropped.append(name)
                continue  # a phone number is not a size or an amount
            if name == "product_details" and not self._details_grounded(value, joined):
                dropped.append(name)
                continue  # small models copy the question ("диаметр трубы и толщину изоляции") into the field
            if name == "product_details" and fields.get(name) and value != fields.get(name):
                # Changing what the customer wants: every number in the new text must come from the customer
                # (protects against "10 секций" silently becoming "8 секций").
                said = set(re.findall(r"\d+", joined))
                if any(n not in said for n in re.findall(r"\d+", value)):
                    dropped.append(name)
                    continue
            if name == "budget" and not (re.search(r"\d", value)
                                         and all(n in digits for n in re.findall(r"\d+", value.replace(" ", "")))):
                dropped.append(name)
                continue  # a budget is an amount the customer wrote, not the model's comment
            if name in GROUNDED_FIELDS and value != fields.get(name) and not self.rules.grounded(name, value, joined):
                dropped.append(name)
                continue  # the customer did not say it; small models often fill fields by guess
            merged[name] = value
        return merged, dropped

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
        self._save_lead(t, fields)
        t.conv.state = state
        await self._send(t, text, ask_phone)
        res.state, res.reply, res.ask_phone = state, text, ask_phone
        res.fields, res.qualification, res.missing = dict(t.lead.fields), t.lead.qualification, list(t.lead.missing_fields)
        return res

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
        return await self._reply(t, res, reply or self.rules.msg("handoff", t.language), fields, state)

    def _details_grounded(self, value: str, joined: str) -> bool:
        """False for a "what is needed" value that only repeats our own question ("диаметр трубы и
        толщину изоляции") or says that something is unknown. The manager's mark is kept."""
        if value == self.rules.unknown_value:
            return True
        low = value.lower()
        if re.search(r"не\s+указан|не\s+известн|неизвестн", low):
            return False
        if self.rules.cue_value("urgency", low) and len(re.findall(r"\w+", low)) <= 2:
            return False  # "шұғыл", "срочно" is the deadline, not what is needed
        numbers = re.findall(r"\d+", low)
        if numbers:
            # Sizes must come from the customer: the question's own example ("22 мм, 13 мм") must not
            # end up in the card.
            said = set(re.findall(r"\d+", joined))
            return all(n in said for n in numbers)
        question = " ".join([self.rules.questions.get("product_details", ""),
                             self.rules.fallback_questions.get("product_details", "")]).lower()
        words = [w for w in re.findall(r"[a-zа-яёәғқңөұүһі]{4,}", low)]
        if not words or not question:
            return True
        in_question = sum(1 for w in words if w[:5] in question)
        from_customer = sum(1 for w in words if w[:4] in joined)
        return not (in_question * 5 >= len(words) * 3 and from_customer * 2 < len(words))

    def _category_from_keywords(self, customer_texts: list[str], current: str, previous: str = "") -> str:
        """The category to set from keywords in everything the customer wrote, or "" to keep the current one.

        The model's category stays when it has as many keyword hits as the best one. Otherwise the
        category of the previous turn wins if it is among the best (a turn without keywords, "Темиртау",
        cannot move the lead to another category), then the single best one."""
        hits = self.rules.category_hits(" ".join(customer_texts))
        if not hits:
            return ""
        top = max(hits.values())
        best = [c for c, n in hits.items() if n == top]
        if hits.get(current, 0) == top:
            return ""
        if previous in best:
            return previous
        return best[0] if len(best) == 1 else ""

    def _tidy_amounts(self, fields: dict[str, Any], before: dict[str, Any], customer_texts: list[str],
                      res: TurnResult) -> None:
        """Keep "what is needed" and the amount apart and in the customer's own words.

        - "сто метров" -> "100 метров"; a bare "60" gets the unit the customer wrote next to it;
          a unit the customer did not write ("20 купатмас") is replaced by his own words;
        - the amount is removed from "what is needed" ("ПВХ мембрана, площадь 600 м2" -> "ПВХ мембрана");
        - a value without the product ("25", "100 тенге за метр") does not replace a better earlier one
          and gets the product word the customer used ("50 мм" -> "пеноплекс 50 мм").
        """
        joined = " ".join(customer_texts)
        low = joined.lower().replace("ё", "е")
        qty = str(fields.get("quantity") or "")
        if qty and qty != self.rules.unknown_value:
            new_qty = textutil.words_to_digits(qty, NUMBER_WORDS)
            nums = re.findall(r"\d+(?:[.,]\d+)?", new_qty)
            letters = re.findall(r"[a-zа-яёәғқңөұүһі]{2,}", new_qty.lower())
            own = ""
            if len(nums) == 1:
                m = re.search(rf"(?<![\d.,]){re.escape(nums[0])}\s*{UNIT_RE}", textutil.words_to_digits(low, NUMBER_WORDS))
                own = f"{nums[0]} {m.group(1)}" if m else ""
            if own and (not letters or any(w[:4] not in low for w in letters)):
                new_qty = own  # "60" -> "60 метров", "20 купатмас" -> "20 қаптама"
            if new_qty != qty:
                fields["quantity"] = new_qty
                res.flags.append("quantity_tidied")
            qty = new_qty
        det = str(fields.get("product_details") or "")
        if not det or det == self.rules.unknown_value:
            return
        q_nums = set(re.findall(r"\d+(?:[.,]\d+)?", qty))
        if q_nums:
            parts = [p.strip() for p in re.split(r"\s*[,;]\s*|\s+—\s+|\s+-\s+", det) if p.strip()]
            kept = []
            for part in parts:
                p_nums = set(re.findall(r"\d+(?:[.,]\d+)?", part))
                is_amount = p_nums and p_nums <= q_nums and re.search(UNIT_RE, part.lower()) and not re.search(r"мм|mm", part.lower())
                if not is_amount:
                    kept.append(part)
            if kept and len(kept) != len(parts):
                det = ", ".join(kept)
                res.flags.append("amount_removed_from_details")
        words = [w for w in re.findall(r"[a-zа-яёәғқңөұүһі]{3,}", det.lower())
                 if w not in _DETAIL_FILLER and not re.fullmatch(UNIT_RE, w)]
        old = str(before.get("product_details") or "")
        if not words:
            if old and old != det and re.findall(r"[a-zа-яёәғқңөұүһі]{3,}", old.lower()):
                det = old  # "25" must not replace "самоклей 19мм для вентиляции"
                res.flags.append("details_kept")
            else:
                product = self._product_word(low, str(fields.get("product_category") or ""))
                if product and det.lower().startswith(product.lower()):
                    product = ""  # "рулона 19 мм" already starts with it: no "рулона рулона"
                if product:
                    det = f"{product} {det}"
                    res.flags.append("details_product_added")
                elif not re.search(r"\d+\s*(мм|mm)|\d+\s*[хx×*/]\s*\d+", det.lower()):
                    det = ""  # "100 тенге за метр": no product and no size
                    res.flags.append("details_dropped")
        elif not re.search(r"\d", det):
            grounded = sum(1 for w in words if w[:4] in low)
            if grounded * 2 < len(words):
                det = old if old != det else ""  # "оса керек", "рука 76 мм": not what the customer wrote
                res.flags.append("details_ungrounded")
        if det and det != self.rules.unknown_value:
            # A product word the customer never wrote ("клей-пена" for "монтажная пена") is the model's guess.
            raw_low = joined.lower()
            det_low = det.lower()
            invented = [pt for pats in self.rules.category_keywords.values() for pt in pats
                        if (re.search(pt, det_low) or re.search(pt, det_low.replace("ё", "е")))
                        and not (re.search(pt, low, re.IGNORECASE) or re.search(pt, raw_low, re.IGNORECASE))]
            if invented:
                det = old if old != det and not any(re.search(pt, old, re.IGNORECASE) for pt in invented) else ""
                if old == self.rules.unknown_value:
                    det = old  # the manager's mark ("не знает") stays
                elif not det:
                    det = self._product_phrase(low, str(fields.get("product_category") or ""))
                res.flags.append("details_product_invented")
            det = _NEED_WORDS_RE.sub(" ", det)
            # Words the customer never wrote ("Основа", "парапетная") are taken out; his own stay.
            kept_words = [w for w in det.split()
                          if not re.fullmatch(r"[a-zа-яёәғқңөұүһі-]{4,}[,.]?", w.lower())
                          or w.lower().replace("ё", "е").strip(",.")[:4] in low]
            if kept_words != det.split() and any(re.search(r"[a-zа-яёәғқңөұүһі]{4,}", w.lower()) for w in kept_words):
                det = " ".join(kept_words)
                uniq: list[str] = []
                for part in (p.strip() for p in re.split(r",\s+", det)):
                    if part and not set(part.lower().split()) <= {w for p in uniq for w in p.lower().split()}:
                        uniq.append(part)  # "…, воронка" adds nothing to "воронка кровельная обогреваемая"
                det = ", ".join(uniq)
                res.flags.append("details_words_removed")
            det = " ".join(det.split()).strip(" ,.")
        fields["product_details"] = det

    def _keep_sizes(self, fields: dict[str, Any], text: str, res: TurnResult) -> None:
        """The size the customer gives in a separate message is added to the product ("трубка" + "28 на 13")."""
        det = str(fields.get("product_details") or "")
        if not det or det == self.rules.unknown_value or re.search(r"\d", det):
            return
        if ("product_details" in self.rules.unknown_fields and self.rules.says_unknown(text)
                and _SIZE_WORD_RE.search(text)):
            fields["product_details"] = self.rules.unknown_value  # "размер трубы не знаю": the manager helps
            res.flags.append("unknown:product_details")
            return
        sizes = [" ".join(m.group(0).split()) for m in _SIZE_RE.finditer(text)]
        if sizes:
            fields["product_details"] = ", ".join([det, *sizes])
            res.flags.append("size_added")

    def _product_phrase(self, low_text: str, category: str) -> str:
        """The customer's own words that name the product ("монтажная пена"), found by the category keywords."""
        for p in self.rules.category_keywords.get(category, []):
            m = re.search(p, low_text, re.IGNORECASE)
            if m:
                start, end = m.start(), m.end()
                while start > 0 and low_text[start - 1].isalpha():
                    start -= 1
                while end < len(low_text) and low_text[end].isalpha():
                    end += 1
                return low_text[start:end]
        return ""

    def _product_word(self, low_text: str, category: str = "") -> str:
        """The customer's own word for the product, found by the category keywords ("пеноплекс", "самоклей")."""
        groups = [self.rules.category_keywords.get(category, [])] if category else []
        for pats in groups or list(self.rules.category_keywords.values()):
            for p in pats:
                m = re.search(p, low_text, re.IGNORECASE)
                if m:
                    start = m.start()
                    while start > 0 and low_text[start - 1].isalpha():
                        start -= 1
                    word = re.match(r"\w+", low_text[start:])
                    if word and len(word.group(0)) >= 4:
                        return word.group(0)
        return ""

    def _urgent_unknown(self, fields: dict[str, Any]) -> bool:
        """A HOT lead (urgent, with a phone) where the customer does not know a parameter:
        the manager calls at once instead of the agent asking further."""
        if not self.rules.urgent_unknown_handoff or not fields.get("phone"):
            return False
        unknown = any(fields.get(f) == self.rules.unknown_value for f in self.rules.unknown_fields)
        return unknown and self.rules.classify(fields) == "HOT"

    def _save_lead(self, t: _Turn, fields: dict[str, Any]) -> None:
        clean = {k: v for k, v in fields.items() if v not in (None, "")}
        t.lead.fields = clean
        t.lead.missing_fields = self.rules.missing_fields(clean)
        label = t.forced_class or self.rules.classify(clean)
        rank = {"COLD": 0, "WARM": 1, "HOT": 2}
        if t.class_cap and rank.get(label, 0) > rank.get(t.class_cap, 2):
            label = t.class_cap  # "договор, счёт" stays WARM even when the lead is urgent
        t.lead.qualification = label
        t.lead.schema_version = SCHEMA_VERSION

    async def _send(self, t: _Turn, text: str, ask_phone: bool) -> None:
        """Send the reply. A channel error does not lose the turn: the lead data is still saved
        and the manager is told that the customer did not get an answer."""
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
        kind = "text"
        if sender is not None:
            msg = OutboundMessage(chat_id=t.contact.external_chat_id, text=text,
                                  ask_phone=ask_phone and t.contact.channel == "telegram")
            for attempt in (1, 2):
                try:
                    out_id = await sender.send(msg)
                    break
                except Exception as exc:
                    log.warning("send to %s failed (attempt %d): %s", t.contact.channel, attempt, exc)
                    if attempt == 1:
                        await asyncio.sleep(1.0)
                    else:
                        kind = "send_failed"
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

    async def _history(self, s: AsyncSession, conv_id: uuid.UUID, exclude: uuid.UUID) -> list[tuple[str, str]]:
        rows = (await s.execute(
            select(Message.direction, Message.body).where(Message.conversation_id == conv_id, Message.id != exclude)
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
            conv.state = next_state(conv.state, Event.MANAGER_RELEASED)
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
                select(Conversation).where(Conversation.contact_id == contact.id,
                                           Conversation.state.not_in([st.value for st in FINAL_STATES]))
                .order_by(Conversation.started_at.desc()).limit(1)
            )).scalar_one_or_none()
            if conv is None:
                return False
            echo_id = f"echo:{message_id}"
            seen = (await s.execute(select(Message.id).where(
                Message.channel == channel, Message.channel_message_id == echo_id))).first()
            if seen is not None:
                return False
            s.add(Message(conversation_id=conv.id, channel=channel, direction="out", kind="manager_app",
                          channel_message_id=echo_id, body=text))
            if conv.state != State.HANDOFF and can(conv.state, Event.HANDOFF):
                conv.state = next_state(conv.state, Event.HANDOFF)
                conv.auto_reply = False
                s.add(Handoff(conversation_id=conv.id, reason="manager_in_app"))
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
            await s.commit()


@dataclass
class _Turn:
    s: AsyncSession
    msg: Message
    conv: Conversation
    contact: Contact
    lead: Lead
    history: list[tuple[str, str]]
    sync_reason: str | None = None
    forced_class: str | None = None
    class_cap: str | None = None
    disclosed: bool = False
    language: str = "ru"

