# 30. Literature search protocol

This protocol describes the literature search of 25 December 2026. It supplements the first selection of sources, which was made earlier and in a different way (by topic and by the references of key papers, with counts recorded on 8 December 2026; see [section 3.1](03-literature-review.md) and the sheet "Search protocol" of [Sources_verification.xlsx](../papers/Sources_verification.xlsx)). The results are used in [section 3](03-literature-review.md); the reference numbers are those of [references.md](references.md).

**Status:** Scopus and Web of Science have **not** been searched, because they need the university subscription. ACM Digital Library and Google Scholar could not be searched directly. The query strings for them are ready in section 30.9.

## 30.1 Questions

Main question: which methods exist for an LLM agent that holds the first dialogue with a B2B customer in a messenger, collects the fields of a request, assigns a lead class and writes a card to a CRM, and how is their quality measured?

| Query | Question |
|---|---|
| S1 | Are there LLM systems for lead qualification and sales dialogues, and how are they evaluated? |
| S2 | How well do LLMs collect slots (fields) in a task-oriented dialogue? |
| S3 | What does a forced output structure (JSON schema) give, and what does it cost? |
| S4 | How reliable are answers from a knowledge base in customer service, and how are invented facts found? |
| S5 | How well do defenses against prompt injection work? |
| S6 | What can small models that run on local hardware do? |
| S7 | What is known about the quality of LLMs in Kazakh? |

## 30.2 Databases

| Database | Access on 25 December 2026 | Used |
|---|---|---|
| IEEE Xplore | Search of the website works without a subscription; many abstracts are shortened, full texts are partly closed | Yes |
| arXiv | Open API | Yes |
| ACL Anthology | The complete index with abstracts was downloaded and filtered on a local computer (55,203 entries from 2023 or later) | Yes |
| OpenAlex | Open API with a limit on requests; query S3 failed in three runs (errors 429 and 503) | Yes, without S3 |
| Semantic Scholar | Open API with a limit on requests | Yes |
| Crossref, only DOIs with the ACM prefix 10.1145 | Open API; no AND and OR, no phrase search | Yes, as a partial replacement of ACM Digital Library |
| ACM Digital Library | The website answers with a bot check (HTTP 403) | **No** |
| Google Scholar | The website answers with a browser check | **No** |
| DBLP | The website answers with a bot check | **No** |
| Scopus | Needs a subscription; the search page answers with HTTP 403 | **No** |
| Web of Science | Needs a subscription | **No** |

Bot checks were not bypassed. OpenAlex, Semantic Scholar and Crossref are separate open indexes. They do not replace Scopus or Web of Science, and their numbers must not be reported as such.

## 30.3 Queries

Every query is a set of groups: words of one group are joined with OR, groups with AND.

| Query | String |
|---|---|
| S1 | ("lead qualification" OR "lead scoring" OR "sales dialogue" OR "sales agent" OR "sales conversation" OR "sales conversations") AND ("large language model" OR "large language models" OR "LLM" OR "LLMs" OR "chatbot") |
| S2 | ("slot filling" OR "dialogue state tracking" OR "task-oriented dialogue") AND ("large language model" OR "large language models" OR "LLM" OR "LLMs") |
| S3 | ("structured output" OR "structured outputs" OR "constrained decoding" OR "grammar-constrained" OR "JSON schema") AND ("large language model" OR "large language models" OR "LLM" OR "LLMs") |
| S4 | ("retrieval-augmented generation" OR "retrieval augmented generation") AND ("customer service" OR "customer support") AND ("large language model" OR "large language models" OR "LLM" OR "LLMs") |
| S5 | ("prompt injection") AND ("defense" OR "benchmark" OR "evaluation") AND ("agent" OR "agents" OR "LLM-integrated") |
| S6 | ("small language model" OR "small language models") AND ("function calling" OR "tool calling" OR "information extraction" OR "dialogue" OR "structured output") |
| S7 | ("Kazakh") AND ("large language model" OR "large language models" OR "LLM" OR "LLMs") |

How the string was entered in each database:

| Database | Field | Order of results |
|---|---|---|
| IEEE Xplore | All Metadata | relevance |
| arXiv | abstract (`abs:`), date of submission | relevance |
| ACL Anthology | title and abstract | number of groups found in the title, then newest first |
| OpenAlex | `title_and_abstract.search` | default order |
| Semantic Scholar | title and abstract, `+` for AND, `\|` for OR | number of citations |
| Crossref, ACM prefix | a short text without operators, for example S4: `retrieval-augmented generation customer service hallucination` | score of Crossref |

The short texts for Crossref: S1 `large language model sales dialogue lead qualification`; S2 `large language model slot filling dialogue state tracking`; S3 `large language model structured output constrained decoding JSON`; S4 as above; S5 `prompt injection defense LLM agents`; S6 `small language models function calling information extraction`; S7 `Kazakh large language model evaluation`.

Filter in all databases: published 2023–2026. The first 25 results of every query were viewed, or all of them if there were fewer.

## 30.4 Results of each query

All queries were run on 25 December 2026; the time is that of Astana (UTC+5). "Found" is the number reported by the database. For Crossref it counts every work that contains any of the words, so it says nothing about the topic. "Abstract" is the number of viewed results that passed the check of the title; "Included" is the number of them in the final list. One work can be found by several databases and is then counted in each row.

| Query | Database | Found | Viewed | Abstract | Included | Time |
|---|---|---|---|---|---|---|
| S1 | IEEE Xplore | 12 | 12 | 4 | 1 | 11:13 |
| S1 | arXiv API | 19 | 19 | 8 | 1 | 11:14 |
| S1 | Crossref, ACM prefix | 19,230 | 25 | 3 | 0 | 11:14 |
| S1 | ACL Anthology | 7 | 7 | 5 | 2 | 11:15 |
| S1 | OpenAlex | 101 | 25 | 14 | 1 | 11:17 |
| S1 | Semantic Scholar | 55 | 25 | 7 | 1 | 11:31 |
| S2 | IEEE Xplore | 62 | 25 | 2 | 0 | 11:13 |
| S2 | arXiv API | 192 | 25 | 4 | 0 | 11:14 |
| S2 | Crossref, ACM prefix | 21,645 | 25 | 1 | 0 | 11:14 |
| S2 | ACL Anthology | 129 | 25 | 5 | 2 | 11:16 |
| S2 | OpenAlex | 460 | 25 | 6 | 0 | 11:21 |
| S2 | Semantic Scholar | 345 | 25 | 1 | 0 | 11:31 |
| S3 | IEEE Xplore | 242 | 25 | 4 | 0 | 11:13 |
| S3 | arXiv API | 463 | 25 | 5 | 0 | 11:14 |
| S3 | Crossref, ACM prefix | 20,213 | 25 | 0 | 0 | 11:15 |
| S3 | ACL Anthology | 123 | 25 | 3 | 1 | 11:16 |
| S3 | Semantic Scholar | 1,055 | 25 | 3 | 0 | 11:44 |
| S3 | OpenAlex | failed | 0 | 0 | 0 | 11:18–11:46 |
| S4 | IEEE Xplore | 117 | 25 | 2 | 0 | 11:13 |
| S4 | arXiv API | 35 | 25 | 4 | 0 | 11:14 |
| S4 | Crossref, ACM prefix | 12,889 | 25 | 2 | 1 | 11:15 |
| S4 | ACL Anthology | 8 | 8 | 4 | 0 | 11:16 |
| S4 | OpenAlex | 239 | 25 | 5 | 0 | 11:28 |
| S4 | Semantic Scholar | 128 | 25 | 3 | 0 | 11:35 |
| S5 | IEEE Xplore | 145 | 25 | 1 | 0 | 11:13 |
| S5 | arXiv API | 621 | 25 | 3 | 0 | 11:14 |
| S5 | Crossref, ACM prefix | 6,525 | 25 | 1 | 0 | 11:15 |
| S5 | ACL Anthology | 25 | 25 | 5 | 1 | 11:16 |
| S5 | OpenAlex | 1,709 | 25 | 6 | 1 | 11:30 |
| S5 | Semantic Scholar | 989 | 25 | 5 | 1 | 11:35 |
| S6 | IEEE Xplore | 45 | 25 | 5 | 0 | 11:13 |
| S6 | arXiv API | 80 | 25 | 5 | 1 | 11:14 |
| S6 | Crossref, ACM prefix | 32,137 | 25 | 2 | 1 | 11:15 |
| S6 | ACL Anthology | 27 | 25 | 4 | 0 | 11:16 |
| S6 | OpenAlex | 271 | 25 | 11 | 1 | 11:30 |
| S6 | Semantic Scholar | 176 | 25 | 4 | 1 | 11:44 |
| S7 | IEEE Xplore | 40 | 25 | 4 | 0 | 11:14 |
| S7 | arXiv API | 14 | 14 | 4 | 1 | 11:14 |
| S7 | Crossref, ACM prefix | 22,751 | 25 | 0 | 0 | 11:15 |
| S7 | ACL Anthology | 18 | 18 | 7 | 1 | 11:16 |
| S7 | OpenAlex | 161 | 25 | 4 | 1 | 11:31 |
| S7 | Semantic Scholar | 117 | 25 | 7 | 2 | 11:41 |

## 30.5 Criteria

**Included** if all are true:

1. published in 2023–2026, in English;
2. peer-reviewed (journal, conference or workshop);
3. answers one of the questions S1–S7 for a text dialogue, extraction of fields, answers from a knowledge base, security of an agent, a small local model or the Kazakh language;
4. describes a method and gives measured results.

**Excluded** if any is true:

1. preprint without a peer-reviewed version found, repository deposit or registered study plan;
2. no abstract available, so the work cannot be judged;
3. far from the task (other domain, speech or images, needs training on large private data);
4. a source already in the list or a work selected here covers the same point closer to the task or with stronger evidence;
5. no measured result, or a venue whose reviewing is doubtful.

## 30.6 Selection by steps

| Step | Left | Removed |
|---|---|---|
| Viewed results of all queries | 953 | |
| Automatic removal of duplicates: the same DOI (90), then the same title without case, spaces and punctuation (99) | 764 | 189 |
| Duplicates that the automatic step missed: two versions of one work with different titles | 760 | 4 |
| Already in the list of the project ([5], [9], [18], [20]) | 756 | 4 |
| Check of the title | 109 | 647 |
| Check of the abstract | 17 | 92 |
| Check of the full text (of the abstract, if the text is closed) and quality score | **11** | 6 |

Reasons at the abstract step: covered by a closer or stronger source 35, far from the task 31, not peer-reviewed 18, no abstract 6, no measured result of its own or doubtful venue 2.

## 30.7 Quality score

Each criterion gives 0, 1 or 2 points, 8 in total. A work is included from 5 points.

| Criterion | 0 | 1 | 2 |
|---|---|---|---|
| Peer review (P) | none | small or little-known venue | established journal or conference |
| Reproducibility (R) | nothing shared, or not known | public data or prompts | code and data shared, according to the authors |
| Closeness to the task (C) | far | one part of the task | dialogue with a customer, answers from a knowledge base in Kazakh, or checks of invented facts |
| Clear metrics (M) | none | partly described or indirect | defined and measured on described data |

| Source | P | R | C | M | Sum | Basis | Decision |
|---|---|---|---|---|---|---|---|
| Raffella, Prince Mary, Smart Lead Generation Chatbot | 1 | 0 | 2 | 1 | 4 | abstract only | Included as [26] by exception: the closest existing system. Used to describe what exists, not as proof of a result |
| Su et al., SalesLLM | 2 | 2 | 2 | 2 | 8 | parts of the full text | Included [27] |
| Gromada et al., From Simulation to Reality | 2 | 1 | 2 | 2 | 7 | full text without appendices | Included [28] |
| Aguirre et al., medium-scale LLMs for SMEs | 2 | 1 | 1 | 2 | 6 | parts of the full text | Included [29] |
| Alijanpour Shalmani et al., When the Database Fails | 2 | 2 | 2 | 1 | 7 | full text | Included [30] |
| Kavathekar et al., Small Models, Big Tasks | 2 | 2 | 1 | 2 | 7 | parts of the full text (arXiv version) | Included [31] |
| Kumar et al., Structure Tax | 2 | 1 | 1 | 2 | 6 | parts of the full text | Included [32] |
| Zhan et al., Adaptive Attacks | 2 | 2 | 1 | 2 | 7 | parts of the full text | Included [33] |
| Togmanov et al., KazMMLU | 2 | 1 | 1 | 2 | 6 | parts of the full text | Included [34] |
| Mansurova et al., Kazakh question answering with RAG | 2 | 2 | 2 | 2 | 8 | parts of the full text | Included [35] |
| Singha Roy, Numerical Hallucinations in RAG | 2 | 1 | 2 | 2 | 7 | abstract only | Included [36] |
| Gromada et al., persona-driven simulation ([doi](https://doi.org/10.18653/v1/2025.emnlp-industry.16)) | 2 | 1 | 2 | 1 | 6 | parts of the full text | Excluded: 104 dialogues rated by 3 people; the later work of the same group [28] checks the same method on real users |
| Cui et al., Rethinking Assessments of Prompt Injection ([doi](https://doi.org/10.18653/v1/2026.findings-acl.1191)) | 2 | 2 | 1 | 2 | 7 | conclusion and limitations | Excluded: agents with tools are left out by the authors; [18] and [33] are closer |
| Yuan et al., causal analysis of structured output ([doi](https://doi.org/10.18653/v1/2026.findings-eacl.91)) | 2 | 2 | 1 | 2 | 7 | conclusion and limitations | Excluded: the main analysis is on hosted GPT models; [32] tests 4B and 8B models |
| González Juclà et al., retrieval for a support chatbot ([doi](https://doi.org/10.18653/v1/2026.eacl-industry.13)) | 2 | 1 | 1 | 2 | 6 | parts of the full text | Excluded: the ranking step sends 50 documents to a hosted model for each question, which does not fit the project |
| Tleubayeva et al., contradictions in English and Kazakh ([doi](https://doi.org/10.1109/SNPD65828.2025.11254178)) | 1 | 0 | 2 | 1 | 4 | abstract only | Excluded: 100 questions; the later and larger work with some of the same authors [35] is open |
| Sharma, Afzal, LLMs for lead qualification ([doi](https://doi.org/10.5121/ijaia.2025.16204)) | 1 | 0 | 2 | 0 | 3 | full text | Excluded: see below |

The paper of Sharma and Afzal (International Journal of Artificial Intelligence & Applications, 2025) has the closest title of all. It says that its "empirical results show marked improvements in lead qualification accuracy", but the text contains no table, test set or number for its own system. It is therefore not used as evidence.

## 30.8 What was checked for the selected sources

- Authors, title, year, venue and DOI were compared with the Crossref record; for the works of ACL Anthology also with the page of the publisher. The ten DOIs lead to the page of the publisher (IEEE and ACM pages then show a bot check); [29] has no DOI and is cited by its page in ACL Anthology.
- One difference was found: for [33] Crossref gives pages 7101–7117, while the paper itself and ACL Anthology give 7116–7132. The numbers of the publisher are used.
- [26] and [36] were read only as abstracts; this is marked in section 3.2. Statements about them do not go beyond the abstract.
- For the other nine works the parts on method, results and limitations were read. The appendices were not read completely.

The 25 earlier sources were checked again on the same day:

| Source | Result |
|---|---|
| [2], [3], [5], [7]–[12], [14]–[16], [20] | Match the Crossref record: authors, title, year, volume, pages |
| [13], [17], [18] | Match the page of the publisher |
| [1] | Match with arXiv; the paper is listed on the page of ICLR 2023. The OpenReview page shows a browser check, so it was not read again |
| [4] | Matches arXiv (version 5). A preprint; no peer-reviewed version was found in Crossref |
| [6], [19] | Correct, but the link led to the preprint. Replaced by the page of the ICLR proceedings, page numbers added |
| [21], [23], [24], [25] | Pages open; the title and, where given, the date and the version match |
| [22] | The page was updated on 11 December 2026; the old date was August 4, 2026. Date corrected |

## 30.9 Still to be done with the university access

The strings are the same as in section 30.3. In Scopus each goes into Advanced search as:

`TITLE-ABS-KEY(<string>) AND PUBYEAR > 2022 AND PUBYEAR < 2027`

Example for S1: `TITLE-ABS-KEY(("lead qualification" OR "lead scoring" OR "sales dialogue" OR "sales agent" OR "sales conversation" OR "sales conversations") AND ("large language model" OR "large language models" OR "LLM" OR "LLMs" OR "chatbot")) AND PUBYEAR > 2022 AND PUBYEAR < 2027`

In Web of Science (Core Collection, Advanced Search): `TS=(<string>) AND PY=(2023-2026)`

In ACM Digital Library (Advanced Search, field Abstract, dates 2023–2026): the groups of the string, one line for each group, joined with AND.

In Google Scholar (years 2023–2026) a shorter string is needed, because long ones are cut:

| Query | String for Google Scholar |
|---|---|
| S1 | "large language model" ("lead qualification" OR "lead scoring" OR "sales dialogue") |
| S2 | "large language model" ("slot filling" OR "dialogue state tracking") |
| S3 | "language model" ("structured output" OR "constrained decoding") JSON |
| S4 | "retrieval-augmented generation" "customer service" hallucination |
| S5 | "prompt injection" defense "LLM agent" |
| S6 | "small language models" ("function calling" OR "information extraction") |
| S7 | Kazakh "large language model" evaluation |

For every query write down the date, the number found and the works viewed. New works go through sections 30.5–30.7.

| Query | Scopus | Web of Science | ACM Digital Library | Google Scholar | Date |
|---|---|---|---|---|---|
| S1 | | | | | |
| S2 | | | | | |
| S3 | | | | | |
| S4 | | | | | |
| S5 | | | | | |
| S6 | | | | | |
| S7 | | | | | |

## 30.10 Limitations

- Scopus, Web of Science, ACM Digital Library and Google Scholar are missing. A relevant work that is only there would not be found.
- Only the first 25 results of a query were viewed. For broad queries (S3, S5) this is a small part of what was found. Semantic Scholar sorts by citations, so new works are less visible there.
- The selection was done in one pass without a second reader, so there is no measure of agreement. For works removed by the title the single reasons were not written down.
- The scores in section 30.7 are a judgement. [26] and [36] were scored from the abstract only, [26] is below the limit and is included by exception.
- The first selection of sources [1]–[25] was not made by this protocol. The scale of section 30.7 was not applied to it.
- Relevant preprints were found but not used, because they are not peer-reviewed. Only their abstracts were read. They should be checked again before the final defense, because they study the problem of this project, correct content under a forced schema: [arXiv:2609.23742](https://arxiv.org/abs/2609.23742) and [arXiv:2605.26128](https://arxiv.org/abs/2605.26128) (valid JSON with wrong content), [arXiv:2607.18261](https://arxiv.org/abs/2607.18261) (the same for agents that take orders).
