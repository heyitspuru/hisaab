import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  api,
  type Callback,
  type CallView,
  type Card,
  type DemoWorker,
  type DraftCard,
  type Line,
  NetworkError,
  type ReceiptCard,
  type Reply,
  type Source,
  type StatusCard,
  type Turn,
  type WageCard,
} from "./api";
import {
  CrossIcon,
  EraseIcon,
  HangUpIcon,
  KeyboardIcon,
  KeypadIcon,
  ListIcon,
  MicOffIcon,
  PersonIcon,
  PhoneIcon,
  RepeatIcon,
  SendIcon,
  SignalIcon,
  SpeakIcon,
  TickIcon,
} from "./icons";
import { Mark } from "./Mark";
import { BrowserListener, cue, type Listener, Player, recognitionSupported, recorderSupported, Ringer, SarvamListener } from "./voice";

type Mode = "home" | "dialing" | "missed" | "incoming" | "call" | "ended" | "callback_ringing" | "callback";
type Panel = "none" | "text" | "keypad";
type BannerKind = "denied" | "unsupported" | "retrying" | "failed" | "resumed" | "listen_error" | "missed_call";
type Banner = { kind: BannerKind; text: string; en: string; attempt?: number };
type OrbState = "idle" | "listen" | "speak" | "think";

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

function median(values: number[]): number {
  const sorted = [...values].sort((a, b) => a - b);
  const mid = Math.floor(sorted.length / 2);
  return sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
}

function clock(seconds: number) {
  return `${String(Math.floor(seconds / 60)).padStart(2, "0")}:${String(seconds % 60).padStart(2, "0")}`;
}

function formatDay(iso: string) {
  return new Date(`${iso}T00:00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
}

function Orb({ state, size = "large" }: { state: OrbState; size?: "large" | "small" }) {
  return (
    <span className={`orb orb-${state} orb-${size}`} aria-hidden="true">
      <span className="orb-ring" />
      <span className="orb-ring orb-ring-late" />
      <span className="orb-core" />
    </span>
  );
}

function WageView({ card }: { card: WageCard }) {
  return (
    <div className={`card wage tone-${card.tone}`}>
      <div className="wage-head">
        <span className="wage-amount">{card.amount}</span>
        <span className="wage-work">
          {card.days} दिन · {card.work_hi}
        </span>
      </div>
      <ol className="track">
        {card.track.map((stop) => (
          <li key={stop.en} className={`stop stop-${stop.state}`}>
            <span className="stop-mark">
              {stop.state === "stuck" ? <CrossIcon /> : stop.state === "done" && card.tone === "done" ? <TickIcon /> : null}
            </span>
            <span className="stop-hi">{stop.hi}</span>
            <span className="stop-date">{stop.date || stop.en}</span>
          </li>
        ))}
      </ol>
      <p className="wage-stuck">
        <span className="wage-dot" />
        {card.stuck_hi}
        {card.code && <span className="code-chip">{card.code}</span>}
      </p>
    </div>
  );
}

function ReceiptView({ card }: { card: ReceiptCard }) {
  return (
    <div className="card receipt">
      <span className="stamp" aria-hidden="true">
        प्राप्त<small>RECEIVED</small>
      </span>
      <p className="receipt-head">
        <span className="receipt-check">
          <TickIcon />
        </span>
        <span>
          शिकायत दर्ज
          <span className="receipt-date">{card.date}</span>
        </span>
      </p>
      <p className="tiles" aria-label={card.no}>
        {card.no.split("").map((ch, i) => (
          <span key={i} className={ch === "-" ? "tile-gap" : "tile"}>
            {ch === "-" ? "" : ch}
          </span>
        ))}
      </p>
      <p className="receipt-meta">{card.officer}</p>
      <ol className="due">
        <li className="due-done">
          <span className="due-mark" />
          <b>आज</b>
          <span>दर्ज</span>
        </li>
        <li>
          <span className="due-mark" />
          <b>{card.enquiry}</b>
          <span>जाँच</span>
        </li>
        <li>
          <span className="due-mark" />
          <b>{card.resolution}</b>
          <span>समाधान</span>
        </li>
      </ol>
    </div>
  );
}

function DraftView({ card }: { card: DraftCard }) {
  return (
    <div className="card draft">
      <p className="card-title">शिकायत में लिखा</p>
      <dl>
        {card.fields.map((f) => (
          <div key={f.en} className={f.changed ? "changed" : undefined}>
            <dt>{f.hi}</dt>
            <dd>{f.value}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

function StatusView({ card }: { card: StatusCard }) {
  return (
    <div className="card status">
      <div className="wage-head">
        <span className="status-no">{card.no}</span>
        <span className="wage-work">
          {card.name} · {card.filed}
        </span>
      </div>
      <ol className="track">
        {card.steps.map((step) => (
          <li key={step.en} className={`stop stop-${step.state}`}>
            <span className="stop-mark" />
            <span className="stop-hi">{step.hi}</span>
          </li>
        ))}
      </ol>
      {card.escalated && (
        <p className="wage-stuck status-escalated">
          <span className="wage-dot" />
          ज़िला स्तर पर भेजी गई
        </p>
      )}
    </div>
  );
}

function CardView({ card }: { card: Card }) {
  if (card.kind === "wage") return <WageView card={card} />;
  if (card.kind === "receipt") return <ReceiptView card={card} />;
  if (card.kind === "draft") return <DraftView card={card} />;
  return <StatusView card={card} />;
}

const BANNER_ICON: Record<BannerKind, typeof SignalIcon> = {
  denied: MicOffIcon,
  unsupported: MicOffIcon,
  listen_error: SpeakIcon,
  retrying: SignalIcon,
  failed: SignalIcon,
  resumed: TickIcon,
  missed_call: PhoneIcon,
};

const BANNER_TONE: Record<BannerKind, string> = {
  denied: "stop",
  failed: "stop",
  unsupported: "warn",
  listen_error: "warn",
  retrying: "warn",
  missed_call: "warn",
  resumed: "go",
};

function Notice({ banner, onRetry }: { banner: Banner; onRetry?: () => void }) {
  const Icon = BANNER_ICON[banner.kind];
  return (
    <div className={`notice notice-${BANNER_TONE[banner.kind]}`} role="status">
      <Icon />
      <span className="notice-text">
        {banner.text}
        <span className="en">{banner.en}</span>
      </span>
      {banner.kind === "retrying" && (
        <span className="tries" aria-hidden="true">
          {RETRY_DELAYS.map((_, i) => (
            <span key={i} className={i < (banner.attempt ?? 0) ? "on" : undefined} />
          ))}
        </span>
      )}
      {onRetry && (
        <button className="notice-action" onClick={onRetry}>
          फिर भेजें
        </button>
      )}
    </div>
  );
}

function TranscriptSheet({ bubbles, onClose }: { bubbles: Bubble[]; onClose: () => void }) {
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => {
    end.current?.scrollIntoView({ block: "end" });
  }, []);
  return (
    <>
      <div className="sheet-backdrop" onClick={onClose} />
      <div className="sheet" role="dialog" aria-label="Conversation">
      <span className="sheet-handle" />
      <div className="sheet-head">
        <strong>
          बातचीत <span>Conversation</span>
        </strong>
        <button className="sheet-close" onClick={onClose} aria-label="Close">
          <CrossIcon />
        </button>
      </div>
      <div className="sheet-body">
        {bubbles.map((b, i) => (
          <div key={i} className={`line line-${b.who}`}>
            <p className="hi">{b.hi}</p>
            <p className="en">{b.en}</p>
          </div>
        ))}
        <div ref={end} />
      </div>
      </div>
    </>
  );
}

function HomeArt() {
  return (
    <div className="home-art" aria-hidden="true">
      <div className="mini">
        <div className="mini-steps">
          <span className="ms done" />
          <span className="mr" />
          <span className="ms done" />
          <span className="mr" />
          <span className="ms stuck">
            <CrossIcon />
          </span>
          <span className="mr mr-dash" />
          <span className="ms todo" />
        </div>
        <div className="mini-labels">
          <span>काम</span>
          <span>आदेश</span>
          <span>बैंक</span>
          <span>खाता</span>
        </div>
        <p className="mini-caption">
          <b>₹3,600</b> बैंक ने लौटाया
        </p>
      </div>
    </div>
  );
}

export function Phone() {
  const [mode, setMode] = useState<Mode>("home");
  const [sarvam, setSarvam] = useState<boolean | null>(null);
  const [demo, setDemo] = useState<{ today: string; workers: DemoWorker[] } | null>(null);
  const [call, setCall] = useState<CallView | null>(null);
  const [bubbles, setBubbles] = useState<Bubble[]>([]);
  const [reply, setReply] = useState<Reply | null>(null);
  const [segment, setSegment] = useState(0);
  const [listening, setListening] = useState(false);
  const [interim, setInterim] = useState("");
  const [speaking, setSpeaking] = useState(false);
  const [busy, setBusy] = useState(false);
  const [panel, setPanel] = useState<Panel>("none");
  const [sheet, setSheet] = useState(false);
  const [banner, setBanner] = useState<Banner | null>(null);
  const [delays, setDelays] = useState<number[]>([]);
  const [failed, setFailed] = useState<Pending | null>(null);
  const [owner, setOwner] = useState<string | null>(() => readStore("local", OWNER_KEY));
  const [callback, setCallback] = useState<Callback | null>(null);
  const [askWho, setAskWho] = useState(false);
  const [seconds, setSeconds] = useState(0);
  const [lastLength, setLastLength] = useState(0);
  const [typed, setTyped] = useState("");
  const [digits, setDigits] = useState("");
  const [micDenied, setMicDenied] = useState(false);

  const player = useMemo(() => new Player(), []);
  const ringer = useMemo(() => new Ringer(), []);
  const listener = useRef<Listener | null>(null);
  const seqRef = useRef(0);
  const holdStart = useRef(0);
  const callIdRef = useRef<string | null>(null);
  const startedAt = useRef(0);

  const canSpeak = !micDenied && (sarvam ? recorderSupported : recognitionSupported);

  useEffect(() => {
    void player.load();
    api
      .status()
      .then((s) => {
        setSarvam(s.sarvam);
        player.sarvam = s.sarvam;
      })
      .catch(() => setSarvam(false));
    api.demo().then(setDemo).catch(() => setDemo(null));
    const saved = readStore("session", CALL_KEY);
    if (saved) {
      api
        .getCall(saved)
        .then((view) => {
          if (view.ended) return writeStore("session", CALL_KEY, null);
          callIdRef.current = view.id;
          seqRef.current = view.seq;
          setCall(view);
          setBubbles(toBubbles(view.turns));
          setReply(view.reply);
          setSegment(Math.max(0, (view.reply?.lines.length ?? 1) - 1));
          setMode("call");
          setBanner({ kind: "resumed", text: "कॉल वहीं से फिर जुड़ गई", en: "Call resumed where it left off" });
        })
        .catch(() => writeStore("session", CALL_KEY, null));
    }
    return () => {
      player.stop();
      ringer.stop();
      listener.current?.abort();
    };
  }, [player, ringer]);

  useEffect(() => {
    if (mode !== "call" && mode !== "callback") return;
    startedAt.current = performance.now();
    setSeconds(0);
    const timer = window.setInterval(() => setSeconds(Math.round((performance.now() - startedAt.current) / 1000)), 1000);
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
          setBanner(null);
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
      setBanner({ kind: "missed_call", text: "हेल्पलाइन की कॉल छूट गई", en: "You missed the helpline's call" });
      setMode("ended");
    }, 30000);
    return () => window.clearTimeout(timer);
  }, [mode, callback, ringer]);

  const speak = useCallback(
    async (r: Reply, t0?: number) => {
      setSpeaking(true);
      setSegment(0);
      await player.play(
        r.speech,
        () => {
          if (t0 !== undefined) setDelays((d) => [...d, (performance.now() - t0) / 1000]);
        },
        setSegment,
      );
      setSegment(Math.max(0, r.lines.length - 1));
      setSpeaking(false);
    },
    [player],
  );

  const endCall = useCallback(() => {
    listener.current?.abort();
    player.stop();
    setListening(false);
    setSpeaking(false);
    setPanel("none");
    setSheet(false);
    setAskWho(false);
    setLastLength(Math.round((performance.now() - startedAt.current) / 1000));
    writeStore("session", CALL_KEY, null);
    setMode("ended");
  }, [player]);

  const applyView = useCallback(
    (view: CallView) => {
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
    },
    [canSpeak],
  );

  const deliver = useCallback(
    async (p: Pending) => {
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
            await speak(view.reply, p.source === "voice" ? p.t0 : undefined);
            if (view.reply.end) window.setTimeout(endCall, 600);
          }
          return;
        } catch (err) {
          if (!(err instanceof NetworkError) || attempt === RETRY_DELAYS.length) break;
          setBanner({ kind: "retrying", text: "नेटवर्क नहीं मिला, फिर भेज रही हूँ", en: "No network, trying again", attempt: attempt + 1 });
          await sleep(RETRY_DELAYS[attempt]);
        }
      }
      setBusy(false);
      setFailed(p);
      setBanner({ kind: "failed", text: "नेटवर्क नहीं मिला। आपकी बात सुरक्षित है।", en: "No network. What you said is kept." });
    },
    [applyView, speak, endCall],
  );

  const send = useCallback(
    (text: string | null, source: Source, t0 = performance.now()) => {
      if (busy || !callIdRef.current) return;
      player.stop();
      seqRef.current += 1;
      const p = { seq: seqRef.current, text, source, t0 };
      if (text) setBubbles((b) => [...b, { who: "worker", hi: text, en: "…", source, pending: true }]);
      setInterim("");
      void deliver(p);
    },
    [busy, deliver, player],
  );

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
    setReply(null);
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
      setBanner({ kind: "failed", text: "हेल्पलाइन से नहीं जुड़ पाए", en: "Could not reach the helpline" });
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
    setBubbles([]);
    setReply(null);
    try {
      const { ask } = await api.answer(callback.id);
      setBubbles([{ who: "helpline", hi: ask.hi, en: ask.en, lines: ask.lines }]);
      setReply(ask);
      setAskWho(true);
      await speak(ask);
    } catch {
      setMode("ended");
    }
  }, [callback, ringer, speak]);

  const whoAnswered = useCallback(
    async (by: "worker" | "other") => {
      if (!callback) return;
      setAskWho(false);
      setBubbles((b) => [
        ...b,
        { who: "worker", hi: by === "worker" ? "हाँ, मैं हूँ" : "नहीं", en: by === "worker" ? "Yes, it's me" : "No", source: "typed" },
      ]);
      try {
        const { reply: r } = await api.heard(callback.id, by);
        setBubbles((b) => [...b, { who: "helpline", hi: r.hi, en: r.en, lines: r.lines, card: r.card }]);
        setReply(r);
        await speak(r);
      } catch {
        setBanner({ kind: "failed", text: "नेटवर्क नहीं मिला", en: "No network" });
      }
      setCallback(null);
      window.setTimeout(() => setMode((m) => (m === "callback" ? "ended" : m)), 3500);
    },
    [callback, speak],
  );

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
    cue();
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
        setBanner({ kind: "denied", text: "माइक बंद है, लिखकर या नंबर दबाकर जवाब दीजिए", en: "Microphone blocked, answer by typing or keypad" });
      },
      onFailed: (reason) => {
        setListening(false);
        setBanner({
          kind: "listen_error",
          text: reason === "network" ? "आवाज़ पहचानने के लिए इंटरनेट चाहिए" : "आवाज़ नहीं पहचान पाई, फिर बोलिए",
          en: reason === "network" ? "Speech recognition needs internet" : "Could not recognise that, speak again",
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

  const sayPhrase = (phrase: string) => {
    if (mode === "call") send(phrase, "typed");
  };

  const inCall = mode === "call";
  const yesNo = inCall && reply?.expect === "yesno" && !busy;
  const lastDelay = delays.length ? delays[delays.length - 1] : null;
  const receipt = bubbles.map((b) => b.card).find((c): c is ReceiptCard => c?.kind === "receipt");
  const card = reply?.card ?? (receipt && inCall ? receipt : null);
  const lines = reply?.lines ?? [];
  const at = Math.min(segment, lines.length - 1);
  const caption = lines[at];
  const previous = at > 0 ? lines[at - 1] : undefined;
  const lastWorker = [...bubbles].reverse().find((b) => b.who === "worker");
  const orb: OrbState = listening ? "listen" : busy ? "think" : speaking ? "speak" : "idle";

  return (
    <div className="page">
      <section className={`phone mode-${mode}`} aria-label="Worker phone">
        {mode === "home" && (
          <div className="screen home">
            <HomeArt />
            <div className="home-copy">
              <h1>मज़दूरी कहाँ?</h1>
              <p className="home-line">बोलकर जानिए, पैसा कहाँ अटका है</p>
              <p className="home-en">Find out by voice where your wage is stuck</p>
            </div>
            {banner && <Notice banner={banner} />}
            <div className="home-cta">
              <button className="call-button" onClick={giveMissedCall}>
                <PhoneIcon /> मिस्ड कॉल दें
              </button>
              <p className="home-free">₹0 · हम वापस फ़ोन करेंगे</p>
            </div>
          </div>
        )}

        {(mode === "dialing" || mode === "missed") && (
          <div className="screen callscreen center">
            <Orb state="think" size="small" />
            <h2>मज़दूरी कहाँ?</h2>
            <p className="night-sub">{mode === "dialing" ? "कॉल लग रही है…" : "मिस्ड कॉल चली गई · ₹0"}</p>
          </div>
        )}

        {(mode === "incoming" || mode === "callback_ringing") && (
          <div className="screen callscreen incoming">
            <div className="incoming-top">
              <p className="night-sub">{mode === "incoming" ? "वापस फ़ोन आ रहा है" : `शिकायत ${callback?.complaint_no ?? ""} पर ख़बर`}</p>
              <h2>मज़दूरी कहाँ?</h2>
            </div>
            <Orb state="speak" />
            <div className="incoming-actions">
              <button className="round decline" onClick={mode === "incoming" ? decline : declineCallback} aria-label="Decline">
                <HangUpIcon />
                <span>काटें</span>
              </button>
              <button className="round accept" onClick={mode === "incoming" ? answer : answerCallback} aria-label="Answer">
                <PhoneIcon />
                <span>उठाएँ</span>
              </button>
            </div>
          </div>
        )}

        {(mode === "call" || mode === "callback") && (
          <div className="screen callscreen call">
            <header className="call-top">
              <span className="call-pill">
                <Mark className="call-mark" />
                मज़दूरी कहाँ?
                <span className="call-time">{clock(seconds)}</span>
              </span>
            </header>

            {banner && <Notice banner={banner} onRetry={failed ? () => void deliver(failed) : undefined} />}

            <div className={card ? "stage stage-card" : "stage"}>
              <Orb state={orb} size={card ? "small" : "large"} />
              {caption && (
                <div className="caption" key={`${reply?.hi}-${segment}`}>
                  {!card && previous && <p className="caption-prev">{previous.hi}</p>}
                  <p className="caption-hi">{caption.hi}</p>
                  <p className="caption-en">{caption.en}</p>
                </div>
              )}
            </div>

            {card && (
              <div className="card-slot" key={card.kind}>
                <CardView card={card} />
              </div>
            )}

            {(listening || lastWorker) && (
              <p className={listening ? "her live" : "her"} key={listening ? "live" : lastWorker?.hi}>
                “{listening ? interim || "…" : lastWorker?.hi}”
              </p>
            )}

            <div className="dock">
              {mode === "callback" && askWho && (
                <div className="quick">
                  <button className="quick-yes" onClick={() => void whoAnswered("worker")}>
                    <TickIcon /> हाँ, मैं हूँ
                  </button>
                  <button onClick={() => void whoAnswered("other")}>
                    <CrossIcon /> नहीं
                  </button>
                </div>
              )}
              {yesNo && (
                <div className="quick">
                  <button className="quick-yes" onClick={() => send("हाँ", "typed")}>
                    <TickIcon /> हाँ
                  </button>
                  <button onClick={() => send("नहीं", "typed")}>
                    <CrossIcon /> नहीं
                  </button>
                </div>
              )}
              {inCall && panel === "text" && (
                <form
                  className="type-row"
                  onSubmit={(e) => {
                    e.preventDefault();
                    submitTyped();
                  }}
                >
                  <input value={typed} onChange={(e) => setTyped(e.target.value)} placeholder="यहाँ लिखिए · Type here" aria-label="Type your answer" autoFocus />
                  <button type="submit" aria-label="Send">
                    <SendIcon />
                  </button>
                </form>
              )}
              {inCall && panel === "keypad" && (
                <div className="keypad">
                  <div className={digits ? "keypad-display" : "keypad-display empty"}>{digits || "अंक दबाइए"}</div>
                  <div className="keypad-grid">
                    {["1", "2", "3", "4", "5", "6", "7", "8", "9"].map((k) => (
                      <button key={k} onClick={() => setDigits((d) => (d + k).slice(0, 12))} aria-label={k}>
                        {k}
                      </button>
                    ))}
                    <button className="key-erase" onClick={() => setDigits((d) => d.slice(0, -1))} aria-label="Delete">
                      <EraseIcon />
                    </button>
                    <button onClick={() => setDigits((d) => (d + "0").slice(0, 12))} aria-label="0">
                      0
                    </button>
                    <button className="key-send" onClick={submitDigits} aria-label="Send">
                      <SendIcon />
                    </button>
                  </div>
                </div>
              )}
              {inCall && (
                <div className="chips">
                  <button className={panel === "text" ? "chip-btn on" : "chip-btn"} onClick={() => setPanel(panel === "text" ? "none" : "text")}>
                    <KeyboardIcon /> लिखें
                  </button>
                  <button className={panel === "keypad" ? "chip-btn on" : "chip-btn"} onClick={() => setPanel(panel === "keypad" ? "none" : "keypad")}>
                    <KeypadIcon /> नंबर
                  </button>
                  <button className="chip-btn" onClick={() => reply && void speak(reply)}>
                    <RepeatIcon /> फिर सुनें
                  </button>
                  <button className="chip-btn" onClick={() => send("इंसान से बात", "typed")}>
                    <PersonIcon /> इंसान
                  </button>
                </div>
              )}
              <div className="dock-row">
                <button className="side-btn" onClick={() => setSheet(true)} aria-label="Conversation">
                  <ListIcon />
                  <span>बातचीत</span>
                </button>
                {inCall ? (
                  <div className="talk-wrap">
                    <button
                      className={`talk${listening ? " listening" : ""}`}
                      onPointerDown={onTalkDown}
                      onPointerUp={onTalkUp}
                      disabled={!canSpeak || busy}
                      aria-label="बोलिए, press to speak"
                    >
                      <SpeakIcon />
                    </button>
                    <span className="talk-label">{listening ? "सुन रही हूँ" : busy ? "सोच रही हूँ" : speaking ? "बीच में बोलें" : "दबाकर बोलिए"}</span>
                  </div>
                ) : (
                  <span />
                )}
                <button className="side-btn end" onClick={endCall} aria-label="End call">
                  <HangUpIcon />
                  <span>काटें</span>
                </button>
              </div>
              {inCall && !canSpeak && !micDenied && (
                <Notice banner={{ kind: "unsupported", text: "बोलने के लिए Chrome या Edge खोलिए, या लिखिए", en: "Open Chrome or Edge to speak, or type" }} />
              )}
            </div>

            {sheet && <TranscriptSheet bubbles={bubbles} onClose={() => setSheet(false)} />}
          </div>
        )}

        {mode === "ended" && (
          <div className="screen ended">
            <div className="ended-head">
              <h2>कॉल ख़त्म</h2>
              <p className="ended-time">{lastLength ? clock(lastLength) : ""}</p>
            </div>
            {banner && <Notice banner={banner} />}
            {receipt && call?.complaint_no === receipt.no && (
              <>
                <ReceiptView card={receipt} />
                <p className="ended-note">नई कॉल पर यह नंबर बोलकर स्थिति जानिए</p>
              </>
            )}
            {call?.handed_over && (
              <p className="ended-card">
                <PersonIcon />
                हमारे साथी इसी नंबर पर फ़ोन करेंगे
              </p>
            )}
            <button className="call-button" onClick={giveMissedCall}>
              <PhoneIcon /> फिर मिस्ड कॉल दें
            </button>
          </div>
        )}
      </section>

      <aside className="guide">
        <div className="guide-head">
          <h2>Try the call</h2>
          <p>Speak the phrases, or tap them once the call starts.</p>
        </div>
        <ol className="rail">
          <li>
            <span className="rail-no">1</span>
            <div className="rail-body">
              <span className="rail-act">
                Press <b lang="hi">मिस्ड कॉल दें</b>, then <b lang="hi">उठाएँ</b>
              </span>
            </div>
          </li>
          <li>
            <span className="rail-no">2</span>
            <div className="rail-body">
              <Phrase text="हाँ" onSay={sayPhrase} live={inCall} />
              <Phrase text="अक्टूबर में दस दिन तालाब खुदाई की, पैसा नहीं आया" onSay={sayPhrase} live={inCall} />
            </div>
          </li>
          <li>
            <span className="rail-no">3</span>
            <div className="rail-body">
              <Phrase text="कमला देवी, खैरपुर" onSay={sayPhrase} live={inCall} />
              <Phrase text="चार आठ दो छह" onSay={sayPhrase} live={inCall} />
            </div>
          </li>
          <li>
            <span className="rail-no">4</span>
            <div className="rail-body">
              <Phrase text="हाँ, लिख दो" onSay={sayPhrase} live={inCall} />
              <Phrase text="नहीं, बारह दिन" onSay={sayPhrase} live={inCall} />
              <Phrase text="हाँ" onSay={sayPhrase} live={inCall} />
            </div>
          </li>
          <li>
            <span className="rail-no">5</span>
            <div className="rail-body">
              <Phrase text="हाँ" onSay={sayPhrase} live={inCall} />
              <Phrase text="बस" onSay={sayPhrase} live={inCall} />
              <span className="rail-act">
                then press <b>Payment re-sent</b> on the{" "}
                <a href="/admin" target="_blank" rel="noreferrer">
                  dashboard
                </a>
              </span>
            </div>
          </li>
        </ol>

        <div className="guide-status">
          <span className={sarvam ? "dot dot-go" : "dot dot-warn"} />
          {sarvam ? "Sarvam voice on" : "Sarvam key not set · browser voice"}
          {lastDelay !== null && <span className="guide-delay">reply {lastDelay.toFixed(2)} s · median {median(delays).toFixed(2)} s</span>}
        </div>

        <details className="workers">
          <summary>
            Demo workers <span>{demo?.workers.length ?? 12} made-up records · {demo ? formatDay(demo.today) : ""}</span>
          </summary>
          <ul>
            {demo?.workers.map((w) => (
              <li key={w.id}>
                <b lang="hi">{w.name_hi}</b>
                <span className="worker-place" lang="hi">
                  {w.village_hi}
                </span>
                <span className="digits">{w.phone_last4}</span>
                <span className="status-chip">{w.status}</span>
              </li>
            ))}
          </ul>
        </details>
      </aside>
    </div>
  );
}

function Phrase({ text, onSay, live }: { text: string; onSay: (t: string) => void; live: boolean }) {
  return (
    <button className={live ? "phrase live" : "phrase"} onClick={() => onSay(text)} disabled={!live} lang="hi">
      {text}
    </button>
  );
}
