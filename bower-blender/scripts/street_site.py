"""Set out a CLT block with a Bower facade on plots round the park, and write each out for the web scene.

    python scripts/street_site.py OUT_DIR [--plots B,D,F] [--tier full|phone|auto]

Reads the plots from the green spread storyboard (docs/green-spread/src/D2.json: each building's
footprint, the angle of its long side, its height and its outline in the hollow's plan coordinates).
For each plot it writes OUT_DIR/<id>.json (the spec) and OUT_DIR/<id>.glb, and OUT_DIR/site.json listing
where each stands: its centre in plan and the angle to turn it by, since the block is built centred on
the origin with its long side along x. The facade goes on the face that looks most toward the park, and
on the next face round too where that also faces it, so a corner plot wraps its corner. "auto" writes the
near ring in full and the rest at the phone tier.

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


def spec_for(bld, seed):
    centre, (length, depth) = oriented_box(bld)
    length, depth = round(min(length, bld["len"] + 1.0), 1), round(min(depth, bld["wid"] + 1.0), 1)
    faces = facade_faces(centre, bld["ang"])
    sizes = {"south": length, "north": length, "east": depth, "west": depth}
    total = sum(sizes[f] for f in faces)
    bundles, u = [], 0.0
    for k, f in enumerate(faces):  # a bundle every 10 to 12 m, clear of the free ends, and one at the corner
        n = max(1, round((sizes[f] - 6.0) / 11.0))
        for j in range(n):
            pos = u + sizes[f] * (j + 0.5) / n
            corner = sizes[faces[0]] if len(faces) > 1 else None
            if 3.6 < pos < total - 3.6 and all(abs(pos - (corner if b["u_m"] == "corner" else b["u_m"])) > 6.0 for b in bundles)                     and (corner is None or abs(pos - corner) > 6.0):
                bundles.append({"u_m": round(pos, 1), "strips": 12 + (seed * 7 + j * 5) % 7})
        u += sizes[f]
        if k == 0 and len(faces) > 1:
            bundles.append({"u_m": "corner", "strips": 18 + seed % 5})
    storeys = max(2, min(7, round((bld["h"] - 4.5 - 3.2) / 3.2)))
    return {
        "type": "clt_block", "id": f"{bld['id']}_clt", "note": f"Plot {bld['id']} round the park, set out by scripts/street_site.py.",
        "footprint_m": [length, depth], "centre_m": [0.0, 0.0], "ground_storey_m": 4.5, "storey_m": 3.2, "storeys": storeys,
        "top_floor": {"setback_m": 3.0, "height_m": 3.2, "faces": faces} if depth >= 12.0 else None,
        "facade_faces": faces, "facade_ends_m": [3.0, 3.0], "standoff_m": 1.4,
        "bundles": bundles,
        "climb_m": None, "density": {"low": 0.85 + 0.05 * (seed % 4), "high": 0.5 + 0.05 * (seed % 3)}, "pergola": depth >= 12.0,
        "balconies": [0.45 + 0.05 * (seed % 3), 0.3], "seed": seed,
    }, centre


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--plots", default=DEFAULT_PLOTS)
    ap.add_argument("--tier", default="auto")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    blds = {b["id"]: b for b in json.loads(PLOTS.read_text(encoding="utf-8"))["blds"]}
    placed = []
    for seed, pid in enumerate(args.plots.split(","), start=3):
        bld = blds[pid]
        spec, centre = spec_for(bld, seed)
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
                       "footprint_m": spec["footprint_m"], "faces": spec["facade_faces"], "storeys": spec["storeys"], "tier": tier})
        print(f"{pid}: {spec['footprint_m'][0]} x {spec['footprint_m'][1]} m, {spec['storeys']} storeys, facade {'+'.join(spec['facade_faces'])}, "
              f"{len(built[0])} members, {tier}, {len(data) / 1e6:.1f} MB")
    (out / "site.json").write_text(json.dumps(placed, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
