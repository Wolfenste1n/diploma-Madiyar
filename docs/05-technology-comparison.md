# 5. Technology comparison

## 5.1 Main decision: where the language model runs

| Option | Customer data | Own engineering part | Reproducibility | Answer quality | Cost |
|---|---|---|---|---|---|
| A. Hosted model through an API | Leaves to an external AI service | Small: prompt and API call | Weak: the provider can change or retire the model | High | Pay per request |
| B. Open-weight model on own hardware | Stays on own servers | Large: inference server, quantization, RAG, validation | Strong: model file and version are fixed | Lower, must be compensated by RAG and validation | Hardware and electricity |
| C. Local model in production, hosted model only as a reference in the evaluation | Stays on own servers; the hosted model sees only synthetic data | Large | Strong | To be measured against the reference (E2, not run yet) | Small API budget for experiments |

**Chosen: C.** Reasons:

1. The university guidelines forbid sending personal and confidential data to unapproved external services (section 3.2). Lead dialogues contain names, phone numbers and addresses.
2. The guidelines list "integration of external AI services without a confirmed own engineering contribution" as a reason for non-admission. Running the model locally makes the inference infrastructure, quantization and retrieval part of the engineering work.
3. Reproducibility: a third party must be able to deploy the system and repeat the experiment. A fixed open-weight model file allows this; a hosted model may change.
4. The hosted model is still useful as an upper reference for quality. It may be used only in the evaluation and only on synthetic data (section 9). This comparison (E2) has not been run yet.

The working model since 23 December 2026 is **qwen3.5:4b** (4-bit). It is chosen among the candidates of 5.3 that a 4 GB GPU can hold; the comparison on a new held-out set (E1, section 9) is still to be done.

## 5.2 Key technology decisions

| Decision | Alternatives considered | Chosen | Justification (requirements, sources) |
|---|---|---|---|
| LLM placement | Hosted API; local open-weight model; hybrid | Local open-weight model; hosted model only as reference | Data stays local (NFR-04, NFR-09); reproducible runs; see 5.1 |
| Inference server | Ollama; llama.cpp server; vLLM | Ollama | Runs quantized GGUF models on 4–8 GB GPUs; JSON-schema output; one command to switch models. vLLM gives higher throughput but needs more GPU memory, which one small business does not need |
| Model size and format | 3–4B; 7–9B; 12–14B; 4-bit or 8-bit weights | 4B in 4-bit on the home server; 7–9B only for comparison on an 8 GB GPU | A 4B model with an 8k context fits the 4 GB GPU of the home server; 4-bit weight quantization keeps most of the quality [17]; the gap to 7–9B and to 8-bit weights is a question for E1 and E4, which are planned |
| Knowledge retrieval (RAG) | Long prompt with the whole catalogue; RAG over a vector store; fine-tuning | RAG | Answers about prices and stock must come from the client's data [4], [13]; few short chunks work better than long context [16]; fine-tuning is out of scope |
| Vector store | Qdrant; PostgreSQL with pgvector; FAISS in memory | Qdrant | What the system uses: versioned collections and an alias, so a new price list becomes active in one step after its test (docs/07, section 7.10); cosine search of the nearest chunks with their payload; one container with a volume on the home server; an in-memory mode of the same client for the tests. Filters by payload and snapshots are not used: the knowledge base of one client is small and is loaded again from its files. pgvector would mean one service less and stays the fallback |
| Embedding model | Multilingual open model (bge-m3); multilingual E5; embeddings through an API | bge-m3, local | Trained for more than 100 languages [15]; Russian is covered; in a study of Kazakh question answering it was the best of the tested retrievers [35], on the data of this project the measurement is E3 (docs/09, section 9.5); runs locally (only dense vectors through Ollama); API embeddings would send data out |
| Dialogue control | Own state machine; LangGraph; Make or n8n | Own state machine | The process has a few explicit states; deterministic and testable; LLMs are weak at slot tracking on their own [5], [20] |
| Output format | Free text and parsing; JSON schema with validation; function calling | JSON schema enforced by the inference server, then validated in code | Valid lead cards (FR-05); strict formats can change the quality of the text [10]; the comparison without the schema (A2) is in `agent/docs/EVALUATION.md` |
| Server platform | Python with FastAPI; Node.js | Python with FastAPI | LLM and evaluation libraries; typed schemas |
| Data storage | PostgreSQL; SQLite; MongoDB | PostgreSQL | Dialogue state, leads and traces with transactions |
| Component interaction | Webhook with a queue; synchronous calls; message broker | Webhook with a Redis queue | Fast webhook reply, no lost messages when the model is slow (NFR-01, NFR-02). Telegram messages go through the same queue |
| Channels | Official APIs; aggregators; unofficial libraries | Telegram Bot API [23], WhatsApp Cloud API [22] | Platform rules; unofficial libraries risk bans |
| Access to the home server | Port forwarding on the router; tunnel (Cloudflare Tunnel); Telegram long polling | Long polling for Telegram; tunnel only for the WhatsApp webhook; Tailscale for admin access | No open ports on the router. Qdrant, PostgreSQL and Redis publish no ports; firewall rules admit only the Docker networks of the server to port 11434 of Ollama |
| CRM | Bitrix24; amoCRM; own CRM | Bitrix24 through an adapter [24] | LeadUp stack; own CRM is outside the aim |
| Security baseline | Ad-hoc checks; OWASP LLM Top 10 | OWASP LLM Top 10 [25] plus injection test set [9], [18] | Customer text is untrusted input (NFR-05) |

## 5.3 Model selection criteria (for experiment E1)

A candidate open-weight model is admitted to E1 only if it meets all of the following:

1. **Licence** allows commercial use by a small business. The licence is recorded in the dependency list.
2. **Size** fits the target GPU at 4-bit with at least 8k tokens of context (7–9B for 8 GB; 3–4B for 4 GB).
3. **Available** as a quantized GGUF build for Ollama with a fixed version tag or file hash.
4. **Russian** is supported officially or by published evaluations; **Kazakh** support is a plus.
5. **Structured output**: follows a JSON schema or supports function calling.

Selection is then made on the development set by field F1, qualification macro-F1, JSON validity rate and p95 latency (section 9). The result and the reasons are recorded in this section.

**Interim result (21 December 2026, GTX 1650 Super 4 GB, 16 development dialogues on the pilot client's price list):**

| Model (Q4_K_M) | Field F1 | Reached confirmation | Handoff precision | Turn p50 / p95, s | Licence | Criterion 1 |
|---|---|---|---|---|---|---|
| qwen2.5:3b | 0.929 | 0.769 | 1.0 | 8.8 / 10.4 | Qwen Research License | **Not met** |
| qwen3.5:4b | 0.929 | 0.769 | 1.0 | 10.3 / 11.9 | Apache-2.0 | Met |
| qwen3:4b | 0.943 | 0.538 | 0.5 | 12.3 / 15.3 | Apache-2.0 | Met |

The two leaders do not differ on 16 dialogues, so the licence decides: qwen2.5:3b does not allow commercial use, qwen3.5:4b (Apache-2.0) does. On 23 December 2026 the prototype was moved to qwen3.5:4b with an 8k context, all layers on the GPU and the reasoning mode off. These are development numbers: the rules were tuned on the same dialogues. The choice is confirmed or changed after the run on a new held-out set; details are in `agent/docs/EVALUATION.md`.

## 5.4 Hardware and deployment options

Available hardware: home server (Ryzen 5 2600, 16 GB RAM, GTX 1650 Super 4 GB, Ubuntu), gaming PC (Ryzen 5 7600X, 32 GB RAM, RTX 3070 8 GB), MacBook M1, laptop with GTX 1660 Ti 6 GB.

| Option | Setup | Model size that fits fully on the GPU | Pros | Cons |
|---|---|---|---|---|
| H1. Home server only | All services and the model on the GTX 1650 Super | 3–4B | Planned for work around the clock; simplest | At present the owner switches it off by hand from time to time, then the agent does not answer; small models only; 7B runs partly on CPU and is slow |
| H2. Home server and GPU node | Services, Qdrant, PostgreSQL and embeddings on the home server; the LLM on the RTX 3070 over the local network or Tailscale | 7–9B | Target size without spending money; model address is a config value | The gaming PC must be on for tests and the demo |
| H3. Upgraded home server | Used RTX 3060 12 GB in the home server (about 160–185 thousand tenge on OLX Astana, December 2026; the 500 W power supply is enough) | 7–9B, 12–14B borderline | Larger models on the same server, also for the pilot and the defense | One-time cost |
| H4. Rented GPU for experiments | Hourly cloud GPU, for example RTX A5000 24 GB at about $0.27/h or RTX 3090 at about $0.50/h (RunPod, December 2026) | Up to 30B in 4-bit | Lets E1 include larger models for a few dollars | External service: only synthetic data may be used there |

**Chosen:** H1 for the prototype and the pilot (the home server needs no second computer and qwen3.5:4b fits it; it is planned for work around the clock, but the owner still switches it off by hand from time to time, docs/23, RK-10); H2 is planned to compare 7–9B models and H4 for a few hours to test larger candidates in E1, neither has been used yet; H3 only if E1 shows that 7–9B is clearly better. The MacBook or the laptop is meant for a reproducibility check: a clean deployment from docs/12 on a second machine (TC-22, so far done on the same server only).

## 5.5 Conclusion on technologies

The system keeps customer data on its own hardware and uses a quantized open-weight model behind an interface, so the model can be changed by configuration. Retrieval, schema validation, field checks and the state machine compensate for the smaller model. Open questions: how large the gap to a hosted model is (E2), whether qwen3.5:4b keeps its place against other candidates on a held-out set (E1), whether 4-bit quality is enough (E4), and whether Kazakh dialogues reach the target.
