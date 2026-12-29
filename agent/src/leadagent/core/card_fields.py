"""From the model's guess to the fields of the card: what the customer did not say is dropped, what he said is kept in his words."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from leadagent.core import spelling, textutil
from leadagent.core.lead_schema import (
    LEAD_FIELDS,
    ModelOutput,
)
from leadagent.core.phrases import (
    _ADVICE_RE,
    _ALSO_RE,
    _COMPANY_MARK_RE,
    _DETAIL_FILLER,
    _FIRST_CHOICE_RE,
    _GREETINGS,
    _NEED_WORDS_RE,
    _NEXT_WEEK_RE,
    _NO_NAME_RE,
    _NOT_A_NAME_RE,
    _NOT_NAMES,
    _ORIGIN_RE,
    _PAST_RE,
    _REFUSES_RE,
    _REMOVE_RE,
    _SIDES_RE,
    _SIZE_RE,
    _SIZE_WORD_RE,
    _SOON_RE,
    CUE_FIELDS,
    GAVE_UP,
    GROUNDED_FIELDS,
    _deadline_words,
    _first_word_of_sentence,
    _is_money,
    _without_lead_in,
)
from leadagent.core.rules import NUMBER_WORDS, UNIT_RE, Rules, amount_in, amounts_said
from leadagent.core.turn import EngineOptions, Said, TurnResult, _Turn

_BARE_NUMBER_RE = re.compile(r"(?i)\s*(?:(?:где-то|примерно|около|нужно|надо|шамамен|керек)\s+)*(\d+(?:[.,]\d+)?)(?:\s+(?:примерно|где-то|нужно|надо|керек))?[\s.!]*")
_MM_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*мм(?!\w)", re.IGNORECASE)


_COUNTED_RE = re.compile(rf"(?i)\s*{UNIT_RE}")
_COUNT_BEFORE_RE = re.compile(r"(?i)(?:лист|рулон|пач|упаков|штук|плит|мешк|парақ|қаптама|орам)\w*\s*[:—-]?\s*$")


def _only_counted(number: str, texts: list[str]) -> bool:
    """The customer wrote this number, and every time next to a unit of amount ("30 листов", "листов 30")."""
    found = False
    for text in texts:
        for said in {text, textutil.words_to_digits(text, NUMBER_WORDS), textutil.slang_sizes(text)}:
            for m in re.finditer(rf"(?<![\d.,]){re.escape(number)}(?![\d]|[.,]\d)", said):
                rest = said[m.end():]
                counted = _COUNTED_RE.match(rest) or (_COUNT_BEFORE_RE.search(said[:m.start()]) and not re.match(r"(?i)\s*(?:мм|mm|см|[xх×*])", rest))
                if not counted or re.search(r"(?i)\d\s*[xх×*]\s*$", said[:m.start()]):
                    return False
                found = True
    return found


def without_counts_as_sizes(details: str, texts: list[str], known: str = "") -> str:
    """"Пеноплекс 50 мм, Пеноплекс 30 мм" after "пеноплекс 50, 30 листов" -> "Пеноплекс 50 мм": the number of sheets is not a thickness.

    A size that is already in the card (`known`) stays."""
    kept = {m.group(1) for m in _MM_RE.finditer(known)}

    def without_bare(m: re.Match[str]) -> str:
        n = m.group(2)
        return m.group(1) if n not in re.findall(r"\d+(?:[.,]\d+)?", known) and _only_counted(n, texts) else m.group(0)

    # "пеноплекс 50 и 30": the same mistake without the unit.
    out = re.sub(r"(?i)(\d+(?:[.,]\d+)?(?:\s*мм)?)(?:\s*,)?\s+(?:(?:и|және)\s+)?(\d+)(?![\d.,]*\d|\s*[^\W\d_]|\s*[xх×*/])", without_bare, details)
    wrong = [n for n in dict.fromkeys(m.group(1) for m in _MM_RE.finditer(out)) if n not in kept and _only_counted(n, texts)]
    if not wrong:
        return out
    for n in wrong:
        size = rf"(?<![\d.,]){re.escape(n)}\s*мм(?!\w)"
        out = re.sub(rf"(?i)(\d)\s*(?:и|және|/)\s*{size}", r"\1 мм", out)  # "50 и 30 мм": the unit belongs to both
        out = re.sub(rf"(?i)(?:(?<!\w)(?:и|және)\s+)?{size}", " ", out)
    parts: list[str] = []
    for part in (" ".join(p.split()) for p in re.split(r"\s*[,;]\s+", out)):
        words = set(part.lower().split())
        if words and not any(words <= set(p.lower().split()) for p in parts):  # the name of the product left without its size
            parts.append(part)
    return ", ".join(parts).strip(" ,.;")


class CardFields:
    """Part of the engine that works only with the rules of the client and the texts of the customer."""

    rules: Rules
    options: EngineOptions

    def _read_fields(self, fields: dict[str, Any], out: ModelOutput, m: Said, res: TurnResult) -> tuple[dict[str, Any], dict[str, Any], list[str]]:
        """The fields after this message, the fields before it, and the names of the values that were dropped.

        The model proposes, then every kind of field is checked against the words of the customer, one method for each kind."""
        if fields.get("same_as"):
            m.texts.insert(0, str(fields["same_as"]))  # his own words from the last request count as said here
        if self.options.use_state_machine:
            # "пенаплекс 50": the corrected word counts as the customer's own ("Пеноплекс 50 мм" in the card).
            m.texts += [f for f in (self.rules.fix_typos(x) for x in m.texts) if f not in m.texts]
            if self._slang_context(" ".join(m.texts), fields):
                m.texts += [f for f in (textutil.slang_sizes(x) for x in m.texts) if f not in m.texts]
        before = dict(fields)
        fields, dropped = self._merge(fields, out, m.texts)
        if self.options.use_state_machine and (self.rules.is_greeting(m.text) or self.rules.is_thanks(m.text)):
            fields, dropped = dict(before), []  # "Привет" says nothing about the order, whatever the model filled in
        if self.options.use_state_machine:
            self._read_choices(fields, m, res)
            self._read_deadline(fields, before, m, res)
            self._read_category(fields, before, m, res)
            self._read_quantity(fields, before, m, res)
            self._read_city(fields, before, m, res)
        if m.asked == "city" and self.options.use_state_machine and fields.get("city") and fields.get("city") == self.rules.city_answer(m.text):
            if fields.get("name") == fields["city"]:
                fields["name"] = before.get("name", "")  # "Абай" after "В какой город?" is the town, not a man
        elif fields.get("city") and fields.get("city") == fields.get("name") and not self.rules.city_in(str(fields["city"])):
            fields["city"] = before.get("city", "") if before.get("city") != fields["name"] else ""  # "Жұмабек" is a man
        if m.phone and fields.get("phone") != m.phone:
            fields["phone"] = m.phone  # the model may copy an older number from the history
            res.flags.append("phone_from_text")
        if self.options.use_validation:
            self._tidy_amounts(fields, before, m.texts, res, m.text)
        if self.options.use_state_machine:
            self._read_details(fields, before, m, res)
            self._read_list(fields, before, m, res)
            self._read_first_choice(fields, before, m, res)
            self._read_replacement(fields, before, m, res)
        self._read_name(fields, before, m, res)
        self._read_intent(fields, before, m, res)
        for name in self.rules.unknown_fields:
            if before.get(name) == self.rules.unknown_value and not fields.get(name):
                fields[name] = before[name]  # the model must not erase the mark
        return fields, before, dropped

    def _read_choices(self, fields: dict[str, Any], m: Said, res: TurnResult) -> None:
        """Simple choices stated with clear words ("заберу сам", "сегодня") that the model missed; only one matching value counts."""
        text, refused = textutil.without_refused_delivery(m.text)
        for name in CUE_FIELDS:
            way = name == "fulfilment" and "?" not in m.text  # "привезите", "сам заберу": his latest words decide
            if not fields.get(name) or way:
                value = self.rules.cue_value(name, text) or ("pickup" if way and refused else "")
                if value and value != fields.get(name):
                    fields[name] = value
                    res.flags.append(f"cue:{name}")
        if not fields.get("urgency") and _SOON_RE.search(m.text):
            fields["urgency"] = "this_week"
            res.flags.append("cue:urgency")

    def _read_deadline(self, fields: dict[str, Any], before: dict[str, Any], m: Said, res: TurnResult) -> None:
        """When the goods are needed: counted by code from dates, days and periods; "вы сегодня работаете?" is not a deadline."""
        if fields.get("urgency") == "this_week" and _NEXT_WEEK_RE.search(m.text):
            # "На следующей неделе" is not "this week": the model reads "неделя" and picks this_week.
            fields["urgency"] = "planning"
            res.flags.append("urgency_next_week")
        today = datetime.now(ZoneInfo(self.rules.work_hours.tz)).date()
        # "На складе есть прямо сейчас?" asks about the stock, "вы сегодня работаете?" about the hours: neither is a deadline.
        opening = textutil.asks_opening_hours(m.text) or bool("?" in m.text and not _NEED_WORDS_RE.search(m.text)
                                                              and re.search(r"(?i)на\s+складе|в\s+наличии|қоймада", m.text))
        time_text = textutil.deadline_spelling(m.text)
        deadline = "" if opening else textutil.deadline_in(time_text, today)
        if not deadline and not opening and not before.get("urgency") and re.fullmatch(r"[^\W\d_]{3,}", time_text.strip(" .!,")):
            deadline = textutil.deadline_answer(time_text, today)  # "май" says when, whatever was asked
        if not deadline and not opening and m.asked == "urgency" and not textutil.looks_like_question(m.text):
            deadline = textutil.deadline_answer(time_text, today) or (
                "planning" if _NEXT_WEEK_RE.search(time_text) else self.rules.cue_value("urgency", time_text))
        if deadline and fields.get("urgency") != deadline:
            fields["urgency"] = deadline  # "к 25 декабря", "через 10 дней", "не срочно": counted by code
            res.flags.append("cue:deadline")
        if not opening and (deadline or (fields.get("urgency") and fields.get("urgency") != before.get("urgency"))):
            fields["deadline_text"] = _deadline_words(m.text.lower() if m.text.isupper() else m.text, asked=m.asked == "urgency")
        stated = bool(deadline or _SOON_RE.search(m.text) or _NEXT_WEEK_RE.search(m.text)
                      or self.rules.mentions("urgency", m.text))
        if opening:
            stated = False  # "Вы сегодня работаете?" is not a deadline
            if not before.get("urgency"):
                fields["urgency"] = ""
        if before.get("urgency") and not stated and fields.get("urgency") != before["urgency"]:
            # The model reads the history again on every turn; without a new deadline the old one stays.
            fields["urgency"] = before["urgency"]
            if before.get("deadline_text"):
                fields["deadline_text"] = before["deadline_text"]  # "Да, но нужно 250 листов" says nothing about the time
            res.flags.append("urgency_kept")

    def _read_category(self, fields: dict[str, Any], before: dict[str, Any], m: Said, res: TurnResult) -> None:
        """What the request is about, by the key words of the client."""
        cat = self._category_corrected(m.text) or self._category_from_keywords(m.texts, str(fields.get("product_category") or ""),
                                           str(before.get("product_category") or ""), m.fixed)
        if cat and cat != fields.get("product_category"):
            # "клей и лента" are accessories even when the model says "self-adhesive rolls": the category
            # with the most keywords in what the customer wrote wins over a category with fewer or none.
            fields["product_category"] = cat
            res.flags.append("cue:product_category")
        ordered = any(self.rules.category_hits(x).get(str(before.get("product_category"))) and not _PAST_RE.search(x) for x in m.texts if x not in (m.text, m.fixed))
        if ("?" in m.text and ordered and before.get("product_category") not in (None, "", "other") and before.get("product_details")
                and fields.get("product_category") != before["product_category"] and not re.search(r"(?i)тогда|давайте|беру|возьм|лучше|онда|алайын", m.text)):
            fields["product_category"], fields["product_details"] = before["product_category"], before["product_details"]
            res.flags.append("asked_about_another")  # "а рубероида пол-рулона отрежете?" does not change the order

    def _read_quantity(self, fields: dict[str, Any], before: dict[str, Any], m: Said, res: TurnResult) -> None:
        """The amount and its unit, also a bare number, several amounts and a corrected one."""
        unit = re.search(rf"(?<![^\W\d_]){UNIT_RE}", m.text.lower())  # not the last letter of "не дам номер"
        if m.asked == "quantity" and self.rules.unit_question and (bare := _BARE_NUMBER_RE.fullmatch(textutil.join_thousands(m.text))) and re.search(
                r"[^\W\d_]", str(fields.get("quantity") or "")) and not re.search(r"[^\W\d_]", str(before.get("quantity") or "")):
            fields["quantity"] = bare.group(1)  # "200" became "200 м³": the customer has named no unit, ask for it
            res.flags.append("unit_not_said")
        if m.asked == "quantity" and self.rules.unit_missing(before) and unit and not re.search(r"\d", m.text):
            fields["quantity"] = f"{str(before['quantity']).strip()} {unit.group(0)}"  # "200" and then "листов"
            res.flags.append("unit_added")
        elif m.asked == "quantity" and self.rules.unit_missing(before) and unit and re.search(rf"\d\s*{UNIT_RE}", m.text.lower()):
            found = re.search(rf"\d+(?:[.,]\d+)?\s*{UNIT_RE}", textutil.join_thousands(m.text.lower()))
            fields["quantity"] = found.group(0) if found else fields.get("quantity")  # "150" and then "500 квадратов"
        elif m.asked == "quantity" and not m.phone and not fields.get("quantity") and self.rules.unit_question and re.fullmatch(
                r"\D{0,28}\d+(?:[.,]\d+)?\D{0,8}", textutil.join_thousands(textutil.words_to_digits(m.text, NUMBER_WORDS))) and not re.search(
                r"(?i)мм|см|плотн|толщ|размер|қалың|тығыз", m.text) and not self.rules.category_hits(m.fixed):
            fields["quantity"] = re.findall(r"\d+(?:[.,]\d+)?", textutil.join_thousands(textutil.words_to_digits(m.text, NUMBER_WORDS)))[0]
        if fields.get("quantity") in (None, "", self.rules.unknown_value, GAVE_UP):
            qty = self.rules.quantity_in(m.text, asked=m.asked == "quantity")
            if qty:
                fields["quantity"] = qty
                res.flags.append("cue:quantity")
        elif m.asked == "quantity" and self.rules.details_need and not textutil.looks_like_question(m.text) and not self.rules.category_hits(
                m.text) and len(m.text) <= 80 and len(
                re.findall(r"\d+", textutil.without_dates(m.text))) > len(re.findall(r"\d+", str(fields["quantity"]))) and not re.search(
                r"\d\s*(?:мм|[xх×*])|диаметр|толщин", m.text.lower()):
            fields["quantity"] = _without_lead_in(textutil.join_thousands(m.text))  # "20 квадратов пол и 45 стены"
            res.flags.append("quantity_from_words")
        elif m.correcting and fields.get("quantity") == before.get("quantity"):
            qty = self.rules.quantity_in(m.text)
            if qty and qty.split()[0] not in re.findall(r"\d+(?:[.,]\d+)?", str(before.get("quantity"))):
                fields["quantity"] = qty  # "Да, но нужно 200 м2": the correction must reach the card
                res.flags.append("cue:quantity")
        said = self.rules.quantity_in(m.text, asked=True) if m.asked == "quantity" and not self.rules.unit_missing(before) else ""
        if not said and fields.get("quantity") != before.get("quantity") and "?" not in m.text:
            said = self.rules.quantity_in(m.text)  # "он екі пачка" read by the model as 2
        if said and re.search(r"метр", said) and re.search(r"(?:м2|м²|м3|м³|кв)", str(fields.get("quantity") or "").lower()) and not re.search(r"(?i)м2|м²|м3|м³|кв|куб|шаршы|текше", m.text):
            fields["quantity"] = said  # "метров 20" is not 20 м²
        if said and "quantity_from_words" not in res.flags and re.findall(r"\d+", said) != re.findall(r"\d+", str(fields.get("quantity") or "")):
            fields["quantity"] = said  # "жиырма бес парақ" is 25 sheets, whatever the model has made of it
            res.flags.append("cue:quantity")
        sheets = re.fullmatch(r"(?i)\s*(\d+)\s*л\.?\s*", str(fields.get("quantity") or ""))
        if sheets and fields.get("product_category") in self.rules.size_slang:
            fields["quantity"] = f"{sheets.group(1)} листов"  # "пеноплекс 50мм 30л": boards are not sold in litres
        if re.search(r"\d", str(before.get("quantity") or "")) and (new := str(fields.get("quantity") or "")) and not re.search(
                r"\d", textutil.words_to_digits(new.lower(), NUMBER_WORDS)) and not re.search(rf"(?<![^\W\d_]){UNIT_RE}", new.lower()):
            fields["quantity"] = before["quantity"]  # "не знаю когда" after "50 — это листы?" is about the time
            res.flags.append("quantity_kept")
        if not fields.get("urgency") and "?" not in m.text and self.rules.says_unknown(m.text) and re.search(r"(?i)когда|срок|қашан|мерзім", m.text):
            fields["urgency"] = GAVE_UP  # said once, not asked three times more
        if _SIDES_RE.search(m.text) and fields.get("quantity") != before.get("quantity") and not re.search(r"(?i)\d\s*(?:рулон|лист|пач|упак|штук|шт\b|қапта|пара[қғ])", m.text):
            fields["quantity"] = _without_lead_in(m.text)  # "дом 10 на 8, высота стен 3 метра": the sides, the manager counts the area
            res.flags.append("quantity_from_words")
        weight = re.fullmatch(r"\s*\d+(?:[.,]\d+)?\s*(?:кг|л|литр\w*)\.?\s*", str(fields.get("quantity") or ""), re.IGNORECASE)
        if weight and not m.correcting and re.search(r"(?i)\d\s*(?:вед[её]р|ведр|шелек|банк|мешк|рулон|пач|шт|канистр|баллон)", str(before.get("quantity") or "")):
            fields["quantity"] = before["quantity"]  # "20 кг болса" after "5 шелек": the size of one bucket, not the amount
            res.flags.append("pack_size")
        if before.get("quantity") and re.search(r"(?i)(?<!\w)(?:окн[оа]|окон|двер[ьеи]|терезе|есік)", m.text) and not self.rules.category_hits(m.fixed):
            fields["quantity"] = before["quantity"]  # "окна 4 штуки" after the sides of the house
        if before.get("quantity") and re.search(r"(?i)парти(?:ями|и)\s+по", m.text):
            fields["quantity"] = before["quantity"]  # "тремя партиями по 500" is how to deliver, not how much
        if re.search(r"(?i)точнее|вернее|дәлірек", m.text) and (qty := self.rules.quantity_in(m.text)):
            fields["quantity"] = qty  # "сорок рулонов... точнее сорок два": the second number, whatever the model took

    def _read_city(self, fields: dict[str, Any], before: dict[str, Any], m: Said, res: TurnResult) -> None:
        """A single city named in this message wins over an older one; two cities are left to the model."""
        city = self.rules.city_answer(m.text) if m.asked == "city" else self.rules.city_in(m.text)
        if city and re.search(rf"(?i)\bне\s+(?:в|из|до|на)\s+{re.escape(city[:4])}", m.text):
            if fields.get("city") == city:
                fields["city"] = before.get("city", "") if before.get("city") != city else ""  # "только не в Караганду"
        elif city and before.get("city") and _ORIGIN_RE.search(m.text):
            fields["city"] = before["city"]  # "Мы сами из Караганды" does not change where to deliver
        elif city and fields.get("city") != city:
            fields["city"] = city
            res.flags.append("cue:city")

    def _read_details(self, fields: dict[str, Any], before: dict[str, Any], m: Said, res: TurnResult) -> None:
        """The product and its size in the words of the customer; several products stay together."""
        self._keep_sizes(fields, m.fixed if self._slang_context(m.fixed, fields) else m.text, res, asked=m.asked == "product_details"
                         and self.rules.size_missing(before))
        self._steady_details(fields, before, m.fixed, m.texts, res)
        old_details = str(before.get("product_details") or "")
        now_details = str(fields.get("product_details") or "")
        if "размер уточнит менеджер" in old_details and "уточнит" not in now_details and (
                not now_details or self.rules.size_missing(fields)):
            fields["product_details"] = old_details
        if self._slang_context(str(fields.get("product_details") or ""), fields) and "уточнит" not in str(fields.get("product_details")):
            fields["product_details"] = textutil.slang_sizes(str(fields.get("product_details") or ""))
        product = str(fields.get("product_details") or "")
        if fields.get("quantity") and ";" not in product:
            product = re.sub(rf"(?i)\s+на\s+\d+(?:[.,]\d+)?\s*{UNIT_RE}\s*(?=,|$)", "", product)  # "пеноплекс на 120 квадратов, толщина 50 мм"
        fields["product_details"] = re.sub(r"(?i)\s+(?:на|в|для|по|из|с|и|және)\s*(?=[,;]|$)", "", product)  # "пеноплекс на, толщина 50 мм"
        self._keep_items(fields, before, m.text, res)
        self._name_the_product(fields, before, m, res)
        det = str(fields.get("product_details") or "")
        fields["product_details"] = re.sub(r"(?i)^\S+\s+емес[\s,]+(?=\S)", "", det) or det  # "рокквул емес роклайт"
        if (fields.get("intent") in ("", None, "other", "availability") and fields.get("quantity")
                and fields.get("product_category") not in ("", None, "other")):
            fields["intent"] = "buy"  # "Пеноплекс есть? Нужно 30 пачек": the amount is named, so it is an order
            res.flags.append("cue:intent")

    def _name_the_product(self, fields: dict[str, Any], before: dict[str, Any], m: Said, res: TurnResult) -> None:
        """The product stands in the customer's words, so it is never asked as "brand and size", and a brand said later replaces "минвата"."""
        category = str(fields.get("product_category") or "")
        if category not in self.rules.details_need or "size_to_manager" in res.flags:
            return
        details, text = str(fields.get("product_details") or ""), m.fixed.lower()
        phrase = self._product_phrase(text, category)
        if not phrase or _PAST_RE.search(m.text):
            return
        sizes = ", ".join(dict.fromkeys(" ".join(x.group(0).split()) for x in _SIZE_RE.finditer(re.sub(rf"(?i)\d+(?:[.,]\d+)?\s*{UNIT_RE}", " ", textutil.without_dates(m.text)))))
        named = " ".join(p for p in (phrase[:1].upper() + phrase[1:], sizes) if p)
        generic = bool(before.get("product_details")) and details == before.get("product_details") and not re.search(r"\d", details) and len(details.split()) == 1
        if not details or (generic and "?" not in m.text and phrase not in details.lower()):
            fields["product_details"] = named
            res.flags.append("details_from_words")
        elif not self.rules.category_hits(self.rules.fix_typos(details)) and not re.search(r"[^\W\d_]{4,}", details):
            fields["product_details"] = f"{phrase[:1].upper()}{phrase[1:]} {details}"  # "50 мм", "4мм": the size without its product
            res.flags.append("details_from_words")

    def _items_said(self, text: str) -> list[str]:
        """The lines of an order named at once: "пеноплекс 50 мм 30 листов, мастика 3 ведра" -> two; [] when it is not a list."""
        if "\n" not in text.strip() and ("?" in text or self.rules.asks_price(text)):
            return []
        body = re.sub(r"(?i)^[^:]{0,60}:\s*(?=\S)", "", " ".join(text.split()))
        parts = [p.strip(" .") for p in re.split(r"\s*[;,]\s+|\s+(?:и|және|плюс)\s+", _without_lead_in(body)) if p.strip(" .")]
        items = [p for p in parts if self._is_item(p)]
        if len(items) >= 2 and len(items) >= len(parts) - 1:
            return items
        # One line for each product: "Роклайт 100 мм - 85 пачек", "скотч - 14 шт". Here a product the price list does not know counts too.
        lines = [re.sub(r"^\s*(?:[-—•*]|\d{1,2}[.)])\s+", "", ln).strip(" .;,") for ln in text.split("\n")]
        items = [ln for ln in lines if len(ln) <= 90 and re.search(rf"\d\s*{UNIT_RE}", textutil.join_thousands(ln.lower())) and re.search(r"[^\W\d_]{4,}", re.sub(UNIT_RE, "", ln.lower()))]
        return items if len(items) >= 2 and any(self._is_item(i) for i in items) else []

    def _is_item(self, part: str) -> bool:
        return bool(re.search(rf"\d\s*{UNIT_RE}", textutil.join_thousands(part.lower()))
                    and (self.rules.category_hits(self.rules.fix_typos(part)) or re.search(r"(?i)экп|эпп", part)))

    @staticmethod
    def _item_words(part: str) -> set[str]:
        return {w[:5] for w in re.findall(r"[^\W\d_]{3,}", part.lower()) if not re.fullmatch(UNIT_RE, w)}

    def _read_list(self, fields: dict[str, Any], before: dict[str, Any], m: Said, res: TurnResult) -> None:
        """Several products with their own amounts stay a list in the customer's words, and only the customer changes its lines."""
        old = [p for p in re.split(r"\s*;\s+", str(before.get("product_details") or "")) if p]
        listed = len(old) >= 2 and any(self._is_item(p) for p in old) and all(re.search(rf"\d\s*{UNIT_RE}", textutil.join_thousands(p.lower())) for p in old)
        said = self._items_said(m.text)
        if not listed:
            if len(said) < 2 or before.get("product_details"):
                return
            items = said
            hits = [c for c in (self.rules.category_hits(self.rules.fix_typos(said[0])) or {})]
            if hits and not before.get("product_category"):
                fields["product_category"] = hits[0]  # the first line names the category, all lines are in the card
        else:
            items = list(old)
            words = self._item_words(m.fixed)
            same = [i for i, p in enumerate(items) if len(self._item_words(p) & words) == max(len(self._item_words(q) & words) for q in items) > 0]
            if "?" in m.text or self.rules.asks_price(m.text):
                pass
            elif _REMOVE_RE.search(m.text) and len(same) == 1 and len(items) > 1:
                items.pop(same[0])
            elif spelling.replaced_number(m.text):
                pass  # "не 100, а 150 квадратов": _read_replacement does it
            elif len(same) == 1 and (amount := re.search(rf"\d+(?:[.,]\d+)?\s*{UNIT_RE}", m.text.lower())):
                items[same[0]] = re.sub(rf"(?i)\d+(?:[.,]\d+)?\s*{UNIT_RE}(?!.*\d\s*{UNIT_RE})", amount.group(0), items[same[0]])
            elif not same and self._is_item(m.text):
                items.append(re.sub(r"(?i)^(?:а|и|ал|және|ещ[её]|тағы)\s+", "", " ".join(m.text.split())).strip(" ."))
            fields["product_category"] = before.get("product_category") or fields.get("product_category")
            if before.get("city"):
                fields["city"] = before["city"]  # "а в Темиртау пеноплекс": the second address is in its own line
        if fields.get("city") and not listed:
            items = [self._without_city(p, str(fields["city"])) for p in items]
        amounts = [a.group(0) for p in items for a in list(re.finditer(rf"\d+(?:[.,]\d+)?\s*{UNIT_RE}", p.lower()))[-1:]]
        fields["product_details"], fields["quantity"] = "; ".join(items), "; ".join(amounts)
        if items != old:
            res.flags.append("list_changed" if listed else "order_list")

    def _without_city(self, item: str, city: str) -> str:
        """"40 листов пеноплекса 50 в Караганду" -> without the town, which has its own field."""
        m = re.search(r"(?i)[\s,]+(?:в|до|на)\s+(?:г\.?\s*|город\s+)?[^\W\d_-]+(?:-[^\W\d_]+)?$", item)
        return item[:m.start()] if m and self.rules.city_in(m.group(0)) == city else item

    def _read_first_choice(self, fields: dict[str, Any], before: dict[str, Any], m: Said, res: TurnResult) -> None:
        """"Вернёмся к первому варианту": the product named first in this dialogue comes back."""
        if not before.get("first_choice") and fields.get("product_details") and "уточнит" not in str(fields["product_details"]):
            fields["first_choice"] = f"{fields.get('product_category') or ''}|{fields['product_details']}"
        elif before.get("first_choice") and _FIRST_CHOICE_RE.search(m.text) and not self.rules.category_hits(m.fixed) and "?" not in m.text:
            category, details = str(before["first_choice"]).split("|", 1)
            fields["product_details"] = details
            fields["product_category"] = category or fields.get("product_category")
            res.flags.append("first_choice")

    def _read_replacement(self, fields: dict[str, Any], before: dict[str, Any], m: Said, res: TurnResult) -> None:
        """"В конце 73, а не 37", "не 100, а 150 квадратов": the number is replaced where it stands, and nowhere else."""
        pair = spelling.replaced_number(m.text)
        known = str(before.get("product_details") or "")
        if not pair and not m.phone and "?" not in m.text and "; " not in known and not self.rules.category_hits(m.fixed):
            said, had = _MM_RE.findall(m.text), _MM_RE.findall(known)
            if len(said) == len(had) == 1 and said != had and not self.rules.quantity_in(m.text):
                fields["product_details"] = known.replace(had[0], said[0], 1)  # "5 мм екен" after "4 мм"
                res.flags.append("number_corrected")
                return
        if not pair or m.phone:
            return
        old, new = pair

        def swap(value: str) -> str:
            return re.sub(rf"(?<![\d.,]){re.escape(old)}(?![.,]?\d)", new, value, count=1)

        unit = re.search(rf"\d\s*{UNIT_RE}", m.text.lower())
        phone = str(before.get("phone") or "")
        fixed = spelling.phone_with(phone, old, new, m.text) if phone and not unit else ""
        amount, details = str(before.get("quantity") or ""), str(before.get("product_details") or "")
        if swap(amount) != amount and (unit or not fixed):
            fields["quantity"] = swap(amount)
            fields["product_details"] = swap(details) if "; " in details else details
            res.flags.append("number_corrected")
        elif fixed:
            fields.update(phone=fixed, quantity=amount, product_details=details)
            res.flags.append("number_corrected")
        elif swap(details) != details:
            fields["product_details"] = swap(details)
            fields["quantity"] = amount
            res.flags.append("number_corrected")

    def _read_name(self, fields: dict[str, Any], before: dict[str, Any], m: Said, res: TurnResult) -> None:
        """The name the customer gives himself, or his wish not to give it."""
        if self.rules.ask_name and m.phone:
            # "8 701 123 45 67, Камилла": the number and the name in one message.
            rest = re.sub(r"[\d\s()+.,;-]+", " ", m.text).strip()
            if 1 <= len(rest.split()) <= 2 and rest[:1].isupper() and not self.rules.city_in(rest) and self.rules.name_in_answer(rest):
                fields["name"] = self.rules.name_in_answer(rest)
                res.flags.append("cue:name")
        if self.rules.ask_name and (m.asked == "name" or m.correcting):
            named = self.rules.name_in_answer(m.text) if m.asked == "name" or len(m.text.split()) <= 2 else ""
            if m.correcting and (not named or not m.text.strip()[:1].isupper() or self.rules.city_in(m.text)):
                named = ""
            if named and (m.correcting or not fields.get("name")):
                fields["name"] = named  # the model may take "Абай" for a city or write nothing
                res.flags.append("cue:name")
        if m.asked == "name" and not fields.get("name") and _NO_NAME_RE.search(m.text) and not self.rules.name_in_answer(m.text):
            fields["name"] = GAVE_UP  # "А имя зачем? Не скажу": the request does not depend on it
            res.flags.append("no_name")
        if not fields.get("name") and m.profile_name and not self.rules.ask_name:
            fields["name"] = textutil.clean_name(m.profile_name)

    def _read_intent(self, fields: dict[str, Any], before: dict[str, Any], m: Said, res: TurnResult) -> None:
        """A purchase stays a purchase when a later message is short or asks about the product."""
        if (self.rules.details_need and fields.get("intent") in ("", None, "other") and before.get("intent") in ("", None, "other") and self.rules.category_hits(m.fixed)
                and textutil.looks_like_question(m.text)):
            fields["intent"] = "availability"  # "Есть сертификат на праймер?" is an interest in the product
            res.flags.append("cue:intent")
        if m.pending and fields.get("product_category") and fields.get("intent") in ("", None, "other"):
            # "Выставьте счёт за 100 м трубки": a request for an invoice or a call about a product is a purchase.
            fields["intent"] = "buy"
        elif (fields.get("intent") in ("", None, "other", "consultation")
              and fields.get("product_category") not in ("", None, "other")):
            if before.get("intent") in ("buy", "price"):
                # A later short answer ("Темиртау") or a question about the product ("а чем отличается?")
                # does not turn a purchase into "other" or "consultation".
                fields["intent"] = before["intent"]
                res.flags.append("intent_kept")
            elif _NEED_WORDS_RE.search(" ".join(m.texts)) or re.search(r"(?i)\b(возьм|купи|закаж|заказ)", " ".join(m.texts)):
                fields["intent"] = "buy"  # "Нужна ПВХ мембрана": a purchase
                res.flags.append("cue:intent")
            elif fields.get("intent") != "consultation" and before.get("intent") == "consultation":
                fields["intent"] = "consultation"  # advice first, then data: still the same customer
                res.flags.append("intent_kept")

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
                                   or textutil.deadline_in(value, datetime.now(ZoneInfo(self.rules.work_hours.tz)).date())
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
                if textutil.deadline_in(value, datetime.now(ZoneInfo(self.rules.work_hours.tz)).date()) or _NEXT_WEEK_RE.search(value):
                    dropped.append(name)
                    continue  # "Келесі аптада" is a deadline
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
            if name == "quantity" and re.search(r"\d", value) and not re.search(r"\d", re.sub(r"(?i)\d+(?:[.,]\d+)?\s*(?:мм|mm|см|мкм)(?!\w)", " ", value)):
                dropped.append(name)
                continue  # "100 мм на подиум, 30 мм на короб": sizes only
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
        if (also and new_q and new_q != old_q and first and fields.get("quantity") == new_q and "; " not in new_q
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
                      res: TurnResult, now: str = "") -> None:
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
        sized = without_counts_as_sizes(det, customer_texts, str(before.get("product_details") or ""))
        if sized != det:
            det = sized or self._product_phrase(low, str(fields.get("product_category") or ""))
            fields["product_details"] = det
            res.flags.append("count_is_not_size")
            if not det:
                return
        q_nums = set(re.findall(r"\d+(?:[.,]\d+)?", qty))
        if q_nums:
            parts = [p.strip() for p in re.split(r"\s*[,;]\s*|\s+—\s+|\s+-\s+", det) if p.strip()]
            kept = []
            for part in parts:
                p_nums = set(re.findall(r"\d+(?:[.,]\d+)?", part))
                is_amount = p_nums and p_nums <= q_nums and re.search(UNIT_RE, part.lower()) and not re.search(r"мм|mm", part.lower())
                if not is_amount or (len(parts) > 1 and self.rules.category_hits(part)):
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
                           or ", ".join(dict.fromkeys(" ".join(m.group(0).split()) for m in _SIZE_RE.finditer(now))))  # not "вместо 50 привезли 30 мм" said before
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

    def _slang_context(self, text: str, fields: dict[str, Any]) -> bool:
        return bool(self.rules.size_slang and (fields.get("product_category") in self.rules.size_slang
                                               or set(self.rules.category_hits(text)) & set(self.rules.size_slang)))

    def _steady_details(self, fields: dict[str, Any], before: dict[str, Any], text: str, customer_texts: list[str],
                        res: TurnResult) -> None:
        """What is needed stays as the customer said it, whatever the model writes on a later turn."""
        old, new = str(before.get("product_details") or ""), str(fields.get("product_details") or "")
        goods = re.sub(rf"(?i)\d+(?:[.,]\d+)?\s*{UNIT_RE}", " ", textutil.without_dates(textutil.words_to_digits(text, NUMBER_WORDS)))
        names_product = bool(self.rules.category_hits(goods)) or not self.rules.details_need
        answered = self.rules.size_missing(before) and not self.rules.size_missing(fields)  # "ЭКП" after "Какой слой нужен?"
        if old and new and new != old and not answered and not names_product and not re.search(r"\d", goods) and "уточнит менеджер" not in new:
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
            fields["product_details"] = _without_lead_in(goods) if len(goods) <= 90 else self._products_only(goods, named)  # "пол пеноплекс 50, стены вату": both products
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
            fields["product_details"] = _without_lead_in(goods) if len(goods) <= 90 and "?" not in goods else self._products_only(goods, named)
            res.flags.append("details_from_words")
        elif not any(re.search(p, new.lower()) for pats in self.rules.category_keywords.values() for p in pats):
            product = self._product_word(" ".join(customer_texts).lower(), category)
            if product and product.lower() not in new.lower():
                fields["product_details"] = f"{product[:1].upper()}{product[1:]}, {new}"
                res.flags.append("details_product_added")

    def _products_only(self, text: str, named: dict[str, int]) -> str:
        """From a long message only the products and the size next to each: the name, the phone and the story stay out of the field."""
        out = []
        for category in named:
            phrase = self._product_phrase(text.lower(), category)
            size = re.search(rf"{re.escape(phrase)}\W{{0,3}}(\d+(?:[.,]\d+)?\s*(?:мм|г/м\S*))", text.lower()) if phrase else None
            if phrase:
                out.append(f"{phrase} {size.group(1)}" if size else phrase)
        return ", ".join(out)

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
            need = self.rules.details_need.get(str(fields.get("product_category") or ""), {}).get("pattern", "")
            if need and re.search(need, text, re.IGNORECASE) and not textutil.find_phone(text) and len(text.split()) <= 4 and not textutil.looks_like_question(text) and not (
                    self.rules.category_hits(text)):
                fields["product_details"] = f"{det}, " + _without_lead_in(re.sub(rf"(?i)[\s,]*\d+(?:[.,]\d+)?\s*{UNIT_RE}", "", text)).strip(" ,.")  # "ЭКП, верхний", "оба слоя", "300 г/м²"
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
        amount = re.findall(r"\d+(?:[.,]\d+)?", str(fields.get("quantity") or "").split(" ")[0])
        sizes = [x for x in (" ".join(m.group(0).split()) for m in _SIZE_RE.finditer(text)) if re.findall(r"\d+(?:[.,]\d+)?", x)[:1] != amount or "мм" in x]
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

    def _cancels(self, text: str, fields: dict[str, Any]) -> bool:
        """"Отмените, муж уже купил": the customer needs nothing any more; "передумал, давайте 100 мм" is a correction."""
        if self.rules.confirmation(text) or self.rules.leans_yes(text):
            return False  # "Да, больше ничего не нужно" confirms the request
        if re.search(r"(?i)\b(?:артық|артык|басқа|баска|тағы|тагы|больше|кроме|ещ[её])\b.{0,20}(?:ештеңе|ештене|ничего|ничо)|ничего\s+больше", text):
            return False  # "жоқ, артық ештеңе керек емес": nothing more is needed, the order stays
        return bool(self.rules.msg("cancelled") and _REFUSES_RE.search(text) and "?" not in text and not re.search(r"\d", text)
                    and (fields.get("product_category") or fields.get("product_details"))
                    and not self.rules.category_hits(self.rules.fix_typos(text)) and not self.rules.city_in(text)
                    and not re.search(r"(?i)доставк|самовывоз|менять|исправ|кроме|пока\s+(?:что\s+)?нет", text))
