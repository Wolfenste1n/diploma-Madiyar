"""Business rules loaded from config/qualification.yaml."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import time
from functools import cached_property
from pathlib import Path
from typing import Any

import yaml

from leadagent.core import textutil
from leadagent.core.notify import WorkHours
from leadagent.core.spelling import kazakh_tolerant


@dataclass
class Condition:
    field: str
    values: list[str] | None = None
    present: bool | None = None
    not_values: list[str] | None = None
    min_number: float | None = None   # "от 100 000 тг": the number in the value is at least this

    def matches(self, fields: dict[str, Any]) -> bool:
        value = fields.get(self.field)
        filled = value not in (None, "")
        if self.present is not None and filled != self.present:
            return False
        if self.not_values is not None and value in self.not_values:
            return False
        if self.min_number is not None and (amount_in(str(value or "")) or 0) < self.min_number:
            return False
        return not (self.values is not None and value not in self.values)


def amount_in(text: str) -> float | None:
    """The amount of money in a value: "150 000 тг" -> 150000, "200 тыс" -> 200000, "1,5 млн" -> 1500000."""
    low = text.lower().replace("\u00a0", " ")
    # "от 200 до 300 тысяч", "100-150 тыс": the lower bound with the common unit.
    low = re.sub(r"(\d+)\s*(?:-|–|до)\s*\d+\s*(тыс\w*|млн|миллион\w*|к\b)", r"\1 \2", low)
    m = re.search(r"(\d[\d ]*(?:[.,]\d+)?)\s*(млн|миллион\w*|тыс\w*|к\b|k\b)?", low)
    if not m:
        return None
    number = float(m.group(1).replace(" ", "").replace(",", "."))
    unit = m.group(2) or ""
    if unit.startswith(("млн", "миллион")):
        number *= 1_000_000
    elif unit.startswith(("тыс", "к", "k")):
        number *= 1_000
    return number


def amounts_said(text: str) -> set[float]:
    """Every sum the customer could mean: "45 тысяч тенге" -> 45000, "3,5 млн" -> 3500000."""
    low = text.lower().replace("мың", "тыс").replace("\u00a0", " ")
    parts = re.findall(r"\d[\d ]*(?:[.,]\d+)?\s*(?:млн|миллион\w*|тыс\w*|к\b|k\b)?", low)
    return {a for a in (amount_in(p) for p in parts) if a}


@dataclass
class ClassRule:
    label: str
    conditions: list[Condition]

    def matches(self, fields: dict[str, Any]) -> bool:
        return all(c.matches(fields) for c in self.conditions)


QTY_RE = re.compile(
    r"(?<![\w/×x*.,-])(\d+(?:[.,]\d+)?)\s*(мешк\w*|штук\w*|шт\b|куб\w*|м³|м3\b|м²|м2\b|кв\.?\s?м\b|тонн\w*|т\b"
    r"|лист\w*|упаков\w*|поддон\w*|рулон\w*|метр\w*|дана\b|қап\w*|пач\w*|банк\w*|шелек\w*|коробк\w*"
    r"|орам\w*|шаршы\s+метр\w*|баллон\w*|плит\w*|вед[её]р\w*|ведр\w*|пара[қғ]\w*|тақта\w*|текше\s+метр\w*|м\b)"
)
# Units the customer may write after an amount; used to put the unit back next to a bare number.
UNIT_RE = (r"(шаршы\s+метр\w*|текше\s+метр\w*|пара[қғ]\w*|тақта\w*|квадрат\w*|кв\.?\s?м\b|м²|м2\b|м³|м3\b|метр\w*|м\b|рулон\w*|орам\w*|штук\w*|шт\b"
           r"|дана\b|куб\w*|пач\w*|банк\w*|шелек\w*|упаков\w*|қаптама\w*|қап\w*|коробк\w*|лист\w*|мешк\w*|поддон\w*|баллон\w*|плит\w*|вед[её]р\w*|ведр\w*)")


_PLAIN = str.maketrans("қғәөұүіңһ", "кгаоууинх")


def _plain(text: str) -> str:
    """Kazakh letters replaced by the nearest Russian ones: "қарағанды" and "караганды" are one city."""
    return text.translate(_PLAIN)


def _has_cue(text: str, cue: str) -> bool:
    """Cue found at the start of a word in an already lower-cased text."""
    return re.search(rf"(?<!\w){re.escape(cue)}", text) is not None or (
        re.search(r"[әғқңөұүһі]", cue) is not None and re.search(rf"(?<!\w){kazakh_tolerant(re.escape(cue))}", text) is not None)


NUMBER_WORDS = {"один": "1", "одна": "1", "одну": "1", "одного": "1", "два": "2", "две": "2", "пару": "2", "пара": "2",
                "три": "3", "четыре": "4", "пять": "5", "шесть": "6", "семь": "7", "восемь": "8", "девять": "9",
                "десять": "10", "десяток": "10", "бір": "1", "екі": "2", "үш": "3", "төрт": "4", "бес": "5",
                "алты": "6", "жеті": "7", "сегіз": "8", "тоғыз": "9", "он": "10",
                "двадцать": "20", "тридцать": "30", "сорок": "40", "пятьдесят": "50", "шестьдесят": "60",
                "семьдесят": "70", "восемьдесят": "80", "девяносто": "90", "сто": "100", "двести": "200",
                "триста": "300", "четыреста": "400", "пятьсот": "500", "шестьсот": "600", "семьсот": "700",
                "восемьсот": "800", "девятьсот": "900", "тысяча": "1000", "тысячу": "1000", "жиырма": "20",
                "отыз": "30", "қырық": "40", "елу": "50", "алпыс": "60", "жетпіс": "70", "сексен": "80",
                "тоқсан": "90", "жүз": "100", "мың": "1000"}
CITY_ALIASES = {"астана": ["нур-султан", "нурсултан", "столиц", "левый берег", "правый берег", "есиль"],
                "алматы": ["алма-ат"], "косшы": ["қосшы"]}


@dataclass
class PriceItem:
    """One line of the client's price list."""

    name: str
    unit: str
    price: int | None                 # None = "по запросу"
    size: str = ""                    # thickness or density as the customer may write it ("50")
    pack: str = ""                    # what is in one package
    patterns: list[re.Pattern[str]] = field(default_factory=list)  # the group's words ("пвх", "минвата")
    own: list[re.Pattern[str]] = field(default_factory=list)       # the item's own words ("logicroof")
    category: str = ""                                               # its category key, if the group gives one


@dataclass
class PriceList:
    items: list[PriceItem] = field(default_factory=list)
    ask: list[re.Pattern[str]] = field(default_factory=list)  # "цена", "сколько стоит", "бағасы"
    avail: list[re.Pattern[str]] = field(default_factory=list)  # "есть ли", "в наличии", "бар ма"
    notes: dict[str, str] = field(default_factory=dict)       # language -> line after the prices
    max_lines: int = 5
    # Strict mode: the agent sells only what is in the price list; these words name products that are not.
    strict: bool = False
    off_list: list[re.Pattern[str]] = field(default_factory=list)
    # "Почём лист?" when the price is per m³: the price of a sheet and a pack is counted from the same line.
    per_unit: bool = False
    marks: list[str] = field(default_factory=list)  # words that tell one grade from another: "экп", "комфорт"


# "дом под сайдинг", "шифер прибивали", "рубероид салынған үстіне": what is there already, not what the customer wants to buy.
_ONLY_MENTIONED_RE = re.compile(
    r"(?i)\b(?:под|поверх|вместо)\s+(?:стар\w+\s+)?(?:сайдинг|шифер|рубероид|профнастил|металлочерепиц|гипсокартон|ондулин)\w*"
    r"|(?:шифер|рубероид|сайдинг|профнастил)\w*\s+(?:уже\s+)?(?:төбе|шатыр|крыш|кровл|прибива|прибил|лежит|лежал|постел|сал[ыи]н|төсел|тосел|жаб)\w*"
    r"|(?:пеноплекс|пеноплэкс)\w*.{0,30}пенопласт\w*\s+(?:емес|ма\b|ли\b)")


_RETURN_RE = re.compile(kazakh_tolerant(r"(?i)возврат|вернуть|верн[её]те|обменя|\bбрак|пришл\w*\s+(?:рван|мокр|бит)|қайтар|ауыстырып\s+бер|ақшасын"))


@dataclass
class Rules:
    company: dict[str, str]
    categories: dict[str, str]
    required_fields: list[str]
    ask_order: list[str]
    questions: dict[str, str]
    classification: list[ClassRule]
    handoff_request: list[re.Pattern[str]]
    handoff_complaint: list[re.Pattern[str]]
    out_of_scope: list[re.Pattern[str]]
    min_confidence: float
    max_misunderstandings: int
    max_invalid_outputs: int
    yes_patterns: list[re.Pattern[str]]
    no_patterns: list[re.Pattern[str]]
    silent_after_hours: float
    close_after_hours: float
    followup_text: str
    messages: dict[str, str] = field(default_factory=dict)
    fallback_questions: dict[str, str] = field(default_factory=dict)
    grounding: dict[str, dict[str, list[str]]] = field(default_factory=dict)
    fallback_questions_kk: dict[str, str] = field(default_factory=dict)
    question_topics: dict[str, list[str]] = field(default_factory=dict)
    claim_terms: list[str] = field(default_factory=list)
    cities: dict[str, list[str]] = field(default_factory=dict)
    # A required field that is not needed when another field has one of the given values,
    # e.g. the city is not needed when the customer picks the goods up himself.
    not_required_when: dict[str, dict[str, list[str]]] = field(default_factory=dict)
    # How the agent should sound for this client (role and style lines added to the prompt)
    style: list[str] = field(default_factory=list)
    # Keywords of each category for the rule-based baseline B1 (regular expressions)
    category_keywords: dict[str, list[str]] = field(default_factory=dict)
    # B2B options (all off by default)
    attachment_handoff: bool = False         # a file or photo (specification, project) goes to the manager
    attachment_class: str = ""               # class given to such a lead, e.g. HOT
    unknown_patterns: list[re.Pattern[str]] = field(default_factory=list)  # "не знаю"
    unknown_fields: list[str] = field(default_factory=list)  # fields the customer may not know
    unknown_value: str = "не знает, уточнит менеджер"
    urgent_unknown_handoff: bool = False     # HOT lead with an unknown parameter goes to the manager at once
    followup_text_kk: str = ""  # the reminder for a customer who wrote in Kazakh
    # Answers offered as buttons in Telegram: for a field ("urgency", "city"), "confirm", "unit"; sizes are kept with details_need.
    buttons: dict[str, dict[str, list[str]]] = field(default_factory=dict)
    size_buttons: dict[str, dict[str, list[str]]] = field(default_factory=dict)
    categories_kk: dict[str, str] = field(default_factory=dict)  # names for the card shown to a Kazakh customer
    # Replies: when the customer only gives data, the agent answers with a short acknowledgement and the
    # fixed question for the next field (the model's free text is used when the customer asks something).
    routine_replies: bool = False
    # false: a Kazakh question without a prepared answer goes to the manager; a small model writes poor Kazakh.
    kazakh_free_text: bool = True
    acks: dict[str, list[str]] = field(default_factory=dict)          # language -> acknowledgements
    bot_question: list[re.Pattern[str]] = field(default_factory=list)  # "ты бот?"
    # Fixed answers to common questions (working hours, address, delivery), by language.
    # The last item says when it is used: "" for questions, "always" also without a question while no product is
    # chosen, "any" for any message ("дорого", "я подумаю").
    quick_answers: list[tuple[list[re.Pattern[str]], dict[str, str], str]] = field(default_factory=list)
    # Answers to one exact question about a material, each with the page of the manufacturer it was read on (`source`).
    # They win over the general answers above, over prices and over "not in the price list".
    facts: list[tuple[list[re.Pattern[str]], dict[str, str]]] = field(default_factory=list)
    # Answers after which nothing more is asked ("next: false").
    last_words: set[str] = field(default_factory=set)
    # Advice about a product ("when: always"): said once per conversation, not again word for word.
    consultations: set[str] = field(default_factory=set)
    work_hours: WorkHours = field(default_factory=WorkHours)
    # Classes the lead cannot go above for a handoff reason ("договор, счёт — WARM").
    handoff_class_cap: dict[str, str] = field(default_factory=dict)
    # A customer who comes back after this many hours starts a new conversation (0 = never).
    session_restart_hours: float = 0
    # A chat handed to the manager returns to the agent if the customer writes after this many hours (0 = never).
    handoff_release_hours: float = 0
    # Prices the agent may name: the client's own price list (empty = the manager names all prices).
    price_list: PriceList = field(default_factory=PriceList)
    # Words the customer may misspell or cut short ("пенопл", "техноэлст"): product, brand and
    # application words. fix_typos() maps such words to these before the rules are matched.
    typo_vocab: list[str] = field(default_factory=list)
    # Short facts about products that are not in the price list ("трубки Rokaflex"): said before the
    # request goes to the manager. Same shape as quick_answers.
    off_list_info: list[tuple[list[re.Pattern[str]], dict[str, str]]] = field(default_factory=list)
    # Products the company may supply (entries of off_list_info with `order: true`): the agent goes on with the
    # questions instead of handing the chat over at once; price, stock and term come from the manager.
    to_order: list[re.Pattern[str]] = field(default_factory=list)
    # False: only the code names prices (price_list lines), never the model.
    model_prices: bool = True
    # Tell the managers as soon as the product is known, not only when the lead is complete.
    first_note: bool = False
    # True: the name in the messenger may be anything, so the customer is asked how to address him.
    ask_name: bool = False
    # category -> {"pattern", "ru", "kk"}: what a description of this product must contain ("Пеноплекс" without
    # a thickness cannot be priced), and the question that asks for it.
    details_need: dict[str, dict[str, str]] = field(default_factory=dict)
    # "200" says nothing without a unit: the question that asks for it, with {n} for the number.
    unit_question: dict[str, str] = field(default_factory=dict)
    # Categories where "5ка" and "5 см" mean 50 мм.
    size_slang: list[str] = field(default_factory=list)
    # "soft": a question the model cannot answer goes to the manager as a note and the dialogue goes on;
    # "hard": the whole chat is handed over.
    model_handoff: str = "hard"
    # True: a separate short question to the model finds requests for a person that the word lists miss,
    # and the agent offers the manager once in the dialogue (about 1.2 s a message).
    person_question: bool = False
    # True: an answer that is only a phone, a city, an amount, a date or a name is read by code, without the model
    # (an instant reply instead of 6-8 seconds).
    fast_answers: bool = False
    # An upset customer who still orders: the agent apologises, tells the manager and goes on (messages.grievance).
    grievance_patterns: list[re.Pattern[str]] = field(default_factory=list)
    # Offers of easy money and the like: a short answer, no questions about materials, nothing goes into the card.
    spam_patterns: list[re.Pattern[str]] = field(default_factory=list)
    # The same question asked again is shorter.
    questions_again: dict[str, dict[str, str]] = field(default_factory=dict)

    # ------------------------------------------------------------------ loading
    @classmethod
    def load(cls, path: str | Path) -> Rules:
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
        return cls.from_dict(data)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Rules:
        def pats(items: list[str] | None) -> list[re.Pattern[str]]:
            return [re.compile(kazakh_tolerant(p), re.IGNORECASE) for p in (items or [])]

        rules = []
        for item in data.get("classification", []):
            conds = [
                Condition(field=c["field"], values=c.get("in"), present=c.get("present"), not_values=c.get("not_in"),
                          min_number=float(c["min"]) if c.get("min") is not None else None)
                for c in item.get("all", [])
            ]
            rules.append(ClassRule(label=item["class"], conditions=conds))
        handoff = data.get("handoff", {})
        conf = data.get("confirmation", {})
        follow = data.get("followup", {})
        return cls(
            company=data.get("company", {}),
            categories=data.get("categories", {}),
            required_fields=[*(data.get("required_fields") or []),
                             *(["name"] if data.get("ask_name") and "name" not in (data.get("required_fields") or []) else [])],
            ask_order=list(data.get("ask_order", [])),
            questions=data.get("questions", {}),
            classification=rules,
            handoff_request=pats(handoff.get("request_patterns")),
            handoff_complaint=pats(handoff.get("complaint_patterns")),
            grievance_patterns=pats(handoff.get("grievance_patterns")),
            spam_patterns=pats(handoff.get("spam_patterns")),
            out_of_scope=pats(handoff.get("out_of_scope_patterns")),
            min_confidence=float(handoff.get("min_confidence", 0.35)),
            max_misunderstandings=int(handoff.get("max_misunderstandings", 2)),
            max_invalid_outputs=int(handoff.get("max_invalid_outputs", 2)),
            yes_patterns=pats(conf.get("yes_patterns")),
            no_patterns=pats(conf.get("no_patterns")),
            silent_after_hours=float(follow.get("silent_after_hours", 24)),
            close_after_hours=float(follow.get("close_after_hours", 72)),
            followup_text=follow.get("text", ""),
            followup_text_kk=follow.get("text_kk", ""),
            messages=data.get("messages", {}),
            fallback_questions=data.get("fallback_questions", {}),
            grounding={f: {v: [c.lower() for c in cues] for v, cues in values.items()}
                       for f, values in (data.get("grounding") or {}).items()},
            fallback_questions_kk=data.get("fallback_questions_kk") or {},
            question_topics={f: [w.lower() for w in words] for f, words in (data.get("question_topics") or {}).items()},
            claim_terms=[w.lower() for w in data.get("claim_terms") or []],
            cities={name: [a.lower() for a in aliases] for name, aliases in (data.get("cities") or {}).items()},
            not_required_when={f: {other: [str(v) for v in values] for other, values in (cond or {}).items()}
                               for f, cond in (data.get("not_required_when") or {}).items()},
            style=[str(x) for x in (data.get("style") or [])],
            category_keywords={str(k): [kazakh_tolerant(str(p)) for p in v] for k, v in (data.get("category_keywords") or {}).items()},
            attachment_handoff=bool(handoff.get("attachment_handoff", False)),
            attachment_class=str(handoff.get("attachment_class") or ""),
            unknown_patterns=pats(handoff.get("unknown_patterns")),
            unknown_fields=list(handoff.get("unknown_fields") or []),
            unknown_value=str(handoff.get("unknown_value") or "не знает, уточнит менеджер"),
            urgent_unknown_handoff=bool(handoff.get("urgent_unknown_handoff", False)),
            categories_kk={str(k): str(v) for k, v in (data.get("categories_kk") or {}).items()},
            routine_replies=bool((data.get("replies") or {}).get("routine", False)),
            kazakh_free_text=bool((data.get("replies") or {}).get("kazakh_free_text", True)),
            acks={str(lang): [str(a) for a in items] for lang, items in ((data.get("replies") or {}).get("ack") or {}).items()},
            bot_question=pats((data.get("replies") or {}).get("bot_question_patterns")),
            work_hours=_work_hours(data.get("notifications") or {}),
            handoff_class_cap={str(k): str(v) for k, v in (handoff.get("class_cap") or {}).items()},
            session_restart_hours=float((data.get("session") or {}).get("restart_after_hours", 0)),
            handoff_release_hours=float((data.get("session") or {}).get("release_handoff_after_hours", 0)),
            price_list=_price_list(data.get("price_list") or {}),
            consultations={str(item[k]) for item in (data.get("replies") or {}).get("quick_answers") or []
                           if item.get("always") or item.get("when") == "always" for k in ("ru", "kk") if k in item},
            last_words={str(item[k]) for item in (data.get("replies") or {}).get("quick_answers") or []
                        if item.get("next") is False for k in ("ru", "kk") if item.get(k)},
            facts=[(pats(item.get("patterns")), {k: str(item[k]) for k in ("ru", "kk") if item.get(k)})
                   for item in (data.get("replies") or {}).get("facts") or []],
            quick_answers=[(pats(item.get("patterns")),
                            {str(k): str(v) for k, v in item.items() if k not in ("patterns", "always", "when", "next")},
                            str(item.get("when") or ("always" if item.get("always") else "")))
                           for item in (data.get("replies") or {}).get("quick_answers") or []],
            typo_vocab=_typo_vocab(data),
            off_list_info=[(pats(item.get("patterns")),
                            {str(k): str(v) for k, v in item.items() if k not in ("patterns", "order")})
                           for item in (data.get("price_list") or {}).get("off_list_info") or []],
            to_order=[p for item in (data.get("price_list") or {}).get("off_list_info") or [] if item.get("order")
                      for p in pats(item.get("patterns"))],
            model_prices=bool((data.get("price_list") or {}).get("model_prices", True)),
            ask_name=bool(data.get("ask_name", False)),
            details_need={str(k): {str(a): str(b) for a, b in v.items() if a != "buttons"} for k, v in (data.get("details_need") or {}).items()},
            unit_question={str(k): str(v) for k, v in (data.get("unit_question") or {}).items()},
            buttons={str(name): _choices(v) for name, v in (data.get("buttons") or {}).items()},
            size_buttons={str(k): _choices(v["buttons"]) for k, v in (data.get("details_need") or {}).items() if v.get("buttons")},
            size_slang=[str(c) for c in data.get("size_slang") or []],
            fast_answers=bool(data.get("fast_answers", False)),
            person_question=bool((data.get("handoff") or {}).get("person_question", False)),
            model_handoff=str((data.get("handoff") or {}).get("model_needs_human", "hard")),
            questions_again={"ru": data.get("fallback_questions_again") or {}, "kk": data.get("fallback_questions_again_kk") or {}},
            first_note=bool((data.get("notifications") or {}).get("first_note", False)),
        )

    # ------------------------------------------------------------------ checks
    def classify(self, fields: dict[str, Any]) -> str:
        for rule in self.classification:
            if rule.matches(fields):
                return rule.label
        return "COLD"

    def missing_fields(self, fields: dict[str, Any]) -> list[str]:
        return [f for f in self.required_fields if (fields.get(f) in (None, "") and not self._not_needed(f, fields))
                or (f == "product_details" and self.size_missing(fields)) or (f == "quantity" and self.unit_missing(fields))]

    def size_missing(self, fields: dict[str, Any]) -> bool:
        """True for "Пеноплекс" without a thickness: the product is known, its size is not."""
        need = self.details_need.get(str(fields.get("product_category") or ""))
        details = str(fields.get("product_details") or "")
        goods = re.sub(rf"(?i)\d+(?:[.,]\d+)?\s*{UNIT_RE}", " ", details)  # "на склад 1200 м2" has no thickness
        return bool(need and details and "уточнит менеджер" not in details and not re.search(need["pattern"], goods, re.IGNORECASE))

    def unit_missing(self, fields: dict[str, Any]) -> bool:
        return bool(self.unit_question and re.fullmatch(r"\s*\d+(?:[.,]\d+)?\s*", str(fields.get("quantity") or "")))

    def _special_question(self, name: str, lang: str, fields: dict[str, Any]) -> str:
        if name == "product_details" and self.size_missing(fields):
            need = self.details_need[str(fields["product_category"])]
            return need.get(lang) or need["ru"]
        if name == "quantity" and self.unit_missing(fields):
            return (self.unit_question.get(lang) or self.unit_question["ru"]).replace("{n}", str(fields["quantity"]).strip())
        return ""

    def ask_text(self, name: str, language: str, fields: dict[str, Any], sent: list[str]) -> str:
        """The question for the field: about the size when only the size is missing, shorter when asked before."""
        lang = "kk" if language == "kk" else "ru"
        special = self._special_question(name, lang, fields)
        if special:
            return special
        question = self.question(name, language)
        again = self.questions_again.get(lang, {}).get(name)
        return again if again and any(question in body for body in sent) else question

    def choices(self, name: str, language: str, fields: dict[str, Any]) -> list[str]:
        """The buttons for a question about this field, or none."""
        if name == "product_details":
            offered = self.size_buttons.get(str(fields.get("product_category") or ""), {}) if self.size_missing(fields) else {}
        elif name == "quantity":
            offered = self.buttons.get("unit", {}) if self.unit_missing(fields) else {}
        else:
            offered = self.buttons.get(name, {})
        return offered.get("kk" if language == "kk" else "ru") or offered.get("ru", [])

    def was_asked(self, name: str, language: str, fields: dict[str, Any], body: str) -> bool:
        """True if the message asked for this field, in any wording."""
        lang = "kk" if language == "kk" else "ru"
        special = self._special_question(name, lang, fields)
        if special:
            return special in body
        return any(q and q in body for q in (self.question(name, language), self.questions_again.get(lang, {}).get(name)))

    def _not_needed(self, name: str, fields: dict[str, Any]) -> bool:
        cond = self.not_required_when.get(name) or {}
        return any(fields.get(other) in values for other, values in cond.items())

    def next_field_to_ask(self, fields: dict[str, Any]) -> str | None:
        missing = set(self.missing_fields(fields))
        for name in self.ask_order:
            if name in missing:
                return name
        return next(iter(sorted(missing)), None)

    def handoff_reason(self, text: str) -> str | None:
        if any(p.search(text) for p in self.handoff_complaint):
            return "complaint"
        if any(p.search(text) for p in self.handoff_request):
            return "customer_request"
        if any(p.search(text) for p in self.out_of_scope):
            return "out_of_scope"
        return None

    @cached_property
    def latin_brands(self) -> frozenset[str]:
        """Latin words of the price list ("carbon", "logicroof"): they stay when a message is put into Cyrillic letters."""
        names = [it.name for it in self.price_list.items] + list(self.categories.values()) + list(self.company.values())
        return frozenset(re.findall(r"[a-z]{2,}", " ".join(map(str, names)).lower())) | {"xps", "eps", "penoplex", "pvc", "tpo"}

    def grievance(self, text: str) -> bool:
        """"В прошлый раз привезли не то, а никто не извинился": the customer is upset, but the request goes on."""
        return any(p.search(text) for p in self.grievance_patterns)

    def says_unknown(self, text: str) -> bool:
        """The customer answers that he does not know ("не знаю", "без понятия")."""
        return any(p.search(text) for p in self.unknown_patterns)

    def confirmation(self, text: str) -> bool | None:
        """True only for a plain "yes": "Да, но нужно 200 м2" and "Да, а когда привезёте?" are not one."""
        low = re.sub("[\U0001F3FB-\U0001F3FF\uFE0F]", "", text.lower().replace("ё", "е"))
        if re.match(r"\s*нет[\s,.!]+(?:спасибо[\s,.!]+)?вс[её]\s+(?:верно|правильно|хорошо|так)\W*$", text.lower()):
            return True  # "Нет, всё верно" answers "что-то изменить?"
        if any(p.search(text) for p in self.no_patterns) or re.match(r"\s*да\s+нет\b", low):
            return False
        words = re.findall(r"[a-zа-яәғқңөұүһі]+", low)
        agreed = (any(p.search(text) for p in self.yes_patterns) or bool(re.fullmatch(r"[\s+👍👌✅🤝🙏!.]+", low))
                  or (bool(words) and all(w in _AGREE_WORDS for w in words)))
        if not agreed or "?" in low or re.search(r"\d", low):
            return None
        rest = re.findall(r"[a-zа-яәғқңөұүһі]+", _NOTHING_ELSE_RE.sub(" ", low))
        if {"жду", "ждем", "ждать", "до"} & set(rest):
            rest = [w for w in rest if w not in ("сегодня", "завтра")]  # "жду завтра" is about the call, not the goods
        return True if all(w in _AGREE_WORDS | _POLITE_WORDS for w in rest) else None

    def name_in_answer(self, text: str) -> str:
        """The name in the answer to "Как к вам обращаться?": "асхат", "Меня зовут Асхат, ТОО Ромашка", "менің атым Әсел"."""
        if textutil.looks_like_question(text) or self.says_unknown(text) or self.handoff_reason(text):
            return ""
        part = re.sub(r"(?i)^\s*(?:(?:здравствуйте|привет|сәлем\w*|добрый\s+день|да)[\s,!.]+)?(?:(?:можно|просто|обращайтесь|ко\s+мне|меня\s+зовут|зовут"
                      r"|мо[её]\s+имя|имя|это|я|менің\s+атым|атым|есімім|мен)(?![\w])[\s:—-]*)*", "", text)
        part = re.split(r"(?i)[,.;!\n(\d«\"]|\s+[-—]\s+|\b(?:тоо|ип|ао|ооо|жшс|компани\w*|из|от|деп)\b", part)[0]
        words = re.findall(r"[^\W\d_]+(?:-[^\W\d_]+)?", part)
        low = {w.lower().replace("ё", "е") for w in words}
        if (not 1 <= len(words) <= 3 or low & (_AGREE_WORDS | _POLITE_WORDS | _DENY_WORDS | _OBJECTION_WORDS | _NOT_A_PERSON)
                or (len(words) > 1 and any(w[0].islower() for w in words))  # "скиньте прайс"; "иван петров" is left to the model
                or any(len(w) < 2 for w in words) or self.category_hits(part) or self.is_greeting(part)):
            return ""
        return " ".join(w[:1].upper() + (w[1:].lower() if w.isupper() and len(w) > 2 else w[1:]) for w in words)

    def leans_yes(self, text: str) -> bool:
        """"Да, пусть позвонит Марат": begins with yes and names nothing that the rules know as data or as an
        objection. It confirms the request if the model finds nothing new in it either."""
        words = re.findall(r"[a-zа-яәғқңөұүһі]+", text.lower().replace("ё", "е"))
        return (any(p.search(text) for p in self.yes_patterns) and "?" not in text and not re.search(r"\d", text)
                and not re.search(r"неправильн|неверн|поправ|исправ|помен|измен|друг|пересмотр|уточн|дұрыс\s+емес", " ".join(words))
                and not self.city_in(text) and not self.category_hits(text)
                and not any(w in _OBJECTION_WORDS or w in NUMBER_WORDS for w in words)
                and not self.mentions("fulfilment", text) and not self.mentions("urgency", text))

    def only_agrees(self, text: str) -> bool:
        """Nothing but agreement or thanks: "Ок, спасибо", not "Ок, жду звонка после обеда"."""
        words = re.findall(r"[a-zа-яәғқңөұүһі]+", text.lower().replace("ё", "е"))
        return self.is_thanks(text) or (bool(words) and self.confirmation(text) is not False and "?" not in text
                                        and not re.search(r"\d", text) and all(w in _AGREE_WORDS | _POLITE_WORDS for w in words))

    def only_denies(self, text: str) -> bool:
        words = re.findall(r"[a-zа-яәғқңөұүһі]+", text.lower().replace("ё", "е"))
        if words and all(w in _FIX_WORDS for w in words):
            return True  # the button "Исправить"
        return self.confirmation(text) is False and all(w in _DENY_WORDS for w in words) and not re.search(r"\d", text)

    def grounded(self, name: str, value: str, customer_text: str) -> bool:
        """True if the customer's own words support this field value (see `grounding` in the YAML)."""
        text = customer_text.lower().replace("ё", "е")
        if name in ("quantity", "budget"):
            text = textutil.join_thousands(re.sub(r"\bм[23]\b", "м", text))  # 2 of "м2" is not an amount
            nums = re.findall(r"\d+", textutil.join_thousands(re.sub(r"\bм[23]\b", "м", value.lower())))
            if nums:
                said = set(re.findall(r"\d+", text))
                said |= {d for w, d in NUMBER_WORDS.items() if re.search(rf"(?<!\w){w}(?!\w)", text)}
                return any(n in said for n in nums)
            return any(w in text for w in value.lower().split() if len(w) >= 3)
        if name == "city":
            words = [w for w in re.findall(r"[\w-]+", value.lower().replace("ё", "е")) if len(w) >= 4]
            if any(w[:4] in text or _plain(w[:4]) in _plain(text) for w in words):  # "Қаскелеңге" is Каскелен
                return True
            if re.fullmatch(r"\w{2,3}", value.strip()) and re.search(rf"(?<!\w){re.escape(value.strip().lower())}(?!\w)", text):
                return True  # "Шу", "Аса": short, but written by the customer as a word
            aliases = self.cities.get(value) or CITY_ALIASES.get(value.lower(), [])
            return any(_has_cue(text, a) for a in aliases)
        cues = self.grounding.get(name, {}).get(value)
        if cues is None:
            return True  # no rule for this field or value
        return any(_has_cue(text, c) for c in cues)

    def cue_value(self, name: str, text: str) -> str:
        """The only value of an enum field whose cues are in this text, or "" if none or several match."""
        low = text.lower().replace("ё", "е")
        found = [value for value, cues in self.grounding.get(name, {}).items() if any(_has_cue(low, c) for c in cues)]
        return found[0] if len(found) == 1 else ""

    def mentions(self, name: str, text: str) -> bool:
        """True if any cue of the field is in the text, also when several values match."""
        low = text.lower().replace("ё", "е")
        return any(_has_cue(low, c) for cues in self.grounding.get(name, {}).values() for c in cues)

    def category_in(self, text: str, only: str | None = None) -> str:
        """The only category whose keywords (category_keywords) are in the text, or "".
        With only=<key>, that category if its keywords are in the text, or ""."""
        if not self.category_keywords:
            return ""
        low = text.lower().replace("ё", "е")
        cats = {only: self.category_keywords.get(only, [])} if only is not None else self.category_keywords
        found = [c for c, pats in cats.items() if any(re.search(p, low, re.IGNORECASE) for p in pats)]
        return found[0] if len(found) == 1 else ""

    def category_hits(self, text: str) -> dict[str, int]:
        """How many keyword patterns of each category are in the text (categories without hits left out)."""
        low = text.lower().replace("ё", "е")
        hits = {c: sum(1 for p in pats if re.search(p, low, re.IGNORECASE)) for c, pats in self.category_keywords.items()}
        return {c: n for c, n in hits.items() if n}

    def ack(self, language: str, turn: int) -> str:
        """A short acknowledgement ("Принял.", "Записал."), a different one on each turn."""
        items = self.acks.get(language) or self.acks.get("ru") or []
        return items[turn % len(items)] if items else ""

    def quick_answer(self, text: str, language: str, question: bool = True, advice: bool = True) -> str:
        """The fixed answer to a common question in the text, or "" (one answer per message).

        With question=False only the answers marked `always` are used ("не знаю, что у вас есть" is a
        request for the range even without a question mark). advice=False: the product is chosen already and the
        customer only gives data, so nothing is explained ("40 рулонов ЭКП и 40 ЭПП" asks for no comparison)."""
        for patterns, texts, when in self.quick_answers:
            if (question or when == "any" or (when == "always" and advice)) and any(p.search(text) for p in patterns):
                return texts.get(language) or texts.get("ru", "")
        return ""

    def fact_answer(self, text: str, language: str) -> str:
        """What the manufacturer says about exactly this question, or "". A return or a complaint is for the manager."""
        if _RETURN_RE.search(text):
            return ""
        for patterns, texts in self.facts:
            if any(p.search(text) for p in patterns):
                return texts.get(language) or texts.get("ru", "")
        return ""

    def always_answer(self, text: str) -> bool:
        """True if one of the answers marked `always` fits the text."""
        return any(when == "always" and any(p.search(text) for p in patterns) for patterns, _, when in self.quick_answers)

    def is_thanks(self, text: str) -> bool:
        """True if the message only thanks ("Спасибо!", "Рахмет", "спс")."""
        words = re.findall(r"[a-zа-яёәғқңөұүһі]+", text.lower().replace("ё", "е"))
        return bool(words) and len(words) <= 4 and any(w in _THANKS_WORDS for w in words) and all(
            w in _THANKS_WORDS or w in _THANKS_FILLERS for w in words)

    def is_greeting(self, text: str) -> bool:
        """True if the message is only a greeting ("Привет", "Привте", "Сәлеметсіз бе", "Добрый день!")."""
        words = re.findall(r"[a-zа-яёәғқңөұүһі]+", text.lower().replace("ё", "е"))
        if not words or len(words) > 4:
            return False
        return all(w in _GREETING_FILLERS or any(_close(w, g) for g in _GREETING_WORDS) for w in words)

    def price_answer(self, text: str, language: str, named_only: bool = False) -> str:
        """Prices from the client's price list for the products named in a price question, or "".

        "Сколько стоит пеноплекс 50?" -> the line for Пеноплекс 50 мм. A number in the message that is
        the size of some matched items keeps only those items. Only lines of the price list are used,
        nothing is calculated."""
        pl = self.price_list
        asks_price = any(p.search(text) for p in pl.ask)
        if not pl.items or not (named_only or asks_price or any(p.search(text) for p in pl.avail)):
            return ""
        low = text.lower().replace("ё", "е")
        # A brand or a model named by the customer ("ПВХ Logicroof") wins over the words of its group ("ПВХ").
        found = ([it for it in pl.items if any(p.search(low) for p in it.own)]
                 or [it for it in pl.items if any(p.search(low) for p in it.patterns)])
        if not found:
            # "Сколько стоит плёнка?": the lines of the category the message is about.
            hits = self.category_hits(low)
            if hits:
                best = max(hits.values())
                cats = {c for c, n in hits.items() if n == best}
                found = [it for it in pl.items if it.category in cats]
        if not found:
            return ""
        # Sizes: numbers that are not an amount ("30 пачек" is not 30 мм).
        sizes_text = re.sub(rf"(?<![\d.,])\d+(?:[.,]\d+)?\s*{UNIT_RE}", " ", textutil.without_dates(low))
        numbers = {n.replace(".", ",") for n in re.findall(r"(?<![\d.,])(\d{1,3}(?:[.,]\d)?)(?![\d.,]*\d)", sizes_text)}
        if len(found) > 1:
            # "Воронка кровельная обогреваемая": the lines whose names fit the customer's words best.
            said = {w[:5] for w in re.findall(r"[a-zа-яёәғқңөұүһі]{3,}", low)}

            def fit(it: PriceItem) -> int:
                words = {w[:5] for w in re.findall(r"[a-zа-яёәғқңөұүһі]{3,}", it.name.lower().replace("ё", "е"))}
                return len(words & said) - len(words - said)

            best_fit = max(fit(it) for it in found)
            if any(fit(it) < best_fit for it in found) and best_fit > 0:
                found = [it for it in found if fit(it) == best_fit]
        # "Биполь ЭКП" with only "Биполь ЭПП" in the list: another grade is not offered as if it were the same one.
        mark = next((m for m in pl.marks if re.search(rf"(?<!\w){re.escape(m)}(?!\w)", low)), "")
        if mark and (exact := [it for it in found if mark in it.name.lower()]):
            found, mark = exact, ""
        asked_mm = [n.replace(".", ",") for n in re.findall(r"(\d+(?:[.,]\d)?)\s*(?:мм|mm|миллиметр)", low)]
        # "Минплита 100 мм" is a thickness; the number of a stone wool line ("плотность 100") is its density.
        by_density = [it for it in found if "плотност" in it.name.lower()]
        sized = [it for it in found if it.size and it.size in numbers
                 and not (it in by_density and it.size in asked_mm)]
        kk = language == "kk"
        lines: list[str] = []
        missing_size = ""
        if named_only:
            # "Нужен пеноплекс 50 мм": a position named with its size gets its price line, as a
            # salesperson would say it; a bare category ("пеноплекс") does not.
            if not sized or len(sized) > 2:
                return ""
            asks_price = True
        if sized:
            found = sized
        elif asked_mm and any(it.size and it not in by_density for it in found):
            # "Пеноплекс 40 мм": not in the price list. The sizes that are there, and the manager for the rest.
            missing_size = asked_mm[0]
        for it in found[:pl.max_lines]:
            if it.price is None:
                cost = "бағасын менеджер сұраныс бойынша айтады" if kk else "цену менеджер сообщит по запросу"
            else:
                cost = f"{it.price:,}".replace(",", " ") + f" ₸/{it.unit}"
            pack = f" ({it.pack})" if it.pack else ""
            lines.append(f"— {it.name}{pack}: {cost}")
        rest = len(found) - len(lines)
        if rest > 0:
            lines.append(f"…және прайста тағы {rest} позиция бар" if kk else f"…и ещё {rest} поз. в прайсе")
        head = "Прайс бойынша (бағалар ҚҚС-пен):" if kk else "По прайсу (цены с НДС):"
        note = pl.notes.get(language) or pl.notes.get("ru", "")
        if not asks_price:
            # "Техноэласт есть?": the price list is not the stock, so the manager confirms it.
            note = pl.notes.get(f"avail_{language}") or pl.notes.get("avail_ru") or note
        if asked_mm and by_density and not sized:
            note = f"{'Плитаның қалыңдығын менеджер растайды.' if kk else 'Толщину плиты подтвердит менеджер.'} {note}".strip()
        if missing_size:
            head = (f"{missing_size} мм өлшемі прайста жоқ. Прайста мыналар бар (бағалар ҚҚС-пен):" if kk
                    else f"Размера {missing_size} мм в прайсе нет. По прайсу есть (цены с НДС):")
            note = ("Басқа өлшем керек болса, менеджер жеткізу мүмкіндігін нақтылайды." if kk
                    else "Если нужен именно такой размер, менеджер уточнит возможность поставки.")
        elif mark:
            head = (f"«{mark.upper()}» маркасы прайста жоқ. Прайста мыналар бар (бағалар ҚҚС-пен):" if kk
                    else f"Марки «{mark.upper()}» в прайсе нет. По прайсу есть (цены с НДС):")
            note = ("Дәл осы марка керек болса, менеджер жеткізу мүмкіндігін нақтылайды." if kk
                    else "Если нужна именно эта марка, менеджер уточнит возможность поставки.")
        if pl.per_unit and asks_price and len(found) == 1 and _PER_UNIT_RE.search(low):
            lines += per_unit_prices(found[0], kk)
        return "\n".join([head, *lines] + ([note] if note else []))

    def packs_answer(self, text: str, product: str, language: str) -> str:
        """The number of packs for the area in the question; product: what the dialogue is about ("Пеноплекс 50 мм")."""
        if not self.price_list.per_unit or not _HOW_MANY_RE.search(text) or not _AREA_RE.search(text):
            return ""
        lines = [ln for ln in self.price_answer(f"{product} {_AREA_RE.sub(' ', text)}", language, named_only=True).splitlines() if ln.startswith("— ")]
        items = [it for it in self.price_list.items if len(lines) == 1 and lines[0].startswith((f"— {it.name} (", f"— {it.name}:"))]
        return packs_for_area(items[0], text, language == "kk") if len(items) == 1 else ""

    def fix_typos(self, text: str) -> str:
        """The text with misspelt or cut-short product words replaced by the known words.

        "Скока стоит пенаплекс 50", "нужна мембр на крышу" -> "пеноплекс", "мембрана". Used only to
        match the rules; the lead card keeps the customer's own words."""
        if not self.typo_vocab:
            return text
        known = set(self.typo_vocab)

        def repl(m: re.Match[str]) -> str:
            word = m.group(0)
            low = word.lower().replace("ё", "е")
            if len(low) < 4 or low in known or low.startswith(_NOT_TYPOS):
                return word
            return _nearest_word(low, self.typo_vocab) or word

        return re.sub(r"[a-zA-Zа-яА-ЯёЁәғқңөұүһіӘҒҚҢӨҰҮҺІ]+", repl, text)

    def off_list_answer(self, text: str, language: str) -> str:
        """Facts about a product that is not in the price list (first matching entry), or ""."""
        for patterns, texts in self.off_list_info:
            if any(p.search(text) for p in patterns):
                return texts.get(language) or texts.get("ru", "")
        return ""

    def is_to_order(self, text: str) -> bool:
        """True if the message names a product outside the price list that the company may supply."""
        return any(p.search(text) for p in self.to_order)

    def off_list(self, text: str) -> bool:
        """True if the message names a product that is not in the price list (strict mode only).

        "Нужны трубки Rokaflex", "минвата Rockwool": the manager decides, the agent does not answer
        about products it does not sell."""
        pl = self.price_list
        text = re.sub(r"(?i)[^.,;!?]*\bне\s+(?:нужн|надо)\w*[^.,;!?]*", " ", text)  # "Трубки не нужны"
        text = _ONLY_MENTIONED_RE.sub(" ", text)
        return pl.strict and any(p.search(text) for p in pl.off_list)

    def product_in_question(self, text: str) -> str:
        """The product as the customer wrote it in a price question, or "".

        "Сколько стоит воронка кровельная обогреваемая?" -> "воронка кровельная обогреваемая". Only the
        customer's words: the price words, greetings and punctuation are removed."""
        rest = text
        for p in self.price_list.ask + self.price_list.avail:
            rest = p.sub(" ", rest)
        rest = re.sub(r"(?i)\b(здравствуйте|добрый\s+день|добрый\s+вечер|привет|сәлеметсіз\s+бе|подскажите|"
                      r"пожалуйста|у\s+вас|а|и|на|за|какая|какой|скажите|сколько|стоит|будет|есть|ли)\b", " ", rest)
        rest = re.sub(r"[?!.,:;]+", " ", rest)
        words = [w for w in rest.split() if not re.match(r"(?i)(баға|бағас|қанша|тұра|құн|неше|сы$|ма$)", w)]
        rest = " ".join(words)
        if not 1 <= len(words) <= 6 or not self.category_hits(rest):
            return ""
        return rest

    def asks_price(self, text: str) -> bool:
        """True if the message asks for a price ("сколько стоит", "бағасы")."""
        return any(p.search(text) for p in self.price_list.ask)

    def asks_if_bot(self, text: str) -> bool:
        return any(p.search(text) for p in self.bot_question)

    def city_in(self, text: str) -> str:
        """The only known city named in the text, or ""."""
        low = text.lower().replace("ё", "е")
        found = [city for city, aliases in self.cities.items() if any(_has_cue(low, a) or _has_cue(_plain(low), _plain(a)) for a in aliases)]
        if not found and (latin := textutil.latin_city(low)) in self.cities:
            return latin
        return found[0] if len(found) == 1 else ""

    def city_answer(self, text: str) -> str:
        """The city in the answer to "В какой город?": there "Абай" is a town, not a name."""
        words = set(re.findall(r"[^\W\d_]+", text.lower().replace("ё", "е")))
        return self.city_in(text) or next((c for c in self.cities if c.lower().replace("ё", "е") in words), "")

    def quantity_in(self, text: str, asked: bool = False) -> str:
        """An amount with a unit written by the customer ("40 мешков", "2 куба", "5 дана"), or "".

        asked=True: it answers our question, so squares count too ("дом 60 квадратов" alone is not an order)."""
        low = textutil.join_thousands(textutil.words_to_digits(text.lower().replace("ё", "е"), NUMBER_WORDS))
        if asked:
            low = re.sub(r"(?<=\d)\s*квадрат\w*", " м2", low)
        later = re.search(r"(?:точнее|вернее|дәлірек)\W+(\d+(?:[.,]\d+)?)(?!\s*(?:мм|см|\d))", low)
        found = [m.groups() for m in QTY_RE.finditer(low) if not re.search(r"\d\s*на\s*$", low[:m.start()])]
        if not found and (turned := re.findall(rf"(?<!\w){UNIT_RE}\s+(?:где-?\s?то\s+|примерно\s+|около\s+)?(\d+)(?!\d|\s*(?:мм|см|{UNIT_RE}))", low)) and len(turned) == 1:
            found = [(turned[0][-2] if turned[0][-1] == "" else turned[0][1], turned[0][0])]  # "листов 70", "пачек сорок"
        if len(found) != 1:
            return ""  # none, or several amounts: leave it to the model and the manager
        number, unit = found[0]
        if later and later.start() > low.find(number):
            number = later.group(1)  # "сорок рулонов... точнее сорок два"
        if number == "1" and any(p.search(text) for p in self.price_list.ask):
            return ""  # "Бір метрі қанша тұрады?" asks for the price of a metre
        return f"{number.replace(',', '.')} {unit}"

    def question(self, name: str, language: str = "ru") -> str:
        if language == "kk" and self.fallback_questions_kk.get(name):
            return self.fallback_questions_kk[name]
        return self.fallback_questions.get(name, "")

    def asks_about(self, text: str, name: str) -> bool:
        """True if the text mentions the topic of the field (no topic words configured = True)."""
        words = self.question_topics.get(name)
        if not words:
            return True
        low = text.lower().replace("ё", "е")
        return any(w in low for w in words)

    def names_topic(self, text: str, name: str, directly: bool = False) -> bool:
        """Like asks_about, but by the field's own words: "какой" alone does not say what is asked.
        directly: the word stands right after a question word ("в какой город доставить?" asks for the city)."""
        low = text.lower().replace("ё", "е")
        before = r"(?:как\w+|қай\w*|қандай)\s+" if directly else ""
        return any(re.search(before + re.escape(w), low) for w in self.question_topics.get(name) or []
                   if w.strip() not in _ANY_QUESTION)

    def msg(self, key: str, language: str | None = None) -> str:
        """A fixed message; in Kazakh when the profile has "<key>_kk" and the dialogue is in Kazakh."""
        if language and language != "ru" and self.messages.get(f"{key}_{language}"):
            return self.messages[f"{key}_{language}"]
        return self.messages.get(key, "")


_NOTHING_ELSE_RE = re.compile(r"\b(?:больше\s+)?ничего\s+(?:больше\s+)?(?:менять\s+)?не\s+(?:нужно|надо|меня\w+)\b|\bпока\s+все\b")
_NOT_A_PERSON = {"доставка", "доставку", "доставкой", "самовывоз", "самовывозом", "адрес", "счет", "договор", "скидка", "скидку",
                 "количество", "объем", "цена", "срок", "город", "ладно", "ну", "ой", "опечатка", "наличными", "наличка", "каспи",
                 "kaspi", "завтра", "послезавтра", "сегодня", "срочно", "жеткізу", "ертең", "бүгін", "мекенжай", "квадратов", "листов",
                 "рулонов", "пачек", "штук", "менеджер", "клиент", "бот", "вы", "ты", "важно", "неважно", "имени", "имя", "секрет",
                 "никак", "зачем", "любое", "как", "угодно", "маңызды", "номер", "телефон", "заказ", "без", "разницы", "равно", "аноним",
                 "прайс", "скажу", "напишу", "звоните", "пишите", "вместо", "того", "точнее", "извините", "ошибка", "мой", "моя",
                 "новый", "другой", "этот", "сюда", "ватсап", "whatsapp", "телеграм"}
_ANY_QUESTION = {"что", "какой", "какая", "какое", "какие", "қандай", "қайсы"}
# "Подтверждаю", "Хорошо, спасибо, жду": an answer made only of these words confirms the lead.
_AGREE_WORDS = {"да", "теперь", "барлығы", "солай", "осылай", "соны", "сол", "договорились", "ренжиме", "ренжімеңіз", "верна", "верны", "верное", "записали", "записал", "записано", "бари", "дурыс", "дурус", "иа", "ие", "ага", "угу", "верно", "правильно", "все", "всё", "так", "ок", "окей", "ok", "yes", "подтверждаю", "хорошо",
                "конечно", "давайте", "отлично", "супер", "спасибо", "благодарю", "жду", "ждем", "пожалуйста", "точно", "именно",
                "согласен", "согласна", "норм", "нормально", "оформляйте", "отправляйте", "передавайте", "устраивает", "подходит",
                "заявку", "менеджеру", "иә", "ия", "дұрыс", "бәрі", "болады", "рахмет", "жарайды", "мақұл", "жақсы", "растаймын", "күтемін", "и", "можно", "отправляй", "отправьте", "отправить", "отправлять", "отправляем", "передайте", "передавай",
                "передать", "оформляй", "оформить", "оформляем", "заказ", "заказа", "пусть", "заявка", "данные", "корректно"}
_POLITE_WORDS = {"понял", "поняла", "понятно", "ясно", "большое", "огромное", "вам", "буду", "будем", "ждать", "звонка", "хорошего",
                 "дня", "вечера", "до", "свидания", "связи", "принято", "супер", "класс", "сау", "болыңыз"}
_OBJECTION_WORDS = {"забудьте", "забудь", "отбой", "уточнить", "уточню", "ошибка", "ошибся", "ошиблась", "подумаю", "подумаем", "подумать", "дорого", "дороговато", "позже", "потом", "пока", "и", "тоже", "нет", "отмените", "отмена", "отменить", "передумал", "передумала", "подождите", "стоп", "но", "только", "лучше", "вместо", "кроме", "исправьте", "измените", "поменяйте", "замените", "не", "еще", "также",
                    "плюс", "добавьте", "уберите", "другой", "другая", "другое", "бірақ", "тек", "емес", "тағы", "қосыңыз", "өзгертіңіз"}

_FIX_WORDS = {"исправить", "исправьте", "изменить", "поменять", "түзету", "өзгерту"}
_DENY_WORDS = {"нет", "не", "так", "да", "верно", "неверно", "неправильно", "правильно", "исправить", "исправьте", "жоқ", "no", "дұрыс",
               "емес", "все"}

# "жаксы", "дурыс": the same words typed without Kazakh letters.
for _words in (_AGREE_WORDS, _POLITE_WORDS, _OBJECTION_WORDS, _FIX_WORDS, _DENY_WORDS):
    _words |= {_plain(w) for w in _words} | {w.replace("і", "ы").translate(_PLAIN) for w in _words}

_GREETING_WORDS = ("привет", "приветствую", "здравствуйте", "здравствуй", "здрасте", "добрый", "доброе", "салем",
                   "сәлем", "сәлеметсіз", "салеметсиз", "ассалаумағалейкум", "ассаламуалейкум", "салам", "hello", "hi",
                   "хай", "қайырлы", "алло", "ау", "алейкум", "уалейкум", "валейкум", "ассалам", "ассаламу", "ассалом", "уағалейкум", "ағалейкум", "здарова",
                   "здорово", "доброго")
_GREETING_FILLERS = {"день", "вечер", "утро", "бе", "ба", "всем", "таң", "кеш", "күн", "күніңіз", "кешіңіз", "ребята", "и", "вам", "времени", "суток", "уа", "дня", "утра", "вечера", "уважаемые", "друзья"}


_THANKS_WORDS = {"спасибо", "спс", "благодарю", "рахмет", "рақмет", "thanks", "thank", "спасиб", "пасиба", "сұрағаныңызға"}
_THANKS_FILLERS = {"большое", "огромное", "вам", "you", "көп", "үлкен", "ок", "ok", "хорошо", "понятно", "ясно"}


# Ordinary words that are one letter away from a product word: "труба", "крышка", "примерно".
_NOT_TYPOS = ("него", "монтаж", "прочн", "труба", "трубы", "трубе", "трубу", "трубой", "крышк", "тепло", "плотно", "примерно", "крыш", "фасовк", "плит", "пленум")


def _typo_vocab(data: dict[str, Any]) -> list[str]:
    """Words for fix_typos: the profile's typo_words and the words of the price-list item names."""
    words = {str(w).lower().replace("ё", "е") for w in data.get("typo_words") or []}
    for group in (data.get("price_list") or {}).get("groups") or []:
        for item in group.get("items") or []:
            words |= set(re.findall(r"[a-zа-яәғқңөұүһі]{5,}", str(item.get("name", "")).lower().replace("ё", "е")))
    return sorted(words)


def _edit_distance(a: str, b: str) -> int:
    """Damerau-Levenshtein distance (optimal string alignment)."""
    prev2: list[int] = []
    prev = list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        cur = [i] + [0] * len(b)
        for j in range(1, len(b) + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost)
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                cur[j] = min(cur[j], prev2[j - 2] + 1)
        prev2, prev = prev, cur
    return prev[len(b)]


def _nearest_word(word: str, vocab: list[str]) -> str:
    """The known word this one most likely means, or "".

    A cut-short word ("пенопл", "мембр") is the start of known words of one stem; a misspelt word
    ("пенаплекс", "техноэлст") is one typo away (two for long words) and starts with the same letter."""
    starts = [v for v in vocab if v.startswith(word) and len(v) > len(word)]
    if starts and len({v[:len(word) + 2] for v in starts}) == 1:
        return min(starts, key=len)
    if len(word) < 5:
        return ""
    limit = 1 if len(word) <= 7 else 2
    scored = [(d, v) for v in vocab if v[0] == word[0] and abs(len(v) - len(word)) <= limit
              and (d := _edit_distance(word, v)) <= limit]
    if not scored:
        return ""
    best = min(d for d, _ in scored)
    found = {v for d, v in scored if d == best}
    return found.pop() if len(found) == 1 else ""


def _close(word: str, target: str) -> bool:
    """Equal, or one typo away for words of five letters or more ("привте", "здраствуйте")."""
    if word == target:
        return True
    if min(len(word), len(target)) < 5 or abs(len(word) - len(target)) > 1:
        return False
    # Damerau-Levenshtein distance <= 1
    if len(word) == len(target):
        diff = [i for i in range(len(word)) if word[i] != target[i]]
        return len(diff) == 1 or (len(diff) == 2 and diff[1] == diff[0] + 1
                                  and word[diff[0]] == target[diff[1]] and word[diff[1]] == target[diff[0]])
    short, long_ = (word, target) if len(word) < len(target) else (target, word)
    return any(long_[:i] + long_[i + 1:] == short for i in range(len(long_)))


_PER_UNIT_RE = re.compile(r"(?i)лист|плит|штук|\bшт\b|пач|упаков|рулон|квадрат|кв\.?\s?м|м2|м²|пара[қғ]|дана|қапта|орам|шаршы")


def per_unit_prices(item: PriceItem, kk: bool = False) -> list[str]:
    """"10 плит, 0,3 м³, 6 м²" at 40 000 ₸/м³ -> the price of a sheet, a pack and a square metre. Nothing is
    assumed: without the numbers in the price list there is no line."""
    def number(pattern: str) -> float:
        m = re.search(pattern, item.pack)
        return float(m.group(1).replace(",", ".")) if m else 0.0

    sheets, volume, area = number(r"(\d+)\s*плит"), number(r"(\d+(?:[.,]\d+)?)\s*м³"), number(r"(\d+(?:[.,]\d+)?)\s*м²")
    if item.price is None or item.unit not in ("м³", "м²") or not (volume if item.unit == "м³" else area):
        return []
    pack = item.price * (volume if item.unit == "м³" else area)
    pack_name = ("орам" if kk else "рулон") if "рулон" in item.pack else ("қаптама" if kk else "упаковка")
    parts = [("бір тақта" if kk else "плита", pack / sheets if sheets else 0), (pack_name, pack),
             ("1 м²", pack / area if area and item.unit == "м³" else 0)]
    said = ", ".join(f"{name} ≈ {round(cost):,} ₸".replace(",", " ") for name, cost in parts if cost)
    return [f"Осы баға бойынша: {said}." if kk else f"По этой цене: {said}."]


_HOW_MANY_RE = re.compile(r"(?i)(?:сколько|скока|қанша|неше)\s+(?:\w+\s+){0,2}?(?:пач|упаков|лист|плит|рулон|қапта|пара[қғ]|орам|тақта)")
_AREA_RE = re.compile(r"(?i)(?<![\d.,])(\d+(?:[.,]\d+)?)\s*(?:м2|м²|кв\.?\s?м|квадрат|шаршы)")


def packs_for_area(item: PriceItem, text: str, kk: bool = False) -> str:
    """"Сколько упаковок на 75 квадратов?": counted from the area of a pack in the price list, rounded up."""
    asked, per_pack = _AREA_RE.search(text), re.search(r"(\d+(?:[.,]\d+)?)\s*м²", item.pack)
    if not (_HOW_MANY_RE.search(text) and asked and per_pack):
        return ""
    area, one = float(asked.group(1).replace(",", ".")), float(per_pack.group(1).replace(",", "."))
    packs = -int(-area // one)
    sheets = re.search(r"(\d+)\s*плит", item.pack)
    roll = "рулон" in item.pack
    if kk:
        tail = f" ({packs * int(sheets.group(1))} тақта)" if sheets else ""
        return (f"{item.name}: бір {'орамда' if roll else 'қаптамада'} {per_pack.group(1)} м², сондықтан {asked.group(1)} м² үшін {packs} "
                f"{'орам' if roll else 'қаптама'} шығады{tail}, кесуге арналған қорсыз. Нақты санын менеджер есептейді.")
    tail = f" ({packs * int(sheets.group(1))} плит)" if sheets else ""
    return (f"{item.name}: в {'рулоне' if roll else 'упаковке'} {per_pack.group(1)} м², на {asked.group(1)} м² выходит {'рулонов' if roll else 'упаковок'}: "
            f"{packs}{tail}, без запаса на подрезку. Точное количество посчитает менеджер.")


def _choices(value: Any) -> dict[str, list[str]]:
    """A list for both languages, or {ru: [...], kk: [...]}."""
    if isinstance(value, dict):
        return {str(lang): [str(x) for x in items or []] for lang, items in value.items()}
    return {"ru": [str(x) for x in value or []]}


def _price_list(cfg: dict[str, Any]) -> PriceList:
    """The price_list block: groups of items sharing patterns and a unit."""
    items = []
    for group in cfg.get("groups") or []:
        group_pats = [str(p) for p in group.get("match") or []]
        for it in group.get("items") or []:
            own = [str(p) for p in it.get("match") or []]
            price = it.get("price")
            items.append(PriceItem(
                name=str(it["name"]), unit=str(it.get("unit") or group.get("unit") or ""),
                price=int(price) if isinstance(price, (int, float)) else None,
                size=str(it.get("size") or "").replace(".", ","), pack=str(it.get("pack") or ""),
                patterns=[re.compile(kazakh_tolerant(p), re.IGNORECASE) for p in group_pats],
                own=[re.compile(kazakh_tolerant(p), re.IGNORECASE) for p in own], category=str(group.get("category") or "")))
    return PriceList(items=items, ask=[re.compile(kazakh_tolerant(p), re.IGNORECASE) for p in cfg.get("ask_patterns") or []],
                     avail=[re.compile(kazakh_tolerant(p), re.IGNORECASE) for p in cfg.get("availability_patterns") or []],
                     notes={str(k): str(v) for k, v in (cfg.get("note") or {}).items()},
                     max_lines=int(cfg.get("max_lines", 5)), strict=bool(cfg.get("strict", False)),
                     off_list=[re.compile(kazakh_tolerant(p), re.IGNORECASE) for p in cfg.get("off_list_patterns") or []],
                     per_unit=bool(cfg.get("per_unit", False)), marks=[str(m).lower() for m in cfg.get("marks") or []])


def _work_hours(cfg: dict[str, Any]) -> WorkHours:
    def hm(v: str, default: time) -> time:
        try:
            h, m = str(v).split(":")
            return time(int(h), int(m))
        except (ValueError, AttributeError):
            return default
    return WorkHours(days=frozenset(int(d) for d in cfg.get("work_days", [0, 1, 2, 3, 4])),
                     start=hm(cfg.get("work_start", "09:00"), time(9, 0)), end=hm(cfg.get("work_end", "18:00"), time(18, 0)),
                     tz=str(cfg.get("timezone", "Asia/Almaty")), defer_outside=bool(cfg.get("defer_outside_hours", False)),
                     hot_call_min=int(cfg.get("hot_call_minutes", 15)))
