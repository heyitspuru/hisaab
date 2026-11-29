import re


class Call:
    def __init__(self, client, language="हिंदी"):
        self.client = client
        first = client.post("/api/calls").json()
        self.id = first["id"]
        self.seq = 0
        self.state = first
        if language:
            self.say(language)

    def say(self, text, source="voice"):
        self.seq += 1
        self.state = self.client.post(f"/api/calls/{self.id}/turns",
                                      json={"seq": self.seq, "text": text, "source": source}).json()
        return self.state["reply"]

    def silence(self):
        self.seq += 1
        self.state = self.client.post(f"/api/calls/{self.id}/turns", json={"seq": self.seq, "source": "silence"}).json()
        return self.state["reply"]


def test_full_hero_call_files_a_complaint_officials_act_and_her_phone_rings(client):
    call = Call(client)
    assert "कंप्यूटर सहायक" in call.state["reply"]["hi"]
    assert "सरकारी लाइन नहीं" in call.state["reply"]["hi"]
    call.say("हाँ")
    call.say("अक्टूबर में दस दिन तालाब खुदाई की, पैसा नहीं आया")
    assert call.state["step"] == "ask_name"
    assert "कमला देवी जी" in call.say("मेरा नाम कमला देवी, गाँव खैरपुर")["hi"]
    diagnosis = call.say("चार आठ दो छह")
    assert call.state["worker_id"] == "DEMO-UP-BSR-005-0142"
    assert "₹3,600" in diagnosis["hi"] and "30 अक्टूबर" in diagnosis["hi"]
    assert "क़ानून के हिसाब से ₹43.20 मुआवज़ा बनता है; मैंने इसे आपकी शिकायत में जोड़ दिया है।" in diagnosis["hi"]
    assert diagnosis["hi"].endswith("शिकायत लिख दूँ?")
    readback = call.say("हाँ, लिख दो")
    assert "10 दिन" in readback["hi"]
    corrected = call.say("नहीं, बारह दिन")
    assert "अब 12 दिन" in corrected["hi"]
    ack = call.say("हाँ")
    assert "शिकायत नंबर MK-1004" in ack["hi"]
    assert "कार्यक्रम अधिकारी, सिकंदराबाद ब्लॉक" in ack["hi"]
    assert "8 दिसंबर" in ack["hi"] and "15 दिसंबर" in ack["hi"]
    call.say("हाँ")
    assert call.state["step"] == "menu"

    rows = client.get("/api/admin/complaints").json()["complaints"]
    mine = next(r for r in rows if r["no"] == "MK-1004")
    assert mine["callback_consent"] is True
    assert mine["compensation_act"] == 43.2 and mine["compensation_mis"] == 0.0
    assert [r["clock"]["sort"] for r in rows] == sorted(r["clock"]["sort"] for r in rows)

    detail = client.get("/api/admin/complaints/MK-1004").json()
    assert detail["corrections"] == [{"field": "days", "old": "10", "new": "12", "said": "नहीं, बारह दिन"}]
    assert any(s["hi"] == "अक्टूबर में दस दिन तालाब खुदाई की, पैसा नहीं आया" for s in detail["said"])
    assert next(f for f in detail["filed"] if f["label"] == "Days worked")["value"] == "12"
    assert all("4826" not in t["hi"] and "चार आठ दो छह" not in t["hi"] for t in detail["transcript"])

    assert client.get("/api/phone/DEMO-UP-BSR-005-0142/ringing").json()["callback"] is None
    client.post("/api/admin/complaints/MK-1004/actions", json={"action": "payment_resent"})
    client.post("/api/admin/complaints/MK-1004/actions", json={"action": "payment_resent"})
    ringing = client.get("/api/phone/DEMO-UP-BSR-005-0142/ringing").json()["callback"]
    assert ringing["complaint_no"] == "MK-1004"
    answered = client.post(f"/api/callbacks/{ringing['id']}/answer").json()
    assert "क्या कमला देवी जी बात कर रही हैं?" in answered["ask"]["hi"]
    assert "₹" not in answered["ask"]["hi"]
    heard = client.post(f"/api/callbacks/{ringing['id']}/heard", json={"by": "worker"}).json()
    assert "₹3,600" in heard["reply"]["hi"] and "दोबारा भेज दिए" in heard["reply"]["hi"]
    assert client.get("/api/phone/DEMO-UP-BSR-005-0142/ringing").json()["callback"] is None
    kinds = [e["kind"] for e in client.get("/api/admin/complaints/MK-1004").json()["timeline"]]
    assert kinds.count("payment_resent") == 1 and kinds.count("callback_heard_worker") == 1


def test_callback_shares_no_details_when_someone_else_answers(client):
    client.post("/api/admin/complaints/MK-1001/actions", json={"action": "payment_resent"})
    ringing = client.get("/api/phone/DEMO-UP-BSR-008-1047/ringing").json()["callback"]
    client.post(f"/api/callbacks/{ringing['id']}/answer")
    other = client.post(f"/api/callbacks/{ringing['id']}/heard", json={"by": "other"}).json()["reply"]["hi"]
    assert "₹" not in other and "MK-1001" not in other and "गीता" not in other
    notes = [e["note"] for e in client.get("/api/admin/complaints/MK-1001").json()["timeline"]]
    assert "Someone else answered the callback; no details were shared" in notes


def test_status_check_by_speaking_the_number_needs_the_complainants_phone_digits(client):
    call = Call(client)
    call.say("हाँ")
    assert call.say("मेरी शिकायत का क्या हुआ")["expect"] == "complaint_no"
    assert "पक्का करने के लिए" in call.say("एम के एक शून्य शून्य एक")["hi"]
    status = call.say("पांच एक छह आठ")
    assert "MK-1001" in status["hi"] and "गीता देवी" in status["hi"]
    assert "ज़िला स्तर" in status["hi"]


def test_wrong_phone_digits_twice_hands_over_without_reading_details(client):
    call = Call(client)
    call.say("हाँ")
    call.say("पैसा नहीं आया")
    call.say("कमला देवी खैरपुर")
    assert "मेल नहीं खाए" in call.say("1111")["hi"]
    reply = call.say("2222")
    assert call.state["handed_over"] is True
    assert "₹" not in reply["hi"]
    assert client.get("/api/admin/complaints").json()["handovers"][0]["reason"] == "phone digits did not match twice"


def test_asking_for_a_person_hands_over_at_any_step(client):
    call = Call(client)
    call.say("हाँ")
    call.say("सितंबर का पैसा नहीं आया")
    reply = call.say("मुझे इंसान से बात करनी है")
    assert reply["end"] is True and call.state["handed_over"] is True
    handover = client.get("/api/admin/complaints").json()["handovers"][0]
    assert handover["step"] == "ask_name" and handover["reason"] == "asked for a person"


def test_silence_reprompts_once_then_offers_keypad(client):
    call = Call(client)
    call.say("हाँ")
    call.say("पैसा नहीं आया")
    call.say("गीता देवी, नगला खुर्द")
    first = call.silence()
    assert first["hi"].startswith("मुझे आवाज़ नहीं आई।") and "आख़िरी चार अंक" in first["hi"]
    assert first["input"] == "voice"
    second = call.silence()
    assert second["input"] == "keypad"


def test_not_understood_twice_switches_to_typing_or_keypad(client):
    call = Call(client)
    call.say("हाँ")
    call.say("पैसा नहीं आया")
    assert call.say("उम्म")["input"] == "voice"
    assert call.say("पता नहीं")["input"] == "text"
    assert "आख़िरी चार अंक" in call.say("Geeta Devi, Nagla Khurd", source="typed")["hi"]
    call.say("बीस")
    assert call.say("तीस")["input"] == "keypad"
    assert "₹3,600" in call.say("5168", source="keypad")["hi"]


def test_same_name_asks_for_husband_or_father_then_reads_the_right_record(client):
    call = Call(client)
    call.say("हाँ")
    call.say("नवंबर का पैसा")
    assert "2 लोग मिले" in call.say("राजेश कुमार, खैरपुर")["hi"]
    call.say("पिता का नाम महेंद्र सिंह")
    reply = call.say("2290")
    assert "अच्छी ख़बर" in reply["hi"] and "₹1,800" in reply["hi"]


def test_retrying_a_turn_after_a_network_failure_does_not_repeat_its_effect(client):
    call = Call(client)
    for text in ["हाँ", "पैसा नहीं आया", "श्याम लाल, भवानीपुर", "9023"]:
        call.say(text)
    assert "पहले से दर्ज है, नंबर MK-1003" in call.state["reply"]["hi"]

    other = Call(client)
    for text in ["हाँ", "पैसा नहीं आया", "रमेश चंद, अहमदपुर", "3907", "हाँ", "हाँ"]:
        other.say(text)
    retried = client.post(f"/api/calls/{other.id}/turns", json={"seq": other.seq, "text": "हाँ"}).json()
    assert retried["reply"] == other.state["reply"]
    assert [r["no"] for r in client.get("/api/admin/complaints").json()["complaints"]].count("MK-1004") == 1
    assert len(client.get("/api/admin/complaints").json()["complaints"]) == 4


def test_call_starts_with_a_language_choice_and_runs_in_english(client):
    call = Call(client, language=None)
    menu = call.state["reply"]
    assert menu["expect"] == "lang" and "हिंदी" in menu["hi"] and "English" in menu["en"]
    assert call.say("English")["lang"] == "en"
    assert "computer assistant" in call.state["reply"]["en"]
    call.say("yes")
    call.say("my October wages for ten days of pond digging did not come")
    assert "Kamla Devi" in call.say("Kamla Devi, Khairpur")["en"]
    diagnosis = call.say("four eight two six")
    assert diagnosis["lang"] == "en"
    assert "3,600 rupees" in " ".join(diagnosis["speech_en"])
    assert "43 rupees 20 paise" in " ".join(diagnosis["speech_en"])
    said = [turn["hi"] for turn in call.state["turns"] if turn["who"] == "worker"]
    assert not any(re.search("[\u0900-\u097f]", line) for line in said)
    assert "10 days" in call.say("yes")["en"]
    assert "Corrected: now 12 days" in call.say("no, twelve days")["en"]
    ack = call.say("yes")
    assert "M K, 1 0 0 4" in " ".join(ack["speech_en"])
    call.say("yes")
    assert client.get("/api/admin/complaints/MK-1004").json()["lang"] == "en"
    client.post("/api/admin/complaints/MK-1004/actions", json={"action": "payment_resent"})
    ringing = client.get("/api/phone/DEMO-UP-BSR-005-0142/ringing").json()["callback"]
    assert client.post(f"/api/callbacks/{ringing['id']}/answer").json()["ask"]["lang"] == "en"


def test_language_menu_accepts_keypad_digits(client):
    call = Call(client, language=None)
    assert call.say("1", source="keypad")["lang"] == "hi"
    assert "कंप्यूटर सहायक" in call.state["reply"]["hi"]


def test_saying_no_to_consent_ends_the_call_without_records(client):
    call = Call(client)
    reply = call.say("नहीं")
    assert reply["end"] is True and call.state["step"] == "ended"


def test_status_endpoint_returns_booleans_only(client):
    assert client.get("/api/status").json() == {"sarvam": False}
    assert client.post("/api/tts", json={"text": "नमस्ते"}).status_code == 503
