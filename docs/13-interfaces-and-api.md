# 13. Interfaces and API

The project has no own graphical interface except a test chat page for the administrator. Customers use Telegram or WhatsApp, managers use Bitrix24 and the commands of the Telegram bot (section 17). This section describes the HTTP API of the service, the internal interfaces and the configuration.

## 13.1 HTTP API of the service

| Method and path | Purpose | Access |
|---|---|---|
| `GET /health` (also `HEAD`) | Status of the database, the queue, the LLM and the knowledge base; `?deep=true` also asks the CRM. The overall `status` is `ok` or `degraded` and depends on the first three | no token |
| `GET /` | Test chat page; exists only with `DEMO_UI=true` | page without a token; writing in it needs the admin token |
| `POST /chat` | Test entry: one message in, reply and lead card out, without the queue; used by tests and the demo without a messenger | admin token |
| `GET /webhooks/whatsapp` | Check of the webhook address by Meta: answers with `hub.challenge` when `hub.verify_token` is right, otherwise 403 | verify token |
| `POST /webhooks/whatsapp` | Incoming WhatsApp messages and the messages the manager writes in the WhatsApp Business app; wrong signature: 401 | signature `X-Hub-Signature-256` |
| `POST /kb/reload` | Run the knowledge-base update (docs/07, section 7.10); returns the report with errors and warnings | admin token |
| `GET /conversations?state=Handoff&limit=50` | Last conversations with their lead fields, at most 200; without `state` in all states | admin token |
| `POST /handoff/{conversation_id}/reply` | Answer the customer as the manager, body `{"text": "…"}`; the agent steps back in this chat. 404 if the conversation does not exist | admin token |
| `POST /handoff/{conversation_id}/release` | Return the chat to the agent; 409 if the chat is not in Handoff | admin token |
| `GET /metrics?hours=24` | Conversations by state, leads by class, handoffs by reason, CRM status, valid outputs, latency, blocked replies | admin token |

The admin token is sent in the header `X-Admin-Token`; without it the answer is 401. The port is published only on 127.0.0.1. The optional tunnel for WhatsApp leads to the same service, so with the tunnel all routes can be reached from outside: the token protects the routes with data, `/health` is open, and `DEMO_UI` should be off. FastAPI also serves the generated description of the API at `/docs`, `/redoc` and `/openapi.json`. The routes are defined in `agent/src/leadagent/api.py`.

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
| `RETENTION_DAYS` | Days after which messages and traces of finished or abandoned conversations are deleted | `90` |
| `JOIN_MESSAGES_S` | Seconds of silence after which short messages sent one after another are answered together; the pause is shorter after a message that looks finished (a question, a phone, five words or more); `0` answers each one. With PostgreSQL the model already works during the pause | `2.5` |
| `MAX_MESSAGES_PER_HOUR` | Messages of one customer within an hour that the agent answers; then the customer and the manager are told once and the agent is silent until the hour is over. The messages are stored. Chats that a person has taken over are not limited; `0` switches the limit off | `60` |
| `PERSONAL_DATA_DAYS` | Days without a message after which the name, the phone, the chat number and, in the lead card, the company and the quotes of the customer (terms, wishes) are erased; product, amount and class stay for statistics; `0` switches it off | `365` |
| `ADMIN_TOKEN` | Token for admin endpoints; in production at least 16 characters, otherwise the API does not start | secret |
| `DEMO_UI` | Test chat page at `/` | `true` |
| `EMBED_ON_CPU` | The embedding model runs on the CPU, the memory of the graphics card stays free for the LLM | `true` |
| `BITRIX24_MANAGER_USER_ID`, `BITRIX24_SOURCE_ID` | Responsible person and source of the card | |
| `BITRIX24_STATUS_MAP`, `BITRIX24_DEAL_STAGE_MAP`, `BITRIX24_CUSTOM_FIELDS` | State of the dialogue → status or stage; own fields of the portal (JSON) | |
| `CRM_MAX_ATTEMPTS` | Failed writes after which the manager is warned; the attempts go on | `3` |
| `CLOUDFLARE_TUNNEL_TOKEN` | Tunnel for the WhatsApp webhook | secret |

Settings of the client profile (YAML) that change what the agent may say or when it writes to the manager:

| Key | Meaning |
|---|---|
| `price_list.strict` | Products outside the price list go to the manager |
| `price_list.model_prices` | `false`: only code writes prices, any sum named by the model is removed |
| `price_list.off_list_info[].order` | The product can be supplied to order: the request is taken, availability is left to the manager |
| `ask_name` | `true`: the name is not taken from the messenger profile, the customer is asked how to address him; the name becomes a required field |
| `handoff.model_needs_human` | `soft`: a question without an answer, an invoice or a contract is passed to the manager as a note and the dialogue goes on; `hard`: the chat is handed over |
| `handoff.person_question` | `true`: two short questions to the model find requests for a person that the word lists miss; the agent then offers the manager once in the dialogue. Off by default, adds about 1.2 s to a message the model reads |
| `details_need` | What the description of a product must contain (a thickness, a layer, a density) and the question that asks for it, in Russian and Kazakh |
| `unit_question` | The question about the unit after a bare number ("200 — это листы, упаковки …?") |
| `buttons`, `details_need.*.buttons` | Ready answers under a question in Telegram: `confirm`, `unit`, `urgency`, `city`, sizes; one list or `{ru: [...], kk: [...]}`. The customer may always write his own text |
| `size_slang` | Categories where "пятёрка", "сотка", "5 см" mean a thickness |
| `fast_answers` | `true`: a plain value (a phone, a city, a date, an amount) is read by code without a call of the model |
| `fallback_questions_again` | Shorter questions for the second time |
| `replies.quick_answers[].when` | `always`: advice, also without a question mark, once per dialogue; `any`: every time |
| `replies.facts` | Answers to exact questions about a material: `patterns`, `ru`, `kk` and `source`, the page of the manufacturer. They are said once per dialogue and win over the general answers; a price, a return or a complaint is not answered here |
| `replies.kazakh_free_text` | `false`: a Kazakh question without a prepared answer goes to the manager |
| `price_list.per_unit` | `true`: the price of a sheet or a pack and the number of packs for an area are counted by code from the line of the price list (off by default) |
| `not_required_when` | Fields that are not asked in some cases, for example the city when the customer collects the goods |
| `categories_kk` | Names of the categories in the card shown to a Kazakh customer |
| `followup.text_kk` | The reminder for a customer who wrote in Kazakh |
| `messages.cancelled`, `messages.handoff_wait` | Answer to a cancelled request; answer to "когда мне ответят?" after a handoff |
| `notifications.first_note` | `true`: the manager gets a short note as soon as a product is named, not only when the request is ready |
| `notifications.defer_outside_hours` | `true`: notes about requests that are not HOT wait for working hours |

## 13.4 Internal interfaces

```python
class LLMClient(Protocol):                                                      # llm/base.py
    async def generate(self, messages: list[ChatMessage], schema: dict | None, timeout_s: float) -> LLMResult: ...
    async def health(self) -> dict: ...
    # LLMResult: text, model, digest, latency_ms, tokens_in, tokens_out, error

class CRMAdapter(Protocol):                                                     # crm/base.py
    async def upsert_lead(self, card: LeadCard, crm_lead_id: str | None = None) -> str: ...   # returns the CRM id
    async def notify_manager(self, text: str, crm_lead_id: str | None = None) -> None: ...
    async def health(self) -> dict: ...

class ChannelSender(Protocol):                                                  # channels/base.py
    async def send(self, msg: OutboundMessage) -> str | None: ...                             # returns the message id
    async def typing(self, chat_id: str, reply_to: str | None = None) -> None: ...

class Embedder(Protocol):                                                       # retrieval/embed.py
    async def embed(self, texts: list[str]) -> list[list[float]]: ...

class JobQueue(Protocol):                                                       # queue.py
    async def put(self, job: dict) -> None: ...
    async def get(self, timeout: float = 5.0) -> tuple[dict, str] | None: ...                 # job and its token
    async def ack(self, token: str) -> None: ...                                              # after the work
    async def recover(self) -> int: ...                                                       # unfinished jobs, at the start
    def lock(self, key: str, ttl_s: int = 120): ...                                           # one conversation at a time
    async def ping(self) -> bool: ...
    async def close(self) -> None: ...
```

| Interface | Working implementation | Tests, evaluation, single process |
|---|---|---|
| `LLMClient` | `OllamaClient` | `ScriptedLLM`; `ReferenceClient` (hosted model, evaluation only) |
| `CRMAdapter` | `Bitrix24CRM` | `MockCRM` |
| `ChannelSender` | `TelegramSender`, `WhatsAppSender` | `CollectingSender` (also `/chat`) |
| `Embedder` | `OllamaEmbedder` | `HashEmbedder` |
| `JobQueue` | `RedisQueue` | `MemoryQueue` |

`Retriever.search(query)` returns the chunks from Qdrant.

## 13.5 External APIs used

| API | Calls | Source |
|---|---|---|
| Telegram Bot API | `getUpdates`, `sendMessage`, `sendChatAction`, `copyMessage` (a file for the manager), `sendDocument` (the price list in the welcome message, if configured), `setMyCommands`, `getMe`, `deleteWebhook` | [23] |
| WhatsApp Cloud API | webhook for messages, `messages` endpoint for replies and the read mark. Only free text within the 24-hour window is sent; templates for the time after it are not implemented | [22] |
| Bitrix24 REST API | `crm.lead.*` or `crm.deal.*` with `crm.contact.*` (`add`, `update`, `get`, `list`), `crm.duplicate.findbycomm` (contact by phone), `crm.settings.mode.get`, `im.notify.personal.add` (manager notification), `crm.activity.todo.add` (a task to call the customer); once at the setup: `crm.deal.userfield.*`, `crm.status.*`, `crm.deal.details.configuration.*` | [24] |
| Ollama API | `/api/chat` with `format` (JSON schema), `/api/embed`, `/api/tags` (model digest), `/api/generate` with an empty prompt (loads the model at the start) | Ollama documentation |
