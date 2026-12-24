"""The beginning of the prompt must not change between turns, or the server reads it again every time."""

from __future__ import annotations

import json

import httpx
import respx

from leadagent.container import Container
from leadagent.core.engine import EngineOptions
from leadagent.core.lead_schema import output_schema, parse_model_output
from leadagent.core.prompt import trim_history
from leadagent.llm.ollama import OllamaClient
from leadagent.llm.scripted import ScriptedLLM, make_output
from tests.conftest import say


async def test_prompt_starts_the_same_on_every_turn(container: Container, llm: ScriptedLLM) -> None:
    llm.answers = [make_output("Ок", intent="buy", product_category="boilers"),
                   make_output("Принял", city="Астана"), make_output("Здравствуйте", intent="buy")]
    await say(container, "Нужен котёл 9 кВт")
    await say(container, "Астана")
    await say(container, "Сәлеметсіз бе", chat="another")
    first, second, other = llm.calls
    assert first[0].content == second[0].content == other[0].content
    assert [m.content for m in second[:-2]][:1] == [m.content for m in first[:-2]][:1]
    assert "казахском" in other[-2].content and "русском" in first[-2].content


def test_history_is_cut_in_steps() -> None:
    h = [("in", str(i)) for i in range(40)]
    assert trim_history(h[:13], 6) == h[:13]
    assert trim_history(h[:14], 6) == h[8:14]
    starts = [trim_history(h[:n], 6)[0][1] for n in range(14, 22)]
    assert set(starts) == {"8"}  # the same beginning for several turns


def test_analysis_comes_first_and_is_dropped() -> None:
    schema = output_schema(["xps"], analysis=True)
    assert next(iter(schema["properties"])) == "analysis" and "analysis" in schema["required"]
    assert "analysis" not in output_schema(["xps"])["properties"]
    raw = make_output("Принял.", intent="buy")
    out = parse_model_output(json.dumps({"analysis": "секрет", **raw}), ["xps"])
    assert out.reply == "Принял." and "секрет" not in out.model_dump_json()


async def test_analysis_never_reaches_the_customer(container: Container, llm: ScriptedLLM) -> None:
    container.engine.options = EngineOptions(analysis=True)
    raw = make_output("Какая мощность нужна?", intent="buy", product_category="boilers")
    llm.answers = [json.dumps({"analysis": "клиент хочет котёл", **raw}, ensure_ascii=False)]
    r = await say(container, "Нужен котёл")
    assert "клиент хочет" not in (r.reply or "") and "analysis:" in llm.calls[0][0].content


@respx.mock
async def test_warm_up_loads_the_model_with_the_same_options() -> None:
    gen = respx.post("http://o/api/generate").mock(return_value=httpx.Response(200, json={}))
    c = OllamaClient("http://o", "m", num_ctx=8192, num_gpu=99)
    await c.warm_up()
    assert json.loads(gen.calls[0].request.content)["options"] == c.options
    await c.close()
