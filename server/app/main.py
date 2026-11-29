import os
import uuid
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel

from . import admin, voice
from . import replies as R
from .demo import PAYMENTS, WORKERS
from .engine import start_call, take_turn
from .law import DEMO_TODAY, demo_now
from .models import CallSession, ComplaintState, Event, Expect, Step
from .seed import seed
from .store import Store

DATA_DIR = Path(os.environ.get("DATA_DIR", "data"))
STATIC_DIR = Path(os.environ.get("STATIC_DIR", Path(__file__).resolve().parents[2] / "web" / "dist"))
DATA_DIR.mkdir(parents=True, exist_ok=True)

store = Store(str(DATA_DIR / "mazdoori.db"))
if store.is_empty():
    seed(store)

app = FastAPI(title="Mazdoori Kahan")


class TurnIn(BaseModel):
    seq: int
    text: str | None = None
    source: Literal["voice", "typed", "keypad", "silence"] = "voice"


class ActionIn(BaseModel):
    action: Literal["enquiry_started", "payment_resent", "resolved"]


class SpeakIn(BaseModel):
    text: str


def call_view(s: CallSession) -> dict:
    return {
        "id": s.id,
        "lang": s.lang,
        "step": s.step.value,
        "seq": s.seq,
        "reply": s.last.model_dump() if s.last else None,
        "turns": [t.model_dump() for t in s.turns],
        "worker_id": s.worker_id if s.verified else None,
        "complaint_no": s.complaint_no,
        "ended": s.step in (Step.ENDED, Step.HANDED_OVER),
        "handed_over": s.step == Step.HANDED_OVER,
    }


def load_call(call_id: str) -> CallSession:
    s = store.get_call(call_id)
    if s is None:
        raise HTTPException(404, "call not found")
    return s


@app.get("/healthz")
def healthz() -> dict:
    return {"ok": True}


@app.get("/api/status")
def status() -> dict:
    return {"sarvam": voice.sarvam_key() is not None}


@app.get("/api/demo")
def demo_info() -> dict:
    workers = [
        {"id": w.id, "name": w.name_en, "name_hi": w.name_hi, "gender": w.gender, "village": w.village_en,
         "village_hi": w.village_hi, "block": w.block_en, "district": w.district_en, "relation": w.relation,
         "relative": w.relative_en, "relative_hi": w.relative_hi, "phone_last4": w.phone_last4,
         "status": PAYMENTS[w.id].code.label_en}
        for w in WORKERS.values()
    ]
    return {"today": DEMO_TODAY.isoformat(), "workers": workers}


@app.post("/api/calls")
def create_call() -> dict:
    with store.lock:
        session = start_call(uuid.uuid4().hex[:12])
        store.save_call(session)
        return call_view(session)


@app.get("/api/calls/{call_id}")
def get_call(call_id: str) -> dict:
    return call_view(load_call(call_id))


@app.post("/api/calls/{call_id}/turns")
def post_turn(call_id: str, body: TurnIn) -> dict:
    with store.lock:
        session = load_call(call_id)
        text = None if body.source == "silence" else body.text
        take_turn(session, body.seq, text, body.source, store)
        store.save_call(session)
        return call_view(session)


@app.get("/api/phone/{worker_id}/ringing")
def ringing(worker_id: str) -> dict:
    callback = store.ringing_callback(worker_id)
    return {"callback": callback}


class HeardIn(BaseModel):
    by: Literal["worker", "other"]


@app.post("/api/callbacks/{callback_id}/answer")
def answer_callback(callback_id: int) -> dict:
    with store.lock:
        callback = store.callback(callback_id)
        if callback is None:
            raise HTTPException(404, "callback not found")
        complaint = store.complaint(callback["complaint_no"])
        worker = WORKERS[complaint.worker_id]
        if callback["state"] == "ringing":
            store.set_callback_state(callback_id, "answered")
        ask = R.build(R.callback_ask, worker, expect=Expect.YESNO)
        ask.lang = complaint.lang
        return {"ask": ask.model_dump(), "complaint_no": complaint.no}


@app.post("/api/callbacks/{callback_id}/heard")
def callback_heard(callback_id: int, body: HeardIn) -> dict:
    with store.lock:
        callback = store.callback(callback_id)
        if callback is None:
            raise HTTPException(404, "callback not found")
        complaint = store.complaint(callback["complaint_no"])
        worker, payment = WORKERS[complaint.worker_id], PAYMENTS[complaint.worker_id]
        if body.by == "worker":
            reply = R.build(R.callback_message, worker, payment, complaint, expect=Expect.NONE, end=True,
                            card=R.wage_card(payment, resent=True))
            note = "The worker answered the callback and heard the message"
        else:
            reply = R.build(R.callback_other, expect=Expect.NONE, end=True)
            note = "Someone else answered the callback; no details were shared"
        reply.lang = complaint.lang
        heard = any(e.kind.startswith("callback_heard") and e.at >= callback["created_at"] for e in complaint.timeline)
        if not heard:
            complaint.timeline.append(Event(at=demo_now(), kind=f"callback_heard_{body.by}", note=note))
            store.save_complaint(complaint)
        return {"reply": reply.model_dump(), "complaint_no": complaint.no}


@app.post("/api/callbacks/{callback_id}/missed")
def missed_callback(callback_id: int) -> dict:
    with store.lock:
        callback = store.callback(callback_id)
        if callback is None:
            raise HTTPException(404, "callback not found")
        if callback["state"] == "ringing":
            store.set_callback_state(callback_id, "missed")
        return {"ok": True}


@app.get("/api/admin/complaints")
def admin_complaints() -> dict:
    rows = admin.complaint_list(store.complaints())
    return {"today": DEMO_TODAY.isoformat(), "summary": admin.summary(rows), "complaints": rows,
            "handovers": store.handovers()}


def detail(no: str) -> dict:
    complaint = store.complaint(no)
    if complaint is None:
        raise HTTPException(404, "complaint not found")
    call = store.get_call(complaint.call_id) if complaint.call_id else None
    return admin.complaint_detail(complaint, call, store.callbacks_for(complaint.no))


@app.get("/api/admin/complaints/{no}")
def admin_complaint(no: str) -> dict:
    return detail(no)


@app.post("/api/admin/complaints/{no}/actions")
def admin_action(no: str, body: ActionIn) -> dict:
    with store.lock:
        complaint = store.complaint(no)
        if complaint is None:
            raise HTTPException(404, "complaint not found")
        target = {"enquiry_started": ComplaintState.ENQUIRY, "payment_resent": ComplaintState.RESENT,
                  "resolved": ComplaintState.RESOLVED}[body.action]
        if complaint.state != target:
            worker = WORKERS[complaint.worker_id]
            complaint.state = target
            notes = {
                "enquiry_started": f"Enquiry started by Programme Officer, {worker.block_en}",
                "payment_resent": "Payment re-sent by the block office",
                "resolved": "Marked resolved",
            }
            complaint.timeline.append(Event(at=demo_now(), kind=body.action, note=notes[body.action]))
            if target == ComplaintState.RESENT:
                complaint.resent_on = DEMO_TODAY
                if complaint.callback_consent:
                    store.add_callback(worker.id, complaint.no)
                else:
                    complaint.timeline.append(Event(at=demo_now(), kind="callback_skipped",
                                                    note="No callback: the worker did not say yes to one"))
            store.save_complaint(complaint)
        return detail(no)


@app.post("/api/admin/reset")
def admin_reset() -> dict:
    with store.lock:
        store.clear()
        seed(store)
    return {"ok": True}


@app.post("/api/stt")
async def speech_to_text(request: Request, file: UploadFile = File(...), lang: Literal["hi", "en"] = Form("hi")) -> dict:
    key = voice.sarvam_key()
    if key is None:
        raise HTTPException(503, "SARVAM_API_KEY not set")
    if not voice.allow(request.client.host if request.client else "local"):
        raise HTTPException(429, "too many requests")
    audio = await file.read()
    try:
        text = await voice.transcribe(key, audio, file.filename or "speech.webm", file.content_type or "audio/webm", lang)
    except voice.VoiceError as err:
        raise HTTPException(502, str(err)) from err
    return {"text": text}


@app.post("/api/tts")
async def text_to_speech(request: Request, body: SpeakIn) -> Response:
    key = voice.sarvam_key()
    if key is None:
        raise HTTPException(503, "SARVAM_API_KEY not set")
    if not voice.allow(request.client.host if request.client else "local"):
        raise HTTPException(429, "too many requests")
    try:
        audio = await voice.synthesize(key, body.text[:500], DATA_DIR / "tts")
    except voice.VoiceError as err:
        raise HTTPException(502, str(err)) from err
    return Response(audio, media_type="audio/mpeg")


@app.get("/{path:path}")
def spa(path: str) -> FileResponse:
    root = STATIC_DIR.resolve()
    target = (root / path).resolve()
    if path and target.is_file() and target.is_relative_to(root):
        return FileResponse(target)
    index = root / "index.html"
    if not index.is_file():
        raise HTTPException(404, "web build not found")
    return FileResponse(index)
