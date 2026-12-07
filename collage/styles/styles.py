"""The collage styles, composable. A style is an edge treatment plus zero or more finish layers.

  edges   clean | torn | torn-wide | scissor       how each cut piece is edged and lifted off the page
  layers  plate | grid | faded                      the ground and finish: graph-paper plate, ruled grid, aged print

A recipe's "style" is one id ("torn"), a list (["torn-wide", "plate"]) or the same joined with "+" ("torn-wide+plate").
A layer on its own brings its natural edge (plate: keylined cut, grid: clean cut, faded: torn), so every single id
renders exactly as before the styles became composable (baseline.json holds the proof). strips and riso are kept
as single ids but were dropped by Daniel's ruling (1 Dec 2026) and cannot be combined.
"""
import os, sys
import numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
import tear
from compose import paper_ground, over as clean_over
from render import seed_of

STYLES = {}
def style(sid, label, about):
    def deco(fn):
        STYLES[sid] = {"fn": fn, "label": label, "about": about}
        return fn
    return deco

# ---------------------------------------------------------------- shared helpers

def ground(ctx, extra=None):
    g = paper_ground(ctx["H"], ctx["W"], ctx["paper"][::-1], ctx["seed"] + 1)
    rng = np.random.default_rng(ctx["seed"] + 5)
    g += tear.fibre_grain(ctx["H"], ctx["W"], rng)[..., None] * 1.6
    return g

def paste(dst, rgb, a, x, y):
    """Alpha-blend float rgb (BGR) with float alpha 0..1 onto dst at top-left (x, y)."""
    h, w = a.shape
    H, W = dst.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x0 >= x1 or y0 >= y1:
        return
    s = a[y0 - y:y1 - y, x0 - x:x1 - x][..., None]
    dst[y0:y1, x0:x1] = dst[y0:y1, x0:x1] * (1 - s) + rgb[y0 - y:y1 - y, x0 - x:x1 - x] * s

def drop_shadow(dst, a, x, y, dx, dy, blur, opacity, tint=(52, 47, 42)):
    """A shadow of alpha `a` thrown dx, dy and blurred: the lift of a sheet above the page."""
    pad = int(blur * 3) + 2
    ap = cv2.copyMakeBorder(a, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=0)
    sh = cv2.GaussianBlur(ap, (0, 0), blur) * opacity
    h, w = sh.shape
    H, W = dst.shape[:2]
    sx, sy = x - pad + dx, y - pad + dy
    x0, y0, x1, y1 = max(0, sx), max(0, sy), min(W, sx + w), min(H, sy + h)
    if x0 >= x1 or y0 >= y1:
        return
    s = sh[y0 - sy:y1 - sy, x0 - sx:x1 - sx][..., None]
    dst[y0:y1, x0:x1] = dst[y0:y1, x0:x1] * (1 - s) + np.array(tint, np.float32) * s

def lift(dst, a, x, y, k=1.0):
    """Two shadows, as paper casts: a soft one far, a tight one at the edge."""
    drop_shadow(dst, a, x, y, int(5 * k), int(8 * k), 6.5 * k, 0.24)
    drop_shadow(dst, a, x, y, int(1 * k), int(2 * k), 1.6 * k, 0.22)

def grain(img, seed, amount=1.3):
    rng = np.random.default_rng(seed)
    n = rng.normal(0, 1, img.shape[:2]).astype(np.float32)
    return img + (cv2.GaussianBlur(n, (0, 0), 0.7) * 2.2 * amount)[..., None]

def font(size, bold=False):
    from PIL import ImageFont
    for f in (("consolab.ttf" if bold else "consola.ttf"), "cour.ttf"):
        try:
            return ImageFont.truetype("C:/Windows/Fonts/" + f, size)
        except Exception:
            pass
    return ImageFont.load_default()

def text(img, xy, s, size=20, fill=(48, 52, 50), bold=False, anchor="la"):
    """Draw text on a BGR float page with PIL; returns the page."""
    from PIL import Image, ImageDraw
    pil = Image.fromarray(np.clip(img[..., ::-1], 0, 255).astype(np.uint8))
    ImageDraw.Draw(pil).text(xy, s, font=font(size, bold), fill=tuple(fill[::-1]), anchor=anchor)
    return np.asarray(pil)[..., ::-1].astype(np.float32).copy()

def pretty(name):
    return name.replace("-", " ").capitalize()


# ---------------------------------------------------------------- torn

def torn_piece(p, ctx, halo_p=(3.0, 9.0), halo_b=(2.0, 4.5), fibres=1.0, tone=None):
    rgb = p.rgba[..., :3].astype(np.float32)
    if tone is not None:
        rgb = tone(rgb)
    halo = halo_b if p.kind == "building" else halo_p
    return tear.tear(rgb, p.core, seed_of(ctx["name"], "torn", p.name, p.idx), halo=halo, fibres=fibres)

def draw_torn(pieces, ctx, canvas, shadow=True, tone=None):
    for p in pieces:
        rgb, a = torn_piece(p, ctx, tone=tone)
        x, y = p.x - 36, p.y - 36
        if shadow:
            lift(canvas, a, x, y)
        paste(canvas, rgb, a, x, y)
    return canvas

TORN_HALO = {   # torn-wide: the white margin about twice as wide (plants 6..24 px, building 4..13 px), a few more fibres
    "torn": dict(halo_p=(3.0, 9.0), halo_b=(2.0, 4.5), fibres=1.0),
    "torn-wide": dict(halo_p=(6.0, 18.0), halo_b=(4.0, 9.0), fibres=1.3)}

# ---------------------------------------------------------------- scissor

# ---------------------------------------------------------------- scissor

def _facets(core, eps, rng, jitter, S=3):
    """Polygon facets round a mask: a line cut by scissors is straight between short changes of angle,
    with the odd small step where the blade was reopened. Returns a supersampled filled mask (uint8 0/255)."""
    h, w = core.shape
    big = cv2.resize(core * 255, (w * S, h * S), interpolation=cv2.INTER_LINEAR)
    cnts, hier = cv2.findContours((big > 127).astype(np.uint8), cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    out = np.zeros((h * S, w * S), np.uint8)
    if hier is None:
        return out
    for i, c in enumerate(cnts):
        if len(c) < 6:
            continue
        ap = cv2.approxPolyDP(c, eps * S, True).reshape(-1, 2).astype(np.float32)
        if len(ap) < 3:
            continue
        ap += rng.normal(0, jitter * S, ap.shape).astype(np.float32)
        # a re-bite: split a few long edges and set the middle a hair off the line
        pts = []
        for j in range(len(ap)):
            a0, a1 = ap[j], ap[(j + 1) % len(ap)]
            pts.append(a0)
            L = np.linalg.norm(a1 - a0)
            if L > 14 * S and rng.random() < 0.22:
                t = rng.uniform(0.35, 0.65)
                nrm = np.array([-(a1 - a0)[1], (a1 - a0)[0]]) / (L + 1e-6)
                m = a0 + (a1 - a0) * t + nrm * rng.uniform(-1.4, 1.4) * S
                pts += [m, m + (a1 - a0) / L * 0.8 * S]
        poly = np.array(pts, np.int32).reshape(-1, 1, 2)
        hole = hier[0][i][3] >= 0
        cv2.fillPoly(out, [poly], 0 if hole else 255)
    return out

def scissor_piece(p, ctx, tone=None):
    """The picture cut with scissors: straight facets, a thin white border. Returns (rgb, alpha, x, y)."""
    rng = np.random.default_rng(seed_of(ctx["name"], "scissor", p.name, p.idx))
    S = 3
    b = 5.0 if p.kind == "building" else 7.0
    pad = int(b) + 6
    core = cv2.copyMakeBorder(p.core, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=0)
    eps_in, eps_out = (2.4, 3.2) if p.kind == "building" else (4.2, 5.0)
    inner = _facets(core, eps_in, rng, 0.35, S)
    wide = cv2.dilate(core, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (int(2 * b) | 1, int(2 * b) | 1)))
    outer = _facets(wide, eps_out, rng, 0.55, S)
    a_in = cv2.resize(inner, (core.shape[1], core.shape[0]), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    a_out = cv2.resize(outer, (core.shape[1], core.shape[0]), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    rgb = cv2.copyMakeBorder(p.rgba[..., :3], pad, pad, pad, pad, cv2.BORDER_REPLICATE).astype(np.float32)
    if tone is not None:
        rgb = tone(rgb)
    white = np.array([240, 245, 247], np.float32) * (0.985 + 0.012 * np.random.default_rng(3).normal(0, 1, a_in.shape).astype(np.float32))[..., None]
    col = rgb * a_in[..., None] + white * (1 - a_in[..., None])
    return col, a_out, p.x - pad, p.y - pad

# ---------------------------------------------------------------- strips and riso (dropped by ruling, kept as single ids)

# ---------------------------------------------------------------- strips

STRIPS = [  # (y0, y1 as page fractions, x0, x1 as page fractions, BGR colour): muted stock, light, so the plants keep the page
    (0.20, 0.42, -0.1, 1.1, (178, 192, 180)), (0.37, 0.60, -0.1, 0.80, (150, 178, 199)), (0.55, 0.80, 0.18, 1.1, (200, 205, 190))]

def strip_layers(ctx, canvas, rgb_tone=None):
    H, W = ctx["H"], ctx["W"]
    rng = np.random.default_rng(ctx["seed"] + 77)
    for k, (f0, f1, g0, g1, col) in enumerate(STRIPS):
        sd = k + 1
        y0 = int(H * f0 + rng.uniform(-0.012, 0.012) * H); y1 = int(H * f1 + rng.uniform(-0.012, 0.012) * H)
        x0 = int(W * g0); x1 = int(W * g1)
        core = np.zeros((H + 160, W + 160), np.uint8)
        core[max(0, y0 + 80):max(0, y1 + 80), max(0, x0 + 80):max(0, x1 + 80)] = 1
        base = np.empty((H + 160, W + 160, 3), np.float32); base[:] = np.array(col, np.float32)
        base += tear.fibre_grain(H + 160, W + 160, np.random.default_rng(sd))[..., None] * 2.2
        base += cv2.resize(np.random.default_rng(sd + 40).normal(0, 1, ((H + 160) // 60, (W + 160) // 60)).astype(np.float32), (W + 160, H + 160), interpolation=cv2.INTER_CUBIC)[..., None] * 3
        rgb, a = tear.tear(base, core, seed_of(ctx["name"], "strip", k), halo=(2.5, 9.0), fibres=1.0, pad=36)
        rgb, a = rgb[36 + 80:-36 - 80, 36 + 80:-36 - 80], a[36 + 80:-36 - 80, 36 + 80:-36 - 80]
        rgb = cv2.copyMakeBorder(rgb, 0, 0, 0, 0, cv2.BORDER_REPLICATE)
        lift(canvas, a, 0, 0, 0.7)
        paste(canvas, rgb, a, 0, 0)

@style("strips", "Layered torn strips", "Torn paper strips of muted stock behind torn pieces.")
def s_strips(pieces, ctx):
    canvas = ground(ctx)
    strip_layers(ctx, canvas)
    draw_torn(pieces, ctx, canvas)
    return grain(canvas, ctx["seed"] + 9, 0.8)

# ---------------------------------------------------------------- riso

INK1 = np.array([64, 78, 40], np.float32)      # BGR of a deep green (40, 78, 64)
INK2 = np.array([58, 88, 226], np.float32)     # BGR of a warm vermilion (226, 88, 58)

def halftone(cov, angle, pitch, ox=0, oy=0):
    h, w = cov.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    xx, yy = xx - ox, yy - oy
    t = np.deg2rad(angle)
    u = (xx * np.cos(t) + yy * np.sin(t)) / pitch
    v = (-xx * np.sin(t) + yy * np.cos(t)) / pitch
    thr = 1 - ((np.cos(2 * np.pi * u) + np.cos(2 * np.pi * v)) / 4 + 0.5)
    return np.clip((cov - thr) / 0.14 + 0.5, 0, 1)

@style("riso", "Riso duotone", "Two-ink halftone, a little out of register, on paper.")
def s_riso(pieces, ctx):
    paper = ground(ctx)
    flat = paper.copy()
    draw_torn(pieces, ctx, flat, shadow=False)          # the print: pieces with their torn white edge, no shadow
    H, W = flat.shape[:2]
    f = np.clip(flat, 0, 255) / 255
    L = 0.114 * f[..., 0] + 0.587 * f[..., 1] + 0.299 * f[..., 2]
    mx, mn = f.max(2), f.min(2)
    sat = (mx - mn) / (mx + 1e-6)
    pl = 0.114 * (paper[..., 0] / 255) + 0.587 * (paper[..., 1] / 255) + 0.299 * (paper[..., 2] / 255)
    c1 = np.clip(((pl - L) - 0.05) / 0.75, 0, 1) ** 0.85
    warm = np.clip((f[..., 2] - 0.55 * f[..., 1] - 0.25 * f[..., 0]) * 2.4, 0, 1) * np.clip((sat - 0.10) / 0.25, 0, 1)
    c2 = np.clip(warm * 1.15, 0, 1)
    pitch = 9.0 * ctx["W"] / 2160
    d1 = halftone(c1, 45, pitch)
    c2s = np.roll(np.roll(c2, -3, 0), 4, 1)                               # second drum: out of register
    d2 = halftone(c2s, 15, pitch * 1.08, 4, -3)
    rng = np.random.default_rng(ctx["seed"] + 21)
    speck = (cv2.GaussianBlur(rng.normal(0, 1, (H, W)).astype(np.float32), (0, 0), 0.9) * 2.2 > 1.7)
    dens = 0.93 - 0.18 * cv2.resize(rng.random((H // 90 + 2, W // 90 + 2)).astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC)
    d1 = d1 * dens * (~speck); d2 = d2 * dens * (~speck)
    out = paper * (1 - d1[..., None] * (1 - INK1 / 255)) * (1 - d2[..., None] * (1 - INK2 / 255) * 0.92)
    return grain(out, ctx["seed"] + 9, 1.0)

# ---------------------------------------------------------------- grid layer

def ruled(ctx, canvas, major, minor_alpha=0.0, col=(92, 104, 98), alpha=0.2):
    H, W = canvas.shape[:2]
    c = np.array(col, np.float32)
    for x in range(0, W, major):
        canvas[:, x:x + 1] = canvas[:, x:x + 1] * (1 - alpha) + c * alpha
    for y in range(0, H, major):
        canvas[y:y + 1, :] = canvas[y:y + 1, :] * (1 - alpha) + c * alpha

def grid_overlay(canvas, pieces, ctx):
    """A ruled module over everything, a fine lattice over the building, register marks, grid references, one gold dimension line."""
    W, H = ctx["W"], ctx["H"]
    M = 108
    b = next(p for p in pieces if p.kind == "building")
    bh, bw = b.core.shape
    lat = np.zeros((H, W), np.float32)
    m27 = M // 4
    for x in range(b.x - b.x % m27, b.x + bw + m27, m27):
        if 0 <= x < W: lat[max(0, b.y):b.y + bh, x] = 1
    for y in range(b.y - b.y % m27, b.y + bh + m27, m27):
        if 0 <= y < H: lat[y, max(0, b.x):b.x + bw] = 1
    lat = cv2.GaussianBlur(lat, (0, 0), 0.6) * 0.30
    canvas = canvas * (1 - lat[..., None]) + np.array([60, 66, 62], np.float32) * lat[..., None]
    ruled(ctx, canvas, M, alpha=0.20)
    ink = np.array([62, 70, 66], np.float32)
    for x in range(M, W, M):
        for y in range(M, H, M):
            cv2.line(canvas, (x - 7, y), (x + 7, y), tuple(float(v) for v in ink), 1, cv2.LINE_AA)
            cv2.line(canvas, (x, y - 7), (x, y + 7), tuple(float(v) for v in ink), 1, cv2.LINE_AA)
    for i, x in enumerate(range(M, W, M)):
        canvas = text(canvas, (x, 34), "ABCDEFGHIJKLMNOPQRST"[i % 20], 17, (88, 96, 92), anchor="mm")
    for j, y in enumerate(range(M, H, M)):
        canvas = text(canvas, (34, y), str(j + 1), 17, (88, 96, 92), anchor="mm")
    gx = b.x - 46
    gold = (112, 181, 212)
    cv2.line(canvas, (gx, b.y), (gx, b.y + bh), gold, 2, cv2.LINE_AA)
    for yy in (b.y, b.y + bh):
        cv2.line(canvas, (gx - 9, yy), (gx + 9, yy), gold, 2, cv2.LINE_AA)
    return canvas

# ---------------------------------------------------------------- plate layer

PLATE_INK = (46, 52, 50)

def plate_ground(ctx):
    """Graph paper: a fine 18 px rule, a heavier one every fifth."""
    W, H = ctx["W"], ctx["H"]
    canvas = np.empty((H, W, 3), np.float32); canvas[:] = np.array([232, 238, 240], np.float32)
    canvas += tear.fibre_grain(H, W, np.random.default_rng(ctx["seed"] + 3))[..., None] * 1.0
    m1, m5 = 18, 90
    grid_minor = np.array([205, 212, 210], np.float32); grid_major = np.array([172, 182, 180], np.float32)
    for x in range(0, W, m1):
        a, c = (0.9, grid_major) if x % m5 == 0 else (0.55, grid_minor)
        canvas[:, x] = canvas[:, x] * (1 - a) + c * a
    for y in range(0, H, m1):
        a, c = (0.9, grid_major) if y % m5 == 0 else (0.55, grid_minor)
        canvas[y, :] = canvas[y, :] * (1 - a) + c * a
    return canvas

def plate_cut(p, ctx, tone=None):
    """The plate's own edge: a crisp cut with a hairline keyline. Returns (rgb, alpha, x, y)."""
    rng = np.random.default_rng(seed_of(ctx["name"], "plate", p.name, p.idx))
    pad = 8
    core = cv2.copyMakeBorder(p.core, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=0)
    S = 3
    inner = _facets(core, 1.6, rng, 0.2, S)
    wide = cv2.dilate(core, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))
    outer = _facets(wide, 2.2, rng, 0.3, S)
    sz = (core.shape[1], core.shape[0])
    a_in = cv2.resize(inner, sz, interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    a_out = cv2.resize(outer, sz, interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    key = np.clip(a_out - cv2.erode(a_out, np.ones((3, 3), np.uint8)), 0, 1)      # a hairline on the cut
    rgb = cv2.copyMakeBorder(p.rgba[..., :3], pad, pad, pad, pad, cv2.BORDER_REPLICATE).astype(np.float32)
    if tone is not None:
        rgb = tone(rgb)
    white = np.array([242, 246, 247], np.float32)
    col = rgb * a_in[..., None] + white * (1 - a_in[..., None])
    col = col * (1 - key[..., None] * 0.8) + np.array(PLATE_INK, np.float32) * key[..., None] * 0.8
    return col, a_out, p.x - pad, p.y - pad

def plate_marks(canvas, pieces, ctx):
    """Numbered leaders off each plant, a frame, a title and a legend in the free band at the foot."""
    W, H = ctx["W"], ctx["H"]
    ink = PLATE_INK
    labels = []
    for p in pieces:
        if p.kind == "plant":
            ys, xs = np.nonzero(p.core)
            if len(ys):
                labels.append((p, p.x + int(xs.max()), p.y + int(ys.min())))
    n = 0
    names = []
    for p, ex, ey in labels:
        n += 1
        names.append((n, p.name))
        cx, cy = min(W - 70, ex + 34), max(70, ey - 30)
        cv2.line(canvas, (ex, ey), (cx - 14, cy + 6), ink, 1, cv2.LINE_AA)
        cv2.circle(canvas, (cx, cy), 15, (242, 246, 247), -1, cv2.LINE_AA)
        cv2.circle(canvas, (cx, cy), 15, ink, 1, cv2.LINE_AA)
        canvas = text(canvas, (cx, cy), str(n), 16, ink, anchor="mm")
    fx0, fx1, fy0, fy1 = 40, W - 40, 40, H - 40
    cv2.rectangle(canvas, (fx0, fy0), (fx1, fy1), ink, 1, cv2.LINE_AA)
    canvas = text(canvas, (fx0 + 22, fy0 + 20), "PLATE 1", 22, ink, bold=True)
    canvas = text(canvas, (fx0 + 22, fy0 + 50), "Six bays, planted", 18, (88, 96, 92))
    ly = fy1 - 40 - 26 * ((len(names) + 2) // 3)
    cv2.line(canvas, (fx0 + 22, ly - 14), (fx1 - 22, ly - 14), ink, 1, cv2.LINE_AA)
    for i, (k, nm) in enumerate(names):
        col, row = i % 3, i // 3
        canvas = text(canvas, (fx0 + 22 + col * ((fx1 - fx0 - 44) // 3), ly + row * 26), f"{k:>2}  {pretty(nm)}", 18, ink)
    return canvas

# ---------------------------------------------------------------- faded layer

def faded_tone(rgb):
    """An aged print: blacks lifted, saturation down, a warm cast, a trace of softness."""
    f = rgb / 255
    L = (0.114 * f[..., 0] + 0.587 * f[..., 1] + 0.299 * f[..., 2])[..., None]
    f = L + (f - L) * 0.52
    f = f * np.array([0.82, 0.95, 1.07], np.float32)              # BGR: less blue, a little red
    f = 0.19 + f * 0.70
    return cv2.GaussianBlur(np.clip(f, 0, 1) * 255, (0, 0), 0.55)

CAST = np.array([0.97, 0.985, 1.0], np.float32)

def faded_finish(canvas, ctx):
    """Dust on the print."""
    rng = np.random.default_rng(ctx["seed"] + 31)
    H, W = canvas.shape[:2]
    dust = (cv2.GaussianBlur(rng.normal(0, 1, (H, W)).astype(np.float32), (0, 0), 0.8) * 2.0 > 2.1).astype(np.float32)
    return canvas * (1 - 0.34 * dust[..., None]) + 0.34 * dust[..., None] * 240

# ---------------------------------------------------------------- the engine

EDGES = ("clean", "torn", "torn-wide", "scissor")
LAYERS = ("plate", "grid", "faded")
NATURAL_EDGE = {"plate": "plate-cut", "grid": "clean", "faded": "torn"}   # what a layer used alone brings with it
LABELS = {"clean": ("Clean cut (control)", "The tool's own cut: white margin, soft shadow."),
          "torn": ("Torn paper", "White fibrous deckle, lift shadow, paper grain."),
          "torn-wide": ("Wide torn paper", "The torn margin about twice as wide, so it reads at sheet size."),
          "scissor": ("Hand-scissor cut", "Straight facets, a thin white border, a hairline of shadow."),
          "plate": ("Specimen plate", "Graph paper, keylined cut-outs, numbered leaders and a legend."),
          "grid": ("Grid over growth", "A ruled module over the clean cut; a fine lattice where the building stands."),
          "faded": ("Faded print", "Torn paper on aged stock: lifted blacks, a warm cast, dust.")}

def parse(spec):
    """"torn-wide+plate", ["torn-wide", "plate"] or "torn" -> a list of ids, validated."""
    ids = spec.split("+") if isinstance(spec, str) else list(spec)
    ids = [i.strip() for i in ids if i.strip()]
    if not ids:
        raise ValueError("empty style")
    if len(ids) == 1 and (ids[0] in LABELS or ids[0] in ("strips", "riso")):
        return ids
    bad = [i for i in ids if i not in EDGES + LAYERS]
    if bad:
        raise ValueError(f"unknown or uncombinable style id {bad}; edges {EDGES}, layers {LAYERS}")
    if sum(i in EDGES for i in ids) > 1:
        raise ValueError(f"one edge treatment at a time: {ids}")
    if len(set(ids)) != len(ids):
        raise ValueError(f"repeated id: {ids}")
    return ids

def retone(rgba, tone):
    out = rgba.copy()
    out[..., :3] = np.clip(tone(rgba[..., :3].astype(np.float32)), 0, 255).astype(np.uint8)
    return out

def paint_piece(canvas, p, ctx, edge, tone):
    if edge == "clean":
        clean_over(canvas, p.rgba if tone is None else retone(p.rgba, tone), p.x, p.y)   # draws its own shadow
    elif edge in TORN_HALO:
        rgb, a = torn_piece(p, ctx, tone=tone, **TORN_HALO[edge])
        x, y = p.x - 36, p.y - 36
        lift(canvas, a, x, y)
        paste(canvas, rgb, a, x, y)
    elif edge == "scissor":
        col, a, x, y = scissor_piece(p, ctx, tone)
        drop_shadow(canvas, a, x, y, 2, 4, 3.2, 0.22)
        drop_shadow(canvas, a, x, y, 0, 1, 0.9, 0.2)
        paste(canvas, col, a, x, y)
    elif edge == "plate-cut":
        col, a, x, y = plate_cut(p, ctx, tone)
        drop_shadow(canvas, a, x, y, 1, 2, 1.8, 0.13)
        paste(canvas, col, a, x, y)

def compose_style(spec):
    ids = parse(spec)
    if len(ids) == 1 and ids[0] in ("strips", "riso"):
        return STYLES[ids[0]]["fn"]
    edges = [i for i in ids if i in EDGES]
    layers = [i for i in ids if i in LAYERS]
    edge = edges[0] if edges else NATURAL_EDGE[layers[0]]
    def fn(pieces, ctx):
        canvas = plate_ground(ctx) if "plate" in layers else ground(ctx)
        if "faded" in layers:
            canvas = canvas * CAST
        elif edge == "clean" and not layers:
            canvas = np.clip(canvas, 0, 255).astype(np.uint8).astype(np.float32)   # as the control always was
        tone = faded_tone if "faded" in layers else None
        for p in pieces:
            paint_piece(canvas, p, ctx, edge, tone)
        if "grid" in layers:
            canvas = grid_overlay(canvas, pieces, ctx)
        if "plate" in layers:
            canvas = plate_marks(canvas, pieces, ctx)
        if "faded" in layers:
            canvas = faded_finish(canvas, ctx)
        amount = 1.3 if "faded" in layers else 0.6 if "plate" in layers else 0.7 if "grid" in layers else (0.8 if edge != "clean" else 0)
        return grain(canvas, ctx["seed"] + 9, amount) if amount else canvas
    return fn

for _sid, (_label, _about) in LABELS.items():
    STYLES[_sid] = {"fn": compose_style([_sid]), "label": _label, "about": _about}

def resolve(spec):
    """The renderer for a recipe's "style" (one id, a list, or ids joined with +)."""
    return compose_style(spec)
