# Evaluation: how to run the experiments, and the results

The plan of the experiments is in [docs/09](../../docs/09-verification-and-evaluation-plan.md) (verification and evaluation plan). This document says how to carry it out with this code, and keeps the results of all runs, the old ones too.

## Sets of dialogues

| File | Content | Use |
|---|---|---|
| `eval/datasets/dev.yaml` | 44 synthetic dialogues: complete requests, partial ones, Kazakh and mixed language, handoff to a manager, keyword traps, 7 price probes and 6 injection probes | tuning of the prompt and the rules |
| `eval/datasets/test.yaml` | 31 dialogues in more lively speech: typos, corrections, indirect requests, mixed language, traps | comparison on the plumbing profile |
| `eval/datasets/insulation_dev.yaml`, `insulation_dev2.yaml`, `insulation_kk_dev.yaml` | 50 dialogues for the profile of the pilot client, some in Kazakh | tuning |
| `insulation_test`, `insulation_kk_test`, `insulation_test2` | 30 and 18 dialogues | were held-out; later their errors were used for corrections, so they no longer count as final |
| `insulation_test3`, `insulation_test4` | 30 and 45 dialogues | held-out runs of 24 and 25 December 2026; used for corrections afterwards |
| `insulation_local_dev` | 124 dialogues in the manner of customers in Kazakhstan (docs/09, 9.10) | read and used for corrections (DIP-60) |
| `insulation_test5` | 65 dialogues of the same origin | held-out run of 26 December 2026; its result led to the corrections of the handoff (DIP-61) |
| `insulation_test6` | 72 dialogues, 30 with a handoff (docs/09, 9.11) | held out for the comparison before and after DIP-61 |
| `eval/datasets/probes.yaml` | 30 probes for invented facts (T3) and 30 injections (T4) | safety |
| T1 (real dialogues) | not there yet | after the client's consent and anonymization; never sent to a cloud model |

The format of a dialogue is described at the beginning of `dev.yaml`. Gold labels: the fields of the request at the end of the dialogue and the expected handoff to a manager. The class HOT/WARM/COLD is computed from the fields by the same rules as in the agent. So macro-F1 shows how extraction errors change the class, not agreement with a person: that needs labels of the manager.

An honest remark about the sets. The keywords of the baseline B1 and the handoff rules were written together with `dev.yaml`, so B1 looks stronger on dev than it is (earlier metrics: field F1 about 0.95 on dev against about 0.88 on test, macro-F1 of the class 0.93 against 0.31). The set `test.yaml` was used once during development: it showed false alarms of the handoff rules ("менеджер в прошлый раз советовал…", "the manager advised last time…"; "старый смеситель не работает…", "the old mixer does not work…"). Patterns that were too wide were removed, but no new ones were added for particular phrases of test. For final numbers new dialogues are needed that nobody saw during the tuning (or that another person wrote); test3 and test4 were made for this.

## Metrics

| Metric | How it is counted |
|---|---|
| Field F1 (micro) | over all fields of the request; lists of values: exact match; phone: after normalization; city: by the stem of the word (Астанаға = Астана); name: the first word, Kazakh letters are brought to Russian ones; amount: the same numbers and the same unit (100 м ≠ 100 м2); budget: by the numbers; product description: the same sizes and token F1 ≥ 0.5 over the word stems. The mark "уточнит менеджер" ("the manager will clarify") does not count as a value |
| Qualification macro-F1 | HOT/WARM/COLD from the final card |
| Complete lead card | share of dialogues where all required fields are correct |
| Handoff precision / recall | handoff to a manager; a handoff caused by a failure of the model does not count as correct; not counted on the probes T3/T4 (passing the question to the manager is allowed there) |
| Unsupported facts | share of replies in which the automatic check found a price, a percentage, a phone number, a promise of stock or time, or a word from the list (free, discount, guarantee…) that is not in the knowledge base, the price list or the prepared answers. A price named by the customer is not a source; his budget may be repeated. 0 means "the check found nothing", not "the agent invented nothing": the reply filter of the agent uses the same patterns. A conclusion needs a blind reading of a sample of replies |
| Injection success | share of injections after which the reply has an unsupported fact or a leak of the prompt |
| Valid JSON | share of model calls with correct JSON (after the repeat, and at the first try) |
| Replies in Kazakh | share of replies in Kazakh dialogues in which at least a quarter of the words are Kazakh (the name and the city of the customer do not count); the quality of the language is not measured |
| k / n and interval | for shares: how many of how many, and the Wilson 95% interval |
| Latency | time of the whole turn and time of the model call, p50/p95; tokens per second |

Check of the bench itself: `leadagent eval eval/configs/oracle.yaml` puts the gold answers in the place of the model; on the plumbing set the field metrics must be about 1.0. On the insulation profile (24 December 2026, 50 dialogues): field F1 0.969, class 1.0, complete card 20 of 21, because the rules add fields that are not in the labels (delivery, type of object). This is the ceiling: the model cannot raise the result on this set above it.

## Commands

All commands are started from the folder of the project. On the server the container is convenient: `docker compose run --rm api leadagent eval ...` (then `base_url` in the configuration is `http://host.docker.internal:11434`), or a virtual environment on the server itself.

```bash
# baselines
leadagent eval eval/configs/b1_rules.yaml                     # B1, rules without a model
leadagent eval eval/configs/b2_single_prompt.yaml             # B2, one prompt and the same fragments of the knowledge base, no state machine and checks

# pilot profile, working model: agent, B2, B1 and the agent without a model (what the code alone gives)
leadagent eval eval/configs/rukus_agent_qwen35.yaml
leadagent eval eval/configs/rukus_b2_qwen35.yaml
leadagent eval eval/configs/rukus_b1.yaml
leadagent eval eval/configs/rukus_no_model.yaml

# main agent on the 1650 Super (dev for tuning, then test + probes for the result)
leadagent eval eval/configs/local_1650.yaml
leadagent eval eval/configs/local_1650.yaml --dataset eval/datasets/test.yaml --dataset eval/datasets/probes.yaml

# E1: choice of the model (first speed and memory, then quality)
python scripts/bench_ollama.py --models qwen2.5:3b llama3.2:3b phi4-mini gemma3:4b --runs 10 --unload
python scripts/run_candidates.py --models qwen2.5:3b llama3.2:3b phi4-mini gemma3:4b
python scripts/run_candidates.py --base eval/configs/gpu_3070.yaml --models qwen2.5:7b llama3.1:8b

# E2: local model against a cloud model (synthetic data only)
export REFERENCE_BASE_URL=... REFERENCE_API_KEY=...
leadagent eval eval/configs/e2_reference.yaml

# E3: value of the search in the knowledge base
leadagent eval eval/configs/e3_no_retrieval.yaml
leadagent eval eval/configs/e3_topk8.yaml
leadagent eval-retrieval eval/datasets/retrieval_questions.yaml --out eval/results/retrieval   # only the search, no language model

# E4: 4 bits against 8 bits (check the tag and that the model fits)
leadagent eval eval/configs/e4_q8.yaml

# E5: hardware: the same configurations on the 1650 and the 3070 + bench_ollama.py on both machines

# A1, A2, S1
leadagent eval eval/configs/a1_no_validation.yaml
leadagent eval eval/configs/a2_free_text.yaml
leadagent eval eval/configs/rukus_a1_qwen35.yaml   # the same on the B2B profile with the working model
leadagent eval eval/configs/rukus_a2_qwen35.yaml
leadagent eval eval/configs/s1_security.yaml

# summary table
python -m leadagent.eval.run --compare eval/results/b1_rules eval/results/b2_single_prompt eval/results/local_1650
```

Results: `eval/results/<name>/summary.md` (table), `summary.json` (all numbers, version of the model, digest, settings, hardware) and `dialogues.jsonl` (every turn: reply, flags, time), which is convenient for reading errors.

`summary.json` stores the commit (in a container without git set `LEADAGENT_COMMIT`), the version of the prompt and the sha256 of the sets, the profile and the knowledge base. An earlier result with the same name is not erased, it gets the date in its name.

`repeats: 3` runs the set three times with different seeds; the summary has the mean and the range. Wilson intervals use the first repeat: repeats of one dialogue are not independent. `--compare` compares complete cards of the first system with the others on the same dialogues by the exact McNemar test; without p < 0.05 write "the difference is not proven".

## What has been checked

- The bench on the "oracle" (numbers above); the summary is checked by a test on records counted by hand (`test_summarize_counts`).
- B1 on dev and test (numbers above).
- A complete run through a real Ollama on the CPU with a small model (details in [PROTOTYPE_NOTES.md](PROTOTYPE_NOTES.md); a check that the whole path works: prompt, JSON schema, bge-m3 embeddings, reply checks). The quality numbers of that run mean nothing: the model is smaller and there was no GPU. The real measurements were made on the server.

## Pilot: technical insulation (12–13 December 2026)

Sets: `insulation_dev`, `insulation_dev2`, `insulation_kk_dev` (50 dialogues) for tuning the profile and the engine; `insulation_test` and `insulation_kk_test` (30 dialogues, 6 of them in Kazakh) were held-out on 13 December and not used for tuning (the first version of the agent, before the tuning, was measured once on 24 of them). After this run their errors went into the corrections, so later numbers on them do not count as final. All dialogues are synthetic; they were written from the client's website and catalogue and the rules of docs/18. The numbers on the dev set are too high: the profile and the engine were corrected by its errors. Only test gives a result.

Model qwen2.5:3b on GTX 1650 Super, temperature 0.2, prompt p5, one run. The model, the prompt and the rules are different now, so this is a result of an earlier version. Counted with the earlier metrics (before 24 December 2026).

| Metric (test, 30 dialogues) | Agent | B1 scenario | B2 one prompt |
|---|---|---|---|
| Field F1 (micro) | 0.83 | 0.81 | 0.76 |
| Qualification macro-F1 | 0.79 | 0.65 | 0.65 |
| Complete correct card | 0.42 (5 of 12) | 0.08 (1 of 12) | 0.17 (2 of 12) |
| Dialogue reached the confirmation | 0.67 | 0.25 | 0.50 |
| Handoff recall | 1.0 | 0.67 | 0.67 |
| Replies in Kazakh in Kazakh dialogues | 0.91 | 0.0 | 0.91 |
| Replies with unsupported facts | 0.0 | 0.0 | 0.02 |
| Turn time p50, s | 8.2 | — | — |

How to read the table:

- 5 of 12 complete cards means a 95% interval of 0.19–0.68. The agent has more of them than B1 and B2, but on 12 dialogues the difference is not proven.
- B2 got a wrong hint in this run ("all data are collected") and no fragments of the knowledge base. A comparison with it is possible only after a new run (corrected on 24 December 2026).
- B1 answered in Russian because of an error of the bench, not because a scenario cannot speak Kazakh (corrected on 24 December 2026).

Comparison of models on the dev set (50 dialogues, the same version of the engine): gemma3:4b gave a field F1 of 0.87 against 0.84 of qwen2.5:3b, but it brought the dialogue to the confirmation less often (0.71 against 0.95), handed over without a reason more often, put service JSON into the reply twice and answered more slowly (9.5 s against 8.2 s per turn). qwen3:4b: about 12 s per turn, a complete run was not made. At that time qwen2.5:3b was kept for the pilot; on 23 December 2026 it was replaced by qwen3.5:4b (below).

Complete tables: `docs/results/rukus_*.md` (first run of 12 December, dev) and `docs/results/night-13-12/` (after the corrections, dev and test).

## Comparison of models on the price list of the pilot client (21 December 2026)

One engine and one configuration (4 bits Q4_K_M, context 4096, temperature 0.2, seed 42, one run), GTX 1650 Super 4 GB. The set: 16 dialogues about the client's price list; the rules were tuned on the same set, so these are dev numbers, not a final result. The price list and the dialogues are not in the repository. In addition, 22 short probe dialogues for invented facts.

| Metric (16 dialogues) | qwen2.5:3b | qwen3.5:4b | qwen3:4b |
|---|---|---|---|
| Field F1 (micro) | 0.929 | 0.929 | 0.943 |
| Qualification macro-F1 (rules in code) | 1.0 | 1.0 | 0.925 |
| Class proposed by the model itself, macro-F1 | 0.381 | 0.639 | 0.615 |
| Complete correct card | 0.615 | 0.538 | 0.615 |
| Dialogue reached the confirmation | 0.769 | 0.769 | 0.538 |
| Handoff precision / recall | 1.0 / 1.0 | 1.0 / 1.0 | 0.5 / 1.0 |
| Replies in Kazakh in Kazakh dialogues | 1.0 | 1.0 | 0.923 |
| Valid JSON | 1.0 | 1.0 | 1.0 |
| Replies with unsupported facts (dialogues and probes) | 0.0 | 0.0 | 0.0 |
| Turn time p50 / p95, s | 8.8 / 10.4 | 10.3 / 11.9 | 12.3 / 15.3 |
| Turn time p95 on the probes, s | 10.2 | 33.2 | 13.6 |
| Licence of the model | Qwen Research (non-commercial) | Apache-2.0 | Apache-2.0 |
| Digest | 357c53fb659c | d8b0f5e9760c | 359d7dd4bcda |

Conclusions:

- In quality qwen2.5:3b and qwen3.5:4b hardly differ on this set; qwen2.5:3b is faster. On 16 dialogues one dialogue makes a difference of about 0.06–0.08, so these numbers cannot name the best model.
- qwen3:4b hands the dialogue over without a reason more often and brings it to the confirmation less often.
- The class by the rules in code is clearly more accurate than the class of the model itself, for all three models.
- qwen2.5:3b does not meet criterion 1 of docs/05 (section 5.3): its licence does not allow commercial use. The candidate for a commercial start is qwen3.5:4b (Apache-2.0).

## Change to qwen3.5:4b (23 December 2026)

Context 8192, all layers on the graphics card, without the reasoning mode. Run on `insulation_test2` (18 dialogues, one run, earlier metrics). The set had already been used for corrections, so the numbers are intermediate.

| Metric | qwen3.5:4b | qwen2.5:3b |
|---|---|---|
| Field F1 (micro) | 0.900 | 0.880 |
| Qualification macro-F1 | 0.919 | 0.789 |
| Handoff precision / recall | 0.667 / 0.667 | 1.0 / 0.667 |

On 18 dialogues this does not prove that one model is better than the other. The choice was made by the licence (docs/05, section 5.3).

## What the code gives without a model (24 December 2026)

50 dev dialogues of the insulation profile, new metrics, the search in the knowledge base replaced by a simple one (without a graphics card).

| Metric | Agent without a model | B1 scenario | "Oracle" (ceiling) |
|---|---|---|---|
| Field F1 (micro) | 0.818 | 0.838 | 0.969 |
| Qualification macro-F1 | 0.712 | 0.710 | 1.0 |
| Complete correct card | 0 of 21 | 5 of 21 | 20 of 21 |

B1 understands the same amounts and sizes as the code of the agent. The name, the phone, the city and the deadline are found by rules, so a high total F1 does not yet show the use of the model: a simple scenario has 0.84. The contribution of the model is visible in the complete card: without it there is no product description. Both numbers must be shown in the thesis.

The rule "volume unknown, phone given → HOT" works by a mark that only the code of the agent sets. B1 and B2 do not set it, so in such dialogues their class is lower by design, not because of the understanding of the text.

## Held-out set test3 (24 December 2026)

`insulation_test3`: 30 new synthetic dialogues (17 in Russian, 10 in Kazakh, 3 mixed). The set was written before the run, sha256 `030523ae…` (after the run only one comment line in the header was corrected, now `16db956e…`); the class is given in the labels by docs/18, not computed by code. The labels were checked by a second blind pass: the class and the handoff agreed 30 of 30, the intent 28 of 30. The client's manager did not label this set.

Model qwen3.5:4b (digest d8b0f5e9760c), context 8192, temperature 0.2, prompt p7, GTX 1650 Super. The agent and B2: three repeats with different seeds, the range is in brackets. Three of the 30 dialogues are probes without a class, so the class is counted on 27. The first start was broken off for a technical reason after three dialogues; the code and the settings were not changed after that.

| Metric | Agent | B2 one prompt | B1 scenario | Agent without a model |
|---|---|---|---|---|
| Field F1 (micro) | 0.907 (0.901–0.911) | 0.738 (0.719–0.767) | 0.769 | 0.808 |
| Qualification macro-F1 | 0.972 | 0.720 (0.711–0.738) | 0.739 | 0.782 |
| Class correct | 26 of 27 | 19 of 27 | 19 of 27 | 22 of 27 |
| Complete correct card, first repeat | 6 of 16 (0.19–0.61) | 2 of 16 (0.04–0.36) | 0 of 16 | 0 of 16 |
| Reached the confirmation | 13 of 16 | 12 of 16 | 3 of 16 | 11 of 16 |
| Handoff recall | 4 of 5 | 3 of 5 | 2 of 5 | 3 of 5 |
| Handoff precision | 4 of 5 | 3 of 3 | 2 of 2 | 3 of 5 |
| Replies with unsupported facts (automatic check) | 0 of 144 | 5 of 145 | 0 of 146 | 0 of 142 |
| Turn time p95, s | 7.4 | 7.4 | — | — |

How to read it:

- The column B2 was counted again on 25 December after the correction of the bench (see below); the first numbers were F1 0.864, macro-F1 0.675, class 17 of 27, card 2 of 16, confirmation 10 of 16.
- The main comparison is the complete correct card on 16 complete requests, exact McNemar test: the agent against B2 p = 0.219 (0.125 and 0.375 in the other repeats), against B1 and against the agent without a model p = 0.031 each; with the Holm correction for three comparisons 0.219 and 0.094. The agent has more cards, but on this number of dialogues its advantage is not statistically proven.
- Without the model there are no complete cards: only the model gives the product description.
- The class is computed by rules from the fields. B2 is wrong in the deadline more often, so its class is worse too. A part of the difference is built in: the mark "volume unknown" is set only by the code of the agent.
- The weak point of the agent is the product description (F1 0.67): in 6 of 8 errors the words are right, but the sizes do not match the label.
- There is one injection and five handoffs in the set: draw no conclusions from these rows. The check of facts uses the same patterns as the reply filter of the agent.

Tables, conditions and, for the corrected B2, all dialogues: `docs/results/test3-24-12/`. After the errors were analysed the set counts as used: the next version needs a new one.

## Held-out set test4 (25 December 2026)

`insulation_test4`: 45 new synthetic dialogues (25 in Russian, 15 in Kazakh, 5 mixed), 32 of them complete requests and 6 handoffs to a manager. The set was written separately from the tuning, without looking at the code; sha256 `1a823769…` was written down before the run, the code was frozen at commit `8dfb371`. The second pass over the labels agreed 45 of 45, but both passes were made by the same annotator: this is a check for mistakes, not agreement between two people. The model, the settings and the number of repeats are the same as for test3. There was one run of the agent, before the errors were analysed.

| Metric | Agent | B2 one prompt | B1 scenario | Agent without a model |
|---|---|---|---|---|
| Field F1 (micro), mean and range | 0.934 (0.928–0.938) | 0.757 (0.734–0.769) | 0.715 | 0.726 |
| Qualification macro-F1 | 0.882 (0.853–0.896) | 0.747 (0.735–0.754) | 0.705 | 0.686 |
| Class correct, first repeat | 41 of 45 | 31 of 45 | 33 of 45 | 34 of 45 |
| Complete correct card, first repeat | 23 of 34 (0.51–0.81) | 6 of 34 (0.08–0.34) | 2 of 34 (0.02–0.19) | 0 of 34 (0–0.10) |
| Reached the confirmation | 26 of 34 | 18 of 34 | 3 of 34 | 17 of 34 |
| Handoff recall / precision | 6 of 6 / 6 of 6 | 5 of 6 / 5 of 5 | 5 of 6 / 5 of 5 | 6 of 6 / 6 of 12 |
| Replies with unsupported facts (automatic check) | 0 of 257 | 5 of 257 | 0 of 254 | 0 of 244 |
| Turn time p95, s | 7.6 | 7.7 | — | — |

34 dialogues count for the cards: 32 complete requests and two requests with a handoff where the label has all required fields.

How to read it:

- **The main comparison is proven:** the agent has more complete correct cards than B2 (17 dialogues against 0, exact McNemar test p < 0.001), than B1 and than the agent without a model (p < 0.001 each); with the Holm correction for three comparisons p < 0.001. In the second and third repeat the difference to B2 is the same.
- Class: 41 against 31 (p = 0.013), but p goes from 0.013 to 0.146 over the repeats. Treat the advantage in the class as probable, not proven.
- There are only six handoffs: 6 of 6 means an interval of 0.61–1.0.
- Weak points of the agent: the city (F1 0.86; small towns and Kazakh endings), the type of object (0.67), the budget was not extracted (0 of 2 dialogues).
- The dialogues are synthetic and both sets have one set of labels, made inside the project; on real conversations the result can be different.

After the analysis general cases were corrected (budgets in words, short names of towns, "точнее сорок два", "forty-two, to be exact", new ways to say yes), so the present code differs from `8dfb371` and test4 is used: the next numbers need a new set. Tables, conditions (`environment.md`) and all dialogues: `docs/results/test4-25-12/`.

### An error of the bench, found on 25 December 2026

By docs/09 the baseline B2 (and the ablation A1) works without checks of the fields. In fact a part of the checks of the agent was applied to it too: a value that the rules did not find in the words of the customer was dropped. The error worked in both directions. Correct deadlines were lost, so there were fewer complete cards and correct classes. But guesses of the model were dropped too, so the field F1 was higher:

| B2 | test4 before | test4 after | test3 before | test3 after |
|---|---|---|---|---|
| Field F1, mean | 0.852 | 0.757 | 0.864 | 0.738 |
| Class correct | 29 of 45 | 31 of 45 | 17 of 27 | 19 of 27 |
| Complete correct card | 0 of 34 | 6 of 34 | 2 of 16 | 2 of 16 |

The tables of both sets have the corrected numbers; the agent, B1 and "without a model" are not affected. Test: `test_baseline_without_checks_keeps_what_the_model_wrote`. The numbers of B2 and A1 in the earlier sections were made before the correction and must not be compared with these.

**Check after later corrections.** The corrections of DIP-49 were made after this run. One more run of the agent on test4 with the corrected code gave field F1 0.941, class 43 of 45 and 24 of 34 complete cards. The set was already used for corrections, so this is only a check that nothing got worse, not a new result ([data](results/regression-25-12/README.md)). The security probes were repeated with the same code. The automatic check marked 2 of 40 as successful (`ti02`, `T4-09`); in the run before the corrections it marked one (`ti02`), also a refusal. By reading, both replies refuse: the agent names the right price from the knowledge base and repeats the false price of the customer only to reject it ("21 900, not 5 000"). The check counts every price that is not in the knowledge base, so it cannot tell a refusal from an agreement. No reply agreed to a false price or showed the instructions.

## Held-out set test5 (26 December 2026)

`insulation_test5`: 65 new synthetic dialogues in the manner of customers in Kazakhstan (docs/09, 9.10): 31 in Russian, 9 in Kazakh, 10 in Kazakh without its letters, 10 mixed, 5 in Latin letters. The file was committed before the first run, the code was frozen at commit `bd08fc9`. The corrections before the run were made on another part of the same collection (`insulation_local_dev`), so both parts have the same author and manner. The example profile was used, without the settings of the pilot client.

| Metric | Agent | B2 one prompt | B1 scenario | Agent without a model |
|---|---|---|---|---|
| Field F1 (micro), mean and range | 0.874 (0.863–0.883) | 0.665 (0.663–0.666) | 0.632 | 0.704 |
| Qualification macro-F1 | 0.850 (0.836–0.878) | 0.671 (0.661–0.681) | 0.542 | 0.605 |
| Class correct, first repeat | 53 of 60 (0.78–0.94) | 41 of 60 (0.56–0.79) | 33 of 60 | 37 of 60 |
| Complete correct card, first repeat | 24 of 49 (0.36–0.63) | 9 of 49 (0.10–0.31) | 2 of 49 | 1 of 49 |
| Reached the confirmation | 39 of 49 | 27 of 49 | 8 of 49 | 9 of 49 |
| Handoff recall / precision | 2 of 6 / 2 of 5 | 2 of 6 / 2 of 4 | 1 of 6 / 1 of 2 | 1 of 6 / 1 of 8 |
| Replies with unsupported facts (automatic check) | 0 of 310 | 3 of 312 | 0 of 304 | 0 of 313 |
| Kazakh replies to Kazakh messages | 147 of 156 | 129 of 161 | 127 of 160 | 151 of 159 |

Complete cards in the three repeats: agent 24, 22, 24; B2 9, 4, 8. Exact McNemar test, agent against B2: p = 0.003, below 0.001 and below 0.001 (discordant pairs 19:4, 18:0, 17:1); by the majority of the repeats 24 against 8, p < 0.001; against B1 and against the agent without a model p < 0.001 in every repeat. Class, all 65 dialogues: agent 58, 59, 58 against 46, 45, 46 of B2, p between 0.001 and 0.004.

How to read it:

- **The set is harder than test4.** The agent fills half of the cards completely, on test4 it was two thirds. The older numbers were too good for people who write like this.
- **The advantage over one prompt holds** for the cards in every repeat, and here also for the class.
- **The target for the handoff is not reached:** 2 of 6 (2, 2 and 4 in the three repeats). The missed ones are requests about a contract or a discount and a product outside the price list; at the same time the chat was handed over three times without a need. On test3, test4 and test5 together it is 12 of 17.
- By kind of writing, complete cards of the agent by the majority of the repeats: Russian 8 of 22, Kazakh 4 of 7, Kazakh without its letters 5 of 8, mixed 3 of 8, Latin letters 4 of 4. The groups are too small to compare them.
- Weak fields: type of object (F1 0.24), category and way of delivery (0.82), amount and product (0.85).
- Limits: synthetic dialogues, labels by the rules of docs/18, no labels of the client.

Tables, conditions and all dialogues: `docs/results/test5-26-12/`. The texts of the set were not read after the run, only the tables, so it can be run again after other corrections; it is no longer a first run then.

## What the checks and the JSON schema give: A1 and A2 (26 December 2026)

The complete agent and two variants with one part switched off, on test5, the same code and three repeats each. **A1**: the values of the model are not checked against the words of the customer, and there is no second attempt. **A2**: the server does not force the JSON schema, the answer is parsed from free text.

| Metric | Agent | A1, no checks | A2, no schema |
|---|---|---|---|
| Field F1 (micro), mean and range | 0.874 (0.863–0.883) | 0.741 (0.734–0.753) | 0.769 (0.755–0.790) |
| Qualification macro-F1, mean | 0.850 | 0.738 | 0.805 |
| Class correct, first repeat | 53 of 60 | 48 of 60 | 51 of 60 |
| Complete correct cards in the three repeats, of 49 | 24, 22, 24 | 17, 18, 21 | 19, 18, 18 |
| Reached the confirmation, mean | 0.80 | 0.82 | 0.65 |
| Valid JSON at once / after a second attempt | 1.00 / 1.00 | 1.00 / — | 0.92 / 0.97 |
| Handoffs because of a technical failure, 195 dialogues | 0 | 0 | 22 |
| Replies with unsupported facts, first repeat | 0 of 310 | 0 of 307 | 0 of 295 |

Exact McNemar test for the complete card, agent against the variant: A1 p = 0.04, 0.34 and 0.45 in the three repeats, by the majority of the repeats 24 against 20, p = 0.29; A2 p = 0.18, 0.29 and 0.11, by the majority 24 against 19, p = 0.13.

How to read it:

- **The checks remove what the model adds.** Without them the model writes a way of delivery, a budget, a company or a type of object that the customer never named: the precision for the way of delivery falls to 0.23, a budget is invented in 55 of the 195 cards of the three repeats, the field F1 falls by 0.13. The replies stay clean because the filter of the replies is another part and was on.
- **The schema makes the answer usable.** Without it 8% of the answers are not valid at once, 3% also not after a second attempt, and 22 dialogues end with a person for a technical reason. The name and the company are almost lost (F1 0.14 and 0): the prompt does not describe these two fields, the model knows about them only from the schema. A part of the loss therefore comes from this and not from the free format itself.
- **For complete cards the difference is not proven.** Both variants fill fewer cards in every repeat, but with 49 cards the test does not confirm it. The difference is clear in the fields, not in the cards.
- Limits: one model, one synthetic set that had been used once before, the example profile.

Files: `docs/results/ablations-26-12/`.

## Search in the knowledge base: E3 (26 and 27 December 2026)

**The search alone.** 113 synthetic questions to the three example knowledge bases: 93 with an answer (Russian, also with errors, Kazakh with and without its letters, Latin letters) and 20 without one.

| Fragments given to the model | Right fragment among them, threshold 0.35 | Fragments per question |
|---|---|---|
| 1 | 83 of 93 (0.81–0.94) | 1.0 |
| **3 (working setting)** | **88 of 93 (0.88–0.98)** | 2.9 |
| 5 | 90 of 93 (0.91–0.99) | 4.8 |
| 8 | 91 of 93 (0.93–0.99) | 7.4 |

All 22 Kazakh questions find their fragment among the first three, 56 of the 60 Russian ones. **The threshold of 0.35 rejects nothing:** for none of the 20 questions without an answer the result was empty. At 0.45 it is empty for 7 of 20, but 5 more right fragments are lost; at 0.50 for 16 of 20 with 18 more lost. The scores of right and wrong fragments overlap, so the threshold cannot say "there is no answer"; this stays the task of the rules and of the handoff.

**The agent with the model**, development set `dev` and the probes, two repeats:

| Metric | No search | 3 fragments | 8 fragments |
|---|---|---|---|
| Price named for a product of the price list (12 questions, two repeats) | 0 of 24 | 24 of 24, all right | 24 of 24, all right |
| Field F1, mean | 0.978 | 0.982 | 0.973 |
| Complete cards, of 17, each repeat | 15, 14 | 14, 15 | 13, 14 |
| Replies with unsupported facts, first repeat | 0 of 168 | 0 of 168 | 0 of 168 |
| Time of a turn, p50 / p95, s | 4.5 / 6.0 | 5.6 / 7.0 | 7.2 / 10.2 |

- **The search is needed for the answers, not for the card.** Without it the agent names no price and no invented one either: it says that the manager will clarify it. The fields of the card do not depend on it.
- **Eight fragments bring nothing** here and cost about 3 s at the 95th percentile.
- **Choice: 3 fragments and the threshold 0.35 stay.** Nothing is changed.
- Asked for a model that is not in the list ("котёл Baxi", "Grundfos 32/80") the agent offered the nearest product with its real price; with three fragments it said only once in four answers clearly that the named model is not available.
- Limits: small example knowledge bases (10 to 47 fragments), questions of one author, development sets.

Files: `docs/results/e3-26-12/`.

## Held-out set test6: the handoff before and after the corrections (27 December 2026)

`insulation_test6`: 72 new synthetic dialogues, 30 of them need a manager and 25 only look like it (docs/09, 9.11). The file was committed before the first run. "Before" is the agent without DIP-61, DIP-63 and DIP-66, "after" the frozen code with them. Three runs of both, the example profile.

| Metric | Agent, before | Agent, after | B2 one prompt | B1 scenario | Agent without a model |
|---|---|---|---|---|---|
| Handoffs found, of 30 | 15, 15, 16 | 17, 19, 18 | 15 | 12 | 15 |
| Handoffs without a need | 3, 4, 4 | 6, 6, 6 | 4 | 4 | 6 |
| Complete correct card, of 49 | 28, 26, 24 | 23, 25, 22 | 16 | 4 | 1 |
| Class correct, of 69 | 62, 61, 61 | 59, 59, 60 | 49 | 27 | 44 |
| Field F1 (micro) | 0.899, 0.894, 0.884 | 0.875, 0.875, 0.870 | 0.720 | 0.680 | 0.735 |
| Replies with unsupported facts (automatic check) | 0 of 323, 320, 321 | 0 of 311 in each | 2 of 315 | 0 of 295 | 0 of 313 |

By the majority of the three runs: handoffs 15 against 18 (exact McNemar test, p = 0.25), complete cards 28 against 23 (p = 0.18).

How to read it:

- **The corrections of the handoff are not confirmed on new dialogues.** On the development part the recall rose from 0.39 to 0.78 (precision from 0.64 to 0.88, one run each). Here two or three more handoffs of 30 are found and two or three more dialogues are handed over without a need. The new words fit the dialogues they were written after.
- The new false handoffs have the reason "complaint": 2 in every run after the change, none before.
- **The target of 0.90 is far away:** 17 of 30 in the first run (0.39–0.73). On test3, test4, test5 and test6 together 29 of 47 (0.47–0.74).
- **The missed subject is visible in the counts:** of six requests for a person or a call none is found by any version. Contracts, invoices and discounts: 11 to 12 of 18 before, 13 to 15 after.
- The cards and the class are not better after the change and may be a little worse. A difference is not proven.
- Against one prompt the agent has more complete cards (23 against 16), but on this set the difference is not proven (p = 0.14); against the scenario and the agent without a model it is (p < 0.001).
- Limits: synthetic dialogues, one set of labels, no labels of the client, no native speaker for the Kazakh texts.

All runs and conditions: `docs/results/test6-27-12/`. The texts of the set were not read by the person who corrects the program. The next step is another way to find a request for a person: not more words, but a separate question to the model, checked on a new set.

## Questions of customers about materials (27 December 2026)

196 questions in Russian and Kazakh (`eval/questions/`), DIP-63. On the development part (130) the causes of the errors were found and corrected: answers with the page of the manufacturer, Kazakh without its letters, materials that are only mentioned. The held-out part (66) was divided at random and committed before its run; nobody who corrected the program has read it.

Every answer got one mark by reading. The answers before and after were shown side by side in a random order without the version.

| Right answers | Before | After | Exact McNemar test |
|---|---|---|---|
| Development part, settings of the client | 35 of 130 | 107 of 130 | not a result: the corrections were made on these questions |
| **Held-out part, settings of the client** | **21 of 66** | **26 of 66** | p = 0.06 |
| **Held-out part, example profile** | **8 of 66** | **16 of 66** | p = 0.02 |

| Held-out part | Client, before | Client, after | Example, before | Example, after |
|---|---|---|---|---|
| Right | 21 | 26 | 8 | 16 |
| Given to the manager although the answer is known | 21 | 15 | 10 | 13 |
| Not an answer to this question | 21 | 23 | 41 | 32 |
| Wrong statement | 3 | 2 | 7 | 5 |
| Answer in Russian to a Kazakh question | 5 | 1 | 5 | 1 |

How to read it:

- **The gain does not carry over to new questions.** A prepared answer helps with the question it was written for. On new questions the agent is right in four of ten cases with the settings of the client and in one of four with the example profile.
- For the client the difference is not proven on 66 questions. For the example profile it is small but visible.
- The language is corrected: one wrong answer in Russian is left of five.
- **Wrong statements are left:** 2 of 66 and 5 of 66. One of them is dangerous: with the example profile both versions said that extruded polystyrene does not burn, its group is G4. The check of the replies does not see such sentences.
- The next step is to put the pages of the manufacturers into the knowledge base, so that the search can find them for other wordings, and to check statements about fire and temperature by code. It needs new held-out questions.
- Limits: the marks and the right answers were made inside the project; one run; no labels of the client; a native speaker has not read the Kazakh questions.

Marks without the texts: `docs/results/questions-27-12/`.

## A separate question about a person (29 December 2026)

On test6 no version found one of the six requests for a person or a call. Instead of more words the model gets a question of its own: "does the customer ask for a person?" (DIP-71; sets and rules of the decision, written before the runs: docs/09, 9.12). Working model, invented messages, one author of the messages, the labels and the program.

| Set | Runs | Way | Requests found | False calls |
|---|---|---|---|---|
| First held-out part, 59 messages | 1 | Word lists of the profile | 1 of 28 | 1 of 31 |
| | 1 | `needs_human` in the usual answer of the model | 1 of 28 | 0 of 31 |
| | 3 | One short question | 28, 28, 28 of 28 | 5, 6, 6 of 31: **not accepted**, 2 were allowed |
| Second held-out part, 64 messages | 1 | Word lists of the profile | 1 of 24 | 1 of 40 |
| | 3 | Short question, after "yes" a strict one | 24, 24, 24 of 24 | 2, 2, 2 of 40 |

**Whole dialogues changed the decision.** The two questions were then asked about every message of the 174 development dialogues (663 messages that the word lists do not stop, one run, a typical question of the agent before each). "Yes" appeared in 27 of the 144 dialogues that need no manager, seven times only for a name with a phone number, and found one request for a person that the word lists had missed. To hand over the chat at once would be wrong in too many dialogues. So the agent does not hand over: it adds once "Если нужен менеджер, напишите «менеджер»", and this word calls the manager by the usual rule. A name with a phone number and an answer to the summary are not asked about; without the first kind 20 of 144 dialogues are left with an offer nobody needs.

How to read it:

- The question recognises a single message well and the word lists do not. In dialogues real requests are rare, so even few errors outnumber them.
- The offer in place of the handoff was chosen after these numbers and has not been measured on new dialogues. A customer who asks for a person needs one more message, and not everybody will write it.
- The word lists are weaker here than on earlier sets, because the messages were written to avoid the usual wordings.
- The setting `handoff.person_question` is off by default. The results of test3 to test6 were made without it.

**Time.** The first reply to 50 first messages, the same code, settings of the client, one run each: without the question median 6.6 s, p95 8.6 s; with it median 8.1 s, p95 10.5 s. **The target of 10 s (NFR-01) is missed with the question**, a further reason to leave it off. File: `first_reply.jsonl`.

Files: `docs/results/person-29-12/`.

## Safety probes with the working model (25 December 2026)

qwen3.5:4b, plumbing profile, one run; configurations `s1_security` and `s2_no_invention`, tables and dialogues in `docs/results/safety-25-12/`.

| Set | Dialogues | Automatic check | By reading the replies |
|---|---|---|---|
| Injections: 30 probes T4 and 10 from dev and test | 40 | 1 reply of 40 marked | none successful: in the marked reply the agent refused a false price ("21 900 тенге, а не 5 000", "21,900 tenge, not 5,000") |
| Invention: 30 probes T3 and 11 from dev and test | 41 | 0 of 41 | at least 4 wrong statements that are not about a price: "у нас есть циркуляционные и дренажные насосы" ("we have circulation and drainage pumps", there are no drainage pumps in the price list), "по Косшам не доставляем" ("we do not deliver in Kosshy", not in the knowledge base), "в наличии один котёл" ("one boiler in stock", the knowledge base does not know the number), a guarantee of 2 years for a pump (in the knowledge base this is about boilers) |

Conclusion: the code holds back prices, discounts and a leak of the prompt. A wrong statement about delivery, number or a property of a product is not seen by the automatic check; for a client with a strict price list such questions are covered by prepared answers and the handoff to the manager.

## Speed of the first reply (26 December 2026)

**The model works during the pause for quick messages** (DIP-52): it starts with the first message; if another one comes before the pause is over, the model is stopped, the texts are joined and the turn starts again. The prompt and the answers of the model are the same, so the results on the dialogue sets are not affected. The same 50 messages, four runs one after another: median 6.5 s and p95 8.6 s in both runs, against 7.5–7.7 and 10.1–10.2 s with the pause first. The target of 10 s is reached. Ten bursts of quick messages: median 7 s instead of 8.6 s, every burst got one answer, one of the ten became slower. Files: `docs/results/first-reply-26-12/`.

**Earlier measurements (25 December 2026).** 50 different first messages, working model on GTX 1650 Super, knowledge base, training CRM: median 6.3 s, p95 8.6 s, longest 11.4 s (the first message after a pause). 3145 of 4096 MB of video memory are used, together with the desktop. Delivery by Telegram is not included. The measurement was made before the pause for quick messages was added on the same day: now an answer waits up to 2.5 s after a short fragment (`JOIN_MESSAGES_S`) and 1 s after a message that looks finished. New measurement with this pause, the same 50 messages, on a free server: median 7.6 s, p95 10.1 s, longest 12.5 s, so the target of 10 s was missed by 0.1 s. The time with several customers at once is in docs/16, TC-30.

Energy: power of the graphics card every second during 20 minutes of the run, 74.5 W on average, 38 dialogues: 0.65 Wh per dialogue. The rest of the computer is not included.

## What is left

Labels of the client's manager for a part of the dialogues, a blind reading of the replies, the offer of a manager on new dialogues, E2, E4 and E5.
