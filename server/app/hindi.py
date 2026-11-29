import re
import unicodedata
from datetime import date

UNITS = (
    "शून्य एक दो तीन चार पाँच छह सात आठ नौ दस "
    "ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस बीस "
    "इक्कीस बाईस तेईस चौबीस पच्चीस छब्बीस सत्ताईस अट्ठाईस उनतीस तीस "
    "इकतीस बत्तीस तैंतीस चौंतीस पैंतीस छत्तीस सैंतीस अड़तीस उनतालीस चालीस "
    "इकतालीस बयालीस तैंतालीस चवालीस पैंतालीस छियालीस सैंतालीस अड़तालीस उनचास पचास "
    "इक्यावन बावन तिरपन चौवन पचपन छप्पन सत्तावन अट्ठावन उनसठ साठ "
    "इकसठ बासठ तिरसठ चौंसठ पैंसठ छियासठ सड़सठ अड़सठ उनहत्तर सत्तर "
    "इकहत्तर बहत्तर तिहत्तर चौहत्तर पचहत्तर छिहत्तर सतहत्तर अठहत्तर उन्यासी अस्सी "
    "इक्यासी बयासी तिरासी चौरासी पचासी छियासी सत्तासी अट्ठासी नवासी नब्बे "
    "इक्यानवे बानवे तिरानवे चौरानवे पंचानवे छियानवे सत्तानवे अट्ठानवे निन्यानवे"
).split()

MONTHS_HI = ["जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"]
MONTHS_EN = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

LETTERS_HI = {
    "A": "ए", "B": "बी", "C": "सी", "D": "डी", "E": "ई", "F": "एफ़", "G": "जी", "H": "एच", "I": "आई",
    "J": "जे", "K": "के", "L": "एल", "M": "एम", "N": "एन", "O": "ओ", "P": "पी", "Q": "क्यू", "R": "आर",
    "S": "एस", "T": "टी", "U": "यू", "V": "वी", "W": "डब्ल्यू", "X": "एक्स", "Y": "वाई", "Z": "ज़ेड",
}

_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
_HALF_NASAL = re.compile(r"[नमणङञ]्(?=[क-ह])")
_DIGIT_COMMA = re.compile(r"(?<=\d),(?=\d)")
_NON_WORD = re.compile(r"[^\w\u0900-\u0963\u0966-\u097f\s.]")


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFD", text.translate(_DEVANAGARI_DIGITS))
    text = text.replace("़", "").replace("ँ", "ं")
    text = unicodedata.normalize("NFC", text).lower()
    text = _HALF_NASAL.sub("ं", text)
    text = _DIGIT_COMMA.sub("", text)
    text = text.replace("₹", " ")
    text = _NON_WORD.sub(" ", text)
    text = re.sub(r"(?<!\d)\.|\.(?!\d)", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def number_words(n: int) -> str:
    if n < 0:
        raise ValueError("negative")
    if n < 100:
        return UNITS[n]
    parts: list[str] = []
    for size, name in ((10_000_000, "करोड़"), (100_000, "लाख"), (1000, "हज़ार"), (100, "सौ")):
        if n >= size:
            parts.append(f"{number_words(n // size)} {name}")
            n %= size
    if n:
        parts.append(UNITS[n])
    return " ".join(parts)


def money_words(amount: float) -> str:
    paise_total = round(amount * 100)
    rupees, paise = divmod(paise_total, 100)
    parts = []
    if rupees:
        parts.append(f"{number_words(rupees)} {'रुपया' if rupees == 1 else 'रुपये'}")
    if paise:
        parts.append(f"{number_words(paise)} पैसे")
    return " ".join(parts) or "शून्य रुपये"


def money_display(amount: float) -> str:
    if round(amount * 100) % 100:
        return f"₹{amount:,.2f}"
    return f"₹{amount:,.0f}"


def date_words(d: date, year: bool = False) -> str:
    text = f"{number_words(d.day)} {MONTHS_HI[d.month - 1]}"
    return f"{text} {number_words(d.year)}" if year else text


def date_display(d: date, year: bool = False) -> str:
    text = f"{d.day} {MONTHS_HI[d.month - 1]}"
    return f"{text} {d.year}" if year else text


def date_en(d: date, year: bool = False) -> str:
    text = f"{d.day} {MONTHS_EN[d.month - 1]}"
    return f"{text} {d.year}" if year else text


def digits_words(digits: str) -> str:
    return " ".join(UNITS[int(ch)] for ch in digits if ch.isdigit())


def code_words(code: str) -> str:
    groups = [g for g in re.split(r"[^A-Za-z0-9]+", code) if g]
    spoken = []
    for g in groups:
        if g.isdigit():
            spoken.append(digits_words(g))
        else:
            spoken.append(" ".join(LETTERS_HI.get(ch.upper(), ch) for ch in g))
    return ", ".join(spoken)
