from datetime import date
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel


class Expect(StrEnum):
    LANG = "lang"
    YESNO = "yesno"
    FREE = "free"
    NAME = "name"
    DIGITS = "digits"
    COMPLAINT_NO = "complaint_no"
    NONE = "none"


class InputMode(StrEnum):
    VOICE = "voice"
    KEYPAD = "keypad"
    TEXT = "text"


class Line(BaseModel):
    hi: str
    en: str


Lang = Literal["hi", "en"]


class Reply(BaseModel):
    hi: str
    en: str
    lines: list[Line]
    speech: list[str]
    speech_en: list[str] = []
    lang: Lang = "hi"
    expect: Expect
    input: InputMode = InputMode.VOICE
    end: bool = False
    card: dict | None = None


class Step(StrEnum):
    LANGUAGE = "language"
    CONSENT = "consent"
    PROBLEM = "problem"
    ASK_NAME = "ask_name"
    DISAMBIGUATE = "disambiguate"
    VERIFY_PHONE = "verify_phone"
    OFFER_COMPLAINT = "offer_complaint"
    READBACK = "readback"
    CORRECTION = "correction"
    CALLBACK_CONSENT = "callback_consent"
    ASK_COMPLAINT_NO = "ask_complaint_no"
    MENU = "menu"
    HANDED_OVER = "handed_over"
    ENDED = "ended"


class Source(StrEnum):
    SAID = "said"
    RECORD = "record"
    CORRECTED = "corrected"


class Turn(BaseModel):
    who: Literal["worker", "helpline"]
    hi: str
    en: str
    at: str
    source: str | None = None
    understood: str | None = None
    lines: list[Line] = []
    card: dict | None = None


class Claim(BaseModel):
    month: int | None = None
    days: int | None = None
    work_hi: str | None = None
    work_en: str | None = None


class Correction(BaseModel):
    field: str
    old: str
    new: str
    said: str


class Draft(BaseModel):
    worker_id: str
    month: int
    month_src: Source
    days: int
    days_src: Source
    work_hi: str
    work_en: str
    work_src: Source
    corrections: list[Correction] = []


class ComplaintState(StrEnum):
    FILED = "filed"
    ENQUIRY = "enquiry_started"
    RESENT = "payment_resent"
    RESOLVED = "resolved"


class Event(BaseModel):
    at: str
    kind: str
    note: str


class Complaint(BaseModel):
    no: str
    worker_id: str
    lang: Lang = "hi"
    filed_on: date
    state: ComplaintState = ComplaintState.FILED
    draft: Draft
    callback_consent: bool | None = None
    timeline: list[Event] = []
    resent_on: date | None = None
    call_id: str | None = None


class CallSession(BaseModel):
    id: str
    lang: Lang | None = None
    step: Step = Step.LANGUAGE
    seq: int = 0
    misses: int = 0
    silences: int = 0
    claim: Claim = Claim()
    candidates: list[str] = []
    worker_id: str | None = None
    verified: bool = False
    phone_tries: int = 0
    purpose: Literal["wage", "status"] = "wage"
    status_no: str | None = None
    draft: Draft | None = None
    complaint_no: str | None = None
    turns: list[Turn] = []
    last: Reply | None = None
    answers: dict[int, Reply] = {}
