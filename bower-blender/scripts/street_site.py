"""Set out a CLT block with a Bower facade on plots round the park, and write each out for the web scene.

    python scripts/street_site.py OUT_DIR [--plots B,D,F] [--tier full|phone|auto]

Reads the plots from the green spread storyboard (docs/green-spread/src/D2.json: each building's
footprint, the angle of its long side, its height and its outline in the hollow's plan coordinates).
For each plot it writes OUT_DIR/<id>.json (the spec) and OUT_DIR/<id>.glb, and OUT_DIR/site.json listing
where each stands: its centre in plan and the angle to turn it by, since the block is built centred on
the origin with its long side along x. The facade goes on the face that looks most toward the park, and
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
    "espalier": {"spacing_m": 11.0, "strips": (13, 16), "corner": (16, 18), "walls": ["larch", "natural"]},
    "climbing_frame": {"spacing_m": 6.5, "strips": (9, 11), "corner": (11, 13), "walls": ["limewash", "natural"]},
    "quiet": {"spacing_m": 24.0, "strips": (12, 14), "corner": (14, 16), "walls": ["stained", "limewash"]},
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


def spec_for(bld, seed, character="espalier", wall=None):
    centre, length, depth = plot_size(bld)
    faces = facade_faces(centre, bld["ang"])
    sizes = {"south": length, "north": length, "east": depth, "west": depth}
    total = sum(sizes[f] for f in faces)
    lay = SETTING_OUT[character]
    storeys = max(2, min(7, round((bld["h"] - 4.5 - 3.2) / 3.2)))
    small = min(1.0, max(0.55, (storeys + 1) / 7.0))  # a low block has smaller trees
    lo, hi = (max(5, round(x * small)) for x in lay["strips"])
    corner_lo, corner_hi = (max(6, round(x * small)) for x in lay["corner"])
    bundles, u = [], 0.0
    corner = sizes[faces[0]] if len(faces) > 1 else None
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
        u += sizes[f]
    if not bundles:  # a small quiet block: one tree a third of the way along
        bundles.append({"u_m": round(total / 3.0, 1), "strips": hi})
    spec = {
        "type": "clt_block", "id": f"{bld['id']}_clt", "note": f"Plot {bld['id']} round the park, a {character.replace('_', ' ')} block, set out by scripts/street_site.py.",
        "footprint_m": [length, depth], "centre_m": [0.0, 0.0], "ground_storey_m": 4.5, "storey_m": 3.2, "storeys": storeys,
        "top_floor": {"setback_m": 3.0, "height_m": 3.2, "faces": faces} if depth >= 12.0 else None,
        "facade_faces": faces, "facade_ends_m": [3.0, 3.0], "standoff_m": 1.4,
        "bundles": bundles, "character": character,
        "climb_m": None, "pergola": depth >= 12.0, "seed": seed,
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
    characters = characters_round_the_park(blds, ids, fixed={"C": "espalier"} if "C" in blds and "C" not in ids else None)
    placed = []
    for seed, pid in enumerate(ids, start=3):
        bld = blds[pid]
        character, wall = characters[pid]
        spec, centre = spec_for(bld, seed, character, wall)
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
                       "character": character, "wall": wall})
        print(f"{pid}: {character}, {wall}, {spec['footprint_m'][0]} x {spec['footprint_m'][1]} m, {spec['storeys']} storeys, facade {'+'.join(spec['facade_faces'])}, "
              f"{len(built[0])} members, {tier}, {len(data) / 1e6:.1f} MB")
    (out / "site.json").write_text(json.dumps(placed, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
