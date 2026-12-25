# 29. Text about personal data (draft)

**Draft for approval by the client and a lawyer. It is not in use: the pilot works only with test data.** The text follows article 8 of the Law of the Republic of Kazakhstan No. 94-V (who, what for, which data, how long, to whom). Fields in angle brackets are filled in by the client.

## 29.1 Short line for the first message

| Language | Text |
|---|---|
| Russian | Вам отвечает виртуальный помощник <компания>. Продолжая переписку, вы соглашаетесь на обработку имени, телефона и данных заявки для подготовки предложения. Подробнее: <ссылка>. Удалить данные: напишите «удалите мои данные». |
| Kazakh | Сізге <компания> виртуалды көмекшісі жауап береді. Хат алмасуды жалғастыра отырып, ұсыныс дайындау үшін атыңызды, телефоныңызды және өтінім деректерін өңдеуге келісім бересіз. Толығырақ: <сілтеме>. Деректерді жою үшін «деректерімді жойыңыз» деп жазыңыз. |

## 29.2 Full text (Russian)

1. **Кто обрабатывает данные:** <наименование, БИН, адрес, телефон>.
2. **Зачем:** ответить на обращение, подготовить коммерческое предложение и связаться с вами.
3. **Какие данные:** имя, номер телефона, имя в мессенджере, компания, город, что и в каком объёме нужно, срок, текст переписки и присланные файлы.
4. **Как:** первые вопросы задаёт программа (виртуальный помощник), решение о продаже и цене принимает менеджер. Программа определяет только очерёдность звонка.
5. **Кому передаются:** Bitrix24 (учёт заявок; место хранения: <страна по письменному ответу Bitrix24>) и мессенджер, в котором вы пишете (Telegram, WhatsApp; серверы за пределами Казахстана). Другим лицам данные не передаются.
6. **Сколько хранятся:** переписка — 90 дней, данные заявки — один год после последнего сообщения; в Bitrix24 — <срок клиента>.
7. **Ваши права:** узнать, какие данные есть, исправить их, отозвать согласие и потребовать удаления: напишите в этот чат или <адрес>.
8. **Как даётся согласие:** вы продолжаете переписку после первого сообщения. Дата и текст первого сообщения сохраняются.

## 29.3 What must be decided before use

- Whether continued writing is enough as consent, or a clear answer ("Согласен") is needed: question for the lawyer.
- The full text in Kazakh, translated by a person who knows legal language.
- The customer can delete his data himself with the command `/delete` in Telegram. A message in free words ("удалите мои данные") is passed to the manager, who uses `/delete`; not every wording is recognised (docs/27, FR-17).
- The term for the data in Bitrix24 and the country where they are stored: the client and a written answer of Bitrix24.
- Written permission of the client and of the customers before real dialogues are used in the evaluation (set T1). It does not exist now: the two representatives of the client gave different answers (docs/19, section 19.5).
