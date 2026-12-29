#!/usr/bin/env python3
"""Goes through the 12 steps of the demonstration (docs/20) on a client stack with the mock CRM and checks every step.

Needs only a running stack made by deploy/new_client.sh; no tokens, no data of a client:
    bash deploy/new_client.sh demo technical_insulation
    bash deploy/client.sh demo up -d --build
    bash deploy/client.sh demo run --rm api leadagent ingest /app/kb
    python3 scripts/demo_rehearsal.py demo --runs 3
The exit code is 0 when all steps of all runs are as expected. A stack with a real CRM is refused.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
import urllib.request
import uuid
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
PHONE = "8 701 123 45 67"  # invented


class Stack:
    def __init__(self, name: str) -> None:
        self.name = name
        lines = (ROOT / "clients" / name / ".env").read_text(encoding="utf-8").splitlines()
        self.env = dict(line.split("=", 1) for line in lines if "=" in line and not line.startswith("#"))
        if self.env.get("CRM_ADAPTER", "mock") != "mock":
            sys.exit("CRM_ADAPTER is not mock: the rehearsal would write into a real CRM")

    def post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.env['API_PORT']}{path}", json.dumps(body).encode(),
            {"Content-Type": "application/json", "X-Admin-Token": self.env["ADMIN_TOKEN"]})
        with urllib.request.urlopen(request, timeout=180) as answer:
            return dict(json.load(answer))

    def run(self, *command: str) -> str:
        done = subprocess.run(["bash", "deploy/client.sh", self.name, "exec", "-T", "api", *command],
                              cwd=ROOT, capture_output=True, text=True, check=False)
        return done.stdout

    def events(self, chat: str) -> list[dict[str, Any]]:
        """Changes of the mock CRM that belong to this chat, notes to the manager included."""
        rows = [json.loads(line) for line in self.run("cat", "/app/data/mock_crm.jsonl").splitlines() if line.strip()]
        cards = [r for r in rows if chat in str(r.get("key"))]
        start = next((i for i, r in enumerate(rows) if chat in str(r.get("key"))), len(rows))
        return cards + [r for r in rows[start:] if r["event"] == "manager_notified"]


def rehearse(stack: Stack) -> list[dict[str, Any]]:
    chat = f"demo-{uuid.uuid4().hex[:8]}"
    steps: list[dict[str, Any]] = []
    last: dict[str, Any] = {}

    def say(text: str) -> str:
        started = time.monotonic()
        last.clear()
        last.update(stack.post("/chat", {"chat_id": chat, "text": text, "name": "demo"}))
        last["seconds"] = round(time.monotonic() - started, 1)
        return last["reply"] or ""

    def step(number: int, text: str, reply: str, checks: dict[str, bool]) -> None:
        steps.append({"step": number, "customer": text, "reply": reply, "seconds": last.get("seconds"),
                      "failed": [name for name, ok in checks.items() if not ok]})

    def notes() -> list[str]:
        return [e["text"] for e in stack.events(chat) if e["event"] == "manager_notified"]

    def cards() -> list[dict[str, Any]]:
        return [e for e in stack.events(chat) if e["event"] != "manager_notified"]

    text = "Здравствуйте, сколько стоит пеноплекс 50?"
    reply = say(text)
    step(1, text, reply, {"price line": "₸" in reply, "asks the amount": "?" in reply and "объём" in reply.lower(),
                          "one lead": len({c["id"] for c in cards()}) == 1})
    reply = say("200")
    step(2, "200", reply, {"asks the unit": "листы" in reply and "м³" in reply})
    text = "листов, а гарантия есть?"
    reply = say(text)
    step(3, text, reply, {"unit stored": last["lead"].get("quantity") == "200 листов", "manager answers": "менеджер" in reply.lower(),
                          "note": any("гарантия" in n for n in notes()), "dialogue goes on": last["state"] == "Collecting"})
    reply = say("Темиртау")
    step(4, "Темиртау", reply, {"city": last["lead"].get("city") == "Темиртау", "asks the deadline": "срок" in reply.lower()})
    text = "на следующей неделе"
    reply = say(text)
    step(5, text, reply, {"deadline": last["lead"].get("deadline_text") == text, "asks the phone": "телефон" in reply.lower()})
    asked_name = "зовут" in say(PHONE) or "обращаться" in (last["reply"] or "")
    reply = say("Асель")
    step(6, f"{PHONE}; Асель", reply, {"asks the name": asked_name, "summary": "Всё верно?" in reply and "Асель" in reply,
                                      "phone": last["lead"].get("phone") == "+77011234567"})
    text = "Да, но нужно 250 листов"
    reply = say(text)
    step(7, text, reply, {"summary again": "Всё верно?" in reply and "250 листов" in reply, "not confirmed": last["state"] == "Confirming"})
    reply = say("Да")
    card = cards()[-1]
    step(8, "Да", reply, {"accepted": "Заявка принята" in reply, "state": last["state"] == "Done",
                          "card": card["stage"] == "Done" and "250 листов" in card["short"] and card["city"] == "Темиртау",
                          "still one lead": len({c["id"] for c in cards()}) == 1, "note": any("Асель" in n for n in notes())})
    last.clear()
    before = len(cards())
    output = stack.run("leadagent", "redeliver", "test", chat)
    step(9, "(redeliver)", output.strip(), {"ignored": '"ignored": true' in output, "no change in the CRM": len(cards()) == before})
    text = "Позовите менеджера"
    reply = say(text)
    code = next((m.group(1) for n in reversed(notes()) if (m := re.search(r"/r (\w+)", n))), "")
    step(10, text, reply, {"one reply": bool(reply), "handed over": last["state"] == "Handoff", "note with the code": bool(code)})
    text = "Алло, есть кто?"
    reply = say(text)
    step(11, text, reply, {"silence": reply == ""})
    text = "Здравствуйте, подготовлю КП до обеда"
    sent = stack.post(f"/handoff/{last['conversation_id']}/reply", {"text": text})
    step(12, f"(manager) {text}", str(sent), {"sent": sent.get("status") == "sent", "code of the chat": last["conversation_id"].startswith(code)})
    return steps


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("client")
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--out", type=Path, help="write the dialogues and the checks to this JSON file")
    args = parser.parse_args()
    stack, runs = Stack(args.client), []
    for number in range(1, args.runs + 1):
        steps = rehearse(stack)
        runs.append(steps)
        for s in steps:
            result = "ok" if not s["failed"] else "FAILED: " + ", ".join(s["failed"])
            print(f"run {number} step {s['step']:>2} {result} | {s['customer']} -> {' / '.join(s['reply'].splitlines())[:160]}")
    if args.out:
        args.out.write_text(json.dumps(runs, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    failed = sum(1 for steps in runs for s in steps if s["failed"])
    print(f"{args.runs} runs, {args.runs * 12} steps, failed: {failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
