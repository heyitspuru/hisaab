import type { Card, DraftCard, Lang, ReceiptCard, StatusCard, WageCard } from "./api";
import { CrossIcon, TickIcon } from "./icons";
import { T } from "./strings";

export type OrbState = "idle" | "listen" | "speak" | "think";

export function Orb({ state, size = "large" }: { state: OrbState; size?: "large" | "small" }) {
  return (
    <span className={`orb orb-${state} orb-${size}`} aria-hidden="true">
      <span className="orb-ring" />
      <span className="orb-ring orb-ring-late" />
      <span className="orb-core" />
    </span>
  );
}

function WageView({ card, lang }: { card: WageCard; lang: Lang }) {
  const en = lang === "en";
  return (
    <div className={`card wage tone-${card.tone}`}>
      <div className="wage-head">
        <span className="wage-amount">{card.amount}</span>
        <span className="wage-work">
          {card.days} {T[lang].days} · {en ? card.work_en : card.work_hi}
        </span>
      </div>
      <ol className="track">
        {card.track.map((stop) => (
          <li key={stop.en} className={`stop stop-${stop.state}`}>
            <span className="stop-mark">
              {stop.state === "stuck" ? <CrossIcon /> : stop.state === "done" && card.tone === "done" ? <TickIcon /> : null}
            </span>
            <span className="stop-hi">{en ? stop.en : stop.hi}</span>
            <span className="stop-date">{(en ? stop.date_en : stop.date) || (en ? "" : stop.en)}</span>
          </li>
        ))}
      </ol>
      <p className="wage-stuck">
        <span className="wage-dot" />
        {en ? card.stuck_en : card.stuck_hi}
        {card.code && <span className="code-chip">{card.code}</span>}
      </p>
    </div>
  );
}

export function ReceiptView({ card, lang }: { card: ReceiptCard; lang: Lang }) {
  const t = T[lang];
  const en = lang === "en";
  return (
    <div className="card receipt">
      <span className="stamp" aria-hidden="true">
        {en ? "RECEIVED" : "प्राप्त"}
        {!en && <small>RECEIVED</small>}
      </span>
      <p className="receipt-head">
        <span className="receipt-check">
          <TickIcon />
        </span>
        <span>
          {t.registered}
          <span className="receipt-date">{en ? card.date_en : card.date}</span>
        </span>
      </p>
      <p className="tiles" aria-label={card.no}>
        {card.no.split("").map((ch, i) => (
          <span key={i} className={ch === "-" ? "tile-gap" : "tile"}>
            {ch === "-" ? "" : ch}
          </span>
        ))}
      </p>
      <p className="receipt-meta">{en ? card.officer_en : card.officer}</p>
      <ol className="due">
        <li className="due-done">
          <span className="due-mark" />
          <b>{t.today}</b>
          <span>{t.filed}</span>
        </li>
        <li>
          <span className="due-mark" />
          <b>{en ? card.enquiry_en : card.enquiry}</b>
          <span>{t.enquiry}</span>
        </li>
        <li>
          <span className="due-mark" />
          <b>{en ? card.resolution_en : card.resolution}</b>
          <span>{t.resolution}</span>
        </li>
      </ol>
    </div>
  );
}

function DraftView({ card, lang }: { card: DraftCard; lang: Lang }) {
  const en = lang === "en";
  return (
    <div className="card draft">
      <p className="card-title">{T[lang].draftTitle}</p>
      <dl>
        {card.fields.map((f) => (
          <div key={f.en} className={f.changed ? "changed" : undefined}>
            <dt>{en ? f.en : f.hi}</dt>
            <dd>{en ? f.value_en : f.value}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

function StatusView({ card, lang }: { card: StatusCard; lang: Lang }) {
  const en = lang === "en";
  return (
    <div className="card status">
      <div className="wage-head">
        <span className="status-no">{card.no}</span>
        <span className="wage-work">
          {en ? card.name_en : card.name} · {en ? card.filed_en : card.filed}
        </span>
      </div>
      <ol className="track">
        {card.steps.map((step) => (
          <li key={step.en} className={`stop stop-${step.state}`}>
            <span className="stop-mark" />
            <span className="stop-hi">{en ? step.en : step.hi}</span>
          </li>
        ))}
      </ol>
      {card.escalated && (
        <p className="wage-stuck status-escalated">
          <span className="wage-dot" />
          {T[lang].escalated}
        </p>
      )}
    </div>
  );
}

export function CardView({ card, lang }: { card: Card; lang: Lang }) {
  if (card.kind === "wage") return <WageView card={card} lang={lang} />;
  if (card.kind === "receipt") return <ReceiptView card={card} lang={lang} />;
  if (card.kind === "draft") return <DraftView card={card} lang={lang} />;
  return <StatusView card={card} lang={lang} />;
}
