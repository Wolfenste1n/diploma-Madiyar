# 3. Literature review

## 3.1 Search and selection of sources

The review covers the themes the project depends on: LLM agents and tool use, task-oriented dialogue and slot tracking, retrieval-augmented generation and its evaluation, reliability and security (hallucination, prompt injection, output formats), local inference of quantized models, evaluation methods, and lead scoring.

- **Search protocol.** Review question, period (2020–2026), databases, inclusion and exclusion criteria, quality scoring and eight queries (Q1–Q8) with the number of hits per database are in the sheet "Search protocol" of [Sources_verification.xlsx](../papers/Sources_verification.xlsx). IEEE Xplore and OpenAlex were searched on 8 December 2026; Scopus, Web of Science, ACM Digital Library and Google Scholar are still to be searched.
- **Result.** 25 sources: 20 scientific publications (19 from 2022 or later and one foundational work from 2020) and 5 technical documents (20% web sources, the limit is 30%).
- **Verification.** Title, authors, year, venue, volume, pages and DOI of every source were checked against arXiv, Crossref and OpenAlex records and the publisher or documentation pages (sheet "Verification").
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

## 3.3 Synthesis

- **What approaches exist.** Tool-calling agents (1–3, 19), dialogue state tracking with function calling (5, 20), retrieval grounding and its evaluation (4, 13, 14, 16), multilingual embeddings (15), quantized local inference (17), evaluation of agent behavior (6, 8) and lead scoring with machine learning on structured data (11, 12).
- **What is already known.** The agent loop is established; reliability is the open issue. LLMs are weak at exact slot tracking (5) unless the state is made explicit (20), hallucinate (7), can be hijacked through untrusted text (9, 18), lose reasoning quality under strict formats (10) and use long contexts poorly (16). 4-bit quantization makes 7–9B models fit consumer GPUs with a small loss (17).
- **Limitations the project takes into account.** The design uses a local quantized model, an explicit state machine, schema validation, retrieval of a few short chunks, knowledge-base-only answers for facts, a tool whitelist, end-state evaluation of the CRM record (6), RAG metrics (14) and human labels as the primary metric, with LLM judges only as a secondary scorer.

## 3.4 Gap

Lead scoring studies work with structured data and do not cover free-text messenger conversations; agent studies use general benchmarks and hosted models. No evaluated pipeline turns messenger chats into validated CRM lead cards with human handoff for small businesses, running on hardware a small business can own. This is the gap the project addresses.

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

- Verification table, search protocol and IEEE list: [papers/Sources_verification.xlsx](../papers/Sources_verification.xlsx)
- Copies of the papers (PDF) and an index: [papers/](../papers/)
