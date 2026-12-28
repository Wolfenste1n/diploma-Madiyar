# Answers to questions of customers, 27 December 2026 (DIP-63)

One run for every version, `qwen3.5:4b`, one message per dialogue, training CRM.

| Questions | Before | After |
|---|---|---|
| Development part, settings of the client | code of DIP-61, settings without the new answers | commit `e75c416` with the settings of that hour; more corrections were made after reading |
| Held-out part, settings of the client | the same | frozen code of DIP-65 (`a6888e5`) |
| Held-out part, example profile | DIP-55 (`fa68aca`) | the same frozen code |

The two answers to a question were shown in a random order without the version; the key was joined to the marks afterwards. The marks were made inside the project, not by the client.

| Mark | Meaning |
|---|---|
| `ok` | right answer, right question back, or the question is rightly given to the manager |
| `manager_needlessly` | the answer is known, the manager gets the question |
| `off` | not an answer to this question |
| `wrong` | a wrong statement about a material, a price, stock or a term |

| File | Questions |
|---|---|
| `dev_client_settings.csv` | 130 of the development part, settings of the pilot client; corrections were made on them |
| `held_out_client_settings.csv` | 66 held-out, settings of the pilot client |
| `held_out_example_profile.csv` | 66 held-out, example profile of the repository |

The texts of the answers with the settings of the client are not published: they contain his price list.
