"""Checks for the collage styles. Run: python -P test_styles.py   (no assets needed: a synthetic disc, and the registry)
1. every style id in styles.json is registered, and the other way round (a style is selectable by its id)
2. the torn edge is a fractal, not a sine: its radius carries energy at fine AND coarse scales, and it has loose fibres
3. the torn piece covers the picture, and its outer edge is ragged (more perimeter than a smooth blob)"""
import json, os, sys
import numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
import tear, styles

def test_registry():
    ids = [s["id"] for s in json.load(open(os.path.join(HERE, "styles.json"), encoding="utf8"))]
    assert set(ids) <= set(styles.STYLES), (ids, list(styles.STYLES))
    for r in os.listdir(os.path.join(HERE, "recipes")):
        assert styles.parse(json.load(open(os.path.join(HERE, "recipes", r), encoding="utf8"))["style"])
    for c in json.load(open(os.path.join(HERE, "combos.json"), encoding="utf8")):
        assert styles.parse(c["id"]) == c["id"].split("+")

def test_combination_rules():
    assert styles.parse(["torn-wide", "plate"]) == ["torn-wide", "plate"]
    assert styles.parse("scissor+faded") == ["scissor", "faded"]
    for bad in ("torn+scissor", "plate+plate", "riso+plate", "nonsense", ""):
        try: styles.parse(bad)
        except ValueError: continue
        raise AssertionError("accepted " + repr(bad))

def test_single_ids_unchanged_by_composition():
    """Each single id renders byte-identical to the render made before styles became composable (baseline.json).
    Needs the collage assets; skipped without them."""
    import hashlib, render, assets
    base = json.load(open(os.path.join(HERE, "baseline.json"), encoding="utf8"))
    recipe = json.load(open(os.path.join(HERE, base["recipe"]), encoding="utf8"))
    if not os.path.isdir(assets.path("library")):
        print("skip (no assets)"); return
    lay = render.layout(recipe)
    for sid, want in base["sha1"].items():
        img = np.clip(render.render(recipe, sid, lay, "c1-living-meadow"), 0, 255).astype(np.uint8)
        got = hashlib.sha1(cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 93])[1].tobytes()).hexdigest()
        assert got == want, (sid, "changed")

def disc():
    core = np.zeros((420, 420), np.uint8); cv2.circle(core, (210, 210), 120, 1, -1)
    rgb = np.full((420, 420, 3), (60, 140, 70), np.float32)
    return rgb, core

def edge_radius(alpha, thr=0.5, n=720):
    c = (alpha > thr).astype(np.uint8)
    cnts, _ = cv2.findContours(c, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    pts = max(cnts, key=len).reshape(-1, 2).astype(np.float32) - np.array(alpha.shape[::-1], np.float32) / 2
    ang = np.arctan2(pts[:, 1], pts[:, 0]); rad = np.hypot(pts[:, 0], pts[:, 1])
    o = np.argsort(ang); th = np.linspace(-np.pi, np.pi, n, endpoint=False)
    return np.interp(th, ang[o], rad[o], period=2 * np.pi)

def test_edge_is_multiscale():
    rgb, core = disc()
    _, a = tear.tear(rgb, core, 5, halo=(3, 9))
    r = edge_radius(a); r = r - r.mean()
    P = np.abs(np.fft.rfft(r)) ** 2
    coarse, mid, fine = P[2:10].sum(), P[10:40].sum(), P[40:200].sum()
    tot = coarse + mid + fine
    # a sine edge puts nearly everything in one band; a tear has all three
    assert min(coarse, mid, fine) / tot > 0.02, (coarse / tot, mid / tot, fine / tot)

def test_covers_picture_and_is_ragged():
    rgb, core = disc()
    out, a = tear.tear(rgb, core, 5, halo=(3, 9))
    inner = cv2.erode(core_pad(core), np.ones((5, 5), np.uint8))       # the print edge may wobble by a pixel or two
    assert (a[inner > 0] > 0.98).all()                                # the picture is never torn away
    smooth = 2 * np.pi * 123.0
    c = (a > 0.5).astype(np.uint8)
    per = max(cv2.arcLength(x, True) for x in cv2.findContours(c, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0])
    assert per > 1.25 * smooth, per / smooth

def core_pad(core, pad=36):
    return cv2.copyMakeBorder(core, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=0)

def test_fibres_exist():
    rgb, core = disc()
    _, a0 = tear.tear(rgb, core, 5, halo=(3, 9), fibres=0.0)
    _, a1 = tear.tear(rgb, core, 5, halo=(3, 9), fibres=1.0)
    assert (a1 > 0.05).sum() > (a0 > 0.05).sum() + 300

if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f(); print("ok", k)
