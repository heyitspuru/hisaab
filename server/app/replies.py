import re
from collections.abc import Callable
from datetime import date

from .codes import Stage
from .demo import Payment, Worker
from .hindi import (
    MONTHS_HI,
    code_words,
    date_display,
    date_en,
    date_words,
    money_display,
    money_words,
    number_words,
)
from .law import DEMO_TODAY, enquiry_due, resolution_due
from .models import Complaint, ComplaintState, Draft, Expect, InputMode, Line, Reply

MONTHS_EN = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
             "November", "December"]

Lines = list[tuple[str, str]]


class Display:
    def money(self, x: float) -> str:
        return money_display(x)

    def date(self, d: date, year: bool = False) -> str:
        return date_display(d, year)

    def num(self, n: int) -> str:
        return str(n)

    def code(self, s: str) -> str:
        return s

    def again(self, s: str) -> str:
        return ""


class Speech(Display):
    def money(self, x: float) -> str:
        return money_words(x)

    def date(self, d: date, year: bool = False) -> str:
        return date_words(d, year)

    def num(self, n: int) -> str:
        return number_words(n)

    def code(self, s: str) -> str:
        return code_words(s)

    def again(self, s: str) -> str:
        return f"। फिर से: {code_words(s)}"


DISPLAY, SPEECH = Display(), Speech()


EN_MONTHS = dict(zip(["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], MONTHS_EN))


def en_speech(text: str) -> str:
    def money(m: re.Match) -> str:
        rupees, _, paise = m.group(1).replace(",", "").partition(".")
        spoken = f"{int(rupees):,} rupees"
        return f"{spoken} {int(paise)} paise" if paise and int(paise) else spoken

    text = re.sub(r"₹([\d,]+(?:\.\d+)?)", money, text)
    text = re.sub(r"\b([A-Z]{2})-(\d+)\b", lambda m: " ".join(m.group(1)) + ", " + " ".join(m.group(2)), text)
    return re.sub(r"\b(\d{1,2}) (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\b",
                  lambda m: f"{m.group(1)} {EN_MONTHS[m.group(2)]}", text)


def build(template: Callable[..., Lines], *args, expect: Expect, input: InputMode = InputMode.VOICE,
          end: bool = False, card: dict | None = None) -> Reply:
    shown = template(DISPLAY, *args)
    spoken = template(SPEECH, *args)
    return Reply(
        hi=" ".join(hi for hi, _ in shown),
        en=" ".join(en for _, en in shown),
        lines=[Line(hi=hi, en=en) for hi, en in shown],
        speech=[hi for hi, _ in spoken],
        speech_en=[en_speech(en) for _, en in shown],
        expect=expect,
        input=input,
        end=end,
        card=card,
    )


def language_menu() -> Reply:
    hi = "नमस्ते! हिंदी में बात करने के लिए 'हिंदी' बोलिए, या एक दबाइए।"
    en = "For English, say 'English', or press 2."
    both = [hi, en]
    return Reply(hi=hi, en=en, lines=[Line(hi=hi, en=en)], speech=both, speech_en=both, expect=Expect.LANG)


def language_again(f) -> Lines:
    return [("माफ़ कीजिए, समझ नहीं आया। हिंदी के लिए एक, अंग्रेज़ी के लिए दो।",
             "Sorry, I did not get that. Press 1 for Hindi or 2 for English.")]


TRACK = [("काम", "Work done"), ("आदेश", "Payment order"), ("बैंक", "Sent to bank"), ("खाता", "In account")]

STUCK = {
    Stage.RETURNED: (2, "stuck", "बैंक ने पैसा लौटाया", "The bank returned it"),
    Stage.NO_ATTENDANCE: (0, "stuck", "हाज़िरी दर्ज नहीं हुई", "Attendance was not recorded"),
    Stage.SENT_PENDING: (3, "waiting", "बैंक की ख़बर बाक़ी है", "Waiting for the bank"),
    Stage.CREDITED: (4, "done", "खाते में जमा", "Credited"),
}


def wage_card(p: Payment, resent: bool = False) -> dict:
    stage = p.code.stage
    if stage == Stage.NOT_SENT:
        at, state, hi, en = ((1, "waiting", "भुगतान आदेश नहीं बना", "Payment order not made") if p.fto_signed is None
                             else (2, "waiting", "सरकारी पैसा जारी नहीं हुआ", "Funds not released"))
    else:
        at, state, hi, en = STUCK[stage]
    if resent:
        at, state, hi, en = 3, "waiting", "पैसा फिर भेजा गया", "Payment re-sent"
    dates = [p.closure, p.fto_signed, p.sent, p.credited]
    stops = []
    for i, ((label_hi, label_en), d) in enumerate(zip(TRACK, dates)):
        status = "done" if i < at else state if i == at else "todo"
        when = date_display(d) if d and status != "todo" else ""
        when_en = date_en(d) if d and status != "todo" else ""
        if resent and i == 2:
            status, when, when_en = "done", "आज फिर", "again today"
        stops.append({"hi": label_hi, "en": label_en, "date": when, "date_en": when_en, "state": status})
    return {
        "kind": "wage",
        "amount": money_display(p.amount),
        "days": str(p.days),
        "work_hi": p.work_hi,
        "work_en": p.work_en,
        "stuck_hi": hi,
        "stuck_en": en,
        "tone": "done" if state == "done" else "stuck" if state == "stuck" else "waiting",
        "code": p.code.official.split(":")[0] if p.code.stage == Stage.RETURNED and not resent else "",
        "track": stops,
    }


def draft_card(w: Worker, p: Payment, d: Draft, changed: list[str]) -> dict:
    fields = [
        ("नाम", "Name", w.name_hi, w.name_en, None),
        ("गाँव", "Village", f"{w.village_hi}, {w.block_hi}", f"{w.village_en}, {w.block_en}", None),
        ("काम", "Work", d.work_hi, d.work_en, "work"),
        ("महीना", "Month", MONTHS_HI[d.month - 1], MONTHS_EN[d.month - 1], "month"),
        ("दिन", "Days", str(d.days), str(d.days), "days"),
        ("बकाया", "Unpaid", money_display(p.unpaid), money_display(p.unpaid), None),
        ("कारण", "Reason", p.code.label_hi, p.code.label_en, None),
    ]
    return {
        "kind": "draft",
        "fields": [{"hi": hi, "en": en, "value": v, "value_en": ve, "changed": key in changed}
                   for hi, en, v, ve, key in fields],
    }


def status_card(w: Worker, c: Complaint) -> dict:
    order = [ComplaintState.FILED, ComplaintState.ENQUIRY, ComplaintState.RESENT, ComplaintState.RESOLVED]
    reached = order.index(c.state)
    steps = [("दर्ज", "Filed"), ("जाँच", "Enquiry"), ("पैसा भेजा", "Money sent"), ("समाधान", "Resolved")]
    escalated = c.state != ComplaintState.RESOLVED and DEMO_TODAY > resolution_due(c.filed_on)
    return {
        "kind": "status",
        "no": c.no,
        "name": w.name_hi,
        "name_en": w.name_en,
        "filed": date_display(c.filed_on),
        "filed_en": date_en(c.filed_on),
        "escalated": "yes" if escalated else "",
        "steps": [{"hi": hi, "en": en, "state": "done" if i <= reached else "todo"} for i, (hi, en) in enumerate(steps)],
    }


def acknowledgement_card(w: Worker, c: Complaint) -> dict:
    return {
        "kind": "receipt",
        "no": c.no,
        "date": date_display(c.filed_on, year=True),
        "date_en": date_en(c.filed_on, year=True),
        "officer": f"कार्यक्रम अधिकारी, {w.block_hi} ब्लॉक",
        "officer_en": f"Programme Officer, {w.block_en} block",
        "enquiry": date_display(enquiry_due(c.filed_on)),
        "enquiry_en": date_en(enquiry_due(c.filed_on)),
        "resolution": date_display(resolution_due(c.filed_on)),
        "resolution_en": date_en(resolution_due(c.filed_on)),
    }


def greeting(f) -> Lines:
    return [
        ("नमस्ते, यह मज़दूरी कहाँ हेल्पलाइन है।", "Namaste, this is the Mazdoori Kahan helpline."),
        ("मैं कंप्यूटर सहायक हूँ। यह सरकारी लाइन नहीं, मदद सेवा है।",
         "I am a computer assistant. This is a help service, not a government line."),
        ("आपकी बात लिखी जाएगी। आगे बात करें?", "What you say will be written down. Shall we go on?"),
    ]


def consent_declined(f) -> Lines:
    return [
        ("ठीक है। बिना लिखे हम शिकायत दर्ज नहीं कर सकते।", "All right. We cannot file a complaint without writing it down."),
        ("जब चाहें, फिर मिस्ड कॉल दीजिए। नमस्ते।", "Give a missed call whenever you want. Goodbye."),
    ]


def ask_problem(f) -> Lines:
    return [("धन्यवाद। बताइए, क्या परेशानी है? अपने शब्दों में बोलिए।",
             "Thank you. Tell me the problem in your own words.")]


def problem_heard(f, month: int | None, days: int | None, work: tuple[str, str] | None) -> Lines:
    bits_hi, bits_en = [], []
    if days:
        bits_hi.append(f"{f.num(days)} दिन")
        bits_en.append(f"for {days} days")
    if work:
        bits_hi.append(work[0])
        bits_en.append(f"of {work[1]}" if days else f"for {work[1]}")
    if month:
        bits_hi.insert(0, f"{MONTHS_HI[month - 1]} में" if bits_hi else MONTHS_HI[month - 1])
        bits_en.append(f"in {MONTHS_EN[month - 1]}")
    lines: Lines = []
    if bits_hi:
        lines.append((f"समझ गई: {' '.join(bits_hi)} का पैसा नहीं आया।", f"So your wages {' '.join(bits_en)} have not come."))
    else:
        lines.append(("ठीक है, मैं आपका रिकॉर्ड देखती हूँ।", "All right, I will look up your record."))
    lines.append(("अपना नाम और गाँव बताइए।", "Please tell me your name and village."))
    return lines


def name_again(f) -> Lines:
    return [("नाम समझ नहीं आया। अपना नाम और गाँव फिर से बोलिए, जैसे: मेरा नाम गीता देवी, गाँव नगला खुर्द।",
             "I did not catch the name. Say your name and village again, for example: my name is Geeta Devi, "
             "village Nagla Khurd.")]


def name_fallback(f) -> Lines:
    return [("माफ़ कीजिए, नाम नहीं मिला। जॉब कार्ड के आख़िरी चार अंक दबाइए, या नाम और गाँव लिखिए।",
             "Sorry, I could not find the name. Press the last four digits of your job card, or type your name "
             "and village.")]


def disambiguate(f, count: int) -> Lines:
    return [(f"इस नाम से {f.num(count)} लोग मिले। पहचान के लिए अपने पति या पिता का नाम बताइए।",
             f"{count} people have this name. To tell them apart, say your husband's or father's name.")]


def disambiguate_again(f) -> Lines:
    return [("समझ नहीं आया। अपने पति या पिता का नाम फिर से बोलिए।",
             "I did not catch that. Say your husband's or father's name again.")]


def ask_phone(f, w: Worker) -> Lines:
    return [
        (f"{w.name_hi} जी, गाँव {w.village_hi}।", f"{w.name_en} ji, village {w.village_en}."),
        ("हम कभी ओटीपी, पिन या पूरा आधार नंबर नहीं पूछते। बस अपने फ़ोन नंबर के आख़िरी चार अंक बोलिए।",
         "We never ask for an OTP, a PIN or your full Aadhaar number. Just say the last four digits of your phone "
         "number."),
    ]


def ask_phone_for_status(f) -> Lines:
    return [("शिकायत मिल गई। पक्का करने के लिए, शिकायत करने वाले के फ़ोन नंबर के आख़िरी चार अंक बोलिए।",
             "Found the complaint. To confirm, say the last four digits of the complainant's phone number.")]


def digits_again(f) -> Lines:
    return [("अंक समझ नहीं आए। धीरे-धीरे एक-एक अंक बोलिए, जैसे: एक, दो, तीन, चार।",
             "I did not catch the digits. Say them slowly, one at a time, for example: one, two, three, four.")]


def digits_fallback(f) -> Lines:
    return [("अंक अब भी समझ नहीं आए। नीचे बटन दबाकर चार अंक डालिए।",
             "I still could not catch the digits. Press the four digits on the keypad below.")]


def phone_mismatch(f) -> Lines:
    return [("ये अंक मेल नहीं खाए। एक बार फिर आख़िरी चार अंक बोलिए, या नीचे दबाइए।",
             "Those digits do not match. Say the last four digits once more, or press them below.")]


def phone_failed(f) -> Lines:
    return [
        ("माफ़ कीजिए, अंक मेल नहीं खाए, इसलिए मैं जानकारी नहीं बता सकती।",
         "Sorry, the digits did not match, so I cannot share the details."),
        *handover_lines(f),
    ]


def handover_lines(f) -> Lines:
    return [
        ("मैं आपकी बात हमारे साथी तक पहुँचा रही हूँ। वे इसी नंबर पर आपको फ़ोन करेंगे।",
         "I am passing your call to a colleague. They will call you back on this number."),
        ("अब तक की पूरी बात उनके पास होगी। नमस्ते।", "They will know everything you have told me. Goodbye."),
    ]


def handover(f) -> Lines:
    return [("ठीक है।", "All right."), *handover_lines(f)]


def compensation_line(f, amount: float) -> tuple[str, str]:
    return (f"क़ानून के हिसाब से {f.money(amount)} मुआवज़ा बनता है; मैंने इसे आपकी शिकायत में जोड़ दिया है।",
            f"By law, you are also owed {money_display(amount)} in compensation. I have added it to your complaint.")


def diagnosis_core(f, w: Worker, p: Payment) -> Lines:
    code = p.code
    if code.stage == Stage.CREDITED:
        return [
            (f"{w.name_hi} जी, अच्छी ख़बर है। आपके {f.num(p.days)} दिन के काम के {f.money(p.amount)}, "
             f"{f.date(p.credited)} को आपके {p.bank_hi} खाते में जमा हो गए हैं।",
             f"{w.name_en} ji, good news. Your {money_display(p.amount)} for {p.days} days of work was credited to your "
             f"{p.bank_en} account on {date_en(p.credited)}."),
            (code.fix_hi, code.fix_en),
        ]
    if code.stage == Stage.RETURNED:
        opening = (f"{w.name_hi} जी, आपके {f.num(p.days)} दिन के काम के {f.money(p.amount)}, "
                   f"{f.date(p.sent)} को भेजे गए थे, पर बैंक ने लौटा दिए।",
                   f"{w.name_en} ji, your {money_display(p.amount)} for {p.days} days of work was sent on "
                   f"{date_en(p.sent)}, but the bank returned it.")
    elif code.stage == Stage.SENT_PENDING:
        opening = (f"{w.name_hi} जी, आपके {f.num(p.days)} दिन के काम के {f.money(p.amount)}, "
                   f"{f.date(p.sent)} को भेजे गए हैं।",
                   f"{w.name_en} ji, your {money_display(p.amount)} for {p.days} days of work was sent on "
                   f"{date_en(p.sent)}.")
    elif code.stage == Stage.NO_ATTENDANCE:
        opening = (f"{w.name_hi} जी, {MONTHS_HI[p.work_month - 1]} के आपके {f.num(p.days)} दिन के काम का भुगतान नहीं बना।",
                   f"{w.name_en} ji, no payment was made for your {p.days} days of work in "
                   f"{MONTHS_EN[p.work_month - 1]}.")
    else:
        opening = (f"{w.name_hi} जी, आपके {f.num(p.days)} दिन के काम के {f.money(p.amount)} अभी आपके खाते में "
                   f"नहीं भेजे गए हैं।",
                   f"{w.name_en} ji, your {money_display(p.amount)} for {p.days} days of work has not been sent to your "
                   f"account yet.")
    lines = [opening, (f"कारण: {code.reason_hi}", f"Reason: {code.reason_en}"),
             (f"अब क्या करें: {code.fix_hi}", f"What to do: {code.fix_en}")]
    if p.compensation_act:
        lines.append(compensation_line(f, p.compensation_act))
    return lines


def diagnosis_offer(f, w: Worker, p: Payment) -> Lines:
    return [*diagnosis_core(f, w, p), ("शिकायत लिख दूँ?", "Shall I file a complaint for you?")]


def diagnosis_credited(f, w: Worker, p: Payment) -> Lines:
    return [*diagnosis_core(f, w, p), ("क्या कुछ और जानना है?", "Is there anything else?")]


def diagnosis_existing(f, w: Worker, p: Payment, c: Complaint) -> Lines:
    return [
        *diagnosis_core(f, w, p),
        (f"आपकी शिकायत पहले से दर्ज है, नंबर {f.code(c.no)}।", f"Your complaint is already registered, number {c.no}."),
        *status_lines(f, c),
        ("क्या कुछ और जानना है?", "Is there anything else?"),
    ]


def diagnosis_handover(f, w: Worker, p: Payment) -> Lines:
    return [*diagnosis_core(f, w, p), *handover_lines(f)]


def yesno_again(f) -> Lines:
    return [("माफ़ कीजिए, समझ नहीं आया। 'हाँ' या 'नहीं' बोलिए।", "Sorry, I did not understand. Say yes or no.")]


def yesno_fallback(f) -> Lines:
    return [("समझ नहीं आया। नीचे 'हाँ' या 'नहीं' दबाइए।", "I did not understand. Press yes or no below.")]


def not_filed(f) -> Lines:
    return [("ठीक है, शिकायत नहीं लिखी।", "All right, I have not filed a complaint."), *menu_prompt(f)]


def draft_lines(f, w: Worker, p: Payment, d: Draft) -> Lines:
    lines = [
        (f"नाम: {w.name_hi}, गाँव {w.village_hi}, ब्लॉक {w.block_hi}।",
         f"Name: {w.name_en}, village {w.village_en}, block {w.block_en}."),
        (f"काम: {MONTHS_HI[d.month - 1]} में {f.num(d.days)} दिन {d.work_hi}।",
         f"Work: {d.work_en}, {d.days} days in {MONTHS_EN[d.month - 1]}."),
        (f"बकाया मज़दूरी: {f.money(p.unpaid)}। कारण: {p.code.label_hi}।",
         f"Unpaid wages: {money_display(p.unpaid)}. Reason: {p.code.label_en}."),
    ]
    return lines


def readback(f, w: Worker, p: Payment, d: Draft) -> Lines:
    return [
        ("मैं पढ़कर सुनाती हूँ।", "Let me read it back."),
        *draft_lines(f, w, p, d),
        ("सही है? 'हाँ' बोलिए, या जो ग़लत है वह बोलिए।", "Is it correct? Say yes, or say what is wrong."),
    ]


def ask_correction(f) -> Lines:
    return [("क्या ग़लत है? जैसे: 'दस दिन' या 'महीना सितंबर' बोलिए।",
             "What is wrong? For example, say 'ten days' or 'month September'.")]


def correction_again(f) -> Lines:
    return [("समझ नहीं आया। दिन, महीना या काम में से जो ग़लत है, वह सही बोलिए।",
             "I did not understand. Say the correct days, month or work.")]


def corrected(f, d: Draft, fields: list[str]) -> Lines:
    lines: Lines = []
    if "days" in fields:
        lines.append((f"ठीक किया: अब {f.num(d.days)} दिन।", f"Corrected: now {d.days} days."))
    if "month" in fields:
        lines.append((f"ठीक किया: अब महीना {MONTHS_HI[d.month - 1]}।", f"Corrected: month is now {MONTHS_EN[d.month - 1]}."))
    if "work" in fields:
        lines.append((f"ठीक किया: अब काम {d.work_hi}।", f"Corrected: work is now {d.work_en}."))
    lines.append(("बाक़ी सब वैसा ही है। अब सही है?", "Everything else is unchanged. Is it correct now?"))
    return lines


def acknowledgement(f, w: Worker, c: Complaint) -> Lines:
    enq, res = enquiry_due(c.filed_on), resolution_due(c.filed_on)
    return [
        ("आपकी शिकायत दर्ज हो गई।", "Your complaint is registered."),
        (f"शिकायत नंबर {f.code(c.no)}{f.again(c.no)}।", f"Tracking number {c.no}."),
        (f"तारीख़ {f.date(c.filed_on, year=True)}।", f"Date: {date_en(c.filed_on, year=True)}."),
        (f"शिकायत लेने वाले अधिकारी: कार्यक्रम अधिकारी, {w.block_hi} ब्लॉक।",
         f"Received by: Programme Officer, {w.block_en} block."),
        (f"जाँच सात कामकाजी दिनों में, यानी {f.date(enq)} तक होनी है।",
         f"The enquiry is due within 7 working days, by {date_en(enq)}."),
        (f"समाधान पंद्रह दिनों में, यानी {f.date(res)} तक होना है।", f"Resolution is due within 15 days, by {date_en(res)}."),
        ("जैसे ही आपका पैसा भेजा जाएगा, क्या हम इसी नंबर पर फ़ोन करें?",
         "As soon as your money is sent, may we call you on this number?"),
    ]


def callback_yes(f) -> Lines:
    return [
        ("ठीक है, पैसा भेजते ही हम इसी नंबर पर फ़ोन करेंगे।", "All right, we will call this number as soon as the money is sent."),
        *menu_prompt(f),
    ]


def callback_no(f) -> Lines:
    return [
        ("ठीक है, हम फ़ोन नहीं करेंगे।", "All right, we will not call you."),
        *menu_prompt(f),
    ]


def menu_prompt(f) -> Lines:
    return [("और कुछ? शिकायत की स्थिति जाननी हो तो शिकायत नंबर बोलिए, नहीं तो 'बस' बोलिए।",
             "Anything else? To hear a complaint's status, say its tracking number, or say 'that's all'.")]


def menu_again(f) -> Lines:
    return [("समझ नहीं आया।", "I did not understand."), *menu_prompt(f)]


def ask_complaint_no(f) -> Lines:
    return [("अपना शिकायत नंबर बोलिए। जैसे: एम के, एक शून्य शून्य एक।",
             "Say your tracking number, for example: M K, one zero zero one.")]


def complaint_not_found(f) -> Lines:
    return [("इस नंबर की कोई शिकायत नहीं मिली। नंबर फिर से बोलिए।",
             "No complaint has this number. Say the number again.")]


def complaint_no_fallback(f) -> Lines:
    return [("नंबर अब भी नहीं मिला। नीचे बटन दबाकर शिकायत नंबर के चार अंक डालिए।",
             "Still not found. Press the four digits of the tracking number below.")]


def status_lines(f, c: Complaint) -> Lines:
    enq, res = enquiry_due(c.filed_on), resolution_due(c.filed_on)
    if c.state == ComplaintState.RESOLVED:
        return [("शिकायत का समाधान हो गया है।", "The complaint has been resolved.")]
    if c.state == ComplaintState.RESENT and c.resent_on:
        return [(f"आपका पैसा {f.date(c.resent_on)} को भेजा गया है। पासबुक या बैंक मित्र से देख लीजिए।",
                 f"Your payment was sent on {date_en(c.resent_on)}. Check your passbook, or ask your bank mitra.")]
    if DEMO_TODAY > res:
        return [("पंद्रह दिन बीत गए और समाधान नहीं हुआ, इसलिए नियम के हिसाब से शिकायत अब ज़िला स्तर पर जाएगी।",
                 "15 days have passed without resolution, so under the rules it now goes to the district level.")]
    if c.state == ComplaintState.ENQUIRY:
        return [(f"जाँच शुरू हो गई है। समाधान {f.date(res)} तक होना है।",
                 f"The enquiry has started. Resolution is due by {date_en(res)}.")]
    if DEMO_TODAY > enq:
        return [(f"जाँच {f.date(enq)} तक होनी थी, पर अभी शुरू नहीं हुई। समाधान {f.date(res)} तक होना है।",
                 f"The enquiry was due by {date_en(enq)} but has not started. Resolution is due by {date_en(res)}.")]
    return [(f"अभी जाँच शुरू नहीं हुई है। जाँच {f.date(enq)} तक होनी है।",
             f"The enquiry has not started yet. It is due by {date_en(enq)}.")]


def complaint_status(f, w: Worker, c: Complaint) -> Lines:
    return [
        (f"शिकायत नंबर {f.code(c.no)}, {w.name_hi} जी की, {f.date(c.filed_on)} को दर्ज हुई।",
         f"Tracking number {c.no}, for {w.name_en}, was filed on {date_en(c.filed_on)}."),
        *status_lines(f, c),
        *menu_prompt(f),
    ]


def goodbye(f) -> Lines:
    return [("फ़ोन करने के लिए धन्यवाद। नमस्ते।", "Thank you for calling. Goodbye.")]


def call_over(f) -> Lines:
    return [("यह कॉल ख़त्म हो चुकी है। नई बात के लिए फिर मिस्ड कॉल दीजिए।",
             "This call has ended. Give a missed call to start again.")]


def silence_prefix(f) -> Lines:
    return [("मुझे आवाज़ नहीं आई।", "I could not hear you.")]


def silence_fallback(f) -> Lines:
    return [("अब भी आवाज़ नहीं आई। आप नीचे लिखकर या बटन दबाकर भी जवाब दे सकते हैं।",
             "I still cannot hear you. You can also answer by typing or pressing the buttons below.")]


def callback_ask(f, w: Worker) -> Lines:
    verb = "रही" if w.gender == "F" else "रहे"
    return [
        ("नमस्ते, मैं मज़दूरी कहाँ हेल्पलाइन से बोल रही हूँ।", "Namaste, this is the Mazdoori Kahan helpline."),
        (f"क्या {w.name_hi} जी बात कर {verb} हैं?", f"Am I speaking with {w.name_en} ji?"),
    ]


def callback_message(f, w: Worker, p: Payment, c: Complaint) -> Lines:
    again, again_en = ("दोबारा ", " again") if p.code.stage == Stage.RETURNED else ("", "")
    return [
        (f"{w.name_hi} जी, आपकी शिकायत नंबर {f.code(c.no)} पर ब्लॉक ऑफ़िस ने आपके {f.money(p.amount)} आज {again}भेज दिए हैं।",
         f"{w.name_en} ji, about your complaint {c.no}: the block office sent your {money_display(p.amount)}{again_en} today."),
        ("कुछ दिनों में पासबुक या बैंक मित्र से पैसा देख लीजिए।",
         "In a few days, check your passbook or ask your bank mitra."),
        ("पैसा न आए, तो फिर मिस्ड कॉल दीजिए। धन्यवाद।", "If it does not arrive, give us a missed call again. Thank you."),
    ]


def callback_other(f) -> Lines:
    return [("कोई बात नहीं। उन्हें बताइए कि मज़दूरी कहाँ हेल्पलाइन से फ़ोन आया था। धन्यवाद।",
             "No problem. Please tell them the Mazdoori Kahan helpline called. Thank you.")]
