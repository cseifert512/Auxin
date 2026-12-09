"""The land of the hollow study and everything set out on it, without Blender.

One height function h(x, y) (Site.fields), and the layout it is graded to: the pool, the seep, the
runnel, the overflow and the bog with its swale; the deck (one ribbon of varying width); the garden's
paths, the sun circle, the hide and the benches. Everything is set out from design.json's crown
centre c and its piers. Bearings are anticlockwise from +X about c unless they say about pc.

    python land.py [--design=<design.json>]      prints spot heights and path gradients, as a check

The garden is set out for one of two settings (SETTINGS), chosen by the design's pier count: the eight-pier room of
design.json in an open field (the default, what the committed data files hold), and the six-bay radial of the website
(releases/six-bay-radial-v3) in a pocket of a city block, whose boundary polygon the garden is fitted inside.
"""
import json
import math
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
DESIGN = REPO / "design.json"
G = lambda x, y: np.array([x, y], float)  # noqa: E731

WL = -0.45  # the pool's water level
BASIN_WL = -0.05  # the seep basin's water
DECK_Z = -0.05  # the deck's top beside the pool
GARDEN_R = 22.0
PATH_W = 1.5
BOG_D = 0.20  # the bog's floor below the ground around it, before hummocks and pools
MAX_GRADE = 0.05  # step-free: no steeper than 1 in 20
END_LANDING = 0.8  # a path pinned at an end lies level for this last stretch (a gate's band of setts reaches 0.3 m in)

STEP = 0.25  # paths are sampled every STEP metres
BOARD_FROM = 0.5  # a channel is boards where its boardwalk share is this or more, bound gravel below it: one edge, no overlap
BOARD_RAMP = 1.5  # where gravel meets a boardwalk's end the boards ease to the gravel's height over this much or more,
BOARD_HOLD = 0.4  # the ground stays at the boards' height this far in under their end (more than one 0.25 m grid cell)
BOARD_GRADE = 1.0 / 15.0  # and no steeper than this, so that the walking surface runs on unbroken (to 1 cm)
R_PATH = 4.0  # no gravel centreline bends tighter
SEAT_N = 5  # strakes in a seat's ribbon
SEAT_W = SEAT_N * 0.098 - 0.008  # its depth, 0.482 m
SEAT_H = 0.435  # seat height at the ribbon's middle: the front edge is 0.45 with the tilt
RAMP_L = 2.5  # a ribbon rises over two opposite arcs this long: radius 3.70 m (its inner strakes on a 3.3 m curve, 3.3 m)
TILT = 4.0  # degrees the seat falls toward its back
EDDY_R_IN = 3.3  # the eddy ribbon's centreline at its tightest (front edge 3.06 m)
EDDY_R_OUT = 7.0  # and where it peels off the channel
EDDY_L1 = 9.0  # metres over which its plan radius tightens from EDDY_R_OUT to EDDY_R_IN
EDDY_TURN = 290.0  # degrees the eddy ribbon turns from the path to its tip
SERP_R = 5.0  # the serpentine's tightest centreline radius
SERP_L = 11.5  # its length
BACK_TOP = 0.90  # a back's top above the floor at the crown of its tallest bay
KICK_IN = 0.20  # a seat's front edge overhangs its dark kick by this much
BERM_RUN = 1.1  # metres behind a seat's back edge over which its berm falls back into the planting
STRAKE_T = 0.035
GRAVEL_FILLET = 0.8  # the radius-like reach of the fillet where a place's gravel swells off a channel's
LEAF_L = 6.0  # the hide's leaf, tip to tip
ARCH_RISE = 2.0  # the hide's arches rise this far in their own planes
ARCH_PHI = (15.0, 70.0)  # their planes' tilt above the deck, lowest (behind the seat) to the brow
ARCH_N = 8
DECK_MORE = (0.3, 0.7, 1.1, 0.5)  # metres the deck's guides stand further back from the pool than 0.5 m, so that easing does not carry it over the water
DECK_EASE = 60  # samples (0.05 m) of the Gaussian that eases the deck's centreline
DECK_WAVE = (2.6, 13.35)  # the deck bench along the deck's outer edge, metres along its centreline
LEAD_K = 2.86  # a parting's lead, in multiples of its end offset: the two lines part at atan(2 / LEAD_K), 35 degrees
CEN_W, SIDE_W, LINK_W = 1.55, 1.3, 1.05  # gravel widths: the centre and north (the accessible route), west and east, the link
RUN_ON = 1.5  # metres a channel runs straight on past its lead before turning its own way
LEAD_PAST = 0.3  # the lead runs on this far past where the two channels' gravel parts
DECK_IN_TURN = 30.0
LINK_TURN = 25.0  # degrees the cross link leaves the deck turned from B3's radial, toward the north  # degrees the deck's first metre is turned from B1's radial, toward the south-east  # the deck bench along the deck's centreline, metres
EDGE_LEVEL = 0.10  # where the garden meets a boundary with no plot file, the ground stands this high, flat for the last metre
SETT_UP = 0.004  # a gate's setts stand this far proud of the pavement level they are laid to
EDGING_W, EDGING_UP = 0.30, 0.12  # the stone edging on a plot's edge: its width, and its top above the pavement
STRAKE_PITCH = 0.098  # a boardwalk's strakes lie this far apart across it (timber.PITCH: a strake and its gap)
BOARD_CLEAR = 0.008  # the ground stands at least this far under every board's top, on the web's grid too
BOARD_MARGIN = 0.36  # ...over the boards' footprint and this far beyond its sides, so that no grid cell straddling an edge lifts it
END_ZONE = 0.40  # at a board end the gravel beyond (and the ground under the boards' last stretch) is held near the boards' top
END_BEYOND = (0.0065, 0.009)  # ...the gravel beyond between these two distances under the boards' end top
END_UNDER = (0.008, 0.009)  # ...and the ground under the last END_ZONE of boards between these
SCRIBE_GAP = 0.008  # a branch's strakes are scribed to the edge of the boards they meet, this far off them (the boards' own gap)
TWIST_RUN = 1.5  # ...and each strake's end is laid to those boards' top there, easing back to its own run's level over this
DECK_EXIT, DECK_EXIT_GRADE = 0.5, 0.04  # a path leaving the deck sideways stays at the deck's level this far past its edge, then rises at 1 in 25 at most
GATE_KEEP = 1.5  # metres from the park's edge within which paths keep their old edge fall
JOIN_RELEASE = 1.5  # a branch running beside the channel it joins keeps that channel's level until their gravel is this far apart
PLACE_BLEND = 30.0  # a place over a path blends from the path's ground to its own level over this many times their difference
BERM_CLEAR = 0.4  # a seat's raised ground tapers out over this much before any path's edge
PROMENADE_TOP = 0.004  # the city's promenade floor as the website draws it (drawn_ground_q10), above the city floor
GATE_IN = 0.8  # metres a path runs straight in from its gate, square to nothing but its own heading, before it turns


def _plot(name):
    """A setting's plot in its city block (plot-<name>.json beside this file), or None."""
    p = HERE / f"plot-{name}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


PLOT_SIX = _plot("six")

# --- the two settings ------------------------------------------------------------------------------------------------
# Everything about the garden that is not read from the design: which bay is the way in, out, the link and the overflow;
# where the seep, the bog and the swale lie (bearings about c); the guide points of every channel; the places' anchors.
# "eight" is design.json's eight-pier room in an open field of radius GARDEN_R; "six" is the website's six-bay radial
# in its city pocket, fitted inside the boundary polygon. Plan coordinates, metres; bearings anticlockwise from +X.

SETTINGS = {
    "eight": {
        "name": "eight-pier room in an open field", "boundary": None, "bays": {"in": "B1", "out": "B5", "link": "B3", "overflow": "B8", "stones": "B6"},
        "hummock_b": 126.0, "ridge_b": 124.0, "bog_b": 212.0, "bog_r": 10.8, "swale": [(212, 13.0), (215, 16.5), (221, 20.0), (226, 23.5)],
        "fall": 0.02, "wood": 0.42, "deck_in_turn": DECK_IN_TURN, "link_turn": LINK_TURN, "deck_wave": DECK_WAVE, "wave_a0": (1.4, 1.81),
        "centre": [G(5.6, -28.0), G(5.3, -25.0), G(4.95, -21.5), G(4.75, -18.5), G(4.6, -15.6), G(3.4, -12.6)], "centre_sigma": 1.1,
        "stem_near": G(5.3, -25.4),
        "north": [G(1.75, 9.9), G(0.75, 12.6), G(-0.9, 15.2), G(-2.35, 17.9), G(-3.55, 20.6), G(-5.0, 23.5), G(-6.3, 27.0)], "K": G(-2.3, 17.8),
        "west_near": G(5.3, -25.4), "west": [G(0.9, -17.2), G(-3.6, -13.0), G(-7.4, -9.4), G(-9.6, -6.6), G(-11.6, -3.6), G(-13.7, -0.2), G(-14.4, 2.6),
                                             G(-12.6, 5.6), G(-9.4, 7.0), G(-6.6, 7.6), G(-4.6, 9.4)],
        "east_near": G(4.9, -20.4), "east": [G(8.1, -9.6), G(8.9, -6.4), G(10.0, -3.6), G(11.5, -1.0), G(12.2, 1.6), G(11.9, 4.0), G(10.4, 6.6), G(7.8, 8.8)],
        "east_into": -0.5, "link": [G(7.6, -1.2)], "link_into": G(11.6, 6.0), "link_lead": 6.0,
        "eddy_peel": G(12.0, -0.6), "serp_chord": (0.93, -0.37), "serp_from_K": 2.6, "serp_lobe": 3.2,
        "hide_near": G(-8.9, -8.9), "hide_to": G(-14.7, -8.4), "stones_target": G(2.0, 2.6), "stones_join": G(-5.8, 8.6),
        "bog_pools": ((-1.8, 0.4, 0.9), (0.7, -0.8, 0.7), (2.2, -0.3, 0.55)),
    },
    "six": {
        "name": "six-bay radial in its city pocket", "bays": {"in": "B1", "out": "B4", "link": "B2", "overflow": "B6", "stones": "B5"},
        "threshold_eye": (-0.78, -19.8),  # the website's camera at the main gate: the view to the front bay is kept open from here
        # the plot in its city block (plot-six.json, copied from the website's setting-out): the park edge, its gates
        "boundary": PLOT_SIX["edge"]["polyline"] if PLOT_SIX else [(-29, 9), (-20, 22), (14, 24), (23, 14), (21, -6), (12, -19), (5, -27), (-14, -23), (-26, -9), (-30, -1)],
        "plot": PLOT_SIX,
        "hummock_b": 140.0, "ridge_b": 146.0, "bog_b": 212.0, "bog_r": 10.8, "swale": [(212, 13.0), (215, 15.4)],
        "fall": 0.006, "wood": 0.30, "deck_in_turn": 0.0, "link_turn": 55.0, "deck_wave": (6.7, 12.1), "swell_out": 1.0, "wave_a0": (0.5, 1.21),
        # the stem comes in through the main gate and runs straight up the website camera's walk (x -0.8) to the deck at B1
        "centre": [G(-0.78, -19.8), G(-0.84, -17.8), G(-0.88, -15.0), G(-0.62, -12.0)], "centre_sigma": 0.9,
        "stem_near": G(-0.84, -17.9),
        "north": [G(-0.45, 9.6), G(-1.3, 13.0), G(-2.15, 16.2)], "K": G(-0.95, 11.4),
        "west_near": G(-0.84, -17.9), "west": [G(-4.4, -10.5), G(-6.6, -8.4), G(-9.0, -6.5), G(-11.0, -4.0), G(-13.5, -0.2), G(-14.4, 2.6),
                                             G(-12.6, 5.6), G(-9.4, 6.6), G(-6.6, 7.4), G(-4.0, 9.0)], "west_lead": 4.6,
        "east_near": G(-0.88, -15.7), "east": [G(3.8, -7.0), G(6.5, -5.1), G(8.4, -3.0), G(9.6, -0.4), G(10.3, 2.2), G(10.1, 4.6), G(9.0, 6.9), G(7.2, 8.0), G(5.0, 8.7)],
        "east_into": 4.6, "lead_give": True, "link": [G(7.4, -0.6)], "link_into": G(9.7, 6.4), "link_lead": 8.0,
        "eddy_peel": G(10.0, 0.3), "serp_chord": (0.99, -0.12), "serp_from_K": 2.8, "serp_lobe": 2.2, "serp_l": 11.5,
        # the two spurs to the side gates, each leaving its channel downstream like a side stream
        "spurs": {"west_gate": {"gate": "west", "host": "west", "near": G(-3.9, -11.4), "guides": [G(-10.6, -9.6), G(-13.2, -11.7)], "approach": (-0.88, -0.47), "lead": 5.0},
                  "east_gate": {"gate": "east", "host": "east", "near": G(3.6, -7.4), "guides": [G(12.6, -4.5), G(16.6, -4.5), G(19.4, -3.9)], "approach": (0.985, -0.17)}},
        "hide_near": G(-10.8, -4.4), "hide_to": G(-16.3, -4.3), "stones_target": G(2.0, 2.6), "stones_join": G(-5.8, 8.4),
        "bog_pools": ((-1.8, 0.4, 0.9), (0.7, -0.8, 0.7), (2.2, -0.3, 0.55)),
    },
}


def setting_for(design):
    """The setting a design is set out in: by its pier count, unless the design names one."""
    room = design["rooms"][0]
    return design.get("hollow_setting") or ("six" if len(room["piers"]) == 6 else "eight")


def polygon_sdf(x, y, poly):
    """Signed distance to a closed polygon's edge: positive inside."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    P = np.asarray(poly, float)
    d, _, _ = to_polyline(x, y, np.vstack([P, P[:1]]))
    return np.where(inside_polygon(x, y, P), d, -d)


def _unit(v):
    v = np.asarray(v, float)
    return v / max(float(np.linalg.norm(v)), 1e-12)


def _ease(pts, sigma, step=STEP):
    """A Gaussian easing of a polyline, its ends and their headings kept (odd reflection)."""
    k = max(sigma / step, 0.5)
    half = min(int(3 * k), len(pts) - 2)
    ker = np.exp(-0.5 * (np.arange(-half, half + 1) / k) ** 2)
    ker /= ker.sum()
    ext = np.vstack([2 * pts[0] - pts[half:0:-1], pts, 2 * pts[-1] - pts[-2:-half - 2:-1]])
    return np.column_stack([np.convolve(ext[:, j], ker, mode="valid") for j in range(2)])


def curvature(pts, step=None):
    """Signed curvature (1/m, positive turning left) at each sample of a polyline."""
    pts = np.asarray(pts, float)
    s = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(pts, axis=0).T))])
    x1, y1 = np.gradient(pts[:, 0], s), np.gradient(pts[:, 1], s)
    x2, y2 = np.gradient(x1, s), np.gradient(y1, s)
    return (x1 * y2 - y1 * x2) / np.maximum((x1 * x1 + y1 * y1) ** 1.5, 1e-12)


def _runs(mask):
    out, cur = [], []
    for i, m in enumerate(mask):
        if m:
            cur.append(i)
        elif cur:
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


def _close(mask, gap, grow):
    """Fill gaps shorter than `gap` samples between runs of True, then grow every run by `grow` samples each way."""
    m = np.asarray(mask, bool).copy()
    rs = _runs(m)
    for a, b in zip(rs[:-1], rs[1:]):
        if b[0] - a[-1] - 1 < gap:
            m[a[-1]:b[0]] = True
    out = m.copy()
    for r in _runs(m):
        out[max(r[0] - grow, 0):r[-1] + grow + 1] = True
    return out


def _grade(level, s, a=None, b=None):
    """A path's levels made step-free (no steeper than MAX_GRADE) and eased (no sudden change of grade), its two ends
    held where they were asked to be."""
    lev = np.asarray(level, float).copy()
    step = MAX_GRADE * float(np.mean(np.diff(s)))
    k = 1.0 / float(np.mean(np.diff(s)))
    ker = np.exp(-0.5 * (np.arange(-int(3 * k), int(3 * k) + 1) / k) ** 2)
    ker /= ker.sum()

    def clamp(v):
        for _ in range(4):
            for i in range(1, len(v)):
                v[i] = np.clip(v[i], v[i - 1] - step, v[i - 1] + step)
            for i in range(len(v) - 2, -1, -1):
                v[i] = np.clip(v[i], v[i + 1] - step, v[i + 1] + step)
        return v
    for _ in range(3):
        lev = clamp(lev)
        lev = np.convolve(np.pad(lev, len(ker) // 2, mode="edge"), ker, mode="valid")
        if a is not None:
            lev += (a - lev[0]) * (1 - smooth(0.0, 3.0, s))
        if b is not None:
            lev += (b - lev[-1]) * (1 - smooth(0.0, 3.0, s[-1] - s))
    lev = clamp(lev)
    # the ends where they were asked to be, exactly (a gate's setts, the deck): the clamp alone lets an end float off
    # its mark where the way must climb or fall to it faster than its two passes settle; pinned, and the grade carried
    # back from each pinned end
    flat = s >= s[-1] - END_LANDING  # a level landing at a pinned end: across a gate's setts to their inner edge, or onto the deck
    if b is not None:
        lev[flat] = b
        for i in range(len(lev) - 2, -1, -1):
            lev[i] = np.clip(lev[i], lev[i + 1] - step, lev[i + 1] + step)
    if a is not None:
        lev[s <= END_LANDING] = a
        for i in range(1, len(lev)):
            lev[i] = np.clip(lev[i], lev[i - 1] - step, lev[i - 1] + step)
    return lev


def two_arc(x, L=RAMP_L, H=SEAT_H):
    """Rise over a run L made of two opposite circular arcs of the same radius, ((L/2)^2 + (H/2)^2) / H."""
    x = np.clip(np.asarray(x, float), 0.0, L)
    R = ((L / 2) ** 2 + (H / 2) ** 2) / H
    return np.where(x <= L / 2, R - np.sqrt(np.maximum(R * R - x * x, 0.0)), H - (R - np.sqrt(np.maximum(R * R - (L - x) ** 2, 0.0))))


def seat_profile(s, a, b, H=SEAT_H, L=RAMP_L, sink_end=0.0, L_down=None):
    """A seat's height along its ribbon: rising from the floor at a over L, level, and down again to the floor (or
    sink_end below it) at b, over L_down (L if not given)."""
    s = np.asarray(s, float)
    up = two_arc(s - a, L, H)
    down = two_arc(b - s, L_down or L, H + sink_end) - sink_end
    return np.minimum(up, down)


# --- small numeric helpers -------------------------------------------------------


def smooth(e0, e1, x):
    t = np.clip((np.asarray(x, float) - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b * (1.0 - h) + a * h - k * h * (1.0 - h)


def smax(a, b, k):
    return -smin(-a, -b, k)


def wrap(a):
    return (a + np.pi) % (2.0 * np.pi) - np.pi


def window(theta, a0_deg, a1_deg, soft_deg=15.0):
    """1 inside the bearing range a0..a1 (degrees, anticlockwise), easing to 0 over `soft_deg`."""
    mid, half = math.radians((a0_deg + a1_deg) / 2.0), math.radians((a1_deg - a0_deg) / 2.0)
    off = np.abs(wrap(theta - mid))
    soft = math.radians(soft_deg)
    return 1.0 - smooth(half - soft / 2.0, half + soft / 2.0, off)


def bump(x):
    x = np.asarray(x, float)
    return np.where(np.abs(x) < 1.0, 0.5 + 0.5 * np.cos(np.pi * np.clip(x, -1, 1)), 0.0)


def polar(origin, bearing_deg, r):
    a = math.radians(bearing_deg)
    return np.array([origin[0] + r * math.cos(a), origin[1] + r * math.sin(a)])


def catmull(points, per=12):
    """A smooth polyline through control points."""
    p = [np.asarray(points[0]) * 2 - np.asarray(points[1])] + [np.asarray(q, float) for q in points] + [np.asarray(points[-1]) * 2 - np.asarray(points[-2])]
    out = []
    for i in range(1, len(p) - 2):
        p0, p1, p2, p3 = p[i - 1], p[i], p[i + 1], p[i + 2]
        for k in range(per):
            t = k / per
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(p[-2])
    return np.array(out)


def resample(pts, step):
    seg = np.hypot(*(pts[1:] - pts[:-1]).T)
    cum = np.concatenate([[0.0], np.cumsum(seg)])
    s = np.linspace(0.0, cum[-1], max(int(cum[-1] / step), 2) + 1)
    return np.stack([np.interp(s, cum, pts[:, 0]), np.interp(s, cum, pts[:, 1])], -1), s


def to_polyline(x, y, pts, reach=None):
    """Distance from each (x, y) to a polyline, where along it (0..1 by length) the nearest point is, and
    which side: positive to the left of the direction of travel. Points further than `reach` from its box get inf."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    best = np.full(x.shape, np.inf)
    where = np.zeros(x.shape)
    side = np.zeros(x.shape)
    if reach is not None:
        lo, hi = pts.min(0) - reach, pts.max(0) + reach
        near = (x >= lo[0]) & (x <= hi[0]) & (y >= lo[1]) & (y <= hi[1])
        if not near.any():
            return best, where, side
    a, b = pts[:-1], pts[1:]
    ab = b - a
    seg = np.hypot(ab[:, 0], ab[:, 1])
    cum = np.concatenate([[0.0], np.cumsum(seg)])
    for i in range(len(a)):
        apx, apy = x - a[i, 0], y - a[i, 1]
        u = np.clip((apx * ab[i, 0] + apy * ab[i, 1]) / max(seg[i] ** 2, 1e-12), 0.0, 1.0)
        dx, dy = apx - u * ab[i, 0], apy - u * ab[i, 1]
        d2 = dx * dx + dy * dy
        m = d2 < best
        best[m] = d2[m]
        where[m] = (cum[i] + u[m] * seg[i]) / cum[-1]
        side[m] = (ab[i, 0] * apy[m] - ab[i, 1] * apx[m]) / max(seg[i], 1e-12)
    return np.sqrt(best), where, side


def along(pts, t):
    """The point and unit direction at fraction t (by length) of a polyline."""
    seg = np.hypot(*(pts[1:] - pts[:-1]).T)
    cum = np.concatenate([[0.0], np.cumsum(seg)])
    s = float(np.clip(t, 0.0, 1.0)) * cum[-1]
    i = min(int(np.searchsorted(cum, s, side="right")) - 1, len(seg) - 1)
    u = (s - cum[i]) / max(seg[i], 1e-12)
    d = (pts[i + 1] - pts[i]) / max(seg[i], 1e-12)
    return pts[i] + u * (pts[i + 1] - pts[i]), d


def ripple(x, y, scale=1.0, seed=0.0):
    """A cheap smooth noise, about -1..1, from a few crossed sines."""
    x, y = np.asarray(x, float) / scale, np.asarray(y, float) / scale
    return (np.sin(1.7 * x + 0.3 + seed) * np.cos(1.3 * y + 1.1 + seed) * 0.5 + np.sin(0.9 * x - 1.6 * y + 2.0 + seed) * 0.3 + np.cos(2.3 * x + 1.9 * y + seed * 1.7) * 0.2)


def inside_polygon(x, y, poly):
    """Vectorised even-odd test."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    poly = np.asarray(poly, float)
    inside = np.zeros(x.shape, bool)
    j = len(poly) - 1
    for i in range(len(poly)):
        xi, yi, xj, yj = poly[i, 0], poly[i, 1], poly[j, 0], poly[j, 1]
        cross = ((yi > y) != (yj > y)) & (x < (xj - xi) * (y - yi) / ((yj - yi) + 1e-12) + xi)
        inside ^= cross
        j = i
    return inside


def polygon_area(poly):
    p = np.asarray(poly, float)
    return 0.5 * abs(np.dot(p[:, 0], np.roll(p[:, 1], 1)) - np.dot(p[:, 1], np.roll(p[:, 0], 1)))


# --- the site --------------------------------------------------------------------


class Site:
    """The lie of the land and the layout on it."""

    def __init__(self, design, setting=None):
        room = design["rooms"][0]
        self.setting = setting or setting_for(design)
        self.S = S = SETTINGS[self.setting]
        self.boundary = None if S["boundary"] is None else np.array(S["boundary"], float)
        self.plot = S.get("plot")
        self.gates = {}
        if self.plot:  # the park edge every 0.5 m with the pavement's level along it, and the gates through it
            self.edge_lev = np.array(self.plot["edge"]["level_m"], float)
            self._edge_ring = np.vstack([self.boundary, self.boundary[:1]])
            self._edge_s = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(self._edge_ring, axis=0).T))])
            for g in self.plot["gates"]:
                self.gates[g["name"]] = dict(g, centre=np.array(g["centre"], float), out=_unit(np.array(g["travel_out"], float)))
            self.edge_kind = self._edge_kinds()
        self.deck_wave_s = S["deck_wave"]
        self.c = c = np.array(room["crown"]["centre_m"][:2], float)
        self.crown_z = room["crown"]["height_m"]
        self.piers = {p["id"].split(".")[-1]: np.array(p["position_m"][:2], float) for p in room["piers"]}
        self.P = np.array(list(self.piers.values()))
        full = {p["id"]: np.array(p["position_m"][:2], float) for p in room["piers"]}
        self.bay_mid = {b["id"].split(".")[-1]: (full[b["from"]] + full[b["to"]]) / 2.0 for b in room["bays"]}
        self.bay = {role: self.bay_mid[b] for role, b in S["bays"].items()}  # by role: in, out, link, overflow, stones
        self.pc = c + np.array([0.35, -0.35])
        self.hummock = polar(c, S["hummock_b"], 4.5)
        self.basin = polar(c, S["hummock_b"], 3.7)
        self.to_c = (c - self.hummock) / np.linalg.norm(c - self.hummock)
        self.lat = np.array([-self.to_c[1], self.to_c[0]])
        self.ridge_end = polar(c, S["ridge_b"], 8.3)
        self.pocket = self.pc + np.array([-0.45, 0.1])
        # the bog: an irregular hollow drawn out to the south-west, and the wet swale beyond it
        self.bog_axis = np.array([math.cos(math.radians(S["bog_b"])), math.sin(math.radians(S["bog_b"]))])
        self.bog = polar(c, S["bog_b"], S["bog_r"])
        self.bog_a, self.bog_b = 4.6, 3.2
        self.swale = catmull([polar(c, b, r) for b, r in S["swale"]], 8)
        # the runnel: an S from the seep basin to the pool's north-west shore, and a little way on under water
        start, end = self.basin.copy(), polar(self.pc, 135, 1.35)
        d = (end - start) / np.linalg.norm(end - start)
        n = np.array([-d[1], d[0]])
        length = np.linalg.norm(end - start)
        ts = np.linspace(0.0, 1.0 + 0.4 / length, 80)
        self.runnel = np.array([start + d * length * t + n * 0.42 * math.sin(2 * math.pi * min(t, 1.0)) * (min(t, 1.0) ** 0.6) for t in ts])
        self.runnel_main = 1.0 / ts[-1]  # the fraction of the polyline on land
        self.runnel_steps = [0.33, 0.55, 0.77]  # where it drops 5-8 cm over a stone (fractions of the land part)
        # the overflow: from the pool's south-west shore out through bay B8 to the bog's inner end
        shore = polar(self.pc, 225, self.pool_r(math.radians(225)))
        inside = polar(self.pc, 225, self.pool_r(math.radians(225)) - 0.5)
        b8 = self.bay["overflow"]
        bog_in = self.bog - self.bog_axis * (self.bog_a - 0.9)
        self.overflow = catmull([inside, shore, (shore + b8) / 2.0 + np.array([0.15, -0.35]), b8, bog_in], 10)
        self.overflow_shore = float(to_polyline(np.array([shore[0]]), np.array([shore[1]]), self.overflow)[1][0])
        self._deck()
        self._runnel_profile()
        self._bog_patches()
        self._garden()

    # --- the pool -----------------------------------------------------------------

    @staticmethod
    def pool_r(theta):
        return 1.95 + 0.45 * np.cos(theta - math.radians(310)) + 0.22 * np.cos(2 * theta - math.radians(80)) + 0.10 * np.cos(3 * theta + math.radians(20))

    def waterline_r(self, theta):
        """How far from pc the water's edge lies: inside the outline by the bank, further on the beach."""
        return self.pool_r(theta) - 0.22 - 0.34 * window(theta, -100, -10, 20)

    # --- the deck: one ribbon of varying width ----------------------------------------

    def _deck(self):
        c = self.c
        b1, b5 = self.bay["in"], self.bay["out"]
        u1, u5 = (b1 - c) / np.linalg.norm(b1 - c), (b5 - c) / np.linalg.norm(b5 - c)
        ref = lambda th, more=0.0: polar(self.pc, th, float(self.waterline_r(math.radians(th))) + 0.5 + 0.75 + more)  # noqa: E731  inner edge 0.5 back
        a = math.radians(self.S["deck_in_turn"])  # the deck comes in to B1 from the south-south-east, the way the centre channel arrives
        v1 = np.array([u1[0] * math.cos(a) - u1[1] * math.sin(a), u1[0] * math.sin(a) + u1[1] * math.cos(a)])
        ctrl = [b1 + 1.4 * v1, b1, ref(-75, DECK_MORE[0]), ref(-38, DECK_MORE[1]), ref(0, DECK_MORE[2]), ref(36, DECK_MORE[3]), b5, b5 + 1.2 * u5]
        walk, _ = resample(catmull(ctrl, 24), 0.05)
        # one smooth line: the pool's lobes would otherwise put kinks in it
        k = DECK_EASE
        kern = np.exp(-0.5 * (np.arange(-3 * k, 3 * k + 1) / k) ** 2)
        kern /= kern.sum()
        sm = np.stack([np.convolve(np.pad(walk[:, i], 3 * k, mode="reflect", reflect_type="odd"), kern, mode="valid") for i in (0, 1)], -1)
        self.walk, self.walk_s = resample(sm, 0.05)
        th = np.degrees(np.arctan2(self.walk[:, 1] - self.pc[1], self.walk[:, 0] - self.pc[0]))
        mid = (self.walk_s > 3.0) & (self.walk_s < self.walk_s[-1] - 3.0)
        self.s_swell = float(self.walk_s[mid][np.argmin(np.abs(th[mid] - 2.0))])
        s = self.walk_s
        # separate half-widths: the outline is asymmetric, 1.6 m at the bays swelling to 3.6 m beside the pool
        self.hw_in = 0.8 + 0.2 * bump((s - self.s_swell) / 2.6)
        self.hw_out = 0.8 + self.S.get("swell_out", 1.8) * bump((s - self.s_swell - 0.5) / 6.0) ** 0.85  # broad enough that its edge bends no tighter than 3.5 m
        L = s[-1]
        s_down = float(s[np.argmin(np.abs(th - (-70)) + 100 * (s > L / 2))])
        s_up = float(s[np.argmin(np.abs(th - 48) + 100 * (s < L / 2))])
        ease = lambda f: 0.5 - 0.5 * np.cos(np.pi * np.clip(f, 0, 1))  # noqa: E731
        self.deck_level = np.where(s < s_down, 0.10 + (DECK_Z - 0.10) * ease(s / s_down),
                                   np.where(s > s_up, DECK_Z + (0.10 - DECK_Z) * ease((s - s_up) / (L - s_up)), DECK_Z))
        b3 = self.bay["link"]
        outer =self.walk - np.stack([-np.gradient(self.walk[:, 1]), np.gradient(self.walk[:, 0])], -1) / np.hypot(np.gradient(self.walk[:, 0]), np.gradient(self.walk[:, 1]))[:, None] * self.hw_out[:, None]
        j = int(np.argmin(np.hypot(*(outer - b3).T)))
        self.spur_s, self.spur_at = float(s[j]), outer[j]
        # the outer edge as one eased line, with its own normal toward the pool: the deck's outer five strakes follow
        # it the whole way and lift from it into the bench
        tg = _ease(np.gradient(self.walk, axis=0), 0.3, 0.05)
        tg /= np.linalg.norm(tg, axis=1)[:, None]
        nl = np.stack([-tg[:, 1], tg[:, 0]], -1)
        oe = _ease(self.walk - nl * self.hw_out[:, None], 0.6, 0.05)
        t2 = np.gradient(oe, axis=0)
        t2 /= np.linalg.norm(t2, axis=1)[:, None]
        self.deck_oe, self.deck_oe_n = oe, np.stack([-t2[:, 1], t2[:, 0]], -1)

    def deck_frame(self, s):
        """Centreline point, left normal (toward the pool), half widths in and out, level at s metres along."""
        i = int(np.clip(np.searchsorted(self.walk_s, s), 1, len(self.walk_s) - 1))
        d = self.walk[i] - self.walk[i - 1]
        d /= np.linalg.norm(d)
        f = (s - self.walk_s[i - 1]) / (self.walk_s[i] - self.walk_s[i - 1])
        p = self.walk[i - 1] + f * (self.walk[i] - self.walk[i - 1])
        return p, np.array([-d[1], d[0]]), float(np.interp(s, self.walk_s, self.hw_in)), float(np.interp(s, self.walk_s, self.hw_out)), float(np.interp(s, self.walk_s, self.deck_level))

    def deck_outline(self):
        left = [self.deck_frame(s) for s in self.walk_s[::4]]
        a = [p + n * hi for p, n, hi, ho, z in left]
        b = [p - n * ho for p, n, hi, ho, z in left]
        return np.array(a + b[::-1])

    def deck_out(self, x, y):
        """How far outside the deck's footprint each point is (0 inside), and the deck's level there."""
        d, t, side = to_polyline(x, y, self.walk, reach=3.0)
        s = t * self.walk_s[-1]
        hi, ho = np.interp(s, self.walk_s, self.hw_in), np.interp(s, self.walk_s, self.hw_out)
        out = np.maximum(np.maximum(side - hi, -side - ho), 0.0)
        ends = (t <= 0.0) | (t >= 1.0)
        out = np.where(ends, np.maximum(out, d - np.minimum(hi, ho)), out)
        return np.where(np.isfinite(d), out, np.inf), np.interp(s, self.walk_s, self.deck_level)

    # --- the runnel -------------------------------------------------------------------

    def runnel_hw(self, t):
        return 0.21 + 0.09 * np.sin(2 * np.pi * 2.2 * np.asarray(t) + 0.6)  # 0.25-0.6 m wide

    def _runnel_profile(self):
        """The bed follows the land as it falls, with three little steps; it never rises."""
        n = len(self.runnel)
        t = np.linspace(0.0, 1.0, n)
        g = self.fields(self.runnel[:, 0], self.runnel[:, 1], upto="base")["h"]
        length = float(np.sum(np.hypot(*(self.runnel[1:] - self.runnel[:-1]).T)))
        g = np.where(t * length < 0.35, BASIN_WL + 0.04, g)
        bed = np.minimum.accumulate(g - 0.06)
        bed[0] = min(bed[0], BASIN_WL - 0.01)
        bed = np.minimum.accumulate(bed)
        land = t <= self.runnel_main
        f = np.clip(t / self.runnel_main, 0, 1)
        end = WL - 0.03
        bed = np.where(land, bed + (end - bed[land][-1]) * smooth(0.75, 1.0, f), end - 0.15 * (t - self.runnel_main) / (1 - self.runnel_main))
        top = bed[0]
        drop = top - bed  # grows along the runnel
        total = drop[land][-1]
        steps = sum(smooth(k - 0.012, k + 0.012, f) for k in self.runnel_steps) / len(self.runnel_steps)
        a = min(0.2 / max(total, 1e-6), 0.8)  # three drops of about 6.5 cm
        drop = np.where(land, (1 - a) * drop + a * total * steps, drop)
        self.runnel_t, self.runnel_bed_z = t, top - drop

    def runnel_bed(self, t):
        return np.interp(t, self.runnel_t, self.runnel_bed_z)

    def overflow_bed(self, t):
        f = np.clip((t - self.overflow_shore) / (1.0 - self.overflow_shore), 0.0, 1.0)
        return -0.48 + (self.bog_floor_in - 0.04 + 0.48) * f

    # --- the bog ----------------------------------------------------------------------

    def bog_q(self, x, y):
        """Where a point lies in the bog's irregular outline: < 1 inside."""
        dx, dy = np.asarray(x) - self.bog[0], np.asarray(y) - self.bog[1]
        u = dx * self.bog_axis[0] + dy * self.bog_axis[1]
        v = -dx * self.bog_axis[1] + dy * self.bog_axis[0]
        phi = np.arctan2(v / self.bog_b, u / self.bog_a)
        q = np.hypot(u / self.bog_a, v / self.bog_b)
        return q / (1 + 0.13 * np.sin(3 * phi + 1.0) + 0.08 * np.sin(5 * phi + 2.3) + 0.05 * np.sin(7 * phi + 0.4))

    def _bog_patches(self):
        """Two or three small patches of open water among the hummocks."""
        self.bog_pools = []
        for along_m, across_m, r in self.S["bog_pools"]:
            p = self.bog + self.bog_axis * along_m + np.array([-self.bog_axis[1], self.bog_axis[0]]) * across_m
            self.bog_pools.append({"centre": p, "r": r, "level": -9.0})
        floor = self.fields(np.array([q["centre"][0] for q in self.bog_pools]), np.array([q["centre"][1] for q in self.bog_pools]), upto="deck")["h"]
        for q, z in zip(self.bog_pools, floor):
            q["level"] = float(z) + 0.09
        inner = self.bog - self.bog_axis * (self.bog_a - 0.9)
        self.bog_floor_in = float(self.fields(np.array([inner[0]]), np.array([inner[1]]), upto="prebog")["h"][0]) - BOG_D

    # --- the garden: one flow parting round the Bower ------------------------------------
    #
    # People move through the hollow as water moves round a boulder: one stream comes in from the south-south-east,
    # parts into three channels round the Bower and gathers again under the north trees before it leaves. Every
    # centreline is one smooth line: straight between guide points, then eased (a Gaussian, then again only where a bend
    # is still tighter than R_PATH). A channel leaves or joins another along it: it shares the other's centreline for a
    # metre and a half, then draws away as a parabola in the other's own frame, so that the two part (or meet) at under
    # 25 degrees with a pointed island of low planting between them. Widths breathe; where a channel crosses wet ground
    # it becomes a boardwalk on its own.

    def _garden(self):
        S = self.S
        self.paths, self.places, self.joins, self.moved, self.seat_specs, self.edging_spots = {}, {}, [], [], {}, []
        w0, wN = self.walk[0], self.walk[-1]
        d0, d1 = _unit(self.walk[1] - self.walk[0]), _unit(self.walk[-1] - self.walk[-2])
        # the centre channel: the stem (1.8 m) from the site's edge; the west channel parts from it first, the east
        # second, each at about 34 degrees, and the centre (1.55 m, the accessible route) runs on to the deck at B1
        cen = self._line(list(S["centre"]) + [w0 - d0 * 3.2, w0], sigma=S["centre_sigma"])
        s_w = float(np.argmin(np.hypot(*(cen - S["stem_near"]).T))) * STEP

        def cen_w(s, L):
            return 1.8 + (CEN_W - 1.8) * smooth(s_w + 4.0, s_w + 7.0, s)
        gate = EDGE_LEVEL if self.boundary is not None else None  # in a pocket the stem and the way out start and end at the pavement's level
        gate_in = self.gate_level("main") if "main" in self.gates else gate
        gate_out = self.gate_level("north") if "north" in self.gates else gate
        self._path("centre", cen, start_level=gate_in, end_level=float(self.deck_level[0]), width=cen_w)
        self.edging_spots.append(("centre", "end", "deck"))
        # the north channel: from the deck's end at B5 in one soft S north; the east channel runs into it first, the
        # west at the confluence K, and one path (1.8 m) leaves to the north
        north_g = list(S["north"])
        if "north" in self.gates:  # the way out ends square through the north gate
            gn = self.gates["north"]
            north_g += [gn["centre"] - gn["out"] * GATE_IN, gn["centre"]]
        nor = self._line([wN, wN + d1 * 0.9, wN + d1 * 2.6] + north_g, sigma=1.2)
        self.K = np.array(S["K"], float)
        sk = float(np.argmin(np.hypot(*(nor - self.K).T))) * STEP
        self.s_K = sk

        def nor_w(s, L):
            return CEN_W + (1.8 - CEN_W) * smooth(sk + 4.0, sk + 7.0, s)
        self._path("north", nor, start_level=float(self.deck_level[-1]), end_level=gate_out, width=nor_w)
        self.edging_spots.append(("north", "start", "deck"))
        # the west channel: peels off the stem, runs along the bog's edge on a boardwalk, swings wide to the west for the
        # long view back over the wet ground, comes in close at the seep ridge and meets the north channel at K
        wl = S.get("west_lead")  # a shorter lead into the north channel where the way out is short
        self._branch("west", "centre", S["west_near"], list(S["west"]),
                     "north", None, width=SIDE_W, into_s=sk + (wl or LEAD_K * (CEN_W / 2 + SIDE_W / 2 + LEAD_PAST)), lead=(None, wl))
        # the east channel: parts from the centre, passes close by the Bower's south-east side, swings out through the
        # tall grasses past the sun eddy, comes back in and runs into the north channel before K
        self._branch("east", "centre", S["east_near"], list(S["east"]), "north", None, width=SIDE_W, into_s=sk + S["east_into"])  # 4.6: with the west
        # the cross link: from the deck out through the link bay (B3 of eight, B2 of six), curving north into the east
        # channel like a tributary
        b3 = self.bay["link"]
        rad = _unit(b3 - self.c)
        a = math.radians(S["link_turn"])  # it leaves the deck's edge turned north of the bay's radial, already on its way to the east channel
        out_dir = np.array([rad[0] * math.cos(a) - rad[1] * math.sin(a), rad[0] * math.sin(a) + rad[1] * math.cos(a)])
        head = np.array([self.spur_at - out_dir * 0.25, self.spur_at + out_dir * 0.6])
        self._branch("link", None, head, list(S["link"]), "east", S["link_into"], width=LINK_W, start_level=float(DECK_Z), lead=(None, S["link_lead"]), run=(0.5, 0.5))
        self.edging_spots.append(("link", "start", "deck"))
        for name, sp in S.get("spurs", {}).items():  # to the side gates
            if sp["gate"] in self.gates:
                self._spur(name, sp["host"], sp["near"], sp["guides"], sp["gate"], approach=sp.get("approach"), lead_len=sp.get("lead", 5.0))
        self._eddy()
        self._confluence()
        self._hide()
        self._deck_wave()
        self._stones()
        if self.plot:
            self._edge_works()
        tip = lambda ch, at: next((j["tip"] for j in self.joins if j["channel"] == ch and j["at"] == at), None)  # noqa: E731
        self.moved = self._fitted(tip) if self.setting != "eight" else self._moved_eight(tip)
        for name, p in self.paths.items():  # timber edging rises out of the ground before every boardwalk
            for r in _runs(p["boardwalk"] >= BOARD_FROM):
                self.edging_spots.append((name, float(p["s"][r[0]]), "boardwalk"))
                self.edging_spots.append((name, float(p["s"][r[-1]]), "boardwalk"))
        self._spur_heads()
        self._deck_exits()
        self.board_ends = self._board_ends()
        self.board_strips = self._board_strips()
        if self._meet_boards():
            self.board_strips = self._board_strips()
        self._scribe()
        self.gate_setts = self._gate_setts() if self.plot else []

    def _board_ends(self):
        """Where bound gravel meets the end of a boardwalk: the boards eased down (or up) to the ground just beyond
        their end over BOARD_RAMP or more at no more than BOARD_GRADE, so that nobody meets an upstand across the way.
        Returns each end's step before and after (boards' top less the ground 0.1 m beyond the end)."""
        out = []
        for name, p in self.paths.items():
            bw, ss, lev = p["boardwalk"], p["s"], p["level"]
            for r in _runs(bw >= BOARD_FROM):
                for end, k, sgn in (("start", r[0], -1.0), ("end", r[-1], 1.0)):
                    s_e = float(ss[k])
                    pt, tg = p["points"][k], np.gradient(p["points"], axis=0)[k]
                    tg = tg / max(float(np.linalg.norm(tg)), 1e-9)
                    q = pt + tg * sgn * 0.15  # just beyond the boards, on the gravel (or the host's, at a spur's head)
                    before = float(lev[k]) - self.h1(*q)
                    step, total = before, 0.0
                    for _ in range(8):  # the ground just beyond leans on the boards' own first samples: settle it
                        if abs(step) <= 0.003:
                            break
                        total += step
                        run = max(BOARD_RAMP, abs(total) / BOARD_GRADE)
                        d_in = (ss - s_e) * -sgn  # how far in along the boards from this end
                        ease = np.where(d_in >= 0, 1 - smooth(0.0, run, d_in), 0.0)
                        lev = lev - step * ease
                        p["level"] = lev
                        step = float(lev[k]) - self.h1(*q)
                    after = step
                    after_grid = float(lev[k]) - self.h_grid(*(pt + tg * sgn * 0.05))
                    out.append({"path": name, "end": end, "at": [round(float(pt[0]), 2), round(float(pt[1]), 2)], "s": round(s_e, 2),
                                "step_before_m": round(before, 3), "step_after_m": round(after, 3), "step_on_grid_m": round(after_grid, 3),
                                "ramp_m": round(max(BOARD_RAMP, abs(before) / BOARD_GRADE), 2) if abs(before) > 0.003 else 0.0})
        # the deck's two ends, where its boards meet the gravel: measured
        for end, s_d, sgn in (("deck start", 0.0, -1.0), ("deck end", float(self.walk_s[-1]), 1.0)):
            pt, nn, hi, ho, z = self.deck_frame(s_d)
            tg = np.array([nn[1], -nn[0]])  # along the deck
            q = pt + tg * sgn * 0.1
            out.append({"path": "deck", "end": end, "at": [round(float(pt[0]), 2), round(float(pt[1]), 2)], "s": round(s_d, 2),
                        "step_before_m": round(z - self.h1(*q), 3), "step_after_m": round(z - self.h1(*q), 3),
                        "step_on_grid_m": round(z - self.h_grid(*(pt + tg * sgn * 0.05)), 3), "ramp_m": 0.0})
        return out

    def h_grid(self, x, y, spacing=0.25):
        """The ground as the website draws it: bilinear between the heights at the corners of layout.json's 0.25 m grid
        cell (its origin 2 m beyond the plot's corner), so a step hidden between samples shows."""
        lo = (self.boundary.min(0) - 2.0) if self.boundary is not None else (np.asarray(self.c) - 24.0)
        fx, fy = (x - lo[0]) / spacing, (y - lo[1]) / spacing
        i, j = np.floor(fx), np.floor(fy)
        u, v = fx - i, fy - j
        X = lo[0] + spacing * np.array([i, i + 1, i, i + 1])
        Y = lo[1] + spacing * np.array([j, j, j + 1, j + 1])
        H = self.heights(X, Y)
        return float(H[0] * (1 - u) * (1 - v) + H[1] * u * (1 - v) + H[2] * (1 - u) * v + H[3] * u * v)

    # ---- the pavement as the website draws it (plot.json's triangles), and the boards' own top ----

    def _pave_tris(self):
        if not hasattr(self, "_ptris"):
            pv = (self.plot or {}).get("pavement")
            if not pv:
                self._ptris = None
            else:
                V = np.asarray(pv["vertices"], float)
                T = np.asarray(pv["triangles"], int)
                self._ptris = (V, T, V[T][:, :, :2].min(1), V[T][:, :, :2].max(1))
        return self._ptris

    def pave_exact(self, x, y):
        """The pavement's height at each (x, y) where a pavement triangle covers it (NaN elsewhere): barycentric, exact."""
        x, y = np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(y, float))
        out = np.full(x.shape, np.nan)
        pt = self._pave_tris()
        if pt is None:
            return out
        V, T, lo, hi = pt
        cand = np.where((lo[:, 0] <= x.max() + 1e-9) & (hi[:, 0] >= x.min() - 1e-9) & (lo[:, 1] <= y.max() + 1e-9) & (hi[:, 1] >= y.min() - 1e-9))[0]
        for k in cand:
            a, b, c = V[T[k]]
            m = (x >= lo[k, 0] - 1e-9) & (x <= hi[k, 0] + 1e-9) & (y >= lo[k, 1] - 1e-9) & (y <= hi[k, 1] + 1e-9)
            if not m.any():
                continue
            det = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
            if abs(det) < 1e-12:
                continue
            l1 = ((b[1] - c[1]) * (x[m] - c[0]) + (c[0] - b[0]) * (y[m] - c[1])) / det
            l2 = ((c[1] - a[1]) * (x[m] - c[0]) + (a[0] - c[0]) * (y[m] - c[1])) / det
            l3 = 1 - l1 - l2
            ok = (l1 >= -1e-7) & (l2 >= -1e-7) & (l3 >= -1e-7)
            idx = np.where(m)[0][ok]
            out[idx] = l1[ok] * a[2] + l2[ok] * b[2] + l3[ok] * c[2]
        return out

    def pave_or(self, x, y, fallback):
        """The pavement's height where it is drawn, from a 0.05 m raster made once (bilinear), else `fallback`."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        pt = self._pave_tris()
        if pt is None:
            return fallback
        if not hasattr(self, "_pave_grid"):
            V, T, lo, hi = pt
            sp = 0.05
            o = lo.min(0) - sp
            n = np.ceil((hi.max(0) - o) / sp).astype(int) + 2
            G = np.full((n[1], n[0]), np.nan)
            for k in range(len(T)):
                i0, j0 = np.floor((lo[k] - o) / sp).astype(int)
                i1, j1 = np.ceil((hi[k] - o) / sp).astype(int)
                gx, gy = np.meshgrid(o[0] + sp * np.arange(i0, i1 + 1), o[1] + sp * np.arange(j0, j1 + 1))
                a, b, c = V[T[k]]
                det = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
                if abs(det) < 1e-12:
                    continue
                l1 = ((b[1] - c[1]) * (gx - c[0]) + (c[0] - b[0]) * (gy - c[1])) / det
                l2 = ((c[1] - a[1]) * (gx - c[0]) + (a[0] - c[0]) * (gy - c[1])) / det
                l3 = 1 - l1 - l2
                ok = (l1 >= -1e-6) & (l2 >= -1e-6) & (l3 >= -1e-6)
                sub = G[j0:j1 + 1, i0:i1 + 1]
                sub[ok] = (l1 * a[2] + l2 * b[2] + l3 * c[2])[ok]
            self._pave_grid = (o, sp, G)
        o, sp, G = self._pave_grid
        fx, fy = (x - o[0]) / sp, (y - o[1]) / sp
        i, j = np.floor(fx).astype(int), np.floor(fy).astype(int)
        inside = (i >= 0) & (j >= 0) & (i < G.shape[1] - 1) & (j < G.shape[0] - 1)
        i, j = np.clip(i, 0, G.shape[1] - 2), np.clip(j, 0, G.shape[0] - 2)
        u, v = fx - i, fy - j
        val = G[j, i] * (1 - u) * (1 - v) + G[j, i + 1] * u * (1 - v) + G[j + 1, i] * (1 - u) * v + G[j + 1, i + 1] * u * v
        val = np.where(inside, val, np.nan)
        return np.where(np.isfinite(val), val, fallback)

    def _board_strips(self):
        """Every run of boards as a strip: its centre samples, lengths along, left normals, the levels its strakes are laid
        to (their top), and its footprint across (lo..hi, left positive). The deck first, then the paths in the order
        they were made: a later strip's timber gives way where an earlier one's boards are."""
        strips = []
        def finish(st):
            st["rank"] = len(strips)
            st["L"] = float(st["s"][-1])
            st["box"] = (st["pts"].min(0) - 1.5, st["pts"].max(0) + 1.5)
            strips.append(st)

        self.board_strips = strips
        finish({"name": "deck", "run": 0, "pts": np.asarray(self.walk, float), "s": np.asarray(self.walk_s, float),
                "lev": np.asarray(self.deck_level, float), "lo": -np.asarray(self.hw_out, float), "hi": np.asarray(self.hw_in, float)})
        for name, p in self.paths.items():
            tg = np.gradient(p["points"], axis=0)
            tg = tg / np.maximum(np.linalg.norm(tg, axis=1, keepdims=True), 1e-9)
            nl = np.stack([-tg[:, 1], tg[:, 0]], -1)
            for k, r in enumerate(_runs(p["boardwalk"] >= BOARD_FROM)):
                r = list(r)
                nb = int(round(float(np.median(p["width"][r])) / STRAKE_PITCH))
                hw = nb * STRAKE_PITCH / 2
                r = np.array(r)
                finish({"name": name, "run": k, "r": r, "n": nl[r], "pts": p["points"][r], "s": p["s"][r] - p["s"][r[0]], "lev": p["level"][r].copy(),
                        "lo": np.full(len(r), -hw), "hi": np.full(len(r), hw), "nb": nb})
        return strips

    def _spur_heads(self):
        """A branch takes the level of the channel it leaves or joins when it is made, and that channel is graded again
        afterwards (its landings, its board ends), so where a channel's end lies on an earlier channel's gravel its
        level there is eased back onto that channel's level as it now is, at no more than MAX_GRADE: where two lines
        lie together the ground is one ground, and a mismatch shows as a short steep ramp on both walking lines."""
        self.spur_heads = []
        names = list(self.paths)
        for i, name in enumerate(names):
            p = self.paths[name]
            for end in ("start", "end"):
                k = 0 if end == "start" else -1
                pt = p["points"][k]
                host = None
                for other in names[:i]:
                    op = self.paths[other]
                    d, t, _ = to_polyline(pt[0:1], pt[1:2], op["points"])
                    if d[0] < float(np.interp(t[0] * op["s"][-1], op["s"], op["width"])) / 2:
                        host = other
                        break
                if host is None:
                    continue
                step = float(p["level"][k]) - self.level_at(host, pt)
                # all the way along where the two run together (their gravel touching or overlapping) the branch takes
                # the host's level at the nearest point, and lets go of it over JOIN_RELEASE as they part, so the two
                # level lines agree wherever their walking widths meet; then the end is pinned to the host exactly
                hp = self.paths[host]
                d, t, _ = to_polyline(p["points"][:, 0], p["points"][:, 1], hp["points"])
                host_lev = np.interp(t * hp["s"][-1], hp["s"], hp["level"])
                touch = np.interp(t * hp["s"][-1], hp["s"], hp["width"]) / 2 + p["width"] / 2
                wq = 1 - smooth(touch, touch + JOIN_RELEASE, d)
                d_in = p["s"] - p["s"][0] if end == "start" else p["s"][-1] - p["s"]
                order = np.argsort(d_in)  # from this end inward
                stop = (wq[order] < 1e-3) | (p["boardwalk"][order] >= BOARD_FROM)  # boards keep their own levels (they are met in _meet_boards)
                reach = float(d_in[order][np.argmax(stop)]) if stop.any() else float(d_in.max())
                wq = np.where(d_in <= reach, wq, 0.0)  # only the stretch from this end to where they first part
                if stop.any() and p["boardwalk"][order][np.argmax(stop)] >= BOARD_FROM:
                    # stopped by its own boards while still beside the host: let go before them, at no more than MAX_GRADE
                    # (a branch whose boards begin while it is still beside its host, as a gate spur's do: its boards are
                    # met board to board in _meet_boards and _scribe, and its gravel lead only eased at its end, below)
                    wq = np.zeros_like(wq)
                p["level"] = p["level"] + wq * (host_lev - p["level"])
                rest = float(p["level"][k]) - self.level_at(host, pt)
                if abs(rest) > 0.002:
                    run = max(BOARD_RAMP, 1.5 * abs(rest) / MAX_GRADE)  # a smoothstep is 1.5 times steeper than its mean
                    p["level"] = p["level"] - rest * (1 - smooth(0.0, run, d_in))
                # and nowhere steeper than MAX_GRADE along the branch from there: where letting go of the host left a
                # steeper stretch, the branch's level is carried on from the held part at MAX_GRADE until it meets its own
                lev = p["level"].copy()
                ss = p["s"]
                seq = np.argsort(d_in)
                for i0, i1 in zip(seq[:-1], seq[1:]):
                    g = MAX_GRADE * abs(ss[i1] - ss[i0])
                    lev[i1] = np.clip(lev[i1], lev[i0] - g, lev[i0] + g)
                p["level"] = lev
                self.spur_heads.append({"path": name, "end": end, "host": host, "step_m": round(step, 3), "together_m": round(float(reach), 2)})

    def _deck_exits(self):
        """A path that leaves the deck sideways crosses the deck's edge along a slant, so its walking lines step off the
        boards at different places: it is held level at the deck's level until all of them are DECK_EXIT past the
        deck's edge, then rises at no more than MAX_GRADE (carried on until it meets its own level line)."""
        self.deck_exits = []
        for name, p in self.paths.items():
            if p["s"][-1] < 2.0 or name in ("centre", "north"):
                continue  # the trunks leave square off the deck's ends, and their levels are the ones the rest are held to
            de0, _ = self.deck_out(p["points"][:1, 0], p["points"][:1, 1])
            if not (np.isfinite(de0[0]) and de0[0] <= 0.05):
                continue
            tg = np.gradient(p["points"], axis=0)
            tg = tg / np.maximum(np.linalg.norm(tg, axis=1, keepdims=True), 1e-9)
            nl = np.stack([-tg[:, 1], tg[:, 0]], -1)
            last, exits = 0.0, []
            for fr in (-0.5, -0.3, 0.0, 0.3, 0.5):
                L = p["points"] + nl * (fr * p["width"])[:, None]
                de, _ = self.deck_out(L[:, 0], L[:, 1])
                on = np.where(np.isfinite(de) & (de <= 0.0))[0]
                on = on[on < len(p["s"]) // 2]
                if len(on):
                    last = max(last, float(p["s"][on.max()]))
                    exits.append(float(p["s"][on.max()]))
            if len(exits) < 2 or max(exits) - min(exits) < 0.3:
                continue  # it leaves square off the deck's end (the north channel): all its lines step off together
            hold = last + DECK_EXIT
            lev = p["level"].copy()
            a = float(lev[0])
            lev[p["s"] <= hold] = a
            for i in range(1, len(lev)):
                g = DECK_EXIT_GRADE * (p["s"][i] - p["s"][i - 1])
                lev[i] = np.clip(lev[i], lev[i - 1] - g, lev[i - 1] + g)
            p["level"] = lev
            self.deck_exits.append({"path": name, "level_held_to_s": round(hold, 2)})

    def _meet_boards(self):
        """Where a run of boards starts or ends on boards laid before it (a branch leaving a boardwalk), its end is eased
        to their top where the two meet, so one walks from one onto the other without a step. Returns whether any moved."""
        moved = False
        for st in self.board_strips:
            if st["name"] == "deck":
                continue
            p = self.paths[st["name"]]
            for end in ("start", "end"):
                k = 0 if end == "start" else -1
                kk = 1 if end == "start" else -2
                t = _unit(st["pts"][k] - st["pts"][kk])
                nl = np.array([-t[1], t[0]])
                q = np.array([st["pts"][k] + nl * o - t * d for o in np.linspace(st["lo"][k], st["hi"][k], 9) for d in (0.0, 0.1, 0.2, 0.3)])
                other = self.board_top_at(q[:, 0], q[:, 1], below_rank=st["rank"])
                if not np.isfinite(other).any():
                    continue
                # the lower quarter of their tops: a branch leaves a sloping boardwalk where its gravel wedge is lowest
                step = float(st["lev"][k]) - float(np.nanpercentile(other[np.isfinite(other)], 25))
                if abs(step) <= 0.0005:
                    continue
                s_e = float(p["s"][st["r"][0]]) + (0.0 if end == "start" else st["L"])
                run = max(BOARD_RAMP, abs(step) / BOARD_GRADE)
                d_in = (p["s"] - s_e) * (1.0 if end == "start" else -1.0)
                ease = np.where(d_in >= 0, 1 - smooth(0.0, run, d_in), 0.0)
                p["level"] = p["level"] - step * ease
                moved = True
        return moved

    def strip_top(self, st, a, o):
        """A strip's board top at a metres along and o across: its laying level, and where its strakes are scribed to
        boards laid before it, each strake's end laid to their top, eased back over TWIST_RUN."""
        a, o = np.asarray(a, float), np.asarray(o, float)
        top = np.interp(a, st["s"], st["lev"])
        for end, sc in st.get("scribe", {}).items():
            if not sc["o"].size:
                continue
            dl = np.interp(o, sc["o"], sc["delta"])
            ac = np.interp(o, sc["o"], sc["a_c"])
            d_in = (a - ac) if end == "start" else (ac - a)
            top = top + dl * (1 - smooth(0.0, TWIST_RUN, np.maximum(d_in, 0.0)))
        return top

    def _strip_at(self, st, a, o):
        """Plan point a metres along a strip's centre and o across it (left positive)."""
        a = np.atleast_1d(np.asarray(a, float))
        x = np.interp(a, st["s"], st["pts"][:, 0]) + o * np.interp(a, st["s"], st["n"][:, 0])
        y = np.interp(a, st["s"], st["pts"][:, 1]) + o * np.interp(a, st["s"], st["n"][:, 1])
        return x, y

    def _scribe(self):
        """Where a run of boards starts or ends on boards laid before it, each of its strakes is scribed to their edge:
        each of the strake's two edges is cut where it comes within SCRIBE_GAP of those boards, so the join is one closed
        line with a board's gap and no saw-tooth; and each strake's end is laid to their top there (strip_top), so the
        two boardwalks meet without a step. Stores per end the strakes' offsets, their two edges' cut points along, and
        the level change at their ends; strakes wholly under the earlier boards are marked to be left out."""
        half = 0.045  # timber.STRAKE_W / 2
        for st in self.board_strips:
            if st["name"] == "deck":
                continue
            nb = st["nb"]
            ok = (np.arange(nb) - (nb - 1) / 2) * STRAKE_PITCH
            st["scribe"] = {}
            st["drop"] = set()

            def covered(a, oo, st=st):
                x, y = self._strip_at(st, a, np.full(np.shape(np.atleast_1d(a)), oo))
                return np.isfinite(self.board_top_at(x, y, below_rank=st["rank"], grow=SCRIBE_GAP - 0.004))

            for end in ("start", "end"):
                a_from = 0.0 if end == "start" else st["L"]
                sgn = 1.0 if end == "start" else -1.0
                rows = []
                for k, oc in enumerate(ok):
                    cuts = []
                    for oe in (oc + half, oc - half):
                        if not covered(a_from, oe)[0]:
                            cuts.append(a_from)
                            continue
                        steps = a_from + sgn * np.arange(0.0, min(3.0, st["L"]) + 1e-9, 0.05)
                        cv = covered(steps, oe)
                        free = np.where(~cv)[0]
                        if not len(free):
                            cuts.append(None)
                            continue
                        lo, hi = steps[free[0] - 1], steps[free[0]]  # covered at lo, free at hi
                        for _ in range(12):
                            mid = (lo + hi) / 2
                            if covered(mid, oe)[0]:
                                lo = mid
                            else:
                                hi = mid
                        cuts.append(hi)
                    if None in cuts:
                        st["drop"].add(k)
                        continue
                    if cuts[0] == a_from and cuts[1] == a_from:
                        rows.append((k, oc, a_from, a_from, a_from, None, None))
                        continue
                    ox = None
                    if (cuts[0] == a_from) != (cuts[1] == a_from):  # one edge ends on gravel: where across the end line the earlier boards' edge crosses it
                        lo_o, hi_o = (oc - half, oc + half) if cuts[0] == a_from else (oc + half, oc - half)  # covered side first
                        for _ in range(12):
                            mo = (lo_o + hi_o) / 2
                            if covered(a_from, mo)[0]:
                                lo_o = mo
                            else:
                                hi_o = mo
                        ox = hi_o
                    a_c = (cuts[0] + cuts[1]) / 2
                    x, y = self._strip_at(st, a_c - sgn * 0.0, oc)
                    xb, yb = self._strip_at(st, a_c - sgn * 0.03, oc)  # just across the gap, on the earlier boards
                    other = self.board_top_at(xb, yb, below_rank=st["rank"], grow=0.03)[0]
                    delta = (float(other) - float(np.interp(a_c, st["s"], st["lev"]))) if np.isfinite(other) else None
                    rows.append((k, oc, cuts[0], cuts[1], a_c, delta, ox))
                ds = [r[5] for r in rows if r[5] is not None]
                if not ds:
                    continue
                o_m = np.array([r[1] for r in rows if r[5] is not None])
                d_m = np.array(ds)
                a_m = np.array([r[4] for r in rows if r[5] is not None])
                st["scribe"][end] = {"o": o_m, "delta": d_m, "a_c": a_m,
                                     "cuts": {r[0]: (r[2], r[3], r[6]) for r in rows}}
        return True

    def strip_coords(self, st, x, y):
        """Where (x, y) lie against a strip: a mask of those near it, and for those how far along (clamped to the strip),
        how far beyond its nearer end (0 within its length), and the signed offset across (left positive)."""
        lo, hi = st["box"]
        near = (x >= lo[0]) & (x <= hi[0]) & (y >= lo[1]) & (y <= hi[1])
        idx = np.where(near)[0]
        if not len(idx):
            return idx, None, None, None
        d, t, side = to_polyline(x[idx], y[idx], st["pts"])
        a = t * st["L"]
        beyond = np.sqrt(np.maximum(d * d - side * side, 0.0)) * ((t <= 1e-9) | (t >= 1 - 1e-9))
        return idx, a, beyond, side

    def board_top_at(self, x, y, below_rank=None, only=None, grow=0.0):
        """The highest board top covering each (x, y) (NaN where none): over strips ranked before `below_rank`, or just
        the strip `only`."""
        shape = np.shape(x)
        x, y = np.atleast_1d(np.asarray(x, float)).ravel(), np.atleast_1d(np.asarray(y, float)).ravel()
        out = np.full(x.shape, np.nan)
        for st in self.board_strips:
            if below_rank is not None and st["rank"] >= below_rank:
                continue
            if only is not None and st is not only:
                continue
            idx, a, e, o = self.strip_coords(st, x, y)
            if not len(idx):
                continue
            lo, hi = np.interp(a, st["s"], st["lo"]), np.interp(a, st["s"], st["hi"])
            inn = (e <= 1e-6 + grow) & (o >= lo - grow) & (o <= hi + grow)
            top = self.strip_top(st, a, o)
            cur = out[idx]
            out[idx] = np.where(inn, np.fmax(cur, top), cur)
        return out.reshape(shape) if shape else out

    def _board_shape(self, x, y, h, d_gravel):
        """The ground against the boards, as the website will draw it: under every board's footprint (and BOARD_MARGIN
        beyond its sides) at least BOARD_CLEAR under that board's own top; at each end, the gravel beyond and the ground
        under the boards' last stretch held just under the end's top, easing back to the ground as it was over 0.25 m.
        Taken from the strakes' own top (the level they are laid to), not the path's level line where paths overlap."""
        shape = np.shape(h)
        x, y = np.broadcast_to(x, shape).ravel().astype(float), np.broadcast_to(y, shape).ravel().astype(float)
        h, d_gravel = np.ravel(h).astype(float).copy(), np.broadcast_to(d_gravel, shape).ravel()
        coords = [self.strip_coords(st, x, y) for st in self.board_strips]
        for st, (idx, a, e, o) in zip(self.board_strips, coords):  # the ends first: they may lift
            if not len(idx):
                continue
            lo, hi = np.interp(a, st["s"], st["lo"]) - BOARD_MARGIN, np.interp(a, st["s"], st["hi"]) + BOARD_MARGIN
            across = (o >= lo) & (o <= hi)
            foot = (o >= lo + BOARD_MARGIN) & (o <= hi - BOARD_MARGIN)
            grav = d_gravel[idx] < BOARD_MARGIN + 0.1  # the gravel and the verge's first stretch beside it
            for a_end in (0.0, st["L"]):
                top_e = self.strip_top(st, np.full(len(a), a_end), o)
                gone = np.where(e > 0, e, np.abs(a - a_end))  # past the end, or in from it
                at_end = np.abs(a - a_end) < 1e-6
                past = across & at_end & (e > 0)
                under = across & (e <= 0) & (np.abs(a - a_end) < 2 * END_ZONE)
                hh = h[idx]
                w = 1 - smooth(END_ZONE, 2 * END_ZONE, gone)
                held_past = np.clip(hh, top_e - END_BEYOND[1], top_e - END_BEYOND[0])
                top_a = self.strip_top(st, a, o)
                held_under = np.clip(hh, top_a - END_UNDER[1], top_a - END_UNDER[0])
                lift_ok = np.where(past, grav, foot)  # lifted only on (or just beside) the gravel beyond, or under the boards themselves
                held_past = np.where(lift_ok, held_past, np.minimum(hh, held_past))
                held_under = np.where(lift_ok, held_under, np.minimum(hh, held_under))
                hh = np.where(past, hh + w * (held_past - hh), hh)
                hh = np.where(under, hh + w * (held_under - hh), hh)
                h[idx] = hh
        for st, (idx, a, e, o) in zip(self.board_strips, coords):  # then every footprint: never above its boards
            if not len(idx):
                continue
            lo, hi = np.interp(a, st["s"], st["lo"]), np.interp(a, st["s"], st["hi"])
            o_out = np.maximum(np.maximum(lo - o, o - hi), 0.0)  # how far out beside the boards
            cov = (e <= 1e-6) & (o_out <= BOARD_MARGIN + 0.8)
            # held down over the margin, then let rise again at 1 in 20 so the cap leaves no edge in the ground
            # (beside the boards 3 mm less: enough that no grid cell straddling their edge lifts the ground under them)
            cap = self.strip_top(st, a, o) - BOARD_CLEAR + 0.003 * (o_out > 0) + np.maximum(o_out - BOARD_MARGIN, 0.0) / 20
            h[idx] = np.where(cov, np.minimum(h[idx], cap), h[idx])
        return h.reshape(shape)

    def grid_cache(self, spacing=0.25):
        """The ground on layout.json's grid (as write_layout makes it), computed once, for checks on the web's grid."""
        if getattr(self, "_gridc", None) is None:
            lo, hi = self.boundary.min(0) - 2.0, self.boundary.max(0) + 2.0
            side = float(np.ceil(max(hi - lo) / spacing)) * spacing
            n = int(round(side / spacing)) + 1
            X, Y = np.meshgrid(lo[0] + spacing * np.arange(n), lo[1] + spacing * np.arange(n))
            self._gridc = (lo, spacing, self.heights(X, Y).astype(np.float32).astype(float))
        return self._gridc

    def h_grid_v(self, x, y):
        """h_grid for many points at once, from grid_cache."""
        lo, sp, H = self.grid_cache()
        x, y = np.asarray(x, float), np.asarray(y, float)
        fx, fy = (x - lo[0]) / sp, (y - lo[1]) / sp
        i, j = np.clip(np.floor(fx).astype(int), 0, H.shape[1] - 2), np.clip(np.floor(fy).astype(int), 0, H.shape[0] - 2)
        u, v = fx - i, fy - j
        return H[j, i] * (1 - u) * (1 - v) + H[j, i + 1] * u * (1 - v) + H[j + 1, i] * (1 - u) * v + H[j + 1, i + 1] * u * v

    def sett_top(self, x, y, level):
        """A gate's setts' top at (x, y): SETT_UP over the pavement where the website draws pavement, over the gate's
        level inside the park edge."""
        x, y = np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(y, float))
        return self.visible_surface(x, y, level) + SETT_UP

    def visible_surface(self, x, y, level):
        """The surface a person stands on at (x, y) near the park edge, as the website draws it: inside the park the
        gate's level; beyond it plot.json's pavement, and the promenade's floor (PROMENADE_TOP) wherever that floor
        lies higher (it covers the pavement's last fall to the city floor), or alone where no pavement is drawn."""
        x, y = np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(y, float))
        p = self.pave_exact(x, y)
        inside = self.garden_edge(x, y) > 0
        out = np.where(np.isfinite(p), p, self.beyond_level(x, y, level))
        out = np.where(self.on_promenade_side(x, y), np.maximum(out, PROMENADE_TOP), out)
        return np.where(inside, np.where(np.isfinite(p), p, level), out)

    def on_promenade_side(self, x, y):
        """Beyond the park edge and within 0.25 m of the promenade (or on it): where its floor can lie over the pavement."""
        prom = (self.plot or {}).get("promenade")
        if not prom:
            return np.zeros(np.shape(x), bool)
        P = np.asarray(prom["outline"], float)
        ring = np.vstack([P, P[:1]])
        d, _, _ = to_polyline(np.asarray(x, float), np.asarray(y, float), ring)
        return (inside_polygon(x, y, P) | (d < 0.25)) & (self.garden_edge(x, y) <= 0)

    def beyond_level(self, x, y, fallback):
        """Beyond the park edge where plot.json draws no pavement: the promenade's floor as the website draws it
        (PROMENADE_TOP above the city floor), else `fallback`."""
        prom = (self.plot or {}).get("promenade")
        if not prom:
            return fallback
        return np.where(inside_polygon(x, y, np.asarray(prom["outline"], float)), PROMENADE_TOP, fallback)

    def _gate_setts(self):
        """Each gate's band of setts against the ground either side: the path's gravel inside (5 cm in from the
        setts' inner edge) and the pavement outside (0.15 m beyond the flare ends' line), exactly and on the web's grid."""
        out = []
        for n, m in self.edging["mouths"].items():
            g = self.gates[n]
            c, o = np.asarray(g["centre"], float), np.asarray(g["out"], float)
            top = m["level"] + SETT_UP
            fe = np.asarray(g["flare_ends"], float).mean(0)
            q_in = c - o * (EDGING_W + 0.05)
            q_out = c + o * (max(0.0, float((fe - c) @ o)) + 0.15)
            q_mid = c
            out.append({"gate": n, "setts_top_m": round(top, 3),
                        "path_side_m": round(top - self.h1(*q_in), 3), "path_side_grid_m": round(top - self.h_grid(*(c - o * (EDGING_W + 0.05))), 3),
                        "pavement_side_m": round(top - self.h1(*q_out), 3), "pavement_side_grid_m": round(top - self.h_grid(*(c + o * (max(0.0, float((fe - c) @ o)) + 0.05))), 3),
                        "over_ground_mid_m": round(top - self.h1(*q_mid), 3)})
        return out

    def _moved_eight(self, tip):
        """Where the eight-pier layout departs from its brief's guide points, and why."""
        return [
            {"what": "the stem's start", "brief": [5.0, -23.4], "used": [5.6, -28.0],
             "why": "run on to the garden's edge, so that the west channel can peel off it with the 5 m lead a 34 degree parting needs"},
            {"what": "where the west channel peels off", "brief": [4.5, -19.0], "used": {"leaves_the_stem": [5.3, -25.4], "island_tip": tip("west", "start")},
             "why": "a tangential parting at about 34 degrees: the gravel separates (the island's tip) about 5 m after the lines part, and the west "
                    "channel then heads away north-west, clear of the centre by 2 m within about 3 m"},
            {"what": "west channel guides", "brief": [[0.0, -15.5], [-5.0, -12.5]], "used": [[0.9, -17.2], [-3.6, -13.0]],
             "why": "on the line of the steeper parting, an even curve onto the bog's edge (its bends 4 m or more)"},
            {"what": "west channel's far swing", "brief": [-14.0, 1.5], "used": [[-13.7, -0.2], [-14.4, 2.6]], "why": "two guides, so the far swing is a long even curve at r 14"},
            {"what": "where the east channel parts", "brief": None, "used": {"leaves_the_centre": [4.9, -20.4], "island_tip": tip("east", "start")},
             "why": "the second parting, starting where the first island begins, at about 34 degrees"},
            {"what": "the deck's first metre at B1", "brief": [-1.7, -6.6], "used": np.round(self.walk[0], 2).tolist(),
             "why": "turned 30 degrees to the south-south-east so that the centre channel runs into it without a hook (its tightest bend 4.3 m)"},
            {"what": "the cross link", "brief": "from B3 (5.7, -0.9) east, curving north into the east channel just upstream of the eddy",
             "used": {"leaves_the_deck": np.round(self.spur_at, 2).tolist(), "turned_deg": self.S["link_turn"], "island_tip": tip("link", "east")},
             "why": "it leaves the deck's outer edge turned 25 degrees north of B3's radial, where the deck's bench dips back to the deck to let it through"},
            {"what": "the confluence K", "brief": [-1.5, 15.0], "used": np.round(self.K, 2).tolist(),
             "why": "moved 2.9 m down the north channel so that the east channel can run into it first (merged by 0.5 m before K) and the west "
                    "meet it at K, both at about 34 degrees; one path (1.8 m) leaves north"},
            {"what": "the eddy's peel", "brief": [12.15, 0.2], "used": np.round(self.paths["east"]["points"][int(np.argmin(np.abs(self.paths["east"]["s"] - self.seat_specs["eddy"]["peel"][0])))], 2).tolist(),
             "why": "0.8 m upstream, so that the wider spiral (7 m tightening to 3.3 m, 290 degrees) curls its tip back toward the channel"},
            {"what": "the third bog pool", "brief": None, "used": np.round(self.bog_pools[2]["centre"], 2).tolist(), "why": "moved 0.9 m north-west, clear of the hide's leaf"},
        ]

    def _fitted(self, tip):
        """How the layout was fitted to a setting other than the eight-pier one: what each part became, and why."""
        r2 = lambda p: np.round(np.asarray(p, float), 2).tolist()  # noqa: E731
        S = self.S
        return [
            {"what": "the bays", "used": S["bays"], "why": "six bays at 60 degrees: in at B1 (due south, where the website's camera enters), out at B4 "
                                                          "(north), the link through B2 (-30), the overflow through B6 (-150), the stepping stones over the ridge through B5 (150)"},
            {"what": "the stem", "used": {"from_the_boundary": r2(S["centre"][0]), "west_peels_off": r2(S["west_near"]), "island_tip": tip("west", "start")},
             "why": "it comes in off the street at the south edge, under the website's threshold camera (-2.5, -25.5) and (-1.3, -17.5), and the "
                    "centre runs on straight up its sight line to the deck at B1; the west parts at once, the east 4 m later"},
            {"what": "the deck's first metre at B1", "used": r2(self.walk[0]), "why": "not turned: the centre channel arrives from due south"},
            {"what": "the deck's swell", "used": {"outer_swell_m": S.get("swell_out", 1.8), "widest_m": round(float(np.max(self.hw_in + self.hw_out)), 2)},
             "why": "1.0 m instead of 1.8 m outward, so that its outer edge (and the bench along it) stands about 1 m clear of pier P3, "
                    "which stands where the swell is widest; the deck is 2.8 m at its widest instead of 3.6"},
            {"what": "the deck's bench", "used": {"along_the_deck_m": list(S["deck_wave"]), "bays": [[round(float(b[0]), 2), round(float(b[1]), 2)] for b in self.seat_specs["deck_wave"]["bays"]]},
             "why": "one hump with one bay of back, from just past where the link leaves (through B2, before the bench) to short of pier P4; "
                    "two humps would leave the first too short to rise to seat height"},
            {"what": "the seep, hummock and ridge", "used": {"bearing_deg": S["hummock_b"], "ridge_bearing_deg": S["ridge_b"]},
             "why": "turned from 126 to 140 degrees so that the ridge runs out through bay B5, clear of piers P5 and P6"},
            {"what": "the east channel and the eddy", "used": {"eddy_peel": r2(S["eddy_peel"])},
             "why": "drawn about 1.5 m further in than in the field, so that the eddy's back and berm stand 2 m inside the east boundary"},
            {"what": "the cross link", "used": {"leaves_the_deck": r2(self.spur_at), "turned_deg": S["link_turn"], "island_tip": tip("link", "end")},
             "why": "turned 55 degrees north of B2's radial, so that it runs into the east channel downstream of the eddy with no bend under 4 m"},
            {"what": "the confluence K and the way out", "used": {"K": r2(self.K), "to_the_boundary": r2(S["north"][-1])},
             "why": "K stands 6 m inside the north boundary, so that the serpentine and its leaves fit past it; one path leaves north to the "
                    "boundary between (-20, 22) and (14, 24)"},
            {"what": "the swale", "used": [list(v) for v in S["swale"]], "why": "shortened to end 7 m inside the south-west boundary"},
        ]

    # --- building a channel ---------------------------------------------------------------

    def _line(self, guides, sigma=1.0, head=None, tail=None, run=1.5):
        """One smooth centreline through guide points, sampled every STEP. `head` and `tail` are drawn stretches to start
        and end with, kept as they are (another channel's centreline and a lead off it); between them the line runs
        straight between the guides, on from the head and in to the tail along their own headings for `run` metres, and
        is then eased: a Gaussian first, then again only where a bend is still tighter than R_PATH."""
        g = [np.asarray(q, float) for q in guides]
        run = max(run, 3.0 * sigma)  # as long as the easing's reach, so the eased ends keep the protected headings
        if head is not None:
            head = np.asarray(head, float)
            th = _unit(head[-1] - head[-2])
            g = [head[-1], head[-1] + th * run] + g
        if tail is not None:
            tail = np.asarray(tail, float)
            tt = _unit(tail[1] - tail[0])
            g = g + [tail[0] - tt * run, tail[0]]
        free, _ = resample(np.array(g), STEP / 2)
        free, _ = resample(free, STEP)
        nh = len(head) - 1 if head is not None else 0
        nt = len(tail) - 1 if tail is not None else 0
        # the free part is eased on its own: odd reflection keeps its ends and their headings, which are the protected ones
        free = _ease(free, sigma)
        full = np.vstack(([head[:-1]] if nh else []) + [free] + ([tail[1:]] if nt else []))
        n = len(full)
        idx = np.arange(n)
        ramp = max(int(0.5 * run / STEP), 2)
        keep = np.ones(n)  # 1 where the line may move: 0 on the head and tail, rising over `ramp` samples into the free part
        more = self.S.get("lead_give", False)  # a lead's last metres may give a little (more of them in the city pocket)
        give_h = (min(10, nh // 3) if nh > 12 else 0) if more else (4 if nh > 32 else 0)
        give_t = (min(10, nt // 3) if nt > 12 else 0) if more else (4 if nt > 32 else 0)
        if nh:
            keep *= smooth(nh - give_h, nh + ramp, idx)
        if nt:
            keep *= smooth(n - 1 - nt + give_t, n - 1 - nt - ramp, idx)
        out = full
        k = 0.75 / STEP
        ker = np.exp(-0.5 * (np.arange(-int(3 * k), int(3 * k) + 1) / k) ** 2)
        best = np.inf
        for it in range(150):
            kap = np.abs(curvature(out))
            bad = kap > 1.0 / (R_PATH * 1.03)
            if not bad.any():
                break
            if it % 10 == 0:
                if kap.max() > best * 0.98:
                    break  # not easing any further: leave it and let the check report it
                best = kap.max()
            wgt = np.clip(np.convolve(np.pad(bad.astype(float), len(ker) // 2), ker, mode="valid") * 1.5, 0, 1) * keep
            wgt[0] = wgt[-1] = 0.0
            out = out + wgt[:, None] * (_ease(out, 0.5) - out)
        pts, _ = resample(out, STEP)
        return pts

    def _s_near(self, name, p):
        hp = self.paths[name]
        return float(hp["s"][int(np.argmin(np.hypot(*(hp["points"] - p).T)))])

    def _branch(self, name, host, near, guides, into, into_near, width=1.5, start_level=None, share=1.5, lead=(None, None), run=(RUN_ON, RUN_ON), into_s=None):
        """A channel that leaves `host` (sharing its centreline for `share` metres) and runs into `into` the same way.
        Over a lead either end it draws away from (or in to) the other line as a parabola in that line's own frame, out
        to just past where their gravel parts, so that the two lines part (or meet) at about 23 degrees and leave a
        pointed island between them: the lead is LEAD_K times that offset. With host None, `near` is the line's start."""
        pre, post = [], []

        def lead_pts(other, s_at, sign, guide, L, run_on):
            p, d, nl, hw, lev = self.path_frame(other, s_at)
            side = 1.0 if np.dot(nl, np.asarray(guide) - p) > 0 else -1.0
            y_end = hw + width / 2 + LEAD_PAST
            L = L or LEAD_K * y_end
            out = []
            for f in np.linspace(STEP / L, 1.0, max(int(L / STEP), 2)):
                q, dq, nq, hq, _ = self.path_frame(other, s_at + sign * f * L)
                out.append(q + nq * side * y_end * f * f)
            return np.array(out)
        if host is None:
            head = np.asarray(near, float)
        else:
            s0 = self._s_near(host, near)
            hp = self.paths[host]
            head = hp["points"][(hp["s"] >= s0 - share) & (hp["s"] <= s0)]
            start_level = self.level_at(host, head[-1])
            head = np.vstack([head, lead_pts(host, s0, 1.0, guides[0], lead[0], run[0])])
        s1 = self._s_near(into, into_near) if into_s is None else float(into_s)
        ip = self.paths[into]
        tail = ip["points"][(ip["s"] >= s1) & (ip["s"] <= s1 + share)]
        tail = np.vstack([lead_pts(into, s1, -1.0, guides[-1], lead[1], run[1])[::-1], tail])
        pts = self._line(list(guides), sigma=1.0, head=head, tail=tail, run=max(run[0], 0.5))

        def w(s, L):
            return width + 0.05 * np.sin(2 * np.pi * s / 11.0 + len(name))
        self._path(name, pts, start_level=start_level, end_level=self.level_at(into, tail[0]), width=w)
        for end, other in (("start", host), ("end", into)):
            if other is not None:
                self.joins.append(self._island(name, other, end))

    def _spur(self, name, host, near, guides, gate, width=LINK_W, approach=None, lead_len=5.0):
        """A narrow path from a channel to a side gate: it leaves its host downstream at about 35 degrees over a lead,
        like a stream's side arm, and comes to the gate running straight out through it for GATE_IN metres."""
        g = self.gates[gate]
        s0 = self._s_near(host, near)
        hp = self.paths[host]
        head = hp["points"][(hp["s"] >= s0 - 1.5) & (hp["s"] <= s0)]
        p, d, nl, hw, lev = self.path_frame(host, s0)
        side = 1.0 if np.dot(nl, np.asarray(guides[0]) - p) > 0 else -1.0
        y_end = hw + width / 2 + LEAD_PAST
        L = max(LEAD_K * y_end, lead_len)  # a long lead: the host may itself be bending here
        lead = []
        for f in np.linspace(STEP / L, 1.0, max(int(L / STEP), 2)):
            q, dq, nq, hq, _ = self.path_frame(host, s0 + f * L)
            lead.append(q + nq * side * y_end * f * f)
        head = np.vstack([head, np.array(lead)])
        a = g["out"] if approach is None else _unit(np.asarray(approach, float))  # how it crosses the gate's line
        tail = np.array([g["centre"] - a * GATE_IN, g["centre"]])
        pts = self._line(list(guides), sigma=1.0, head=head, tail=tail, run=RUN_ON)
        self._path(name, pts, start_level=self.level_at(host, head[-1]), end_level=self.gate_level(gate), width=width)
        self.joins.append(self._island(name, host, "start"))

    def _island(self, name, other, end):
        """Where a channel's gravel parts from (or meets) another's: the island's tip, the angle between the two
        centrelines there, and the width of gravel at the parting."""
        a, b = self.paths[name], self.paths[other]
        pts, s, hw = a["points"], a["s"], a["width"] / 2
        d, t, _ = to_polyline(pts[:, 0], pts[:, 1], b["points"])
        hwb = np.interp(t * b["s"][-1], b["s"], b["width"]) / 2
        gap = d - hw - hwb
        order = range(len(s)) if end == "start" else range(len(s) - 1, -1, -1)
        k = next((i for i in order if gap[i] > 0.0), None)
        if k is None:
            return {"channel": name, "with": other, "at": end, "tip": None}
        ta = _unit(pts[min(k + 1, len(pts) - 1)] - pts[max(k - 1, 0)])
        j = int(np.clip(np.searchsorted(b["s"], t[k] * b["s"][-1]), 1, len(b["s"]) - 1))
        tb = _unit(b["points"][j] - b["points"][j - 1])
        ang = math.degrees(math.acos(float(np.clip(abs(np.dot(ta, tb)), -1, 1))))
        return {"channel": name, "with": other, "at": end, "tip": np.round(pts[k], 2).tolist(), "angle_deg": round(ang, 1),
                "metres_shared_before_tip": round(float(s[k] if end == "start" else s[-1] - s[k]), 1)}

    def _path(self, name, pts, start_level=None, end_level=None, width=None):
        pts, s = resample(np.asarray(pts, float), STEP)
        L = float(s[-1])
        w = np.asarray(width(s, L) if callable(width) else np.full(len(s), width or PATH_W), float)
        t = np.gradient(pts, axis=0)
        t /= np.linalg.norm(t, axis=1)[:, None]
        nl = np.stack([-t[:, 1], t[:, 0]], -1)
        f = self.fields(pts[:, 0], pts[:, 1], upto="deck")
        g = f["h"]
        k = int(2.0 / STEP)
        g = np.convolve(np.pad(g, k, mode="edge"), np.ones(2 * k + 1) / (2 * k + 1), mode="valid")
        # wet ground under the line or either edge: the channel becomes a boardwalk there, and on for a metre either side
        wet = (f["bog_q"] < 1.12) | (f["d_swale"] < 1.0)
        for side in (1, -1):
            e = pts + nl * (side * w / 2)[:, None]
            fe = self.fields(e[:, 0], e[:, 1], upto="prebog")
            wet |= (fe["bog_q"] < 1.05) | (fe["d_swale"] < 0.8)
        wet = _close(wet, int(5.0 / STEP), int(1.0 / STEP))
        ramp = int(2.0 / STEP)
        boardwalk = np.clip(np.convolve(np.pad(wet.astype(float), ramp, mode="edge"), np.ones(2 * ramp + 1) / (2 * ramp + 1), mode="valid") * 2.0, 0, 1)
        wet_floor = np.minimum(f["h"], g)
        floor = np.convolve(np.pad(wet_floor, 6, mode="edge"), np.ones(13) / 13, mode="valid")
        raise_to = np.maximum(g + 0.025, floor + 0.30)
        level = g + 0.025 + (raise_to - g - 0.025) * boardwalk
        if start_level is not None:
            level += (start_level - level[0]) * (1 - smooth(0.0, 5.0, s))
        if end_level is not None:
            level += (end_level - level[-1]) * (1 - smooth(0.0, 5.0, L - s))
        level = _grade(level, s, start_level, end_level)
        board_in = np.zeros(len(s))  # how far in along the boards from their nearer end (0 on gravel)
        for r in _runs(boardwalk >= BOARD_FROM):
            board_in[r] = np.minimum(s[r] - s[r[0]], s[r[-1]] - s[r])
        self.paths[name] = {"points": pts, "s": s, "level": level, "boardwalk": boardwalk, "width": w, "board_in": board_in}

    def path_frame(self, name, s):
        """Point, unit tangent, left normal, half width and level at s metres along a path (the tangent eased between
        samples, so that offsets from it are smooth)."""
        hp = self.paths[name]
        ss = hp["s"]
        i = int(np.clip(np.searchsorted(ss, s), 1, len(ss) - 1))
        f = float(np.clip((s - ss[i - 1]) / (ss[i] - ss[i - 1]), 0.0, 1.0)) if 0 <= s <= ss[-1] else (s - ss[i - 1]) / (ss[i] - ss[i - 1])
        p = hp["points"][i - 1] + f * (hp["points"][i] - hp["points"][i - 1])
        tg = hp.get("tangent")
        if tg is None:
            tg = np.gradient(hp["points"], axis=0)
            tg /= np.linalg.norm(tg, axis=1)[:, None]
            hp["tangent"] = tg
        fc = min(max(f, 0.0), 1.0)
        d = _unit(tg[i - 1] * (1 - fc) + tg[i] * fc)
        return p, d, np.array([-d[1], d[0]]), float(np.interp(s, ss, hp["width"])) / 2, float(np.interp(s, ss, hp["level"]))

    def level_at(self, name, p):
        hp = self.paths[name]
        return float(hp["level"][int(np.argmin(np.hypot(*(hp["points"] - p).T)))])

    def r_along(self, name, every=1.0):
        """Distance from the Bower's centre along a channel, every `every` metres: (s, r)."""
        hp = self.paths[name]
        ss = np.arange(0.0, hp["s"][-1], every)
        P = np.column_stack([np.interp(ss, hp["s"], hp["points"][:, 0]), np.interp(ss, hp["s"], hp["points"][:, 1])])
        return ss, np.hypot(*(P - self.c).T)

    # --- the seats, as plan lines for timber.py -----------------------------------------
    #
    # Every seat is the same thing: a ribbon of the floor's own strakes (SEAT_N of them) that leaves the floor and rises
    # to SEAT_H over a ramp of two opposite arcs RAMP_L long, tilts back, and comes down the same way. A spec gives the
    # ribbon's centreline, the unit `across` it (the side the seat falls toward when tilt is positive), the floor level
    # under it, the seat's height above that floor and its tilt at every sample, and on which side (if any) a lattice
    # back stands. timber.py makes the strakes, cradles and backs from it.

    def _ribbon(self, name, line, across, base_z, z, tilt, back, **extra):
        line = np.asarray(line, float)
        s = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(line, axis=0).T))])
        spec = {"line": line, "s": s, "across": np.asarray(across, float), "base_z": np.asarray(base_z, float), "z": np.asarray(z, float),
                "tilt_deg": np.asarray(tilt, float), "back": np.asarray(back, float)}
        spec.update(extra)
        self.seat_specs[name] = spec
        return spec

    def _eddy(self):
        """The sun eddy on the east channel's outer bank: the ribbon peels off the path's edge going downstream and spirals
        inward, its plan radius tightening from EDDY_R_OUT to EDDY_R_IN, then narrows by taper cuts to a point and sinks.
        Its back stands on the open outer sweep, tallest there, lower as the spiral tightens and gone before the tip. The
        gravel pocket it holds is a swelling of the channel, a teardrop open to the south-west."""
        sp = self._s_near("east", self.S["eddy_peel"])
        p, d, nl, hw, lev = self.path_frame("east", sp)
        right = -nl
        L1 = EDDY_L1
        L2 = (math.radians(EDDY_TURN) - L1 * (1 / EDDY_R_OUT + 1 / EDDY_R_IN) / 2) * EDDY_R_IN
        ss = np.arange(0.0, L1 + L2 + 1e-9, 0.04)
        kap = np.where(ss < L1, 1 / EDDY_R_OUT + (1 / EDDY_R_IN - 1 / EDDY_R_OUT) * ss / L1, 1 / EDDY_R_IN)
        th0 = math.atan2(d[1], d[0])
        th = th0 - np.concatenate([[0.0], np.cumsum((kap[1:] + kap[:-1]) / 2 * np.diff(ss))])  # turning right
        start = p + right * (hw + SEAT_W / 2)
        line = start + np.column_stack([np.concatenate([[0.0], np.cumsum(np.cos(th[:-1]) * np.diff(ss))]),
                                        np.concatenate([[0.0], np.cumsum(np.sin(th[:-1]) * np.diff(ss))])])
        across = np.column_stack([-np.sin(th), np.cos(th)])  # left of the way it runs: the outside of the spiral
        Ltot = float(ss[-1])
        self.eddy_level = lev
        z = seat_profile(ss, 0.0, Ltot - 0.3, sink_end=0.06, L_down=3.0)
        ends = [Ltot - 0.3 - 0.75 * k for k in range(SEAT_N)][::-1]  # the outer strakes end first, the front one last
        # two bays of back on the outer sweep: the first at full height, the second lower, ending where the plan
        # radius has come down to about 3.6 m
        bays = [(2.3, 6.6, 1.0, BACK_TOP), (6.6, 9.6, 1.0, 0.70)]
        back = np.zeros(len(ss))
        for s0_, s1_, sg, _ in bays:
            back[(ss >= s0_) & (ss <= s1_)] = sg
        self._ribbon("eddy", line, across, np.full(len(ss), lev), z, TILT * z / SEAT_H, back,
                     strake_ends=ends, taper_len=0.9, peel=(float(sp), "east", "right"), bays=bays, front=np.full(len(ss), -1.0))
        # the pocket: the gravel runs in under the seat's front edge to its kick, and closes round from the tip to the
        # channel's far edge in one convex curve; the channel's own gravel covers the rest
        kick = line - across * (SEAT_W / 2 - KICK_IN - 0.02)
        tip = kick[-1]
        # from the tip the edge runs on as the ribbon ran, turning a little further the same way, into the channel's
        # gravel; where it meets the channel's edge the union with the channel fillets it (see GRAVEL_FILLET)
        s_far = min(self._s_near("east", tip), sp - 0.5)
        far, d_far, _, _, _ = self.path_frame("east", s_far)
        D = float(np.linalg.norm(far - tip))
        t_tip = _unit(kick[-1] - kick[-8])
        ca, sa = math.cos(math.radians(-30)), math.sin(math.radians(-30))
        t_arr = np.array([t_tip[0] * ca - t_tip[1] * sa, t_tip[0] * sa + t_tip[1] * ca])
        u_ = np.linspace(0.0, 1.0, 16)[:, None]
        P1, P2 = tip + t_tip * 0.4 * D, far - t_arr * 0.4 * D
        mouth = (1 - u_) ** 3 * tip + 3 * u_ * (1 - u_) ** 2 * P1 + 3 * u_ ** 2 * (1 - u_) * P2 + u_ ** 3 * far
        back_in = np.array([self.path_frame("east", s_)[0] for s_ in np.linspace(s_far, sp, 6)])
        outline = np.vstack([kick[::5], mouth[1:], back_in[1:]])
        self.places["eddy"] = {"outline": outline, "level": lev, "surface": "bound gravel",
                               "note": "the sun eddy: a teardrop swelling of the east channel, held by a ribbon of seat that peels off its outer edge and spirals in"}
        self.eddy_c = kick.mean(0)
        self.edging_spots.append(("east", float(sp), "seat", "right"))

    def _edge_works(self):
        """The plot's made edge: a stone edging EDGING_W wide on the inside of the park edge, its top EDGING_UP above the
        pavement, continuous but for the gates; at each gate a cheek turning from the edge out to the plot's flare end,
        and a flush band of setts across the mouth between them. Along the promenade, and either side of the main gate,
        the garden's seat ribbon rides the edging at sitting height, ramping up off it and down again."""
        ring = np.vstack([self.boundary, self.boundary[:1]])
        sr = self._edge_s
        gaps = []
        for g in self.gates.values():
            ends = []
            for q in g["edge_points"]:
                _, t, _ = to_polyline(np.array([q[0]]), np.array([q[1]]), ring)
                ends.append(float(t[0]) * sr[-1])
            gaps.append((g["name"], ends))
        # the runs between gates, walked round the ring from the first gate's far side
        cuts = sorted([(min(e), max(e), n) for n, e in gaps])
        L = sr[-1]
        runs = []
        for k, (a0, a1, n) in enumerate(cuts):
            b0 = cuts[(k + 1) % len(cuts)][0] + (L if k == len(cuts) - 1 else 0.0)
            ss = np.arange(a1, b0, 0.25)
            ss = np.append(ss, b0)
            P = np.column_stack([np.interp(ss % L, sr, ring[:, 0]), np.interp(ss % L, sr, ring[:, 1])])
            runs.append({"from_gate": n, "to_gate": cuts[(k + 1) % len(cuts)][2], "s": ss, "edge": P})
        out_runs = []
        for r in runs:
            P = r["edge"]
            tg = np.gradient(P, axis=0)
            tg /= np.linalg.norm(tg, axis=1)[:, None]
            nl = np.stack([-tg[:, 1], tg[:, 0]], -1)
            probe = P + nl * 0.5
            if inside_polygon(probe[:, 0], probe[:, 1], self.boundary).mean() < 0.5:
                nl = -nl
            line = P + nl * (EDGING_W / 2)
            # the cheeks: from the gate's edge point (as a cubic) out to its flare end, turning away from the mouth
            def cheek(gname, end_pt, toward_run):
                g = self.gates[gname]
                k = int(np.argmin([np.hypot(*(np.asarray(q) - end_pt)) for q in g["edge_points"]]))
                ep, fe = np.asarray(g["edge_points"][k], float), np.asarray(g["flare_ends"][k], float)
                u = np.linspace(0, 1, 9)[:, None]
                c1 = ep + g["out"] * 0.35
                c2 = fe - _unit(fe - ep) * 0.2
                return (1 - u) ** 3 * (ep + toward_run * 0.0) + 3 * u * (1 - u) ** 2 * c1 + 3 * u ** 2 * (1 - u) * c2 + u ** 3 * fe
            c0 = cheek(r["from_gate"], P[0], nl[0])[::-1]
            c1 = cheek(r["to_gate"], P[-1], nl[-1])
            full = np.vstack([c0[:-1], line, c1[1:]])
            full, _ = resample(full, 0.1)
            el = self.edge_level(full[:, 0], full[:, 1])
            # out on a cheek, the surface as the website draws it there (its pavement, the promenade floor where higher)
            lev = np.where(self.garden_edge(full[:, 0], full[:, 1]) > 0, el, self.visible_surface(full[:, 0], full[:, 1], el))
            out_runs.append({"from_gate": r["from_gate"], "to_gate": r["to_gate"], "line": full, "pavement": lev, "top": lev + EDGING_UP})
        mouths = {}
        for g in self.gates.values():
            ep, fe = np.asarray(g["edge_points"], float), np.asarray(g["flare_ends"], float)
            inner = ep - g["out"] * EDGING_W  # across the edging's own width too, so the setts meet the gravel
            poly = np.array([inner[0], ep[0], fe[0], fe[1], ep[1], inner[1]])
            mouths[g["name"]] = {"polygon": poly, "level": float(self.edge_level(g["centre"][0:1], g["centre"][1:2])[0]),
                                 "clear_m": g["clear_m"], "centre": g["centre"], "out": g["out"]}
        self.edging = {"runs": out_runs, "mouths": mouths, "width_m": EDGING_W, "up_m": EDGING_UP}
        # the edge seats
        prom = self.plot["promenade"]["south_edge_y"]
        self._edge_seat("edge_seat_promenade", lambda P: (P[:, 1] > prom - 1.0) & (P[:, 0] > 1.8) & (P[:, 0] < 15.8))
        g = self.gates["main"]
        for side, sg in (("west", -1.0), ("east", 1.0)):
            self._edge_seat(f"edge_seat_gate_{side}", None, gate="main", sense=sg, length=5.0)

    EDGE_RAMP = 2.2  # the edge seats rise 0.315 m off the edging over two arcs this long: radius 3.92 m

    def _edge_seat(self, name, select, gate=None, sense=1.0, length=5.0):
        """A backless seat ribbon riding the edging's centreline: chosen by `select` on the centreline's points, or
        `length` metres along the edge from a gate's mouth, `sense` saying which way round."""
        runs = self.edging["runs"]
        if select is not None:
            best = None
            for r in runs:
                m = select(r["line"])
                if m.any() and (best is None or m.sum() > best[1].sum()):
                    best = (r, m)
            r, m = best
            idx = np.where(m)[0]
            line, top = r["line"][idx], r["top"][idx]
        else:
            g = self.gates[gate]
            gc = g["centre"]
            r = min(runs, key=lambda rr: min(np.hypot(*(rr["line"][[0, -1]] - gc).T)))
            cands = []
            for rr in runs:
                for end in (0, -1):
                    cands.append((float(np.hypot(*(rr["line"][end] - gc))), rr, end))
            cands.sort(key=lambda t: t[0])
            # the two run ends at this gate: pick the one on the `sense` side (east: larger x along the edge)
            pair = cands[:2]
            rr, end = max(pair, key=lambda t: sense * t[1]["line"][t[2]][0])[1:]
            ln = rr["line"] if end == 0 else rr["line"][::-1]
            tp = rr["top"] if end == 0 else rr["top"][::-1]
            # skip the cheek and half a metre of edging, then `length` metres
            dist = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(ln, axis=0).T))])
            on_edge = np.hypot(*(ln - gc).T) > np.hypot(*(np.asarray(g["edge_points"]) - gc).T).max() + 0.6
            k0 = int(np.argmax(on_edge & (np.arange(len(ln)) > 9)))
            sel = (dist >= dist[k0]) & (dist <= dist[k0] + length)
            line, top = ln[sel], tp[sel]
        line, sl = resample(line, 0.04)
        top = np.interp(sl, np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(line, axis=0).T))]), np.interp(np.linspace(0, 1, len(line)), np.linspace(0, 1, len(top)), top))
        tg = np.gradient(line, axis=0)
        tg /= np.linalg.norm(tg, axis=1)[:, None]
        across = np.stack([-tg[:, 1], tg[:, 0]], -1)
        probe = line + across * 0.5
        if inside_polygon(probe[:, 0], probe[:, 1], self.boundary).mean() < 0.5:
            across = -across  # toward the garden
        H = SEAT_H - EDGING_UP
        z = seat_profile(sl, 0.0, float(sl[-1]), H=H, L=self.EDGE_RAMP)
        self._ribbon(name, line, across, top, z, np.zeros(len(sl)), np.zeros(len(sl)), front=np.zeros(len(sl)), on="edge")

    def _gravel_edge(self, p, dirn, clear=0.15):
        """From p, step along dirn until clear of every channel's gravel by `clear`: the point just outside the edge."""
        dirn = _unit(dirn)
        for k in range(200):
            q = p + dirn * (0.05 * k)
            if all(float(to_polyline(q[0:1], q[1:2], hp["points"])[0][0]) - float(np.max(hp["width"])) / 2 > clear - 1e-9
                   for hp in self.paths.values()):
                return q
        return p

    def _confluence(self):
        """The confluence under the north trees, past K where the channels have gathered into one stream: the serpentine
        stands on its east bank, an S of seat (plan radius SERP_R at its tightest) whose back changes sides at the middle.
        Its west bay, back to the north, faces south-south-west to the Bower over a teardrop of gravel swelling off the
        stream; its east bay, back to the south, faces out to the north-north-east over a leaf of its own. The middle is
        flat and backless, and is where one steps from one to the other."""
        L = self.S.get("serp_l", SERP_L)
        kap0 = 1.0 / SERP_R
        chord = _unit(np.array(self.S["serp_chord"], float))
        thc = math.atan2(chord[1], chord[0])
        ss = np.arange(0.0, L + 1e-9, 0.04)
        amp = kap0 * L / (2 * np.pi)
        th = thc + amp - amp * (1 - np.cos(2 * np.pi * ss / L))
        rel = np.column_stack([np.concatenate([[0.0], np.cumsum(np.cos(th[:-1]) * np.diff(ss))]),
                               np.concatenate([[0.0], np.cumsum(np.sin(th[:-1]) * np.diff(ss))])])
        # the west end ramps up out of the stream's east edge, a little past the confluence
        sw = self.s_K + self.S["serp_from_K"]
        p, d, nl, hw, lev = self.path_frame("north", sw)
        start = self._gravel_edge(p, -nl, clear=-0.05)
        line = start + rel
        across = np.column_stack([-np.sin(th), np.cos(th)])  # left of travel: north-ish
        base = np.full(len(ss), lev)
        self.K_level = lev
        z = seat_profile(ss, 0.0, L)
        mid = L / 2
        tilt = TILT * np.clip((mid - ss) / 0.8, -1, 1) * z / SEAT_H  # falls to the north in the west bay, to the south in the east
        bays = [(0.6, mid - 1.1, 1.0, BACK_TOP), (mid + 1.1, L - 0.6, -1.0, BACK_TOP)]  # the inner feet stand in the berm, clear of the crossover
        backs = np.where(ss < mid - 0.8, 1.0, np.where(ss > mid + 0.8, -1.0, 0.0))
        self._ribbon("serpentine", line, across, base, z, tilt, backs, crossover=(mid - 0.8, mid + 0.8), bays=bays, front=-backs)
        nrm = np.array([-chord[1], chord[0]])  # north-north-east
        km = int(np.searchsorted(ss, mid))
        # the west teardrop: in under the west bay's front (south side) to its kick, from the stream to the crossover,
        # and back to the stream in one convex curve
        front_w = (line - across * (SEAT_W / 2 - KICK_IN - 0.02))[:km + 1]
        pa, da, na, ha, _ = self.path_frame("north", sw - 4.2)
        a_pt = pa - na * (ha - 0.1)
        c_pt = front_w[-1]
        tc = _unit(front_w[-1] - front_w[-6])
        arc = catmull([c_pt, c_pt + tc * 0.5 - nrm * 0.9, (c_pt + a_pt) / 2 - nrm * 1.6 - chord * 0.3, a_pt + nrm * 0.2 - chord * 0.6, a_pt], 10)
        west = np.vstack([p[None, :], front_w[::5], arc[1:]])
        self.places["confluence"] = {"outline": west, "level": lev, "surface": "bound gravel",
                                     "note": "the serpentine's west bay: a teardrop swelling off the gathered stream, facing the Bower"}
        # the east leaf: in under the east bay's front (north side) from the crossover to the east end, and round
        front_e = (line + across * (SEAT_W / 2 - KICK_IN - 0.02))[km:]
        e_end = front_e[-1]
        # its outer edge one convex arc from the east tip back to the crossover: a leaf pointed at both ends
        u_ = np.linspace(0.0, 1.0, 40)[:, None]
        ctl = (front_e[0] + e_end) / 2 + nrm * self.S["serp_lobe"] + chord * 0.4
        lobe = (1 - u_) ** 2 * e_end + 2 * u_ * (1 - u_) * ctl + u_ ** 2 * front_e[0]
        east = np.vstack([front_e[::5], lobe[1:-1]])
        self.places["confluence_out"] = {"outline": east, "level": lev, "surface": "bound gravel",
                                         "note": "the serpentine's east bay: a leaf of gravel facing out to the north-north-east, reached over the flat middle of the seat"}

    def _hide(self):
        """The hide, grown off the west channel's boardwalk out into the bog like a leaf off a stem: a leaf of platform
        LEAF_L from its broad base at the boardwalk's edge to its pointed far tip, a hood of ARCH_N arches each in its own
        plane, springing from two bundled feet at the leaf's ends and leaning from ARCH_PHI[0] to ARCH_PHI[1] degrees off
        the vertical toward the leaf's back, and a ribbon of seat along the back edge under the low arches. The open side
        faces the bog's pools. The arches stand beside the boardwalk, never over it."""
        # it grows west into the bog's south-western lobe from the boardwalk's outer edge, its back to the meadow and its
        # open side to the bog, the pools and the Bower beyond
        toward = self.S["hide_to"]
        sm = self._s_near("west", self.S["hide_near"])
        p, d, nl, hw, lev = self.path_frame("west", sm)
        side = nl if np.dot(nl, toward - p) > 0 else -nl
        f0 = p + side * (hw + 0.15)
        along = _unit(toward - f0)
        f1 = f0 + along * LEAF_L
        left = np.array([-along[1], along[0]])
        out = -left if np.dot(left, self.c - f0) > 0 else left  # the back: away from the Bower
        axis_mid = (f0 + f1) / 2
        feet = [f0, f1]
        R = ((LEAF_L / 2) ** 2 + ARCH_RISE ** 2) / (2 * ARCH_RISE)
        phis = np.linspace(ARCH_PHI[0], ARCH_PHI[1], ARCH_N)
        xs = np.linspace(-LEAF_L / 2, LEAF_L / 2, 121)
        rho = np.sqrt(np.maximum(R * R - xs ** 2, 0.0)) - (R - ARCH_RISE)
        # the seat: a crescent along the back, concave toward the open side, its back edge in under the low arches
        Rr = 5.0
        x = np.linspace(-2.6, 2.75, 135)
        off_c = 1.85 - SEAT_W / 2 - (Rr - SEAT_W / 2 - np.sqrt((Rr - SEAT_W / 2) ** 2 - x ** 2))
        line = axis_mid[None, :] + along[None, :] * x[:, None] + out[None, :] * off_c[:, None]
        tg = np.gradient(line, axis=0)
        tg /= np.linalg.norm(tg, axis=1)[:, None]
        across = np.stack([-tg[:, 1], tg[:, 0]], -1)
        across *= np.sign(np.einsum("ij,j->i", across, out))[:, None]
        ss = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(line, axis=0).T))])
        z = seat_profile(ss, 0.0, ss[-1])
        self._ribbon("hide", line, across, np.full(len(x), lev), z, TILT * z / SEAT_H, np.zeros(len(x)), front=np.full(len(x), -1.0), on="platform")
        # the leaf: its back side reaches past the seat or the lowest arch, its open side about 1.35 m; broad at the
        # base where it meets the boardwalk, pointed at the far tip
        back_edge = line + across * (SEAT_W / 2)
        reach_seat = np.interp(xs, x, np.einsum("ij,j->i", back_edge - axis_mid, out), left=0.0, right=0.0) + 0.12
        reach_arch = rho * math.sin(math.radians(ARCH_PHI[1])) + 0.10
        u = (xs + LEAF_L / 2) / LEAF_L  # 0 at the base, 1 at the far tip
        tip = np.clip((1.0 - u) / 0.22, 0, 1) ** 0.6
        back = np.maximum(np.maximum(reach_seat, reach_arch), 1.1) * tip
        front = (1.1 + 0.25 * np.sin(np.pi * np.clip(u / 0.7, 0, 1))) * tip
        outer = axis_mid[None, :] + along[None, :] * xs[:, None] + out[None, :] * back[:, None]
        inner = axis_mid[None, :] + along[None, :] * xs[:, None] - out[None, :] * front[:, None]
        base = [axis_mid - along * (LEAF_L / 2 + 0.13) - out * 1.1, axis_mid - along * (LEAF_L / 2 + 0.13) + out * back[0]]
        outline = np.vstack([base[0][None, :], inner, outer[::-1], base[1][None, :]])
        self.hide = {"s": sm, "level": lev, "axis_mid": axis_mid, "along": along, "out": out, "feet": feet, "arch_R": R, "arch_rise": ARCH_RISE,
                     "arch_phi_deg": phis.tolist(), "leaf_x": xs, "leaf_back": back, "leaf_front": front,
                     "outline": outline, "path": "west", "half_width_path": hw, "tip": f1}

    def _deck_wave(self):
        """The deck's bench: its outer five strakes lifting into a ribbon of seat along the swell, facing the pool. It is a
        wave of two humps: between them it dips back into the deck where the cross link leaves through bay B3, so that
        the way out is level. Each hump carries one bay of back, its feet kept clear of the piers."""
        s0, s1 = self.deck_wave_s
        sel = (self.walk_s >= s0) & (self.walk_s <= s1)
        line = self.deck_oe[sel] + self.deck_oe_n[sel] * (0.01 + SEAT_W / 2)
        line, sl = resample(line, 0.04)
        ss = np.interp(sl, np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(self.deck_oe[sel], axis=0).T))]) /
                       np.sum(np.hypot(*np.diff(self.deck_oe[sel], axis=0).T)) * sl[-1], self.walk_s[sel])
        nn = np.gradient(line, axis=0)
        nn /= np.linalg.norm(nn, axis=1)[:, None]
        nn = np.stack([-nn[:, 1], nn[:, 0]], -1)
        z0 = np.interp(ss, self.walk_s, self.deck_level)
        L = float(sl[-1])
        # the dip: centred where the link leaves, wide enough for its gravel and a hand's breadth either side
        k = int(np.argmin(np.hypot(*(line - self.spur_at).T)))
        if np.hypot(*(line[k] - self.spur_at)) < 1.0:
            gap = (sl[k] - (LINK_W / 2 + 0.25), sl[k] + (LINK_W / 2 + 0.25))
            humps = [(0.0, gap[0]), (gap[1], L)]
        else:  # the link leaves the deck before the bench begins: one hump
            gap = None
            humps = [(0.0, L)]
        z = np.max([seat_profile(sl, *hp) for hp in humps], axis=0)
        z = np.maximum(z, 0.0)
        piers = np.asarray(self.P)
        bays, clear_min = [], np.inf
        for hi_, (h0, h1) in enumerate(humps):
            best = None
            # the first hump's start lies on the deck's reverse bend by B2: its foot stands past it
            for a0 in (np.arange(*self.S["wave_a0"], 0.05) if hi_ == 0 and gap is not None else np.arange(0.5, 1.21, 0.05)):
                for a1 in np.arange(0.5, 1.21, 0.05):
                    fs = [h0 + a0, h1 - a1]
                    pts = np.array([line[int(np.clip(np.searchsorted(sl, f_), 0, len(sl) - 1))] for f_ in fs])
                    clear = float(np.min(np.hypot(*(pts[:, None, :] - piers[None, :, :]).transpose(2, 0, 1))))
                    score = min(clear, 0.9) * 10 - 0.5 * (a0 + a1)
                    if best is None or score > best[0]:
                        best = (score, fs, clear)
            # a short hump (its seat barely reaching full height) carries a lower back, so that its ribs' arches,
            # springing from feet down near the deck, bend no tighter than 3 m
            bays.append((best[1][0], best[1][1], 1.0, BACK_TOP if best[1][1] - best[1][0] > 4.2 else 0.72))
            clear_min = min(clear_min, best[2])
        self.deck_wave_pier_clear = clear_min
        back = np.zeros(len(sl))
        for f0, f1, _, _ in bays:
            back[(sl >= f0) & (sl <= f1)] = 1.0
        self._ribbon("deck_wave", line, -nn, z0, z, TILT * z / SEAT_H, back, deck_s=ss, bays=bays, front=np.full(len(sl), -1.0), on="deck",
                     dip=None if gap is None else (float(gap[0]), float(gap[1])))

    def _stones(self):
        rng = np.random.default_rng(12)
        self.seat = self.basin + np.array([math.cos(math.radians(22)), math.sin(math.radians(22))]) * 0.85
        target = self.S["stones_target"] + self.c
        i = int(np.argmin(np.hypot(*(self.walk - target).T)))
        p, n, hi, ho, z = self.deck_frame(self.walk_s[i])
        start = p + n * (hi + 0.45) if np.dot(n, self.seat - p) > 0 else p - n * (ho + 0.45)
        b6 = self.bay["stones"]
        # over the ridge and down into the west channel where it comes in close
        sj = self._s_near("west", self.S["stones_join"])
        pj, dj, nj, hj, lj = self.path_frame("west", sj)
        if np.dot(nj, b6 - pj) < 0:
            nj = -nj
        end = pj + nj * (hj + 0.25)
        guides = [start, (start + self.seat) / 2 + np.array([0.0, 0.25]), self.seat + (start - self.seat) / np.linalg.norm(start - self.seat) * 0.9,
                  self.seat + np.array([-0.2, 0.9]), b6, b6 + np.array([-1.1, 1.0]), (b6 + end) / 2 + np.array([0.3, 0.6]), end]
        line, s = resample(catmull(guides, 16), 0.05)
        out, pos = [], 0.0
        while pos < s[-1]:
            q = line[int(np.searchsorted(s, pos).clip(0, len(s) - 1))]
            if np.hypot(*(q - self.seat)) > 0.75:
                size = float(rng.uniform(0.45, 0.7))
                out.append((q + rng.uniform(-0.07, 0.07, 2), size, float(rng.uniform(0, 2 * np.pi))))
            pos += rng.uniform(0.6, 0.68)
        self.stones = out
        self.stones_line = line


    # --- the height function ----------------------------------------------------------

    def fields(self, x, y, upto="all"):
        """h(x, y) and the measures the ground cover and the planting are chosen by. `upto` stops early: base, prebog, deck."""
        with np.errstate(invalid="ignore", over="ignore"):
            return self._fields(x, y, upto)

    def _fields(self, x, y, upto):
        x, y = np.asarray(x, float), np.asarray(y, float)
        c, pc = self.c, self.pc
        out = {}
        r = np.hypot(x - c[0], y - c[1])
        bearing = np.arctan2(y - c[1], x - c[0])
        th = np.arctan2(y - pc[1], x - pc[0])
        s = np.hypot(x - pc[0], y - pc[1]) - self.pool_r(th)
        # the hollow: from the shore up to the rim at r 5.3
        sp, rim = np.maximum(s, 0.0), np.maximum(5.3 - r, 0.0)
        u = np.clip(sp / (sp + rim + 1e-9), 0.0, 1.0)
        hollow = -0.38 * (0.5 + 0.5 * np.cos(np.pi * u))
        d = np.maximum(-s, 0.0)
        bank = -0.38 - 0.57 * smooth(0.0, 1.0, d)
        beach = np.maximum(-0.38 - d / 8.0, -0.95)
        shelf = -0.38 - 0.27 * smooth(0.0, 0.25, d) - 0.35 * smooth(0.75, 1.1, d)
        wb, ws = window(th, -100, -10, 20), window(th, 160, 250, 20)
        under = bank * (1 - wb - ws) + beach * wb + shelf * ws
        dk = np.hypot(x - self.pocket[0], y - self.pocket[1])
        under = smin(under, -1.20 + 0.45 * (dk / 0.8) ** 2, 0.08)
        h = np.where(s > 0.0, hollow, under)
        # outside the rim: a gentle fall to the south-west, soft undulation, a rise under the woodland edge
        ne = ((x - c[0]) + (y - c[1])) * math.sqrt(0.5)
        fall = self.S["fall"] * ne
        fall = np.where(fall > 0, 0.18 * np.tanh(fall / 0.18), fall)
        roll = 0.07 * np.sin(2 * np.pi * x / 6.3 + 0.7) * np.cos(2 * np.pi * y / 5.9 + 0.3) + 0.035 * np.sin(2 * np.pi * (x + y) / 9.1) + 0.05 * ripple(x, y, 3.5, 1.0)
        wood = self.S["wood"] * window(bearing, 40, 150, 40) * smooth(8.5, 15.0, r) * (1 - 0.4 * smooth(19.0, 26.0, r))
        h = h + smooth(6.4, 9.0, r) * (fall + roll + wood)
        # at a boundary the ground comes to the pavement's level, flat for the last metre
        d_bound = self.garden_edge(x, y)
        if self.boundary is not None:
            e_lev = self.edge_level(x, y)
            h = e_lev + (h - e_lev) * smooth(1.0, 4.0, d_bound)
        # the seep hummock, cut away on its pool side where the rock face stands, and its ridge running out
        hx, hy = x - self.hummock[0], y - self.hummock[1]
        dh = np.hypot(hx, hy)
        front = hx * self.to_c[0] + hy * self.to_c[1]
        lateral = np.abs(-hx * self.to_c[1] + hy * self.to_c[0])
        hum = 0.75 * 0.5 * (1 + np.cos(np.pi * np.clip(dh / 1.75, 0, 1)))
        hum = hum * (1 - 0.85 * smooth(0.25, 0.7, front) * (1 - smooth(0.6, 1.15, lateral))) - 0.8 * np.maximum(dh - 1.75, 0.0)
        ridge_d, ridge_t, _ = to_polyline(x, y, np.array([self.hummock, self.ridge_end]))
        ridge = (0.5 - 0.25 * ridge_t) * 0.5 * (1 + np.cos(np.pi * np.clip(ridge_d / 1.3, 0, 1))) - 0.8 * np.maximum(ridge_d - 1.3, 0.0)
        h = smax(h, smax(hum, ridge, 0.12), 0.18)
        db = np.hypot(x - self.basin[0], y - self.basin[1])
        h = np.minimum(h, BASIN_WL - 0.12 + 1.53 * db ** 2)
        dp = np.min(np.hypot(x[..., None] - self.P[:, 0], y[..., None] - self.P[:, 1]), axis=-1)
        pier = smooth(0.6, 1.4, dp)
        out.update(d_bound=d_bound, r=r, bearing=bearing, th=th, s=s, d_hum=dh, front=front, d_basin=db, ridge_d=ridge_d, w_beach=wb, w_shelf=ws, d_pier=dp)
        if upto == "base":
            out["h"] = h * pier
            return out
        # the runnel lies in a shallow valley of its own: the ground falls along it, no trench, no banks
        dr, tr, _ = to_polyline(x, y, self.runnel, reach=2.0)
        if hasattr(self, "runnel_t"):
            bed = self.runnel_bed(tr)
            hw = self.runnel_hw(np.clip(tr / self.runnel_main, 0, 1))
            depth = 0.03 + 0.03 * (0.5 + 0.5 * np.sin(tr * 17.0))
            channel = bed + depth * np.minimum(dr / hw, 1.0) ** 2
            r0 = self.runnel[0]
            d0 = (self.runnel[1] - r0) / np.linalg.norm(self.runnel[1] - r0)
            behind = np.maximum(-((x - r0[0]) * d0[0] + (y - r0[1]) * d0[1]), 0.0)
            valley = bed + depth + np.maximum(dr - hw, 0.0) / 6.0 + 1.5 * np.maximum(dr - hw - 0.7, 0.0) + 4.0 * behind
            w = smooth(0.0, 0.25, dr - hw)
            near = np.isfinite(dr)
            cut = smin(h, valley, 0.05)
            h = np.where(near, channel * (1 - w) + cut * w, h)
        # the overflow, out through bay B8
        do, to, _ = to_polyline(x, y, self.overflow, reach=3.0)
        if hasattr(self, "bog_floor_in"):
            obed = self.overflow_bed(to)
            h = np.where(np.isfinite(do), smin(h, obed + 0.05 * np.minimum(do / 0.25, 1.0) ** 2 + 0.45 * np.maximum(do - 0.25, 0.0), 0.05), h)
        out.update(d_runnel=dr, t_runnel=tr, d_over=do, t_over=to)
        # the bog: an irregular shallow hollow, hummocks, a few pools of open water; and the wet swale beyond
        q = self.bog_q(x, y)
        dsw, tsw, _ = to_polyline(x, y, self.swale, reach=3.0)
        out.update(bog_q=q, d_swale=dsw)
        if upto == "prebog":
            out["h"] = h * pier
            return out
        hummocks = 0.05 + 0.05 * ripple(x, y, 0.55, 3.0)
        dip = np.zeros_like(x)
        for pool in self.bog_pools:
            dpl = np.hypot(x - pool["centre"][0], y - pool["centre"][1])
            dip = np.maximum(dip, 0.10 * np.clip(1 - (dpl / pool["r"]) ** 2, 0, 1) + 0.04 * smooth(pool["r"] * 1.4, 0.0, dpl))
            hummocks = hummocks * smooth(pool["r"] * 0.6, pool["r"] * 1.6, dpl)
        floor = h - BOG_D + hummocks - dip
        h = floor + (h - floor) * smooth(0.05, 1.12, q)
        swale = 0.13 * (1 - smooth(0.4, 1.7, dsw)) * smooth(0.0, 0.08, tsw) * np.isfinite(dsw)
        h = h - np.where(np.isfinite(dsw), swale * (1 - smooth(0.6, 1.0, 1 - np.minimum(q, 1.0))), 0.0)
        # under the deck the ground keeps clear of the stringers
        dout, dz = self.deck_out(x, y)
        h = np.where(np.isfinite(dout), smin(h, dz - 0.26 + 0.45 * np.maximum(dout - 0.15, 0.0), 0.06), h)
        out.update(deck_out=dout)
        if upto == "deck":
            out["h"] = h * pier
            return out
        # the paths: bound gravel 2.5 cm proud, the ground graded to it; the boardwalk leaves the wet ground alone.
        # d_path is reported as the distance to the nearest path EDGE plus PATH_W / 2, so that rules written for a 1.5 m path
        # hold; d_edge2 is the distance to the edge of the next nearest channel or place (an island lies between the two)
        near_edge = np.full(x.shape, np.inf)
        second = np.full(x.shape, np.inf)

        def take(e):
            nonlocal near_edge, second
            second = np.where(e < near_edge, near_edge, np.minimum(second, e))
            near_edge = np.minimum(near_edge, e)
        gravel = np.full(x.shape, 9.0)  # signed distance to the edge of the bound gravel, negative inside: one surface
        order = list(self.paths.values())
        if self.boundary is not None:  # the trunks last, so that where a channel shares one's centreline the trunk's levels hold
            order = [p for n, p in self.paths.items() if n not in ("centre", "north")] + [self.paths["centre"], self.paths["north"]]
        # how far outside every path's gravel each point is (negative inside one): a path's edge falls away only where
        # no other path's gravel goes on, so where two paths overlap one's edge makes no dip in the other's walking line
        geo, all_edge = [], np.full(x.shape, np.inf)
        for path in order:
            dpth, tpth, _ = to_polyline(x, y, path["points"], reach=3.5)
            geo.append((dpth, tpth))
            if np.isfinite(dpth).any():
                hw0 = np.interp(tpth * path["s"][-1], path["s"], path["width"]) / 2
                bw0 = np.interp(tpth * path["s"][-1], path["s"], path.get("board_in", np.zeros(len(path["s"]))))
                all_edge = np.minimum(all_edge, np.where(np.isfinite(dpth) & (bw0 < 0.1), dpth - hw0, np.inf))
        for path, (dpth, tpth) in zip(order, geo):
            if not np.isfinite(dpth).any():
                continue
            ss = tpth * path["s"][-1]
            hw = np.interp(ss, path["s"], path["width"]) / 2
            take(dpth - hw)
            level = np.interp(ss, path["s"], path["level"])
            bw = np.interp(ss, path["s"], path["boardwalk"])
            d_in = np.interp(ss, path["s"], path.get("board_in", np.zeros(len(path["s"]))))
            gravel = np.where(np.isfinite(dpth) & (d_in < 0.1), np.minimum(gravel, dpth - hw), gravel)  # tucked 10 cm under the boards' end
            # graded to the path's level wherever it is gravel, and on under the boards' first BOARD_HOLD metres (a hair
            # below their top), so that the ground meets their end at their height even where it is sampled on a coarse
            # grid; only past that is the wet ground let go of, and kept below the boards
            w = (1 - smooth(hw, hw + 1.2, dpth)) * (1 - smooth(BOARD_HOLD, BOARD_HOLD + 0.4, d_in))
            w = np.where(np.isfinite(dpth), w, 0.0)
            # the gravel's surface is the path's level; just outside it the ground sits 2.5 cm lower
            # (not within GATE_KEEP of the park's edge: the gate mouths keep the edge they were set against)
            keep = 1 - smooth(GATE_KEEP, GATE_KEEP + 0.5, d_bound) if self.boundary is not None else 0.0
            drop = smooth(hw - 0.02, hw + 0.25, dpth) * np.maximum(smooth(-0.02, 0.25, all_edge), keep)
            h = h * (1 - w) + (level - 0.005 * smooth(0.0, 0.1, d_in) - 0.025 * drop) * w
            under = np.isfinite(dpth) & (d_in > 0.1) & (dpth < hw + 0.05)
            h = np.where(under, np.minimum(h, level - 0.005 - 0.035 * smooth(BOARD_HOLD, BOARD_HOLD + 0.2, d_in)), h)
        # a level place that lies over a path takes the path's ground across the path's width, and blends from it to its
        # own level beyond the path's edge over a run long enough to keep 1 in 30 on average (1 in 20 at the steepest
        # of the easing), so it makes no step in anyone's walking line; where no path crosses it, it stays level
        path_h, d_pe = h.copy(), near_edge.copy()
        for pl in getattr(self, "places", {}).values():
            ol = np.asarray(pl["outline"])
            de, _, _ = to_polyline(x, y, np.vstack([ol, ol[:1]]), reach=3.0)
            inside = inside_polygon(x, y, ol)
            de = np.where(inside, -np.where(np.isfinite(de), de, 3.0), de)
            take(de)
            gravel = np.where(np.isfinite(de), smin(gravel, de, GRAVEL_FILLET), gravel)
            w = np.where(np.isfinite(de), 1 - smooth(0.0, 1.2, de), 0.0)
            gap = path_h - pl["level"]
            run = np.clip(np.abs(gap) * PLACE_BLEND, 0.4, 3.0)
            wp = np.where(np.isfinite(d_pe), 1 - smooth(0.0, run, np.maximum(d_pe, 0.0)), 0.0)
            target = pl["level"] + gap * wp
            h = h * (1 - w) + (target - 0.025 * smooth(-0.02, 0.25, de) * (1 - wp)) * w
        out["d_gravel"] = gravel
        # the berms: under every seat on the ground the land itself swells, rising and falling with the ribbon, from
        # behind its dark kick (set KICK_IN back under the front edge) to its back edge, and running back from there into
        # the planting. Along the deck's bench only the part outside the deck's edge.
        berm = np.zeros(x.shape)
        for name, sp in getattr(self, "seat_specs", {}).items():
            if sp.get("on") in ("platform", "edge"):
                continue
            line = sp["line"][::6]
            db, tb, side = to_polyline(x, y, line, reach=2.2)
            near = np.isfinite(db) & (db < SEAT_W / 2 + BERM_RUN + 0.2)
            if not near.any():
                continue
            L = float(sp["s"][-1])
            sb = tb * L
            tg = np.gradient(line, axis=0)
            left = np.stack([-tg[:, 1], tg[:, 0]], -1)
            sgn = 1.0 if np.einsum("ij,ij->i", left, sp["across"][::6]).mean() > 0 else -1.0
            u = side * sgn  # across the seat, toward +across
            # past either end of the line the berm ends with the ribbon, which is down at the floor there
            hb = np.clip(np.interp(sb, sp["s"], sp["z"]) - STRAKE_T - 0.03, 0.0, None)
            fr = np.convolve(np.pad(sp["front"], 6, mode="edge"), np.ones(13) / 13, mode="valid")  # eased over 0.5 m
            bs = -np.interp(sb, sp["s"], fr)  # +1: the back is toward +across
            a = np.abs(bs)
            v = u * np.where(bs >= 0, 1.0, -1.0)  # toward the back
            k = SEAT_W / 2 - KICK_IN  # the kick's plane, from the centreline
            behind = np.clip((v - SEAT_W / 2 - 0.03) / BERM_RUN, 0.0, 1.0)
            fallp = (1 - behind) ** 1.6  # falls quickly from the back edge, then eases into the planting
            one = smooth(-k + 0.12, -k + 0.26, v) * fallp  # rising a full mesh cell behind the kick, so no facet shows in front of it
            both = np.zeros_like(u)  # at a backless crossover the two kicks close the space under it
            prof = a * one + (1 - a) * both
            if sp.get("on") == "deck":
                prof = prof * smooth(SEAT_W / 2 - 0.02, SEAT_W / 2 + 0.06, v)
            ends = smooth(-0.3, 0.0, sb + 0.0) * smooth(L + 0.3, L, sb)
            H = np.where(near, hb * prof * ends, 0.0)
            base = np.interp(sb, sp["s"], sp["base_z"])
            fall = np.where(near, (1 - smooth(SEAT_W / 2 + 0.3, SEAT_W / 2 + BERM_RUN + 0.2, v)) * ends * smooth(-k - 0.3, -k, v), 0.0)
            fall = fall * smooth(0.0, BERM_CLEAR, np.where(np.isfinite(d_pe), d_pe, 9.0))  # never into a path's walking width
            lift = np.maximum(base + H - h, 0.0) * fall
            h = h + np.where(near, lift, 0.0)
            berm = np.maximum(berm, np.where(near, lift, 0.0))
        out["berm"] = berm
        if self.boundary is not None:  # nothing of the garden spills past the boundary: the pavement's level there
            beyond = self.pave_or(x, y, self.beyond_level(x, y, e_lev))
            beyond = np.where(self.beyond_level(x, y, -1.0) > -1.0, np.maximum(beyond, PROMENADE_TOP), beyond)  # the promenade floor over the pavement's last fall
            h = np.where(d_bound < 0.0, beyond, h)
            out["d_gravel"] = np.where(d_bound < 0.0, np.maximum(out["d_gravel"], -d_bound), out["d_gravel"])
        out.update(d_path=near_edge + PATH_W / 2, d_edge=near_edge, d_edge2=second)
        h = h * pier
        if upto == "all" and getattr(self, "board_strips", None):
            h = self._board_shape(x, y, h, out["d_gravel"])
        out["h"] = h
        return out

    def gravel_sdf(self, x, y):
        """The signed distance to the edge of the bound gravel (negative inside): every channel off its boardwalk, and
        every place, filleted where it swells off a channel. The same as fields()'s d_gravel, without the rest."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        g = np.full(x.shape, 9.0)
        with np.errstate(invalid="ignore", over="ignore"):
            for path in self.paths.values():
                d, t, _ = to_polyline(x, y, path["points"], reach=3.0)
                ss = t * path["s"][-1]
                hw = np.interp(ss, path["s"], path["width"]) / 2
                bw = np.interp(ss, path["s"], path["boardwalk"])
                d_in = np.interp(ss, path["s"], path.get("board_in", np.zeros(len(path["s"]))))
                g = np.where(np.isfinite(d) & (d_in < 0.1), np.minimum(g, d - hw), g)
            for pl in self.places.values():
                ol = np.asarray(pl["outline"])
                de, _, _ = to_polyline(x, y, np.vstack([ol, ol[:1]]), reach=3.0)
                de = np.where(inside_polygon(x, y, ol), -np.where(np.isfinite(de), de, 3.0), de)
                g = np.where(np.isfinite(de), smin(g, de, GRAVEL_FILLET), g)
        return g

    EDGE_KINDS = ("road_sw", "road_se", "road_e", "wall", "lane", "promenade")

    def _edge_kinds(self):
        """What lies beyond each point of the park edge: which road's pavement, the 27 m building's wall, the lane round
        the 10 m building, or the promenade; by the nearest of the plot's lines."""
        L = self.plot["lines"]
        lines = {"road_sw": [L["sw_back_of_kerb"]], "road_se": [L["se_back_of_kerb"]], "road_e": [L["turn_back_of_kerb"], L["east_road_back_of_kerb"]],
                 "wall": [L["wall_27m_west"]], "lane": [L["building_10m_footprint"]],
                 "promenade": [[[-60.0, self.plot["promenade"]["south_edge_y"]], [90.0, self.plot["promenade"]["south_edge_y"]]]]}
        P = self.boundary
        best, kind = np.full(len(P), np.inf), np.zeros(len(P), int)
        for k, name in enumerate(self.EDGE_KINDS):
            for ln in lines[name]:
                d, _, _ = to_polyline(P[:, 0], P[:, 1], np.asarray(ln, float))
                m = d < best
                best[m], kind[m] = d[m], k
        return kind

    def edge_kind_at(self, x, y):
        """The kind (index into EDGE_KINDS) of the park edge nearest each point."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        _, t, _ = to_polyline(x, y, self._edge_ring)
        i = np.clip(np.round(t * self._edge_s[-1] / (self._edge_s[-1] / len(self.boundary))).astype(int), 0, len(self.boundary) - 1)
        return self.edge_kind[i]

    def _edge_exact(self, x, y):
        """Signed distance to the boundary (positive inside) and the pavement's level at the nearest point of the edge."""
        d, t, _ = to_polyline(x, y, self._edge_ring)
        sd = np.where(inside_polygon(x, y, self.boundary), d, -d)
        if self.plot:
            lev = np.interp(t * self._edge_s[-1], self._edge_s, np.append(self.edge_lev, self.edge_lev[:1]))
        else:
            lev = np.full(np.shape(x), EDGE_LEVEL)
        return sd, lev

    def _edge_fields(self, x, y):
        """The boundary's signed distance and edge level, from a 0.1 m raster over the plot (made once) where it reaches,
        exactly elsewhere: the plot's edge has hundreds of segments, and the height function is asked millions of times."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        if not hasattr(self, "_edge_grid"):
            self._edge_ring = np.vstack([self.boundary, self.boundary[:1]])
            if not hasattr(self, "_edge_s"):
                self._edge_s = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(self._edge_ring, axis=0).T))])
            lo, hi = self.boundary.min(0) - 8.0, self.boundary.max(0) + 8.0
            gx, gy = np.arange(lo[0], hi[0] + 0.1, 0.1), np.arange(lo[1], hi[1] + 0.1, 0.1)
            X, Y = np.meshgrid(gx, gy)
            sd, lev = self._edge_exact(X.ravel(), Y.ravel())
            self._edge_grid = (lo, 0.1, sd.reshape(X.shape), lev.reshape(X.shape))
        lo, st, SD, LV = self._edge_grid
        fx, fy = (x - lo[0]) / st, (y - lo[1]) / st
        ok = (fx >= 0) & (fy >= 0) & (fx < SD.shape[1] - 1) & (fy < SD.shape[0] - 1)
        sd, lev = np.zeros(x.shape), np.zeros(x.shape)
        if ok.any():
            i, j = np.floor(fy[ok]).astype(int), np.floor(fx[ok]).astype(int)
            u, v = fx[ok] - j, fy[ok] - i
            for A, out in ((SD, sd), (LV, lev)):
                out[ok] = (A[i, j] * (1 - u) * (1 - v) + A[i, j + 1] * u * (1 - v) + A[i + 1, j] * (1 - u) * v + A[i + 1, j + 1] * u * v)
        if (~ok).any():
            sd[~ok], lev[~ok] = self._edge_exact(x[~ok], y[~ok])
        return sd, lev

    def edge_level(self, x, y):
        """The pavement's level where it meets the park edge nearest (x, y): what the ground comes to at the edge."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        if self.boundary is None:
            return np.zeros(x.shape)
        return self._edge_fields(x, y)[1]

    def gate_level(self, name):
        g = self.gates[name]["centre"]
        return float(self.edge_level(g[0:1], g[1:2])[0])

    def garden_edge(self, x, y):
        """Signed distance to the garden's edge, positive inside: the boundary polygon, or the circle GARDEN_R about c."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        if self.boundary is None:
            return GARDEN_R - np.hypot(x - self.c[0], y - self.c[1])
        return self._edge_fields(x, y)[0]

    def edge_r(self, bearing_deg):
        """How far from c the garden's edge lies along a bearing."""
        if self.boundary is None:
            return GARDEN_R
        rs = np.linspace(0.5, 60.0, 1200)
        p = self.c[None, :] + rs[:, None] * np.array([math.cos(math.radians(bearing_deg)), math.sin(math.radians(bearing_deg))])
        out = ~inside_polygon(p[:, 0], p[:, 1], self.boundary)
        return float(rs[int(np.argmax(out))]) if out.any() else 60.0

    def heights(self, x, y):
        return self.fields(x, y)["h"]

    def h1(self, x, y):
        return float(self.heights(np.array([x]), np.array([y]))[0])

    def zones(self, f):
        """Ground cover masks (0..1) and wetness."""
        h, s = f["h"], f["s"]
        pool_bed = smooth(WL + 0.06, WL - 0.03, h) * (s < 1.2)
        beach = f["w_beach"] * smooth(-0.24, -0.34, h) * (1 - smooth(0.4, 1.2, s))
        runnel_bed = (1 - smooth(0.12, 0.32, f["d_runnel"])) * (f["t_runnel"] < self.runnel_main)
        pebble = np.maximum.reduce([pool_bed * (1 - f["w_shelf"]), beach, runnel_bed])
        shelf = f["w_shelf"] * smooth(-0.32, -0.42, h) * (1 - smooth(0.4, 1.0, s))
        over = (1 - smooth(0.3, 0.75, f["d_over"])) * (f["t_over"] > self.overflow_shore - 0.02)
        bog = 1 - smooth(0.85, 1.15, f["bog_q"])
        swale = 1 - smooth(0.8, 1.8, f["d_swale"])
        mud = np.maximum.reduce([shelf, over, bog * 0.3, swale * 0.2])
        hummock = 1 - smooth(1.5, 2.2, f["d_hum"])
        banks = (1 - smooth(0.25, 1.1, s)) * (s > -0.6)
        runnel_banks = (1 - smooth(0.4, 1.3, f["d_runnel"])) * (f["t_runnel"] < 1.0)
        ridge = 0.7 * (1 - smooth(0.7, 1.4, f["ridge_d"]))
        basin = 1 - smooth(0.4, 1.0, f["d_basin"])
        moss = np.maximum.reduce([hummock, banks, runnel_banks, ridge, basin, (1 - smooth(1.0, 1.3, f["bog_q"])) * 0.6])
        meadow = smooth(0.0, -2.0, f["d_bound"])  # mown meadow (or pavement) only beyond the garden: inside it everything is planted
        wet = np.maximum.reduce([1 - smooth(0.0, 0.12, h - WL), (1 - smooth(0.12, 0.32, f["d_runnel"])) * (f["t_runnel"] < 1.0),
                                 (1 - smooth(0.6, 1.0, f["bog_q"])) * 0.8, 1 - smooth(0.25, 0.5, f["d_basin"]), 1 - smooth(0.25, 0.4, f["d_over"])])
        return {"moss": moss, "pebble": pebble, "mud": mud, "grass": meadow, "wet": np.clip(wet, 0, 1)}

    def water_outline(self, centre, level, r_max, n=96):
        """A water body's edge as a polygon: where the ground rises through `level`, searched outward from `centre`."""
        out = []
        for a in np.linspace(0, 2 * np.pi, n, endpoint=False):
            rs = np.linspace(0.02, r_max, 160)
            xs, ys = centre[0] + rs * math.cos(a), centre[1] + rs * math.sin(a)
            h = self.heights(xs, ys)
            above = np.where(h > level)[0]
            k = int(above[0]) if len(above) else len(rs) - 1
            out.append((float(xs[k]), float(ys[k])))
        return out


def load_design(path=None):
    return json.loads(Path(path or DESIGN).read_text(encoding="utf-8"))


def design_arg(argv):
    """The --design=<path> among command-line arguments, or None."""
    return next((a.split("=", 1)[1] for a in argv if a.startswith("--design=")), None)


if __name__ == "__main__":
    import time
    t0 = time.time()
    import sys
    site = Site(load_design(design_arg(sys.argv)))
    print(f"site set out in {time.time() - t0:.1f} s")
    for name, p in [("pier P1", site.piers["P1"]), ("basin", site.basin), ("hummock", site.hummock), ("pc", site.pc), ("bog", site.bog), ("overflow bay", site.bay["overflow"])]:
        print(f"{name:10s} ({p[0]:6.2f},{p[1]:6.2f})  h={site.h1(*p):6.3f}")
    for name, path in site.paths.items():
        grade = np.abs(np.diff(path["level"])) / np.diff(path["s"])
        k = curvature(path["points"])
        print(f"path {name}: {path['s'][-1]:.1f} m, width {path['width'].min():.2f}..{path['width'].max():.2f}, level {path['level'].min():.2f}..{path['level'].max():.2f}, "
              f"steepest 1 in {1 / max(grade.max(), 1e-6):.0f}, tightest bend {1 / np.abs(k).max():.1f} m, boardwalk {np.sum(path['boardwalk'] > 0.99) * STEP:.1f} m")
    for j in site.joins:
        print("join", j)
    for name in ("west", "east"):
        ss, r = site.r_along(name, 2.0)
        print(f"r along {name}:", " ".join(f"{v:.1f}" for v in r))
    for b in site.board_ends:
        print(f"boards {b['path']} {b['end']} at {b['at']}: step {b['step_before_m'] * 100:+.1f} cm before, {b['step_after_m'] * 100:+.1f} cm after "
              f"({b['step_on_grid_m'] * 100:+.1f} cm on the web's grid), ramp {b['ramp_m']} m")
    for g in getattr(site, "gate_setts", []):
        print(f"setts {g['gate']} gate, top {g['setts_top_m']:.3f}: {g['path_side_m'] * 100:+.1f} cm over the path ({g['path_side_grid_m'] * 100:+.1f} on grid), "
              f"{g['pavement_side_m'] * 100:+.1f} cm over the pavement ({g['pavement_side_grid_m'] * 100:+.1f} on grid), {g['over_ground_mid_m'] * 100:+.1f} cm over the ground mid-mouth")
    print("deck", f"{site.walk_s[-1]:.1f} m, swell at {site.s_swell:.1f}, widest {np.max(site.hw_in + site.hw_out):.2f}", "bog pools", [round(q["level"], 2) for q in site.bog_pools])
