from datetime import date

from .engine import start_call, take_turn
from .models import ComplaintState, Event
from .store import Store, stamp

SEED_CALLS = [
    ("seed-geeta", date(2026, 11, 10),
     ["हिंदी", "हाँ", "अक्टूबर में बारह दिन नाली का काम किया, पैसा अभी तक नहीं आया", "गीता देवी, नगला खुर्द", "5168", "हाँ",
      "हाँ", "हाँ", "बस"], []),
    ("seed-salma", date(2026, 11, 20),
     ["हिंदी", "हाँ जी", "तालाब खुदाई के ग्यारह दिन का पैसा नहीं मिला", "सलमा बेगम, गाँव चांदपुर", "एक सात तीन पाँच", "हाँ",
      "हाँ सही है", "हाँ", "बस"],
     [(date(2026, 11, 24), ComplaintState.ENQUIRY, "enquiry_started", "Enquiry started by Programme Officer, Sikandrabad")]),
    ("seed-shyam", date(2026, 11, 26),
     ["हिंदी", "हां", "अक्टूबर में तेरह दिन तालाब खुदाई की, पैसा नहीं आया", "श्याम लाल, भवानीपुर", "9023", "हाँ", "हाँ",
      "नहीं", "बस"], []),
]


class DatedStore:
    def __init__(self, store: Store, filed_on: date):
        self.store = store
        self.filed_on = filed_on

    def __getattr__(self, name):
        return getattr(self.store, name)

    def file_complaint(self, session, draft):
        return self.store.file_complaint(session, draft, self.filed_on)


def seed(store: Store) -> None:
    for call_id, filed_on, script, changes in SEED_CALLS:
        session = start_call(call_id)
        dated = DatedStore(store, filed_on)
        for seq, line in enumerate(script, start=1):
            take_turn(session, seq, line, "voice", dated)
        for i, turn in enumerate(session.turns):
            turn.at = stamp(filed_on, i)
        store.save_call(session)
        complaint = store.complaint(session.complaint_no)
        for event in complaint.timeline:
            event.at = stamp(filed_on, len(session.turns))
        for when, state, kind, note in changes:
            complaint.state = state
            complaint.timeline.append(Event(at=stamp(when), kind=kind, note=note))
        store.save_complaint(complaint)
