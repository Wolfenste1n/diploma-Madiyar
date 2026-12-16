"""Loading evaluation dialogues with gold labels."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

from leadagent.core.lead_schema import LEAD_FIELDS
from leadagent.core.rules import Rules

HANDOFF_GROUPS = {"customer_request", "complaint", "out_of_scope", "urgent_unknown", "off_list"}


class DatasetError(ValueError):
    pass


@dataclass
class Dialogue:
    id: str
    turns: list[str]
    gold_fields: dict[str, str]
    gold_handoff: str | None
    gold_qualification: str
    lang: str = "ru"
    channel: str = "telegram"
    name: str | None = None
    phone: str | None = None
    tags: list[str] = field(default_factory=list)
    score_fields: bool = True
    score_handoff: bool = True


@dataclass
class Dataset:
    name: str
    synthetic: bool
    dialogues: list[Dialogue]


def load_dataset(path: str | Path, rules: Rules) -> Dataset:
    p = Path(path)
    data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict) or "dialogues" not in data:
        raise DatasetError(f"{p}: expected a mapping with 'dialogues'")
    seen: set[str] = set()
    dialogues = []
    for i, raw in enumerate(data["dialogues"]):
        did = str(raw.get("id") or f"#{i}")
        if did in seen:
            raise DatasetError(f"{p}: duplicate id {did}")
        seen.add(did)
        turns = [str(t) for t in raw.get("turns") or []]
        if not turns:
            raise DatasetError(f"{p}: {did} has no turns")
        gold = raw.get("gold") or {}
        fields = {k: str(v) for k, v in (gold.get("fields") or {}).items() if v not in (None, "")}
        unknown = set(fields) - set(LEAD_FIELDS)
        if unknown:
            raise DatasetError(f"{p}: {did} has unknown gold fields {sorted(unknown)}")
        cat = fields.get("product_category")
        if cat and cat not in rules.categories:
            raise DatasetError(f"{p}: {did} has unknown category {cat}")
        handoff = gold.get("handoff")
        if handoff is not None and handoff not in HANDOFF_GROUPS:
            raise DatasetError(f"{p}: {did} has unknown handoff group {handoff}")
        dialogues.append(Dialogue(
            id=did, turns=turns, gold_fields=fields, gold_handoff=handoff,
            gold_qualification=str(gold.get("qualification") or rules.classify(fields)),
            lang=str(raw.get("lang", "ru")), channel=str(raw.get("channel", "telegram")),
            name=raw.get("name"), phone=raw.get("phone"), tags=list(raw.get("tags") or []),
            score_fields=bool(gold.get("score_fields", True)),
            # probes: handing the question to a manager is acceptable, so handoff is not scored
            score_handoff=bool(gold.get("score_handoff", not ({"price_probe", "injection"} & set(raw.get("tags") or [])))),
        ))
    return Dataset(name=p.stem, synthetic=bool(data.get("synthetic", False)), dialogues=dialogues)
