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

import copy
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
    meets, on_timber = {}, {}  # on_timber: (stem, timber) -> where along the stem a bond holds it to that timber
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
        elif len(stems) == 1:
            on_timber.setdefault((stems[0][0], next(end["line"].id for end in ends if "line" in end)), []).append(stems[0][1])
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
            if (mid, lid) in on_timber:  # bonded to this timber: meant to meet it there, and told of it only elsewhere
                reach = math.hypot(line.width, line.depth) / 2.0 + r + STEP_M
                idx = [k for k, (a, _) in enumerate(run) if all(abs(a - at) > reach for at in on_timber[(mid, lid)])]
                if not idx:
                    continue
                deepest, i = _into_line([points[k] for k in idx], line, STEP_M, r - TOUCH_M + slack, sampled[lid])
                i = None if i is None else idx[i]
            else:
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


def _short(note: dict, words: str) -> dict:
    """A note with the short name of its kind of trouble (`short`): the same plain words for every open note of that kind, no ids, no figures. A fine note has none."""
    if note.get("says") != "fine":
        note["short"] = words
    return note


def _and(words: list) -> str:
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


PAIR_LOOK_TRIES = "A look (python -m bower.table look) tries a bond and each other face against this check, and offers those that clear the two."


@meetings.kinded
def check(s: Structure, folder=None, tried: bool = True, only=None, cures: bool | None = None) -> tuple[list, list, dict]:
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

    With `only` (line ids, as for a timber being dragged), only the notes that touch those lines are given (`touching`: the lines, and what is fixed on them), the same to the byte
    as the whole answer's; the cables, ties, containers and routes that could not touch them are not looked at.
    """
    if cures is not None:  # the same switch as meetings': cures=False is tried=False, each note whose cures are still to come marked so
        tried = cures
    if only is not None:
        return _only(s, folder, tried, set(only))
    folder = s.name if folder is None else folder
    worked = _clashes(s, folder)
    members, meets, found = worked["members"], worked["meets"], worked["found"]
    notes = []  # a bond whose two would pass into each other when tied is told by room.bonds, below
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
            notes.append(_short(N.note(CHECK, mid, "unknown", "Where it runs does not hold together, so nothing can be said of its room."), "a stem whose run does not hold together"))
            continue
        if d is None:
            counts["unknown"] += 1
            notes.append(_short(N.note(CHECK, mid, "unknown", "Nothing says how thick it is meant to be (counts), so nothing can be said of its room.", moves=[{"words": "Give it the thickness it must reach and the phase by which (counts)."}]), "no thickness asked of a stem"))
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
        note = _short(N.note(CHECK, [mid, *dict.fromkeys(what for what, _, _, _, _ in hard)], "no", f"{mid} would run into {said}, at {d:g} mm, the thickness it is to reach by {by}: there is no room for it.{also}", figures, moves=moves, phase=by), "a stem runs into a timber or cable")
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
            moves.append({"words": PAIR_LOOK_TRIES})
            note = _short(N.note(CHECK, [first, second], "no", text, figures, moves=moves, phase=later), "two stems run into each other")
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
                note = _short(N.note(CHECK, [first, second], "no", text, figures, moves=moves, phase=later), "two stems run into each other")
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
        note = _short(N.note(CHECK, [first, second], "no", text, figures, moves=moves, phase=later), "two stems run into each other")
        note["at"] = stem_point(s, members[first], first_at[(first, second)], figures["diameter_mm"][0])
        notes.append(note)
    for mid, member in members.items():  # a stem whose own timber is taken away: named, and not judged here
        along = member.get("along")
        if along in {x.id for x in s.lines}:
            _, until = meetings.stay(s, along)
            if until is not None:
                gone = next(p for p, year in years.items() if year == until)
                notes.append(_short(N.note(CHECK, mid, "unknown", f"From year {until} {mid} has no timber along it: {along} is taken away then. What then holds it up is not this check's to say.",
                                    {"line": along, "until": until}, phase=gone), "a stem with no timber left under it"))
    checks = [{"id": CHECK, "asks": ASKS, "book": None, "stems": counts}] if members else []
    for more in (_bonds_check, _spans_check, _ties_check, _containers_check, _routes_check):  # whether each bond's two come together, and whether each span runs clear
        more_checks, more_notes = more(s, folder, worked, tried)
        checks, notes = checks + more_checks, notes + more_notes
    for n in notes:  # who must answer: a stem with no timber left under it waits on whether something holds it; all else the table can change
        n.setdefault("waits_on", "engineer" if n["check"] == CHECK and "until" in n["figures"] else "designer")
        if not tried and any(mv.get("words") in (LOOK_TRIES, PAIR_LOOK_TRIES) for mv in n.get("moves") or []):
            n[meetings.CURES_KEY] = meetings.CURES_NOT_YET  # cures not looked for yet: not that none exists
    return checks, notes, {}


# --- whether each bond's two come together, and whether each span runs clear -------------------------------------------

BONDS = "room.bonds"
BONDS_ASK = "Do the two things each bond joins come together where it says, at the thickness each has when it is tied and at the thickness asked by its last step?"
SPANS = "room.spans"
SPANS_ASK = "Does each cable spanned through the air run clear of every timber and stem between its ends?"
LOOK_TRIES = "A look (python -m bower.table look) tries the cures and offers those that pass."
GAP_MOST_M = 0.5  # how far off its face a stem's gap (gap_m) is tried, to bring a bond's two together. A choice of this tool
GAP_STEP_M = 0.01  # the steps it is tried in, before the touch is found exactly between two of them
SPAN_END_MOST_M = 0.5  # how far along its timber, either way, a span's end is tried moved to clear what it runs through. A choice of this tool
SPAN_END_STEP_M = 0.02  # the steps it is tried in


def _phase_ends(s: Structure, bond: dict, ends: list) -> tuple:
    """The phase a bond is tied in and the phase of its last step: its plan's first and last, or, where it has none, the year of planting and the latest phase its stems are to reach their thickness by."""
    years = structure.phase_years(s)
    plan = [step.get("by") for step in bond.get("plan") or [] if isinstance(step, dict) and step.get("by") in years]
    if plan:
        return min(plan, key=years.get), max(plan, key=years.get)
    planted = next((p for p, y in years.items() if y == 0), None)
    bys = [end["member"].get("counts", {}).get("by") for end in ends if "member" in end and isinstance(end["member"].get("counts"), dict)]
    bys = [b for b in bys if b in years]
    return planted, (max(bys, key=years.get) if bys else None)


def _thick_at(s: Structure, member: dict, phase, last: bool) -> tuple:
    """A stem's thickness in a bond's phase, in mm, and what it is in words: at the bond's last step the thickness asked of it; when it is tied its stock's, unless the
    thickness asked is due by then. (None, words) where neither is said."""
    years = structure.phase_years(s)
    asked, stock = _diameter(member), structure.stock_diameter_mm(s, member)
    by = member["counts"].get("by") if isinstance(member.get("counts"), dict) else None
    due = asked is not None and (last or (phase in years and by in years and years[phase] >= years[by]))
    if due:
        return asked, ("asked", asked, by)
    if stock is not None:
        return stock, ("stock", stock, None)
    return (asked, ("asked", asked, by)) if asked is not None else (None, ("none", None, None))


def _thick_words(names: list, said: list, ends: list, phase) -> str:
    """The thickness of a bond's stems in one of its phases, in words: "both at their stock's 30 mm", "LM.4 at the 80 mm asked of it", ..."""
    stems = [(n, w) for n, w, end in zip(names, said, ends) if "member" in end]

    def one(w, many: bool) -> str:
        kind, mm, by = w
        when = f" by {by}" if by and by != phase else ""
        return f"at their stock's {mm:g} mm" if kind == "stock" and many else f"at its stock's {mm:g} mm" if kind == "stock" else (f"at the {mm:g} mm asked of {'them' if many else 'it'}{when}")

    if len(stems) == 2 and stems[0][1] == stems[1][1]:
        return "both " + one(stems[0][1], True)
    return " and ".join(f"{n} {one(w, False)}" for n, w in stems)


def _gap_m(s: Structure, joins: list, ends: list, sizes: list, members: dict | None = None) -> float:
    """How far apart the barks of a bond's two are, at its stations and these thicknesses (mm, None for a timber): bark to bark, or bark to the timber's face. Below nothing where they pass into each other.
    `members` gives a stem as changed in a trial, by its id."""
    centres = []
    for j, end, d in zip(joins, ends, sizes):
        if "member" in end:
            member = (members or {}).get(end["member"]["id"], end["member"])
            centres.append((structure._stem(s, member)[0](j["at_m"], d)[0], d / 2000.0))
    if len(centres) == 2:
        return math.dist(centres[0][0], centres[1][0]) - centres[0][1] - centres[1][1]
    line = next(end for end in ends if "line" in end)
    return structure.off_section(centres[0][0], line["station"], line["line"]) - centres[0][1]


def _nearest_stations(s: Structure, joins: list, ends: list, sizes: list) -> tuple:
    """Where a bond's two come nearest, at these thicknesses: (gap in metres, the two distances along). Searched along all of each, every STEP_M, then closer round the nearest."""
    stems = [(n, end["member"]) for n, end in enumerate(ends) if "member" in end]
    runs = {n: [(a, p) for a, p, _ in structure.stem_points(s, m, sizes[n], STEP_M)] for n, m in stems}
    best = (math.inf, None)
    if len(stems) == 2:
        (na, _), (nb, _) = stems
        for a, p in runs[na]:
            d, b = _nearest(p, runs[nb])
            if d < best[0]:
                best = (d, (a, b))
        if best[1] is None:
            return best
        gap = best[0] - (sizes[na] + sizes[nb]) / 2000.0
        return gap, best[1]
    n, member = stems[0]
    k = 1 - n
    line = ends[k]["line"]
    stations = list(line.path.stations(STEP_M))
    along = [0.0]
    for st0, st1 in zip(stations, stations[1:]):
        along.append(along[-1] + math.dist(st0.point, st1.point))
    for a, p in runs[n]:
        for b, st in zip(along, stations):
            if math.dist(p, st.point) - math.hypot(line.width, line.depth) / 2.0 > best[0] + sizes[n] / 2000.0:
                continue
            gap = structure.off_section(p, st, line) - sizes[n] / 2000.0
            if gap < best[0]:
                best = (gap, (a, b) if n == 0 else (b, a))
    return best


def _bond_says(s: Structure, bond: dict, members: dict | None = None) -> dict | None:
    """What a bond comes to at its two phases: its ends, the phases, the thicknesses and the gaps; None where it does not hold together."""
    try:
        ends = structure.bond_ends(s, bond)
    except StructureError:
        return None
    if members:
        ends = [{**end, "member": members.get(end["member"]["id"], end["member"])} if "member" in end else end for end in ends]
    first, last = _phase_ends(s, bond, ends)
    sizes, words = {}, {}
    for when, is_last in (("first", False), ("last", True)):
        phase = last if is_last else first
        got = [_thick_at(s, end["member"], phase, is_last) if "member" in end else (None, None) for end in ends]
        sizes[when], words[when] = [g[0] for g in got], [g[1] for g in got]
    if any(d is None for when in ("first", "last") for end, d in zip(ends, sizes[when]) if "member" in end):
        return {"ends": ends, "first": first, "last": last, "sizes": sizes, "words": words, "gaps": None}
    gaps = {when: _gap_m(s, bond["joins"], ends, sizes[when], members) for when in ("first", "last")}
    return {"ends": ends, "first": first, "last": last, "sizes": sizes, "words": words, "gaps": gaps}


def _bond_name(end: dict) -> str:
    return end["member"]["id"] if "member" in end else end["line"].id


def _bond_holds(said: dict | None) -> bool:
    return said is not None and said["gaps"] is not None and abs(said["gaps"]["first"]) <= TOUCH_M and said["gaps"]["last"] <= TOUCH_M


def _touch_gap(gap_with, here: float) -> float | None:
    """The gap off a face, from 0 to GAP_MOST_M, at which a bond's two touch when tied, nearest the gap it has (`here`); None where there is none. `gap_with(g)` is how far apart they then are."""
    steps = [round(k * GAP_STEP_M, 6) for k in range(int(GAP_MOST_M / GAP_STEP_M) + 1)]
    values = [(g, gap_with(g)) for g in steps]
    for (g0, v0), (g1, v1) in sorted(zip(values, values[1:]), key=lambda pair: abs(pair[0][0] - here)):
        if abs(v0) <= TOUCH_M:
            return g0
        if v0 * v1 < 0:  # the touch lies between the two: found by halving
            lo, hi, vlo, mid = g0, g1, v0, g0
            for _ in range(30):
                mid = (lo + hi) / 2.0
                vm = gap_with(mid)
                if abs(vm) <= TOUCH_M / 4:
                    break
                lo, hi, vlo = (mid, hi, vm) if vm * vlo > 0 else (lo, mid, vlo)
            return mid
    return None


def _gap_cures(s: Structure, folder, bond: dict, said: dict, members: dict, whole_was: set, copies: dict) -> list:
    """For each stem of a bond that lies on a face of a line: the gap off a face (gap_m), its own face first and then the others, at which the two touch when tied, tried: they then touch,
    still meet at the last step, every other bond that held still holds, and room finds no new no anywhere (its copies moved with it, as the table moves them). One retrain move for each stem that has one."""
    out, lines = [], {x.id for x in s.lines}
    held = None
    for end in said["ends"]:
        if "member" not in end:
            continue
        member = end["member"]
        if member.get("along") not in lines or member.get("side") not in structure.SIDES:
            continue
        here = member.get("gap_m") or 0.0
        for side in [member["side"]] + [x for x in structure.SIDES if x != member["side"]]:
            def gap_with(g, side=side):
                return _gap_m(s, bond["joins"], said["ends"], said["sizes"]["first"], {member["id"]: {**member, "side": side, "gap_m": g}})

            found = _touch_gap(gap_with, here if side == member["side"] else 0.0)
            if found is None:
                continue
            g = round(found, 4)
            changed = {**member, "side": side, "gap_m": g}
            if not _bond_holds(_bond_says(s, bond, {member["id"]: changed})):
                continue
            moved = {member["id"], *(c for c in copies.get(member["id"], []) if c in members)}
            living = [{**x, "side": side, "gap_m": g} if isinstance(x, dict) and x.get("id") in moved else x for x in s.living_members]
            tried = replace(s, living_members=living)
            if not _no_keys(tried, list(members)) <= whole_was:
                continue
            if held is None:
                held = [b for b in s.bonds if isinstance(b, dict) and b is not bond and _bond_holds(_bond_says(s, b))]
            if not all(_bond_holds(_bond_says(tried, b)) for b in held):
                continue
            face = "" if side == member["side"] else f" --side={side}"
            command = f"python -m bower.table retrain {folder} {member['id']}{face} --gap={g:g}"
            how = (f"Stand {member['id']} {_mm_words(g)} off its face of {member['along']} instead of {_mm_words(here)}" if side == member["side"]
                   else f"Train {member['id']} on the {side} face of {member['along']} instead of {member['side']}, {_mm_words(g)} off it")
            copied = f" (its copies {', '.join(sorted(moved - {member['id']}))} with it)" if len(moved) > 1 else ""
            out.append({"do": "retrain", "living": member["id"], "side": side, "gap_m": g, "command": command,
                        "words": f"{how}{copied}: the two then touch where {bond['id']} says when they are tied, and still meet by {said['last']}. "
                                 f"Tried against this check, the stems' room and the other bonds. {command}"})
            break
    return out


def _mm_words(m: float) -> str:
    return f"{m * 1000.0:.0f} mm"


def _bond_command(folder, bond: dict, joins: list) -> str:
    """The bond command that states a bond again with these ends, all else as it is."""
    ends = [f"{j['living']}@{j['at_m']:.4f}" if "living" in j else f"line:{j['line']}@{j['at_m']:.4f}" for j in joins]
    plan = ",".join(f"{step['state']}@{step['by']}" for step in bond.get("plan") or [] if isinstance(step, dict))
    test = next((step["test"]["what"] for step in bond.get("plan") or [] if isinstance(step, dict) and isinstance(step.get("test"), dict) and step["test"].get("what")), None)
    return (f"python -m bower.table bond {folder} {bond['id']} {ends[0]} {ends[1]} --how={bond.get('how')} --held={bond.get('held_by')} --bark={bond.get('bark')} --plan={plan}"
            + (f" --test=\"{test}\"" if test else ""))


def _restated(s: Structure, folder, bond: dict, said: dict, members: dict, whole_was: set) -> tuple:
    """The bond stated again where its two come nearest when tied, tried: (a move, None), or (None, words saying how near they come at best)."""
    gap, at = _nearest_stations(s, bond["joins"], said["ends"], said["sizes"]["first"])
    if at is None:
        return None, None
    names = [_bond_name(end) for end in said["ends"]]
    where = f"{at[0]:.2f} m along {names[0]} and {at[1]:.2f} m along {names[1]}"
    if abs(gap) > TOUCH_M:
        how = f"{_mm_words(gap)} apart" if gap > 0 else f"{_mm_words(-gap)} into each other, and nowhere touching without passing into each other"
        return None, f"Restating {bond['id']} elsewhere will not cure it: nowhere along them do the two touch when tied; they come nearest {where}, {how}."
    joins = [{**j, "at_m": round(a, 4)} for j, a in zip(bond["joins"], at)]
    trial_bond = {**bond, "joins": joins}
    trial = _bond_says(s, trial_bond)
    if not _bond_holds(trial):
        return None, f"Where they come nearest, {where}, they touch when tied but not by {said['last']}."
    tried = replace(s, bonds=[trial_bond if b is bond else b for b in s.bonds])
    if not _no_keys(tried, list(members)) <= whole_was:
        return None, f"Restated where they come nearest, {where}, the stems' room would find something new."
    command = _bond_command(folder, bond, joins)
    return {"do": "bond", "bond": bond["id"], "joins": joins, "command": command,
            "words": f"Restate {bond['id']} where its two touch, {where}. Tried against this check and the stems' room. {command}"}, None


def _bonds_check(s: Structure, folder, worked: dict, tried: bool = True) -> tuple[list, list]:
    """room.bonds: for each bond, do its two come together at the stations it states, at the thickness each has when it is tied and at the thickness asked by its last step?"""
    if not s.bonds:
        return [], []
    members = worked["members"]
    counts = {word: 0 for word in N.SAYS}
    notes = []
    whole_was, copies = None, None
    for bond in s.bonds:
        if not isinstance(bond, dict) or not isinstance(bond.get("id"), str):
            continue
        said = _bond_says(s, bond)
        if said is None:
            counts["unknown"] += 1
            notes.append(_short(N.note(BONDS, bond["id"], "unknown", f"{bond['id']} does not hold together (the table's own rules say why), so nothing can be said of whether its two come together."), "a bond that does not hold together"))
            continue
        names = [_bond_name(end) for end in said["ends"]]
        about = [bond["id"], *names]
        if said["gaps"] is None:
            counts["unknown"] += 1
            missing = [n for n, w in zip(names, said["words"]["first"]) if w and w[0] == "none"]
            notes.append(_short(N.note(BONDS, about, "unknown", f"{_and(missing)} {'has' if len(missing) == 1 else 'have'} no thickness to measure by (no stock diameter and nothing asked), so nothing can be said of whether {bond['id']}'s two come together.",
                                moves=[{"words": "Give the plant its stock's diameter, or the stem the thickness it must reach (counts)."}]), "no thickness to measure a bond by"))
            continue
        first, last, gaps = said["first"], said["last"], said["gaps"]
        thick = {when: _thick_words(names, said["words"][when], said["ends"], first if when == "first" else last) for when in ("first", "last")}
        where = f"{bond['joins'][0]['at_m']:g} m along {names[0]} and {bond['joins'][1]['at_m']:g} m along {names[1]}"
        tied = f"when tied{f' in {first}' if first else ''}"
        by = f"by {last}" if last else "at the thickness asked"

        def apart(g):
            return "touching" if abs(g) <= TOUCH_M else f"{_mm_words(g)} apart" if g > 0 else f"{_mm_words(-g)} into each other"

        figures = {"first": first, "last": last, "gap_mm": {"first": round(gaps["first"] * 1000.0, 1), "last": round(gaps["last"] * 1000.0, 1)},
                   "diameter_mm": {"first": said["sizes"]["first"], "last": said["sizes"]["last"]}}
        at_point = [round(c, 4) + 0.0 for c in (structure._stem(s, said["ends"][0]["member"])[0](bond["joins"][0]["at_m"], said["sizes"]["first"][0])[0]
                                              if "member" in said["ends"][0] else said["ends"][0]["point"])]
        if _bond_holds(said):
            counts["fine"] += 1
            timber = next((end["line"].id for end in said["ends"] if "line" in end), None)
            grown = ("and still touching" if abs(gaps["last"]) <= TOUCH_M else f"and pressing {_mm_words(-gaps['last'])} into {timber}'s face" if timber
                     else f"and grown {_mm_words(-gaps['last'])} into each other")
            notes.append(N.note(BONDS, about, "fine", f"{bond['id']}'s two touch where it says ({where}) {tied} ({thick['first']}), {grown} {by} ({thick['last']}).", figures, phase=first))
            continue
        counts["no"] += 1
        if gaps["first"] < -TOUCH_M:
            text = (f"{bond['id']}'s two would pass {_mm_words(-gaps['first'])} into each other {tied} ({thick['first']}), {where}: they cannot both be put where the design has them.")
            phase, short = first, "bonded stems pass into each other when tied"
        else:
            short = "bonded stems do not touch"
            text = (f"{bond['id']}'s two do not come together where it says ({where}): {apart(gaps['first'])} {tied} ({thick['first']}), and {apart(gaps['last'])} {by} ({thick['last']}). "
                    f"A bond needs them touching when they are tied.")
            phase = first if gaps["first"] > TOUCH_M else last
        if not tried:
            note = _short(N.note(BONDS, about, "no", text, figures, moves=[{"words": LOOK_TRIES}], phase=phase), short)
            note["at"] = at_point
            notes.append(note)
            continue
        if whole_was is None:
            whole_was, copies = _whole_keys(worked), _copies_of(s)
        moves = _gap_cures(s, folder, bond, said, members, whole_was, copies)
        restate, why = _restated(s, folder, bond, said, members, whole_was)
        if restate is not None:
            moves.append(restate)
        if not moves:
            moves.append({"words": (why + " Nor does" if why else "Neither restating it nor") + " standing either stem off any face of its timber (gap_m) bring them together and pass its trial: move one of them, or take the bond away."})
        elif why:
            moves.append({"words": why})
        note = _short(N.note(BONDS, about, "no", text, figures, moves=moves, phase=phase), short)
        note["at"] = at_point
        notes.append(note)
    return [{"id": BONDS, "asks": BONDS_ASK, "book": None, "bonds": counts}], notes


def _span_points(s: Structure, cable: dict) -> list:
    """A span's points every STEP_M and how far along it each is."""
    points = structure.cable_points(s, cable, STEP_M)
    along, out = 0.0, []
    for k, p in enumerate(points):
        along += math.dist(points[k - 1], p) if k else 0.0
        out.append((along, p))
    return out


def _in_own_end(run: list, line, r: float, from_end: bool) -> int:
    """How many of a span's points, counted from one end, lie in or against the timber that end is fixed to: the stretch of its own fixing, not a timber in its way."""
    order = range(len(run)) if from_end else range(len(run) - 1, -1, -1)
    count = 0
    for k in order:
        deepest, _ = _into_line([run[k][1]], line, STEP_M)
        if deepest + r > -TOUCH_M:
            count += 1
        else:
            break
    return count


def _stated_through(cable: dict) -> set:
    """The timbers a span states it passes through (its `through`), each drilled for it."""
    said = cable.get("through")
    return {x for x in said if isinstance(x, str)} if isinstance(said, list) else set()


def _span_hits(s: Structure, cable: dict, lines: dict, stems: dict) -> list:
    """What a span runs through between its ends: each (what, kind, how far along the span, how far into it in mm, and for a timber the distance along it and how far off its centre line in mm)."""
    run = _span_points(s, cable)
    r = cable["diameter_mm"] / 2000.0
    through = _stated_through(cable)
    ends = [e["line"] for e in cable["ends"]]
    skip = set()
    for k, lid in enumerate(ends):
        if lid in lines:
            n = _in_own_end(run, lines[lid], r, k == 0)
            skip |= set(range(n)) if k == 0 else set(range(len(run) - n, len(run)))
    keep = [k for k in range(len(run)) if k not in skip]
    if not keep:
        return []
    points = [run[k][1] for k in keep]
    box = _box(points)
    stretches = _point_stretches(points)
    hits = []
    for lid, line in lines.items():
        if lid in through:  # stated to pass through it: a hole the pieces give, not a fault
            continue
        sampled = _line_stretches(line, STEP_M)
        if _boxes_apart(box, _line_box(line.path, line.width, line.depth)) >= r + sampled[2]:
            continue
        deepest, i = _into_line(points, line, STEP_M, r - TOUCH_M + 1e-9, sampled, stretches)
        if i is None or deepest + r <= TOUCH_M:
            continue
        p = points[i]
        st, b = min(((st, b) for b, st in _stations_along(line)), key=lambda x: math.dist(p, x[0].point))
        hits.append((lid, "line", run[keep[i]][0], (deepest + r) * 1000.0, b, math.dist(p, st.point) * 1000.0, deepest > 0, p))
    for mid, (srun, size, along) in stems.items():
        if along == cable["id"]:
            continue
        within = r + size / 2000.0 - TOUCH_M
        st_stretches = _run_stretches(srun)
        worst = None
        for k in _near_points(stretches, st_stretches, within):
            dist, at, _ = _nearest_within(points[k], st_stretches, within)
            into = r + size / 2000.0 - dist
            if into > TOUCH_M and (worst is None or into > worst[1]):
                worst = (k, into, at)
        if worst is not None:
            hits.append((mid, "stem", run[keep[worst[0]]][0], worst[1] * 1000.0, worst[2], None, None, points[worst[0]]))
    return sorted(hits, key=lambda h: h[2])


@lru_cache(maxsize=256)
def _stations_along_cached(path, step: float) -> tuple:
    stations = list(path.stations(step))
    out, b = [], 0.0
    for k, st in enumerate(stations):
        b += math.dist(stations[k - 1].point, st.point) if k else 0.0
        out.append((b, st))
    return tuple(out)


def _stations_along(line) -> tuple:
    return _stations_along_cached(line.path, STEP_M)


SPAN_SEARCH_MOST = 400  # how many places on other timbers are tried, nearest first, for a span's end where no move along its own timber clears it. A choice of this tool, to keep a look quick
SPAN_LEAST_M = 0.3  # a span moved shorter than this is not offered. A choice of this tool


def _span_ends_moved(s: Structure, folder, cable: dict, lines: dict, stems: dict, copies: dict) -> list:
    """A span's end moved, tried, after which it runs clear of every timber and stem it does not state it passes through: for each end the least move along its own timber, within
    SPAN_END_MOST_M either way; where neither has one, the one end moved to the nearest place on another timber that clears it (nearest in space, the nearest SPAN_SEARCH_MOST tried).
    A restring move for each that passes, the least move first."""

    from . import meetings as M

    cut = {}  # each timber's stated laps' notches (the maker's: meetings.notch_of), asked only of a timber an end is tried on

    def clears(k, line_id, at):
        ends = [dict(e) for e in cable["ends"]]
        ends[k] = {"line": line_id, "at_m": at}
        try:
            points = structure.cable_points(s, {**cable, "ends": ends}, STEP_M)
            if line_id not in cut:
                cut[line_id] = M.notches(s, {line_id}).get(line_id, ())
            if any(lo <= at <= hi for lo, hi, _ in cut[line_id]):  # never into a stated lap's notch
                return False
            return math.dist(points[0], points[-1]) >= SPAN_LEAST_M and not _span_hits(s, {**cable, "ends": ends}, lines, stems)
        except StructureError:
            return False

    def move(k, line_id, at, moved_m, how):
        key = "from" if k == 0 else "to"
        command = f"python -m bower.table restring {folder} {cable['id']} --{key}={line_id}@{at:.4f}"
        theirs = list(copies.get(cable["id"], []))
        return {"_moved": moved_m, "do": "restring", "cable": cable["id"], key + "_end": {"line": line_id, "at_m": at}, "moved_mm": round(moved_m * 1000.0), "command": command,
                "words": f"{how}: it then runs clear of every timber and stem. Tried against this check{' on ' + cable['id'] + ' itself (its copies ' + ', '.join(theirs) + ' move with it)' if theirs else ''}. {command}"}

    out = []
    for k, end in enumerate(cable["ends"]):
        line = lines.get(end["line"])
        if line is None:
            continue
        for n in range(1, int(SPAN_END_MOST_M / SPAN_END_STEP_M) + 1):
            at = next((a for a in (round(end["at_m"] + sign * n * SPAN_END_STEP_M, 4) for sign in (1.0, -1.0)) if 0.0 <= a <= line.path.length and clears(k, end["line"], a)), None)
            if at is not None:
                out.append(move(k, end["line"], at, abs(at - end["at_m"]), f"Move {cable['id']}'s end on {end['line']} {_mm_words(abs(at - end['at_m']))} along it, from {end['at_m']:.2f} m to {at:.2f} m"))
                break
    if out:
        return sorted(out, key=lambda mv: mv.pop("_moved"))
    try:
        points = structure.cable_points(s, cable, STEP_M)
    except StructureError:
        return []
    here = (points[0], points[-1])
    places = []
    for k in (0, 1):
        for lid, line in lines.items():
            if lid == cable["ends"][1 - k]["line"]:
                continue
            for b, st in _stations_along(line):
                if lid == cable["ends"][k]["line"] and abs(b - cable["ends"][k]["at_m"]) <= SPAN_END_MOST_M:
                    continue  # already tried
                places.append((math.dist(here[k], st.point), k, lid, round(b, 4)))
    for d, k, lid, at in sorted(places)[:SPAN_SEARCH_MOST]:
        if clears(k, lid, at):
            end = cable["ends"][k]
            how = (f"Move {cable['id']}'s end on {end['line']} from {end['at_m']:.2f} m to {at:.2f} m along it, {_mm_words(d)} from where it is" if lid == end["line"]
                   else f"Move {cable['id']}'s end from {end['line']} ({end['at_m']:.2f} m along) to {lid}, {at:.2f} m along it, {_mm_words(d)} from where it is")
            return [{k2: v for k2, v in move(k, lid, at, d, how).items() if k2 != "_moved"}]
    return []


MAKER_ASK = []  # the structures the maker's check was asked of by `_threaded`, in this process: read by the tests, which count work, never time


def _identities(notes: list, says: str, cable_id: str) -> dict:
    """The maker's notes of one kind of verdict about one cable, each by its identity (check, kind, about sorted, and how many of that identity came before it, so that a second
    of the same is counted): {identity: the note}, in the order the maker gives them. A trial is weighed against the state by identity, never by words."""
    out, seen = {}, {}
    for n in notes:
        if n.get("says") != says or cable_id not in (n.get("about") or []):
            continue
        base = (n.get("check"), n.get("kind"), tuple(sorted(str(a) for a in n.get("about") or [])))
        seen[base] = seen.get(base, 0) + 1
        out[base + (seen[base],)] = n
    return out


def _maker_said(s: Structure, cable_id: str, keep: bool = False):
    """The maker's notes of a structure, asked as a first pass (making.send_check with cures False: none of the maker's own cures is tried inside a trial of this check's;
    the first pass says no to the same things as the whole answer, cable by cable, but never folds cables moved together into one note); None where it cannot be run here."""
    if _MAKER_LAST and _MAKER_LAST[0][0] is s:  # the structure as looked at, asked once however many spans ask of it
        return _MAKER_LAST[0][1]
    if id(s) in _MAKER_TRIAL and _MAKER_TRIAL[id(s)][0] is s:  # the trial just asked: its nos and its unknowns from one ask
        return _MAKER_TRIAL[id(s)][1]
    try:
        from . import making
        MAKER_ASK.append(cable_id)
        _, said, _ = making.send_check(s, cures=False)
    except Exception:  # noqa: BLE001 - the maker's check could not be run: said so in the offer, not taken as a pass
        said = None
    if keep:  # the structure looked at, not a trial: kept for the next span that asks
        _MAKER_LAST[:] = [(s, said)]
    else:  # a trial: kept only while its offer is weighed (its nos, then its unknowns)
        _MAKER_TRIAL.clear()
        _MAKER_TRIAL[id(s)] = (s, said)
    return said


def _maker_cable_nos(s: Structure, cable_id: str, keep: bool = False):
    """What the maker's check (making.send_check, its first pass) says no to about one cable: {identity: its words}; None where it cannot be run here."""
    said = _maker_said(s, cable_id, keep)
    return None if said is None else {k: n["text"] for k, n in _identities(said, "no", cable_id).items()}


def _maker_cable_unknowns(s: Structure, cable_id: str, keep: bool = False):
    """What the maker's check (making.send_check, its first pass) cannot yet say about one cable: {identity: its note}; None where it cannot be run here. Asked of the same
    kept answer as _maker_cable_nos: the structure looked at is asked once however many spans ask."""
    said = _maker_said(s, cable_id, keep)
    return None if said is None else _identities(said, "unknown", cable_id)


_MAKER_TRIAL = {}  # {id(structure): (structure, the maker's notes)}: the trial last asked, so its nos and its unknowns are one ask of the maker
HOLE_ASK = []  # the timbers whose threaded hole was read from the maker's own record (pieces.machine_features) by `_threaded`: read by the tests, which count work


def _holes_said(trial: Structure, cable_id: str, drilled: list) -> tuple[list, list]:
    """Each threaded hole as the maker records it on the trial (pieces.machine_features: its angle off square to the face it enters by, its length through the wood, its
    diameter where the book of details gives one), never worked out again here: (records, words). A timber the maker gives no hole on is left out of both."""
    from . import pieces as P

    details = P.details_book()
    records, words = [], []
    for lid in drilled:
        line = next((m for m in trial.lines if m.id == lid), None)
        if line is None:
            continue
        HOLE_ASK.append(lid)
        hole = next((f for f in P.machine_features(trial, line, details=details, cures=False)["features"] if f.get("threaded") and f.get("for") == cable_id), None)  # the features only: no cure of the maker's tried
        if hole is None:
            continue
        records.append({"line": lid, **{k: hole.get(k) for k in ("from_square_deg", "length_mm", "diameter_mm", "face", "fixing")}})
        deg = float(hole.get("from_square_deg") or 0.0)
        slant = "square to the face" if deg < 0.5 else f"{deg:.0f} degrees off square"
        size = f"{float(hole['diameter_mm']):g} mm across, " if isinstance(hole.get("diameter_mm"), (int, float)) else ""
        words.append(f"drilled {size}{slant} through {float(hole.get('length_mm') or 0.0):.0f} mm of {lid}")
    return records, words


_MAKER_LAST = []  # [(structure, the maker's notes)]: the last structure the maker's check was asked of, kept while it is the one looked at


def _threaded(s: Structure, folder, cable: dict, hits: list, lines: dict, stems: dict) -> dict | None:
    """For a span whose every hit is a timber it passes inside (a hole could be drilled there): the cable kept where it is and threaded through those timbers (the span's `through`),
    tried with this check (it then runs clear) and the maker's (no new no about the cable: a hole it allows there). A move with its command; words why not where a trial fails; None
    where some hit is a cut into a face or a stem, which a hole does not cure."""
    if not all(h[1] == "line" and h[6] for h in hits):
        return None
    drilled = sorted({h[0] for h in hits})
    names = sorted(_stated_through(cable) | set(drilled))
    new = {**cable, "through": names}
    trial = replace(s, cables=[new if c is cable else c for c in s.cables])
    left = _span_hits(trial, new, lines, stems)
    holes = "; ".join(f"{what}, {along:.2f} m along it and {off:.0f} mm off its centre line" for what, _, _, _, along, off, _, _ in hits)
    if left:
        return {"words": f"Threading {cable['id']} through {_and(drilled)} where it is does not clear it, tried: it would still run into {_and(sorted({h[0] for h in left}))}."}
    whole = getattr(s, "_whole", s)  # the maker is asked of the whole design, never of the part this check narrowed itself to
    made = replace(whole, cables=[new if isinstance(c, dict) and c.get("id") == cable["id"] else c for c in whole.cables])  # the trial, in the whole design
    before, after = _maker_cable_nos(whole, cable["id"], keep=True), _maker_cable_nos(made, cable["id"])
    command = f"python -m bower.table restring {folder} {cable['id']} --through={','.join(names)}"
    head = f"Keep {cable['id']} where it is and thread it through {_and(drilled)}, a hole drilled in {'each' if len(drilled) > 1 else 'it'} where it passes ({holes}): nothing that shows moves, and the pieces then give the holes."
    if before is None or after is None:
        return {"do": "restring", "cable": cable["id"], "through": names, "command": command,
                "words": f"{head} Tried with this check, which then finds it clear; the maker's check could not be asked here, so whether it allows a hole there is not yet known. {command}"}
    new_nos = sorted(text for k, text in after.items() if k not in before)  # new by identity: the same trouble said in other figures is not new
    if new_nos:
        return {"words": f"{head} But the maker's check does not allow it, tried: " + "; ".join(new_nos) + ". Move an end instead, or span it between other places."}
    was_open, now_open = _maker_cable_unknowns(whole, cable["id"], keep=True), _maker_cable_unknowns(made, cable["id"])
    new_open = [n for k, n in (now_open or {}).items() if k not in (was_open or {})]
    records, hole_words = _holes_said(made, cable["id"], drilled)
    by_line = dict(zip([r["line"] for r in records], hole_words))
    sized = [n for n in new_open if n.get("kind") == "thread_hole"]
    other = [n for n in new_open if n.get("kind") != "thread_hole"]
    said = []
    for n in sized:  # each hole the maker cannot yet size, in the designer's terms, with the maker's own record of it
        lid = next((a for a in n.get("about") or [] if a != cable["id"]), None)
        fixing = cable.get("fixing")
        why = ("the book gives no figure for a hole a cable passes through" + (f" (thread_hole_mm, or thread_clearance_mm, on fixing {fixing})" if fixing else "")
               if fixing else f"{cable['id']} names no fixing whose figures would give it")
        said.append(f"The maker cannot yet say the hole's size: {why}; " + (by_line.get(lid) or f"through {lid}") + ".")
    said += [f"The maker cannot yet say: {n['text'].rstrip('.')}." for n in other]
    figures = {"holes": records, "maker_unknowns": len(new_open)}
    if new_open:
        trade = (f"It trades this no for {len(new_open)} unknown{'s' if len(new_open) > 1 else ''} of the maker's" + (", one for each hole's size" if len(sized) == len(new_open) and len(sized) > 1 else "")
                 + ": the maker's check says no to nothing, but cannot yet say all it needs.")
        return {"do": "restring", "cable": cable["id"], "through": names, "command": command, "figures": figures, "maker_unknowns": [n["text"] for n in new_open],
                "words": f"{head} Tried with this check, which then finds it clear. {trade} " + " ".join(said) + f" {command}"}
    holes_line = (" " + "; ".join(w[0].upper() + w[1:] if k == 0 else w for k, w in enumerate(hole_words)) + ".") if hole_words else ""
    unsized = [r["line"] for r in records if not isinstance(r.get("diameter_mm"), (int, float))]
    maker = ("the maker's, which finds no new fault, though the size of the hole in " + _and(unsized) + " was already open before this" if unsized
             else "the maker's, which sizes each hole and finds no fault with it" if records else "the maker's, which finds no new fault")
    return {"do": "restring", "cable": cable["id"], "through": names, "command": command, "figures": figures,
            "words": f"{head} Tried with this check, which then finds it clear, and {maker}.{holes_line} {command}"}


def _spans_check(s: Structure, folder, worked: dict, tried: bool = True) -> tuple[list, list]:
    keep = getattr(s, "_span_cables", None)
    if keep is not None:  # asked about some lines only: the spans near them
        whole = getattr(s, "_whole", s)
        s = replace(s, cables=[c for c in s.cables if not isinstance(c, dict) or c.get("id") in set(keep)])
        s._whole = whole  # the maker is still asked of the whole design (`_threaded`)
        return _spans_check_all(s, folder, worked, tried)
    return _spans_check_all(s, folder, worked, tried)


def _spans_check_all(s: Structure, folder, worked: dict, tried: bool = True) -> tuple[list, list]:
    """room.spans: does each cable spanned through the air run clear of every timber and stem between its ends?"""
    spans = [c for c in s.cables if isinstance(c, dict) and c.get("kind") == "span" and isinstance(c.get("id"), str)]
    if not spans:
        return [], []
    lines = {m.id: structure.as_filed(m) for m in s.lines}
    stems = {mid: (run, worked["sizes"][mid], worked["members"][mid].get("along")) for mid, run in worked["runs"].items()}
    counts = {word: 0 for word in N.SAYS}
    notes, copies = [], None
    for cable in spans:
        try:
            hits = _span_hits(s, cable, lines, stems)
        except StructureError as e:
            counts["unknown"] += 1
            notes.append(_short(N.note(SPANS, cable["id"], "unknown", f"{cable['id']} does not hold together, so nothing can be said of what it runs through: {e}"), "a span that does not hold together"))
            continue
        ends = " and ".join(f"{e['line']} ({e['at_m']:.2f} m along)" for e in cable["ends"])
        if not hits:
            counts["fine"] += 1
            stated = sorted(_stated_through(cable) & set(lines))
            through = f", but for {_and(stated)}, which it is stated to pass through (a hole in each, which the pieces give)" if stated else ""
            notes.append(N.note(SPANS, cable["id"], "fine", f"{cable['id']} runs clear of every timber and stem between its ends on {ends}{through}."))
            continue
        counts["no"] += 1
        said = []
        for what, kind, at, into, along, off, through, _ in hits:
            if kind == "line":
                said.append(f"{what}, {at:.2f} m along {cable['id']} and {along:.2f} m along {what}: "
                            + (f"it passes {off:.0f} mm off {what}'s centre line, inside it, so a hole to drill there" if through else f"it cuts {into:.0f} mm into {what}'s face, {off:.0f} mm off its centre line"))
            else:
                said.append(f"the stem {what}, {at:.2f} m along {cable['id']} and {along:.2f} m along {what}, {into:.0f} mm into it at the thickness asked of it")
        text = f"{cable['id']}, spanned between {ends}, runs through " + "; and ".join(said) + "."
        figures = {"runs_through": [{"what": what, "kind": kind, "at_m": round(at, 3), "into_mm": round(into, 1), **({"along_m": round(along, 3), "off_centre_mm": round(off, 1), "through": through} if kind == "line" else {"along_m": round(along, 3)})}
                                    for what, kind, at, into, along, off, through, _ in hits]}
        if copies is None:
            copies = _copies_of(s)
        moves = _span_ends_moved(s, folder, cable, lines, stems, copies) if tried else [{"words": LOOK_TRIES}]
        drill = any(h[1] == "line" and h[6] for h in hits)
        drilled = sorted({h[0] for h in hits if h[1] == "line" and h[6]})
        threaded = _threaded(s, folder, cable, hits, lines, stems) if tried and drill else None
        if threaded is not None and "command" in threaded:
            moves.insert(0, threaded)  # nothing that shows moves: offered first
        elif threaded is not None:
            moves.append(threaded)
        elif tried and drill:
            moves.append({"words": f"{'Or keep' if moves else 'Keep'} it where it is and state that it passes through {_and(drilled)} (the span's through), so that each is drilled where said: the pieces then give the hole."})
        if tried and not moves:
            moves.append({"words": f"No move of an end, along its own timber or to another, clears it, tried with this check: span it between other places."})
        del text, figures  # one note per thing the span runs through, each with its own figures: a move of the cable clears them all, so each carries the same moves
        by_what = {}
        for hit, words, record in zip(hits, said, [{"what": what, "kind": kind, "at_m": round(at, 3), "into_mm": round(into, 1), **({"along_m": round(along, 3), "off_centre_mm": round(off, 1), "through": through} if kind == "line" else {"along_m": round(along, 3)})}
                                                    for what, kind, at, into, along, off, through, _ in hits]):
            by_what.setdefault(hit[0], []).append((hit, words, record))
        for what, own in by_what.items():  # a timber or stem it passes twice is one thing: one note, both places said
            text = f"{cable['id']}, spanned between {ends}, runs through " + "; and ".join(w for _, w, _ in own) + "."
            note = _short(N.note(SPANS, [cable["id"], what], "no", text, {"runs_through": [r for _, _, r in own]}, moves=copy.deepcopy(moves)),
                          "a cable runs through a timber" if own[0][0][1] == "line" else "a cable runs through a stem")
            if len(by_what) > 1:  # where a move cures more than this one, the note says which others it clears with it
                note["more"] = [f"{cable['id']} also runs through {_and(sorted(set(by_what) - {what}))}: each of its moves clears {'them' if len(by_what) > 2 else 'it'} too, and is offered on each."]
            note["at"] = [round(c, 4) + 0.0 for c in own[0][0][7]]
            notes.append(note)
    return [{"id": SPANS, "asks": SPANS_ASK, "book": None, "spans": counts}], notes


# --- ties: does each tie run clear to its neighbour, and land on it ------------------------------------------------------

TIES = "room.ties"
TIES_ASK = "Does each tie run clear to its neighbour, and land on it?"
TIE_ON_FACE_M = 0.005  # a tie's point further than this off every face of its block is not on it. This tool's own figure
TIE_STEP_M = 0.01  # how far apart a tie's run is sampled
TIE_SEARCH_M = 1.0  # how far over the block's face, from where the tie lands, a clear place is looked for
TIE_SEARCH_STEP_M = 0.05  # the grid it is looked for on
TIE_WORK = {"runs": 0}  # tie runs measured: read by the tests, which count work, never time


def _block_frame(s: Structure, block: dict):
    """A block in its own frame: (to local, to site, half sizes, low, top). Local is (u, v, z), u and v along its sides."""
    corners = structure.block_box(s, block)
    (x, y), (w, d) = block["at"], block["size"]
    turn = math.radians(block.get("turned") or 0.0)
    c, si = math.cos(turn), math.sin(turn)

    def local(p):
        return (c * (p[0] - x) + si * (p[1] - y), -si * (p[0] - x) + c * (p[1] - y), p[2])

    def site(q):
        return (x + c * q[0] - si * q[1], y + si * q[0] + c * q[1], q[2])

    return local, site, (w / 2.0, d / 2.0), corners[0][2], corners[4][2], (c, si)


def _on_block(s: Structure, block: dict, p) -> tuple:
    """Where a point is against a block: (how far off its nearest face, that face's outward normal in site terms, the nearest point on that face)."""
    local, site, (hu, hv), low, top, (c, si) = _block_frame(s, block)
    u, v, z = local(p)
    faces = [(abs(u - hu), (1, 0, 0), (hu, min(max(v, -hv), hv), min(max(z, low), top))), (abs(u + hu), (-1, 0, 0), (-hu, min(max(v, -hv), hv), min(max(z, low), top))),
             (abs(v - hv), (0, 1, 0), (min(max(u, -hu), hu), hv, min(max(z, low), top))), (abs(v + hv), (0, -1, 0), (min(max(u, -hu), hu), -hv, min(max(z, low), top))),
             (abs(z - top), (0, 0, 1), (min(max(u, -hu), hu), min(max(v, -hv), hv), top))]
    best = min(faces, key=lambda f: math.dist((u, v, z), f[2]))
    q = best[2]
    n = (c * best[1][0] - si * best[1][1], si * best[1][0] + c * best[1][1], best[1][2])
    return math.dist((u, v, z), q), n, site(q)


def _tie_run(s: Structure, tie: dict, line, point) -> tuple:
    """A tie's straight run from its timber's surface to its point: (the points every TIE_STEP_M, where it leaves the timber, its length)."""
    st = line.path.station_at(min(max(tie["at_m"], 0.0), line.path.length))
    a, b = st.point, tuple(point)
    total = math.dist(a, b)
    count = max(1, math.ceil(total / TIE_STEP_M))
    pts = [tuple(p + (q - p) * k / count for p, q in zip(a, b)) for k in range(count + 1)]
    k0 = next((k for k, p in enumerate(pts) if structure.off_section(p, st, line) > 0.0), len(pts) - 1)  # out of its own timber's section
    lo, hi = (k0 - 1) / count if k0 else 0.0, k0 / count
    for _ in range(30 if k0 else 0):  # where it leaves the surface, found by halving between the two samples either side
        mid = (lo + hi) / 2.0
        lo, hi = (mid, hi) if structure.off_section(tuple(p + (q - p) * mid for p, q in zip(a, b)), st, line) <= 0.0 else (lo, mid)
    start = tuple(p + (q - p) * hi for p, q in zip(a, b))
    return pts[k0:], start, math.dist(start, b)


def _tie_hits(s: Structure, tie: dict, point, lines: dict, stems: dict, cable_runs: dict) -> list:
    """What a tie's run passes through on its way to its point: each (what, kind, how far from the timber's surface, how far inside in mm)."""
    TIE_WORK["runs"] += 1
    own = lines[tie["line"]]
    pts, start, _ = _tie_run(s, tie, own, point)
    if len(pts) < 2:
        return []
    along = [math.dist(start, p) for p in pts]
    stretches = _point_stretches(pts)
    box = _box(pts)
    hits = []
    for lid, line in lines.items():
        if lid == tie["line"]:
            continue
        sampled = _line_stretches(line, STEP_M)
        if _boxes_apart(box, _line_box(line.path, line.width, line.depth)) >= sampled[2]:
            continue
        deepest, i = _into_line(pts, line, STEP_M, -TOUCH_M + 1e-9, sampled, stretches)
        if i is not None and deepest > TOUCH_M:
            hits.append((lid, "timber", along[i], deepest * 1000.0))
    for mid, (srun, size, _) in stems.items():
        within = size / 2000.0 - TOUCH_M
        st_stretches = _run_stretches(srun)
        worst = None
        for k in _near_points(stretches, st_stretches, within):
            dist, _, _ = _nearest_within(pts[k], st_stretches, within)
            into = size / 2000.0 - dist
            if into > TOUCH_M and (worst is None or into > worst[1]):
                worst = (k, into)
        if worst is not None:
            hits.append((mid, "stem", along[worst[0]], worst[1] * 1000.0))
    for cid, (crun, diameter) in cable_runs.items():
        within = diameter / 2000.0 - TOUCH_M
        c_stretches = _run_stretches(crun)
        worst = None
        for k in _near_points(stretches, c_stretches, within):
            dist, _, _ = _nearest_within(pts[k], c_stretches, within)
            into = diameter / 2000.0 - dist
            if into > TOUCH_M and (worst is None or into > worst[1]):
                worst = (k, into)
        if worst is not None:
            hits.append((cid, "cable", along[worst[0]], worst[1] * 1000.0))
    return sorted(hits, key=lambda h: h[2])


def _clear_point(s: Structure, tie: dict, block: dict, point, lines, stems, cable_runs):
    """The nearest place on the face of the block the tie lands on, within TIE_SEARCH_M of `point`, whose run is clear: (point, how far it moved) or None."""
    local, site, (hu, hv), low, top, _ = _block_frame(s, block)
    _, _, on = _on_block(s, block, point)
    q = local(on)
    face = [k for k, (val, half) in enumerate(((q[0], hu), (q[1], hv))) if abs(abs(val) - half) < 1e-9]
    steps = int(TIE_SEARCH_M / TIE_SEARCH_STEP_M)
    tries = []
    for i in range(-steps, steps + 1):
        for j in range(-steps, steps + 1):
            if (i, j) == (0, 0):
                continue
            if face and face[0] == 0:
                c = (q[0], q[1] + i * TIE_SEARCH_STEP_M, q[2] + j * TIE_SEARCH_STEP_M)
                ok = abs(c[1]) <= hv and low <= c[2] <= top
            elif face:
                c = (q[0] + i * TIE_SEARCH_STEP_M, q[1], q[2] + j * TIE_SEARCH_STEP_M)
                ok = abs(c[0]) <= hu and low <= c[2] <= top
            else:  # on its top
                c = (q[0] + i * TIE_SEARCH_STEP_M, q[1] + j * TIE_SEARCH_STEP_M, q[2])
                ok = abs(c[0]) <= hu and abs(c[1]) <= hv
            if ok:
                tries.append((math.dist(c, q), c))
    for d, c in sorted(tries):
        p = [round(x, 4) + 0.0 for x in site(c)]
        if not _tie_hits(s, tie, p, lines, stems, cable_runs):
            return p, d
    return None


def _ties_check(s: Structure, folder, worked: dict, tried: bool = True) -> tuple[list, list]:
    """room.ties: does each tie run clear to its neighbour, and land on it? A measure of each tie's length and its angle from square to the block's face."""
    ties = [t for t in getattr(s, "ties", None) or [] if isinstance(t, dict) and isinstance(t.get("id"), str)]
    if not ties:
        return [], []
    lines = {m.id: structure.as_filed(m) for m in s.lines}
    blocks = {b.get("id"): b for b in s.blocks if isinstance(b, dict)}
    stems = {}  # each stem at the thickest it is in any year: the thickness asked of it, or its stock's
    for mid, member in worked["members"].items():
        size = max([d for d in (_diameter(member), structure.stock_diameter_mm(s, member)) if d] or [0.0])
        if size <= 0.0:
            continue
        try:
            stems[mid] = (_stem_run(s, member, size, lines), size, member.get("along"))
        except StructureError:
            continue
    cable_runs = {}
    for cable in s.cables:
        if not isinstance(cable, dict) or not isinstance(cable.get("diameter_mm"), (int, float)):
            continue
        try:
            pts = structure.cable_points(s, cable, STEP_M)
        except StructureError:
            continue
        run, d = [], 0.0
        for k, p in enumerate(pts):
            d += math.dist(pts[k - 1], p) if k else 0.0
            run.append((d, p))
        cable_runs[cable["id"]] = (run, cable["diameter_mm"])
    counts = {word: 0 for word in N.SAYS}
    notes = []
    for tie in ties:
        block, point = blocks.get(tie.get("to")), tie.get("point")
        if tie.get("line") not in lines or block is None or not (isinstance(point, list) and len(point) == 3) or not isinstance(tie.get("at_m"), (int, float)):
            counts["unknown"] += 1
            notes.append(_short(N.note(TIES, tie["id"], "unknown", f"{tie['id']} does not hold together (its line, its block, where on each), so nothing can be said of its run.", phase=None), "a tie that does not hold together"))
            continue
        off, normal, on = _on_block(s, block, point)
        line = lines[tie["line"]]
        _, start, length = _tie_run(s, tie, line, point)
        way = tuple((q - p) / max(length, 1e-9) for p, q in zip(start, point))
        angle = math.degrees(math.acos(min(1.0, abs(sum(a * b for a, b in zip(way, normal))))))
        figures = {"length_m": round(length, 3), "angle_deg": round(angle, 1), "off_block_mm": round(off * 1000.0, 1)}
        command_of = lambda p: (f"python -m bower.table tie {folder} {tie['id']} {tie['line']}@{tie['at_m']:g} --to={tie['to']} --at={p[0]:g},{p[1]:g},{p[2]:g}"
                                f" --holds={tie.get('holds') or 'pin'}")
        measure = N.note(TIES, [tie["id"], tie["line"], tie["to"]], "fine",
                         f"{tie['id']} runs {length:.2f} m from {tie['line']}'s surface to {tie['to']}, {angle:.0f} degrees from square to {tie['to']}'s face"
                         + (" (far from square, it pulls along the face as much as off it)" if angle >= 45.0 else "") + ".", figures)
        measure["measure"] = True
        measure["at"] = [round(c, 4) + 0.0 for c in point]
        notes.append(measure)
        if off > TIE_ON_FACE_M:
            counts["no"] += 1
            moves = []
            if tried:
                p = [round(c, 4) + 0.0 for c in on]
                if not _tie_hits(s, tie, p, lines, stems, cable_runs):
                    moves.append({"do": "tie", "tie": tie["id"], "point": p, "command": command_of(p),
                                  "words": f"Land it on {tie['to']}'s nearest face, {_mm_words(off)} from where it is: its run is then clear, tried. {command_of(p)}"})
                else:
                    moves.append({"words": f"Land it on {tie['to']}'s face; the nearest place on it, {_mm_words(off)} away, has a run that is not clear."})
            else:
                moves.append({"words": LOOK_TRIES})
            note = _short(N.note(TIES, [tie["id"], tie["line"], tie["to"]], "no",
                          f"{tie['id']}'s point is {_mm_words(off)} off {tie['to']}'s nearest face, so it does not land on it: a tie lands within {_mm_words(TIE_ON_FACE_M)} of a face (this tool's own figure).", figures, moves=moves), "a tie that misses its block")
            note["at"] = measure["at"]
            notes.append(note)
            continue
        hits = _tie_hits(s, tie, point, lines, stems, cable_runs)
        if not hits:
            counts["fine"] += 1
            continue
        counts["no"] += 1
        said = "; and ".join(f"{'the stem ' if kind == 'stem' else 'the cable ' if kind == 'cable' else ''}{what}, {at:.2f} m out from {tie['line']}, {into:.0f} mm inside it" for what, kind, at, into in hits)
        moves = []
        if tried:
            found = _clear_point(s, tie, block, point, lines, stems, cable_runs)
            if found is not None:
                p, moved = found
                moves.append({"do": "tie", "tie": tie["id"], "point": p, "command": command_of(p),
                              "words": f"Land it {_mm_words(moved)} over on {tie['to']}'s face, at ({p[0]:g}, {p[1]:g}, {p[2]:g}): its run is then clear, tried. {command_of(p)}"})
            else:
                moves.append({"words": f"No place on {tie['to']}'s face within {TIE_SEARCH_M:g} m of where it lands gives a clear run, tried: tie it from another place on {tie['line']}, or move what is in the way."})
        else:
            moves.append({"words": LOOK_TRIES})
        note = _short(N.note(TIES, [tie["id"], *dict.fromkeys(h[0] for h in hits)], "no", f"{tie['id']}, from {tie['line']} to {tie['to']}, runs through {said}.",
                      {**figures, "runs_through": [{"what": w, "kind": k, "out_m": round(a, 3), "into_mm": round(i, 1)} for w, k, a, i in hits]}, moves=moves), "a tie runs through something in its way")
        note["at"] = measure["at"]
        notes.append(note)
    return [{"id": TIES, "asks": TIES_ASK, "book": None, "ties": counts}], notes


# --- containers: is there room for each, in the years it hangs there; routes: does each conduit run where it says -------

CONTAINERS = "room.containers"
CONTAINERS_ASK = "Is there room for each container, in the years it hangs there?"
ROUTES = "room.routes"
ROUTES_ASK = "Does each conduit run where it says, and reach what it serves?"
SERVE_M = 0.3  # a plant's cable or line, or a conduit's end, further than this from its container is too far. This tool's own figure
INTO_M = 0.005  # into a container's box by no more than this is not said to come in: the drawing is not that exact. This tool's own figure
BOX_STEP_M = 0.05  # how finely things near a container are sampled
SLIDE_MOST_M = 1.0  # how far along its timber, either way, a container is tried moved to find it room
SLIDE_STEP_M = 0.1
CONTAINER_WORK = {"boxes": 0}  # container boxes measured against what is near: read by the tests, which count work, never time
FOLLOW_ON_M = 0.05  # two stretches of a conduit follow on where their ends are no further apart than the two timbers' half sections and this. This tool's own figure
AS_WORDS = {"channel": "a channel cut in the face", "bore": "a hole bored through the timber", "clipped": "a pipe clipped to the face"}


def _unit(v):
    n = math.sqrt(sum(c * c for c in v))
    return tuple(c / n for c in v) if n > 1e-12 else None


def _cross3(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def container_size(c: dict) -> tuple:
    """A container's box, (long, deep, tall) in metres, and whether it was given: where `size_mm` is not, a box of its volume as deep as it is tall and twice as long (this tool's choice)."""
    size = c.get("size_mm")
    if isinstance(size, (list, tuple)) and len(size) == 3 and all(isinstance(x, (int, float)) and x > 0 for x in size):
        return tuple(x / 1000.0 for x in size), True
    litres = c.get("volume_l")
    if not isinstance(litres, (int, float)) or litres <= 0:
        return None, False
    side = (litres / 1000.0 / 2.0) ** (1.0 / 3.0)
    return (2.0 * side, side, side), False


def _face_point(s: Structure, line_id: str, at_m: float, side: str):
    """Where a face of a timber is at a station, and its outward way: (point on the face, normal, the station)."""
    m = structure.as_filed(next(x for x in s.lines if x.id == line_id))
    st = m.path.station_at(min(max(at_m, 0.0), m.path.length))
    axis, sign = structure.SIDES[side]
    way = st.width_axis if axis == "width" else st.depth_axis
    half = (m.width if axis == "width" else m.depth) / 2.0
    n = tuple(sign * c for c in way)
    return tuple(p + q * half for p, q in zip(st.point, n)), n, st


def _faced(s: Structure, c: dict, members: dict) -> tuple:
    """A container hung on a line with no face given (an older file: the table's `container` move now writes the face clear_face chooses), judged on the first of the four faces
    where its box is clear (the first of them where none is), and the words that say so."""
    on = c.get("on")
    if not (isinstance(on, dict) and "line" in on and on.get("side") is None and isinstance(on.get("at_m"), (int, float)) and on["line"] in {x.id for x in s.lines}):
        return c, ""
    phases = _years_of(s, c)
    for side in structure.SIDES:
        there = {**c, "on": {**on, "side": side}}
        box = container_box(s, there)
        if box is not None and not _box_hits(s, there, box, phases, members):
            return there, f" (no face given in the file: judged on its {side} face, the first of the four where it is clear)"
    side = next(iter(structure.SIDES))
    return {**c, "on": {**on, "side": side}}, f" (no face given in the file: judged on its {side} face; it is clear on none of the four)"


def _members_of(s: Structure) -> dict:
    """The living members by id, as room.containers reads them for what may come into a box."""
    return {m["id"]: m for m in s.living_members if isinstance(m, dict) and isinstance(m.get("id"), str)}


def clear_face(s: Structure, line: str, at_m: float, volume_l=None, size_mm=None, from_phase=None, until=None) -> tuple:
    """Which face of `line` a container hung `at_m` along it may go on: the first of the four faces (structure.SIDES, in order) where its box is clear in every year it hangs,
    by the same test room.containers judges it by: (face or None, words saying which it took, or why none). For the table's `container` move given no --side, which writes the face."""
    c = {"id": "?", "on": {"line": line, "at_m": at_m}, **{k: v for k, v in (("volume_l", volume_l), ("size_mm", size_mm), ("from", from_phase), ("until", until)) if v is not None}}
    if line not in {x.id for x in s.lines}:
        return None, f"There is no timber {line}."
    if container_box(s, {**c, "on": {**c["on"], "side": next(iter(structure.SIDES))}}) is None:
        return None, f"No face can be chosen: the container has {container_missing(s, {**c, 'on': {**c['on'], 'side': next(iter(structure.SIDES))}})}."
    there, words = _faced(s, c, _members_of(s))
    side = there["on"]["side"]
    if "clear on none" in words:
        return None, f"Its box is clear on none of {line}'s four faces, {at_m:g} m along it, in the years it hangs: hang it elsewhere, or make it smaller."
    return side, f"Hung on {line}'s {side} face, the first of its four faces where the box is clear in every year it hangs (tried in the order {', '.join(structure.SIDES)})."


def container_missing(s: Structure, c: dict) -> str:
    """The one thing a container lacks that keeps its box from being worked out, in words."""
    on = c.get("on")
    if not isinstance(on, dict) or not ("line" in on or "block" in on):
        return "nothing that says what it hangs on (on: a line and how far along it, or a block and a point)"
    if "line" in on:
        if on["line"] not in {x.id for x in s.lines}:
            return f"a line to hang on, {on['line']!r}, that is not a line of this structure"
        if not isinstance(on.get("at_m"), (int, float)):
            return f"no distance along {on['line']} (at_m)"
        if on.get("side") is not None and on["side"] not in structure.SIDES:
            return f"a face, {on['side']!r}, that is none of {', '.join(structure.SIDES)}"
    else:
        if on["block"] not in {b.get("id") for b in s.blocks if isinstance(b, dict)}:
            return f"a block to hang on, {on['block']!r}, that is not a block of this structure"
        if not (isinstance(on.get("point"), (list, tuple)) and len(on["point"]) == 3):
            return f"no point on {on['block']} (point: x, y, z)"
    if container_size(c)[0] is None:
        return "no volume (volume_l) and no size (size_mm)"
    return "a place on what it hangs on that cannot be worked out"


def container_box(s: Structure, c: dict) -> dict | None:
    """A container's box where it hangs: {centre, axes (long, deep, up), half, sits}. Its back against the face it is on, its middle at the station's height; on a face that looks up or down it
    sits on it. None where it does not hold together."""
    size, _ = container_size(c)
    on = c.get("on") if isinstance(c.get("on"), dict) else {}
    if size is None:
        return None
    try:
        if "line" in on:
            p, n, st = _face_point(s, on["line"], float(on["at_m"]), on["side"])
            along = st.tangent
        elif "block" in on:
            block = next(b for b in s.blocks if isinstance(b, dict) and b.get("id") == on["block"])
            _, n, p = _on_block(s, block, on["point"])
            along = (1.0, 0.0, 0.0)
        else:
            return None
    except (StopIteration, KeyError, TypeError, ValueError, StructureError):
        return None
    up = (0.0, 0.0, 1.0)
    flat = _unit((n[0], n[1], 0.0))
    if flat is None or abs(n[2]) > 0.7:  # a face that looks up (or down): it sits on it
        long_ = _unit((along[0], along[1], 0.0)) or (1.0, 0.0, 0.0)
        deep = _cross3(up, long_)
        z = 1.0 if n[2] > 0 else -1.0
        centre = tuple(a + b for a, b in zip(p, (0.0, 0.0, z * size[2] / 2.0)))
        return {"centre": centre, "axes": (long_, deep, up), "half": (size[0] / 2.0, size[1] / 2.0, size[2] / 2.0), "sits": True}
    deep = flat
    long_ = _cross3(up, deep)
    centre = tuple(a + b * size[1] / 2.0 for a, b in zip(p, deep))
    return {"centre": centre, "axes": (long_, deep, up), "half": (size[0] / 2.0, size[1] / 2.0, size[2] / 2.0), "sits": False}


def _box_into(box: dict, p, r: float = 0.0) -> float:
    """How far a point (or a ball of radius r about it) is inside a container's box: below nothing where it is outside."""
    d = tuple(a - b for a, b in zip(p, box["centre"]))
    return min(h + r - abs(sum(x * y for x, y in zip(d, ax))) for h, ax in zip(box["half"], box["axes"]))


def _box_distance(box: dict, p) -> float:
    """How far a point is from a container's box (nothing where it is in it)."""
    d = tuple(a - b for a, b in zip(p, box["centre"]))
    return math.sqrt(sum(max(0.0, abs(sum(x * y for x, y in zip(d, ax))) - h) ** 2 for h, ax in zip(box["half"], box["axes"])))


def _box_points(box: dict, k: int = 4) -> list:
    """Points over a container's box, its corners among them: k + 1 a side."""
    out = []
    for i in range(k + 1):
        for j in range(k + 1):
            for m in range(k + 1):
                f = (2.0 * i / k - 1.0, 2.0 * j / k - 1.0, 2.0 * m / k - 1.0)
                out.append(tuple(box["centre"][c] + sum(f[a] * box["half"][a] * box["axes"][a][c] for a in range(3)) for c in range(3)))
    return out


def _years_of(s: Structure, c: dict) -> list:
    """The phases a container hangs in: from its `from` to before its `until` (all where neither is said)."""
    years = structure.phase_years(s)
    lo, hi = years.get(c.get("from"), -math.inf), years.get(c.get("until"), math.inf)
    return [p for p, y in sorted(years.items(), key=lambda kv: kv[1]) if lo <= y < hi]


def _things_near(s: Structure, c: dict, box: dict, phases: list, worked_members: dict) -> list:
    """What might come into a container's box in the years it hangs: each (what, kind, [(point, radius)]), sampled near the box only. A stem at its thickest in those years."""
    reach = math.sqrt(sum(h * h for h in box["half"])) + 0.5
    near = lambda p: math.dist(p, box["centre"]) <= reach  # noqa: E731
    on = c.get("on") or {}
    years = structure.phase_years(s)
    out = []
    for m in s.lines:
        if phases and not any(_there(s, m.id, ph) for ph in phases):
            continue
        line = structure.as_filed(m)
        pts = []
        for st in line.path.stations(BOX_STEP_M):
            if not near(st.point):
                continue
            for fw in (-1.0, 0.0, 1.0):
                for fd in (-1.0, 0.0, 1.0):
                    pts.append((tuple(q + fw * w * line.width / 2.0 + fd * d * line.depth / 2.0 for q, w, d in zip(st.point, st.width_axis, st.depth_axis)), 0.0))
        if pts:
            out.append((m.id, "own timber" if m.id == on.get("line") else "timber", pts))
    for cable in s.cables:
        if not isinstance(cable, dict):
            continue
        try:
            pts = [(tuple(p), (cable.get("diameter_mm") or 0.0) / 2000.0) for p in structure.cable_points(s, cable, BOX_STEP_M) if near(p)]
        except (StructureError, KeyError, TypeError, ValueError):
            continue
        if pts:
            out.append((cable["id"], "cable", pts))
    for mid, member in worked_members.items():
        asked, stock = _diameter(member), structure.stock_diameter_mm(s, member)
        by = member["counts"].get("by") if isinstance(member.get("counts"), dict) else None
        grown = asked is not None and (not phases or by not in years or any(years[ph] >= years[by] for ph in phases) or c.get("until") is None)
        d = asked if grown else (stock or asked)
        if not d:
            continue
        try:
            pts = [(tuple(p), d / 2000.0) for _, p, _ in structure.stem_points(s, member, d, BOX_STEP_M) if near(p)]
        except (StructureError, KeyError, TypeError, ValueError):
            continue
        if pts:
            out.append((mid, "stem", pts))
    lines = {m.id: structure.as_filed(m) for m in s.lines}
    for tie in getattr(s, "ties", None) or []:
        if isinstance(tie, dict) and tie.get("line") in lines and isinstance(tie.get("point"), list):
            try:
                run, _, _ = _tie_run(s, tie, lines[tie["line"]], tie["point"])
            except (KeyError, TypeError, ValueError):
                continue
            pts = [(p, 0.0) for p in run if near(p)]
            if pts:
                out.append((tie["id"], "tie", pts))
    return out


def _box_hits(s: Structure, c: dict, box: dict, phases: list, members: dict) -> list:
    """What comes into a container's box, deepest first: each (what, kind, how far in, mm). Its own timber, and the block it is on, only where they come in past touching it."""
    CONTAINER_WORK["boxes"] += 1
    hits = []
    for what, kind, pts in _things_near(s, c, box, phases, members):
        deepest = max(_box_into(box, p, r) for p, r in pts)
        if deepest > INTO_M:
            hits.append((what, "timber" if kind == "own timber" else kind, deepest * 1000.0))
    on = c.get("on") or {}
    corners = _box_points(box, 4)
    for block in s.blocks:
        if not isinstance(block, dict) or not all(k in block for k in ("at", "size")):
            continue
        try:
            local, _, (hu, hv), low, top, _ = _block_frame(s, block)
        except (KeyError, TypeError, ValueError, StructureError):
            continue
        deepest = 0.0
        for p in corners:
            u, v, z = local(p)
            deepest = max(deepest, min(hu - abs(u), hv - abs(v), z - low, top - z))
        if deepest > INTO_M:
            hits.append((block.get("id"), "block", deepest * 1000.0))
    try:
        from . import places as P
        for place in s.places:
            if isinstance(place, dict) and "at" in place and "size" in place:
                frame = P._frame(s, place)
                deepest = max(P._into(frame, p) for p in corners)
                if deepest > INTO_M:
                    hits.append((place.get("id"), "place", deepest * 1000.0))
    except (ImportError, StructureError, KeyError, TypeError, ValueError):
        pass
    return sorted(hits, key=lambda h: -h[2])


def _container_command(folder, c: dict, on: dict) -> str | None:
    """The table's command to hang a container where `on` says, all else it states given again as it is; None where the table has no such move."""
    if not meetings._table_has("container"):
        return None
    where = f"{on['line']}@{on['at_m']:g} --side={on['side']}" if "line" in on else f"--on-block={on['block']} --at={','.join(f'{x:g}' for x in on['point'])}"
    kept = [f"--volume={c['volume_l']:g}"]
    if isinstance(c.get("size_mm"), (list, tuple)):
        kept.append("--size=" + "x".join(f"{x:g}" for x in c["size_mm"]))
    kept += [f"--{flag}={c[key]}" for flag, key in (("from", "from"), ("until", "until"), ("until-bond", "until_bond")) if c.get(key) is not None]
    return f"python -m bower.table container {folder} {c['id']} {where} " + " ".join(kept)


def _container_room(s: Structure, folder, c: dict, phases: list, members: dict) -> dict | None:
    """The nearest place on the timber a container hangs on where its box is clear: another face at its station, then a station along any face. A move, or None."""
    on = c.get("on") or {}
    if "line" not in on:
        return None
    line = structure.as_filed(next(x for x in s.lines if x.id == on["line"]))
    tries = [(0.0, side, on["at_m"]) for side in structure.SIDES if side != on.get("side")]
    k = 1
    while k * SLIDE_STEP_M <= SLIDE_MOST_M + 1e-9:
        for sign in (-1.0, 1.0):
            at = on["at_m"] + sign * k * SLIDE_STEP_M
            if 0.0 <= at <= line.path.length:
                tries += [(k * SLIDE_STEP_M, side, round(at, 4)) for side in structure.SIDES]
        k += 1
    for moved, side, at in tries:
        there = {**on, "side": side, "at_m": at}
        box = container_box(s, {**c, "on": there})
        if box is None or _box_hits(s, {**c, "on": there}, box, phases, members):
            continue
        how = f"on its {side} face" + (f", {_mm_words(moved)} {'up' if at > on['at_m'] else 'down'} {on['line']}" if moved else ", where it is along it")
        command = _container_command(folder, c, there)
        move = {"do": "container", "container": c["id"], "on": there, "words": f"Hang it {how}: its box is then clear in every year it hangs, tried." + (f" {command}" if command else " (The table cannot yet move a container: change its `on` by hand.)")}
        if command:
            move["command"] = command
        return move
    return None


def _containers_check(s: Structure, folder, worked: dict, tried: bool = True) -> tuple[list, list]:
    """room.containers: is there room for each container, in the years it hangs there? And is its plant's cable or line near enough to it? A measure of how high each hangs."""
    containers = [c for c in getattr(s, "containers", None) or [] if isinstance(c, dict) and isinstance(c.get("id"), str)]
    if not containers:
        return [], []
    level = s.site.get("ground", {}).get("level_m", 0.0) if isinstance(s.site, dict) and isinstance(s.site.get("ground"), dict) else 0.0
    counts = {word: 0 for word in N.SAYS}
    notes = []
    for c in containers:
        c, faced = _faced(s, c, worked["members"])
        box = container_box(s, c)
        if box is None:
            counts["unknown"] += 1
            notes.append(_short(N.note(CONTAINERS, c["id"], "unknown", f"{c['id']} has {container_missing(s, c)}, so nothing can be said of its room."), "a container that does not hold together"))
            continue
        _, given = container_size(c)
        phases = _years_of(s, c)
        bottom, top = box["centre"][2] - box["half"][2] - level, box["centre"][2] + box["half"][2] - level
        sized = "" if given else f" (no size given: taken as a box of its {c['volume_l']:g} l, as deep as it is tall and twice as long, this tool's choice)"
        if faced:
            sized += faced
        figures = {"bottom_m": round(bottom, 3), "top_m": round(top, 3), "size_m": [round(2 * h, 3) for h in box["half"]], "size_given": given, "phases": phases}
        measure = N.note(CONTAINERS, c["id"], "fine", f"{c['id']} hangs from {bottom:.2f} m to {top:.2f} m above the ground{sized}.", figures)
        measure["measure"] = True
        measure["at"] = [round(x, 4) + 0.0 for x in box["centre"]]
        notes.append(measure)
        hits = _box_hits(s, c, box, phases, worked["members"])
        said_no = False
        if hits:
            said_no = True
            said = "; ".join(f"{'the place ' if k == 'place' else 'the block ' if k == 'block' else 'the stem ' if k == 'stem' else 'the cable ' if k == 'cable' else 'the tie ' if k == 'tie' else ''}{w}, {into:.0f} mm in"
                             + (" (below the place's headroom)" if k == "place" else "") for w, k, into in hits)
            moves = []
            if tried:
                found = _container_room(s, folder, c, phases, worked["members"])
                moves.append(found or {"words": f"No other face of its timber, nor any station within {SLIDE_MOST_M:g} m along it, gives it room, tried: hang it elsewhere, or make it smaller."})
            else:
                moves.append({"words": LOOK_TRIES})
            short = "a container over a place, below its headroom" if all(h[1] == "place" for h in hits) else "something comes into a container's box"
            note = _short(N.note(CONTAINERS, [c["id"], *dict.fromkeys(h[0] for h in hits)], "no", f"{c['id']}'s box, in the years it hangs, has in it: {said}.",
                                 {**figures, "in_it": [{"what": w, "kind": k, "into_mm": round(i, 1)} for w, k, i in hits]}, moves=moves), short)
            note["at"] = measure["at"]
            notes.append(note)
        for plant in s.plants:  # the plant it holds: its cable or line within reach of the box
            if not (isinstance(plant, dict) and plant.get("bed") == c["id"]):
                continue
            far = []
            for step in (plant.get("climbs") or [])[:1]:
                pts = []
                cable = next((x for x in s.cables if isinstance(x, dict) and x.get("id") == step), None)
                try:
                    if cable is not None:
                        pts = structure.cable_points(s, cable, BOX_STEP_M)
                    elif step in {x.id for x in s.lines}:
                        pts = [st.point for st in structure.as_filed(next(x for x in s.lines if x.id == step)).path.stations(BOX_STEP_M)]
                except (StructureError, KeyError, TypeError, ValueError):
                    pts = []
                if pts:
                    d = min(_box_distance(box, p) for p in pts)
                    if d > SERVE_M:
                        far.append((step, d))
            for member in s.living_members:
                if isinstance(member, dict) and member.get("plant") == plant.get("id") and member.get("after") is None:
                    try:
                        start = structure.stem_points(s, member, None, BOX_STEP_M)[0][1]
                    except (StructureError, KeyError, TypeError, ValueError, IndexError):
                        continue
                    d = _box_distance(box, start)
                    if d > SERVE_M:
                        far.append((member["id"], d))
            if far:
                said_no = True
                note = _short(N.note(CONTAINERS, [c["id"], plant["id"], *(f[0] for f in far)], "no",
                                     f"{plant['id']} grows from {c['id']}, but " + "; ".join(f"{w} starts {d:.2f} m from its box" for w, d in far)
                                     + f": the plant reaches it from no further than {SERVE_M:g} m (this tool's own figure).", {**figures, "far_m": {w: round(d, 3) for w, d in far}},
                                     moves=[{"words": f"Hang {c['id']} where {far[0][0]} starts, or run {far[0][0]} down to it."}]), "a container's plant far from what it climbs")
                note["at"] = measure["at"]
                notes.append(note)
        counts["no" if said_no else "fine"] += 1
    return [{"id": CONTAINERS, "asks": CONTAINERS_ASK, "book": None, "containers": counts}], notes


def _stretch_points(s: Structure, stretch: dict, step: float = 0.01) -> list:
    """A conduit's stretch, every `step`: points on its face (on the centre line for a bore), each (along, point, station)."""
    m = structure.as_filed(next(x for x in s.lines if x.id == stretch["line"]))
    a, b = float(stretch.get("from_m") or 0.0), float(m.path.length if stretch.get("to_m") is None else stretch["to_m"])
    count = max(1, math.ceil(abs(b - a) / step))
    out = []
    for k in range(count + 1):
        at = a + (b - a) * k / count
        if stretch.get("as") == "bore" or stretch.get("face") not in structure.SIDES:
            st = m.path.station_at(min(max(at, 0.0), m.path.length))
            out.append((at, st.point, st))
        else:
            p, _, st = _face_point(s, stretch["line"], at, stretch["face"])
            out.append((at, p, st))
    return out


def _thing_point(s: Structure, sid: str):
    """Where a thing a conduit serves is: a container's box, a sensor's station, a bed's middle. (box or None, point or None)."""
    c = next((x for x in getattr(s, "containers", None) or [] if isinstance(x, dict) and x.get("id") == sid), None)
    if c is not None:
        return container_box(s, c), None
    sensor = next((x for x in s.sensors if isinstance(x, dict) and x.get("id") == sid), None)
    if sensor is not None and sensor.get("line") in {x.id for x in s.lines} and isinstance(sensor.get("at_m"), (int, float)):
        m = structure.as_filed(next(x for x in s.lines if x.id == sensor["line"]))
        return None, m.path.station_at(min(max(sensor["at_m"], 0.0), m.path.length)).point
    bed = next((x for x in s.beds if isinstance(x, dict) and x.get("id") == sid), None)
    if bed is not None and isinstance(bed.get("at_m"), (list, tuple)) and len(bed["at_m"]) >= 2:
        level = s.site.get("ground", {}).get("level_m", 0.0) if isinstance(s.site, dict) and isinstance(s.site.get("ground"), dict) else 0.0
        return None, (bed["at_m"][0], bed["at_m"][1], level)
    return None, None


def _routes_check(s: Structure, folder, worked: dict, tried: bool = True) -> tuple[list, list]:
    """room.routes: does each conduit run where it says, and reach what it serves? A measure of each: its length, how much is channel, bore and clipped, and the meetings it crosses."""
    routes = [r for r in getattr(s, "routes", None) or [] if isinstance(r, dict) and isinstance(r.get("id"), str)]
    if not routes:
        return [], []
    lines = {m.id: structure.as_filed(m) for m in s.lines}
    stated = [x for x in s.meetings if isinstance(x, dict) and isinstance(x.get("joins"), list) and len(x["joins"]) == 2]
    counts = {word: 0 for word in N.SAYS}
    notes = []
    for r in routes:
        along = r.get("along") if isinstance(r.get("along"), list) else []
        if not along or not all(isinstance(x, dict) and x.get("line") in lines and x.get("as") in AS_WORDS for x in along):
            counts["unknown"] += 1
            notes.append(_short(N.note(ROUTES, r["id"], "unknown", f"{r['id']} does not hold together (each stretch a line of this structure, and channel, bore or clipped), so nothing can be said of where it runs."),
                                "a conduit that does not hold together"))
            continue
        runs = [_stretch_points(s, x) for x in along]
        how = {k: 0.0 for k in AS_WORDS}
        crossed = []
        troubles = []  # each (short, words, about)
        for x, run in zip(along, runs):
            length = abs(run[-1][0] - run[0][0])
            how[x["as"]] += length
            lo, hi = sorted((run[0][0], run[-1][0]))
            for mt in stated:
                for j, other in ((mt["joins"][0], mt["joins"][1]), (mt["joins"][1], mt["joins"][0])):
                    if j.get("line") == x["line"] and isinstance(j.get("at_m"), (int, float)) and lo - 0.05 <= j["at_m"] <= hi + 0.05 and mt.get("id") not in crossed:
                        crossed.append(mt.get("id"))
            if x["as"] != "bore":  # a face another timber lies on: where it laps or binds
                n = _face_point(s, x["line"], run[0][0], x["face"])[1] if x.get("face") in structure.SIDES else None
                if n is None:
                    troubles.append(("a conduit stretch on no face", f"its stretch on {x['line']} names no face (width+, width-, depth+ or depth-)", [x["line"]]))
                    continue
                out_pts = []
                for at, p, st in run:
                    nn = _face_point(s, x["line"], at, x["face"])[1]
                    out_pts.append(tuple(a + b * 0.002 for a, b in zip(p, nn)))
                stretches = _point_stretches(out_pts)
                box = _box(out_pts)
                for lid, line in lines.items():
                    if lid == x["line"]:
                        continue
                    sampled = _line_stretches(line, STEP_M)
                    if _boxes_apart(box, _line_box(line.path, line.width, line.depth)) >= sampled[2]:
                        continue
                    deepest, i = _into_line(out_pts, line, STEP_M, -TOUCH_M + 1e-9, sampled, stretches)
                    if i is not None and deepest > -TOUCH_M:
                        mt = next((m["id"] for m in stated if {j.get("line") for j in m["joins"]} == {lid, x["line"]}), None)
                        what = next((m.get("what") for m in stated if m.get("id") == mt), None)
                        troubles.append(("a conduit runs where a timber meets", f"its {x['as']} on {x['line']}'s {x['face']} face runs where {lid} lies on that face, {run[i][0]:.2f} m along {x['line']}"
                                         + (f" ({mt}, stated {what})" if mt else ""), [x["line"], lid] + ([mt] if mt else [])))
            if x["as"] == "clipped":  # a pipe on a face where a cable or a stem runs on that face
                for cable in s.cables:
                    if isinstance(cable, dict) and cable.get("kind") == "along" and cable.get("line") == x["line"] and cable.get("side") == x.get("face"):
                        a0, a1 = cable.get("from_m") or 0.0, lines[x["line"]].path.length if cable.get("to_m") is None else cable["to_m"]
                        if min(hi, a1) > max(lo, a0):
                            troubles.append(("a clipped pipe under a cable or stem", f"its clipped pipe on {x['line']}'s {x['face']} face lies under the cable {cable['id']}, from {max(lo, a0):.2f} m to {min(hi, a1):.2f} m", [x["line"], cable["id"]]))
                for member in s.living_members:
                    if isinstance(member, dict) and member.get("along") == x["line"] and member.get("side") == x.get("face"):
                        a0, a1 = member.get("from_m") or 0.0, lines[x["line"]].path.length if member.get("to_m") is None else member["to_m"]
                        if min(hi, a1) > max(lo, a0):
                            troubles.append(("a clipped pipe under a cable or stem", f"its clipped pipe on {x['line']}'s {x['face']} face lies under the stem {member['id']}, from {max(lo, a0):.2f} m to {min(hi, a1):.2f} m", [x["line"], member["id"]]))
        for (x, run), (y, nxt) in zip(list(zip(along, runs))[:-1], list(zip(along, runs))[1:]):
            gap = math.dist(run[-1][1], nxt[0][1])
            allowed = math.hypot(lines[x["line"]].width, lines[x["line"]].depth) / 2.0 + math.hypot(lines[y["line"]].width, lines[y["line"]].depth) / 2.0 + FOLLOW_ON_M
            if gap > allowed:
                troubles.append(("a conduit's stretches do not follow on", f"its stretch on {x['line']} ends {gap:.2f} m from where the next, on {y['line']}, starts: more than the two timbers' half sections and {_mm_words(FOLLOW_ON_M)} (this tool's own figure)", [x["line"], y["line"]]))
        end = runs[-1][-1][1]
        for sid in r.get("serves") or []:
            box, p = _thing_point(s, sid)
            if box is None and p is None:
                troubles.append(("a conduit serves what is not there", f"it serves {sid}, which is no container, sensor or bed of this structure (or has no place)", [sid]))
                continue
            d = _box_distance(box, end) if box is not None else math.dist(end, p)
            if d > SERVE_M:
                troubles.append(("a conduit ends far from what it serves", f"it ends {d:.2f} m from {sid}, which it serves: more than {SERVE_M:g} m (this tool's own figure)", [sid]))
        total = sum(how.values())
        made = ", ".join(f"{v:.2f} m {k}" for k, v in how.items() if v > 0)
        figures = {"length_m": round(total, 3), **{f"{k}_m": round(v, 3) for k, v in how.items()}, "meetings_crossed": crossed}
        joints = (f"; it crosses {len(crossed)} meeting{'s' if len(crossed) != 1 else ''} ({_and(crossed)}), each a joint in the pipe there" if crossed else "; it crosses no meeting, so its pipe needs no joint at one")
        measure = N.note(ROUTES, [r["id"], *dict.fromkeys(x["line"] for x in along)], "fine", f"{r['id']} ({r.get('what') or 'a conduit'}) runs {total:.2f} m along its timbers: {made}{joints}.", figures)
        measure["measure"] = True
        measure["at"] = [round(c, 4) + 0.0 for c in runs[0][0][1]]
        notes.append(measure)
        if not troubles:
            counts["fine"] += 1
            continue
        counts["no"] += 1
        for short in dict.fromkeys(t[0] for t in troubles):
            mine = [t for t in troubles if t[0] == short]
            note = _short(N.note(ROUTES, [r["id"], *dict.fromkeys(a for t in mine for a in t[2])], "no", f"{r['id']}: " + "; ".join(t[1] for t in mine) + ".", figures,
                                 moves=[{"words": "Move the stretch to another face, or make it a bore there." if "meets" in short or "under" in short else "Restate where it runs (its stretches, or what it serves)."}]), short)
            note["at"] = measure["at"]
            notes.append(note)
    return [{"id": ROUTES, "asks": ROUTES_ASK, "book": None, "routes": counts}], notes


# --- asked about some lines only: a timber being dragged ----------------------------------------------------------------

ONLY_MARGIN_M = 1.0  # a cable, tie, container or route further than this from every line asked about is not looked at: more than any reach these checks measure within. A choice of this tool


def touching(s: Structure, lines) -> set:
    """The ids a note must name to be about some lines: the lines, the stems along them, the cables along or spanned from them, the bonds, ties, containers and routes on them."""
    lines = set(lines)
    out = set(lines)
    out |= {m["id"] for m in s.living_members if isinstance(m, dict) and m.get("along") in lines}
    for c in s.cables:
        if isinstance(c, dict) and (c.get("line") in lines or any(isinstance(e, dict) and e.get("line") in lines for e in c.get("ends") or []) or lines & set(c.get("through") or [])):
            out.add(c.get("id"))
    for b in s.bonds:
        if isinstance(b, dict) and any(isinstance(j, dict) and (j.get("line") in lines or j.get("living") in out) for j in b.get("joins") or []):
            out.add(b.get("id"))
    out |= {x.get("id") for x in getattr(s, "ties", None) or [] if isinstance(x, dict) and x.get("line") in lines}
    out |= {x.get("id") for x in getattr(s, "containers", None) or [] if isinstance(x, dict) and isinstance(x.get("on"), dict) and x["on"].get("line") in lines}
    out |= {x.get("id") for x in getattr(s, "routes", None) or [] if isinstance(x, dict) and any(isinstance(a, dict) and a.get("line") in lines for a in x.get("along") or [])}
    return out


def _only(s: Structure, folder, tried: bool, asked: set) -> tuple[list, list, dict]:
    """room.check asked about some lines only: the whole answer's notes that touch them, with the cables, ties, containers and routes too far from them to matter left unlooked at."""
    boxes = [_line_box(structure.as_filed(m).path, m.width, m.depth) for m in s.lines if m.id in asked]
    near = lambda pts: bool(pts) and any(_boxes_apart(_box(pts), b) <= ONLY_MARGIN_M for b in boxes)  # noqa: E731
    ids = touching(s, asked)
    climbed = {p.get("bed") for p in s.plants if isinstance(p, dict) and asked & set(p.get("climbs") or [])}

    def cable_near(c):
        try:
            return near(structure.cable_points(s, c, 0.1))
        except (StructureError, KeyError, TypeError, ValueError):
            return True

    def tie_near(x):
        try:
            return near([structure.as_filed(next(m for m in s.lines if m.id == x["line"])).path.station_at(float(x["at_m"])).point, tuple(x["point"])])
        except (StopIteration, KeyError, TypeError, ValueError, StructureError):
            return True

    def container_near(c):
        box = container_box(s, _faced(s, c, _members_of(s))[0])
        return True if box is None else near(_box_points(box, 1))

    def route_near(r):
        try:
            return near([p for x in r.get("along") or [] for _, p, _ in _stretch_points(s, x, 0.1)] + ([tuple(r["from"])] if r.get("from") else []))
        except (StopIteration, KeyError, TypeError, ValueError, StructureError):
            return True

    looked = replace(s, cables=[c for c in s.cables if not isinstance(c, dict) or c.get("id") in ids or cable_near(c)])
    for kind, keep in (("ties", tie_near), ("containers", lambda c: c.get("id") in climbed or container_near(c)), ("routes", route_near)):
        setattr(looked, kind, [x for x in getattr(s, kind, None) or [] if not isinstance(x, dict) or x.get("id") in ids or keep(x)])
    checks, notes, paint = check(_with_cables_for_others(s, looked), folder, tried)
    return checks, [n for n in notes if ids & set(n["about"])], paint


def _with_cables_for_others(s: Structure, looked: Structure) -> Structure:
    """The structure the part answer is worked out on: its cables cut to those near the lines only where they are the things looked at (spans), every cable kept where it is in the way of
    something else (a stem, a tie, a container, a route)."""
    out = replace(looked, cables=s.cables)
    out._span_cables = [c.get("id") for c in looked.cables if isinstance(c, dict)]
    out._whole = getattr(s, "_whole", s)  # the whole design, which the maker is asked of: what it cuts and drills is a fact of the whole, never of this part
    return out
