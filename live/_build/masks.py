"""Build per-wallpaper mask textures + embedded assets for the live wallpapers.

mask1 RGB:  R = energy (fire / shimmer)   G = logo halo (blurred)   B = eyes
mask2 RGB:  R = aux1 (chevrons / pattern) G = aux2 (windows)        B = aux3
mask3 RGB:  R = logo+text (sweep)         G = depth (parallax)      B = front layer alpha (layer mode only)
Layer mode (layer=True): the logo is a rigid front layer over "imageBg", the image with the logo painted out,
so parallax moves it without warping anything.
"""
import base64, io, json, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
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


def owl_mask(a, rect):
    """Logo = its saturated colours plus the dark grey outline stroke that hugs them.
    For logos over busy dark art (outlined type, a dim echo of the logo), where "anything not black" grabs too much."""
    mx, s, lum = hsv(a)
    core = rect_mask(a.shape, rect) & (s > 0.5) & (mx > 0.5)
    core = largest_fill(ndi.binary_fill_holes(ndi.binary_closing(core, iterations=4)), close=2)
    stroke = (s < 0.3) & (lum > 0.05) & (lum < 0.25)
    m = core | (ndi.binary_dilation(core, iterations=20) & stroke)
    m = ndi.binary_fill_holes(ndi.binary_closing(m, iterations=3))
    m = ndi.binary_opening(m, iterations=4)  # drops thin outline-type strokes touching the stroke
    lab, n = ndi.label(m)
    if n > 1:
        m = lab == (np.argmax(ndi.sum(m, lab, range(1, n + 1))) + 1)
    m = blur(ndi.binary_fill_holes(m), 2.0) > 0.5  # smooth the jaggies
    # opening and smoothing clip thin feather tips: add the colour and its stroke back, or they stay behind
    m |= core | (ndi.binary_dilation(core, iterations=13) & stroke)
    return ndi.binary_fill_holes(m)


def echo_region(a, logo):
    """The dim, saturated echo of the logo behind it (wallpaper_nde.png), as one solid region."""
    mx, s, lum = hsv(a)
    g = (s > 0.45) & (mx > 0.05) & (mx < 0.6) & ~ndi.binary_dilation(logo, iterations=2)
    g = ndi.binary_opening(g, iterations=2)
    g = ndi.binary_fill_holes(ndi.binary_closing(g | logo, iterations=8)) & ~logo
    return g


def ghost_owl(a, logo):
    """The dim owl behind the logo (wallpaper_nde.png) is the logo itself, scaled up ~1.48x at ~21 % opacity on
    black, slightly darker towards the centre and bottom. Rebuilt from the logo: transform fitted on the echo's
    clean (saturated) pixels, tone from a smooth per-channel gain field. Free of the type that runs across it,
    and also known behind the logo. Returns (rgb, alpha)."""
    from scipy import optimize
    mx, s, lum = hsv(a)
    H, W = lum.shape
    ys, xs = np.where(logo)
    cx, cy = (xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2
    alpha_main = ndi.gaussian_filter(logo.astype(np.float32), 1.0)
    pts = echo_region(a, logo) & (s > 0.6) & (mx > 0.08)
    py, px = np.where(pts)
    tgt = a[py, px].astype(np.float64)

    def samp(img, qx, qy):
        if img.ndim == 2:
            return ndi.map_coordinates(img, [qy, qx], order=1)
        return np.stack([ndi.map_coordinates(img[..., c], [qy, qx], order=1) for c in range(3)], -1)

    def err(p):
        sc, dx, dy = p
        qx, qy = cx + (px - cx - dx) / sc, cy + (py - cy - dy) / sc
        v = samp(a, qx, qy).astype(np.float64); w = samp(alpha_main, qx, qy) > 0.99
        v, tt = v[w], tgt[w]
        al = (v * tt).sum(0) / np.maximum((v * v).sum(0), 1e-9)
        return ((tt - v * al) ** 2).mean()

    sc, dx, dy = optimize.minimize(err, [1.48, 12, -12], method="Nelder-Mead",
                                   options=dict(xatol=1e-3, fatol=1e-9, maxiter=300)).x
    print(f"ghost owl: scale {sc:.4f}  offset ({dx:.2f}, {dy:.2f})")
    Y, X = np.mgrid[0:H, 0:W].astype(np.float64)
    qx, qy = (cx + (X - cx - dx) / sc).ravel(), (cy + (Y - cy - dy) / sc).ravel()
    src = samp(a, qx, qy).reshape(H, W, 3)
    ga = samp(alpha_main, qx, qy).reshape(H, W)
    # tone: local least-squares gain from clean ghost pixels (the type over it is grey, the logo sits in front)
    valid = (ga > 0.99) & ~ndi.binary_dilation(logo, iterations=4) & (src.max(2) > 0.1) & (s > 0.45)
    gain = np.zeros((H, W, 3))
    den_v = ndi.gaussian_filter(valid.astype(np.float64), 30)
    for c in range(3):
        num = ndi.gaussian_filter(np.where(valid, a[..., c] * src[..., c], 0), 30)
        den = ndi.gaussian_filter(np.where(valid, src[..., c] ** 2, 0), 30)
        g = num / np.maximum(den, 1e-9)
        # fill where there is no clean ghost pixel nearby (e.g. behind the logo) from far around
        gw = ndi.gaussian_filter(np.where(den_v > 0.02, g * den_v, 0), 80)
        gd = ndi.gaussian_filter(np.where(den_v > 0.02, den_v, 0), 80)
        gain[..., c] = np.where(den_v > 0.02, g, gw / np.maximum(gd, 1e-9))
    gain = np.clip(gain, 0, 0.6)
    return np.clip(src * gain, 0, 1) * ga[..., None], ga


def inpaint(a, hole, sigmas=(2, 4, 8, 16), exclude=None):
    """Fill `hole` from its surroundings (multi-scale normalised convolution).
    `exclude`: pixels that must not lend their colour (e.g. white type next to a hole would leave a grey haze)."""
    src = ~hole if exclude is None else ~hole & ~exclude
    keep = src.astype(np.float32)
    out = a.copy()
    for sig in sigmas:
        num = np.stack([ndi.gaussian_filter(out[..., c] * keep, sig) for c in range(3)], -1)
        den = ndi.gaussian_filter(keep, sig)[..., None]
        fill = num / np.maximum(den, 1e-4)
        upd = hole & (keep < 0.5) & (den[..., 0] > 0.05)
        out = np.where(upd[..., None], fill, out)
        keep = np.maximum(keep, upd.astype(np.float32))
    return out


def brush_zones(a):
    """The orange brush stroke at the top and the white halftone brush at the bottom (wallpaper_nde.png), solid."""
    mx, s, lum = hsv(a)
    H, W = lum.shape
    yy = np.arange(H)[:, None]
    white = (lum > 0.5) & (s < 0.25) & (yy > H * 0.85)
    orange = (a[..., 0] > 0.6) & (a[..., 2] < 0.3) & (s > 0.6) & (yy < H * 0.15)
    zone = np.zeros((H, W), bool)
    for m in (white, orange):
        m = ndi.binary_closing(m, iterations=12)
        zone |= ndi.binary_opening(ndi.binary_fill_holes(m), iterations=3)
    return zone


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
def build(key, file, logo_rect, text_rects=(), eye_thr=0.8, fire=None, aux=None, eye_rect=None, eye_sat=0.35, logo_mode="auto", depth_from=None, text_mode="auto",
          layer=False, front=None):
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
    elif logo_mode == "owl":
        logo = owl_mask(a, logo_rect)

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
    front_a = blur(logo, 1.0) if layer and front is None else z  # anti-aliased alpha of the rigid front layer
    meta_front = None
    ghost = None
    if front is not None:  # rigid front layer given by a function (Leipzig skyline), not by the logo
        fal, fimg, _, _, fbg = front(a)
        meta_front = (fal, fimg, fbg)
        front_a = fal
    if layer and front is None:
        # layer mode needs no depth map; G holds what sits in front of scrolling type instead:
        # the logo, the dim owl behind it, the title box and the brush strokes
        title_box = ndi.binary_fill_holes(ndi.binary_dilation(text, iterations=4))
        if logo_mode == "owl":
            ghost = ghost_owl(a, logo)
            behind_owl = ghost[1] > 0.05
        else:
            behind_owl = ndi.binary_dilation(echo_region(a, logo), iterations=12)
        occ = behind_owl | logo | title_box | brush_zones(a)
        depth = blur(ndi.binary_dilation(ndi.binary_fill_holes(occ), iterations=2), 2)
    m1 = to_rgba(energy, halo, eyes_soft, z + 1)
    m2 = to_rgba(aux1, aux2, aux3, z + 1)
    m3 = to_rgba(sweep, depth, front_a, z + 1)
    save_debug(key, m1, m2)

    lb = ndi.find_objects(logo.astype(int))
    bbox = lb[0] if lb else (slice(0, 1), slice(0, 1))
    meta = {
        "w": W, "h": H,
        "eyes": [[cx / W, cy / H] for cx, cy in centers],
        "logo": [bbox[1].start / W, bbox[0].start / H, bbox[1].stop / W, bbox[0].stop / H],
    }
    meta["_logo"] = logo  # internal: for the layer background, removed before writing
    meta["_ghost"] = ghost
    meta["_front"] = meta_front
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
SKY_DARK = np.array([0.114, 0.114, 0.106], np.float32)  # the silhouette's flat colour (#1d1d1b)


def skyline(a):
    """Leipzig: the dark skyline, birds included, as a rigid front layer.
    Returns (alpha, front rgb, hole to paint out of the background, lit windows).
    Alpha is unmixed against the painted-out background, so the anti-aliased edge stays smooth when it moves;
    small enclosed openings (lit windows) belong to the building and keep their original colour."""
    H, W = a.shape[:2]
    mx, s, lum = hsv(a)
    zone = rect_mask(a.shape, (0, 560, W, H))  # below the splatter in the top-left corner
    seed = (lum < 0.2) & (s < 0.25) & zone
    lab, n = ndi.label(seed)
    sizes = ndi.sum(seed, lab, range(1, n + 1))
    keep = np.zeros(n + 1, bool); keep[1:] = sizes >= 6
    seed = keep[lab]
    # thin soft lines (bridge lattice, outline building) never get that dark: find them against a background
    # with thin dark lines closed away, and keep what hangs on to the solid silhouette
    bgc = np.stack([ndi.grey_closing(a[..., c], size=(11, 11)) for c in range(3)], -1)
    d = bgc - SKY_DARK
    ac = ((bgc - a) * d).sum(-1) / np.maximum((d * d).sum(-1), 1e-4)
    cand = (ac > 0.15) & zone
    lab, n = ndi.label(cand | seed)
    hit = np.unique(lab[seed]); hit = hit[hit > 0]
    dark = np.isin(lab, hit) & (ac > 0.45) | seed
    holes = ndi.binary_fill_holes(dark) & ~dark
    lab, n = ndi.label(holes)
    sizes = ndi.sum(holes, lab, range(1, n + 1))
    keep = np.zeros(n + 1, bool); keep[1:] = sizes <= 600  # windows, arch gaps; not the open outline building
    small = keep[lab]
    solid = dark | small
    # paint out generously: the soft edge and any darkened pixel next to it, or a dark ghost edge shows when it moves
    hole = ndi.binary_dilation(solid, iterations=4) | (ndi.binary_dilation(solid, iterations=9) & (ac > 0.05))
    bg = inpaint(a, hole, sigmas=(2, 4, 8, 16, 32, 64, 128))
    d = bg - SKY_DARK
    al = ((bg - a) * d).sum(-1) / np.maximum((d * d).sum(-1), 1e-4)
    al = np.clip(al, 0, 1) * ndi.binary_dilation(solid, iterations=3)
    al = np.where(ndi.binary_dilation(small, iterations=1) | ndi.binary_erosion(dark, iterations=1), 1.0, al)
    # where nothing of the silhouette shows (gaps in the colonnade, between masts), the background is the original
    w = np.clip(al / 0.06, 0, 1)[..., None]
    bg = a * (1 - w) + bg * w
    # front colour: exact where the edge is mostly silhouette (keeps the original edge tone, no light halo
    # from a smoothed background estimate), the flat tone at the faint outer fringe
    f = (a - (1 - al[..., None]) * bg) / np.maximum(al[..., None], 1e-3)
    k = np.clip((al - 0.15) / 0.35, 0, 1)[..., None]
    front = np.clip(SKY_DARK + (f - SKY_DARK) * k * k * (3 - 2 * k), 0, 1)
    front = np.where((al >= 0.999)[..., None], a, front)
    # lit windows: small light openings inside the buildings, not the gaps in the bridge lattice on the left
    win = small & (lum > 0.3) & ~rect_mask(a.shape, (0, 0, 505, H))
    lab, n = ndi.label(win)
    sizes = ndi.sum(win, lab, range(1, n + 1))
    keep = np.zeros(n + 1, bool); keep[1:] = (sizes >= 3) & (sizes <= 140)
    win = keep[lab]
    return al.astype(np.float32), front.astype(np.float32), hole, win, bg


def aux_leipzig(a, mx, s, lum, logo):
    H, W = a.shape[:2]
    chev = rect_mask(a.shape, (360, 200, 680, 280)) & (lum > 0.55)
    chev = blur(chev.astype(np.float32), 1.2)
    al, _, _, win, _ = skyline(a)
    # rim light along the silhouette, outside it; not around birds and thin masts (opening drops them)
    sky = ndi.binary_opening(al > 0.5, iterations=2)
    lab, n = ndi.label(sky)
    sky = lab == (np.argmax(ndi.sum(sky, lab, range(1, n + 1))) + 1)  # the city, not the birds
    edge = blur(sky.astype(np.float32), 3) * (1 - al)
    return chev, blur(win.astype(np.float32), 0.6), np.clip(edge * 2.5, 0, 1)


def aux_pattern(a, mx, s, lum, logo):
    # dark outlined "NEXT DESTINY" pattern on black
    H, W = a.shape[:2]
    # the logo and its dim echo sit in front of the type: no light on them, soft fade at the echo's edge
    # same for the white title and the eSports box (their grey anti-aliasing would catch the light)
    bright = ndi.binary_fill_holes(ndi.binary_dilation((lum > 0.6) & (s < 0.25), iterations=4))
    behind = blur(ndi.binary_dilation(logo, iterations=3) | echo_region(a, logo) | bright, 3)
    # and the light fades out towards the brush strokes instead of stopping at a straight line
    behind = np.maximum(behind, blur(ndi.binary_dilation(brush_zones(a), iterations=6), 10))
    pat = (lum > 0.04) & (lum < 0.30) & (s < 0.3)
    pat = blur(pat.astype(np.float32), 0.8) * (1 - np.clip(behind * 1.6, 0, 1))
    # the orange brush at the top, not the owl (its noise would mottle the wings)
    orange = (a[..., 0] > 0.6) & (a[..., 2] < 0.3) & (s > 0.6) & ~ndi.binary_dilation(logo, iterations=4)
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
    "pattern":   dict(file="wallpaper_nde.png", logo_rect=(575, 200, 1365, 705), text_rects=[(640, 710, 1285, 870)], fire=none, aux=aux_pattern,
                      logo_mode="owl", layer=True),
    "pattern-scroll": dict(file="wallpaper_nde.png", logo_rect=(575, 200, 1365, 705), text_rects=[(640, 710, 1285, 870)], fire=none, aux=aux_pattern,
                           logo_mode="owl", layer=True),
    "leipzig":   dict(file="Wallpaper-2.png", logo_rect=(415, 270, 1580, 1010), text_rects=[(100, 60, 1830, 290)], eye_thr=0.72, eye_rect=(860, 690, 1120, 775), eye_sat=0.7, logo_mode="none", depth_from="aux3", text_mode="white", fire=none, aux=aux_leipzig,
                      layer=True, front=skyline),
}

# --- marquee for the "pattern-scroll" wallpaper ------------------------------
# The background type of wallpaper_nde.png: "NEXT DESTINY", Montserrat (wght 625) as a 1 px outline in #3b3b3b.
# Fitted against the baked-in rows; cap height and baseline put the horizontal strokes on pixel centres, as in
# the original. Redrawn from the font, the scrolling type keeps the original's exact lines at any sub-pixel
# offset and any screen size, instead of resampling (and blurring) a 1 px raster line.
TYPE = dict(font=os.path.join(os.path.dirname(__file__), "fonts", "Montserrat.ttf"), text="NEXT DESTINY ", wght=625,
            cap=88.0, base=96.5, stroke=1.0, first_pen=(760, 785), up=4)


def _outline(ch, wght, cap, base, stroke, ss, rows):
    """One glyph as a centred outline of width `stroke` px, rendered `ss` times oversampled into a strip `rows` px
    high with the baseline at `base`. Returns (strip, pen column in the strip, advance in px)."""
    probe = ImageFont.truetype(TYPE["font"], 1000); probe.set_variation_by_axes([wght])
    size = cap / (-probe.getbbox("H", anchor="ls")[1] / 1000)
    f = ImageFont.truetype(TYPE["font"], int(round(size * ss))); f.set_variation_by_axes([wght])
    pad = 8 * ss
    l, t, r, b = f.getbbox(ch, anchor="ls")
    img = Image.new("L", (r + 2 * pad, rows * ss), 0)
    ImageDraw.Draw(img).text((pad, round(base * ss)), ch, font=f, fill=255, anchor="ls")
    m = np.asarray(img) > 127
    sd = (ndi.distance_transform_edt(~m) - ndi.distance_transform_edt(m)) / ss
    return (np.abs(sd) <= stroke / 2).astype(np.float32), pad, f.getlength(ch) / ss, f.getlength(" ") / ss


def _down(strip, shift, ss):
    h, w = strip.shape
    ww = -(-(w + shift) // ss) * ss
    c = np.zeros((h, ww), np.float32); c[:, shift:shift + w] = strip
    return c.reshape(h // ss, ss, ww // ss, ss).mean((1, 3))


def type_tile(tile_l, P, th):
    """Redraw one period of the type row: every glyph placed where it sits in the original (sub-pixel, by
    normalised cross-correlation), then rendered at TYPE['up'] x resolution as outline coverage 0..1."""
    T = TYPE
    ref3 = np.concatenate([tile_l] * 3, 1).astype(np.float64)
    SS = 8
    pens, pen_guess = [], None
    for ch in T["text"].rstrip():
        st, pad, adv, space = _outline(ch, T["wght"], T["cap"], T["base"], T["stroke"], SS, th) if ch != " " else (None, 0, 0, None)
        if ch == " ":
            pen_guess += sp_adv
            continue
        sp_adv = space
        lo, hi = (P + T["first_pen"][0], P + T["first_pen"][1]) if pen_guess is None else (int(pen_guess) - 9, int(pen_guess) + 10)
        best = None
        for sh in range(SS):
            g = _down(st, sh, SS)
            sup = ndi.binary_dilation(g > 0.01, iterations=2)
            gg = (g[sup] ** 2).sum()
            for pen_i in range(lo, hi):
                x0 = pen_i - pad // SS
                patch = ref3[:, x0:x0 + g.shape[1]]
                if patch.shape != g.shape:
                    continue
                pg = (patch[sup] * g[sup]).sum()
                ncc = pg / np.sqrt(max((patch[sup] ** 2).sum() * gg, 1e-12))
                if best is None or ncc > best[0]:
                    best = (ncc, x0 + (pad + sh) / SS)
        pens.append((ch, best[1] - P, best[0]))
        pen_guess = best[1] + adv
    print("type fit (glyph, pen x, ncc):", [(c, round(x, 3), round(n, 3)) for c, x, n in pens])
    # render at up x: oversample 4x more and box-filter down, wrap around the period
    up, SS2 = T["up"], T["up"] * 4
    out = np.zeros((th * up, P * up), np.float32)
    for ch, pen, _ in pens:
        st, pad, adv, _ = _outline(ch, T["wght"], T["cap"], T["base"], T["stroke"], SS2, th)
        x = pen * SS2 - pad  # strip column 0 in SS2 px
        xi = int(np.floor(x / 4)) * 4
        g = _down(st, int(round(x - xi)), 4)  # -> up x
        cols = (np.arange(g.shape[1]) + xi // 4) % (P * up)
        np.add.at(out, (slice(None), cols), g)
    return np.clip(out, 0, 1), pens


def make_marquee(file, ghost=None):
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

    # scrolling type: redrawn from the font at 4x (outline coverage), mip-mapped by the engine
    tile, _ = type_tile(tile_l, P, th)
    rows = list(range(-1, 9))
    phases, scales, rowfit = [], [], {}
    ks = sorted(fits)
    for k in rows:
        if k in fits:
            a0, b = fits[k]
        else:
            kk = min(ks, key=lambda q: abs(q - k))
            a0 = fits[kk][0] + (fits[1][0] - fits[0][0]) * (k - kk)
            b = 0.0
        rowfit[k] = (a0, b)
        phases.append((a0 / P) % 1.0)
        scales.append(1 + b)

    # where the baked-in type sits, drawn from the tile with the fitted rows. Exact also over the owl's dim echo,
    # where no colour threshold can tell the type from the echo's own grey contours and narrow bright slivers.
    tile_on = ndi.binary_dilation(tile_l > 0.035, iterations=1)
    typemask = np.zeros((H, W), bool)
    xs_all = np.arange(W)
    for k, (a0, b) in rowfit.items():
        yt = top(k)
        ys = np.arange(max(yt, 0), min(yt + th, H))
        if len(ys):
            idx = np.round(xs_all * (1 + b) + a0).astype(int) % P
            typemask[ys[:, None], xs_all[None, :]] = tile_on[(ys - yt)[:, None], idx[None, :]]
    typemask = ndi.binary_dilation(typemask, iterations=3)

    # remove the type over the full height: on black also anything grey or thin and bright (catches what the fit
    # misses), over the echo only the type itself, in the brush strokes only the type in the black gaps
    tophat = lum - ndi.grey_opening(lum, size=(6, 6))
    # keep the owl with its dark outline stroke, and the title incl. the black letters in the eSports box
    owl = owl_mask(a, (575, 200, 1365, 705))
    title = (lum > 0.72) & (s < 0.25) & rect_mask(a.shape, (600, 700, 1320, 880))
    core = ndi.binary_dilation(owl, iterations=2) | ndi.binary_fill_holes(ndi.binary_dilation(title, iterations=3))
    # the dim owl behind the logo: rebuilt from the logo, so the type across it goes with no trace
    rec, ga = ghost if ghost is not None else ghost_owl(a, owl)
    echo = ga > 0.01
    brush = ndi.binary_dilation(brush_zones(a), iterations=2)
    bright = ndi.binary_dilation(lum > 0.45, iterations=1)  # light art: never removed, never lends colour to a fill
    free = ~echo & ~brush
    plain = (lum > 0.03) & (lum < 0.34) & (s < 0.35)
    thin = tophat > 0.022
    remove = ((ndi.binary_dilation((plain | thin) & free, iterations=2) & free) | (typemask & free)) & ~core & ~bright
    clean = inpaint(a, remove, exclude=bright | core | echo)
    black = np.median(a[(lum < 0.035) & free], axis=0)  # the picture's own black, so filled type does not show darker
    blackish = remove & (ndi.gaussian_filter(np.where(remove, 0, lum), 8) < 0.035)
    clean[blackish] = black
    # in the brushes the type sits in the black gaps between the dots: it simply goes black there
    in_brush = typemask & brush & ~bright & (s < 0.35) & (lum < 0.45)
    clean[in_brush] = black
    over = echo & ~core
    clean[over] = rec[over]
    t3 = np.stack([tile] * 3 + [np.ones_like(tile)], -1)
    # each row on whole pixels (the tile's strokes sit on pixel centres), exactly where the baked-in row was cut
    meta = {"y0": y0 / H, "sp": sp / H, "th": th / H, "period": P / W, "phases": phases, "scales": scales,
            "tops": [top(k) / H for k in rows]}
    Image.fromarray((np.clip(clean, 0, 1) * 255).astype(np.uint8)).save(os.path.join(DEBUG, "pattern_clean.png"))
    Image.fromarray((remove * 255).astype(np.uint8)).save(os.path.join(DEBUG, "pattern_remove.png"))
    print("marquee P", P)
    return Image.fromarray((np.clip(clean, 0, 1) * 255).astype(np.uint8)), png_b64(t3), meta


if __name__ == "__main__":
    only = sys.argv[1:]
    allmeta = {}
    for key, cfg in WALLS.items():
        if only and key not in only:
            continue
        im, m1, m2, m3, meta = build(key, **cfg)
        logo = meta.pop("_logo")
        ghost = meta.pop("_ghost")
        fr = meta.pop("_front")
        extra = {}
        if key == "pattern-scroll":
            im, tile_b64, mq = make_marquee(cfg["file"], ghost)
            extra = {"tile": "data:image/png;base64," + tile_b64}
            meta["marquee"] = mq
        if fr is not None:  # front layer from a function: paint it out of the background, unmixed colour in front
            fal, fimg, bg = fr
            bg_im = Image.fromarray((np.clip(bg, 0, 1) * 255).astype(np.uint8))
            bg_im.save(os.path.join(DEBUG, f"{key}_bg.png"))
            extra["imageBg"] = "data:image/jpeg;base64," + jpg_b64(bg_im)
            im = Image.fromarray((np.clip(fimg, 0, 1) * 255).astype(np.uint8))
            im.save(os.path.join(DEBUG, f"{key}_front.png"))
        elif cfg.get("layer"):  # background with the logo painted out, revealed behind the moving front layer
            arr = np.asarray(im).astype(np.float32) / 255.0
            hole = ndi.binary_dilation(logo, iterations=3)
            # fill only from the dark base: thin type strokes next to the logo would smear into the hole as streaks
            lum = arr @ np.array([0.2126, 0.7152, 0.0722], np.float32)
            strokes = ndi.binary_dilation((lum - ndi.grey_opening(lum, size=(6, 6))) > 0.022, iterations=2)
            bg = inpaint(arr, hole | strokes, sigmas=(2, 4, 8, 16, 32, 64, 128, 256))
            if ghost is not None:  # behind the logo sits the rebuilt dim owl
                bg = ghost[0].astype(np.float32)
            bg = np.where(hole[..., None], bg, arr)
            bg_im = Image.fromarray((np.clip(bg, 0, 1) * 255).astype(np.uint8))
            bg_im.save(os.path.join(DEBUG, f"{key}_bg.png"))
            extra["imageBg"] = "data:image/jpeg;base64," + jpg_b64(bg_im)
        d = os.path.join(OUT, key)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "assets.js"), "w", newline="\n") as f:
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


