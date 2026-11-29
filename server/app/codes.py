from dataclasses import dataclass
from enum import StrEnum


class Stage(StrEnum):
    RETURNED = "returned"
    NOT_SENT = "not_sent"
    NO_ATTENDANCE = "no_attendance"
    SENT_PENDING = "sent_pending"
    CREDITED = "credited"


class Actor(StrEnum):
    WORKER_AT_BANK = "Worker, at the bank"
    OFFICE_WITH_PASSBOOK = "Block office, with the passbook copy"
    WORKER_AND_OFFICE = "Worker and block office"
    FAMILY_AND_OFFICE = "Family and block office"
    OFFICE = "Block office"
    OFFICE_OR_BANK = "Block office or bank"
    GOVERNMENT = "State and central fund release"
    MATE_OR_OFFICE = "Mate or rozgar sevak, then block office"
    NOBODY = "Nobody"


@dataclass(frozen=True)
class StatusCode:
    key: str
    stage: Stage
    official: str
    label_en: str
    label_hi: str
    actor: Actor
    reason_hi: str
    fix_hi: str
    reason_en: str
    fix_en: str
    hand_over: bool = False


CODES: dict[str, StatusCode] = {c.key: c for c in [
    StatusCode(
        "INACTIVE_AADHAAR", Stage.RETURNED, "APB 95: Inactive Aadhaar", "Inactive Aadhaar", "आधार खाते से हट गया",
        Actor.WORKER_AT_BANK,
        "आपका आधार पहले जिस बैंक खाते से जुड़ा था, वहाँ से हट गया है, इसलिए बैंक ने पैसा लौटा दिया।",
        "जिस खाते में पैसा चाहिए, उस बैंक में आधार और पासबुक लेकर जाइए, और आधार सीडिंग का फ़ॉर्म भरिए।",
        "The worker's Aadhaar was de-seeded from the bank account it was mapped to, so the bank returned the money.",
        "Take Aadhaar and passbook to the bank of the account the worker wants paid into, and fill the Aadhaar seeding form.",
    ),
    StatusCode(
        "AADHAAR_NOT_MAPPED", Stage.RETURNED, "APB 64 / APB 96: Aadhaar not mapped to account or bank",
        "Aadhaar not mapped", "आधार खाते से नहीं जुड़ा", Actor.WORKER_AT_BANK,
        "आपका आधार किसी बैंक खाते से ठीक से नहीं जुड़ा है, इसलिए पैसा खाते तक नहीं पहुँचा।",
        "बैंक शाखा या बैंक मित्र के पास आधार कार्ड और पासबुक ले जाइए, और आधार जोड़ने का सहमति फ़ॉर्म भरिए।",
        "The worker's Aadhaar is not mapped to any bank account, so the payment could not reach an account.",
        "Bank branch or bank mitra: bring Aadhaar card and passbook, and sign the Aadhaar seeding consent form.",
    ),
    StatusCode(
        "NO_SUCH_ACCOUNT", Stage.RETURNED, "ACH 2: No such account (also R03, R04)", "No such account",
        "खाता नंबर ग़लत", Actor.OFFICE_WITH_PASSBOOK,
        "रिकॉर्ड में आपका खाता नंबर या बैंक का कोड ग़लत लिखा है, इसलिए बैंक को आपका खाता नहीं मिला।",
        "पासबुक के पहले पन्ने की फ़ोटोकॉपी रोज़गार सेवक या ब्लॉक ऑफ़िस में दीजिए, ताकि सही नंबर चढ़ाया जाए।",
        "The account number or IFSC in the record is wrong, so the bank could not find the account.",
        "The worker gives a copy of the passbook's first page to the rozgar sevak or block office; the office corrects the record.",
    ),
    StatusCode(
        "ACCOUNT_CLOSED", Stage.RETURNED, "APB/ACH 1: Account closed (also R01, R02 transferred)", "Account closed",
        "खाता बंद", Actor.WORKER_AND_OFFICE,
        "जिस खाते में पैसा भेजा गया, वह खाता बंद हो चुका है।",
        "अपने चालू खाते की पासबुक ब्लॉक ऑफ़िस में दीजिए, और उसी खाते से आधार जुड़वाइए।",
        "The account the money was sent to is closed.",
        "The worker gives the passbook of the working account to the block office and seeds Aadhaar to that account.",
    ),
    StatusCode(
        "ACCOUNT_FROZEN", Stage.RETURNED, "68: Account blocked or frozen (also 62, R07/R08)", "Account frozen",
        "खाता रुका हुआ", Actor.WORKER_AT_BANK,
        "बैंक ने आपका खाता रोक रखा है, इसलिए उसमें पैसा जमा नहीं हुआ।",
        "बैंक शाखा जाकर खाता रुकने का कारण पूछिए और उसे चालू करवाइए, या कोई दूसरा चालू खाता दीजिए।",
        "The bank has blocked or frozen the account, so the credit failed.",
        "The worker asks the branch why the account is frozen and gets it reactivated, or gives anotthe working account.",
    ),
    StatusCode(
        "KYC_PENDING", Stage.RETURNED, "51: KYC documents pending (also 52)", "KYC pending", "केवाईसी अधूरा",
        Actor.WORKER_AT_BANK,
        "बैंक में आपके केवाईसी के काग़ज़ पूरे नहीं हैं, इसलिए खाता रुका हुआ है।",
        "आधार कार्ड और फ़ोटो लेकर बैंक शाखा में केवाईसी पूरा कराइए।",
        "The worker's KYC documents are incomplete at the bank, so the account is on hold.",
        "The worker completes KYC at the branch with Aadhaar card and a photo.",
    ),
    StatusCode(
        "DORMANT", Stage.RETURNED, "53 / 54: Account inoperative or dormant", "Dormant account", "खाता निष्क्रिय",
        Actor.WORKER_AT_BANK,
        "आपके खाते में लंबे समय से कोई लेन-देन नहीं हुआ, इसलिए बैंक ने खाता बंद-सा कर दिया है।",
        "बैंक शाखा में पहचान पत्र देकर खाता फिर से चालू करवाइए।",
        "No transaction for two years, so the bank marked the account dormant.",
        "The worker reactivates the account at the branch with an identity document.",
    ),
    StatusCode(
        "NAME_MISMATCH", Stage.RETURNED, "ACH 3: Account description does not tally (also 65, R05)", "Name mismatch",
        "नाम मेल नहीं खाता", Actor.OFFICE_WITH_PASSBOOK,
        "कार्ड पर लिखा आपका नाम और बैंक में लिखा नाम आपस में नहीं मिलते।",
        "पासबुक दिखाकर रोज़गार सेवक से कार्ड पर नाम वैसा ही करवाइए, जैसा बैंक में है।",
        "The name on the job card does not match the name in the bank's records.",
        "With the passbook, the rozgar sevak corrects the name on the job card to match the bank.",
    ),
    StatusCode(
        "BASIC_ACCOUNT_LIMIT", Stage.RETURNED, "57 / 58: Credit limit reached on a basic account",
        "Basic account limit", "छोटे खाते की सीमा पूरी", Actor.WORKER_AT_BANK,
        "आपका खाता छोटा बेसिक खाता है, और उसकी जमा करने की सीमा पूरी हो गई है।",
        "बैंक में पूरे केवाईसी काग़ज़ देकर इसे सामान्य बचत खाता बनवाइए।",
        "The worker's basic account has reached its credit limit.",
        "The worker converts it to a regular savings account at the branch with full KYC.",
    ),
    StatusCode(
        "FIRST_TXN_PENDING", Stage.RETURNED, "55 / 56: No first transaction yet", "First transaction pending",
        "पहला लेन-देन बाक़ी", Actor.WORKER_AT_BANK,
        "खाता खुलने के बाद उसमें पहला लेन-देन नहीं हुआ है।",
        "अपनी बैंक शाखा में जाकर थोड़ा पैसा जमा कीजिए या निकालिए, ताकि खाता चालू हो।",
        "The account has had no first transaction since it was opened.",
        "The worker deposits or withdraws a small amount at the home branch to activate it.",
    ),
    StatusCode(
        "REFER_TO_BRANCH", Stage.RETURNED, "70: Customer to refer to the branch", "Refer to branch",
        "बैंक शाखा जाना है", Actor.WORKER_AT_BANK,
        "बैंक ने कहा है कि आप ख़ुद शाखा आकर बात करें।",
        "बैंक शाखा जाकर पैसा लौटने का कारण पूछिए, फिर वह कारण रोज़गार सेवक को बताइए।",
        "The bank asks the worker to visit the branch in person.",
        "The worker asks the branch why the credit was returned and tells the rozgar sevak.",
    ),
    StatusCode(
        "INVALID_ACCOUNT_TYPE", Stage.RETURNED, "71: Invalid account type, such as loan or FD (also R12)",
        "Invalid account type", "ग़लत तरह का खाता", Actor.WORKER_AT_BANK,
        "आपका आधार ऐसे खाते से जुड़ा है जिसमें मज़दूरी नहीं आ सकती, जैसे लोन या एफ़डी वाला खाता।",
        "अपने बचत खाते से आधार जुड़वाइए।",
        "The worker's Aadhaar is mapped to an account that cannot take wages, such as a loan or FD account.",
        "The worker seeds Aadhaar to the savings account.",
    ),
    StatusCode(
        "BANK_TECHNICAL", Stage.RETURNED, "59 / 85: Bank network failure or participant not mapped",
        "Bank technical failure", "बैंक की तकनीकी गड़बड़ी", Actor.OFFICE_OR_BANK,
        "बैंक के सिस्टम की तकनीकी गड़बड़ी से पैसा नहीं पहुँचा। इसमें आपकी कोई ग़लती नहीं है।",
        "आपको कुछ नहीं करना है। ब्लॉक ऑफ़िस को भुगतान दोबारा भेजना है।",
        "A technical failure in the bank's system stopped the credit. The worker is not at fault.",
        "Nothing for the worker to do. The block office must re-send the payment.",
    ),
    StatusCode(
        "ACCOUNT_HOLDER_EXPIRED", Stage.RETURNED, "60 / R06: Account holder expired", "Account holder expired",
        "खाताधारक की मृत्यु दर्ज", Actor.FAMILY_AND_OFFICE,
        "बैंक के रिकॉर्ड में इस खाते के मालिक की मृत्यु दर्ज है।",
        "परिवार के वारिस का खाता देने के लिए ब्लॉक ऑफ़िस से बात करनी होगी।",
        "The bank's records show the account holder as deceased.",
        "The family speaks to the block office to give the legal heir's account.",
        hand_over=True,
    ),
    StatusCode(
        "ATTENDANCE_MISSING", Stage.NO_ATTENDANCE, "Not in e-muster: attendance not captured", "Attendance missing",
        "हाज़िरी दर्ज नहीं", Actor.MATE_OR_OFFICE,
        "आपकी हाज़िरी ऐप में दर्ज नहीं हुई, इसलिए भुगतान नहीं बना।",
        "मेट या रोज़गार सेवक से कहिए कि नेटवर्क की दिक़्क़त वाले नियम से आपकी हाज़िरी दर्ज करें।",
        "The worker's days were not captured in the e-muster (face check or app failure), so no wage list was made.",
        "The mate or rozgar sevak records the attendance under the network-exception rule.",
    ),
    StatusCode(
        "NOT_GENERATED", Stage.NOT_SENT, "Muster closed, no FTO yet (wage list pending at block)",
        "Payment order not made", "भुगतान आदेश नहीं बना", Actor.OFFICE,
        "आपकी हाज़िरी दर्ज है, पर ब्लॉक से अभी भुगतान आदेश नहीं बना। यह देरी दफ़्तर की तरफ़ से है।",
        "आपको कुछ नहीं करना है। भुगतान आदेश ब्लॉक ऑफ़िस को बनाना है।",
        "Attendance is recorded but the block has not generated the payment order. The delay is the office's.",
        "Nothing for the worker to do. The block office must generate and sign the FTO.",
    ),
    StatusCode(
        "AWAITING_FUNDS", Stage.NOT_SENT, "FTO signed, funds not yet released", "Awaiting funds",
        "सरकारी पैसा जारी नहीं", Actor.GOVERNMENT,
        "आपका भुगतान आदेश बन गया है, पर सरकार की तरफ़ से पैसा अभी जारी नहीं हुआ।",
        "बैंक जाने की ज़रूरत नहीं है। पैसा जारी करना सरकार का काम है।",
        "The payment order is signed, but government funds have not been released yet.",
        "No bank visit needed. Fund release is the government's step.",
    ),
    StatusCode(
        "BANK_PENDING", Stage.SENT_PENDING, "Sent, no bank response yet", "Bank response pending",
        "बैंक की ख़बर बाक़ी", Actor.OFFICE_OR_BANK,
        "पैसा भेजा गया है, पर बैंक से अभी पक्की ख़बर नहीं आई कि खाते में पहुँचा या नहीं।",
        "बैंक मित्र से बैलेंस पूछिए। पैसा न दिखे, तो शिकायत दर्ज कराइए।",
        "The payment was sent, but no confirmation has come back from the bank.",
        "The worker checks the balance with the bank mitra; if it has not arrived, files a complaint.",
    ),
    StatusCode(
        "CREDITED", Stage.CREDITED, "Credited", "Credited", "खाते में जमा", Actor.NOBODY,
        "पैसा आपके खाते में जमा हो गया है।",
        "पासबुक या बैंक मित्र से पैसा देख लीजिए।",
        "The wage was credited to the account.",
        "The worker can check the credit in the passbook or with the bank mitra.",
    ),
]}
