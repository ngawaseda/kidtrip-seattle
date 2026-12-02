# Open / public POI datasets for Seattle (checked 2026-10-20)

| Dataset | What it gives | Size / freshness | License | Role in KidTrip |
|---|---|---|---|---|
| Google Local Data 2021 (UCSD) | Businesses + 16.5M WA reviews with text, ratings, hours, categories, lat/lon | Reviews to Sept 2021 | Research dataset (cite Li 2022, Yan 2023) | Large dataset; review text for the classifier |
| Overture Maps Places | ~81M places worldwide; name, address, website, brand, confidence score, taxonomy | Monthly releases | CDLA Permissive 2.0 / Apache 2.0 | Current POI universe; "still open" check. `categories` removed Sept 2026, use `taxonomy` / `basic_category` |
| Foursquare OS Places | 100M+ POIs, ~1,000 categories, closure dates | Released Nov 2024, refreshed | Apache 2.0 | Cross-check categories and closures (no hours, no reviews) |
| OpenStreetMap (Geofabrik Washington extract) | Tags such as playground, museum, restaurant, opening_hours, wheelchair | Updated frequently | ODbL (share-alike if the database is redistributed) | Playgrounds, toilets, accessibility tags; routing network |
| King County Food Establishment Inspection Data | Every inspected food business in King County, 2021–present | Last updated Oct 14, 2026 | Public (King County open data) | Restaurants/cafés that are currently operating; food-safety signal |
| Seattle Business License (active) | Active businesses licensed in Seattle | Last updated Oct 12, 2026 | Public (City of Seattle) | Current business universe; fields still to check |
| Seattle Parks GIS layers (Play Area, Park Features, Public Artwork in Park) | Parks amenities | Metadata Jan 2025 / Jul 2026 | Public | Kid-friendly labels |
| Seattle Public Libraries | Branch locations | Current | Public | Indoor educational venues |
| King County Parks Finder | County parks | — | Public | Optional (mostly outside Seattle) |
| Seattle Special Events Permits | Permitted events since 2019 | Last updated Jan 29, 2025 (stale) | Public | Optional events layer; check freshness |

Not usable: Yelp Open Dataset (no Seattle coverage); SafeGraph/Advan (commercial).
