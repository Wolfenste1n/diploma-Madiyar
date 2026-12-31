"""One spelling for what customers type in a hurry: Latin letters instead of Cyrillic ("skolko stoit", "kelesi aptada"),
Kazakh without its own letters ("сарсенбиге", "5 кантарга"), a phone number in words.

The rules, the model and the card then read ordinary Russian or Kazakh, and no rule needs three spellings.
"""

from __future__ import annotations

import re
from functools import lru_cache

from leadagent.core import textutil

# ------------------------------------------------------------------ Latin letters
# Words that show that the message is Russian or Kazakh, not English or a brand name ("Logicroof V-RP 1.5").
_LATIN_SURE = re.compile(
    r"(?i)(?<![\w@.])(?:nado|nuzh\w+|skol'?ko|stoit|spasibo|zdra\w+|privet|nedel\w+|listov|lista|rulon\w*|pach\w+|upakov\w+|kupit'?|zavtra|segodn\w+|dostav\w+"
    r"|skidk\w+|krysh\w+|utepl\w+|minvat\w*|membran[auy]|mastik\w*|voz'?mu|verno|pravil'?no|sal[ea]m\w*|kerek|qansha|kansha|qancha|bagas\w+|ra[qkh]+met|kelesi"
    r"|apta\w*|q[ay]b[yi]rg\w+|shat[yi]r\w*|durys|d[uo]r[iy]s|qaptama|paraq|zhoq|joq|jok|aidan|keiin|jetk\w+|zhetk\w+|bere\w*siz\w*|magan|emes|tabys\w*|aqsha\w*|menedj\w+|adammen|habarlas\w+|s[oö]ile\w+|joqsiz\w*|otyr\w*|jazai\w+|bastad\w+|zhaqs\w+|penopleks|tsena|cena|pochem|dlya)(?!\w)")
_LATIN_KAZAKH = re.compile(r"(?i)(?<![\w@.])(?:sal[ea]m\w*|kerek|[qk]ansha|bagas\w+|kelesi|apta\w*|bar\s*ma|beresiz\w*|jetki\w+|zhetki\w+|ma[gğ]an|emes|aidan|keiin|r[ae][qkh]+met|durys|j[ao][qk]\w*)(?!\w)")
_LATIN_PRODUCTS = {"epp": "эпп", "ekp": "экп", "pvh": "пвх", "pvx": "пвх", "tehnoelast": "техноэласт", "technoelast": "техноэласт", "uniflex": "унифлекс", "bipol": "биполь",
                   "bipol'": "биполь", "roklait": "роклайт", "roklayt": "роклайт", "rocklight": "роклайт", "geotekstil": "геотекстиль", "geotekstil'": "геотекстиль", "penopleks": "пеноплекс"}
_LATIN_SHORT = {"ne", "znayu", "znaiu", "znaju", "bez", "ponyatiya", "hz", "bilmeimin", "bilmeymin", "da", "net", "ia", "iya", "est", "est'", "bar", "ma", "na", "i", "po", "mne", "nam", "eto", "tak", "zhok"}
_PAIRS = [("shch", "щ"), ("zh", "ж"), ("kh", "х"), ("ch", "ч"), ("sh", "ш"), ("ts", "ц"), ("yu", "ю"), ("ya", "я"), ("yo", "ё"), ("ye", "е"), ("ia", "ия")]
_LETTERS = dict(zip("abcdefghijklmnopqrstuvwxz", ["а", "б", "к", "д", "е", "ф", "г", "х", "и", "ж", "к", "л", "м", "н", "о", "п", "қ", "р", "с", "т", "у", "в",
                                                  "в", "кс", "з"], strict=True))


def _latin_word(word: str, kazakh: bool = False) -> str:
    low = word.lower().replace("’", "'")
    if low in ("ia", "iya"):
        return "иә"
    if low in _LATIN_PRODUCTS:
        return _LATIN_PRODUCTS[low]
    kazakh = kazakh or "q" in low
    if kazakh:
        low = low.replace("w", "sh")  # "kuwti"
    for pair, letter in _PAIRS:
        low = low.replace(pair, letter)
    out = ""
    for ch in low:
        after_vowel = out[-1:] in tuple("аеёиоуыэюя")
        if ch == "y":
            out += "й" if after_vowel else "ы"
        elif ch == "i" and (after_vowel and kazakh or out[-1:] in ("а", "е") and out[-1:]):
            out += "й"  # "Maiqudyq"
        elif ch == "'":
            out += "ь" if out else ""
        else:
            out += _LETTERS.get(ch, ch)
    out = re.sub(r"(?<=[аеиоу])и$", "й", out)  # "Sergei"
    return out[:1].upper() + out[1:] if word[:1].isupper() else out


# Words about time in the forms customers use. There are few of them, so a typing error in Latin letters can be
# corrected safely: "sleduyushei", "sledushey", "sleduyuschei" are all "следующей".
_TIME_TEXT = ("следующей следующий следующая следующую следующем неделе недели неделю неделя неделей неделька недельку послезавтра завтра сегодня месяце месяца месяцев "
               "январе января январь феврале февраля февраль марте марта март апреле апреля апрель мае мая май июне июня июнь июле июля июль августе августа август "
               "сентябре сентября сентябрь октябре октября октябрь ноябре ноября ноябрь декабре декабря декабрь понедельник понедельнику вторник вторнику среду среды среде "
               "четверг четвергу пятницу пятницы пятнице субботу субботы субботе воскресенье воскресенью выходные выходным выходных срочно начале середине конце праздников праздники "
               "келесі аптада аптаға аптаның апта ертең бүгін дүйсенбі дүйсенбіге сейсенбі сейсенбіге сәрсенбі сәрсенбіге бейсенбі бейсенбіге жексенбі жексенбіге "
               "қаңтарда қаңтарға ақпанда ақпанға наурызда наурызға сәуірде сәуірге мамырда мамырға маусымда қыркүйекте қыркүйекке қарашада желтоқсанда желтоқсанға дейін кейін")
_TIME_WORDS = _TIME_TEXT.split()
_SOUNDS = str.maketrans({"щ": "ш", "й": "и", "ы": "и", "э": "е", "ё": "е", "ю": "у", "я": "а", "ь": None, "ъ": None, "қ": "к", "ғ": "г", "ә": "а", "ө": "о", "ұ": "у",
                         "ү": "у", "і": "и", "ң": "н", "һ": "х"})


def _sound(word: str) -> str:
    """The word without the differences that Latin letters do not show: "следующей" and "следуюшеи" -> "следуушеи"."""
    sound = word.lower().translate(_SOUNDS)
    return re.sub(r"и(?=[ауе])", "", sound) if len(word) >= 6 else sound  # "сегодния", but "Майя" is not "мая"


_TIME_SOUNDS = [(_sound(w), w) for w in _TIME_WORDS]
_TIME_EXACT = {sound: w for sound, w in reversed(_TIME_SOUNDS)}


def _distance(a: str, b: str) -> int:
    row = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        prev, row[0] = row[0], i
        for j, cb in enumerate(b, 1):
            prev, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, prev + (ca != cb))
    return row[-1]


# Ordinary words that differ from a word about time by one or two letters.
_NOT_TIME_TEXT = ("прочно сочно входные входных входным выводные выводных выводным выгодные выгодных выгодным начали начала начало четверть четвертый ангара "
                  "ангаре анкара анкаре авария среди средине завтрак наталье наталья накале менять меняться месяцы келесіз келесізбе келесіздер надели сделали "
                  "модели праведники пряники урядники наделе бесятся медиация январка")
_NOT_TIME = frozenset(_sound(w) for w in _NOT_TIME_TEXT.split())


@lru_cache(maxsize=4096)
def time_word(word: str) -> str:
    """A word about time as it is spelt, or the word unchanged. One wrong letter is allowed from six letters on, two from
    nine; shorter words must sound the same, so "Marat" is not "март"."""
    sound = _sound(word)
    if sound in _TIME_EXACT:
        return _TIME_EXACT[sound]
    if sound in _NOT_TIME or re.match(r"(?i)келе(?:д|м|с[іи]з|т[іи]н)", word):
        return word  # "балконга келеди ме": suits or comes, not "келесі"
    best = min(((_distance(sound, s), w) for s, w in _TIME_SOUNDS if len(s) >= 6 and abs(len(s) - len(sound)) <= 2
                and _distance(sound, s) <= (2 if len(s) >= 9 else 1)), default=None, key=lambda found: found[0])
    return best[1] if best else word


def as_written(name: str, texts: list[str]) -> str:
    """The name in the letters of the customer: "Даулет" back to "Daulet" when he typed it so."""
    typed = {_latin_word(w, k): w for t in texts for w in re.findall(r"(?<![\w@.])[A-Z][a-z']{2,}(?![\w@])", t) for k in (True, False)}
    return " ".join(typed.get(part, part) for part in name.split())


def typed_in_latin(text: str) -> bool:
    """True for "penoplex 50 nado" and "ia, durys"; False for English, for brand names and for ordinary text."""
    if re.search(r"[а-яёәғқңөұүһі]", text or "", re.IGNORECASE):
        return False
    words = re.findall(r"[a-z']+", (text or "").lower())
    return bool(_LATIN_SURE.search(text or "")) or bool(set(words) & _LATIN_PRODUCTS.keys()) or (0 < len(words) <= 3 and all(w in _LATIN_SHORT for w in words))


def from_latin(text: str, keep: set[str] | frozenset[str] = frozenset()) -> str:
    """The message in Cyrillic letters. keep: brand words of the price list that stay as they are ("carbon", "logicroof");
    sizes ("50mm"), addresses and links stay too."""
    kazakh = bool(_LATIN_KAZAKH.search(text))
    mixed = bool(re.search(r"[а-яёәғқңөұүһі]", text, re.IGNORECASE))

    def word(w: re.Match[str]) -> str:
        said = w.group(0)
        if said.lower() in keep or (mixed and not _LATIN_SURE.fullmatch(said)):
            return said  # "маған Carbon ECO керек": only words known for sure are changed in a mixed message
        read = _latin_word(said, kazakh)
        right = time_word(read)
        return read if right == read.lower() else right.capitalize() if said[:1].isupper() else right

    def chunk(m: re.Match[str]) -> str:
        part = m.group(0)
        if re.search(r"[@/]|\w\.\w|\d", part):
            return part
        return re.sub(r"[A-Za-z][A-Za-z'’]*", word, part)
    return re.sub(r"\S+", chunk, text)


# ------------------------------------------------------------------ Kazakh letters
# Beginning of the word as it is typed -> as it is spelt. Only words that Russian does not have.
_KAZAKH = {
    "кантар": "қаңтар", "қантар": "қаңтар", "акпан": "ақпан", "сауир": "сәуір", "шилде": "шілде", "кыркуйек": "қыркүйек", "желтоксан": "желтоқсан",
    "дуйсенби": "дүйсенбі", "сейсенби": "сейсенбі", "сарсенби": "сәрсенбі", "сәрсенби": "сәрсенбі", "бейсенби": "бейсенбі", "жексенби": "жексенбі",
    "сенбиге": "сенбіге", "сенбиде": "сенбіде", "сенби ": "сенбі ", "дейин": "дейін", "кейин": "кейін", "келеси": "келесі", "ертен": "ертең", "бугин": "бүгін",
    "елулик": "елулік", "отыздык": "отыздық", "жуздик": "жүздік", "кырык": "қырық", "жетпис": "жетпіс", "токсан": "тоқсан", "сегиз": "сегіз", "тогыз": "тоғыз",
    "аидан": "айдан", "кеиин": "кейін", "кейн": "кейін", "еки": "екі", "екы": "екі", "биринши": "бірінші", "кыркуйе": "қыркүйе", "бейсенбы": "бейсенбі", "алып кетем": "алып кетем", "жиырма": "жиырма", "парак": "парақ", "каптама": "қаптама", "аягы": "аяғы", "ортасы": "ортасы", "керек емес": "керек емес",
}
_KAZAKH_RE = re.compile(r"(?i)(?<!\w)(" + "|".join(sorted(map(re.escape, _KAZAKH), key=len, reverse=True)) + r")")
_WHOLE_WORDS = {"уш": "үш", "жуз": "жүз", "бир": "бір", "жети": "жеті", "сенби": "сенбі", "жок": "жоқ", "ия": "иә"}
_ORDINAL_KK = {"бірінші": 1, "екінші": 2, "үшінші": 3, "төртінші": 4, "бесінші": 5, "алтыншы": 6, "жетінші": 7, "сегізінші": 8, "тоғызыншы": 9, "оныншы": 10,
               "жиырмасыншы": 20, "отызыншы": 30}
_TENS_KK = {"он": 10, "жиырма": 20, "отыз": 30}
_MONTH_KK = r"(?:қаңтар|ақпан|наурыз|сәуір|мамыр|маусым|шілде|тамыз|қыркүйек|қазан|қараша|желтоқсан)"


def kazakh_letters(text: str) -> str:
    """"сарсенбиге" -> "сәрсенбіге", "жиырма бес парак" -> "жиырма бес парақ", "отызыншы желтоқсан" -> "30 желтоқсан"."""
    def stem(m: re.Match[str]) -> str:
        said = m.group(1)
        right = _KAZAKH[said.lower()]
        return right[:1].upper() + right[1:] if said[:1].isupper() else right
    out = _KAZAKH_RE.sub(stem, text)
    if re.search(r"(?i)[әғқңөұүһі]|(?<!\w)(?:керек|дана|шелек|рулон|апта|алайын|аламын|пачка|емес)", out):
        out = re.sub(r"(?i)(?<!\w)(" + "|".join(_WHOLE_WORDS) + r")(?!\w)",
                     lambda m: _WHOLE_WORDS[m.group(1).lower()].capitalize() if m.group(1)[0].isupper() else _WHOLE_WORDS[m.group(1).lower()], out)

    def ordinal(m: re.Match[str]) -> str:
        return str(_TENS_KK.get((m.group(1) or "").strip().lower(), 0) + _ORDINAL_KK[m.group(2).lower()]) + m.group(3)
    return re.sub(rf"(?i)(?<!\w)((?:он|жиырма|отыз)\s+)?({'|'.join(_ORDINAL_KK)})(\s+{_MONTH_KK})", ordinal, out)


# How each Kazakh letter is typed on a Russian keyboard. In open Kazakh texts from social media 22-32% of these letters are replaced.
_TYPED = {"қ": "қк", "ғ": "ғг", "ә": "әа", "ө": "өо", "ұ": "ұүу", "ү": "үұу", "і": "іиы", "ң": "ңн", "һ": "һх"}


def kazakh_tolerant(pattern: str) -> str:
    """A regular expression that also finds the word typed without Kazakh letters: "қанша" -> "[қк]анша"."""
    if not re.search(r"[әғқңөұүһі]", pattern, re.IGNORECASE):
        return pattern
    out, inside, i = "", False, 0
    while i < len(pattern):
        ch = pattern[i]
        if ch == "\\":
            out, i = out + pattern[i:i + 2], i + 2
            continue
        if ch == "[" and not inside:
            inside = True
        elif ch == "]" and inside:
            inside = False
        letters = _TYPED.get(ch.lower())
        out += ch if letters is None else letters if inside else f"[{letters}]"
        i += 1
    return out


# ------------------------------------------------------------------ a phone number in words
_UNITS = {"ноль": 0, "нуль": 0, "один": 1, "одна": 1, "два": 2, "две": 2, "три": 3, "четыре": 4, "пять": 5, "шесть": 6, "семь": 7, "восемь": 8, "девять": 9}
_TEENS = {"десять": 10, "одиннадцать": 11, "двенадцать": 12, "тринадцать": 13, "четырнадцать": 14, "пятнадцать": 15, "шестнадцать": 16, "семнадцать": 17,
          "восемнадцать": 18, "девятнадцать": 19}
_TENS = {"двадцать": 20, "тридцать": 30, "сорок": 40, "пятьдесят": 50, "шестьдесят": 60, "семьдесят": 70, "восемьдесят": 80, "девяносто": 90}
_HUNDREDS = {"сто": 100, "двести": 200, "триста": 300, "четыреста": 400, "пятьсот": 500, "шестьсот": 600, "семьсот": 700, "восемьсот": 800, "девятьсот": 900}
_ANY_NUMBER = {**_UNITS, **_TEENS, **_TENS, **_HUNDREDS}
_SPOKEN_RE = re.compile(r"(?i)(?<!\w)(?:" + "|".join(sorted(_ANY_NUMBER, key=len, reverse=True)) + r")(?:[\s,-]+(?:"
                        + "|".join(sorted(_ANY_NUMBER, key=len, reverse=True)) + r")){4,}(?!\w)")


def phone_in_words(text: str) -> str:
    """"восемь семьсот один сто двадцать три сорок пять шестьдесят семь" -> "87011234567"; other text is not changed."""
    def digits(m: re.Match[str]) -> str:
        groups: list[int] = []
        room = 1  # the next word must be smaller than this to belong to the same group
        for word in re.findall(r"[а-я]+", m.group(0).lower()):
            value = _ANY_NUMBER[word]
            if groups and 0 < value < room:
                groups[-1] += value
            else:
                groups.append(value)
            room = 100 if value >= 100 else 10 if value >= 20 else 1
        number = "".join(map(str, groups))
        return number if re.fullmatch(r"[78]7\d{9}", number) else m.group(0)
    return _SPOKEN_RE.sub(digits, text.replace("ё", "е")) if _SPOKEN_RE.search(text) else text


# "Aстана", "пеноплекc": a Latin letter that looks like the Cyrillic one inside a Cyrillic word.
_LOOKALIKE = str.maketrans("AaBEeKkMHOoPpCcTXxyi", "АаВЕеКкМНОоРрСсТХхуі")
_LOOKALIKE_RE = re.compile(r"(?<![\w@.])(?=[^\W\d_]*[а-яёәғқңөұүһі])(?=[^\W\d_]*[A-Za-z])[а-яёәғқңөұүһіAaBEeKkMHOoPpCcTXxyi]{3,}(?!\w)", re.IGNORECASE)
_HALF_RE = re.compile(r"(?i)(?<!\w)(бір|бир|екі|еки|үш|уш|төрт|торт|бес|алты|жеті|он|\d{1,3})\s+жарым(?!\w)")
_HALVES = {"бір": 1, "бир": 1, "екі": 2, "еки": 2, "үш": 3, "уш": 3, "төрт": 4, "торт": 4, "бес": 5, "алты": 6, "жеті": 7, "он": 10}


def halves(text: str) -> str:
    """"бір жарым куб", "полтора куба" -> "1,5 куб"."""
    out = _HALF_RE.sub(lambda m: f"{_HALVES.get(m.group(1).lower(), m.group(1))},5", text)
    out = re.sub(r"(?i)(?<!\w)(?:полтор[аы]|полторашк\w*)(?=\s+(?:куб|м3|м³|тонн|рулон|пач|упаков|метр|литр|мм|миллим))", "1,5", out)
    return re.sub(r"(?i)(?<!\w)(?:жарты|пол-?)\s*(?=(?:куб|рулон|пач|тонн|қаптам|упаков))", "0,5 ", out)


_SIZE_WORDS = {**{w: str(n) for w, n in _ANY_NUMBER.items()}, "бір": "1", "екі": "2", "үш": "3", "төрт": "4", "бес": "5", "алты": "6", "жеті": "7", "сегіз": "8", "тоғыз": "9",
               "он": "10", "жиырма": "20", "отыз": "30", "қырық": "40", "елу": "50", "алпыс": "60", "жетпіс": "70", "сексен": "80", "тоқсан": "90", "жүз": "100",
               "екы": "2", "еки": "2", "уш": "3", "кырык": "40", "жетпис": "70", "токсан": "90", "жуз": "100"}
_SIZE_IN_WORDS_RE = re.compile(r"(?i)(?<!\w)((?:(?:" + "|".join(sorted(_SIZE_WORDS, key=len, reverse=True)) + r")\s+){1,3})(мм|мил+им\w*|см|сантим\w*)(?!\w)")


def sizes_in_words(text: str) -> str:
    """"сто миллиметров" -> "100 мм", "елу миллиметр" -> "50 мм"."""
    out = _SIZE_IN_WORDS_RE.sub(lambda m: f"{textutil.words_to_digits(m.group(1).strip(), _SIZE_WORDS)} {m.group(2)}", text)
    return re.sub(r"(?i)(?<=\d)(\s*)мил+им\w*", r"\1мм", out)


def readable(text: str, latin: bool = False, keep: set[str] | frozenset[str] = frozenset()) -> str:
    """The message as the rules read it. latin: the customer has already written in Latin letters in this dialogue."""
    text = re.sub(r"^\s*(?:ДД|дд|Дд)(?=[\s!,.])", "Добрый день", text)
    text = _LOOKALIKE_RE.sub(lambda m: m.group(0).translate(_LOOKALIKE), text)
    if re.search(r"[а-яё]", text, re.IGNORECASE) and _LATIN_SURE.search(text):
        text = from_latin(text, keep)
    out = from_latin(text, keep) if typed_in_latin(text) or (latin and not re.search(r"[а-яёәғқңөұүһі]", text, re.IGNORECASE)) else text
    out = re.sub(r"(?i)(?<=\d)(\s*)mm(?!\w)", r"\1мм", out)  # "50mm"
    return phone_in_words(sizes_in_words(halves(kazakh_letters(out))))


# ------------------------------------------------------------------ "73, а не 37"
_N = r"(\d+(?:[.,]\d+)?)"
_INSTEAD = [(re.compile(rf"(?i)(?<![\d.,]){_N}(?:-?\w{{1,3}})?\s*,?\s*а\s+не\s+{_N}"), True),
            (re.compile(rf"(?i)(?<!\w)не\s+{_N}(?:-?\w{{1,3}})?\s*,?\s*а\s+{_N}"), False),
            (re.compile(rf"(?i)(?<![\d.,]){_N}\s+емес\s*,?\s*{_N}"), False)]


def replaced_number(text: str) -> tuple[str, str] | None:
    """(old, new) from "в конце 73, а не 37", "не 100, а 150 квадратов", "705 емес 775"."""
    for pattern, new_first in _INSTEAD:
        m = pattern.search(text)
        if m:
            return (m.group(2), m.group(1)) if new_first else (m.group(1), m.group(2))
    return None


def phone_with(phone: str, old: str, new: str, text: str) -> str:
    """The number with a part of it corrected, or "" when it is not clear which part is meant."""
    body = phone.removeprefix("+7")
    if len(old) != len(new) or not 1 < len(old) < 8 or old not in body:
        return ""
    if re.search(r"(?i)в\s+конце|последн|соңы", text):
        return f"+7{body[:-len(old)]}{new}" if body.endswith(old) else ""
    if body.startswith(old) and (len(old) == 3 or body.count(old) == 1):
        return f"+7{new}{body[len(old):]}"
    return f"+7{body.replace(old, new)}" if body.count(old) == 1 else ""
