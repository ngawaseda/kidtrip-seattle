# Label scheme (draft for the team to agree in week 1)

Every venue in the family-facing database gets labels of three kinds. Edit this file until all three members agree, then treat it as fixed; the classifier and the annotators both use it.

## 1. Activity themes (a venue can have several)

| Theme | Includes | Example list sources |
|---|---|---|
| educational | science centers, children's museums, libraries, nature centers | Visit Seattle museums, SPL branches |
| cultural | art and history museums, cultural centers, theaters for kids | Visit Seattle museums |
| music | kid concerts, music classes, venues with family shows | ParentMap events / lists |
| sports | climbing walls, ice rinks, swimming pools, sports fields | Seattle Parks features |
| transportation | ferries, monorail, trains, aviation museums | Visit Seattle |
| food | family-friendly restaurants and markets | Visit Seattle, Seattle's Child |
| nature | parks, beaches, trails, gardens | Seattle Parks open data |
| outdoor play | playgrounds, spray parks, wading pools | Seattle Parks Play Area |
| animals | zoo, aquarium, farms | Visit Seattle |

## 2. Age groups (a venue can fit several)

| Label | Ages |
|---|---|
| preschool | under 5 |
| elementary | 5–10 |
| middle | 11–13 |
| high | 14–18 |

## 3. Exposure (exactly one)

| Label | Meaning |
|---|---|
| indoor | fully usable in rain |
| outdoor | weather-dependent |
| mixed | both indoor and outdoor parts (e.g., zoo, Seattle Center) |

## 4. Adult-only (blocklist)

A venue is excluded from the family database if its main category is a bar, pub, nightclub, casino, liquor store, adult entertainment or cannabis shop. Edge cases (a brewery with a kids' area, a restaurant with a bar) are decided by hand and recorded here.

## List-to-label rules

Write one rule per list, e.g.:

- `seattle_parks_play_area` → theme: outdoor play; exposure: outdoor; ages: preschool, elementary
- `spl_branches` → theme: educational; exposure: indoor; ages: all
- Visit Seattle "museums" → theme: educational or cultural (decide per museum); exposure: indoor
