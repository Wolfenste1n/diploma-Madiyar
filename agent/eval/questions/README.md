# Questions of customers

196 questions about insulation and waterproofing: 96 in Russian, 45 in Kazakh, 34 in Kazakh without its letters, 21 mixed. The subjects were collected on 27 December 2026 on open pages: questions and answers of manufacturers, forums and shops. The words are written for the project, no text of a real person was copied.

| File | Questions | Use |
|---|---|---|
| `questions_dev.yaml` | 130 | read, errors corrected |
| `questions_held_out.yaml` | 66 | one run after the corrections; divided at random and committed before this run |

`expect` says what is right: `answer`, `clarify` (one question first) or `manager`. A property of a material is taken only from the page of its manufacturer (`source`). Prices, stock, delivery and terms come only from the price list and from the company; without them the question goes to the manager.

The right answers were written in the project, not by the client. A native speaker has not read the Kazakh questions.
