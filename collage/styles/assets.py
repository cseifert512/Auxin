"""Where the cut-outs and building renders are read from, and how a piece is split into picture and paper.

The library, the building renders and the textures are not in git (public repository), so they are read from the
collage tool's own working folder. Point COLLAGE_ASSETS at another copy to use one. Nothing is ever written there."""
import json, os
import numpy as np, cv2

ASSETS = os.environ.get("COLLAGE_ASSETS", "C:/Users/danie/code/_worktrees/Auxin--feat-collage/collage")

def path(*p):
    return os.path.join(ASSETS, *p)

# the paper the cut-outs were made on (BGR): plants and the building cut differ by a few levels
PAPERS = [np.array([232, 238, 241], np.float32), np.array([241, 244, 245], np.float32)]

def core_mask(rgba, reach=24):
    """The picture alone: the cut-out's alpha minus the printed-white margin the clean cut carries round it.
    A margin pixel is paper-coloured and connected to the outside through paper-coloured pixels."""
    a = rgba[..., 3] > 128
    S = a.astype(np.uint8)
    bgr = rgba[..., :3].astype(np.float32)
    near = np.zeros(S.shape, bool)
    for p in PAPERS:
        near |= (np.abs(bgr - p).max(2) <= 17)
    dist_in = cv2.distanceTransform(S, cv2.DIST_L2, 5)
    cand = (near & a & (dist_in <= reach)).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(cand, 8)
    touch = np.unique(lab[(dist_in <= 1.6) & a & (cand > 0)])
    margin = np.isin(lab, touch[touch > 0])
    core = (a & ~margin).astype(np.uint8)
    core = cv2.morphologyEx(core, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(core, 8)
    keep = np.zeros(n, bool); keep[1:] = st[1:, cv2.CC_STAT_AREA] >= 24
    return keep[lab].astype(np.uint8)

def plant(name):
    a = cv2.imread(path("library", name + ".png"), cv2.IMREAD_UNCHANGED)
    meta = json.load(open(path("library", name + ".json"), encoding="utf8"))
    return a, meta

def building(name):
    """The render's own RGBA (no margin) and its marks; the clean cut, which the control style uses, is made by compose.py."""
    b = cv2.imread(path("out", name + ".png"), cv2.IMREAD_UNCHANGED)
    marks = json.load(open(path("out", name + ".json"), encoding="utf8"))
    return b, marks
