#!/usr/bin/env python3
"""Takes away parts of a running demo stack and checks that no message is lost or answered twice (docs/21).

Only for a stack made by deploy/new_client.sh with the mock CRM: containers are killed. The messages go the way of a
messenger: stored, put on the queue, answered by the worker. The model is reached through a small relay container, so
that it can be "lost" without touching Ollama on the host. In clients/<name>/.env:
    LLM_BASE_URL=http://la-<name>-llm.internal:11434     (Ollama refuses other host names)
    python3 scripts/failure_rehearsal.py demo
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from demo_rehearsal import ROOT, Stack  # noqa: E402

# Runs inside the api container.
SEND = """
import asyncio, sys
from leadagent.channels.base import InboundMessage
from leadagent.config import get_settings
from leadagent.container import build_container
from leadagent.core.service import accept_inbound
async def main():
    c = build_container(get_settings())
    try:
        await accept_inbound(c.sessionmaker, c.queue, InboundMessage(channel="test", chat_id=sys.argv[1], message_id=sys.argv[2], text=sys.argv[3], name="demo"))
    finally:
        await c.close()
asyncio.run(main())
"""
READ = """
import asyncio, json, sys
from sqlalchemy import select
from leadagent.config import get_settings
from leadagent.container import build_container
from leadagent.db.models import Contact, Conversation, Lead, Message
async def main():
    c = build_container(get_settings())
    try:
        async with c.sessionmaker() as s:
            conv = (await s.execute(select(Conversation).join(Contact).where(Contact.external_chat_id == sys.argv[1]))).scalar_one_or_none()
            if conv is None:
                print("{}"); return
            rows = (await s.execute(select(Message).where(Message.conversation_id == conv.id).order_by(Message.created_at))).scalars().all()
            lead = (await s.execute(select(Lead).where(Lead.conversation_id == conv.id))).scalars().first()
            print(json.dumps({"state": conv.state, "fields": lead.fields if lead else {},
                              "waiting": sum(m.direction == "in" and m.processed_at is None for m in rows),
                              "in": [m.body for m in rows if m.direction == "in"], "out": [m.body for m in rows if m.direction == "out"]}, ensure_ascii=False))
    finally:
        await c.close()
asyncio.run(main())
"""


class Demo(Stack):
    def docker(self, *command: str) -> None:
        subprocess.run(["docker", *command], check=True, capture_output=True)

    def box(self, service: str) -> str:
        return f"la-{self.name}-{service}" + ("" if service == "llm" else "-1")

    def kill(self, *services: str) -> None:
        self.docker("kill", *map(self.box, services))

    def start(self, *services: str) -> None:
        self.docker("start", *map(self.box, services))

    def send(self, chat: str, text: str) -> None:
        self.run("python", "-c", SEND, chat, uuid.uuid4().hex, text)

    def chat(self, chat: str) -> dict[str, Any]:
        output = self.run("python", "-c", READ, chat).strip()
        return dict(json.loads(output.splitlines()[-1])) if output else {}

    def wait(self, chat: str, replies: int, limit: float = 90) -> dict[str, Any]:
        """The chat as soon as it has this many replies and nothing waits, or its state after the limit."""
        end = time.monotonic() + limit
        while True:
            now = self.chat(chat)
            if (len(now.get("out", [])) >= replies and not now.get("waiting")) or time.monotonic() > end:
                return now
            time.sleep(1)


FIRST, SECOND = "Нужен пеноплекс 50 мм, 30 листов", "Караганда"


def begin(d: Demo) -> tuple[str, int]:
    """A dialogue with one answered message; the number of messages the agent has sent."""
    chat = f"fail-{uuid.uuid4().hex[:8]}"
    d.send(chat, FIRST)
    return chat, len(d.wait(chat, 1).get("out", []))


def settled(d: Demo, chat: str, replies: int, **fields: str) -> dict[str, bool]:
    now = d.wait(chat, replies)
    time.sleep(8)  # a second reply to the same message would come now
    now = d.chat(chat)
    out = now.get("out", [])
    return {"answered": len(out) >= replies, "answered once": len(out) <= replies, "nothing waits": now.get("waiting") == 0,
            **{f"card: {k}": v in str(now.get("fields", {}).get(k)) for k, v in fields.items()}}


CARD = {"product_details": "50", "quantity": "30", "city": "Караганда"}


def worker_killed(d: Demo) -> dict[str, bool]:
    chat, sent = begin(d)
    d.send(chat, "Доставка в Караганду, а чем пеноплекс лучше пенопласта?")
    time.sleep(3)  # the model is writing
    d.kill("worker")
    lost = d.chat(chat).get("waiting") == 1
    d.start("worker")
    return {"killed before the reply": lost, **settled(d, chat, sent + 1, **CARD)}


def all_killed(d: Demo) -> dict[str, bool]:
    chat, sent = begin(d)
    d.send(chat, SECOND)
    d.wait(chat, sent + 1)
    boxes = ("worker", "api", "qdrant", "redis", "postgres")
    d.kill(*boxes)
    d.start("postgres", "redis", "qdrant")
    time.sleep(8)
    d.start("api", "worker")
    time.sleep(8)
    d.send(chat, "на следующей неделе")
    return settled(d, chat, sent + 2, **CARD, deadline_text="на следующей неделе")


def without(service: str, back: float = 5) -> Callable[[Demo], dict[str, bool]]:
    """The service is away when the message comes and returns later."""
    def case(d: Demo) -> dict[str, bool]:
        chat, sent = begin(d)
        d.kill(service)
        time.sleep(1)
        d.send(chat, "Караганда, а какая у него плотность?")
        time.sleep(back)
        d.start(service)
        time.sleep(3)
        result = settled(d, chat, sent + 1, **CARD)
        later, before = begin(d)
        return {**result, "the next customer is answered": before >= 1 and d.chat(later)["state"] == "Collecting"}
    return case


def model_away(d: Demo) -> dict[str, bool]:
    chat, sent = begin(d)
    d.kill("llm")
    d.send(chat, "Караганда, а какая у него плотность?")
    now = d.wait(chat, sent + 1)
    result = {"told that a manager answers": "менеджер" in (now["out"][-1] or "").lower(), "handed over": now["state"] == "Handoff",
              "the card is kept": "50" in str(now["fields"].get("product_details"))}
    d.start("llm")
    time.sleep(2)
    later, _ = begin(d)
    return {**result, "the next customer is answered": d.chat(later)["state"] == "Collecting"}


def two_customers(d: Demo) -> dict[str, bool]:
    one, two = (f"fail-{uuid.uuid4().hex[:8]}" for _ in range(2))
    said = {one: ["Нужен пеноплекс 50 мм, 30 листов", "Караганда", "на следующей неделе"],
            two: ["Нужна минвата 100 мм, 12 пачек", "Астана", "через месяц"]}
    for turn in range(3):
        for chat, texts in said.items():
            d.send(chat, texts[turn])
        for chat in said:
            d.wait(chat, turn + 1)
    a, b = d.chat(one), d.chat(two)
    return {"first card": all(x in json.dumps(a["fields"], ensure_ascii=False) for x in ("50", "30", "Караганда")),
            "second card": all(x in json.dumps(b["fields"], ensure_ascii=False) for x in ("100", "12", "Астана")),
            "cards are not mixed": "Астана" not in json.dumps(a, ensure_ascii=False) and "Караганда" not in json.dumps(b["fields"], ensure_ascii=False),
            "nothing waits": a["waiting"] == b["waiting"] == 0}


CASES: dict[str, Callable[[Demo], dict[str, bool]]] = {
    "the worker is killed while it answers": worker_killed,
    "the whole stack is switched off in a dialogue": all_killed,
    "the model does not answer": model_away,
    "the queue is away when a message comes": without("redis"),
    "the knowledge base is away": without("qdrant"),
    "the database is away while the model writes": lambda d: database(d),
    "two customers at the same time": two_customers,
}


def database(d: Demo) -> dict[str, bool]:
    chat, sent = begin(d)
    d.send(chat, "Доставка в Караганду, а чем пеноплекс лучше пенопласта?")
    time.sleep(3)
    d.kill("postgres")
    time.sleep(6)
    d.start("postgres")
    time.sleep(5)
    return settled(d, chat, sent + 1, **CARD)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("client")
    parser.add_argument("--only", help="a part of the name of one case")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    d, results = Demo(args.client), []
    if f"{d.box('llm')}.internal" not in d.env.get("LLM_BASE_URL", ""):
        sys.exit(f"set LLM_BASE_URL=http://{d.box('llm')}.internal:11434 in clients/{args.client}/.env")
    subprocess.run(["docker", "rm", "-f", d.box("llm")], capture_output=True, check=False)
    d.docker("run", "-d", "--name", d.box("llm"), "--network", f"la-{args.client}_default",
             "--network-alias", f"{d.box('llm')}.internal", "--add-host", "host.docker.internal:host-gateway",
             "alpine/socat", "TCP-LISTEN:11434,fork,reuseaddr", "TCP:host.docker.internal:11434")
    for name, case in CASES.items():
        if args.only and args.only not in name:
            continue
        started = time.monotonic()
        try:
            checks = case(d)
        except Exception as exc:
            checks = {f"stopped with {exc.__class__.__name__}: {exc}": False}
        failed = [k for k, ok in checks.items() if not ok]
        results.append({"case": name, "checks": checks, "seconds": round(time.monotonic() - started)})
        print(f"{'ok    ' if not failed else 'FAILED'} {name}" + (f": {failed}" if failed else ""), flush=True)
    if args.out:
        args.out.write_text(json.dumps(results, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return int(any(not all(r["checks"].values()) for r in results))


if __name__ == "__main__":
    assert ROOT.is_dir()
    raise SystemExit(main())
