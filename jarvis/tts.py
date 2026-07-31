"""
jarvis.tts
==========
EdgeTTS: converts text to speech using Microsoft Edge's free online voices
(via the edge-tts library) and plays it back locally. No API key, no
account, no cost -- the same voices used by Edge's "Read Aloud" feature.
Requires internet (it streams from Microsoft's service), but nothing to
sign up for or pay.
"""

import os
import time
import asyncio
import tempfile

try:
    import edge_tts
except ImportError as e:
    raise ImportError(
        f"Missing dependency for tts module ({e}). "
        "Run: pip install -r requirements.txt"
    )

try:
    from playsound import playsound
except ImportError as e:
    raise ImportError(
        f"Missing dependency for tts module ({e}). "
        "Run: pip install -r requirements.txt"
    )

from .config import get_logger

log = get_logger("tts")


class EdgeTTS:
    """Free text-to-speech via Microsoft Edge's online voices."""

    def __init__(self, voice: str = "en-US-GuyNeural"):
        self.voice = voice

    def speak(self, text: str):
        if not text:
            return
        try:
            tmp_path = os.path.join(
                tempfile.gettempdir(), f"jarvis_reply_{int(time.time())}.mp3"
            )
            asyncio.run(self._synthesize(text, tmp_path))
            playsound(tmp_path)
            os.remove(tmp_path)
        except Exception:
            log.exception("TTS request/playback failed.")
            print(f"(TTS unavailable) Jarvis: {text}")

    async def _synthesize(self, text: str, out_path: str):
        communicate = edge_tts.Communicate(text, self.voice)
        await communicate.save(out_path)
