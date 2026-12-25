# 3. Literature review

## 3.1 Search and selection of sources

The review covers the themes the project depends on: LLM agents and tool use, task-oriented dialogue and slot tracking, retrieval-augmented generation and its evaluation, reliability and security (hallucination, prompt injection, output formats), local inference of quantized models, evaluation methods, and lead scoring.

The sources were collected in two steps:

- **First selection, sources 1–25.** They were chosen by topic and by the references of key papers. The number of hits for eight queries (Q1–Q8, period 2020–2026) in IEEE Xplore and OpenAlex was written down afterwards, on 8 December 2026, to show how well each topic is covered; the hits were not screened one by one. Details are in the sheet "Search protocol" of [Sources_verification.xlsx](../papers/Sources_verification.xlsx).
- **Search by protocol, sources 26–36.** On 25 December 2026 seven queries (S1–S7, period 2023–2026) were run in the databases that are open without a subscription. 953 results were viewed, 764 were left after the automatic removal of duplicates, 109 abstracts and 17 works were assessed, 11 were included. Queries, criteria, scores and limits are in [section 30](30-literature-search-protocol.md).
- **Not searched yet:** Scopus and Web of Science (they need the university subscription), ACM Digital Library and Google Scholar (bot check). Statements such as "not found" in this review are limited by this.
- **Result.** 36 sources: 31 scientific publications (30 from 2023 or later and one foundational work from 2020; one of them, [4], is a preprint) and 5 technical documents (14% web sources, the limit is 30%).
- **Verification.** Title, authors, year, venue, volume, pages and DOI were checked against arXiv or Crossref and the publisher or documentation pages (sources 1–25: sheet "Verification" and a second check in section 30.8; sources 26–36: section 30.8).
- **Reference list** in IEEE style: [references.md](references.md).

## 3.2 Structured analysis table

| # | Source (venue) | Year | What it shows | Limitation for this project | Identifier |
|---|---|---|---|---|---|
| 1 | Yao et al., ReAct (ICLR) | 2023 | Reasoning interleaved with tool calls | General benchmarks, not sales chats | [arXiv:2210.03629](https://arxiv.org/abs/2210.03629) |
| 2 | Schick et al., Toolformer (NeurIPS) | 2023 | Language models learn to call APIs | Training-based; the project uses prompts | [doi:10.52202/075280-2997](https://doi.org/10.52202/075280-2997) |
| 3 | Wang et al., survey of LLM-based agents (Frontiers of Computer Science) | 2024 | Agent modules: memory, planning, action | Survey; no small-business guidance | [doi:10.1007/s11704-024-40231-1](https://doi.org/10.1007/s11704-024-40231-1) |
| 4 | Gao et al., RAG survey (arXiv preprint) | 2023 | Grounding reduces fabrication | Generic; a domain knowledge base is needed | [arXiv:2312.10997](https://arxiv.org/abs/2312.10997) |
| 5 | Hudeček, Dušek (SIGDIAL) | 2023 | LLMs are weak at slot tracking | Benchmark dialogues in English | [doi:10.18653/v1/2023.sigdial-1.21](https://doi.org/10.18653/v1/2023.sigdial-1.21) |
| 6 | Yao et al., τ-bench (ICLR) | 2025 | Judge the end state of tool use | Retail and airline domains | [arXiv:2406.12045](https://arxiv.org/abs/2406.12045) |
| 7 | Ji et al., hallucination survey (ACM Computing Surveys) | 2023 | Hallucination types and mitigations | Not specific to sales chats | [doi:10.1145/3571730](https://doi.org/10.1145/3571730) |
| 8 | Zheng et al., LLM-as-a-Judge (NeurIPS D&B) | 2023 | LLM judges agree with humans | Biased; used only as a secondary scorer | [doi:10.52202/075280-2020](https://doi.org/10.52202/075280-2020) |
| 9 | Greshake et al., indirect prompt injection (AISec) | 2023 | Untrusted text hijacks tools | Shows attacks; defenses are tested here | [doi:10.1145/3605764.3623985](https://doi.org/10.1145/3605764.3623985) |
| 10 | Tam et al., format restrictions (EMNLP Industry) | 2024 | Strict output formats can hurt reasoning | Effect depends on the model; ablation planned | [doi:10.18653/v1/2024.emnlp-industry.91](https://doi.org/10.18653/v1/2024.emnlp-industry.91) |
| 11 | González-Flores et al., B2B lead scoring (Frontiers in AI) | 2025 | Machine learning scores B2B leads | Structured data, not chats | [doi:10.3389/frai.2025.1554325](https://doi.org/10.3389/frai.2025.1554325) |
| 12 | Wu, Andreev, Benyoucef, lead scoring review (Information Technology and Management) | 2024 | Traditional vs predictive scoring; 44 studies | Review; no LLM agents | [doi:10.1007/s10799-023-00388-w](https://doi.org/10.1007/s10799-023-00388-w) |
| 13 | Lewis et al., RAG (NeurIPS), foundational | 2020 | Retrieval grounding for NLP | Pre-dates LLM agents | [arXiv:2005.11401](https://arxiv.org/abs/2005.11401) |
| 14 | Es et al., RAGAs (EACL Demos) | 2024 | Reference-free metrics for retrieval and faithfulness | Metrics need an LLM judge; checked against human labels | [doi:10.18653/v1/2024.eacl-demo.16](https://doi.org/10.18653/v1/2024.eacl-demo.16) |
| 15 | Chen et al., M3-Embedding / bge-m3 (Findings of ACL) | 2024 | One multilingual model for dense, sparse and multi-vector retrieval | Kazakh not evaluated in the paper | [doi:10.18653/v1/2024.findings-acl.137](https://doi.org/10.18653/v1/2024.findings-acl.137) |
| 16 | Liu et al., Lost in the Middle (TACL) | 2024 | Models use the middle of long contexts poorly | Tested on QA, not dialogues | [doi:10.1162/tacl_a_00638](https://doi.org/10.1162/tacl_a_00638) |
| 17 | Lin et al., AWQ (MLSys) | 2024 | 4-bit weight quantization keeps most of the quality | Ollama uses GGUF quantization, a related method | [arXiv:2306.00978](https://arxiv.org/abs/2306.00978) |
| 18 | Liu et al., prompt injection benchmark (USENIX Security) | 2024 | Formal attack types and a benchmark of defenses | Generic tasks; probes adapted to sales chats | [arXiv:2310.12815](https://arxiv.org/abs/2310.12815) |
| 19 | Qin et al., ToolLLM (ICLR) | 2024 | Open models can be trained to use many APIs | Fine-tuning is out of scope; only the evaluation ideas are used | [arXiv:2307.16789](https://arxiv.org/abs/2307.16789) |
| 20 | Li et al., FnCTOD (ACL) | 2024 | Function calling makes LLMs zero-shot dialogue state trackers | English benchmarks | [doi:10.18653/v1/2024.acl-long.471](https://doi.org/10.18653/v1/2024.acl-long.471) |
| 26 | Raffella, Prince Mary, lead qualification chatbot (ICICI); **abstract only** | 2026 | A local 3B model with a state machine qualifies leads and stores them | Complex questions go to a hosted model; the abstract reports only response time | [doi:10.1109/ICICI68773.2026.11581189](https://doi.org/10.1109/ICICI68773.2026.11581189) |
| 27 | Su et al., SalesLLM (EMNLP) | 2026 | Benchmark of selling skill; the choice of the simulated customer changes the ranking of the models | Chinese and English; persuasion, not a lead card | [doi:10.18653/2026.emnlp-main.974](https://doi.org/10.18653/2026.emnlp-main.974) |
| 28 | Gromada et al., simulated and real users (EMNLP Industry) | 2026 | LLM judges agree weakly with real users of a sales agent | 52 volunteers, English, hosted agent model | [doi:10.18653/2026.emnlp-industry.46](https://doi.org/10.18653/2026.emnlp-industry.46) |
| 29 | Aguirre et al., slot filling for SMEs (COLING Industry) | 2025 | A fine-tuned 8B model finds slots better than GPT-4o without examples | English and Spanish; needs labelled data and fine-tuning | [2025.coling-industry.21](https://aclanthology.org/2025.coling-industry.21/) |
| 30 | Alijanpour Shalmani et al., database failures (SIGDIAL) | 2026 | Models invent results when the database returns nothing suitable; instructions halve this but do not remove it | Only the first turn, injected errors, 7–9B models | [doi:10.18653/v1/2026.sigdial-1.57](https://doi.org/10.18653/v1/2026.sigdial-1.57) |
| 31 | Kavathekar et al., small models for function calling (EASE) | 2025 | Models of up to about 4B parameters often fail to keep the JSON format without fine-tuning | No constrained decoding; older models | [doi:10.1145/3756681.3757001](https://doi.org/10.1145/3756681.3757001) |
| 32 | Kumar et al., Structure Tax (IJCNLP-AACL) | 2026 | The order of the fields decides how much a format costs | Reasoning tasks, formats asked for in the prompt, not enforced | [doi:10.18653/2026.aacl-long.209](https://doi.org/10.18653/2026.aacl-long.209) |
| 33 | Zhan et al., adaptive attacks (Findings of NAACL) | 2025 | Eight defenses against indirect injection were broken by attacks made for them | The attacker knows the model and the defense; 100 cases | [doi:10.18653/v1/2025.findings-naacl.395](https://doi.org/10.18653/v1/2025.findings-naacl.395) |
| 34 | Togmanov et al., KazMMLU (ACL) | 2025 | Models of 7–9B are far behind the largest models in Kazakh and Russian | Exam questions with options, not dialogue | [doi:10.18653/v1/2025.acl-long.701](https://doi.org/10.18653/v1/2025.acl-long.701) |
| 35 | Mansurova et al., Kazakh question answering with RAG (Information) | 2025 | bge-m3 is the best of the tested retrievers for Kazakh; retrieval helps an open 8B model | Single questions, partly translated data, no dialogue | [doi:10.3390/info16110943](https://doi.org/10.3390/info16110943) |
| 36 | Singha Roy, invented numbers in RAG (SIGIR); **abstract only** | 2026 | An LLM judge misses most invented numbers; a simple check of numbers finds them | English web questions, GPT-3.5; many false alarms | [doi:10.1145/3805712.3809882](https://doi.org/10.1145/3805712.3809882) |

Numbers 21–25 are technical documents (section 3.5). For the sources marked "abstract only" the full text was not available, and nothing beyond the abstract is stated.

## 3.3 Synthesis and critical comparison

- **What approaches exist.** Tool-calling agents (1–3, 19), dialogue state tracking with function calling (5, 20), retrieval grounding and its evaluation (4, 13, 14, 16), multilingual embeddings (15), quantized local inference (17), evaluation of agent behavior (6, 8, 27, 28), lead scoring with machine learning on structured data (11, 12) and a first system that qualifies leads in a chat with a small local model (26).
- **What is already known.** The agent loop is established; reliability is the open issue. LLMs are weak at exact slot tracking (5) unless the state is made explicit (20), hallucinate (7), can be hijacked through untrusted text (9, 18), lose reasoning quality under strict formats (10) and use long contexts poorly (16). 4-bit quantization makes 7–9B models fit consumer GPUs with a small loss (17).
- **Limitations the project takes into account.** The design uses a local quantized model, an explicit state machine, schema validation, retrieval of a few short chunks, knowledge-base-only answers for facts, a model without tools of its own, end-state evaluation of the CRM record (6), RAG metrics (14) and human labels as the primary metric, with LLM judges only as a secondary scorer.

Where the sources disagree or leave a question open, and what follows for the project:

1. **Can a small model fill the lead card?** Source 5 finds LLMs weak at slot tracking, source 20 gets better results by presenting the task as a function call, source 29 by fine-tuning. The cost differs. In 29 an 8B model without fine-tuning reaches a slot F1 of only 0.16–0.18 (GPT-4o: 0.50–0.57); trained on 10% of the corpus it reaches 0.58–0.63 and passes GPT-4o, but this needs labelled examples, which the project does not have in Russian and Kazakh. Source 31 shows how low the starting point of small models is: without examples only one of five models of 1.3–3.8B parameters produced any valid JSON (7% of the answers), and three of the five stayed at zero even after fine-tuning. That study did not use constrained decoding and names it as future work. The project takes this other way: the server enforces the schema, so invalid JSON is mostly excluded, but nothing in 31 proves that the *content* of the fields becomes correct. Therefore the field F1 is reported separately from the JSON validity.
2. **Do strict formats harm quality?** Source 10 says that they can; source 32 answers that the order of the fields is the cause. In its table Gemma 3 4B solves 78.8% of the arithmetic tasks in free text, 83.5% in JSON with the reasoning first and 27.5% with the answer first. The conclusion is too general for small models, though: on text-to-SQL Llama 3.1 8B falls from 65.0% to 54.8% even with the reasoning first. Neither work measures extraction of fields under an enforced schema, so the ablation A2 (section 9.5) is still needed. One point can be checked directly: the schema of the agent puts the reply before the lead fields, so the order of the fields is a sensible addition to A2.
3. **Does retrieval stop invented facts?** Sources 4 and 13 present retrieval as the remedy. Newer results limit this. In 30, models invented a result in 30.5% of the turns in which the database failed or returned nothing suitable; with exact instructions it was 15.3%, not zero (average of six models on the first of two data sets). In 36, 38.2% of the failures of a RAG system contained invented numbers, and an LLM judge found only 25.7% of them, while a plain comparison of numbers found all, at the cost of false alarms (F1 0.616). For a sales agent the price is the most dangerous fact. This supports a check of numbers in code after the model and is a reason not to rely on an LLM judge (8) or on RAGAs-style metrics (14) for prices.
4. **Can automatic evaluation replace people?** Source 8 reports good agreement of LLM judges with people, and 27 a correlation of 0.86 with human ratings of simulated sales dialogues. In 28 the raters are the users who held the dialogue, and the correlation for satisfaction falls from 0.78 on simulated dialogues to 0.37 on real ones; for naturalness it is zero. Source 27 also shows a weakness of its own method: with another simulated customer the ranking of the models changes (correlation 0.57 in Chinese, 0.24 in English). The results of this project on synthetic dialogues have the same weakness: they show that the system follows its rules, not how real customers react. Only the set T1 (section 9.2) can show that.
5. **Is a defense against prompt injection enough if the probes fail?** Source 18 compares defenses with known attacks, and in 9 the attack goes through foreign text. In 33 all eight defenses were broken in more than half of the cases when the attack was made for the defense. The attacker there knows the model, which is not the case for a customer in a chat, but the lesson remains: 0% on fixed probes (S1, section 9.5) shows resistance to these probes only. The main protection must be outside the model: the whitelist of actions and the checks in code.
6. **Is Kazakh good enough?** Source 15 does not test Kazakh. Source 35 does and gives a first answer for retrieval: bge-m3 is first among the six tested retrievers (correct passage among the first ten in 92.9% of cases, BM25 80.7%), although on general questions, not on a price list. Good retrieval was not enough for good answers: with another retriever and lower recall the same model answered better, and with the two best retrievers ten passages gave worse answers than five, which agrees with 16. For the models themselves the picture is worse: in 34, over Kazakh and Russian together, GPT-4o and DeepSeek V3 reach about 77% and Qwen 2.5 7B Instruct 47.8%. Neither work tests a 4B model or a dialogue. The Kazakh part of the project therefore needs its own test, and the quality of the Kazakh text must be read by a person.

## 3.4 Gap

Lead scoring studies (11, 12) work with structured data and do not cover free-text messenger conversations. Studies of sales agents (27, 28) measure persuasion and satisfaction, not the correctness of the lead card. Agent studies use general benchmarks and mostly hosted models.

The idea of the project is not new by itself. Source 26 already combines a local 3B model, a state machine and the storage of qualified leads. According to its abstract, complex questions go to a hosted model, so a part of the dialogue leaves the company's hardware, and the only reported result is a response time 60% shorter than with hosted models alone; the abstract gives no numbers for the correctness of the fields and the lead class or for invented facts. The full text is closed and still has to be read. Commercial products offer the same function without a published way of measuring it (section 4).

In the databases searched so far no work was found that turns messenger chats in Russian and Kazakh into validated CRM lead cards with a handoff to a person, runs completely on hardware a small business can own, and measures the correctness of the fields, the class, the handoff and the invented facts against baselines. This is the gap the project addresses. Its contribution is the engineering around a small model and its measurement, not a new model. The statement has to be checked again after the search in Scopus and Web of Science.

## 3.5 Technical documentation

| # | Source | Link |
|---|---|---|
| 21 | HighLevel, How to create and set up a Conversation AI bot in HighLevel | [help.gohighlevel.com](https://help.gohighlevel.com/support/solutions/articles/155000004401-how-to-set-up-a-conversation-ai-bot) |
| 22 | Meta, About the WhatsApp Business Platform | [developers.facebook.com](https://developers.facebook.com/documentation/business-messaging/whatsapp/about-the-platform) |
| 23 | Telegram, Telegram Bot API (version 10.5) | [core.telegram.org](https://core.telegram.org/bots/api) |
| 24 | Bitrix24, REST API | [apidocs.bitrix24.com](https://apidocs.bitrix24.com) |
| 25 | OWASP, Top 10 for LLM Applications (version 2025) | [owasp.org](https://owasp.org/www-project-top-10-for-large-language-model-applications/) |

Numbers 21–25 were 14–18 in the version for pre-defense 1 (tag `prob-period-1`).

## 3.6 Supporting materials

- Protocol of the search of 25 December 2026: [30-literature-search-protocol.md](30-literature-search-protocol.md)
- Verification table, first search protocol and IEEE list for sources 1–25: [papers/Sources_verification.xlsx](../papers/Sources_verification.xlsx)
- Copies of the papers (PDF) and an index: [papers/](../papers/)
