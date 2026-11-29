import { useCallback, useEffect, useState } from "react";
import { type AdminList, api, type ComplaintDetail, type ComplaintRow } from "./api";
import { BackIcon } from "./icons";
import { navigate } from "./nav";

const rupees = (n: number | null) => (n === null ? "n/a" : `₹${n.toLocaleString("en-IN", { maximumFractionDigits: 0 })}`);

const paise = (n: number | null) =>
  n === null ? "n/a" : `₹${n.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

const day = (iso: string) =>
  new Date(iso.length === 10 ? `${iso}T00:00:00` : iso).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });

const time = (iso: string) =>
  new Date(iso).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

const STATE_LABEL: Record<ComplaintRow["state"], string> = {
  filed: "Filed",
  enquiry_started: "Enquiry started",
  payment_resent: "Payment re-sent",
  resolved: "Resolved",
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
    <div className="admin">
      <header className="admin-bar">
        <a href="/admin" onClick={(e) => { e.preventDefault(); navigate("/admin"); }} className="admin-title">
          Mazdoori Kahan <span>Officials' dashboard</span>
        </a>
        <div className="admin-bar-right">
          <span className="chip">Demo records · no login</span>
          <a className="admin-link" href="/" target="_blank" rel="noreferrer">Open worker phone</a>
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
  const s = data.summary;
  return (
    <main className="admin-main">
      <div className="admin-head">
        <div>
          <h1>Complaints by legal clock</h1>
          <p className="muted">
            Today is fixed at {day(data.today)} for the demo. Enquiry is due in 7 working days and resolution in 15 days
            (Grievance Redressal Rules, 2 Nov 2026, r.5); unresolved complaints escalate to the district (r.6).
          </p>
        </div>
        <button
          className="btn"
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
      <div className="stats">
        <Stat label="Open" value={String(s.open)} />
        <Stat label="Past a legal deadline" value={String(s.overdue)} tone={s.overdue ? "critical" : undefined} />
        <Stat label="Unpaid wages" value={rupees(s.unpaid)} />
        <Stat label="Compensation by the Act" value={paise(s.compensation_act)} />
        <Stat label="What the MIS method shows" value={paise(s.compensation_mis)} />
      </div>
      <div className="table-wrap">
        <table className="table">
          <thead>
            <tr>
              <th>Tracking no.</th>
              <th>Worker</th>
              <th>Why the wage is stuck</th>
              <th className="num">Unpaid</th>
              <th className="num">Act / MIS</th>
              <th>Legal clock</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {data.complaints.map((c) => (
              <tr key={c.no} onClick={() => navigate(`/admin/complaint/${c.no}`)} tabIndex={0} onKeyDown={(e) => e.key === "Enter" && navigate(`/admin/complaint/${c.no}`)}>
                <td className="mono">{c.no}<div className="muted small">{day(c.filed_on)}</div></td>
                <td>
                  {c.worker.name} <span className="muted" lang="hi">{c.worker.name_hi}</span>
                  <div className="muted small">{c.worker.village}, {c.worker.block}</div>
                </td>
                <td>{c.issue}<div className="muted small">{c.official_code}</div></td>
                <td className="num">{rupees(c.unpaid)}</td>
                <td className="num">{paise(c.compensation_act)}<div className="muted small">{paise(c.compensation_mis)}</div></td>
                <td><span className={`tone tone-${c.clock.tone}`}>{c.clock.label}</span></td>
                <td>
                  {STATE_LABEL[c.state]}
                  <div className="muted small">{c.callback_consent ? "Callback: yes" : c.callback_consent === false ? "Callback: no" : "Callback: not asked"}</div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <section className="handovers">
        <h2>Asked for a person</h2>
        {data.handovers.length === 0 ? (
          <p className="muted">No handovers yet. Saying "इंसान से बात" on a call lands here.</p>
        ) : (
          <ul>
            {data.handovers.map((h) => (
              <li key={h.id}>
                <span className="mono">{time(h.created_at)}</span> · {h.reason} · at step <span className="mono">{h.step}</span>
                {h.worker_id && <> · {h.worker_id}</>}
              </li>
            ))}
          </ul>
        )}
      </section>
    </main>
  );
}

function Stat({ label, value, tone }: { label: string; value: string; tone?: string }) {
  return (
    <div className={`stat${tone ? ` stat-${tone}` : ""}`}>
      <span className="stat-label">{label}</span>
      <span className="stat-value">{value}</span>
    </div>
  );
}

function Detail({ no }: { no: string }) {
  const load = useCallback(() => api.complaint(no), [no]);
  const [data, refresh] = usePoll<ComplaintDetail>(load);
  const [acting, setActing] = useState<string | null>(null);
  const [showCall, setShowCall] = useState(false);

  if (!data) return <p className="admin-loading">Loading…</p>;

  const act = async (action: "enquiry_started" | "payment_resent" | "resolved") => {
    setActing(action);
    await api.act(no, action).catch(() => undefined);
    refresh();
    setActing(null);
  };

  const lastCallback = [...data.timeline].reverse().find((e) => e.kind.startsWith("callback_"));
  const corrected = new Map(data.corrections.map((c) => [c.field, c]));
  const fieldKey: Record<string, string> = { "Days worked": "days", Month: "month", Work: "work" };
  const [they, their] = data.worker.gender === "F" ? ["she", "Her"] : ["he", "His"];

  return (
    <main className="admin-main detail">
      <a className="back" href="/admin" onClick={(e) => { e.preventDefault(); navigate("/admin"); }}>
        <BackIcon /> All complaints
      </a>
      <div className="detail-head">
        <div>
          <h1>
            <span className="mono">{data.no}</span> · {data.worker.name} <span className="muted" lang="hi">{data.worker.name_hi}</span>
          </h1>
          <p className="muted">
            {data.worker.village}, {data.worker.block} block, {data.worker.district} · received by {data.officer} · filed {day(data.filed_on)}
          </p>
        </div>
        <div className="detail-chips">
          <span className={`tone tone-${data.clock.tone}`}>{data.clock.label}</span>
          <span className="chip">{STATE_LABEL[data.state]}</span>
        </div>
      </div>

      <section className="actions">
        <div className="action-buttons">
          <button className="btn" disabled={!!acting || data.state !== "filed"} onClick={() => act("enquiry_started")}>Enquiry started</button>
          <button className="btn btn-primary" disabled={!!acting || data.state === "payment_resent" || data.state === "resolved"} onClick={() => act("payment_resent")}>Payment re-sent</button>
          <button className="btn" disabled={!!acting || data.state === "resolved"} onClick={() => act("resolved")}>Resolved</button>
        </div>
        <p className="muted small">
          {data.callback_consent
            ? `Payment re-sent rings the worker's phone (ending ${data.worker.phone_last4}) with a Hindi callback.`
            : "The worker did not say yes to a callback, so Payment re-sent will not ring the phone."}
          {lastCallback && <> Latest: <b>{lastCallback.note}</b>.</>}
        </p>
      </section>

      <section className="panel">
        <h2>What {they} said → what we filed</h2>
        <div className="said-filed">
          <div>
            <h3>{their} words on the call (Hindi, as heard)</h3>
            <ul className="said">
              {data.said.map((s, i) => (
                <li key={i}>
                  <p lang="hi">{s.hi}</p>
                  <p className="muted small">Understood: {s.understood}</p>
                </li>
              ))}
            </ul>
          </div>
          <div>
            <h3>Filed complaint</h3>
            <dl className="kv">
              {data.filed.map((f) => {
                const c = corrected.get(fieldKey[f.label] ?? "");
                return (
                  <div key={f.label} className={c ? "kv-row corrected" : "kv-row"}>
                    <dt>{f.label}</dt>
                    <dd>
                      {f.value}
                      {f.note && <span className="muted small"> · {f.note}</span>}
                      {c && <div className="small">Corrected by voice from {c.old} → {c.new}: <span lang="hi">"{c.said}"</span></div>}
                    </dd>
                  </div>
                );
              })}
            </dl>
          </div>
        </div>
      </section>

      <section className="panel">
        <h2>Delay compensation: the Act versus the MIS method</h2>
        {data.compensation.act === null ? (
          <p className="muted">{data.compensation.note}</p>
        ) : (
          <div className="comp">
            <div className="comp-box">
              <span className="stat-label">By the Act (Sch. II para 6)</span>
              <span className="comp-value">{paise(data.compensation.act)}</span>
              <span className="muted small">{data.compensation.act_formula}</span>
            </div>
            <div className="comp-box">
              <span className="stat-label">What the MIS method shows</span>
              <span className="comp-value">{paise(data.compensation.mis)}</span>
              <span className="muted small">{data.compensation.mis_formula}</span>
            </div>
            <p className="muted small comp-note">
              The MIS counts delay only up to the FTO's second signature (CAG report on Karnataka, Report No. 13 of 2025). The helpline adds the
              Act's amount to the complaint and never promises it will be paid.
            </p>
          </div>
        )}
      </section>

      <div className="two-col">
        <section className="panel">
          <h2>Legal clock</h2>
          <dl className="kv">
            <div className="kv-row"><dt>Filed</dt><dd>{day(data.filed_on)}</dd></div>
            <div className="kv-row"><dt>Enquiry due</dt><dd>{day(data.enquiry_due)} <span className="muted small">· 7 working days, r.5(4)</span></dd></div>
            <div className="kv-row"><dt>Resolution due</dt><dd>{day(data.resolution_due)} <span className="muted small">· 15 days, r.5(5)</span></dd></div>
            <div className="kv-row"><dt>If unresolved</dt><dd>Escalates to the district programme coordinator, r.6</dd></div>
          </dl>
        </section>
        <section className="panel">
          <h2>Payment record</h2>
          <dl className="kv">
            {data.record.map((f) => (
              <div key={f.label} className="kv-row"><dt>{f.label}</dt><dd className={f.label === "Muster roll" || f.label === "FTO" ? "mono" : undefined}>{f.value}</dd></div>
            ))}
          </dl>
        </section>
      </div>

      <section className="panel">
        <h2>Timeline</h2>
        <ol className="timeline">
          {data.timeline.map((e, i) => (
            <li key={i}><span className="mono">{time(e.at)}</span> {e.note}</li>
          ))}
        </ol>
      </section>

      <section className="panel">
        <button className="link" onClick={() => setShowCall(!showCall)}>{showCall ? "Hide" : "Show"} the full call ({data.transcript.length} lines)</button>
        {showCall && (
          <ol className="call-log">
            {data.transcript.map((t, i) => (
              <li key={i} className={t.who}>
                <span className="small muted">{t.who === "worker" ? "Worker" : "Helpline"} · {time(t.at)}</span>
                <p lang="hi">{t.hi}</p>
                <p className="muted small">{t.en}</p>
              </li>
            ))}
          </ol>
        )}
      </section>
    </main>
  );
}
