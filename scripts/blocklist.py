"""Adult / non-family category blocklist aligned with docs/labels.md §4.

A venue is excluded from the family-facing set if its name, list_label, tags, or
category text clearly indicates bars, nightclubs, casinos, liquor, adult
entertainment, or cannabis shops. Edge cases (brewery with kids' area) are
decided by hand later — this hook is a conservative early filter for scrapes.
"""
from __future__ import annotations

import re
from typing import Iterable

# Phrase matchers (case-insensitive). Avoid bare "adult" so "Adult Fitness
# Equipment" park features are not dropped.
BLOCK_PHRASES = (
    "adult entertainment",
    "adult bookstore",
    "strip club",
    "gentlemen's club",
    "gentlemens club",
    "nightclub",
    "night club",
    "casino",
    "liquor store",
    "package store",
    "cannabis",
    "marijuana",
    "dispensary",
    "hookah lounge",
    "smoke shop",
    "cigar bar",
)

BLOCK_WORDS = (
    "bar",
    "bars",
    "pub",
    "pubs",
    "tavern",
    "nightlife",
    "brothel",
    "escort",
)

_PHRASE_RE = re.compile("|".join(re.escape(p) for p in BLOCK_PHRASES), re.IGNORECASE)
_WORD_RE = re.compile(r"\b(" + "|".join(re.escape(w) for w in BLOCK_WORDS) + r")\b", re.IGNORECASE)
_FOOD_BAR_RE = re.compile(r"\b(juice|salad|oyster|raw|espresso|coffee)\s+bar\b", re.IGNORECASE)
# Park amenity rows that contain "Adult" but are not adult entertainment
_PARK_ADULT_FITNESS_RE = re.compile(r"\badult fitness\b", re.IGNORECASE)


def _joined(parts: Iterable[str | None]) -> str:
    return " ".join(str(p).strip() for p in parts if p and str(p).strip())


def is_adult_blocked(*parts: str | None) -> bool:
    """True if text should be excluded from family list_entry seeds."""
    text = _joined(parts)
    if not text:
        return False
    if _PARK_ADULT_FITNESS_RE.search(text):
        return False
    if _PHRASE_RE.search(text):
        return True
    if _WORD_RE.search(text):
        if _FOOD_BAR_RE.search(text):
            return False
        return True
    return False


def filter_rows(
    rows: list[dict],
    name_key: str = "name",
    extra_keys: tuple[str, ...] = (),
) -> tuple[list[dict], list[dict]]:
    """Split rows into (kept, blocked)."""
    kept, blocked = [], []
    for r in rows:
        bits = [r.get(name_key)] + [r.get(k) for k in extra_keys]
        (blocked if is_adult_blocked(*bits) else kept).append(r)
    return kept, blocked
