"""Checks on the basket: the woven timber shell of a tower of flats. No Blender needed: python tests/test_basket.py"""
import copy
import json
import math
import sys
import time
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from bower import topology as T  # noqa: E402
from bower.basket import Outline, Shell, build_basket  # noqa: E402
from bower.centreline import dot, norm, sub  # noqa: E402
from bower.timber import clearances  # noqa: E402

SPEC = json.loads((REPO / "design" / "basket_C.json").read_text(encoding="utf-8"))
_started = time.time()
MEMBERS, JOINTS, REPORT = build_basket(SPEC)  # built once for every test
BUILD_S = time.time() - _started
SID, N = SPEC["id"], SPEC["strands"]
BY_ID = {m.id: m for m in MEMBERS}
STRANDS = [m for m in MEMBERS if m.id.startswith(f"{SID}.s.")]
RINGS = [m for m in MEMBERS if m.id.startswith(f"{SID}.ring.f")]
SHELL = Shell(Outline(SPEC["axes_m"], SPEC["squareness"], SPEC["centre_m"], SPEC["bearing_deg"]), SPEC["profile"])
LAPS = [j for j in JOINTS if j.kind == "cross_lap"]


def is_strand(member_id: str) -> bool:
    return member_id.startswith(f"{SID}.s.")


def rejected(spec) -> str:
    try:
        build_basket(spec)
    except T.DesignError as e:
        return str(e)
    return ""


def test_counts_and_stable_ids():
    families = defaultdict(int)
    for m in MEMBERS:
        families[m.family] += 1
    assert families == {"rib": 2 * N, "ring": len(SPEC["floors_z_m"]), "sill": 1, "crown": 1}, dict(families)
    ids = [m.id for m in MEMBERS]
    assert len(ids) == len(set(ids))
    assert all(len(m.id.split(".")) == 4 and m.id.split(".")[2] in ("cw", "ccw") for m in STRANDS)
    assert {m.id for m in RINGS} == {f"{SID}.ring.f{k}" for k in range(1, len(SPEC["floors_z_m"]) + 1)}
    assert f"{SID}.ring.base" in BY_ID and f"{SID}.ring.top" in BY_ID
    again, joints_again, _ = build_basket(copy.deepcopy(SPEC))
    assert [m.id for m in again] == ids and [j.id for j in joints_again] == [j.id for j in JOINTS]
    for one, other in zip(MEMBERS, again):
        assert one.path.anchors == other.path.anchors and one.nodes == other.nodes


def test_strands_and_rings_lie_flush_in_the_shell():
    worst, worst_at, squarest = 0.0, None, 1.0
    for m in STRANDS + RINGS:
        for st in m.path.stations(0.07):  # between the points each member is drawn through
            p = st.point
            t = SHELL.outline.t_of_point(p[0], p[1])
            on, _, _, inward = SHELL.frame(t, p[2])
            off = abs(dot(sub(p, on), inward))  # p and its point on the shell lie on one ray from the axis, at one height
            if off > worst:
                worst, worst_at = off, (m.id, round(st.s, 2))
            squarest = min(squarest, dot(st.depth_axis, inward))
    assert worst < 0.003, f"{worst * 1000:.1f} mm off the shell at {worst_at}"
    assert squarest > 0.999, f"a depth axis strays {math.degrees(math.acos(squarest)):.1f} deg from the shell's normal"
    uneven = [j for j in LAPS if j.review]
    assert not uneven, [(j.id, j.review) for j in uneven[:5]]
    assert not REPORT["reviews"], REPORT["reviews"][:5]
    print(f"    furthest station off the shell {worst * 1000:.2f} mm ({worst_at[0]}); depth axes within {math.degrees(math.acos(min(1.0, squarest))):.2f} deg of the normal")


def test_no_three_members_at_a_point():
    crossings = [j.at_m for j in LAPS if all(is_strand(x) for x in j.members)]
    nearest = math.inf
    for ring in RINGS:
        z = ring.path.anchors[0].co[2]
        stations = ring.path.stations(0.05)
        for c in crossings:
            if abs(c[2] - z) < 1.0:
                nearest = min(nearest, min(norm(sub(c, st.point)) for st in stations))
            else:
                nearest = min(nearest, abs(c[2] - z))
    assert nearest >= 0.3, f"a crossing of two strands is {nearest:.3f} m from a floor ring"
    # along each ring the strands that cross it stand apart, cw and ccw in turn
    tightest = math.inf
    for ring in RINGS:
        at = sorted(c.at_m for j in LAPS if ring.id in j.members for c in j.cuts if c.member == ring.id)
        assert len(at) == 2 * N, (ring.id, len(at))
        gaps = [b - a for a, b in zip(at, at[1:])] + [at[0] + ring.path.length - at[-1]]
        tightest = min(tightest, min(gaps))
        assert max(gaps) < 1.6 * ring.path.length / (2 * N), (ring.id, max(gaps))
    assert tightest >= 0.3, f"two strands cross a floor ring {tightest:.3f} m apart"
    laps = REPORT["laps"]
    expected = N * sum(SPEC["rows"]) + 2 * N * len(RINGS)
    assert laps["expected"] == expected
    assert abs(laps["found"] - expected) <= 0.005 * expected, laps
    assert laps["found_strand_strand"] == N * sum(SPEC["rows"]) and laps["found_strand_ring"] == 2 * N * len(RINGS), laps
    print(f"    laps found {laps['found']} of {expected} expected ({laps['found_strand_strand']} strand-strand, {laps['found_strand_ring']} strand-ring); nearest crossing to a ring {nearest:.2f} m; strands cross a ring at least {tightest:.2f} m apart")


def test_feet_and_heads_interleave_and_are_seated():
    base, top = SPEC["base_z_m"], SPEC["top_z_m"]
    apart = []
    for end, z in ((0, base), (-1, top)):
        points = [m.path.anchors[end].co for m in STRANDS]
        assert all(abs(p[2] - z) < 1e-9 for p in points)
        ts = sorted(SHELL.outline.t_of_point(p[0], p[1]) for p in points)
        gaps = [b - a for a, b in zip(ts, ts[1:])] + [ts[0] + 1.0 - ts[-1]]
        even = SHELL.outline.perimeter * SHELL.scale(z) / (2 * N)
        spread = [g * SHELL.outline.perimeter * SHELL.scale(z) for g in gaps]
        assert all(abs(g - even) < 0.01 * even for g in spread), (z, min(spread), max(spread), even)
        apart.append(f"{min(spread):.3f}-{max(spread):.3f} m apart at {z} m")
    seats = [j for j in JOINTS if j.kind == "crown_seat"]
    assert sorted(j.members[0] for j in seats) == sorted(m.id for m in STRANDS) and all(j.members[1] == f"{SID}.ring.top" for j in seats)
    feet = [j for j in JOINTS if j.kind == "seat"]
    assert sorted(j.members[0] for j in feet) == sorted(m.id for m in STRANDS) and all(len(j.cuts) == 2 for j in feet)
    sill = REPORT["seated_ends"]["foot_on_sill"]
    assert -sill["half_width_m"] <= sill["across_m"][0] and sill["across_m"][1] <= sill["half_width_m"], sill
    rim = REPORT["seated_ends"]["head_in_rim"]
    over = max(-rim["half_width_m"] - rim["across_m"][0], rim["across_m"][1] - rim["half_width_m"], 0.0)
    assert over == 0.0, f"a strand's level-cut head stands {over * 1000:.0f} mm past a face of the rim"
    print(f"    feet {apart[0]}, heads {apart[1]}; foot on sill across {sill['across_m']} in a half width of {sill['half_width_m']} m")
    if over > 0.0:
        print(f"    NOTE: a strand's level-cut head spans {rim['across_m']} across the rim, which is {2 * rim['half_width_m']:.2f} m wide: it stands {over * 1000:.0f} mm past each face (not asserted; see the report)")


def test_the_weave_climbs_and_is_tighter_low():
    base, top = SPEC["base_z_m"], SPEC["top_z_m"]
    rows = [z for s in REPORT["stretches"] for z in s["row_z_m"]]
    assert len(rows) == sum(SPEC["rows"]) and all(b > a for a, b in zip(rows, rows[1:])) and base < rows[0] and rows[-1] < top
    for s in REPORT["stretches"]:
        assert all(s["from_z_m"] < z < s["to_z_m"] for z in s["row_z_m"]), s
        for key in ("lean_in_shell_deg", "lean_from_vertical_deg"):
            assert 20.0 <= s[key][0] and s[key][1] <= 70.0, (key, s)
    for m in STRANDS:  # each strand keeps turning one way as it climbs
        sense = -1.0 if m.id.split(".")[2] == "cw" else 1.0
        stations = m.path.stations(0.25)
        ts = [SHELL.outline.t_of_point(st.point[0], st.point[1]) for st in stations]
        steps = [((b - a + 0.5) % 1.0 - 0.5) * sense for a, b in zip(ts, ts[1:])]
        assert min(steps) > 0.0 and all(b.point[2] > a.point[2] for a, b in zip(stations, stations[1:])), m.id
    low, high = REPORT["stretches"][0], REPORT["stretches"][-1]
    assert low["hole_height_m"][1] < high["hole_height_m"][0], (low["hole_height_m"], high["hole_height_m"])
    assert low["lean_in_shell_deg"][1] > high["lean_in_shell_deg"][1]


def test_bends_are_above_each_family_floor():
    floors = {f: v["bend_floor_m"] for f, v in REPORT["families"].items()}
    lines = [f"{f}: through depth {v['tightest_through_depth_m']} m, through width {v['tightest_through_width_m']} m (floor {v['bend_floor_m']} m), twist up to {v['max_twist_deg_per_m']} deg/m" for f, v in REPORT["families"].items()]
    assert not REPORT["too_tight"], "too tight: " + ", ".join(REPORT["too_tight"][:8]) + "; " + "; ".join(lines)
    for f, v in REPORT["families"].items():
        for key in ("tightest_through_depth_m", "tightest_through_width_m"):
            assert v[key] is None or v[key] >= floors[f], (f, key, v)
    for line in lines:
        print("    " + line)


def test_only_jointed_or_lapped_members_meet():
    found = clearances(MEMBERS)
    assert not found["collisions"], found["collisions"][:5]
    lapped = {frozenset(j.members) for j in LAPS}
    stray = [p for p in found["notches"] if frozenset((p["a"], p["b"])) not in lapped]
    assert not stray, stray[:5]
    print(f"    clearances: {len(found['notches'])} overlaps, every one a lap; {found['jointed_pairs']} jointed pairs skipped; {len(found['close'])} pairs within 60 mm")


def test_floors_stand_back_from_the_shell():
    standoff = SPEC["standoff_m"]
    levels = [SPEC["base_z_m"]] + SPEC["floors_z_m"]
    assert [f["z_m"] for f in REPORT["floors"]] == levels
    worst = 0.0
    for floor in REPORT["floors"]:
        z = floor["z_m"]
        dense = 4000
        shell = [SHELL.point(k / dense, z)[:2] for k in range(dense)]
        count = len(floor["outline_m"])
        pts = floor["outline_m"]
        spacing = [math.dist(a, b) for a, b in zip(pts, pts[1:] + pts[:1])]
        assert 0.3 < min(spacing) and max(spacing) <= 0.55, (z, min(spacing), max(spacing))  # about 0.5 m apart
        for k, (x, y) in enumerate(floor["outline_m"]):
            centre = round(k / count * dense)
            near = min(math.hypot(x - shell[i % dense][0], y - shell[i % dense][1]) for i in range(centre - 200, centre + 200))
            worst = max(worst, standoff - near)  # never nearer the shell than the standoff
            # and it is inside: nearer the axis than the shell, in its own direction
            t = SHELL.outline.t_of_point(x, y)
            sx, sy, _ = SHELL.point(t, z)
            assert math.hypot(x, y) < math.hypot(sx, sy)
        ellipse = math.pi * SPEC["axes_m"][0] * SPEC["axes_m"][1] * SHELL.scale(z) ** 2
        assert 0.6 * ellipse < floor["area_m2"] < 1.2 * ellipse, (z, floor["area_m2"], ellipse)
        assert floor["shell_gap_m"] == standoff
        # over the storey above, the shell keeps at least the standoff from the floor's edge (to first order)
        assert floor["storey_min_gap_m"] >= standoff - 0.01, (z, floor["storey_min_gap_m"])
    assert worst < 0.01, f"a floor edge comes {worst * 1000:.0f} mm nearer the shell than its standoff"
    print("    floor areas m2: " + ", ".join(f"{f['z_m']}: {f['area_m2']}" for f in REPORT["floors"]))
    print("    nearest the shell comes to each floor's edge over the storey above it, m: " + ", ".join(f"{f['z_m']}: {f['storey_min_gap_m']} at {f['storey_min_gap_at_z_m']}" for f in REPORT["floors"]))


def test_bad_specs_are_refused():
    def changed(**kw):
        spec = copy.deepcopy(SPEC)
        spec.update(kw)
        return spec

    cases = {
        "a dot in the id": changed(id="C.basket"),
        "top not above base": changed(top_z_m=4.5),
        "floors out of order": changed(floors_z_m=[7.7, 14.1, 10.9, 17.3, 20.5, 23.7]),
        "a floor at the base": changed(floors_z_m=[4.5, 10.9, 14.1, 17.3, 20.5, 23.7]),
        "a floor above the top": changed(floors_z_m=[7.7, 10.9, 14.1, 17.3, 20.5, 27.0]),
        "too few row counts": changed(rows=[4, 4, 3, 3, 3, 2]),
        "a stretch with no rows": changed(rows=[4, 4, 0, 3, 3, 2, 2]),
        "too few strands": changed(strands=5),
        "profile short of the top": changed(profile=SPEC["profile"][:-1]),
        "profile short of the base": changed(profile=SPEC["profile"][1:]),
        "a scale of zero": changed(profile=[[4.5, 0.94], [14.0, 0.0], [26.6, 0.95]]),
        "too pointed": changed(squareness=1.2),
        "too square": changed(squareness=7.0),
        "a weave that stops climbing": changed(floors_z_m=[7.7, 8.0], rows=[1, 20, 1]),
    }
    for name, spec in cases.items():
        message = rejected(spec)
        assert message, f"not refused: {name}"
    assert "stops climbing" in rejected(cases["a weave that stops climbing"])


if __name__ == "__main__":
    print(f"built {SID} in {BUILD_S:.1f} s: {len(MEMBERS)} members, {len(JOINTS)} joints")
    tests = [fn for name, fn in sorted(globals().items()) if name.startswith("test_")]
    for fn in tests:
        fn()
        print(f"ok  {fn.__name__}")
    print(f"{len(tests)} passed in {time.time() - _started:.1f} s")
