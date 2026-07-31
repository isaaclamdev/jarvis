"""
jarvis.text_utils
=================
Shared text normalization for phrase matching (quick replies, stop phrases,
etc.). STT often adds punctuation or extra whitespace that would otherwise
prevent an exact key match.
"""

import re


def normalize(text: str) -> str:
    """Lowercase, strip common punctuation, collapse whitespace."""
    text = text.lower().strip()
    text = re.sub(r"[?.!,;:'\"]+", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text
