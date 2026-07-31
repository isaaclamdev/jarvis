"""
jarvis.wake_word
=================
WakeWordDetector: listens continuously on the default microphone for the
configured wake word using openWakeWord -- a free, open-source, on-device
wake word engine. No account, no API key, no expiration.

The first time this runs, openWakeWord downloads its pretrained ONNX models
(a few MB, one-time, requires internet). After that, everything runs fully
offline.
"""

import numpy as np

try:
    import pyaudio
except ImportError as e:
    raise ImportError(
        f"Missing dependency for wake_word module ({e}). "
        "Run: pip install -r requirements.txt"
    )

try:
    from openwakeword.model import Model
    import openwakeword
except ImportError as e:
    raise ImportError(
        f"Missing dependency for wake_word module ({e}). "
        "Run: pip install -r requirements.txt"
    )

from .config import get_logger

log = get_logger("wake_word")

# openWakeWord ships these pretrained models out of the box.
SUPPORTED_WAKE_WORDS = ["hey_jarvis", "alexa", "hey_mycroft", "hey_rhasspy"]

# Friendly aliases so WAKE_WORD=jarvis in .env still works as expected.
WAKE_WORD_ALIASES = {
    "jarvis": "hey_jarvis",
    "hey jarvis": "hey_jarvis",
    "mycroft": "hey_mycroft",
    "hey mycroft": "hey_mycroft",
    "rhasspy": "hey_rhasspy",
    "hey rhasspy": "hey_rhasspy",
    "alexa": "alexa",
}


def resolve_wake_word(raw: str) -> str:
    """Maps a user-friendly WAKE_WORD value (e.g. 'jarvis') to the actual
    openWakeWord model name (e.g. 'hey_jarvis')."""
    key = raw.lower().strip()
    return WAKE_WORD_ALIASES.get(key, key)


class WakeWordDetector:
    """Blocks on `wait_for_wake_word()` until the configured keyword is
    heard, using openWakeWord's on-device detection model."""

    SAMPLE_RATE = 16000
    CHUNK = 1280  # 80ms frames, openWakeWord's expected input size

    def __init__(self, access_key: str, keyword: str):
        # access_key kept for call-signature compatibility with the rest of
        # the app (main.py); openWakeWord doesn't use one.
        self.model_name = resolve_wake_word(keyword)
        if self.model_name not in SUPPORTED_WAKE_WORDS:
            raise ValueError(
                f"Unsupported wake word '{keyword}'. Supported: "
                f"{', '.join(SUPPORTED_WAKE_WORDS)}"
            )

        try:
            # Downloads pretrained models on first run if not already cached.
            openwakeword.utils.download_models()
        except Exception:
            log.warning(
                "Could not verify/download openWakeWord models (offline?). "
                "Continuing -- this only fails if models aren't cached yet."
            )

        try:
            self.model = Model(wakeword_models=[self.model_name])
        except Exception:
            log.exception("Failed to initialize openWakeWord model.")
            raise

        self.pa = pyaudio.PyAudio()
        self.stream = self.pa.open(
            rate=self.SAMPLE_RATE,
            channels=1,
            format=pyaudio.paInt16,
            input=True,
            frames_per_buffer=self.CHUNK,
        )
        log.info("Wake word detector ready (keyword='%s').", self.model_name)

    def wait_for_wake_word(self, threshold: float = 0.5):
        """Blocks until the wake word is heard (prediction score above
        `threshold`, default 0.5)."""
        log.info("Listening for wake word '%s'...", self.model_name)
        while True:
            data = self.stream.read(self.CHUNK, exception_on_overflow=False)
            audio_chunk = np.frombuffer(data, dtype=np.int16)
            predictions = self.model.predict(audio_chunk)
            score = predictions.get(self.model_name, 0.0)
            if score > threshold:
                log.info("Wake word detected! (score=%.2f)", score)
                self.model.reset()
                return

    def close(self):
        try:
            self.stream.stop_stream()
            self.stream.close()
            self.pa.terminate()
        except Exception:
            log.exception("Error while closing wake word detector.")
