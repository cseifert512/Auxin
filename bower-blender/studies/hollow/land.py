"""The land of the hollow study and everything set out on it, without Blender.

One height function h(x, y) (Site.fields), and the layout it is graded to: the pool, the seep, the
runnel, the overflow and the bog with its swale; the deck (one ribbon of varying width); the garden's
paths, the sun circle, the hide and the benches. Everything is set out from design.json's crown
centre c and its piers. Bearings are anticlockwise from +X about c unless they say about pc.

    python land.py      prints spot heights and path gradients, as a check
"""
import json
import math
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
DESIGN = REPO / "design.json"

WL = -0.45  # the pool's water level
BASIN_WL = -0.05  # the seep basin's water
DECK_Z = -0.05  # the deck's top beside the pool
GARDEN_R = 22.0
PATH_W = 1.5
BOG_D = 0.20  # the bog's floor below the ground around it, before hummocks and pools
MAX_GRADE = 0.05  # step-free: no steeper than 1 in 20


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

    def __init__(self, design):
        room = design["rooms"][0]
        self.c = c = np.array(room["crown"]["centre_m"][:2], float)
        self.crown_z = room["crown"]["height_m"]
        self.piers = {p["id"].split(".")[-1]: np.array(p["position_m"][:2], float) for p in room["piers"]}
        self.P = np.array(list(self.piers.values()))
        full = {p["id"]: np.array(p["position_m"][:2], float) for p in room["piers"]}
        self.bay_mid = {b["id"].split(".")[-1]: (full[b["from"]] + full[b["to"]]) / 2.0 for b in room["bays"]}
        self.pc = c + np.array([0.35, -0.35])
        self.hummock = polar(c, 126, 4.5)
        self.basin = polar(c, 126, 3.7)
        self.to_c = (c - self.hummock) / np.linalg.norm(c - self.hummock)
        self.lat = np.array([-self.to_c[1], self.to_c[0]])
        self.ridge_end = polar(c, 124, 8.3)
        self.pocket = self.pc + np.array([-0.45, 0.1])
        # the bog: an irregular hollow drawn out to the south-west, and the wet swale beyond it
        self.bog_axis = np.array([math.cos(math.radians(212)), math.sin(math.radians(212))])
        self.bog = polar(c, 212, 10.8)
        self.bog_a, self.bog_b = 4.6, 3.2
        self.swale = catmull([polar(c, 212, 13.0), polar(c, 215, 16.5), polar(c, 221, 20.0), polar(c, 226, 23.5)], 8)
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
        b8 = self.bay_mid["B8"]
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
        b1, b5 = self.bay_mid["B1"], self.bay_mid["B5"]
        u1, u5 = (b1 - c) / np.linalg.norm(b1 - c), (b5 - c) / np.linalg.norm(b5 - c)
        ref = lambda th: polar(self.pc, th, float(self.waterline_r(math.radians(th))) + 0.5 + 0.75)  # noqa: E731  inner edge 0.5 back
        ctrl = [b1 + 2.0 * u1, b1, ref(-75), ref(-38), ref(0), ref(36), b5, b5 + 2.0 * u5]
        walk, _ = resample(catmull(ctrl, 24), 0.05)
        # one smooth line: the pool's lobes would otherwise put kinks in it
        k = 24
        kern = np.exp(-0.5 * (np.arange(-3 * k, 3 * k + 1) / k) ** 2)
        kern /= kern.sum()
        sm = np.stack([np.convolve(np.pad(walk[:, i], 3 * k, mode="reflect", reflect_type="odd"), kern, mode="valid") for i in (0, 1)], -1)
        self.walk, self.walk_s = resample(sm, 0.05)
        th = np.degrees(np.arctan2(self.walk[:, 1] - self.pc[1], self.walk[:, 0] - self.pc[0]))
        mid = (self.walk_s > 3.0) & (self.walk_s < self.walk_s[-1] - 3.0)
        self.s_swell = float(self.walk_s[mid][np.argmin(np.abs(th[mid] - 2.0))])
        s = self.walk_s
        width = PATH_W + 1.9 * bump((s - self.s_swell) / 3.6)
        self.hw_in = 0.75 + 0.8 * bump((s - self.s_swell) / 2.5)  # pool side: over the water along about 3 m
        self.hw_out = width - self.hw_in
        L = s[-1]
        s_down = float(s[np.argmin(np.abs(th - (-70)) + 100 * (s > L / 2))])
        s_up = float(s[np.argmin(np.abs(th - 48) + 100 * (s < L / 2))])
        ease = lambda f: 0.5 - 0.5 * np.cos(np.pi * np.clip(f, 0, 1))  # noqa: E731
        self.deck_level = np.where(s < s_down, 0.10 + (DECK_Z - 0.10) * ease(s / s_down),
                                   np.where(s > s_up, DECK_Z + (0.10 - DECK_Z) * ease((s - s_up) / (L - s_up)), DECK_Z))
        b3 = self.bay_mid["B3"]
        outer = self.walk - np.stack([-np.gradient(self.walk[:, 1]), np.gradient(self.walk[:, 0])], -1) / np.hypot(np.gradient(self.walk[:, 0]), np.gradient(self.walk[:, 1]))[:, None] * self.hw_out[:, None]
        j = int(np.argmin(np.hypot(*(outer - b3).T)))
        self.spur_s, self.spur_at = float(s[j]), outer[j]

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
        for along_m, across_m, r in ((-1.8, 0.4, 0.9), (0.7, -0.8, 0.7), (2.2, 0.6, 0.55)):
            p = self.bog + self.bog_axis * along_m + np.array([-self.bog_axis[1], self.bog_axis[0]]) * across_m
            self.bog_pools.append({"centre": p, "r": r, "level": -9.0})
        floor = self.fields(np.array([q["centre"][0] for q in self.bog_pools]), np.array([q["centre"][1] for q in self.bog_pools]), upto="deck")["h"]
        for q, z in zip(self.bog_pools, floor):
            q["level"] = float(z) + 0.09
        inner = self.bog - self.bog_axis * (self.bog_a - 0.9)
        self.bog_floor_in = float(self.fields(np.array([inner[0]]), np.array([inner[1]]), upto="prebog")["h"][0]) - BOG_D

    # --- the garden ---------------------------------------------------------------------

    def _garden(self):
        c = self.c
        self.sun = polar(c, -8, 11.5)
        self.sun_r = 2.4
        g = self.fields(*(self.sun[:, None] + 2.0 * np.array([np.cos(np.linspace(0, 6.28, 12)), np.sin(np.linspace(0, 6.28, 12))])), upto="deck")["h"]
        self.sun_level = float(np.mean(g)) + 0.025
        self.paths = {}
        # arrival: from r 22 at -95 degrees to the deck's start outside bay B1
        d0 = self.walk[1] - self.walk[0]
        d0 /= np.linalg.norm(d0)
        arrival = catmull([polar(c, -95, 23.0), polar(c, -96, 18.5), polar(c, -100, 13.5), self.walk[0] - d0 * 2.5, self.walk[0]], 16)
        self._path("arrival", arrival, end_level=float(self.deck_level[0]))
        # the loop: from the deck's end outside B5, west behind the seep ridge, down to the bog, back to the arrival path
        d1 = self.walk[-1] - self.walk[-2]
        d1 /= np.linalg.norm(d1)
        ap = self.paths["arrival"]
        j = int(np.argmin(np.hypot(*(ap["points"] - polar(c, -100, 11.0)).T)))
        join, jdir = ap["points"][j], ap["points"][min(j + 1, len(ap["points"]) - 1)] - ap["points"][max(j - 1, 0)]
        jdir /= np.linalg.norm(jdir)
        side = np.array([-jdir[1], jdir[0]])
        if np.dot(side, polar(c, 245, 11.0) - join) < 0:
            side = -side
        loop = catmull([self.walk[-1], self.walk[-1] + d1 * 2.0, polar(c, 92, 9.8), polar(c, 108, 10.6), polar(c, 128, 10.9), polar(c, 152, 10.6),
                        polar(c, 175, 10.7), polar(c, 194, 12.0), polar(c, 212, 13.0), polar(c, 230, 12.6), polar(c, 247, 11.6),
                        join], 16)
        self._path("loop", loop, start_level=float(self.deck_level[-1]), end_level=float(ap["level"][j]), wet=True)
        # the east spur: from the deck's swell out through bay B3 to the sun circle
        b3 = self.bay_mid["B3"]
        to_sun = (self.sun - b3) / np.linalg.norm(self.sun - b3)
        spur = catmull([self.spur_at, self.spur_at + (b3 - self.spur_at) * 0.5, b3, self.sun - to_sun * (self.sun_r + 2.5), self.sun - to_sun * (self.sun_r - 0.3)], 16)
        self._path("spur", spur, start_level=DECK_Z, end_level=self.sun_level)
        # the hide: a platform off the bog boardwalk, its bench facing the open water and the Bower
        lp = self.paths["loop"]
        wet = np.where(lp["boardwalk"] > 0.99)[0]
        k = int(wet[len(wet) // 2]) if len(wet) else len(lp["points"]) // 2
        p, nxt = lp["points"][k], lp["points"][min(k + 1, len(lp["points"]) - 1)]
        d = (nxt - p) / np.linalg.norm(nxt - p)
        n = np.array([-d[1], d[0]])
        if np.dot(n, c - p) < 0:
            n = -n
        self.hide = {"centre": p + n * (PATH_W / 2 + 0.8), "along": d, "toward": n, "level": float(lp["level"][k]), "size": (2.0, 1.6)}
        # the bench under the trees, on the outer side of the north walk, facing the Bower
        q = polar(c, 95, 10.5)
        k = int(np.argmin(np.hypot(*(lp["points"] - q).T)))
        p = lp["points"][k]
        out = (p - c) / np.linalg.norm(p - c)
        self.north_bench = {"centre": p + out * (PATH_W / 2 + 0.45), "facing": -out, "level": float(lp["level"][k]), "length": 1.8}

    def _path(self, name, pts, start_level=None, end_level=None, wet=False):
        pts, s = resample(pts, 0.25)
        f = self.fields(pts[:, 0], pts[:, 1], upto="deck")
        g = f["h"]
        k = 9  # about 2 m either side
        g = np.convolve(np.pad(g, k, mode="edge"), np.ones(2 * k + 1) / (2 * k + 1), mode="valid")
        if wet:
            wetness = ((f["bog_q"] < 1.1) | (f["d_swale"] < 1.8)).astype(float)
            grow = int(1.5 / 0.25)
            wetness = np.convolve(np.pad(wetness, grow, mode="edge"), np.ones(2 * grow + 1), mode="valid") > 0
            ramp = int(5.0 / 0.25)
            boardwalk = np.convolve(np.pad(wetness.astype(float), ramp, mode="edge"), np.ones(2 * ramp + 1) / (2 * ramp + 1), mode="valid")
            boardwalk = np.clip(boardwalk * 1.6, 0, 1)
            wet_floor = np.min(np.where(wetness, f["h"], np.inf)) if wetness.any() else 0.0
            raise_to = np.maximum(g + 0.025, wet_floor + 0.30)
            level = g + 0.025 + (raise_to - g - 0.025) * boardwalk
        else:
            boardwalk = np.zeros(len(s))
            level = g + 0.025
        if start_level is not None:
            level += (start_level - level[0]) * (1 - smooth(0.0, 5.0, s))
        if end_level is not None:
            level += (end_level - level[-1]) * (1 - smooth(0.0, 5.0, s[-1] - s))
        step = MAX_GRADE * 0.25
        for _ in range(6):
            for i in range(1, len(level)):
                level[i] = np.clip(level[i], level[i - 1] - step, level[i - 1] + step)
            for i in range(len(level) - 2, -1, -1):
                level[i] = np.clip(level[i], level[i + 1] - step, level[i + 1] + step)
        self.paths[name] = {"points": pts, "s": s, "level": level, "boardwalk": boardwalk, "width": PATH_W}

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
        fall = 0.02 * ne
        fall = np.where(fall > 0, 0.18 * np.tanh(fall / 0.18), fall)
        roll = 0.07 * np.sin(2 * np.pi * x / 6.3 + 0.7) * np.cos(2 * np.pi * y / 5.9 + 0.3) + 0.035 * np.sin(2 * np.pi * (x + y) / 9.1) + 0.05 * ripple(x, y, 3.5, 1.0)
        wood = 0.42 * window(bearing, 40, 150, 40) * smooth(8.5, 15.0, r) * (1 - 0.4 * smooth(19.0, 26.0, r))
        h = h + smooth(6.4, 9.0, r) * (fall + roll + wood)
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
        out.update(r=r, bearing=bearing, th=th, s=s, d_hum=dh, front=front, d_basin=db, ridge_d=ridge_d, w_beach=wb, w_shelf=ws, d_pier=dp)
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
        # the paths: bound gravel 2.5 cm proud, the ground graded to it; the boardwalk leaves the wet ground alone
        near_path = np.full(x.shape, np.inf)
        for path in self.paths.values():
            dpth, tpth, _ = to_polyline(x, y, path["points"], reach=2.5)
            near_path = np.minimum(near_path, dpth)
            if not np.isfinite(dpth).any():
                continue
            ss = tpth * path["s"][-1]
            level = np.interp(ss, path["s"], path["level"])
            bw = np.interp(ss, path["s"], path["boardwalk"])
            w = (1 - smooth(path["width"] / 2, path["width"] / 2 + 1.2, dpth)) * (1 - bw)
            w = np.where(np.isfinite(dpth), w, 0.0)
            h = h * (1 - w) + (level - 0.025) * w
        ds = np.hypot(x - self.sun[0], y - self.sun[1])
        w = 1 - smooth(self.sun_r, self.sun_r + 1.2, ds)
        h = h * (1 - w) + (self.sun_level - 0.025) * w
        out.update(d_path=near_path, d_sun=ds)
        out["h"] = h * pier
        return out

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
        meadow = smooth(GARDEN_R, GARDEN_R + 2.0, f["r"])  # mown meadow only beyond the garden: inside it everything is planted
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


def load_design():
    return json.loads(DESIGN.read_text(encoding="utf-8"))


if __name__ == "__main__":
    import time
    t0 = time.time()
    site = Site(load_design())
    print(f"site set out in {time.time() - t0:.1f} s")
    for name, p in [("pier P1", site.piers["P1"]), ("basin", site.basin), ("hummock", site.hummock), ("pc", site.pc), ("bog", site.bog), ("B8 mid", site.bay_mid["B8"]), ("sun", site.sun)]:
        print(f"{name:10s} ({p[0]:6.2f},{p[1]:6.2f})  h={site.h1(*p):6.3f}")
    for name, path in site.paths.items():
        grade = np.abs(np.diff(path["level"])) / np.diff(path["s"])
        print(f"path {name}: {path['s'][-1]:.1f} m, level {path['level'].min():.2f}..{path['level'].max():.2f}, steepest 1 in {1 / max(grade.max(), 1e-6):.0f}, boardwalk {np.sum(path['boardwalk'] > 0.99) * 0.25:.1f} m")
    print("deck", f"{site.walk_s[-1]:.1f} m, swell at {site.s_swell:.1f}, widest {np.max(site.hw_in + site.hw_out):.2f}", "bog pools", [round(q["level"], 2) for q in site.bog_pools])
    print("runnel bed", np.round(site.runnel_bed_z[::8], 3))
