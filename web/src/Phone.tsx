import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, type Callback, type CallView, type Card, type DemoWorker, type Line, NetworkError, type Reply, type Source, type Turn } from "./api";
import {
  HangUpIcon,
  KeyboardIcon,
  KeypadIcon,
  MicIcon,
  PersonIcon,
  PhoneIcon,
  RepeatIcon,
  SendIcon,
  SpeakerIcon,
} from "./icons";
import { BrowserListener, type Listener, Player, recognitionSupported, recorderSupported, Ringer, SarvamListener } from "./voice";

type Mode = "home" | "dialing" | "missed" | "incoming" | "call" | "ended" | "callback_ringing" | "callback";
type Panel = "none" | "text" | "keypad";
type Banner = { kind: "denied" | "unsupported" | "retrying" | "failed" | "resumed" | "listen_error"; text: string; en: string };

interface Bubble {
  who: "worker" | "helpline";
  hi: string;
  en: string;
  lines?: Line[];
  card?: Card | null;
  source?: string | null;
  pending?: boolean;
}

interface Pending {
  seq: number;
  text: string | null;
  source: Source;
  t0: number;
}

const CALL_KEY = "mk_call";
const OWNER_KEY = "mk_phone_owner";
const RETRY_DELAYS = [1000, 2000, 4000];

function readStore(storage: "local" | "session", key: string): string | null {
  try {
    return (storage === "local" ? localStorage : sessionStorage).getItem(key);
  } catch {
    return null;
  }
}

function writeStore(storage: "local" | "session", key: string, value: string | null) {
  try {
    const s = storage === "local" ? localStorage : sessionStorage;
    if (value === null) s.removeItem(key);
    else s.setItem(key, value);
  } catch {
    return;
  }
}

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

function toBubbles(turns: Turn[]): Bubble[] {
  return turns.map((t) => ({ who: t.who, hi: t.hi, en: t.en, lines: t.lines, card: t.card, source: t.source }));
}

const LABELS = ["कारण:", "अब क्या करें:"];

function HindiLine({ text }: { text: string }) {
  const label = LABELS.find((l) => text.startsWith(l));
  const cls = text.includes("मुआवज़ा बनता है") ? "hi line comp" : text.endsWith("?") ? "hi line ask" : "hi line";
  if (!label) return <p className={cls}>{text}</p>;
  return (
    <p className={cls}>
      <b>{label}</b>
      {text.slice(label.length)}
    </p>
  );
}

function Receipt({ card }: { card: Card }) {
  return (
    <div className="receipt">
      <p className="receipt-title">शिकायत की पावती · Acknowledgement</p>
      <p className="receipt-no">{card.no}</p>
      <dl>
        <dt>तारीख़</dt>
        <dd>{card.date}</dd>
        <dt>अधिकारी</dt>
        <dd>{card.officer}<span className="en">{card.officer_en}</span></dd>
        <dt>जाँच</dt>
        <dd>{card.enquiry} तक<span className="en">7 working days</span></dd>
        <dt>समाधान</dt>
        <dd>{card.resolution} तक<span className="en">15 days</span></dd>
      </dl>
    </div>
  );
}

function HelplineText({ bubble }: { bubble: Bubble }) {
  const lines = bubble.lines?.length ? bubble.lines : [{ hi: bubble.hi, en: bubble.en }];
  if (!bubble.card) return <>{lines.map((l, i) => <HindiLine key={i} text={l.hi} />)}</>;
  return (
    <>
      <HindiLine text={lines[0].hi} />
      <Receipt card={bubble.card} />
      <HindiLine text={lines[lines.length - 1].hi} />
    </>
  );
}

function median(values: number[]): number {
  const sorted = [...values].sort((a, b) => a - b);
  const mid = Math.floor(sorted.length / 2);
  return sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
}

function formatClock(seconds: number) {
  return `${String(Math.floor(seconds / 60)).padStart(2, "0")}:${String(seconds % 60).padStart(2, "0")}`;
}

function formatDay(iso: string) {
  return new Date(`${iso}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
}

export function Phone() {
  const [mode, setMode] = useState<Mode>("home");
  const [sarvam, setSarvam] = useState<boolean | null>(null);
  const [demo, setDemo] = useState<{ today: string; workers: DemoWorker[] } | null>(null);
  const [call, setCall] = useState<CallView | null>(null);
  const [bubbles, setBubbles] = useState<Bubble[]>([]);
  const [reply, setReply] = useState<Reply | null>(null);
  const [listening, setListening] = useState(false);
  const [interim, setInterim] = useState("");
  const [speaking, setSpeaking] = useState(false);
  const [busy, setBusy] = useState(false);
  const [panel, setPanel] = useState<Panel>("none");
  const [banner, setBanner] = useState<Banner | null>(null);
  const [delays, setDelays] = useState<number[]>([]);
  const [failed, setFailed] = useState<Pending | null>(null);
  const [owner, setOwner] = useState<string | null>(() => readStore("local", OWNER_KEY));
  const [callback, setCallback] = useState<Callback | null>(null);
  const [seconds, setSeconds] = useState(0);
  const [typed, setTyped] = useState("");
  const [digits, setDigits] = useState("");
  const [micDenied, setMicDenied] = useState(false);

  const player = useMemo(() => new Player(), []);
  const ringer = useMemo(() => new Ringer(), []);
  const listener = useRef<Listener | null>(null);
  const seqRef = useRef(0);
  const holdStart = useRef(0);
  const scroller = useRef<HTMLDivElement>(null);
  const callIdRef = useRef<string | null>(null);

  const canSpeak = !micDenied && (sarvam ? recorderSupported : recognitionSupported);

  useEffect(() => {
    void player.load();
    api.status().then((s) => {
      setSarvam(s.sarvam);
      player.sarvam = s.sarvam;
    }).catch(() => setSarvam(false));
    api.demo().then(setDemo).catch(() => setDemo(null));
    const saved = readStore("session", CALL_KEY);
    if (saved) {
      api.getCall(saved).then((view) => {
        if (view.ended) return writeStore("session", CALL_KEY, null);
        callIdRef.current = view.id;
        seqRef.current = view.seq;
        setCall(view);
        setBubbles(toBubbles(view.turns));
        setReply(view.reply);
        setMode("call");
        setBanner({ kind: "resumed", text: "कॉल वहीं से फिर जुड़ गई जहाँ छूटी थी।", en: "Call resumed where it left off." });
      }).catch(() => writeStore("session", CALL_KEY, null));
    }
    return () => {
      player.stop();
      ringer.stop();
      listener.current?.abort();
    };
  }, [player, ringer]);

  useEffect(() => {
    scroller.current?.scrollTo({ top: scroller.current.scrollHeight, behavior: "smooth" });
  }, [bubbles, interim]);

  useEffect(() => {
    if (mode !== "call" && mode !== "callback") return;
    setSeconds(0);
    const timer = window.setInterval(() => setSeconds((s) => s + 1), 1000);
    return () => window.clearInterval(timer);
  }, [mode]);

  useEffect(() => {
    if (!owner || (mode !== "home" && mode !== "ended")) return;
    let alive = true;
    const poll = async () => {
      try {
        const { callback: ringing } = await api.ringing(owner);
        if (alive && ringing) {
          setCallback(ringing);
          setMode("callback_ringing");
          ringer.start();
        }
      } catch {
        return;
      }
    };
    void poll();
    const timer = window.setInterval(poll, 2000);
    const onVisible = () => document.visibilityState === "visible" && void poll();
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      alive = false;
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, [owner, mode, ringer]);

  useEffect(() => {
    if (mode !== "callback_ringing" || !callback) return;
    const timer = window.setTimeout(() => {
      ringer.stop();
      void api.missed(callback.id);
      setCallback(null);
      setBanner({ kind: "failed", text: "मिस्ड कॉल: मज़दूरी कहाँ। शिकायत नंबर बोलकर स्थिति पूछ सकते हैं।", en: "Missed call from Mazdoori Kahan." });
      setMode("ended");
    }, 30000);
    return () => window.clearTimeout(timer);
  }, [mode, callback, ringer]);

  const speak = useCallback(async (r: Reply, t0?: number) => {
    setSpeaking(true);
    await player.play(r.speech, () => {
      if (t0 !== undefined) setDelays((d) => [...d, (performance.now() - t0) / 1000]);
    });
    setSpeaking(false);
  }, [player]);

  const endCall = useCallback(() => {
    listener.current?.abort();
    player.stop();
    setListening(false);
    setSpeaking(false);
    setPanel("none");
    writeStore("session", CALL_KEY, null);
    setMode("ended");
  }, [player]);

  const applyView = useCallback((view: CallView) => {
    setCall(view);
    setBubbles(toBubbles(view.turns));
    setReply(view.reply);
    if (view.worker_id) {
      setOwner(view.worker_id);
      writeStore("local", OWNER_KEY, view.worker_id);
    }
    const r = view.reply;
    if (r?.input === "keypad") setPanel("keypad");
    else if (r?.input === "text" && r.expect !== "yesno") setPanel("text");
    else if (r && r.input === "voice" && canSpeak) setPanel("none");
  }, [canSpeak]);

  const deliver = useCallback(async (p: Pending) => {
    const id = callIdRef.current;
    if (!id) return;
    setBusy(true);
    setFailed(null);
    for (let attempt = 0; attempt <= RETRY_DELAYS.length; attempt++) {
      try {
        const view = await api.turn(id, p.seq, p.text, p.source);
        setBanner((b) => (b?.kind === "retrying" || b?.kind === "failed" ? null : b));
        setBusy(false);
        applyView(view);
        if (view.reply) {
          await speak(view.reply, p.t0);
          if (view.reply.end) window.setTimeout(endCall, 600);
        }
        return;
      } catch (err) {
        if (!(err instanceof NetworkError) || attempt === RETRY_DELAYS.length) break;
        setBanner({
          kind: "retrying",
          text: `नेटवर्क नहीं मिला। फिर से भेज रही हूँ… (${attempt + 1}/${RETRY_DELAYS.length})`,
          en: `Network problem. Retrying (${attempt + 1}/${RETRY_DELAYS.length})`,
        });
        await sleep(RETRY_DELAYS[attempt]);
      }
    }
    setBusy(false);
    setFailed(p);
    setBanner({ kind: "failed", text: "नेटवर्क नहीं मिला। आपकी बात सुरक्षित है, दोबारा भेजिए।", en: "Could not reach the helpline. Your words are kept: send again." });
  }, [applyView, speak, endCall]);

  const send = useCallback((text: string | null, source: Source, t0 = performance.now()) => {
    if (busy || !callIdRef.current) return;
    player.stop();
    seqRef.current += 1;
    const p = { seq: seqRef.current, text, source, t0 };
    if (text) setBubbles((b) => [...b, { who: "worker", hi: text, en: "…", source, pending: true }]);
    setInterim("");
    void deliver(p);
  }, [busy, deliver, player]);

  const giveMissedCall = useCallback(() => {
    setBanner(null);
    setMode("dialing");
    window.setTimeout(() => setMode("missed"), 1400);
    window.setTimeout(() => {
      setMode("incoming");
      ringer.start();
    }, 2800);
  }, [ringer]);

  const answer = useCallback(async () => {
    ringer.stop();
    setMode("call");
    setBubbles([]);
    setDelays([]);
    setPanel(canSpeak ? "none" : "text");
    try {
      const view = await api.startCall();
      callIdRef.current = view.id;
      seqRef.current = view.seq;
      writeStore("session", CALL_KEY, view.id);
      applyView(view);
      if (view.reply) await speak(view.reply);
    } catch {
      setBanner({ kind: "failed", text: "हेल्पलाइन से नहीं जुड़ पाए। थोड़ी देर बाद फिर कोशिश कीजिए।", en: "Could not reach the helpline. Try again shortly." });
      setMode("home");
    }
  }, [ringer, canSpeak, applyView, speak]);

  const decline = useCallback(() => {
    ringer.stop();
    setMode("home");
  }, [ringer]);

  const answerCallback = useCallback(async () => {
    if (!callback) return;
    ringer.stop();
    setMode("callback");
    setDelays([]);
    try {
      const { reply: r } = await api.answer(callback.id);
      setBubbles([{ who: "helpline", hi: r.hi, en: r.en, lines: r.lines }]);
      setReply(r);
      await speak(r);
    } catch {
      setBubbles([]);
    }
    setCallback(null);
    window.setTimeout(() => setMode((m) => (m === "callback" ? "ended" : m)), 4000);
  }, [callback, ringer, speak]);

  const declineCallback = useCallback(() => {
    ringer.stop();
    if (callback) void api.missed(callback.id);
    setCallback(null);
    setMode("ended");
  }, [callback, ringer]);

  const startListening = useCallback(() => {
    if (busy || listening) return;
    player.stop();
    setSpeaking(false);
    setBanner((b) => (b?.kind === "listen_error" || b?.kind === "resumed" ? null : b));
    const l: Listener = sarvam ? new SarvamListener() : new BrowserListener();
    listener.current = l;
    setListening(true);
    setInterim("");
    l.start({
      onInterim: setInterim,
      onFinal: (text, end) => {
        setListening(false);
        send(text, "voice", end);
      },
      onSilence: () => {
        setListening(false);
        send(null, "silence");
      },
      onDenied: () => {
        setListening(false);
        setMicDenied(true);
        setPanel("text");
        setBanner({ kind: "denied", text: "माइक की इजाज़त नहीं मिली। नीचे लिखकर या नंबर दबाकर जवाब दीजिए।", en: "Microphone blocked. Answer by typing or with the keypad below." });
      },
      onFailed: (reason) => {
        setListening(false);
        setBanner({
          kind: "listen_error",
          text: reason === "network" ? "आवाज़ पहचानने के लिए इंटरनेट चाहिए। फिर बोलिए या लिखिए।" : "आवाज़ नहीं पहचान पाई। फिर बोलिए या लिखिए।",
          en: reason === "network" ? "Speech recognition needs internet. Speak again or type." : "Could not recognise speech. Speak again or type.",
        });
      },
    });
  }, [busy, listening, player, sarvam, send]);

  const stopListening = useCallback(() => listener.current?.stop(), []);

  const onTalkDown = () => {
    holdStart.current = performance.now();
    if (listening) stopListening();
    else startListening();
  };

  const onTalkUp = () => {
    if (listening && performance.now() - holdStart.current > 700) stopListening();
  };

  const submitTyped = () => {
    if (!typed.trim()) return;
    send(typed.trim(), "typed");
    setTyped("");
  };

  const submitDigits = () => {
    if (!digits) return;
    send(digits, "keypad");
    setDigits("");
  };

  const lastDelay = delays.length ? delays[delays.length - 1] : null;
  const yesNo = reply?.expect === "yesno" && (reply.input !== "voice" || !canSpeak);
  const ownerWorker = demo?.workers.find((w) => w.id === owner);

  return (
    <div className="page">
      <section className={`phone mode-${mode}`} aria-label="Worker phone">
        <div className="phone-status">
          <span>{demo ? `Demo date ${formatDay(demo.today)}` : "मज़दूरी कहाँ?"}</span>
          <span className={sarvam ? "chip chip-ok" : "chip chip-off"}>{sarvam === null ? "…" : sarvam ? "Sarvam on" : "Sarvam key not set"}</span>
        </div>

        {mode === "home" && (
          <div className="screen home">
            <div className="brand">
              <h1>मज़दूरी कहाँ?</h1>
              <p className="brand-en">Mazdoori Kahan · "Where are my wages?"</p>
              <p className="lead">मज़दूरी क्यों रुकी है, ठीक कैसे होगी, और शिकायत: सब फ़ोन पर, बोलकर।</p>
              <p className="lead-en">Why your wage is stuck, the one fix, and a dated complaint, all by voice.</p>
            </div>
            {banner && <Notice banner={banner} />}
            <button className="call-button" onClick={giveMissedCall}>
              <PhoneIcon /> मिस्ड कॉल दें
            </button>
            <p className="hint">कॉल अपने-आप कट जाएगी, आपका पैसा नहीं लगेगा। हम तुरंत वापस फ़ोन करेंगे।</p>
            <p className="hint-en">The call cuts itself so it costs nothing; the helpline calls you straight back.</p>
            <p className="disclaimer">मदद सेवा, सरकारी लाइन नहीं · Help service, not a government line</p>
          </div>
        )}

        {(mode === "dialing" || mode === "missed") && (
          <div className="screen dialing">
            <div className="avatar"><PhoneIcon /></div>
            <h2>मज़दूरी कहाँ? हेल्पलाइन</h2>
            {mode === "dialing" ? (
              <p className="pulse-text">कॉल लग रही है… <span className="en">Calling…</span></p>
            ) : (
              <p className="missed">मिस्ड कॉल चली गई। पैसा नहीं कटा। <span className="en">Missed call sent. No charge.</span></p>
            )}
          </div>
        )}

        {(mode === "incoming" || mode === "callback_ringing") && (
          <div className="screen incoming">
            <p className="incoming-label">आने वाली कॉल · Incoming call</p>
            <div className="avatar ringing"><PhoneIcon /></div>
            <h2>मज़दूरी कहाँ? हेल्पलाइन</h2>
            <p className="incoming-sub">
              {mode === "incoming" ? "आपकी मिस्ड कॉल पर वापस फ़ोन" : `शिकायत ${callback?.complaint_no ?? ""} पर ख़बर`}
              <span className="en">{mode === "incoming" ? "Calling you back" : "News on your complaint"}</span>
            </p>
            <div className="incoming-actions">
              <button className="round decline" onClick={mode === "incoming" ? decline : declineCallback} aria-label="Decline">
                <HangUpIcon />
              </button>
              <button className="round accept" onClick={mode === "incoming" ? answer : answerCallback} aria-label="Answer">
                <PhoneIcon />
              </button>
            </div>
            <p className="incoming-hint">उठाने के लिए हरा बटन दबाएँ · Press green to answer</p>
          </div>
        )}

        {(mode === "call" || mode === "callback") && (
          <div className="screen call">
            <header className="call-bar">
              <div>
                <strong>मज़दूरी कहाँ?</strong>
                <span className="call-time">{formatClock(seconds)}</span>
              </div>
              <button className="hangup" onClick={endCall} aria-label="End call">
                <HangUpIcon />
              </button>
            </header>
            {banner && <Notice banner={banner} onRetry={failed ? () => void deliver(failed) : undefined} />}
            <div className="transcript" ref={scroller} aria-live="polite">
              {bubbles.map((b, i) => (
                <div key={i} className={`bubble ${b.who}${b.pending ? " pending" : ""}`}>
                  {b.who === "helpline" ? <HelplineText bubble={b} /> : <p className="hi">{b.hi}</p>}
                  <p className="en">{b.en}</p>
                  {b.who === "helpline" && i === bubbles.length - 1 && reply && (
                    <button className="replay" onClick={() => void speak(reply)} aria-label="Play again">
                      <SpeakerIcon /> सुनें
                    </button>
                  )}
                </div>
              ))}
              {listening && <div className="bubble worker live"><p className="hi">{interim || "सुन रही हूँ…"}</p><p className="en">Listening…</p></div>}
              {busy && <div className="bubble helpline typing"><span /><span /><span /></div>}
            </div>
            <div className="delay" aria-label="Reply delay">
              {lastDelay !== null ? (
                <>
                  जवाब में देरी {lastDelay.toFixed(2)} से. <span className="en">reply delay {lastDelay.toFixed(2)} s · median {median(delays).toFixed(2)} s · {delays.length} turns</span>
                </>
              ) : (
                <span className="en">Reply delay is measured from the end of your speech to the start of the reply.</span>
              )}
            </div>
            {mode === "call" && (
              <div className="controls">
                {yesNo && (
                  <div className="quick">
                    <button onClick={() => send("हाँ", "typed")}>हाँ <span>Yes</span></button>
                    <button onClick={() => send("नहीं", "typed")}>नहीं <span>No</span></button>
                  </div>
                )}
                {panel === "text" && (
                  <form className="type-row" onSubmit={(e) => { e.preventDefault(); submitTyped(); }}>
                    <input value={typed} onChange={(e) => setTyped(e.target.value)} placeholder="यहाँ लिखिए · Type here" aria-label="Type your answer" autoFocus />
                    <button type="submit" aria-label="Send"><SendIcon /></button>
                  </form>
                )}
                {panel === "keypad" && (
                  <div className="keypad">
                    <div className="keypad-display">{digits || "अंक दबाइए · press digits"}</div>
                    <div className="keypad-grid">
                      {["1", "2", "3", "4", "5", "6", "7", "8", "9", "⌫", "0", "✓"].map((k) => (
                        <button
                          key={k}
                          className={k === "✓" ? "ok" : undefined}
                          onClick={() => (k === "⌫" ? setDigits((d) => d.slice(0, -1)) : k === "✓" ? submitDigits() : setDigits((d) => (d + k).slice(0, 12)))}
                          aria-label={k === "⌫" ? "Delete" : k === "✓" ? "Send" : k}
                        >
                          {k}
                        </button>
                      ))}
                    </div>
                  </div>
                )}
                <div className="talk-row">
                  <button className={`tool${panel === "text" ? " on" : ""}`} onClick={() => setPanel(panel === "text" ? "none" : "text")}>
                    <KeyboardIcon /><span>लिखें</span>
                  </button>
                  <button className={`tool${panel === "keypad" ? " on" : ""}`} onClick={() => setPanel(panel === "keypad" ? "none" : "keypad")}>
                    <KeypadIcon /><span>नंबर</span>
                  </button>
                  <button
                    className={`talk${listening ? " listening" : ""}${speaking ? " speaking" : ""}`}
                    onPointerDown={onTalkDown}
                    onPointerUp={onTalkUp}
                    disabled={!canSpeak || busy}
                    aria-label="बोलिए, press to speak"
                  >
                    <MicIcon />
                    <span>{listening ? "सुन रही हूँ" : "बोलिए"}</span>
                  </button>
                  <button className="tool" onClick={() => reply && void speak(reply)}>
                    <RepeatIcon /><span>फिर सुनें</span>
                  </button>
                  <button className="tool human" onClick={() => send("इंसान से बात", "typed")}>
                    <PersonIcon /><span>इंसान</span>
                  </button>
                </div>
                {!canSpeak && !micDenied && (
                  <p className="unsupported">इस ब्राउज़र में बोलकर बात नहीं हो सकती। Chrome या Edge खोलिए, या लिखिए। <span className="en">Speech recognition is not available here: open Chrome or Edge, or type.</span></p>
                )}
              </div>
            )}
          </div>
        )}

        {mode === "ended" && (
          <div className="screen ended">
            <h2>कॉल ख़त्म · Call ended</h2>
            {banner && <Notice banner={banner} />}
            {call?.complaint_no && (
              <div className="summary">
                <p className="summary-label">शिकायत नंबर · Tracking number</p>
                <p className="summary-no">{call.complaint_no}</p>
                <p className="en">Kept on this phone. Say it on a new call to hear the status.</p>
              </div>
            )}
            {call?.handed_over && (
              <p className="summary-note">आपकी बात हमारे साथी तक पहुँचा दी गई है। वे इसी नंबर पर फ़ोन करेंगे। <span className="en">Handed over to a person, who will call back.</span></p>
            )}
            {ownerWorker && (
              <p className="summary-note en">This phone belongs to {ownerWorker.name} (ending {ownerWorker.phone_last4}). It rings when an official re-sends the payment.</p>
            )}
            <button className="call-button" onClick={giveMissedCall}>
              <PhoneIcon /> फिर से मिस्ड कॉल दें
            </button>
          </div>
        )}
      </section>

      <aside className="guide">
        <h2>Try it in 2 minutes</h2>
        <ol>
          <li>Press <b>मिस्ड कॉल दें</b>, then answer the callback.</li>
          <li>Say <b>हाँ</b>, then your problem: <i>"अक्टूबर में बारह दिन तालाब खुदाई की, पैसा नहीं आया"</i>.</li>
          <li>Say a demo worker's name and village: <i>"कमला देवी, खैरपुर"</i>, then the last 4 phone digits <b>4826</b>.</li>
          <li>Hear why the wage is stuck. Say <b>"हाँ, लिख दो"</b>, check the read-back, correct a field (<i>"नहीं, दस दिन"</i>), then <b>हाँ</b>.</li>
          <li>Say <b>हाँ</b> to the callback. Then open the <a href="/admin" target="_blank" rel="noreferrer">officials' dashboard</a> and press <b>Payment re-sent</b>: this phone rings.</li>
        </ol>
        <p className="guide-note">No microphone? Every step works by typing or with the keypad. Say <b>"इंसान से बात"</b> at any step for a person.</p>
        <div className="voice-setup">
          <h3>Voice setup</h3>
          <dl>
            <dt>Speech to text</dt>
            <dd>{sarvam ? "Sarvam Saaras v4" : "Browser (Chrome or Edge, hi-IN)"} {!sarvam && <span className="chip chip-off">Sarvam key not set</span>}</dd>
            <dt>Voice</dt>
            <dd>Pre-recorded Hindi clips; {sarvam ? "Sarvam Bulbul v4 Flash" : "browser Hindi voice"} for anything else</dd>
            <dt>Understanding</dt>
            <dd>Built-in Hindi rules and number parser, no AI model</dd>
          </dl>
        </div>
        <h3>Demo workers <span className="muted">(made-up records)</span></h3>
        <div className="workers">
          {demo?.workers.map((w) => (
            <div key={w.id} className="worker-row">
              <div>
                <b lang="hi">{w.name_hi}</b> <span className="muted">{w.name}</span>
                <div className="muted small">
                  <span lang="hi">{w.village_hi}</span> · {w.block}, {w.district} · {w.relation === "husband" ? "husband" : "father"} {w.relative}
                </div>
              </div>
              <div className="worker-meta">
                <span className="digits">{w.phone_last4}</span>
                <span className="muted small">{w.status}</span>
              </div>
            </div>
          ))}
        </div>
      </aside>
    </div>
  );
}

function Notice({ banner, onRetry }: { banner: Banner; onRetry?: () => void }) {
  return (
    <div className={`notice notice-${banner.kind}`} role="status">
      <p>{banner.text}</p>
      <p className="en">{banner.en}</p>
      {onRetry && <button onClick={onRetry}>फिर से भेजें · Send again</button>}
    </div>
  );
}
