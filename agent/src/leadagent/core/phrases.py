"""Words and patterns the dialogue rules look for, and small helpers for them. Nothing here depends on the state of a dialogue."""

from __future__ import annotations

import re

from leadagent.core import textutil
from leadagent.core.spelling import kazakh_tolerant

# Fields whose value must be supported by the customer's words (rules.grounded).
GROUNDED_FIELDS = {"urgency", "project_type", "fulfilment", "city", "quantity", "budget"}
_GREETINGS = {"салем", "сәлем", "салам", "привет", "здравствуйте", "здрасте", "добрый день", "добрый вечер",
              "доброе утро", "сәлеметсіз бе", "сәлеметсіз", "ассалаумағалейкум", "қайырлы күн", "қайырлы таң",
              "қайырлы кеш", "hello", "hi"}
_RU_IN_KK = ("коммерческ", "предложени", "толщ", "уточн", "пожалуйста", "необходим", "поставк", "заявк")
# Words a small model mixes into Kazakh from Kyrgyz or Russian ("болсо", "бул", "менен").
_NOT_KK = {"болсо", "бул", "менен", "кылып", "жана", "эмес", "үчүн", "керек болсо", "принял", "записал"}


def _first_word_of_sentence(name: str, customer_texts: list[str]) -> bool:
    """True if a one-word "name" is only the first word of a longer message ("Шатырға мембрана керек, 250 м2").
    A name given alone or set off by a comma ("Ақерке, пеноплекс керек") stays."""
    if len(name.split()) != 1:
        return False
    for text in customer_texts:
        words = text.split()
        if len(words) >= 4 and words[0].strip(".!").lower() == name.lower():
            return True
    return False


def _kazakh_text_ok(text: str) -> bool:
    """Rough check of a Kazakh reply from a small model: no overlong words, no suffix loops
    ("өлшеміңіздіңіздіңізге"), not too many Russian phrases, no sentence said twice."""
    words = re.findall(r"[а-яёәғқңөұүһі]+", text.lower())
    if not words:
        return True
    if any(len(w) > 20 for w in words):
        return False
    if any(re.search(r"(\w{3,})\1{2,}", w) or re.search(r"(іңіз|ңіз|дің|ның)\w*\1\w*\1", w) for w in words):
        return False
    if sum(1 for w in words if w.startswith(_RU_IN_KK)) > 1:
        return False
    if any(w in _NOT_KK for w in words):
        return False
    sentences = [s.strip().lower() for s in re.split(r"[.!?]+", text) if len(s.strip()) > 15]
    return len(sentences) == len(set(sentences))
# Words that are never a person's name ("Ты бот" was taken as a name).
# "Нужен", "керек": the request itself, not a part of what is needed.
_NEED_WORDS_RE = re.compile(r"(?<![\w-])(?:нужен|нужна|нужно|нужны|надо|керек|қажет)(?![\w-])", re.IGNORECASE)
# "Кеңсеңіз" (your office), "Шатырға" (for the roof), "ТОО Энергосервис": words of the message, not a name.
_NOT_A_NAME_RE = re.compile(r"(?i)(ңіз|ңыз|ғыз|ныз|ніз)\b|\b(тоо|ип|жшс|ао|ооо|llp)\b")
_NOT_NAMES = {"аға", "ага", "ағай", "агай", "апа", "апай", "әпке", "апке", "бауырым", "бауырлар", "көке", "коке", "іні", "қарындас", "құрбым", "салем", "salem", "salam", "hello", "айналайын", "жаным", "сынок", "дочка", "девушка", "ты", "вы", "бот", "я", "да", "нет", "ок", "это", "менеджер", "клиент", "здесь", "тут", "иә", "жоқ", "сен", "сіз"}
# Words that say nothing about the product in "what is needed".
_DETAIL_FILLER = {"нужен", "нужна", "нужно", "нужны", "керек", "для", "под", "или", "это", "тенге", "тг", "цена", "стоимость",
                  "метр", "метров", "метра", "штук", "шт", "дана", "толщина", "толщиной", "диаметр", "размер", "мм"}
_COMPANY_MARK_RE = re.compile(r"\b(тоо|ип|ооо|ао|llp|жшс|компани\w*|фирм\w*|организаци\w*)\b|«", re.IGNORECASE)
_NEXT_WEEK_RE = re.compile(r"(?i)(?<!\w)след\w{0,8}\.?\s+недел|(?<!\w)сле\w{2,5}ющ\w*\s+недел|через\s+(?:неделю|недельку|\d+\s+недел|две\s+недели|пару\s+недель)|келес[іi]\s+апта")
# "Через три дня", "через пару дней", "үш күннен кейін": within a week.
_SOON_RE = re.compile(r"(?i)через\s+(?:(?:[1-7]|один|два|три|четыре|пять|шесть|семь|пару|несколько)\s+)?(?:день|дня|дней)\b"
                      r"|(?:[1-7]|бір|екі|үш|төрт|бес|алты|жеті|бірнеше)\s+күн(?:нен|де|\s+ішінде)")
# Sizes in the customer's own words: "50 мм", "28 на 13", "диаметр 32", "қалыңдығы 19 мм".
_SIZE_RE = re.compile(r"(?i)(?:наружн\w*\s+)?(?:диаметр\w*|толщин\w*|қалыңдығ\w*)\s+(?:трубы\s+|изоляции\s+)?\d+(?:[.,]\d+)?(?:\s*(?:мм|mm))?"
                      r"|\d+(?:[.,]\d+)?\s*(?:на|[xх×*])\s*\d+(?:[.,]\d+)?(?:\s*(?:мм|mm))?"
                      r"|(?<!\w)[фø]\s?\d+(?:\s*/\s*\d+)?"
                      r"|\d+(?:[.,]\d+)?\s*(?:мм|mm|мкм|микрон\w*)(?!\w)"
                      r"|\d{2,4}\s*(?:г|гр|грамм\w*)(?:\s*/?\s*(?:м2|м²|кв\w*))?(?!\w)|\d{1,3}\s*(?:кг|л|литр\w*)(?!\w)")
_SIZE_WORD_RE = re.compile(r"(?i)размер|диаметр|толщин|өлшем|қалыңдығ")
_ASK_RE = re.compile(r"\b(уточните|укажите|подскажите|напишите|оставьте|сообщите|назовите)\b", re.IGNORECASE)
REMINDER_ANSWER_HOURS = 48
_ADVICE_RE = re.compile(r"(?i)посовет|подскаж|подбер|подобрать|что\s+лучше|как(?:ой|ую|ая)\s+(?:лучше|взять|выбрать)|не\s+разбира|на\s+ваше\s+усмотр"
                        r"|вс[её]\s+равно|кеңес|таңда")
_CHOICE_RE = re.compile(r"(?i)\b(?:давайте|беру|бер[её]м|возьм[уе]\w*|оформ\w+|заказыва\w+|алайын|аламын|аламыз)\b")
_FEMININE = {"приняла": "принял", "записала": "записал", "поняла": "понял", "рада": "рад", "уточнила": "уточнил", "передала": "передал",
             "готова": "готов", "проверила": "проверил", "посчитала": "посчитал", "добавила": "добавил", "увидела": "увидел"}


def _without_lead_in(text: str) -> str:
    said = re.sub(r"(?i)^(?:(?:понял\w*|понятно|ну|ладно|тогда|ок|хорошо|давайте|да|нужен|нужна|нужно|нужны|надо|мне|нам|беру|возьм\w+|запиши\w*|здравствуйте|добрый\s+день)"
                  r"[\s,!.:]+)+", "", " ".join(text.split()))
    return re.sub(r"\s+([,.;])", r"\1", said).strip(" ,.")[:140]


def _is_money(value: str) -> bool:
    """"15 января" and "30 штук" are not a budget; "до 200 тысяч", "150 000" are."""
    numbers = [float(n) for n in re.findall(r"\d+", textutil.join_thousands(value))]
    return bool(numbers) and (max(numbers) >= 1000 or bool(re.search(r"(?i)тыс|млн|миллион|мың|тг|тенге|теңге|₸|\dк\b", value)))
_OLD_ROOF_RE = re.compile(r"(?i)стар\w*|снять|снима\w*|лежит|лежал|потреск|протек|теч[её]т|поверх|вместо|аналог|взамен|ескі")


def _own_gender(text: str) -> str:
    """The assistant writes about itself in one gender: "Приняла" of the model becomes "Принял"."""
    def repl(m: re.Match[str]) -> str:
        word = _FEMININE[m.group(1).lower()]
        return word[:1].upper() + word[1:] if m.group(1)[0].isupper() else word
    return re.sub(r"(?i)(?:(?<=^)|(?<=[.!?]\s))(" + "|".join(_FEMININE) + r")(?=[\s,.!])", repl, text or "")


def _deadline_words(text: str, asked: bool) -> str:
    """What the customer said about the deadline: the whole short answer, or the words around the date."""
    clean = " ".join((text or "").split()).strip(" .!,?")
    if asked and len(clean.split()) <= 7 and not textutil.find_phone(clean):
        clean = re.sub(r"(?i)^(?:(?:а|ну|да|можно|если|нам|мне|нужно|надо|желательно|наверное|примерно|где-то)[\s,]+)+", "", clean)
        return re.sub(r"(?i)(?:[\s,]+(?:надо|нужно|нужен|нужна|наверное|желательно|керек|примерно|где-то))+$", "", clean)
    m = _DEADLINE_WORDS_RE.search(clean)
    return m.group(0).strip(" ,.") if m else ""
_DEADLINE_WORDS_RE = re.compile(
    r"(?i)(?:(?:не\s+позднее|до|к|ко|после|на|в|с)\s+)?(?:(?:начал\w*|середин\w*|конц\w*)\s+)?(?:\d{1,2}(?:-?(?:го|му|е))?\s+)?"
    r"(?:январ|феврал|март|апрел|ма[йяею](?!\w)|июн|июл|август|сентябр|октябр|ноябр|декабр|қаңтар|ақпан|наурыз|сәуір|мамыр|маусым|шілде|тамыз|қыркүйек|қазан(?!д)|қараша|желтоқсан)\w*"
    r"|(?:до|к|на)\s+\d{1,2}(?:[./]\d{1,2}(?:[./]\d{2,4})?|-?го|\s+числ\w*)"
    r"|(?:через|в\s+течение|за)\s+(?:\w+\s+)?(?:дн\w*|день|недел\w*|месяц\w*)|\d+\s+(?:күн|апта)\w*"
    r"|(?:на|до\s+конца|в\s+конце|в\s+начале)?\s*(?:этой|сле\w{0,3}[дю]\w{0,6}[йи]|той|след\.?)\s+недел\w*|(?:осы|келесі)\s+(?:апта|ай)\w*"
    r"|(?:к|до|в)\s+конц\w\s+(?:этой\s+)?(?:недели|месяца)|(?:на|к|до)\s+выходны\w*|(?:келесі\s+)?(?:дүйсенбі|сейсенбі|сәрсенбі|бейсенбі|жұма|сенбі|жексенбі)(?:ге|ға|де|да)?(?!\w)(?:\s+дейін)?"
    r"|(?:апта|ай)\s+(?:соң|аяғ)\w*(?:\s+дейін)?|(?:в|во|к|до|на)\s+(?:понедельник\w*|вторник\w*|сред[уеы]|четверг\w*|пятниц\w*|суббот\w*|воскресень\w*)"
    r"|(?:после)?завтра|сегодня|срочно|ертең|бүгін|шұғыл|(?:до|к|после)\s+(?:нового\s+года|нг|праздников)|весной|летом|осенью|зимой|не\s+срочно")
_BYE_RE = re.compile(r"(?i)\W*(?:(?:ясно|понятно|хорошо|ок|спасибо|всего)[\s,.!]+)*(?:до\s+(?:свидани\w|встречи|связи)|доброго|пока|сау\s+болыңыз)\W*")
_ACCEPTED_RE = re.compile(r"(?i)(?:заявк\w*|заказ)\s+(?:уже\s+)?(?:принят|оформлен|передан|отправлен)\w*|принял\w*\s+(?:вашу?\s+)?(?:заявку|заказ)|өтінім\w*\s+қабылданды")
_WHEN_CALL_RE = re.compile(r"(?i)(?:когда|сегодня|во\s+сколько|скоро|қашан|бүгін).{0,30}(?:ответ|позвон|свяж|перезвон|жауап|хабарлас|звон)")
_REFUSES_RE = re.compile(r"(?i)(?<!не )\b(?:отмен(?:ите|а|яй|яю|яйте|яем|ить)|передумал\w*|неактуальн\w*|не\s+актуальн\w*|бас\s+тарт\w*)\b"
                         r"|\b(?:уже|сами)\s+(?:\w+\s+)?(?:купил|взял)\w*|\b(?:уже|больше)\s+не\s+(?:надо|нужно|нужен|нужна|актуально)\b|\bуже\s+ничего\s+не\s+(?:надо|нужно)\b"
                         r"|\b(?:енді|ештеңе)\s+керек\s+емес")
_ONLY_ACK_RE = re.compile(r"(?i)(?:(?:принял\w*|записал\w*|понял\w*|понятно|хорошо|отлично|спасибо|здравствуйте|жақсы|жазып\s+алдым|түсіндім|рахмет|сәлем\w*)[\s,.!]*)+")
_NO_NAME_RE = re.compile(r"(?i)не\s+(?:скажу|хочу|буду|важно|обязательно)|\bзачем\b|без\s+имени|аноним|айтпаймын|керегі\s+не|қажеті\s+не")
_SAME_AGAIN_RE = re.compile(r"(?i)то\s+же\s+самое|(?:как|что)\s+(?:и\s+)?(?:в\s+)?прошл\w+|как\s+обычно|повтор\w*\s+(?:заказ|заявк)|(?:өткен|алдыңғы)\s*(?:жолғы|дегі|рет)\w*"
                            r"|сол\s+баяғы|бұрынғыдай")
SAME_AGAIN = {"ru": "В прошлой заявке здесь было: {what}. Записал то же самое.", "kk": "Осындағы алдыңғы өтінімде: {what}. Соны жазып алдым."}
SAME_UNKNOWN = {"ru": "Прошлую заявку в этом чате не вижу, поэтому запишу заново.", "kk": "Бұл чатта алдыңғы өтінімді көрмеймін, сондықтан қайта жазып аламын."}
MAX_ASKS = 5  # also when the customer keeps asking something himself or promises to answer
_CANCEL_RE = re.compile(r"(?i)\b(?:отмен\w+|передумал\w*|неактуальн\w*|не\s+актуальн\w*|ошиб\w+)\b|\bбас\s+тарт")
_CORRECTS_RE = re.compile(r"(?i)\s*(?:ой|нет|не|исправ\w*|измен\w*|поменя\w*|замен\w*|лучше|вместо|только|забыл\w*|жоқ)\b")
GAVE_UP = "уточнит менеджер"  # set by the agent after unanswered questions; "не знает, …" is what the customer said
_ORIGIN_RE = re.compile(r"(?i)\b(?:мы|я|сами|сам)\s+(?:\w+\s+)?(?:из|в)\b|\bнаходимся\b|\bнаш\w*\s+офис")
_ALSO_RE = re.compile(r"(?i)(?<!\w)(?:ещ[её]|плюс|также|заодно|тағы)(?!\w)")
_WILL_ANSWER_RE = re.compile(r"(?i)(?<!не )\b(?:скину|пришлю|уточню|посчитаю|посмотрю|гляну|узнаю|подождите|(?:минут|секунд)\w*|позже\s+напишу"
                             r"|қазір\s+\w+(?:мын|мін|ймын|ймін))\b|^\s*(?:сейчас|щас|қазір)\W*$")
# What the customer asks of the manager himself: how to reach him, when, in how many invoices. Kept word for word.
_NO_CALL_RE = re.compile(r"(?i)не\s+(?:надо\s+|нужно\s+)?(?:звон|названив|набира)\w*|(?:қоңырау\s+шал|звонда|телефон\s+шал)\w*ма[ңй]\w*")
_WISH_RE = re.compile(_NO_CALL_RE.pattern + r"""|(?:пишите|напишите|писать)\b.{0,25}(?:ватс|вотс|whats|телегр)|(?:ватсап|вотсап|whatsapp)\w*.{0,20}(?:пиш|жаз)
|звон\w*\s+(?:лучше\s+)?(?:после|до|с|утром|днем|днём|вечером|в\s+обед)\b|(?:после|до)\s+\d{1,2}(?::\d\d|\s*час\w*)?\s+(?:звон|набер)|(?:кейін|дейін)\s+(?:звонда|қоңырау|хабарлас)
|плохо\s+слыш|(?:перед|до)\s+(?:отправк|отгрузк|доставк)\w*|проверьте\s+(?:перед|что|толщин|размер)|(?:два|2|разны\w*|отдельн\w*|раздельн\w*)\s+сч[её]т|сч[её]т\w*\s+(?:отдельн|раздельн|екі|бөлек)
|екі\s+бөлек|бөлек\s+(?:шот|болсын)|парти(?:ями|и)\s+по|(?:внук|сын|доч|муж|жен|брат|сестр|мам|пап|прораб|бригадир|водител)\w*\s+(?:номер|телефон|возьм|забер|встрет)|номер\w*\s+(?:внук|сын|доч|муж|жен|брат|сестр|прораб)""".replace("\n", ""), re.IGNORECASE)
_MESSENGER_RE = re.compile(r"(?i)ватс|вотс|whats|телегр")
_REFUSES_TO_SAY_RE = re.compile(r"(?i)не\s+(?:хочу|дам|буду|скажу|оставл)|без\s+(?:телефон|номер)|бермеймін|айтпаймын")
_FIRST_CHOICE_RE = re.compile(r"(?i)(?:к|на)\s+перв(?:ому|ый|ой|ую)\s*(?:вариант|матери|назван)?|перв(?:ый|ого|ому)\s+вариант|как\s+(?:было\s+)?(?:в\s+начале|сначала|изначально)|бастап[қк]ы\w*|бірінші(?:сін|сі)\b")
_BUT_RE = re.compile(r"(?i)\b(?:но|однако|забуд\w*|отбой|подожд\w*|отмен\w*|добав\w*|уточн\w*|поправ\w*|исправ\w*|измен\w*|поменя\w*|замен\w*|не\s+(?:так|то|верно|правильно)|неверн\w*|неправильн\w*|вместо|бірақ|қате|дұрыс\s+емес|өзгерт\w*)\b")
_PAST_RE = re.compile(r"(?i)\b(?:брал\w*|покупал\w*|заказывал\w*|привезли|прислали|алған\w*)\b")
_SIDES_RE = re.compile(r"(?i)\d\s*(?:на|[xх×*]|-?ге|-?ға|-?қа|-?ке)\s*\d.{0,25}(?:метр|\bм\b|высот|стен)|(?:высот|длин|ширин)\w*.{0,20}\d")
_REMOVE_RE = re.compile(r"(?i)\b(?:убер\w+|уберит\w+|вычеркн\w+|исключ\w+)\b|\bне\s+(?:нужн?[аоы]?|надо)\b|керек\s+емес|алып\s+таста\w*")
ADDITION_PASSED = {"ru": "Передал менеджеру, он учтёт это в вашей заявке.", "kk": "Менеджерге жеткіздім, ол өтініміңізде ескереді."}
WHAT_TO_FIX = {"ru": "Хорошо, исправим. Напишите, что изменить: материал, количество, город, срок или телефон?",
               "kk": "Жақсы, түзетейік. Не өзгерту керек: материал, көлемі, қала, мерзімі немесе телефон?"}
TOO_MANY = {"ru": "Сообщений очень много, поэтому я позвал менеджера: он прочитает переписку. Я снова смогу отвечать примерно через час.",
            "kk": "Хабарлама өте көп, сондықтан менеджерді шақырдым: ол жазысқанымызды оқиды. Мен шамамен бір сағаттан кейін қайта жауап бере аламын."}
PHONE_INCOMPLETE = {"ru": "Проверьте, пожалуйста, номер: в нём не хватает цифры или есть лишняя. Например: 8 701 123 45 67.",
                    "kk": "Нөмірді тексеріңізші: бір цифр жетпейді немесе артық. Мысалы: 8 701 123 45 67."}
FILE_NOT_FORWARDED = {
    "ru": "Спасибо, файл получили, но переслать его менеджеру сейчас не удалось. Напишите, пожалуйста, коротко, что нужно и "
          "сколько, и оставьте номер телефона: менеджер свяжется с вами и примет файл.",
    "kk": "Рахмет, файлды алдық, бірақ қазір менеджерге жібере алмадық. Не керек екенін және көлемін қысқаша жазып, телефон "
          "нөміріңізді қалдырыңызшы: менеджер хабарласып, файлды қабылдайды."}
RETRY_AFTER_ERROR = "Ответь ещё раз, коротко: один JSON-объект по схеме, reply — одно-два предложения."
# A lead is created in the CRM (progressive mode) once one of these is known; greetings alone are not leads.
PROGRESS_FIELDS = ("product_category", "product_details", "phone")
# Enum fields that code may fill from clear cue words when the model missed them.
CUE_FIELDS = ("fulfilment", "urgency", "project_type")

# Every pattern above also finds its Kazakh words typed without Kazakh letters.
for _name, _value in list(globals().items()):
    if isinstance(_value, re.Pattern):
        globals()[_name] = re.compile(kazakh_tolerant(_value.pattern), _value.flags)
