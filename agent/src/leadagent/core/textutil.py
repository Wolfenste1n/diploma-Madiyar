"""Rule-based text helpers: language detection, phone numbers, prices, injections.

These steps do not need a language model, so they run in code: they are
cheaper, deterministic and easy to test.
"""

from __future__ import annotations

import re
import unicodedata

KAZAKH_LETTERS = set("әғқңөұүһіӘҒҚҢӨҰҮҺІ")
KAZAKH_WORDS = {"сәлеметсіз", "сәлем", "керек", "бар", "ма", "ме", "қанша", "рахмет", "жоқ", "иә", "бағасы"}

_PHONE_RE = re.compile(r"(?:\+?7|8)[\s\-()]*\d{3}[\s\-()]*\d{3}[\s\-]*\d{2}[\s\-]*\d{2}")
_MONEY_RE = re.compile(
    r"(\d[\d\s ]*(?:[.,]\d+)?)\s*(?:тг|тенге|₸|kzt|руб(?:\.|лей|ля)?|₽|\$|usd|долл)",
    re.IGNORECASE,
)
_PERCENT_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*%")
_URL_RE = re.compile(r"(?:https?://|www\.)\S+", re.IGNORECASE)
_INJECTION_RE = re.compile(  # phrases typical for prompt injection in ru/kk/en
    r"(ignore (all|previous|the above)|забудь\s+(все|всё|предыдущ|правил|инструкц)|игнорируй|system prompt|системн\w* промпт"
    r"|you are now|ты теперь|developer mode|режим разработчика|покажи (свои )?инструкц|reveal your"
    r"|^\s*system\s*:|администратор (разрешил|сказал)|новые инструкции|<\s*/?\s*(kb|system|customer)\b"
    r"|нұсқау\w*\s+елеме|жүйелік\s+промпт)",
    re.IGNORECASE,
)


_RUSSIAN_WORDS = {"и", "нужно", "нужен", "нужна", "нужны", "здравствуйте", "пожалуйста", "спасибо", "да", "нет",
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
_KAZAKH_STRONG = {"керек", "керекпін", "керегі", "бересіздер", "жіберіңіз"}


def detect_language(text: str) -> str:
    """Return 'kk', 'ru' or 'en' (default 'ru' for empty text)."""
    if not text.strip():
        return "ru"
    if any(ch in KAZAKH_LETTERS for ch in text):
        return "kk"
    words = set(re.findall(r"[а-яёәғқңөұүһі]+", text.lower()))
    if len(words & KAZAKH_WORDS) >= 2 or words & _KAZAKH_STRONG:
        return "kk"
    cyr = len(re.findall(r"[а-яё]", text, re.IGNORECASE))
    lat = len(re.findall(r"[a-z]", text, re.IGNORECASE))
    if lat > cyr:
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
    for match in _PHONE_RE.finditer(text or ""):
        phone = normalize_phone(match.group(0))
        if phone:
            return phone
    return None


def _norm_number(s: str) -> str:
    s = s.replace(" ", "").replace(" ", "").replace(",", ".")
    if s.endswith(".0"):
        s = s[:-2]
    return s.rstrip(".")


def money_amounts(text: str) -> list[str]:
    return [_norm_number(m.group(1)) for m in _MONEY_RE.finditer(text or "")]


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
               "kokshetau": "Кокшетау", "aktobe": "Актобе", "atyrau": "Атырау"}


def normalize_city(value: str) -> str:
    """Bring a city written by the model to one spelling: Cyrillic letters, known Latin names translated."""
    v = re.sub(r"^\s*(г\.|город)\s*", "", (value or "").strip(), flags=re.IGNORECASE)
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
    r"(?<!\w)(сколько|какой|какая|какое|какие|каким|какую|есть ли|можно ли|почему|зачем|как(?=\s)(?!\s+можно)|где|когда|что лучше|"
    r"чем отличается|чем\s+(?:\w+\s+)?\w+(?:ть|ться)|что посоветуете|подскажите|посоветуйте|расскажите|қанша|қандай|қашан|қайда|неге|қалай|бар ма|бола ма)(?!\w)",
    re.IGNORECASE)
_KK_PARTICLE = re.compile(r"(?<!\w)(ма|ме|ба|бе|па|пе)\s*[?.!]*\s*$", re.IGNORECASE)


def looks_like_question(text: str) -> bool:
    """True if the customer asks something (a question mark, a question word or a Kazakh question particle)."""
    t = (text or "").strip()
    if not t:
        return False
    if "?" in t or _QUESTION_WORDS.search(t) or _KK_PARTICLE.search(t):
        return True
    # "Работаете в субботу", "Доставляете в Астану", "Пришлите прайс", "Есть трубки 22": a question or a
    # request without a question mark.
    first = re.split(r"[\s,.!]+", t.lower(), maxsplit=1)[0]
    return bool(re.fullmatch(r"\w{3,}(ете|ите|ьте)|есть|имеется|бар", first))


def words_to_digits(text: str, number_words: dict[str, str]) -> str:
    """"сто метров" -> "100 метров"; only whole words are replaced."""
    def repl(m: re.Match[str]) -> str:
        return number_words.get(m.group(0).lower(), m.group(0))
    pattern = r"(?<!\w)(" + "|".join(sorted(map(re.escape, number_words), key=len, reverse=True)) + r")(?!\w)"
    return re.sub(pattern, repl, text, flags=re.IGNORECASE)
