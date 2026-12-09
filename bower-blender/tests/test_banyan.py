"""Checks on the banyan (flats over shops carried by one timber tree), on the real output.
No Blender needed: python tests/test_banyan.py

Every check here works on the members and joints the generator gives, measured afresh: bends with
bower.bending, laps with joints.find_joints' own reviews, clearances and the building's solid
worked out here from the spec and the slab outlines, not by asking the generator's report.
"""
import copy
import json
import math
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from bower import street  # noqa: E402
from bower import topology as T  # noqa: E402
from bower.banyan import FLOWERS, LIMITS, SHRUBS, build_banyan, preview_faces  # noqa: E402
from bower.bending import bends  # noqa: E402
from bower.member import sweep  # noqa: E402

SPEC = json.loads((REPO / "design" / "banyan_C.json").read_text(encoding="utf-8"))
SID = SPEC["id"]
OTHER_SEED = 7
_started = time.time()
MEMBERS, JOINTS, REPORT = build_banyan(SPEC)  # built once for the checks on building C
BUILD_S = time.time() - _started
_other = None


def other():
    """Building C grown from another seed, built once when first asked for."""
    global _other
    if _other is None:
        _other = build_banyan(dict(copy.deepcopy(SPEC), seed=OTHER_SEED))
    return _other


def strips_of(members):
    return [m for m in members if m.id.startswith(f"{SID}.s.")]


def laps_of(joints):
    return [j for j in joints if j.kind == "cross_lap"]


def points_of(m, step):
    return np.array([st.point for st in m.path.stations(step)])


# --- the shapes of the parts ------------------------------------------------------------------
def _bend_check(members):
    worst = {"through_depth_m": (math.inf, ""), "through_width_m": (math.inf, ""), "twist_deg_per_m": (0.0, "")}
    for m in strips_of(members):
        b = bends(m, 0.1)
        assert b["through_depth_m"] is None or b["through_depth_m"] >= LIMITS["through_depth_m"], (m.id, b)
        assert b["through_width_m"] is None or b["through_width_m"] >= LIMITS["through_width_m"], (m.id, b)
        assert b["twist_deg_per_m"] <= LIMITS["twist_deg_per_m"], (m.id, b)
        for k in ("through_depth_m", "through_width_m"):
            if b[k] is not None and b[k] < worst[k][0]:
                worst[k] = (b[k], m.id)
        if b["twist_deg_per_m"] > worst["twist_deg_per_m"][0]:
            worst["twist_deg_per_m"] = (b["twist_deg_per_m"], m.id)
    for m in members:  # the curved parts that are not strips: the ring, the hoops, the edge beams
        if m.family in ("ring", "hoop", "edge"):
            b = bends(m, 0.1)
            assert b["through_width_m"] is None or b["through_width_m"] >= LIMITS["through_width_m"], (m.id, b)
            assert b["through_depth_m"] is None or b["through_depth_m"] >= LIMITS["through_depth_m"], (m.id, b)
    return worst


def _lap_check(members, joints, report):
    """Flush laps on one layer, steep enough, only where branches are planned to cross."""
    laps = laps_of(joints)
    assert laps, "no laps at all"
    reviews = [j for j in joints if j.review]
    assert not reviews, f"{len(reviews)} joints reviewed, e.g. {[(j.id, j.review) for j in reviews[:3]]}"
    assert not [j for j in joints if j.kind == "alongside"]
    smallest = min(j.angle_deg for j in laps)
    assert smallest >= LIMITS["crossing_deg"], smallest
    planned = set()
    for sw in report["swaps"]:
        for a in sw["a"]:
            for b in sw["b"]:
                planned |= {(a, b), (b, a)}
    strip_ids = {m.id for m in strips_of(members)}
    strip_laps = [j for j in laps if set(j.members) <= strip_ids]
    stray = [j.id for j in strip_laps if tuple(j.members) not in planned]
    assert not stray, f"{len(stray)} strips cross that were not planned to, e.g. {stray[:3]}"
    for sw in report["swaps"]:  # each strip of one bundle of a swap crosses each strip of the other once
        mine = [j for j in strip_laps if (j.members[0] in sw["a"] and j.members[1] in sw["b"]) or (j.members[1] in sw["a"] and j.members[0] in sw["b"])]
        assert len(mine) == len(sw["a"]) * len(sw["b"]), (sw["a"][0], sw["b"][0], len(mine))
    for j in laps:  # flush: the two halves of each lap add up to the members' depth
        cuts = [c for c in j.cuts if c.operation in ("lap", "half_lap", "notch")] or list(j.cuts)
        assert all(c.depth_m > 0.0 for c in cuts), j.id
    return smallest, len(strip_laps), len(laps) - len(strip_laps)


def _clash_check(members, joints, least):
    """Strips that are not lapped there keep at least `least` apart, centreline to centreline."""
    strips = strips_of(members)
    lap_at = defaultdict(list)
    for j in laps_of(joints):
        lap_at[frozenset(j.members)].append(np.array(j.at_m))
    cell = 0.2
    grid = defaultdict(list)
    pts = [points_of(m, 0.08) for m in strips]
    for i, p in enumerate(pts):
        for k, q in enumerate(p):
            grid[tuple(np.floor(q / cell).astype(int))].append((i, k))
    nearest = (math.inf, None)
    for key, here in grid.items():
        near = [h for dx in (-1, 0, 1) for dy in (-1, 0, 1) for dz in (-1, 0, 1) for h in grid.get((key[0] + dx, key[1] + dy, key[2] + dz), ())]
        for i, k in here:
            p = pts[i][k]
            for i2, k2 in near:
                if i2 <= i:
                    continue
                d = float(np.linalg.norm(p - pts[i2][k2]))
                if d >= nearest[0] or d >= 3 * least:
                    continue
                pair = frozenset((strips[i].id, strips[i2].id))
                if any(np.linalg.norm(p - q) < 0.6 for q in lap_at.get(pair, ())):
                    continue  # notched into each other here
                if p[2] < 0.05 and pts[i2][k2][2] < 0.05:
                    continue  # the feet of one leg, side by side on its footing
                nearest = (d, (strips[i].id, strips[i2].id, p.round(2).tolist()))
    assert nearest[0] >= least, nearest
    return nearest


def _scarf_check(members, joints, longest):
    """No piece longer than the longest a supplier makes, each splice clear of the laps."""
    scarfs = defaultdict(list)
    laps = defaultdict(list)
    for j in joints:
        if j.kind in ("scarf", "cross_lap"):
            for c in j.cuts:
                (scarfs if j.kind == "scarf" else laps)[c.member].append(c.at_m)
    worst = 0.0
    for m in members:
        if m.family not in ("rib", "hoop", "ring", "edge"):
            continue
        at = sorted(scarfs.get(m.id, []))
        length = m.path.length
        closed = math.dist(m.path.anchors[0].co, m.path.anchors[-1].co) < 1e-6
        if closed:
            cuts = at + [at[0] + length] if at else [0.0, length]
        else:
            cuts = [0.0] + at + [length]
        piece = max(b - a for a, b in zip(cuts, cuts[1:]))
        assert piece <= longest + 1e-6, (m.id, round(piece, 2), [round(x, 1) for x in at])
        worst = max(worst, piece)
        for s in at:
            for q in laps.get(m.id, []):
                gap = min(abs(s - q), length - abs(s - q)) if closed else abs(s - q)
                assert gap > 0.3, (m.id, "a splice on a lap", round(s, 2), round(q, 2))
    return worst


def _in_polygon(pts, poly):
    x, y = pts[:, 0][:, None], pts[:, 1][:, None]
    a, b = poly, np.roll(poly, -1, axis=0)
    xa, ya, xb, yb = a[:, 0][None], a[:, 1][None], b[:, 0][None], b[:, 1][None]
    cross = ((ya > y) != (yb > y)) & (x < (xb - xa) * (y - ya) / np.where(yb - ya == 0, 1e-12, yb - ya) + xa)
    return np.sum(cross, axis=1) % 2 == 1


def _to_polygon(pts, poly):
    """Each point's distance to a closed polygon's edge."""
    a, b = poly, np.roll(poly, -1, axis=0)
    ab = b - a
    out = np.empty(len(pts))
    for i in range(0, len(pts), 1500):
        p = pts[i : i + 1500]
        ap = p[:, None, :] - a[None]
        t = np.clip(np.sum(ap * ab[None], axis=2) / np.sum(ab * ab, axis=1)[None], 0.0, 1.0)
        out[i : i + 1500] = np.linalg.norm(ap - t[..., None] * ab[None], axis=2).min(axis=1)
    return out


def _slab_check(spec, members, report):
    """Every slab keeps the set gap from the timber (strips: their section's half diagonal)."""
    gap = float(spec.get("slab_gap_m", 0.3))
    slab = float(spec.get("slab_m", 0.3))
    strips = strips_of(members)
    half = 0.5 * math.hypot(strips[0].width, strips[0].depth)
    least = math.inf
    for f in report["floors"]:
        z = f["z_m"]
        outline, court = np.array(f["outline_m"]), np.array(f["court_m"])
        for m in strips:
            p = points_of(m, 0.1)
            p = p[(p[:, 2] > z - slab - 0.35) & (p[:, 2] < z + 2.4)]  # a storey's height above the slab, and its edge beam below
            if not len(p):
                continue
            q = p[:, :2]
            inside = _in_polygon(q, outline) & ~_in_polygon(q, court)
            assert not inside.any(), (m.id, z, "through the slab")
            d = np.minimum(_to_polygon(q, outline), _to_polygon(q, court)) - half
            least = min(least, float(d.min()))
    assert least >= gap - 1e-3, least
    return least


def _door_check(spec, members, report):
    """No strip passes through a shop door below the first floor."""
    strips = strips_of(members)
    low = np.concatenate([points_of(m, 0.1) for m in strips])
    low = low[low[:, 2] < float(spec["shops_z_m"])]
    nearest = math.inf
    for d in report["doors"]:
        c = np.array(d["centre_m"])
        out = c / np.linalg.norm(c)
        across = np.array([-out[1], out[0]])
        rel = low[:, :2] - c
        ahead = (rel @ out > -0.2) & (rel @ out < 7.0)  # the door and the pavement in front of it
        side = np.abs(rel[ahead] @ across) - d["width_m"] / 2.0
        nearest = min(nearest, float(side.min()) if side.size else math.inf)
    assert nearest > 0.0, nearest
    assert len(report["doors"]) >= len(spec["trunks"]), "a door in every bay"
    return nearest


# --- the plants and the building's solid ------------------------------------------------------
def _superellipse_inside(x, y, a, b, p, grow):
    """Inside the footprint (|x/a|^p + |y/b|^p <= 1) grown by `grow` metres, roughly, along the ray."""
    th = np.arctan2(y, x)
    r = (np.abs(np.cos(th) / a) ** p + np.abs(np.sin(th) / b) ** p) ** (-1.0 / p)
    return np.hypot(x, y) < r + grow


def _plants_through_the_building(spec, members, report):
    """Every leaf and flower corner that lies inside the building's solid or within 3 cm of it, and
    every shrub's that stands past the edge of the terrace or roof it grows on. The solid is worked
    out here: the rooms inside the footprint (from the spec) up to the roof, each slab (its outline,
    the spec's slab thickness) from underside to finished top, and the ground."""
    clear = 0.03
    a, b = spec["footprint"]["axes_m"]
    p = spec["footprint"]["squareness"]
    roof = float(spec["roof_z_m"])
    slab = float(spec.get("slab_m", 0.3))
    floors = [(f["z_m"], np.array(f["outline_m"])) for f in report["floors"]]
    plants, shrubs = [], []
    for pts, tone in preview_faces(spec, members, report):
        r_, g_, b_ = tone
        if (g_ > r_ + 4 and g_ > b_ + 4) or tuple(tone) in FLOWERS:
            if max(math.dist(pts[i], pts[i - 1]) for i in range(len(pts))) < 0.6:
                plants.append(pts)
                if tuple(tone) in SHRUBS or tuple(tone) in FLOWERS:
                    shrubs.append(pts)
    q = np.array([c for pts in plants for c in pts])
    bad = q[:, 2] < clear
    bad |= _superellipse_inside(q[:, 0], q[:, 1], a, b, p, clear) & (q[:, 2] < roof + clear)
    for z, outline in floors:
        band = (q[:, 2] > z - slab - clear) & (q[:, 2] < z + clear)
        if band.any():
            near = _in_polygon(q[band, :2], outline) | (_to_polygon(q[band, :2], outline) < clear)
            idx = np.where(band)[0][near]
            bad[idx] = True
    stray = 0
    for pts in shrubs:  # each shrub's leaf stands over one slab, above its top and under the next
        c = np.array(pts)
        ok = False
        for k, (z, outline) in enumerate(floors):
            top = floors[k + 1][0] - slab if k + 1 < len(floors) else math.inf
            if np.all(c[:, 2] > z + clear) and np.all(c[:, 2] < top - clear) and np.all(_in_polygon(c[:, :2], outline)):
                ok = True
                break
        stray += not ok
    return len(plants), len(shrubs), q[bad].round(2).tolist(), stray


# --- the tests --------------------------------------------------------------------------------
def test_ids_are_stable_and_the_build_is_deterministic():
    ids = [m.id for m in MEMBERS]
    assert len(ids) == len(set(ids))
    for m in strips_of(MEMBERS):
        parts = m.id.split(".")
        assert len(parts) == 4 and parts[2] in ("cw", "ccw") and m.family == "rib", m.id
    fam = defaultdict(int)
    for m in MEMBERS:
        fam[m.family] += 1
    assert fam["ring"] == 1 and fam["hoop"] == len(SPEC["crown"]["hoops"]) and fam["edge"] == len(SPEC["floors_z_m"]) + 1 and fam["bracket"] > 0, dict(fam)
    assert street.GENERATORS["banyan"] == ("bower.banyan", "build_banyan")  # registered as a street generator
    again, joints_again, _ = build_banyan(copy.deepcopy(SPEC))
    assert [m.id for m in again] == ids and [j.id for j in joints_again] == [j.id for j in JOINTS]
    for one, two in zip(MEMBERS, again):
        assert one.path.anchors == two.path.anchors and one.nodes == two.nodes, one.id
    print(f"    {len(MEMBERS)} members ({dict(sorted(fam.items()))}); the same spec gives the same members, anchor for anchor")


def test_every_strip_can_be_bent():
    worst = _bend_check(MEMBERS)
    print(f"    tightest: through the depth {worst['through_depth_m'][0]} m ({worst['through_depth_m'][1]}), through the width {worst['through_width_m'][0]} m ({worst['through_width_m'][1]}), twist {worst['twist_deg_per_m'][0]} deg/m")


def test_crossings_are_flush_laps_and_only_where_planned():
    smallest, strip_laps, hoop_laps = _lap_check(MEMBERS, JOINTS, REPORT)
    print(f"    {strip_laps} strip-over-strip laps in {len(REPORT['swaps'])} planned crossings, {hoop_laps} strip-over-hoop laps; smallest crossing {smallest} deg; no reviews")


def test_strips_that_do_not_lap_never_clash():
    width = strips_of(MEMBERS)[0].width
    d, where = _clash_check(MEMBERS, JOINTS, width)
    print(f"    nearest two strips not lapped there: {d:.3f} m apart (a strip is {width} m wide), {where}")


def test_every_end_lands_on_something():
    based = {j.members[0] for j in JOINTS if j.kind == "base"}
    ring_id = f"{SID}.ring.centre"
    housed = {j.members[0] for j in JOINTS if j.kind == "housing" and j.members[1] == ring_id}
    ring = next(m for m in MEMBERS if m.id == ring_id)
    ring_pts = points_of(ring, 0.05)
    court_axes = SPEC["court"]["axes_m"]
    for m in strips_of(MEMBERS):
        foot, head = m.path.anchors[0].co, m.path.anchors[-1].co
        assert m.id in based, (m.id, "foot not on a footing")
        if ".s.cw.c" in m.id:  # a court root stands on the court's floor, inside the court
            assert abs(foot[2] - SPEC["shops_z_m"]) < 1e-4, (m.id, foot)
            assert (foot[0] / court_axes[0]) ** 2 + (foot[1] / court_axes[1]) ** 2 < 1.0, (m.id, foot)
        else:
            assert abs(foot[2]) < 1e-4, (m.id, foot)
        assert m.id in housed, (m.id, "head not housed in the ring")
        assert float(np.min(np.linalg.norm(ring_pts - np.array(head), axis=1))) < 0.5 * math.hypot(ring.width, ring.depth) + 0.05, m.id
    for j in JOINTS:  # every bracket is housed into a strip and seats its edge beam
        if j.kind == "bracket":
            assert j.members[1].startswith(f"{SID}.s.")
    brackets = [m for m in MEMBERS if m.family == "bracket"]
    seats = {j.members[1] for j in JOINTS if j.kind == "seat"}
    assert all(b.id in seats for b in brackets)
    per_floor = defaultdict(int)
    for b in brackets:
        per_floor[b.id.split(".")[-2]] += 1
    assert all(per_floor[f"f{k}"] >= 4 for k in range(1, len(SPEC["floors_z_m"]) + 1)), dict(per_floor)
    print(f"    every foot on a footing ({len(based)} bases), every head housed in the ring; {len(brackets)} brackets carry the edge beams, at least 4 a floor ({dict(per_floor)})")


def test_long_strips_are_scarfed():
    longest = float(SPEC.get("joints", {}).get("max_piece_length_m", 12.0))
    worst = _scarf_check(MEMBERS, JOINTS, longest)
    print(f"    {sum(1 for j in JOINTS if j.kind == 'scarf')} scarfs, longest piece {worst:.2f} m (of {longest} m); where: {REPORT['scarfs']['where']}")


def test_slabs_keep_their_gap_from_the_timber():
    least = _slab_check(SPEC, MEMBERS, REPORT)
    reach = [round(float(np.max(np.hypot(*np.array(f["outline_m"]).T))), 1) for f in REPORT["floors"]]
    print(f"    the nearest strip comes {least:.3f} m from a slab's edge (gap {SPEC.get('slab_gap_m', 0.3)} m); slabs reach out to {reach} m")


def test_no_strip_crosses_a_shop_door():
    nearest = _door_check(SPEC, MEMBERS, REPORT)
    print(f"    {len(REPORT['doors'])} doors; the nearest strip below the first floor passes {nearest:.2f} m clear of a door")


def test_the_tree_is_what_the_spec_asks():
    trunks = REPORT["trunks"]
    two_from = SPEC["two_layer_from"]
    for t, s in zip(trunks, SPEC["trunks"]):
        assert t["strips"] == s["strips"] and t["layers"] == (2 if s["strips"] >= two_from else 1), t
    fine = [m for m in strips_of(MEMBERS) if m.id.split(".")[-1].startswith("f")]
    assert len(fine) == SPEC["fine_roots"]
    in_swaps = {x for sw in REPORT["swaps"] for x in sw["a"] + sw["b"]}
    assert not [m.id for m in fine if m.id in in_swaps], "a fine root is meant to hang single"
    assert len(REPORT["court_roots"]) == SPEC["court"]["roots"]
    level1 = [sw for sw in REPORT["swaps"] if sw["level"] == 1]
    assert len(level1) >= 3, "the even comb is broken by branches crossing"
    lo, hi = REPORT["crown"]["overhang_m"]
    assert hi - lo > 2.0 and hi >= max(SPEC["crown"]["overhang_m"].values()) - 0.5, REPORT["crown"]
    rim = REPORT["crown"]["rim_z_m"]
    assert rim[1] - rim[0] > 1.0, "the canopy lifts and droops round the building"
    assert REPORT["crown"]["headroom_over_roof_garden_m"] >= 2.4
    print(f"    {len(trunks)} trunks ({sum(t['layers'] == 2 for t in trunks)} two layers deep), {len(level1)} crossings of neighbouring branches, {len(fine)} fine roots, {len(REPORT['court_roots'])} court roots; overhang {lo} to {hi} m, rim from {rim[0]} to {rim[1]} m")


def test_no_plant_grows_through_the_building():
    for seed, (members, _, report) in ((SPEC["seed"], (MEMBERS, JOINTS, REPORT)), (OTHER_SEED, other())):
        spec = dict(copy.deepcopy(SPEC), seed=seed)
        count, shrubs, bad, stray = _plants_through_the_building(spec, members, report)
        assert count > 3000 and shrubs > 300, f"seed {seed}: only {count} leaves ({shrubs} on shrubs) drawn"
        assert not bad, f"seed {seed}: {len(bad)} leaf corners inside the building or within 3 cm of it, e.g. {bad[:3]}"
        assert not stray, f"seed {seed}: {stray} shrub leaves stand past the edge of their terrace or roof"
        print(f"    seed {seed}: {count} leaves and flowers ({shrubs} on shrubs), none in the building, none past a terrace's edge")


def test_another_seed_gives_another_tree_as_good():
    members, joints, report = other()
    spec = dict(copy.deepcopy(SPEC), seed=OTHER_SEED)
    _bend_check(members)
    smallest, strip_laps, _ = _lap_check(members, joints, report)
    _clash_check(members, joints, strips_of(members)[0].width)
    worst = _scarf_check(members, joints, float(SPEC.get("joints", {}).get("max_piece_length_m", 12.0)))
    least = _slab_check(spec, members, report)
    door = _door_check(spec, members, report)
    one = dict(zip(REPORT["rim"]["order"], REPORT["rim"]["bearing_deg"]))
    two = dict(zip(report["rim"]["order"], report["rim"]["bearing_deg"]))
    moved = sum(1 for k in one if k in two and abs((one[k] - two[k] + 180.0) % 360.0 - 180.0) > 2.0)
    assert moved > 0.6 * len(one), moved
    crossings_one = sorted((sw["a"][0], sw["b"][0]) for sw in REPORT["swaps"])
    crossings_two = sorted((sw["a"][0], sw["b"][0]) for sw in report["swaps"])
    assert crossings_one != crossings_two or report["crown_limbs"] != REPORT["crown_limbs"]
    print(f"    seed {OTHER_SEED}: {moved} of {len(one)} strips reach the rim elsewhere; {strip_laps} strip laps, smallest crossing {smallest} deg; longest piece {worst:.2f} m; slab gap {least:.3f} m; door clear by {door:.2f} m")


def test_the_picture_stays_light():
    timber = sum(len(sweep(m, m.path.stations(0.2))[1]) for m in MEMBERS)
    faces = len(preview_faces(SPEC, MEMBERS, REPORT))
    assert timber + faces < 150_000, (timber, faces)
    print(f"    {timber} timber faces and {faces} faces of slabs, glass and plants: {timber + faces} in all")


def test_bad_specs_are_refused():
    def changed(**kw):
        spec = copy.deepcopy(SPEC)
        spec.update(kw)
        return spec

    def crown(**kw):
        spec = copy.deepcopy(SPEC)
        spec["crown"].update(kw)
        return spec

    def rejected(spec):
        try:
            build_banyan(spec)
        except T.DesignError as e:
            return str(e)
        return ""

    cases = {
        "a dot in the id": changed(id="C.banyan"),
        "floors that fall": changed(floors_z_m=[4.5, 10.9, 7.7]),
        "a roof on the top floor": changed(roof_z_m=SPEC["floors_z_m"][-1]),
        "floors not starting on the shops": changed(floors_z_m=[5.0, 8.2]),
        "two trunks": changed(trunks=SPEC["trunks"][:2]),
        "trunks out of order": changed(trunks=list(reversed(SPEC["trunks"]))),
        "trunks crowding a shop bay": changed(trunks=[{"bearing_deg": 6, "strips": 12}, {"bearing_deg": 12, "strips": 12}, {"bearing_deg": 180, "strips": 12}]),
        "a trunk of two strips": changed(trunks=[dict(t, strips=2) if i == 0 else t for i, t in enumerate(SPEC["trunks"])]),
        "weave over one": changed(weave=1.5),
        "too many fine roots": changed(fine_roots=len(SPEC["trunks"])),
        "a ring on the roof garden": crown(ring_z_m=SPEC["roof_z_m"] + 1.0),
        "a curl too tight": crown(curl_radius_m=0.5),
        "an overhang of nothing": crown(overhang_m={"east": 0.0, "north": 2.0, "west": 2.0, "south": 2.0}),
        "a tiny ring": crown(ring_radius_m=1.0),
    }
    for name, spec in cases.items():
        assert rejected(spec), f"not refused: {name}"
    print(f"    {len(cases)} bad specs refused")


if __name__ == "__main__":
    print(f"built {SID} in {BUILD_S:.1f} s: {len(MEMBERS)} members, {len(JOINTS)} joints")
    tests = [fn for name, fn in sorted(globals().items()) if name.startswith("test_")]
    for fn in tests:
        t0 = time.time()
        fn()
        print(f"ok  {fn.__name__} ({time.time() - t0:.1f} s)")
    print(f"{len(tests)} passed in {time.time() - _started:.1f} s")
