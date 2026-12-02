"""Shared keyword rules for exposure, theme, age, seasonality, accessibility."""
from __future__ import annotations

import re

THEME_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("educational", ("museum", "science", "library", "planetarium", "learning", "exhibit")),
    ("cultural", ("art museum", "history museum", "theater", "theatre", "cultural")),
    ("music", ("concert", "music", "symphony", "opera")),
    ("sports", ("pool", "climbing", "ice rink", "skating", "bowling", "sports", "gym")),
    ("transportation", ("ferry", "monorail", "train", "aviation", "flight museum")),
    ("food", ("market", "restaurant", "cafe", "food")),
    ("nature", ("park", "beach", "trail", "garden", "arboretum", "hike", "forest")),
    ("outdoor play", ("playground", "spray", "wading", "splash", "play area")),
    ("animals", ("zoo", "aquarium", "farm", "wildlife")),
]

INDOOR_KW = ("indoor", "rainy day", "museum", "library", "arcade", "bowling", "cinema", "theater", "theatre")
OUTDOOR_KW = ("outdoor", "park", "beach", "hike", "trail", "garden", "picnic", "waterfront")
MIXED_KW = ("zoo", "aquarium", "seattle center", "conservatory")

SUMMER_KW = ("summer", "outdoor pool", "spray park", "wading", "beach", "water park", "lifeguard")
WINTER_KW = ("winter", "ski", "snow", "sno-park", "sled", "snowshoe")
YEARROUND_KW = ("year-round", "year round", "all year", "indoor")
AMBIGUOUS_SEASON_KW = ("seasonal", "weather permitting", "depending on the weather", "open seasonally")


def themes_from_text(text: str) -> list[str]:
    t = (text or "").lower()
    out = []
    for theme, kws in THEME_RULES:
        if any(k in t for k in kws):
            out.append(theme)
    return out


def exposure_from_text(text: str) -> str | None:
    t = (text or "").lower()
    if any(k in t for k in MIXED_KW):
        return "mixed"
    indoor = any(k in t for k in INDOOR_KW)
    outdoor = any(k in t for k in OUTDOOR_KW)
    if indoor and outdoor:
        return "mixed"
    if indoor:
        return "indoor"
    if outdoor:
        return "outdoor"
    return None


def age_bands_from_text(text: str) -> set[str]:
    t = (text or "").lower()
    bands: set[str] = set()
    if re.search(r"\b(toddler|preschool|under\s*5|ages?\s*2[-–]5)\b", t):
        bands.add("preschoolers")
    if re.search(r"\b(elementary|ages?\s*5[-–]12|school[- ]age)\b", t):
        bands.add("children")
    if re.search(r"\b(teen|teens|tween|tweens|youth|high school|middle school|ages?\s*12[-–]18)\b", t):
        bands.add("youth")
    if re.search(r"\b(all ages|family[- ]friendly|families|kids)\b", t) and not bands:
        bands.update({"preschoolers", "children"})  # will collapse to mixed_age
    return bands


def age_label_from_bands(bands: set[str]) -> str | None:
    if not bands:
        return None
    if len(bands) >= 2:
        return "mixed_age"
    return next(iter(bands))


def seasonality_from_text(text: str) -> str:
    t = (text or "").lower()
    summer = any(k in t for k in SUMMER_KW)
    winter = any(k in t for k in WINTER_KW)
    yearround = any(k in t for k in YEARROUND_KW)
    ambiguous = any(k in t for k in AMBIGUOUS_SEASON_KW)
    if summer and winter:
        return "seasonal_other"
    if summer and not winter:
        return "summer"
    if winter and not summer:
        return "winter"
    if yearround and not summer and not winter:
        return "yearround"
    if ambiguous:
        return "seasonal_other"
    if any(k in t for k in ("museum", "library", "indoor playground", "science center")):
        return "yearround"
    return "seasonal_other"


def accessibility_flags(text: str) -> list[str]:
    t = (text or "").lower()
    flags = []
    if "wheelchair" in t or "ada" in t or re.search(r"\baccessible\b", t):
        flags.append("wheelchair_friendly")
    if "stroller" in t:
        flags.append("stroller_friendly")
    if "transit" in t or "bus" in t or "light rail" in t or "monorail" in t:
        flags.append("transit_accessible")
    if "parking" in t:
        flags.append("parking_available")
    return flags
