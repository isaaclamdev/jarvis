"""
jarvis.protocols
=================
Named "protocols" (workspace profiles) -- a single phrase that runs a
sequence of actions, e.g. "gaming mode" opens Steam, Discord, and MSI
Afterburner in one go.

EASY TO CUSTOMIZE: edit the PROTOCOLS dict below. Each protocol name maps
to a list of steps, using the same action/params shape the LLM produces
(see jarvis/llm.py for the full list of actions and their params). Add,
remove, or edit protocols freely -- no other code changes needed. Apps
that aren't found locally will fall back to the web automatically (see
jarvis/actions.py), so it's safe to list apps you don't currently have
installed.
"""

PROTOCOLS = {
    "gaming mode": [
        {"action": "open_website", "params": {"url": "https://store.steampowered.com"}},
        {"action": "open_website", "params": {"url": "https://discord.com/app"}},
        {"action": "open_app", "params": {"app": "msi afterburner"}},  # local-only, no web version
    ],
    "coding mode": [
        {"action": "open_website", "params": {"url": "https://vscode.dev"}},
        {"action": "open_app", "params": {"app": "terminal"}},  # local-only, no web version
        {"action": "open_website", "params": {"url": "https://open.spotify.com"}},
    ],
    "study mode": [
        {"action": "open_website", "params": {"url": "https://www.notion.so"}},
        {"action": "open_website", "params": {"url": "https://www.google.com"}},
        {"action": "open_website", "params": {"url": "https://www.onenote.com"}},
    ],
    "focus mode": [
        {"action": "close_app", "params": {"app": "steam"}},
        {"action": "close_app", "params": {"app": "discord"}},
        {"action": "open_website", "params": {"url": "https://open.spotify.com"}},
    ],
    "movie mode": [
        {"action": "close_app", "params": {"app": "discord"}},
        {"action": "brightness_down", "params": {}},
        {"action": "open_website", "params": {"url": "https://www.youtube.com"}},
    ],
    "goodnight protocol": [
        {"action": "close_app", "params": {"app": "steam"}},
        {"action": "close_app", "params": {"app": "discord"}},
        {"action": "system_command", "params": {"command": "lock"}},
    ],
}

# Movie-accurate aliases -- these are real named protocols from Iron Man 3.
# "House Party Protocol" calls in Tony's whole suit arsenal (mapped here to
# Gaming Mode, your "everything running" protocol); "Clean Slate Protocol"
# wipes/destroys everything (mapped to Goodnight, your "shut it all down"
# protocol). Add more aliases here freely -- key is the alias phrase,
# value is the PROTOCOLS key it triggers.
ALIASES = {
    "house party protocol": "gaming mode",
    "clean slate protocol": "goodnight protocol",
}

# Words that can prefix a protocol name -- "initiate gaming mode",
# "activate coding mode", etc. Kept only for stripping a leading article
# like "the" after these, since substring matching below handles the rest.
TRIGGER_PREFIXES = ["initiate ", "activate ", "start ", "engage ", "run ", "begin "]


def resolve_protocol(text: str):
    """Checks whether any known protocol or alias name appears anywhere in
    the spoken text. Substring matching (rather than requiring an exact
    match) makes this forgiving of filler words ("activate THE house party
    protocol"), STT noise around the edges, and different phrasings --
    trade-off is it assumes protocol names are distinctive enough not to
    appear by accident in unrelated sentences. Returns the matched
    PROTOCOLS key, or None."""
    lowered = text.lower().strip()

    # Check longer names first so a more specific alias/protocol name is
    # preferred over a shorter one that might also be a substring of it.
    all_names = sorted(
        list(ALIASES.keys()) + list(PROTOCOLS.keys()), key=len, reverse=True
    )
    for name in all_names:
        if name in lowered:
            return ALIASES.get(name, name)

    return None
