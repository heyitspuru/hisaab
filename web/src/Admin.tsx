import { type MouseEvent, useCallback, useEffect, useState } from "react";
import {
  type AdminList,
  api,
  type CallbackState,
  type Clock,
  type ComplaintDetail,
  type ComplaintRow,
  type FiledField,
  type Handover,
  type TrackStop,
  type Turn,
} from "./api";
import { BackIcon } from "./icons";
import { Mark, Wordmark } from "./Mark";
import { navigate } from "./nav";

type State = ComplaintRow["state"];
type Action = Exclude<State, "filed">;

const IST = "Asia/Kolkata";

const rupees = (n: number) => `₹${n.toLocaleString("en-IN", { maximumFractionDigits: 0 })}`;

const paise = (n: number | null) =>
  n === null ? "n/a" : `₹${n.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

const day = (iso: string, year = true) =>
  new Date(`${iso.slice(0, 10)}T00:00:00`).toLocaleDateString("en-IN", {
    day: "numeric",
    month: "short",
    year: year ? "numeric" : undefined,
  });

const time = (iso: string) =>
  new Date(iso).toLocaleString("en-IN", { timeZone: IST, day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });

const clockTime = (iso: string) => new Date(iso).toLocaleTimeString("en-IN", { timeZone: IST, hour: "numeric", minute: "2-digit" });

const dayNo = (iso: string) => Date.parse(`${iso.slice(0, 10)}T00:00:00Z`) / 86_400_000;

const STATE_LABEL: Record<State, string> = {
  filed: "Filed",
  enquiry_started: "Enquiry started",
  payment_resent: "Payment re-sent",
  resolved: "Resolved",
};

const ACTIONS: { action: Action; from: State[] }[] = [
  { action: "enquiry_started", from: ["filed"] },
  { action: "payment_resent", from: ["filed", "enquiry_started"] },
  { action: "resolved", from: ["filed", "enquiry_started", "payment_resent"] },
];

const CALLBACK_WORDS: Record<CallbackState, string> = {
  ringing: "Ringing the worker's phone",
  answered: "Callback answered",
  missed: "Callback missed",
};

const STEP_WORDS: Record<string, string> = {
  consent: "at the start",
  problem: "while describing the problem",
  ask_name: "while giving the name",
  disambiguate: "while giving the name",
  verify_phone: "at the phone check",
  offer_complaint: "after hearing the diagnosis",
  readback: "at the read-back",
  correction: "at the read-back",
  callback_consent: "after filing",
  menu: "after filing",
  ask_complaint_no: "during a status check",
};

const ID_LABELS = new Set(["Muster roll", "FTO"]);

const consentWords = (consent: boolean | null) =>
  consent ? "Callback: yes" : consent === false ? "Callback: no" : "Callback: not asked";

const splitActor = (actor: string) => {
  const cut = actor.indexOf(", ");
  return cut < 0 ? [actor, ""] : [actor.slice(0, cut), actor.slice(cut + 2)];
};

const home = (e: MouseEvent) => {
  e.preventDefault();
  navigate("/admin");
};

function usePoll<T>(load: () => Promise<T>, ms = 2000): [T | null, () => void] {
  const [data, setData] = useState<T | null>(null);
  const refresh = useCallback(() => {
    load().then(setData).catch(() => undefined);
  }, [load]);
  useEffect(() => {
    refresh();
    const timer = window.setInterval(refresh, ms);
    return () => window.clearInterval(timer);
  }, [refresh, ms]);
  return [data, refresh];
}

export function Admin({ path }: { path: string }) {
  const match = path.match(/^\/admin\/complaint\/([A-Za-z0-9-]+)/);
  return (
    <div className="admin" lang="en">
      <header className="topbar">
        <div className="topbar-in">
          <a className="topbar-home" href="/admin" onClick={home} aria-label="Hisaab, officials' dashboard">
            <Mark className="topbar-mark" />
            <Wordmark className="topbar-word" />
            <span className="topbar-sub">Officials' dashboard</span>
          </a>
          <div className="topbar-end">
            <span className="topbar-note">Demo records, no login</span>
            <a className="btn" href="/" target="_blank" rel="noreferrer">
              Open worker phone
            </a>
          </div>
        </div>
      </header>
      {match ? <Detail no={match[1]} /> : <List />}
    </div>
  );
}

function List() {
  const load = useCallback(() => api.complaints(), []);
  const [data, refresh] = usePoll<AdminList>(load);
  const [resetting, setResetting] = useState(false);

  if (!data) return <p className="admin-loading">Loading…</p>;
  return (
    <main className="admin-main">
      <div className="list-head">
        <div>
          <h1 className="list-title">
            Complaints<span> by legal clock</span>
          </h1>
          <p className="list-lede">
            Enquiry is due in 7 working days and resolution in 15 (Grievance Redressal Rules 2026, r.5), then the district
            (r.6). Demo date {day(data.today)}.
          </p>
        </div>
        <button
          className="btn btn-ghost"
          disabled={resetting}
          onClick={async () => {
            setResetting(true);
            await api.reset().catch(() => undefined);
            refresh();
            setResetting(false);
          }}
        >
          Reset demo data
        </button>
      </div>
      <Stats s={data.summary} />
      <div className="table-box">
        <table className="ctable">
          <thead>
            <tr>
              <th>Tracking no.</th>
              <th>Worker</th>
              <th>Why the wage is stuck</th>
              <th>Next to act</th>
              <th className="cell-money">Unpaid</th>
              <th className="cell-money">Compensation</th>
              <th>Legal clock</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {data.complaints.map((c) => (
              <Row key={c.no} c={c} />
            ))}
          </tbody>
        </table>
      </div>
      <Handovers list={data.handovers} />
    </main>
  );
}

function Stats({ s }: { s: AdminList["summary"] }) {
  const misShare = s.compensation_act ? (s.compensation_mis / s.compensation_act) * 100 : 0;
  return (
    <dl className="statbox">
      <div className="statbox-cell">
        <dt>Open</dt>
        <dd className="statbox-value">{s.open}</dd>
      </div>
      <div className="statbox-cell" data-alert={s.overdue > 0 || undefined}>
        <dt>Past a legal deadline</dt>
        <dd className="statbox-value">
          {s.overdue > 0 && <i className="statbox-flag" aria-hidden="true" />}
          {s.overdue}
        </dd>
      </div>
      <div className="statbox-cell">
        <dt>Unpaid wages</dt>
        <dd className="statbox-value">{rupees(s.unpaid)}</dd>
      </div>
      <div className="statbox-cell">
        <dt>Delay compensation</dt>
        <dd className="statbox-value">
          {paise(s.compensation_act)} <small>by the Act</small>
        </dd>
        <dd className="statbox-sub">the MIS method shows {paise(s.compensation_mis)}</dd>
        <dd className="statbox-bar" aria-hidden="true">
          <i style={{ width: `${misShare}%` }} />
        </dd>
      </div>
    </dl>
  );
}

function Row({ c }: { c: ComplaintRow }) {
  const open = () => navigate(`/admin/complaint/${c.no}`);
  const [who, how] = splitActor(c.actor);
  return (
    <tr tabIndex={0} onClick={open} onKeyDown={(e) => e.key === "Enter" && open()} data-late={c.clock.tone === "critical" || undefined}>
      <td>
        <span className="mono">{c.no}</span>
        <span className="cell-sub">{day(c.filed_on)}</span>
      </td>
      <td>
        {c.worker.name} <span className="cell-hi" lang="hi">{c.worker.name_hi}</span>
        <span className="cell-sub">
          {c.worker.village}, {c.worker.block}
        </span>
      </td>
      <td>
        {c.issue}
        <span className="cell-sub cell-wrap">{c.official_code}</span>
      </td>
      <td>
        {who}
        {how && <span className="cell-sub">{how}</span>}
      </td>
      <td className="cell-money">{rupees(c.unpaid)}</td>
      <td className="cell-money">
        {paise(c.compensation_act)}
        <span className="cell-sub">MIS {paise(c.compensation_mis)}</span>
      </td>
      <td>
        <ClockChip clock={c.clock} />
      </td>
      <td>
        {STATE_LABEL[c.state]}
        <span className="cell-sub">{consentWords(c.callback_consent)}</span>
      </td>
    </tr>
  );
}

function ClockChip({ clock }: { clock: Clock }) {
  return (
    <span className="clockchip" data-tone={clock.tone}>
      <i aria-hidden="true" />
      {clock.label}
    </span>
  );
}

function SquareToggle() {
  return (
    <svg className="sqtoggle" viewBox="0 0 16 16" aria-hidden="true">
      <rect x="0.5" y="0.5" width="15" height="15" />
      <path d="M4.5 8h7" />
      <path className="sqtoggle-v" d="M8 4.5v7" />
    </svg>
  );
}

function Handovers({ list }: { list: Handover[] }) {
  const [names, setNames] = useState<Map<string, string>>(new Map());
  useEffect(() => {
    api
      .demo()
      .then((d) => setNames(new Map(d.workers.map((w) => [w.id, w.name]))))
      .catch(() => undefined);
  }, []);
  return (
    <section className="handovers">
      <h2 className="dsec-title">Waiting for a person</h2>
      {list.length === 0 ? (
        <p className="handover-empty">No one is waiting.</p>
      ) : (
        <div className="handover-list">
          {list.map((h) => (
            <HandoverRow key={h.id} h={h} name={h.worker_id ? names.get(h.worker_id) ?? "" : "Unknown caller"} />
          ))}
        </div>
      )}
    </section>
  );
}

function HandoverRow({ h, name }: { h: Handover; name: string }) {
  const [turns, setTurns] = useState<Turn[] | null>(null);
  const [failed, setFailed] = useState(false);
  const load = (open: boolean) => {
    if (!open || turns) return;
    setFailed(false);
    api
      .getCall(h.call_id)
      .then((call) => setTurns(call.turns))
      .catch(() => setFailed(true));
  };
  return (
    <details className="handover" onToggle={(e) => load(e.currentTarget.open)}>
      <summary className="handover-sum">
        <SquareToggle />
        <span className="handover-time">{time(h.created_at)}</span>
        <span className="handover-who">{name}</span>
        <span className="handover-why">
          {h.reason.charAt(0).toUpperCase() + h.reason.slice(1)}{" "}
          <span className="handover-step">{STEP_WORDS[h.step] ?? "during the call"}</span>
        </span>
      </summary>
      {turns ? <CallLog turns={turns} /> : <p className="handover-wait">{failed ? "Could not load this call." : "Loading the call…"}</p>}
    </details>
  );
}

function CallLog({ turns }: { turns: Turn[] }) {
  return (
    <ol className="calllog">
      {turns.map((t, i) => (
        <li key={i} className="calllog-line" data-who={t.who}>
          <span className="calllog-meta">
            <b>{t.who === "worker" ? "Worker" : "Helpline"}</b>
            {clockTime(t.at)}
          </span>
          <span className="calllog-text">
            <span className="calllog-hi" lang="hi">
              {t.hi}
            </span>
            <span className="calllog-en">{t.en}</span>
          </span>
        </li>
      ))}
    </ol>
  );
}

function Detail({ no }: { no: string }) {
  const load = useCallback(() => api.complaint(no), [no]);
  const [data, refresh] = usePoll<ComplaintDetail>(load);
  const [acting, setActing] = useState<Action | null>(null);

  if (!data) return <p className="admin-loading">Loading…</p>;

  const act = async (action: Action) => {
    if (acting) return;
    setActing(action);
    await api.act(no, action).catch(() => undefined);
    refresh();
    setActing(null);
  };

  const [they, their] = data.worker.gender === "F" ? ["she", "Her"] : ["he", "His"];
  const comp = data.compensation;

  return (
    <>
      <main className="admin-main detail">
        <a className="detail-back" href="/admin" onClick={home}>
          <BackIcon /> All complaints
        </a>
        <div className="detail-head">
          <div>
            <h1 className="detail-title">
              <span className="mono">{data.no}</span>
              <span>{data.worker.name}</span>
              <span className="detail-hi" lang="hi">
                {data.worker.name_hi}
              </span>
            </h1>
            <p className="detail-meta">
              {data.worker.village}, {data.worker.block} block, {data.worker.district} · received by {data.officer} · filed{" "}
              {day(data.filed_on)}
            </p>
          </div>
          <div className="detail-chips">
            <ClockChip clock={data.clock} />
            <span className="statechip">{STATE_LABEL[data.state]}</span>
          </div>
        </div>

        <section className="dsec">
          <h2 className="dsec-title">What {they} said → what we filed</h2>
          <div className="sf">
            <div>
              <h3 className="dsec-sub">{their} words on the call ({data.lang === "en" ? "English" : "Hindi"}, as heard)</h3>
              <ul className="sf-quotes">
                {data.said.map((s, i) => (
                  <li key={i} className="sf-quote">
                    <p className="sf-hi" lang={data.lang}>
                      {s.hi}
                    </p>
                    {s.understood && <p className="sf-understood">Understood: {s.understood}</p>}
                  </li>
                ))}
              </ul>
            </div>
            <div className="sf-filed">
              <h3 className="dsec-sub">Filed complaint</h3>
              <Kv rows={data.filed} />
            </div>
          </div>
        </section>

        <section className="dsec">
          <h2 className="dsec-title">Delay compensation</h2>
          {comp.act === null ? (
            <p className="dsec-note">{comp.note}</p>
          ) : (
            <>
              <div className="ctotals">
                <div className="ctotal">
                  <span className="ctotal-label">By the Act (Sch. II para 6)</span>
                  <span className="ctotal-value">{paise(comp.act)}</span>
                  <span className="ctotal-formula">{comp.act_formula}</span>
                </div>
                <div className="ctotal">
                  <span className="ctotal-label">By the MIS method</span>
                  <span className="ctotal-value">{paise(comp.mis)}</span>
                  <span className="ctotal-formula">{comp.mis_formula}</span>
                </div>
              </div>
              {comp.delay_days_act > 0 && <DayStrip act={comp.delay_days_act} mis={comp.delay_days_mis} />}
              <p className="dsec-note">The MIS stops counting at the FTO's second signature (CAG report on Karnataka, No. 13 of 2025).</p>
            </>
          )}
        </section>

        <div className="dsec-pair">
          <section className="dsec">
            <h2 className="dsec-title">Legal clock</h2>
            <ClockRail d={data} />
            <dl className="kv">
              <div className="kv-row">
                <dt className="kv-key">Filed</dt>
                <dd className="kv-val">{day(data.filed_on)}</dd>
              </div>
              <div className="kv-row">
                <dt className="kv-key">Enquiry due</dt>
                <dd className="kv-val">
                  {day(data.enquiry_due)}
                  <span className="kv-note">7 working days, r.5(4)</span>
                </dd>
              </div>
              <div className="kv-row">
                <dt className="kv-key">Resolution due</dt>
                <dd className="kv-val">
                  {day(data.resolution_due)}
                  <span className="kv-note">15 days, r.5(5)</span>
                </dd>
              </div>
              <div className="kv-row">
                <dt className="kv-key">If unresolved</dt>
                <dd className="kv-val">Escalates to the district programme coordinator, r.6</dd>
              </div>
            </dl>
          </section>
          <section className="dsec">
            <h2 className="dsec-title">Payment record</h2>
            <WageTrack stops={data.track} />
            <Kv rows={data.record} />
          </section>
        </div>

        <section className="dsec">
          <h2 className="dsec-title">Timeline</h2>
          <ol className="tline">
            {data.timeline.map((e, i) => (
              <li key={i} className="tline-item" data-latest={i === data.timeline.length - 1 || undefined}>
                <i className="tline-mark" aria-hidden="true" />
                <span className="tline-note">{e.note}</span>
                <span className="tline-time">{time(e.at)}</span>
              </li>
            ))}
          </ol>
        </section>

        {data.transcript.length > 0 && (
          <section className="dsec">
            <details className="fullcall">
              <summary className="fullcall-sum">
                <SquareToggle />
                Full call ({data.transcript.length} lines)
              </summary>
              <CallLog turns={data.transcript} />
            </details>
          </section>
        )}
      </main>
      <ActionBar d={data} acting={acting} onAct={act} />
    </>
  );
}

function Kv({ rows }: { rows: FiledField[] }) {
  return (
    <dl className="kv">
      {rows.map((f) => (
        <div key={f.label} className="kv-row">
          <dt className="kv-key">{f.label}</dt>
          <dd className="kv-val">
            {f.correction ? (
              <>
                <span className="kv-diff">
                  <s className="kv-old">{f.correction.old}</s>
                  <span className="kv-new">{f.value}</span>
                  <span className="kv-tag">corrected by voice</span>
                </span>
                <span className="kv-said" lang="hi">
                  {f.correction.said}
                </span>
              </>
            ) : (
              <span className={ID_LABELS.has(f.label) && /\d/.test(f.value) ? "mono" : undefined}>{f.value}</span>
            )}
            {f.note && <span className="kv-note">{f.note}</span>}
          </dd>
        </div>
      ))}
    </dl>
  );
}

function DayStrip({ act, mis }: { act: number; mis: number }) {
  const rows: [string, number][] = [
    ["Act", act],
    ["MIS", mis],
  ];
  return (
    <div className="daystrip" role="img" aria-label={`Days of delay: the Act counts ${act}, the MIS method counts ${mis}.`}>
      {rows.map(([label, counted]) => (
        <div key={label} className="daystrip-row">
          <span className="daystrip-label">{label}</span>
          <span className="daystrip-days">
            {Array.from({ length: act }, (_, i) => (
              <i
                key={i}
                data-on={i < counted || undefined}
                data-cut={i === mis ? "start" : mis === act && i === act - 1 ? "end" : undefined}
              />
            ))}
          </span>
        </div>
      ))}
    </div>
  );
}

function ClockRail({ d }: { d: ComplaintDetail }) {
  const filed = dayNo(d.filed_on);
  const today = dayNo(d.today);
  const resolution = dayNo(d.resolution_due);
  const since = d.clock.since ? dayNo(d.clock.since) : null;
  const span = Math.max(resolution, today) - filed + 9;
  const at = (n: number) => `${((n - filed) / span) * 100}%`;
  const mark = (n: number) => (n < today ? (since !== null && n >= since ? "late" : "past") : "ahead");
  const stops = [
    { label: "Filed", sub: day(d.filed_on, false), n: filed, mark: "past" },
    { label: "Enquiry due", sub: day(d.enquiry_due, false), n: dayNo(d.enquiry_due), mark: mark(dayNo(d.enquiry_due)) },
    { label: "Resolution due", sub: day(d.resolution_due, false), n: resolution, mark: mark(resolution) },
    { label: "District", sub: "if unresolved", n: filed + span, mark: since !== null && today > resolution ? "late" : "ahead" },
  ];
  const todayAlign = (today - filed) / span < 0.12 ? "start" : (today - filed) / span > 0.88 ? "end" : "middle";
  return (
    <div className="clockrail" role="img" aria-label={`Filed ${day(d.filed_on)}, today is ${day(d.today)}. ${d.clock.label}.`}>
      <div className="clockrail-track">
        <i className="clockrail-line" />
        <i className="clockrail-elapsed" style={{ width: at(today) }} />
        {since !== null && <i className="clockrail-late" style={{ left: at(since), width: `${((today - since) / span) * 100}%` }} />}
        {stops.map((s, i) => (
          <span
            key={s.label}
            className="clockrail-stop"
            data-mark={s.mark}
            data-align={i === 0 ? "start" : i === stops.length - 1 ? "end" : "middle"}
            style={{ left: at(s.n) }}
          >
            <i />
            <span className="clockrail-label">
              <b>{s.label}</b>
              <span>{s.sub}</span>
            </span>
          </span>
        ))}
        <span className="clockrail-today" data-align={todayAlign} style={{ left: at(today) }}>
          <b>Today</b>
          <i />
        </span>
      </div>
    </div>
  );
}

function WageTrack({ stops }: { stops: TrackStop[] }) {
  return (
    <ol className="wagetrack">
      {stops.map((s, i) => (
        <li key={s.label} className="wagetrack-stop" data-state={s.state} data-end={i === stops.length - 1 || undefined}>
          <i className="wagetrack-mark" aria-hidden="true">
            {s.state === "stuck" && (
              <svg viewBox="0 0 10 10">
                <path d="M2.5 2.5l5 5M7.5 2.5l-5 5" />
              </svg>
            )}
            {s.state === "done" && i === stops.length - 1 && (
              <svg viewBox="0 0 10 10">
                <path d="M2 5.2l2 2 4-4.4" />
              </svg>
            )}
          </i>
          <span className="wagetrack-label">{s.label}</span>
          <span className="wagetrack-date">{s.date}</span>
        </li>
      ))}
    </ol>
  );
}

function ActionBar({ d, acting, onAct }: { d: ComplaintDetail; acting: Action | null; onAct: (a: Action) => void }) {
  const steps = ACTIONS.map(({ action, from }) => ({
    action,
    doneAt: d.timeline.filter((e) => e.kind === action).at(-1)?.at,
    open: from.includes(d.state),
  }));
  const next = steps.find((s) => !s.doneAt && s.open)?.action;
  return (
    <div className="actbar">
      <div className="actbar-in">
        <div className="actbar-say">
          {d.callback ? (
            <span className="actbar-status" data-callback={d.callback}>
              <i aria-hidden="true" />
              {CALLBACK_WORDS[d.callback]}
            </span>
          ) : d.state === "resolved" ? null : d.callback_consent ? (
            `Payment re-sent rings the worker's phone (ending ${d.worker.phone_last4}) with ${d.lang === "en" ? "an English" : "a Hindi"} callback.`
          ) : (
            "The worker did not say yes to a callback, so the phone will not ring."
          )}
        </div>
        <ol className="actbar-steps">
          {steps.map((s) => (
            <li key={s.action} className="actstep">
              {s.doneAt ? (
                <span className="actstep-done">
                  <i aria-hidden="true" />
                  {STATE_LABEL[s.action]}
                  <span>{day(s.doneAt, false)}</span>
                </span>
              ) : (
                <button
                  className={s.action === next ? "btn btn-ink" : "btn"}
                  disabled={!s.open}
                  aria-busy={acting === s.action || undefined}
                  onClick={() => onAct(s.action)}
                >
                  {STATE_LABEL[s.action]}
                </button>
              )}
            </li>
          ))}
        </ol>
      </div>
    </div>
  );
}
