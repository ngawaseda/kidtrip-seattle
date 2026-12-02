# Data inventory and sufficiency check (2026-12-02)

Files checked: `opendata_libsParksPlayAreas.geojson`, `Play_Equipment`, `Spray_Parks`, `21plus_city_matched`, `21plus_state_only`. All numbers below were computed from the files.

## 1. What each file is and which tier it feeds

| File | Rows | Content | Tier | Notes |
|---|---|---|---|---|
| GeoJSON: `library` | 27 | SPL branches (incl. "Mobile Services", not a visitable branch) | **A** (indoor, educational, all ages) | Coordinates in WA State Plane feet (EPSG:2926) |
| GeoJSON: `play_area` | 158 | Seattle Parks play areas | **A** (outdoor play) | EPSG:2926; 97% sit within 500 m of a park point (median 63 m) |
| GeoJSON: `park` | 412 | Every Seattle Parks property | **Split: A for 194, B for 218** | Already lat/lon (WGS84), despite the file declaring EPSG:2926 |
| Play Equipment | 753 (741 in use) | Equipment with **Age Design** (2-5 / 5-12 / 2-12) and type | **A — age labels** | No park name; x/y in lat/lon. 99% of items fall within 150 m of a GeoJSON play area |
| Spray Parks | 12 (11 open) | Spray features with Open/Closed, park, PMA id | **A** + weather gate | One row (Yesler Terrace) lacks LATITUDE but has x/y |
| 21+ city matched | 5,937 | Seattle business licenses joined to state liquor/tobacco/cannabis lists | **C** (exclusion) | **Matching problem, see §2** |
| 21+ state only | 796 | State licensees not matched to a city license | **C** | Address and name only, no coordinates; 706 are on-premise alcohol |

**Park layer breakdown.** Only 194 of the 412 parks have a play area or spray park within 300 m. The rest include 66 tiny triangles, places and squares; 35 natural areas and greenbelts; 12 viewpoints; 11 boat ramps; 7 golf or athletic sites; and 1 cemetery. These should be tier B, not automatically kid-friendly. The park layer also contains **Woodland Park Zoo, Seattle Aquarium and Volunteer Park Conservatory**, which are tier A indoor or mixed venues.

**Age labels from equipment.** 142 of the 158 play areas get an age label from nearby equipment: 145 equipment-bearing areas suit both preschool and elementary, 35 elementary only, 21 preschool only. Linking by location works; linking by name does not (only 34 exact and 92 fuzzy name matches out of 170).

## 2. The 21+ file: matching is mostly by address, not by business

- The file labels 5,674 rows "A: confirmed (state license + address/name match)", but the `name_sim` column is empty.
- Recomputing name similarity, **only 950 (17%) actually match by name** (token-set ratio of 90 or higher).
- 15% of `addr_key` values have no house number (e.g. "ROOSEVELT WAY NE", "AURORA AVE N"), so a whole street matches. One key, LAKE CITY WAY NE, covers 287 businesses.
- 4,925 rows share an address key with other businesses. The result is that lawyers (178), mental-health offices (185), beauty salons (128) and apartment lessors are flagged 21+ because a bar or restaurant shares their building or street.
- **Alcohol on-premise is not the same as adults-only.** 777 restaurants are in this file. Excluding them all would remove most family restaurants.
- The "C: NAICS only" rows (263) are reliable: drinking places, breweries, wineries, distilleries and tobacco shops.

**Fix before use:**
1. Require a house-number address *and* name similarity of 90 or more.
2. Hard-exclude only drinking places, breweries, wineries, distilleries, tobacco/vape and cannabis.
3. For restaurants with an on-premise alcohol licence, mark "serves alcohol" and let the classifier and reviews decide.

## 3. Sufficiency against the method

| Need (from progress report) | Status | Gap |
|---|---|---|
| Large dataset (course requirement) | **Not yet** | About 8,500 rows in total. Google Local reviews (tier B) are not loaded yet |
| Tier A positives for the classifier | Partial | About 410 venues (194 kid parks + 158 play areas + 27 libraries + 12 spray + 3 attractions), nearly all **outdoor play** |
| Theme coverage | Weak | Only outdoor play and nature, plus libraries. No museums, science centers, indoor play, music, sports venues, transportation or food positives |
| Age-group labels | Weak | Only preschool and elementary (from equipment). **No middle- or high-school positives** |
| Exposure labels | Skewed | Indoor = 27 libraries only; a classifier would learn "indoor = library" |
| Tier B unlabeled pool + review text | **Missing** | Google Local Seattle extract, Overture, King County food inspections |
| Tier C negatives / exclusion | Present but noisy | About 950 reliable name matches + 263 NAICS rows; see §2 |
| Coordinates for routing | OK after reprojection | 185 GeoJSON points need EPSG:2926 → WGS84; the 796 state-only rows have no coordinates |
| Opening hours, visit duration | Missing | Comes from Google Local hours or category defaults |
| Weather gates | Partial | Spray parks have Open/Closed; wading-pool and beach seasons missing |

## 4. Priority next steps
1. **Load Google Local (Seattle)**. It is the large dataset, the review text and the unlabeled pool. Nothing in the classifier can run without it.
2. **Add indoor and older-kid positives**: Visit Seattle family list, ParentMap and Seattle's Child museum and indoor-play lists, community centers (26), pools (10). These give tier A coverage for indoor, cultural and educational venues and for middle and high school ages.
3. **Rebuild the 21+ match** using the rules in §2.
4. **Clean the GeoJSON**:
   - reproject `library` and `play_area` to WGS84;
   - drop "Mobile Services";
   - de-duplicate the 3 repeated names;
   - move the zoo, aquarium and conservatory out of `park`;
   - tag parks without play or spray features as tier B.
5. Add the wading-pools layer and beach seasons for weather gates.
