"""Checks on the CLT block and its Bower facade, on the real output. No Blender needed: python tests/test_clt_block.py"""
import copy
import json
import math
import sys
import time
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from bower import street  # noqa: E402
from bower import topology as T  # noqa: E402
from bower.bending import bends  # noqa: E402
from bower.centreline import dot, norm, sub  # noqa: E402
from bower.clt_block import CHARACTERS, LIMITS, PERGOLA_MAX_M, _design, build_clt_block, preview_faces  # noqa: E402
from bower.member import sweep  # noqa: E402

SPEC = json.loads((REPO / "design" / "clt_C.json").read_text(encoding="utf-8"))
_started = time.time()
MEMBERS, JOINTS, REPORT = build_clt_block(SPEC)  # built once for every test
BUILD_S = time.time() - _started
DSN = _design(SPEC)
SID = SPEC["id"]
BY_ID = {m.id: m for m in MEMBERS}
STRIPS = [m for m in MEMBERS if m.id.startswith(f"{SID}.s.")]
RAILS = [m for m in MEMBERS if ".ring." in m.id]
TIES = [m for m in MEMBERS if m.family == "tie"]
LATTICE = STRIPS + RAILS
LAPS = [j for j in JOINTS if j.kind == "cross_lap"]
FACADE, BLOCK = DSN["facade"], DSN["block"]


def rejected(spec) -> str:
    try:
        build_clt_block(spec)
    except T.DesignError as e:
        return str(e)
    return ""


def test_ids_are_stable_and_the_build_is_deterministic():
    ids = [m.id for m in MEMBERS]
    assert len(ids) == len(set(ids))
    for m in STRIPS:
        parts = m.id.split(".")
        assert len(parts) == 4 and parts[2] in ("cw", "ccw") and m.family == "rib", m.id
    assert all(m.family == "ring" for m in RAILS) and all(m.role == "secondary" for m in TIES)
    assert street.build(SPEC)[0][0].id == MEMBERS[0].id  # registered as a street generator
    again, joints_again, _ = build_clt_block(copy.deepcopy(SPEC))
    assert [m.id for m in again] == ids and [j.id for j in joints_again] == [j.id for j in JOINTS]
    for one, other in zip(MEMBERS, again):
        assert one.path.anchors == other.path.anchors and one.nodes == other.nodes, one.id
    print(f"    {len(STRIPS)} strips, {len(RAILS)} rails and ledgers, {len(TIES)} ties; the same spec gives the same members, anchor for anchor")


def test_every_strip_can_be_bent():
    worst = {"through_depth_m": (math.inf, ""), "through_width_m": (math.inf, ""), "twist_deg_per_m": (0.0, "")}
    for m in STRIPS:
        b = bends(m, 0.05)
        for key in ("through_depth_m", "through_width_m"):
            if b[key] is not None and b[key] < worst[key][0]:
                worst[key] = (b[key], m.id)
        if b["twist_deg_per_m"] > worst["twist_deg_per_m"][0]:
            worst["twist_deg_per_m"] = (b["twist_deg_per_m"], m.id)
    assert worst["through_depth_m"][0] >= LIMITS["through_depth_m"], worst
    assert worst["through_width_m"][0] >= LIMITS["through_width_m"], worst
    assert worst["twist_deg_per_m"][0] <= LIMITS["twist_deg_per_m"], worst
    rails = min(bends(m, 0.05)["through_depth_m"] or math.inf for m in RAILS)
    assert rails >= LIMITS["through_depth_m"], rails  # rails bend round the corner, through their depth
    print(f"    tightest strip bend through its depth {worst['through_depth_m'][0]} m ({worst['through_depth_m'][1]}), through its width {worst['through_width_m'][0]} m; fastest twist {worst['twist_deg_per_m'][0]} deg/m; tightest rail {rails} m")


def test_crossings_are_flush_laps_in_one_layer():
    assert LAPS
    angles = sorted(j.angle_deg for j in LAPS)
    assert angles[0] >= LIMITS["crossing_deg"], f"a lap crosses at {angles[0]} deg"
    uneven = [j.id for j in JOINTS if "uneven" in j.review]
    assert not uneven, uneven[:5]
    alongside = [j.id for j in JOINTS if j.kind == "alongside"]
    assert not alongside, alongside[:5]
    # strips and rails lie in the facade surface, depth square to it
    worst_off, worst_square = 0.0, 1.0
    for m in LATTICE:
        for st in m.path.stations(0.25):
            p = st.point
            if p[2] > FACADE.vb - 0.05:
                continue  # the pergola is checked below
            if not _on_a_face(p):
                continue  # round a corner: lapped and bent like the rest, checked through its joints and bends
            worst_off = max(worst_off, abs(BLOCK.outside_distance(p[0], p[1]) - FACADE.d))
            worst_square = min(worst_square, -dot(st.depth_axis, _outward(p)))
    assert worst_off < 0.004, f"a station stands {worst_off * 1000:.1f} mm off the facade surface"
    assert worst_square > 0.999, f"a depth axis strays {math.degrees(math.acos(worst_square)):.1f} deg from square to the surface"
    # every crossing the design makes is found as a lap
    pairs = {frozenset(j.members) for j in LAPS}
    strips = sorted(DSN["strips"], key=lambda s: s.id)
    expected = missing = 0
    for i, a in enumerate(strips):
        for b in strips[i + 1:]:
            top = min(a.v_end, b.v_end)
            prev = a.us[0] - b.us[0]
            for k in range(1, int(top / 0.05) + 1):
                du = a.us[k] - b.us[k]
                if (du > 0) != (prev > 0) and prev != 0.0:
                    expected += 1
                    missing += frozenset((a.id, b.id)) not in pairs
                    break
                prev = du
    assert missing == 0, f"{missing} of {expected} crossing pairs found no lap"
    print(f"    {len(LAPS)} laps, none uneven, none alongside; smallest crossing {angles[0]} deg, median {angles[len(angles) // 2]} deg; {expected} crossing pairs of strips all lapped")


def _on_a_face(p) -> bool:
    """Whether a point stands square in front of a face, clear of where the facade starts to turn a corner."""
    cx, cy = BLOCK.centre
    turn = FACADE.corner_reach - FACADE.d + 0.02
    return (abs(p[0] - cx) <= BLOCK.hx - turn) != (abs(p[1] - cy) <= BLOCK.hy - turn) and (abs(p[0] - cx) <= BLOCK.hx or abs(p[1] - cy) <= BLOCK.hy)


def _outward(p):
    """The facade surface's outward normal at a point standing in front of a face, below the pergola."""
    cx, cy = BLOCK.centre
    dx, dy = p[0] - cx, p[1] - cy
    ex, ey = max(abs(dx) - BLOCK.hx, 0.0), max(abs(dy) - BLOCK.hy, 0.0)
    return (math.copysign(1.0, dx), 0.0, 0.0) if ex else (0.0, math.copysign(1.0, dy), 0.0)


def test_strips_never_clash_where_they_do_not_lap():
    lap_at = defaultdict(list)
    for j in LAPS:
        lap_at[frozenset(j.members)].append(j.at_m)
    shared = defaultdict(set)
    for m in LATTICE:
        for node in m.nodes:
            shared[node].add(m.id)
    jointed = {frozenset((a, b)) for g in shared.values() for a in g for b in g if a < b}
    stations = {m.id: m.path.stations(0.05) for m in LATTICE}
    cell = 0.1
    grid = defaultdict(list)
    for mid, along in stations.items():
        for st in along:
            grid[(math.floor(st.point[0] / cell), math.floor(st.point[1] / cell), math.floor(st.point[2] / cell))].append((mid, st))
    closest = math.inf
    bad = []
    for key, here in grid.items():
        near = [x for dx in (-1, 0, 1) for dy in (-1, 0, 1) for dz in (-1, 0, 1) for x in grid.get((key[0] + dx, key[1] + dy, key[2] + dz), ())]
        for mid, st in here:
            w = BY_ID[mid].width
            for oid, ot in near:
                if oid <= mid:
                    continue
                gap = norm(sub(st.point, ot.point))
                limit = max(w, BY_ID[oid].width) if mid.startswith(f"{SID}.s.") and oid.startswith(f"{SID}.s.") else (w + BY_ID[oid].width) / 2.0
                if gap >= limit:
                    continue
                pair = frozenset((mid, oid))
                if any(norm(sub(st.point, at)) < 0.35 for at in lap_at.get(pair, ())):
                    continue
                if pair in jointed:  # a head on its rail, or strips glued side by side in a bundle (which stand a pitch apart)
                    continue
                bad.append((mid, oid, round(gap, 3), tuple(round(c, 2) for c in st.point)))
    # the closest two strips come where they do not cross: side by side in a bundle, a pitch apart
    for a in DSN["strips"]:
        for b in DSN["strips"]:
            if a.bundle == b.bundle and a.q + 1 == b.q:
                closest = min(closest, abs(a.us[0] - b.us[0]))
    assert not bad, bad[:6]
    assert closest >= max(m.width for m in STRIPS), closest
    # ties: clear of every member but the one they hold
    hits = []
    for t in TIES:
        host = next(n for n in t.nodes)
        holder = [m for m in LATTICE if host in m.nodes][0]
        end = t.path.station_at(t.path.length).point
        for m in LATTICE:
            if m is holder:
                continue
            for st in stations[m.id]:
                v = sub(end, st.point)
                if abs(v[2]) > 0.3 or norm(v) > 0.3:
                    continue
                if abs(dot(v, st.width_axis)) < m.width / 2 + t.width / 2 and abs(dot(v, st.tangent)) < 0.05 and -0.02 < dot(v, st.depth_axis) < m.depth / 2 + t.depth / 2 + 0.1:
                    hits.append((t.id, m.id))
                    break
    assert not hits, hits[:5]
    print(f"    no two lattice members come within a strip width of each other except at their laps and joints; bundle strips stand {closest:.3f} m apart; {len(TIES)} ties clear")


def test_the_facade_stands_off_the_clt_and_clear_of_the_shop_doors():
    standoff = SPEC["standoff_m"]
    nearest = math.inf
    for m in LATTICE:
        for st in m.path.stations(0.1):
            p = st.point
            if p[2] <= FACADE.vb:
                nearest = min(nearest, BLOCK.outside_distance(p[0], p[1]) - m.depth / 2.0)
    assert nearest >= standoff - 0.05, f"the facade's inner face comes {nearest:.3f} m from the CLT"
    # over the terrace the pergola stays above the parapet and outside the top floor
    x0, x1, y0, y1 = BLOCK.top_box()
    lowest = math.inf
    for m in STRIPS:
        for st in m.path.stations(0.1):
            p = st.point
            if BLOCK.outside_distance(p[0], p[1]) == 0.0:
                lowest = min(lowest, p[2] - m.depth / 2.0)
                assert not (x0 < p[0] < x1 and y0 < p[1] < y1), (m.id, p)
    if REPORT["facade"]["pergola"]:
        assert lowest > BLOCK.terrace + 1.1, lowest
    # below the first floor no strip stands in front of a shop door
    doors = 0
    for name, shop in DSN["shops"].items():
        f = BLOCK.faces[name]
        for door in shop["doors"]:
            if not door:
                continue
            doors += 1
            for m in STRIPS:
                for st in m.path.stations(0.1):
                    p = st.point
                    if p[2] >= 4.5:
                        break
                    s = (p[0] - f.corner[0]) * f.e[0] + (p[1] - f.corner[1]) * f.e[1]
                    out = (p[0] - f.corner[0]) * f.n[0] + (p[1] - f.corner[1]) * f.n[1]
                    if 0.0 < out < 3.0:
                        assert not door[0] - m.width / 2 < s < door[1] + m.width / 2, (m.id, name, door, round(s, 2))
    assert doors >= len(DSN["shops"]["south"]["bays"]) - 1
    print(f"    the timber's inner face stays {nearest:.3f} m from the CLT (standoff {standoff} m); pergola at least {lowest - BLOCK.terrace:.2f} m over the terrace; {doors} shop doors clear")


def test_every_end_lands_on_something():
    kinds = defaultdict(list)
    for j in JOINTS:
        kinds[j.kind].append(j)
    bases = {j.members[0] for j in kinds["base"]}
    assert bases == {m.id for m in STRIPS}, "every strip stands on its footing"
    housed = {j.members[0]: j.members[1] for j in kinds["housing"]}
    assert set(housed) == {m.id for m in STRIPS}, "every strip's head is housed into a rail, the top rail or a ledger"
    assert all(".ring." in h for h in housed.values())
    for m in STRIPS:  # the head ends on the rail's centreline
        head = m.path.station_at(m.path.length).point
        rail = BY_ID[housed[m.id]]
        gap = min(norm(sub(head, st.point)) for st in rail.path.stations(0.02))
        assert gap < 0.02, (m.id, gap)
    ties_on = defaultdict(list)
    for j in kinds["tie"]:
        ties_on[j.members[1]].append(j)
    for r in RAILS:
        if "ledger" in r.id:
            continue  # bolted along the top floor's roof upstand
        at = sorted(c.at_m for j in ties_on[r.id] for c in j.cuts if c.member == r.id)
        assert len(at) >= 2 and at[0] < 0.4 and at[-1] > r.path.length - 0.4, (r.id, at, r.path.length)
        # an end lands on its tie and on nothing else
        laps = sorted(c.at_m for j in LAPS if r.id in j.members for c in j.cuts if c.member == r.id)
        assert not laps or (laps[0] > 0.2 and laps[-1] < r.path.length - 0.2), (r.id, laps[:2], laps[-2:], r.path.length)
    levels = REPORT["ties"]["per_level"]
    assert all(n >= 3 for n in levels.values()), levels
    assert all(t.path.length >= SPEC["standoff_m"] - 0.05 for t in TIES)  # each spans the gap from slab edge to timber
    print(f"    {len(bases)} feet on footings, {len(housed)} heads housed, every rail tied at both ends; ties per slab edge {levels}")


def test_long_pieces_are_scarfed():
    longest = 12.0
    scarfs = defaultdict(int)
    for j in JOINTS:
        if j.kind == "scarf":
            scarfs[j.members[0]] += 1
    for m in MEMBERS:
        assert scarfs[m.id] == max(0, math.ceil(m.path.length / longest) - 1), (m.id, m.path.length, scarfs[m.id])
    assert REPORT["scarfs"] == sum(scarfs.values())
    print(f"    {REPORT['scarfs']} scarfs; longest strip {max(m.path.length for m in STRIPS):.1f} m")


def test_the_trees_thin_hard_as_they_climb():
    """Each tree is dense low and thins to a few leaders at the top floors; its other branches end
    lower, at many heights, each on a rail."""
    strips = DSN["strips"]

    def standing(z):
        return sum(1 for s in strips if s.v_end > z)

    low, mid, high = standing(6.0), standing(14.0), standing(DSN["top_v"] - 0.1)
    assert low > mid > high and high <= 0.3 * low, (low, mid, high)
    per_bundle = REPORT["strips_per_bundle"]
    assert all(b["at_the_top"] <= 4 for b in per_bundle), per_bundle  # a few leaders per tree, not a cage
    assert all(b["at_the_top"] >= 1 for b in per_bundle), per_bundle  # but every tree reaches the top
    ends = defaultdict(int)
    for s in strips:
        ends[round(s.v_end, 2)] += 1
    assert len(ends) >= 5, ends  # it thins at many heights, not on one line
    pergola = [s for s in strips if s.end == "ledger"]
    if REPORT["facade"]["pergola"]:
        assert len(pergola) >= 4 and all(s.leader for s in pergola), [s.id for s in pergola]
    # the top rail is broken: a planter at each tree, not one rail across the facade
    tops = [r for r in RAILS if ".ring.top" in r.id]
    assert sum(r.path.length for r in tops) < 0.5 * (DSN["u_range"][1] - DSN["u_range"][0])
    print(f"    strips standing at 6 m {low}, at 14 m {mid}, at the top {high}; per tree at the top {[b['at_the_top'] for b in per_bundle]}; they stop at {len(ends)} heights; {len(pergola)} leaders run on into the pergola")


def test_every_rail_holds_a_balcony_or_a_planter():
    """No rail is there for show: each is where branches end, and holds a balcony (with a door behind
    it) or a planter."""
    rails = REPORT["rails"]
    assert rails and all(r["heads"] >= 1 for r in rails), [r["id"] for r in rails if not r["heads"]]
    assert all(r["balcony"] or r["trough"] for r in rails), [r["id"] for r in rails if not (r["balcony"] or r["trough"])]
    balconies = [r for r in DSN["rails"] if r["balcony"]]
    assert len(balconies) >= 4, len(balconies)
    walls = {(w["face"], w["storey"]): w for w in DSN["layout"]["walls"]}
    level_storey = {f"f{k + 1}": k + 1 for k in range(len(BLOCK.floors) - 1)}
    for r in balconies:
        doors = 0
        for p in FACADE.pieces:
            if p.kind != "line" or p.u1 < r["u0"] or p.u0 > r["u1"]:
                continue
            a, b = p.s0 + max(p.u0, r["u0"]) - p.u0, p.s0 + min(p.u1, r["u1"]) - p.u0
            doors += sum(1 for h in walls[(p.face.name, level_storey[r["level"]])]["holes"] if h[4] == "door" and a - 0.2 < (h[0] + h[1]) / 2 < b + 0.2)
        assert doors >= 1, f"balcony {r['id']} has no door behind it"
    # balconies stand where the trees are: every one is held by a branch
    print(f"    {len(rails)} rails, each where branches end; {len(balconies)} balconies, each with a door; {sum(1 for r in rails if not r['balcony'])} planters on their own")


def _strip_points(members):
    for m in members:
        if ".s." in m.id:
            for st in m.path.stations(0.1):
                yield m, st.point


def _glass_behind_strips(spec, members):
    """Openings of the flats on the facade faces with a strip standing square in front of them."""
    dsn = _design(spec)
    block = dsn["block"]
    bad = []
    holes = [(w["face"], h) for w in dsn["layout"]["walls"] if w["storey"] > 0 and w["face"] in spec["facade_faces"] and not w.get("top") for h in w["holes"]]
    for m, p in _strip_points(members):
        for name, (s0, s1, zb, zt, kind) in holes:
            if not zb < p[2] < zt:
                continue
            f = block.faces[name]
            s = (p[0] - f.corner[0]) * f.e[0] + (p[1] - f.corner[1]) * f.e[1]
            out = (p[0] - f.corner[0]) * f.n[0] + (p[1] - f.corner[1]) * f.n[1]
            if 0.0 < out < 3.0 and s0 - m.width / 2 < s < s1 + m.width / 2:
                bad.append((m.id, name, kind, round(s, 2), round(p[2], 2)))
    return len(holes), bad


def test_no_strip_stands_in_front_of_glass():
    """Where a strip passes, that bay of wall is solid: no window or door of a flat has timber square in front of it."""
    count, bad = _glass_behind_strips(SPEC, MEMBERS)
    assert count > 40, count
    assert not bad, bad[:6]
    o = REPORT["openings_fitted_round_the_strips"]
    print(f"    {count} windows and doors on the facade faces, none behind a strip ({o['moved']} moved, {o['narrowed']} narrowed, {o['dropped']} left out for solid wall)")


def test_no_timber_stands_above_the_roofline():
    """Above the parapet there is only the pergola: low, under PERGOLA_MAX_M over the terrace and
    under the top floor's roof, and planted along its length. No bare hoops."""
    terrace = SPEC["ground_storey_m"] + SPEC["storeys"] * SPEC["storey_m"]
    parapet, roof = terrace + 1.1, terrace + SPEC["top_floor"]["height_m"]
    plants = _plant_faces(preview_faces(SPEC, MEMBERS, REPORT))
    grid = defaultdict(int)
    for pts in plants:
        c = [sum(q[k] for q in pts) / len(pts) for k in range(3)]
        grid[tuple(math.floor(x / 0.5) for x in c)] += 1
    highest, bare = 0.0, []
    for m in MEMBERS:
        if m.family == "tie":
            continue
        for st in m.path.stations(0.2):
            z = st.point[2] + m.depth / 2.0
            highest = max(highest, z)
            if z <= parapet:
                continue
            assert ".ring.ledger" in m.id or m.id in {s.id for s in DSN["strips"] if s.end == "ledger"}, (m.id, round(z, 2))
            assert z < min(terrace + PERGOLA_MAX_M, roof), (m.id, round(z, 2))
            if ".s." in m.id:
                key = tuple(math.floor(x / 0.5) for x in st.point)
                near = sum(grid.get((key[0] + i, key[1] + j, key[2] + k), 0) for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (-1, 0, 1))
                bare.append(near == 0)
    assert bare and sum(bare) < 0.15 * len(bare), f"{sum(bare)} of {len(bare)} pergola stations have no leaf near them"
    print(f"    the highest timber stands {highest - terrace:.2f} m over the terrace ({roof - terrace:.1f} m to the top floor's roof); above the parapet only the pergola, {100 - 100 * sum(bare) / len(bare):.0f}% of it planted")


def test_the_planting_varies():
    """Different climbers on neighbouring trees, thick low and thinner high, trailing plants under the troughs."""
    climbers = REPORT["character"]["climbers"]
    assert len(set(climbers)) >= 3 and all(a != b for a, b in zip(climbers, climbers[1:])), climbers
    plants = _plant_faces(preview_faces(SPEC, MEMBERS, REPORT))
    centres = [[sum(q[k] for q in pts) / len(pts) for k in range(3)] for pts in plants]
    length_low = sum(min(s.v_end, 8.0) - 1.0 for s in DSN["strips"] if s.v_end > 1.0)
    length_high = sum(max(0.0, min(s.v_end, DSN["top_v"]) - 15.0) for s in DSN["strips"])
    near = [c for c in centres if BLOCK.outside_distance(c[0], c[1]) > 1.0]
    low = sum(1 for c in near if 1.0 < c[2] < 8.0) / max(1.0, length_low)
    high = sum(1 for c in near if 15.0 < c[2] < DSN["top_v"]) / max(1.0, length_high)
    assert low > 1.5 * high, (round(low, 1), round(high, 1))
    troughs = [r for r in DSN["rails"] if r["trough"]]
    hanging = 0
    for r in troughs:
        z = r["v"] + 0.15
        hanging += sum(1 for c in near if z - 1.5 < c[2] < z - 0.1 and r["u0"] - 0.2 < _u_of(c) < r["u1"] + 0.2)
    assert hanging > 10 * len(troughs), (hanging, len(troughs))
    print(f"    climbers {climbers}; leaves per metre of strip below 8 m {low:.0f}, above 15 m {high:.0f}; {hanging} leaves trail under {len(troughs)} troughs")


def _u_of(c):
    """The facade station nearest a point, by a coarse search (for the planting test)."""
    best, at = math.inf, 0.0
    u = DSN["u_range"][0] - 1.0
    while u < DSN["u_range"][1] + 1.0:
        (x, y), _, _ = FACADE.base(u)
        d = (x - c[0]) ** 2 + (y - c[1]) ** 2
        if d < best:
            best, at = d, u
        u += 0.25
    return at


def _character_spec(name):
    """Building C's plot as another character would set it out: a quiet block with two trees, or a
    climbing frame on a narrower block with trees close together."""
    spec = copy.deepcopy(SPEC)
    spec["character"] = name
    spec["id"] = f"C_{name}"
    if name == "quiet":
        spec["bundles"] = [{"u_m": "corner", "strips": 15}, {"u_m": 10.0, "strips": 12}]
    else:
        spec["footprint_m"] = [18.0, 14.0]
        spec["bundles"] = [{"u_m": 4.4, "strips": 10}, {"u_m": 11.0, "strips": 9}, {"u_m": "corner", "strips": 12}, {"u_m": 26.0, "strips": 10}]
    return spec


def test_the_characters_differ_and_stay_makeable():
    said = []
    built = {}
    for name in ("quiet", "climbing_frame"):
        spec = _character_spec(name)
        members, joints, report = build_clt_block(spec)
        dsn = _design(spec)
        built[name] = (report, dsn)
        strips = [m for m in members if ".s." in m.id]
        assert report["character"]["name"] == name and report["character"]["wall"] == CHARACTERS[name]["wall"]
        assert report["smallest_crossing_deg"] is None or report["smallest_crossing_deg"] >= LIMITS["crossing_deg"], name
        assert not [j for j in joints if "uneven" in j.review or j.kind == "alongside"], name
        for m in strips:
            b = bends(m, 0.1)
            assert b["through_depth_m"] is None or b["through_depth_m"] >= LIMITS["through_depth_m"], (name, m.id, b)
            assert b["through_width_m"] is None or b["through_width_m"] >= LIMITS["through_width_m"], (name, m.id, b)
            assert b["twist_deg_per_m"] <= LIMITS["twist_deg_per_m"], (name, m.id, b)
        housed = {j.members[0] for j in joints if j.kind == "housing"}
        assert housed == {m.id for m in strips}, name
        assert len(report["strips_left_out"]) <= 3, (name, report["strips_left_out"])
        _, bad = _glass_behind_strips(spec, members)
        assert not bad, (name, bad[:4])
        strip_laps = [j for j in joints if j.kind == "cross_lap" and all(".s." in x for x in j.members)]
        said.append(f"{name}: {len(strips)} strips, {len(strip_laps)} laps between strips, {report['balconies']} balconies, {report['character']['wall']} wall, {report['character']['windows']} windows")
        built[name] = (report, dsn, len(strip_laps))
    # they read differently: the quiet block has the fewest strips and no lattice; the climbing frame crosses into one
    assert built["quiet"][2] <= 2 and built["climbing_frame"][2] > 10, (built["quiet"][2], built["climbing_frame"][2])
    assert len(_design(_character_spec("quiet"))["strips"]) < len(DSN["strips"])
    print("    " + "; ".join(said))


def test_neighbours_round_the_park_differ():
    sys.path.insert(0, str(REPO / "scripts"))
    import street_site  # noqa: E402
    if not street_site.PLOTS.exists():
        print("    the storyboard's plots are not here; skipped")
        return
    blds = {b["id"]: b for b in json.loads(street_site.PLOTS.read_text(encoding="utf-8"))["blds"]}
    ids = street_site.DEFAULT_PLOTS.split(",")
    chosen = street_site.characters_round_the_park(blds, ids, fixed={"C": "espalier"})
    ring = sorted(ids + ["C"], key=lambda p: math.atan2(*reversed(street_site.oriented_box(blds[p])[0])))
    names = [chosen[p][0] if p in chosen else "espalier" for p in ring]
    same = [(a, b) for a, b, x, y in zip(ring, ring[1:] + ring[:1], names, names[1:] + names[:1]) if x == y]
    assert not same, same
    assert len(set(names)) == 3
    print("    round the park: " + ", ".join(f"{p} {n}" for p, n in zip(ring, names)))


def test_the_block_is_listed_panel_by_panel():
    panels = REPORT["panels"]
    assert panels and all(p["width_m"] > 0.2 and p["height_m"] > 2.0 for p in panels)
    by = defaultdict(float)
    for p in panels:
        by[(p["face"], p["storey"])] += p["width_m"]
    for (face, storey), width in by.items():
        length = BLOCK.faces[face].length
        assert width <= length + 0.01, (face, storey, width)
        if not (storey == len(BLOCK.floors) and face in BLOCK.setback_faces):
            assert abs(width - length) < 0.01, (face, storey, width)
    # windows vary flat by flat (and round the strips): the south face's flats have several sizes of opening
    sizes = {tuple(o) for p in panels if p["face"] == "south" and 0 < p["storey"] < len(BLOCK.floors) for o in p["openings"]}
    assert len(sizes) >= 4, sizes
    doors = sum(k == "door" for p in panels for k in p["opening_kinds"] if p["storey"] > 0)
    assert doors > 0, "balconies have doors"
    print(f"    {len(panels)} wall panels listed; {len(sizes)} sizes of opening on the south face's flats; {doors} balcony doors")


def test_the_picture_stays_under_its_face_budget():
    timber = sum(len(sweep(m, m.path.stations(0.2))[1]) for m in MEMBERS)
    others = preview_faces(SPEC, MEMBERS, REPORT)
    leaves = sum(1 for corners, tone in others if len(corners) == 4 and tone[1] > tone[0] and tone[1] > tone[2])
    assert timber + len(others) < 150000, (timber, len(others))
    again = preview_faces(copy.deepcopy(SPEC), MEMBERS, REPORT)
    assert len(again) == len(others) and again[-1] == others[-1], "the plants come from a seeded random"
    print(f"    faces: timber {timber}, building and plants {len(others)} (about {leaves} green), total {timber + len(others)}")


def _plant_faces(faces):
    """The leaves and flowers among the drawn faces: small faces whose colour is green-led or a flower's."""
    from bower.clt_block import FLOWERS, WISTERIA
    blooms = set(FLOWERS) | set(WISTERIA)
    out = []
    for pts, tone in faces:
        r, g, b = tone
        if (g > r + 4 and g > b + 4) or tuple(tone) in blooms:
            if max(math.dist(pts[i], pts[i - 1]) for i in range(len(pts))) < 0.6:
                out.append(pts)
    return out


def _solids(spec):
    """The building's solid volumes as boxes, worked out here from the spec, not from the generator:
    the block to its terrace finish, and the set-back top floor to its roof finish."""
    w, d = spec["footprint_m"]
    cx, cy = spec["centre_m"]
    terrace = spec["ground_storey_m"] + spec["storeys"] * spec["storey_m"]
    boxes = [(cx - w / 2, cx + w / 2, cy - d / 2, cy + d / 2, 0.0, terrace + 0.05)]
    top = spec.get("top_floor")
    if top:
        sb, faces = top["setback_m"], top.get("faces", spec["facade_faces"])
        boxes.append((cx - w / 2 + sb * ("west" in faces), cx + w / 2 - sb * ("east" in faces),
                      cy - d / 2 + sb * ("south" in faces), cy + d / 2 - sb * ("north" in faces),
                      terrace, terrace + top["height_m"] + 0.05))
    return boxes


def _plants_through_the_building(spec):
    members, _, report = build_clt_block(spec)
    plants = _plant_faces(preview_faces(spec, members, report))
    boxes = _solids(spec)
    bad = [q for pts in plants for q in pts
           if q[2] < 0.0 or any(x0 < q[0] < x1 and y0 < q[1] < y1 and z0 < q[2] < z1 for x0, x1, y0, y1, z0, z1 in boxes)]
    return len(plants), bad


def test_no_plant_grows_through_the_building():
    for seed in (SPEC["seed"], 2, 5):
        spec = dict(copy.deepcopy(SPEC), seed=seed)
        count, bad = _plants_through_the_building(spec)
        assert count > 5000, f"seed {seed}: only {count} leaves drawn"
        assert not bad, f"seed {seed}: {len(bad)} leaf corners inside the building or the ground, e.g. {bad[:3]}"


def test_another_seed_gives_another_facade_as_good():
    spec = copy.deepcopy(SPEC)
    spec["seed"] = 2
    members, joints, report = build_clt_block(spec)
    dsn = _design(spec)
    one = sorted((s.id, round(s.u_at(12.0), 1), round(s.v_end, 1)) for s in DSN["strips"])
    two = sorted((s.id, round(s.u_at(12.0), 1), round(s.v_end, 1)) for s in dsn["strips"])
    moved = sum(1 for a, b in zip(one, two) if a[1] != b[1])
    assert moved > 0.6 * min(len(one), len(two)), moved
    assert report["smallest_crossing_deg"] >= LIMITS["crossing_deg"]
    assert not [j for j in joints if "uneven" in j.review or j.kind == "alongside"]
    for f in ("rib", "ring"):
        v = report["families"][f]
        assert v["tightest_through_depth_m"][0] >= LIMITS["through_depth_m"], v
    v = report["families"]["rib"]
    assert v["tightest_through_width_m"][0] >= LIMITS["through_width_m"] and v["max_twist_deg_per_m"] <= LIMITS["twist_deg_per_m"], v
    print(f"    seed 2: {moved} of {len(one)} strips stand elsewhere at 12 m; {report['laps']} laps (seed 1: {REPORT['laps']}), smallest crossing {report['smallest_crossing_deg']} deg; ends {report['strip_ends']}")


def test_the_knobs_steer_it_and_it_stays_makeable():
    said = []
    for name, change in (("no pergola", {"pergola": False}), ("climbing to 17.5 m", {"climb_m": 17.5}), ("a sparse lattice", {"density": {"low": 0.7, "high": 0.3}})):
        spec = copy.deepcopy(SPEC)
        spec.update(change)
        members, joints, report = build_clt_block(spec)
        strips = [m for m in members if m.id.startswith(f"{SID}.s.")]
        assert len(report["strips_left_out"]) <= 3, (name, report["strips_left_out"])
        assert report["smallest_crossing_deg"] is None or report["smallest_crossing_deg"] >= LIMITS["crossing_deg"], name  # None: nothing crosses
        assert not [j for j in joints if "uneven" in j.review or j.kind == "alongside"], name
        for m in strips:
            b = bends(m, 0.1)
            assert b["through_depth_m"] is None or b["through_depth_m"] >= LIMITS["through_depth_m"], (name, m.id, b)
            assert b["through_width_m"] is None or b["through_width_m"] >= LIMITS["through_width_m"], (name, m.id, b)
        if "pergola" in change:
            assert "ledger" not in report["strip_ends"] and not [m for m in members if "ledger" in m.id]
        if "climb_m" in change:
            assert max(st.point[2] for m in strips for st in m.path.stations(0.5)) < 17.5 + 0.3
        said.append(f"{name}: {len(strips)} strips, {report['laps']} laps, {len(report['strips_left_out'])} left out")
    print("    " + "; ".join(said))


def test_bad_specs_are_refused():
    def changed(**kw):
        spec = copy.deepcopy(SPEC)
        spec.update(kw)
        return spec

    cases = {
        "a dot in the id": changed(id="C.clt"),
        "faces that do not follow each other": changed(facade_faces=["south", "north"]),
        "an unknown face": changed(facade_faces=["front"]),
        "no bundles": changed(bundles=[]),
        "a bundle off the end": changed(bundles=[{"u_m": 1.0, "strips": 12}]),
        "bundles too close": changed(bundles=[{"u_m": 10.0, "strips": 12}, {"u_m": 12.0, "strips": 12}]),
        "too few strips": changed(bundles=[{"u_m": 10.0, "strips": 2}]),
        "a standoff too small": changed(standoff_m=0.5),
        "a seed that is not whole": changed(seed=1.5),
        "a tiny footprint": changed(footprint_m=[5.0, 5.0]),
        "a corner bundle with no corner": changed(facade_faces=["south"], bundles=[{"u_m": "corner", "strips": 12}]),
    }
    for name, spec in cases.items():
        assert rejected(spec), f"not refused: {name}"


if __name__ == "__main__":
    print(f"built {SID} in {BUILD_S:.1f} s: {len(MEMBERS)} members, {len(JOINTS)} joints")
    tests = [fn for name, fn in sorted(globals().items()) if name.startswith("test_")]
    for fn in tests:
        t0 = time.time()
        fn()
        print(f"ok  {fn.__name__} ({time.time() - t0:.1f} s)")
    print(f"{len(tests)} passed in {time.time() - _started:.1f} s")
