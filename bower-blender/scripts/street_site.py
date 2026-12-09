"""Set out a CLT block with a Bower facade on plots round the park, and write each out for the web scene.

    python scripts/street_site.py OUT_DIR [--plots B,D,F] [--tier full|phone|auto]

Reads the plots from the green spread storyboard (docs/green-spread/src/D2.json: each building's
footprint, the angle of its long side, its height and its outline in the hollow's plan coordinates).
For each plot it writes OUT_DIR/<id>.json (the spec) and OUT_DIR/<id>.glb, and OUT_DIR/site.json listing
where each stands: its centre in plan and the angle to turn it by, since the block is built centred on
the origin with its long side along x, and the city's box it replaces (city_box), which is larger where the
block had to be trimmed. The city's boxes overlap each other, the roads and the park, so each block is first
trimmed until it and its facade keep clear of them all (fit_to_site); a plot with too little room left is
dropped and its city box stays. The facade goes on the face that looks most toward the park, and
on the next face round too where that also faces it, so a corner plot wraps its corner. "auto" writes the
near ring in full and the rest at the phone tier.

Each plot also gets a character (bower/clt_block.py CHARACTERS), chosen from its size so that the ring
is not one building eleven times: a long, tall frontage gets "espalier" (a few big trees on plain wall),
a narrow, tall block "climbing_frame" (a lighter lattice of small trees that cross), a low or small one
"quiet" (one or two trees and some balconies). Going round the park, a plot whose neighbour already has
its first choice takes its next, and blocks of one character take turns between that character's wall
finishes, so neighbours differ in grammar and in tone. Building C (design/clt_C_site.json) is an espalier.

Pure Python (no bpy).
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from bower import street_export  # noqa: E402
from bower.clt_block import build_clt_block  # noqa: E402
from bower.topology import DesignError  # noqa: E402

PLOTS = REPO.parent / "docs" / "green-spread" / "src" / "D2.json"
PARK = (0.0, 0.0)  # the park's middle, the Bower, in plan
FACES = ["south", "east", "north", "west"]  # in order round the block
NORMALS = {"south": (0.0, -1.0), "east": (1.0, 0.0), "north": (0.0, 1.0), "west": (-1.0, 0.0)}
DEFAULT_PLOTS = "B,D,E,F,G,J,M,N,O,P,L"  # C is drawn on its own (design/clt_C_site.json); A, H, I and K are too low or narrow


def oriented_box(bld):
    """The plot's centre and size along and across its long side, from its outline."""
    a = math.radians(bld["ang"])
    ax, ay = math.cos(a), math.sin(a)
    along = [x * ax + y * ay for x, y in bld["hull"]]
    across = [-x * ay + y * ax for x, y in bld["hull"]]
    u, v = (min(along) + max(along)) / 2, (min(across) + max(across)) / 2
    return (u * ax - v * ay, u * ay + v * ax), (max(along) - min(along), max(across) - min(across))


# Where the park is not simply toward the hollow's middle. B (turned 178 degrees, so its own north looks south) fronts
# the street on the park's north side and, now plot A is park, the park's new west end: its facade goes on those two
# faces, its own north and east, and round the corner between them.
FACES_BY_PLOT = {"B": ["east", "north"]}


def faces_for(pid, centre, angle_deg):
    return FACES_BY_PLOT.get(pid) or facade_faces(centre, angle_deg)


def facade_faces(centre, angle_deg):
    """The faces that look toward the park, in order round the block."""
    a = math.radians(angle_deg)
    dx, dy = PARK[0] - centre[0], PARK[1] - centre[1]
    lx, ly = dx * math.cos(a) + dy * math.sin(a), -dx * math.sin(a) + dy * math.cos(a)  # toward the park, in the block's frame
    ln = math.hypot(lx, ly) or 1.0
    score = {f: (NORMALS[f][0] * lx + NORMALS[f][1] * ly) / ln for f in FACES}
    best = max(FACES, key=score.get)
    i = FACES.index(best)
    before, after = FACES[i - 1], FACES[(i + 1) % 4]
    second = max((before, after), key=score.get)
    if score[second] < 0.3:
        return [best]
    return [second, best] if second == before else [best, second]


# How a character sets its trees out: metres between trees along a face, strips in a tree and in a
# corner tree, and the wall finishes its blocks take turns with.
SETTING_OUT = {
    "espalier": {"spacing_m": 11.0, "strips": (13, 16), "corner": (11, 13), "walls": ["larch", "natural"]},
    "climbing_frame": {"spacing_m": 6.5, "strips": (9, 11), "corner": (9, 11), "walls": ["limewash", "natural"]},
    "quiet": {"spacing_m": 24.0, "strips": (12, 14), "corner": (11, 13), "walls": ["silvered", "limewash"]},
}


def plot_size(bld):
    centre, (length, depth) = oriented_box(bld)
    return centre, round(min(length, bld["len"] + 1.0), 1), round(min(depth, bld["wid"] + 1.0), 1)


def character_scores(bld):
    """How well each character suits a plot: a long tall frontage is an espalier, a narrow tall block
    a climbing frame, a low or small block quiet."""
    _, length, depth = plot_size(bld)
    h = bld["h"]
    return {
        "espalier": 2.0 if length >= 24 and h >= 20 else 1.0 if length >= 22 else -1.0 if length < 20 else 0.0,
        "climbing_frame": (2.0 if length <= 20 and h >= 20 else 1.0 if h >= 24 else 0.0) + (0.5 if depth <= 12.0 else 0.0),
        "quiet": 2.0 if h < 19 else 1.0 if length < 18 else 0.0,
    }


def characters_round_the_park(blds, ids, fixed=None):
    """A character and a wall finish for each plot. Each plot takes the character that suits it best;
    then, going round the park, where two neighbours have the same one, the plot that loses least by
    changing takes its next best, until neighbours differ. Blocks of one character take turns between
    its wall finishes."""
    fixed = dict(fixed or {})
    bearing = {pid: math.atan2(*reversed(oriented_box(blds[pid])[0])) for pid in list(ids) + list(fixed)}
    ring = sorted(bearing, key=bearing.get)
    scores = {pid: character_scores(blds[pid]) for pid in ring}
    chosen = {pid: fixed.get(pid) or max(scores[pid], key=scores[pid].get) for pid in ring}
    for _ in range(3 * len(ring)):
        clash = [(ring[k], ring[(k + 1) % len(ring)]) for k in range(len(ring)) if chosen[ring[k]] == chosen[ring[(k + 1) % len(ring)]]]
        if not clash:
            break
        a, b = clash[0]

        def change(pid):
            k = ring.index(pid)
            near = {chosen[ring[k - 1]], chosen[ring[(k + 1) % len(ring)]]}
            options = [c for c in scores[pid] if c not in near]
            if pid in fixed or not options:
                return None
            best = max(options, key=scores[pid].get)
            return scores[pid][chosen[pid]] - scores[pid][best], best

        moves = [(m, pid) for pid in (a, b) if (m := change(pid))]
        if not moves:
            break
        (loss, best), pid = min(moves, key=lambda t: (t[0][0], t[1]))
        chosen[pid] = best
    walls, turns = {}, {c: 0 for c in SETTING_OUT}
    for pid in ring:
        c = chosen[pid]
        walls[pid] = SETTING_OUT[c]["walls"][turns[c] % len(SETTING_OUT[c]["walls"])]
        turns[c] += 1
    return {pid: (chosen[pid], walls[pid]) for pid in ids}


# ---- fitting each block to its plot: the city's boxes overlap each other, the roads and the park, so each block is
# trimmed, side by side, until it and its facade clear all of them.
ROADS = REPO.parent / "docs" / "green-spread" / "src" / "roads.json"
ROAD_CLEAR_M = 4.0         # a pavement between any wall and the road
FACADE_ROAD_M = 3.0        # and at least this much of it left in front of a facade's trees
PARK_CLEAR_M = 4.0         # a path between the park's edge and any wall
FACADE_PARK_M = 2.5
BLOCK_GAP_M = 0.0          # blocks may share a party wall, as the city has them; they may not overlap
FACADE_BLOCK_M = 2.0       # between a facade's trees and the next block
FACADE_DEPTH_M = 1.6       # standoff 1.4 m, the strips and their feet
# the shared street on the park's north side (see docs/green-spread/src/centre.json): no wall stands in it, and a
# facade's trees keep a clear pavement between them and its lane
STREET_BAND = [(-40.0, 18.5), (95.0, 18.5), (95.0, 30.0), (-40.0, 30.0)]
STREET_LANE = [(-22.0, 22.0), (95.0, 22.0), (95.0, 27.0), (-22.0, 27.0)]
FACADE_LANE_M = 2.5
MIN_SIZE_M = (12.0, 9.0)
TRIM_M = 0.5
# building C is drawn on its own (design/clt_C_site.json) and is fitted by hand; the others keep clear of it
C_SPEC = REPO / "design" / "clt_C_site.json"


def _inside(p, poly):
    c = False
    for i in range(len(poly)):
        a, b = poly[i], poly[i - 1]
        if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1]) + a[0]:
            c = not c
    return c


def _closest_on_seg(p, a, b):
    ab = (b[0] - a[0], b[1] - a[1])
    L = ab[0] ** 2 + ab[1] ** 2
    t = 0.0 if L < 1e-12 else max(0.0, min(1.0, ((p[0] - a[0]) * ab[0] + (p[1] - a[1]) * ab[1]) / L))
    return (a[0] + ab[0] * t, a[1] + ab[1] * t)


def _edge_dist(p, poly):
    return min(math.dist(p, _closest_on_seg(p, poly[i], poly[(i + 1) % len(poly)])) for i in range(len(poly)))


def _gap(P, Q):
    """Distance between polygons P and Q, and the point of P nearest Q. Where they overlap it is negative: minus the
    deepest a corner of one reaches into the other, so that trimming a block shows progress before it clears."""
    deep = [(_edge_dist(p, Q), p) for p in P if _inside(p, Q)] + [(_edge_dist(q, P), q) for q in Q if _inside(q, P)]
    if deep:
        d, p = max(deep, key=lambda t: t[0])
        return -d, p
    best = (math.inf, P[0])
    for i in range(len(P)):
        a, b = P[i], P[(i + 1) % len(P)]
        for j in range(len(Q)):
            c, d = Q[j], Q[(j + 1) % len(Q)]
            for p, (s, t) in ((a, (c, d)), (b, (c, d))):
                q = _closest_on_seg(p, s, t)
                best = min(best, (math.dist(p, q), p))
            for q, (s, t) in ((c, (a, b)), (d, (a, b))):
                p = _closest_on_seg(q, s, t)
                best = min(best, (math.dist(p, q), p))
    return best


class _Fit:
    """A block's box on its plot: centre, size along and across its long side, and the angle of that side."""

    def __init__(self, pid, centre, length, depth, angle_deg, faces):
        self.pid, self.c, self.L, self.W, self.a, self.faces = pid, list(centre), length, depth, angle_deg, faces

    def frame(self):
        a = math.radians(self.a)
        return (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))

    def at(self, u, v):
        e, n = self.frame()
        return (self.c[0] + e[0] * u + n[0] * v, self.c[1] + e[1] * u + n[1] * v)

    def poly(self):
        hu, hv = self.L / 2, self.W / 2
        return [self.at(-hu, -hv), self.at(hu, -hv), self.at(hu, hv), self.at(-hu, hv)]

    def zones(self):
        hu, hv, F = self.L / 2, self.W / 2, FACADE_DEPTH_M
        out = []
        for f in self.faces:
            if f in ("south", "north"):
                s = -1 if f == "south" else 1
                out.append([self.at(-hu, s * hv), self.at(hu, s * hv), self.at(hu, s * (hv + F)), self.at(-hu, s * (hv + F))])
            else:
                s = -1 if f == "west" else 1
                out.append([self.at(s * hu, -hv), self.at(s * (hu + F), -hv), self.at(s * (hu + F), hv), self.at(s * hu, hv)])
        return out

    def trim(self, side, by=TRIM_M):
        e, n = self.frame()
        axis, sign = {"east": (e, 1), "west": (e, -1), "north": (n, 1), "south": (n, -1)}[side]
        self.c[0] -= axis[0] * sign * by / 2
        self.c[1] -= axis[1] * sign * by / 2
        if side in ("east", "west"):
            self.L -= by
        else:
            self.W -= by


def _roads():
    data = json.loads(ROADS.read_text(encoding="utf-8"))
    P = data["points"]
    return [[tuple(P[i]) for i in t] for t in data["triangles"]]


def _rules(yield_to, roads, park):
    """Each rule a block must keep, as a function of its box giving how far short it falls (0 or less: kept).
    yield_to: the blocks it gives way to (those nearer the park, already fitted)."""
    def keep(poly_of, target, clear):
        return lambda f: max(clear - _gap(p, target)[0] for p in poly_of(f))

    walls = lambda f: [f.poly()]
    trees = lambda f: f.zones()
    rules = []
    for t in roads:
        rules += [keep(walls, t, ROAD_CLEAR_M), keep(trees, t, FACADE_ROAD_M)]
    rules += [keep(walls, park, PARK_CLEAR_M), keep(trees, park, FACADE_PARK_M)]
    rules += [keep(walls, STREET_BAND, 1e-3), keep(trees, STREET_LANE, FACADE_LANE_M)]
    for o in yield_to:
        Q = o.poly()
        rules += [keep(walls, Q, BLOCK_GAP_M), keep(trees, Q, FACADE_BLOCK_M)]
        rules += [keep(walls, z, FACADE_BLOCK_M) for z in o.zones()]
    return rules


def _trimmed(f, side, by):
    t = _Fit(f.pid, f.c, f.L, f.W, f.a, f.faces)
    t.trim(side, by)
    return t


def fit_to_site(blds, ids, with_c=True):
    """Trim each block, side by side, until it keeps clear of the roads, the park, the shared street and its
    neighbours (see the constants above). Blocks are fitted nearest the park first, and a block gives way to those
    already fitted. For each rule it breaks, the block loses the side whose trim clears it for the least floor area.
    Building C (drawn on its own from design/clt_C_site.json) is fitted with the rest. Returns
    {pid: (centre, length, depth)} for the blocks that still have room, and the plots dropped for lack of it."""
    D = json.loads(PLOTS.read_text(encoding="utf-8"))
    park = [tuple(p) for p in D["plot"]["edge"]]
    roads = _roads()
    todo = {}
    for pid in ids:
        centre, length, depth = plot_size(blds[pid])
        todo[pid] = _Fit(pid, centre, length, depth, blds[pid]["ang"], faces_for(pid, centre, blds[pid]["ang"]))
    if with_c:
        c = json.loads(C_SPEC.read_text(encoding="utf-8"))
        L, W = c.get("plot_m", c["footprint_m"])
        todo["C"] = _Fit("C", c.get("plot_centre_m", c["centre_m"]), L, W, 0.0, c["facade_faces"])
    fitted, dropped = {}, []
    for pid in sorted(todo, key=lambda k: math.hypot(*todo[k].c)):
        f = todo[pid]
        rules = _rules(list(fitted.values()), roads, park)
        while f is not None:
            broken = [r for r in rules if r(f) > 1e-6]
            if not broken:
                break
            worst = max(broken, key=lambda r: r(f))
            best = None
            for side in ("east", "west", "north", "south"):
                room = (f.L - MIN_SIZE_M[0]) if side in ("east", "west") else (f.W - MIN_SIZE_M[1])
                if room <= 0 or worst(_trimmed(f, side, room)) > 1e-6:
                    continue
                lo, hi = 0.0, room
                while hi - lo > 0.1:
                    mid = (lo + hi) / 2
                    lo, hi = (lo, mid) if worst(_trimmed(f, side, mid)) <= 1e-6 else (mid, hi)
                loss = hi * (f.W if side in ("east", "west") else f.L)
                if best is None or loss < best[0]:
                    best = (loss, side, hi)
            if best is None:
                dropped.append(pid)
                f = None
            else:
                f = _trimmed(f, best[1], best[2])
        if f is not None:
            fitted[pid] = f
    return {pid: ((round(f.c[0], 2), round(f.c[1], 2)), round(f.L, 1), round(f.W, 1)) for pid, f in fitted.items()}, dropped


STANDOFF_M = 1.4


def spec_for(bld, seed, character="espalier", wall=None, fitted=None):
    centre, length, depth = fitted or plot_size(bld)
    faces = faces_for(bld["id"], centre, bld["ang"])
    sizes = {"south": length, "north": length, "east": depth, "west": depth}
    turn = STANDOFF_M * math.pi / 2  # the facade rounds each corner at its standoff, which adds this much along it
    total = sum(sizes[f] for f in faces) + turn * (len(faces) - 1)
    lay = SETTING_OUT[character]
    storeys = max(2, min(7, round((bld["h"] - 4.5 - 3.2) / 3.2)))
    small = min(1.0, max(0.55, (storeys + 1) / 7.0))  # a low block has smaller trees
    lo, hi = (max(5, round(x * small)) for x in lay["strips"])
    corner_lo, corner_hi = (max(6, round(x * small)) for x in lay["corner"])
    bundles, u = [], 0.0
    corner = sizes[faces[0]] + turn / 2 if len(faces) > 1 else None
    if corner is not None and character != "quiet" or (character == "quiet" and corner is not None and min(sizes[f] for f in faces) >= 10.0):
        bundles.append({"u_m": "corner", "strips": corner_lo + seed % (corner_hi - corner_lo + 1)})
    for k, f in enumerate(faces):  # trees along each face at the character's spacing, clear of the free ends and the corner
        n = max(0 if bundles and character == "quiet" else 1, round((sizes[f] - 6.0) / lay["spacing_m"]))
        for j in range(n):
            if n == 1:
                pos = u + sizes[f] * 0.5
            elif character == "climbing_frame":  # a frame runs from end to end
                pos = u + 4.4 + (sizes[f] - 8.8) * j / (n - 1)
            else:  # big trees keep clear of the ends, where their crowns would have no room
                pos = u + 4.5 + (sizes[f] - 9.0) * (j + 0.5) / n
            if 4.3 < pos < total - 4.3 and all(abs(pos - (corner if b["u_m"] == "corner" else b["u_m"])) > max(4.2, 0.6 * lay["spacing_m"]) for b in bundles):
                bundles.append({"u_m": round(pos, 1), "strips": lo + (seed * 7 + j * 5) % (hi - lo + 1)})
        u += sizes[f] + turn
    if not bundles:  # a small quiet block: one tree a third of the way along
        bundles.append({"u_m": round(total / 3.0, 1), "strips": hi})
    spec = {
        "type": "clt_block", "id": f"{bld['id']}_clt", "note": f"Plot {bld['id']} round the park, a {character.replace('_', ' ')} block, set out by scripts/street_site.py.",
        "footprint_m": [length, depth], "centre_m": [0.0, 0.0], "ground_storey_m": 4.5, "storey_m": 3.2, "storeys": storeys,
        "top_floor": {"setback_m": 3.0, "height_m": 3.2, "faces": faces} if depth >= 12.0 else None,
        "facade_faces": faces, "facade_ends_m": [3.0, 3.0], "standoff_m": STANDOFF_M,
        "bundles": bundles, "character": character,
        "climb_m": None, "seed": seed,
    }
    if wall:
        spec["wall"] = wall
    return spec, centre


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--plots", default=DEFAULT_PLOTS)
    ap.add_argument("--tier", default="auto")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    blds = {b["id"]: b for b in json.loads(PLOTS.read_text(encoding="utf-8"))["blds"]}
    ids = args.plots.split(",")
    fits, dropped = fit_to_site(blds, ids)
    for pid in dropped:
        print(f"{pid}: no room once clear of the road, the park, the street and its neighbours; the city's box stays")
    if "C" in fits:
        c = json.loads(C_SPEC.read_text(encoding="utf-8"))
        if [list(fits["C"][0]), [fits["C"][1], fits["C"][2]]] != [c["centre_m"], c["footprint_m"]]:
            print(f"C: fitted to {fits['C'][1]} x {fits['C'][2]} m at {fits['C'][0]}; design/clt_C_site.json says "
                  f"{c['footprint_m'][0]} x {c['footprint_m'][1]} m at {c['centre_m']}: update it by hand")
    ids = [pid for pid in ids if pid in fits]
    characters = characters_round_the_park(blds, ids, fixed={"C": "espalier"} if "C" in blds and "C" not in ids else None)
    placed = []
    for seed, pid in enumerate(ids, start=3):
        bld = blds[pid]
        character, wall = characters[pid]
        spec, centre = spec_for(bld, seed, character, wall, fitted=fits[pid])
        try:
            built = build_clt_block(spec)
        except DesignError as e:
            print(f"{pid}: refused: {e}")
            continue
        tier = args.tier if args.tier != "auto" else ("full" if bld["ring"] <= 2 else "phone")
        data, summary = street_export.export(spec, tier, built=built)
        (out / f"{pid}.json").write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")
        (out / f"{pid}.glb").write_bytes(data)
        placed.append({"id": pid, "file": f"{pid}.glb", "centre_plan_m": [round(c, 2) for c in centre], "angle_deg": bld["ang"],
                       "footprint_m": spec["footprint_m"], "faces": spec["facade_faces"], "storeys": spec["storeys"], "tier": tier,
                       "city_box": {"centre_plan_m": [round(c, 2) for c in plot_size(bld)[0]], "size_m": list(plot_size(bld)[1:])},
                       "character": character, "wall": wall})
        print(f"{pid}: {character}, {wall}, {spec['footprint_m'][0]} x {spec['footprint_m'][1]} m, {spec['storeys']} storeys, facade {'+'.join(spec['facade_faces'])}, "
              f"{len(built[0])} members, {tier}, {len(data) / 1e6:.1f} MB")
    (out / "site.json").write_text(json.dumps(placed, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
