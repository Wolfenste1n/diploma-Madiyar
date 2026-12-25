# 4. Existing system comparison

## 4.1 Systems and criteria

Four existing approaches were compared with this project. The set covers an all-in-one CRM platform, a CRM marketplace app, an independent AI-agent service and a do-it-yourself pipeline, which are the options a small business realistically has.

- **HighLevel Conversation AI:** a bot built into a CRM and marketing platform.
- **Bitrix24 with an AI app from the marketplace:** messaging channels of Bitrix24 plus a third-party AI app. Two listings were read: Consultant GPT (informUnity) and WhatsApp Connector AI (XMTech24).
- **MoonAI:** an AI-agent service from Kazakhstan that connects to Bitrix24, amoCRM and other systems.
- **n8n with an LLM:** a do-it-yourself pipeline (the approach the author used before). Make is a similar tool; its pages were not read for this table.

The first comparison was made in October 2026. The pages were opened again on 25 December 2026, and the table shows only what they state. The letters in brackets point to the list of pages in section 4.2.

<!-- widths: 13,18,18,18,16,17 -->
| Criterion | HighLevel Conversation AI | Bitrix24 + AI app | MoonAI | n8n + LLM | This project |
|---|---|---|---|---|---|
| Channels | SMS, email, Facebook, Instagram, WhatsApp, live chat [a] | Telegram, WhatsApp, site chat through Open Channels [e]; WhatsApp [f] | WhatsApp, Telegram, Instagram, site chat [g] | Telegram and others through nodes [l] | Telegram; the WhatsApp adapter is written, not yet used with a real number |
| CRM integration | Native (same platform) | Fills fields of leads, deals, contacts and companies [e], [f] | Creates the contact and the deal, moves the stage, sets tasks [g] | Bitrix24 through HTTP requests, built by hand [m] | Bitrix24 adapter and a mock CRM |
| Structured fields, validation | Collects name, email, phone, address and own questions [a]; validation not stated | Fields are filled; validation not stated | Budget, city, amount, date in the deal [g]; validation not stated | A JSON Schema can be set for the model's output [k]; checks against the customer's words are built by hand | Typed schema; each value is also checked against the text of the customer |
| Human handoff | Ready scenarios: a person is asked for, no information, two failed attempts; the bot pauses, a task is created [b] | To an employee or a department by keywords [e]; to an agent when help is needed [f] | An operator can join at any time [g]; the agent hands over to a person [i] | Built by hand | Explicit triggers in code; silence after the handoff; manager commands |
| Quality measurement | Prompt Optimizer runs generated scenarios with a pass or fail by an AI judge [c]; no results published on the pages read | Not found | "98.8% accuracy of answers" [h], [i]; the method and the data were not found on the pages read | Evaluation on the user's own data set is a function of the product [j]; no ready set for leads | Field F1, class, handoff, unsupported facts and complete cards against baselines; sets and code are in the repository |
| Control of data and prompts | Closed platform, own prompts | Closed app, own prompt and files | Closed service; hosted models of several vendors [h] | Can be hosted on an own server [n]; the model is chosen by the user | Own server, local open-weight model |
| Pricing model | Plans of $50 and $97 per month per sub-account with Conversation AI included, or pay per use [d] | Units per message, about 1.5 units, 5 000 units for 50 EUR [e]; from $49 per month with AI [f] | From $39 per month for one agent, from $1 000 for the full system [h] | Free Community edition on an own server [n], plus the cost of the model | Own server and electricity; no fee per message to a model vendor |
| Languages | A language is configured for the agent [c]; the list was not found | Not stated in the listings | Kazakh, Russian, Uzbek, English [h] | Depends on the model | Russian first, Kazakh supported with lower accuracy (docs/15) |
| Kind of evidence | Official help centre | Listings written by the vendors | Vendor's site and listing | Official documentation, author's experience | Measured on synthetic dialogues (`agent/docs/EVALUATION.md`) |

## 4.2 Evidence and its limits

All pages were opened on 25 December 2026.

| | Page | Dated on the page |
|---|---|---|
| a | HighLevel, [How to Create and Set Up a Conversation AI Bot](https://help.gohighlevel.com/support/solutions/articles/155000004401-how-to-set-up-a-conversation-ai-bot) | 11 November 2026 |
| b | HighLevel, [Human Handover Action in Conversation AI](https://help.gohighlevel.com/support/solutions/articles/155000005615-conversation-ai-human-handover-action) | 2 June 2026 |
| c | HighLevel, [Test and Optimize Conversations AI with Prompt Optimizer](https://help.gohighlevel.com/support/solutions/articles/155000008435-test-optimize-conversations-ai-agents-with-prompt-optimizer) | 12 August 2026 |
| d | HighLevel, [AI Products Pricing](https://help.gohighlevel.com/support/solutions/articles/155000006652-ai-product-pricing-update) | 10 December 2026 |
| e | Bitrix24 Market, [Consultant GPT](https://www.bitrix24.com/apps/app/informunity.gpt_app_eu/), informUnity | Version 3, 25 September 2026 |
| f | Bitrix24 Market, [WhatsApp Connector AI](https://www.bitrix24.com/apps/app/xmtech_2.whatsapp_connector/), XMTech24 | Version 2, 13 July 2026 |
| g | Bitrix24 Market, [MoonAI: AI agents for sales](https://www.bitrix24.ru/apps/app/moonai.ai_agents_ru/) (in Russian) | Version 2, 30 November 2026 |
| h | MoonAI, [main page with prices](https://moonai.kz/ru) (in Russian) | not dated |
| i | MoonAI, [AI agents](https://moonai.kz/ru/products/agents) (in Russian) | not dated |
| j | n8n Docs, [Evaluations: understand why to test](https://docs.n8n.io/build/integrate-ai/test-and-improve-ai-workflows/understand-why-to-test) | not dated |
| k | n8n Docs, [Structured Output Parser](https://docs.n8n.io/integrations/builtin/cluster-nodes/sub-nodes/n8n-nodes-langchain.outputparserstructured/) | not dated |
| l | n8n Docs, [Telegram node](https://docs.n8n.io/integrations/builtin/app-nodes/n8n-nodes-base.telegram/) | not dated |
| m | n8n, [Bitrix24 integration](https://n8n.io/integrations/bitrix24/) | not dated |
| n | n8n Docs, [Host n8n](https://docs.n8n.io/deploy/host-n8n) | not dated |

Limits:

- The cells about HighLevel, Bitrix24 apps and MoonAI repeat what the vendor writes. None of these products was installed or tested here.
- "Not found" and "not stated" mean that the pages listed above do not say it. They do not prove that the function is absent.
- Prices and functions change; the table is correct for the date above.

## 4.3 Findings: why a new solution is needed

1. The function itself (qualify a lead, write it to a CRM and call a person) is already sold, also in Kazakhstan and in Kazakh. The need is real, and this project does not claim to be the first.
2. Some products now help the owner to test his bot (HighLevel, n8n). On the pages read, no vendor publishes a measured quality of lead qualification together with the method and the data. MoonAI names a percentage without them. A buyer has to trust the claim or build a test himself.
3. The ready products work in the vendor's cloud, and the models are hosted by other companies where this is stated. A self-hosted pipeline (n8n) gives control over the data, but the rules, the check of the fields, the order of the dialogue and the test sets have to be built.
4. This project covers that part: rules in code, checks of the extracted fields and of the reply, prices only from the client's price list, a local model, and an evaluation against baselines that can be repeated from this repository. Its weak sides next to the products above are one CRM, one working channel, no real customers yet and a longer reply time on a small graphics card.
