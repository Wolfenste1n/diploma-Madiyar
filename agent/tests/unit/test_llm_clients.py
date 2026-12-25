"""Tests for the Ollama chat client and the embedding client (HTTP mocked)."""

from __future__ import annotations

import json

import httpx
import pytest
import respx

from leadagent.llm.base import ChatMessage
from leadagent.llm.ollama import OllamaClient
from leadagent.retrieval.embed import EmbeddingError, OllamaEmbedder


def body(call: respx.models.Call) -> dict:
    return json.loads(call.request.content)



@respx.mock
async def test_ollama_chat_request_and_result() -> None:
    route = respx.post("http://gpu:11434/api/chat").mock(return_value=httpx.Response(200, json={
        "model": "qwen2.5:3b", "message": {"role": "assistant", "content": "{\"reply\": \"Привет\"}"},
        "prompt_eval_count": 812, "eval_count": 64, "eval_duration": 1_600_000_000}))
    client = OllamaClient("http://gpu:11434/", "qwen2.5:3b", num_ctx=4096, num_predict=320, think=False)
    res = await client.generate([ChatMessage("user", "x")], {"type": "object"}, timeout_s=5)
    assert res.ok and res.tokens_in == 812 and res.tokens_out == 64
    sent = body(route.calls[0])
    assert sent["stream"] is False and sent["format"] == {"type": "object"}
    assert sent["options"]["num_ctx"] == 4096 and sent["options"]["num_predict"] == 320
    assert sent["keep_alive"] == "24h" and sent["think"] is False


@respx.mock
async def test_every_answer_names_the_exact_model() -> None:
    respx.post("http://gpu:11434/api/chat").mock(return_value=httpx.Response(200, json={"model": "m", "message": {"content": "{}"}}))
    tags = respx.get("http://gpu:11434/api/tags").mock(side_effect=[httpx.ConnectError("busy"), httpx.Response(200, json={"models": [
        {"name": "m", "digest": "sha-9"}]})])
    client = OllamaClient("http://gpu:11434", "m")
    assert [(await client.generate([], None, 1)).digest for _ in range(3)] == [None, "sha-9", "sha-9"] and tags.call_count == 2


@respx.mock
async def test_ollama_timeout_and_http_error() -> None:
    respx.post("http://gpu:11434/api/chat").mock(side_effect=[httpx.ReadTimeout("slow"),
                                                             httpx.Response(500, text="out of memory")])
    client = OllamaClient("http://gpu:11434", "m")
    assert (await client.generate([], None, 1)).error == "timeout"
    res = await client.generate([], None, 1)
    assert res.error and "500" in res.error and "out of memory" in res.error


@respx.mock
async def test_ollama_health_and_digest() -> None:
    respx.get("http://gpu:11434/api/tags").mock(return_value=httpx.Response(200, json={"models": [
        {"name": "bge-m3:latest", "digest": "aaa"}, {"name": "qwen2.5:3b", "digest": "sha-123"}]}))
    client = OllamaClient("http://gpu:11434", "qwen2.5:3b")
    assert (await client.health()) == {"status": "ok", "model": "qwen2.5:3b", "digest": "sha-123"}
    missing = OllamaClient("http://gpu:11434", "llama3.2:3b")
    assert (await missing.health())["status"] == "down"


@respx.mock
async def test_embedder_runs_on_cpu_in_batches() -> None:
    route = respx.post("http://srv:11434/api/embed").mock(side_effect=lambda req: httpx.Response(
        200, json={"embeddings": [[0.1, 0.2]] * len(json.loads(req.content)["input"])}))
    emb = OllamaEmbedder("http://srv:11434", batch_size=2, on_cpu=True)
    vecs = await emb.embed(["a", "b", "c"])
    assert len(vecs) == 3 and route.call_count == 2 and emb.dim == 2
    assert body(route.calls[0])["options"] == {"num_gpu": 0}


@respx.mock
async def test_embedder_error() -> None:
    respx.post("http://srv:11434/api/embed").mock(return_value=httpx.Response(404, text="model not found"))
    with pytest.raises(EmbeddingError, match="404"):
        await OllamaEmbedder("http://srv:11434").embed(["a"])
