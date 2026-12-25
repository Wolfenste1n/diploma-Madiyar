# 13. Interfaces and API

The project has no own graphical interface except a test chat page for the administrator. Customers use Telegram or WhatsApp, managers use Bitrix24 and the commands of the Telegram bot (section 17). This section describes the HTTP API of the service, the internal interfaces and the configuration.

## 13.1 HTTP API of the service

| Method and path | Purpose | Access |
|---|---|---|
| `GET /health` | Status of the database, the queue, the LLM and the knowledge base; `?deep=true` also asks the CRM | server only |
| `GET /` | Test chat page (`DEMO_UI`) | server only; needs the admin token to write |
| `POST /chat` | Test entry: one message in, reply and lead card out; used by tests and the demo without a messenger | server only, admin token |
| `POST /webhooks/whatsapp` | Incoming WhatsApp messages (Meta webhook, signature checked) | public through the tunnel |
| `POST /kb/reload` | Start the knowledge-base update pipeline | admin token |
| `GET /conversations?state=Handoff` | Last conversations with their lead fields | admin token |
| `POST /handoff/{conversation_id}/reply` | Answer the customer as the manager | admin token |
| `POST /handoff/{conversation_id}/release` | Manager returns the chat to the agent | admin token |
| `GET /metrics?hours=24` | Conversations by state, leads by class, handoffs by reason, CRM status, valid outputs, latency, blocked replies | admin token |

The admin token is sent in the header `X-Admin-Token`. The port is published only on 127.0.0.1.

Example `POST /chat` (the text of the reply and the numbers are an illustration):

```json
// request
{"chat_id": "demo-1", "text": "Здравствуйте, нужен радиатор на 10 секций, доставка в Астану"}

// response
{
  "reply": "Здравствуйте! Вам отвечает виртуальный помощник. Какие параметры радиатора нужны?",
  "state": "Collecting",
  "ask_phone": false,
  "lead": {"intent": "buy", "product_category": "radiators", "product_details": "радиатор 10 секций",
           "fulfilment": "delivery", "city": "Астана"},
  "qualification": "WARM",
  "missing_fields": ["phone"],
  "handoff_reason": null,
  "flags": [],
  "conversation_id": "0b7e…",
  "trace_id": "6f1c…",
  "latency_ms": 4200
}
```

## 13.2 Lead JSON schema

The model must return one JSON object: `reply` (string), `lead`, `qualification` (HOT, WARM, COLD), `confidence` (0–1), `understood` (boolean), `needs_human` (boolean). `lead` is flat, all values are strings and an empty string means "not known": `intent`, `product_category`, `product_details`, `quantity`, `project_type`, `urgency`, `fulfilment`, `city`, `budget`, `name`, `phone`, `company`; the allowed values are listed in section 6.3. With `LLM_ANALYSIS=true` a short private `analysis` comes first; it is not shown to the customer (off by default).

The schema is built in `agent/src/leadagent/core/lead_schema.py` from the categories of the client profile, passed to Ollama as the output format and checked again in code. Values the customer did not write are dropped. The final class is computed by the rules, not taken from the model.

The prompt (version `p7`) begins with a part that does not change during a dialogue, so the server reuses its cache; the known fields, the next question and the knowledge-base chunks of the turn follow as a separate message before the customer's text.

## 13.3 Configuration

All settings are environment variables in `.env` (example with placeholders: `agent/.env.example`).

| Variable | Meaning | Example |
|---|---|---|
| `LLM_BASE_URL`, `EMBED_BASE_URL` | Address of Ollama for the LLM and the embeddings | `http://host.docker.internal:11434` |
| `MODEL_NAME`, `EMBED_MODEL` | Model tags in Ollama | `qwen3.5:4b`, `bge-m3` |
| `MODEL_DIGEST` | Expected model digest; an error is logged when the installed model differs | `d8b0f5e9760c…` |
| `NUM_CTX`, `NUM_PREDICT`, `TEMPERATURE` | Context, answer limit, temperature | `8192`, `512`, `0.2` |
| `LLM_NUM_GPU`, `LLM_THINK`, `LLM_KEEP_ALIVE` | Layers on the GPU (99 = all), reasoning mode, how long the model stays loaded | `99`, `false`, `24h` |
| `LLM_TIMEOUT_S`, `LLM_RETRIES`, `LLM_ANALYSIS` | Time limit of one call, repeats, private analysis before the reply | `30`, `1`, `false` |
| `MAX_HISTORY`, `MAX_REPLY_CHARS` | Messages of the dialogue in the prompt, longest reply | `6`, `700` |
| `TOP_K`, `MIN_SCORE`, `KB_ALIAS` | Retrieval | `3`, `0.35`, `kb_current` |
| `DATABASE_URL`, `REDIS_URL`, `QDRANT_URL` | Storage; set by docker compose | |
| `TELEGRAM_BOT_TOKEN` | Bot token | secret |
| `MANAGER_TELEGRAM_CHAT_ID`, `MANAGER_LOGIN_CODE` | The manager's chat; code for `/login`, at least 8 characters, otherwise the command is off | secret |
| `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_APP_SECRET`, `WHATSAPP_VERIFY_TOKEN` | Cloud API access and webhook signature | secret |
| `CRM_ADAPTER`, `BITRIX24_WEBHOOK_URL` | `mock` or `bitrix24`; inbound webhook URL | secret |
| `BITRIX24_ENTITY`, `CRM_SYNC_MODE` | `lead`, `deal` or `auto`; `progressive` (after every message) or `final` | `lead`, `progressive` |
| `QUALIFICATION_CONFIG` | Business rules of the client | `config/qualification.yaml` |
| `RETENTION_DAYS` | Days before old messages are deleted | `90` |
| `ADMIN_TOKEN` | Token for admin endpoints | secret |

Settings of the client profile (YAML) that change what the agent may say or when it writes to the manager:

| Key | Meaning |
|---|---|
| `price_list.strict` | Products outside the price list go to the manager |
| `price_list.model_prices` | `false`: only code writes prices, any sum named by the model is removed |
| `price_list.off_list_info[].order` | The product can be supplied to order: the request is taken, availability is left to the manager |
| `ask_name` | `true`: the name is not taken from the messenger profile, the customer is asked how to address him; the name becomes a required field |
| `notifications.first_note` | `true`: the manager gets a short note as soon as a product is named, not only when the request is ready |
| `notifications.defer_outside_hours` | `true`: notes about requests that are not HOT wait for working hours |

## 13.4 Internal interfaces

```python
class LLMClient(Protocol):
    async def generate(self, messages: list[ChatMessage], schema: dict | None, timeout_s: float) -> LLMResult: ...
    async def health(self) -> dict: ...
    # LLMResult: text, model, digest, latency_ms, tokens_in, tokens_out, error

class CRMAdapter(Protocol):
    async def upsert_lead(self, card: LeadCard, crm_lead_id: str | None = None) -> str: ...   # returns the CRM id
    async def notify_manager(self, text: str, crm_lead_id: str | None = None) -> None: ...
    async def health(self) -> dict: ...

class ChannelSender(Protocol):
    async def send(self, msg: OutboundMessage) -> str | None: ...                             # returns the message id
    async def typing(self, chat_id: str, reply_to: str | None = None) -> None: ...
```

Implementations: `OllamaClient`, `ReferenceClient` (evaluation only) and `ScriptedLLM` (tests) for `LLMClient`; `Bitrix24CRM` and `MockCRM`; Telegram, WhatsApp and `CollectingSender` (tests) for `ChannelSender`. `Retriever.search(query)` returns the chunks from Qdrant.

## 13.5 External APIs used

| API | Calls | Source |
|---|---|---|
| Telegram Bot API | `getUpdates`, `sendMessage`, `sendChatAction`, `copyMessage` (a file for the manager) | [23] |
| WhatsApp Cloud API | webhook for messages, `messages` endpoint for replies, templates outside the 24-hour window | [22] |
| Bitrix24 REST API | `crm.lead.*` or `crm.deal.*` with `crm.contact.*` (`add`, `update`, `get`, `list`), `crm.duplicate.findbycomm` (contact by phone), `crm.settings.mode.get`, `im.notify.*` (manager notification) | [24] |
| Ollama API | `/api/chat` with `format` (JSON schema), `/api/embed`, `/api/tags` | Ollama documentation |
