import sqlite3
import threading
from datetime import date, datetime, time, timedelta, timezone

from .law import DEMO_TODAY
from .models import CallSession, Complaint, ComplaintState, Draft, Event

FIRST_COMPLAINT = 1001

SCHEMA = """
CREATE TABLE IF NOT EXISTS calls (id TEXT PRIMARY KEY, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS complaints (seq INTEGER PRIMARY KEY, no TEXT UNIQUE NOT NULL, worker_id TEXT NOT NULL,
                                       data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS callbacks (id INTEGER PRIMARY KEY AUTOINCREMENT, worker_id TEXT NOT NULL,
                                      complaint_no TEXT NOT NULL, state TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS handovers (id INTEGER PRIMARY KEY AUTOINCREMENT, call_id TEXT NOT NULL, worker_id TEXT,
                                      step TEXT NOT NULL, reason TEXT NOT NULL, created_at TEXT NOT NULL);
"""


def stamp(d: date, minute: int = 0) -> str:
    moment = datetime.combine(d, time(10, 0), tzinfo=timezone(timedelta(hours=5, minutes=30)))
    return (moment + timedelta(minutes=minute)).isoformat(timespec="milliseconds")


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


class Store:
    def __init__(self, path: str):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.lock = threading.RLock()
        with self.lock:
            self.db.executescript(SCHEMA)

    def get_call(self, call_id: str) -> CallSession | None:
        row = self.db.execute("SELECT data FROM calls WHERE id = ?", (call_id,)).fetchone()
        return CallSession.model_validate_json(row["data"]) if row else None

    def save_call(self, session: CallSession) -> None:
        self.db.execute("INSERT OR REPLACE INTO calls (id, data) VALUES (?, ?)",
                        (session.id, session.model_dump_json()))
        self.db.commit()

    def complaints(self) -> list[Complaint]:
        rows = self.db.execute("SELECT data FROM complaints ORDER BY seq").fetchall()
        return [Complaint.model_validate_json(r["data"]) for r in rows]

    def complaint(self, no: str) -> Complaint | None:
        row = self.db.execute("SELECT data FROM complaints WHERE no = ?", (no.upper(),)).fetchone()
        return Complaint.model_validate_json(row["data"]) if row else None

    def complaint_by_digits(self, digits: str) -> Complaint | None:
        for seq in {digits[-4:], digits[:4]}:
            if seq.isdigit():
                row = self.db.execute("SELECT data FROM complaints WHERE seq = ?", (int(seq),)).fetchone()
                if row:
                    return Complaint.model_validate_json(row["data"])
        return None

    def open_complaint_for(self, worker_id: str) -> Complaint | None:
        for c in reversed(self.complaints()):
            if c.worker_id == worker_id and c.state != ComplaintState.RESOLVED:
                return c
        return None

    def save_complaint(self, c: Complaint) -> None:
        self.db.execute("UPDATE complaints SET data = ? WHERE no = ?", (c.model_dump_json(), c.no))
        self.db.commit()

    def file_complaint(self, session: CallSession, draft: Draft, filed_on: date = DEMO_TODAY) -> Complaint:
        row = self.db.execute("SELECT MAX(seq) AS top FROM complaints").fetchone()
        seq = max(FIRST_COMPLAINT, (row["top"] or 0) + 1)
        complaint = Complaint(
            no=f"MK-{seq}",
            worker_id=draft.worker_id,
            filed_on=filed_on,
            draft=draft.model_copy(deep=True),
            call_id=session.id,
            timeline=[Event(at=now() if filed_on == DEMO_TODAY else stamp(filed_on), kind="filed",
                            note="Filed by voice on the helpline; acknowledgement read aloud")],
        )
        self.db.execute("INSERT INTO complaints (seq, no, worker_id, data) VALUES (?, ?, ?, ?)",
                        (seq, complaint.no, complaint.worker_id, complaint.model_dump_json()))
        self.db.commit()
        return complaint

    def set_callback_consent(self, no: str, consent: bool) -> None:
        c = self.complaint(no)
        c.callback_consent = consent
        c.timeline.append(Event(at=now(), kind="callback_consent",
                                note="Said yes to a callback" if consent else "Said no to a callback"))
        self.save_complaint(c)

    def log_handover(self, session: CallSession, reason: str) -> None:
        self.db.execute("INSERT INTO handovers (call_id, worker_id, step, reason, created_at) VALUES (?, ?, ?, ?, ?)",
                        (session.id, session.worker_id, session.step.value, reason, now()))
        self.db.commit()

    def handovers(self) -> list[dict]:
        rows = self.db.execute("SELECT * FROM handovers ORDER BY id DESC").fetchall()
        return [dict(r) for r in rows]

    def add_callback(self, worker_id: str, complaint_no: str) -> int:
        cur = self.db.execute("INSERT INTO callbacks (worker_id, complaint_no, state, created_at) VALUES (?, ?, ?, ?)",
                              (worker_id, complaint_no, "ringing", now()))
        self.db.commit()
        return cur.lastrowid

    def ringing_callback(self, worker_id: str) -> dict | None:
        row = self.db.execute("SELECT * FROM callbacks WHERE worker_id = ? AND state = 'ringing' ORDER BY id DESC",
                              (worker_id,)).fetchone()
        return dict(row) if row else None

    def callback(self, callback_id: int) -> dict | None:
        row = self.db.execute("SELECT * FROM callbacks WHERE id = ?", (callback_id,)).fetchone()
        return dict(row) if row else None

    def set_callback_state(self, callback_id: int, state: str) -> None:
        self.db.execute("UPDATE callbacks SET state = ? WHERE id = ?", (state, callback_id))
        self.db.commit()

    def callbacks_for(self, complaint_no: str) -> list[dict]:
        rows = self.db.execute("SELECT * FROM callbacks WHERE complaint_no = ? ORDER BY id", (complaint_no,)).fetchall()
        return [dict(r) for r in rows]

    def is_empty(self) -> bool:
        return self.db.execute("SELECT COUNT(*) AS n FROM complaints").fetchone()["n"] == 0

    def clear(self) -> None:
        self.db.executescript("DELETE FROM calls; DELETE FROM complaints; DELETE FROM callbacks; DELETE FROM handovers;")
        self.db.commit()
