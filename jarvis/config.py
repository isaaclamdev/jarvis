"""
jarvis.config
=============
Central place for environment variables, API key validation, logging setup,
and wake word validation. Every other module imports its settings from here
so there's exactly one source of truth.

SECURITY NOTE: This file intentionally does NOT hardcode any real API keys.
Set them as environment variables or in a local .env file (see
.env.example in the project root). If you ever choose to hardcode a key
here for convenience, remember to remove it again before sharing this
project or committing it anywhere -- anyone with the file could otherwise
run up usage on your account.
"""

import os
import sys
import platform
import logging

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

if platform.system() != "Windows":
    print("ERROR: Jarvis is built for Windows 10/11 only. Exiting.")
    sys.exit(1)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.FileHandler("jarvis.log", encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(f"jarvis.{name}")


log = get_logger("config")

GROQCLOUD_API_KEY = os.environ.get("GROQCLOUD_API_KEY", "")

EDGE_TTS_VOICE = os.environ.get("EDGE_TTS_VOICE", "en-US-GuyNeural").strip()

STARTUP_SOUND_PATH = os.environ.get("JARVIS_STARTUP_SOUND", "").strip() or None

DAYMAP_URL = os.environ.get("DAYMAP_URL", "").strip()
DAYMAP_USERNAME = os.environ.get("DAYMAP_USERNAME", "").strip()
DAYMAP_PASSWORD = os.environ.get("DAYMAP_PASSWORD", "").strip()
DAYMAP_ASSESSMENTS_URL = os.environ.get("DAYMAP_ASSESSMENTS_URL", "").strip()
DAYMAP_SCHOOL_NAME = os.environ.get("DAYMAP_SCHOOL_NAME", "").strip()
DAYMAP_GOOGLE_EMAIL = os.environ.get("DAYMAP_GOOGLE_EMAIL", "").strip()
DAYMAP_CHROME_USER_DATA_DIR = os.environ.get("DAYMAP_CHROME_USER_DATA_DIR", "").strip()
DAYMAP_CHROME_PROFILE_DIRECTORY = os.environ.get("DAYMAP_CHROME_PROFILE_DIRECTORY", "Default").strip()

WAKE_WORD = os.environ.get("WAKE_WORD", "jarvis").lower().strip()


def _load_app_path_overrides() -> dict:
    """Reads APP_<NAME>=path entries from the environment, e.g.
    APP_DISCORD=C:\\Users\\you\\AppData\\Local\\Discord\\Update.exe"""
    overrides = {}
    for key, val in os.environ.items():
        if not key.startswith("APP_"):
            continue
        path = val.strip()
        if not path:
            continue
        app_name = key[4:].lower().replace("_", " ")
        overrides[app_name] = path
    return overrides


APP_PATH_OVERRIDES = _load_app_path_overrides()

SUPPORTED_WAKE_WORDS = [
    "jarvis", "hey_jarvis", "alexa", "mycroft", "hey_mycroft",
    "rhasspy", "hey_rhasspy",
]


def validate_config():
    missing = [
        name for name, val in [
            ("GROQCLOUD_API_KEY", GROQCLOUD_API_KEY),
        ] if not val
    ]
    if missing:
        print("=" * 70)
        print("Jarvis can't start yet -- some setup is missing.")
        print("The following API keys/values were not found:")
        for name in missing:
            print(f"  - {name}")
        print()
        print("How to fix this:")
        print("  1. Get a free key from:")
        print("     Groq -> https://console.groq.com/keys")
        print("  2. Copy .env.example to .env and fill in the value, OR set")
        print("     it as an environment variable, e.g. in PowerShell:")
        print('     setx GROQCLOUD_API_KEY "your-key-here"')
        print("  3. Close and reopen your terminal, then run this script again.")
        print("=" * 70)
        sys.exit(1)

    if WAKE_WORD not in SUPPORTED_WAKE_WORDS:
        print(f"ERROR: Unsupported WAKE_WORD '{WAKE_WORD}'. Supported options:")
        for w in SUPPORTED_WAKE_WORDS:
            print(f"  - {w}")
        sys.exit(1)

    log.info("Configuration validated OK. Wake word = '%s'.", WAKE_WORD)
