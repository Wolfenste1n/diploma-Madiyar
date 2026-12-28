"""A stand-in for the model server, for a machine without a graphics card (GitHub Actions).

It speaks the same HTTP interface as Ollama and answers by simple rules. It says nothing about the quality of the real
model: with it one can check that the services find each other and that a request travels from the message to the card.

    python tests/integration/stand_in_ollama.py 11434
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

MODELS = {"qwen3.5:4b": "stand-in-chat", "bge-m3:latest": "stand-in-embedding", "bge-m3": "stand-in-embedding"}
DIM = 1024


def vector(text: str) -> list[float]:
    vec = [0.0] * DIM
    for word in re.findall(r"\w+", text.lower()):
        padded = f"#{word}#"
        for gram in [padded[i:i + 3] for i in range(max(1, len(padded) - 2))] + [word]:
            h = int(hashlib.md5(gram.encode(), usedforsecurity=False).hexdigest(), 16)
            vec[h % DIM] += 1.0 if (h >> 8) % 2 else -1.0
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def answer(text: str) -> dict[str, Any]:
    """The fields that are written plainly in the last message of the customer."""
    lead = dict.fromkeys(("intent", "product_category", "product_details", "quantity", "project_type", "urgency", "fulfilment", "city",
                          "budget", "name", "phone", "company"), "")
    if re.search(r"(?i)радиатор", text):
        sections = re.search(r"(?i)(\d+)\s*секц\w*", text)
        lead.update(intent="buy", product_category="radiators", product_details="алюминиевый радиатор" + (f" {sections[0]}" if sections else ""))
    if amount := re.search(r"(?i)\d+\s*(?:шт\w*|штук\w*)", text):
        lead["quantity"] = amount[0]
    if re.search(r"(?i)астан", text):
        lead["city"] = "Астана"
    if re.search(r"(?i)завтра|на\s+этой\s+неделе", text):
        lead["urgency"] = "this_week"
    return {"reply": "Принял.", "lead": lead, "qualification": "WARM", "confidence": 0.9, "understood": True, "needs_human": False}


class Handler(BaseHTTPRequestHandler):
    def _send(self, body: dict[str, Any]) -> None:
        data = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        self._send({"models": [{"name": n, "model": n, "digest": d} for n, d in MODELS.items()]})

    def do_POST(self) -> None:
        req = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        if self.path == "/api/embed":
            texts = req["input"] if isinstance(req["input"], list) else [req["input"]]
            self._send({"embeddings": [vector(t) for t in texts]})
        elif self.path == "/api/chat":
            said = re.sub(r"</?customer>", "", req["messages"][-1]["content"])
            self._send({"model": req["model"], "message": {"role": "assistant", "content": json.dumps(answer(said), ensure_ascii=False)},
                        "prompt_eval_count": 1, "eval_count": 1, "eval_duration": 1, "load_duration": 1, "total_duration": 1})
        else:
            self._send({"response": "", "done": True})

    def log_message(self, format: str, *args: Any) -> None:
        return


def serve(port: int, host: str = "0.0.0.0") -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), Handler)


if __name__ == "__main__":
    serve(int(sys.argv[1]) if len(sys.argv) > 1 else 11434).serve_forever()
