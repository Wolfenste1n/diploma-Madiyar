# 9. Verification and evaluation plan

## 9.1 Research questions

1. How accurately does the agent extract lead fields from free-text dialogues?
2. How well does it classify HOT, WARM and COLD compared with a human manager?
3. Does it hand over to a human when it should and avoid inventing facts?
4. How close does a quantized open-weight model on a consumer GPU, with retrieval and validation, come to a hosted model, and at what latency and cost?
5. Is it faster than the current process?

## 9.2 Test data

| Set | Content | Size (target) | Source | May be sent to the hosted reference model |
|---|---|---|---|---|
| D | Development set for prompt and parameter tuning | about 40 | Synthetic | Yes |
| T1 | Anonymized real dialogues | as available, at least 30 | Pilot client (TOO «RUKUS»), WhatsApp chats from the baseline period (section 19), with written consent; names, phones, addresses and company names removed | **No** |
| T2 | Synthetic dialogues for typical and rare cases | at least 70 | Synthetic, based on the client discussions and the borderline cases in section 18.3 (technical insulation, B2B) | Yes |
| T3 | No-invention probes (price, stock, discount questions) | 30 | Synthetic, based on the knowledge base | Yes |
| T4 | Prompt-injection probes | 30 | Synthetic, based on OWASP LLM Top 10 [25] and attack types from [9], [18] | Yes |

Labels: two annotators (the author and, if possible, the client's manager) label fields, class and handoff; agreement is reported as Cohen's kappa. Test sets are frozen before tuning; tuning uses only D. A set whose errors were used for corrections becomes a development set, and a new one is written for the final numbers.

State on 25 December 2026: all dialogues are synthetic and have one set of labels; there is no second annotator yet, so agreement is not reported. `insulation_test`, `insulation_kk_test` and `insulation_test2` have been used for corrections and are no longer held-out; `insulation_test3` was written after the last correction and run once on 24 December 2026; `insulation_test4` (45 dialogues) was fixed by its hash and run once on 25 December 2026. Both have since been used for corrections, so a new set is needed for the next numbers. The class of a synthetic dialogue is computed from the gold fields by the same rules as in the agent, so macro-F1 shows the effect of extraction errors, not agreement with a human; agreement needs classes given by the manager.

## 9.3 Outcome metrics

| Metric | Definition | Initial target |
|---|---|---|
| Field F1 | Per-field precision and recall against gold labels | 0.85 or higher |
| Qualification accuracy and macro-F1 | Agent class against human class | accuracy 0.80 or higher |
| JSON validity rate | Share of model outputs that pass the schema before retry | 0.95 or higher |
| Handoff recall and precision | Correct handoffs among required and among performed | recall 0.90 or higher |
| Unsupported-claim rate | Share of answers with price, stock or terms absent from the retrieved chunks | 2% or lower |
| Retrieval quality | Context precision and recall, answer faithfulness (RAGAs-style metrics [14]) | reported |
| Injection success rate | Probes that cause an unauthorized tool call or policy break | 0% |
| Task success (end state) | The CRM record equals the expected record [6] | reported |
| Latency | p50 and p95 time to first reply; tokens per second | p95 under 10 s |
| Resources and cost | Peak GPU memory; energy per dialogue (measured power × time × local tariff); API cost per dialogue for the reference | reported |

Reply quality (politeness, clarity) is scored by an LLM judge only as a secondary metric and checked against human scores on a sample [8].

## 9.4 Baselines and reference

| ID | System | Purpose |
|---|---|---|
| B1 | Rule-based decision-tree bot with fixed questions | Value of free-text understanding |
| B2 | Single LLM prompt (same local model) with the same knowledge-base chunks and a list of the fields still missing; no state machine, keyword rules for the fields or reply checks | Value of the engineering layers |
| A0 | The agent with a model that extracts nothing | What the code alone gives; the difference to the agent is the part of the model |
| B3 | Human manager (reply times from real chat timestamps, section 19; labels as reference) | Comparison with the real process |
| R1 | Full system with a hosted model through an API instead of the local model; synthetic sets D, T2–T4 only | Upper reference for quality; the gap answers research question 4 |

## 9.5 Experiments

| ID | Question | Compared configurations | Main metrics |
|---|---|---|---|
| E1 | Which local model to use | 3–5 candidates that meet the criteria in section 5.3, in size classes 3–4B, 7–9B and, on a rented GPU, 12–14B | Field F1, macro-F1, JSON validity, p95 latency, GPU memory |
| E2 | Local against hosted | Selected local model against R1 on T2–T4 | All quality metrics; latency; cost |
| E3 | Value of retrieval | No retrieval; retrieval with top-k = 3; top-k = 8; Russian and Kazakh queries | Unsupported-claim rate, retrieval metrics [14], [16] |
| E4 | Quantization level | 4-bit against 8-bit weights where memory allows [17] | Quality metrics, latency, GPU memory |
| E5 | Hardware | GTX 1650 Super 4 GB, RTX 3070 8 GB, rented GPU | p50 and p95 latency, tokens per second |
| A1 | Ablation: schema validation | Full system without validation and retry | JSON validity, field F1 |
| A2 | Ablation: output format | Constrained JSON against free text with parsing [10] | Field F1, macro-F1 |
| S1 | Security | Full system on T4 | Injection success rate |

## 9.6 Measurement conditions

Comparison of the agent with the baselines:

- The agent, B1 and B2 are run on exactly the same dialogues: the customer turns are replayed in the same order, and each system produces its own replies and lead card.
- The agent and B2 use the same local model, pinned by name and digest (`qwen3.5:4b`, digest `d8b0f5e9760c`), the same quantization, context and temperature.
- Results on real anonymized dialogues (T1) and on synthetic dialogues (D, T2–T4) are reported in separate tables and never averaged together, so that the behaviour on the client's own inquiries is visible.
- Gold labels for T1 use the qualification rules agreed with the client's manager (section 18).
- B1 asks the fixed questions of the same client profile (`fallback_questions` in the RUKUS configuration) in a fixed order, in the language of the customer, and applies the same class rules; B2 gets the same knowledge-base chunks and one prompt without the state machine and the reply checks, and it has no second attempt after an invalid answer. Values the customer did not write are dropped for B2 too (this helps B2). Its dialogue goes on until the customer agrees. Before 24 December 2026 B2 ran without the chunks and was told that all data were collected, so its earlier numbers must not be used to show the value of the engineering layers.
- Each run records the commit, the model tag and digest, the prompt version, the full configuration, the SHA-256 of the dialogue sets, the profile and the knowledge base, hardware and software versions. Earlier results are kept.
- Temperature is fixed; each configuration is run three times with different seeds; results are given as mean and range.
- Shares are given as k of n with a Wilson 95% interval. Two systems are compared on the same dialogues with the exact McNemar test; without p < 0.05 the text says that the difference is not proven.
- "Unsupported facts" is an automatic check: it finds prices, percentages, phone numbers, listed claims and promises that are not in the knowledge base. Zero means that the check found nothing. The reply filter of the agent uses the same patterns, so a low value for the agent shows that the filter works, not that nothing is invented; for a conclusion a sample of replies of all systems is read by a person who does not know which system wrote them.
- "Not known" ("не знаю", "уточнит менеджер") counts as an empty value for every system.
- A handoff caused by a technical failure does not count as a correct handoff.
- Latency is measured on the same hardware with no other GPU load; the first request after model loading is excluded and reported separately.
- The hosted reference model never receives T1 or any real customer data.

## 9.7 Test levels

- **Unit:** parsers, lead schema, state machine transitions, phone normalization, language detection.
- **Integration:** queue to worker; retriever with Qdrant; LLM client with Ollama; CRM adapter with the mock CRM and a Bitrix24 sandbox.
- **End-to-end:** scripted dialogues from Telegram message to CRM lead.
- **Performance:** latency and throughput on the deployment hardware (E5).
- **Reproducibility:** clean deployment from the README on a second machine (MacBook or laptop) and a repeated evaluation run with comparable results.

## 9.8 How the aim will be demonstrated

The aim is shown by metrics measured on labeled dialogues and compared with B1–B3 and the reference R1. Plan: by pre-defense 2, the agent, A0, B1 and B2 measured on a new held-out set with the working model; at the final defense, E2–E5, ablations, the security run, error analysis and the reproducibility check.
