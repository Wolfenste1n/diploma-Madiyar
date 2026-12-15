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
from leadagent.core.prompt import PROMPT_VERSION, TurnContext, build_messages, new_canary, retry_message
from leadagent.core.rules import Rules
from leadagent.core.state_machine import FINAL_STATES, Event, State, can, next_state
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
    sentences = [s.strip().lower() for s in re.split(r"[.!?]+", text) if len(s.strip()) > 15]
    return len(sentences) == len(set(sentences))


_COMPANY_MARK_RE = re.compile(r"\b(тоо|ип|ооо|ао|llp|жшс|компани\w*|фирм\w*|организаци\w*)\b|«", re.IGNORECASE)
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
        self.schema = output_schema(list(rules.categories))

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
            lead = await self._lead_for(s, conv)
            history = await self._history(s, conv.id, exclude=msg.id)
            turn = _Turn(s=s, msg=msg, conv=conv, contact=contact, lead=lead, history=history)
            fields_before, state_before = dict(lead.fields or {}), conv.state
            result = await self._process(turn)
            msg.processed_at = utcnow()
            if (turn.sync_reason is None and self.progressive_crm
                    and (dict(lead.fields or {}) != fields_before or conv.state != state_before)
                    and any((lead.fields or {}).get(k) for k in PROGRESS_FIELDS)):
                turn.sync_reason = "progress"   # keep the CRM card and its status current, without notifying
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

        if self.options.use_state_machine and self.rules.unknown_fields and self.rules.says_unknown(text):
            asked = self.rules.next_field_to_ask(fields)
            if asked in self.rules.unknown_fields:
                # "Не знаю диаметр": the field is marked for the manager and the agent moves on.
                fields[asked] = self.rules.unknown_value
                res.flags.append(f"unknown:{asked}")

        chunks = await self._retrieve(text, fields)
        next_field = self.rules.next_field_to_ask(fields) if self.options.use_state_machine else None
        ctx = TurnContext(customer_text=text, history=t.history[-self.options.max_history:], known_fields=fields,
                          next_field=next_field, chunks=chunks, language=lang, first_turn=first_turn)
        canary = new_canary()
        messages = build_messages(self.rules, ctx, canary)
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
        before = dict(fields)
        fields, dropped = self._merge(fields, out, customer_texts)
        if self.options.use_state_machine:
            # Simple choices the customer stated with clear words ("заберу сам", "сегодня") are taken by
            # code when the model missed them; only one matching value counts, otherwise nothing is set.
            for name in CUE_FIELDS:
                if not fields.get(name):
                    value = self.rules.cue_value(name, text)
                    if value:
                        fields[name] = value
                        res.flags.append(f"cue:{name}")
            cat = self.rules.category_in(text)
            if cat and fields.get("product_category") != cat and not self.rules.category_in(
                    text, only=str(fields.get("product_category") or "")):
                # "клей и лента" are accessories even when the model says "self-adhesive rolls":
                # one category whose keywords are in the message wins over a category without any.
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
        if out.needs_human:
            return await self._handoff(t, res, "model_needs_human", fields)
        if t.conv.misunderstandings >= self.rules.max_misunderstandings:
            return await self._handoff(t, res, "misunderstanding", fields)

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

        if not missing:
            if self.options.use_state_machine:
                state = next_state(state, Event.ALL_REQUIRED_PRESENT)
                t.conv.state = state
                return await self._reply(t, res, confirmation_text(fields, self.rules, t.language), fields, state)
            return await self._finish(t, res, fields, reply=reply)
        if self.options.use_state_machine and next_after:
            reply = self._ensure_question(reply, next_after, res, lang, known=fields)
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
            if name == "name" and (value.lower().strip(" !,.") in _GREETINGS or self.rules.city_in(value)):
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
        if not any(d == "out" for d, _ in t.history) and not t.disclosed:
            # The first message of a conversation says that an automated assistant is answering
            # (informing users about AI systems; text in config, messages.ai_disclosure).
            note = self.rules.msg("ai_disclosure_kk" if t.language == "kk" else "ai_disclosure")
            if note and note not in text:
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

