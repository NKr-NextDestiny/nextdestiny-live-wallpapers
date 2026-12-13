"""Build per-wallpaper mask textures + embedded assets for the live wallpapers.

mask1 RGBA:  R = energy (fire / shimmer)   G = logo halo (blurred)   B = eyes   A = logo+text hard mask (sweep)
mask2 RGBA:  R = aux1 (chevrons / pattern) G = aux2 (windows)        B = aux3   A = depth (parallax)
"""
import base64, io, json, os, sys
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage as ndi

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "source"))
OUT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DEBUG = os.path.join(os.path.dirname(__file__), "debug")
os.makedirs(DEBUG, exist_ok=True)


def load(name):
    im = Image.open(os.path.join(ROOT, name)).convert("RGB")
    return im, np.asarray(im).astype(np.float32) / 255.0


def hsv(a):
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    mx = a.max(-1); mn = a.min(-1)
    s = np.where(mx > 1e-4, (mx - mn) / np.maximum(mx, 1e-4), 0)
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    return mx, s, lum


def rect_mask(shape, rect):
    m = np.zeros(shape[:2], bool)
    x0, y0, x1, y1 = rect
    m[y0:y1, x0:x1] = True
    return m


def blur(m, px):
    im = Image.fromarray((np.clip(m, 0, 1) * 255).astype(np.uint8))
    return np.asarray(im.filter(ImageFilter.GaussianBlur(px))).astype(np.float32) / 255.0


def largest_fill(m, close=4):
    m = ndi.binary_closing(m, iterations=close)
    m = ndi.binary_fill_holes(m)
    lab, n = ndi.label(m)
    if n == 0:
        return m
    sizes = ndi.sum(m, lab, range(1, n + 1))
    keep = np.zeros(n + 1, bool)
    big = sizes.max()
    keep[1:] = sizes > big * 0.05
    return keep[lab]


def eyes_from(a, rect, thr, min_px=6, sat=0.35):
    mx, s, lum = hsv(a)
    m = rect_mask(a.shape, rect) & (lum > thr) & (s < sat)
    lab, n = ndi.label(m)
    comps = []
    for i in range(1, n + 1):
        ys, xs = np.nonzero(lab == i)
        if len(xs) < min_px:
            continue
        comps.append((len(xs), xs.mean(), ys.mean(), i))
    comps.sort(reverse=True)
    comps = comps[:6]
    H, W = a.shape[:2]
    best, pair = -1, comps[:2]
    for i in range(len(comps)):
        for j in range(i + 1, len(comps)):
            ci, cj = comps[i], comps[j]
            if abs(ci[2] - cj[2]) < 0.015 * H and abs(ci[1] - cj[1]) > 0.012 * W:
                sc = ci[0] + cj[0]
                if sc > best:
                    best, pair = sc, [ci, cj]
    comps = pair
    eye = np.zeros(a.shape[:2], bool)
    centers = []
    for _, cx, cy, i in comps:
        eye |= lab == i
        centers.append((cx, cy))
    centers.sort()
    return eye, centers


def to_rgba(r, g, b, a):
    return np.stack([np.clip(c, 0, 1) for c in (r, g, b, a)], -1)


def png_b64(arr, scale=1):
    im = Image.fromarray((arr[..., :3] * 255).astype(np.uint8), "RGB")
    if scale != 1:
        im = im.resize((int(im.width * scale), int(im.height * scale)), Image.LANCZOS)
    buf = io.BytesIO(); im.save(buf, "PNG", optimize=True)
    return base64.b64encode(buf.getvalue()).decode()


def jpg_b64(im):
    buf = io.BytesIO(); im.save(buf, "JPEG", quality=93, subsampling=0, optimize=True)
    return base64.b64encode(buf.getvalue()).decode()


def save_debug(key, m1, m2):
    for nm, arr in (("m1", m1), ("m2", m2)):
        h, w = arr.shape[:2]
        tiles = [arr[..., i] for i in range(4)]
        grid = np.concatenate([np.concatenate(tiles[:2], 1), np.concatenate(tiles[2:], 1)], 0)
        Image.fromarray((grid * 255).astype(np.uint8)).resize((w, h)).save(os.path.join(DEBUG, f"{key}_{nm}.png"))


# ---------------------------------------------------------------------------
def build(key, file, logo_rect, text_rects=(), eye_thr=0.8, fire=None, aux=None, eye_rect=None, eye_sat=0.35, logo_mode="auto", depth_from=None, text_mode="auto"):
    im, a = load(file)
    H, W = a.shape[:2]
    mx, s, lum = hsv(a)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]

    # logo hard mask: anything noticeably non-background inside the logo rect
    lr = rect_mask(a.shape, logo_rect)
    bg_lum = np.median(lum[~lr]) if (~lr).any() else 0.05
    logo = lr & ((np.abs(lum - bg_lum) > 0.06) | (s > 0.45) & (mx > 0.25))
    logo = largest_fill(logo)
    logo = ndi.binary_opening(logo, iterations=3)
    logo = ndi.binary_fill_holes(ndi.binary_closing(logo, iterations=6))
    if logo_mode == "none":
        logo = np.zeros((H, W), bool)

    text = np.zeros((H, W), bool)
    for tr in text_rects:
        if text_mode == "white":
            t = rect_mask(a.shape, tr) & (lum > 0.82) & (s < 0.2)
        else:
            t = rect_mask(a.shape, tr) & ((lum > 0.35) | ((s > 0.5) & (mx > 0.3)))
        text |= ndi.binary_dilation(t, iterations=1)

    if eye_rect == "none":
        eyes, centers = np.zeros((H, W), bool), []
    else:
        eyes, centers = eyes_from(a, eye_rect or logo_rect, eye_thr, sat=eye_sat)
    eyes_soft = np.maximum(blur(eyes, 2.5) * 1.6, 0)

    halo = blur(ndi.binary_dilation(logo, iterations=6), max(W, H) / 70)
    halo = np.clip(halo * 1.4, 0, 1)
    sweep = np.clip(np.maximum(blur(logo, 2.5), blur(text, 1.0)), 0, 1)

    energy = fire(a, mx, s, lum, logo | ndi.binary_dilation(text, iterations=8)) if fire else np.zeros((H, W))
    if logo.any():
        keepout = blur(ndi.binary_dilation(logo, iterations=int(max(W, H) / 60)), max(W, H) / 90)
        energy = energy * (1 - np.clip(keepout * 1.5, 0, 1))
    aux1, aux2, aux3 = aux(a, mx, s, lum, logo) if aux else (np.zeros((H, W)),) * 3
    depth = blur(logo, max(W, H) / 40)
    if depth_from == "aux3":
        depth = blur(aux3 > 0.05, max(W, H) / 60)
    elif depth_from == "aux1":
        depth = blur(aux1, max(W, H) / 60)
    depth = np.clip(depth * 1.3, 0, 1)

    z = np.zeros((H, W))
    m1 = to_rgba(energy, halo, eyes_soft, z + 1)
    m2 = to_rgba(aux1, aux2, aux3, z + 1)
    m3 = to_rgba(sweep, depth, z, z + 1)
    save_debug(key, m1, m2)

    lb = ndi.find_objects(logo.astype(int))
    bbox = lb[0] if lb else (slice(0, 1), slice(0, 1))
    meta = {
        "w": W, "h": H,
        "eyes": [[cx / W, cy / H] for cx, cy in centers],
        "logo": [bbox[1].start / W, bbox[0].start / H, bbox[1].stop / W, bbox[0].stop / H],
    }
    return im, m1, m2, m3, meta


# --- energy mask functions --------------------------------------------------
def fire_forest(a, mx, s, lum, excl):
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    warm = np.clip((r - 0.25) * 1.6, 0, 1) * np.clip((r - b) * 2.0, 0, 1) * (s > 0.45)
    warm = warm * (1 - excl)
    m = blur(warm, 6) * 1.6
    return np.clip(m, 0, 1)


def fire_splatter(a, mx, s, lum, excl):
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    warm = np.clip((r - 0.18) * 1.8, 0, 1) * (s > 0.5)
    warm = warm * (1 - excl)
    H = a.shape[0]
    ramp = np.linspace(0.35, 1.0, H)[:, None] ** 1.5
    return np.clip(blur(warm, 8) * 1.8 * ramp, 0, 1)


def swoosh(a, mx, s, lum, excl):
    # soft grey light streaks (low saturation, mid-high lum, not the solid white letters)
    m = (s < 0.15) & (lum > 0.25) & (lum < 0.93)
    m = m & ~excl
    return np.clip(blur(m.astype(np.float32), 3) * 1.4, 0, 1)


def none(a, mx, s, lum, excl):
    return np.zeros(a.shape[:2])


# --- aux mask functions -----------------------------------------------------
def aux_leipzig(a, mx, s, lum, logo):
    H, W = a.shape[:2]
    chev = rect_mask(a.shape, (360, 200, 680, 280)) & (lum > 0.55)
    chev = blur(chev.astype(np.float32), 1.2)
    # skyline windows: light dots inside dark buildings (bottom area)
    dark = (lum < 0.16)
    dark_area = ndi.binary_closing(dark, iterations=6) & ndi.binary_fill_holes(dark)
    dark_near = ndi.binary_dilation(dark, iterations=4)
    win = (lum > 0.3) & dark_near & rect_mask(a.shape, (150, 780, 1800, 1080))
    win = win & ~ndi.binary_dilation(lum > 0.3, iterations=0).__and__(~dark_near)
    lab, n = ndi.label(win)
    sizes = ndi.sum(win, lab, range(1, n + 1)) if n else np.array([])
    keep = np.zeros(n + 1, bool)
    keep[1:] = (sizes >= 3) & (sizes <= 140)
    win = keep[lab]
    # skyline silhouette (for subtle rim light)
    sky = rect_mask(a.shape, (0, 520, W, H)) & (lum < 0.15)
    sky = ndi.binary_opening(sky, iterations=2)
    edge = blur(sky.astype(np.float32), 3) * (1 - sky)
    return chev, blur(win.astype(np.float32), 0.8), np.clip(edge * 2.5, 0, 1)


def aux_pattern(a, mx, s, lum, logo):
    # dark outlined "NEXT DESTINY" pattern on black
    H, W = a.shape[:2]
    band = rect_mask(a.shape, (0, 95, W, 985))
    pat = band & (lum > 0.04) & (lum < 0.30) & (s < 0.3) & ~ndi.binary_dilation(logo, iterations=25)
    pat = blur(pat.astype(np.float32), 0.8)
    orange = (a[..., 0] > 0.6) & (a[..., 2] < 0.3) & (s > 0.6)
    white = (lum > 0.7) & (s < 0.15) & rect_mask(a.shape, (0, 930, W, H))
    return np.clip(pat * 2.2, 0, 1), blur(orange.astype(np.float32), 1), blur(white.astype(np.float32), 1)


def aux_paper(a, mx, s, lum, logo):
    H, W = a.shape[:2]
    edges = (lum > 0.6) & ~rect_mask(a.shape, (500, 300, 1300, 850))
    return blur(edges.astype(np.float32), 1.5), np.zeros((H, W)), np.zeros((H, W))


def aux_ndbg(a, mx, s, lum, logo):
    H, W = a.shape[:2]
    orange = (a[..., 0] > 0.7) & (a[..., 1] > 0.25) & (a[..., 1] < 0.6) & (a[..., 2] < 0.25) & (s > 0.7)
    orange = orange & ~rect_mask(a.shape, (1150, 170, 1650, 400))
    white = (lum > 0.95) & rect_mask(a.shape, (130, 0, 530, H))
    grey_letters = rect_mask(a.shape, (1810, 0, W, H)) & (lum > 0.3) & (s < 0.15)
    return blur(orange.astype(np.float32), 1), blur(white.astype(np.float32), 1), blur(grey_letters.astype(np.float32), 1)


def aux_rays(a, mx, s, lum, logo):
    H, W = a.shape[:2]
    # brightness of the baked light beam, to modulate it
    beam = np.clip((lum - 0.12) * 3.0, 0, 1) * rect_mask(a.shape, (900, 0, W, 760))
    return blur(beam, 10), np.zeros((H, W)), np.zeros((H, W))


WALLS = {
    "inferno":   dict(file="wallpaper_nde_2026_v1.png", logo_rect=(645, 275, 1025, 548), text_rects=[(530, 565, 1140, 625)], fire=fire_forest),
    "inferno-x": dict(file="wallpaper_nde_2026_v2.png", logo_rect=(645, 335, 1025, 608), fire=fire_forest),
    "bloodfire": dict(file="wallpaper_nde_2024_v2-1.png", logo_rect=(780, 270, 1150, 545), text_rects=[(375, 570, 1575, 690)], fire=fire_splatter),
    "torn":      dict(file="Wallpaper_nde_bw.png", logo_rect=(665, 375, 1115, 705), text_rects=[(545, 740, 1245, 820)], eye_thr=0.75, eye_rect=(830, 515, 955, 585), fire=none, aux=aux_paper),
    "shadow":    dict(file="Website-Background-BW-1.png", logo_rect=(695, 90, 1905, 975), eye_thr=0.235, eye_rect=(1150, 560, 1440, 612), eye_sat=0.5, logo_mode="none", depth_from="aux1", fire=none, aux=aux_rays),
    "velocity":  dict(file="ND-BG2.png", logo_rect=(1455, 140, 1830, 840), text_rects=[(1175, 185, 1620, 395)], eye_rect="none", fire=swoosh, aux=aux_ndbg),
    "pattern":   dict(file="wallpaper_nde.png", logo_rect=(575, 200, 1365, 705), text_rects=[(640, 710, 1285, 870)], fire=none, aux=aux_pattern),
    "pattern-scroll": dict(file="wallpaper_nde.png", logo_rect=(575, 200, 1365, 705), text_rects=[(640, 710, 1285, 870)], fire=none, aux=aux_pattern),
    "leipzig":   dict(file="Wallpaper-2.png", logo_rect=(415, 270, 1580, 1010), text_rects=[(100, 60, 1830, 290)], eye_thr=0.72, eye_rect=(860, 690, 1120, 775), eye_sat=0.7, logo_mode="none", depth_from="aux3", text_mode="white", fire=none, aux=aux_leipzig),
}

# --- marquee for the "pattern-scroll" wallpaper ------------------------------
def make_marquee(file):
    im = Image.open(os.path.join(ROOT, file)).convert("RGB")
    a = np.asarray(im).astype(np.float32) / 255.0
    H, W = a.shape[:2]
    mx, s, lum = hsv(a)
    y0, sp, th = 164.5, 120.7, 104

    def top(k):
        return int(round(y0 + k * sp - th / 2))

    ref = lum[top(0):top(0) + th]
    best = min((np.abs(ref[:, :W - P] - ref[:, P:]).mean(), P) for P in range(940, 985))
    P = best[1]
    tile_l = ref[:, :P].copy()
    tile3 = np.concatenate([tile_l] * 3, 1)

    # per-row fit: d(x) = a + b*x  so that row[x] ~ tile[(x + d(x)) % P]
    fits = {}
    for k in range(0, 7):
        r = lum[top(k):top(k) + th]
        xs, ds = [], []
        prev = None
        for x0 in range(0, W - 250, 85):
            w = r[:, x0:x0 + 250]
            errs = np.array([np.abs(w - tile3[:, (x0 + d) % P:(x0 + d) % P + 250]).mean() for d in range(P)])
            d = int(errs.argmin())
            if errs.min() < 0.022:
                xs.append(x0 + 125); ds.append(d)
        xs, ds = np.array(xs, float), np.array(ds, float)
        refd = np.median(ds)
        ds = refd + ((ds - refd + P / 2) % P) - P / 2
        ok = np.abs(ds - np.median(ds)) < 30
        xs, ds = xs[ok], ds[ok]
        for _ in range(3):  # robust linear fit
            b, a0 = np.polyfit(xs, ds, 1)
            res = np.abs(ds - (a0 + b * xs))
            keep = res < max(3, np.median(res) * 3)
            xs, ds = xs[keep], ds[keep]
        b, a0 = np.polyfit(xs, ds, 1)
        fits[k] = (a0, b)
        print("row", k, "phase", round(a0, 1), "scale", round(1 + b, 4), "n", len(xs))

    # detect thin outline strokes (white top-hat) + plain grey text on black
    tophat = lum - ndi.grey_opening(lum, size=(6, 6))
    band = rect_mask(a.shape, (0, 98, W, 978))
    core_logo = ndi.binary_fill_holes(ndi.binary_closing((s > 0.5) & (mx > 0.5), iterations=4))
    core_logo = ndi.binary_opening(core_logo, iterations=2)
    title = (lum > 0.72) & (s < 0.25) & rect_mask(a.shape, (600, 700, 1320, 880))
    core = ndi.binary_dilation(core_logo, iterations=2) | ndi.binary_dilation(title, iterations=2)
    plain = (lum > 0.03) & (lum < 0.34) & (s < 0.35)
    thin = (tophat > 0.022)
    remove = ndi.binary_dilation((plain | thin) & band, iterations=2) & band & ~core
    keep = (~remove).astype(np.float32)
    clean = a.copy()
    for sig in (2, 4, 8, 16):
        num = np.stack([ndi.gaussian_filter(clean[..., c] * keep, sig) for c in range(3)], -1)
        den = ndi.gaussian_filter(keep, sig)[..., None]
        fill = num / np.maximum(den, 1e-4)
        upd = (keep < 0.5)[..., None] & (den > 0.05)
        clean = np.where(upd, fill, clean)
        keep = np.maximum(keep, (den[..., 0] > 0.05).astype(np.float32))
    blackish = remove & (ndi.gaussian_filter(np.where(remove, 0, lum), 8) < 0.025)
    clean[blackish] = np.minimum(clean[blackish], 0.01)

    tile = np.clip((tile_l - 0.02) / 0.22, 0, 1) * (tile_l > 0.035)
    rows = list(range(-1, 9))
    phases, scales = [], []
    ks = sorted(fits)
    for k in rows:
        if k in fits:
            a0, b = fits[k]
        else:
            kk = min(ks, key=lambda q: abs(q - k))
            a0 = fits[kk][0] + (fits[1][0] - fits[0][0]) * (k - kk)
            b = 0.0
        phases.append((a0 / P) % 1.0)
        scales.append(1 + b)
    t3 = np.stack([tile] * 3 + [np.ones_like(tile)], -1)
    meta = {"y0": y0 / H, "sp": sp / H, "th": th / H, "period": P / W, "phases": phases, "scales": scales}
    Image.fromarray((np.clip(clean, 0, 1) * 255).astype(np.uint8)).save(os.path.join(DEBUG, "pattern_clean.png"))
    Image.fromarray((remove * 255).astype(np.uint8)).save(os.path.join(DEBUG, "pattern_remove.png"))
    print("marquee P", P)
    return Image.fromarray((np.clip(clean, 0, 1) * 255).astype(np.uint8)), png_b64(t3, scale=1), meta


if __name__ == "__main__":
    only = sys.argv[1:]
    allmeta = {}
    for key, cfg in WALLS.items():
        if only and key not in only:
            continue
        im, m1, m2, m3, meta = build(key, **cfg)
        extra = {}
        if key == "pattern-scroll":
            im, tile_b64, mq = make_marquee(cfg["file"])
            extra = {"tile": "data:image/png;base64," + tile_b64}
            meta["marquee"] = mq
        d = os.path.join(OUT, key)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "assets.js"), "w") as f:
            f.write("window.NDE_ASSETS=" + json.dumps({
                "image": "data:image/jpeg;base64," + jpg_b64(im),
                "mask1": "data:image/png;base64," + png_b64(m1),
                "mask2": "data:image/png;base64," + png_b64(m2),
                "mask3": "data:image/png;base64," + png_b64(m3),
                "meta": meta, **extra,
            }) + ";\n")
        allmeta[key] = meta
        print(key, json.dumps(meta))
    with open(os.path.join(DEBUG, "meta.json"), "w") as f:
        json.dump(allmeta, f, indent=1)


