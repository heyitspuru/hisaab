# Hisaab (हिसाब, "the account")

Hisaab is a voice helpline in Hindi and English for rural job-guarantee workers under VB-G RAM G, the law that replaced MGNREGA. The worker gives a missed call, picks Hindi or English, says her problem in her own words, and hears why her wage is stuck and the one step that fixes it. The helpline then files a dated complaint by voice and calls her back when an official re-sends the money.

Built for the Scaler × Wispr Flow "India Runs on Voice" hackathon, Round 2. Theme: public infrastructure and civic services.

## Run in 60 seconds

1. Install Docker Desktop (Mac or Windows) or Docker Engine with Compose v2 (Linux).
2. Clone and start:

	```sh
	git clone https://github.com/achalbajpai/mazdoori-kahan.git
	cd mazdoori-kahan
	docker compose up --build
	```

3. Open http://localhost:3000 in Chrome or Edge and allow the microphone. The page opens in English. To switch it to Hindi, press **हिंदी** at the top. The worker phone is under **Try the call**.

No keys are needed. Without a key, speech recognition runs in the browser and the app shows **Sarvam key not set**.

- Officials' dashboard: http://localhost:3000/admin (no login).
- Stop: press Ctrl+C, then run `docker compose down`.
- Port 3000 busy? Change `"3000:3000"` to `"3001:3000"` in `docker-compose.yml` and open http://localhost:3001.
- Use `localhost`, not your computer's network address. Browsers allow the microphone only on `localhost` or HTTPS.
- Optional key: copy `.env.example` to `.env`, set `SARVAM_API_KEY`, and run `docker compose up --build` again.

## Try the hero flow

Each line works by voice, by typing, or with the keypad. Typing and the keypad open from **More**. The steps use Hindi. The English call follows the list.

1. Press **Give a missed call**. The call cuts itself, so it costs the worker nothing, and the helpline calls back. Press **Answer**.
2. The helpline asks for a language, first in Hindi, then in English. Say **"हिंदी"** or press 1. For English, say **"English"** or press 2.
3. The helpline says it is a computer assistant, not a government line, and that the call is written down. Say **"हाँ"**.
4. Say the problem: **"अक्टूबर में दस दिन तालाब खुदाई की, पैसा नहीं आया"**.
5. Say a demo worker's name and village: **"कमला देवी, खैरपुर"**. Then say the last four digits of her phone: **"चार आठ दो छह"**.
6. Hear the diagnosis while a card shows where the wage stopped: work done 21 Oct, payment order 28 Oct, sent to bank 30 Oct, returned by the bank (code APB 95), not in the account. The helpline gives the one fix and says "क़ानून के हिसाब से ₹43.20 मुआवज़ा बनता है; मैंने इसे आपकी शिकायत में जोड़ दिया है". Say **"हाँ, लिख दो"**.
7. Check the complaint card. To correct a field, say it: **"नहीं, बारह दिन"**. Then say **"हाँ"**.
8. Hear the acknowledgement while a stamped receipt shows the tracking number, the date, the receiving officer's post, and the 7-working-day and 15-day deadlines. Say **"हाँ"** to a callback, then **"बस"** to hang up.
9. Open http://localhost:3000/admin in another tab, open the complaint, and press **Payment re-sent**. The worker's phone tab rings. Answer it. The helpline first asks who is speaking. Only after **Yes, it's me** does it say that the money was sent. The wage card then shows the payment leaving for the bank again today.
10. On a new call, say **"हिंदी"** and **"हाँ"**, then **"मेरी शिकायत का क्या हुआ"**, the tracking number (for example **"एम के एक शून्य शून्य चार"**), and the phone digits to hear the status.

In English, the same call takes **"English"**, **"yes"**, **"no wages for ten days of pond digging in October"**, **"Kamla Devi, Khairpur"**, **"four eight two six"**, **"yes, file it"**, **"no, twelve days"**, **"yes"**, **"yes"**, and **"that's all"**. Amounts are spoken as words, for example ₹43.20 as "43 rupees 20 paise". The callback uses the language the complaint was filed in.

The call screen shows one sentence at a time in the picked language. **More** holds the keypad, typing, **Hear again**, **Talk to a person**, and the full conversation. Say **"इंसान से बात"** or **"talk to a person"** at any step to hand over to a person. Beside the phone, the page shows the next line to say, and you can tap it instead of speaking. Without a microphone, typing opens by itself.

### Demo workers

All records are made up and every ID starts with `DEMO-`. Each worker shows a different payment status.

| Worker | Village, block, district | Husband or father | Phone ends | Status |
| --- | --- | --- | --- | --- |
| कमला देवी, Kamla Devi | Khairpur, Sikandrabad, Bulandshahr | Ram Singh | 4826 | Inactive Aadhaar (APB 95) |
| राजेश कुमार, Rajesh Kumar | Khairpur, Sikandrabad, Bulandshahr | Surajpal | 7314 | Account closed (APB/ACH 1) |
| राजेश कुमार, Rajesh Kumar | Khairpur, Sikandrabad, Bulandshahr | Mahendra Singh | 2290 | Credited |
| सलमा बेगम, Salma Begum | Chandpur, Sikandrabad, Bulandshahr | Rafiq | 1735 | Payment order not made (block delay) |
| सुशीला, Sushila | Saidpur, Gulaothi, Bulandshahr | Omprakash | 6051 | Aadhaar not linked (APB 64/96) |
| मुन्नी देवी, Munni Devi | Mirpur, Gulaothi, Bulandshahr | Kallu | 8642 | Name mismatch (ACH 3) |
| पूजा कुमारी, Pooja Kumari | Bahadurgarh, Gulaothi, Bulandshahr | Ramveer | 4417 | Attendance missing |
| रमेश चंद, Ramesh Chand | Ahmadpur, Khurja, Bulandshahr | Hariram | 3907 | No such account (ACH 2) |
| गीता देवी, Geeta Devi | Nagla Khurd, Khurja, Bulandshahr | Sunil | 5168 | Account frozen (68) |
| श्याम लाल, Shyam Lal | Bhawanipur, Khurja, Bulandshahr | Bhagwan Das | 9023 | Awaiting funds (FTO signed) |
| रीना देवी, Reena Devi | Madhopur, Kurhani, Muzaffarpur | Dinesh | 6390 | KYC pending (51) |
| मनोज पासवान, Manoj Paswan | Bakhri, Musahari, Muzaffarpur | Ramdev | 2584 | Bank technical failure (59) |

The two Rajesh Kumars in Khairpur show how the helpline tells people apart: it asks for the husband's or father's name. Geeta Devi, Salma Begum, and Shyam Lal already have complaints (MK-1001 to MK-1003), so the dashboard opens with one escalated, one under enquiry, and one new case.

## Why this exists

India has 11.13 crore active job-guarantee workers (VB-G RAM G portal, 27 Nov 2026). When a wage does not arrive, the reason sits in a payment record full of bank return codes that many workers cannot read. The Grievance Redressal Rules of 2 Nov 2026 accept complaints "through telephone, designated helplines", require an acknowledgement with a registration number, the date, and the receiving officer's designation, and set deadlines of 7 working days for the enquiry and 15 days for resolution. This helpline fills that slot by voice.

What the helpline says comes from fixed templates, never from an AI model:

- A plain reason in Hindi or English and the one fix, chosen by the payment's bank return code, with a card that shows where the wage stopped. The registry in [`server/app/codes.py`](server/app/codes.py) covers 14 bank return codes and 5 other statuses, and records who must act for the dashboard.
- Amounts, dates, and numbers spoken as words, for example ₹3,600 as "तीन हज़ार छह सौ रुपये" in Hindi and "3,600 rupees" in English.
- Delay compensation by the Act: unpaid wages × 0.05% × each day after day 16 from muster closure, counted to the payment date or today. The helpline adds it to the complaint and never promises it.
- The acknowledgement with all three items the rules require, read aloud.

The dashboard sorts complaints by legal clock and names who must act next. Each complaint shows what the worker said next to what was filed, the corrections she made by voice, and two compensation numbers side by side: the Act's, and what the government MIS method shows. The MIS counts delay only up to the FTO's second signature (CAG report on Karnataka, No. 13 of 2025), so it often shows ₹0.

## What works with no keys, and what a key adds

| Part | No keys (what you get from `docker compose up`) | With `SARVAM_API_KEY` |
| --- | --- | --- |
| Speech to text | Chrome or Edge recognition in `hi-IN` or `en-IN`, by the language picked | Sarvam Saaras v4 through `/api/stt` |
| Voice | 411 pre-recorded clips in Hindi and English, browser voice for other lines | Sarvam Bulbul v4 Flash through `/api/tts` for lines without a clip, with a Hindi or English voice by the line's script |
| Understanding | Built-in rules and Hindi number parser | Same rules. No AI model is used. |
| Call flow, complaints, dashboard, callback | Full | Full |

`GET /api/status` returns `{"sarvam": false}` or `{"sarvam": true}`, never the key itself.

## Real versus simulated

| Part | Real in this build | Simulated or not built |
| --- | --- | --- |
| Speech recognition and voice | Browser recognition, Sarvam clips, optional live Sarvam | None |
| Understanding | Rule-based parser: Hindi and English number words, Devanagari digits, letters, months, intents, fuzzy names | No AI model |
| Payment records | Official field names and bank return codes | 12 made-up workers, not connected to the scheme database |
| Complaint and acknowledgement | Stored in SQLite with legal deadlines | Not sent to a state grievance system |
| Phone line | Browser phone with a missed call and a callback | No real phone number in this build |
| Callback | The browser phone rings when an official presses **Payment re-sent** | No real outbound call |
| Today's date | Fixed at 30 Nov 2026 so compensation and deadlines stay stable | Real clock time of day |

## How it works

```
 Worker phone at /  (React)                       Officials' dashboard at /admin  (React)
  mic ─► browser or Sarvam STT ───► text ─┐         actions: Enquiry started, Payment re-sent, Resolved
  typing or keypad ───────────────────────┤                 │
  clip, Sarvam or browser voice ◄── reply ┤                 │
                                          ▼                 ▼
 FastAPI on port 3000 ── call state machine ── status-code registry ── hi/en templates ── SQLite
                         (server/app/engine.py)  (codes.py)            (replies.py)
                         rules + number parser (nlu.py, hindi.py), compensation and clocks (law.py)
```

The call is a typed state machine with one handler per step: language, consent, problem, name, disambiguation, phone check, diagnosis, read-back, correction, callback consent, status, and menu. Every turn carries a sequence number, so a retried request after a network failure returns the stored answer and never files twice.

| Route | What it does |
| --- | --- |
| `POST /api/calls` | Starts a call and returns the language menu |
| `POST /api/calls/{id}/turns` | Sends one turn (`text`, `source`, `seq`) and returns the reply |
| `GET /api/calls/{id}` | Restores a call after a reload |
| `GET /api/phone/{worker}/ringing` | Lets the phone poll for a callback |
| `POST /api/callbacks/{id}/answer` | Answers a callback and asks who is speaking |
| `POST /api/callbacks/{id}/heard` | Plays the message to the worker, or nothing private to anyone else |
| `GET /api/admin/complaints` | Lists complaints sorted by legal clock |
| `GET /api/admin/complaints/{no}` | Returns what she said, what was filed, compensation, and timeline |
| `POST /api/admin/complaints/{no}/actions` | Records an official action |
| `POST /api/stt`, `POST /api/tts` | Sarvam speech, or HTTP 503 when no key is set |
| `GET /api/status`, `GET /healthz` | Key status as booleans, and the health check |

## States the app handles

- **Microphone denied**: a banner explains it, and the call continues by typing or keypad.
- **Not understood twice**: the helpline asks for the keypad (numbers) or typing (names), or shows **Yes** and **No** buttons.
- **Silence**: the helpline asks once more. A second silence offers typing or the keypad.
- **Network failure**: the phone retries three times, keeps her words, and offers **Send again**. A reload resumes the call where it left off.
- **"इंसान से बात"** or **"talk to a person"**: hands over to a person at any step and logs it on the dashboard.

## Safety and privacy

- The opening line says it is a computer assistant, not a government line, and that the call is written down.
- It never asks for an OTP, a PIN, or a full Aadhaar number.
- It reads no record until the last four phone digits match. Two wrong tries hand over to a person.
- It reads the complaint back and files only after a spoken yes.
- It calls back only people who said yes to a callback, and the callback first asks who is speaking. If someone else answers, it shares no details.
- The transcript stores the phone digits masked.
- All data in this repository is made up. Keys stay in `.env`, which git ignores.
- Chrome's speech recognition sends audio to a Google server. Sarvam speech sends audio to Sarvam.

## Test results

Measured on 29 Nov 2026 on an Apple Silicon Mac.

| Test | How | Result |
| --- | --- | --- |
| Automated tests | `pytest` in `server/` | 178 passed |
| Compensation formula | 8 cases, including the day-16 boundary and paise rounding | Passed |
| Hindi parser | 21 digit forms, 11 amounts, 6 day forms, 11 month spellings, 23 intents, and every number from 0 to 1,99,999 in steps of 7 read back from Hindi words | Passed |
| Status templates | All 19 statuses: amount, days, date, reason, fix, compensation wording, no digits left in spoken text, and the wage track stop where the money stopped | Passed |
| Full calls through the API | Language choice by voice and keypad, hero call with correction and callback in Hindi and in English, a callback answered by someone else, status check, handover, silence, misunderstanding, disambiguation, retry | Passed |
| Clean clone with no `.env` | `git clone`, then `docker compose up --build` with no build cache | Worked: built in 15 s with base images already pulled, healthy 6 s after start, image 178 MB. Port 3000 was in use on the test machine, so the run published host port 3001. |
| Browser run of the Docker build | Headless Chrome 158 driven by puppeteer-core at 390×844 and 1440×900, with a scripted speech recognizer standing in for the microphone | Passed: language choice, the English hero call with a spoken correction, dashboard and complaint page, **Payment re-sent** ringing the phone, the who-is-speaking check and the English callback, a Hindi call at desktop size, silence, not understood twice, network failure with resend, reload with resume, microphone denied, and handover through **More** |
| Sarvam key path | `/api/tts` in English, and `/api/stt` in English and Hindi, through the running container | All HTTP 200: 2.8 s of English audio in 1.0 s, the English transcript in 0.43 s, and the Hindi transcript in 0.39 s, word for word |
| Reply delay readout | End of speech to start of reply audio, scripted input, recorded clips, local container | 0.14 to 0.16 s. Real recognition time is not included. |
| Real users | Job-card holders finishing the call unaided | Not measured yet |

Run the tests:

```sh
cd server
pip install -r requirements.txt pytest
python -m pytest
```

## Run without Docker

```sh
cd server && pip install -r requirements.txt && uvicorn app.main:app --port 8000
cd web && npm ci && npm run dev
```

Open the address Vite prints. It sends `/api` to port 8000.

## Limitations

- The records are made up and not connected to the scheme database, which has no public API. A state would grant access.
- Voice input works best in Chrome or Edge. Firefox has no speech recognition, so it falls back to typing.
- The browser voice depends on the device. Lines without a clip, such as a changed read-back, use it.
- There is no real phone line in this build.
- Working days skip Sundays only. State holiday lists vary.
- The helpline is not an official government service. Until a state adopts it, the number it gives is a tracking number.
- It has not been tested with real job-card holders yet.

## Built during Round 2

The first commit is from 29 Nov 2026. Count the commits with `git rev-list --count HEAD`.

## License

MIT. All data in this repository is made up.
