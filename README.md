# Jarvis -- Voice-Controlled PC Assistant

A wake-word-activated voice assistant for Windows: say the wake word, speak
a command, and Jarvis transcribes it, decides what to do with an LLM,
executes it on your PC, and speaks a reply back.

Pipeline: **Wake word (openWakeWord) -> Record (VAD) -> Transcribe (Groq
Whisper) -> Decide (Groq Llama 3.3) -> Execute -> Speak (edge-tts)**

## 1. Folder structure

Create this structure on your machine (or just unzip/copy what was
generated for you):

```
jarvis_assistant/              <- project root, cd into this to run it
├── jarvis/                    <- the Python package -- create this folder
│   ├── __init__.py
│   ├── config.py
│   ├── wake_word.py
│   ├── audio_recorder.py
│   ├── stt.py
│   ├── llm.py
│   ├── actions.py
│   └── tts.py
├── main.py                    <- run this file
├── requirements.txt
├── .env.example
└── README.md
```

The `jarvis/` folder must contain `__init__.py` for Python to treat it as a
package -- that's what makes `from jarvis.config import ...` work in
`main.py`.

## 2. Install dependencies

From inside `jarvis_assistant/`:

```
pip install -r requirements.txt
```

Notes:
- If `pip install pyaudio` fails on Windows, grab a prebuilt wheel from
  https://www.lfd.uci.edu/~gohlke/pythonlibs/#pyaudio and install it with
  `pip install <file>.whl`.
- `playsound==1.2.2` (not 1.3.x) is the version that works reliably on
  Windows without extra backends.
- Install ffmpeg and put it on PATH (`winget install ffmpeg`) -- pydub
  needs it for audio conversion.

## 3. Get your free API key

| Service | What it's for      | Get it at |
|---------|---------------------|-----------|
| Groq    | Speech-to-text + LLM | https://console.groq.com/keys |

Generous free tier for personal use. That's the only account/key Jarvis
needs.

Wake word detection uses **openWakeWord**, and text-to-speech uses
**edge-tts** (Microsoft Edge's free online voices) -- both free, no
account, no API key. edge-tts needs internet to synthesize speech (it
streams from Microsoft's service) but requires no sign-up at all.

## 4. Configure

Copy `.env.example` to `.env` in the project root and fill in your values:

```
GROQCLOUD_API_KEY=your-key-here
WAKE_WORD=jarvis
EDGE_TTS_VOICE=en-US-GuyNeural
JARVIS_STARTUP_SOUND=
```

Never commit or share the real `.env` file -- only `.env.example`. If a key
ever leaks (posted publicly, committed to a public repo, etc.), regenerate
it immediately on the provider's dashboard.

Alternatively, set it as a real environment variable instead of using
`.env`, e.g. in PowerShell:

```
setx GROQCLOUD_API_KEY "your-key-here"
```

(close and reopen your terminal afterward for `setx` to take effect)

### Wake word options
Set `WAKE_WORD` to one of: `jarvis` (alias for `hey_jarvis`), `alexa`,
`mycroft` (alias for `hey_mycroft`), `rhasspy` (alias for `hey_rhasspy`).
These are openWakeWord's pretrained models; custom wake words would require
training your own model, which is outside the free pretrained set.

### Optional background ambiance
Set `JARVIS_STARTUP_SOUND` to a path to any local audio file (e.g. a themed
soundtrack) and it will loop quietly in the background (25% volume) for as
long as Jarvis is running, via `pygame.mixer`. It stops automatically when
you Ctrl+C. Leave blank to skip entirely. Adjust the volume by editing
`AmbientPlayer(volume=0.25)` in `main.py` (0.0 = silent, 1.0 = full).

## 5. Run it

```
python main.py
```

Say the wake word, wait for the log line confirming detection, then speak
your command. Ctrl+C to quit.

## 6. Example commands

- "Jarvis, open Chrome" / "close Spotify"
- "turn the volume up" / "mute"
- "increase brightness" / "dim the screen"
- "move the mouse to the center" / "click" / "double click"
- "type hello world"
- "press control shift escape"
- "lock the computer" (shutdown/restart require a typed "yes" confirmation
  in the terminal as a safety check)
- "what's my battery level" / "what time is it"
- "search for the weather in Paris"
- "open youtube.com"
- "what's the capital of France" (general Q&A)
- "remind me in 20 minutes to check the oven"
- "set a timer for 10 minutes"
- "what reminders do I have?" / "cancel my reminders"
- "initiate gaming mode" / "house party protocol"

## 7. Troubleshooting

- **`No module named 'pyaudio'`**: install a prebuilt wheel (see step 2).
- **Wake word never triggers**: check your default mic in Windows Sound
  Settings; confirm openWakeWord's models downloaded successfully on first
  run (check `jarvis.log` for download errors -- needs internet the first
  time only).
- **TTS silent**: edge-tts needs internet to synthesize speech -- confirm
  you're online. If it still fails, try a different `EDGE_TTS_VOICE` (some
  voice names occasionally get renamed by Microsoft); run
  `edge-tts --list-voices` in a terminal to see current valid options.
- **"Access is denied" on system_command**: run your terminal as
  Administrator for shutdown/restart/lock to work reliably.
- **Volume/brightness not working**: pycaw and screen_brightness_control
  depend on Windows APIs and hardware drivers; some laptops need
  vendor-specific brightness tools instead.
- Check `jarvis.log` in the project root for full stack traces on any
  error -- every module logs there.
- **Desktop app not opening (Discord, Spotify, etc.)**: Jarvis now checks
  known install paths and caches successful launches under
  `%USERPROFILE%\JarvisData\app_cache.json`. You can also set an override
  in `.env`, e.g. `APP_DISCORD=C:\Users\you\AppData\Local\Discord\Update.exe`.

## 8. Module reference

| File | Responsibility |
|------|-----------------|
| `jarvis/config.py` | Env vars, key validation, logging setup, wake word validation |
| `jarvis/wake_word.py` | `WakeWordDetector` -- openWakeWord wake word listening (free, offline, no key) |
| `jarvis/audio_recorder.py` | `AudioRecorder` -- mic capture with voice-activity detection |
| `jarvis/stt.py` | `GroqSTT` -- speech-to-text via Groq Whisper |
| `jarvis/llm.py` | `GroqLLM` -- intent/action decision via Groq Llama 3.3, strict JSON output |
| `jarvis/actions.py` | `ActionHandler` -- executes PC-control actions on Windows |
| `jarvis/app_finder.py` | Resolves app names via overrides, cache, install hints, Start Menu |
| `jarvis/reminders.py` | `ReminderService` -- voice reminders and timers |
| `jarvis/text_utils.py` | Shared text normalization for phrase matching |
| `jarvis/tts.py` | `EdgeTTS` -- text-to-speech via Microsoft Edge's free voices |
| `jarvis/ambient.py` | `AmbientPlayer` -- loops background music quietly via pygame.mixer |
| `jarvis/protocols.py` | Named workspace profiles (gaming mode, house party protocol, etc.) |
| `jarvis/boot_sequence.py` | Optional Iron Man-style startup greeting |
| `main.py` | Wires everything together and runs the main loop |
