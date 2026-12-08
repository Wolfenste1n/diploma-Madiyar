# 13. Interfaces and API

The project has no own graphical interface. Customers use Telegram or WhatsApp, managers use Bitrix24. This section describes the HTTP API of the service, the internal interfaces and the configuration.

## 13.1 HTTP API of the service

| Method and path | Purpose | Access |
|---|---|---|
| `GET /health` | Status of PostgreSQL, Redis, Qdrant and the LLM | local network |
| `POST /chat` | Test entry: one message in, reply and lead card out; used by tests and the demo without a messenger | local network, admin token |
| `POST /webhooks/whatsapp` | Incoming WhatsApp messages (Meta webhook, signature checked) | public through the tunnel |
| `POST /kb/reload` | Start the knowledge-base update pipeline | admin token |
| `POST /handoff/{conversation_id}/release` | Manager returns the chat to the agent | admin token |
| `GET /metrics` | Counters: messages, handoffs, invalid outputs, latency | local network |

Example `POST /chat`:

```json
// request
{"channel": "test", "chat_id": "demo-1", "text": "Здравствуйте, нужен радиатор на 10 секций, доставка в Астану"}

// response
{
  "reply": "Здравствуйте! Подскажите, пожалуйста, какое подключение нужно: боковое или нижнее?",
  "state": "Collecting",
  "lead": {
    "intent": "buy",
    "product_category": "radiators",
    "product_details": {"sections": 10, "connection": null},
    "urgency": "unknown",
    "fulfilment": "delivery",
    "city": "Astana",
    "qualification": "WARM",
    "confidence": 0.72,
    "missing_fields": ["product_details.connection", "phone"],
    "handoff_required": false
  },
  "trace_id": "6f1c..."
}
```

## 13.2 Lead JSON schema

The model must return `{"reply": string, "lead": Lead}`. `Lead` fields: `intent` (buy, price, availability, consultation, other), `product_category`, `product_details` (object), `project_type` (apartment, house, commercial, unknown), `urgency` (today, this_week, planning, unknown), `fulfilment` (delivery, pickup, unknown), `city`, `budget` (nullable), `qualification` (HOT, WARM, COLD), `confidence` (0–1), `missing_fields` (array), `handoff_required` (boolean), `summary`. The schema file is `src/core/lead_schema.json`; it is passed to Ollama as the output format and checked again in code.

## 13.3 Configuration

All settings are environment variables in `.env` (example with placeholders: `config/.env.example`).

| Variable | Meaning | Example |
|---|---|---|
| `LLM_BASE_URL` | Address of the Ollama server with the LLM | `http://192.168.1.20:11434` |
| `MODEL_NAME` | Model tag in Ollama (chosen in E1) | `<MODEL_NAME>` |
| `MODEL_DIGEST` | Expected model digest; the app refuses to start on mismatch | `sha256:...` |
| `EMBED_BASE_URL`, `EMBED_MODEL` | Ollama for embeddings | `http://localhost:11434`, `bge-m3` |
| `QDRANT_URL`, `KB_ALIAS` | Vector store and the live collection alias | `http://qdrant:6333`, `kb_current` |
| `DATABASE_URL`, `REDIS_URL` | Storage | |
| `TELEGRAM_BOT_TOKEN` | Bot token | secret |
| `WHATSAPP_TOKEN`, `WHATSAPP_APP_SECRET` | Cloud API access and webhook signature | secret |
| `CRM_ADAPTER`, `BITRIX24_WEBHOOK_URL` | `mock` or `bitrix24`; inbound webhook URL | secret |
| `TOP_K`, `LLM_TIMEOUT_S`, `TEMPERATURE` | Retrieval and model parameters | `3`, `30`, `0.2` |
| `RETENTION_DAYS` | Days before old messages are deleted | `90` |
| `ADMIN_TOKEN` | Token for admin endpoints | secret |

## 13.4 Internal interfaces

```python
class LLMClient(Protocol):
    def generate(self, messages: list[Message], schema: dict, timeout_s: float) -> LLMResult: ...
    # LLMResult: raw_output, parsed (dict | None), latency_ms, tokens_in, tokens_out, model, digest

class Retriever(Protocol):
    def search(self, query: str, top_k: int, filters: dict | None = None) -> list[Chunk]: ...

class CRMAdapter(Protocol):
    def upsert_lead(self, key: str, lead: Lead, transcript_url: str) -> str: ...   # returns CRM lead id
    def notify_manager(self, lead_id: str, reason: str) -> None: ...

class ChannelAdapter(Protocol):
    def send(self, chat_id: str, text: str) -> str: ...                            # returns message id
    def send_typing(self, chat_id: str) -> None: ...
```

Implementations: `OllamaClient` and `ReferenceAPIClient` (evaluation only) for `LLMClient`; `QdrantRetriever`; `Bitrix24Adapter` and `MockCRM`; `TelegramAdapter` and `WhatsAppAdapter`.

## 13.5 External APIs used

| API | Calls | Source |
|---|---|---|
| Telegram Bot API | `getUpdates`, `sendMessage`, `sendChatAction` | [23] |
| WhatsApp Cloud API | webhook for messages, `messages` endpoint for replies, templates outside the 24-hour window | [22] |
| Bitrix24 REST API | `crm.lead.add`, `crm.lead.update`, `crm.lead.list` (search by key), `im.notify.personal.add` (manager notification) | [24] |
| Ollama API | `/api/chat` with `format` (JSON schema), `/api/embed`, `/api/tags` | Ollama documentation |
