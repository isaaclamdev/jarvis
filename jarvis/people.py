"""
jarvis.people
=============
Simple local "file on someone" system: look up or create a plain-text
notes file for a named person, e.g. "bring up the file on John". Files are
stored OUTSIDE the project folder (in your Windows user profile, under
JarvisData\people) specifically so they survive project reinstalls,
zip re-extracts, or folder wipes -- your notes aren't tied to this
project's files.
"""

import os
import re

from .config import get_logger

log = get_logger("people")

PEOPLE_DIR = os.path.join(os.path.expanduser("~"), "JarvisData", "people")


def _safe_filename(name: str) -> str:
    """Turns a spoken name into a safe filename (lowercase, alphanumeric
    and spaces only, spaces -> underscores)."""
    cleaned = re.sub(r"[^a-z0-9 ]", "", name.lower().strip())
    cleaned = re.sub(r"\s+", "_", cleaned).strip("_")
    return cleaned or "unnamed"


def find_person_file(name: str):
    """Returns the path to `name`'s file if it already exists, else None."""
    path = os.path.join(PEOPLE_DIR, _safe_filename(name) + ".txt")
    return path if os.path.exists(path) else None


def create_person_file(name: str, initial_note: str = "") -> str:
    """Creates a new notes file for `name` and returns its path."""
    os.makedirs(PEOPLE_DIR, exist_ok=True)
    path = os.path.join(PEOPLE_DIR, _safe_filename(name) + ".txt")
    with open(path, "w", encoding="utf-8") as f:
        header = f"Notes on {name}"
        f.write(f"{header}\n{'=' * len(header)}\n\n{initial_note}\n")
    log.info("Created person file for '%s' at %s", name, path)
    return path
