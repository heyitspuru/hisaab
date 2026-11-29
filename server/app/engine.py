from collections.abc import Callable
from typing import Protocol

from . import replies as R
from .codes import Stage
from .demo import PAYMENTS, WORKERS, Payment, Worker
from .law import demo_now
from .models import (
    CallSession,
    Claim,
    Complaint,
    Correction,
    Draft,
    Expect,
    InputMode,
    Reply,
    Source,
    Step,
    Turn,
)
from .nlu import Intent, Understanding, alias_score, language_choice, understand

NAME_MATCH = 0.8
VILLAGE_MATCH = 0.8
RELATIVE_MATCH = 0.75
STRONG_MATCH = 0.9

INTENT_EN = {
    Intent.YES: "yes", Intent.NO: "no", Intent.HUMAN: "wants a person", Intent.REPEAT: "repeat",
    Intent.WAGE_STATUS: "wage not received", Intent.COMPLAINT_STATUS: "complaint status", Intent.GOODBYE: "goodbye",
}


class Store(Protocol):
    def open_complaint_for(self, worker_id: str) -> Complaint | None: ...

    def file_complaint(self, session: CallSession, draft: Draft) -> Complaint: ...

    def complaint(self, no: str) -> Complaint | None: ...

    def complaint_by_digits(self, digits: str) -> Complaint | None: ...

    def set_callback_consent(self, no: str, consent: bool) -> None: ...

    def log_handover(self, session: CallSession, reason: str) -> None: ...


def start_call(call_id: str) -> CallSession:
    session = CallSession(id=call_id)
    say(session, R.language_menu())
    return session


def say(s: CallSession, reply: Reply) -> Reply:
    reply.lang = s.lang or "hi"
    s.turns.append(Turn(who="helpline", hi=reply.hi, en=reply.en, at=demo_now(), lines=reply.lines, card=reply.card))
    s.last = reply
    return reply


def take_turn(s: CallSession, seq: int, text: str | None, source: str, store: Store) -> Reply:
    if seq <= s.seq:
        return s.answers.get(seq) or s.last
    if s.step in (Step.ENDED, Step.HANDED_OVER):
        reply = R.build(R.call_over, expect=Expect.NONE, end=True)
    elif not text or not text.strip():
        reply = on_silence(s)
    else:
        u = understand(text)
        turn = worker_turn(s, u, source)
        s.turns.append(turn)
        s.silences = 0
        known = s.worker_id
        reply = route(s, u, store)
        note_match(s, turn, known)
    s.seq = seq
    s.answers = {seq: reply}
    return say(s, reply)


def worker_turn(s: CallSession, u: Understanding, source: str) -> Turn:
    if s.step == Step.LANGUAGE:
        chosen = {"hi": "Hindi", "en": "English"}.get(language_choice(u.norm, u.digits) or "", "no language found")
        return Turn(who="worker", hi=u.text, en=f"Understood: {chosen}", at=demo_now(), source=source, understood=chosen)
    if s.step == Step.VERIFY_PHONE:
        hidden = "•••• (last phone digits)" if s.lang == "en" else "•••• (फ़ोन के आख़िरी अंक)"
        return Turn(who="worker", hi=hidden, en="last 4 phone digits (hidden)", at=demo_now(), source=source,
                    understood="phone digits given")
    shown = [i for i in u.intents if s.last and s.last.expect == Expect.YESNO or i not in (Intent.YES, Intent.NO)]
    parts = sorted(INTENT_EN[i] for i in shown)
    if u.month:
        parts.append(R.MONTHS_EN[u.month - 1])
    if u.days:
        parts.append(f"{u.days} days")
    if u.work:
        parts.append(u.work[1])
    if len(u.digits) >= 4 and not u.days:
        parts.append(f"digits {u.digits}")
    understood = "; ".join(parts) or "no keywords found"
    return Turn(who="worker", hi=u.text, en=f"Understood: {understood}", at=demo_now(), source=source,
                understood=understood)


def note_match(s: CallSession, turn: Turn, known: str | None) -> None:
    if s.candidates and s.step == Step.DISAMBIGUATE:
        found = f"{len(s.candidates)} workers named {WORKERS[s.candidates[0]].name_en}"
    elif s.worker_id and s.worker_id != known and s.step == Step.VERIFY_PHONE:
        found = f"matched {WORKERS[s.worker_id].name_en}, {WORKERS[s.worker_id].village_en}"
    else:
        return
    base = "" if turn.understood == "no keywords found" else f"{turn.understood}; "
    turn.understood = base + found
    turn.en = f"Understood: {turn.understood}"


def route(s: CallSession, u: Understanding, store: Store) -> Reply:
    if Intent.HUMAN in u.intents:
        return hand_over(s, store, "asked for a person", R.handover)
    if Intent.REPEAT in u.intents and s.last:
        return s.last
    return HANDLERS[s.step](s, u, store)


def goto(s: CallSession, step: Step) -> None:
    s.step = step
    s.misses = 0


def miss(s: CallSession, again: Callable, fallback: Callable, mode: InputMode, expect: Expect) -> Reply:
    s.misses += 1
    if s.misses >= 2:
        return R.build(fallback, expect=expect, input=mode)
    return R.build(again, expect=expect)


def yesno_miss(s: CallSession) -> Reply:
    return miss(s, R.yesno_again, R.yesno_fallback, InputMode.TEXT, Expect.YESNO)


def on_silence(s: CallSession) -> Reply:
    s.silences += 1
    last = s.last or R.build(R.greeting, expect=Expect.YESNO)
    if s.silences == 1:
        prefix = R.build(R.silence_prefix, expect=last.expect)
        return Reply(hi=f"{prefix.hi} {last.hi}", en=f"{prefix.en} {last.en}", lines=prefix.lines + last.lines,
                     speech=prefix.speech + last.speech, speech_en=prefix.speech_en + last.speech_en,
                     expect=last.expect, input=last.input, card=last.card)
    mode = InputMode.KEYPAD if last.expect in (Expect.DIGITS, Expect.COMPLAINT_NO) else InputMode.TEXT
    return R.build(R.silence_fallback, expect=last.expect, input=mode)


def hand_over(s: CallSession, store: Store, reason: str, template: Callable) -> Reply:
    store.log_handover(s, reason)
    goto(s, Step.HANDED_OVER)
    return R.build(template, expect=Expect.NONE, end=True)


def identify(norm: str) -> list[str]:
    scored = []
    for w in WORKERS.values():
        name = alias_score(w.name_aliases, norm)
        if name >= NAME_MATCH:
            scored.append((w.id, name, alias_score(w.village_aliases, norm)))
    if any(v >= VILLAGE_MATCH for _, _, v in scored):
        scored = [x for x in scored if x[2] >= VILLAGE_MATCH]
    if not scored:
        return []
    best = max(n for _, n, _ in scored)
    return [wid for wid, n, _ in scored if n >= best - 0.05]


def by_card(digits: str, among: list[str] | None = None) -> list[str]:
    pool = among if among is not None else list(WORKERS)
    return [wid for wid in pool if len(digits) >= 4 and WORKERS[wid].card_last4 == digits[-4:]]


def on_language(s: CallSession, u: Understanding, store: Store) -> Reply:
    chosen = language_choice(u.norm, u.digits)
    if chosen:
        s.lang = chosen
        goto(s, Step.CONSENT)
        return R.build(R.greeting, expect=Expect.YESNO)
    return miss(s, R.language_again, R.language_again, InputMode.TEXT, Expect.LANG)


def on_consent(s: CallSession, u: Understanding, store: Store) -> Reply:
    if Intent.YES in u.intents:
        goto(s, Step.PROBLEM)
        return R.build(R.ask_problem, expect=Expect.FREE)
    if Intent.NO in u.intents:
        goto(s, Step.ENDED)
        return R.build(R.consent_declined, expect=Expect.NONE, end=True)
    return yesno_miss(s)


def on_problem(s: CallSession, u: Understanding, store: Store) -> Reply:
    if Intent.COMPLAINT_STATUS in u.intents:
        s.purpose = "status"
        if len(u.digits) >= 4:
            return lookup_complaint(s, u, store)
        goto(s, Step.ASK_COMPLAINT_NO)
        return R.build(R.ask_complaint_no, expect=Expect.COMPLAINT_NO)
    s.claim = Claim(month=u.month, days=u.days, work_hi=u.work[0] if u.work else None,
                    work_en=u.work[1] if u.work else None)
    found = identify(u.norm)
    if len(found) == 1 and alias_score(WORKERS[found[0]].village_aliases, u.norm) >= STRONG_MATCH:
        return to_verify(s, found[0])
    goto(s, Step.ASK_NAME)
    return R.build(R.problem_heard, u.month, u.days, u.work, expect=Expect.NAME)


def on_ask_name(s: CallSession, u: Understanding, store: Store) -> Reply:
    found = identify(u.norm) or by_card(u.digits)
    if len(found) == 1:
        return to_verify(s, found[0])
    if len(found) > 1:
        s.candidates = found
        goto(s, Step.DISAMBIGUATE)
        return R.build(R.disambiguate, len(found), expect=Expect.NAME)
    return miss(s, R.name_again, R.name_fallback, InputMode.TEXT, Expect.NAME)


def on_disambiguate(s: CallSession, u: Understanding, store: Store) -> Reply:
    pool = [WORKERS[wid] for wid in s.candidates]
    hits = [w.id for w in pool if alias_score(w.relative_aliases, u.norm) >= RELATIVE_MATCH]
    if len(hits) != 1:
        hits = [w.id for w in pool if alias_score(w.village_aliases, u.norm) >= VILLAGE_MATCH] or hits
    if len(hits) != 1:
        hits = by_card(u.digits, s.candidates) or hits
    if len(hits) == 1:
        return to_verify(s, hits[0])
    return miss(s, R.disambiguate_again, R.name_fallback, InputMode.TEXT, Expect.NAME)


def to_verify(s: CallSession, worker_id: str) -> Reply:
    s.worker_id = worker_id
    s.candidates = []
    s.phone_tries = 0
    goto(s, Step.VERIFY_PHONE)
    return R.build(R.ask_phone, WORKERS[worker_id], expect=Expect.DIGITS)


def on_verify_phone(s: CallSession, u: Understanding, store: Store) -> Reply:
    if len(u.digits) < 4:
        return miss(s, R.digits_again, R.digits_fallback, InputMode.KEYPAD, Expect.DIGITS)
    worker = WORKERS[s.worker_id]
    if u.digits[-4:] != worker.phone_last4:
        s.phone_tries += 1
        if s.phone_tries >= 2:
            return hand_over(s, store, "phone digits did not match twice", R.phone_failed)
        return R.build(R.phone_mismatch, expect=Expect.DIGITS, input=InputMode.KEYPAD)
    s.verified = True
    if s.purpose == "status" and s.status_no:
        goto(s, Step.MENU)
        complaint = store.complaint(s.status_no)
        return R.build(R.complaint_status, worker, complaint, expect=Expect.FREE, card=R.status_card(worker, complaint))
    return diagnose(s, store)


def diagnose(s: CallSession, store: Store) -> Reply:
    worker = WORKERS[s.worker_id]
    payment = PAYMENTS[worker.id]
    existing = store.open_complaint_for(worker.id)
    if existing:
        s.complaint_no = existing.no
        goto(s, Step.MENU)
        return R.build(R.diagnosis_existing, worker, payment, existing, expect=Expect.FREE,
                       card=R.wage_card(payment))
    if payment.code.stage == Stage.CREDITED:
        goto(s, Step.MENU)
        return R.build(R.diagnosis_credited, worker, payment, expect=Expect.FREE, card=R.wage_card(payment))
    if payment.code.hand_over:
        store.log_handover(s, f"record shows {payment.code.label_en}")
        goto(s, Step.HANDED_OVER)
        return R.build(R.diagnosis_handover, worker, payment, expect=Expect.NONE, end=True,
                       card=R.wage_card(payment))
    s.draft = make_draft(s.claim, worker, payment)
    goto(s, Step.OFFER_COMPLAINT)
    return R.build(R.diagnosis_offer, worker, payment, expect=Expect.YESNO, card=R.wage_card(payment))


def make_draft(claim: Claim, worker: Worker, payment: Payment) -> Draft:
    return Draft(
        worker_id=worker.id,
        month=claim.month or payment.work_month,
        month_src=Source.SAID if claim.month else Source.RECORD,
        days=claim.days or payment.days,
        days_src=Source.SAID if claim.days else Source.RECORD,
        work_hi=claim.work_hi or payment.work_hi,
        work_en=claim.work_en or payment.work_en,
        work_src=Source.SAID if claim.work_hi else Source.RECORD,
    )


def apply_corrections(d: Draft, u: Understanding) -> list[str]:
    changed = []
    if u.days and u.days != d.days:
        d.corrections.append(Correction(field="days", old=str(d.days), new=str(u.days), said=u.text))
        d.days, d.days_src = u.days, Source.CORRECTED
        changed.append("days")
    if u.month and u.month != d.month:
        d.corrections.append(Correction(field="month", old=R.MONTHS_EN[d.month - 1], new=R.MONTHS_EN[u.month - 1],
                                        said=u.text))
        d.month, d.month_src = u.month, Source.CORRECTED
        changed.append("month")
    if u.work and u.work[0] != d.work_hi:
        d.corrections.append(Correction(field="work", old=d.work_en, new=u.work[1], said=u.text))
        d.work_hi, d.work_en, d.work_src = u.work[0], u.work[1], Source.CORRECTED
        changed.append("work")
    return changed


def readback_reply(s: CallSession) -> Reply:
    worker = WORKERS[s.worker_id]
    payment = PAYMENTS[worker.id]
    return R.build(R.readback, worker, payment, s.draft, expect=Expect.YESNO,
                   card=R.draft_card(worker, payment, s.draft, []))


def corrected_reply(s: CallSession, changed: list[str]) -> Reply:
    worker = WORKERS[s.worker_id]
    return R.build(R.corrected, s.draft, changed, expect=Expect.YESNO,
                   card=R.draft_card(worker, PAYMENTS[worker.id], s.draft, changed))


def on_offer(s: CallSession, u: Understanding, store: Store) -> Reply:
    if Intent.YES in u.intents:
        goto(s, Step.READBACK)
        return readback_reply(s)
    if Intent.NO in u.intents:
        s.draft = None
        goto(s, Step.MENU)
        return R.build(R.not_filed, expect=Expect.FREE)
    return yesno_miss(s)


def on_readback(s: CallSession, u: Understanding, store: Store) -> Reply:
    changed = apply_corrections(s.draft, u)
    if changed:
        s.misses = 0
        return corrected_reply(s, changed)
    if Intent.YES in u.intents:
        return file_complaint(s, store)
    if Intent.NO in u.intents:
        goto(s, Step.CORRECTION)
        return R.build(R.ask_correction, expect=Expect.FREE)
    return yesno_miss(s)


def on_correction(s: CallSession, u: Understanding, store: Store) -> Reply:
    changed = apply_corrections(s.draft, u)
    if changed:
        goto(s, Step.READBACK)
        return corrected_reply(s, changed)
    if Intent.YES in u.intents:
        return file_complaint(s, store)
    return miss(s, R.correction_again, R.correction_again, InputMode.TEXT, Expect.FREE)


def file_complaint(s: CallSession, store: Store) -> Reply:
    complaint = store.file_complaint(s, s.draft)
    s.complaint_no = complaint.no
    goto(s, Step.CALLBACK_CONSENT)
    worker = WORKERS[s.worker_id]
    return R.build(R.acknowledgement, worker, complaint, expect=Expect.YESNO,
                   card=R.acknowledgement_card(worker, complaint))


def on_callback_consent(s: CallSession, u: Understanding, store: Store) -> Reply:
    if Intent.YES in u.intents or Intent.NO in u.intents:
        consent = Intent.YES in u.intents
        store.set_callback_consent(s.complaint_no, consent)
        goto(s, Step.MENU)
        return R.build(R.callback_yes if consent else R.callback_no, expect=Expect.FREE)
    return yesno_miss(s)


def lookup_complaint(s: CallSession, u: Understanding, store: Store) -> Reply:
    complaint = store.complaint_by_digits(u.digits) if len(u.digits) >= 4 else None
    if complaint is None:
        if s.step != Step.ASK_COMPLAINT_NO:
            goto(s, Step.ASK_COMPLAINT_NO)
        return miss(s, R.complaint_not_found, R.complaint_no_fallback, InputMode.KEYPAD, Expect.COMPLAINT_NO)
    s.status_no = complaint.no
    if s.verified and s.worker_id == complaint.worker_id:
        goto(s, Step.MENU)
        worker = WORKERS[complaint.worker_id]
        return R.build(R.complaint_status, worker, complaint, expect=Expect.FREE, card=R.status_card(worker, complaint))
    s.purpose = "status"
    s.worker_id = complaint.worker_id
    s.verified = False
    s.phone_tries = 0
    goto(s, Step.VERIFY_PHONE)
    return R.build(R.ask_phone_for_status, expect=Expect.DIGITS)


def on_menu(s: CallSession, u: Understanding, store: Store) -> Reply:
    if len(u.digits) >= 4:
        return lookup_complaint(s, u, store)
    if Intent.COMPLAINT_STATUS in u.intents:
        goto(s, Step.ASK_COMPLAINT_NO)
        return R.build(R.ask_complaint_no, expect=Expect.COMPLAINT_NO)
    if Intent.GOODBYE in u.intents or Intent.NO in u.intents:
        goto(s, Step.ENDED)
        return R.build(R.goodbye, expect=Expect.NONE, end=True)
    if Intent.WAGE_STATUS in u.intents:
        if s.verified and s.worker_id:
            s.purpose = "wage"
            return diagnose(s, store)
        goto(s, Step.ASK_NAME)
        return R.build(R.problem_heard, None, None, None, expect=Expect.NAME)
    if Intent.YES in u.intents:
        return R.build(R.menu_prompt, expect=Expect.FREE)
    return miss(s, R.menu_again, R.menu_again, InputMode.TEXT, Expect.FREE)


HANDLERS: dict[Step, Callable[[CallSession, Understanding, Store], Reply]] = {
    Step.LANGUAGE: on_language,
    Step.CONSENT: on_consent,
    Step.PROBLEM: on_problem,
    Step.ASK_NAME: on_ask_name,
    Step.DISAMBIGUATE: on_disambiguate,
    Step.VERIFY_PHONE: on_verify_phone,
    Step.OFFER_COMPLAINT: on_offer,
    Step.READBACK: on_readback,
    Step.CORRECTION: on_correction,
    Step.CALLBACK_CONSENT: on_callback_consent,
    Step.ASK_COMPLAINT_NO: lookup_complaint,
    Step.MENU: on_menu,
}
