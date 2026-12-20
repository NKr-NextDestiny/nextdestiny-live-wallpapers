"""Build upload-ready Steam Workshop folders for Wallpaper Engine.

live/<key>/  ->  workshop/<key>/  with only what the wallpaper needs:
    index.html, engine.js, assets.js, project.json, preview.gif
showcase.gif / showcase.mp4 / LivelyInfo.json stay out (they would only bloat the download).

preview.gif: square crop of showcase.mp4 (see FRAMING), 256x256 if it fits. Steam refuses Workshop
previews over 1 MB, so the settings step down until the GIF is below LIMIT.
usage: python workshop.py key1 key2 ...   (default: all wallpapers)
"""
import os, sys, json, shutil, subprocess, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
LIVE = os.path.abspath(os.path.join(HERE, ".."))
OUT = os.path.abspath(os.path.join(LIVE, "..", "workshop"))
FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
LIMIT = 900 * 1024  # safely below Steam's 1 MB
FILES = ["index.html", "engine.js", "assets.js"]

# (size px, fps, colors, hqdn3d denoise, bayer_scale): best quality first
LADDER = [
    (256, 12, 128, "1.5:1.5:4:4", 3),
    (256, 10, 96, "2:2:4:4", 4),
    (256, 10, 64, "4:4:8:8", 5),
    (256, 8, 64, "4:4:8:8", 5),
    (224, 8, 64, "4:4:8:8", 5),
    (200, 8, 48, "4:4:8:8", 5),
    (176, 8, 48, "4:4:8:8", 5),
]


# Which part of the 16:9 frame goes into the square preview: (crop width / height, alignment).
# Width 1 = plain square crop. Wider crops are fitted into the square over a blurred copy, so
# lettering that is wider than the image is tall is not cut off.
FRAMING = {"bloodfire": (1.3, "center"), "leipzig": (16 / 9, "center"), "velocity": (1.0, "right")}


def graph(key, size, fps, dn):
    k, align = FRAMING.get(key, (1.0, "center"))
    x = "iw-ow" if align == "right" else "(iw-ow)/2"
    g = f"[0:v]crop=w='min(iw,ih*{k})':h=ih:x={x}:y=0,hqdn3d={dn},fps={fps}"
    if k == 1.0:
        return g + f",scale={size}:{size}:flags=lanczos[x]"
    return (g + f",split[a][b];"
            f"[a]scale={size}:{size}:force_original_aspect_ratio=increase,crop={size}:{size},"
            f"gblur=sigma=10,eq=brightness=-0.12[bg];"
            f"[b]scale={size}:-2:flags=lanczos[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2[x]")


def preview(key, src, dst):
    with tempfile.TemporaryDirectory() as tmp:
        pal = os.path.join(tmp, "palette.png")
        for size, fps, colors, dn, bs in LADDER:
            g = graph(key, size, fps, dn)
            subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", src,
                            "-filter_complex", f"{g};[x]palettegen=max_colors={colors}:stats_mode=diff", pal], check=True)
            subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", src, "-i", pal,
                            "-filter_complex", f"{g};[x][1:v]paletteuse=dither=bayer:bayer_scale={bs}:diff_mode=rectangle",
                            "-loop", "0", dst], check=True)
            if os.path.getsize(dst) <= LIMIT:
                return f"{size}px {fps}fps {colors}c"
    raise SystemExit(f"{dst}: still over {LIMIT // 1024} KB at the smallest setting")


keys = sys.argv[1:] or sorted(d for d in os.listdir(LIVE)
                              if not d.startswith("_") and os.path.isdir(os.path.join(LIVE, d)))
for key in keys:
    src, dst = os.path.join(LIVE, key), os.path.join(OUT, key)
    shutil.rmtree(dst, ignore_errors=True); os.makedirs(dst)
    for f in FILES:
        shutil.copy(os.path.join(src, f), os.path.join(dst, f))
    with open(os.path.join(src, "project.json"), encoding="utf-8") as f:
        proj = json.load(f)
    proj["preview"] = "preview.gif"
    with open(os.path.join(dst, "project.json"), "w", encoding="utf-8") as f:
        json.dump(proj, f, indent=1, ensure_ascii=False)
    how = preview(key, os.path.join(src, "showcase.mp4"), os.path.join(dst, "preview.gif"))
    kb = os.path.getsize(os.path.join(dst, "preview.gif")) // 1024
    mb = sum(os.path.getsize(os.path.join(dst, f)) for f in os.listdir(dst)) / 1e6
    print(f"{key:15s} preview.gif {kb:4d} KB ({how})   folder {mb:.1f} MB")
