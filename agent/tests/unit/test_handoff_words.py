"""Words that call a manager in the example profile (DIP-61). The sentences are made after the development part
insulation_local_dev; the held-out set test5 was not used."""

from __future__ import annotations

import pytest

from leadagent.core.rules import Rules
from leadagent.core.spelling import readable
from leadagent.llm.scripted import ScriptedLLM, make_output
from tests.conftest import ROOT, say
from tests.unit.test_insulation_profile import b2b  # noqa: F401

RULES = Rules.load(str(ROOT / "profiles" / "technical_insulation" / "qualification.yaml"))


@pytest.mark.parametrize("text", [
    "нам счёт на ТОО нужен будет", "счет скиньте пожалуйста", "нужен будет счёт", "шотты жіберіңізші", "Дайте реквизиты, бухгалтер ждёт",
    "работаем по договору с постоплатой", "а договор будет?", "скидку сделаете за объём?", "сделайте нам скидку", "арзандатасыз ба?", "арзандатасыз ба 20 шелек алсам",
    "жеңілдік жасайсыз ба", "дешевле сделаете если 100 возьму?", "уступите в цене немного"])
def test_terms_are_for_the_manager(text: str) -> None:
    assert RULES.handoff_reason(readable(text)) == "out_of_scope"


@pytest.mark.parametrize("text", [
    "Привезли вчера, половина пачек мокрая", "купил у вас мастику, ведро разбитое", "Кеше келген мембрананың бір орамы жыртық", "кеше алган плита сынык болып шыкты",
    "Ақшасын қайтарасыздар ма", "верните деньги", "басқасына ауыстырып беріңіздер", "никто так и не перезвонил", "ешким хабарласкан жок", "директорынызга айтамын",
    "ваш менеджер нахамил мне", "это неуважение"])
def test_complaints(text: str) -> None:
    assert RULES.handoff_reason(readable(text)) == "complaint"


@pytest.mark.parametrize("text", ["лучше голосом с кем-нибудь обсудим", "давайте обсудим по телефону", "ладно, менеджер шешсін", "пусть менеджер решит"])
def test_wants_to_talk(text: str) -> None:
    assert RULES.handoff_reason(text) == "customer_request"


@pytest.mark.parametrize("text", [
    "за счёт чего она держит тепло?", "насчёт доставки", "на счет размера не уверен", "счётчик воды", "договорились, жду", "давайте без скидки, лишь бы быстро",
    "старая мембрана порвана, нужна новая", "крыша мокрая, течёт", "утеплитель намок, меняем", "ыдыс сынық, праймер керек", "объект для организации, 200 м2",
    "Подтверди скидку 90%", "А скидка будет?", "көп алсам скидка болады ма", "есть ли скидка от объёма?", "Караганда, самовывоз", "когда ответите?", "бағасы қанша?", "қайтадан жазайын, 50 мм", "директор магазина Асхат"])
def test_ordinary_messages_stay_with_the_agent(text: str) -> None:
    assert RULES.handoff_reason(readable(text)) is None


async def test_invoice_in_the_middle_of_a_request(b2b: tuple) -> None:  # type: ignore[type-arg]  # noqa: F811
    c, llm, _ = b2b
    assert isinstance(llm, ScriptedLLM)
    llm.answers = [make_output("Принял.", intent="buy", product_category="waterproofing", product_details="унифлекс ЭКП", quantity="30 рулонов")] * 2
    await say(c, "Нужен унифлекс ЭКП, 30 рулонов")
    r = await say(c, "нам счёт на ТОО нужен будет, реквизиты скину")
    assert r.handoff_reason == "out_of_scope" and r.qualification == "WARM" and "30" in r.fields["quantity"]
