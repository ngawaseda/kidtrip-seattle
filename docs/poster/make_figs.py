"""Poster figures as plain SVG (no plotting library needed). Run: python docs/poster/make_figs.py

Numbers come from docs/report/team162report.tex (Sec. 5) and data/processed/ml/label_eval.json.
Large fonts on purpose: the SVGs are meant to be placed on a poster and read from ~1.5 m.
"""
from pathlib import Path

OUT = Path(__file__).parent / "figs"
OUT.mkdir(exist_ok=True)
FONT = "font-family='Helvetica, Arial, sans-serif'"

# ---- Fig A: macro-F1 per label source ---------------------------------------------------------
tasks = ["Indoor / outdoor", "Age group", "Season"]
series = [
    ("Keyword rules", "#b9c2c9", [0.67, 0.19, 0.22]),
    ("Category default", "#7e8b95", [0.55, 0.09, 0.19]),
    ("Text model (TF-IDF)", "#7fb7d6", [0.56, 0.41, 0.47]),
    ("Our cascade", "#1b6ca8", [0.86, 0.39, 0.52]),
]
W, H = 1200, 700
x0, y0, ph = 110, 90, 470  # plot origin (bottom-left y = y0+ph)
gw = (W - x0 - 40) / len(tasks)
bw = 62
s = [f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {W} {H}' width='{W}' height='{H}'>",
     f"<rect width='{W}' height='{H}' fill='white'/>",
     f"<text x='{W/2}' y='44' text-anchor='middle' {FONT} font-size='34' font-weight='700'>How well does each method label places?</text>"]
for v in (0, 0.25, 0.5, 0.75, 1.0):
    y = y0 + ph - v * ph
    s.append(f"<line x1='{x0}' y1='{y}' x2='{W-40}' y2='{y}' stroke='#d7dde1' stroke-width='2'/>")
    s.append(f"<text x='{x0-14}' y='{y+9}' text-anchor='end' {FONT} font-size='26'>{v:.2f}</text>")
s.append(f"<text transform='translate(34 {y0+ph/2}) rotate(-90)' text-anchor='middle' {FONT} font-size='26'>macro-F1 (5-fold CV, higher is better)</text>")
for gi, t in enumerate(tasks):
    gx = x0 + gi * gw + (gw - bw * len(series)) / 2
    for si, (_, col, vals) in enumerate(series):
        v = vals[gi]
        x = gx + si * bw
        s.append(f"<rect x='{x}' y='{y0+ph-v*ph}' width='{bw-6}' height='{v*ph}' fill='{col}'/>")
        s.append(f"<text x='{x+(bw-6)/2}' y='{y0+ph-v*ph-8}' text-anchor='middle' {FONT} font-size='24' font-weight='{'700' if si==3 else '400'}'>{v:.2f}</text>")
    s.append(f"<text x='{gx+bw*len(series)/2-3}' y='{y0+ph+40}' text-anchor='middle' {FONT} font-size='30' font-weight='600'>{t}</text>")
lx = x0
for name, col, _ in series:
    s.append(f"<rect x='{lx}' y='{H-62}' width='26' height='26' fill='{col}'/>")
    s.append(f"<text x='{lx+36}' y='{H-41}' {FONT} font-size='24'>{name}</text>")
    lx += 36 + len(name) * 12 + 28
s.append("</svg>")
(OUT / "fig_f1_label_sources.svg").write_text("\n".join(s))

# ---- Fig B: weather changes the ranking -------------------------------------------------------
W, H = 900, 560
s = [f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {W} {H}' width='{W}' height='{H}'>",
     f"<rect width='{W}' height='{H}' fill='white'/>",
     f"<text x='{W/2}' y='44' text-anchor='middle' {FONT} font-size='34' font-weight='700'>Weather rules move indoor places up</text>",
     f"<text x='{W/2}' y='84' text-anchor='middle' {FONT} font-size='26' fill='#444'>Share of indoor places in the top 10 (Seattle)</text>"]
bars = [("Rating only", 0.40, "#7e8b95"), ("Rain / heat / cold", 1.00, "#1b6ca8")]
bx, by, bh, bwid = 90, 130, 330, 220
for i, (name, v, col) in enumerate(bars):
    x = bx + 90 + i * (bwid + 90)
    s.append(f"<rect x='{x}' y='{by+bh-v*bh}' width='{bwid}' height='{v*bh}' fill='{col}'/>")
    s.append(f"<text x='{x+bwid/2}' y='{by+bh-v*bh-12}' text-anchor='middle' {FONT} font-size='38' font-weight='700'>{int(v*100)}%</text>")
    s.append(f"<text x='{x+bwid/2}' y='{by+bh+44}' text-anchor='middle' {FONT} font-size='28'>{name}</text>")
s.append(f"<line x1='{bx}' y1='{by+bh}' x2='{W-60}' y2='{by+bh}' stroke='#333' stroke-width='3'/>")
s.append(f"<text x='{W/2}' y='{H-10}' text-anchor='middle' {FONT} font-size='24' fill='#444'>73% of all Seattle places are indoor</text>")
s.append("</svg>")
(OUT / "fig_weather_ranking.svg").write_text("\n".join(s))
print("wrote", *sorted(p.name for p in OUT.glob("*.svg")))
