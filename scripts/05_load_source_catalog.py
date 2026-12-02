"""Upsert the child-friendly POI source catalog into Render `source`, then rewrite source.csv.

One-shot helper for the 2026-10-23 catalog. Existing source_ids used by list_entry
(seattle_parks_play_area, seattle_park_features_pmaid, spl_branches) are kept.
C5 is the same dataset as B6, so it is one row.
"""
from __future__ import annotations

import csv
import os
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = ROOT / "data" / "processed" / "render_export" / "source.csv"

# (source_id, name, url, kind, notes)
# kind must match db/schema.sql: open_data | official | blog | review_corpus
SOURCES: list[tuple[str, str, str, str, str]] = [
    # Existing extra (not in the 3-tier catalog; already has list_entry rows)
    (
        "seattle_park_features_pmaid",
        "Park Features by PMAID",
        "https://catalog.data.gov/dataset/park-features-by-pmaid",
        "open_data",
        "Week 1 load; not in the 2026-10-23 3-tier catalog",
    ),
    # Tier A
    (
        "seattle_parks_play_area",
        "Seattle Parks Play Area",
        "https://catalog.data.gov/dataset/seattle-parks-and-recreation-gis-map-layer-web-services-url-play-area-e568d",
        "open_data",
        "A1 · Dataset (GIS) · SEA · City play areas; metadata Jan 2025 · Read",
    ),
    (
        "seattle_parks_play_equipment",
        "Seattle Parks Play Equipment",
        "https://catalog.data.gov/dataset/play-equipment",
        "open_data",
        "A2 · Dataset (CSV/GeoJSON) · SEA · Play equipment for ages 2–12 with type and intended age range; updated Oct 20, 2026 · Read",
    ),
    (
        "seattle_spray_parks",
        "Seattle Spray Parks",
        "https://catalog.data.gov/dataset/spray-parks",
        "open_data",
        "A3 · Dataset (CSV/GeoJSON) · SEA · Spray parks; updated Oct 19, 2026; no schedules · Read",
    ),
    (
        "seattle_wading_pools",
        "Seattle Wading Pools",
        "https://catalog.data.gov/dataset/wading-pools-63038",
        "open_data",
        "A4 · Dataset (GIS) · SEA · Children's wading pools; summer only · Read",
    ),
    (
        "seattle_wading_pools_sprayparks_page",
        "Wading Pools and Sprayparks (Seattle Parks page)",
        "https://seattle.gov/parks/pools/wading-pools-and-sprayparks",
        "official",
        "A5 · Official page · SEA · Season opening and closures (source for Layer 1 gates) · Found",
    ),
    (
        "spl_branches",
        "Seattle Public Libraries",
        "https://catalog-old.data.gov/dataset/seattle-public-libraries-3951e",
        "open_data",
        "A6 · Dataset (ArcGIS) · SEA · Branch locations; University branch removed until late 2026 · Read",
    ),
    (
        "seattle_parks_community_centers",
        "Seattle Parks: All Community Centers",
        "https://seattle.gov/parks/all-community-centers",
        "official",
        "A7 · Official list · SEA · 26 community centers (tot gyms, camps hosts); Lake City closed (fire) · Read",
    ),
    (
        "seattle_parks_camps",
        "Seattle Parks Camps",
        "https://seattle.gov/parks/find/camps",
        "official",
        "A8 · Official page · SEA · Weekly summer camps, ages 3–18; via ActiveCommunities; no dataset · Read",
    ),
    (
        "visit_seattle_top10_family",
        "Visit Seattle: Top 10 Family-Friendly Activities",
        "https://visitseattle.org/things-to-do/families/seattles-top-10-family-friendly-activities/",
        "official",
        "A9 · Official tourism list · SEA · Museums, zoo, aquarium, beaches, Seattle Center, waterfront · Read",
    ),
    (
        "seattles_child_indoor_playgrounds",
        "Seattle's Child: Indoor playgrounds & activities",
        "https://www.seattleschild.com/the-definitive-guide-to-inside-activities-with-kids-seattle/",
        "blog",
        "A10 · Editorial list · SEA · 36 entries in 8 groups (play spaces, rinks, bowling, bouldering, pools, museums); updated Apr 1, 2026 · Read",
    ),
    (
        "parentmap_best_playgrounds_2025",
        "ParentMap: 10 Best New Seattle-Area Playgrounds of 2025",
        "https://www.parentmap.com/article/best-seattle-playgrounds-new-2025",
        "blog",
        "A11 · Editorial list · PS · 10 playgrounds (Pier 58, Cheryl Chow Park, …); Dec 2025 · Read",
    ),
    (
        "parentmap_rainy_day_parks",
        "ParentMap: Best rainy-day parks & playgrounds",
        "https://www.parentmap.com/article/best-rainy-day-parks-playgrounds",
        "blog",
        "A12 · Editorial list · PS · Covered/rain-friendly playgrounds · Found",
    ),
    (
        "parentmap_toddler_preschool_outings",
        "ParentMap: Best Seattle outings for toddlers & preschoolers",
        "https://www.parentmap.com/article/best-seattle-outings-toddlers-preschoolers/1",
        "blog",
        "A13 · Editorial list · SEA · Preschool-age outings · Found",
    ),
    (
        "parentmap_museums_for_kids",
        "ParentMap: Museums for kids",
        "https://parentmap.com/article/museums-for-kids",
        "blog",
        "A14 · Editorial list · PS · Kid museums · Found",
    ),
    (
        "parentmap_childrens_museum_guide",
        "ParentMap: Children's museum guide",
        "https://www.parentmap.com/article/best-childrens-museum-guide-seattle-eastside-puget-sound/5",
        "blog",
        "A15 · Editorial list (paginated) · PS · Children's museums by area · Found",
    ),
    (
        "parentmap_rainy_day_recess",
        "ParentMap: Rainy day recess — places to play inside",
        "https://parentmap.com/article/rainy-day-recess-places-to-play-inside-seattle-area",
        "blog",
        "A16 · Editorial list · PS · Indoor play · Found",
    ),
    (
        "parentmap_indoor_fun",
        "ParentMap: Picks for indoor fun",
        "https://parentmap.com/article/parentmap-picks-for-indoor-fun",
        "blog",
        "A17 · Editorial list · PS · Indoor play · Found",
    ),
    (
        "parentmap_2026_summer_camps",
        "ParentMap: 2026 Summer Camps + Activities Guide",
        "https://parentmap.com/publications/2026-summer-camps-activities-guide/",
        "blog",
        "A18 · Publication · PS · Camp providers (programs) · Found",
    ),
    (
        "seattles_child_rainy_day_survival",
        "Seattle's Child: Rainy Day Survival Guide",
        "https://www.seattleschild.com/Rainy-Day-Survival-Guide/",
        "blog",
        "A19 · Editorial list · SEA · Rainy-day options · Found",
    ),
    (
        "seattles_child_indoor_play_eastside",
        "Seattle's Child: Indoor play spaces (Eastside)",
        "https://www.seattleschild.com/indoor-play-spaces-eastside-seattle-kids/",
        "blog",
        "A20 · Editorial list · PS · Eastside indoor play (outside Seattle) · Found",
    ),
    (
        "seattle_childrens_museum_faqs",
        "Seattle Children's Museum: Visit FAQs",
        "https://seattlechildrensmuseum.org/visit/faqs/",
        "official",
        "A21 · Venue page · SEA · Ages, hours policy · Found",
    ),
    (
        "visit_seattle_pacific_science_center",
        "Pacific Science Center (Visit Seattle listing)",
        "https://visitseattle.org/?p=380863",
        "official",
        "A22 · Tourism listing · SEA · Science center · Found",
    ),
    (
        "wa_state_parks_junior_ranger",
        "WA State Parks: Be a Junior Ranger",
        "https://parks.wa.gov/get-involved/programs/youth-programs/be-junior-ranger",
        "official",
        "A23 · Official program · WA · Kid programs in state parks · Found",
    ),
    (
        "nps_mount_rainier_maps_kids",
        "Mount Rainier NP: Maps and Adventures for Kids",
        "https://www.nps.gov/mora/learn/kidsyouth/maps-and-adventures-for-kids.htm",
        "official",
        "A24 · Official (NPS) · WA · Kid trails and activities · Found",
    ),
    (
        "nps_mount_rainier_activities_kids",
        "Mount Rainier NP: Activities for Kids",
        "https://www.nps.gov/mora/learn/kidsyouth/activities-for-kids.htm",
        "official",
        "A25 · Official (NPS) · WA · Junior ranger, activities · Found",
    ),
    (
        "nps_north_cascades_kids",
        "North Cascades NP: Kids & Youth",
        "https://www.nps.gov/noca/learn/kidsyouth/index.htm",
        "official",
        "A26 · Official (NPS) · WA · Kid programs · Found",
    ),
    (
        "nps_olympic_kids",
        "Olympic NP: Kids & Youth",
        "https://nps.gov/olym/learn/kidsyouth/index.htm",
        "official",
        "A27 · Official (NPS) · WA · Kid programs, discovery room · Found",
    ),
    (
        "osm_wiki_playground",
        "OSM wiki: Playground",
        "https://wiki.openstreetmap.org/wiki/Playground",
        "official",
        "A28 · Taxonomy · Any · Playground tagging (leisure=playground, playground:*) · Found",
    ),
    # Tier B
    (
        "google_local_wa",
        "Google Local Data (2021), UCSD",
        "https://mcauleylab.ucsd.edu:8443/public_datasets/gdrive/googlelocal/",
        "review_corpus",
        "B1 · Dataset (JSON lines) · WA · 16.5M WA reviews, 121K businesses; reviews to Sept 2021 · Read",
    ),
    (
        "overture_maps_places",
        "Overture Maps Places",
        "https://docs.overturemaps.org/guides/places",
        "open_data",
        "B2 · Dataset (Parquet) · Any · ~81M places, monthly; confidence score; taxonomy replaces categories (Sept 2026) · Read",
    ),
    (
        "foursquare_os_places",
        "Foursquare OS Places",
        "https://docs.foursquare.com/data-products/docs/fsq-places-open-source",
        "open_data",
        "B3 · Dataset · Any · 100M+ POIs, Apache 2.0; closure dates · Read",
    ),
    (
        "geofabrik_osm",
        "Geofabrik OSM extracts",
        "https://geofabrik.de/data",
        "open_data",
        "B4 · Dataset (OSM) · WA · Regional OSM extracts and shapefiles; ODbL · Read",
    ),
    (
        "king_county_food_inspections",
        "King County Food Establishment Inspections",
        "https://catalog.data.gov/dataset/food-establishment-inspection-data",
        "open_data",
        "B5 · Dataset (CSV/JSON) · PS · Inspected food businesses 2021–now; updated Oct 14, 2026 · Read",
    ),
    (
        "seattle_business_license",
        "Seattle Business License (active)",
        "https://catalog.data.gov/dataset/seattle-business-license",
        "open_data",
        "B6/C5 · Dataset (CSV/GeoJSON) · SEA · Active licensed businesses; also used to filter bars/nightlife · Read",
    ),
    (
        "seattle_parks",
        "City of Seattle Parks",
        "https://catalog.data.gov/dataset/parks-89c68",
        "open_data",
        "B7 · Dataset (GIS) · SEA · Park centroids, outlines, polygons; weekly refresh; Dec 2025 · Read",
    ),
    (
        "spr_trails",
        "SPR Trails",
        "https://catalog.data.gov/dataset/spr-trails",
        "open_data",
        "B8 · Dataset (GIS) · SEA · Trails in city parks; inventory incomplete; weekly refresh · Read",
    ),
    (
        "seattle_parks_pools",
        "Seattle Parks Pools A–Z",
        "https://www.seattle.gov/parks/find/pools/pools-a-z",
        "official",
        "B9 · Official list · SEA · 10 pools: 8 indoor, 2 summer-only outdoor; Queen Anne closed · Read",
    ),
    (
        "seattle_parks_swimming_beaches",
        "Seattle Parks Swimming Beaches",
        "https://www.seattle.gov/parks/recreation/swimming-beaches",
        "official",
        "B10 · Official page · SEA · Lifeguarded beaches (season gate) · Found",
    ),
    (
        "king_county_parks_finder",
        "King County Parks Finder",
        "https://catalog.data.gov/dataset/king-county-parks-finder",
        "open_data",
        "B11 · Dataset · PS · County parks · Found",
    ),
    (
        "king_county_gis_open_data",
        "King County GIS Open Data site",
        "https://catalog.data.gov/dataset/king-county-gis-open-data-site",
        "open_data",
        "B12 · Data portal · PS · Trails, parks and other county layers · Found",
    ),
    (
        "wa_dnr_recreation_sites",
        "WA DNR Recreation Sites (map service)",
        "https://gis.dnr.wa.gov/site2/rest/services/Recreation/DNR_Recreation_Sites/MapServer?f=pjson",
        "open_data",
        "B13 · Dataset (ArcGIS REST) · WA · Campgrounds, day-use sites, non-motorized trailheads, water and winter recreation sites · Read",
    ),
    (
        "ridb",
        "Recreation Information Database (RIDB)",
        "https://catalog.data.gov/dataset/recreation-information-database-ridb-58364",
        "open_data",
        "B14 · Dataset (API) · WA · Federal campgrounds and facilities (Recreation.gov); CC-BY; data modified Aug 2022 · Read",
    ),
    (
        "wa_state_parks_winter_recreation",
        "WA State Parks Winter Recreation (Sno-Parks)",
        "https://parks.wa.gov/about/agency/winter-recreation-program",
        "official",
        "B15 · Official page · WA · Sno-Parks for snow play, snowshoeing, XC skiing; no list on page · Read",
    ),
    (
        "wa_gov_parks_directory",
        "WA.gov: Parks directory",
        "https://wa.gov/parks",
        "official",
        "B16 · Official directory · WA · State park listings · Found",
    ),
    (
        "wta_hiking_with_kids",
        "WTA: Hiking with Kids hub",
        "https://www.wta.org/kids",
        "blog",
        "B17 · Editorial / nonprofit · WA · Kid hike lists, trip reports filtered to hikes with kids · Read",
    ),
    (
        "wta_hike_finder_map",
        "WTA: Hike Finder Map",
        "https://www.wta.org/go-outside/map",
        "official",
        "B18 · Search tool · WA · Map search of WA hikes · Found",
    ),
    (
        "wta_family_hikes",
        "WTA: Hikes when your family is in town",
        "https://www.wta.org/go-outside/kids/kids-hikes/hikes-when-your-family-is-in-town",
        "blog",
        "B19 · Editorial list · WA · Family hikes · Found",
    ),
    (
        "parentmap_kid_friendly_hikes",
        "ParentMap: Kid-friendly hikes near Seattle",
        "https://parentmap.com/article/kid-friendly-hikes-seattle",
        "blog",
        "B20 · Editorial list · PS · Short family hikes · Found",
    ),
    (
        "parentmap_winter_hikes",
        "ParentMap: Winter hikes",
        "https://www.parentmap.com/article/winter-hikes-seattle",
        "blog",
        "B21 · Editorial list · PS · Winter-season hikes · Found",
    ),
    (
        "seattles_child_day_hikes",
        "Seattle's Child: Day hikes within 90 minutes",
        "https://www.seattleschild.com/Family-kid-friendly-day-hikes-within-90-minutes-of-Seattle-Bellevue-Washington/",
        "blog",
        "B22 · Editorial list · WA · Day-trip hikes · Found",
    ),
    (
        "parentmap_beaches_for_kids",
        "ParentMap: Best Seattle-area beaches for kids",
        "https://parentmap.com/article/best-seattle-area-beaches-kids",
        "blog",
        "B23 · Editorial list · PS · Family beaches · Found",
    ),
    (
        "parentmap_campgrounds",
        "ParentMap: Best campgrounds to reserve now",
        "https://parentmap.com/article/best-campgrounds-seattle-families-reserve-now",
        "blog",
        "B24 · Editorial list · WA · Family campgrounds (2-day trips) · Found",
    ),
    (
        "parentmap_national_park_adventures",
        "ParentMap: 6 National Park adventures for families",
        "https://www.parentmap.com/things-to-do/national-parks-washington-state-families/",
        "blog",
        "B25 · Editorial list · WA · Rainier, North Cascades, Olympic and 3 historic sites; Aug 2026 · Read",
    ),
    (
        "seattles_child_ski_areas",
        "Seattle's Child: Ski areas families can drive to",
        "https://www.seattleschild.com/bring-on-the-snow-best-ski-areas-you-can-drive-to-from-seattle/",
        "blog",
        "B26 · Editorial list · WA · Summit at Snoqualmie, Stevens Pass, Crystal, Mission Ridge, Mt. Baker, White Pass; Jan 2026 · Read",
    ),
    (
        "parentmap_family_snow_days",
        "ParentMap: Family snow days guide (skiing & snowboarding)",
        "https://parentmap.com/article/family-snow-days-guide-skiing-and-snowboarding",
        "blog",
        "B27 · Editorial list · WA · Family ski lessons and snow days · Found",
    ),
    (
        "parentmap_restaurants_play_areas",
        "ParentMap: Restaurants with play areas",
        "https://www.parentmap.com/article/restaurants-play-areas-kids-families-seattle-bellevue-eastside",
        "blog",
        "B28 · Editorial list · PS · Kid-friendly restaurants · Found",
    ),
    (
        "seattles_child_where_to_eat",
        "Seattle's Child: Where to eat with kids",
        "https://www.seattleschild.com/where-to-eat-seattle-with-kids/",
        "blog",
        "B29 · Editorial list · SEA · Kid-friendly restaurants · Found",
    ),
    (
        "seattles_child_restaurants_play_spaces",
        "Seattle's Child: Restaurants with kid play spaces",
        "https://www.seattleschild.com/Seattle-restaurants-with-sweet-kid-play-spaces-kid-friendly/",
        "blog",
        "B30 · Editorial list · SEA · Restaurants with play spaces · Found",
    ),
    # Tier C (C5 merged into seattle_business_license / B6)
    (
        "wa_lcb_frequently_requested_lists",
        "WA LCB: Frequently Requested Lists",
        "https://lcb.wa.gov/records/frequently-requested-lists",
        "official",
        "C1 · Official lists (XLS/XLSX) · WA · On-premise and off-premise licensees; cannabis stores; tobacco/vapor · Read",
    ),
    (
        "wa_lcb_licensee_list",
        "WA LCB: Licensee List",
        "https://lcb.wa.gov/taxreporting/licensee-list",
        "official",
        "C2 · Official lists · WA · Liquor licensee lists by type · Read",
    ),
    (
        "lcb_liquor_renewal",
        "LCB Liquor Renewal",
        "https://catalog.data.gov/dataset/washington-state-liquor-and-cannabis-board-lcb-liquor-renewal",
        "open_data",
        "C3 · Dataset (CSV/GeoJSON) · WA · Liquor renewal applications; updated Apr 4, 2026 · Read",
    ),
    (
        "lcb_local_authority_letters",
        "LCB Local Authority Letters",
        "https://catalog.data.gov/dataset/washington-state-liquor-and-cannabis-board-lcb-local-authority-letters",
        "open_data",
        "C4 · Dataset (CSV/GeoJSON) · WA · New/changed liquor and cannabis license applications; updated Oct 20, 2026 · Read",
    ),
    (
        "seattle_business_regulations",
        "Seattle business regulations",
        "https://seattle.gov/business-regulations",
        "official",
        "C6 · Official page · SEA · City-regulated business types, incl. adult entertainment · Found",
    ),
    (
        "seattle_adult_entertainment_premise",
        "Seattle Adult Entertainment Premise application",
        "https://seattle.gov/documents/Departments/FAS/RegulatoryServices/Adult%20Entertainers/Adult%20Entertainment%20Premise%202021.pdf",
        "official",
        "C7 · Official form · SEA · Confirms adult-entertainment premises are city-licensed · Found",
    ),
    (
        "mrsc_adult_entertainment",
        "MRSC: Adult Entertainment Regulation",
        "https://mrsc.org/explore-topics/planning/zoning/adult-entertainment",
        "official",
        "C8 · Reference · WA · How WA cities zone/regulate adult venues · Found",
    ),
    (
        "wsgc_gambling_activity_fy23",
        "WSGC Annual Gambling Activity Report FY23",
        "https://wsgc.wa.gov/sites/default/files/2024-01/Annual%20Gambling%20Activity%20Report%20FY23.pdf",
        "official",
        "C9 · Official report · WA · Card rooms and other licensed gambling (counts) · Found",
    ),
    (
        "osm_wiki_amenity_bar",
        "OSM wiki: Tag amenity=bar",
        "https://wiki.openstreetmap.org/wiki/Tag:amenity%3Dbar",
        "official",
        "C10 · Taxonomy · Any · Bar tag · Found",
    ),
    (
        "osm_wiki_amenity_pub",
        "OSM wiki: Tag amenity=pub",
        "https://wiki.openstreetmap.org/Tag:amenity=pub",
        "official",
        "C11 · Taxonomy · Any · Pub tag · Found",
    ),
    (
        "osm_wiki_amenity_nightclub",
        "OSM wiki: Tag amenity=nightclub",
        "https://wiki.openstreetmap.org/wiki/Tag:amenity=nightclub",
        "official",
        "C12 · Taxonomy · Any · Nightclub tag · Found",
    ),
    (
        "osm_wiki_amenity_stripclub",
        "OSM wiki: Tag amenity=stripclub",
        "https://wiki.openstreetmap.org/wiki/Tag:amenity%3Dstripclub",
        "official",
        "C13 · Taxonomy · Any · Strip club tag · Found",
    ),
    (
        "osm_wiki_for_adults_only",
        "OSM wiki: For adults only",
        "https://wiki.openstreetmap.org/wiki/For_adults_only",
        "official",
        "C14 · Taxonomy · Any · Overview of adult-venue tags · Found",
    ),
    (
        "osm_wiki_amenity_hookah_lounge",
        "OSM wiki: Tag amenity=hookah_lounge",
        "https://wiki.openstreetmap.org/wiki/Tag:amenity%3Dhookah_lounge",
        "official",
        "C15 · Taxonomy · Any · Hookah lounge tag · Found",
    ),
    (
        "osm_wiki_shop_e_cigarette",
        "OSM wiki: Tag shop=e-cigarette",
        "https://wiki.openstreetmap.org/Tag:shop=e-cigarette",
        "official",
        "C16 · Taxonomy · Any · Vape shop tag · Found",
    ),
    (
        "osm_wiki_proposal_gambling",
        "OSM wiki: Proposal — Gambling",
        "https://wiki.openstreetmap.org/wiki/Proposal:Gambling",
        "official",
        "C17 · Taxonomy · Any · Gambling venue tagging · Found",
    ),
    (
        "osm_wiki_amenity_tag_descriptions",
        "OSM wiki: Amenity tag descriptions",
        "https://wiki.openstreetmap.org/wiki/Category:Tag_descriptions_for_group_%22amenities%22",
        "official",
        "C18 · Taxonomy · Any · Full amenity tag list (casino, bar, pub, …) · Found",
    ),
    (
        "google_places_place_types",
        "Google Places: Place Types (New)",
        "https://developers.google.com/maps/documentation/places/web-service/place-types?authuser=5",
        "official",
        "C19 · Taxonomy · Any · Google type names (bar, night_club, liquor_store, casino) · Found",
    ),
    (
        "foursquare_place_categories",
        "Foursquare: Place categories",
        "https://docs.foursquare.com/places/docs/categories",
        "official",
        "C20 · Taxonomy · Any · Category tree incl. nightlife · Found",
    ),
    (
        "foursquare_places_categories_faqs",
        "Foursquare: Places Categories FAQs",
        "https://docs.foursquare.com/data-products/docs/places-categories-faqs",
        "official",
        "C21 · Taxonomy · Any · How categories are assigned · Found",
    ),
    (
        "overture_places_schema",
        "Overture: Places schema",
        "https://docs.overturemaps.org/schema/concepts/by-theme/places",
        "official",
        "C22 · Taxonomy · Any · 2,000+ categories (e.g., eat_and_drink > bar) · Read",
    ),
    # Label-seed list scrapes (2026-12 multi-label classifiers)
    (
        "seattleattractions",
        "Seattle Attractions",
        "https://www.seattleattractions.com/",
        "blog",
        "Tourism list crawl → multi-label seeds (exposure/theme/age/seasonality/accessibility)",
    ),
    (
        "vibemap_teens_seattle",
        "Vibemap: 12 things to do in Seattle with teens",
        "https://vibemap.com/features/guides/12-things-to-do-in-seattle-with-teens/",
        "blog",
        "Y1 · Youth age seeds",
    ),
    (
        "foxinabox_teens_seattle",
        "Fox in a Box: Best activities for teens in Seattle",
        "https://foxinaboxseattle.com/best-activities-for-teens-in-seattle/",
        "blog",
        "Y2 · Youth age seeds",
    ),
    (
        "laparent_seattle_kids_teens",
        "LA Parent: Seattle family trip kids & teens",
        "https://www.laparent.com/seattle-family-trip-kids-teens/",
        "blog",
        "Y3 · Youth / mixed_age seeds",
    ),
    (
        "parentmap_tweens_teens",
        "ParentMap: Best outings for tweens & teens",
        "https://www.parentmap.com/things-to-do/best-outings-tweens-teens-seattle/",
        "blog",
        "Y4 · Youth age seeds",
    ),
    (
        "parentmap_instagram_kids",
        "ParentMap: Instagram-worthy spots for kids",
        "https://www.parentmap.com/things-to-do/best-instagram-worthy-spots-seattle-visit-kids/",
        "blog",
        "Y5 · Kid-visit POI / theme seeds",
    ),
    (
        "parentmap_outdoor_pools",
        "ParentMap: Outdoor pools & water parks",
        "https://www.parentmap.com/things-to-do/outdoor-pools-and-water-parks-in-greater-seattle/",
        "blog",
        "S1 · seasonality=summer / exposure=outdoor seeds",
    ),
]


def load_env() -> None:
    p = ROOT / ".env"
    if not p.exists():
        return
    for line in p.read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"'))


def write_csv(rows: list[tuple]) -> None:
    CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
    with CSV_PATH.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["source_id", "name", "url", "kind", "retrieved_at", "notes"])
        for r in rows:
            out = []
            for v in r:
                if v is None:
                    out.append("")
                elif isinstance(v, datetime):
                    out.append(v.isoformat())
                else:
                    out.append(v)
            w.writerow(out)


def main() -> None:
    ids = [s[0] for s in SOURCES]
    assert len(ids) == len(set(ids)), f"duplicate source_id: {[i for i in ids if ids.count(i) > 1]}"
    kinds = {s[3] for s in SOURCES}
    allowed = {"open_data", "official", "blog", "review_corpus"}
    assert kinds <= allowed, kinds - allowed

    load_env()
    import psycopg

    with psycopg.connect(os.environ["DATABASE_URL"]) as conn, conn.cursor() as cur:
        cur.executemany(
            """INSERT INTO source (source_id, name, url, kind, notes)
               VALUES (%s, %s, %s, %s, %s)
               ON CONFLICT (source_id) DO UPDATE SET
                 name = EXCLUDED.name,
                 url = EXCLUDED.url,
                 kind = EXCLUDED.kind,
                 notes = EXCLUDED.notes""",
            SOURCES,
        )
        cur.execute(
            """SELECT source_id, name, url, kind, retrieved_at, notes
               FROM source
               ORDER BY source_id"""
        )
        rows = cur.fetchall()
        n = len(rows)
        cur.execute(
            "SELECT kind, count(*) FROM source GROUP BY kind ORDER BY kind"
        )
        by_kind = cur.fetchall()

    write_csv(rows)
    print(f"source now holds {n} rows")
    for kind, c in by_kind:
        print(f"  {kind}: {c}")
    print(f"wrote {CSV_PATH}")


if __name__ == "__main__":
    main()
