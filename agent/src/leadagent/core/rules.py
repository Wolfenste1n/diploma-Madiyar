"""Business rules loaded from config/qualification.yaml."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import time
from pathlib import Path
from typing import Any

import yaml

from leadagent.core.notify import WorkHours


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


@dataclass
class ClassRule:
    label: str
    conditions: list[Condition]

    def matches(self, fields: dict[str, Any]) -> bool:
        return all(c.matches(fields) for c in self.conditions)


QTY_RE = re.compile(
    r"(?<![\w/×x*.,-])(\d+(?:[.,]\d+)?)\s*(мешк\w*|штук\w*|шт\b|куб\w*|м³|м3\b|м²|м2\b|кв\.?\s?м\b|тонн\w*|т\b"
    r"|лист\w*|упаков\w*|поддон\w*|рулон\w*|метр\w*|дана\b|қап\w*)"
)


def _has_cue(text: str, cue: str) -> bool:
    """Cue found at the start of a word in an already lower-cased text."""
    return re.search(rf"(?<!\w){re.escape(cue)}", text) is not None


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
    work_hours: WorkHours = field(default_factory=WorkHours)
    # Classes the lead cannot go above for a handoff reason ("договор, счёт — WARM").
    handoff_class_cap: dict[str, str] = field(default_factory=dict)

    # ------------------------------------------------------------------ loading
    @classmethod
    def load(cls, path: str | Path) -> Rules:
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
        return cls.from_dict(data)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Rules:
        def pats(items: list[str] | None) -> list[re.Pattern[str]]:
            return [re.compile(p, re.IGNORECASE) for p in (items or [])]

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
            required_fields=list(data.get("required_fields", [])),
            ask_order=list(data.get("ask_order", [])),
            questions=data.get("questions", {}),
            classification=rules,
            handoff_request=pats(handoff.get("request_patterns")),
            handoff_complaint=pats(handoff.get("complaint_patterns")),
            out_of_scope=pats(handoff.get("out_of_scope_patterns")),
            min_confidence=float(handoff.get("min_confidence", 0.35)),
            max_misunderstandings=int(handoff.get("max_misunderstandings", 2)),
            max_invalid_outputs=int(handoff.get("max_invalid_outputs", 2)),
            yes_patterns=pats(conf.get("yes_patterns")),
            no_patterns=pats(conf.get("no_patterns")),
            silent_after_hours=float(follow.get("silent_after_hours", 24)),
            close_after_hours=float(follow.get("close_after_hours", 72)),
            followup_text=follow.get("text", ""),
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
            category_keywords={str(k): [str(p) for p in v] for k, v in (data.get("category_keywords") or {}).items()},
            attachment_handoff=bool(handoff.get("attachment_handoff", False)),
            attachment_class=str(handoff.get("attachment_class") or ""),
            unknown_patterns=pats(handoff.get("unknown_patterns")),
            unknown_fields=list(handoff.get("unknown_fields") or []),
            unknown_value=str(handoff.get("unknown_value") or "не знает, уточнит менеджер"),
            urgent_unknown_handoff=bool(handoff.get("urgent_unknown_handoff", False)),
            work_hours=_work_hours(data.get("notifications") or {}),
            handoff_class_cap={str(k): str(v) for k, v in (handoff.get("class_cap") or {}).items()},
        )

    # ------------------------------------------------------------------ checks
    def classify(self, fields: dict[str, Any]) -> str:
        for rule in self.classification:
            if rule.matches(fields):
                return rule.label
        return "COLD"

    def missing_fields(self, fields: dict[str, Any]) -> list[str]:
        return [f for f in self.required_fields if fields.get(f) in (None, "") and not self._not_needed(f, fields)]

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

    def says_unknown(self, text: str) -> bool:
        """The customer answers that he does not know ("не знаю", "без понятия")."""
        return any(p.search(text) for p in self.unknown_patterns)

    def confirmation(self, text: str) -> bool | None:
        if any(p.search(text) for p in self.no_patterns):
            return False
        if any(p.search(text) for p in self.yes_patterns):
            return True
        return None

    def grounded(self, name: str, value: str, customer_text: str) -> bool:
        """True if the customer's own words support this field value (see `grounding` in the YAML)."""
        text = customer_text.lower().replace("ё", "е")
        if name in ("quantity", "budget"):
            nums = re.findall(r"\d+", value)
            if nums:
                said = set(re.findall(r"\d+", text))
                said |= {d for w, d in NUMBER_WORDS.items() if re.search(rf"(?<!\w){w}(?!\w)", text)}
                return any(n in said for n in nums)
            return any(w in text for w in value.lower().split() if len(w) >= 3)
        if name == "city":
            words = [w for w in re.findall(r"[\w-]+", value.lower().replace("ё", "е")) if len(w) >= 4]
            if any(w[:4] in text for w in words):
                return True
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

    def category_in(self, text: str, only: str | None = None) -> str:
        """The only category whose keywords (category_keywords) are in the text, or "".
        With only=<key>, that category if its keywords are in the text, or ""."""
        if not self.category_keywords:
            return ""
        low = text.lower().replace("ё", "е")
        cats = {only: self.category_keywords.get(only, [])} if only is not None else self.category_keywords
        found = [c for c, pats in cats.items() if any(re.search(p, low, re.IGNORECASE) for p in pats)]
        return found[0] if len(found) == 1 else ""

    def city_in(self, text: str) -> str:
        """The only known city named in the text, or ""."""
        low = text.lower().replace("ё", "е")
        found = [city for city, aliases in self.cities.items() if any(_has_cue(low, a) for a in aliases)]
        return found[0] if len(found) == 1 else ""

    def quantity_in(self, text: str) -> str:
        """An amount with a unit written by the customer ("40 мешков", "2 куба", "5 дана"), or ""."""
        found = QTY_RE.findall(text.lower().replace("ё", "е"))
        if len(found) != 1:
            return ""  # none, or several amounts: leave it to the model and the manager
        number, unit = found[0]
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

    def msg(self, key: str, language: str | None = None) -> str:
        """A fixed message; in Kazakh when the profile has "<key>_kk" and the dialogue is in Kazakh."""
        if language and language != "ru" and self.messages.get(f"{key}_{language}"):
            return self.messages[f"{key}_{language}"]
        return self.messages.get(key, "")

def _work_hours(cfg: dict[str, Any]) -> WorkHours:
    def hm(v: str, default: time) -> time:
        try:
            h, m = str(v).split(":")
            return time(int(h), int(m))
        except (ValueError, AttributeError):
            return default
    return WorkHours(days=frozenset(int(d) for d in cfg.get("work_days", [0, 1, 2, 3, 4])),
                     start=hm(cfg.get("work_start", "09:00"), time(9, 0)), end=hm(cfg.get("work_end", "18:00"), time(18, 0)),
                     tz=str(cfg.get("timezone", "Asia/Almaty")), defer_outside=bool(cfg.get("defer_outside_hours", False)))
