from dataclasses import dataclass
from datetime import date

from .codes import CODES, Stage, StatusCode
from .law import DEMO_TODAY, compensation


@dataclass(frozen=True)
class Worker:
    id: str
    name_hi: str
    name_en: str
    gender: str
    relation: str
    relative_hi: str
    relative_en: str
    village_hi: str
    village_en: str
    block_hi: str
    block_en: str
    district_hi: str
    district_en: str
    state_en: str
    phone_last4: str
    extra_names: tuple[str, ...] = ()

    @property
    def card_last4(self) -> str:
        return self.id[-4:]

    @property
    def name_aliases(self) -> list[str]:
        return [self.name_hi, self.name_hi.split()[0], self.name_en, self.name_en.split()[0], *self.extra_names]

    @property
    def village_aliases(self) -> list[str]:
        return [self.village_hi, self.village_en]

    @property
    def relative_aliases(self) -> list[str]:
        return [self.relative_hi, self.relative_hi.split()[0], self.relative_en, self.relative_en.split()[0]]

    @property
    def relation_hi(self) -> str:
        return "पति" if self.relation == "husband" else "पिता"


@dataclass(frozen=True)
class Payment:
    worker_id: str
    muster_no: str
    fto_no: str | None
    work_hi: str
    work_en: str
    work_month: int
    days: int
    rate: int
    closure: date
    fto_signed: date | None
    sent: date | None
    credited: date | None
    code_key: str
    bank_hi: str
    bank_en: str
    account_last4: str

    @property
    def code(self) -> StatusCode:
        return CODES[self.code_key]

    @property
    def amount(self) -> int:
        return self.days * self.rate

    @property
    def unpaid(self) -> int:
        return 0 if self.code.stage == Stage.CREDITED else self.amount

    @property
    def compensation_act(self) -> float | None:
        if self.code.stage == Stage.NO_ATTENDANCE:
            return None
        return compensation(self.amount, self.closure, self.credited or DEMO_TODAY)

    @property
    def compensation_mis(self) -> float | None:
        if self.code.stage == Stage.NO_ATTENDANCE:
            return None
        return compensation(self.amount, self.closure, self.fto_signed or DEMO_TODAY)


def _w(id, name_hi, name_en, gender, relation, rel_hi, rel_en, vil_hi, vil_en, blk_hi, blk_en, dist_hi, dist_en,
       state_en, phone, extra=()) -> Worker:
    return Worker(id, name_hi, name_en, gender, relation, rel_hi, rel_en, vil_hi, vil_en, blk_hi, blk_en, dist_hi,
                  dist_en, state_en, phone, tuple(extra))


BSR = ("बुलंदशहर", "Bulandshahr")
MZF = ("मुज़फ़्फ़रपुर", "Muzaffarpur")
SKD = ("सिकंदराबाद", "Sikandrabad")
KHJ = ("खुर्जा", "Khurja")
GLT = ("गुलावठी", "Gulaothi")

WORKERS: dict[str, Worker] = {w.id: w for w in [
    _w("DEMO-UP-BSR-005-0142", "कमला देवी", "Kamla Devi", "F", "husband", "राम सिंह", "Ram Singh",
       "खैरपुर", "Khairpur", *SKD, *BSR, "Uttar Pradesh", "4826", ["कमला", "kamala"]),
    _w("DEMO-UP-BSR-005-0377", "राजेश कुमार", "Rajesh Kumar", "M", "father", "सूरजपाल", "Surajpal",
       "खैरपुर", "Khairpur", *SKD, *BSR, "Uttar Pradesh", "7314", ["राजेश"]),
    _w("DEMO-UP-BSR-005-0391", "राजेश कुमार", "Rajesh Kumar", "M", "father", "महेंद्र सिंह", "Mahendra Singh",
       "खैरपुर", "Khairpur", *SKD, *BSR, "Uttar Pradesh", "2290", ["राजेश"]),
    _w("DEMO-UP-BSR-005-0518", "सलमा बेगम", "Salma Begum", "F", "husband", "रफ़ीक़", "Rafiq",
       "चांदपुर", "Chandpur", *SKD, *BSR, "Uttar Pradesh", "1735", ["सलमा"]),
    _w("DEMO-UP-BSR-011-0623", "सुशीला", "Sushila", "F", "husband", "ओमप्रकाश", "Omprakash",
       "सैदपुर", "Saidpur", *GLT, *BSR, "Uttar Pradesh", "6051", ["सुशीला देवी", "sushila devi"]),
    _w("DEMO-UP-BSR-011-0734", "मुन्नी देवी", "Munni Devi", "F", "husband", "कल्लू", "Kallu",
       "मीरपुर", "Mirpur", *GLT, *BSR, "Uttar Pradesh", "8642", ["मुन्नी"]),
    _w("DEMO-UP-BSR-011-0855", "पूजा कुमारी", "Pooja Kumari", "F", "father", "रामवीर", "Ramveer",
       "बहादुरगढ़", "Bahadurgarh", *GLT, *BSR, "Uttar Pradesh", "4417", ["पूजा", "puja"]),
    _w("DEMO-UP-BSR-008-0906", "रमेश चंद", "Ramesh Chand", "M", "father", "हरीराम", "Hariram",
       "अहमदपुर", "Ahmadpur", *KHJ, *BSR, "Uttar Pradesh", "3907", ["रमेश"]),
    _w("DEMO-UP-BSR-008-1047", "गीता देवी", "Geeta Devi", "F", "husband", "सुनील", "Sunil",
       "नगला खुर्द", "Nagla Khurd", *KHJ, *BSR, "Uttar Pradesh", "5168", ["गीता", "gita"]),
    _w("DEMO-UP-BSR-008-1162", "श्याम लाल", "Shyam Lal", "M", "father", "भगवान दास", "Bhagwan Das",
       "भवानीपुर", "Bhawanipur", *KHJ, *BSR, "Uttar Pradesh", "9023", ["श्यामलाल", "shyamlal"]),
    _w("DEMO-BR-MZF-014-0287", "रीना देवी", "Reena Devi", "F", "husband", "दिनेश", "Dinesh",
       "माधोपुर", "Madhopur", "कुढ़नी", "Kurhani", *MZF, "Bihar", "6390", ["रीना", "rina"]),
    _w("DEMO-BR-MZF-009-0459", "मनोज पासवान", "Manoj Paswan", "M", "father", "रामदेव", "Ramdev",
       "बखरी", "Bakhri", "मुशहरी", "Musahari", *MZF, "Bihar", "2584", ["मनोज"]),
]}

POND = ("तालाब खुदाई", "pond digging")
ROAD = ("सड़क निर्माण", "road construction")
DRAIN = ("नाली निर्माण", "drain construction")
BUND = ("मेड़बंदी", "field bunding")
PLANT = ("पौधारोपण", "tree planting")

BARODA = ("बड़ौदा यूपी बैंक", "Baroda UP Bank")
PNB = ("पंजाब नेशनल बैंक", "Punjab National Bank")
SBI = ("भारतीय स्टेट बैंक", "State Bank of India")
IPPB = ("इंडिया पोस्ट पेमेंट्स बैंक", "India Post Payments Bank")
BGB = ("बिहार ग्रामीण बैंक", "Bihar Gramin Bank")


def _p(worker_id, muster, fto, work, month, days, closure, fto_signed, sent, credited, code, bank, acct) -> Payment:
    return Payment(worker_id, muster, fto, work[0], work[1], month, days, 300, closure, fto_signed, sent, credited,
                   code, bank[0], bank[1], acct)


d = date
PAYMENTS: dict[str, Payment] = {p.worker_id: p for p in [
    _p("DEMO-UP-BSR-005-0142", "DEMO-MR-30418", "DEMO-FTO-UP-77120", POND, 10, 12, d(2026, 10, 21), d(2026, 10, 28),
       d(2026, 10, 30), None, "INACTIVE_AADHAAR", BARODA, "3317"),
    _p("DEMO-UP-BSR-005-0377", "DEMO-MR-30502", "DEMO-FTO-UP-77655", ROAD, 10, 10, d(2026, 10, 31), d(2026, 11, 6),
       d(2026, 11, 9), None, "ACCOUNT_CLOSED", PNB, "9054"),
    _p("DEMO-UP-BSR-005-0391", "DEMO-MR-30577", "DEMO-FTO-UP-78013", ROAD, 11, 6, d(2026, 11, 7), d(2026, 11, 12),
       d(2026, 11, 14), d(2026, 11, 17), "CREDITED", PNB, "4410"),
    _p("DEMO-UP-BSR-005-0518", "DEMO-MR-30466", None, POND, 10, 11, d(2026, 10, 26), None, None, None,
       "NOT_GENERATED", BARODA, "6128"),
    _p("DEMO-UP-BSR-011-0623", "DEMO-MR-41207", "DEMO-FTO-UP-76988", BUND, 10, 14, d(2026, 10, 17), d(2026, 10, 26),
       d(2026, 10, 29), None, "AADHAAR_NOT_MAPPED", SBI, "2276"),
    _p("DEMO-UP-BSR-011-0734", "DEMO-MR-41390", "DEMO-FTO-UP-78164", PLANT, 11, 8, d(2026, 11, 3), d(2026, 11, 10),
       d(2026, 11, 12), None, "NAME_MISMATCH", IPPB, "8801"),
    _p("DEMO-UP-BSR-011-0855", "DEMO-MR-41455", None, POND, 11, 7, d(2026, 11, 6), None, None, None,
       "ATTENDANCE_MISSING", SBI, "5532"),
    _p("DEMO-UP-BSR-008-0906", "DEMO-MR-52231", "DEMO-FTO-UP-77341", DRAIN, 10, 9, d(2026, 10, 24), d(2026, 10, 31),
       d(2026, 11, 3), None, "NO_SUCH_ACCOUNT", BARODA, "1093"),
    _p("DEMO-UP-BSR-008-1047", "DEMO-MR-52108", "DEMO-FTO-UP-76402", DRAIN, 10, 12, d(2026, 10, 10), d(2026, 10, 19),
       d(2026, 10, 21), None, "ACCOUNT_FROZEN", PNB, "7765"),
    _p("DEMO-UP-BSR-008-1162", "DEMO-MR-52044", "DEMO-FTO-UP-76219", POND, 10, 13, d(2026, 10, 13), d(2026, 10, 20),
       None, None, "AWAITING_FUNDS", BARODA, "3389"),
    _p("DEMO-BR-MZF-014-0287", "DEMO-MR-61930", "DEMO-FTO-BR-55210", POND, 10, 10, d(2026, 10, 20), d(2026, 10, 27),
       d(2026, 10, 29), None, "KYC_PENDING", BGB, "4062"),
    _p("DEMO-BR-MZF-009-0459", "DEMO-MR-62077", "DEMO-FTO-BR-55388", ROAD, 10, 12, d(2026, 10, 28), d(2026, 11, 4),
       d(2026, 11, 6), None, "BANK_TECHNICAL", BGB, "7148"),
]}
