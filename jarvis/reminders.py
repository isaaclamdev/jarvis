"""
jarvis.reminders
================
Voice-friendly reminders and timers. Stores pending items in JarvisData and
fires them on a background thread, speaking the message when due.
"""

import json
import os
import threading
import time
import uuid
from datetime import datetime, timedelta

from .config import get_logger

log = get_logger("reminders")

REMINDERS_PATH = os.path.join(os.path.expanduser("~"), "JarvisData", "reminders.json")
POLL_INTERVAL_SECONDS = 5


class ReminderService:
    def __init__(self, on_due):
        self._lock = threading.Lock()
        self._items = []
        self._on_due = on_due
        self._load()
        self._thread = threading.Thread(target=self._poll_loop, daemon=True)
        self._thread.start()

    def _load(self):
        try:
            if os.path.isfile(REMINDERS_PATH):
                with open(REMINDERS_PATH, encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, list):
                    self._items = data
                    return
        except (OSError, json.JSONDecodeError):
            log.warning("Could not read reminders file; starting fresh.")
        self._items = []

    def _save(self):
        try:
            os.makedirs(os.path.dirname(REMINDERS_PATH), exist_ok=True)
            with open(REMINDERS_PATH, "w", encoding="utf-8") as f:
                json.dump(self._items, f, indent=2)
        except OSError:
            log.exception("Could not save reminders.")

    def _poll_loop(self):
        while True:
            try:
                self._check_due()
            except Exception:
                log.exception("Reminder poll loop error.")
            time.sleep(POLL_INTERVAL_SECONDS)

    def _check_due(self):
        now = datetime.now()
        due = []
        remaining = []

        with self._lock:
            for item in self._items:
                due_at = datetime.fromisoformat(item["due_at"])
                if due_at <= now:
                    due.append(item)
                else:
                    remaining.append(item)
            self._items = remaining
            if due:
                self._save()

        for item in due:
            label = "Timer" if item.get("kind") == "timer" else "Reminder"
            message = item.get("message") or "Time's up."
            log.info("%s due: %s", label, message)
            try:
                self._on_due(f"{label}: {message}")
            except Exception:
                log.exception("Reminder callback failed.")

    def add_reminder(self, minutes: float, message: str) -> str:
        minutes = max(0.1, float(minutes))
        due_at = datetime.now() + timedelta(minutes=minutes)
        item = {
            "id": str(uuid.uuid4()),
            "kind": "reminder",
            "message": message.strip() or "Reminder",
            "due_at": due_at.isoformat(timespec="seconds"),
        }
        with self._lock:
            self._items.append(item)
            self._save()

        when = due_at.strftime("%I:%M %p").lstrip("0")
        return f"Very good, sir. I'll remind you at {when}: {item['message']}."

    def add_timer(self, minutes: float) -> str:
        minutes = max(0.1, float(minutes))
        due_at = datetime.now() + timedelta(minutes=minutes)
        item = {
            "id": str(uuid.uuid4()),
            "kind": "timer",
            "message": f"{self._format_duration(minutes)} timer finished.",
            "due_at": due_at.isoformat(timespec="seconds"),
        }
        with self._lock:
            self._items.append(item)
            self._save()
        return f"Timer set for {self._format_duration(minutes)}."

    def list_pending(self) -> str:
        with self._lock:
            if not self._items:
                return "You have no pending reminders or timers."
            parts = []
            for item in sorted(self._items, key=lambda x: x["due_at"]):
                due_at = datetime.fromisoformat(item["due_at"])
                when = due_at.strftime("%I:%M %p").lstrip("0")
                kind = "Timer" if item.get("kind") == "timer" else "Reminder"
                msg = item.get("message", "")
                parts.append(f"{kind} at {when}: {msg}")
            return "Pending: " + "; ".join(parts)

    def cancel_all(self) -> str:
        with self._lock:
            count = len(self._items)
            self._items = []
            self._save()
        if count == 0:
            return "There was nothing to cancel."
        return f"Cancelled {count} pending reminder{'s' if count != 1 else ''} and timer{'s' if count != 1 else ''}."

    @staticmethod
    def _format_duration(minutes: float) -> str:
        total_seconds = int(round(minutes * 60))
        if total_seconds < 60:
            return f"{total_seconds} second{'s' if total_seconds != 1 else ''}"
        mins, secs = divmod(total_seconds, 60)
        if secs == 0:
            return f"{mins} minute{'s' if mins != 1 else ''}"
        return f"{mins} minute{'s' if mins != 1 else ''} and {secs} second{'s' if secs != 1 else ''}"
