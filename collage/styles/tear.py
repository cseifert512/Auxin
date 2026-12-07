"""A physical model of a torn paper edge, for the collage styles. Nothing generated: OpenCV and a noise field.

What a real tear does, and what this does about it:
  1. The line meanders at every scale (a fractal, not a sine): a sum of octaves from ~90 px down to ~1 px.
  2. The printed layer peels off and shows the paper's white core. That core is a band of uneven width:
     almost none where the tear stays on the print side, wide lobes where it wandered into the sheet.
  3. The outer edge of the core is ragged and soft, and loose fibres stand out of it, curved, mostly along
     the direction the tear travelled.
  4. The print's own edge is feathered: ink flakes off, so it whitens in the last pixel or two.
  5. The core is lighter than the sheet and carries fibre grain, a faint darker line under the print edge.
All of it comes from the silhouette's signed distance field, so any shape tears the same way.
"""
import numpy as np, cv2

PAPER_BGR = np.array([229, 238, 242], np.float32)      # the core: warm white, a little under the sheet

def fbm(h, w, rng, scales, amps):
    """Unit-ish noise with energy at several scales. scale = feature size in px."""
    out = np.zeros((h, w), np.float32)
    for s, a in zip(scales, amps):
        if s >= 4:
            g = rng.normal(0, 1, (max(2, h // s + 2), max(2, w // s + 2))).astype(np.float32)
            n = cv2.resize(g, (w, h), interpolation=cv2.INTER_CUBIC)
        else:
            n = cv2.GaussianBlur(rng.normal(0, 1, (h, w)).astype(np.float32), (0, 0), max(0.5, s / 2.2))
            n /= max(n.std(), 1e-6)
        out += a * n
    return out / np.sqrt(sum(a * a for a in amps))

def signed_distance(core):
    """Positive outside the shape, negative inside, in px."""
    c = (core > 0).astype(np.uint8)
    out = cv2.distanceTransform(1 - c, cv2.DIST_L2, 5)
    inn = cv2.distanceTransform(c, cv2.DIST_L2, 5)
    return cv2.GaussianBlur(out - inn, (0, 0), 0.8)

def fibre_grain(h, w, rng):
    """Paper fibre texture: noise smeared along two crossed directions, chosen by a slow field."""
    n = rng.normal(0, 1, (h, w)).astype(np.float32)
    a = cv2.GaussianBlur(n, (0, 0), sigmaX=3.2, sigmaY=0.6)
    b = cv2.GaussianBlur(n, (0, 0), sigmaX=0.6, sigmaY=3.2)
    sel = cv2.resize(rng.random((max(2, h // 30 + 2), max(2, w // 30 + 2))).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC)
    f = a * sel + b * (1 - sel)
    return f / max(f.std(), 1e-6) * 0.6 + cv2.GaussianBlur(n, (0, 0), 0.7) / 0.4 * 0.25

def tear(rgb, core, seed, halo=(3.0, 9.0), fibres=1.0, pad=36):
    """Tear paper round `core`.

    rgb   float32 BGR picture, same size as core
    core  uint8 0/1 mask of the picture (the plant's own silhouette)
    halo  (minimum, extra) width in px of the white core round the picture
    Returns (rgb, alpha) float32, both padded by `pad` px: alpha 0..1 is the whole torn piece."""
    rng = np.random.default_rng(seed)
    rgb = cv2.copyMakeBorder(rgb, pad, pad, pad, pad, cv2.BORDER_REPLICATE)
    core = cv2.copyMakeBorder(core, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=0)
    h, w = core.shape
    sd = signed_distance(core)
    # the print edge wanders a little (about one pixel at every scale)
    sd_p = sd - 0.85 * fbm(h, w, rng, (22, 9, 4, 2), (1, .7, .5, .35))
    # width of the white core: lobes where the tear wandered into the sheet
    lobe = np.clip(0.5 + 0.55 * fbm(h, w, rng, (110, 46, 20), (1, .8, .5)), 0, 1)
    lobe = lobe ** 1.6
    wd = halo[0] + halo[1] * lobe
    rag = 2.4 * fbm(h, w, rng, (28, 13, 6, 3, 1.5), (.6, 1, .9, .7, .5))
    outer = sd - (wd + rag)                       # < 0 inside the torn piece
    a_edge = np.clip(0.5 - outer / 1.5, 0, 1)     # soft, not a hard cut
    print_a = np.clip(0.5 - sd_p / 0.9, 0, 1)

    # loose fibres: curved hairs leaving the outer edge along the outward normal
    gx = cv2.Sobel(cv2.GaussianBlur(sd, (0, 0), 1.6), cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(cv2.GaussianBlur(sd, (0, 0), 1.6), cv2.CV_32F, 0, 1, ksize=3)
    gn = np.sqrt(gx * gx + gy * gy) + 1e-6
    gx, gy = gx / gn, gy / gn
    band = np.abs(outer) < 0.9
    ys, xs = np.nonzero(band)
    fib = np.zeros((h, w), np.uint8)
    if len(ys):
        n = int(len(ys) * 0.075 * fibres)
        pick = rng.choice(len(ys), size=min(n, len(ys)), replace=False)
        for i in pick:
            y, x = int(ys[i]), int(xs[i])
            ang = rng.normal(0, 0.55)
            dx, dy = gx[y, x], gy[y, x]
            ca, sa = np.cos(ang), np.sin(ang)
            dx, dy = dx * ca - dy * sa, dx * sa + dy * ca
            L = float(np.clip(np.exp(rng.normal(np.log(5.5), 0.55)), 2, 18))
            bend = rng.normal(0, 0.35)
            p0 = np.array([x - dx * 1.5, y - dy * 1.5])
            p1 = p0 + np.array([dx, dy]) * L * 0.55 + np.array([-dy, dx]) * bend * L * 0.35
            p2 = p0 + np.array([dx, dy]) * L + np.array([-dy, dx]) * bend * L * 0.9
            pts = np.array([p0, p1, p2], np.float32).round().astype(np.int32)
            v = int(rng.uniform(70, 175))
            cv2.polylines(fib, [pts.reshape(-1, 1, 2)], False, v, 1, cv2.LINE_AA)
    fib = fib.astype(np.float32) / 255
    # powdery fuzz beyond the edge: sparse, soft, never a solid halo
    fuzz = np.clip(1 - (outer - 0.5) / 3.2, 0, 1) * (outer > -0.5) * np.clip((fbm(h, w, rng, (2, 1.2), (1, 1)) - 0.9) * 0.9, 0, 1) * 0.55
    alpha = np.clip(np.maximum.reduce([a_edge, print_a, fib * (outer > -1.6), fuzz]), 0, 1)

    # the core's colour: lighter outward, a thin shade under the print, fibre grain, a few darker flecks
    t = np.clip(sd / np.maximum(wd + rag, 1), 0, 1)
    grain = fibre_grain(h, w, rng)
    shade = 0.935 + 0.075 * t - 0.05 * np.exp(-np.clip(sd, 0, 9) / 1.6) * (sd > 0)
    paper = PAPER_BGR[None, None, :] * (shade + 0.028 * grain)[..., None]
    fleck = (fbm(h, w, rng, (2, 1), (1, 1)) > 2.35)[..., None]
    paper = np.where(fleck, paper * 0.88, paper)
    # the print's own edge flakes: whitens in the last 2 px, unevenly
    flake = np.clip(1 - np.clip(-sd_p, 0, 4) / (1.4 + 1.8 * np.clip(0.5 + 0.5 * fbm(h, w, rng, (5, 2.5), (1, .7)), 0, 1)), 0, 1) ** 1.3
    rgbp = rgb * (1 - 0.6 * flake[..., None]) + paper * 0.6 * flake[..., None]
    out = rgbp * print_a[..., None] + paper * (1 - print_a[..., None])
    return out.astype(np.float32), alpha.astype(np.float32)
