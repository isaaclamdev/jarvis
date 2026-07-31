"""
jarvis.audio_recorder
======================
AudioRecorder: records a spoken command after the wake word fires, using a
simple energy-based voice-activity detector. Stops after ~1.5s of silence
following the start of speech, saves as 16kHz mono WAV.
"""

import os
import time
import wave
import tempfile
import audioop

try:
    import pyaudio
except ImportError as e:
    raise ImportError(
        f"Missing dependency for audio_recorder module ({e}). "
        "Run: pip install -r requirements.txt"
    )

from .config import get_logger

log = get_logger("audio_recorder")


class AudioRecorder:
    """Records to a temp WAV file and returns its path, or None if nothing
    was said (silence-only capture)."""

    def __init__(self, sample_rate=16000, silence_limit=1.5,
                 max_record_seconds=15, silence_threshold=500):
        self.sample_rate = sample_rate
        self.silence_limit = silence_limit
        self.max_record_seconds = max_record_seconds
        self.silence_threshold = silence_threshold
        self.chunk = 1024
        self.pa = pyaudio.PyAudio()

    def record(self) -> str:
        stream = self.pa.open(
            format=pyaudio.paInt16,
            channels=1,
            rate=self.sample_rate,
            input=True,
            frames_per_buffer=self.chunk,
        )

        frames = []
        silent_chunks = 0
        speaking_started = False
        start_time = time.time()
        chunks_per_second = self.sample_rate / self.chunk
        silence_chunk_limit = int(self.silence_limit * chunks_per_second)

        log.info("Recording command...")
        while True:
            data = stream.read(self.chunk, exception_on_overflow=False)
            frames.append(data)
            volume = audioop.rms(data, 2)

            if volume > self.silence_threshold:
                speaking_started = True
                silent_chunks = 0
            elif speaking_started:
                silent_chunks += 1

            if speaking_started and silent_chunks > silence_chunk_limit:
                break
            if time.time() - start_time > self.max_record_seconds:
                log.info("Max recording time reached.")
                break

        stream.stop_stream()
        stream.close()

        if not speaking_started:
            log.info("No speech detected.")
            return None

        tmp_path = os.path.join(
            tempfile.gettempdir(), f"jarvis_cmd_{int(time.time())}.wav"
        )
        wf = wave.open(tmp_path, "wb")
        wf.setnchannels(1)
        wf.setsampwidth(self.pa.get_sample_size(pyaudio.paInt16))
        wf.setframerate(self.sample_rate)
        wf.writeframes(b"".join(frames))
        wf.close()
        log.info("Saved recording to %s", tmp_path)
        return tmp_path

    def close(self):
        self.pa.terminate()
