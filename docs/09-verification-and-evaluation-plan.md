# 9. Verification and evaluation plan

**Method in short.** Controlled comparison of systems on the same labelled dialogues. The customer turns are replayed in the same order; every system answers and fills its own lead card; a script compares the card, the class and the handoff with the labels. The unit of analysis is one dialogue for the card, the class and the handoff, one field for F1, and one reply for unsupported facts. The labels are written before the run; a set is used once as held-out and becomes a development set when its errors have been used for corrections.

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

State on 25 December 2026: all dialogues are synthetic and have one set of labels; for the sets up to test4 there is only one labelling, so agreement is not reported for them (for the new sets of 25 December see 9.10). `insulation_test`, `insulation_kk_test` and `insulation_test2` have been used for corrections and are no longer held-out; `insulation_test3` was written after the last correction and run once on 24 December 2026; `insulation_test4` (45 dialogues) was fixed by its hash and run once on 25 December 2026. Both have since been used for corrections, so a new set is needed for the next numbers. The new set is `insulation_test5` (9.10), run once on 26 December 2026. In the development sets the class is computed from the gold fields by the same rules as in the agent; in test3 and test4 it was written by hand from the rules of docs/18. In both cases macro-F1 shows mostly the effect of extraction errors, not agreement with a person from the business; that needs classes given by the manager.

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
| E3 | Value of retrieval | No retrieval; retrieval with top-k = 3; top-k = 8; Russian and Kazakh queries; done on 26 and 27 December (EVALUATION.md) | Unsupported-claim rate, retrieval metrics [14], [16] |
| E4 | Quantization level | 4-bit against 8-bit weights where memory allows [17] | Quality metrics, latency, GPU memory |
| E5 | Hardware | GTX 1650 Super 4 GB, RTX 3070 8 GB, rented GPU | p50 and p95 latency, tokens per second |
| A1 | Ablation: checks of the fields | Full system without the checks against the words of the customer and without retry; done on 26 December (EVALUATION.md) | JSON validity, field F1 |
| A2 | Ablation: output format | Constrained JSON against free text with parsing [10]; done on 26 December (EVALUATION.md) | Field F1, macro-F1 |
| S1 | Security | Full system on T4 | Injection success rate |

## 9.6 Measurement conditions

Comparison of the agent with the baselines:

- The agent, B1 and B2 are run on exactly the same dialogues: the customer turns are replayed in the same order, and each system produces its own replies and lead card.
- The agent and B2 use the same local model, pinned by name and digest (`qwen3.5:4b`, digest `d8b0f5e9760c`), the same quantization, context and temperature.
- Results on real anonymized dialogues (T1) and on synthetic dialogues (D, T2–T4) are reported in separate tables and never averaged together, so that the behaviour on the client's own inquiries is visible.
- Gold labels for T1 use the qualification rules agreed with the client's manager (section 18).
- B1 asks the fixed questions of the same client profile (`fallback_questions` in the RUKUS configuration) in a fixed order, in the language of the customer, and applies the same class rules; B2 gets the same knowledge-base chunks and one prompt without the state machine and the reply checks, and it has no second attempt after an invalid answer. The fields of B2 are not checked: what the model wrote is stored as it is. Until 25 December 2026 the bench dropped values the customer did not write for B2 too, against this plan (docs/21, D-21); B2 was run again on test3 and test4. Its dialogue goes on until the customer agrees. Before 24 December 2026 B2 ran without the chunks and was told that all data were collected, so its earlier numbers must not be used to show the value of the engineering layers.
- Each run records the commit (in a container without git it must be given in `LEADAGENT_COMMIT`), the model tag and digest, the prompt version, the full configuration, the SHA-256 of the dialogue sets, the profile and the knowledge base, the Python version and the platform. Earlier results are kept. The runs of test3 of 24 December carry the commit `6a6e46ed`. The runs of 25 December have `commit: null` in `summary.json`, because the variable was not set; for test4 and the corrected B2 the commit is known from the frozen copy (`8dfb371`). The commit, the versions of Ollama and of the driver and the commands are given in `environment.md` next to the results (`agent/docs/results/`).
- Temperature is fixed; each configuration is run three times with different seeds; results are given as mean and range.
- Shares are given as k of n with a Wilson 95% interval. Two systems are compared on the same dialogues with the exact McNemar test; without p < 0.05 the text says that the difference is not proven.
- "Unsupported facts" is an automatic check: it finds prices, percentages, phone numbers, listed claims and promises that are not in the knowledge base. Zero means that the check found nothing. The reply filter of the agent uses the same patterns, so a low value for the agent shows that the filter works, not that nothing is invented; for a conclusion a sample of replies of all systems is read by a person who does not know which system wrote them.
- "Not known" ("не знаю", "уточнит менеджер") counts as an empty value for every system.
- A handoff caused by a technical failure does not count as a correct handoff.
- Latency is measured on the same hardware with no other GPU load; the first request after model loading is excluded and reported separately.
- The hosted reference model never receives T1 or any real customer data.

## 9.7 Test levels

- **Unit:** parsers, lead schema, state machine transitions, phone normalization, language detection.
- **Integration** (most tests are in `agent/tests/unit/` and use fakes; `agent/tests/integration/` uses real PostgreSQL, Redis and Qdrant): queue to worker; retriever with Qdrant; LLM client with Ollama; CRM adapter with the mock CRM and a Bitrix24 sandbox.
- **End-to-end:** scripted dialogues from Telegram message to CRM lead.
- **Performance:** latency and throughput on the deployment hardware (E5).
- **Reproducibility:** clean deployment from the README on a second machine (MacBook or laptop) and a repeated evaluation run with comparable results.

## 9.8 How the aim will be demonstrated

The aim is shown by metrics measured on labeled dialogues and compared with B1–B3 and the reference R1. Done by 27 December 2026: the agent, A0, B1 and B2 on held-out sets with the working model, the ablations A1 and A2, E3 and the security run. Open for the final defense: E2, E4, E5 and the check that another person can repeat the runs.

## 9.9 Threats to validity

What can make the numbers better or worse than the truth, and what was done about it.

| Kind | Threat | Effect | What was done, what is open |
|---|---|---|---|
| Construct | The labels of the class follow the written rules of docs/18, and the agent uses the same rules (in the development sets the class is even computed by them) | Accuracy and macro-F1 show how errors in the fields change the class, not agreement with a person | Said next to every number; labels of the client's manager are open |
| Construct | The check of unsupported facts and the reply filter of the agent use the same patterns | A low value shows that the filter works, not that nothing is invented | Replies to 41 probes were read: at least 4 wrong statements (delivery, amount, guarantee, a product that is not in the list). A blind reading of replies of all systems is open |
| Construct | B1 and B2 never set the mark "volume unknown", which can make a lead HOT | A part of their lower accuracy comes from the design of the bench | Said in `agent/docs/EVALUATION.md`; the main comparison is the complete card, not the class |
| Internal | The program, the dialogues and the labels come from the same project; nobody from the client's side took part | The dialogues may be easier for this agent than for others; the labels may repeat one opinion | test3 and test4 were written before their runs and without looking at the code; second pass over the labels; hash of the file before the run. The second pass was not independent, so kappa is not reported for these sets |
| Internal | Keywords and rules were tuned on the development sets | Numbers on these sets are too high | They are never reported as final |
| Internal | An error of the bench in B2 (docs/21, D-21) | The first numbers of B2 were wrong in both directions | Corrected, covered by a test, B2 was run again; similar errors in other parts are possible |
| Internal | Time limit of one model call: 60 s in the bench, 30 s by default in the service (`LLM_TIMEOUT_S`) | A very slow answer counts as correct in the bench and becomes a handoff in the service | Turn p95 was 7.6 s, so the effect on test4 is probably small; it was not measured |
| Conclusion | Few cases: 34 complete cards, 6 handoffs in test4, 16 and 5 in test3 | Wide intervals; differences in the class and the handoff are not proven | Wilson intervals, exact McNemar test, Holm correction for the three comparisons |
| Conclusion | Repeats of one dialogue are not independent | Counting them as separate cases would make the intervals too narrow | Intervals use the first repeat only; repeats show the spread |
| External | All dialogues are synthetic, one line of business, Russian and Kazakh | Real customers may write differently | Real dialogues (T1) need consent; no claim about real traffic is made |
| External | One graphics card, one quantization, one model for the main comparison | Time and quality may differ elsewhere | E1 compared three models on 16 dialogues; E2, E4 and E5 are open |
| External | Load: replies were measured mostly one after another | With several customers at once the waiting time grows | TC-30 in docs/16 |
| Reproducibility | The answers of the model are not fully deterministic; the versions of indirect Python packages were not saved | A repeat gives slightly different numbers | Three repeats with a range; model digest, hashes and settings are stored |

Numbers from other papers are not compared directly with these results: the languages, the fields, the size of the models and the way of counting are different.

## 9.10 Sets in the manner of customers in Kazakhstan (25 December 2026)

**Why.** The earlier sets were written from the requirements. The new ones start from the question how people in Kazakhstan really write.

**Search.** Open pages and open data sets were read on 25 December 2026. No open correspondence between a customer and a shop from Kazakhstan was found: there are "I will buy" announcements, a forum, reviews, comments and invented question sets. What was measured in open texts:

| Observation | Value | Source |
|---|---|---|
| Kazakh texts in which every Kazakh letter that is needed is replaced ("канша турады") | 29.5% of 619 texts of social media; 14.8% of 13,242 reviews of applications; 0.3% of 6,756 shop reviews | [KRCS](https://aclanthology.org/2025.naacl-srw.7/), [KazSAnDRA](https://aclanthology.org/2024.lrec-main.844/), [shop reviews](https://github.com/akanat/russian_reviews_dataset); own count |
| Kazakh texts in Latin letters | 0 to 1.7%, by the authors of KazSAnDRA about 1.5% | the same |
| Questions without a question mark | 59 of 89 and 754 of 1,095 | KRCS, KazSAnDRA; own count |
| "I will buy" topics about building materials with a size or an amount; with a town; with an exact deadline | 8, 2 and 0 of 18 | forum vse.kz, copies of 2013–2014 |

The words were assigned to a language by dictionaries; in a check on KRCS this found 74% of the words with a replaced letter, so the shares are rather too low. The numbers describe reviews and comments, not messages to a shop.

**Composition.** 189 synthetic dialogues in this manner: 91 in Russian, 27 in Kazakh, 28 in Kazakh without its letters, 27 mixed, 16 in Latin letters (more than in real texts, on purpose). They cover 64 types of situations: buyers of companies, foremen, private customers, corrections, lists, refusals, complaints, people who are not customers, attempts to deceive the bot. No text of a real person was copied; names, companies and phone numbers are invented. The Kazakh texts have not been read by a native speaker yet.

**Labels.** By the rules of docs/18, sections 18.1–18.4, written before any run. A second labelling of 30 random dialogues was made by the same rules without seeing the first one: the same class in 28 of 30 (kappa 0.89), the same handoff in 30 of 30, the same category in 25 of 25. It shows that the rules are clear; it is not a judgement of the client. After it 13 dialogues were corrected (missing intent, a missing product or way of delivery).

**Division, before the first run.** Random, with fixed shares of the kinds of writing and of complete requests: `insulation_local_dev.yaml` (124) for reading and corrections, `insulation_test5.yaml` (65, of them 47 complete requests) held out. The held-out file is in the repository with its SHA-256 in the message of the commit, which is older than the first run. Nobody who corrected the program read it before the run.

## 9.11 A new held-out set for the handoff (27 December 2026)

The run on `insulation_test5` showed that the agent hands over too few dialogues: 2 of 6, and 12 of 17 on test3, test4 and test5 together. The rules were corrected after it (DIP-61), so the subjects of the errors in test5 are known and the set can not show the effect any more. `insulation_test6.yaml` is made for this comparison.

**Composition.** 72 synthetic dialogues: 34 in Russian, 16 in Kazakh, 12 in Kazakh without its letters, 10 mixed. In 30 of them a manager is needed: a contract, an invoice, a delayed payment, a tender, a request for a discount (18), a person or a call is asked for (6), a complaint about a delivery (3), urgent without a known size (3). The other 42 stay with the agent, and 25 of these only look like a handoff: the words "счёт", "договорились" or "менеджер" without a request. 49 requests are complete. Names, companies and phone numbers are invented.

**Labels.** By docs/18, sections 18.1–18.4, without looking at the word lists of the handoff in the profile and at test5. One set of labels, read a second time; two dialogues were corrected. Agreement between two annotators was not measured. A native speaker has not read the Kazakh texts. Examples of `insulation_local_dev` were looked at for the format, so the types of situations are not completely independent of the development part.

**Use.** One run after the program is ready. The file and its SHA-256 are committed before the run. The agent is compared with its own state before DIP-61 and DIP-63 on the same dialogues, and with B1, B2 and the agent without a model.

## 9.12 Messages for the question "does the customer ask for a person?" (29 December 2026)

On test6 no version of the agent found one of the six requests for a person or a call. A separate short question to the model is tried instead of more words in the profile (DIP-71). The set is written down before the first experiment.

**Composition.** 118 invented single messages: 56 ask for a person or a call, 62 do not, most of them with the same words ("менеджер", "позвонит", "человек"). 66 are in Russian, 24 in Kazakh, 12 in Kazakh without its letters, 8 in Latin letters, 8 mixed. Every message has the question of the agent that came before it.

**Division.** At random inside the language and the label, with a fixed seed: `eval/questions/person_dev.yaml` (59, of them 28 requests) for the choice of the wording, `person_held_out.yaml` (59, 28 requests) for one measurement after the choice. SHA-256 of the held-out part: `22e5b91499b8433a76046409ef6d3b606c887a9b6a73e9915caff889321d51b9`. It is committed before the first run.

**Limits.** One author wrote the messages, their labels and the program, so both parts have the same manner, and the held-out part shows only that the wording was not fitted to its messages. A native speaker has not read the Kazakh messages.

**Rule of the decision, set before the runs.** The question goes into the agent if on the held-out part it finds clearly more requests than the word lists alone, with at most 2 false calls of 31, and adds no more than 1.5 s to a reply.

**First result (29 December, three runs).** A question of its own with six short examples found 28 of 28 requests on the held-out part in every run, the word lists 1 of 28. False calls: 5, 6 and 6 of 31, more than the 2 allowed. By the rule above this version does not go into the agent.

**Second attempt.** The short question is asked first; only after "yes" a longer, stricter one is asked, and both must agree. Both wordings were chosen on the development part. The first held-out part has been read by now, so a second one was written before the run: `person_held_out2.yaml`, 64 messages, 24 requests and 40 others, SHA-256 `77c3c3acf460ebfbbf0fd9a1cc0f5fa7b248c446800d2455ab5921f5a745840a`. The decision, set before the runs: at least 20 of 24 requests, at most 2 false calls of 40 in each of three runs, no more than 1.5 s for a message without a request (p50).

**Second result (29 December, three runs).** 24 of 24 requests and 2 false calls of 40 in every run: accepted by the rule. A run over the 174 development dialogues then showed that "yes" would come in 27 of 144 dialogues without a need, so the agent only offers the manager and does not hand the chat over (`agent/docs/EVALUATION.md`). The rule looked at single messages, and that was too little; with the question the first reply also needs 10.5 s (p95) instead of 8.6 s, so the setting stays off by default; the next set for the handoff must consist of whole dialogues. Both held-out parts have been read and can not be used as such again.
