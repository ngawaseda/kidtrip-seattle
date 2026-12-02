"""Cluster the ~513 relevant Google categories into a few broad groups.

Reads  data/processed/explorer/relevant_categories.tsv
Writes data/processed/explorer/category_groups.tsv  (group, category, n_wa, n_seattle)
       data/processed/explorer/category_groups_summary.md

Rules are applied in order; first match wins. Any category left unmapped makes
the script fail so new categories are never silently dropped.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "processed" / "explorer"

RESTAURANT = "Restaurant"
CAFE = "Cafe & sweets"
NATURE = "Nature"
PHYSICAL = "Physical activity"
RECREATION = "Recreation"
SIGHTS = "Sightseeing"
SHOPPING = "Shopping"
TOURS = "Tours & rentals"
SERVICES = "Services"

GROUP_ORDER = [
    RESTAURANT, CAFE, NATURE, PHYSICAL, RECREATION, SIGHTS, SHOPPING, TOURS, SERVICES,
]

# Exact (lower-case) overrides, checked first.
EXACT: dict[str, str] = {
    # parks: generic/city parks are for playing; state/national parks are nature
    "park": PHYSICAL, "city park": PHYSICAL, "memorial park": PHYSICAL,
    "dog park": PHYSICAL, "athletic park": PHYSICAL, "playground": PHYSICAL,
    "indoor playground": PHYSICAL, "recreation center": PHYSICAL,
    "leisure centre": PHYSICAL, "recreation": RECREATION,
    "camp": SERVICES, "summer camp": SERVICES, "baby swimming school": PHYSICAL,
    "soup kitchen": SERVICES,
    "marina": NATURE, "harbor": NATURE, "pier": NATURE, "beach pavillion": NATURE,
    "farmers' market": SHOPPING, "christmas market": SHOPPING,
    "night market": SHOPPING, "plaza": SHOPPING, "cider mill": SHOPPING,
    "observatory": RECREATION, "model car play area": RECREATION,
    "fairground": RECREATION, "fair": RECREATION, "festival": RECREATION,
    "festival hall": RECREATION, "rodeo": RECREATION,
    "stadium": RECREATION, "arena": RECREATION,
    "wildlife park": RECREATION, "animal park": RECREATION,
    "wildlife and safari park": RECREATION, "zoo": RECREATION,
    "aquarium": RECREATION,
    "tourist attraction": SIGHTS,
    "natural feature": NATURE, "natural beauty spot": SIGHTS, "scenic spot": SIGHTS,
    "water park": RECREATION, "swimming lake": NATURE,
    "gondola lift station": TOURS, "ferry service": TOURS, "ferry terminal": TOURS,
    "balloon ride tour agency": TOURS, "parasailing ride service": PHYSICAL,
    "pony ride service": PHYSICAL,
    "outdoor activity organiser": TOURS,
    "rafting": PHYSICAL, "raft trip outfitter": TOURS,
    "fishing": NATURE,
    "cafeteria": RESTAURANT, "restaurant or cafe": RESTAURANT,
}

# (regex on lower-case category, group); first match wins.
RULES: list[tuple[str, str]] = [
    # --- services / community ---
    (r"community center|youth center|library|visitor center", SERVICES),
    # --- tours & rentals ---
    (r"rental service|tour agency|tour operator|household tour|charter|outfitter", TOURS),
    # --- shopping ---
    (r"market|plaza", SHOPPING),
    # --- physical activity (before nature so "beach volleyball court" etc. win) ---
    (r"court|field|golf|swimming|aquatic|pool|tennis|soccer|baseball|softball|football|"
     r"rugby|cricket|volleyball|basketball|badminton|handball|bocce|table tennis|"
     r"sports|gymnastic|climbing|ropes course|skate|roller|ice skating|hockey|bmx|"
     r"archery|batting|athletic|parkour|cycling park|bungee|hang gliding|aerial|"
     r"adventure sports|horse|horseback|ski resort|swimming basin", PHYSICAL),
    # --- nature (land, water, trails, camping, farms) ---
    (r"campground|camping|hiking|trail|lake|river|farm|orchard|pumpkin|pick your own|"
     r"mountain|peak|state park|national|nature|wildlife|bay$|peninsula|waterfall|"
     r"island|ravine|beach|ocean|^sea$|strait|inlet|reservoir|pond|wetland|spring|reef|"
     r"woods|glacier|cliff|cave|volcano|desert|estuary|lagoon|grassland|plateau|rapids|"
     r"archipelago|bird watching|country park|ecological|garden|arboretum|botanical|"
     r"marine|fishing|canoeing area|bbq area|picnic|fountain", NATURE),
    # --- sightseeing / landmarks ---
    (r"historical (landmark|place)$|^landmark|cultural landmark|monument|statue|"
     r"lighthouse|vista|observation deck|fortress|castle|windmill|war memorial|"
     r"ghost town|heritage building|reenactment|promenade|scenic", SIGHTS),
    # --- recreation / entertainment / culture ---
    (r"museum|theater|theatre|movie|cinema|imax|amusement|arcade|bowling|art center|"
     r"cultural center|exhibit|amphitheater|concert hall|circus|planetarium|"
     r"haunted house|escape room|go-kart|laser tag|paintball|theme park|ferris|"
     r"entertainment|drive-in|toy|historical place museum", RECREATION),
]

CAFE_RE = re.compile(
    r"coffee|cafe|café|bakery|ice cream|dessert|donut|candy|chocolate|pastry|"
    r"patisserie|cookie|cupcake|pie shop|bagel|pretzel|popcorn|juice|bubble tea|"
    r"tea house|frozen yogurt|crêperie|churreria|sweets"
)


def classify(tier: str, category: str) -> str | None:
    c = category.lower().strip()
    if c in EXACT:
        return EXACT[c]
    if tier == "food":
        return CAFE if CAFE_RE.search(c) else RESTAURANT
    for pat, grp in RULES:
        if re.search(pat, c):
            return grp
    return None


def main() -> None:
    df = pd.read_csv(OUT / "relevant_categories.tsv", sep="\t")
    df["group"] = [classify(t, c) for t, c in zip(df["tier"], df["category"])]
    missing = df[df["group"].isna()]
    if len(missing):
        print("UNMAPPED categories:")
        print(missing[["tier", "category", "n_wa"]].to_string(index=False))
        sys.exit(1)

    df["group"] = pd.Categorical(df["group"], GROUP_ORDER, ordered=True)
    df = df.sort_values(["group", "n_wa"], ascending=[True, False])
    df[["group", "category", "tier", "n_wa", "n_seattle"]].to_csv(
        OUT / "category_groups.tsv", sep="\t", index=False
    )

    lines = ["# Category groups\n"]
    for g in GROUP_ORDER:
        sub = df[df["group"] == g]
        lines.append(
            f"## {g}  ({len(sub)} categories, {int(sub.n_wa.sum()):,} category-hits WA)\n"
        )
        lines.append(", ".join(sub["category"]) + "\n")
    (OUT / "category_groups_summary.md").write_text("\n".join(lines), encoding="utf-8")

    print(df.groupby("group", observed=True).agg(n_cat=("category", "count"), n_wa=("n_wa", "sum")))
    print(f"wrote {OUT/'category_groups.tsv'}")


if __name__ == "__main__":
    main()
