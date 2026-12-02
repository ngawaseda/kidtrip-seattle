# Scoping child-friendly POIs (Seattle) — method and sources

*Researched 2026-10-23. Complements `claude/seattle-poi-datasets.md`.*

## 1. Method: three-tier filter on place categories

Every candidate place (Google Local, Overture, Foursquare, OSM) is sorted by its category into one of three tiers. Reviews and curated lists then confirm or reject the uncertain ones.

| Tier | Rule | Examples |
|---|---|---|
| **A. Include** | Category is child-oriented by definition; include unless closed | playground, children's museum, zoo, aquarium, science museum, spray park, wading pool, library, nature center |
| **B. Review** | Family use is common but not guaranteed; include only if a curated list names it, or reviews mention kids/families | restaurant, café, park, museum (general), theater, swimming pool, bowling alley, trail, beach, sports field |
| **C. Exclude** | Adult-oriented; never shown | bar, pub, nightclub, brewery/taproom (unless list/review evidence of family space), casino, liquor store, cannabis store, adult entertainment, hookah/vape lounge |

Evidence for tier B, strongest first: (1) on an authoritative kid list (Seattle Parks layers, Visit Seattle family pages, SPL); (2) review text with kid signals ("kids", "toddler", "stroller", "high chair", "kids' menu", "changing table"), measured as a share of reviews, not a single mention; (3) child-related attributes in Google's `MISC` field (e.g., kids' menu, high chairs), *if* the Seattle data has them; check the actual attribute groups in week 1 before relying on this.

## 2. Activity types beyond parks, playgrounds, libraries and restaurants

| Activity type | Theme | Exposure | Typical ages | Google category examples (tier; confirm exact names from the category counts) | OSM tags | Seattle sources |
|---|---|---|---|---|---|---|
| Science centers & museums | educational | indoor | all | Science museum, Children's museum, Planetarium (A); Museum (B) | tourism=museum, amenity=planetarium | Visit Seattle: Pacific Science Center, Museum of Flight, MOHAI, Burke Museum, Seattle Children's Museum, MoPOP |
| Zoo & aquarium | animals | mixed | all | Zoo, Aquarium (A) | tourism=zoo, tourism=aquarium | Woodland Park Zoo, Seattle Aquarium |
| Trails & walks | nature | outdoor | elementary+ (short/flat: all) | Hiking area, Nature preserve (B) | highway=path/footway, route=hiking, leisure=nature_reserve | Seattle Parks **SPR Trails** layer (inventory incomplete; weekly refresh) |
| Beaches & waterfront | nature | outdoor (summer-gated) | all | Beach (B) | natural=beach | Visit Seattle: Alki, Golden Gardens, Lincoln Park; Seattle Parks layers |
| Water play | outdoor play | outdoor (summer only) | preschool–elementary | Water park (A) | leisure=water_park | Seattle Parks **Spray Parks** and **Wading Pools** layers (wading pools operate summer only) |
| Swimming & ice/roller rinks | sports | indoor | elementary+ | Swimming pool, Ice skating rink, Roller skating rink (B) | leisure=swimming_pool, leisure=ice_rink | Seattle Parks pools; Kraken Community Iceplex (Visit Seattle) |
| Indoor active play | sports / outdoor play | indoor | preschool–middle | Indoor playground, Trampoline park, Climbing gym, Miniature golf course, Bowling alley (A/B) | leisure=trampoline_park, sport=climbing, leisure=miniature_golf | Google Local / Overture categories |
| Gardens & nature centers | nature / educational | outdoor | all | Botanical garden, Nature center (A/B) | leisure=garden, tourism=attraction | Washington Park Arboretum, Seward Park Audubon Center (Visit Seattle) |
| Transportation | transportation | mixed | all | Ferry terminal, Tourist attraction (B) | amenity=ferry_terminal | Monorail, Great Wheel, Ballard Locks, ferries (Visit Seattle) |
| Performing arts for kids | music / cultural | indoor | elementary+ | Children's theater (A); Performing arts theater (B) | amenity=theatre | Seattle Children's Theatre (Visit Seattle); special-events permits (stale) |
| Camps | educational / nature | outdoor | 3–18 | Summer camp (B) | tourism=camp_site (overnight only) | Seattle Parks summer camps (ages 3–18, weekly) — **programs, not places**: published via ActiveCommunities registration and brochures, no open dataset |

## 3. Scope decisions to make

- **Resorts, skiing, trekking:** all outside Seattle city limits. Under the Seattle-only scope, drop them, or keep a small hand-picked "day trips" list (e.g., Snoqualmie Pass) only for the 2-day option.
- **Camps:** treat as seasonal programs attached to host venues (Camp Long, Discovery Park, Magnuson Park, community centers) rather than as POIs, or leave out. There is no open camps dataset.
- **Seasonal gates:** spray parks, wading pools, beaches and outdoor pools need Layer 1 season rules; the datasets don't carry schedules.

## 4. Next step

Count Seattle businesses per Google category in `seattle_business.parquet`, then fill in a category→tier table (A/B/C + theme + exposure + default ages). The counts show which categories matter enough to label carefully, and confirm the exact category names.

## Sources
- SPR Trails: https://catalog.data.gov/dataset/spr-trails
- Spray Parks: https://catalog.data.gov/dataset/spray-parks
- Wading Pools: https://catalog.data.gov/dataset/wading-pools-63038
- Seattle Parks camps: https://seattle.gov/parks/find/camps
- Overture places schema: https://docs.overturemaps.org/schema/concepts/by-theme/places
- OSM playground tags: https://wiki.openstreetmap.org/wiki/Playground ; leisure features: https://wiki.openstreetmap.org/wiki/Template:Map_Features:leisure
- Visit Seattle family activities: https://visitseattle.org/things-to-do/families/seattles-top-10-family-friendly-activities/
