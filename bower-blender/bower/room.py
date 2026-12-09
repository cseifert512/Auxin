"""Room for a stem: is there room for each living member at the thickness it is meant to reach?

The one question about a trained tree the building side answers alone, with no plant figure:
it takes the thickness the design asks of each living member (`counts.diameter_mm`, by its
phase) and sees whether a stem that thick fits where the member runs, against

    a timber    every line but the one it lies on (a member along a cable is checked against
                the cable's line too). A stem along a line is tied to its face and grows away
                from it, so its bark stays `gap_m` off that face and its centre moves out. On a
                flush, one-layer lattice a stem on the lattice's face (depth+ or depth-) runs
                clear over every lap, and a stem on a side face (width+ or width-) meets every
                rib that crosses
    a cable     every cable but the one it lies on, at the cable's own thickness
    a stem      every other living member at the thickness asked of it (or its stock's, where
                nothing is asked). Two members bonded to each other are meant to meet at their
                bond, and are not told of it there; nor is a member where it starts from the
                member it grows on from

It also says where two stems that are to be joined would pass through each other on the day
they go in (a bond's gap at the stock's thickness below nothing), since then they cannot both
be put where the design has them.

Where a stem runs into another stem it is not bonded to, the note offers to join them there: a
move that is the exact command to bond them where they come closest, each end a distance along
what that member follows from where the member starts, crossed where they meet at SIDE_BY_SIDE_DEG
or more and side by side where they run closer to parallel. How they are held and the bark are
given as the plainest method (tied, bark left), and the plan is left for the designer to give.

A note about the thickness a member is to reach by its phase carries that phase (`phase`); one
about the day the stems go in carries the phase of year nought, where there is one.

Answers in the form every check speaks (bower/notes.py). It says nothing of whether the stem
will be that thick: that is the plants' to say.

Pure Python (no bpy).
"""
from __future__ import annotations

import json
import math
from dataclasses import replace
from functools import lru_cache

from . import meetings
from . import notes as N
from . import structure
from .structure import Structure, StructureError

CHECK = "room.stems"
ASKS = "Is there room for each stem at the thickness it is meant to reach?"
TOUCH_M = 1e-3  # how far two things may run into each other and still be said to touch
STEP_M = 0.02  # how far apart a stem and the things it might meet are sampled
LAP_MOVE = "Put it on a face of the lattice (depth+ or depth-): on a flush, one-layer lattice a stem there runs clear over every lap."
SIDE_BY_SIDE_DEG = 30.0  # two stems that meet at less than this run side by side; at this or more they cross. Geometry, not a plant figure


def _segment_distance(p, a, b) -> tuple[float, float]:
    """How far a point is from a straight piece, and how far along the piece the nearest point is, as a share of it."""
    v0, v1, v2 = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    length2 = v0 * v0 + v1 * v1 + v2 * v2
    f = 0.0 if length2 < 1e-18 else min(1.0, max(0.0, ((p[0] - a[0]) * v0 + (p[1] - a[1]) * v1 + (p[2] - a[2]) * v2) / length2))
    return math.dist(p, (a[0] + v0 * f, a[1] + v1 * f, a[2] + v2 * f)), f


def _nearest(p, run: list) -> tuple[float, float]:
    """How far a point is from a run of (distance, point) pairs, and the distance along the run where it is nearest."""
    best = (math.inf, 0.0)
    for (s0, a), (s1, b) in zip(run, run[1:]):
        d, f = _segment_distance(p, a, b)
        if d < best[0]:
            best = (d, s0 + (s1 - s0) * f)
    return best


def _sphere(points) -> tuple[tuple, float]:
    centre = tuple(sum(c) / len(points) for c in zip(*points))
    return centre, max(math.dist(centre, p) for p in points)


CHUNK = 8  # how many samples a stretch has in the first, coarse look: a sphere round each stretch, so that only stretches that can come within reach are measured point by point


def _point_stretches(points: list) -> list:
    """A run of points in stretches, each its indices (ascending, none shared), and the sphere round it."""
    out = []
    for i in range(0, len(points), CHUNK):
        idx = range(i, min(i + CHUNK, len(points)))
        out.append((idx, *_sphere([points[k] for k in idx])))
    return out


def _run_stretches(run: list) -> list:
    """A run of (distance, point) pairs in stretches of pieces, each its pieces in order (each piece its place in the run, and its two ends) and the sphere round them."""
    pieces = [(k, a, b) for k, (a, b) in enumerate(zip(run, run[1:]))]
    out = []
    for i in range(0, len(pieces), CHUNK - 1):
        part = pieces[i : i + CHUNK - 1]
        out.append((part, *_sphere([part[0][1][1]] + [b for _, _, (_, b) in part])))
    return out


def _nearest_within(p, stretches: list, within: float, seed=None) -> tuple[float, float, tuple | None]:
    """`_nearest` to a run in stretches, worked out exactly wherever the answer is below `within`; at or above it, an answer at or above `within`.

    Gives how far, the distance along the run, and the piece it is nearest (to give back as
    `seed` for the next point, which is tried first so that more is passed over). Where two
    pieces are as near, the first along the run is kept, as `_nearest` keeps it. A stretch is
    passed over only where nothing in it can be nearer than what is already found or than
    `within`, so where the nearest is below `within` it is the very piece `_nearest` finds."""
    best, at, piece = math.inf, 0.0, None
    if seed is not None:
        k, (s0, a), (s1, b) = seed
        d, f = _segment_distance(p, a, b)
        best, at, piece = d, s0 + (s1 - s0) * f, seed
    for part, centre, radius in stretches:
        bound = math.dist(p, centre) - radius
        if bound >= within or bound > best:
            continue
        for one in part:  # _segment_distance, written out: it is the inmost step
            k, (s0, a), (s1, b) = one
            v0, v1, v2 = b[0] - a[0], b[1] - a[1], b[2] - a[2]
            length2 = v0 * v0 + v1 * v1 + v2 * v2
            f = 0.0 if length2 < 1e-18 else min(1.0, max(0.0, ((p[0] - a[0]) * v0 + (p[1] - a[1]) * v1 + (p[2] - a[2]) * v2) / length2))
            d = math.dist(p, (a[0] + v0 * f, a[1] + v1 * f, a[2] + v2 * f))
            if d < best or (d == best and piece is not None and k < piece[0]):
                best, at, piece = d, s0 + (s1 - s0) * f, one
    return best, at, piece


def _box(points) -> tuple:
    """The least box, square to the axes, round some points: its lowest and highest corners."""
    xs, ys, zs = zip(*points)
    return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


def _boxes_apart(one: tuple, other: tuple) -> float:
    """How far apart two boxes square to the axes are at least: nothing where they overlap."""
    gaps = [max(0.0, other[0][k] - one[1][k], one[0][k] - other[1][k]) for k in range(3)]
    return math.sqrt(sum(g * g for g in gaps))


def _near_points(point_stretches: list, stretches: list, within: float) -> list:
    """The indices, ascending, of the points in any stretch whose sphere comes within `within` of any of `stretches`."""
    out = []
    for idx, pc, pr in point_stretches:
        if any(math.dist(pc, centre) - radius - pr < within for _, centre, radius in stretches):
            out.extend(idx)
    return out


def _line_stretches(line, step: float) -> tuple[list, list, float]:
    """A timber sampled once for the whole check: its stations in stretches (each station as its point, tangent, width and depth axes), the sphere round each, and how far its section reaches past them.

    Kept for each path, section and step: at the table a move changes one or two lines, and a
    line that has not changed is not sampled again (its path is the very one kept by structure.path_of)."""
    return _sampled(line.path, line.width, line.depth, step)


@lru_cache(maxsize=1024)
def _sampled(path, width: float, depth: float, step: float) -> tuple[list, list, float]:
    stations = [(st.point, st.tangent, st.width_axis, st.depth_axis) for st in path.stations(step)]
    chunks = [stations[i : i + CHUNK] for i in range(0, len(stations), CHUNK - 1)]
    spheres = [_sphere([st[0] for st in chunk]) for chunk in chunks]
    return chunks, spheres, math.hypot(width, depth) / 2.0 + step


def _off(u0: float, u1: float, u2: float, wax, dax, half_w: float, half_d: float) -> float:
    """structure.off_section, written out for a point already taken from the station (u) and the station's width and depth axes: how far it is outside the section, below nothing where it is inside.
    The same arithmetic is written out again in _into_line's inmost loop; tests/test_room.py holds the three together."""
    a = abs(u0 * wax[0] + u1 * wax[1] + u2 * wax[2]) - half_w
    b = abs(u0 * dax[0] + u1 * dax[1] + u2 * dax[2]) - half_d
    return (a if a > b else b) if a <= 0 and b <= 0 else math.hypot(a if a > 0.0 else 0.0, b if b > 0.0 else 0.0)


def _outside(p, st, half_w: float, half_d: float, half_step: float, least: float = math.inf) -> float:
    """How far a point is outside a timber's piece at one station (point, tangent, width axis, depth axis), the piece reaching half a step either way; or `least` where it cannot be nearer than that."""
    q, tan, wax, dax = st
    u0, u1, u2 = p[0] - q[0], p[1] - q[1], p[2] - q[2]
    past = abs(u0 * tan[0] + u1 * tan[1] + u2 * tan[2]) - half_step
    if past >= least and past > 0:  # beyond this station's piece by more than the least so far: it cannot be nearer
        return least
    off = _off(u0, u1, u2, wax, dax, half_w, half_d)
    return off if past <= 0 else math.hypot(off if off > 0.0 else 0.0, past)


def _into_line(points: list, line, step: float, within: float = math.inf, sampled=None, stretches=None) -> tuple[float, float]:
    """How far the points come into a timber at most, and the index of the point where it is deepest.

    Worked out exactly for every point that comes into it further than `-within` (below nothing
    where none comes in); points that stay further out than that are passed over, and where none
    comes in that far the answer is (-inf, None). `sampled` is `_line_stretches` of the line and
    `stretches` `_point_stretches` of the points, where they are already worked out.

    How far a point is outside the section at a station is structure.off_section, written out
    here because it is asked hundreds of thousands of times."""
    chunks, spheres, reach = sampled or _line_stretches(line, step)
    stretches = stretches or _point_stretches(points)
    half_w, half_d, half_step = line.width / 2.0, line.depth / 2.0, step / 2.0

    def out_of(p, st, least):
        return _outside(p, st, half_w, half_d, half_step, least)

    deepest, where = -math.inf, None
    seed = None  # the station nearest the point before: tried first, so that the rest are passed over sooner. The least is the least whatever the order
    for idx, pc, pr in stretches:
        near = [n for n, (centre, radius) in enumerate(spheres) if math.dist(pc, centre) - radius - reach - pr < min(within, -deepest)]
        if not near:
            continue
        for i in idx:
            p = points[i]
            enough = min(within, -deepest)  # a point answers only where it comes in further than this, and further than the deepest so far
            least = out_of(p, chunks[seed[0]][seed[1]], math.inf) if seed else math.inf
            for bound, n in sorted((math.dist(p, spheres[n][0]) - spheres[n][1] - reach, n) for n in near):
                if bound >= enough or bound >= least:
                    break
                p0, p1, p2 = p
                for j, (q, tan, wax, dax) in enumerate(chunks[n]):  # _outside, written out: it is the inmost step (tests/test_room.py holds the two together)
                    u0, u1, u2 = p0 - q[0], p1 - q[1], p2 - q[2]
                    past = abs(u0 * tan[0] + u1 * tan[1] + u2 * tan[2]) - half_step
                    if past >= least and past > 0:
                        continue
                    a = abs(u0 * wax[0] + u1 * wax[1] + u2 * wax[2]) - half_w
                    b = abs(u0 * dax[0] + u1 * dax[1] + u2 * dax[2]) - half_d
                    off = (a if a > b else b) if a <= 0 and b <= 0 else math.hypot(a if a > 0.0 else 0.0, b if b > 0.0 else 0.0)
                    here = off if past <= 0 else math.hypot(off if off > 0.0 else 0.0, past)
                    if here < least:
                        least, seed = here, (n, j)
            if least < enough and -least > deepest:
                deepest, where = -least, i
    return deepest, where


_RUNS: dict = {}  # where each stem runs, kept for each stem along a line by all it rests on (its line's path and section, its stretch, face and gap, its thickness)


def _stem_run(s: Structure, member: dict, size: float, lines: dict) -> list:
    """Where a stem runs at a thickness, every STEP_M: (distance along it, centre). Kept while what it rests on is unchanged, as a line's samples are."""
    line = lines.get(member.get("along"))
    key = None
    if line is not None:
        key = (line.path, line.width, line.depth, member.get("from_m"), member.get("to_m"), member.get("side"), member.get("gap_m"), size, STEP_M)
        try:
            hit = _RUNS.get(key)
        except TypeError:  # something in it that cannot be looked up: worked out each time
            key, hit = None, None
        if hit is not None:
            return hit
    run = [(a, p) for a, p, _ in structure.stem_points(s, member, size, STEP_M)]
    if key is not None:
        if len(_RUNS) > 4096:
            _RUNS.clear()
        _RUNS[key] = run
    return run


def _diameter(member: dict) -> float | None:
    counts = member.get("counts")
    d = counts.get("diameter_mm") if isinstance(counts, dict) else None
    return d if isinstance(d, (int, float)) and not isinstance(d, bool) and d > 0 else None


def _angle_deg(s: Structure, a: dict, at_a: float, b: dict, at_b: float) -> float:
    """The angle two members meet at, 0 to 90 degrees, where each is so far along."""
    ta, tb = structure._stem(s, a)[0](at_a, 0.0)[1], structure._stem(s, b)[0](at_b, 0.0)[1]
    return math.degrees(math.acos(min(1.0, abs(sum(x * y for x, y in zip(ta, tb))))))


TEST_WHAT = "pulled apart by hand"  # the test an offered plan names, a default for the designer to change


def _plan(s: Structure, a: dict, b: dict) -> tuple[str | None, str | None]:
    """A plan for a bond between two stems that the table takes, drawn from the structure's phases: held by the first phase,
    tested by the later of the two stems' `counts.by` (or the last phase where neither has one). (None, None) where there are no phases."""
    years = structure.phase_years(s)
    known = sorted((year, n, p) for n, (p, year) in enumerate(years.items()) if isinstance(year, int))
    if not known:
        return None, None
    first, last = known[0][2], known[-1][2]
    bys = [m.get("counts", {}).get("by") if isinstance(m.get("counts"), dict) else None for m in (a, b)]
    bys = [p for p in bys if p in years and isinstance(years[p], int)]
    tested = max(bys, key=lambda p: years[p]) if bys else last
    return first, tested


def stem_point(s: Structure, member: dict, at_m: float, diameter_mm: float) -> list:
    """The centre of a stem at a distance along it and a thickness, by the same evaluation its solid is drawn from (structure._stem)."""
    return [round(c, 4) + 0.0 for c in structure._stem(s, member)[0](at_m, diameter_mm)[0]]


def offered_bond(s: Structure, folder, a: dict, at_a: float, b: dict, at_b: float, bond_id: str | None = None) -> dict:
    """A move that would bond two members where they meet: the exact command, with crossed or side_by_side chosen from the angle they meet at, and a plan drawn from the structure's phases."""
    if bond_id is None:
        taken = set(structure.things(s))
        bond_id = next(f"BD.{n}" for n in range(1, 10_000) if f"BD.{n}" not in taken)
    angle = _angle_deg(s, a, at_a, b, at_b)
    how = "crossed" if angle >= SIDE_BY_SIDE_DEG else "side_by_side"
    first, tested = _plan(s, a, b)
    planned = (first, tested) if first else ("y0", "y0")
    plan = f"--plan=held@{planned[0]},tested@{planned[1]} --test=\"{TEST_WHAT}\""
    command = f"python -m bower.table bond {folder} {bond_id} {a['id']}@{at_a:.4f} {b['id']}@{at_b:.4f} --how={how} --held=tied --bark=left {plan}"
    why = f"they meet at {angle:.0f} degrees, so crossed (side_by_side is for stems that run within {SIDE_BY_SIDE_DEG:g} degrees of each other)" if how == "crossed" else f"they run within {angle:.0f} degrees of each other, so side_by_side (crossed is for stems that meet at {SIDE_BY_SIDE_DEG:g} degrees or more)"
    if first:
        planning = (f"The plan is a default for the designer to change: held by {first}, the first phase, and tested ({TEST_WHAT}) by {tested}, "
                    + ("the later of the phases the two are to reach their thickness by." if any(isinstance(m.get("counts"), dict) and m["counts"].get("by") == tested for m in (a, b)) else "the last phase, since neither says by when it is to reach its thickness."))
    else:
        planning = "The structure has no phases, and a bond needs a year to be planned in: put in the year of planting first (the phase move offered before this one); the plan is then held and tested by it, a default for the designer to change."
    words = (f"Join {a['id']} and {b['id']} where they meet, {at_a:.3f} m along {a['id']} and {at_b:.3f} m along {b['id']}: {why}. Tied with the bark left is the plainest method, and is the designer's to change. "
             f"{planning} {command}")
    return {"do": "bond", "bond": bond_id, "joins": [{"living": a["id"], "at_m": round(at_a, 4)}, {"living": b["id"], "at_m": round(at_b, 4)}], "how": how, "held_by": "tied", "bark": "left",
            "plan": [{"state": "held", "by": planned[0]}, {"state": "tested", "by": planned[1], "test": {"what": TEST_WHAT}}], "angle_deg": round(angle, 1), "command": command, "words": words}


CROSSING_SLACK = 2.0  # two stems in each other over no more than this many times what a crossing at their angle covers are said to cross; over more they run together. A choice of this tool


def _together_m(runs: dict, sizes: dict, a: str, b: str) -> float:
    """How far along stem a it is in stem b, at the thicknesses they are checked at."""
    within = (sizes[a] + sizes[b]) / 2000.0 - TOUCH_M
    run, stretches = runs[a], _run_stretches(runs[b])
    inside, seed = [], None
    for at, p in run:
        dist, _, seed = _nearest_within(p, stretches, within, seed)
        if dist < within:
            inside.append(at)
    if not inside:
        return 0.0
    step = run[1][0] - run[0][0] if len(run) > 1 else STEP_M
    return len(inside) * step


def _crossing_m(sizes: dict, a: str, b: str, angle: float) -> float:
    """About how far along one of two stems a plain crossing at an angle has them in each other."""
    return (sizes[a] + sizes[b]) / 1000.0 / max(math.sin(math.radians(angle)), 0.1)


TRY_MEMO = True  # an offer once tried is not tried again while nothing it rests on has changed. Off only to test that it changes no answer
_TRIED = {}  # what a trial structure rests on -> what room says no of in it
TRIED_MOST = 4096


def _trial_key(s: Structure, ids) -> tuple | None:
    """All a trial of some stems alone rests on: each line's own path and section, its stay, and the stems, bonds, cables, plants, phases and spacing as written; None where some of it cannot be written."""
    try:
        said = json.dumps([s.living_members, s.bonds, s.cables, s.plants, s.phases, {m.id: s.line_phases.get(m.id) for m in s.lines}, s.sample_spacing_m, sorted(ids)], sort_keys=True, default=str)
    except (TypeError, ValueError):
        return None
    return (said, tuple((m.id, m.path, m.width, m.depth) for m in s.lines))


WORK = {"tried": 0, "served": 0}  # trials worked out afresh, and served from what this process kept. Read by the tests, which count work, never time


def _no_keys(s: Structure, ids) -> set:
    """What room says no of, for some stems alone with the timber: (stem, what it runs into) for each clash, and ("bond", ...) for a bond whose stems would pass into each other the day they go in.
    Remembered in this process by all it rests on (`_trial_key`), so that a move elsewhere does not try again the offers of pairs it did not touch."""
    key = _trial_key(s, ids) if TRY_MEMO else None
    if key is not None:
        try:
            hit = _TRIED.get(key)
        except TypeError:
            key, hit = None, None
        if hit is not None:
            WORK["served"] += 1
            return set(hit)
    WORK["tried"] += 1
    worked = _clashes(s)
    out = {(mid, what) for mid in ids for what, *_ in (worked["found"].get(mid) or [])}
    out |= {("bond",) + tuple(n["about"]) for n in worked["notes"] if n["says"] == "no"}
    if key is not None:
        if len(_TRIED) > TRIED_MOST:
            _TRIED.clear()
        _TRIED[key] = frozenset(out)
    return out


@lru_cache(maxsize=4096)
def _line_box(path, width: float, depth: float) -> tuple:
    return _box([st[0] for chunk in _sampled(path, width, depth, STEP_M)[0] for st in chunk])


def _kept_keys(worked: dict, members: dict, a: str, b: str) -> set:
    """What `_no_keys` says of two stems alone, read off the whole check already worked out: the same, since nothing but the other stems is taken away."""
    out = {(mid, what) for mid in (a, b) for what, _, _, kind, _ in (worked["found"].get(mid) or []) if kind != "stem" or what in (a, b)}
    return out | {("bond",) + tuple(n["about"]) for n in worked["notes"] if n["says"] == "no" and {x for x in n["about"][1:] if x in members} <= {a, b}}


NEAR_LINE_M = 1.0  # a timber further than this from both of two stems is left out when a change to them is tried: further than a stem moves going to another face of its line, with its thickness. A choice of this tool


def _alone(s: Structure, ids, members: dict, bond: dict | None = None, runs: dict | None = None) -> Structure:
    """The structure with only some stems, as given, the bonds between them (and one more), and a year to plan a bond in where it has none."""
    keep = set(ids)
    bonds = [b for b in s.bonds if isinstance(b, dict) and all(j.get("living") in keep for j in b.get("joins", []) if isinstance(j, dict) and "living" in j)]
    phases = s.phases if any(isinstance(p, dict) and isinstance(p.get("year"), int) for p in s.phases) else [{"id": "y0", "name": "Planted", "year": 0}]
    lines = s.lines
    if runs is not None and all(i in runs for i in ids):  # only the timber within reach of the two: no other can touch either, on any face
        box = _box([p for i in ids for _, p in runs[i]])
        along = {members[i].get("along") for i in ids}
        lines = [m for m in s.lines if m.id in along or _boxes_apart(box, _line_box(m.path, m.width, m.depth)) < NEAR_LINE_M]
    return replace(s, lines=lines, living_members=[members[i] for i in ids], bonds=bonds + ([bond] if bond else []), phases=phases)


def _clears(s: Structure, members: dict, a: str, b: str, changed: dict | None = None, bond: dict | None = None, was: set | None = None, runs: dict | None = None) -> bool:
    """Whether a change, tried with this check, clears the two stems of each other and says no new no of either: one stem changed (`changed`), or a bond put in. `was` is what it says of the two as they are, where already worked out."""
    was = _no_keys(_alone(s, (a, b), members), (a, b)) if was is None else was
    now = _no_keys(_alone(s, (a, b), {**members, **(changed or {})}, bond, runs), (a, b))
    return not ({(a, b), (b, a)} & now) and now <= was


def _whole_keys(worked: dict) -> set:
    """What room says no of in the whole structure, read off the check already worked out, in `_no_keys`'s form."""
    return ({(mid, what) for mid, clashes in worked["found"].items() for what, *_ in (clashes or [])}
            | {("bond",) + tuple(n["about"]) for n in worked["notes"] if n["says"] == "no"})


def _clears_whole(s: Structure, members: dict, mid: str, side: str, whole_was: set, copies: dict) -> bool:
    """Whether retraining a stem on another face, as the table does it (its copies with it), says no new no anywhere in the structure: every stem it can now meet, not only the one it was offered for."""
    moved = {mid, *(c for c in copies.get(mid, []) if c in members)}
    changed = [{**m, "side": side} if m.get("id") in moved else m for m in s.living_members]
    now = _no_keys(replace(s, living_members=changed), list(members))
    return now <= whole_was


def _other_faces(s: Structure, folder, members: dict, a: str, b: str, was: set | None = None, runs: dict | None = None, worked: dict | None = None) -> list:
    """For each of two stems that lies on a face of a line, each other face that this check finds clears it of the other and says no new no, tried first on the two alone and then on the whole structure with its copies moved too: a retrain move for each."""
    lines = {x.id for x in s.lines}
    whole_was = _whole_keys(worked) if worked is not None else None
    copies = _copies_of(s) if worked is not None else {}
    out = []
    for mid in (a, b):
        member = members[mid]
        if member.get("along") not in lines or member.get("side") not in structure.SIDES:
            continue
        for side in structure.SIDES:
            if side == member["side"]:
                continue
            if _clears(s, members, a, b, changed={mid: {**member, "side": side}}, was=was, runs=runs) and (whole_was is None or _clears_whole(s, members, mid, side, whole_was - {(a, b), (b, a)}, copies)):
                command = f"python -m bower.table retrain {folder} {mid} --side={side}"
                out.append({"do": "retrain", "living": mid, "side": side, "command": command,
                            "words": f"Train {mid} on the {side} face of {member['along']} instead of {member['side']}: tried, it then clears {b if mid == a else a} and runs into nothing new. {command}"})
                break  # one face for each stem is enough to offer
    return out


def _copies_of(s: Structure) -> dict:
    """Which thing is whose copy, as the table keeps it, or read off the structure where it keeps none."""
    kept = s.made.get("table", {}).get("copies") if isinstance(s.made, dict) else None
    if kept is not None:
        return {thing: [other for other, _ in likes] for thing, likes in kept.items()}
    return {thing: [other for other, _ in likes] for thing, likes in structure.copies(s).items()} if s.modules else {}


def _clashes(s: Structure, folder=None) -> dict:
    """What every living member runs into, worked out once: the members, their runs and thicknesses, where two are meant to meet, notes about bonds,
    and for each member None (where its run does not hold together) or its clashes, each (what, where along it, how far into it in mm, kind, where along the other stem)."""
    planted = next((p for p, year in structure.phase_years(s).items() if year == 0), None)
    notes = []
    lines = {m.id: structure.as_filed(m) for m in s.lines}
    members = {m["id"]: m for m in s.living_members if isinstance(m, dict) and isinstance(m.get("id"), str)}
    cables = {c["id"]: c for c in s.cables if isinstance(c, dict) and isinstance(c.get("id"), str)}

    runs, sizes = {}, {}
    for mid, member in members.items():
        size = _diameter(member) or structure.stock_diameter_mm(s, member) or 0.0
        try:
            runs[mid] = _stem_run(s, member, size, lines)
            sizes[mid] = size
        except StructureError:
            continue
    cable_runs = {}
    for cid, cable in cables.items():
        try:
            points = structure.cable_points(s, cable, STEP_M)
        except StructureError:
            continue
        along, run = 0.0, []
        for k, p in enumerate(points):
            along += math.dist(points[k - 1], p) if k else 0.0
            run.append((along, p))
        cable_runs[cid] = run

    # where two members are meant to meet: at a bond, and where one starts from the member it grows on from
    meets = {}
    for bond in s.bonds:
        if not isinstance(bond, dict):
            continue
        try:
            record = structure.bond_record(s, bond)
            ends = structure.bond_ends(s, bond)
        except StructureError:
            continue
        stems = [(end["member"]["id"], j["at_m"]) for end, j in zip(ends, bond["joins"]) if "member" in end]
        if len(stems) == 2 and record["angle_deg"] is not None:
            (a, at_a), (b, at_b) = stems
            reach = (sizes.get(a, 0.0) + sizes.get(b, 0.0)) / 2000.0 / max(math.sin(math.radians(record["angle_deg"])), 0.1) + STEP_M
            meets.setdefault(frozenset((a, b)), []).append((bond["id"], {a: at_a, b: at_b}, reach))
        if record["gap_mm"] is not None and record["gap_mm"] < -TOUCH_M * 1000.0:
            about = [bond["id"]] + [end["member"]["id"] if "member" in end else end["line"].id for end in ends]
            notes.append(N.note(CHECK, about, "no", f"The two it joins would pass {-record['gap_mm']:.0f} mm into each other on the day they go in, at the thickness of their stock, so they cannot both be put where the design has them.", {"gap_mm": record["gap_mm"]}, moves=[{"words": "Stand one of them further off its face (gap_m), by the gap, so that it lies over the other where they cross."}], phase=planted))

    def excused(mid: str, other: str, at: float, other_at: float) -> bool:
        for _, where, reach in meets.get(frozenset((mid, other)), ()):
            if abs(at - where[mid]) <= reach or abs(other_at - where[other]) <= reach:
                return True
        for child, parent in ((mid, other), (other, mid)):
            if members[child].get("after") == parent and (at if child == mid else other_at) <= (sizes[mid] + sizes[other]) / 2000.0 + STEP_M:
                return True
        return False

    sampled = {lid: _line_stretches(line, STEP_M) for lid, line in lines.items()}  # each timber sampled once for the whole check, and kept while it is unchanged
    cable_stretches = {cid: _run_stretches(run) for cid, run in cable_runs.items()}
    stem_stretches = {mid: _run_stretches(run) for mid, run in runs.items()}
    line_boxes = {lid: _box([st[0] for chunk in chunks for st in chunk]) for lid, (chunks, _, _) in sampled.items()}
    stem_boxes = {mid: _box([p for _, p in run]) for mid, run in runs.items()}
    slack = 1e-9  # what is passed over is passed over with this to spare, so rounding never drops a point that answers

    found = {}
    for mid, member in members.items():
        d = _diameter(member)
        if mid not in runs:
            found[mid] = None
            continue
        if d is None:
            found[mid] = []
            continue
        run, r = runs[mid], d / 2000.0
        points = [p for _, p in run]
        point_stretches = _point_stretches(points)
        clashes = []
        box = _box(points)
        by = (member.get("counts") or {}).get("by")
        for lid, line in lines.items():
            if lid == member.get("along") or not _there(s, lid, by):  # only the timber there in the year it is to reach its thickness
                continue
            if _boxes_apart(box, line_boxes[lid]) >= r - TOUCH_M + slack + sampled[lid][2]:  # the whole stem is clear of the whole timber
                continue
            deepest, i = _into_line(points, line, STEP_M, r - TOUCH_M + slack, sampled[lid], point_stretches)
            if deepest + r > TOUCH_M:
                clashes.append((lid, run[i][0], (deepest + r) * 1000.0, "line", None))
        for cid, crun in cable_runs.items():
            if cid == member.get("along"):
                continue
            within = cables[cid]["diameter_mm"] / 2000.0 + r - TOUCH_M + slack
            near = _near_points(point_stretches, cable_stretches[cid], within)
            into = max(((cables[cid]["diameter_mm"] / 2000.0 + r - dist, run[k][0]) for k in near for dist in (_nearest_within(points[k], cable_stretches[cid], within)[0],) if dist < within), default=(-math.inf, 0.0))
            if into[0] > TOUCH_M:
                clashes.append((cid, into[1], into[0] * 1000.0, "cable", None))
        for other, orun in runs.items():
            if other == mid:
                continue
            worst = (-math.inf, 0.0, 0.0)
            within = r + sizes[other] / 2000.0 - TOUCH_M + slack
            if _boxes_apart(box, stem_boxes[other]) >= within:  # the two stems are clear of each other all along
                continue
            for idx, pc, pr in point_stretches:
                # a point answers only where it comes further in than touching, and than the worst so far
                enough = min(within, r + sizes[other] / 2000.0 - worst[0])
                others = [stretch for stretch in stem_stretches[other] if math.dist(pc, stretch[1]) - stretch[2] - pr < enough]  # in order, as _nearest walks them
                if not others:
                    continue
                seed = None
                for k in idx:
                    a, p = run[k]
                    dist, other_at, seed = _nearest_within(p, others, min(within, r + sizes[other] / 2000.0 - worst[0]), seed)
                    into = r + sizes[other] / 2000.0 - dist
                    if into > TOUCH_M and not excused(mid, other, a, other_at) and into > worst[0]:
                        worst = (into, a, other_at)
            if worst[0] > TOUCH_M:
                clashes.append((other, worst[1], worst[0] * 1000.0, "stem", worst[2]))
        found[mid] = clashes
    return {"members": members, "meets": meets, "notes": notes, "found": found, "runs": runs, "sizes": sizes}


def _there(s: Structure, line_id: str, phase_id) -> bool:
    """Whether a line is there in a phase; there always where the phase is not one of the structure's, or the line says nothing of when."""
    if not s.line_phases or phase_id not in structure.phase_years(s):
        return True
    try:
        return structure.present(s, line_id, phase_id)
    except (KeyError, TypeError, AttributeError):  # its phases name no phase of the structure: the structure's fault to tell
        return True


def _and(words: list) -> str:
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


def check(s: Structure, folder=None, tried: bool = True) -> tuple[list, list, dict]:
    """Every living member's room at the thickness asked of it: the check run, its notes, and no paint (a stem is not a line).

    A note is about the stem; what it runs into is named in its text and kept in its figures. Two
    stems that run into each other are told once, in one note about the pair, which offers to bond
    them where they meet (once, and not again for the pair's copies in other modules, which the
    bond command makes itself). `folder` is the working folder as it is to be named in a move's
    command (the structure's name where none is given).

    Every offer for two stems is tried with this check before it is given (a bond only where it
    clears them, another face only where it clears them and runs into nothing new). A trial is
    remembered in this process by all it rests on, so a move tries again only the pairs it
    touched. With `tried` False none is tried and none offered: the note says a look offers them.
    """
    folder = s.name if folder is None else folder
    worked = _clashes(s, folder)
    members, meets, found = worked["members"], worked["meets"], worked["found"]
    notes = list(worked["notes"])
    counts = {word: 0 for word in N.SAYS}
    years = structure.phase_years(s)
    order = {mid: n for n, mid in enumerate(members)}

    def by_of(m: dict):
        return m.get("counts", {}).get("by") if isinstance(m.get("counts"), dict) else None

    pairs = {}  # frozenset of two stems -> {stem: (where along it, mm into the other, where along the other)}
    for mid, member in members.items():
        d, by, clashes = _diameter(member), by_of(member), found[mid]
        if clashes is None:
            counts["unknown"] += 1
            notes.append(N.note(CHECK, mid, "unknown", "Where it runs does not hold together, so nothing can be said of its room."))
            continue
        if d is None:
            counts["unknown"] += 1
            notes.append(N.note(CHECK, mid, "unknown", "Nothing says how thick it is meant to be (counts), so nothing can be said of its room.", moves=[{"words": "Give it the thickness it must reach and the phase by which (counts)."}]))
            continue
        bonded = sorted({bond_id for key, found_ in meets.items() if mid in key for bond_id, _, _ in found_})
        if not clashes:
            counts["fine"] += 1
            where = f", and meets another stem only at {', '.join(bonded)}, where they are meant to join" if bonded else ""
            notes.append(N.note(CHECK, mid, "fine", f"There is room for it at {d:g} mm, the thickness it is to reach by {by}, all along its run{where}.", {"phase": by, "diameter_mm": d}, phase=by))
            continue
        counts["no"] += 1
        for what, at, into, kind, other_at in clashes:
            if kind == "stem":
                pairs.setdefault(frozenset((mid, what)), {})[mid] = (at, into, other_at)
        hard = [c for c in clashes if c[3] != "stem"]
        if not hard:
            continue
        said = _and([f"{what} ({into:.0f} mm into it, {at:.2f} m along {mid})" if n == 0 else f"{what} ({into:.0f} mm, {at:.2f} m along)" for n, (what, at, into, _, _) in enumerate(hard)])
        also = " It also runs into another stem, told in the note on the two." if len(hard) < len(clashes) else ""
        moves = []
        if any(kind == "line" for _, _, _, kind, _ in hard) and str(member.get("side", "")).startswith("width"):
            moves.append({"do": "retrain", "living": mid, "side": "depth+", "words": LAP_MOVE})
        moves.append({"words": "Move it to another face, stand it further off (gap_m), or move what it meets."})
        figures = {"phase": by, "diameter_mm": d, "meets": [{"with": what, "at_m": round(at, 3), "into_mm": round(into, 1)} for what, at, into, _, _ in hard]}
        note = N.note(CHECK, mid, "no", f"{mid} would run into {said}, at {d:g} mm, the thickness it is to reach by {by}: there is no room for it.{also}", figures, moves=moves, phase=by)
        note["at"] = stem_point(s, member, hard[0][1], d)  # its first clash
        notes.append(note)

    # two stems that run into each other: one note for the pair, and none for a pair that is the copy of one told, where the bond makes its copies itself
    copies = _copies_of(s) if pairs else {}
    homes = structure.home(s) if pairs else {}

    def module_of(mid):
        module = homes.get(members[mid].get("along"))
        return module.get("id") if isinstance(module, dict) else None

    told, pair_notes, first_at = set(), [], {}
    for key in sorted(pairs, key=lambda k: sorted(order[m] for m in k)):
        if key in told:
            continue
        first, second = sorted(key, key=order.get)
        same_module = module_of(first) is not None and module_of(first) == module_of(second)
        copied = []
        if same_module:
            for c1 in copies.get(first, []):
                for c2 in copies.get(second, []):
                    if c1 in members and c2 in members and module_of(c1) is not None and module_of(c1) == module_of(c2) and module_of(c1) != module_of(first):
                        copied.append((c1, c2))
        told.add(key)
        told.update(frozenset(c) for c in copied)
        found_pair = pairs[key]
        worst_stem = max(found_pair, key=lambda m: (found_pair[m][1], -order[m]))
        other = second if worst_stem == first else first
        at, into, other_at = found_pair[worst_stem]
        ma, mb = members[first], members[second]
        da, db = _diameter(ma), _diameter(mb)
        bys = [b for b in (by_of(ma), by_of(mb)) if b in years and isinstance(years[b], int)]
        later = max(bys, key=lambda b: years[b]) if bys else (by_of(ma) or by_of(mb))
        thick = f"{da:g} mm" if da == db else f"{da:g} and {db:g} mm"
        places = {m: found_pair[m][0] if m in found_pair else found_pair[next(iter(found_pair))][2] for m in (first, second)}
        twin = f" The same holds between their copies {_and([f'{c1} and {c2}' for c1, c2 in copied])}." if copied else ""
        text = (f"{first} and {second} would run {into:.0f} mm into each other, {places[first]:.2f} m along {first} and {places[second]:.2f} m along {second}, "
                f"at {thick}, the thickness{'' if da == db else 'es'} they are to reach by {later}: there is no room for both.{twin}")
        figures = {"phase": later, "diameter_mm": [da, db], "meets": [{"stem": m, "with": second if m == first else first, "at_m": round(found_pair[m][0], 3), "into_mm": round(found_pair[m][1], 1)} for m in (first, second) if m in found_pair]}
        if copied:
            figures["copies"] = [list(c) for c in copied]
        first_at[(first, second)] = places[first]
        moves = [{"words": "Move one of them to another face, stand it further off (gap_m), or bond the two where they meet."}]
        bonded_here = key in meets
        pair_notes.append((first, second, text, figures, moves, later, None if bonded_here else (worst_stem, at, other, other_at), copied, same_module))
    taken = set(structure.things(s))
    no_phases = not any(isinstance(y, int) for y in years.values())
    for first, second, text, figures, moves, later, offer, copied, same_module in sorted(pair_notes, key=lambda n: (n[0], n[1])):
        if offer is not None and not tried:  # offers are tried only when asked for: none is offered untried
            moves.append({"words": "A look (python -m bower.table look) tries a bond and each other face against this check, and offers those that clear the two."})
            note = N.note(CHECK, [first, second], "no", text, figures, moves=moves, phase=later)
            note["at"] = stem_point(s, members[first], first_at[(first, second)], figures["diameter_mm"][0])
            notes.append(note)
            continue
        if offer is not None:
            a, at_a, b, at_b = offer
            angle = _angle_deg(s, members[a], at_a, members[b], at_b)
            run_m = _together_m(worked["runs"], worked["sizes"], a, b)
            crossing = run_m <= CROSSING_SLACK * _crossing_m(worked["sizes"], a, b, angle) + 2 * STEP_M
            figures["together_m"] = round(run_m, 2)
            bond_id = next(f"BD.{n}" for n in range(1, 100_000) if f"BD.{n}" not in taken)
            move = offered_bond(s, folder, members[a], at_a, members[b], at_b, bond_id)
            trial = {"id": bond_id, **{k: move[k] for k in ("joins", "how", "plan")}, "held_by": move["held_by"], "bark": move["bark"]}
            was = _kept_keys(worked, members, a, b)
            if not crossing or not _clears(s, members, a, b, bond=trial, was=was, runs=worked["runs"]):  # a bond is for a crossing, and only where, tried, it clears them
                moves[0] = {"words": "Move one of them to another face, stand it further off (gap_m), or move what it follows: a bond, tried here, does not clear them."}
                faces = _other_faces(s, folder, members, a, b, was, worked["runs"], worked)
                if faces:
                    moves.extend(faces)
                else:
                    how = "cross" if angle >= SIDE_BY_SIDE_DEG else f"run together over {run_m:.2f} m"
                    moves.append({"words": f"{a} and {b} {how}, and neither a bond where they meet nor another face for either clears them, tried with this check. "
                                           + ("If they are meant to grow as one bundle along it, nothing in the structure can say so yet: a bond states one place, not a run, and the table has no way to state a bundle over a length." if angle < SIDE_BY_SIDE_DEG
                                              else "Move one of them, or stand it further off its face (gap_m).")})
                note = N.note(CHECK, [first, second], "no", text, figures, moves=moves, phase=later)
                note["at"] = stem_point(s, members[first], first_at[(first, second)], figures["diameter_mm"][0])
                notes.append(note)
                continue
            taken.add(bond_id)
            move["at"] = stem_point(s, members[a], at_a, _diameter(members[a]))
            if copied:
                move["words"] += f" The bond command makes its copies itself, between {_and([f'{c1} and {c2}' for c1, c2 in copied])}, since the two are in one module and have copies in the others."
            elif not same_module:
                move["words"] += " The two are in different modules (or in none), so the bond has no copies."
            if no_phases:
                moves.append({"do": "phase", "phase": "y0", "year": 0, "name": "Planted", "command": f"python -m bower.table phase {folder} y0 0 Planted",
                              "words": f"The bond needs a year to be planned in, and this structure has no phases: put in the year it is planted (y0, Planted), a default to change. python -m bower.table phase {folder} y0 0 Planted"})
            moves.append(move)
        note = N.note(CHECK, [first, second], "no", text, figures, moves=moves, phase=later)
        note["at"] = stem_point(s, members[first], first_at[(first, second)], figures["diameter_mm"][0])
        notes.append(note)
    for mid, member in members.items():  # a stem whose own timber is taken away: named, and not judged here
        along = member.get("along")
        if along in {x.id for x in s.lines}:
            _, until = meetings.stay(s, along)
            if until is not None:
                gone = next(p for p, year in years.items() if year == until)
                notes.append(N.note(CHECK, mid, "unknown", f"From year {until} {mid} has no timber along it: {along} is taken away then. What then holds it up is not this check's to say.",
                                    {"line": along, "until": until}, phase=gone))
    checks = [{"id": CHECK, "asks": ASKS, "book": None, "stems": counts}] if members else []
    return checks, notes, {}
