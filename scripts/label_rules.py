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


# ---------------------------------------------------------------------------
# Keyword signals from REVIEW text (script 24 digest).  Reviews are long and noisy
# ("sat inside", "outside seating"), so a label is returned only when there are at least
# MIN_HITS matches and one class clearly dominates; otherwise None (= no evidence).
# ---------------------------------------------------------------------------
MIN_HITS = 2

_R_INDOOR = re.compile(r"\b(indoors?|air[- ]conditioned|heated|rainy days?|rain or shine|inside play)\b")
_R_OUTDOOR = re.compile(r"\b(outdoors?|outside|trails?|hik(?:e|ing)|picnic|beach|views?|fresh air|sunny)\b")

_R_PRE = re.compile(r"\b(toddlers?|babies|baby|infants?|preschool(?:ers?)?|little ones|[1-4][- ]year[- ]olds?)\b")
_R_CHILD = re.compile(r"\b(elementary|school[- ]age|kindergart\w*|[5-9][- ]year[- ]olds?|1[0-2][- ]year[- ]olds?)\b")
_R_YOUTH = re.compile(r"\b(teens?|teenagers?|tweens?|1[3-9][- ]year[- ]olds?|high school|middle school)\b")

_R_SUMMER = re.compile(r"\b(summer|splash|sprinklers?|swim(?:ming)?|lifeguards?|wading|sunscreen|hot days?)\b")
_R_WINTER = re.compile(r"\b(snow|ski(?:ing)?|sled(?:ding)?|snowshoe(?:ing)?|winter)\b")
_R_YEAR = re.compile(r"\b(year[- ]round|all year|rainy days?|indoors?)\b")


REVIEW_PATTERNS = {
    "indoor": _R_INDOOR, "outdoor": _R_OUTDOOR,
    "pre": _R_PRE, "child": _R_CHILD, "youth": _R_YOUTH,
    "summer": _R_SUMMER, "winter": _R_WINTER, "year": _R_YEAR,
}


def count_review_hits(text: str) -> dict[str, int]:
    """Keyword hits of one review (or of any text) per signal."""
    t = (text or "").lower()
    return {k: len(p.findall(t)) for k, p in REVIEW_PATTERNS.items()}


def review_signals_from_hits(h: dict[str, int | float]) -> dict[str, str | None]:
    """Exposure / age_group / seasonality suggested by summed keyword hits (None = no evidence).

    The hits can come from one text or from ALL reviews of a business (script 24 sums them);
    the rule only compares classes with each other, so it does not depend on the number of reviews.
    """
    out: dict[str, str | None] = {"exposure": None, "age_group": None, "seasonality": None}
    i, o = h.get("indoor", 0), h.get("outdoor", 0)
    if i + o >= MIN_HITS:
        if i >= 2 * o:
            out["exposure"] = "indoor"
        elif o >= 2 * i:
            out["exposure"] = "outdoor"
        else:
            out["exposure"] = "mixed"

    bands = {"preschoolers": h.get("pre", 0), "children": h.get("child", 0), "youth": h.get("youth", 0)}
    total = sum(bands.values())
    if total >= MIN_HITS:
        band, n = max(bands.items(), key=lambda kv: kv[1])
        out["age_group"] = band if n / total >= 0.6 else "mixed_age"

    s, w, y = h.get("summer", 0), h.get("winter", 0), h.get("year", 0)
    if s >= MIN_HITS and s >= 2 * w and s > y:
        out["seasonality"] = "summer"
    elif w >= MIN_HITS and w >= 2 * s and w > y:
        out["seasonality"] = "winter"
    elif y >= 1 and s < MIN_HITS and w < MIN_HITS:
        out["seasonality"] = "yearround"
    return out


def review_signals(text: str) -> dict[str, str | None]:
    """Signals from one text (kept for tests / ad-hoc use)."""
    return review_signals_from_hits(count_review_hits(text))
