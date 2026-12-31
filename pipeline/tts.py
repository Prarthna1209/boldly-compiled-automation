from __future__ import annotations

import asyncio
import wave
from pathlib import Path
from typing import Tuple

import requests
from mutagen.mp3 import MP3

from pipeline.config import Settings
from pipeline.models import TutorialScript


def _get_audio_duration(path: Path) -> float:
    suffix = path.suffix.lower()
    if suffix == ".wav":
        with wave.open(str(path), "rb") as wf:
            frames = wf.getnframes()
            rate = wf.getframerate()
            return frames / float(rate)
    if suffix == ".mp3":
        audio = MP3(str(path))
        return float(audio.info.length)
    raise ValueError(f"Unsupported audio format for duration probe: {path}")


async def _synth_edge_async(text: str, out_path: Path, voice: str, rate: str) -> None:
    import edge_tts

    communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate)
    await communicate.save(str(out_path))


def _synthesize_edge(settings: Settings, text: str, out_dir: Path, stem: str) -> Path:
    out_path = out_dir / f"{stem}.mp3"
    asyncio.run(_synth_edge_async(text, out_path, settings.edge_tts_voice, settings.edge_tts_rate))
    return out_path


def _synthesize_elevenlabs(settings: Settings, text: str, out_dir: Path, stem: str) -> Path:
    if not settings.elevenlabs_api_key:
        raise RuntimeError(
            "ELEVENLABS_API_KEY is not set in .env. Switch TTS_PROVIDER=edge (free) or add your key."
        )
    out_path = out_dir / f"{stem}.mp3"
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{settings.elevenlabs_voice_id}"
    headers = {
        "xi-api-key": settings.elevenlabs_api_key,
        "Content-Type": "application/json",
        "Accept": "audio/mpeg",
    }
    payload = {
        "text": text,
        "model_id": settings.elevenlabs_model_id,
        "voice_settings": {
            "stability": 0.45,
            "similarity_boost": 0.78,
            "style": 0.15,
            "use_speaker_boost": True,
        },
    }
    resp = requests.post(url, headers=headers, json=payload, timeout=120)
    if resp.status_code == 401:
        raise RuntimeError("ElevenLabs rejected your API key (401 Unauthorized).")
    if resp.status_code == 429:
        raise RuntimeError("ElevenLabs quota exceeded or rate-limited (429).")
    resp.raise_for_status()
    out_path.write_bytes(resp.content)
    return out_path


_KOKORO_INSTANCE = None


def _get_kokoro(settings: Settings):
    global _KOKORO_INSTANCE
    if _KOKORO_INSTANCE is not None:
        return _KOKORO_INSTANCE
    try:
        from kokoro_onnx import Kokoro
    except ImportError as exc:
        raise RuntimeError(
            "Local Kokoro TTS is not installed yet.\n"
            "Install it with:\n"
            "  .venv\\Scripts\\pip install kokoro-onnx soundfile\n"
            "And download kokoro-v1.0.onnx + voices-v1.0.bin into ./models/ (see SETUP.md)."
        ) from exc

    if not settings.kokoro_model_path.exists() or not settings.kokoro_voices_path.exists():
        raise RuntimeError(
            f"Kokoro model files not found at:\n"
            f"  {settings.kokoro_model_path}\n"
            f"  {settings.kokoro_voices_path}\n"
            "Run scripts/setup_local_tts.ps1 or see SETUP.md."
        )

    _KOKORO_INSTANCE = Kokoro(str(settings.kokoro_model_path), str(settings.kokoro_voices_path))
    return _KOKORO_INSTANCE


def _synthesize_kokoro(settings: Settings, text: str, out_dir: Path, stem: str) -> Path:
    import soundfile as sf

    kokoro = _get_kokoro(settings)
    samples, sample_rate = kokoro.create(
        text,
        voice=settings.kokoro_voice,
        speed=settings.kokoro_speed,
        lang="en-us",
    )
    out_path = out_dir / f"{stem}.wav"
    sf.write(str(out_path), samples, sample_rate)
    return out_path


def synthesize_text(settings: Settings, text: str, out_dir: Path, stem: str) -> Tuple[Path, float]:
    out_dir.mkdir(parents=True, exist_ok=True)
    provider = settings.tts_provider
    if provider == "edge":
        path = _synthesize_edge(settings, text, out_dir, stem)
    elif provider == "kokoro":
        path = _synthesize_kokoro(settings, text, out_dir, stem)
    elif provider == "elevenlabs":
        path = _synthesize_elevenlabs(settings, text, out_dir, stem)
    else:
        raise ValueError(f"Unsupported TTS_PROVIDER: {provider}. Use edge, kokoro, or elevenlabs.")

    duration = _get_audio_duration(path)
    return path, duration


def synthesize_script_audio(
    settings: Settings,
    script: TutorialScript,
    audio_out_dir: Path,
    scene_padding_sec: float = 0.65,
) -> TutorialScript:
    """Synthesize narration for every scene and compute exact timeline offsets."""
    audio_out_dir.mkdir(parents=True, exist_ok=True)
    cursor = 0.0

    for idx, scene in enumerate(script.scenes, start=1):
        stem = f"{idx:02d}_{scene.id}"
        audio_path, raw_duration = synthesize_text(settings, scene.narration, audio_out_dir, stem)
        padded_duration = round(max(raw_duration + scene_padding_sec, 2.5), 3)
        scene.audio_file = f"audio/{audio_path.name}"
        scene.start_sec = round(cursor, 3)
        scene.duration_sec = padded_duration
        cursor += padded_duration

    script.total_duration_sec = round(cursor, 3)
    return script


def check_elevenlabs_subscription(settings: Settings) -> dict:
    """Query ElevenLabs user subscription endpoint to verify active plan & character quota."""
    if not settings.elevenlabs_api_key:
        raise RuntimeError("ELEVENLABS_API_KEY is empty in .env.")
    resp = requests.get(
        "https://api.elevenlabs.io/v1/user/subscription",
        headers={"xi-api-key": settings.elevenlabs_api_key},
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()
