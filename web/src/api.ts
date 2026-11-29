export type Expect = "lang" | "yesno" | "free" | "name" | "digits" | "complaint_no" | "none";
export type Lang = "hi" | "en";
export type InputMode = "voice" | "keypad" | "text";
export type Source = "voice" | "typed" | "keypad" | "silence";

export interface Line {
  hi: string;
  en: string;
}

export interface Stop {
  hi: string;
  en: string;
  date: string;
  date_en: string;
  state: "done" | "stuck" | "waiting" | "todo";
}

export interface WageCard {
  kind: "wage";
  amount: string;
  days: string;
  work_hi: string;
  work_en: string;
  stuck_hi: string;
  stuck_en: string;
  tone: "done" | "stuck" | "waiting";
  code: string;
  track: Stop[];
}

export interface ReceiptCard {
  kind: "receipt";
  no: string;
  date: string;
  date_en: string;
  officer: string;
  officer_en: string;
  enquiry: string;
  enquiry_en: string;
  resolution: string;
  resolution_en: string;
}

export interface DraftCard {
  kind: "draft";
  fields: { hi: string; en: string; value: string; value_en: string; changed: boolean }[];
}

export interface StatusCard {
  kind: "status";
  no: string;
  name: string;
  name_en: string;
  filed: string;
  filed_en: string;
  escalated: string;
  steps: { hi: string; en: string; state: "done" | "todo" }[];
}

export type Card = WageCard | ReceiptCard | DraftCard | StatusCard;

export interface Reply {
  hi: string;
  en: string;
  lines: Line[];
  card: Card | null;
  speech: string[];
  speech_en: string[];
  lang: Lang;
  expect: Expect;
  input: InputMode;
  end: boolean;
}

export interface Turn {
  who: "worker" | "helpline";
  hi: string;
  en: string;
  at: string;
  source: string | null;
  understood: string | null;
  lines: Line[];
  card: Card | null;
}

export interface CallView {
  id: string;
  lang: Lang | null;
  step: string;
  seq: number;
  reply: Reply | null;
  turns: Turn[];
  worker_id: string | null;
  complaint_no: string | null;
  ended: boolean;
  handed_over: boolean;
}

export interface DemoWorker {
  id: string;
  name: string;
  name_hi: string;
  gender: string;
  village: string;
  village_hi: string;
  block: string;
  district: string;
  relation: string;
  relative: string;
  relative_hi: string;
  phone_last4: string;
  status: string;
}

export interface Callback {
  id: number;
  worker_id: string;
  complaint_no: string;
  state: string;
  created_at: string;
}

export interface Clock {
  label: string;
  tone: "critical" | "attention" | "normal" | "done";
  sort: number;
  since: string | null;
}

export interface ComplaintRow {
  no: string;
  state: "filed" | "enquiry_started" | "payment_resent" | "resolved";
  worker: { id: string; name: string; name_hi: string; gender: string; village: string; block: string; district: string; state: string; phone_last4: string };
  issue: string;
  official_code: string;
  actor: string;
  unpaid: number;
  compensation_act: number | null;
  compensation_mis: number | null;
  filed_on: string;
  enquiry_due: string;
  resolution_due: string;
  clock: Clock;
  callback_consent: boolean | null;
}

export interface Field {
  label: string;
  value: string;
  note?: string;
}

export interface ComplaintDetail extends ComplaintRow {
  lang: Lang;
  officer: string;
  said: { hi: string; understood: string | null; at: string }[];
  filed: FiledField[];
  corrections: Correction[];
  compensation: Compensation;
  record: Field[];
  transcript: Turn[];
  timeline: { at: string; kind: string; note: string }[];
  resent_on: string | null;
  today: string;
  track: TrackStop[];
  callback: CallbackState | null;
}

export interface Handover {
  id: number;
  call_id: string;
  worker_id: string | null;
  step: string;
  reason: string;
  created_at: string;
}

export interface AdminList {
  today: string;
  summary: { open: number; overdue: number; unpaid: number; compensation_act: number; compensation_mis: number };
  complaints: ComplaintRow[];
  handovers: Handover[];
}

export interface Correction {
  field: string;
  old: string;
  new: string;
  said: string;
}

export interface FiledField extends Field {
  correction?: Correction | null;
}

export type Compensation =
  | { act: null; mis: null; note: string }
  | { act: number; mis: number; act_formula: string; mis_formula: string; delay_days_act: number; delay_days_mis: number };

export interface TrackStop {
  label: string;
  date: string;
  state: "done" | "stuck" | "waiting" | "todo";
}

export type CallbackState = "ringing" | "answered" | "missed";

export class NetworkError extends Error {}

async function request<T>(path: string, init?: RequestInit, timeoutMs = 10000): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  let res: Response;
  try {
    res = await fetch(path, { ...init, signal: controller.signal });
  } catch (err) {
    clearTimeout(timer);
    throw new NetworkError(String(err));
  }
  clearTimeout(timer);
  if (res.status >= 500) throw new NetworkError(`HTTP ${res.status}`);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return (await res.json()) as T;
}

const json = (body: unknown): RequestInit => ({
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

export const api = {
  status: () => request<{ sarvam: boolean }>("/api/status"),
  demo: () => request<{ today: string; workers: DemoWorker[] }>("/api/demo"),
  startCall: () => request<CallView>("/api/calls", { method: "POST" }),
  getCall: (id: string) => request<CallView>(`/api/calls/${id}`),
  turn: (id: string, seq: number, text: string | null, source: Source) =>
    request<CallView>(`/api/calls/${id}/turns`, json({ seq, text, source })),
  ringing: (workerId: string) => request<{ callback: Callback | null }>(`/api/phone/${workerId}/ringing`),
  answer: (id: number) => request<{ ask: Reply; complaint_no: string }>(`/api/callbacks/${id}/answer`, { method: "POST" }),
  heard: (id: number, by: "worker" | "other") =>
    request<{ reply: Reply; complaint_no: string }>(`/api/callbacks/${id}/heard`, json({ by })),
  missed: (id: number) => request<{ ok: boolean }>(`/api/callbacks/${id}/missed`, { method: "POST" }),
  complaints: () => request<AdminList>("/api/admin/complaints"),
  complaint: (no: string) => request<ComplaintDetail>(`/api/admin/complaints/${no}`),
  act: (no: string, action: "enquiry_started" | "payment_resent" | "resolved") =>
    request<ComplaintDetail>(`/api/admin/complaints/${no}/actions`, json({ action })),
  reset: () => request<{ ok: boolean }>("/api/admin/reset", { method: "POST" }),
  stt: async (audio: Blob, lang: Lang) => {
    const form = new FormData();
    form.append("file", audio, "speech.webm");
    form.append("lang", lang);
    return request<{ text: string }>("/api/stt", { method: "POST", body: form }, 30000);
  },
};
