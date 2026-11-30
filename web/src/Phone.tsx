import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api, type Callback, type CallView, type Card, type DemoWorker, type Lang, type Line, NetworkError, type ReceiptCard, type Reply, type Source, type Turn } from "./api";
import { CardView, Orb, type OrbState, ReceiptView } from "./cards";
import {
  ArrowIcon,
  CrossIcon,
  EraseIcon,
  HangUpIcon,
  KeyboardIcon,
  KeypadIcon,
  ListIcon,
  MicOffIcon,
  MoreIcon,
  PersonIcon,
  PhoneIcon,
  RepeatIcon,
  SendIcon,
  SignalIcon,
  SpeakIcon,
  TickIcon,
} from "./icons";
import { Journey } from "./Journey";
import { Mark, Wordmark } from "./Mark";
import { NEXT, type Strings, T } from "./strings";
import { BrowserListener, cue, type Listener, Player, recognitionSupported, recorderSupported, Ringer, SarvamListener } from "./voice";

type Mode = "home" | "dialing" | "missed" | "incoming" | "call" | "ended" | "callback_ringing" | "callback";
type Panel = "none" | "text" | "keypad";
type BannerKind = "denied" | "unsupported" | "retrying" | "failed" | "resumed" | "listen_error" | "missed_call";
type Banner = { kind: BannerKind; key: keyof Strings; attempt?: number };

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
const LANG_KEY = "mk_ui_lang";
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

function clock(seconds: number) {
  return `${String(Math.floor(seconds / 60)).padStart(2, "0")}:${String(seconds % 60).padStart(2, "0")}`;
}

const other = (lang: Lang): Lang => (lang === "en" ? "hi" : "en");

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

function Notice({ banner, lang, onRetry }: { banner: Banner; lang: Lang; onRetry?: () => void }) {
  const Icon = BANNER_ICON[banner.kind];
  return (
    <div className={`notice notice-${BANNER_TONE[banner.kind]}`} role="status">
      <Icon />
      <span className="notice-text">{T[lang][banner.key]}</span>
      {banner.kind === "retrying" && (
        <span className="tries" aria-hidden="true">
          {RETRY_DELAYS.map((_, i) => (
            <span key={i} className={i < (banner.attempt ?? 0) ? "on" : undefined} />
          ))}
        </span>
      )}
      {onRetry && (
        <button className="notice-action" onClick={onRetry}>
          {T[lang].sendAgain}
        </button>
      )}
    </div>
  );
}

function TranscriptSheet({ bubbles, lang, onClose }: { bubbles: Bubble[]; lang: Lang; onClose: () => void }) {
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
          <strong>{T[lang].conversation}</strong>
          <button className="sheet-close" onClick={onClose} aria-label="Close">
            <CrossIcon />
          </button>
        </div>
        <div className="sheet-body">
          {bubbles.map((b, i) => (
            <div key={i} className={`line line-${b.who}`}>
              <p className="hi">{b.who === "helpline" && lang === "en" ? b.en : b.hi}</p>
            </div>
          ))}
          <div ref={end} />
        </div>
      </div>
    </>
  );
}

interface MoreItem {
  icon: typeof SignalIcon;
  label: string;
  on?: boolean;
  run: () => void;
}

function MoreSheet({ title, items, onClose }: { title: string; items: MoreItem[]; onClose: () => void }) {
  return (
    <>
      <div className="sheet-backdrop" onClick={onClose} />
      <div className="sheet" role="dialog" aria-label={title}>
        <span className="sheet-handle" />
        <div className="more-list">
          {items.map(({ icon: Icon, label, on, run }) => (
            <button
              key={label}
              className={on ? "on" : undefined}
              onClick={() => {
                run();
                onClose();
              }}
            >
              <Icon />
              {label}
            </button>
          ))}
        </div>
      </div>
    </>
  );
}

function LangToggle({ value, onChange }: { value: Lang; onChange: (l: Lang) => void }) {
  return (
    <div className="lang-toggle" role="group" aria-label="Language">
      <button className={value === "en" ? "on" : undefined} onClick={() => onChange("en")}>
        English
      </button>
      <button className={value === "hi" ? "on" : undefined} onClick={() => onChange("hi")} lang="hi">
        हिंदी
      </button>
    </div>
  );
}

const PAGE = {
  en: {
    how: "How it works",
    navDash: "Dashboard",
    chip: "Hindi and English voice helpline · VB-G RAM G",
    h1: "Where are my wages?",
    h1b: "One call finds out.",
    lede: "Hisaab tells a rural worker where her wage is stuck, files the complaint by voice, and calls back when the money moves.",
    cta: "Try the call",
    cta2: "See the officials' view",
    journey: [
      { title: "Work done", note: "21 Oct", state: "done" },
      { title: "Payment order", note: "28 Oct", state: "done" },
      { title: "Sent to bank", note: "Returned · APB 95", state: "stuck" },
      { title: "In her account", note: "Not yet", state: "todo" },
    ],
    demoTitle: "Try it as Kamla Devi",
    start: "Press the green button on the phone, then answer.",
    say: "Say this, or tap it",
    afterA: "Filed. Open the ",
    dashboard: "dashboard",
    afterB: " and press Payment re-sent. Her phone will ring.",
    ringing: "Her phone is ringing. Answer it.",
    checking: "It checks who answered before it says anything.",
    status: (s: boolean | null) => (s ? "Sarvam voice on" : "Sarvam key not set"),
    workers: "12 demo workers",
    cards: [
      { title: "Hear why it's stuck", body: "The bank's return code in plain words, with the one fix." },
      { title: "File it by voice", body: "Correct it by speaking. Get a stamped receipt with both deadlines." },
      { title: "Get a call back", body: "When the money is re-sent, her phone rings." },
    ],
    footer: "Built for the Scaler × Wispr Flow India Runs on Voice hackathon. All records are made up.",
  },
  hi: {
    how: "कैसे काम करता है",
    navDash: "डैशबोर्ड",
    chip: "हिंदी और अंग्रेज़ी आवाज़ हेल्पलाइन · वीबी-जी राम जी",
    h1: "मेरी मज़दूरी कहाँ है?",
    h1b: "एक कॉल में पता कीजिए।",
    lede: "हिसाब मज़दूर को बताता है कि पैसा कहाँ अटका है, बोलकर शिकायत लिखता है, और पैसा चलते ही वापस फ़ोन करता है।",
    cta: "कॉल आज़माइए",
    cta2: "अधिकारियों का पन्ना",
    journey: [
      { title: "काम", note: "21 अक्टूबर", state: "done" },
      { title: "भुगतान आदेश", note: "28 अक्टूबर", state: "done" },
      { title: "बैंक", note: "लौटा दिया · APB 95", state: "stuck" },
      { title: "खाता", note: "अभी नहीं", state: "todo" },
    ],
    demoTitle: "कमला देवी बनकर आज़माइए",
    start: "फ़ोन पर हरा बटन दबाइए, फिर कॉल उठाइए।",
    say: "यह बोलिए, या दबाइए",
    afterA: "शिकायत दर्ज। अब ",
    dashboard: "डैशबोर्ड",
    afterB: " पर Payment re-sent दबाइए, फ़ोन बजेगा।",
    ringing: "फ़ोन बज रहा है। उठाइए।",
    checking: "कुछ बताने से पहले पूछता है कि कौन बात कर रहा है।",
    status: (s: boolean | null) => (s ? "Sarvam आवाज़ चालू" : "Sarvam key not set"),
    workers: "12 डेमो मज़दूर",
    cards: [
      { title: "जानिए क्यों अटका", body: "बैंक का कोड आसान शब्दों में, एक उपाय के साथ।" },
      { title: "बोलकर शिकायत", body: "बोलकर ठीक कीजिए। दोनों तारीख़ों वाली मुहर लगी पावती पाइए।" },
      { title: "वापस फ़ोन", body: "पैसा दोबारा भेजते ही फ़ोन बजता है।" },
    ],
    footer: "Scaler × Wispr Flow India Runs on Voice हैकाथॉन के लिए बनाया गया। सारे रिकॉर्ड बनाए हुए हैं।",
  },
} as const;

export function Phone() {
  const [mode, setMode] = useState<Mode>("home");
  const [uiLang, setUiLangState] = useState<Lang>(() => (readStore("local", LANG_KEY) === "hi" ? "hi" : "en"));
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
  const [more, setMore] = useState(false);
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

  const setUiLang = (l: Lang) => {
    setUiLangState(l);
    writeStore("local", LANG_KEY, l);
  };

  const canSpeak = !micDenied && (sarvam ? recorderSupported : recognitionSupported);
  const chosen: Lang | null = mode === "callback" ? (reply?.lang ?? null) : (call?.lang ?? null);
  const callLang: Lang = chosen ?? uiLang;
  const t = T[callLang];
  const page = PAGE[uiLang];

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
          setBanner({ kind: "resumed", key: "resumed" });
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
      setBanner({ kind: "missed_call", key: "missedCall" });
      setMode("ended");
    }, 30000);
    return () => window.clearTimeout(timer);
  }, [mode, callback, ringer]);

  const speak = useCallback(
    async (r: Reply, t0?: number) => {
      setSpeaking(true);
      setSegment(0);
      await player.play(
        r.lang === "en" ? r.speech_en : r.speech,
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
    setMore(false);
    setAskWho(false);
    setBanner(null);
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
      else if (r?.input === "text" && r.expect !== "yesno" && r.expect !== "lang") setPanel("text");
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
          setBanner({ kind: "retrying", key: "retrying", attempt: attempt + 1 });
          await sleep(RETRY_DELAYS[attempt]);
        }
      }
      setBusy(false);
      setFailed(p);
      setBanner({ kind: "failed", key: "failed" });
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
    setCall(null);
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
      setBanner({ kind: "failed", key: "noReach" });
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
    setCall(null);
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
      const lang = reply?.lang ?? "hi";
      setBubbles((b) => [...b, { who: "worker", hi: by === "worker" ? T[lang].itsMe : T[lang].no, en: "", source: "typed" }]);
      try {
        const { reply: r } = await api.heard(callback.id, by);
        setBubbles((b) => [...b, { who: "helpline", hi: r.hi, en: r.en, lines: r.lines, card: r.card }]);
        setReply(r);
        await speak(r);
      } catch {
        setBanner({ kind: "failed", key: "failed" });
      }
      setCallback(null);
      window.setTimeout(() => setMode((m) => (m === "callback" ? "ended" : m)), 3500);
    },
    [callback, reply, speak],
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
    l.start(
      {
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
          setBanner({ kind: "denied", key: "denied" });
        },
        onFailed: (reason) => {
          setListening(false);
          setBanner({ kind: "listen_error", key: reason === "network" ? "needNet" : "notHeard" });
        },
      },
      chosen ?? "hi",
    );
  }, [busy, listening, player, sarvam, send, chosen]);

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
  const choosing = inCall && reply?.expect === "lang" && !busy;
  const yesNo = inCall && reply?.expect === "yesno" && !busy;
  const lastDelay = delays.length ? delays[delays.length - 1] : null;
  const receipt = bubbles.map((b) => b.card).find((c): c is ReceiptCard => c?.kind === "receipt");
  const card = reply?.card ?? (receipt && inCall ? receipt : null);
  const lines = reply?.lines ?? [];
  const at = Math.min(segment, lines.length - 1);
  const caption = lines[at];
  const lastWorker = [...bubbles].reverse().find((b) => b.who === "worker");
  const orb: OrbState = listening ? "listen" : busy ? "think" : speaking ? "speak" : "idle";
  const filed = mode === "ended" && !!call?.complaint_no;
  const nextLines = inCall ? (NEXT[callLang][call?.step ?? ""] ?? []) : [];
  const hint = mode === "callback_ringing" ? page.ringing : mode === "callback" ? page.checking : page.start;
  const moreItems: MoreItem[] = [
    { icon: KeypadIcon, label: t.keypad, on: panel === "keypad", run: () => setPanel(panel === "keypad" ? "none" : "keypad") },
    { icon: KeyboardIcon, label: t.type, on: panel === "text", run: () => setPanel(panel === "text" ? "none" : "text") },
    { icon: RepeatIcon, label: t.replay, run: () => reply && void speak(reply) },
    { icon: PersonIcon, label: t.human, run: () => send(t.humanPhrase, "typed") },
    { icon: ListIcon, label: t.conversation, run: () => setSheet(true) },
  ];

  const phone = (
    <section className={`phone mode-${mode}`} aria-label="Worker phone">
      {mode === "home" && (
        <div className="screen home">
          <div className="home-top">
            <LangToggle value={uiLang} onChange={setUiLang} />
          </div>
          <div className="home-art">
            <Orb state="idle" />
          </div>
          <div className="home-copy">
            <h1 aria-label={T[uiLang].title}>
              <Mark className="home-mark" />
              {uiLang === "en" ? <Wordmark className="home-word" /> : T.hi.title}
            </h1>
            <p className="home-line">{T[uiLang].homeLine}</p>
          </div>
          {banner && <Notice banner={banner} lang={uiLang} />}
          <div className="home-cta">
            <button className="call-button" onClick={giveMissedCall}>
              <PhoneIcon /> {T[uiLang].call}
            </button>
            <p className="home-free">{T[uiLang].free}</p>
          </div>
        </div>
      )}

      {(mode === "dialing" || mode === "missed") && (
        <div className="screen callscreen center">
          <Orb state="think" size="small" />
          <h2>{T[uiLang].title}</h2>
          <p className="night-sub">{mode === "dialing" ? T[uiLang].dialing : T[uiLang].missed}</p>
        </div>
      )}

      {(mode === "incoming" || mode === "callback_ringing") && (
        <div className="screen callscreen incoming">
          <div className="incoming-top">
            <p className="night-sub">{mode === "incoming" ? T[uiLang].callingBack : `${T[uiLang].newsOn} · ${callback?.complaint_no ?? ""}`}</p>
            <h2>{T[uiLang].title}</h2>
          </div>
          <Orb state="speak" />
          <div className="incoming-actions">
            <button className="round decline" onClick={mode === "incoming" ? decline : declineCallback} aria-label="Decline">
              <HangUpIcon />
              <span>{T[uiLang].decline}</span>
            </button>
            <button className="round accept" onClick={mode === "incoming" ? answer : answerCallback} aria-label="Answer">
              <PhoneIcon />
              <span>{T[uiLang].answer}</span>
            </button>
          </div>
        </div>
      )}

      {(mode === "call" || mode === "callback") && (
        <div className="screen callscreen call">
          <header className="call-top">
            <span className="call-pill">
              <Mark className="call-mark" />
              {t.title}
              <span className="call-time">{clock(seconds)}</span>
            </span>
          </header>

          {banner && <Notice banner={banner} lang={callLang} onRetry={failed ? () => void deliver(failed) : undefined} />}

          <div className={card ? "stage stage-card" : "stage"}>
            <Orb state={orb} size={card ? "small" : "large"} />
            {caption && (
              <div className="caption" key={`${reply?.hi}-${segment}`}>
                <p className="caption-hi">{caption[callLang]}</p>
                {reply?.expect === "lang" && <p className="caption-en">{caption[other(callLang)]}</p>}
              </div>
            )}
          </div>

          {card && (
            <div className="card-slot" key={card.kind}>
              <CardView card={card} lang={callLang} />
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
                  <TickIcon /> {t.itsMe}
                </button>
                <button onClick={() => void whoAnswered("other")}>
                  <CrossIcon /> {t.no}
                </button>
              </div>
            )}
            {choosing && (
              <div className="quick">
                <button onClick={() => send("हिंदी", "typed")} lang="hi">
                  हिंदी
                </button>
                <button onClick={() => send("English", "typed")} lang="en">
                  English
                </button>
              </div>
            )}
            {yesNo && (
              <div className="quick">
                <button className="quick-yes" onClick={() => send(callLang === "en" ? "yes" : "हाँ", "typed")}>
                  <TickIcon /> {t.yes}
                </button>
                <button onClick={() => send(callLang === "en" ? "no" : "नहीं", "typed")}>
                  <CrossIcon /> {t.no}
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
                <input value={typed} onChange={(e) => setTyped(e.target.value)} placeholder={t.typeHere} aria-label="Type your answer" autoFocus />
                <button type="submit" aria-label="Send">
                  <SendIcon />
                </button>
              </form>
            )}
            {inCall && panel === "keypad" && (
              <div className="keypad">
                <div className={digits ? "keypad-display" : "keypad-display empty"}>{digits || t.pressDigits}</div>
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
            <div className="dock-row">
              {inCall ? (
                <button className="side-btn" onClick={() => setMore(true)} aria-label={t.more}>
                  <MoreIcon />
                  <span>{t.more}</span>
                </button>
              ) : (
                <span />
              )}
              {inCall && canSpeak ? (
                <div className="talk-wrap">
                  <button
                    className={`talk${listening ? " listening" : ""}`}
                    onPointerDown={onTalkDown}
                    onPointerUp={onTalkUp}
                    disabled={busy}
                    aria-label="Press to speak"
                  >
                    <SpeakIcon />
                  </button>
                  <span className="talk-label">{listening ? t.listening : busy ? t.thinking : speaking ? t.interrupt : t.hold}</span>
                </div>
              ) : (
                <span />
              )}
              <button className="side-btn end" onClick={endCall} aria-label="End call">
                <HangUpIcon />
                <span>{t.end}</span>
              </button>
            </div>
            {inCall && !canSpeak && !micDenied && <Notice banner={{ kind: "unsupported", key: "unsupported" }} lang={callLang} />}
          </div>

          {more && <MoreSheet title={t.more} items={moreItems} onClose={() => setMore(false)} />}
          {sheet && <TranscriptSheet bubbles={bubbles} lang={callLang} onClose={() => setSheet(false)} />}
        </div>
      )}

      {mode === "ended" && (
        <div className="screen ended">
          <div className="ended-head">
            <h2>{t.ended}</h2>
            <p className="ended-time">{lastLength ? clock(lastLength) : ""}</p>
          </div>
          {banner && <Notice banner={banner} lang={callLang} />}
          {receipt && call?.complaint_no === receipt.no && (
            <>
              <ReceiptView card={receipt} lang={callLang} />
              <p className="ended-note">{t.sayNumber}</p>
            </>
          )}
          {call?.handed_over && (
            <p className="ended-card">
              <PersonIcon />
              {t.colleague}
            </p>
          )}
          <button className="call-button" onClick={giveMissedCall}>
            <PhoneIcon /> {t.callAgain}
          </button>
        </div>
      )}
    </section>
  );

  return (
    <div className="site">
      <header className="nav">
        <div className="nav-bar">
          <a className="brand" href="/" aria-label="Hisaab">
            <Mark className="brand-mark" />
            <Wordmark className="brand-word" />
          </a>
          <nav className="nav-links">
            <a href="#how">{page.how}</a>
            <a href="/admin" target="_blank" rel="noreferrer">
              {page.navDash}
            </a>
          </nav>
          <LangToggle value={uiLang} onChange={setUiLang} />
          <a className="nav-cta" href="#try">
            {page.cta}
          </a>
        </div>
      </header>

      <section className="hero">
        <div className="hero-copy">
          <p className="hero-tag">
            <span className="hero-dot" aria-hidden="true" />
            {page.chip}
          </p>
          <h1>
            {page.h1} <span>{page.h1b}</span>
          </h1>
          <p className="hero-lede">{page.lede}</p>
          <div className="hero-cta">
            <a className="btn-light" href="#try">
              {page.cta}
              <ArrowIcon />
            </a>
            <a className="btn-ghost" href="/admin" target="_blank" rel="noreferrer">
              {page.cta2}
            </a>
          </div>
        </div>
        <div className="hero-art">
          <Journey labels={[...page.journey]} />
        </div>
        <div className="hero-ground" aria-hidden="true" />
      </section>

      <section className="demo" id="try">
        <div className="demo-copy">
          <h2>{page.demoTitle}</h2>
          <div className="next" key={call?.step ?? mode}>
            {inCall ? (
              <>
                <p className="next-label">{page.say}</p>
                <div className="next-lines">
                  {nextLines.map((text) => (
                    <button key={text} className="phrase live" onClick={() => sayPhrase(text)} lang={/[\u0900-\u097f]/.test(text) ? "hi" : "en"}>
                      {text}
                    </button>
                  ))}
                </div>
              </>
            ) : filed ? (
              <p className="next-label">
                {page.afterA}
                <a href="/admin" target="_blank" rel="noreferrer">
                  {page.dashboard}
                </a>
                {page.afterB}
              </p>
            ) : (
              <p className="next-label">{hint}</p>
            )}
          </div>
          <div className="guide-status">
            <span className={sarvam ? "dot dot-go" : "dot dot-warn"} />
            {page.status(sarvam)}
            {lastDelay !== null && <span className="guide-delay">reply {lastDelay.toFixed(2)} s</span>}
          </div>
          <details className="workers">
            <summary>{page.workers}</summary>
            <ul>
              {demo?.workers.map((w) => (
                <li key={w.id}>
                  <b lang="hi">{uiLang === "en" ? w.name : w.name_hi}</b>
                  <span className="worker-place">{uiLang === "en" ? w.village : w.village_hi}</span>
                  <span className="digits">{w.phone_last4}</span>
                  <span className="status-chip">{w.status}</span>
                </li>
              ))}
            </ul>
          </details>
        </div>
        {phone}
      </section>

      <section className="how" id="how">
        {page.cards.map((c, i) => (
          <article key={c.title} className="how-card">
            <div className="how-art" aria-hidden="true">
              {i === 0 && (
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
                  <p className="mini-caption">
                    <b>₹3,600</b> {uiLang === "en" ? "returned by the bank" : "बैंक ने लौटाया"}
                  </p>
                </div>
              )}
              {i === 1 && (
                <div className="mini mini-receipt">
                  <span className="mini-tiles">
                    {"MK1004".split("").map((ch, k) => (
                      <span key={k}>{ch}</span>
                    ))}
                  </span>
                  <span className="mini-stamp">{uiLang === "en" ? "RECEIVED" : "प्राप्त"}</span>
                </div>
              )}
              {i === 2 && (
                <div className="mini mini-call">
                  <Orb state="speak" size="small" />
                  <span className="mini-ask">{uiLang === "en" ? "Am I speaking with Kamla Devi ji?" : "क्या कमला देवी जी बात कर रही हैं?"}</span>
                </div>
              )}
            </div>
            <h3>{c.title}</h3>
            <p>{c.body}</p>
          </article>
        ))}
      </section>

      <footer className="foot">
        <span className="foot-word" aria-hidden="true">
          Hisaab
        </span>
        <p>{page.footer}</p>
      </footer>
    </div>
  );
}
