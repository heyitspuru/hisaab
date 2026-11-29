from dataclasses import dataclass, field
from difflib import SequenceMatcher
from enum import StrEnum

from .hindi import UNITS, normalize


class Intent(StrEnum):
    YES = "yes"
    NO = "no"
    HUMAN = "human"
    REPEAT = "repeat"
    WAGE_STATUS = "wage_status"
    COMPLAINT_STATUS = "complaint_status"
    GOODBYE = "goodbye"


def _vocab(table: dict[str, list[str]]) -> dict[str, float]:
    out: dict[str, float] = {}
    for value, words in table.items():
        for w in words:
            out[normalize(w)] = float(value)
    return out


_UNIT_WORDS: dict[str, float] = {normalize(w): float(i) for i, w in enumerate(UNITS)}
_UNIT_WORDS.update(_vocab({
    "0": ["सुन्न", "ज़ीरो", "जीरो", "zero", "shunya", "shoonya"],
    "1": ["वन", "one", "ek"],
    "2": ["टू", "two", "do"],
    "3": ["थ्री", "three", "teen"],
    "4": ["फोर", "फ़ोर", "four", "char", "chaar"],
    "5": ["फाइव", "फ़ाइव", "five", "panch", "paanch", "paach"],
    "6": ["छः", "छै", "छे", "छ", "सिक्स", "six", "chhah", "chhe", "che", "chah"],
    "7": ["सेवन", "seven", "saat"],
    "8": ["एट", "एइट", "eight", "aath", "aat"],
    "9": ["नाइन", "nine", "nau"],
    "10": ["टेन", "ten", "das"],
    "11": ["इलेवन", "eleven", "gyarah", "gyara"],
    "12": ["ट्वेल्व", "twelve", "barah", "baarah", "bara", "baara"],
    "13": ["थर्टीन", "thirteen", "terah", "tera"],
    "14": ["फोर्टीन", "fourteen", "chaudah", "chauda"],
    "15": ["फिफ्टीन", "fifteen", "pandrah", "pandra", "पन्द्रा", "पंद्रा"],
    "16": ["सिक्सटीन", "sixteen", "solah", "sola"],
    "17": ["सेवनटीन", "seventeen", "satrah", "satra"],
    "18": ["एटीन", "eighteen", "atharah", "athara"],
    "19": ["नाइनटीन", "nineteen", "unnis"],
    "20": ["bees", "bis"],
    "28": ["अठ्ठाईस", "अठाईस"],
    "31": ["इकत्तीस"],
    "33": ["तेंतीस"],
    "43": ["तेंतालीस"],
    "44": ["चौवालीस", "चौआलीस"],
    "53": ["तिरेपन"],
    "54": ["चव्वन"],
    "58": ["अठावन"],
    "67": ["सरसठ"],
    "79": ["उनासी", "उनयासी"],
    "89": ["नव्वासी"],
    "91": ["इक्यानबे"],
    "92": ["बानबे"],
    "95": ["पंचानबे"],
    "99": ["निन्यानबे"],
    "30": ["tees"],
    "40": ["chalis", "chaalis"],
    "50": ["pachas", "pachaas"],
    "60": ["saath"],
    "70": ["sattar"],
    "80": ["assi"],
    "90": ["nabbe"],
}))
_ENGLISH_TENS = _vocab({
    "20": ["ट्वेंटी", "twenty"], "30": ["थर्टी", "thirty"], "40": ["फोर्टी", "forty"], "50": ["फिफ्टी", "fifty"],
    "60": ["सिक्सटी", "sixty"], "70": ["सेवंटी", "seventy"], "80": ["एटी", "eighty"], "90": ["नाइंटी", "ninety"],
})
_HUNDRED = {normalize(w) for w in ["सौ", "sau", "hundred", "हंड्रेड", "हन्ड्रेड"]}
_BIG = _vocab({"1000": ["हज़ार", "hazar", "hazaar", "thousand", "थाउजेंड", "थाउज़ेंड"], "100000": ["लाख", "lakh", "lac"],
               "10000000": ["करोड़", "crore", "karod"]})
_FRACTION_UNITS = _vocab({"1.5": ["डेढ़", "dedh"], "2.5": ["ढाई", "dhai", "dhaai"]})
_FRACTION_PREFIX = _vocab({"0.5": ["साढ़े", "sadhe", "saadhe"], "0.25": ["सवा", "sava", "savaa"], "-0.25": ["पौने", "paune"]})
_REPEATERS = _vocab({"2": ["डबल", "double"], "3": ["ट्रिपल", "triple"]})

_MONTHS = _vocab({
    "1": ["जनवरी", "january", "jan", "janvari", "janwari"],
    "2": ["फ़रवरी", "फरवरी", "february", "feb", "farvari", "farwari"],
    "3": ["मार्च", "march"],
    "4": ["अप्रैल", "अप्रेल", "अप्रील", "april", "apr", "aprail"],
    "5": ["मई", "may", "mai"],
    "6": ["जून", "june", "jun"],
    "7": ["जुलाई", "july", "jul", "julai"],
    "8": ["अगस्त", "august", "aug", "agast"],
    "9": ["सितंबर", "सितम्बर", "सिंतबर", "सेप्टेंबर", "सेप्टेम्बर", "september", "sept", "sep", "sitambar", "sitamber", "sitember"],
    "10": ["अक्टूबर", "अक्तूबर", "ऑक्टोबर", "अक्टूबर", "october", "oct", "aktubar", "aktoobar", "octobar"],
    "11": ["नवंबर", "नवम्बर", "नवेंबर", "नोवेंबर", "november", "nov", "navambar", "navamber"],
    "12": ["दिसंबर", "दिसम्बर", "डिसेंबर", "december", "dec", "disambar", "disamber"],
})

_DAY_WORDS = {normalize(w) for w in ["दिन", "दिनों", "दिनो", "रोज", "din", "dino", "days", "day"]}

WORK_TYPES: list[tuple[list[str], str, str]] = [
    (["तालाब", "तलाब", "पोखर", "पोखरा", "पोखरी", "pond", "talab", "taalab", "pokhar"], "तालाब खुदाई", "pond digging"),
    (["सड़क", "खड़ंजा", "रोड", "sadak", "road"], "सड़क निर्माण", "road construction"),
    (["नाली", "नाला", "naali", "nali", "drain"], "नाली निर्माण", "drain construction"),
    (["मेड़", "मेड़बंदी", "मेढ़", "bund", "med"], "मेड़बंदी", "field bunding"),
    (["पौधा", "पौधे", "पौधारोपण", "वृक्षारोपण", "पेड़", "plantation", "paudha", "paudhe"], "पौधारोपण", "tree planting"),
    (["कुआं", "कुआँ", "कुंआ", "well", "kuan"], "कुआँ खुदाई", "well digging"),
    (["नहर", "nahar", "canal"], "नहर सफ़ाई", "canal cleaning"),
    (["मिट्टी", "मिटटी", "mitti", "earthwork"], "मिट्टी भराई", "earth filling"),
]
_WORK_INDEX = {normalize(word): (hi, en) for words, hi, en in WORK_TYPES for word in words}


def _phrases(*items: str) -> list[str]:
    return [normalize(p) for p in items]


_YES = _phrases("हाँ", "हां", "हा", "हाँजी", "जी", "जी हाँ", "ठीक", "ठीक है", "सही", "सही है", "बिल्कुल", "बिलकुल",
                "ओके", "ok", "okay", "yes", "yeah", "yep", "sure", "correct", "right", "it is me", "speaking",
                "haan", "han", "ha", "haa", "haanji", "ji", "theek", "thik",
                "sahi", "लिख दो", "लिखो", "लिख दीजिए", "लिख दीजिये", "लिखिए", "कर दो", "कर दीजिए", "दर्ज करो",
                "दर्ज कर दो", "likh do", "kar do", "चलेगा", "ज़रूर", "जरूर", "zaroor", "हम्म")
_NO = _phrases("नहीं", "नही", "ना", "मत", "गलत", "ग़लत", "नो", "no", "nahi", "nahin", "nai", "na", "galat",
               "mat", "wrong", "nope", "not", "incorrect")
_HUMAN = _phrases("इंसान", "इन्सान", "ऑपरेटर", "operator", "human", "insaan", "insan", "आदमी से बात",
                  "अधिकारी से बात", "किसी से बात", "व्यक्ति से बात", "मैडम से बात", "साहब से बात", "person",
                  "agent", "aadmi se baat", "kisi se baat")
_REPEAT_ALONE = _phrases("समझ नहीं आया", "समझ नहीं आई", "समझ नहीं आ रहा", "क्या कहा", "क्या बोला", "repeat",
                         "again", "pardon", "say again", "phir se", "dobara", "फिर से", "दोबारा", "दुबारा", "एक बार और")
_REPEAT_VERB = _phrases("बोल", "बोलो", "बोलिए", "बोलिये", "बता", "बताओ", "बताइए", "सुना", "सुनाओ", "सुनाइए", "कहो",
                        "कहिए")
_STATUS_NOUN = _phrases("शिकायत", "कंप्लेंट", "complaint", "shikayat", "शिकायत नंबर")
_STATUS_ASK = _phrases("क्या हुआ", "स्थिति", "स्टेटस", "status", "नंबर", "number", "kya hua", "कहाँ तक", "कहां पहुंची",
                       "what happened")
_WAGE = _phrases("पैसा", "पैसे", "मज़दूरी", "मजदूरी", "मजूरी", "पेमेंट", "भुगतान", "नहीं आया", "नहीं मिला", "paisa",
                 "paise", "payment", "wage", "wages", "money", "paid", "mazdoori", "majdoori", "salary", "रुपया",
                 "रुपये")
_GOODBYE = _phrases("बस", "धन्यवाद", "शुक्रिया", "bye", "thank you", "thanks", "dhanyavad", "shukriya",
                    "कुछ नहीं", "और कुछ नहीं", "kuch nahi", "that's all", "thats all", "nothing else", "goodbye")


_HINDI = _phrases("हिंदी", "हिन्दी", "hindi", "हिंदी में")
_ENGLISH = _phrases("english", "इंग्लिश", "इंगलिश", "अंग्रेजी", "अंग्रेज़ी", "angrezi", "inglish")


def language_choice(norm: str, digits: str) -> str | None:
    if has(norm, _ENGLISH) or digits == "2":
        return "en"
    if has(norm, _HINDI) or digits == "1":
        return "hi"
    return None


def has(norm: str, phrases: list[str]) -> bool:
    padded = f" {norm} "
    return any(f" {p} " in padded for p in phrases)


@dataclass(frozen=True)
class NumberSpan:
    value: float
    digits: str
    start: int
    end: int


def parse_numbers(norm: str) -> list[NumberSpan]:
    tokens = norm.split()
    spans: list[NumberSpan] = []
    total = 0.0
    group: float | None = None
    start: int | None = None
    prev = ""
    fraction = 0.0
    repeat = 1

    def flush(end: int) -> None:
        nonlocal total, group, start, prev
        if start is not None:
            value = total + (group or 0.0)
            spans.append(NumberSpan(value, _digits_of(value), start, end))
        total, group, start, prev = 0.0, None, None, ""

    for i, tok in enumerate(tokens):
        if tok in _REPEATERS:
            flush(i)
            repeat = int(_REPEATERS[tok])
            continue
        if tok.isdigit():
            flush(i)
            for _ in range(repeat):
                spans.append(NumberSpan(float(tok), tok, i, i + 1))
            repeat = 1
            continue
        if tok in _FRACTION_PREFIX:
            flush(i)
            fraction = _FRACTION_PREFIX[tok]
            continue
        unit = _UNIT_WORDS.get(tok, _FRACTION_UNITS.get(tok))
        if tok in _ENGLISH_TENS:
            unit = _ENGLISH_TENS[tok]
        if unit is not None:
            unit += fraction
            fraction = 0.0
            if repeat > 1:
                flush(i)
                for _ in range(repeat):
                    spans.append(NumberSpan(unit, _digits_of(unit), i, i + 1))
                repeat = 1
                continue
            if start is not None and prev == "tens" and group is not None and 0 < unit < 10:
                group += unit
                prev = "unit"
                continue
            if start is not None and prev in ("unit", "tens"):
                flush(i)
            if start is None:
                start = i
            group = unit if prev != "hundred" else (group or 0.0) + unit
            prev = "tens" if tok in _ENGLISH_TENS else "unit"
            continue
        if tok in _HUNDRED:
            start = i if start is None else start
            base = group if group is not None else 1.0 + fraction
            group = base * 100
            fraction = 0.0
            prev = "hundred"
            continue
        if tok in _BIG:
            start = i if start is None else start
            base = group if group is not None else 1.0 + fraction
            total += base * _BIG[tok]
            group = None
            fraction = 0.0
            prev = "big"
            continue
        flush(i)
        fraction = 0.0
        repeat = 1
    flush(len(tokens))
    return spans


def _digits_of(value: float) -> str:
    return str(int(value)) if value == int(value) else ""


def digit_string(text: str) -> str:
    return "".join(s.digits for s in parse_numbers(normalize(text)))


def find_month(norm: str) -> int | None:
    for tok in norm.split():
        if tok in _MONTHS:
            return int(_MONTHS[tok])
    return None


def find_days(norm: str) -> int | None:
    tokens = norm.split()
    for span in parse_numbers(norm):
        if span.end < len(tokens) and tokens[span.end] in _DAY_WORDS and 0 < span.value <= 100:
            return int(span.value)
    return None


def find_amount(norm: str) -> float | None:
    tokens = norm.split()
    for span in parse_numbers(norm):
        after = tokens[span.end] if span.end < len(tokens) else ""
        if after in {"रुपये", "रुपया", "रुपए", "रु", "rupees", "rupaye", "rs"} or span.value >= 100:
            return span.value
    return None


def find_work(norm: str) -> tuple[str, str] | None:
    for tok in norm.split():
        if tok in _WORK_INDEX:
            return _WORK_INDEX[tok]
    return None


def intents(norm: str) -> set[Intent]:
    found: set[Intent] = set()
    tokens = norm.split()
    if has(norm, _NO):
        found.add(Intent.NO)
    elif has(norm, _YES):
        found.add(Intent.YES)
    if has(norm, _HUMAN):
        found.add(Intent.HUMAN)
    if len(tokens) <= 6 and (has(norm, _REPEAT_ALONE) and (len(tokens) <= 2 or has(norm, _REPEAT_VERB))
                             or has(norm, _phrases("समझ नहीं आया", "क्या कहा", "repeat"))):
        found.add(Intent.REPEAT)
    if has(norm, _STATUS_NOUN) and has(norm, _STATUS_ASK) or has(norm, _phrases("स्टेटस", "status", "स्थिति")):
        found.add(Intent.COMPLAINT_STATUS)
    if has(norm, _WAGE):
        found.add(Intent.WAGE_STATUS)
    if has(norm, _GOODBYE):
        found.add(Intent.GOODBYE)
    return found


@dataclass
class Understanding:
    text: str
    norm: str
    intents: set[Intent] = field(default_factory=set)
    digits: str = ""
    month: int | None = None
    days: int | None = None
    amount: float | None = None
    work: tuple[str, str] | None = None


def understand(text: str) -> Understanding:
    norm = normalize(text)
    return Understanding(
        text=text,
        norm=norm,
        intents=intents(norm),
        digits="".join(s.digits for s in parse_numbers(norm)),
        month=find_month(norm),
        days=find_days(norm),
        amount=find_amount(norm),
        work=find_work(norm),
    )


def alias_score(aliases: list[str], norm: str) -> float:
    tokens = norm.split()
    best = 0.0
    for alias in aliases:
        target = normalize(alias)
        width = len(target.split())
        for i in range(len(tokens) - width + 1):
            window = " ".join(tokens[i:i + width])
            best = max(best, SequenceMatcher(None, target, window).ratio())
    return best
