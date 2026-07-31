"""
jarvis.actions
==============
ActionHandler: executes the action decided by the LLM -- opening/closing
apps, volume/brightness control, mouse/keyboard control, system commands,
info lookups, web search, and website opening.
"""

import os
import difflib
import subprocess
import webbrowser
from datetime import datetime
from ctypes import cast, POINTER

try:
    import psutil
    import pyautogui
    import screen_brightness_control as sbc
    from comtypes import CLSCTX_ALL
    from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
except ImportError as e:
    raise ImportError(
        f"Missing dependency for actions module ({e}). "
        "Run: pip install -r requirements.txt"
    )

from .config import get_logger
from .app_finder import resolve_app, remember_app

log = get_logger("actions")

# When an app can't be found locally (no Start Menu or Desktop shortcut),
# fall back to opening its website instead of failing silently. This map
# covers common apps that are also usable in-browser. Extend freely --
# key is what the spoken app name is checked against, value is the URL to
# open.
WEBSITE_FALLBACKS = {
    "discord": "https://discord.com/app",
    "spotify": "https://open.spotify.com",
    "steam": "https://store.steampowered.com",
    "roblox": "https://www.roblox.com",
    "notion": "https://www.notion.so",
    "slack": "https://slack.com",
    "zoom": "https://zoom.us",
    "whatsapp": "https://web.whatsapp.com",
    "telegram": "https://web.telegram.org",
    "netflix": "https://www.netflix.com",
    "youtube": "https://www.youtube.com",
    "gmail": "https://mail.google.com",
    "google": "https://www.google.com",
    "chatgpt": "https://chat.openai.com",
    "twitter": "https://twitter.com",
    "x": "https://x.com",
    "instagram": "https://www.instagram.com",
    "facebook": "https://www.facebook.com",
    "reddit": "https://www.reddit.com",
    "amazon": "https://www.amazon.com",
    "outlook": "https://outlook.com",
    "teams": "https://teams.microsoft.com",
    "twitch": "https://www.twitch.tv",
    "github": "https://github.com",
    "figma": "https://www.figma.com",
    "canva": "https://www.canva.com",
}


def find_website_fallback(name: str):
    """Looks up `name` in WEBSITE_FALLBACKS using the same exact ->
    substring -> fuzzy matching strategy as find_app_shortcut. Returns a
    URL, or None if nothing close enough is in the map."""
    name = name.lower().strip()

    if name in WEBSITE_FALLBACKS:
        return WEBSITE_FALLBACKS[name]

    substring_matches = [
        url for key, url in WEBSITE_FALLBACKS.items()
        if name in key or key in name
    ]
    if substring_matches:
        return substring_matches[0]

    close = difflib.get_close_matches(name, WEBSITE_FALLBACKS.keys(), n=1, cutoff=0.6)
    if close:
        return WEBSITE_FALLBACKS[close[0]]

    return None


def find_app_shortcut(name: str):
    """Returns a launch path for `name`, or None. Kept for modules that
    expect a plain path string (e.g. discord_automation)."""
    target = resolve_app(name)
    return target.path if target else None


class ActionHandler:
    # Fast-path for very common apps -- checked before searching the Start
    # Menu, since these are instant and don't depend on shortcut naming.
    COMMON_APPS = {
        "notepad": "notepad.exe",
        "calculator": "calc.exe",
        "paint": "mspaint.exe",
        "explorer": "explorer.exe",
        "file explorer": "explorer.exe",
        "cmd": "cmd.exe",
        "command prompt": "cmd.exe",
        "terminal": "wt.exe",
        "task manager": "taskmgr.exe",
        "control panel": "control.exe",
        "settings": "start ms-settings:",
    }

    def __init__(self):
        self._volume = None  # lazy pycaw endpoint

    def _get_volume_interface(self):
        if self._volume is None:
            devices = AudioUtilities.GetSpeakers()
            interface = devices.Activate(
                IAudioEndpointVolume._iid_, CLSCTX_ALL, None
            )
            self._volume = cast(interface, POINTER(IAudioEndpointVolume))
        return self._volume

    def execute(self, decision: dict) -> str:
        action = decision.get("action", "answer")
        params = decision.get("params", {}) or {}
        speak = decision.get("speak", "")

        try:
            handler = getattr(self, f"_do_{action}", None)
            if handler is None:
                log.warning("Unknown action '%s'.", action)
                return speak or "I'm not sure how to do that."
            result = handler(params)
            # Handlers that compute a real value to report (e.g. get_info)
            # return a complete sentence here -- use it as the spoken
            # reply instead of the LLM's generic pre-written line, which
            # was written before the real value was known.
            if result:
                speak = result
            return speak
        except Exception:
            log.exception("Error executing action '%s'.", action)
            return f"I ran into a problem trying to do that: {action}."

    def _do_open_app(self, params):
        app = str(params.get("app", "")).lower().strip().replace("_", " ")

        # 1. Known common app -> launch directly, fastest path.
        if app in self.COMMON_APPS:
            exe = self.COMMON_APPS[app]
            log.info("Opening app (common): %s (%s)", app, exe)
            if exe.startswith("start "):
                os.system(exe)
            else:
                subprocess.Popen(exe, shell=True)
            return

        # 2. Resolve via overrides, cache, install hints, or Start Menu.
        target = resolve_app(app)
        if target:
            log.info("Opening app (%s): %s -> %s", target.source, app, target.path)
            if target.args:
                subprocess.Popen([target.path] + target.args, shell=False)
            else:
                os.startfile(target.path)
            remember_app(app, target.path)
            return

        # 3. Not found anywhere local -- fall back to the web instead of
        #    silently failing. Try a known website for this app first,
        #    then a general web search as a last resort.
        log.warning("No local match for '%s'; falling back to the web.", app)
        url = find_website_fallback(app)
        if url:
            webbrowser.open(url)
            return (f"I couldn't find {app} on your desktop, so I'm "
                    f"opening it in your browser instead.")

        search_url = f"https://www.google.com/search?q={app.replace(' ', '+')}"
        webbrowser.open(search_url)
        return (f"I couldn't find {app} on your desktop, so I'm "
                f"searching the web for it instead.")

    def _do_close_app(self, params):
        app = str(params.get("app", "")).lower().strip().replace("_", " ")

        if app in self.COMMON_APPS:
            exe = os.path.basename(self.COMMON_APPS[app])
        else:
            # Try to find the real process image name via a Start Menu
            # shortcut's target, falling back to the spoken name itself.
            shortcut = find_app_shortcut(app)
            exe = os.path.basename(shortcut) if shortcut else app

        if not exe.endswith(".exe"):
            exe += ".exe"

        log.info("Closing app: %s", exe)
        result = subprocess.run(["taskkill", "/IM", exe, "/F"], capture_output=True)

        if result.returncode != 0:
            # Fall back to fuzzy-matching a running process by name --
            # handles cases where the shortcut's image name differs from
            # the actual running process (common with games/launchers).
            target = app.replace(" ", "").lower()
            for proc in psutil.process_iter(["name"]):
                pname = (proc.info.get("name") or "").lower()
                if target in pname.replace(" ", ""):
                    log.info("Closing app (process match): %s", pname)
                    subprocess.run(["taskkill", "/PID", str(proc.pid), "/F"],
                                    capture_output=True)

    def _do_volume_up(self, params):
        vol = self._get_volume_interface()
        current = vol.GetMasterVolumeLevelScalar()
        vol.SetMasterVolumeLevelScalar(min(1.0, current + 0.1), None)

    def _do_volume_down(self, params):
        vol = self._get_volume_interface()
        current = vol.GetMasterVolumeLevelScalar()
        vol.SetMasterVolumeLevelScalar(max(0.0, current - 0.1), None)

    def _do_mute(self, params):
        vol = self._get_volume_interface()
        vol.SetMute(1, None)

    def _do_brightness_up(self, params):
        current = sbc.get_brightness()[0]
        sbc.set_brightness(min(100, current + 10))

    def _do_brightness_down(self, params):
        current = sbc.get_brightness()[0]
        sbc.set_brightness(max(0, current - 10))

    def _do_mouse_move(self, params):
        if params.get("direction") == "center":
            w, h = pyautogui.size()
            pyautogui.moveTo(w // 2, h // 2, duration=0.3)
        else:
            x = int(params.get("x", pyautogui.position()[0]))
            y = int(params.get("y", pyautogui.position()[1]))
            pyautogui.moveTo(x, y, duration=0.3)

    def _do_click(self, params):
        button = params.get("button", "left")
        double = bool(params.get("double", False))
        if double:
            pyautogui.doubleClick(button=button)
        else:
            pyautogui.click(button=button)

    def _do_type_text(self, params):
        text = params.get("text", "")
        pyautogui.typewrite(text, interval=0.02)

    def _do_press_keys(self, params):
        keys = params.get("keys", [])
        if keys:
            pyautogui.hotkey(*keys)

    def _do_system_command(self, params):
        cmd = str(params.get("command", "")).lower()
        if cmd in ("shutdown", "restart"):
            print(f"Jarvis wants to {cmd} the PC. Say 'yes' to confirm "
                  "(this safety check runs in the terminal).")
            confirm = input(f"Type 'yes' to confirm {cmd}: ").strip().lower()
            if confirm != "yes":
                log.info("System command '%s' cancelled by user.", cmd)
                return
            if cmd == "shutdown":
                os.system("shutdown /s /t 5")
            else:
                os.system("shutdown /r /t 5")
        elif cmd == "lock":
            os.system("rundll32.exe user32.dll,LockWorkStation")
        else:
            log.warning("Unrecognized system command '%s'.", cmd)

    def _do_get_info(self, params):
        info_type = params.get("type", "")
        if info_type == "battery":
            batt = psutil.sensors_battery()
            if batt is None:
                return "This device doesn't report a battery status."
            plugged = "and it's charging" if batt.power_plugged else "and it's not charging"
            log.info("Battery: %s", batt)
            return f"Battery is at {int(batt.percent)} percent, {plugged}."
        elif info_type == "time":
            now = datetime.now().strftime("%I:%M %p").lstrip("0")
            log.info("Time: %s", now)
            return f"It's {now}."
        elif info_type == "cpu":
            usage = psutil.cpu_percent(interval=0.5)
            log.info("CPU: %s%%", usage)
            return f"CPU usage is at {usage:.0f} percent."
        elif info_type == "ram":
            usage = psutil.virtual_memory().percent
            log.info("RAM: %s%%", usage)
            return f"RAM usage is at {usage:.0f} percent."
        else:
            log.warning("Unrecognized get_info type '%s'.", info_type)
            return None

    def _do_web_search(self, params):
        query = params.get("query", "")
        if query:
            webbrowser.open(f"https://www.google.com/search?q={query}")

    def _do_open_website(self, params):
        url = params.get("url", "")
        if url:
            if not url.startswith("http"):
                url = "https://" + url
            webbrowser.open(url)

    def _do_answer(self, params):
        # Nothing to execute -- the "speak" field carries the answer.
        pass
