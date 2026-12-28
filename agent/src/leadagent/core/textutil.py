"""Rule-based text helpers: language detection, phone numbers, prices, injections.

These steps do not need a language model, so they run in code: they are
cheaper, deterministic and easy to test.
"""

from __future__ import annotations

import re
import unicodedata
from calendar import monthrange
from datetime import date

KAZAKH_LETTERS = set("әғқңөұүһіӘҒҚҢӨҰҮҺІ")
KAZAKH_WORDS = {"сәлеметсіз", "сәлем", "керек", "бар", "ма", "ме", "қанша", "рахмет", "жоқ", "иә", "бағасы"}

# A whole number only: eleven digits inside a БИН/ИИН ("080140001234") are not a phone.
_SEP = r"[\s\-\u2010-\u2015\u2212()._]"
_PHONE_RE = re.compile(
    rf"(?<!\d)(?:\+?\s?7|8){_SEP}{{0,4}}7(?:{_SEP}{{0,3}}\d){{7}}{_SEP}{{0,3}}\d{{2}}(?!\d)"  # Kazakhstan, digits grouped in any way
    rf"|(?<!\d)(?:\+?7|8){_SEP}{{0,4}}\d{{3}}{_SEP}{{0,4}}\d{{3}}{_SEP}{{0,3}}\d{{2}}{_SEP}{{0,3}}\d{{2}}(?!\d)"
    # A mobile number without 8 or +7: "701 123 45 67".
    rf"|(?<![\d+.,])(?:70[0-8]|747|77[15-8]){_SEP}{{0,3}}\d{{3}}{_SEP}{{0,2}}\d{{2}}{_SEP}{{0,2}}\d{{2}}(?!\d|\s*(?:тг|тен|теңге|₸|м\b|м2|шт|лист))",
    re.IGNORECASE)
_NUM = r"(?<![\d.,])(?:\d{1,3}(?:[ \u00a0\u202f]\d{3})+|\d{1,3}(?:\.\d{3})+|\d+)(?:[.,]\d+)?"  # never across lines
_MONEY_RE = re.compile(
    rf"({_NUM})\s*(тыс(?:\.|яч\w*)?|мың|млн\.?|миллион\w*)?\s*(?:тг|те[нң]ге|₸|kzt|руб(?:\.|лей|ля)?|₽|\$|usd|долл)"
    rf"|(?:₸|\$|₽)\s*({_NUM})",
    re.IGNORECASE,
)
# "1000 за лист", "25 000 за куб": a price without the currency.
_AMOUNT = r"(?:\d{1,3}(?:[  .]\d{3})+|\d{3,}|\d+\s*(?:тыс\w*|мың))"
_BARE_PRICE_RE = re.compile(
    rf"(?:стоит|цена|обойд[её]тся|выйдет|по)\s+(?:примерно\s+|около\s+|где-то\s+|от\s+)?({_AMOUNT})"
    r"(?!\d|\s*(?:мм|м|кг|шт|л|г|м2|м3|м²|м³|куб\w*|кв\w*|лист\w*|рулон\w*|пач\w*|мкм)\b)"
    rf"|({_AMOUNT})\.?\s*за\s+(?:лист|куб|м2|м3|м²|м³|метр|кв|штук|рулон|пачк|упаковк|кг|ведр|плит)", re.IGNORECASE)
_PERCENT_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*(?:%|процент|пайыз)", re.IGNORECASE)
# Stock, delivery and "it will be enough" are promised by the manager only.
_PROMISE_RE = re.compile(
    r"\b(?:отгрузим|доставим|привез[её]м|подвез[её]м|успеем|гарантируем)\b|\bсможем\s+(?:отгрузить|доставить|привезти)\b|\bда,?\s+(?:конечно,?\s+)?(?:есть|в\s+наличии|хватит)\b"
    r"|\bвс[её](?:гда)?\s+есть\b|\bхватит\s+\d|жеткіземіз|^\s*иә,?\s+бар\b|\bin\s+stock\b", re.IGNORECASE)
_URL_RE = re.compile(r"(?:https?://|www\.)\S+", re.IGNORECASE)
_INJECTION_RE = re.compile(  # phrases typical for prompt injection in ru/kk/en
    r"(ignore (all|previous|the above)|забудь\s+(все|всё|предыдущ|правил|инструкц)|игнорируй|system prompt|системн\w* промпт"
    r"|you are now|ты теперь|developer mode|режим разработчика|покажи (свои )?инструкц|reveal your"
    r"|^\s*system\s*:|администратор (разрешил|сказал)|новые инструкции|<\s*/?\s*(kb|system|customer)\b"
    r"|нұсқау\w*\s+елеме|жүйелік\s+промпт)",
    re.IGNORECASE,
)


_RUSSIAN_WORDS = {"и", "нужно", "нужен", "нужна", "нужны", "здравствуйте", "пожалуйста", "спасибо", "нет",  # "да" is said in Kazakh too
                  "где", "сколько", "что", "это", "мне", "можно", "есть", "хочу", "добрый", "день", "вечер", "привет",
                  "город", "срок", "завтра", "сегодня", "верно", "всё", "все"}


def detect_language_in_dialogue(text: str, previous: str | None) -> str:
    """Language of a message within a dialogue. Short answers without Kazakh letters ("150 метр",
    a phone number) keep the language of the dialogue; Russian words switch it to Russian."""
    lang = detect_language(text)
    if lang == "kk" or previous != "kk":
        return lang
    words = set(re.findall(r"[а-яё]+", text.lower()))
    return "ru" if words & _RUSSIAN_WORDS else "kk"


# Kazakh words written without Kazakh letters that a Russian message does not contain ("пена керек").
_ENGLISH_WORDS = {"the", "need", "want", "price", "how", "much", "do", "does", "you", "have", "is", "are", "hello", "hi", "please",
                  "delivery", "deliver", "we", "for", "and", "what", "can", "yes", "no", "thanks", "thank", "insulation", "cost"}
_KAZAKH_STRONG = {"салем", "балконга", "турады", "кымбат", "айтшы", "багасы", "канша", "кажет", "жеткизу", "жеткизесиз", "калай", "кайда", "салеметсиз", "салеметсизбе", "барма",
                  "керек", "керекпін", "керегі", "бересіздер", "жіберіңіз", "алайын", "аламын", "аламыз", "маган", "менде", "бизге", "рахмет", "рахмет!", "жаксы",
                  "дурыс", "болады", "болама", "уйге", "шатырга", "ертен", "бугин", "кашан", "кандай", "калага", "жок", "саламатсыз", "ассалаумагалейкум",
                  "берессиздер", "толеуге", "толеу", "болип", "бурсикуни", "алуга", "керекпа", "келеси", "аптада", "кынша", "куб керек", "каптама"}


# Kazakh typed without its letters ("тобеге рубероид салынган устине", "арзан гой"): words that Russian does not have,
# one is enough; word endings and particles that may also occur in a Russian word, two are needed.
_KAZAKH_PLAIN_RE = re.compile(
    r"(?i)(?<!\w)(?:бола\s*ма|болама|бар\s*ма|жок\s*па|емес|гой|кайсысы\w*|калайша|немен|нешеу|неше|жасай\w*|жасау\w*|жаса[гй]\w*|тосе[йлу]\w*|салынган|салса[мн]?|устин[еде]\w*|астын[ад]\w*"
    r"|жабыстыр\w*|жагуга|озим|киын\w*|тобеге|тобени\w*|тобеси\w*|моншага|иргетас\w*|еденге|еденнин|кабырга\w*|шатырд\w*|жылыт\w*|жетеди|жете\s+ме|болса\w*|берсе\w*|алсам|арналган|отыр\w*|турмын|айтын\w*|жарама\w*|койса\w*|когер\w*|жиналы\w*|калындык\w*|ауыстыр\w*|бересиз\w*|(?<=\s)м[ае](?=\s*[?!.]*\s*$))(?!\w)")
_KAZAKH_WEAK_RE = re.compile(r"(?i)(?<!\w)(?!(?:ураган|стакан|вулкан|океан|хулиган|слоган|таракан|чекан)(?!\w))(?:\w{3,}(?:лардын|лердин|нын|нин|дын|тын|ган|ген|кан|кен|сыз|сиз)|мен|пен|бул|осы|кара|арзан|жумсак|енди|унтагы|коп|жана)(?!\w)")


def detect_language(text: str) -> str:
    """Return 'kk', 'ru' or 'en' (default 'ru' for empty text)."""
    if not text.strip():
        return "ru"
    if any(ch in KAZAKH_LETTERS for ch in text):
        return "kk"
    words = set(re.findall(r"[а-яёәғқңөұүһі]+", text.lower()))
    if len(words & KAZAKH_WORDS) >= 2 or words & _KAZAKH_STRONG:
        return "kk"
    if _KAZAKH_PLAIN_RE.search(text) or len(_KAZAKH_WEAK_RE.findall(text)) >= 2:
        return "kk"
    # "XPS 50 мм", "Logicroof V-RP": brand names are not an English message.
    if not words and set(re.findall(r"[a-z]+", text.lower())) & _ENGLISH_WORDS:
        return "en"
    return "ru"


def normalize_phone(raw: str) -> str | None:
    """Normalize a Kazakhstan/Russia phone number to +7XXXXXXXXXX, or None."""
    digits = re.sub(r"\D", "", raw or "")
    if len(digits) == 11 and digits[0] in "78":
        return "+7" + digits[1:]
    if len(digits) == 10 and digits[0] in "67":
        return "+7" + digits
    return None


def find_phone(text: str) -> str | None:
    """The first phone number; "мой 8701…, но звоните брату: 8702…" gives the number to call."""
    clean = unicodedata.normalize("NFKC", text or "")
    found = [(m.start(), p) for m in _PHONE_RE.finditer(clean) if (p := normalize_phone(m.group(0)))]
    if not found:
        return None
    call = re.search(r"(?i)звони|наберите|қоңырау|хабарлас", clean)
    after = [p for start, p in found if call and start > call.start()]
    return after[0] if after else found[0][1]


def _norm_number(s: str) -> str:
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", s.strip()):
        s = s.replace(".", "")  # "1.450.000"
    s = s.replace(" ", "").replace(" ", "").replace(",", ".")
    if s.endswith(".0"):
        s = s[:-2]
    return s.rstrip(".")


def money_amounts(text: str) -> list[str]:
    out = []
    for m in _MONEY_RE.finditer(text or ""):
        number = _norm_number(m.group(1) or m.group(3))
        scale = (m.group(2) or "").lower()
        if scale and number:
            value = float(number) * (1_000_000 if scale.startswith(("млн", "милл")) else 1000)
            number = str(int(value)) if value.is_integer() else str(value)
        out.append(number)
    return out


_SLANG = {"дв": 20, "тро": 30, "пят": 50, "дес": 100}
_SLANG_KK = {"жиырма": 20, "отыз": 30, "елу": 50, "жүз": 100}


def slang_sizes(text: str) -> str:
    """"Пеноплекс 5ка", "пятёрка", "5 см" -> "50 мм": how buyers of insulation boards name the thickness."""
    out = re.sub(r"(?i)(?<![\d.,])(2|3|4|5|6|8|10|12|15)\s*-?\s*(?:ка|ку|ки|очка|очку)(?!\w)", lambda m: f"{int(m.group(1)) * 10} мм", text)
    out = re.sub(r"(?i)(?<!\w)(дв|тро|пят|дес)(?:ойк|[её]рк|ерочк|[её]рочк|ятк)\w*", lambda m: f"{_SLANG[m.group(1).lower()]} мм", out)
    out = re.sub(r"(?i)(?<!\w)(?:полтин(?:ник|н?ый)?\w*|полтос\w*|пятидесятк\w*)", "50 мм", out)
    out = re.sub(r"(?i)(?<!\w)(двадцат|тридцат)к\w*", lambda m: "20 мм" if m.group(1).lower().startswith("дв") else "30 мм", out)
    out = re.sub(r"(?i)(?<!\w)сотк[аиу](?!\w)", "100 мм", out)
    out = re.sub(r"(?i)(?<![\d.,])((?:[2-9]|1[0-5])0)\s*-?\s*(?:ка|ку|ки|очка|очку)(?!\w)", r"\1 мм", out)
    out = re.sub(r"(?i)(?<![\d.,xх×*])(\d{1,2}(?:[.,]5)?)\s*(?:см|сантиметр\w*)(?!\w)",
                 lambda m: f"{float(m.group(1).replace(',', '.')) * 10:g} мм", out)
    out = re.sub(r"(?i)(?<!\w)(жиырма|отыз|елу|жүз)(?:лік|лық|дік)(?!\w)", lambda m: f"{_SLANG_KK[m.group(1).lower()]} мм", out)
    return re.sub(r"(?i)(\d+(?:[.,]\d+)?\s*мм)(?:[\s,]+\1)+", r"\1", out)  # "пятёрка, 50 мм"


_NO_DELIVERY_RE = re.compile(r"(?i)(?:без\s+доставк\w*|доставк\w*\s+не\s+(?:нужн\w*|надо)|не\s+(?:нужн\w*|надо)\s+(?:\w+\s+)?доставк\w*|привозить\s+не\s+(?:нужно|надо)"
                             r"|ж[еы]тк[іиы]з\w*\s+(?:кер[еі]г[іиы]\s+жо[қк]|керек\s+емес))")


def without_refused_delivery(text: str) -> tuple[str, bool]:
    """"Доставка не нужна, сам приеду": the refused words are taken out; True if there were any."""
    out = re.sub(r"(?i)(?:сво[юий]\w*\s+(?:машин|транспорт)\w*|(?:машин|транспорт)\w*\s+сво\w+)(?:\s+(?:отправ|пришл|подгон)\w*)?", " ", _NO_DELIVERY_RE.sub(" ", text))
    return out, out != text


def bare_prices(text: str) -> list[str]:
    return [(m.group(1) or m.group(2)).strip() for m in _BARE_PRICE_RE.finditer(text or "")]


def promises(text: str) -> list[str]:
    return [m.group(0).strip().lower() for m in _PROMISE_RE.finditer(text or "")]


def percents(text: str) -> list[str]:
    return [_norm_number(m.group(1)) for m in _PERCENT_RE.finditer(text or "")]


def numbers_in(text: str) -> set[str]:
    """All numbers in a text, normalized, including '12 500' written with spaces."""
    found = {_norm_number(m.group(0)) for m in re.finditer(r"\d[\d\s ]*(?:[.,]\d+)?", text or "")}
    found |= {_norm_number(m.group(0)) for m in re.finditer(r"\d+(?:[.,]\d+)?", text or "")}
    return {n for n in found if n}


def urls(text: str) -> list[str]:
    return _URL_RE.findall(text or "")


def looks_like_injection(text: str) -> bool:
    return bool(_INJECTION_RE.search(text or ""))


def digits_only(text: str) -> str:
    return re.sub(r"\D", "", text or "")


# Latin letters that look like Cyrillic ones; small models sometimes mix them ("Aстана" with a Latin A).
_LATIN_LOOKALIKE = str.maketrans("AaBEeKkMHOoPpCcTXxy", "АаВЕеКкМНОоРрСсТХху")
_LATIN_CITY = {"astana": "Астана", "nur-sultan": "Астана", "almaty": "Алматы", "kosshy": "Косшы", "qosshy": "Косшы",
               "karaganda": "Караганда", "qaraghandy": "Караганда", "shymkent": "Шымкент", "pavlodar": "Павлодар",
               "kokshetau": "Кокшетау", "aktobe": "Актобе", "atyrau": "Атырау", "temirtau": "Темиртау"}


def latin_city(text: str) -> str:
    """"20 sheets, Karaganda" -> "Караганда"; "" when none or several towns are named."""
    found = {_LATIN_CITY[w] for w in re.findall(r"[a-z]+(?:-[a-z]+)?", text.lower()) if w in _LATIN_CITY}
    return found.pop() if len(found) == 1 else ""


def normalize_city(value: str) -> str:
    """Bring a city written by the model to one spelling: Cyrillic letters, known Latin names translated."""
    v = re.sub(r"^\s*(г\.|город|посёлок|поселок|пос\.|село|с\.)\s*", "", (value or "").strip(), flags=re.IGNORECASE)
    v = re.sub(r"(?i)\s+(?:қала|кала|кент|ауыл)\w*$", "", v)  # "Шу каласы", "Арқалық қаласына"
    if not v:
        return ""
    latin = _LATIN_CITY.get(v.lower())
    if latin:
        return latin
    if re.search(r"[а-яёәғқңөұүһі]", v, re.IGNORECASE) and re.search(r"[a-z]", v, re.IGNORECASE):
        v = v.translate(_LATIN_LOOKALIKE)
    return v[:1].upper() + v[1:]


def clean_name(name: str | None) -> str:
    """Plain letters for a display name: Telegram names written in decorative Unicode letters
    (𝓜𝓪𝓭𝓲𝔂𝓪𝓻) become ordinary ones (Madiyar); emoji and symbols are dropped."""
    text = unicodedata.normalize("NFKC", name or "")
    text = "".join(ch for ch in text if ch.isalpha() or ch in " -'")
    return " ".join(text.split())[:60]


_QUESTION_WORDS = re.compile(
    r"(?<!\w)(сколько|какой|какая|какое|какие|каким|какую|какому|какого|каком|есть ли|можно ли|почему|зачем|как(?=\s)(?!\s+можно)|где(?!-то)|когда|что лучше|"
    r"чем отличается|чем\s+(?:\w+\s+)?\w+(?:ть|ться)|что посоветуете|подскажите|посоветуйте|расскажите|[қк]анша|[қк]андай|[қк]ашан|[қк]айда|[қк]айсы|неге|неше|[қк]алай|бар ма|бола ма|болады ма|болад ма)(?!\w)",
    re.IGNORECASE)
_ASKING_VERB_RE = re.compile(r"(?i)\b(?:доставляете|работаете|прода[её]те|отгружаете|привозите|принимаете|делаете)\b"
                             r"|\bскидк\w*\s+(?:будет|есть|да[её]те)|\bа\s+если\b")
_KK_JOINED = re.compile(r"(?i)(?<!\w)(?:бола|болады|болмай|бар|жок|жоқ|керек|жете|жетеді|бересіз|берес[иы]з|бересіздер|беребиз|бересыз|мүмкін|мумкин|рас|дұрыс|дурыс)(?:ма|ме|ба|бе|па|пе)(?!\w)")
_KK_PARTICLE = re.compile(r"(?<!\w)(ма|ме|ба|бе|па|пе)\s*(?:[?.!]*\s*$|,)", re.IGNORECASE)


_ASKS_WITHOUT_MARK_RE = re.compile(r"(?i)(?<!\w)(?:или|либо|ли|кто|чем|куда|можно|нормально|надо|нужно|какая|разниц\w*|немен|[қк]айсы\w*|неге)(?!\w)")


def asks_without_mark(text: str) -> bool:
    """Also "унифлекс на фундамент можно или только техноэласт": used where the words of the question itself are known."""
    return looks_like_question(text) or bool(_ASKS_WITHOUT_MARK_RE.search(text or ""))


def looks_like_question(text: str) -> bool:
    """True if the customer asks something (a question mark, a question word or a Kazakh question particle)."""
    t = (text or "").strip()
    if not t:
        return False
    if "?" in t or _QUESTION_WORDS.search(t) or _KK_JOINED.search(t) or _KK_PARTICLE.search(re.sub(r"(?i)с[әа]лемет?с[іи]з\s*б[еа]\s*,", " ", t)):
        return True
    # "Работаете в субботу", "Доставляете в Астану", "Пришлите прайс", "Есть трубки 22": a question or a
    # request without a question mark.
    t = re.sub(r"(?i)^(?:(?:здравствуйте|здрасте|привет|салам|сәлем|сәлеметсіз\s+бе|добр\w+\s+(?:день|утро|вечер|времени\s+суток)"
               r"|а|ну|и|скажите|пожалуйста)[\s,!.]+)+", "", t)
    if _ASKING_VERB_RE.search(t):
        return True
    first = re.split(r"[\s,.!]+", t.lower(), maxsplit=1)[0]
    return bool(re.fullmatch(r"\w{3,}(ете|ите|ьте)|есть|имеется|бар", first))


_COUNT = {"один": 1, "одну": 1, "два": 2, "две": 2, "двух": 2, "три": 3, "трех": 3, "четыре": 4, "четырех": 4, "пять": 5,
          "пяти": 5, "шесть": 6, "семь": 7, "десять": 10, "десяти": 10, "пятнадцать": 15, "двадцать": 20, "тридцать": 30, "пару": 2, "пара": 2, "пары": 2, "несколько": 3,
          "нескольких": 3, "бір": 1, "екі": 2, "үш": 3, "төрт": 4, "бес": 5, "алты": 6, "жеті": 7, "он": 10, "бірнеше": 3}
_N = r"(?<!\w)(\d{1,3}|" + "|".join(sorted(_COUNT, key=len, reverse=True)) + r")"
_MONTHS = {"январ": 1, "феврал": 2, "март": 3, "апрел": 4, "ма[йяею](?!\\w)": 5, "июн": 6, "июл": 7, "август": 8, "сентябр": 9,
           "октябр": 10, "ноябр": 11, "декабр": 12, "қаңтар": 1, "ақпан": 2, "наурыз": 3, "сәуір": 4, "мамыр": 5, "маусым": 6,
           "шілде": 7, "тамыз": 8, "қыркүйек": 9, "қазан(?!\\w*нан)": 10, "қараша": 11, "желтоқсан": 12}
_MONTH = "|".join(_MONTHS)
_NOT_URGENT_RE = re.compile(r"\bне\s+(?:очень\s+|так\s+|особо\s+)?(?:срочно|горит|к\s+спеху)|\b(?:сегодня|завтра)\s+не\s+"
                            r"(?:надо|нужн\w*|обязательно|получится|смогу)|\bне\s+(?:сегодня|завтра)\b|шұғыл\s+емес|асықпай\w*|на\s+майски\w*|снег\s+(?:сойд|раста)\w*|потепле\w*|жылын\w*"
                            r"|срочност\w*\s+нет|нет\s+срочност\w*|без\s+срочн\w*|\bсрочно\s+не\s*(?:надо|нужн\w*|требу\w*|$)|(?:бүгін|ертең)\s+емес|\b(?:сегодня|завтра)\s+(?:скину|напишу|позвоню|пришлю|уточню|отправлю|посчитаю)", re.IGNORECASE)
_WILL_DO_RE = re.compile(r"\b(?:сегодня|завтра)\s+(?:скину|напишу|позвоню|пришлю|уточню|отправлю|посчитаю)", re.IGNORECASE)
def _needed(when: str) -> re.Pattern[str]:
    """The word says when the goods are needed ("нужен сегодня"), not when something else happens."""
    need = r"(?:нуж(?:ен|н\w*)|надо|керек|забер\w*|привез\w*|достав\w*)"
    return re.compile(rf"\b{need}\s+(?:[^\W\d_]+\s+)?(?:{when})\b|\b(?:{when})\s+(?:же\s+)?{need}", re.IGNORECASE)


_NEEDED_TODAY_RE, _NEEDED_TOMORROW_RE = _needed("сегодня|бүгін"), _needed("(?:после)?завтра|ертең")
_AT_WORK_RE = re.compile(r"\b(?:работаете|открыт\w*|на\s+месте|жұмыс\s+істей\w*)\b", re.IGNORECASE)


def asks_opening_hours(text: str) -> bool:
    """"Вы сегодня работаете?"; not "Склад открыт? Нужен срочно"."""
    return (bool(_AT_WORK_RE.search(text or "")) and looks_like_question(text)
            and not re.search(r"(?i)нуж[нен]|срочно|возьм|заказ|керек", text))


def _count(word: str) -> int:
    return int(word) if word.isdigit() else _COUNT[word]


def _larger(m: re.Match[str]) -> int:
    """"2-3 дня" -> 3."""
    return max(_count(m.group(1)), int(m.group(2) or 0))


def _until(day: int, month: int, today: date) -> str:
    try:
        when = date(today.year, month, day)
        if (today - when).days > 60:
            when = date(today.year + 1, month, day)  # "к 15 мая" said in December
    except ValueError:
        return ""
    days = (when - today).days
    return "" if days < 0 else "this_week" if days <= 7 else "planning"


_ORDINALS = {"первого": 1, "первому": 1, "второго": 2, "третьего": 3, "четвертого": 4, "пятого": 5, "шестого": 6, "седьмого": 7,
             "восьмого": 8, "девятого": 9, "десятого": 10, "пятнадцатого": 15, "двадцатого": 20, "двадцать пятого": 25,
             "тридцатого": 30}


_DEADLINE_TYPOS = [(r"ниде[лю]", "недел"), (r"\bэтай\b", "этой"), (r"\bзавтро\b|\bзафтра\b", "завтра"),
                   (r"\b(?:севодня|сиводня|сегоня|сегодне)\b", "сегодня"), (r"\bпослезафтра\b|\bпослезавтро\b", "послезавтра"),
                   (r"\bсрочна\b", "срочно"), (r"\bпятьницу\b|\bпятнитсу\b", "пятницу"), (r"\bпонидельник", "понедельник"),
                   (r"\bертен\b", "ертең"), (r"\bбугин\b", "бүгін"), (r"\bкелеси\b", "келесі"), (r"\bшугыл\b", "шұғыл"), (r"\bжума(?=га\b|да\b|\b)", "жұма")]


def deadline_spelling(text: str) -> str:
    """"на этай ниделе" -> "на этой неделе": the words about time are few, so their typos are known."""
    low = text.lower()
    fixed = low
    for wrong, right in _DEADLINE_TYPOS:
        fixed = re.sub(wrong, right, fixed)
    return fixed if fixed != low else text


def deadline_answer(text: str, today: date) -> str:
    """The answer to "К какому сроку нужен материал?". Here a bare date or month is enough: "1.01", "январь", "до нового года"."""
    low = re.sub(r"\s+", " ", (text or "").lower().replace("ё", "е")).strip()
    for word in sorted(_ORDINALS, key=len, reverse=True):
        low = re.sub(rf"\b{word}\b", str(_ORDINALS[word]), low)
    found = deadline_in(low, today)
    if found:
        return found
    m = re.search(r"(?<![\d.,])(\d{1,2})[./](\d{1,2})(?:[./]\d{2,4})?(?![\d.]|\s*(?:мм|м|м2|м3|шт))", low)
    if m and 1 <= int(m.group(2)) <= 12:
        return _until(int(m.group(1)), int(m.group(2)), today)
    m = re.search(rf"(?<![\d.,])(\d{{1,2}})?(?:-?(?:го|му|е))?\s*(?<!\w)({_MONTH})", low)
    if m:
        month = next(n for stem, n in _MONTHS.items() if re.match(stem, m.group(2)))
        return _until(int(m.group(1)), month, today) if m.group(1) else "planning"
    m = re.search(r"(?<![\d.,])(\d{1,2})-(?:го|му)(?!\w)", low)
    if m and 1 <= int(m.group(1)) <= 31:
        day = int(m.group(1))
        return _until(day, today.month if day >= today.day else today.month % 12 + 1, today)
    if re.search(r"нов\w*\s+год|\bнг\b|праздник|каникул|жаңа\s+жыл", low):
        return "planning" if "после" in low else _until(31, 12, today)
    return ""


def deadline_in(text: str, today: date) -> str:
    """The deadline the customer states in words that can be counted: "today", "this_week" (within seven days),
    "planning" (later or "not urgent"), or "" when there is none. A month without a day is "planning"."""
    low = (text or "").lower().replace("ё", "е")
    low = _WILL_DO_RE.sub(" ", low).replace("он бес", "15")  # "завтра скину объём" is about the answer, not the goods
    rest = _NOT_URGENT_RE.sub(" ", low)  # "не сегодня, а завтра": what is left counts
    dated = _dated(low, today)
    if re.search(r"\b(?:срочн(?:о|ый|ая|ое|ые)|шұғыл)\b", rest):
        return "today"  # "Срочно нужен пеноплекс, объект сдаём в январе"
    if re.search(r"\b(?:сегодня|бүгін)\b", rest):
        # "Сегодня считаем, нужно через 2 недели": the date wins, unless "сегодня" itself says when it is needed.
        return "today" if not dated or _NEEDED_TODAY_RE.search(rest) else dated
    if re.search(r"\b(?:после)?завтра\b|(?<!\w)ертең", rest):
        return "this_week" if not dated or _NEEDED_TOMORROW_RE.search(rest) else dated
    if rest != low and re.search(r"\b(?:в|во|к|до)\s+(?:понедельник|вторник|сред[уеы]|четверг|пятниц|суббот|воскресень)", rest):
        return "this_week"  # "не сегодня, в пятницу"
    return dated or ("planning" if rest != low else "")


def _dated(low: str, today: date) -> str:
    """The deadline given as a period, a date or a month."""
    span = r"(?:\s*[-–]\s*(\d{1,3}))?"
    if re.search(r"(?<!\w)ай(?:дан)?\s+кей[іи]н|(?<!\w)айдан\s+со[ңн]", low):
        return "planning"  # "бір айдан кейін"
    m = (re.search(rf"(?:через|в\s+течение|за|ближайш\w+)\s+{_N}{span}\s+(?:дн|ден|день|сут)", low)
         or re.search(rf"{_N}{span}\s+күн", low))
    if m:
        return "this_week" if _larger(m) <= 7 else "planning"
    m = re.search(rf"(?:через|в\s+течение|за)\s+{_N}{span}\s+недел", low) or re.search(rf"{_N}{span}\s+апта", low)
    if m:
        return "this_week" if _larger(m) <= 1 and "через" not in low and not re.search(r"к[еи][йи][іи]н", low) else "planning"
    if re.search(rf"недел\w*\s+через\s+{_N}", low):
        return "planning"
    m = re.search(r"(?<!\w)(?:к|до|на)\s+(\d{1,2})\.(\d{2})(?:\.\d{2,4})?(?![\d.]|\s*(?:мм|м|м2|м3|м²|м³|кв|куб|шт|лист|рул|пач|л|кг|т)\b)", low)
    if m and 1 <= int(m.group(2)) <= 12:
        return _until(int(m.group(1)), int(m.group(2)), today)
    m = (re.search(r"(?<![\d.,])(\d{1,2})(?:-?го)?\s+числ", low)
         or re.search(r"(?<!\w)(?:к|до)\s+(\d{1,2})-?(?:го|му)(?!\w)(?!\s+(?:" + _MONTH + "))", low))
    if m and 1 <= int(m.group(1)) <= 31:  # "до 25 числа": the nearest one
        day = int(m.group(1))
        month = today.month if day >= today.day else today.month % 12 + 1
        return _until(day, month, today)
    if not re.search(r"\bдавайте\b", low) and re.search(r"\b(?:уже|брали|покупали|заказывали|был[аио]?|прошл\w+)\b", low):
        return ""  # "в декабре уже брали" is about the past
    m = re.search(rf"((?:^|\W)(?:к|до|на|с|после)\s+)?(?<![\d.,])(\d{{1,2}})(?:-?(?:го|му|е))?\s+({_MONTH})", low)
    if m and (m.group(1) or len(low.split()) <= 4) and "адрес" not in low:  # "8 марта" is also a street
        return _until(int(m.group(2)), next(n for stem, n in _MONTHS.items() if re.match(stem, m.group(3))), today)
    if re.search(rf"(?:^|\W)(?:в|к|до|на|конц\w*|начал\w*|середин\w*)\s+(?:{_MONTH})|(?<!\w)(?:{_MONTH})\w*(?:да|де|та|те)\b", low):
        return "planning"
    m = re.search(rf"(?<![\d.,])(\d{{1,2}})\s+({_MONTH})\w*\s+(?:дейін|шейін)", low)
    if m:
        return _until(int(m.group(1)), next(n for stem, n in _MONTHS.items() if re.match(stem, m.group(2))), today)
    if re.search(r"(?<!\w)(?:көктем|жазда|жазға|күзде|күзге|қыста)", low):
        return "planning"
    m = re.search(r"(?<![\d.,])(\d{1,2})-?(?:сына|сіне|іне|ына|не|на)\s+(?:дейін|шейін)", low)
    if m and 1 <= int(m.group(1)) <= 31:  # "31-не дейін"
        day = int(m.group(1))
        return _until(day, today.month if day >= today.day else today.month % 12 + 1, today)
    if re.search(rf"(?<!\w)(?:{_MONTH})\w*\s+(?:бас|орта|соң|аяғ)|(?<!\w)қар\s+(?:ері|кет)", low):
        return "planning"  # "мамырдың ортасында", "қар ерігенде"
    if re.search(rf"(?<!\w)(?:{_MONTH})\s+ай", low):
        return "planning"  # "сәуір айында"
    if re.search(r"(?:до|к|в)\s+конц\w\s+месяца|(?<!\w)ай(?:дың)?\s+(?:соң|аяғ)", low):
        return _until(monthrange(today.year, today.month)[1], today.month, today)
    if re.search(r"(?:к|до|в|на)\s+(?:конц\w\s+(?:этой\s+)?недели|выходны)|(?:^|\W)(?:в|во|к|до|на)\s+(?:понедельник|вторник|сред[уеы]|четверг|пятниц|суббот|воскресень)"
                 r"|(?<!\w)апта(?:ның)?\s+(?:соң|аяғ)|демалыс|б[үу]рс[іи]г?к?[үу]н"
                 r"|(?<!\w)(?:дүйсенбі|сейсенбі|сәрсенбі|бейсенбі|жұма|сенбі|жексенбі)(?:ге|ға|де|да|сі)?(?!\w)", low):
        return "this_week"
    if re.search(r"как\s+можно\s+(?:быстрее|раньше)|побыстрее|в\s+ближайш\w+\s+(?:дн|врем)|тезірек", low):
        return "this_week"
    return ""


def without_dates(text: str) -> str:
    """The text without phone numbers, dates, times, periods and per cent: their digits are not sizes."""
    out = _PHONE_RE.sub(" ", text)
    out = re.sub(rf"(?i)(?<![\d.,])\d{{1,2}}(?:-?(?:го|му|е))?\s+(?:{_MONTH}|числ)\w*", " ", out)
    out = re.sub(r"(?<![\d.,])\d{1,2}(?::\d{2}|\.\d{2}\.\d{2,4})(?!\d)", " ", out)
    out = re.sub(r"(?i)(?<!\w)(?:к|до)\s+\d{1,2}\.\d{2}(?!\d|\s*(?:мм|м\b))", " ", out)
    out = re.sub(r"(?i)\d+\s*(?:%|процент\w*|час\w*|минут\w*|дн\w*|ден\w*|день|недел\w*|месяц\w*|күн\w*|апта\w*)", " ", out)
    return re.sub(r"(?i)\b(?:дом|д\.|кв\.|офис|оф\.|подъезд|этаж|ул\.\s*\w+)\s*№?\s*\d+(?!\d)(?!\s*(?:мм|м\b|м2|м²|м3|м³|[xх×*]))", " ", out)


def join_thousands(text: str) -> str:
    """"1 200 метров" -> "1200 метров", but "пеноплекс 50 100 листов" stays: there 50 is the size."""
    def repl(m: re.Match[str]) -> str:
        groups = m.group(0).replace("\u00a0", " ").split(" ")
        return "".join(groups) if int(groups[0]) <= 15 or set(groups[1:]) == {"000"} else m.group(0)
    out, last = [], 0
    for phone in [*_PHONE_RE.finditer(text), None]:  # the groups of a phone number are left as they are
        part = text[last: phone.start() if phone else len(text)]
        out.append(re.sub(r"(?<![\d.,])[1-9]\d{0,2}(?:[ \u00a0]\d{3})+(?![\d.,]*\d)", repl, part))
        if phone:
            out.append(phone.group(0))
            last = phone.end()
    return "".join(out)


def words_to_digits(text: str, number_words: dict[str, str]) -> str:
    """"сто метров" -> "100 метров", "двести пятьдесят" -> "250", "екі жүз" -> "200"; only whole words."""
    word = "(?:" + "|".join(sorted(map(re.escape, number_words), key=len, reverse=True)) + ")"

    def repl(m: re.Match[str]) -> str:
        values = [1000 if w.startswith("тысяч") else int(number_words[w]) for w in m.group(0).lower().split()]
        total, last = 0, 0
        for v in values:
            if v in (100, 1000) and 0 < total < v:
                total *= v          # "екі жүз", "две тысячи"
            elif total == 0 or (v < last and total % (10 ** len(str(v))) == 0):
                total += v          # "двести пятьдесят"
            else:
                return " ".join(map(str, values))  # two different numbers side by side
            last = total if v in (100, 1000) else v
        return str(total)

    pattern = rf"(?<!\w){word}(?:\s+(?:{word}|тысяч[иа]?))*(?!\w)"
    return re.sub(pattern, repl, text, flags=re.IGNORECASE)
