from .codes import Stage
from .demo import PAYMENTS, WORKERS
from .hindi import date_en
from .law import COMPENSATION_FREE_DAYS, DEMO_TODAY, delay_days, enquiry_due, resolution_due, wage_due
from .models import CallSession, Complaint, ComplaintState, Event, Source
from .replies import MONTHS_EN

TRACK = [("Work done", "muster closed"), ("Payment order", "FTO signed"), ("Sent to bank", ""), ("Credited", "")]
STUCK_AT = {Stage.NO_ATTENDANCE: (0, "stuck"), Stage.RETURNED: (2, "stuck"), Stage.SENT_PENDING: (3, "waiting"),
            Stage.CREDITED: (4, "done")}
CALLBACK_NOTE = {"ringing": "Ringing the phone ending {}", "answered": "Rang the phone ending {}, answered",
                 "missed": "Rang the phone ending {}, not answered"}


def legal_clock(c: Complaint) -> dict:
    enq, res = enquiry_due(c.filed_on), resolution_due(c.filed_on)
    if c.state == ComplaintState.RESOLVED:
        return {"label": "Resolved", "tone": "done", "sort": 10_000, "since": None}
    enquiry_late = c.state == ComplaintState.FILED and DEMO_TODAY > enq
    since = (enq if enquiry_late else res).isoformat()
    if DEMO_TODAY > res:
        late = (DEMO_TODAY - res).days
        return {"label": f"Escalate: resolution {late} days overdue", "tone": "critical", "sort": -1000 - late,
                "since": since}
    if enquiry_late:
        late = (DEMO_TODAY - enq).days
        return {"label": f"Enquiry {late} days overdue", "tone": "critical", "sort": -late, "since": since}
    if c.state == ComplaintState.FILED:
        left = (enq - DEMO_TODAY).days
        return {"label": f"Enquiry due in {left} days", "tone": "attention" if left <= 2 else "normal", "sort": left,
                "since": None}
    left = (res - DEMO_TODAY).days
    return {"label": f"Resolution due in {left} days", "tone": "attention" if left <= 3 else "normal", "sort": left,
            "since": None}


def complaint_row(c: Complaint) -> dict:
    w, p = WORKERS[c.worker_id], PAYMENTS[c.worker_id]
    return {
        "no": c.no,
        "state": c.state.value,
        "worker": {"id": w.id, "name": w.name_en, "name_hi": w.name_hi, "gender": w.gender, "village": w.village_en,
                   "block": w.block_en, "district": w.district_en, "state": w.state_en, "phone_last4": w.phone_last4},
        "issue": p.code.label_en,
        "official_code": p.code.official,
        "actor": p.code.actor.value,
        "unpaid": p.unpaid,
        "compensation_act": p.compensation_act,
        "compensation_mis": p.compensation_mis,
        "filed_on": c.filed_on.isoformat(),
        "enquiry_due": enquiry_due(c.filed_on).isoformat(),
        "resolution_due": resolution_due(c.filed_on).isoformat(),
        "clock": legal_clock(c),
        "callback_consent": c.callback_consent,
    }


def complaint_list(complaints: list[Complaint]) -> list[dict]:
    return sorted((complaint_row(c) for c in complaints), key=lambda r: (r["clock"]["sort"], r["filed_on"]))


def summary(rows: list[dict]) -> dict:
    open_rows = [r for r in rows if r["state"] != ComplaintState.RESOLVED.value]
    return {
        "open": len(open_rows),
        "overdue": sum(1 for r in open_rows if r["clock"]["tone"] == "critical"),
        "unpaid": sum(r["unpaid"] for r in open_rows),
        "compensation_act": round(sum(r["compensation_act"] or 0 for r in open_rows), 2),
        "compensation_mis": round(sum(r["compensation_mis"] or 0 for r in open_rows), 2),
    }


def compensation_detail(c: Complaint) -> dict:
    p = PAYMENTS[c.worker_id]
    if p.compensation_act is None:
        return {"act": None, "mis": None, "note": "No wage list exists because attendance was not captured."}
    act_until = p.credited or DEMO_TODAY
    mis_until = p.fto_signed or DEMO_TODAY
    act_days, mis_days = delay_days(p.closure, act_until), delay_days(p.closure, mis_until)
    return {
        "act": p.compensation_act,
        "act_formula": f"₹{p.amount:,} × 0.05% × {act_days} days "
                       f"(muster closed {date_en(p.closure)}, counted to {date_en(act_until)}, "
                       f"minus the first {COMPENSATION_FREE_DAYS} days)",
        "mis": p.compensation_mis,
        "mis_formula": f"₹{p.amount:,} × 0.05% × {mis_days} days "
                       f"(counted only to the FTO's second signature on {date_en(mis_until)})"
        if p.fto_signed else "No FTO signed yet, so the MIS method also counts to today",
        "delay_days_act": act_days,
        "delay_days_mis": mis_days,
    }


def filed_fields(c: Complaint) -> list[dict]:
    w, p, d = WORKERS[c.worker_id], PAYMENTS[c.worker_id], c.draft
    fixes = {x.field: x.model_dump() for x in d.corrections}
    source = {Source.SAID: "as she said" if w.gender == "F" else "as he said", Source.RECORD: "from the record",
              Source.CORRECTED: ""}
    record_days = f"record shows {p.days} days" if d.days != p.days else ""

    def drafted(label: str, field: str, value: str, src: Source, extra: str = "") -> dict:
        note = "; ".join(x for x in (source[src], extra) if x)
        return {"label": label, "value": value, "note": note, "correction": fixes.get(field)}

    return [
        {"label": "Worker", "value": f"{w.name_en} ({w.name_hi}), {w.relation} {w.relative_en}", "note": w.id},
        {"label": "Village", "value": f"{w.village_en}, {w.block_en} block, {w.district_en}, {w.state_en}", "note": ""},
        drafted("Work", "work", d.work_en, d.work_src),
        drafted("Month", "month", MONTHS_EN[d.month - 1], d.month_src),
        drafted("Days worked", "days", str(d.days), d.days_src, record_days),
        {"label": "Unpaid wages", "value": f"₹{p.unpaid:,}", "note": f"{p.days} days × ₹{p.rate}, muster {p.muster_no}"},
        {"label": "Payment status", "value": p.code.label_en, "note": p.code.official},
        {"label": "Why", "value": p.code.reason_en, "note": ""},
        {"label": "Fix", "value": p.code.fix_en, "note": f"Who acts: {p.code.actor.value}"},
    ]


def payment_record(c: Complaint) -> list[dict]:
    p = PAYMENTS[c.worker_id]

    def fmt(d):
        return date_en(d, year=True) if d else "not yet"

    return [
        {"label": "Muster roll", "value": p.muster_no},
        {"label": "Muster closed", "value": fmt(p.closure)},
        {"label": "Wage due by law", "value": fmt(wage_due(p.closure))},
        {"label": "FTO", "value": p.fto_no or "not generated"},
        {"label": "FTO second signature", "value": fmt(p.fto_signed)},
        {"label": "Sent to bank", "value": fmt(p.sent)},
        {"label": "Credited", "value": fmt(p.credited)},
        {"label": "Bank account", "value": f"{p.bank_en}, ending {p.account_last4}"},
    ]


def wage_track(c: Complaint) -> list[dict]:
    p = PAYMENTS[c.worker_id]
    if c.resent_on:
        at, state = 3, "waiting"
    elif p.code.stage == Stage.NOT_SENT:
        at, state = (1 if p.fto_signed is None else 2), "waiting"
    else:
        at, state = STUCK_AT[p.code.stage]
    stops = []
    for i, ((label, term), d) in enumerate(zip(TRACK, (p.closure, p.fto_signed, p.sent, p.credited))):
        status = "done" if i < at else state if i == at else "todo"
        if i == 2 and c.resent_on:
            when = f"re-sent {date_en(c.resent_on)}"
        elif d and status != "todo":
            when = f"{term} {date_en(d)}".strip()
        else:
            when = "" if status == "done" else "not yet"
        stops.append({"label": label, "date": when, "state": status})
    return stops


def complaint_detail(c: Complaint, call: CallSession | None, callbacks: list[dict]) -> dict:
    turns = call.turns if call else []
    said = [{"hi": t.hi, "understood": t.understood, "at": t.at} for t in turns if t.who == "worker"]
    timeline = [e.model_dump() for e in c.timeline]
    for cb in callbacks:
        timeline.append(Event(at=cb["created_at"], kind=f"callback_{cb['state']}",
                              note=CALLBACK_NOTE[cb["state"]].format(WORKERS[c.worker_id].phone_last4)).model_dump())
    return {
        **complaint_row(c),
        "lang": c.lang,
        "officer": f"Programme Officer, {WORKERS[c.worker_id].block_en} block",
        "said": said,
        "filed": filed_fields(c),
        "corrections": [x.model_dump() for x in c.draft.corrections],
        "compensation": compensation_detail(c),
        "record": payment_record(c),
        "transcript": [t.model_dump() for t in turns],
        "timeline": sorted(timeline, key=lambda e: e["at"]),
        "resent_on": c.resent_on.isoformat() if c.resent_on else None,
        "today": DEMO_TODAY.isoformat(),
        "track": wage_track(c),
        "callback": callbacks[-1]["state"] if callbacks else None,
    }
