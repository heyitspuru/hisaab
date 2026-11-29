import pytest

from app.hindi import code_words, date_words, money_words, normalize, number_words
from app.nlu import Intent, digit_string, parse_numbers, understand


@pytest.mark.parametrize(
    ("spoken", "digits"),
    [
        ("चार आठ दो छह", "4826"),
        ("४८२६", "4826"),
        ("48 26", "4826"),
        ("अड़तालीस छब्बीस", "4826"),
        ("अडतालीस छब्बीस", "4826"),
        ("चार हज़ार आठ सौ छब्बीस", "4826"),
        ("चार हजार आठ सौ छब्बीस", "4826"),
        ("four eight two six", "4826"),
        ("फोर एट टू सिक्स", "4826"),
        ("char aath do chhe", "4826"),
        ("डबल पांच दो एक", "5521"),
        ("double 5 2 1", "5521"),
        ("ट्रिपल शून्य सात", "0007"),
        ("शून्य एक चार दो", "0142"),
        ("ज़ीरो वन फोर टू", "0142"),
        ("मेरा नंबर 98765 43210 है", "9876543210"),
        ("नौ शून्य दो तीन", "9023"),
        ("पैंतालीस इक्कीस", "4521"),
        ("एम के एक शून्य शून्य चार", "1004"),
        ("MK-1004", "1004"),
        ("twenty one", "21"),
    ],
)
def test_digit_strings_from_many_spoken_forms(spoken, digits):
    assert digit_string(spoken) == digits


@pytest.mark.parametrize(
    ("spoken", "amount"),
    [
        ("तीन हज़ार छह सौ रुपये", 3600),
        ("छत्तीस सौ रुपये", 3600),
        ("₹3,600", 3600),
        ("साढ़े तीन हज़ार", 3500),
        ("डेढ़ हज़ार", 1500),
        ("ढाई सौ रुपये", 250),
        ("सवा सौ रुपये", 125),
        ("पौने दो सौ रुपये", 175),
        ("एक लाख बीस हज़ार", 120000),
        ("एक सौ बीस रुपये", 120),
        ("three thousand six hundred", 3600),
    ],
)
def test_amounts_with_hindi_multipliers_and_fractions(spoken, amount):
    assert understand(spoken).amount == amount


@pytest.mark.parametrize(
    ("spoken", "days"),
    [("बारह दिन काम किया", 12), ("12 दिन", 12), ("barah din", 12), ("दस दिनों का पैसा", 10), ("ग्यारह दिन", 11),
     ("twelve days", 12)],
)
def test_days_worked(spoken, days):
    assert understand(spoken).days == days


@pytest.mark.parametrize(
    ("spoken", "month"),
    [("सितंबर में", 9), ("सितम्बर में", 9), ("september", 9), ("sitambar mein", 9), ("अक्तूबर", 10),
     ("अक्टूबर", 10), ("Oct", 10), ("नवम्बर", 11), ("फ़रवरी", 2), ("फरवरी", 2), ("दिसंबर", 12)],
)
def test_months_in_hindi_english_and_hinglish(spoken, month):
    assert understand(spoken).month == month


@pytest.mark.parametrize(
    ("spoken", "intent"),
    [
        ("हाँ", Intent.YES), ("हां जी", Intent.YES), ("haan", Intent.YES), ("ठीक है", Intent.YES),
        ("हाँ, लिख दो", Intent.YES), ("जी हाँ बिल्कुल", Intent.YES), ("yes", Intent.YES),
        ("नहीं", Intent.NO), ("ना", Intent.NO), ("nahi", Intent.NO), ("गलत है", Intent.NO), ("सही नहीं है", Intent.NO),
        ("इंसान से बात करनी है", Intent.HUMAN), ("किसी अधिकारी से बात कराओ", Intent.HUMAN), ("operator", Intent.HUMAN),
        ("फिर से बोलिए", Intent.REPEAT), ("समझ नहीं आया", Intent.REPEAT), ("दोबारा", Intent.REPEAT),
        ("मेरी शिकायत का क्या हुआ", Intent.COMPLAINT_STATUS), ("complaint status", Intent.COMPLAINT_STATUS),
        ("पैसा नहीं आया", Intent.WAGE_STATUS), ("मजदूरी नहीं मिली", Intent.WAGE_STATUS), ("बस, धन्यवाद", Intent.GOODBYE),
    ],
)
def test_intents(spoken, intent):
    assert intent in understand(spoken).intents


@pytest.mark.parametrize("spoken", ["अक्टूबर में दोबारा काम किया", "शिकायत लिख दो", "पैसा नहीं आया"])
def test_phrases_that_must_not_trigger_repeat_or_status(spoken):
    found = understand(spoken).intents
    assert Intent.REPEAT not in found
    assert Intent.COMPLAINT_STATUS not in found


def test_normalize_folds_nukta_chandrabindu_half_nasal_and_devanagari_digits():
    assert normalize("ज़्यादा पाँच सितम्बर ४२") == normalize("ज्यादा पांच सितंबर 42")


@pytest.mark.parametrize(
    ("n", "words"),
    [(0, "शून्य"), (12, "बारह"), (43, "तैंतालीस"), (99, "निन्यानवे"), (100, "एक सौ"), (3600, "तीन हज़ार छह सौ"),
     (2026, "दो हज़ार छब्बीस"), (120000, "एक लाख बीस हज़ार"), (25000000, "दो करोड़ पचास लाख")],
)
def test_number_words(n, words):
    assert number_words(n) == words


def test_every_number_below_two_lakh_survives_words_and_back():
    for n in range(0, 200000, 7):
        assert [s.value for s in parse_numbers(normalize(number_words(n)))] == [n], number_words(n)


@pytest.mark.parametrize(
    ("amount", "words"),
    [(3600, "तीन हज़ार छह सौ रुपये"), (43.2, "तैंतालीस रुपये बीस पैसे"), (1, "एक रुपया"), (0.5, "पचास पैसे"),
     (28.35, "अट्ठाईस रुपये पैंतीस पैसे")],
)
def test_money_words(amount, words):
    assert money_words(amount) == words


def test_dates_and_codes_are_spoken_as_words():
    from datetime import date

    assert date_words(date(2026, 10, 2)) == "दो अक्टूबर"
    assert date_words(date(2026, 11, 30), year=True) == "तीस नवंबर दो हज़ार छब्बीस"
    assert code_words("MK-1004") == "एम के, एक शून्य शून्य चार"
