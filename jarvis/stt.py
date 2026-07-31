"""
jarvis.stt
==========
GroqSTT: transcribes a WAV file using GroqCloud's whisper-large-v3 endpoint
(free tier).
"""

import os
import requests

from .config import get_logger

log = get_logger("stt")


class GroqSTT:
    URL = "https://api.groq.com/openai/v1/audio/transcriptions"

    def __init__(self, api_key: str):
        self.api_key = api_key

    def transcribe(self, wav_path: str) -> str:
        try:
            with open(wav_path, "rb") as f:
                files = {"file": (os.path.basename(wav_path), f, "audio/wav")}
                data = {"model": "whisper-large-v3"}
                headers = {"Authorization": f"Bearer {self.api_key}"}
                resp = requests.post(
                    self.URL, headers=headers, files=files, data=data,
                    timeout=30,
                )
            resp.raise_for_status()
            text = resp.json().get("text", "").strip()
            log.info("Transcription: %s", text)
            return text
        except requests.exceptions.RequestException:
            log.exception("STT request failed.")
            return ""
        except Exception:
            log.exception("Unexpected STT error.")
            return ""
