import base64
import hashlib
import json
import os
import time
from collections import defaultdict, deque
from pathlib import Path

import httpx

from .demo import WORKERS

SARVAM_URL = "https://api.sarvam.ai"
STT_MODEL = "saaras:v4"
TTS_MODEL = "bulbul:v4-flash"
TTS_SPEAKER = "ritu_hi_customer_warm"
TTS_PACE = 0.95
RATE_LIMIT = 20

KEYTERMS = sorted({w.name_hi for w in WORKERS.values()} | {w.village_hi for w in WORKERS.values()}
                  | {"मज़दूरी", "शिकायत", "आधार", "पेमेंट", "तालाब", "इंसान"})[:50]

_recent: dict[str, deque] = defaultdict(deque)


class VoiceError(Exception):
    pass


def sarvam_key() -> str | None:
    return os.environ.get("SARVAM_API_KEY", "").strip() or None


def allow(client: str) -> bool:
    window = _recent[client]
    cutoff = time.monotonic() - 60
    while window and window[0] < cutoff:
        window.popleft()
    if len(window) >= RATE_LIMIT:
        return False
    window.append(time.monotonic())
    return True


async def transcribe(key: str, audio: bytes, filename: str, content_type: str) -> str:
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(
            f"{SARVAM_URL}/speech-to-text",
            headers={"api-subscription-key": key},
            files={"file": (filename, audio, content_type)},
            data={"model": STT_MODEL, "mode": "transcribe", "language_code": "hi-IN",
                  "keyterms": json.dumps(KEYTERMS, ensure_ascii=False)},
        )
    if resp.status_code != 200:
        raise VoiceError(f"speech-to-text failed with HTTP {resp.status_code}")
    return resp.json().get("transcript", "")


async def synthesize(key: str, text: str, cache_dir: Path) -> bytes:
    cached = cache_dir / f"{hashlib.sha1(text.encode()).hexdigest()}.mp3"
    if cached.exists():
        return cached.read_bytes()
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(
            f"{SARVAM_URL}/text-to-speech",
            headers={"api-subscription-key": key},
            json={"text": text, "language_code": "hi-IN", "model": TTS_MODEL, "speaker": TTS_SPEAKER,
                  "pace": TTS_PACE, "output_audio_codec": "mp3"},
        )
    if resp.status_code != 200:
        raise VoiceError(f"text-to-speech failed with HTTP {resp.status_code}")
    audio = base64.b64decode(resp.json()["audios"][0])
    cache_dir.mkdir(parents=True, exist_ok=True)
    cached.write_bytes(audio)
    return audio
