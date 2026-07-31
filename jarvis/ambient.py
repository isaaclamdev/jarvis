"""
jarvis.ambient
==============
AmbientPlayer: plays a background audio track using pygame's mixer, on its
own thread so it never blocks the wake-word listening loop.

Supports a "boot" phase: the track starts at a louder volume for the first
`boot_duration` seconds (matching a startup/intro section), then quietly
fades down to a lower `ambient_volume` for the rest of the session --
same file the whole time, just a volume change, so it blends naturally
from "startup sequence" into "background loop".
"""

import threading

try:
    import pygame
except ImportError as e:
    raise ImportError(
        f"Missing dependency for ambient module ({e}). "
        "Run: pip install -r requirements.txt"
    )

from .config import get_logger

log = get_logger("ambient")


class AmbientPlayer:
    """Loops a background track: louder for the first `boot_duration`
    seconds, then quiet for the rest of the session."""

    def __init__(self, ambient_volume: float = 0.25, boot_volume: float = 0.6,
                 boot_duration: int = 40):
        """
        ambient_volume: 0.0-1.0 background level after the boot phase.
        boot_volume: 0.0-1.0 louder level during the initial boot_duration
                     seconds (e.g. while a boot sequence is printing/speaking).
        boot_duration: seconds to stay at boot_volume before fading down.
        """
        self.ambient_volume = max(0.0, min(1.0, ambient_volume))
        self.boot_volume = max(0.0, min(1.0, boot_volume))
        self.boot_duration = boot_duration
        self._initialized = False
        self._fade_timer = None

    def play_loop(self, path: str):
        """Starts looping `path` indefinitely in the background, starting
        at boot_volume and fading to ambient_volume after boot_duration
        seconds. Safe to call even if pygame's mixer isn't available --
        logs and no-ops."""
        try:
            pygame.mixer.init()
            self._initialized = True
            pygame.mixer.music.load(path)
            pygame.mixer.music.set_volume(self.boot_volume)
            pygame.mixer.music.play(loops=-1)  # -1 = loop forever
            log.info(
                "Ambient track started from %s (boot_volume=%.2f for %ds, "
                "then ambient_volume=%.2f).",
                path, self.boot_volume, self.boot_duration, self.ambient_volume,
            )
            self._fade_timer = threading.Timer(self.boot_duration, self._fade_to_ambient)
            self._fade_timer.daemon = True
            self._fade_timer.start()
        except Exception:
            log.exception("Could not start ambient background track.")

    def _fade_to_ambient(self):
        try:
            pygame.mixer.music.set_volume(self.ambient_volume)
            log.info("Ambient track volume lowered to background level.")
        except Exception:
            log.exception("Could not lower ambient volume.")

    def stop(self):
        if self._fade_timer:
            self._fade_timer.cancel()
        if self._initialized:
            try:
                pygame.mixer.music.stop()
                pygame.mixer.quit()
            except Exception:
                log.exception("Error stopping ambient track.")
