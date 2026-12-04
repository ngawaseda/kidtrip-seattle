# Kid-friendly restaurants and cafes: Seattle and WA (2026-12-04)

Venue table (96 rows, with source URL per row): https://claude.ai/artifact/X4H2Wxk3nwg2vbzbCTXieo

## Counts
- Region: Seattle 35 (2 not yet open), other Puget Sound 22, Vancouver/Clark County 18, Tacoma 9, Spokane 7, Bellingham/Whatcom 5.
- Evidence: play space or toys 39, kid activity/amenity 17, kids menu or kid food 11, kids-eat deal 5, listed only 24.
- 21 rows are typed brewery / pub.

## Source lists (page content read 2026-12-04)
- https://www.parentmap.com/things-to-do/restaurants-play-areas-kids-families-seattle-bellevue-eastside/ (updated 2026-06-05)
- https://www.parentmap.com/things-to-do/indoor-play-cafe-seattle-tacoma-bellevue/ (updated 2026-10-28)
- https://www.parentmap.com/things-to-do/kids-eat-free-seattle-bellevue-tacoma/ (2026-08; only a subset of its 15 entries taken)
- https://www.seattleschild.com/joe-to-go-or-stay-kid-friendly-coffee-shops-around-seattle/ (2026-08-27)
- https://www.theinfatuation.com/seattle/guides/kid-friendly-restaurants-seattle (2026-11-18)
- https://www.kidfriendlyseattle.com/p/restaurants-built-for-kids (2026-09-22)
- https://www.visitpiercecounty.com/blog/post/kid-friendly-restaurants-tacoma/ (2026-09-15)
- https://www.bellingham.org/best-bets-for-kid-friendly-restaurants-in-bellingham-and-whatcom-county (undated)
- https://www.visitvancouverwa.com/blog/post/kid-friendly-dining/ (2024-10-31)
- https://www.parentmap.com/article/best-things-to-do-spokane-with-kids/7 (updated 2026-06-04)

## Dataset signals for scaling past editorial lists
- OpenStreetMap tags: kids_area, highchair, changing_table (https://wiki.openstreetmap.org/wiki/Key:kids_area). WA coverage not measured.
- Google Local (UCSD) metadata has a MISC attribute field. Whether WA restaurant rows carry "Good for kids" / "High chairs" / "Kids' menu" is NOT verified; parse the WA metadata file to check.

## Caveats
- Editorial labels, not verified visits; opening status and hours not checked per venue.
- The 21+ rule in data-inventory-and-sufficiency.md (hard-exclude breweries) would drop family-oriented taprooms in this table. Suggest letting explicit kid evidence override to "kid-friendly, serves alcohol".
