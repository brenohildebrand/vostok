import asyncio
import hashlib
import os
import platform
import shutil
import subprocess
import threading
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

AUDIO_DIR = Path("audio")
AUDIO_DIR.mkdir(exist_ok=True)

def _load_voices() -> list[str]:
    ids = os.getenv("ELEVENLABS_VOICE_IDS", "")
    if ids:
        return [v.strip() for v in ids.split(",") if v.strip()]
    single = os.getenv("ELEVENLABS_VOICE_ID", "")
    return [single] if single else []


VOICES      = _load_voices()
_voice_index = 0
_VOICE      = VOICES[0] if VOICES else ""
_MODEL      = "eleven_multilingual_v2"
_client     = None


def _get_client():
    global _client
    if _client is None:
        key = os.getenv("ELEVENLABS_API_KEY")
        if not key:
            return None
        from elevenlabs.client import ElevenLabs
        _client = ElevenLabs(api_key=key)
    return _client


def cycle_voice() -> int:
    global _voice_index, _VOICE
    if not VOICES:
        return 0
    _voice_index = (_voice_index + 1) % len(VOICES)
    _VOICE = VOICES[_voice_index]
    return _voice_index + 1  # 1-based for display


def _resolve_voice(gender: str) -> str:
    if gender == "f":
        v = os.getenv("ELEVENLABS_FEMALE_VOICE_ID", "")
        if v:
            return v
    elif gender == "m":
        v = os.getenv("ELEVENLABS_MALE_VOICE_ID", "")
        if v:
            return v
    return _VOICE


def cached_path(text: str, voice_id: str = "") -> Path:
    key = hashlib.md5(f"{voice_id}\n{text}".encode()).hexdigest()
    return AUDIO_DIR / f"{key}.mp3"


def card_path(text: str, gender: str = "n") -> Path:
    return cached_path(text, _resolve_voice(gender))


def _generate_sync(text: str, voice_id: str) -> Path | None:
    path = cached_path(text, voice_id)
    if path.exists():
        return path
    client = _get_client()
    if client is None or not voice_id:
        return None
    try:
        chunks = client.text_to_speech.convert(
            voice_id=voice_id,
            text=text,
            model_id=_MODEL,
            language_code="ru",
            output_format="mp3_44100_128",
        )
        with open(path, "wb") as f:
            for chunk in chunks:
                if chunk:
                    f.write(chunk)
        return path
    except Exception:
        return None


def _play_linux(path: Path) -> None:
    for cmd in (
        ["mpg123", "-q", str(path)],
        ["mpg321", "-q", str(path)],
        ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", str(path)],
        ["cvlc", "--play-and-exit", "--quiet", str(path)],
    ):
        if shutil.which(cmd[0]):
            subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return


def _play_windows(path: Path) -> None:
    try:
        from playsound import playsound
        threading.Thread(target=playsound, args=(str(path.resolve()),), daemon=True).start()
    except ImportError:
        pass  # pip install playsound to enable audio on Windows


def play(path: Path) -> None:
    if not (path and path.exists()):
        return
    try:
        system = platform.system()
        if system == "Darwin":
            subprocess.Popen(
                ["afplay", str(path)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        elif system == "Linux":
            _play_linux(path)
        elif system == "Windows":
            _play_windows(path)
    except Exception:
        pass


async def speak(text: str, gender: str = "n") -> None:
    """Generate (if needed) then play audio. Fire-and-forget safe."""
    voice_id = _resolve_voice(gender)
    path = await asyncio.to_thread(_generate_sync, text, voice_id)
    if path:
        play(path)
