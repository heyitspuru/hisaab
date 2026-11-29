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


class Speech(Display):
    def money(self, x: float) -> str:
        return money_words(x)

    def date(self, d: date, year: bool = False) -> str:
        return date_words(d, year)

    def num(self, n: int) -> str:
        return number_words(n)

    def code(self, s: str) -> str:
        return code_words(s)


DISPLAY, SPEECH = Display(), Speech()


def build(template: Callable[..., Lines], *args, expect: Expect, input: InputMode = InputMode.VOICE,
          end: bool = False, card: dict[str, str] | None = None) -> Reply:
    shown = template(DISPLAY, *args)
    spoken = template(SPEECH, *args)
    return Reply(
        hi=" ".join(hi for hi, _ in shown),
        en=" ".join(en for _, en in shown),
        lines=[Line(hi=hi, en=en) for hi, en in shown],
        speech=[hi for hi, _ in spoken],
        expect=expect,
        input=input,
        end=end,
        card=card,
    )


def acknowledgement_card(w: Worker, c: Complaint) -> dict[str, str]:
    return {
        "no": c.no,
        "date": date_display(c.filed_on, year=True),
        "officer": f"कार्यक्रम अधिकारी, {w.block_hi} ब्लॉक",
        "officer_en": f"Programme Officer, {w.block_en} block",
        "enquiry": date_display(enquiry_due(c.filed_on)),
        "resolution": date_display(resolution_due(c.filed_on)),
    }


def greeting(f) -> Lines:
    return [
        ("नमस्ते, यह मज़दूरी कहाँ है।", "Namaste, this is Mazdoori Kahan."),
        ("आप एक कंप्यूटर सहायक से बात कर रहे हैं।", "You are talking to a computer assistant."),
        ("यह सरकारी लाइन नहीं, मदद सेवा है।", "This is not a government line, it is a help service."),
        ("आपकी बात लिखी जाएगी, ताकि आपकी शिकायत दर्ज हो सके।",
         "What you say will be written down so that your complaint can be filed."),
        ("हम कभी ओटीपी, पिन या पूरा आधार नंबर नहीं पूछते।", "We never ask for an OTP, a PIN or your full Aadhaar number."),
        ("क्या आप आगे बात करना चाहते हैं?", "Do you want to continue?"),
    ]


def consent_declined(f) -> Lines:
    return [
        ("ठीक है। बिना लिखे हम शिकायत दर्ज नहीं कर सकते।", "All right. We cannot file a complaint without writing it down."),
        ("आप कभी भी दोबारा फ़ोन कर सकते हैं। नमस्ते।", "You can call again any time. Goodbye."),
    ]


def ask_problem(f) -> Lines:
    return [("धन्यवाद। बताइए, क्या परेशानी है? अपने शब्दों में बोलिए।",
             "Thank you. Tell me the problem in your own words.")]


def problem_heard(f, month: int | None, days: int | None, work: tuple[str, str] | None) -> Lines:
    bits_hi, bits_en = [], []
    if month:
        bits_hi.append(f"{MONTHS_HI[month - 1]} में")
        bits_en.append(f"in {MONTHS_EN[month - 1]}")
    if days:
        bits_hi.append(f"{f.num(days)} दिन")
        bits_en.append(f"{days} days")
    if work:
        bits_hi.append(work[0])
        bits_en.append(work[1])
    lines: Lines = []
    if bits_hi:
        lines.append((f"समझ गई: {' '.join(bits_hi)} का पैसा नहीं आया।",
                      f"Understood: wages not received for {', '.join(reversed(bits_en))}."))
    else:
        lines.append(("ठीक है, मैं आपका रिकॉर्ड देखती हूँ।", "All right, I will look up your record."))
    lines.append(("अपना नाम और गाँव बताइए।", "Please tell me your name and village."))
    return lines


def name_again(f) -> Lines:
    return [("नाम समझ नहीं आया। अपना नाम और गाँव फिर से बोलिए, जैसे: मेरा नाम गीता देवी, गाँव नगला खुर्द।",
             "I did not catch the name. Say your name and village again, for example: my name is Geeta Devi, "
             "village Nagla Khurd.")]


def name_fallback(f) -> Lines:
    return [("माफ़ कीजिए, नाम पहचान नहीं पाई। नीचे अपना नाम और गाँव लिखिए, या जॉब कार्ड के आख़िरी चार अंक दबाइए।",
             "Sorry, I could not find the name. Type your name and village below, or press the last four digits "
             "of your job card.")]


def disambiguate(f, count: int) -> Lines:
    return [(f"इस नाम से {f.num(count)} लोग मिले। पहचान के लिए अपने पति या पिता का नाम बताइए।",
             f"{count} people have this name. To tell them apart, say your husband's or father's name.")]


def disambiguate_again(f) -> Lines:
    return [("समझ नहीं आया। अपने पति या पिता का नाम फिर से बोलिए।",
             "I did not catch that. Say your husband's or father's name again.")]


def ask_phone(f, w: Worker) -> Lines:
    return [
        (f"{w.name_hi} जी, गाँव {w.village_hi}।", f"{w.name_en} ji, village {w.village_en}."),
        ("पक्का करने के लिए अपने फ़ोन नंबर के आख़िरी चार अंक बोलिए।",
         "To confirm it is you, say the last four digits of your phone number."),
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
        ("अब तक की पूरी बात उनके पास होगी। नमस्ते।", "They will have everything said so far. Goodbye."),
    ]


def handover(f) -> Lines:
    return [("ठीक है।", "All right."), *handover_lines(f)]


def compensation_line(f, amount: float) -> tuple[str, str]:
    return (f"क़ानून के हिसाब से {f.money(amount)} मुआवज़ा बनता है; मैंने इसे आपकी शिकायत में जोड़ दिया है।",
            f"By law, {money_display(amount)} compensation is due; I have added it to your complaint.")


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
    return [*diagnosis_core(f, w, p), ("शिकायत लिख दूँ?", "Shall I write the complaint?")]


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
    return [("ठीक है, शिकायत नहीं लिखी।", "All right, no complaint was written."), *menu_prompt(f)]


def draft_lines(f, w: Worker, p: Payment, d: Draft) -> Lines:
    lines = [
        (f"नाम: {w.name_hi}, गाँव {w.village_hi}, ब्लॉक {w.block_hi}।",
         f"Name: {w.name_en}, village {w.village_en}, block {w.block_en}."),
        (f"काम: {MONTHS_HI[d.month - 1]} में {f.num(d.days)} दिन {d.work_hi}।",
         f"Work: {d.work_en}, {d.days} days in {MONTHS_EN[d.month - 1]}."),
        (f"बकाया मज़दूरी: {f.money(p.unpaid)}। कारण: {p.code.label_hi}।",
         f"Unpaid wages: {money_display(p.unpaid)}. Reason: {p.code.label_en}."),
    ]
    if p.compensation_act:
        lines.append(compensation_line(f, p.compensation_act))
    return lines


def readback(f, w: Worker, p: Payment, d: Draft) -> Lines:
    return [
        ("मैं पढ़कर सुनाती हूँ।", "Let me read it back."),
        *draft_lines(f, w, p, d),
        ("सही है? 'हाँ' बोलिए, या जो ग़लत है वह बोलिए।", "Is it correct? Say yes, or say what is wrong."),
    ]


def ask_correction(f) -> Lines:
    return [("क्या ग़लत है? जैसे: 'दस दिन' या 'महीना सितंबर' बोलिए।",
             "What is wrong? Say for example 'ten days' or 'month September'.")]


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
    lines.append((f"काम: {MONTHS_HI[d.month - 1]} में {f.num(d.days)} दिन {d.work_hi}। बाक़ी सब वैसा ही है। अब सही है?",
                  f"Work: {d.work_en}, {d.days} days in {MONTHS_EN[d.month - 1]}. Everything else is unchanged. "
                  f"Is it correct now?"))
    return lines


def acknowledgement(f, w: Worker, c: Complaint) -> Lines:
    enq, res = enquiry_due(c.filed_on), resolution_due(c.filed_on)
    return [
        ("आपकी शिकायत दर्ज हो गई।", "Your complaint is registered."),
        (f"शिकायत नंबर {f.code(c.no)}।", f"Tracking number {c.no}."),
        (f"तारीख़ {f.date(c.filed_on, year=True)}।", f"Date: {date_en(c.filed_on, year=True)}."),
        (f"शिकायत लेने वाले अधिकारी: कार्यक्रम अधिकारी, {w.block_hi} ब्लॉक।",
         f"Received by: Programme Officer, {w.block_en} block."),
        (f"जाँच सात कामकाजी दिनों में, यानी {f.date(enq)} तक होनी है, और समाधान पंद्रह दिनों में, यानी {f.date(res)} तक।",
         f"The enquiry is due within 7 working days, by {date_en(enq)}, and resolution within 15 days, by "
         f"{date_en(res)}."),
        ("जब आपके पैसे की स्थिति बदलेगी, क्या हम इसी नंबर पर आपको फ़ोन करें?",
         "When your payment status changes, may we call you back on this number?"),
    ]


def callback_yes(f) -> Lines:
    return [
        ("ठीक है, पैसे की स्थिति बदलते ही हम इसी नंबर पर फ़ोन करेंगे।",
         "All right, we will call this number as soon as your payment status changes."),
        ("स्थिति जाननी हो, तो कभी भी फ़ोन करके शिकायत नंबर बोलिए।",
         "To check the status, call any time and say your tracking number."),
        *menu_prompt(f),
    ]


def callback_no(f) -> Lines:
    return [
        ("ठीक है, हम फ़ोन नहीं करेंगे।", "All right, we will not call you."),
        ("स्थिति जाननी हो, तो कभी भी फ़ोन करके शिकायत नंबर बोलिए।",
         "To check the status, call any time and say your tracking number."),
        *menu_prompt(f),
    ]


def menu_prompt(f) -> Lines:
    return [("और कुछ जानना है? शिकायत की स्थिति के लिए शिकायत नंबर बोलिए, या 'बस' बोलिए।",
             "Anything else? Say a tracking number to hear its status, or say 'that's all'.")]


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
        return [(f"आपका पैसा {f.date(c.resent_on)} को दोबारा भेजा गया है। पासबुक या बैंक मित्र से देख लीजिए।",
                 f"Your payment was re-sent on {date_en(c.resent_on)}. Check your passbook or with the bank mitra.")]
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
    return [("मज़दूरी कहाँ पर फ़ोन करने के लिए धन्यवाद। नमस्ते।", "Thank you for calling Mazdoori Kahan. Goodbye.")]


def call_over(f) -> Lines:
    return [("यह कॉल ख़त्म हो चुकी है। नई बात के लिए फिर से फ़ोन कीजिए।",
             "This call has ended. Call again to start over.")]


def silence_prefix(f) -> Lines:
    return [("मुझे आवाज़ नहीं आई।", "I could not hear you.")]


def silence_fallback(f) -> Lines:
    return [("अब भी आवाज़ नहीं आई। आप नीचे लिखकर या बटन दबाकर भी जवाब दे सकते हैं।",
             "I still cannot hear you. You can also answer by typing or pressing the buttons below.")]


def callback_message(f, w: Worker, p: Payment, c: Complaint) -> Lines:
    return [
        (f"{w.name_hi} जी, नमस्ते। मैं मज़दूरी कहाँ से बोल रही हूँ।",
         f"Namaste {w.name_en} ji, this is Mazdoori Kahan calling."),
        (f"आपकी शिकायत नंबर {f.code(c.no)} पर ब्लॉक ऑफ़िस ने आपके {f.money(p.amount)} आज दोबारा भेज दिए हैं।",
         f"On your complaint {c.no}, the block office re-sent your {money_display(p.amount)} today."),
        ("कुछ दिनों में पासबुक या बैंक मित्र से पैसा देख लीजिए।",
         "Check your passbook or with the bank mitra in a few days."),
        ("पैसा न आए, तो हमें फिर फ़ोन कीजिए। धन्यवाद।", "If it does not arrive, call us again. Thank you."),
    ]
