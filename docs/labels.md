# Label scheme (locked for classifiers)

Every venue in the family-facing database gets labels of these kinds. Classifiers, list curators, and annotators all use this vocabulary.

## 1. Activity themes (a venue can have several)

| Theme | Includes | Example list sources |
|---|---|---|
| educational | science centers, children's museums, libraries, nature centers | Visit Seattle museums, SPL branches, seattleattractions |
| cultural | art and history museums, cultural centers, theaters for kids | Visit Seattle museums |
| music | kid concerts, music classes, venues with family shows | ParentMap events / lists |
| sports | climbing walls, ice rinks, swimming pools, sports fields | Seattle Parks features, teen lists |
| transportation | ferries, monorail, trains, aviation museums | Visit Seattle |
| food | family-friendly restaurants and markets | Visit Seattle, Seattle's Child |
| nature | parks, beaches, trails, gardens | Seattle Parks open data |
| outdoor play | playgrounds, spray parks, wading pools | Seattle Parks Play Area / Play Equipment |
| animals | zoo, aquarium, farms | Visit Seattle |

## 2. Age groups (`label_type = age_group`)

Training seeds from Play Equipment **Age Design** and curated teen lists use these labels:

| Label | Ages / meaning | Seed source |
|---|---|---|
| preschoolers | roughly under 5 (`Age Design` `2-5`) | Play Equipment |
| children | roughly 5–12 (`Age Design` `5-12`) | Play Equipment |
| youth | roughly 12–18 / tweens–teens | Teen list pages (Y1–Y5); `Age Design` `12-18` if present |
| mixed_age | POI has **more than one** of {preschoolers, children, youth} | Play Equipment aggregation (`2-12` → both preschoolers+children → mixed_age) |

Mapping from Play Equipment `Age Design`:

| Age Design | Atomic bands |
|---|---|
| `2-5` | preschoolers |
| `5-12` | children |
| `12-18` | youth |
| `2-12` | preschoolers **and** children |

Aggregate bands at the play-area / `gmap_id` level; if ≥2 bands → `mixed_age`.

## 3. Exposure (exactly one; `label_type = exposure`)

| Label | Meaning |
|---|---|
| indoor | fully usable in rain |
| outdoor | weather-dependent |
| mixed | both indoor and outdoor parts (e.g., zoo, Seattle Center) |

## 4. Seasonality (exactly one; `label_type = seasonality`)

| Label | Meaning |
|---|---|
| summer | summer-gated (outdoor pools, spray/wading, beaches, …) |
| winter | winter-gated (ski / snow play when in scope) |
| yearround | usable year-round (museums, libraries, indoor play, …) |
| seasonal_other | ambiguous / unclear seasonal cue — do not force summer/winter/yearround |

The classifiers still emit `seasonal_other`, but the explorer build (`scripts/19_build_explorer_pois.py`) maps it to `yearround`, so the app only shows summer / winter / yearround.

`rainy` is an **exposure** cue, not a seasonality class.

## 5. Accessibility (`label_type = accessibility`)

Boolean-style labels (a venue can have several):

| Label | Meaning |
|---|---|
| wheelchair_friendly | wheelchair entrance and/or related MISC / list evidence |
| stroller_friendly | stroller mentioned in lists/reviews |
| transit_accessible | transit / bus access mentioned (weak until OSM/GTFS join) |
| parking_available | parking mentioned |

Primary structured source: Google Local `MISC.Accessibility`. List text is secondary.

## 6. Adult-only (blocklist; `label_type = adult_only`)

A venue is excluded from the family database if its main category is a bar, pub, nightclub, casino, liquor store, adult entertainment or cannabis shop. Edge cases (a brewery with a kids' area, a restaurant with a bar) are decided by hand. Cleaned 21+ hard negatives feed this label.

## List-to-label rules (examples)

- `seattle_parks_play_area` / Play Equipment → theme: outdoor play; exposure: outdoor; age from Age Design aggregation
- `spl_branches` → theme: educational; exposure: indoor; age: mixed_age; seasonality: yearround
- Teen list pages (Y1–Y5) → age: youth (default)
- ParentMap outdoor pools (S1) → seasonality: summer; exposure: outdoor; theme: sports / outdoor play
- Visit Seattle / seattleattractions museums → theme: educational or cultural; exposure: indoor; seasonality: yearround
