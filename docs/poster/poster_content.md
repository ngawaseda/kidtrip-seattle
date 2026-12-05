# KidTrip Seattle: poster content (Team 162)

The built poster is `team162poster.tex` (portrait, 30 x 40 in, 3 columns, flat borderless section bars, theme colour = OMS Analytics logo gold; `pdflatex` twice). Everything below is the wording and speaker script behind it. Numbers match `docs/report/team162report.tex`.
Assumes a **3-minute** talk (the rubric example); the script in section 3 is about 400 words, which is 3 min at
a calm pace. Cut the "if time" lines if you are running over: content you have not said by the end is not graded.

---

## 1. Rubric -> where it is on the poster

| Rubric item | Pts | Poster block | Say it in |
|---|---|---|---|
| What is the problem (no jargon)? | 5 | A. Problem | 0:00-0:20 |
| Why important / why care? | 5 | A. Why it matters | 0:20-0:35 |
| Approaches: what are they? | 5 | B. Approach (3 steps) | 0:35-1:00 |
| How do they work? | 5 | B. pipeline figure + weather rules | 1:00-1:20 |
| Why effective (intuition)? | 5 | B. "Why it works" | 1:20-1:30 |
| What is new? | 5 | B. "What is new" | 1:30-1:40 |
| Data: how obtained? | 5 | C. Data | 1:40-1:55 |
| Data: characteristics | 5 | C. Data table | 1:55-2:05 |
| How evaluated? | 5 | D. Evaluation | 2:05-2:15 |
| Results | 10 | D. Results figures | 2:15-2:40 |
| Comparison to other methods | 10 | D. Comparison table | 2:40-2:55 |
| Design (layout, text, graphics, legibility, grammar) | 25 | whole poster, see section 4 | n/a |
| On time / clear pace | 10 | practise with a timer | n/a |

---

## 2. Poster text (copy as is)

### Header
**KidTrip Seattle: Where can we take the kids today, given the weather?**
Thi Linh Nga Nguyen, Caroline Louisa Bell, Jacob Riedl, Team 162
Code and demo: github.com/ngawaseda/kidtrip-seattle (no QR codes on the poster, per instructions)

### A. The problem (no jargon)
Parents ask: **"Where can we go today that suits our kids and the weather?"**
Today they juggle a map app, kid-activity lists and a weather app.
- Map apps rank places for adults. "Good for kids" is a yes/no: it cannot tell a toddler place from a teen place, or an indoor museum from an open playground.
- Kid lists are trustworthy but short and out of date.

**Why it matters:** a rainy, very hot or very cold day can ruin a trip, and heat and cold are real health risks for children (pediatric guidance: stay indoors at heat index >= 90 F or wind chill <= 20 F). A good answer saves families time and keeps them comfortable and safe.

**Goal:** a trustworthy list of kid-suitable places that **changes with today's weather**, excludes venues our adult-only rules flag (residual leakage ~2%), and plans the route.

### B. Our approach
**Step 1. Keep only places families visit.** Reviewed 3,295 Google categories, kept 513 (parks, museums, pools, restaurants...). Removed adult-only venues (bars, breweries, cannabis, 21+ lists): about 2,700 places (but kept 24 places that a curated list marks kid-friendly even though Google files them under a bar category), and merged 75 duplicate listings (reviews pooled).

**Step 2. Label every place** with a cascade (first available source wins):
1. curated kid lists (gold seeds) ->
2. category rule (library = indoor, playground = outdoor) ->
3. text model on name + categories (+ the text of **all** reviews of the place, 4.1 million, used when it helps) ->
4. keyword rules.
Labels: indoor / outdoor / mixed, age group, season, wheelchair access.

**Step 3. Explore with live weather.** The app reads today's forecast and applies explicit rules: rain >= 50%, heat index >= 90 F or wind chill <= 20 F means **indoor places move to the top**, with the reason shown.
The explorer has sort and filters, a map where one tap opens a place card (photos, reviews, hours), and a route in 4 travel modes from your location.

**Why it works.** Lists are too small, categories cover everyone: lists teach the rules, rules label the rest. Filtering first makes every filter useful. Simple weather rules can be explained and checked.

**What is new.** (1) A catalogue of **32,106 family places with age, indoor/outdoor and season labels** built only from public data. (2) **Pediatric weather rules** drive the ranking and explain themselves. (3) Place, weather and route in **one** interface; each place card shows live Google details, with an offline fallback.

*Figure: pipeline diagram (Sources -> relevance filter -> adult filter -> label cascade -> catalogue -> explorer). Redraw Fig. 1 of the report, large.*
*Figure: screenshot of the explorer with a place card open (capture in a full-size window).*

### C. Data
| | |
|---|---|
| **Google Local (Washington)** | downloaded (UCSD Google Local 2021): **121,304 places**, 27 MB metadata (gz) and **16.5 M reviews**, 1.3 GB (gz) |
| **Time span** | static snapshot; reviews 2010-2021 |
| **After our filters** | 34,986 relevant places -> **32,106 family places** (4,648 in Seattle) |
| **Gold labels** | about 250 places from curated lists, **collected** from 6 sites (seattleattractions, ParentMap, Visit Seattle...) plus Seattle Parks play-equipment ages |
| **Adult negatives** | 874 venues from city/state 21+ licence **downloads** |
| **Weather** | National Weather Service hourly forecast, live API (free) |
| **Delivered** | catalogue 35 MB; labels, code and demo in GitHub |

### D. Experiments and results
**How we evaluated.**
- Labels: 5-fold cross-validation on about 250 curated places; **macro-F1** (fair when classes are uneven).
- Landmarks: 16 well-known Seattle venues checked by eye.
- Weather: rules tested on 7 scenarios and checked against 10 official NWS chart points.
- App speed: response time on a laptop.

**Results**
- **Indoor/outdoor: macro-F1 .86** with our cascade (text model alone .56; keywords .67; majority guess .32).
- **Season: .52**, age group: **.39** (best single model .41). Age is hard: few preschool examples (13) and text says little about age.
- **Landmarks: 15 of 16** in the catalogue, with sensible labels (e.g. Pacific Science Center: indoor; Gas Works Park: outdoor).
- **Weather: heat index within 0.9 F, wind chill within 0.4 F** of the NWS charts; all 7 scenarios gave the intended decision. In bad weather the top 10 are **100% indoor** (40% when ranking by rating only).
- Fast: **77 ms** for Seattle, 569 ms for all of Washington.
- Adult filter: a first version removed the Space Needle by mistake; fixing it restored **1,392 family places**.
- Review text (all 4.1M reviews): helps only season (.47 -> .54), so only that model uses it.

**Comparison with other methods** (macro-F1, 5-fold CV)

| Method | Indoor/outdoor | Age | Season |
|---|---|---|---|
| Always the most common label | .32 | .19 | .22 |
| Keyword rules | .67 | .19 | .22 |
| Category table | .55 | .09 | .19 |
| Text model (TF-IDF + logistic regression) | .56 | **.41** | .47 |
| **Our cascade** | **.86** | .39 | **.52** |

*Compared with a map app or a kid list:* map apps give a yes/no "good for kids" with no age, season or weather; kid lists cover only hundreds of places. Ours covers 32 K places and reacts to the weather (qualitative; we did not run a user study).

*Figures: `figs/fig_f1_label_sources.svg` (results) and `figs/fig_weather_ranking.svg` (weather effect).*

### E. Takeaways and limits (keep short)
- Filtering to family-relevant places mattered more than the choice of model.
- Rules plus a small text model beat either alone for indoor/outdoor and season.
- Limits: age labels are weak; gold labels are few and mostly Seattle parks, with only 60 restaurants (held-out recall on them is 40-45%, so our scores are optimistic elsewhere); reviews end in 2021; about 9% of listed places are marked closed (the card shows a badge).
- Next: more age labels, human check, closed-place filter, best-day view from the 7-day forecast.

---

## 3. Speaker script (3 minutes, about 400 words)

**0:00 Problem.** "Parents ask a simple question: where can we take the kids today, given the weather? Right now that means a map app, some kid lists and a weather app. Map apps rank places for adults, and 'good for kids' is just yes or no. Kid lists are short."
**0:20 Why it matters.** "Weather matters for kids. Heat index above 90 or wind chill below 20 is a health risk, and a rainy day can ruin a trip. We want one answer that fits the kids and the weather."
**0:35 Approach (point at the pipeline).** "We do three things. First, we keep only places families visit: from 3,295 Google categories we kept 513, and removed bars and other adult venues. Second, we label every place indoor or outdoor, age group and season. Curated kid lists teach simple category rules, and a small text model handles the rest. Third, the app reads today's forecast and moves indoor places to the top when it is wet, hot or very cold, and it tells you why."
**1:20 Why it works / new (point at 'What is new').** "Lists are too small, but categories cover every place, so the lists teach the rules and the rules label the rest. What is new: a catalogue of 32 thousand family places with age, indoor or outdoor and season labels built only from public data; weather rules based on pediatric guidance; and place, weather and route in one screen. Tap a place and you get photos, reviews and hours."
**1:40 Data (point at the table).** "Our data is the public Google Local dataset: 121 thousand Washington places and 16.5 million reviews, downloaded. About 250 gold labels come from kid lists we scraped plus Seattle Parks data, and 60 kid-friendly restaurants from a teammate-curated list. Weather comes live from the National Weather Service."
**2:05 Evaluation and results (point at the bar chart).** "We tested labels with cross-validation on the gold places, and checked the weather formulas against official charts. For indoor or outdoor, our combined method scores 0.86, against 0.56 for the text model alone. Age is hard, 0.39, because we have few preschool examples. In bad weather the top ten are 100 percent indoor, against 40 percent by rating only."
**2:40 Comparison.** "Compared with always guessing the common label, keywords, or the text model alone, the combination is best for indoor or outdoor and for season. Map apps and kid lists cannot adapt to the weather at all."
**2:55 Close.** "Our limits: age labels are weak and our test set is small. Thank you; the demo is running if you want to try it."

*If you are over time:* drop the comparison paragraph (read the table instead) and the Space Needle story; keep problem, approach, data, F1 chart and weather result.
*Practice:* run it twice with a timer; aim for 2:45.

---

## 4. Design checklist (25 points)

- **Layout:** portrait, 30 x 40 in, 3 columns. Column 1: Introduction, Overview, Data, EDA. Column 2 (core): ML task and seeds, features and the 7 models, how they are judged, Results 1 (metrics table). Column 3: Results 2 (easy vs hard test, chosen model), from classifier to explorer (labels, weather, screenshots), conclusions. Header bar in the logo gold with the OMS Analytics logo at upper left; section titles are flat gold bars, boxes have no borders.
- **Text:** at most about 15 words per bullet; no paragraphs; the text above is already the shortened version, trim further if the poster looks full. Aim for under 400 words of body text.
- **Legibility (30 x 40 in poster):** title 88 pt, section headings 25 pt bold white on gold, body and chart labels 20 pt (nothing below 18 pt), introduction 25 pt. Dark text on white; theme gold (#9B8B51, mean colour of the logo tile) plus navy and grey for charts.
- **Graphics (4):** pipeline diagram, explorer screenshot with open place card, F1 bar chart, weather effect chart. Everything else is text or the two small tables.
- **Grammar:** spell out "heat index" and "macro-F1 (higher is better)" once; use the same names everywhere (indoor / outdoor / mixed; age group; season).
- **No jargon on the left side:** save "TF-IDF" and "macro-F1" for the results block, with a plain-language label ("text model", "score").

## 5. Likely questions and short answers

- *How do you know the labels are right?* About 250 curated places with cross-validation, 16 landmark checks. Honest limit: few gold labels, mostly Seattle parks.
- *Why is age so low?* Only 13 preschool and 23 children examples, and venue text rarely mentions age.
- *Why not a bigger model?* Too few gold labels to train one reliably; simple rules are also explainable.
- *Where do the weather thresholds come from?* Pediatric guidance cited by parenting sources; we checked our formulas against NWS charts.
- *What about closed places?* About 9% of listed places are marked closed in the dataset; the card shows a badge. A filter is next.
- *Are Google reviews stored?* No: live Google content is fetched on demand and not stored; the offline fallback uses the dataset only.
