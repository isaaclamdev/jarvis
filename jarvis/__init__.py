"""
Jarvis -- Voice-Controlled PC Assistant (package)

Modules:
    config          Environment variables, key validation, wake word validation
    wake_word       WakeWordDetector (Picovoice Porcupine)
    audio_recorder  AudioRecorder (mic capture + voice-activity detection)
    stt             GroqSTT (speech-to-text via GroqCloud Whisper)
    llm             GroqLLM (intent/action decision via GroqCloud Llama 3.3)
    actions         ActionHandler (executes PC-control actions on Windows)
    tts             ElevenLabsTTS (text-to-speech + playback)

See the top-level README.md for setup instructions.
"""

__version__ = "2.0.0"
