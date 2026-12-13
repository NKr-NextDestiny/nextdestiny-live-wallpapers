"""Assemble each live wallpaper folder: index.html + engine.js + assets.js + Lively/Wallpaper Engine metadata."""
import json, os, shutil
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "source"))
OUT = os.path.abspath(os.path.join(HERE, ".."))

FIRE = dict(heat=1.0, flicker=0.55, flame=0.32, ember=0.10, glow=0.9, glowCol=[1, 0.3, 0.04], eyes=1.0, eyeCol=[1, 0.93, 0.78],
            sweep=0.85, sweepPeriod=8, sweepCol=[1, 0.72, 0.38], fog=0.10, fogCol=[0.55, 0.13, 0.03], ca=0.7, depth=1.8)
FIRE_PARTICLES = [
    dict(type="ember", count=420),
    dict(type="spark", count=40, gain=0.9),
    dict(type="bokeh", count=18),
    dict(type="ash", count=70),
]

WALLS = {
    "inferno": dict(title="NDE Inferno", src="wallpaper_nde_2026_v1.png", fx=dict(FIRE, sharp=0.65), particles=FIRE_PARTICLES, flareEvery=[7, 12]),
    "inferno-x": dict(title="NDE Inferno X", src="wallpaper_nde_2026_v2.png", fx=dict(FIRE, sweepPeriod=9, sharp=0.65), particles=FIRE_PARTICLES, flareEvery=[6, 11]),
    "bloodfire": dict(title="NDE Bloodfire", src="wallpaper_nde_2024_v2-1.png",
                      fx=dict(FIRE, glowCol=[1, 0.14, 0.04], flameCol=[1, 0.16, 0.03], fogCol=[0.5, 0.05, 0.02], flicker=0.6, sweepCol=[1, 0.85, 0.75]),
                      particles=[dict(type="ember", count=380, ramp=[[1, 0.9, 0.6], [1, 0.45, 0.1], [0.95, 0.15, 0.03], [0.6, 0.03, 0.01]]),
                                 dict(type="spark", count=40, gain=0.9), dict(type="bokeh", count=16, ramp=[[1, 0.3, 0.1], [0.9, 0.1, 0.03]]),
                                 dict(type="ash", count=60)],
                      flareEvery=[6, 10]),
    "torn": dict(title="NDE Torn", src="Wallpaper_nde_bw.png",
                 fx=dict(film=1.0, grain=0.06, eyes=1.25, eyeCol=[0.88, 0.94, 1], sweep=1.0, sweepPeriod=7, sweepCol=[1, 1, 1], glow=0.35,
                         glowCol=[0.75, 0.8, 1], fog=0.08, fogCol=[0.45, 0.45, 0.45], ca=0.8, depth=1.6),
                 particles=[dict(type="dust", count=170), dict(type="mote", count=16)],
                 glitchEvery=[5, 10], flareEvery=[6, 11]),
    "shadow": dict(title="NDE Shadow", src="Website-Background-BW-1.png",
                   fx=dict(rays=0.55, raySrc=[0.79, -0.18], raySpread=0.55, rayCol=[0.85, 0.87, 0.95], beamMod=0.7, fog=0.22, fogCol=[0.42, 0.42, 0.46],
                           eyes=1.1, eyeCol=[1, 0.38, 0.06], grain=0.045, depth=0.8, ca=0.5),
                   particles=[dict(type="dust", count=240, beam=True), dict(type="mote", count=22, beam=True)],
                   flareEvery=[8, 14]),
    "velocity": dict(title="NDE Velocity", src="ND-BG2.png",
                     fx=dict(shimmer=0.9, letters=1.0, scanBar=0.5, glow=0.45, glowCol=[1, 0.4, 0.05], sweep=0.9, sweepPeriod=6, sweepCol=[1, 0.8, 0.5],
                             ember=0.16, flameCol=[1, 0.4, 0.05], ca=0.9, depth=1.4),
                     particles=[dict(type="ember", count=150, spawn="bottom", vy=[-0.06, -0.2]), dict(type="dust", count=60)],
                     glitchEvery=[3.5, 7]),
    "pattern": dict(title="NDE Pattern", src="wallpaper_nde.png",
                    fx=dict(pattern=0.55, patCol=[1, 0.42, 0.08], orange=0.8, whiteBrush=0.6, glow=0.8, glowCol=[1, 0.32, 0.04], eyes=1.0,
                            sweep=1.0, sweepPeriod=8, sweepCol=[1, 0.8, 0.5], ca=0.6, depth=1.8),
                    particles=[dict(type="ember", count=170, spawn="rect", rect=[0, 0.9, 1, 1.04]), dict(type="bokeh", count=10, spawn="everywhere"),
                               dict(type="dust", count=50)],
                    flareEvery=[6, 11], glitchEvery=[12, 20]),
    "pattern-scroll": dict(title="NDE Pattern Scroll", src="wallpaper_nde.png",
                    fx=dict(marquee=1.0, mqSpeed=0.045, mqGrey=0.3, pattern=0.55, patCol=[1, 0.42, 0.08], orange=0.8, whiteBrush=0.6, glow=0.0, glowCol=[1, 0.32, 0.04], eyes=1.0,
                            sweep=1.0, sweepPeriod=8, sweepCol=[1, 0.8, 0.5], ca=0.6, depth=1.8),
                    particles=[dict(type="ember", count=170, spawn="rect", rect=[0, 0.9, 1, 1.04]), dict(type="bokeh", count=10, spawn="everywhere"),
                               dict(type="dust", count=50)],
                    flareEvery=[6, 11]),
    "leipzig": dict(title="NDE Leipzig", src="Wallpaper-2.png",
                    fx=dict(chev=1.0, chevBox=[360 / 1920, 0, 680 / 1920, 1], win=1.0, rim=0.5, rimCol=[1, 0.55, 0.15], eyes=0.8, eyeCol=[1, 0.97, 0.85],
                            sweep=0.7, sweepPeriod=8, sweepCol=[1, 1, 1], logoBox=[100 / 1920, 60 / 1080, 1830 / 1920, 290 / 1080],
                            rays=0.2, raySrc=[0.5, -0.2], rayCol=[1, 0.78, 0.45], raySpread=0.9, fog=0.05, fogCol=[1, 0.6, 0.25], depth=1.2, ca=0.5, vig=0.25),
                    particles=[dict(type="dust", count=150, color=[1, 0.82, 0.55]), dict(type="mote", count=20, color=[1, 0.8, 0.5])],
                    flareEvery=[7, 12]),
}

HTML = """<!DOCTYPE html>
<html lang="de"><head><meta charset="utf-8"><title>{title}</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>html,body{{margin:0;height:100%;overflow:hidden;background:#000}}canvas{{display:block;width:100vw;height:100vh}}</style>
</head><body>
<script>window.NDE_CONFIG={config};</script>
<script src="assets.js"></script>
<script src="engine.js"></script>
</body></html>
"""

for key, w in WALLS.items():
    d = os.path.join(OUT, key)
    os.makedirs(d, exist_ok=True)
    cfg = {k: v for k, v in w.items() if k not in ("title", "src")}
    with open(os.path.join(d, "index.html"), "w", encoding="utf-8") as f:
        f.write(HTML.format(title=w["title"], config=json.dumps(cfg)))
    shutil.copy(os.path.join(HERE, "engine.js"), os.path.join(d, "engine.js"))
    im = Image.open(os.path.join(ROOT, w["src"])).convert("RGB")
    im.thumbnail((640, 360)); im.save(os.path.join(d, "preview.jpg"), quality=85)
    with open(os.path.join(d, "project.json"), "w") as f:  # Wallpaper Engine
        json.dump({"file": "index.html", "preview": "preview.gif" if os.path.exists(os.path.join(d, "preview.gif")) else "preview.jpg",
                   "title": w["title"], "type": "web", "tags": ["Abstract", "Game"], "contentrating": "Everyone",
                   "description": "Next Destiny eSports – animiertes Live-Wallpaper (WebGL)."}, f, indent=1)
    with open(os.path.join(d, "LivelyInfo.json"), "w") as f:  # Lively Wallpaper
        json.dump({"AppVersion": "2.0.0.0", "Title": w["title"], "Thumbnail": "preview.jpg", "Preview": "preview.gif" if os.path.exists(os.path.join(d, "preview.gif")) else None,
                   "Desc": "Next Destiny eSports live wallpaper", "Author": "Next Destiny", "License": None, "Contact": None,
                   "Type": 1, "FileName": "index.html", "Arguments": None, "IsAbsolutePath": False}, f, indent=1)
    print("built", key)
