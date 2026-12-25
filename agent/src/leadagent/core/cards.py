"""Text that code (not the model) writes: lead summaries, confirmation, CRM card."""

from __future__ import annotations

import re
from typing import Any

from leadagent.core.lead_schema import FIELD_LABELS_RU, LEAD_FIELDS, describe_value
from leadagent.core.rules import Rules
from leadagent.crm.base import LeadCard

CHANNEL_LABELS = {"telegram": "Telegram", "whatsapp": "WhatsApp", "test": "Тест"}
SUMMARY_FIELDS = ["product_category", "product_details", "quantity", "fulfilment", "city", "urgency", "budget"]
_LEFT_TO_MANAGER_RE = re.compile(r",?\s*(?:размер|единицу)\s+уточнит менеджер")
CLASS_LABELS = {"HOT": "горячая", "WARM": "тёплая", "COLD": "холодная"}
CONFIRM_FIELDS = ["product_category", "product_details", "quantity", "fulfilment", "city", "urgency", "name", "company",
                  "phone"]


def deadline_value(fields: dict[str, Any], value: str) -> str:
    """The deadline in the customer's own words ("к 1 января"), not only its kind ("планирует")."""
    said = str(fields.get("deadline_text") or "").strip()
    return said or value


def summary_line(fields: dict[str, Any], rules: Rules) -> str:
    parts = [deadline_value(fields, describe_value(f, fields[f], rules.categories)) if f == "urgency"
             else describe_value(f, fields[f], rules.categories) for f in SUMMARY_FIELDS if fields.get(f)]
    return "; ".join(parts)


FIELD_LABELS_KK = {"product_category": "Материал түрі", "product_details": "Материал", "quantity": "Көлемі",
                   "fulfilment": "Алу тәсілі", "city": "Қала", "urgency": "Мерзімі", "name": "Аты",
                   "company": "Компания", "phone": "Телефон"}


VALUE_LABELS_KK = {"today": "бүгін", "this_week": "осы аптада", "planning": "кейінірек", "delivery": "жеткізу",
                   "pickup": "өзіңіз алып кетесіз"}


def confirmation_text(fields: dict[str, Any], rules: Rules, language: str = "ru") -> str:
    labels = FIELD_LABELS_KK if language == "kk" else FIELD_LABELS_RU
    lines = [rules.msg("confirm_intro", language)]
    for f in CONFIRM_FIELDS:
        if fields.get(f):
            value = describe_value(f, fields[f], {**rules.categories, **rules.categories_kk} if language == "kk" else rules.categories)
            if language == "kk" and f in ("urgency", "fulfilment"):
                value = VALUE_LABELS_KK.get(str(fields[f]), value)
            if f == "urgency":
                value = deadline_value(fields, value)
            if language == "kk":
                value = value.replace("размер уточнит менеджер", "өлшемін менеджер нақтылайды").replace("единицу уточнит менеджер", "өлшем бірлігін менеджер нақтылайды").replace(
                    "не знает, уточнит менеджер", "менеджер нақтылайды").replace("уточнит менеджер", "менеджер нақтылайды")
            lines.append(f"{labels.get(f, FIELD_LABELS_RU[f])}: {value}")
    if fields.get("wishes"):
        lines.append(f"{'Тілегіңіз' if language == 'kk' else 'Пожелания'}: {fields['wishes']}")
    lines.append(rules.msg("confirm_question", language))
    return "\n".join(lines)


def short_line(fields: dict[str, Any], rules: Rules) -> str:
    """What the manager reads first: "Пеноплекс 50 мм, 20 листов, Караганда"."""
    what = str(fields.get("product_details") or "") or rules.categories.get(fields.get("product_category") or "", "").split(":")[0]
    what = _LEFT_TO_MANAGER_RE.sub("", what)  # "Пеноплекс, размер уточнит менеджер": the product stays
    parts = [what[:70], str(fields.get("quantity") or "")[:40], str(fields.get("city") or "")]
    return ", ".join(p for p in parts if p and "уточнит менеджер" not in p)


def item_label(fields: dict[str, Any], rules: Rules) -> str:
    named = _LEFT_TO_MANAGER_RE.sub("", str(fields.get("product_details") or "")).strip()
    if named and "уточнит менеджер" not in named:
        return named
    if fields.get("product_category"):
        return rules.categories.get(fields["product_category"], "товар").lower()
    return "наш товар"


def transcript(messages: list[tuple[str, str]], limit: int = 20) -> str:
    rows = []
    for direction, text in messages[-limit:]:
        who = "Клиент" if direction == "in" else "Агент"
        rows.append(f"{who}: {text}")
    return "\n".join(rows)


def lead_card(*, key: str, channel: str, fields: dict[str, Any], qualification: str, missing: list[str],
              rules: Rules, messages: list[tuple[str, str]], chat_link: str | None = None,
              stage: str = "") -> LeadCard:
    category = rules.categories.get(fields.get("product_category") or "", "Заявка")
    source = CHANNEL_LABELS.get(channel, channel)
    return LeadCard(
        key=key,
        title=f"{source}: {category} ({qualification})",
        qualification=qualification,
        name=None if "уточнит менеджер" in str(fields.get("name") or "") else fields.get("name") or None,
        phone=fields.get("phone") or None,
        city=fields.get("city") or None,
        summary=summary_line(fields, rules),
        missing=[FIELD_LABELS_RU.get(m, m) for m in missing],
        source=channel,
        chat_link=chat_link,
        transcript=transcript(messages),
        short=short_line(fields, rules),
        fields={k: fields.get(k) for k in [*LEAD_FIELDS, "deadline_text", "asks_terms", "wishes"] if fields.get(k)},
        stage=stage,
    )


def manager_note(card: LeadCard, reason: str | None = None) -> str:
    head = f"Новый лид {card.qualification}" if reason is None else f"Нужен менеджер ({reason_label(reason)})"
    if reason == "started":
        head = f"Новый клиент пишет, бот собирает заявку ({card.qualification})"
    if reason == "updated":
        head = f"Заявка обновилась ({card.qualification}): " + (
            "есть телефон, можно звонить" if card.phone else
            "клиент готов купить" if card.qualification == "HOT" else "новые данные от клиента")
    if reason == "crm_down":
        head = f"Заявка ({card.qualification}), CRM не отвечает"
    parts = [head, card.title]
    if card.name:
        parts.append(f"Имя: {card.name}")
    if card.fields.get("company"):
        parts.append(f"Компания: {card.fields['company']}")
    if card.phone:
        parts.append(f"Телефон: {card.phone}")
    if card.summary:
        parts.append(f"Кратко: {card.summary}")
    if card.fields.get("asks_terms"):
        parts.append(f"Условия: {card.fields['asks_terms']}")
    if card.fields.get("wishes"):
        parts.append(f"Пожелания: {card.fields['wishes']}")
    if card.missing:
        parts.append(f"Не хватает: {', '.join(card.missing)}")
    if card.key.count(":") >= 2:
        parts.append(f"Ответить: /r {card.key.rsplit(':', 1)[1]} <текст>")
    return "\n".join(parts)


REASON_LABELS = {
    "customer_request": "клиент просит менеджера",
    "complaint": "жалоба",
    "out_of_scope": "вопрос вне компетенции агента",
    "model_needs_human": "агент не может ответить сам",
    "misunderstanding": "агент не понимает клиента",
    "invalid_output": "ошибка формата ответа модели",
    "llm_unavailable": "модель недоступна",
    "customer_message": "новое сообщение в чате на ручной обработке",
    "manager_reply": "менеджер ответил клиенту через бота",
    "manager_in_app": "менеджер ответил клиенту из приложения WhatsApp Business",
    "attachment": "клиент прислал файл или фото (спецификация, проект)",
    "urgent_unknown": "срочная заявка, клиент не знает параметры",
    "no_answer": "клиент не ответил на вопросы, нужен звонок или сообщение",
    "off_list": "товара нет в прайсе, решает менеджер",
}


def reason_label(reason: str) -> str:
    return REASON_LABELS.get(reason, reason)
