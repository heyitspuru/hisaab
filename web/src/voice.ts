import { api, type Lang } from "./api";

interface RecognitionResult {
  isFinal: boolean;
  0: { transcript: string };
}

interface RecognitionEvent {
  resultIndex: number;
  results: ArrayLike<RecognitionResult>;
}

interface Recognition {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  maxAlternatives: number;
  onresult: ((e: RecognitionEvent) => void) | null;
  onerror: ((e: { error: string }) => void) | null;
  onend: (() => void) | null;
  onspeechend: (() => void) | null;
  start(): void;
  stop(): void;
  abort(): void;
}

type RecognitionCtor = new () => Recognition;

const RecognitionClass: RecognitionCtor | undefined =
  (window as unknown as { SpeechRecognition?: RecognitionCtor }).SpeechRecognition ??
  (window as unknown as { webkitSpeechRecognition?: RecognitionCtor }).webkitSpeechRecognition;

export const recognitionSupported = RecognitionClass !== undefined;
export const recorderSupported = typeof MediaRecorder !== "undefined" && !!navigator.mediaDevices?.getUserMedia;

export interface ListenHandlers {
  onInterim(text: string): void;
  onFinal(text: string, speechEndAt: number): void;
  onSilence(): void;
  onDenied(): void;
  onFailed(reason: string): void;
}

export interface Listener {
  start(h: ListenHandlers, lang: Lang): void;
  stop(): void;
  abort(): void;
}

export class BrowserListener implements Listener {
  private rec: Recognition | null = null;

  start(h: ListenHandlers, lang: Lang) {
    if (!RecognitionClass) return h.onFailed("unsupported");
    const rec = new RecognitionClass();
    this.rec = rec;
    let finalText = "";
    let speechEnd = 0;
    let failed = false;
    rec.lang = lang === "en" ? "en-IN" : "hi-IN";
    rec.interimResults = true;
    rec.continuous = false;
    rec.maxAlternatives = 1;
    rec.onresult = (e) => {
      let interim = "";
      for (let i = e.resultIndex; i < e.results.length; i++) {
        const r = e.results[i];
        if (r.isFinal) finalText += r[0].transcript;
        else interim += r[0].transcript;
      }
      h.onInterim(finalText + interim);
    };
    rec.onspeechend = () => {
      speechEnd = performance.now();
    };
    rec.onerror = (e) => {
      failed = true;
      if (e.error === "not-allowed" || e.error === "service-not-allowed") h.onDenied();
      else if (e.error === "no-speech") h.onSilence();
      else if (e.error !== "aborted") h.onFailed(e.error);
    };
    rec.onend = () => {
      if (this.rec === rec) this.rec = null;
      if (failed) return;
      if (finalText.trim()) h.onFinal(finalText.trim(), speechEnd || performance.now());
      else h.onSilence();
    };
    try {
      rec.start();
    } catch {
      h.onFailed("start");
    }
  }

  stop() {
    this.rec?.stop();
  }

  abort() {
    const rec = this.rec;
    this.rec = null;
    if (rec) {
      rec.onend = null;
      rec.onerror = null;
      rec.abort();
    }
  }
}

export class SarvamListener implements Listener {
  private recorder: MediaRecorder | null = null;
  private cleanup: (() => void) | null = null;
  private aborted = false;

  async start(h: ListenHandlers, lang: Lang) {
    this.aborted = false;
    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch {
      return h.onDenied();
    }
    const recorder = new MediaRecorder(stream);
    const chunks: Blob[] = [];
    const ctx = new AudioContext();
    const analyser = ctx.createAnalyser();
    ctx.createMediaStreamSource(stream).connect(analyser);
    const samples = new Float32Array(analyser.fftSize);
    let heard = false;
    let quietSince = 0;
    let speechEnd = 0;
    const startedAt = performance.now();
    const timer = window.setInterval(() => {
      analyser.getFloatTimeDomainData(samples);
      const rms = Math.sqrt(samples.reduce((sum, v) => sum + v * v, 0) / samples.length);
      const t = performance.now();
      if (rms > 0.03) {
        heard = true;
        quietSince = 0;
      } else if (heard && rms < 0.015) {
        quietSince ||= t;
        if (t - quietSince > 1200) this.stop();
      }
      if ((!heard && t - startedAt > 6000) || t - startedAt > 15000) this.stop();
    }, 100);
    this.cleanup = () => {
      window.clearInterval(timer);
      stream.getTracks().forEach((track) => track.stop());
      void ctx.close();
    };
    recorder.ondataavailable = (e) => chunks.push(e.data);
    recorder.onstop = async () => {
      speechEnd = quietSince || performance.now();
      this.cleanup?.();
      this.recorder = null;
      if (this.aborted) return;
      if (!heard) return h.onSilence();
      h.onInterim("…");
      try {
        const { text } = await api.stt(new Blob(chunks, { type: recorder.mimeType }), lang);
        if (text.trim()) h.onFinal(text.trim(), speechEnd);
        else h.onSilence();
      } catch {
        h.onFailed("network");
      }
    };
    this.recorder = recorder;
    recorder.start();
  }

  stop() {
    if (this.recorder?.state === "recording") this.recorder.stop();
  }

  abort() {
    this.aborted = true;
    this.stop();
  }
}

let hindiVoice: SpeechSynthesisVoice | null = null;

let englishVoice: SpeechSynthesisVoice | null = null;

function pickVoice() {
  const voices = window.speechSynthesis?.getVoices() ?? [];
  const hindi = voices.filter((v) => v.lang.toLowerCase().startsWith("hi"));
  hindiVoice = hindi.find((v) => /google|swara|madhur|kiyara|lekha/i.test(v.name)) ?? hindi[0] ?? null;
  const english = voices.filter((v) => v.lang.toLowerCase().startsWith("en-in")).concat(voices.filter((v) => v.lang.toLowerCase().startsWith("en")));
  englishVoice = english[0] ?? null;
}

if (typeof window !== "undefined" && window.speechSynthesis) {
  pickVoice();
  window.speechSynthesis.onvoiceschanged = pickVoice;
}

export type VoiceSource = "clip" | "sarvam" | "browser";

export class Player {
  private clips: Record<string, string> = {};
  private audio: HTMLAudioElement | null = null;
  private token = 0;
  sarvam = false;

  async load() {
    try {
      this.clips = await (await fetch("/audio/manifest.json")).json();
    } catch {
      this.clips = {};
    }
  }

  sourceFor(segment: string): VoiceSource {
    if (this.clips[segment]) return "clip";
    return this.sarvam ? "sarvam" : "browser";
  }

  async play(segments: string[], onStart?: () => void, onSegment?: (index: number) => void): Promise<void> {
    this.stop();
    const token = ++this.token;
    let first = true;
    const started = () => {
      if (first) {
        first = false;
        onStart?.();
      }
    };
    for (const [index, segment] of segments.entries()) {
      if (token !== this.token) return;
      onSegment?.(index);
      const clip = this.clips[segment];
      let url = clip ? `/audio/${clip}` : null;
      if (!url && this.sarvam) url = await this.tts(segment);
      if (token !== this.token) return;
      if (url) await this.playUrl(url, started).catch(() => this.speak(segment, started));
      else await this.speak(segment, started);
    }
  }

  stop() {
    this.token++;
    this.audio?.pause();
    this.audio = null;
    window.speechSynthesis?.cancel();
  }

  private async tts(text: string): Promise<string | null> {
    try {
      const res = await fetch("/api/tts", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text }),
      });
      if (!res.ok) return null;
      return URL.createObjectURL(await res.blob());
    } catch {
      return null;
    }
  }

  private playUrl(url: string, onStart: () => void): Promise<void> {
    return new Promise((resolve, reject) => {
      const audio = new Audio(url);
      this.audio = audio;
      audio.onplaying = onStart;
      audio.onended = () => resolve();
      audio.onpause = () => resolve();
      audio.onerror = () => reject(new Error("audio"));
      audio.play().catch(reject);
    });
  }

  private speak(text: string, onStart: () => void): Promise<void> {
    return new Promise((resolve) => {
      if (!window.speechSynthesis) {
        onStart();
        return resolve();
      }
      const u = new SpeechSynthesisUtterance(text);
      const devanagari = /[\u0900-\u097f]/.test(text);
      u.lang = devanagari ? "hi-IN" : "en-IN";
      const voice = devanagari ? hindiVoice : englishVoice;
      if (voice) u.voice = voice;
      u.rate = 0.9;
      u.onstart = onStart;
      u.onend = () => resolve();
      u.onerror = () => resolve();
      window.speechSynthesis.speak(u);
    });
  }
}

export class Ringer {
  private ctx: AudioContext | null = null;
  private timer = 0;

  start() {
    this.stop();
    try {
      this.ctx = new AudioContext();
    } catch {
      return;
    }
    const ring = () => {
      const ctx = this.ctx;
      if (!ctx) return;
      const t = ctx.currentTime;
      for (const offset of [0, 0.6]) {
        for (const freq of [375, 425]) {
          const osc = ctx.createOscillator();
          const gain = ctx.createGain();
          osc.frequency.value = freq;
          gain.gain.setValueAtTime(0, t + offset);
          gain.gain.linearRampToValueAtTime(0.12, t + offset + 0.02);
          gain.gain.setValueAtTime(0.12, t + offset + 0.4);
          gain.gain.linearRampToValueAtTime(0, t + offset + 0.42);
          osc.connect(gain).connect(ctx.destination);
          osc.start(t + offset);
          osc.stop(t + offset + 0.45);
        }
      }
      navigator.vibrate?.([400, 200, 400]);
    };
    void this.ctx.resume();
    ring();
    this.timer = window.setInterval(ring, 3000);
  }

  stop() {
    window.clearInterval(this.timer);
    void this.ctx?.close();
    this.ctx = null;
  }
}

export function cue() {
  navigator.vibrate?.(60);
  try {
    const ctx = new AudioContext();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.frequency.value = 880;
    gain.gain.setValueAtTime(0.12, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.15);
    osc.connect(gain).connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + 0.16);
    osc.onended = () => void ctx.close();
  } catch {
    return;
  }
}
