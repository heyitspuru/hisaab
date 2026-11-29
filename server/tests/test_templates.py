import json
import re
from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest

from app import replies as R
from app.codes import CODES, Stage
from app.demo import PAYMENTS, WORKERS
from app.hindi import date_words, money_words, number_words
from app.models import Complaint, Draft, Expect, Source

WORKER = WORKERS["DEMO-UP-BSR-005-0142"]
BASE = PAYMENTS["DEMO-UP-BSR-005-0142"]
COMPENSATION = "मुआवज़ा बनता है; मैंने इसे आपकी शिकायत में जोड़ दिया है।"


def payment_for(code_key: str):
    stage = CODES[code_key].stage
    return replace(
        BASE,
        code_key=code_key,
        fto_signed=None if stage == Stage.NO_ATTENDANCE else BASE.fto_signed,
        sent=BASE.sent if stage in (Stage.RETURNED, Stage.SENT_PENDING, Stage.CREDITED) else None,
        credited=date(2026, 11, 2) if stage == Stage.CREDITED else None,
    )


@pytest.mark.parametrize("code_key", sorted(CODES))
def test_every_status_template_speaks_amount_days_reason_and_fix(code_key):
    p = payment_for(code_key)
    reply = R.build(R.diagnosis_core, WORKER, p, expect=Expect.YESNO)
    spoken = " ".join(reply.speech)
    assert WORKER.name_hi in reply.hi
    assert number_words(p.days) in spoken
    assert CODES[code_key].fix_hi in reply.hi
    if p.code.stage != Stage.NO_ATTENDANCE:
        assert money_words(p.amount) in spoken
        assert f"₹{p.amount:,}" in reply.hi
    if p.code.stage in (Stage.RETURNED, Stage.SENT_PENDING):
        assert date_words(p.sent) in spoken
    if p.code.stage == Stage.CREDITED:
        assert date_words(p.credited) in spoken
    else:
        assert CODES[code_key].reason_hi in reply.hi
    for segment in reply.speech:
        assert not re.search(r"[0-9₹]", segment), segment


@pytest.mark.parametrize("code_key", sorted(CODES))
def test_compensation_wording_appears_exactly_when_compensation_is_due(code_key):
    p = payment_for(code_key)
    reply = R.build(R.diagnosis_core, WORKER, p, expect=Expect.YESNO)
    if p.compensation_act:
        assert f"क़ानून के हिसाब से {R.money_display(p.compensation_act)} {COMPENSATION}" in reply.hi
        assert f"क़ानून के हिसाब से {money_words(p.compensation_act)} {COMPENSATION}" in " ".join(reply.speech)
    else:
        assert COMPENSATION not in reply.hi
    assert "मिलेगा" not in reply.hi


def test_kamla_diagnosis_reads_amount_date_and_compensation_in_hindi_words():
    reply = R.build(R.diagnosis_offer, WORKER, BASE, expect=Expect.YESNO)
    spoken = " ".join(reply.speech)
    assert "तीन हज़ार छह सौ रुपये" in spoken
    assert "तीस अक्टूबर" in spoken
    assert "तैंतालीस रुपये बीस पैसे" in spoken
    assert reply.hi.endswith("शिकायत लिख दूँ?")


def test_acknowledgement_has_number_date_officer_and_both_deadlines():
    draft = Draft(worker_id=WORKER.id, month=10, month_src=Source.SAID, days=12, days_src=Source.SAID,
                  work_hi="तालाब खुदाई", work_en="pond digging", work_src=Source.SAID)
    c = Complaint(no="MK-1004", worker_id=WORKER.id, filed_on=date(2026, 11, 30), draft=draft)
    reply = R.build(R.acknowledgement, WORKER, c, expect=Expect.YESNO)
    assert "शिकायत नंबर MK-1004" in reply.hi
    assert "तारीख़ 30 नवंबर 2026" in reply.hi
    assert "कार्यक्रम अधिकारी, सिकंदराबाद ब्लॉक" in reply.hi
    assert "8 दिसंबर" in reply.hi and "15 दिसंबर" in reply.hi
    assert "एम के, एक शून्य शून्य चार" in " ".join(reply.speech)
    assert "Programme Officer, Sikandrabad block" in reply.en


@pytest.mark.parametrize("code_key", sorted(CODES))
def test_wage_track_marks_the_stop_where_the_money_stopped(code_key):
    p = payment_for(code_key)
    states = [stop["state"] for stop in R.wage_card(p)["track"]]
    stage = CODES[code_key].stage
    expected = {
        Stage.RETURNED: ["done", "done", "stuck", "todo"],
        Stage.NO_ATTENDANCE: ["stuck", "todo", "todo", "todo"],
        Stage.SENT_PENDING: ["done", "done", "done", "waiting"],
        Stage.CREDITED: ["done", "done", "done", "done"],
        Stage.NOT_SENT: ["done", "done", "waiting", "todo"],
    }[stage]
    assert states == expected


def test_wage_track_waits_at_the_payment_order_when_no_fto_was_signed():
    p = replace(BASE, code_key="NOT_GENERATED", fto_signed=None, sent=None)
    assert [stop["state"] for stop in R.wage_card(p)["track"]] == ["done", "waiting", "todo", "todo"]
    resent = R.wage_card(BASE, resent=True)["track"]
    assert [stop["state"] for stop in resent] == ["done", "done", "done", "waiting"]


def test_every_recorded_clip_exists_and_fits_the_length_of_its_line():
    audio = Path(__file__).resolve().parents[2] / "web" / "public" / "audio"
    for text, name in json.loads((audio / "manifest.json").read_text()).items():
        assert (audio / name).stat().st_size < 1500 * len(text), text
