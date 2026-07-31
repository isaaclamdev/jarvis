"""
jarvis.boot_sequence
=====================
A ~40 second startup sequence: prints a Jarvis-style boot log to the
terminal (status lines plus real system info) timed to roughly match the
louder opening section of the ambient soundtrack, then speaks a short
greeting. Purely cosmetic/informational -- doesn't affect anything else
at startup, and never blocks or delays the actual system if something in
here fails (all wrapped defensively).
"""

import random
import time
from datetime import datetime

try:
    import psutil
except ImportError as e:
    raise ImportError(
        f"Missing dependency for boot_sequence module ({e}). "
        "Run: pip install -r requirements.txt"
    )

from .config import get_logger

log = get_logger("boot_sequence")

# Over-the-top compliments Jarvis throws in on boot. Edit this list freely
# to change the flavor -- one is picked at random each launch.
GLAZE_LINES = [
    "If I may say, sir, you're looking particularly sharp today.",
    "Frankly, running your systems is the highlight of my day.",
    "Statistically speaking, you're operating well above average today, sir.",
    "I've run the numbers -- you're doing better than you think.",
    "Might I add, sir, your decision-making today has been exemplary.",
    "On a scale of one to ten, I'd rate today's potential an eleven, sir.",
]


def _time_of_day_greeting() -> str:
    hour = datetime.now().hour
    if hour < 12:
        return "Good morning"
    elif hour < 18:
        return "Good afternoon"
    return "Good evening"


def _print_line(text: str, delay: float = 3.0):
    print(text)
    time.sleep(delay)


def run_boot_sequence(tts=None, outlook_reader=None, daymap_client=None):
    """Prints a ~40 second Jarvis-style boot log, then optionally speaks a
    short greeting via `tts`, reports flagged emails via `outlook_reader`,
    and reports Daymap assignment grades via `daymap_client` (each
    optional -- pass None to skip)."""
    print("=" * 60)
    print("JARVIS SYSTEM BOOT")
    print("=" * 60)

    try:
        _print_line("Initializing audio subsystems... online.", 3)
        _print_line("Loading wake word detection model... ready.", 3)
        _print_line("Establishing connection to language model... connected.", 3)
        _print_line("Calibrating microphone input... nominal.", 3)

        battery_line = "Battery status... unavailable."
        try:
            batt = psutil.sensors_battery()
            if batt:
                state = "charging" if batt.power_plugged else "on battery"
                battery_line = f"Power status... {int(batt.percent)} percent, {state}."
        except Exception:
            pass
        _print_line(battery_line, 3)

        cpu = psutil.cpu_percent(interval=1)
        _print_line(f"System load... {cpu:.0f} percent CPU utilization. Nominal.", 3)

        ram = psutil.virtual_memory().percent
        _print_line(f"Memory status... {ram:.0f} percent in use. Nominal.", 3)

        now_str = datetime.now().strftime("%I:%M %p").lstrip("0")
        _print_line(f"Local time synchronized... {now_str}.", 3)

        email_summary = None
        if outlook_reader:
            _print_line("Checking flagged emails...", 2)
            try:
                email_summary = outlook_reader.summarize_flagged()
                print(email_summary)
            except Exception:
                log.exception("Flagged email check failed during boot.")

        daymap_summary = None
        if daymap_client:
            _print_line("Checking Daymap for assignment updates...", 2)
            try:
                daymap_summary = daymap_client.summarize()
                print(daymap_summary)
            except Exception:
                log.exception("Daymap check failed during boot.")

        _print_line("All systems nominal. Standing by.", 3)

        greeting = _time_of_day_greeting()
        closing = (f"{greeting}, sir. All systems are online and running "
                   f"smoothly.")
        if email_summary:
            closing += f" {email_summary}"
        if daymap_summary:
            closing += f" {daymap_summary}"
        closing += f" {random.choice(GLAZE_LINES)}"
        closing += " Ready whenever you are."
        print(closing)

        if tts:
            tts.speak(closing)
    except Exception:
        log.exception("Boot sequence hit an error -- continuing startup anyway.")
