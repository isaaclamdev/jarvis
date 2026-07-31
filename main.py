"""
main.py
=======
Entry point for the Jarvis voice assistant. Wires together every module in
the `jarvis` package and runs the listen -> transcribe -> decide -> act ->
speak loop.

Run with:
    python main.py

Press Ctrl+C to quit. See README.md for full setup instructions.
"""

import os
import time

# Validate config FIRST -- fails fast with a friendly message before we
# even try to import the heavier audio/system-control libraries.
from jarvis.config import (
    validate_config,
    get_logger,
    GROQCLOUD_API_KEY,
    EDGE_TTS_VOICE,
    WAKE_WORD,
    STARTUP_SOUND_PATH,
    DAYMAP_URL,
    DAYMAP_USERNAME,
    DAYMAP_PASSWORD,
    DAYMAP_ASSESSMENTS_URL,
)

validate_config()

from jarvis.wake_word import WakeWordDetector
from jarvis.audio_recorder import AudioRecorder
from jarvis.stt import GroqSTT
from jarvis.llm import GroqLLM
from jarvis.actions import ActionHandler
from jarvis.tts import EdgeTTS
from jarvis.text_utils import normalize
from jarvis.reminders import ReminderService

try:
    from jarvis.ambient import AmbientPlayer
except ImportError:
    AmbientPlayer = None

try:
    from jarvis.outlook_mailer import OutlookMailer
except ImportError:
    OutlookMailer = None

try:
    from jarvis.outlook_reader import OutlookReader
except ImportError:
    OutlookReader = None

try:
    from jarvis.daymap import DaymapClient
except ImportError:
    DaymapClient = None

try:
    from jarvis.discord_automation import DiscordMessenger
except ImportError:
    DiscordMessenger = None

from jarvis.protocols import PROTOCOLS, resolve_protocol
from jarvis.people import find_person_file, create_person_file

try:
    from jarvis.boot_sequence import run_boot_sequence
except ImportError:
    run_boot_sequence = None

log = get_logger("main")

# How long Jarvis keeps listening for a follow-up command after the last
# thing you said, before it drops back to passive wake-word listening.
CONVERSATION_TIMEOUT_SECONDS = 12

# Saying any of these during conversation mode ends it immediately, instead
# of waiting for the silence timeout.
STOP_PHRASES = [
    "stop listening", "that's all", "thats all", "never mind", "nevermind",
    "go to sleep", "standby", "stand by", "that will be all",
]

# Quick, deterministic replies that skip the LLM entirely -- these are meant
# to feel like the immediate "yes?" acknowledgement you'd get from the movie
# Jarvis, without the latency of a full round-trip to Groq.
QUICK_REPLIES = {
    "are you there": "Yes, what is it, sir?",
    "you there": "Yes, what is it, sir?",
    "jarvis": "Yes, what is it, sir?",
    "hello": "Hello, sir. What can I do for you?",
}


def _listen_once(recorder, stt) -> str:
    """Records and transcribes a single follow-up utterance, used for
    multi-turn flows like 'what would you like to say?'. Returns an empty
    string if nothing usable was heard."""
    wav_path = recorder.record()
    if not wav_path:
        return ""
    text = stt.transcribe(wav_path)
    try:
        os.remove(wav_path)
    except OSError:
        pass
    return (text or "").strip()


def _handle_command(text, llm, actions, tts, recorder, stt, mailer, messenger,
                     ambient, startup_sound_path, reminders):
    """Runs one command through the quick-reply check, then either a
    multi-turn messaging flow or the standard LLM -> action -> speak
    pipeline. Returns True if this command should end conversation mode."""
    normalized = normalize(text)

    if normalized in STOP_PHRASES or any(p in normalized for p in STOP_PHRASES):
        llm.clear_history()
        tts.speak("Standing by.")
        return True

    protocol_name = resolve_protocol(text)
    if protocol_name:
        tts.speak(f"Initiating {protocol_name.title()}.")
        for step in PROTOCOLS[protocol_name]:
            actions.execute(step)
            time.sleep(1.5)  # brief gap so launches don't collide
        tts.speak(f"{protocol_name.title()} is active.")
        return False

    if normalized in QUICK_REPLIES:
        tts.speak(QUICK_REPLIES[normalized])
        return False

    decision = llm.decide(text)
    action = decision.get("action")
    params = decision.get("params", {}) or {}

    if action == "stop_music":
        if ambient:
            ambient.stop()
            tts.speak("Ambient music stopped.")
        else:
            tts.speak("No ambient music is set up.")
        return False

    if action == "start_music":
        if ambient and startup_sound_path:
            ambient.play_loop(startup_sound_path)
            tts.speak("Ambient music resumed.")
        else:
            tts.speak("No ambient music is set up.")
        return False

    if action == "set_reminder":
        minutes = params.get("minutes")
        message = params.get("message", "").strip()
        if minutes is None:
            tts.speak("How many minutes from now should I remind you?")
            reply = _listen_once(recorder, stt)
            try:
                minutes = float(normalize(reply).split()[0])
            except (ValueError, IndexError):
                tts.speak("I didn't catch a time, so I didn't set a reminder.")
                return False
        if not message:
            tts.speak("What should I remind you about?")
            message = _listen_once(recorder, stt)
            if not message:
                tts.speak("I didn't catch a message, so I didn't set a reminder.")
                return False
        tts.speak(reminders.add_reminder(minutes, message))
        return False

    if action == "set_timer":
        minutes = params.get("minutes")
        if minutes is None:
            tts.speak("How long should I set the timer for?")
            reply = _listen_once(recorder, stt)
            try:
                minutes = float(normalize(reply).split()[0])
            except (ValueError, IndexError):
                tts.speak("I didn't catch a duration, so I didn't set a timer.")
                return False
        tts.speak(reminders.add_timer(minutes))
        return False

    if action == "list_reminders":
        tts.speak(reminders.list_pending())
        return False

    if action == "cancel_reminders":
        tts.speak(reminders.cancel_all())
        return False

    if action == "send_email":
        if not mailer:
            tts.speak("Email isn't set up on this machine.")
            return False
        to = params.get("to", "").strip()
        if not to:
            tts.speak("Who would you like to email?")
            to = _listen_once(recorder, stt)
            if not to:
                tts.speak("I didn't catch that, so I didn't send anything.")
                return False
        tts.speak(f"What would you like to say to {to}?")
        body = _listen_once(recorder, stt)
        if not body:
            tts.speak("I didn't catch a message, so I didn't send anything.")
            return False
        tts.speak(mailer.send_email(to=to, body=body))
        return False

    if action == "send_discord_message":
        if not messenger:
            tts.speak("Discord messaging isn't set up on this machine.")
            return False
        contact = params.get("contact", "").strip()
        if not contact:
            tts.speak("Who would you like to message on Discord?")
            contact = _listen_once(recorder, stt)
            if not contact:
                tts.speak("I didn't catch that, so I didn't send anything.")
                return False
        tts.speak(f"What would you like to say to {contact}?")
        message = _listen_once(recorder, stt)
        if not message:
            tts.speak("I didn't catch a message, so I didn't send anything.")
            return False
        tts.speak(messenger.send_message(contact, message))
        return False

    if action == "open_person_file":
        name = params.get("name", "").strip()
        if not name:
            tts.speak("Who would you like to bring up?")
            name = _listen_once(recorder, stt)
            if not name:
                tts.speak("I didn't catch a name.")
                return False

        existing = find_person_file(name)
        if existing:
            os.startfile(existing)
            tts.speak(f"Here's the file on {name}.")
            return False

        tts.speak(f"I don't have a file on {name}. Should I create one?")
        reply = normalize(_listen_once(recorder, stt))
        if any(w in reply for w in ("yes", "yeah", "sure", "please", "go ahead", "create")):
            path = create_person_file(name)
            os.startfile(path)
            tts.speak(f"I've created a file for {name} and opened it.")
        else:
            tts.speak("Okay, I won't create one.")
        return False

    reply = actions.execute(decision)
    tts.speak(reply)
    return False


def run():
    log.info("Starting Jarvis...")

    tts = EdgeTTS(EDGE_TTS_VOICE)
    reminders = ReminderService(on_due=tts.speak)

    ambient = None
    if STARTUP_SOUND_PATH and AmbientPlayer and os.path.exists(STARTUP_SOUND_PATH):
        ambient = AmbientPlayer(ambient_volume=0.25, boot_volume=0.6, boot_duration=40)
        ambient.play_loop(STARTUP_SOUND_PATH)

    daymap_client = None
    if run_boot_sequence:
        outlook_reader = OutlookReader() if OutlookReader else None
        if DaymapClient and DAYMAP_URL and DAYMAP_USERNAME and DAYMAP_PASSWORD:
            daymap_client = DaymapClient(
                DAYMAP_URL, DAYMAP_USERNAME, DAYMAP_PASSWORD, DAYMAP_ASSESSMENTS_URL
            )
        run_boot_sequence(tts, outlook_reader=outlook_reader, daymap_client=daymap_client)

    wake_detector = WakeWordDetector(access_key=None, keyword=WAKE_WORD)
    recorder = AudioRecorder()
    stt = GroqSTT(GROQCLOUD_API_KEY)
    llm = GroqLLM(GROQCLOUD_API_KEY)
    actions = ActionHandler()
    mailer = OutlookMailer() if OutlookMailer else None
    messenger = DiscordMessenger() if DiscordMessenger else None

    print(f"Jarvis is ready. Say '{WAKE_WORD}' to begin. Ctrl+C to quit.")

    try:
        while True:
            # -- Passive mode: wait for the wake word --
            wake_detector.wait_for_wake_word()
            llm.clear_history()
            tts.speak("Yes, what is it, sir?")

            # -- Conversation mode: keep listening without needing the
            #    wake word again, until silence times out or a stop
            #    phrase is heard. --
            last_activity = time.time()
            while time.time() - last_activity < CONVERSATION_TIMEOUT_SECONDS:
                wav_path = recorder.record()
                if not wav_path:
                    continue  # nothing said this cycle -- keep waiting

                text = stt.transcribe(wav_path)
                try:
                    os.remove(wav_path)
                except OSError:
                    pass

                if not text:
                    continue

                last_activity = time.time()
                should_stop = _handle_command(
                    text, llm, actions, tts, recorder, stt, mailer, messenger,
                    ambient, STARTUP_SOUND_PATH, reminders
                )
                if should_stop:
                    break

            log.info("Conversation timed out or ended; back to passive listening.")

    except KeyboardInterrupt:
        print("\nShutting down Jarvis...")
    finally:
        wake_detector.close()
        recorder.close()
        if ambient:
            ambient.stop()
        if daymap_client:
            daymap_client.close()


if __name__ == "__main__":
    run()
