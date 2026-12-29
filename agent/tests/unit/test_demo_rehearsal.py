"""Defects found by the demonstration of 12 steps on a separate stack, and the settings of a new client (DIP-70)."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from leadagent.core.rules import Rules
from leadagent.llm.scripted import make_output
from tests.conftest import say
from tests.unit.test_context import Shop, seller, shop  # noqa: F401

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize(("text", "model", "quantity"), [
    ("200", "200 м³", "200"), ("200", "200 м3/м2", "200"), ("примерно 200", "200 листов", "200"), ("1 200", "1200 м²", "1200"),
    ("200 листов", "200 листов", "200 листов"), ("200 дана", "200 дана", "200 дана"), ("200 плит", "200 плит", "200 плит")])
async def test_unit_the_customer_did_not_say(seller: Shop, text: str, model: str, quantity: str) -> None:  # noqa: F811
    c, llm = seller
    llm.answers = [make_output("Принял.", intent="buy", product_category="xps", product_details="Пеноплекс 50 мм"),
                   make_output("Принял.", intent="buy", product_category="xps", product_details="Пеноплекс 50 мм", quantity=model)]
    await say(c, "пеноплекс 50 мм")
    r = await say(c, text)
    assert r.fields["quantity"] == quantity
    assert ("это листы" in r.reply) is quantity.isdigit()


@pytest.mark.skipif(not shutil.which("bash") or not shutil.which("openssl"), reason="needs bash and openssl")
def test_new_client_asks_for_the_unit_and_has_its_own_image(tmp_path: Path) -> None:
    for folder in ("deploy", "profiles"):
        shutil.copytree(ROOT / folder, tmp_path / folder)
    shutil.copy(ROOT / ".env.example", tmp_path / ".env.example")
    subprocess.run(["bash", "deploy/new_client.sh", "demo", "technical_insulation", "8031"], cwd=tmp_path, check=True, capture_output=True)
    rules = Rules.load(tmp_path / "clients" / "demo" / "config" / "qualification.yaml")
    assert "{n}" in rules.unit_question["ru"] and "name" in rules.required_fields and rules.model_handoff == "soft"
    assert "IMAGE_TAG=demo" in (tmp_path / "clients" / "demo" / ".env").read_text(encoding="utf-8").splitlines()
