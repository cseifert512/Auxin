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

import math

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
    ab = tuple(y - x for x, y in zip(a, b))
    length2 = sum(v * v for v in ab)
    f = 0.0 if length2 < 1e-18 else min(1.0, max(0.0, sum((q - x) * v for q, x, v in zip(p, a, ab)) / length2))
    return math.dist(p, tuple(x + v * f for x, v in zip(a, ab))), f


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


def _into_line(points: list, line, step: float) -> tuple[float, float]:
    """How far the points come into a timber at most (below nothing where none comes in), and the index of the point where it is deepest."""
    stations = line.path.stations(step)
    chunks = [stations[i : i + 16] for i in range(0, len(stations), 15)]
    spheres = [_sphere([st.point for st in chunk]) for chunk in chunks]
    reach = math.hypot(line.width, line.depth) / 2.0 + step
    deepest, where = -math.inf, None
    for i, p in enumerate(points):
        least = math.inf
        for chunk, (centre, radius) in zip(chunks, spheres):
            if math.dist(p, centre) - radius - reach > least:
                continue
            for st in chunk:
                u = tuple(a - b for a, b in zip(p, st.point))
                past = abs(sum(x * y for x, y in zip(u, st.tangent))) - step / 2.0
                off = structure.off_section(p, st, line)
                least = min(least, off if past <= 0 else math.hypot(max(off, 0.0), past))
        if -least > deepest:
            deepest, where = -least, i
    return deepest, where


def _diameter(member: dict) -> float | None:
    counts = member.get("counts")
    d = counts.get("diameter_mm") if isinstance(counts, dict) else None
    return d if isinstance(d, (int, float)) and not isinstance(d, bool) and d > 0 else None


def _angle_deg(s: Structure, a: dict, at_a: float, b: dict, at_b: float) -> float:
    """The angle two members meet at, 0 to 90 degrees, where each is so far along."""
    ta, tb = structure._stem(s, a)[0](at_a, 0.0)[1], structure._stem(s, b)[0](at_b, 0.0)[1]
    return math.degrees(math.acos(min(1.0, abs(sum(x * y for x, y in zip(ta, tb))))))


def offered_bond(s: Structure, folder, a: dict, at_a: float, b: dict, at_b: float) -> dict:
    """A move that would bond two members where they meet: the exact command, with crossed or side_by_side chosen from the angle they meet at."""
    taken = set(structure.things(s))
    bond_id = next(f"BD.{n}" for n in range(1, 10_000) if f"BD.{n}" not in taken)
    angle = _angle_deg(s, a, at_a, b, at_b)
    how = "crossed" if angle >= SIDE_BY_SIDE_DEG else "side_by_side"
    command = f"python -m bower.table bond {folder} {bond_id} {a['id']}@{at_a:.4f} {b['id']}@{at_b:.4f} --how={how} --held=tied --bark=left"
    why = f"they meet at {angle:.0f} degrees, so crossed (side_by_side is for stems that run within {SIDE_BY_SIDE_DEG:g} degrees of each other)" if how == "crossed" else f"they run within {angle:.0f} degrees of each other, so side_by_side (crossed is for stems that meet at {SIDE_BY_SIDE_DEG:g} degrees or more)"
    words = (f"Join {a['id']} and {b['id']} where they meet, {at_a:.3f} m along {a['id']} and {at_b:.3f} m along {b['id']}: {why}. Tied with the bark left is the plainest method, and is the designer's to change. "
             f"The plan, the steps it is to climb and by which phases (--plan=held@<phase>,...,tested@<phase> with --test=), is left for the designer to give: the command is refused without it. {command} --plan=")
    return {"do": "bond", "bond": bond_id, "joins": [{"living": a["id"], "at_m": round(at_a, 4)}, {"living": b["id"], "at_m": round(at_b, 4)}], "how": how, "held_by": "tied", "bark": "left", "angle_deg": round(angle, 1), "command": command, "words": words}


def check(s: Structure, folder=None) -> tuple[list, list, dict]:
    """Every living member's room at the thickness asked of it: the check run, its notes, and no paint (a stem is not a line).

    `folder` is the working folder as it is to be named in a move's command (the structure's name where none is given).
    """
    folder = s.name if folder is None else folder
    planted = next((p for p, year in structure.phase_years(s).items() if year == 0), None)
    counts = {word: 0 for word in N.SAYS}
    notes = []
    lines = {m.id: structure.as_filed(m) for m in s.lines}
    members = {m["id"]: m for m in s.living_members if isinstance(m, dict) and isinstance(m.get("id"), str)}
    cables = {c["id"]: c for c in s.cables if isinstance(c, dict) and isinstance(c.get("id"), str)}

    runs, sizes = {}, {}
    for mid, member in members.items():
        size = _diameter(member) or structure.stock_diameter_mm(s, member) or 0.0
        try:
            runs[mid] = [(a, p) for a, p, _ in structure.stem_points(s, member, size, STEP_M)]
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

    for mid, member in members.items():
        d = _diameter(member)
        by = member.get("counts", {}).get("by") if isinstance(member.get("counts"), dict) else None
        if mid not in runs:
            counts["unknown"] += 1
            notes.append(N.note(CHECK, mid, "unknown", "Where it runs does not hold together, so nothing can be said of its room."))
            continue
        if d is None:
            counts["unknown"] += 1
            notes.append(N.note(CHECK, mid, "unknown", "Nothing says how thick it is meant to be (counts), so nothing can be said of its room.", moves=[{"words": "Give it the thickness it must reach and the phase by which (counts)."}]))
            continue
        run, r = runs[mid], d / 2000.0
        points = [p for _, p in run]
        clashes = []  # (what, where along the member, how far into it, mm, kind)
        offers = []
        for lid, line in lines.items():
            if lid == member.get("along"):
                continue
            deepest, i = _into_line(points, line, STEP_M)
            if deepest + r > TOUCH_M:
                clashes.append((lid, run[i][0], (deepest + r) * 1000.0, "line"))
        for cid, crun in cable_runs.items():
            if cid == member.get("along"):
                continue
            into = max(((cables[cid]["diameter_mm"] / 2000.0 + r - _nearest(p, crun)[0], a) for a, p in run), default=(-math.inf, 0.0))
            if into[0] > TOUCH_M:
                clashes.append((cid, into[1], into[0] * 1000.0, "cable"))
        for other, orun in runs.items():
            if other == mid:
                continue
            worst = (-math.inf, 0.0, 0.0)
            for a, p in run:
                dist, other_at = _nearest(p, orun)
                into = r + sizes[other] / 2000.0 - dist
                if into > TOUCH_M and not excused(mid, other, a, other_at) and into > worst[0]:
                    worst = (into, a, other_at)
            if worst[0] > TOUCH_M:
                clashes.append((other, worst[1], worst[0] * 1000.0, "stem"))
                if frozenset((mid, other)) not in meets:  # not bonded to each other anywhere: offer to join them where they meet
                    offers.append(offered_bond(s, folder, member, worst[1], members[other], worst[2]))
        bonded = sorted({bond_id for key, found in meets.items() if mid in key for bond_id, _, _ in found})
        if not clashes:
            counts["fine"] += 1
            where = f", and meets another stem only at {', '.join(bonded)}, where they are meant to join" if bonded else ""
            notes.append(N.note(CHECK, mid, "fine", f"There is room for it at {d:g} mm, the thickness it is to reach by {by}, all along its run{where}.", {"phase": by, "diameter_mm": d}, phase=by))
            continue
        counts["no"] += 1
        said = "; ".join(f"{what} {into:.0f} mm at {at:.2f} m along it" for what, at, into, _ in clashes)
        moves = []
        if any(kind == "line" for *_, kind in clashes) and str(member.get("side", "")).startswith("width"):
            moves.append({"do": "retrain", "living": mid, "side": "depth+", "words": LAP_MOVE})
        moves.append({"words": "Move it to another face, stand it further off (gap_m), or move what it meets; or bond it to the stem it meets where they meet."})
        moves += offers
        figures = {"phase": by, "diameter_mm": d, "meets": [{"with": what, "at_m": round(at, 3), "into_mm": round(into, 1)} for what, at, into, _ in clashes]}
        notes.append(N.note(CHECK, [mid] + [what for what, *_ in clashes], "no", f"There is no room for it at {d:g} mm, the thickness it is to reach by {by}: it would run into {said}.", figures, moves=moves, phase=by))
    checks = [{"id": CHECK, "asks": ASKS, "book": None, "stems": counts}] if members else []
    return checks, notes, {}
