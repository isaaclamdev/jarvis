"""
jarvis.app_finder
=================
Resolves spoken app names to local executables or shortcuts. Searches Start
Menu and Desktop first, then known install locations, user overrides from
.env, and a persistent cache under JarvisData so repeat launches are instant.
"""

import glob
import json
import os
import difflib
from dataclasses import dataclass
from typing import Optional

from .config import get_logger, APP_PATH_OVERRIDES

log = get_logger("app_finder")

CACHE_PATH = os.path.join(os.path.expanduser("~"), "JarvisData", "app_cache.json")

START_MENU_DIRS = [
    os.path.join(os.environ.get("PROGRAMDATA", r"C:\ProgramData"),
                 r"Microsoft\Windows\Start Menu\Programs"),
    os.path.join(os.environ.get("APPDATA", ""),
                 r"Microsoft\Windows\Start Menu\Programs"),
]
DESKTOP_DIRS = [
    os.path.join(os.path.expanduser("~"), "Desktop"),
    r"C:\Users\Public\Desktop",
]
SEARCH_DIRS = START_MENU_DIRS + DESKTOP_DIRS
SHORTCUT_PATTERNS = ["*.lnk", "*.exe", "*.url"]

# Known install locations for apps that often lack Start Menu shortcuts
# matching the spoken name (Discord, Spotify, etc.).
INSTALL_HINTS = {
    "discord": [
        {
            "path": os.path.join(
                os.environ.get("LOCALAPPDATA", ""), "Discord", "Update.exe"
            ),
            "args": ["--processStart", "Discord.exe"],
        },
        {
            "glob": os.path.join(
                os.environ.get("LOCALAPPDATA", ""), "Discord", "app-*", "Discord.exe"
            ),
        },
    ],
    "spotify": [
        {
            "path": os.path.join(
                os.environ.get("APPDATA", ""), "Spotify", "Spotify.exe"
            ),
        },
    ],
    "steam": [
        {
            "path": r"C:\Program Files (x86)\Steam\steam.exe",
        },
        {
            "path": r"C:\Program Files\Steam\steam.exe",
        },
    ],
    "roblox": [
        {
            "glob": os.path.join(
                os.environ.get("LOCALAPPDATA", ""), "Roblox", "Versions", "*",
                "RobloxPlayerBeta.exe",
            ),
        },
    ],
}


@dataclass
class LaunchTarget:
    path: str
    args: Optional[list] = None
    source: str = "unknown"


def _load_cache() -> dict:
    try:
        if os.path.isfile(CACHE_PATH):
            with open(CACHE_PATH, encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                return data
    except (OSError, json.JSONDecodeError):
        log.warning("Could not read app cache; starting fresh.")
    return {}


def _save_cache(cache: dict):
    try:
        os.makedirs(os.path.dirname(CACHE_PATH), exist_ok=True)
        with open(CACHE_PATH, "w", encoding="utf-8") as f:
            json.dump(cache, f, indent=2)
    except OSError:
        log.exception("Could not save app cache.")


def remember_app(name: str, path: str):
    """Stores a successful launch path for next time."""
    key = name.lower().strip()
    cache = _load_cache()
    cache[key] = path
    _save_cache(cache)


def _from_cache(name: str) -> Optional[LaunchTarget]:
    path = _load_cache().get(name)
    if path and os.path.exists(path):
        return LaunchTarget(path=path, source="cache")
    return None


def _from_override(name: str) -> Optional[LaunchTarget]:
    path = APP_PATH_OVERRIDES.get(name)
    if path and os.path.exists(path):
        return LaunchTarget(path=path, source="override")
    for key, val in APP_PATH_OVERRIDES.items():
        if name in key or key in name:
            if os.path.exists(val):
                return LaunchTarget(path=val, source="override")
    return None


def _from_install_hints(name: str) -> Optional[LaunchTarget]:
    hints = INSTALL_HINTS.get(name, [])
    for hint in hints:
        if "path" in hint:
            path = hint["path"]
            if path and os.path.isfile(path):
                return LaunchTarget(
                    path=path,
                    args=hint.get("args"),
                    source="install_hint",
                )
        if "glob" in hint:
            matches = sorted(glob.glob(hint["glob"]), reverse=True)
            if matches and os.path.isfile(matches[0]):
                return LaunchTarget(path=matches[0], source="install_hint")
    return None


def _scan_shortcuts(name: str) -> Optional[LaunchTarget]:
    """Searches Start Menu and Desktop for a matching shortcut."""
    name = name.lower().strip()
    candidates = {}

    for base in SEARCH_DIRS:
        if not base or not os.path.isdir(base):
            continue
        for pattern in SHORTCUT_PATTERNS:
            for path in glob.glob(os.path.join(base, "**", pattern), recursive=True):
                display = os.path.splitext(os.path.basename(path))[0].lower()
                if display not in candidates:
                    candidates[display] = path

    if not candidates:
        return None

    if name in candidates:
        return LaunchTarget(path=candidates[name], source="start_menu")

    substring_matches = [
        path for display, path in candidates.items()
        if name in display or display in name
    ]
    if substring_matches:
        return LaunchTarget(path=substring_matches[0], source="start_menu")

    close = difflib.get_close_matches(name, candidates.keys(), n=1, cutoff=0.6)
    if close:
        return LaunchTarget(path=candidates[close[0]], source="start_menu")

    return None


def resolve_app(name: str) -> Optional[LaunchTarget]:
    """Returns the best local launch target for a spoken app name, or None."""
    key = name.lower().strip().replace("_", " ")

    for resolver in (_from_override, _from_cache, _from_install_hints, _scan_shortcuts):
        target = resolver(key)
        if target:
            log.info("App '%s' resolved via %s -> %s", key, target.source, target.path)
            return target

    return None
