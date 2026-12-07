"""Render one collage recipe in a chosen collage style.

  python -P render.py <recipe.json> --style torn          one style  -> out/<recipe>/torn.jpg
  python -P render.py <recipe.json> --all                  every style + the labelled sheet for that recipe
  python -P render.py <recipe.json>                        the style named in the recipe's "style" key (default "clean")

A recipe is the collage tool's own file (see ../compose.py) plus one optional key, "style": a style id from styles.json.
The layout (what sits where, the crop, the scale) is worked out once from the recipe, so every style shows the same crop.
Assets are read from the collage tool's working folder (assets.py) and never written to."""
import json, os, sys, hashlib
import numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
import assets
from compose import paper_ground          # the tool's own paper (pure function)
from cutout import torn as clean_tear     # the tool's own clean margin

def seed_of(*parts):
    return int(hashlib.sha1("|".join(map(str, parts)).encode()).hexdigest()[:8], 16)

class Piece:
    """One cut piece at final scale: its clean RGBA (margin included, as the tool makes it), the picture's own
    silhouette, and where it sits on the final page."""
    def __init__(self, name, kind, layer, rgba, core, x, y, idx):
        self.name, self.kind, self.layer, self.rgba, self.core, self.x, self.y, self.idx = name, kind, layer, rgba, core, x, y, idx

def _xform(a, s, rot, flip, inter):
    if flip:
        a = a[:, ::-1]
    a = cv2.resize(np.ascontiguousarray(a), None, fx=s, fy=s, interpolation=inter)
    if rot:
        h, w = a.shape[:2]
        M = cv2.getRotationMatrix2D((w / 2, h), rot, 1)
        c, sn = abs(M[0, 0]), abs(M[0, 1])
        nw, nh = int(h * sn + w * c), int(h * c + w * sn)
        M[0, 2] += nw / 2 - w / 2; M[1, 2] += nh - h
        a = cv2.warpAffine(a, M, (nw, nh), flags=cv2.INTER_LINEAR, borderValue=0)
    return a

def layout(recipe):
    """Pieces in drawing order, the page size and the credits: the same arrangement compose.py makes."""
    b, marks = assets.building(recipe["building"])
    byname = {m["name"]: m for m in marks["marks"]}
    H, W = b.shape[:2]
    m = (b[..., 3] > 8).astype(np.uint8)
    ys, xs = np.nonzero(m)
    bh = ys.max() - ys.min()
    seed, margin = recipe.get("seed", 4), recipe.get("margin", 6)
    paper = clean_tear(m, b[..., :3], margin, seed)
    PAPER = np.array([241, 244, 245], np.float32)
    al = b[..., 3:4].astype(np.float32) / 255
    rgb = b[..., :3].astype(np.float32) * al + PAPER * (1 - al)
    cut = np.dstack([rgb, cv2.GaussianBlur(paper.astype(np.float32), (0, 0), 0.7) * 255]).astype(np.uint8)
    raw = []   # (name, kind, layer, rgba, core, ox, oy), scale 1
    py, px = np.nonzero(cut[..., 3] > 8)
    raw.append(("building", "building", "building", cut[py.min():py.max() + 1, px.min():px.max() + 1],
                m[py.min():py.max() + 1, px.min():px.max() + 1], int(px.min()), int(py.min())))
    credits = {"building": {"snapshot": marks["snapshot"], "variant": marks["variant"]}, "plants": []}
    for it in recipe["items"]:
        a, meta = assets.plant(it["asset"])
        credits["plants"].append({"asset": it["asset"], "credit": meta["credit"], "licence": meta["licence"]})
        core = assets.core_mask(a)
        s = it.get("height", 0.4) * bh / a.shape[0]
        inter = cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC
        a2 = _xform(a, s, it.get("rot", 0), it.get("flip"), inter)
        c2 = _xform(core, s, it.get("rot", 0), it.get("flip"), cv2.INTER_LINEAR)
        at = it["at"]
        if isinstance(at, str):
            mem, end = at.split(":")
            x, y = byname[mem][end][:2]
        else:
            x, y = at[0] * W, at[1] * H
        h, w = a2.shape[:2]
        anc = it.get("anchor", "bottom")
        ox = int(x - w / 2 + it.get("dx", 0) * bh)
        oy = int((y - h if anc == "bottom" else y if anc == "top" else y - h / 2) + it.get("dy", 0) * bh)
        raw.append((it["asset"], "plant", it.get("layer", "front"), a2, c2, ox, oy))
    # drawing order: back plants, the building, front plants
    order = [r for r in raw[1:] if r[2] == "back"] + [raw[0]] + [r for r in raw[1:] if r[2] != "back"]
    # the crop: the inked extent plus padding, to the recipe's aspect, as compose.py does
    x0 = min(r[5] for r in order); y0 = min(r[6] for r in order)
    x1 = max(r[5] + r[3].shape[1] for r in order); y1 = max(r[6] + r[3].shape[0] for r in order)
    ax, ay = recipe.get("aspect") or (4, 5)
    pad = recipe.get("pad", 0.1)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    cw, ch = (x1 - x0) * (1 + 2 * pad), (y1 - y0) * (1 + 2 * pad)
    if cw / ch < ax / ay: cw = ch * ax / ay
    else: ch = cw * ay / ax
    out_w = recipe.get("out_w", 2160)
    S = out_w / cw
    OW, OH = out_w, int(round(out_w * ay / ax))
    X0, Y0 = cx - cw / 2, cy - ch / 2
    pieces = []
    for i, (name, kind, layer, rgba, core, ox, oy) in enumerate(order):
        h, w = rgba.shape[:2]
        nw, nh = max(1, int(round(w * S))), max(1, int(round(h * S)))
        rg = cv2.resize(rgba, (nw, nh), interpolation=cv2.INTER_CUBIC if S > 1 else cv2.INTER_AREA)
        cr = (cv2.resize(core.astype(np.uint8) * 255, (nw, nh), interpolation=cv2.INTER_LINEAR) > 127).astype(np.uint8)
        pieces.append(Piece(name, kind, layer, rg, cr, int(round((ox - X0) * S)), int(round((oy - Y0) * S)), i))
    return {"pieces": pieces, "W": OW, "H": OH, "S": S, "credits": credits, "scale1": (X0, Y0, S)}

def render(recipe, style_id, lay=None, name="recipe"):
    import styles
    lay = lay or layout(recipe)
    ctx = {"W": lay["W"], "H": lay["H"], "seed": recipe.get("seed", 4), "paper": np.array(recipe.get("paper", [236, 233, 226]), np.float32)[::-1],
           "name": name, "S": lay["S"]}
    return styles.resolve(style_id)(lay["pieces"], ctx)

def listed(fname):
    """The style ids (or combinations) in styles.json / combos.json."""
    return [e["id"] for e in json.load(open(os.path.join(HERE, fname), encoding="utf8"))]

def main():
    import argparse, styles
    ap = argparse.ArgumentParser()
    ap.add_argument("recipe")
    ap.add_argument("--style", help='one id or a combination, e.g. "torn-wide+plate"')
    ap.add_argument("--all", action="store_true", help="every style in styles.json")
    ap.add_argument("--combos", action="store_true", help="every combination in combos.json")
    ap.add_argument("--out", default=os.path.join(HERE, "out"))
    a = ap.parse_args()
    recipe = json.load(open(a.recipe, encoding="utf8"))
    name = os.path.splitext(os.path.basename(a.recipe))[0]
    d = os.path.join(a.out, name); os.makedirs(d, exist_ok=True)
    lay = layout(recipe)
    if a.all: specs = listed("styles.json")
    elif a.combos: specs = listed("combos.json")
    else: specs = [a.style or recipe.get("style", "clean")]
    for spec in specs:
        sid = "+".join(styles.parse(spec))
        img = render(recipe, spec, lay, name)
        p = os.path.join(d, sid + ".jpg")
        cv2.imwrite(p, np.clip(img, 0, 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 93])
        print(p)
    json.dump(lay["credits"], open(os.path.join(d, "credits.json"), "w", encoding="utf8"), indent=2)

if __name__ == "__main__":
    main()
