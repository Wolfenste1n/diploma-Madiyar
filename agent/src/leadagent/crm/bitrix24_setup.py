"""One-time setup of a Bitrix24 portal, so that a deal of the agent is easy to read: `leadagent bitrix-setup`.

- fields of the request ("Что нужно", "Объём", "Город", ...) instead of one long comment;
- stages of the default pipeline named after what the manager does next;
- the same layout of the deal card for everybody: the request, the customer, the rest.

It can be run again: what exists is not created twice, the values of the deals are not touched.
"""

from __future__ import annotations

from typing import Any

from leadagent.crm.base import CRMError

# Field of the deal -> label. The adapter fills those that exist in the portal.
FIELDS = {
    "UF_CRM_LA_CLASS": "Класс заявки",
    "UF_CRM_LA_PRODUCT": "Что нужно",
    "UF_CRM_LA_QUANTITY": "Объём",
    "UF_CRM_LA_CITY": "Город",
    "UF_CRM_LA_DEADLINE": "Срок",
    "UF_CRM_LA_COMPANY": "Компания клиента",
    "UF_CRM_LA_TERMS": "Просит (счёт, договор, условия)",
    "UF_CRM_LA_MISSING": "Чего не хватает",
    "UF_CRM_LA_CHANNEL": "Откуда пришёл",
}
STAGES = {
    "NEW": "Бот собирает заявку",
    "PREPARATION": "Заявка готова: позвонить",
    "PREPAYMENT_INVOICE": "КП отправлено",
    "EXECUTING": "Счёт и отгрузка",
    "FINAL_INVOICE": "Ждём оплату",
    "WON": "Продано",
    "LOSE": "Отказ",
}
LAYOUT = [
    ("request", "Заявка", ["UF_CRM_LA_CLASS", "UF_CRM_LA_PRODUCT", "UF_CRM_LA_QUANTITY", "UF_CRM_LA_CITY", "UF_CRM_LA_DEADLINE",
                             "UF_CRM_LA_TERMS", "UF_CRM_LA_MISSING"]),
    ("customer", "Клиент", ["CLIENT", "UF_CRM_LA_COMPANY", "UF_CRM_LA_CHANNEL"]),
    ("work", "Сделка", ["STAGE_ID", "OPPORTUNITY_WITH_CURRENCY", "ASSIGNED_BY_ID", "COMMENTS"]),
]


async def setup_portal(crm: Any, *, stages: bool = True, layout: bool = True) -> list[str]:
    """Returns what was done, one line each. crm: Bitrix24CRM."""
    done: list[str] = []
    existing = {f["FIELD_NAME"] for f in await crm.call("crm.deal.userfield.list", {}) or []}
    for sort, (name, label) in enumerate(FIELDS.items(), 1):
        if name in existing:
            continue
        text = {"ru": label}
        await crm.call("crm.deal.userfield.add", {"fields": {
            "FIELD_NAME": name.removeprefix("UF_CRM_"), "USER_TYPE_ID": "string", "XML_ID": name, "SORT": sort * 10, "SHOW_IN_LIST": "Y",
            "SHOW_FILTER": "Y", "EDIT_FORM_LABEL": text, "LIST_COLUMN_LABEL": text, "LIST_FILTER_LABEL": text}})
        done.append(f"поле «{label}»")
    if stages:
        for row in await crm.call("crm.status.list", {"filter": {"ENTITY_ID": "DEAL_STAGE"}}) or []:
            wanted = STAGES.get(row["STATUS_ID"])
            if wanted and row["NAME"] != wanted:
                await crm.call("crm.status.update", {"id": row["ID"], "fields": {"NAME": wanted}})
                done.append(f"стадия «{row['NAME']}» → «{wanted}»")
    if layout:
        data = [{"name": name, "title": title, "type": "section",
                 "elements": [{"name": e, "optionFlags": 1} for e in elements]} for name, title, elements in LAYOUT]
        params = {"scope": "C", "extras": {"dealCategoryId": 0}, "data": data}
        try:
            await crm.call("crm.deal.details.configuration.set", params)
            await crm.call("crm.deal.details.configuration.forceCommonScopeForAll", {"extras": {"dealCategoryId": 0}})
            done.append("вид карточки сделки")
        except CRMError as exc:
            done.append(f"вид карточки не изменён: {exc}")
    return done
