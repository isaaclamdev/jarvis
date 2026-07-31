"""
jarvis.discord_automation
==========================
DiscordMessenger: sends a Discord message via UI automation (simulated
keystrokes) -- NOT Discord's private/unofficial account API. This keeps
things within Discord's Terms of Service, since it's functionally the same
as a person typing, but it's inherently more fragile than an API call: it
depends on the Discord desktop app being installed, already logged in, and
its UI staying in a predictable state. There is no reliable way to check
someone's online status this way -- this module only sends messages,
best-effort.
"""

import os
import time
import subprocess

try:
    import pyautogui
    import pygetwindow as gw
except ImportError as e:
    raise ImportError(
        f"Missing dependency for discord_automation module ({e}). "
        "Run: pip install -r requirements.txt"
    )

from .config import get_logger
from .app_finder import resolve_app

log = get_logger("discord_automation")


class DiscordMessenger:
    def _launch_discord(self) -> bool:
        target = resolve_app("discord")
        if not target:
            return False
        if target.args:
            subprocess.Popen([target.path] + target.args, shell=False)
        else:
            os.startfile(target.path)
        return True

    def _focus_discord(self) -> bool:
        """Brings the Discord window to the foreground, launching it first
        if it isn't already running. Returns True if a Discord window was
        successfully focused."""
        windows = [w for w in gw.getAllTitles() if "discord" in w.lower() and w.strip()]
        if not windows:
            log.info("Discord not running; attempting to launch it.")
            if not self._launch_discord():
                return False
            time.sleep(8)  # give the app time to launch and log in
            windows = [w for w in gw.getAllTitles() if "discord" in w.lower() and w.strip()]
            if not windows:
                return False

        try:
            win = gw.getWindowsWithTitle(windows[0])[0]
            win.activate()
            time.sleep(0.5)
            return True
        except Exception:
            log.exception("Could not focus the Discord window.")
            return False

    def send_message(self, contact: str, message: str) -> str:
        """Best-effort: opens Discord's quick switcher (Ctrl+K), jumps to
        the DM with `contact`, types `message`, and sends it. Depends on
        Discord being installed, logged in, and `contact` matching an
        existing friend/DM so the quick switcher can find them."""
        if not self._focus_discord():
            return ("I couldn't open Discord to send that message. Make "
                    "sure it's installed.")

        try:
            pyautogui.hotkey("ctrl", "k")
            time.sleep(0.6)
            pyautogui.typewrite(contact, interval=0.03)
            time.sleep(0.8)
            pyautogui.press("enter")
            time.sleep(0.8)
            pyautogui.typewrite(message, interval=0.02)
            pyautogui.press("enter")
            log.info("Attempted to send Discord message to '%s'.", contact)
            return (f"I've sent that to {contact} on Discord -- worth "
                    f"double-checking it landed in the right chat.")
        except Exception:
            log.exception("Discord UI automation failed.")
            return "Something went wrong trying to send that on Discord."
