"""Capture the poster screenshots from the running explorer (uvicorn web.app:app --port 8000).

Needs: pip install playwright (uses the installed Google Chrome, no browser download).
Run from docs/poster:  python shots/capture.py
Screenshots show the LIVE National Weather Service forecast and live Google place details at capture time.
"""
from playwright.sync_api import sync_playwright

URL = "http://127.0.0.1:8000"
SEARCH = "input[placeholder='e.g. aquarium']"
ROUTE = ["Pacific Science Center", "Chihuly Garden and Glass", "Seattle Aquarium", "Kerry Park"]


def rainy(route):
    """Figure 8 only: replace the live forecast by a rainy one (rain chance 70% >= 50%) so that the
    'prefer indoor' card is justified by a rule. The reasons text is the one the backend writes."""
    r = route.fetch()
    w = r.json()
    if w.get("daily"):          # the 7-day card: make today's tile match the simulated forecast
        w["daily"][0].update(high_f=48.0, precip_prob=70, short_forecast="Rain", icon="rain", wind_mph=6.0,
                             heat_index_f=48.0, wind_chill_f=48.0, is_rainy=True, recommend_indoor=True,
                             reasons=["Chance of rain 70% \u2265 50%"])
    w.update(temp_f=48.0, precip_prob=70, short_forecast="Rain", wind_mph=6.0, humidity=90.0,
             heat_index_f=48.0, wind_chill_f=48.0, is_rainy=True, recommend_indoor=True,
             reasons=["Chance of rain 70% \u2265 50%"])
    route.fulfill(response=r, json=w)


def page(ctx, simulate_rain=False):
    pg = ctx.new_page()
    if simulate_rain:
        pg.route("**/api/weather*", rainy)
    pg.goto(URL, wait_until="networkidle")
    pg.wait_for_timeout(3500)
    return pg


def union(pg, idx):
    boxes = [pg.locator(".panel").nth(i).bounding_box() for i in idx]
    x0 = min(b["x"] for b in boxes); y0 = min(b["y"] for b in boxes)
    x1 = max(b["x"] + b["width"] for b in boxes); y1 = max(b["y"] + b["height"] for b in boxes)
    return {"x": x0 - 6, "y": y0 - 6, "width": x1 - x0 + 12, "height": y1 - y0 + 12}


with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", headless=True)
    ctx = b.new_context(viewport={"width": 1360, "height": 760}, device_scale_factor=3,
                        geolocation={"latitude": 47.6205, "longitude": -122.3493}, permissions=["geolocation"])

    # 1. explorer: filters + weather-aware ranking (simulated rainy forecast, see rainy())
    pg = page(ctx, simulate_rain=True)
    pg.locator("button:has-text('Any')").nth(2).click()      # age group
    pg.get_by_text("preschoolers", exact=True).click()
    pg.get_by_text("children", exact=True).click()
    pg.keyboard.press("Escape")
    pg.mouse.click(60, 40)
    pg.evaluate("window.scrollTo(0,0)")
    pg.wait_for_timeout(1500)
    pg.screenshot(path="shots/explorer.png")

    # 2. place card (taller window so the card is not cut)
    pg = page(ctx)
    pg.set_viewport_size({"width": 1360, "height": 1000})
    pg.fill(SEARCH, "Pacific Science Center")
    pg.wait_for_timeout(1000)
    pg.get_by_text("Pacific Science Center", exact=True).first.click()
    pg.wait_for_timeout(6000)
    pg.evaluate("window.scrollTo(0,0)")
    pg.wait_for_timeout(500)
    pg.screenshot(path="shots/place_card.png", clip=union(pg, [2]))

    # 3. route
    pg = page(ctx)
    pg.set_viewport_size({"width": 1360, "height": 1000})
    for n in ROUTE:
        pg.fill(SEARCH, n)
        pg.wait_for_timeout(800)
        row = pg.locator("label, li").filter(has_text=n).filter(has=pg.locator("input[type=checkbox]")).last
        row.locator("input[type=checkbox]").first.check()
    pg.fill(SEARCH, "")
    pg.locator("select").filter(has_text="Walking").first.select_option(label="Transit")
    pg.wait_for_timeout(7000)
    pg.evaluate("window.scrollTo(0,0)")
    pg.wait_for_timeout(500)
    pg.screenshot(path="shots/route.png", clip=union(pg, [2, 3]))
    b.close()
