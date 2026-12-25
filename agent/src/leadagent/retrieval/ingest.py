"""Knowledge-base update pipeline (docs/07, section 7.10).

parse -> validate -> normalize -> chunk -> embed -> write to a new collection
-> smoke test -> switch the alias. A bad file never touches the live version.
"""

from __future__ import annotations

import csv
import hashlib
import io
import logging
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

from leadagent.retrieval.embed import Embedder
from leadagent.retrieval.store import KnowledgeStore

log = logging.getLogger(__name__)

COLLECTION_PREFIX = "kb_v"
HEADER_ALIASES = {
    "name": "name", "наименование": "name", "название": "name", "товар": "name",
    "category": "category", "категория": "category",
    "price": "price", "цена": "price", "цена, тг": "price",
    "unit": "unit", "ед": "unit", "ед.": "unit", "единица": "unit",
    "in_stock": "in_stock", "наличие": "in_stock", "остаток": "in_stock",
    "sku": "sku", "артикул": "sku",
    "brand": "brand", "бренд": "brand", "производитель": "brand",
    "description": "description", "описание": "description",
}
REQUIRED_COLUMNS = ["name", "category", "price"]  # unit defaults to "шт"; stock may be unknown
YES = {"да", "есть", "yes", "true", "1", "в наличии", "+"}
NO = {"нет", "no", "false", "0", "под заказ", "-", ""}


@dataclass
class Doc:
    id: str
    kind: str  # "product" | "faq"
    text: str
    payload: dict[str, Any]


@dataclass
class IngestReport:
    ok: bool
    collection: str | None = None
    products: int = 0
    faq: int = 0
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    smoke_passed: int = 0
    smoke_total: int = 0
    sources: list[dict[str, str]] = field(default_factory=list)
    removed_collections: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


# ----------------------------------------------------------------------------- parsing


def _format_price(value: float) -> str:
    if value == int(value):
        return f"{int(value):,}".replace(",", " ")
    return f"{value:,.2f}".replace(",", " ")


def _parse_price(raw: Any) -> float | None:
    if raw is None:
        return None
    if isinstance(raw, int | float):
        return float(raw)
    s = re.sub(r"[^\d,.\-]", "", str(raw)).replace(",", ".")
    if s.count(".") > 1:
        head, _, tail = s.rpartition(".")
        s = head.replace(".", "") + "." + tail
    try:
        return float(s)
    except ValueError:
        return None


def _parse_stock(raw: Any) -> bool | None:
    if isinstance(raw, bool):
        return raw
    if isinstance(raw, int | float):
        return raw > 0
    s = str(raw or "").strip().lower()
    if s in YES:
        return True
    if s in NO:
        return False
    try:
        return float(s.replace(",", ".")) > 0
    except ValueError:
        return None


def _rows_from_csv(data: bytes) -> list[dict[str, Any]]:
    text = data.decode("utf-8-sig")
    dialect = csv.Sniffer().sniff(text[:2048], delimiters=",;\t")
    return list(csv.DictReader(io.StringIO(text), dialect=dialect))


def _rows_from_xlsx(path: Path) -> list[dict[str, Any]]:
    from openpyxl import load_workbook

    wb = load_workbook(path, read_only=True, data_only=True)
    ws = wb.worksheets[0]
    rows = list(ws.iter_rows(values_only=True))
    wb.close()
    if not rows:
        return []
    header = [str(h or "").strip() for h in rows[0]]
    return [dict(zip(header, r, strict=False)) for r in rows[1:] if any(v not in (None, "") for v in r)]


def _canon(row: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in row.items():
        name = HEADER_ALIASES.get(str(key or "").strip().lower())
        if name:
            out[name] = value.strip() if isinstance(value, str) else value
    return out


def parse_price_list(path: Path, categories: dict[str, str], report: IngestReport) -> list[Doc]:
    rows = _rows_from_xlsx(path) if path.suffix.lower() == ".xlsx" else _rows_from_csv(path.read_bytes())
    if not rows:
        report.errors.append(f"{path.name}: file is empty")
        return []
    canon_rows = [_canon(r) for r in rows]
    missing = [c for c in REQUIRED_COLUMNS if c not in canon_rows[0]]
    if missing:
        report.errors.append(f"{path.name}: missing columns {missing}")
        return []
    label_to_key = {v.lower(): k for k, v in categories.items()}
    seen: set[str] = set()
    docs: list[Doc] = []
    for i, row in enumerate(canon_rows, start=2):
        name = str(row.get("name") or "").strip()
        if not name:
            report.errors.append(f"{path.name}:{i}: empty name")
            continue
        key = name.lower()
        if key in seen:
            report.errors.append(f"{path.name}:{i}: duplicate product '{name}'")
            continue
        seen.add(key)
        price = _parse_price(row.get("price"))
        if price is None or price <= 0:
            report.errors.append(f"{path.name}:{i}: price must be a number above 0 for '{name}'")
            continue
        stock: bool | None = None
        if "in_stock" in row:
            stock = _parse_stock(row.get("in_stock"))
            if stock is None:
                report.errors.append(f"{path.name}:{i}: cannot read stock value '{row.get('in_stock')}'")
                continue
        cat_raw = str(row.get("category") or "").strip()
        category = cat_raw if cat_raw in categories else label_to_key.get(cat_raw.lower())
        if category is None:
            report.warnings.append(f"{path.name}:{i}: unknown category '{cat_raw}', saved as 'other'")
            category = "other"
        unit = str(row.get("unit") or "шт").strip()
        parts = [
            f"{name}.",
            f"Категория: {categories.get(category, category)}.",
            f"Цена: {_format_price(price)} тг за {unit}.",
            "Наличие: " + ("уточняйте у менеджера." if stock is None else ("в наличии." if stock else "под заказ.")),
        ]
        if row.get("sku"):
            parts.append(f"Артикул: {row['sku']}.")
        if row.get("brand"):
            parts.append(f"Производитель: {row['brand']}.")
        if row.get("description"):
            parts.append(str(row["description"]).strip())
        sku = str(row.get("sku") or "").strip()
        doc_id = f"product:{sku or hashlib.sha1(key.encode(), usedforsecurity=False).hexdigest()[:12]}"
        docs.append(Doc(
            id=doc_id, kind="product", text=" ".join(parts),
            payload={"kind": "product", "name": name, "category": category, "price": price,
                     "unit": unit, "in_stock": stock, "source": path.name},
        ))
    return docs


def parse_faq(path: Path, report: IngestReport) -> list[Doc]:
    text = path.read_text(encoding="utf-8")
    sections = re.split(r"^##\s+", text, flags=re.MULTILINE)[1:]
    docs = []
    for sec in sections:
        title, _, body = sec.partition("\n")
        title, body = title.strip(), body.strip()
        if not title or not body:
            report.warnings.append(f"{path.name}: empty section '{title[:40]}'")
            continue
        doc_id = "faq:" + hashlib.sha1(title.lower().encode(), usedforsecurity=False).hexdigest()[:12]
        docs.append(Doc(id=doc_id, kind="faq", text=f"Вопрос: {title}\nОтвет: {body}",
                        payload={"kind": "faq", "title": title, "source": path.name}))
    if not docs:
        report.errors.append(f"{path.name}: no '## question' sections found")
    return docs


def load_sources(kb_dir: Path, categories: dict[str, str], report: IngestReport) -> list[Doc]:
    docs: list[Doc] = []
    # README.md and files starting with "_", "." or "~$" (Excel lock files) are notes, not data.
    files = sorted(p for p in kb_dir.iterdir()
                   if p.is_file() and p.suffix.lower() in {".csv", ".xlsx", ".md"}
                   and p.name.lower() != "readme.md" and not p.name.startswith(("_", ".", "~$")))
    if not files:
        report.errors.append(f"no .csv, .xlsx or .md files in {kb_dir}")
    for path in files:
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        report.sources.append({"source": path.name, "checksum": digest})
        if path.suffix.lower() == ".md":
            got = parse_faq(path, report)
            report.faq += len(got)
        else:
            got = parse_price_list(path, categories, report)
            report.products += len(got)
        docs.extend(got)
    ids = [d.id for d in docs]
    if len(ids) != len(set(ids)):
        report.errors.append("duplicate document ids (same SKU in two files?)")
    return docs


# ----------------------------------------------------------------------------- pipeline


def _smoke_cases(kb_dir: Path, docs: list[Doc]) -> list[tuple[str, str]]:
    """Pairs (question, expected text fragment). From smoke.yaml if present."""
    smoke_file = kb_dir / "smoke.yaml"
    if smoke_file.exists():
        items = yaml.safe_load(smoke_file.read_text(encoding="utf-8")) or []
        return [(str(i["q"]), str(i["expect"])) for i in items]
    products = [d for d in docs if d.kind == "product"][:10]
    return [(d.payload["name"], d.payload["name"]) for d in products]


async def ingest(
    kb_dir: str | Path,
    store: KnowledgeStore,
    embedder: Embedder,
    *,
    alias: str,
    categories: dict[str, str],
    top_k: int = 3,
    min_pass_rate: float = 0.8,
    keep_versions: int = 2,
    version: str | None = None,
) -> IngestReport:
    kb_path = Path(kb_dir)
    report = IngestReport(ok=False)
    if not kb_path.is_dir():
        report.errors.append(f"{kb_path} is not a folder")
        return report
    docs = load_sources(kb_path, categories, report)
    if report.errors:
        log.warning("knowledge base not updated: %s", report.errors[:5])
        return report

    version = version or datetime.now().strftime("%Y%m%d%H%M%S")
    collection = f"{COLLECTION_PREFIX}{version}"
    vectors = await embedder.embed([d.text for d in docs])
    await store.create_collection(collection, len(vectors[0]))
    await store.upsert(collection, [(d.id, v, {**d.payload, "text": d.text}) for d, v in zip(docs, vectors, strict=True)])

    cases = _smoke_cases(kb_path, docs)
    passed = 0
    for question, expected in cases:
        qvec = (await embedder.embed([question]))[0]
        hits = await store.search(collection, qvec, top_k)
        if any(expected.lower() in h.text.lower() for h in hits):
            passed += 1
        else:
            report.warnings.append(f"smoke test missed: '{question}'")
    report.smoke_passed, report.smoke_total = passed, len(cases)
    if cases and passed / len(cases) < min_pass_rate:
        report.errors.append(f"smoke test {passed}/{len(cases)} below {min_pass_rate:.0%}; live version kept")
        await store.delete_collection(collection)
        return report

    await store.switch_alias(alias, collection)
    report.collection = collection
    report.ok = True

    versions = await store.collections(COLLECTION_PREFIX)
    for old in versions[:-keep_versions] if keep_versions > 0 else []:
        if old != collection:
            await store.delete_collection(old)
            report.removed_collections.append(old)
    log.info("knowledge base %s is live: %d products, %d FAQ", collection, report.products, report.faq)
    return report
