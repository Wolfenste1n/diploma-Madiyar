"""Lead fields, the JSON schema the model must follow, and validation of model output.

The schema is kept flat and uses only strings, enums, numbers and booleans, with
an empty string for "unknown". Small local models follow such schemas far more
reliably than nested objects or nullable types.
"""

from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

SCHEMA_VERSION = 2  # 2: optional "company" (B2B customer)

INTENTS = ["buy", "price", "availability", "consultation", "other"]
PROJECT_TYPES = ["apartment", "house", "commercial"]
URGENCY = ["today", "this_week", "planning"]
FULFILMENT = ["delivery", "pickup"]
CLASSES = ["HOT", "WARM", "COLD"]

FREE_TEXT_FIELDS = ["product_details", "quantity", "city", "budget", "name", "phone", "company"]
ENUM_FIELDS = ["intent", "product_category", "project_type", "urgency", "fulfilment"]
LEAD_FIELDS = ["intent", "product_category", "product_details", "quantity", "project_type",
               "urgency", "fulfilment", "city", "budget", "name", "phone", "company"]

FIELD_LABELS_RU = {
    "intent": "Цель",
    "product_category": "Категория",
    "product_details": "Что нужно",
    "quantity": "Количество",
    "project_type": "Объект",
    "urgency": "Срок",
    "fulfilment": "Получение",
    "city": "Город",
    "budget": "Бюджет",
    "name": "Имя",
    "phone": "Телефон",
    "company": "Компания",
}

VALUE_LABELS_RU = {
    "buy": "покупка", "price": "узнать цену", "availability": "наличие",
    "consultation": "консультация", "other": "другое",
    "apartment": "квартира", "house": "дом", "commercial": "коммерческий объект",
    "today": "сегодня", "this_week": "на этой неделе", "planning": "планирует",
    "delivery": "доставка", "pickup": "самовывоз",
}


def output_schema(categories: list[str], analysis: bool = False) -> dict[str, Any]:
    """JSON schema passed to the inference server as the required output format.

    With `analysis` the model first writes a short note for itself; the note is dropped by the parser."""

    def enum(values: list[str]) -> dict[str, Any]:
        return {"type": "string", "enum": [*values, ""]}

    lead_props: dict[str, Any] = {
        "intent": enum(INTENTS),
        "product_category": enum(categories),
        "product_details": {"type": "string"},
        "quantity": {"type": "string"},
        "project_type": enum(PROJECT_TYPES),
        "urgency": enum(URGENCY),
        "fulfilment": enum(FULFILMENT),
        "city": {"type": "string"},
        "budget": {"type": "string"},
        "name": {"type": "string"},
        "phone": {"type": "string"},
        "company": {"type": "string"},
    }
    first: dict[str, Any] = {"analysis": {"type": "string", "maxLength": 400}} if analysis else {}
    return {
        "type": "object",
        "properties": {
            **first,
            "reply": {"type": "string"},
            "lead": {"type": "object", "properties": lead_props, "required": list(lead_props)},
            "qualification": {"type": "string", "enum": CLASSES},
            "confidence": {"type": "number"},
            "understood": {"type": "boolean"},
            "needs_human": {"type": "boolean"},
        },
        "required": [*first, "reply", "lead", "qualification", "confidence", "understood", "needs_human"],
    }


# Small models often write a placeholder instead of the empty string the schema asks for.
PLACEHOLDERS = {"not specified", "unspecified", "unknown", "default", "none", "null", "n/a", "na", "-", "—", "?",
                "не указано", "не указан", "не указана", "неизвестно", "нет данных", "отсутствует", "не знаю",
                "белгісіз", "жоқ", "empty", "no", "нет", "не определено", "не определен", "не определён",
                "не определена", "не задано", "не названо", "не назван", "анықталмаған"}


class LeadFields(BaseModel):
    model_config = ConfigDict(extra="ignore")

    intent: str = ""
    product_category: str = ""
    product_details: str = ""
    quantity: str = ""
    project_type: str = ""
    urgency: str = ""
    fulfilment: str = ""
    city: str = ""
    budget: str = ""
    name: str = ""
    phone: str = ""
    company: str = ""

    @field_validator("*", mode="before")
    @classmethod
    def _none_to_empty(cls, v: Any) -> Any:
        if v is None:
            return ""
        if isinstance(v, int | float):
            return str(v)
        if isinstance(v, str):
            v = v.strip()
            return "" if v.lower().strip(" .") in PLACEHOLDERS else v
        return v


class ModelOutput(BaseModel):
    model_config = ConfigDict(extra="ignore")

    # An empty reply is allowed: the code then asks the next question itself (small models sometimes
    # return only the extracted fields for messages that are not about a purchase).
    reply: str = Field(default="", max_length=2000)
    lead: LeadFields
    qualification: str = "COLD"
    confidence: float = Field(ge=0.0, le=1.0)
    understood: bool = True
    needs_human: bool = False

    @field_validator("qualification", mode="before")
    @classmethod
    def _upper(cls, v: Any) -> Any:
        return v.upper() if isinstance(v, str) else v

    @field_validator("confidence", mode="before")
    @classmethod
    def _clip(cls, v: Any) -> Any:
        try:
            f = float(v)
        except (TypeError, ValueError):
            return v
        return max(0.0, min(1.0, f / 100.0 if f > 1.0 else f))


class OutputError(ValueError):
    pass


def parse_model_output(raw: str, categories: list[str]) -> ModelOutput:
    """Parse and validate the model's JSON. Raises OutputError with a short reason."""
    text = raw.strip()
    if text.startswith("```"):
        text = text.strip("`")
        text = text[text.find("{"):]
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        raise OutputError("no JSON object in output")
    try:
        data = json.loads(text[start:end + 1])
    except json.JSONDecodeError as exc:
        raise OutputError(f"invalid JSON: {exc.msg}") from exc
    try:
        out = ModelOutput.model_validate(data)
    except ValidationError as exc:
        first = exc.errors()[0]
        loc = ".".join(str(p) for p in first["loc"])
        raise OutputError(f"schema error at {loc}: {first['msg']}") from exc
    if out.qualification not in CLASSES:
        raise OutputError(f"qualification must be one of {CLASSES}")
    allowed = {
        "intent": INTENTS, "product_category": categories, "project_type": PROJECT_TYPES,
        "urgency": URGENCY, "fulfilment": FULFILMENT,
    }
    for name, values in allowed.items():
        value = getattr(out.lead, name)
        if value and value not in values:
            raise OutputError(f"lead.{name} has unknown value '{value}'")
    return out


def describe_value(field: str, value: Any, categories: dict[str, str]) -> str:
    if field == "product_category":
        return categories.get(str(value), str(value))
    return VALUE_LABELS_RU.get(str(value), str(value))
