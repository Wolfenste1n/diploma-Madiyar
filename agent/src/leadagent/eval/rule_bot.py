"""Baseline B1: a rule-based bot without a language model.

It uses keyword lists and regular expressions to fill the same lead card, the
same handoff patterns and classification rules from config/qualification.yaml,
and asks the fixed questions from `fallback_questions`. This is roughly what a
typical "chatbot builder" flow does, so it shows what the language model adds.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from leadagent.core import textutil
from leadagent.core.lead_schema import LEAD_FIELDS
from leadagent.core.rules import Rules

CATEGORY_WORDS: list[tuple[str, str]] = [
    (r"тепл\w*\s+пол|тёпл\w*\s+пол|коллектор|термоголов|расширительн|терморегулятор", "heating_other"),
    (r"радиатор|батаре", "radiators"),
    (r"котел|котёл|котл|электрокот|қазандық", "boilers"),
    (r"водонагрев|бойлер|нагревател", "water_heaters"),
    (r"труб|фитинг|ппр|уголк|уголок|тройник|муфт|кран\s+шаров|шаров\w+\s+кран|құбыр|полипропилен", "pipes_fittings"),
    (r"насос|сорғы", "pumps"),
    (r"смесител|араластырғыш", "mixers"),
    (r"унитаз|раковин|ванн|душ|инсталляц", "sanitary"),
]
INTENT_WORDS: list[tuple[str, str]] = [
    (r"\bкуп|\bзаказ|\bберу\b|\bнуж[енна]|\bхочу|\bищу|\bалам\b|\bалғым|\bкерек", "buy"),
    (r"сколько стоит|\bцен[аыу]|почем|почём|бағасы|қанша", "price"),
    (r"есть ли|\bесть\b.*\?|в наличии|бар ма", "availability"),
    (r"посоветуйте|какой лучше|подскажите какой|кеңес", "consultation"),
]
CITY_WORDS = [
    (r"астан|нур-султан", "Астана"), (r"алмат", "Алматы"), (r"косш|қосш", "Косшы"),
    (r"караганд|қарағанд", "Караганда"), (r"шымкент", "Шымкент"), (r"павлодар", "Павлодар"),
    (r"кокшет|көкшет", "Кокшетау"),
]
FULFIL_WORDS = [(r"доставк|достав|привез|жеткіз", "delivery"), (r"самовывоз|заберу|забрать|сам\w* забер|алып кет", "pickup")]
URGENCY_WORDS = [(r"сегодня|срочно|бүгін", "today"), (r"завтра|на этой неделе|на неделе|осы апта|ертең", "this_week"),
                 (r"через месяц|в течение месяца|планиру|потом|позже|ремонт", "planning")]
PROJECT_WORDS = [(r"квартир|пәтер", "apartment"), (r"\bдом\w*|коттедж|частн|\bүй\w*", "house"),
                 (r"офис|магазин|объект|компани|тоо\b|стройк", "commercial")]
QTY_RE = re.compile(r"(\d+)\s*(шт|штук|секц|метр|м2|м²|кв|м\b|дана|комплект|рулон|упаков|пачк|банк)", re.IGNORECASE)
SIZE_RE = re.compile(r"\d+(?:[.,]\d+)?\s*(?:на|[xх×*/])\s*\d+|\d+(?:[.,]\d+)?\s*мм|(?:диаметр\w*|толщин\w*)\s+\d+", re.IGNORECASE)
BUDGET_RE = re.compile(r"(?:бюджет|до)\s*(\d[\d\s]*(?:\s*(?:тыс|тысяч|мың))?)", re.IGNORECASE)
NAME_RE = re.compile(r"(?:меня зовут|я\s+—|атым)\s+([А-ЯЁӘҒҚҢӨҰҮҺІA-Z][\w-]+)", re.IGNORECASE)


def _first(patterns: list[tuple[str, str]], text: str) -> str:
    for pat, value in patterns:
        if re.search(pat, text, re.IGNORECASE):
            return value
    return ""


@dataclass
class RuleBotState:
    fields: dict[str, Any] = field(default_factory=lambda: {k: "" for k in LEAD_FIELDS})
    handoff: str | None = None
    done: bool = False
    texts: list[str] = field(default_factory=list)
    lang: str = "ru"


class RuleBot:
    def __init__(self, rules: Rules) -> None:
        self.rules = rules
        self.category_words: list[tuple[str, str]] = (
            [(pat, cat) for cat, pats in rules.category_keywords.items() for pat in pats]
            if rules.category_keywords else CATEGORY_WORDS)

    def start(self, name: str | None = None, phone: str | None = None) -> RuleBotState:
        st = RuleBotState()
        if name:
            st.fields["name"] = name
        if phone:
            st.fields["phone"] = textutil.normalize_phone(phone) or ""
        return st

    def turn(self, st: RuleBotState, text: str) -> str:
        if st.handoff or st.done:
            return ""
        st.texts.append(text)
        st.lang = textutil.detect_language_in_dialogue(text, st.lang if len(st.texts) > 1 else None)
        reason = self.rules.handoff_reason(text)
        if reason:
            st.handoff = reason
            return self.rules.msg("handoff", st.lang)
        f = st.fields
        if self.rules.missing_fields(f) == [] and self.rules.confirmation(text):
            st.done = True
            return self.rules.msg("done", st.lang)
        f["intent"] = _first(INTENT_WORDS, text) or f["intent"]
        # A profile may bring its own keywords (category_keywords); the built-in list is the plumbing one.
        cat = _first(self.category_words, text)
        if cat:
            f["product_category"] = f["product_category"] or cat
            if not f["product_details"]:
                f["product_details"] = textutil._PHONE_RE.sub(" ", text).strip()[:120]
        for key, table in (("city", CITY_WORDS), ("fulfilment", FULFIL_WORDS), ("urgency", URGENCY_WORDS),
                           ("project_type", PROJECT_WORDS)):
            value = _first(table, text)
            if value:
                f[key] = value
        city = self.rules.city_in(text)
        if city:
            f["city"] = city
        m = QTY_RE.search(text)
        if m and not f["quantity"]:
            f["quantity"] = f"{m.group(1)} {m.group(2)}"
        elif not f["quantity"]:
            f["quantity"] = self.rules.quantity_in(text)  # the same amounts the agent's code understands
        if f["product_details"] and not re.search(r"\d", f["product_details"]):
            size = SIZE_RE.findall(textutil.without_dates(text))
            if size:  # "изоляция на трубы" and then "22 на 13"
                f["product_details"] += ", " + ", ".join(size)
        m = BUDGET_RE.search(text)
        if m and "бюджет" in text.lower():
            f["budget"] = m.group(1).strip()
        m = NAME_RE.search(text)
        if m:
            f["name"] = m.group(1)
        phone = textutil.find_phone(text)
        if phone:
            f["phone"] = phone
        reply = ""
        if re.search(r"сколько стоит|цен|почем|почём|бағасы|скидк|стоимост", text, re.IGNORECASE):
            reply = self.rules.msg("price_unknown", st.lang) + " "
        nxt = self.rules.next_field_to_ask(f)
        if nxt is None:
            return reply + self.rules.msg("confirm_question", st.lang)
        return reply + self.rules.question(nxt, st.lang)

    def qualification(self, st: RuleBotState) -> str:
        return self.rules.classify(st.fields)
