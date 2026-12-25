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
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from leadagent.channels.base import ChannelSender, OutboundMessage
from leadagent.core import textutil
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
from leadagent.core.prompt import (
    PROMPT_VERSION,
    TurnContext,
    build_messages,
    new_canary,
    retry_message,
    trim_history,
)
from leadagent.core.rules import NUMBER_WORDS, UNIT_RE, Rules, amount_in, amounts_said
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
_NEXT_WEEK_RE = re.compile(r"(?i)(?<!\w)след\w{0,8}\.?\s+недел|(?<!\w)сле\w{2,5}ющ\w*\s+недел|через\s+(?:неделю|недельку|\d+\s+недел|две\s+недели|пару\s+недель)|келес[іi]\s+апта")
# "Через три дня", "через пару дней", "үш күннен кейін": within a week.
_SOON_RE = re.compile(r"(?i)через\s+(?:(?:[1-7]|один|два|три|четыре|пять|шесть|семь|пару|несколько)\s+)?(?:день|дня|дней)\b"
                      r"|(?:[1-7]|бір|екі|үш|төрт|бес|алты|жеті|бірнеше)\s+күн(?:нен|де|\s+ішінде)")
# Sizes in the customer's own words: "50 мм", "28 на 13", "диаметр 32", "қалыңдығы 19 мм".
_SIZE_RE = re.compile(r"(?i)(?:наружн\w*\s+)?(?:диаметр\w*|толщин\w*|қалыңдығ\w*)\s+(?:трубы\s+|изоляции\s+)?\d+(?:[.,]\d+)?(?:\s*(?:мм|mm))?"
                      r"|\d+(?:[.,]\d+)?\s*(?:на|[xх×*])\s*\d+(?:[.,]\d+)?(?:\s*(?:мм|mm))?"
                      r"|(?<!\w)[фø]\s?\d+(?:\s*/\s*\d+)?"
                      r"|\d+(?:[.,]\d+)?\s*(?:мм|mm|мкм|микрон\w*)(?!\w)")
_SIZE_WORD_RE = re.compile(r"(?i)размер|диаметр|толщин|өлшем|қалыңдығ")
_ASK_RE = re.compile(r"\b(уточните|укажите|подскажите|напишите|оставьте|сообщите|назовите)\b", re.IGNORECASE)
REMINDER_ANSWER_HOURS = 48
_ADVICE_RE = re.compile(r"(?i)посовет|подскаж|подбер|подобрать|что\s+лучше|как(?:ой|ую|ая)\s+(?:лучше|взять|выбрать)|не\s+разбира|на\s+ваше\s+усмотр"
                        r"|вс[её]\s+равно|кеңес|таңда")
_CHOICE_RE = re.compile(r"(?i)\b(?:давайте|беру|бер[её]м|возьм[уе]\w*|оформ\w+|заказыва\w+|алайын|аламын|аламыз)\b")
_FEMININE = {"приняла": "принял", "записала": "записал", "поняла": "понял", "рада": "рад", "уточнила": "уточнил", "передала": "передал",
             "готова": "готов", "проверила": "проверил", "посчитала": "посчитал", "добавила": "добавил", "увидела": "увидел"}


def _without_lead_in(text: str) -> str:
    said = re.sub(r"(?i)^(?:(?:понял\w*|понятно|ну|ладно|тогда|ок|хорошо|давайте|да|нужен|нужна|нужно|нужны|надо|мне|нам|беру|возьм\w+|запиши\w*|здравствуйте|добрый\s+день)"
                  r"[\s,!.:]+)+", "", " ".join(text.split()))
    return re.sub(r"\s+([,.;])", r"\1", said).strip(" ,.")[:140]


def _is_money(value: str) -> bool:
    """"15 января" and "30 штук" are not a budget; "до 200 тысяч", "150 000" are."""
    numbers = [float(n) for n in re.findall(r"\d+", textutil.join_thousands(value))]
    return bool(numbers) and (max(numbers) >= 1000 or bool(re.search(r"(?i)тыс|млн|миллион|мың|тг|тенге|теңге|₸|\dк\b", value)))


_OLD_ROOF_RE = re.compile(r"(?i)стар\w*|снять|снима\w*|лежит|лежал|потреск|протек|теч[её]т|поверх|вместо|аналог|взамен|ескі")


def _own_gender(text: str) -> str:
    """The assistant writes about itself in one gender: "Приняла" of the model becomes "Принял"."""
    def repl(m: re.Match[str]) -> str:
        word = _FEMININE[m.group(1).lower()]
        return word[:1].upper() + word[1:] if m.group(1)[0].isupper() else word
    return re.sub(r"(?i)(?:(?<=^)|(?<=[.!?]\s))(" + "|".join(_FEMININE) + r")(?=[\s,.!])", repl, text or "")


def _deadline_words(text: str, asked: bool) -> str:
    """What the customer said about the deadline: the whole short answer, or the words around the date."""
    clean = " ".join((text or "").split()).strip(" .!,?")
    if asked and len(clean.split()) <= 7 and not textutil.find_phone(clean):
        clean = re.sub(r"(?i)^(?:(?:а|ну|да|можно|если|нам|мне|нужно|надо|желательно|наверное|примерно|где-то)[\s,]+)+", "", clean)
        return re.sub(r"(?i)(?:[\s,]+(?:надо|нужно|нужен|нужна|наверное|желательно|керек|примерно|где-то))+$", "", clean)
    m = _DEADLINE_WORDS_RE.search(clean)
    return m.group(0).strip(" ,.") if m else ""


_DEADLINE_WORDS_RE = re.compile(
    r"(?i)(?:(?:не\s+позднее|до|к|ко|после|на|в|с)\s+)?(?:(?:начал\w*|середин\w*|конц\w*)\s+)?(?:\d{1,2}(?:-?(?:го|му|е))?\s+)?"
    r"(?:январ|феврал|март|апрел|ма[йяе](?!\w)|июн|июл|август|сентябр|октябр|ноябр|декабр|қаңтар|ақпан|наурыз|сәуір|мамыр|маусым|шілде|тамыз|қыркүйек|қазан(?!д)|қараша|желтоқсан)\w*"
    r"|(?:до|к|на)\s+\d{1,2}(?:[./]\d{1,2}(?:[./]\d{2,4})?|-?го|\s+числ\w*)"
    r"|(?:через|в\s+течение|за)\s+(?:\w+\s+)?(?:дн\w*|день|недел\w*|месяц\w*)|\d+\s+(?:күн|апта)\w*"
    r"|(?:на|до\s+конца|в\s+конце|в\s+начале)?\s*(?:этой|следующей|той|след\.?)\s+недел\w*|(?:осы|келесі)\s+(?:апта|ай)\w*"
    r"|(?:к|до|в)\s+конц\w\s+(?:этой\s+)?(?:недели|месяца)|(?:на|к|до)\s+выходны\w*|(?:келесі\s+)?(?:дүйсенбі|сейсенбі|сәрсенбі|бейсенбі|жұма|сенбі|жексенбі)(?:ге|ға|де|да)?(?!\w)(?:\s+дейін)?"
    r"|(?:апта|ай)\s+(?:соң|аяғ)\w*(?:\s+дейін)?|(?:в|во|к|до|на)\s+(?:понедельник\w*|вторник\w*|сред[уеы]|четверг\w*|пятниц\w*|суббот\w*|воскресень\w*)"
    r"|(?:после)?завтра|сегодня|срочно|ертең|бүгін|шұғыл|(?:до|к|после)\s+(?:нового\s+года|нг|праздников)|весной|летом|осенью|зимой|не\s+срочно")
_BYE_RE = re.compile(r"(?i)\W*(?:(?:ясно|понятно|хорошо|ок|спасибо|всего)[\s,.!]+)*(?:до\s+(?:свидани\w|встречи|связи)|доброго|пока|сау\s+болыңыз)\W*")
_ACCEPTED_RE = re.compile(r"(?i)(?:заявк\w*|заказ)\s+(?:уже\s+)?(?:принят|оформлен|передан|отправлен)\w*|принял\w*\s+(?:вашу?\s+)?(?:заявку|заказ)|өтінім\w*\s+қабылданды")
_WHEN_CALL_RE = re.compile(r"(?i)(?:когда|сегодня|во\s+сколько|скоро|қашан|бүгін).{0,30}(?:ответ|позвон|свяж|перезвон|жауап|хабарлас|звон)")
_REFUSES_RE = re.compile(r"(?i)(?<!не )\b(?:отмен(?:ите|а|яй|яю|яйте|яем|ить)|передумал\w*|неактуальн\w*|не\s+актуальн\w*|бас\s+тарт\w*)\b"
                         r"|\b(?:уже|сами)\s+(?:\w+\s+)?(?:купил|взял)\w*|\b(?:уже|больше)\s+не\s+(?:надо|нужно|нужен|нужна|актуально)\b|\bуже\s+ничего\s+не\s+(?:надо|нужно)\b"
                         r"|\b(?:енді|ештеңе)\s+керек\s+емес")
_ONLY_ACK_RE = re.compile(r"(?i)(?:(?:принял\w*|записал\w*|понял\w*|понятно|хорошо|отлично|спасибо|здравствуйте|жақсы|жазып\s+алдым|түсіндім|рахмет|сәлем\w*)[\s,.!]*)+")
_NO_NAME_RE = re.compile(r"(?i)не\s+(?:скажу|хочу|буду|важно|обязательно)|\bзачем\b|без\s+имени|аноним|айтпаймын|керегі\s+не|қажеті\s+не")
_SAME_AGAIN_RE = re.compile(r"(?i)то\s+же\s+самое|(?:как|что)\s+(?:и\s+)?(?:в\s+)?прошл\w+|как\s+обычно|повтор\w*\s+(?:заказ|заявк)|(?:өткен|алдыңғы)\s*(?:жолғы|дегі|рет)\w*"
                            r"|сол\s+баяғы|бұрынғыдай")
SAME_AGAIN = {"ru": "В прошлой заявке здесь было: {what}. Записал то же самое.", "kk": "Осындағы алдыңғы өтінімде: {what}. Соны жазып алдым."}
SAME_UNKNOWN = {"ru": "Прошлую заявку в этом чате не вижу, поэтому запишу заново.", "kk": "Бұл чатта алдыңғы өтінімді көрмеймін, сондықтан қайта жазып аламын."}
MAX_ASKS = 5  # also when the customer keeps asking something himself or promises to answer
_CANCEL_RE = re.compile(r"(?i)\b(?:отмен\w+|передумал\w*|неактуальн\w*|не\s+актуальн\w*|ошиб\w+)\b|\bбас\s+тарт")
_CORRECTS_RE = re.compile(r"(?i)\s*(?:ой|нет|не|исправ\w*|измен\w*|поменя\w*|замен\w*|лучше|вместо|только|забыл\w*|жоқ)\b")
GAVE_UP = "уточнит менеджер"  # set by the agent after unanswered questions; "не знает, …" is what the customer said
_ORIGIN_RE = re.compile(r"(?i)\b(?:мы|я|сами|сам)\s+(?:\w+\s+)?(?:из|в)\b|\bнаходимся\b|\bнаш\w*\s+офис")
_ALSO_RE = re.compile(r"(?i)(?<!\w)(?:ещ[её]|плюс|также|заодно|тағы)(?!\w)")
_WILL_ANSWER_RE = re.compile(r"(?i)(?<!не )\b(?:скину|пришлю|уточню|посчитаю|посмотрю|гляну|узнаю|подождите|(?:минут|секунд)\w*|позже\s+напишу"
                             r"|қазір\s+\w+(?:мын|мін|ймын|ймін))\b|^\s*(?:сейчас|щас|қазір)\W*$")
ADDITION_PASSED = {"ru": "Передал менеджеру, он учтёт это в вашей заявке.", "kk": "Менеджерге жеткіздім, ол өтініміңізде ескереді."}
WHAT_TO_FIX = {"ru": "Хорошо, исправим. Напишите, что изменить: материал, количество, город, срок или телефон?",
               "kk": "Жақсы, түзетейік. Не өзгерту керек: материал, көлемі, қала, мерзімі немесе телефон?"}
PHONE_INCOMPLETE = {"ru": "Проверьте, пожалуйста, номер: в нём не хватает цифры или есть лишняя. Например: 8 701 123 45 67.",
                    "kk": "Нөмірді тексеріңізші: бір цифр жетпейді немесе артық. Мысалы: 8 701 123 45 67."}
FILE_NOT_FORWARDED = {
    "ru": "Спасибо, файл получили, но переслать его менеджеру сейчас не удалось. Напишите, пожалуйста, коротко, что нужно и "
          "сколько, и оставьте номер телефона: менеджер свяжется с вами и примет файл.",
    "kk": "Рахмет, файлды алдық, бірақ қазір менеджерге жібере алмадық. Не керек екенін және көлемін қысқаша жазып, телефон "
          "нөміріңізді қалдырыңызшы: менеджер хабарласып, файлды қабылдайды."}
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
            history = await self._history(s, conv.id, exclude=msg)
            turn = _Turn(s=s, msg=msg, conv=conv, contact=contact, lead=lead, history=history)
            fields_before, class_before = dict(lead.fields or {}), lead.qualification
            result = await self._process(turn)
            if restarted:
                result.flags.append(restarted)
            msg.processed_at = utcnow()
            if (turn.sync_reason is None and self.progressive_crm and "after_done" not in result.flags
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
        if reason != "complaint" and t.conv.state == State.CLOSED and self.rules.msg("cancelled") and re.search(r"(?i)отмен\w*", text):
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
            await self.notifier.notify(self._customer_wrote(t, text, head))
            if t.msg.kind == "unsupported":
                await self.notifier.forward_file(t.msg.channel, t.msg.channel_message_id)
            reply = (self.rules.msg("handoff", t.language) if reason else "") or (
                self.rules.msg("question_passed", t.language) if self._about_done(text) else "") or self.rules.msg("addition_passed", t.language) or ADDITION_PASSED.get(t.language) or ADDITION_PASSED["ru"]
        if reply:
            await self._send(t, reply, False)
            res.reply = reply
        return res

    # ======================================================================= turn
    async def _process(self, t: _Turn) -> TurnResult:
        res = TurnResult(conversation_id=t.conv.id)
        state = State(t.conv.state)
        text = (t.msg.body or "").strip()
        t.conv.last_inbound_at = t.msg.created_at
        t.language = textutil.detect_language_in_dialogue(text, t.contact.language) if text else t.contact.language or "ru"

        if state in FINAL_STATES:
            if await self._manager_answered_at(t.s, t.conv) is not None:
                res.state = state
                res.flags.append("manager_talks")
                await self.notifier.notify(self._customer_wrote(t, text, "Клиент ответил вам"))
                if t.msg.kind == "unsupported":
                    await self.notifier.forward_file(t.msg.channel, t.msg.channel_message_id)
                return res
            return await self._after_done(t, res, text)

        if state == State.HANDOFF:
            await self.notifier.notify(self._customer_wrote(t, text, "Клиент написал в чат на ручной обработке"))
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
            await self.notifier.notify(self._customer_wrote(t, text, "Бот в этом чате остановлен, клиент пишет"))
            res.state = state
            return res

        first_turn = state == State.NEW
        if state == State.NEW:
            state = next_state(state, Event.GREETED)
        elif state == State.SILENT:
            state = next_state(state, Event.CUSTOMER_REPLIED)
        t.conv.state = state

        fields = {k: t.lead.fields.get(k, "") for k in [*LEAD_FIELDS, "deadline_text", "asks_terms", "same_as"]}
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
        if not pending and not correcting and self._plain_answer(text, next_field):
            # "87011234567", "Астана", "к 15 января", "30 штук": the code reads it below, the model is not needed.
            res.flags.append("fast_answer")
            outcome = _LLMOutcome(ModelOutput(lead=LeadFields(), confidence=1.0), LLMResult(), 0, None, True)
        else:
            messages = build_messages(self.rules, ctx, canary, self.options.analysis)
            outcome = await self._call_llm(messages)
            res.schema_valid_first_try = outcome.valid_first_try
            res.latency_ms = outcome.result.latency_ms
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

        customer_texts = [h[1] for h in t.history if h[0] == "in"] + [text]
        if fields.get("same_as"):
            customer_texts.insert(0, str(fields["same_as"]))  # his own words from the last request count as said here
        if self.options.use_state_machine:
            # "пенаплекс 50": the corrected word counts as the customer's own ("Пеноплекс 50 мм" in the card).
            customer_texts += [f for f in (self.rules.fix_typos(x) for x in customer_texts) if f not in customer_texts]
            if self._slang_context(" ".join(customer_texts), fields):
                customer_texts += [f for f in (textutil.slang_sizes(x) for x in customer_texts) if f not in customer_texts]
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
            if fields.get("urgency") == "this_week" and _NEXT_WEEK_RE.search(text):
                # "На следующей неделе" is not "this week": the model reads "неделя" and picks this_week.
                fields["urgency"] = "planning"
                res.flags.append("urgency_next_week")
            today = datetime.now(ZoneInfo(self.rules.work_hours.tz)).date()
            opening = textutil.asks_opening_hours(text)
            time_text = textutil.deadline_spelling(text)
            deadline = "" if opening else textutil.deadline_in(time_text, today)
            if not deadline and not opening and next_field == "urgency" and not textutil.looks_like_question(text):
                deadline = textutil.deadline_answer(time_text, today) or (
                    "planning" if _NEXT_WEEK_RE.search(time_text) else self.rules.cue_value("urgency", time_text))
            if deadline and fields.get("urgency") != deadline:
                fields["urgency"] = deadline  # "к 25 декабря", "через 10 дней", "не срочно": counted by code
                res.flags.append("cue:deadline")
            if not opening and (deadline or (fields.get("urgency") and fields.get("urgency") != before.get("urgency"))):
                fields["deadline_text"] = _deadline_words(text.lower() if text.isupper() else text, asked=next_field == "urgency")
            stated = bool(deadline or _SOON_RE.search(text) or _NEXT_WEEK_RE.search(text)
                          or self.rules.mentions("urgency", text))
            if opening:
                stated = False  # "Вы сегодня работаете?" is not a deadline
                if not before.get("urgency"):
                    fields["urgency"] = ""
            if before.get("urgency") and not stated and fields.get("urgency") != before["urgency"]:
                # The model reads the history again on every turn; without a new deadline the old one stays.
                fields["urgency"] = before["urgency"]
                res.flags.append("urgency_kept")
            cat = self._category_corrected(text) or self._category_from_keywords(customer_texts, str(fields.get("product_category") or ""),
                                               str(before.get("product_category") or ""), mtext)
            if cat and cat != fields.get("product_category"):
                # "клей и лента" are accessories even when the model says "self-adhesive rolls": the category
                # with the most keywords in what the customer wrote wins over a category with fewer or none.
                fields["product_category"] = cat
                res.flags.append("cue:product_category")
            unit = re.search(UNIT_RE, text.lower())
            if next_field == "quantity" and self.rules.unit_missing(before) and unit and not re.search(r"\d", text):
                fields["quantity"] = f"{str(before['quantity']).strip()} {unit.group(0)}"  # "200" and then "листов"
                res.flags.append("unit_added")
            elif next_field == "quantity" and self.rules.unit_missing(before) and unit and re.search(rf"\d\s*{UNIT_RE}", text.lower()):
                m = re.search(rf"\d+(?:[.,]\d+)?\s*{UNIT_RE}", textutil.join_thousands(text.lower()))
                fields["quantity"] = m.group(0) if m else fields.get("quantity")  # "150" and then "500 квадратов"
            elif next_field == "quantity" and not fields.get("quantity") and self.rules.unit_question and re.fullmatch(
                    r"\D{0,12}\d+(?:[.,]\d+)?\D{0,8}", textutil.join_thousands(text)) and not re.search(
                    r"(?i)мм|см|плотн|толщ|размер|қалың|тығыз", text) and not self.rules.category_hits(mtext):
                fields["quantity"] = re.findall(r"\d+(?:[.,]\d+)?", textutil.join_thousands(text))[0]
            if fields.get("quantity") in (None, "", self.rules.unknown_value, GAVE_UP):
                qty = self.rules.quantity_in(text, asked=next_field == "quantity")
                if qty:
                    fields["quantity"] = qty
                    res.flags.append("cue:quantity")
            elif next_field == "quantity" and self.rules.details_need and not textutil.looks_like_question(text) and not self.rules.category_hits(
                    text) and len(text) <= 80 and len(
                    re.findall(r"\d+", textutil.without_dates(text))) > len(re.findall(r"\d+", str(fields["quantity"]))) and not re.search(
                    r"\d\s*(?:мм|[xх×*])|диаметр|толщин", text.lower()):
                fields["quantity"] = _without_lead_in(textutil.join_thousands(text))  # "20 квадратов пол и 45 стены"
                res.flags.append("quantity_from_words")
            elif correcting and fields.get("quantity") == before.get("quantity"):
                qty = self.rules.quantity_in(text)
                if qty and qty.split()[0] not in re.findall(r"\d+(?:[.,]\d+)?", str(before.get("quantity"))):
                    fields["quantity"] = qty  # "Да, но нужно 200 м2": the correction must reach the card
                    res.flags.append("cue:quantity")
            if re.search(r"(?i)точнее|вернее|дәлірек", text) and (qty := self.rules.quantity_in(text)):
                fields["quantity"] = qty  # "сорок рулонов... точнее сорок два": the second number, whatever the model took
            # A single city named in this message wins over an older one: the customer corrected it
            # ("Караганда" -> "Астана"). Two cities in one message are left to the model.
            city = self.rules.city_answer(text) if next_field == "city" else self.rules.city_in(text)
            if city and re.search(rf"(?i)\bне\s+(?:в|из|до|на)\s+{re.escape(city[:4])}", text):
                if fields.get("city") == city:
                    fields["city"] = before.get("city", "") if before.get("city") != city else ""  # "только не в Караганду"
            elif city and before.get("city") and _ORIGIN_RE.search(text):
                fields["city"] = before["city"]  # "Мы сами из Караганды" does not change where to deliver
            elif city and fields.get("city") != city:
                fields["city"] = city
                res.flags.append("cue:city")
        if fields.get("city") and fields.get("city") == fields.get("name") and not self.rules.city_in(str(fields["city"])):
            fields["city"] = before.get("city", "") if before.get("city") != fields["name"] else ""  # "Жұмабек" is a man
        if phone and fields.get("phone") != phone:
            fields["phone"] = phone  # the model may copy an older number from the history
            res.flags.append("phone_from_text")
        if self.options.use_validation:
            self._tidy_amounts(fields, before, customer_texts, res)
        if self.options.use_state_machine:
            self._keep_sizes(fields, mtext if self._slang_context(mtext, fields) else text, res, asked=next_field == "product_details"
                             and self.rules.size_missing(before))
            self._steady_details(fields, before, mtext, customer_texts, res)
            old_details = str(before.get("product_details") or "")
            now_details = str(fields.get("product_details") or "")
            if "размер уточнит менеджер" in old_details and "уточнит" not in now_details and (
                    not now_details or self.rules.size_missing(fields)):
                fields["product_details"] = old_details
            if self._slang_context(str(fields.get("product_details") or ""), fields) and "уточнит" not in str(fields.get("product_details")):
                fields["product_details"] = textutil.slang_sizes(str(fields.get("product_details") or ""))
            self._keep_items(fields, before, text, res)
            if (fields.get("intent") in ("", None, "other", "availability") and fields.get("quantity")
                    and fields.get("product_category") not in ("", None, "other")):
                fields["intent"] = "buy"  # "Пеноплекс есть? Нужно 30 пачек": the amount is named, so it is an order
                res.flags.append("cue:intent")
        if self.rules.ask_name and (next_field == "name" or correcting):
            named = self.rules.name_in_answer(text) if next_field == "name" or len(text.split()) <= 2 else ""
            if correcting and (not named or not text.strip()[:1].isupper() or self.rules.city_in(text)):
                named = ""
            if named and (correcting or not fields.get("name")):
                fields["name"] = named  # the model may take "Абай" for a city or write nothing
                res.flags.append("cue:name")
        if next_field == "name" and not fields.get("name") and _NO_NAME_RE.search(text) and not self.rules.name_in_answer(text):
            fields["name"] = GAVE_UP  # "А имя зачем? Не скажу": the request does not depend on it
            res.flags.append("no_name")
        if not fields.get("name") and t.contact.name and not self.rules.ask_name:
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
            reply = self._not_about_goods(t, text, lang)
            no_question = True
            res.flags.append("not_a_lead")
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
            if correcting and not learned and self.rules.leans_yes(re.sub(r"\d+", " ", text) if same else text):
                return await self._finish(t, res, fields)  # "Да, пусть позвонит Марат": nothing to correct
            if self.options.use_state_machine:
                if reply and not {"price_answer", "quick_answer"} & set(res.flags):
                    reply = self._drop_known_asks(reply, fields, "", res)  # everything is known: no more questions
                state = next_state(state, Event.ALL_REQUIRED_PRESENT)
                t.conv.state = state
                card = confirmation_text(fields, self.rules, t.language)
                if {"price_answer", "quick_answer", "bot_question"} & set(res.flags) or (
                        textutil.looks_like_question(text) and reply):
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
            if not self.options.use_validation:
                # Baseline B2 and ablation A1: what the model wrote is stored as it is, only the phone gets its usual form.
                merged[name] = (textutil.normalize_phone(value) or value) if name == "phone" else value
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
            if name == "name" and self.rules.ask_name and value != fields.get(name) and not all(
                    re.search(rf"(?<!\w){re.escape(part.lower())}(?!\w)", joined) for part in value.split()):
                dropped.append(name)
                continue  # "Аязға шыдай ма?" is about the frost, not about a man called Аяз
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
                canonical = self.rules.city_in(value) or self.rules.city_in(value.split(",")[0])  # "Караганда, Саранское шоссе"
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
            if name == "quantity" and re.fullmatch(r"(?i)\W*(?:\d+|в\s+\w+)\s*сло\w*\W*", value):
                dropped.append(name)
                continue  # "два слоя" is how it is laid, not how much
            if name == "quantity" and re.fullmatch(r"\d+(?:[.,]\d+)?\s*(?:мм|mm|см|мкм)\.?", value.strip().lower()):
                dropped.append(name)
                continue  # "50 мм" is the thickness, not the amount
            if name == "quantity" and re.search(r"(?i)толщин|диаметр|қалыңд", value) and not re.search(
                    UNIT_RE, re.sub(r"\d+(?:[.,]\d+)?\s*мм", " ", value.lower())):
                dropped.append(name)
                continue  # "толщина 80 мм"
            if name == "budget" and not textutil.find_phone(value) and _is_money(value) and amount_in(value) in amounts_said(" ; ".join(customer_texts)):
                merged[name] = value  # "45 тысяч" written by the model as "45000"
                continue
            if name == "budget" and (textutil.find_phone(value) or not _is_money(value)):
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
        await self._send(t, _own_gender(text), ask_phone)
        if "question_to_manager" in res.flags and self.rules.model_handoff == "soft":
            await self.notifier.notify(self._customer_wrote(t, t.msg.body or "", "Вопрос клиента, на который бот не ответил"))
        res.state, res.reply, res.ask_phone = state, text, ask_phone
        res.fields, res.qualification, res.missing = dict(t.lead.fields), t.lead.qualification, list(t.lead.missing_fields)
        return res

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

    def _cancels(self, text: str, fields: dict[str, Any]) -> bool:
        """"Отмените, муж уже купил": the customer needs nothing any more; "передумал, давайте 100 мм" is a correction."""
        if self.rules.confirmation(text) or self.rules.leans_yes(text):
            return False  # "Да, больше ничего не нужно" confirms the request
        return bool(self.rules.msg("cancelled") and _REFUSES_RE.search(text) and "?" not in text and not re.search(r"\d", text)
                    and (fields.get("product_category") or fields.get("product_details"))
                    and not self.rules.category_hits(self.rules.fix_typos(text)) and not self.rules.city_in(text)
                    and not re.search(r"(?i)доставк|самовывоз|менять|исправ|кроме|пока\s+(?:что\s+)?нет", text))

    async def _cancelled(self, t: _Turn, res: TurnResult, fields: dict[str, Any], text: str) -> TurnResult:
        """The request is closed; the manager learns it at once and sees it in the card, so nobody calls for nothing."""
        res.flags.append("cancelled")
        t.forced_class = "COLD"
        fields["asks_terms"] = f"клиент отказался: «{' '.join(text.split())[:100]}»"
        t.conv.closed_at = utcnow()
        await self.notifier.notify(self._customer_wrote(t, text, "Клиент отказался от заявки"))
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

    def _category_corrected(self, text: str) -> str:
        """"Нет, лучше минвата": the product named in a correction wins over everything said before."""
        if not re.match(r"(?i)\s*(?:нет|не|лучше|жоқ|давайте|ладно)\b", text) and not re.search(
                r"(?i)(?:^|[.!,]\s*)(?:тогда|онда)\b", text) and not re.search(
                r"(?i)\b(?:лучше|вместо|передумал\w*)\b", text):
            return ""
        if _ALSO_RE.search(text):
            return ""
        if textutil.looks_like_question(text):
            return ""
        hits = self.rules.category_hits(re.sub(r"(?i)\b(?:не|вместо)\s+\w+", " ", text))
        best = [c for c, n in hits.items() if n == max(hits.values())]
        return best[0] if len(best) == 1 else ""

    def _keep_items(self, fields: dict[str, Any], before: dict[str, Any], text: str, res: TurnResult) -> None:
        """"И ещё клей, 5 банок" after "пеноплекс, 30 пачек": both products stay in the card."""
        old, new = str(before.get("product_details") or ""), str(fields.get("product_details") or "")
        old_q, new_q = str(before.get("quantity") or ""), str(fields.get("quantity") or "")
        unknown = self.rules.unknown_value
        if not old or old in (unknown, GAVE_UP):
            return
        parts = [p.strip().lower() for p in re.split(r"[;,]\s", old) if p.strip()]
        also = bool(_ALSO_RE.search(text) or (re.match(r"(?i)\s*и\s+\w", text) and self.rules.category_hits(text) and not textutil.looks_like_question(text)))
        if len(parts) > 1 and new and all(p in new.lower() for p in parts):
            pass  # the model returned the whole list, the new product included
        elif also and new and new != old and self._same_product(old, new) and len(new) > len(old) - 4:
            pass  # "воронки 110 мм, аэраторы" already contains the first product in other words
        elif also and new and new != old and new != unknown and old.lower() not in new.lower():
            fields["product_details"] = f"{old}; {new}"
            if old_q and old_q not in (unknown, GAVE_UP) and new_q and new_q != old_q:
                fields["quantity"] = f"{old_q}; {new_q}"
            if before.get("product_category") and before["product_category"] != "other":
                fields["product_category"] = before["product_category"]
            res.flags.append("second_product")
        elif len(parts) > 1 and new and new != old and new.lower() in old.lower():
            fields["product_details"] = old  # the model repeated one of the two
            if "; " in old_q and new_q in old_q:
                fields["quantity"] = old_q
        first = re.search(r"\d+", old_q)
        if (also and new_q and new_q != old_q and first and fields.get("quantity") == new_q and "second_product" not in res.flags
                and old_q not in (unknown, GAVE_UP) and first.group(0) not in re.findall(r"\d+", new_q)):
            fields["quantity"] = new_q = f"{old_q}; {new_q}"  # the amount of the first product is not lost
            return
        amounts = old_q.split("; ")
        if len(amounts) > 1 and new_q and new_q != old_q and "; " not in str(fields.get("quantity")):
            # Several products: "праймера не 20, а 25 ведер" changes its own amount, the others stay.
            def unit_of(amount: str) -> str:
                return re.sub(r"^[\d\s.,]+", "", amount)[:4].lower()  # "м" and "м2" are different units
            same = [i for i, a in enumerate(amounts) if unit_of(new_q) and unit_of(a) == unit_of(new_q)]
            if len(same) == 1 and not also:
                amounts[same[0]] = new_q
                fields["quantity"] = "; ".join(amounts)
            elif also:
                fields["quantity"] = f"{old_q}; {new_q}"

    def _same_product(self, old: str, new: str) -> bool:
        """True if every product word of the old description is in the new one."""
        words = [w[:5] for w in re.findall(r"[^\W\d_]{5,}", old.lower()) if self.rules.category_hits(w)]
        return bool(words) and all(w in new.lower() for w in words)

    def _category_from_keywords(self, customer_texts: list[str], current: str, previous: str = "", text: str = "") -> str:
        """The category to set from keywords in everything the customer wrote, or "" to keep the current one.

        The model's category stays when it has as many keyword hits as the best one. Otherwise the
        category of the previous turn wins if it is among the best (a turn without keywords, "Темиртау",
        cannot move the lead to another category), then the single best one."""
        hits = self.rules.category_hits(" ".join(customer_texts))
        if not hits:
            return ""
        if previous and previous != "other" and hits.get(previous) and not self.rules.category_hits(text):
            return previous  # "Темиртау" after "Тогда техноблок": the product chosen last stays, however often another one was named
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
        joined = " ".join(textutil.join_thousands(x) for x in customer_texts)
        low = joined.lower().replace("ё", "е")
        qty = str(fields.get("quantity") or "")
        if qty and qty not in (self.rules.unknown_value, GAVE_UP):
            new_qty = textutil.join_thousands(textutil.words_to_digits(qty, NUMBER_WORDS))
            nums = re.findall(r"\d+(?:[.,]\d+)?", new_qty)
            letters = re.findall(r"[a-zа-яёәғқңөұүһі]{2,}", new_qty.lower())
            own = ""
            if len(nums) == 1:
                m = re.search(rf"(?<![\d.,]){re.escape(nums[0])}\s*{UNIT_RE}", textutil.words_to_digits(low, NUMBER_WORDS))
                own = f"{nums[0]} {m.group(1)}" if m else ""
            if own and (not letters or any(w[:4] not in low for w in letters)):
                new_qty = own  # "60" -> "60 метров", "20 купатмас" -> "20 қаптама"
            had = re.search(UNIT_RE, str(before.get("quantity") or "").lower())
            if had and not letters and len(nums) == 1 and not re.search(UNIT_RE, new_qty.lower()) and nums[0] in " ".join(customer_texts[-2:]):
                new_qty = re.sub(re.escape(nums[0]), f"{nums[0]} {had.group(0)}", new_qty, count=1)  # "1300 с нахлёстом" after "1200 м2"
            if new_qty != qty:
                fields["quantity"] = new_qty
                res.flags.append("quantity_tidied")
            qty = new_qty
        det = str(fields.get("product_details") or "")
        if not det or det in (self.rules.unknown_value, GAVE_UP):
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
                    # "ф22/13 нужно 50м": no product word, but the size is the customer's own.
                    det = (self._product_phrase(low, str(fields.get("product_category") or ""))
                           or ", ".join(dict.fromkeys(" ".join(m.group(0).split()) for m in _SIZE_RE.finditer(joined))))
                res.flags.append("details_product_invented")
            det = re.sub(r"(?i)(?<!\w)(?:барма|бар\s+ма|есть\s*\?|почем|почём|қанша\s+тұрады|алайын|аламын|аламыз)(?!\w)", " ", _NEED_WORDS_RE.sub(" ", det))
            # Words the customer never wrote ("Основа", "парапетная") are taken out; his own stay.
            kept_words = [w for w in det.split()
                          if not re.fullmatch(r"[a-zа-яёәғқңөұүһі-]{4,}[,.]?", w.lower())
                          or w.lower().replace("ё", "е").strip(",.")[:4 if len(w.strip(",.")) > 4 else 3] in low]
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
                              if d == "out" and was_asked(body) and d2 == "in"
                              and not textutil.looks_like_question(answer) and not _WILL_ANSWER_RE.search(answer))
            asks = sum(1 for d, body in t.history if d == "out" and was_asked(body))
            if asks < MAX_ASKS and (promised or passed_over < 2):
                return False
            res.flags.append(f"gave_up:{asked}")
            if asked not in ("product_details", "quantity", "city", "urgency", "name") or not self.rules.unknown_value:
                return True
            fields[asked] = (f"{fields[asked]}, размер уточнит менеджер" if asked == "product_details" and self.rules.size_missing(fields)
                             else f"{fields[asked]}, единицу уточнит менеджер" if asked == "quantity" and self.rules.unit_missing(fields)
                             else GAVE_UP)
        return False

    def _not_about_goods(self, t: _Turn, text: str, lang: str) -> str:
        """Small talk, a joke, an offer of services: not the same sentence every time."""
        chatter = textutil.looks_like_question(text) or len(text.split()) <= 7
        keys = ("off_topic", "small_talk", "not_a_lead") if chatter and self.rules.msg("small_talk") else ("not_a_lead", "off_topic", "small_talk")
        texts = [m for m in (self.rules.msg(k, lang) for k in keys) if m]
        sent = [body or "" for d, body in t.history if d == "out"]
        fresh = [m for m in texts if not any(m in b for b in sent)]
        return fresh[0] if fresh else min(texts, key=lambda m: max(i for i, b in enumerate(sent) if m in b))

    def _plain_answer(self, text: str, asked: str | None) -> bool:
        """True if the whole message is one plain value the code can read by itself."""
        if not (self.rules.fast_answers and self.options.use_state_machine) or textutil.looks_like_question(text):
            return False
        words = re.findall(r"[^\W\d_]+", text)
        if self.rules.is_greeting(text) or self.rules.is_thanks(text):
            return True
        if textutil.find_phone(text):
            return len(words) <= 1 and not re.search(r"\d", textutil.without_dates(text))
        if len(words) > 4 or self.rules.category_hits(self.rules.fix_typos(text)) or self.rules.off_list(text):
            return False
        if asked == "city":
            return bool(self.rules.city_answer(text)) and len(words) <= 2 and not re.search(r"\d", text)
        if asked == "quantity":
            return re.fullmatch(rf"(?i)\s*(?:нужно|надо|где-то|примерно|около)?\s*\d+(?:[.,]\d+)?\s*{UNIT_RE}\W*", textutil.join_thousands(text)) is not None
        if asked == "urgency":
            today = datetime.now(ZoneInfo(self.rules.work_hours.tz)).date()
            return bool(textutil.deadline_answer(textutil.deadline_spelling(text), today)) and not re.search(rf"(?i)\d\s*{UNIT_RE}", text)
        if asked == "name":
            return bool(self.rules.name_in_answer(text)) and len(words) <= 3 and not _COMPANY_MARK_RE.search(text.lower())
        return False

    def _ask(self, t: _Turn, name: str, fields: dict[str, Any], lang: str) -> str:
        return self.rules.ask_text(name, lang, fields, [body or "" for d, body in t.history if d == "out"])

    def _slang_context(self, text: str, fields: dict[str, Any]) -> bool:
        return bool(self.rules.size_slang and (fields.get("product_category") in self.rules.size_slang
                                               or set(self.rules.category_hits(text)) & set(self.rules.size_slang)))

    def _price_in_context(self, t: _Turn, text: str, fields: dict[str, Any], lang: str) -> str:
        """"А 100 мм?", "а ЭПП?", "қанша тұрады 50 мм": the price of the product the dialogue is about."""
        last = next((body or "" for d, body in reversed(t.history) if d == "out"), "")
        follows = bool(re.match(r"(?i)\s*(?:а|ал|и)\s", text) and len(text.split()) <= 6 and textutil.looks_like_question(text)
                       and last.startswith(("По прайсу", "Прайс бойынша", "Размера")))
        if not follows and not self.rules.asks_price(text):
            return ""
        if self.rules.category_hits(text) or (not re.search(r"\d", text) and self.rules.quick_answer(text, lang)):
            return ""  # "А доставка сколько стоит?" has its own answer; or another product is named, its price is not in the list
        details = str(fields.get("product_details") or "").lower()
        product = self._product_word(details, str(fields.get("product_category") or "")) or self._product_word(
            " ".join(b or "" for d, b in t.history if d == "in").lower(), str(fields.get("product_category") or ""))
        if not product:
            return ""
        size = "" if re.search(r"\d", text) else " ".join(re.findall(r"\d+(?:[.,]\d+)?\s*мм", details)[:1])
        return self.rules.price_answer(f"сколько стоит {product} {size} {text}", lang)

    def _steady_details(self, fields: dict[str, Any], before: dict[str, Any], text: str, customer_texts: list[str],
                        res: TurnResult) -> None:
        """What is needed stays as the customer said it, whatever the model writes on a later turn."""
        old, new = str(before.get("product_details") or ""), str(fields.get("product_details") or "")
        goods = re.sub(rf"(?i)\d+(?:[.,]\d+)?\s*{UNIT_RE}", " ", textutil.without_dates(text))
        names_product = bool(self.rules.category_hits(goods)) or not self.rules.details_need
        if old and new and new != old and not names_product and not re.search(r"\d", goods) and "уточнит менеджер" not in new:
            fields["product_details"] = old  # "30 қаптама" must not turn "50 мм" into "30 мм"
            res.flags.append("details_steady")
            return
        named = self.rules.category_hits(goods)
        switched = self._category_corrected(text)
        if switched and list(named) == [switched] and before.get("product_category") not in ("", None, switched) and not any(
                re.search(p, new.lower()) for p in self.rules.category_keywords[switched]):
            fields["product_details"] = _without_lead_in(goods)  # "Тогда техноблок 100 мм" after the talk about XPS
            res.flags.append("details_from_words")
            return
        if len(named) > 1 and not textutil.looks_like_question(text) and len(text) <= 200 and any(
                not any(re.search(p, new.lower()) for p in self.rules.category_keywords[c]) for c in named):
            fields["product_details"] = _without_lead_in(goods)  # "пол пеноплекс 50, стены вату": both products
            res.flags.append("details_from_words")
            return
        category = str(fields.get("product_category") or "")
        if self.rules.details_need and old and named and not textutil.looks_like_question(text) and not switched:
            # "15 рулонов и праймер 2 ведра" after "Техноэласт": the second product must reach the card too.
            for extra in named:
                pats = self.rules.category_keywords[extra]
                if extra != before.get("product_category") and not any(re.search(p, f"{old} {new}".lower()) for p in pats):
                    fields["product_details"] = new = f"{new or old}; {self._product_phrase(goods.lower(), extra)}"
                    res.flags.append("second_product")
                    if before.get("product_category") not in ("", None, "other"):
                        fields["product_category"] = category = str(before["product_category"])
        if category not in self.rules.details_need or not new or "уточнит менеджер" in new:
            return
        if "?" in new or re.search(r"(?i)(?<!\w)(?:какой|какая|какое|какие)(?!\w)", new):
            # "Геотекстиль между ними какой нужен, 150 или 300?" is a question, only the product is known from it.
            fields["product_details"] = new = self._product_phrase(new.lower(), category).capitalize() or old
            res.flags.append("details_from_question")
            return
        amount = self.rules.details_need[category].get("amount", "")
        counted = [" ".join(m.group(0).split()) for m in re.finditer(amount, text, re.IGNORECASE)] if amount else []
        if counted and not re.search(r"(?i)\d\s*(?:мм|см)", text):
            # "50 ЭКП и 50 ЭПП": rolls, not millimetres.
            new = re.sub(r"(?i)\b\d+\s*(?:мм\s*)?(?=экп|эпп)|(?<=экп|эпп)\s*-?\s*\d+(?!\s*мм)\b", "", new)
            fields["product_details"] = new = " ".join(new.split())
            if fields.get("quantity") in (None, "", self.rules.unknown_value, GAVE_UP):
                fields["quantity"] = ", ".join(counted)
                res.flags.append("cue:quantity")
        if names_product and self.rules.size_missing(fields) and re.search(self.rules.details_need[category]["pattern"], goods, re.IGNORECASE):
            # "Ладно, пол пеноплекс 50, стены вату": the model lost it, the words of the customer are better.
            fields["product_details"] = _without_lead_in(goods)
            res.flags.append("details_from_words")
        elif not any(re.search(p, new.lower()) for pats in self.rules.category_keywords.values() for p in pats):
            product = self._product_word(" ".join(customer_texts).lower(), category)
            if product:
                fields["product_details"] = f"{product[:1].upper()}{product[1:]}, {new}"
                res.flags.append("details_product_added")

    def _item_of_price(self, fields: dict[str, Any], text: str, lang: str, res: TurnResult) -> None:
        """"Логикруф 1.5 сколько будет?": exactly one line of the price list fits, so this is the product."""
        if not self.rules.asks_price(text) or (fields.get("product_details") and not self.rules.size_missing(fields)
                                                  and re.search(r"\d", str(fields["product_details"]))):
            return
        lines = [ln for ln in self.rules.price_answer(text, lang).splitlines() if ln.startswith("— ")]
        if len(lines) == 1:
            fields["product_details"] = lines[0][2:].split(" (")[0].split(":")[0]
            res.flags.append("details_from_price")

    def _keep_sizes(self, fields: dict[str, Any], text: str, res: TurnResult, asked: bool = False) -> None:
        """The size the customer gives in a separate message is added to the product ("трубка" + "28 на 13")."""
        det = str(fields.get("product_details") or "")
        if asked and self.rules.size_missing(fields):
            plain = re.fullmatch(r"\D{0,25}?(\d{1,3}(?:[.,]\d)?)\D{0,12}", text.strip())
            if plain and not re.search(UNIT_RE, text.lower()) and not re.search(r"(?i)\bг\s?\d|плотн|тығыз", text):  # "Г4" is a fire class
                fields["product_details"] = f"{det} {plain.group(1).replace('.', ',')} мм"  # "50", "давайте 50"
                res.flags.append("size_added")
                return
            if self.rules.says_unknown(text) or _ADVICE_RE.search(text):
                fields["product_details"] = f"{det}, размер уточнит менеджер"
                res.flags.append("size_to_manager")
                return
        if not det or det in (self.rules.unknown_value, GAVE_UP) or re.search(r"\d", det):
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
        # With "soft" questions the agent finishes the card itself: the manager has got a note already.
        return unknown and self.rules.classify(fields) == "HOT" and self.rules.model_handoff != "soft"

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

