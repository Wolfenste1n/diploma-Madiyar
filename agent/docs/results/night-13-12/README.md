# Прогоны 12–13.12.2026 (профиль technical_insulation)

Время в файлах — UTC. Модель qwen2.5:3b, если не указано другое.

| Файл | Что это |
|---|---|
| `eval_results_rukus_agent_test.md` | агент до доработки, test (24 диалога, без казахского) — исходная точка |
| `eval_results_rukus_agent.md` | агент после первых правок, dev (50 диалогов) |
| `eval_results_rukus_agent_gemma3.md` | то же на gemma3:4b (num_gpu 99), dev |
| `eval_results_v4_rukus_agent.md` | агент после доработки, dev (50 диалогов) |
| `eval_results_v4_rukus_agent_test.md` | агент после доработки, test (30 диалогов, из них 6 на казахском) — итог |
| `eval_results_v4_rukus_b1_test.md` | B1, бот по сценарию, test |
| `eval_results_v4_rukus_b2_test.md` | B2, один промпт, test |

Цифры на dev завышены: по ошибкам на dev правились профиль и движок. Сравнивать системы — по test.
Файлы `docs/results/rukus_*.md` — первый прогон 12.12 на insulation_dev (24 диалога).
