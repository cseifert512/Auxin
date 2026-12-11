"""Where the timbers meet: every place two timber lines touch, cross or come near, and what each takes.

A note's identity, for every check of meetings, room, places, travel, reach and blocks: check + kind + about (sorted). `kind` is a short fixed word naming the note's own
kind of fault ("cable_runs_through_timber", "lap_cut", "fine", "measure"), made from its short name, never from a figure, so the three together name one note once in an answer
and stay the same while only its figures change. Where two of one kind are about the same things (two meetings of one pair) the second is kind.2, in the check's own order.
Match notes between two answers by these three, never by their words.

For the page, two stages for a timber being dragged:
    at_table(s, folder, only=("B5",), cures=False)   first pass: the notes that name B5 (or its copies' lines), each saying what it says and why, as in
                                                     the whole answer, with no cure tried and no meeting offered. A note whose cures are still to come
                                                     carries "cures": "not looked for yet" (CURES_KEY, CURES_NOT_YET) and only its plain moves: read it as
                                                     "not looked for yet", never as "no cure exists".
    at_table(s, folder, only=("B5",))                then the cures: the same notes with their tried moves and offers, and no "cures" key, exactly what the
                                                     whole answer gives for them. What the first pass worked out is reused (pairs searched are kept).
    Leave out `only` for the whole structure. A first pass never drops from the kept file what it did not look at.

Nothing in a structure says where two timbers meet: each line is only its curve, its section and
the way the section faces. This works it out from the solids, each line being its rectangular
section swept along its curve and turned as its facing says, and not from how far apart the
centre lines run alone.

    find(s)   every meeting, each:
        id          found.<line>+<line>.<n>, the two line ids in sorted order, n counting from 1 along
                    the first line of `between`. What is found stays worked out and is never stored
                    as design: MT. ids are the designer's stated meetings (structure.json `meetings`)
        between     the two lines, each with at_m (how far along it the meeting is: where the two
                    come closest, or where they run deepest into each other) and from_m, to_m
                    (the stretch of it the meeting covers)
        at          the point of the meeting, halfway between the two lines there [x, y, z], m
        gap_m       the clear distance between the two solids there; below nothing where they
                    pass through each other, and then how deep. Where they cross, this is
                    measured along the line square to both (through the depth of a lattice);
                    where they run together, across their sections
        angle_deg   the angle between the two lines there, 0 to 90
        over_m      the length along each line (in the order of `between`) over which they
                    overlap or touch; nothing for a meeting that is only near
        word        crossing | touching | running_together | near
        ends        any line whose end lies in the meeting (an end running into, or up to, the other)
        jointed_at  any node the two lines are drawn jointed at that lies in the meeting

    check(s)  the same in the form every check speaks (bower/notes.py), check timber.meet, set
              against what the designer states each meeting is (lap, bolted, bound, splice): a found
              meeting with one stated at its place is told as that, what it takes; one with nothing
              stated offers the join command that would state it; a stated one with nothing found
              at its place says no.
    at_table(s)  the check's answer and the meetings from one search: (checks, notes, paint, found),
              for a table that hands the meetings on to other checks.

How it is done: each line is sampled coarsely (COARSE_STEP_M) and only pieces whose bounding
spheres come within NEAR_M are looked at again, sampled finely (FINE_STEP_M), as short boxes
tested against each other face by face and edge by edge. Pieces that meet are gathered into
meetings, and each meeting is measured once where the two lines come closest.

A line is also tested against itself (a line that loops back onto itself), but its own
neighbouring stations never count: pieces of one line closer together along it than SELF_APART
section diagonals are passed over.

Every tolerance below is a choice of this tool, not a measurement of anything.

Pure Python (no bpy).
"""
from __future__ import annotations

import copy
import json
import math
import re
from dataclasses import replace

from . import notes as N
from . import structure
from .centreline import Anchor, BezierPath
from .structure import Structure, StructureError

CHECK = "timber.meet"
ASKS = "Where do the timbers meet, and what does each meeting take?"

TOUCH_M = 0.001  # two solids this close, or this far into each other, are said to touch. A choice of this tool, not a measurement
NEAR_M = 0.05  # two solids closer than this and not touching are said to be near: about a hand's thickness. A choice of this tool, not a measurement
RUNNING_DEG = 20.0  # two lines that meet at less than this angle run together; at this or more they cross. A choice of this tool
RUN_LENGTH_M = 0.2  # two lines that touch at a shallow angle along at least this length run together; along less they only touch. A choice of this tool
LAP_SPAN_SLACK = 1.5  # an overlap longer than this many times what a straight crossing at its angle would cover is said to run together, not cross. A choice of this tool
LAP_SHARE = 0.5  # the share of a crossing's depth cut from the first line, the rest from the second: half each. A choice of this tool, the designer's to change
COARSE_STEP_M = 0.1  # how far apart each line is sampled in the first, coarse look. A choice of this tool
FINE_STEP_M = 0.02  # how far apart each line is sampled where the coarse look finds something: what over_m and from_m, to_m are good to. A choice of this tool
SELF_APART = 3.0  # pieces of one line closer together along it than this many section diagonals (and NEAR_M) never meet each other. A choice of this tool
END_REACH_M = FINE_STEP_M  # a meeting that comes this close to a line's end takes in that end. A choice of this tool
BEND_SLACK_M = 0.005  # how far a line may bow off the straight within one coarse step and still be looked at closely: covers a bend down to a radius of about half a metre. A choice of this tool
PAINT_LEAST_M = 0.2  # a meeting is painted over at least this length of a line, so that it can be seen. A choice of this tool
STATED_REACH_M = 0.2  # a found meeting within this along each line of a stated one is at its place. A choice of this tool
HOW_NEAR_SEARCH_M = 0.5  # `how_near` measures two timbers with the meetings search where they come within this; further apart, by the gap between two straight pieces. A choice of this tool, for speed
NEAR_DEPTHS = 1.0  # two timbers that pass within this many of the deeper one's section depths of each other, and do not touch, are asked about (a near miss: were they meant to meet?). A choice of this tool, not a rule
PAIR_AROUND_M = 0.6  # a nudge's trial measures the two timbers only within this of the meeting. A choice of this tool, for speed
NUDGE_TRIES = 20  # how many narrowing steps a nudge is looked for in. A choice of this tool
NUDGE_TOL_M = 0.0008  # a nudge is found when what it aims at is within this: under TOUCH_M, so that two brought face to face are said to touch. A choice of this tool
NUDGE_STEP_M = 0.0002  # a nudge is not looked for finer than this. A choice of this tool
NUDGE_LEAST_MOST_M = 0.3  # the furthest a nudge offered may move an anchor, at least (or twice the two sections' diagonals, where more). A choice of this tool
BOUND_INTO_M = 0.002  # two timbers stated bound may pass into each other by this much and still lie flank to flank; more is a cut nobody has stated. A choice of this tool
BOUND_DEG = 5.0  # two timbers stated bound lie within this many degrees of each other where they are bound; more and they are not side by side. A choice of this tool
RUNS_ALONG_SIDES = 3.0  # an end in another timber over more than this many of its section's larger side runs along it: binding, not cutting back, is the cure. A choice of this tool
PIECE_M = 0.5  # how far either way of a meeting a line is taken as straight, to see whether one ends short of the other. A choice of this tool


# --- vectors ------------------------------------------------------------------------------


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _unit(a):
    n = math.sqrt(_dot(a, a))
    return None if n < 1e-9 else (a[0] / n, a[1] / n, a[2] / n)


def _dist2(a, b):
    return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2


def _angle_deg(ta, tb) -> float:
    return math.degrees(math.acos(min(1.0, abs(_dot(ta, tb)))))


# --- one line, sampled ----------------------------------------------------------------------


class _Line:
    """A timber line as this looks at it: its coarse stations, and its fine stations worked out only where asked for."""

    def __init__(self, member):
        self.id, self.member, self.path = member.id, member, member.path
        self.w, self.d, self.length = member.width, member.depth, member.path.length
        self.diag = math.hypot(self.w, self.d)
        self.coarse = self.path.stations(COARSE_STEP_M)
        self.coarse_step = self.length / max(1, len(self.coarse) - 1)
        self.n = max(1, math.ceil(self.length / FINE_STEP_M * (1 - 1e-6)))
        self.f = self.length / self.n
        self._fine = {}
        self.chunks = []
        rc = self.diag / 2.0 + self.coarse_step / 2.0
        for i in range(0, len(self.coarse), 8):
            idx = list(range(i, min(i + 8, len(self.coarse))))
            c = tuple(sum(self.coarse[k].point[j] for k in idx) / len(idx) for j in range(3))
            self.chunks.append((idx, c, max(math.dist(c, self.coarse[k].point) for k in idx) + rc))

    def fine(self, k: int):
        st = self._fine.get(k)
        if st is None:
            st = self._fine[k] = self.path.station_at(k * self.f)
        return st

    def section_extent(self, st, u) -> float:
        """Half of how far the section reaches along a direction, at a station."""
        return abs(_dot(u, st.width_axis)) * self.w / 2.0 + abs(_dot(u, st.depth_axis)) * self.d / 2.0


def _box_gap(la: _Line, sa, lb: _Line, sb, long_a: float | None = None, long_b: float | None = None) -> float:
    """How far apart two short boxes are (one fine step long unless told, each its line's section), tested on all fifteen axes.

    Above nothing it is a distance they are at least apart; at or below nothing they overlap (and the figure is then not how deep)."""
    A = (sa.tangent, sa.width_axis, sa.depth_axis)
    B = (sb.tangent, sb.width_axis, sb.depth_axis)
    ha = ((la.f if long_a is None else long_a) / 2.0, la.w / 2.0, la.d / 2.0)
    hb = ((lb.f if long_b is None else long_b) / 2.0, lb.w / 2.0, lb.d / 2.0)
    p, q = sa.point, sb.point
    t = (q[0] - p[0], q[1] - p[1], q[2] - p[2])
    R = [[a[0] * b[0] + a[1] * b[1] + a[2] * b[2] for b in B] for a in A]
    Q = [[abs(x) + 1e-12 for x in row] for row in R]
    TA = [t[0] * a[0] + t[1] * a[1] + t[2] * a[2] for a in A]
    best = -math.inf
    for i in range(3):  # the faces of the first
        sep = abs(TA[i]) - ha[i] - hb[0] * Q[i][0] - hb[1] * Q[i][1] - hb[2] * Q[i][2]
        if sep > best:
            best = sep
    for j in range(3):  # the faces of the second
        sep = abs(TA[0] * R[0][j] + TA[1] * R[1][j] + TA[2] * R[2][j]) - hb[j] - ha[0] * Q[0][j] - ha[1] * Q[1][j] - ha[2] * Q[2][j]
        if sep > best:
            best = sep
    for i in range(3):  # an edge of each
        i1, i2 = (i + 1) % 3, (i + 2) % 3
        for j in range(3):
            size2 = 1.0 - R[i][j] * R[i][j]
            if size2 < 1e-10:
                continue
            j1, j2 = (j + 1) % 3, (j + 2) % 3
            sep = (abs(TA[i2] * R[i1][j] - TA[i1] * R[i2][j]) - ha[i1] * Q[i2][j] - ha[i2] * Q[i1][j] - hb[j1] * Q[i][j2] - hb[j2] * Q[i][j1]) / math.sqrt(size2)
            if sep > best:
                best = sep
    return best


def _piece(line: _Line, s: float):
    """The line near a distance along it as a straight box: its centre, its axes, and its half sizes. Cut short where the line ends."""
    st = line.path.station_at(s)
    back, ahead = min(PIECE_M, s), min(PIECE_M, line.length - s)
    centre = tuple(p + t * (ahead - back) / 2.0 for p, t in zip(st.point, st.tangent))
    return centre, (st.tangent, st.width_axis, st.depth_axis), ((ahead + back) / 2.0, line.w / 2.0, line.d / 2.0)


def _apart(pa, pb, u) -> float:
    ext = lambda p: sum(h * abs(_dot(a, u)) for h, a in zip(p[2], p[1]))  # noqa: E731
    return abs(_dot(_sub(pb[0], pa[0]), u)) - ext(pa) - ext(pb)


def _closest(la: _Line, sa: float, lb: _Line, sb: float) -> tuple[float, float]:
    """Where two lines come closest near two distances along them, each kept on its line."""
    for _ in range(16):
        a, b = la.path.station_at(sa), lb.path.station_at(sb)
        c = _dot(a.tangent, b.tangent)
        den = 1.0 - c * c
        if den < 1e-6:
            break
        r = _sub(a.point, b.point)
        e, g = -_dot(r, a.tangent), _dot(r, b.tangent)
        u = (e + c * g) / den
        v = c * u + g
        na, nb = min(max(sa + u, 0.0), la.length), min(max(sb + v, 0.0), lb.length)
        if abs(na - sa) < 1e-7 and abs(nb - sb) < 1e-7:
            sa, sb = na, nb
            break
        sa, sb = na, nb
    return sa, sb


def _closest_held(la: _Line, sa: float, lb: _Line, sb: float) -> tuple[float, float]:
    """Where two centre lines come closest near two distances along them: each step no longer than a coarse step, and taken only where it brings them nearer, so that two lines
    side by side (where the straight-line step is long and unsure) are walked, not thrown to an end."""
    here = math.dist(la.path.station_at(sa).point, lb.path.station_at(sb).point)
    for _ in range(64):
        a, b = la.path.station_at(sa), lb.path.station_at(sb)
        c = _dot(a.tangent, b.tangent)
        r = _sub(a.point, b.point)
        e, g = -_dot(r, a.tangent), _dot(r, b.tangent)
        den = 1.0 - c * c
        u, v = ((e + c * g) / den, c * (e + c * g) / den + g) if den > 1e-9 else (e, g)
        cap = min(la.coarse_step, lb.coarse_step)
        k = max(abs(u), abs(v)) / cap
        if k > 1.0:
            u, v = u / k, v / k
        moved = False
        for f in (1.0, 0.5, 0.25, 0.125):
            na, nb = min(max(sa + u * f, 0.0), la.length), min(max(sb + v * f, 0.0), lb.length)
            d = math.dist(la.path.station_at(na).point, lb.path.station_at(nb).point)
            if d < here - 1e-9:
                sa, sb, here, moved = na, nb, d, True
                break
        if not moved:
            for da, db in ((1e-3, 0.0), (-1e-3, 0.0), (0.0, 1e-3), (0.0, -1e-3)):  # along one line alone, where the joint step does not help
                na, nb = min(max(sa + da, 0.0), la.length), min(max(sb + db, 0.0), lb.length)
                d = math.dist(la.path.station_at(na).point, lb.path.station_at(nb).point)
                if d < here - 1e-9:
                    sa, sb, here, moved = na, nb, d, True
                    break
        if not moved:
            break
    return sa, sb


# --- finding ----------------------------------------------------------------------------------


def _coarse(la: _Line, lb: _Line, same: bool, near: float, around=None) -> list:
    """The pairs of coarse stations worth a closer look: close enough that their pieces might come within `near`,
    and, of those, each station's nearest on the other line (every nearest, where a line passes by more than once)."""
    rca, rcb = la.diag / 2.0 + la.coarse_step / 2.0, lb.diag / 2.0 + lb.coarse_step / 2.0
    apart = SELF_APART * la.diag + near
    reach2 = (rca + rcb + near) ** 2
    close = {}
    chunks_a, chunks_b = la.chunks, lb.chunks
    if around is not None:  # only the chunks that come within the ball
        chunks_a = [c for c in chunks_a if math.dist(c[1], around[0]) <= c[2] + around[1]]
        chunks_b = [c for c in chunks_b if math.dist(c[1], around[0]) <= c[2] + around[1]]
    for idx_a, ca, ra in chunks_a:
        for idx_b, cb, rb in chunks_b:
            if math.dist(ca, cb) > ra + rb + near:
                continue
            for i in idx_a:
                pa, sa = la.coarse[i].point, la.coarse[i].s
                for j in idx_b:
                    if same and (j <= i or lb.coarse[j].s - sa < apart - la.coarse_step):
                        continue
                    d2 = _dist2(pa, lb.coarse[j].point)
                    if d2 <= reach2:
                        close[(i, j)] = d2
    inf = math.inf
    least = [(i, j) for (i, j), d2 in close.items()
             if (d2 <= close.get((i, j - 1), inf) and d2 <= close.get((i, j + 1), inf)) or (d2 <= close.get((i - 1, j), inf) and d2 <= close.get((i + 1, j), inf))]
    # the coarse pieces as boxes, a little longer than the step so the boxes overlap along the line, and a little slack for its bend
    long_a, long_b = la.coarse_step * 1.5, lb.coarse_step * 1.5
    return [(i, j) for i, j in least
            if _box_gap(la, la.coarse[i], lb, lb.coarse[j], long_a, long_b) <= near + BEND_SLACK_M]


def _nearest_on(line: _Line, p, k: int, skip=None) -> tuple[float, int]:
    """The fine station of a line nearest a point, walked to from station k."""
    best = _dist2(p, line.fine(k).point)
    while True:
        moved = False
        for step in (1, -1):
            m = k + step
            if 0 <= m <= line.n and (skip is None or not skip(m)):
                d2 = _dist2(p, line.fine(m).point)
                if d2 < best:
                    best, k, moved = d2, m, True
                    break
        if not moved:
            return best, k


def _candidates(la: _Line, lb: _Line, same: bool, near: float, around=None) -> set:
    """The pairs of fine stations worth testing: about each pair of coarse stations found close, each fine station of
    either line with its nearest fine station of the other."""
    out = set()
    apart = SELF_APART * la.diag + near
    ma, mb = math.ceil(la.coarse_step / (2 * la.f)) + 1, math.ceil(lb.coarse_step / (2 * lb.f)) + 1
    reach = math.sqrt(la.diag ** 2 / 4 + la.f ** 2 / 4) + math.sqrt(lb.diag ** 2 / 4 + lb.f ** 2 / 4) + near
    seen_a, seen_b = set(), set()
    for i, j in _coarse(la, lb, same, near, around):
        if around is not None and (math.dist(la.coarse[i].point, around[0]) > around[1] or math.dist(lb.coarse[j].point, around[0]) > around[1]):
            continue
        ka, kb = round(la.coarse[i].s / la.f), round(lb.coarse[j].s / lb.f)
        for x in range(max(0, ka - ma), min(la.n, ka + ma) + 1):
            if (x, kb) in seen_a:
                continue
            seen_a.add((x, kb))
            sx = x * la.f
            skip = (lambda m, sx=sx: abs(m * lb.f - sx) < apart) if same else None
            if skip and skip(kb):
                continue
            d2, y = _nearest_on(lb, la.fine(x).point, kb, skip)
            if d2 <= reach * reach:
                out.add((x, y))
        for y in range(max(0, kb - mb), min(lb.n, kb + mb) + 1):
            if (y, ka) in seen_b:
                continue
            seen_b.add((y, ka))
            sy = y * lb.f
            skip = (lambda m, sy=sy: abs(m * la.f - sy) < apart) if same else None
            if skip and skip(ka):
                continue
            d2, x = _nearest_on(la, lb.fine(y).point, ka, skip)
            if d2 <= reach * reach:
                out.add((x, y))
    return out


def _groups(pairs) -> list:
    """Pairs of fine stations gathered into meetings: those within two steps of each other on both lines are one."""
    left, out = set(pairs), []
    while left:
        seed = left.pop()
        group, todo = [seed], [seed]
        while todo:
            x, y = todo.pop()
            for dx in range(-2, 3):
                for dy in range(-2, 3):
                    q = (x + dx, y + dy)
                    if q in left:
                        left.discard(q)
                        group.append(q)
                        todo.append(q)
        out.append(group)
    return out


def _gathered(tested: dict, bridge: float) -> list:
    """Pairs gathered into meetings, as `_groups` gathers them, where only pairs within `bridge` of each other (a hand, as this tool always looked) join one meeting to the next.
    A pair further apart (a near miss) goes with the meeting it runs on from, the nearer where two reach it, or with others like it: it never makes two meetings one."""
    groups = _groups([p for p, g in tested.items() if g <= bridge])
    far = {p for p, g in tested.items() if g > bridge}
    if not far:
        return groups
    todo = [(p, n) for n, group in enumerate(groups) for p in group]
    while todo and far:  # outwards from every meeting at once, a step at a time
        nxt = []
        for (x, y), n in todo:
            for dx in range(-2, 3):
                for dy in range(-2, 3):
                    q = (x + dx, y + dy)
                    if q in far:
                        far.discard(q)
                        groups[n].append(q)
                        nxt.append((q, n))
        todo = nxt
    return groups + _groups(far)


def _span(line: _Line, ks) -> tuple[float, float]:
    return max(0.0, min(ks) * line.f - line.f / 2.0), min(line.length, max(ks) * line.f + line.f / 2.0)


def _measure(la: _Line, lb: _Line, group: dict, touch: float, near: float) -> dict | None:
    """One meeting, from the pairs of fine stations in it and how far apart each pair's boxes are."""
    pairs = list(group)
    first = min(pairs, key=lambda p: (_dist2(la.fine(p[0]).point, lb.fine(p[1]).point), group[p]))
    sa0, sb0 = la.fine(first[0]), lb.fine(first[1])
    angle = _angle_deg(sa0.tangent, sb0.tangent)
    touching = [p for p in pairs if group[p] <= touch]
    out = {}
    if angle >= RUNNING_DEG:
        at_a, at_b = _closest(la, sa0.s, lb, sb0.s)
        a, b = la.path.station_at(at_a), lb.path.station_at(at_b)
        n = _unit(_cross(a.tangent, b.tangent))
        if n is None:  # where they come closest they lie parallel, though they met at an angle elsewhere: the way across from one to the other, square to the first
            d = _sub(b.point, a.point)
            n = _unit(_sub(d, tuple(c * _dot(d, a.tangent) for c in a.tangent))) or a.depth_axis
        pa, pb = _piece(la, at_a), _piece(lb, at_b)
        gap = max(_apart(pa, pb, u) for u in (n, a.tangent, b.tangent))
        # the straight pieces are a coarse look at a curved line, and three axes do not always part two boxes that are apart: where every pair of fine
        # boxes in the meeting is apart (each tested on all fifteen axes), the timbers are apart by at least the least of those, whatever the pieces say
        apart = min(group.values())
        if apart > touch:  # below that the boxes overlap, and their figure is not how deep
            gap = max(gap, apart)
        angle = _angle_deg(a.tangent, b.tangent)
        sine = math.sin(math.radians(angle))
        across_a = _unit(_cross(n, a.tangent))
        across_b = _unit(_cross(n, b.tangent))
        wide_a, wide_b = 2 * la.section_extent(a, across_a), 2 * lb.section_extent(b, across_b)
        thick_a, thick_b = 2 * la.section_extent(a, n), 2 * lb.section_extent(b, n)
        offset = abs(_dot(_sub(b.point, a.point), n))
        lap = {"normal": [round(c, 4) for c in n], "thick_m": [round(thick_a, 4), round(thick_b, 4)], "wide_m": [round(wide_a, 4), round(wide_b, 4)],
               "slot_m": [round(wide_b / sine, 4), round(wide_a / sine, 4)], "offset_m": round(offset, 4)}
        longest = [wide_b / sine + wide_a / math.tan(math.radians(angle)) if angle < 89.999 else wide_b, wide_a / sine + wide_b / math.tan(math.radians(angle)) if angle < 89.999 else wide_a]
        out["lap"] = lap
    else:
        # running together: across the two sections at each station of the first that has the second beside it, the deepest kept
        best = None
        partner = {}
        for x, y in pairs:
            d2 = _dist2(la.fine(x).point, lb.fine(y).point)
            if x not in partner or d2 < partner[x][0]:
                partner[x] = (d2, y)
        for x, (_, y) in partner.items():
            a, b = la.fine(x), lb.fine(y)
            d = _sub(b.point, a.point)
            if abs(_dot(d, a.tangent)) > la.f:
                continue
            flat = _sub(d, tuple(c * _dot(d, a.tangent) for c in a.tangent))
            axes = [a.width_axis, a.depth_axis]
            for v in (b.width_axis, b.depth_axis):
                u = _unit(_sub(v, tuple(c * _dot(v, a.tangent) for c in a.tangent)))
                if u is not None:
                    axes.append(u)
            g = max(abs(_dot(flat, u)) - la.section_extent(a, u) - lb.section_extent(b, u) for u in axes)
            if best is None or g < best[0]:
                best = (g, a, b)
        if best is None:  # nothing beside: end to end, or nearly so
            x, y = min(pairs, key=lambda p: group[p])
            best = (group[(x, y)], la.fine(x), lb.fine(y))
        gap, a, b = best
        at_a, at_b = a.s, b.s
        angle = _angle_deg(a.tangent, b.tangent)
        longest = None
    if gap > near:
        return None
    if gap > touch:
        word, over = "near", [0.0, 0.0]
        ka, kb = [p[0] for p in pairs], [p[1] for p in pairs]
    else:
        if not touching:  # the boxes are a coarser look than the measure: take the closest pair
            touching = [first]
        ka, kb = [p[0] for p in touching], [p[1] for p in touching]
        span_a, span_b = _span(la, ka), _span(lb, kb)
        over = [span_a[1] - span_a[0], span_b[1] - span_b[0]]
        if longest is not None:
            hugging = over[0] > LAP_SPAN_SLACK * longest[0] + 2 * la.f or over[1] > LAP_SPAN_SLACK * longest[1] + 2 * lb.f
            word = "running_together" if hugging else "crossing" if gap < -touch else "touching"
        else:
            word = "running_together" if gap < -touch or max(over) >= RUN_LENGTH_M else "touching"
    span_a, span_b = _span(la, ka), _span(lb, kb)
    ends = []
    for line, span in ((la, span_a), (lb, span_b)):
        if span[0] <= END_REACH_M or span[1] >= line.length - END_REACH_M:
            ends.append(line.id)
    shared = set(la.member.nodes) & set(lb.member.nodes)
    jointed = []
    for node in sorted(shared):
        near_end = True
        for line, span in ((la, span_a), (lb, span_b)):
            nodes = line.member.nodes
            if node == nodes[0] and span[0] <= END_REACH_M:
                continue
            if node == nodes[-1] and span[1] >= line.length - END_REACH_M:
                continue
            near_end = False
        if near_end:
            jointed.append(node)
    pa, pb = la.path.station_at(at_a).point, lb.path.station_at(at_b).point
    if word != "crossing":
        out.pop("lap", None)
    if span_a[1] - span_a[0] > max(la.w, la.d):  # a stretch, not a point: where it runs along the first line
        out["from_to"] = [[round(c, 4) + 0.0 for c in la.path.station_at(x).point] for x in span_a]
    out.update({
        "between": [{"line": la.id, "at_m": round(at_a, 4), "from_m": round(span_a[0], 4), "to_m": round(span_a[1], 4)},
                    {"line": lb.id, "at_m": round(at_b, 4), "from_m": round(span_b[0], 4), "to_m": round(span_b[1], 4)}],
        "at": [round((x + y) / 2.0, 4) for x, y in zip(pa, pb)],
        "gap_m": round(gap, 4) + 0.0,
        "angle_deg": round(angle, 1),
        "over_m": [round(o, 4) for o in over],
        "word": word,
        "ends": [e for i, e in enumerate(ends) if e not in ends[:i]],
        "jointed_at": jointed,
    })
    return out


# --- when a line is there -----------------------------------------------------------------


def stay(s: Structure, line_id: str) -> tuple[int | None, int | None]:
    """The years a line is there: from (None: from the start) and until, when it is taken away (None: never).

    A line whose phases name no phase of the structure is taken to be there always; that fault is the structure's to tell."""
    stays = s.line_phases if isinstance(getattr(s, "line_phases", None), dict) else {}
    given = stays.get(line_id)
    if not isinstance(given, dict):
        return None, None
    years = structure.phase_years(s)
    first = min(years.values()) if years else None
    start, until = years.get(given.get("from")), years.get(given.get("until"))
    return (None if start is None or start == first else start), until


def window(s: Structure, line_ids) -> tuple[int | None, int | None, str | None, str | None]:
    """The years a set of lines are all there together: from, until, and the line that comes last and the one taken away first (None where there is none)."""
    start = until = came = goes = None
    for lid in dict.fromkeys(line_ids):
        a, b = stay(s, lid)
        if a is not None and (start is None or a > start):
            start, came = a, lid
        if b is not None and (until is None or b < until):
            until, goes = b, lid
    return start, until, came, goes


def together(s: Structure, a: str, b: str) -> bool:
    """Whether two lines are ever there in the same year."""
    start, until, _, _ = window(s, (a, b))
    return start is None or until is None or start < until


def while_words(s: Structure, line_ids) -> str:
    """When a set of lines are there together, as a clause ("until year 10, when P.X is taken away"), or nothing where they are there always."""
    start, until, came, goes = window(s, line_ids)
    said = ([f"from year {start}, when {came} comes"] if start is not None else []) + ([f"until year {until}, when {goes} is taken away"] if until is not None else [])
    return ", ".join(said)


# --- the memo: what was found between two lines, kept while neither changes --------------------

_LINES: dict = {}  # a line's own key -> its _Line
_PAIRS: dict = {}  # two lines' keys and the search's figures -> the meetings found between them, without ids
MEMO_MOST = 20_000


def _line_key(m) -> tuple:
    """All that what is found on a line rests on: its id, its path, its section, its nodes."""
    return (m.id, m.path, m.width, m.depth, tuple(m.nodes or ()))


def _line(m) -> _Line:
    raw = _line_key(m)
    line = _LINES.get(("raw", raw))  # as given: the filed line is worked out once for it
    if line is not None:
        return line
    filed = structure.as_filed(m)
    key = _line_key(filed)
    line = _LINES.get(key)
    if line is None:
        if len(_LINES) > MEMO_MOST:
            _LINES.clear()
        line = _LINES[key] = _Line(filed)
    _LINES[("raw", raw)] = line
    return line


def _trial_line(m) -> _Line:
    """A line of a trial structure, as `_line` gives it where it is a line already looked at; a moved one is taken as it is, not filed first (the filing rounds it to a micron, which no trial can see)."""
    raw = _line_key(m)
    line = _LINES.get(("raw", raw))
    if line is None:
        if len(_LINES) > MEMO_MOST:
            _LINES.clear()
        line = _LINES[("raw", raw)] = _Line(m)
    return line


def find(s: Structure, near_m: float = NEAR_M, touch_m: float = TOUCH_M, only=None) -> list[dict]:
    """Every place two timber lines touch, cross or come near, worked out from the solids, in the order of the lines.

    Only lines that are ever there in the same year meet. What is found between two lines is kept,
    while neither line's path, section and nodes change, so that a second look after one line has
    moved measures only the pairs with that line. With `only` (line ids), only the pairs with one of those lines are looked at."""
    lines = []
    for m in s.lines:
        try:
            lines.append(_line(m))
        except ValueError:  # a line with no facing cannot be swept: it is left out, and check says so
            continue
    keys = {id(line): _line_key(line.member) for line in lines}
    stable = {}
    found = []
    if len(_PAIRS) > MEMO_MOST:
        _PAIRS.clear()
    only = None if only is None else set(only)
    for i, la in enumerate(lines):
        for lb in lines[i:]:
            if only is not None and la.id not in only and lb.id not in only:  # asked about some lines only: the pairs with one of them
                continue
            if not together(s, la.id, lb.id):
                continue
            reach = _reach(la, lb, near_m)
            pair_key = (keys[id(la)], keys[id(lb)], reach, touch_m)
            meetings = _PAIRS.get(pair_key)
            WORK["pairs"] += 1
            if _DISK:  # on disk too: what this look uses is kept there, whether it was in hand or worked out
                if id(la) not in stable:
                    stable[id(la)] = _stable(la.member)
                if id(lb) not in stable:
                    stable[id(lb)] = _stable(lb.member)
                meetings = _kept_or("pairs", _disk_key("pair", stable[id(la)], stable[id(lb)], reach, touch_m),
                                    lambda la=la, lb=lb, reach=reach, had=meetings: had if had is not None else _searched(la, lb, reach, touch_m))
            elif meetings is None:
                meetings = _searched(la, lb, reach, touch_m)
            _PAIRS[pair_key] = meetings
            for n, m in enumerate(meetings, 1):
                found.append({"id": f"found.{'+'.join(sorted((la.id, lb.id)))}.{n}", **copy.deepcopy(m)})
    return found


WORK = {"pairs": 0, "searched": 0, "tried": 0}  # how much work the search and the trials have done in this process: pairs looked at, pairs searched afresh, nudges tried afresh. Read by the tests, which count work, never time


def _searched(la: _Line, lb: _Line, reach: float, touch_m: float) -> list:
    WORK["searched"] += 1
    return _between(la, lb, reach, touch_m)


def _reach(la: _Line, lb: _Line, near_m: float = NEAR_M) -> float:
    """How far apart two lines may pass and still be found: `near_m`, or, between two lines, the deeper one's section depth (NEAR_DEPTHS of it) where that is more. A line against itself keeps `near_m`."""
    return near_m if la is lb else max(near_m, NEAR_DEPTHS * max(la.d, lb.d))


def _between(la: _Line, lb: _Line, near_m: float, touch_m: float, around=None) -> list[dict]:
    """The meetings between two lines, in order along the first; with `around` (a point, a radius), only where both come within the radius of the point."""
    same = lb is la
    tested = {}
    pairs = _candidates(la, lb, same, near_m, around)
    if same:  # one line against itself: each pair once, and never its own neighbouring stations
        pairs = {(min(p), max(p)) for p in pairs if abs(p[0] - p[1]) * la.f >= SELF_APART * la.diag + near_m}
    for x, y in pairs:
        g = _box_gap(la, la.fine(x), lb, lb.fine(y))
        if g <= near_m:
            tested[(x, y)] = g
    meetings = []
    for group in _gathered(tested, min(near_m, NEAR_M)):
        m = _measure(la, lb, {p: tested[p] for p in group}, touch_m, near_m)
        if m is not None:
            meetings.append(m)
    meetings.sort(key=lambda m: m["between"][0]["at_m"])
    return meetings


# --- the check ----------------------------------------------------------------------------


def _mm(x: float) -> str:
    mm = x * 1000
    return f"{mm:.1f} mm" if abs(mm) < 10 else f"{mm:.0f} mm"


def _deg(x: float) -> str:
    return "under a degree" if x < 0.5 else "1 degree" if round(x) == 1 else f"{x:.0f} degrees"


def together_m(m: dict) -> float:
    """How far two timbers are found together at a meeting: the stretch they touch over, or, where they run near without touching, the stretch they run near over (the one a binding is offered over)."""
    a, b = m["between"]
    return max(m["over_m"]) or max(a["to_m"] - a["from_m"], b["to_m"] - b["from_m"])


def _say(m: dict) -> tuple[str, str, list]:
    """What one meeting says, in words, and what would change it."""
    (a, b), word = m["between"], m["word"]
    where = f"{a['at_m']:.2f} m along {a['line']} and {b['at_m']:.2f} m along {b['line']}" if a["line"] != b["line"] else f"{a['at_m']:.2f} m and {b['at_m']:.2f} m along it"
    who = f"{a['line']} and {b['line']}" if a["line"] != b["line"] else f"{a['line']} runs into itself: it"
    jointed = f" They are drawn jointed there ({', '.join(m['jointed_at'])})." if m.get("jointed_at") else ""
    if word == "crossing" and m["ends"]:
        text = (f"{who} meet at {_deg(m['angle_deg'])}, {where}, and the end of {' and of '.join(m['ends'])} is in the meeting: "
                f"they run {_mm(-m['gap_m'])} into each other there.{jointed} An end running into another timber is not a lap, and nothing says what joint is meant there.")
        return "unknown", text, [{"words": "Say what joint is meant where they meet, or stop the end short of the other timber."}]
    if word == "crossing":
        lap = m["lap"]
        depth = -m["gap_m"]
        cut_a, cut_b = LAP_SHARE * depth, (1.0 - LAP_SHARE) * depth
        (thick_a, thick_b), (slot_a, slot_b) = lap["thick_m"], lap["slot_m"]
        share = "half cut from each" if LAP_SHARE == 0.5 else f"{LAP_SHARE * 100:.0f} parts in a hundred of the depth cut from {a['line']} and the rest from {b['line']}"
        flush = "" if lap["offset_m"] <= TOUCH_M and abs(thick_a - thick_b) <= TOUCH_M else (
            f" They are not flush here: their centres are {_mm(lap['offset_m'])} apart across the lattice, and they are {_mm(thick_a)} and {_mm(thick_b)} through it.")
        text = (f"{who} cross at {_deg(m['angle_deg'])}, {where}, passing {_mm(depth)} into each other through the depth of the lattice.{flush} "
                f"For the lattice to stay flush and one layer each is notched to take the other (a lap): {share}, "
                f"{a['line']} is notched {_mm(cut_a)} deep over about {_mm(slot_a)} of its length, keeping {_mm(thick_a - cut_a)} of its {_mm(thick_a)}, "
                f"and {b['line']} is notched {_mm(cut_b)} deep over about {_mm(slot_b)}, keeping {_mm(thick_b - cut_b)} of its {_mm(thick_b)}.{jointed} "
                f"This is geometry only: nobody has asked whether what is left of each rib is enough.")
        return "costs", text, []
    if word == "running_together":
        how = f"{_mm(-m['gap_m'])} into each other" if m["gap_m"] < -TOUCH_M else "against each other"
        text = (f"{who} run together, {how}, over {max(m['over_m']):.2f} m ({a['from_m']:.2f} to {a['to_m']:.2f} m along {a['line']}, {b['from_m']:.2f} to {b['to_m']:.2f} m along {b['line']}), "
                f"at {_deg(m['angle_deg'])} to each other.{jointed} The tool cannot tell a bundle meant to be bound, or a splice, from two timbers drawn into each other.")
        end_to_end = a["line"] != b["line"] and set(m["ends"]) >= {a["line"], b["line"]} and max(m["over_m"]) < RUN_LENGTH_M
        return "unknown", text, [{"words": "Say whether they are meant to be spliced end to end here; if not, draw them apart." if end_to_end
                                  else "Say whether they are meant to be bound together here; if not, draw them apart."}]
    if word == "touching":
        text = f"{who} touch, {where}, at {_deg(m['angle_deg'])}.{jointed} Nothing says whether they are fixed to each other there or only meet."
        return "unknown", text, [{"words": "Say how they are held where they touch, or draw them apart."}]
    text = (f"{who} come within {_mm(m['gap_m'])} of each other, {where}, at {_deg(m['angle_deg'])}, without touching. "
            f"Nothing says whether a hand or a tool gets between them, to finish, fix or look after either.")
    return "unknown", text, [{"words": f"Draw them at least {_mm(NEAR_M)} apart, or bring them together and say how they are held."}]


def _way(la: _Line, at_a: float, lb: _Line, at_b: float):
    """The way across from the first line to the second where they come nearest: square to both where they cross at an angle, square to the first where they run together. A unit vector, from the first towards the second."""
    a, b = la.path.station_at(at_a), lb.path.station_at(at_b)
    d = _sub(b.point, a.point)
    if _angle_deg(a.tangent, b.tangent) >= RUNNING_DEG:
        n = _unit(_cross(a.tangent, b.tangent))
        if n is not None:
            return n if _dot(n, d) >= 0 else tuple(-c for c in n)
    flat = _unit(_sub(d, tuple(c * _dot(d, a.tangent) for c in a.tangent)))
    return flat if flat is not None else a.depth_axis


def lies(s: Structure, way) -> dict:
    """Which way a direction goes, in words: up_down (above, below, or level: above or below where it is more up or down than level, by the compass rule of the structure), and compass, the compass point of its level part (None where it is upright)."""
    size = math.sqrt(sum(c * c for c in way)) or 1.0
    up = way[2] / size
    up_down = "above" if up > structure.COMPASS_LEVEL else "below" if up < -structure.COMPASS_LEVEL else "level"
    bearing = structure.bearing_of(s, way)
    return {"up_down": up_down, "compass": None if bearing is None else structure.COMPASS[int((bearing + 22.5) // 45.0) % 8]}


def _lies_words(other: str, said: dict) -> str:
    if said["up_down"] != "level" or said["compass"] is None:
        return f"{other} {said['up_down']}"
    return f"{other} to the {said['compass']}"


def how_near(s: Structure, line_a: str, line_b: str) -> dict:
    """How near one timber comes to another, surface to surface, for the table's `parts`.

    Gives {"line": the other, "clear_m": the clear distance between the two solids where they come nearest (less than nought where they pass into each other: how far),
    "at_m": how far along the first, "other_at_m": how far along the other, "lies": which way the other lies from the first there ({"up_down": above, below or level,
    "compass": a compass point or None}), "word": what the meetings check calls it there (crossing, touching, running_together, near, or apart), "measured": "search"
    where the meetings search measured it, "boxes" where they are too far apart for that and it is the gap between two straight pieces of section, a little under the truth}."""
    lines = {x.id: x for x in s.lines}
    la, lb = _line(lines[line_a]), _line(lines[line_b])
    pairs = sorted(((i, j) for i in range(len(la.coarse)) for j in range(len(lb.coarse))), key=lambda ij: _dist2(la.coarse[ij[0]].point, lb.coarse[ij[1]].point))
    best = None
    for i, j in pairs[:8]:  # the nearest few coarse pairs, each walked down to its own nearest: a walk that would jump away (two lines nearly side by side) is held to small, downhill steps
        sa, sb = _closest_held(la, la.coarse[i].s, lb, lb.coarse[j].s)
        d = math.dist(la.path.station_at(sa).point, lb.path.station_at(sb).point)
        if best is None or d < best[0]:
            best = (d, sa, sb)
    _, sa, sb = best
    rough = _box_gap(la, la.path.station_at(sa), lb, lb.path.station_at(sb))
    out = {"line": line_b, "clear_m": round(rough, 4), "at_m": round(sa, 4), "other_at_m": round(sb, 4), "word": "apart", "measured": "boxes"}
    if la is not lb and rough <= HOW_NEAR_SEARCH_M:
        found = _between(la, lb, max(rough, 0.0) + max(la.diag, lb.diag) + NEAR_M, TOUCH_M)
        if found:
            m = min(found, key=lambda x: x["gap_m"])
            (a, b) = m["between"]
            sa, sb = a["at_m"], b["at_m"]
            out.update({"clear_m": m["gap_m"], "at_m": sa, "other_at_m": sb, "measured": "search",
                        "word": m["word"] if m["gap_m"] <= _reach(la, lb) else "apart"})
    out["lies"] = lies(s, _way(la, sa, lb, sb))
    return out


def _filled_by(s: Structure, m: dict, found: list) -> str | None:
    """A third timber that lies between two that nearly meet: one that touches, runs together with or crosses each of them, its meeting with each reaching to within the
    deeper section's depth of where the two come nearest. Its id, or None."""
    (a, b) = m["between"]
    lines = {x.id: x for x in s.lines}
    reach = _reach(_line(lines[a["line"]]), _line(lines[b["line"]]))
    meets: dict = {}
    for x in found:
        if x["word"] == "near" or x is m:
            continue
        ends = {e["line"]: e for e in x["between"]}
        for mine in (a, b):
            if mine["line"] in ends and len(ends) == 2:
                other = next(lid for lid in ends if lid != mine["line"])
                e = ends[mine["line"]]
                if e["from_m"] - reach <= mine["at_m"] <= e["to_m"] + reach:
                    meets.setdefault(other, set()).add(mine["line"])
    third = sorted(lid for lid, on in meets.items() if on == {a["line"], b["line"]})
    return third[0] if third else None


def _near_miss(s: Structure, m: dict) -> tuple[str, dict]:
    """A near miss in words, with the reach this tool asks within, and which way the second timber lies from the first: (text, figures to add)."""
    (a, b) = m["between"]
    lines = {x.id: x for x in s.lines}
    la, lb = _line(lines[a["line"]]), _line(lines[b["line"]])
    said = lies(s, _way(la, a["at_m"], lb, b["at_m"]))
    reach = _reach(la, lb)
    text = (f"{a['line']} and {b['line']} pass {_mm(m['gap_m'])} apart, {_lies_words(b['line'], said)}, {a['at_m']:.2f} m along {a['line']} and {b['at_m']:.2f} m along {b['line']}, "
            f"at {_deg(m['angle_deg'])}: did you mean them to meet? This tool asks about any two timbers that pass within the deeper one's section depth ({_mm(reach)} here) "
            f"without touching, a limit of its own choosing, not a rule.")
    return text, {"lies": said, "reach_m": round(reach, 4), "reach_is": "the deeper section's depth: a choice of this tool"}


def at_table(s: Structure, folder=None, only=None, cures: bool = True) -> tuple[list, list, dict, list]:
    """The check's answer and the meetings it rests on, from one search: (checks, notes, paint, found). `only` and `cures` are as for `check`.

    Where `folder` is a working folder, what was searched and tried there is kept on disk beside it (KEPT_FILE), each answer keyed by a hash of everything it reads, so that
    a pair of lines that has not changed is never searched again, nor a nudge tried again, and a stale answer is never served: the kept answer is the fresh one, to the figure."""
    path = _kept_path(folder)
    comp = None if only is None else set(only) | {c for lid in only for c in _copy_map(s).get(lid, ())}
    if path is None:
        found = find(s, only=comp)
        return (*check(s, found, folder, only=only, cures=cures), found)
    was = _read_kept(path)
    _DISK.clear()
    _DISK.update({"pairs": was.get("pairs", {}), "nudges": was.get("nudges", {}), "faces": was.get("faces", {}), "used": {"pairs": {}, "nudges": {}, "faces": {}}, "asked": 0})
    try:
        found = find(s, only=comp)
        out = (*check(s, found, folder, only=only, cures=cures), found)
    finally:
        used, asked = _DISK["used"], _DISK["asked"]
        _DISK.clear()
    at_table.asked = asked  # how many pairs and nudges were worked out afresh on the last look (the rest were served from what was kept): for the tests
    if only is not None or not cures:  # a part answer: what it did not look at is kept as it was, for the whole look to come, never dropped as unused
        used = {kind: {**was.get(kind, {}), **used[kind]} for kind in ("pairs", "nudges", "faces")}
    if (asked or any(set(used[kind]) != set(was.get(kind, {})) for kind in ("pairs", "nudges", "faces"))):
        _write_kept(path, used)
    return out


# --- a note's identity: check + kind + about ------------------------------------------------------------------------------

KIND_KEY = "kind"  # on every note of meetings, room, places, travel, reach and blocks: a short fixed word naming the note's own kind of fault (or "fine", "measure")


def kind_word(note: dict) -> str:
    """A note's kind, from its short name (a fixed phrase per kind of fault, never a figure): its words, less the small ones, joined; "measure" or its word where it has none."""
    short = note.get("short")
    if not short:
        return "measure" if note.get("measure") else str(note.get("says"))
    words = [w for w in re.sub(r"[^a-z ]", " ", str(short).lower()).split() if w not in _SMALL_WORDS]
    return "_".join(words) or str(note.get("says"))


_SMALL_WORDS = {"a", "an", "the", "of", "to", "it", "its", "is", "are", "be"}


def give_kinds(notes: list) -> list:
    """Each note given its `kind`, so that check + kind + about (sorted) names it once in one answer, and the same while only figures change: where two of the same kind are about
    the same things (two meetings of one pair), the second is kind.2, the third kind.3, in the order the check tells them."""
    seen: dict = {}
    for n in notes:
        if not isinstance(n, dict) or "check" not in n:
            continue
        base = kind_word(n)  # worked out afresh each time, so that asking twice gives the same
        key = (n["check"], base, tuple(sorted(str(x) for x in (n.get("about") or []))))
        seen[key] = seen.get(key, 0) + 1
        n[KIND_KEY] = base if seen[key] == 1 else f"{base}.{seen[key]}"
    return notes


def kinded(check_fn):
    """A check whose every note is given its kind (give_kinds) before it is answered."""
    import functools

    @functools.wraps(check_fn)
    def asked(*a, **k):
        out = check_fn(*a, **k)
        give_kinds(out[1])
        return out

    return asked


CURES_KEY = "cures"  # on a note from a first pass (check or at_table with cures=False): cures for it were not looked for yet
CURES_NOT_YET = "not looked for yet"  # its value: not that no cure exists. Ask again with cures=True for them

KEPT_FILE = "meetings.kept.json"  # what the search found between each pair of lines, and each nudge tried, kept in the working folder, keyed by everything each reads
KEPT_SCHEMA = "bower.meetings-kept/1"
_DISK = {}  # while at_table looks: what was kept, what this look uses, and how much was asked afresh
_CODE = []


def _code_hash() -> str:
    """A hash of the code a kept answer rests on: this file and every one whose rules it reads or tries by (the room check, the table's own copying and facing)."""
    if not _CODE:
        import hashlib
        from pathlib import Path

        h, here = hashlib.sha256(), Path(__file__).parent
        for name in ("meetings.py", "room.py", "table.py", "structure.py", "centreline.py", "member.py", "notes.py", "pieces.py", "making.py"):
            path = here / name
            h.update(name.encode() + (path.read_bytes() if path.exists() else b""))
        _CODE.append(h.hexdigest())
    return _CODE[0]


def _kept_path(folder):
    from pathlib import Path

    try:
        here = Path(folder)
        return here / KEPT_FILE if here.is_dir() and (here / "structure.json").exists() else None
    except (TypeError, OSError):
        return None


def _read_kept(path) -> dict:
    if path is None or not path.exists():
        return {}
    try:
        out = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return out if isinstance(out, dict) and out.get("schema") == KEPT_SCHEMA else {}


def _write_kept(path, used: dict) -> None:
    import os

    part = path.with_name(path.name + ".part")
    try:
        part.write_text(json.dumps({"schema": KEPT_SCHEMA, **used}), encoding="utf-8")
        os.replace(part, path)
    except OSError:
        pass  # keeping is only for speed: a folder that cannot be written to is asked afresh each time


def _stable(m) -> str:
    """A line as filed, as one string that is the same in every process: all that what is found on it rests on (its id, its anchors and the way its section faces at each, its section, its nodes)."""
    return repr((m.id, [(a.co, a.handle_left, a.handle_right, a.depth_axis) for a in m.path.anchors], m.width, m.depth, tuple(m.nodes or ())))


def _disk_key(*parts) -> str:
    import hashlib

    return hashlib.sha256(repr((_code_hash(),) + parts).encode("utf-8")).hexdigest()


_FACES_SEEN: dict = {}


def _kept_or(kind: str, key: str, work):
    """While at_table looks: the answer kept under a key, or worked out (as it would come back from disk, so the two are the same to the figure) and kept. Otherwise worked out."""
    if not _DISK:
        if kind != "faces":
            return work()
        if key not in _FACES_SEEN:  # the maker's check of one lap, asked once in a process however many times a look asks it: keyed by all it reads, so never stale
            if len(_FACES_SEEN) > MEMO_MOST:
                _FACES_SEEN.clear()
            _FACES_SEEN[key] = json.loads(json.dumps(work()))
        return _FACES_SEEN[key]
    answer = _DISK[kind].get(key)
    if answer is None:
        answer = json.loads(json.dumps(work()))
        _DISK["asked"] += 1
    _DISK["used"][kind][key] = answer
    return answer


def _stated(s: Structure) -> list:
    return [m for m in (getattr(s, "meetings", None) or []) if isinstance(m, dict)]


def _ends_of(stated: dict):
    """The two (line, at_m) a stated meeting joins, or None where it does not say two."""
    joins = stated.get("joins")
    if not isinstance(joins, list) or len(joins) != 2 or not all(isinstance(j, dict) for j in joins):
        return None
    out = []
    for j in joins:
        at = j.get("at_m")
        if not isinstance(j.get("line"), str) or not isinstance(at, (int, float)) or isinstance(at, bool):
            return None
        out.append((j["line"], float(at)))
    return out


def _at_place(stated_ends, m: dict) -> bool:
    """Whether a found meeting is at a stated one's place: the same two lines, within STATED_REACH_M along each (or inside the stretch it covers)."""
    found_ends = [(e["line"], e) for e in m["between"]]
    for order in (found_ends, found_ends[::-1]):
        if all(line == f_line and (abs(at - e["at_m"]) <= STATED_REACH_M or e["from_m"] - STATED_REACH_M <= at <= e["to_m"] + STATED_REACH_M)
               for (line, at), (f_line, e) in zip(stated_ends, order)):
            return True
    return False


def _apart_at(s: Structure, stated_ends) -> tuple[float | None, str | None]:
    """About how far apart the two solids are at a stated meeting's place, or why that cannot be said."""
    lines = {m.id: m for m in s.lines}
    stations = []
    for line_id, at in stated_ends:
        if line_id not in lines:
            return None, f"there is no line {line_id}"
        line = structure.as_filed(lines[line_id])
        if not -TOUCH_M <= at <= line.path.length + TOUCH_M:
            return None, f"{at:.3f} m is off {line_id}, which runs {line.path.length:.3f} m"
        stations.append((line, line.path.station_at(at)))
    (la, a), (lb, b) = stations
    d = _sub(b.point, a.point)
    u = _unit(d)
    if u is None:
        return -min(la.width, la.depth, lb.width, lb.depth), None
    ext = lambda line, st: abs(_dot(u, st.width_axis)) * line.width / 2.0 + abs(_dot(u, st.depth_axis)) * line.depth / 2.0  # noqa: E731
    return math.sqrt(_dot(d, d)) - ext(la, a) - ext(lb, b), None


def _while(s: Structure, m: dict, text: str, figures: dict) -> tuple[str, dict]:
    """A meeting's words and figures, said with when it is there, where one of its lines comes or goes."""
    ids = [e["line"] for e in m["between"]]
    clause = while_words(s, ids)
    if not clause:
        return text, figures
    start, until, _, _ = window(s, ids)
    return f"{text} This meeting is there only {clause}.", {**figures, "years": {"from": start, "until": until}}


def _stays(s: Structure, line_ids) -> str:
    """When each of some lines is there, in words."""
    said = []
    for lid in line_ids:
        start, until = stay(s, lid)
        when = " ".join(([f"from year {start}"] if start is not None else []) + ([f"until year {until}"] if until is not None else [])) or "always"
        said.append(f"{lid} is there {when}")
    return "; ".join(said)


def _placed(note: dict, m: dict) -> dict:
    """A note about a meeting, given its place: `at`, and `from_to` where the meeting is a stretch."""
    note["at"] = m["at"]
    if "from_to" in m:
        note["from_to"] = m["from_to"]
    return note


def _stop_short(s: Structure, m: dict, line_id: str) -> float | None:
    """How far the end of a line in a meeting must be cut back, along the line, for it no longer to pass into the other timber there: found by the same box test the search uses. None where it cannot be said."""
    (a, b) = m["between"]
    mine, other = (a, b) if a["line"] == line_id else (b, a)
    lines = {x.id: x for x in s.lines}
    if mine["line"] not in lines or other["line"] not in lines or mine["line"] == other["line"]:
        return None
    la, lb = _line(lines[mine["line"]]), _line(lines[other["line"]])
    at_end = mine["to_m"] >= la.length - END_REACH_M  # the far end; otherwise the start
    sb = lb.path.station_at(other["at_m"])
    back, ahead = min(PIECE_M, other["at_m"]), min(PIECE_M, lb.length - other["at_m"])
    sb = lb.path.station_at(other["at_m"] + (ahead - back) / 2.0)
    long_b = ahead + back

    def gap(cut: float) -> float:
        piece = min(PIECE_M, la.length - cut)
        if piece <= FINE_STEP_M:
            return math.inf
        mid = la.length - cut - piece / 2.0 if at_end else cut + piece / 2.0
        return _box_gap(la, la.path.station_at(mid), lb, sb, long_a=piece, long_b=long_b)

    if gap(0.0) > TOUCH_M:
        return 0.0
    lo, hi = 0.0, la.diag + lb.diag
    if gap(hi) <= TOUCH_M:
        hi = min(la.length - FINE_STEP_M, 4 * hi)
        if gap(hi) <= TOUCH_M:
            return None
    for _ in range(30):
        mid = (lo + hi) / 2.0
        lo, hi = (mid, hi) if gap(mid) <= TOUCH_M else (lo, mid)
    return hi


def _offer(s: Structure, folder, m: dict, taken: set, nudges: bool = True) -> list:
    """Moves that would state a found meeting: the exact join command, with a kind this check accepts for what was found, tried against it first.
    A near miss is asked about, with the tried nudges that bring the two together (and onto one layer, where they cross at an angle a lap takes).
    Where no kind fits (an end run into the side of another timber), the moves give the cut, and the nudge, that would make one fit, each tried."""
    (a, b) = m["between"]
    out = []
    if m["word"] == "near":
        if nudges:
            out += _nudges(s, folder, m, "touch")
            if m["angle_deg"] >= RUNNING_DEG and not m["ends"]:
                out += _nudges(s, folder, m, "layer")
        if m["gap_m"] > NEAR_M:  # further apart than a spacer: the nudges are the offers
            return out
    kinds = _kinds(m, s)
    if kinds:
        what, why = kinds[0]
        over = round(together_m(m), 3)
        meeting_id = _offer_id(m, taken)
        taken.add(meeting_id)
        command = f"python -m bower.table join {folder} {meeting_id} {a['line']}@{a['at_m']:.4f} {b['line']}@{b['at_m']:.4f} --what={what}" + (f" --over={over:g}" if what == "bound" else "")
        words = f"State what this meeting is, {a['at_m']:.3f} m along {a['line']} and {b['at_m']:.3f} m along {b['line']}: {why}. The choice is the designer's to change. {command}"
        move = {"do": "join", "meeting": meeting_id, "at": m["at"], "joins": [{"line": a["line"], "at_m": a["at_m"]}, {"line": b["line"], "at_m": b["at_m"]}], "what": what, "command": command, "words": words}
        if what == "bound":
            move["over_m"] = over
        return out + [move]
    return out + _no_kind(s, folder, m, taken)


def _offer_id(m: dict, taken: set) -> str:
    """The name an offered meeting is given: from the pair it is between and which of their meetings it is (MT.A+B.1), so that what one meeting is offered never
    turns on what another was; a letter added where that name is taken."""
    base = "MT." + str(m.get("id", "found.?")).removeprefix("found.")
    return next(name for name in [base] + [f"{base}{c}" for c in "abcdefghijklmnopqrstuvwxyz"] if name not in taken)


def _no_kind(s: Structure, folder, m: dict, taken: set) -> list:
    """Where no kind of meeting fits as drawn (two timbers in each other's space, an end in it), the cures, each tried: where the end runs along the other, binding them over that run;
    the cut of the end back along itself; the nudge apart the shortest way out. Where none passes, one move that says why each does not."""
    (a, b) = m["between"]
    ends = set(m["ends"])
    end_line = next((x for x in (a["line"], b["line"]) if x in ends), None)
    other = b["line"] if end_line == a["line"] else a["line"]
    out, why_not = [], []
    lines = {x.id: x for x in s.lines}
    runs = None
    if end_line and end_line != other:
        mine = next(e for e in m["between"] if e["line"] == end_line)
        member = lines[end_line]
        if mine["to_m"] - mine["from_m"] > RUNS_ALONG_SIDES * max(member.width, member.depth) or m["angle_deg"] < RUNNING_DEG or m["word"] == "running_together":
            runs = mine["to_m"] - mine["from_m"]
    if runs is not None:  # an end that runs along the other: cutting it back is not the cure, running them together is
        over = round(max(runs, together_m(m)), 3)
        stated = {"id": "?", "what": "bound", "over_m": over, "joins": [{"line": a["line"], "at_m": a["at_m"]}, {"line": b["line"], "at_m": b["at_m"]}]}
        said, why = _as_stated(stated, m)
        if said == "no":  # in each other's space, it is not yet a binding: laid flank to flank first (the nudge below)
            why_not.append(f"The end of {end_line} runs along {other} over {runs:.2f} m: cutting it back is not the cure, laying them flank to flank is, and they cannot be bound as drawn ({why.split(': ', 1)[-1]})")
        else:
            meeting_id = _offer_id(m, taken)
            taken.add(meeting_id)
            command = f"python -m bower.table join {folder} {meeting_id} {a['line']}@{a['at_m']:.4f} {b['line']}@{b['at_m']:.4f} --what=bound --over={over:g}"
            out.append({"do": "join", "meeting": meeting_id, "at": m["at"], "joins": stated["joins"], "what": "bound", "over_m": over, "command": command,
                        "words": (f"The end of {end_line} runs along {other} over {runs:.2f} m, {_mm(-m['gap_m'])} into it at most: cutting it back is not the cure. "
                                  f"Run them together, bound over that run: tried, this check takes it. {command}")})
    nudge = _nudges(s, folder, m, "apart")
    if nudge and "command" in nudge[0]:
        if runs is not None and not out:
            nudge[0]["words"] = f"The end of {end_line} runs along {other} over {runs:.2f} m, {_mm(-m['gap_m'])} into it: cutting it back is not the cure, laying them flank to flank is. " + nudge[0]["words"]
            why_not.clear()
        out += nudge
    elif nudge:  # why no nudge passes, kept for the words
        why_not.append(nudge[0]["words"])
    if runs is None:
        cut_move, why = _cut_back(s, folder, m, end_line, other)
        if cut_move is not None:
            out.insert(0, cut_move)
        else:
            why_not.insert(0, why)
            if end_line and end_line != other and "room for no bolt" in why:  # the house rule's cure instead: run the end on past the other and lap them flush
                length = structure.as_filed(lines[end_line]).path.length
                mine = next(e for e in m["between"] if e["line"] == end_line)
                theirs = next(e for e in m["between"] if e["line"] == other)
                end_at = 0.0 if mine["at_m"] <= length / 2.0 else round(length, 4)
                meeting_id = _offer_id(m, taken)
                pseudo = {"id": meeting_id, "what": "bolted", "joins": [{"line": end_line, "at_m": end_at}, {"line": other, "at_m": theirs["at_m"]}]}
                ran = _run_on(s, folder, pseudo, m)
                if ran and ran[0].get("command"):
                    taken.add(meeting_id)
                    out.insert(0, ran[0])
                elif ran:
                    why_not.insert(1, ran[0]["words"])
    if any("command" in x or x.get("in_the_way") for x in out):
        return out
    words = (f"No kind of meeting this check knows fits here as drawn: {a['line']} and {b['line']} pass {_mm(-m['gap_m'])} into each other at {_deg(m['angle_deg'])}, "
             f"which is neither a lap{' (an end is in it)' if ends else ''}, a splice, a binding (they do not run alongside) nor a bolt (a bolt cannot hold timbers in each other's space). "
             f"No cure passes its trial: {' '.join(w[0].lower() + w[1:] if w else w for w in why_not)} Move one of them so that they no longer pass into each other, then state how they are held.")
    return [{"at": m["at"], "words": words}]


def _cut_back(s: Structure, folder, m: dict, end_line, other) -> tuple:
    """The tried cut of an end back along itself, as a move, and None; or None and why there is none, in words."""
    (a, b) = m["between"]
    # no kind fits as drawn: the cut that would let a bolt hold them, tried against this check before it is offered
    cut = _stop_short(s, m, end_line) if end_line and end_line != other else None
    shortened = _shortened(s, m, end_line, other, cut) if cut is not None else None
    if shortened is None:
        if not end_line or end_line == other:
            why = "neither has an end in the meeting, so stopping one short does not part them"
        elif cut is None:
            why = f"where the end of {end_line} would have to stop to clear {other} cannot be found from the drawing"
        else:
            why = f"cutting the end of {end_line} back, along it, by as much as {_cut_most(s, end_line, other) * 1000:.0f} mm does not take it out of {other}, so stopping it short does not part them"
        return None, why[0].upper() + why[1:] + "."

    cut, trial, moved, fallen = shortened
    mm = round(cut * 1000.0)
    end_len = structure.as_filed(next(x for x in s.lines if x.id == end_line)).path.length
    mine = next(e for e in m["between"] if e["line"] == end_line)
    at_start = mine["to_m"] < next(x for x in s.lines if x.id == end_line).path.length - END_REACH_M
    at_end = 0.0 if mine["at_m"] <= end_len / 2.0 else round(end_len, 4)  # measured from the end itself, so that the stretch is told from it
    info = _facing(s, {"id": "?", "what": "bolted", "joins": [{"line": e["line"], "at_m": at_end if e["line"] == end_line else e["at_m"]} for e in (a, b)]})
    after = max(0.0, info["from_end"][1] - cut) if info["from_end"] else info["face"]
    if after is not None and after < BOLT_FACE_LEAST_M:  # cut back, it would butt the other's side: seen along a bolt they would not face each other
        seen = "not face each other at all" if after <= 0.0 else f"face each other over only {_mm(after)}"
        return None, f"Stopping the end of {end_line} {mm} mm short would leave it butting {other}'s side, and seen along a bolt the two would then {seen}: room for no bolt."
    end_word = "start" if at_start else "end"
    command = f"python -m bower.table extend {folder} {end_line} --{end_word}={-mm / 1000.0:g}"
    head = (f"No kind of meeting this check knows fits here as drawn: the {end_word} of {end_line} runs {_mm(-m['gap_m'])} into {other} at {_deg(m['angle_deg'])}, which a lap does not fit (an end is in it) "
            f"and a bolt cannot hold (they are in each other's space). Cut {end_line} back {mm} mm at its {end_word}, along its own curve, everything stated along it kept where it is, "
            f"and it meets {other} face to face: then it can be stated bolted.")
    in_way = [f"{who} (at {where:.3f} m along {line})" for who, line, where in dict.fromkeys(fallen)]
    if in_way:  # the table would refuse the cut: say what stands in the way, and the cut to make once it is moved; no command, since the table would not take it as things stand
        words = (f"{head} But the table would refuse the cut as things stand, because it would leave off the piece what is stated on that stretch: {'; '.join(in_way)}. "
                 f"Move that first (or shorten it), then cut the {end_word}: {command}")
        return {"line": end_line, "short_mm": mm, "at": m["at"], "in_the_way": in_way, "words": words}, None
    harm = _harm(s, trial, moved, (end_line, other))
    if harm:
        return None, f"Cutting {end_line} back {mm} mm at its {end_word} would part it from {other}, but " + "; ".join(harm) + "."
    tried = f"Tried against this check, the stems' room and the table's own rules{_bent_too()}."
    lines = {x.id: x for x in s.lines}
    la, lb = _line(lines[end_line]), _line(lines[other])
    here = _pair_at(trial, end_line, other, m["at"], _reach(la, lb) + la.diag + lb.diag)
    kinds = [what for what, _ in _kinds(here, trial)] if here is not None else []
    if "bolted" not in kinds:
        return None, f"Cutting {end_line} back {mm} mm at its {end_word} parts it from {other}, but no bolted meeting this check takes is then found there."
    ea, eb = here["between"]
    and_then = f"python -m bower.table join {folder} MT.{ea['line']}.{eb['line']} {ea['line']}@{ea['at_m']:.4f} {eb['line']}@{eb['at_m']:.4f} --what=bolted"
    return {"do": "extend", "line": end_line, "end": end_word, "by_m": -mm / 1000.0, "short_mm": mm, "at": m["at"], "command": command, "then": "bolted", "and_then": and_then,
            "words": f"{head} {tried} {command} State it then, or it stays a meeting nothing holds: {and_then}"}, None


# --- a nudge, tried -------------------------------------------------------------------------


def _kinds(m: dict, s: Structure | None = None) -> list:
    """The kinds of meeting this check would take for what is found, in the order offered: each (what, why in words). Given the structure, bolted only where, an end being
    in the meeting, the two face each other along a bolt (a crossing in the run of both always does)."""
    (a, b) = m["between"]
    over = round(together_m(m), 3)
    ends, into = set(m["ends"]), m["gap_m"] < -TOUCH_M
    tries = []
    if m["word"] == "crossing" and not ends:
        tries.append(("lap", "they cross through each other, so a lap"))
    if m["angle_deg"] < RUNNING_DEG or m["word"] == "running_together":
        tries.append(("bound", f"they run alongside each other, so bound over the {over:.2f} m found"))
    if a["line"] != b["line"] and a["line"] in ends and b["line"] in ends:
        splice = ("splice", "an end of each meets the other there, so a splice")
        if over < RUN_LENGTH_M:  # end to end and alongside over less than a run: a splice, not a binding over a few millimetres
            tries.insert(0, splice)
        else:
            tries.append(splice)
    if not into:
        tries.append(("bolted", "they meet at an angle without passing into each other, so bolted"))
    out = []
    for what, why in tries:
        stated = {"id": "?", "what": what, "joins": [{"line": a["line"], "at_m": a["at_m"]}, {"line": b["line"], "at_m": b["at_m"]}]}
        if what == "bound":
            stated["over_m"] = over
        if _as_stated(stated, m)[0] != "no":  # never offered where this check would then refuse it
            if what == "bolted" and s is not None and m["ends"]:
                face = _facing_m(s, stated)
                if face is not None and face < BOLT_FACE_LEAST_M:
                    continue
            out.append((what, why))
    return out


def _carry(s: Structure, line_id: str, path: BezierPath) -> dict:
    """A line's new curve and its copies' in the other modules of its type, as the table's `move` carries them: {line id: path}."""
    from . import table as T  # the table's own rule for a copy; imported here, since the table imports this module

    new = {line_id: path}
    homes, ids = structure.home(s), {x.id for x in s.lines}
    pairs = s.made.get("table", {}).get("copies") if isinstance(s.made, dict) else None
    for other, sense in (structure.copies(s) if pairs is None else pairs).get(line_id, ()):
        if other in ids and line_id in homes and other in homes:
            new[other] = T._carried(path, homes[line_id], homes[other], sense)
    return new


def _nudged(s: Structure, line_id: str, k: int, by, copies: bool = True) -> tuple[Structure, set]:
    """The structure with one anchor of a line moved, its handles with it, as the table's `nudge` moves it, its copies following (unless `copies` is false): (the structure, the lines that moved)."""
    from . import table as T

    member = next(x for x in s.lines if x.id == line_id)
    anchors = list(member.path.anchors)
    a = anchors[k]
    anchors[k] = Anchor(*(tuple(p + w for p, w in zip(v, by)) for v in (a.co, a.handle_left, a.handle_right)), None)
    path = structure.path_of(T.faced(member.path, anchors))
    new = _carry(s, line_id, path) if copies else {line_id: path}
    return replace(s, lines=[replace(x, path=new[x.id]) if x.id in new else x for x in s.lines]), set(new)


def _pair_at(s: Structure, a_id: str, b_id: str, near_point, reach: float) -> dict | None:
    """The meeting between two lines nearest a place, found within `reach`; None where there is none near it."""
    lines = {x.id: x for x in s.lines}
    la, lb = _trial_line(lines[a_id]), _trial_line(lines[b_id])
    found = [x for x in _between(la, lb, reach, TOUCH_M, around=(near_point, PAIR_AROUND_M)) if math.dist(x["at"], near_point) < 2 * PIECE_M]
    return min(found, key=lambda x: (x["gap_m"], math.dist(x["at"], near_point))) if found else None


def _solve(f, f0: float, target: float, first: float, most: float, tol: float):
    """The least d in (0, most] for which f(d) is within tol of target, where f(0) = f0 lies to one side of it and growing d carries f towards and across it (f may be inf: beyond, lost from sight). None where it is not found."""
    side = f0 > target
    lo, flo, hi, fhi = 0.0, f0, None, None
    d = first
    while d <= most:  # grown until it crosses
        v = f(d)
        if abs(v - target) <= tol:
            return d
        if (v > target) != side:
            hi, fhi = d, v
            break
        lo, flo, d = d, v, d * 2.0
    if hi is None:
        return None
    for _ in range(NUDGE_TRIES):
        if math.isfinite(fhi) and math.isfinite(flo) and fhi != flo:
            d = lo + (hi - lo) * (target - flo) / (fhi - flo)
            if not lo + 0.05 * (hi - lo) < d < hi - 0.05 * (hi - lo):
                d = (lo + hi) / 2.0
        else:
            d = (lo + hi) / 2.0
        v = f(d)
        if abs(v - target) <= tol:
            return d
        if (v > target) == side:
            lo, flo = d, v
        else:
            hi, fhi = d, v
        if hi - lo <= NUDGE_STEP_M:  # what is measured jumps here, across the target: the nearest on the near side of the jump, which the move then says as it is
            near = lo if abs(flo - target) <= abs(fhi - target) or not math.isfinite(fhi) else hi
            return near if near > 0.0 else (hi if math.isfinite(fhi) else None)  # no nudge at all is not a nudge
    return None


def _stated_nos(s: Structure, found: list, line_ids: set) -> set:
    """The stated meetings on any of some lines that this check would say no to: their ids. A light look, without offers."""
    out = set()
    for st in _stated(s):
        ends = _ends_of(st)
        if ends is None or not {line for line, _ in ends} & line_ids:
            continue
        here = [m for m in found if _at_place(ends, m)]
        if not here:
            out.add(st.get("id"))
            continue
        m = min(here, key=lambda m: sum(abs(at - e["at_m"]) for (_, at), e in zip(ends, m["between"])))
        if _as_stated(st, m)[0] == "no":
            out.add(st.get("id"))
    return out


_FAULTS = []  # the last structure's faults, kept while it is the one looked at: [(structure, faults)]


def _faults_of(s: Structure) -> set:
    """The table's own faults of a structure, by identity (fault_keys), kept while it is the one looked at."""
    if not _FAULTS or _FAULTS[0][0] is not s:
        _FAULTS[:] = [(s, set(fault_keys(s)))]
    return _FAULTS[0][1]


def fault_keys(s: Structure) -> dict:
    """The table's own faults (structure.fault_notes), each by its identity (kind, about sorted, and how many of that identity came before it): {identity: its words}."""
    out, seen = {}, {}
    for n in structure.fault_notes(s):
        base = (n["kind"], tuple(n["about"]))
        seen[base] = seen.get(base, 0) + 1
        out[base + (seen[base],)] = n["words"]
    return out


def new_faults(was, trial: Structure) -> list[str]:
    """The table's own faults of a trial that the design did not have, by identity (kind, about), never by words: a fault whose figures only change is not new.
    `was` is the design, or its fault identities already read. Each new fault in its words."""
    known = set(fault_keys(was)) if isinstance(was, Structure) else set(was)
    return [words for k, words in fault_keys(trial).items() if k not in known]


def _copy_map(s: Structure) -> dict:
    """Each line's copies in the other modules of its type, as the table keeps them: {line: {copy, ...}}."""
    pairs = s.made.get("table", {}).get("copies") if isinstance(s.made, dict) else None
    try:
        given = structure.copies(s) if pairs is None else pairs
    except (KeyError, TypeError, ValueError):
        return {}
    return {line: {other for other, _ in others} for line, others in given.items()}


def _twin(m: dict, done: dict, copies: dict):
    """An earlier meeting that is a copy of this one (between the copies of its two lines, as near), whose moves were worked out: its moves, or None."""
    (a, b) = m["between"]
    for (x, y), (gap, moves) in done.items():
        if abs(gap - m["gap_m"]) > TOUCH_M:
            continue
        if (x in copies.get(a["line"], ()) and y in copies.get(b["line"], ())) or (y in copies.get(a["line"], ()) and x in copies.get(b["line"], ())):
            return x, y, moves
    return None


def _moved_regions(s: Structure, trial: Structure, moved: set) -> dict:
    """Where each moved line changed: a ball about its moved anchors that takes in their neighbours, as far again as a section's depth and a hand: {line: (centre, radius)}."""
    old, new = {x.id: x for x in s.lines}, {x.id: x for x in trial.lines}
    out = {}
    for lid in moved:
        a, b = old[lid].path.anchors, new[lid].path.anchors
        changed = [i for i in range(len(a)) if a[i] != b[i]] or list(range(len(a)))
        pts = [p for i in changed for j in (i - 1, i, i + 1) if 0 <= j < len(a) for p in (a[j].co, b[j].co)]
        centre = tuple(sum(p[c] for p in pts) / len(pts) for c in range(3))
        line = _trial_line(new[lid])
        out[lid] = (centre, max(math.dist(centre, p) for p in pts) + line.d + line.diag + NEAR_M)
    return out


def _at_stated(s: Structure, line_ids: set) -> list:
    """What is found at each stated meeting with an end on one of some lines, looked for only about its place."""
    lines = {x.id: x for x in s.lines}
    out = []
    for st in _stated(s):
        ends = _ends_of(st)
        if ends is None or not {line for line, _ in ends} & line_ids or not all(line in lines for line, _ in ends) or ends[0][0] == ends[1][0]:
            continue
        try:
            la, lb = (_trial_line(lines[line]) for line, _ in ends)
            place = la.path.station_at(min(max(ends[0][1], 0.0), la.length)).point
        except ValueError:
            continue
        out += _between(la, lb, _reach(la, lb), TOUCH_M, around=(place, PAIR_AROUND_M + STATED_REACH_M))
    return out


def _found_near(s: Structure, regions: dict, near_m: float | None = None) -> list:
    """The meetings of each moved line with every other line there with it, found only within where it moved (`_moved_regions`), as far apart as `near_m` (the pair's reach where none is given)."""
    lines = {x.id: x for x in s.lines}
    out = []
    for lid, around in sorted(regions.items()):
        la = _trial_line(lines[lid])
        for x in s.lines:
            if x.id == lid or not together(s, lid, x.id):
                continue
            try:
                lb = _trial_line(x)
            except ValueError:
                continue
            out += _between(la, lb, _reach(la, lb) if near_m is None else near_m, TOUCH_M, around=around)
    return out


def _harm(s: Structure, trial: Structure, moved: set, pair: tuple, mean_into: bool = False, stated_id=None) -> list[str]:
    """What a trial change would do that the table would refuse, or that this check would then say no to, in words: empty where it does none of it.
    It is the table's own rule (structure.faults), every meeting of a moved line (none newly into another timber, the pair aside where they are meant to be: a lap), and every stated meeting on a moved line."""
    out = new_faults(_faults_of(s), trial)
    out += _kinks(s, trial, moved)
    regions = _moved_regions(s, trial, moved)
    found = find(s, only=set(moved) | set(pair))  # the search, already made: of the pairs with a moved line, all that is read here
    before = [x for x in found if x["gap_m"] < -TOUCH_M and any(e["line"] in regions and math.dist(x["at"], regions[e["line"]][0]) <= regions[e["line"]][1] for e in x["between"])]
    after = _found_near(trial, regions, TOUCH_M)  # only what passes into another timber is counted: looked for no further than touching

    def into(found):
        n = {}
        for m in found:
            ids = frozenset(e["line"] for e in m["between"])
            if ids & moved and m["gap_m"] < -TOUCH_M and not (mean_into and ids == frozenset(pair)):
                n[ids] = n.get(ids, 0) + 1
        return n

    was_in, now_in = into(before), into(after)
    for ids, count in sorted(now_in.items(), key=lambda kv: sorted(kv[0])):
        if count > was_in.get(ids, 0) and ids != frozenset(pair):
            out.append(f"{' and '.join(sorted(ids))} would then pass into each other")
        elif count > was_in.get(ids, 0) and not mean_into:
            out.append(f"{' and '.join(sorted(ids))} would still pass into each other")
    nos = _stated_nos(trial, _at_stated(trial, moved), moved) - _stated_nos(s, found, moved) - {stated_id}
    out += [f"the stated meeting {x} would no longer hold" for x in sorted(nos, key=str)]
    ids = [x.get("id") for x in s.living_members if isinstance(x, dict) and x.get("id")]
    if ids and not out:  # the stems go with the timbers they are trained along: the room check, before and after (the dearest trial, so made last, and only where all else passes)
        from . import room

        for key in sorted(room._no_keys(trial, ids) - room._no_keys(s, ids), key=str):
            out.append(f"the stems of {', '.join(map(str, key[1:]))} would then pass into each other where they are bonded" if key[0] == "bond" else f"{key[0]} would then run into {key[1]} at the thickness asked of it")
    return out


KINK = "bent tighter than it can be made"  # the words a trial's kink is said in, so that where every nudge kinks a rib the offer can say so plainly


def _bent_too() -> str:
    return " and the maker's bending rule" if _making_book() is not None else ""


def _making_book():
    try:
        from . import table as T
        return T.book_of_making()
    except Exception:  # noqa: BLE001 - no book, or the table not there: no kink can be weighed, and none is said
        return None


def _kinks(s: Structure, trial: Structure, moved: set) -> list[str]:
    """Each moved timber that the change bends tighter than the maker's laminate rule lets it be made (making.laminate, the book of making), where as drawn it could be: in words."""
    return [f"{lid} would be {KINK}: bent to a {r:.2f} m radius in its {'depth' if way == 'deep' else 'width'}, where the least it can be made to is {least:.2f} m" for lid, way, r, least in _kink_list(s, trial, moved)]


def _kink_list(s: Structure, trial: Structure, moved: set) -> list[tuple]:
    """`_kinks` as figures: (line, way, radius_m, least_radius_m) for each."""
    book = _making_book()
    if book is None:
        return []
    from . import making

    before = {x.id: x for x in s.lines}
    out = []
    for x in trial.lines:
        if x.id not in moved or x.id not in before:
            continue
        try:
            now, was = making.laminate(structure.as_filed(x), book), making.laminate(structure.as_filed(before[x.id]), book)
        except Exception:  # noqa: BLE001 - a curve the laminate rule cannot read: not weighed here
            continue
        for way in ("deep", "wide"):
            r, least, r_was = now[way].get("radius_m"), now[way].get("least_radius_m"), was[way].get("radius_m")
            if r is not None and least is not None and r < least and (r_was is None or r_was >= least or r < r_was - 1e-3):
                out.append((x.id, way, r, least))
    return out


_NUDGES = {}  # what `_nudges` gave, kept by everything its trials read (see `_nudge_key`), so that a second look after one line moved tries again only what that line touches


def _nudges(s: Structure, folder, m: dict, aim: str, stated_id=None) -> list:
    """`_nudges_worked`, kept: the same answer to the figure, worked out again whenever anything its trials read has changed."""
    try:
        key = _nudge_key(s, folder, m, aim, stated_id)
    except (KeyError, ValueError, TypeError):
        return _nudges_worked(s, folder, m, aim, stated_id)
    if _DISK:
        answer = _kept_or("nudges", _disk_key("nudges", key), lambda: _NUDGES[key] if key in _NUDGES else _nudges_worked(s, folder, m, aim, stated_id))
        _NUDGES[key] = answer
        return copy.deepcopy(answer)
    if key not in _NUDGES:
        if len(_NUDGES) > MEMO_MOST:
            _NUDGES.clear()
        _NUDGES[key] = _nudges_worked(s, folder, m, aim, stated_id)
    return copy.deepcopy(_NUDGES[key])


def _nudge_key(s: Structure, folder, m: dict, aim: str, stated_id) -> tuple:
    """Everything a nudge's trials read: the meeting, the folder named in its command, the two lines and their copies, every line that comes within reach of them
    (as far as a nudge may move one, and a section's depth beyond: what a moved line could meet), each by all that what is found on it rests on, and the rest of the structure whole."""
    lines = {x.id: x for x in s.lines}
    copies = _copy_map(s)
    ids = set()
    for e in m["between"]:
        ids |= {e["line"], *copies.get(e["line"], ())}
    ids &= set(lines)
    mine = [_line(lines[i]) for i in sorted(ids)]
    most = max(NUDGE_LEAST_MOST_M, 2.0 * sum(x.diag for x in mine[:2]))
    far = most + max(x.d for x in mine) + max(x.diag for x in mine) + NEAR_M
    near = set()
    for x in s.lines:
        if x.id in ids:
            continue
        try:
            other = _line(x)
        except ValueError:
            near.add(x.id)  # cannot be looked at: kept in the key whole
            continue
        if any(math.dist(c1, c2) <= r1 + r2 + far for line in mine for _, c1, r1 in line.chunks for _, c2, r2 in other.chunks):
            near.add(x.id)
    keyed = tuple((i, _stable(_line(lines[i]).member)) for i in sorted(ids | near))
    return (aim, stated_id, str(folder), json.dumps(m, sort_keys=True), keyed, _rest_of(s))


_REST = []  # the last structure's rest, kept while it is the one looked at: [(structure, string)]


def _rest_of(s: Structure) -> str:
    """All of a structure but its lines, as one string: a nudge's trial reads it (what hangs on the lines, the meetings stated, the modules, the phases)."""
    from dataclasses import fields

    if not _REST or _REST[0][0] is not s:
        _REST[:] = [(s, repr(tuple((f.name, getattr(s, f.name)) for f in fields(s) if f.name != "lines")))]
    return _REST[0][1]


def _nudges_worked(s: Structure, folder, m: dict, aim: str, stated_id=None) -> list:
    WORK["tried"] += 1
    return _nudges_tried(s, folder, m, aim, stated_id)


def _nudges_tried(s: Structure, folder, m: dict, aim: str, stated_id=None) -> list:
    """Tried nudges of one anchor, of either timber at a meeting, that do what is aimed at: "touch" (a near miss brought face to face), "apart" (two timbers in each other's space parted
    the shortest way, to face to face) or "layer" (two that cross brought onto one layer, centre to centre, for a lap). Each a move with its command and what the meeting then is; the first
    that the trial passes, from the timber with an anchor nearest the meeting. Where none passes, one move with no command that says why."""
    (a, b) = m["between"]
    lines = {x.id: x for x in s.lines}
    if a["line"] == b["line"] or a["line"] not in lines or b["line"] not in lines:
        return []
    la, lb = _line(lines[a["line"]]), _line(lines[b["line"]])
    way_ab = _way(la, a["at_m"], lb, b["at_m"])
    reach = _reach(la, lb) + la.diag + lb.diag
    most = max(NUDGE_LEAST_MOST_M, 2.0 * (la.diag + lb.diag))
    choices = []
    for mine, theirs in ((a, b), (b, a)):
        member = lines[mine["line"]]
        k = min(range(len(member.path.anchors)), key=lambda i: math.dist(member.path.anchors[i].co, m["at"]))
        choices.append((math.dist(member.path.anchors[k].co, m["at"]), mine, theirs, k))
    choices.sort(key=lambda c: c[0])
    why_not = []
    for _, mine, theirs, k in choices:
        toward = way_ab if mine is a else tuple(-c for c in way_ab)  # from this timber towards the other
        if aim == "touch":
            way, f0, target, first = toward, m["gap_m"], 0.0, max(m["gap_m"], TOUCH_M)
        elif aim == "apart":
            way, f0, target, first = tuple(-c for c in toward), m["gap_m"], 0.0, max(-m["gap_m"], TOUCH_M)
        else:  # layer: the centres brought level across the way between them
            off = _dot(_sub(lb.path.station_at(b["at_m"]).point, la.path.station_at(a["at_m"]).point), way_ab)
            way, f0, target, first = toward, off, 0.0, max(off, TOUCH_M)
        trials = {}

        def f(d, mine=mine, theirs=theirs, k=k, way=way):
            trial, _ = _nudged(s, mine["line"], k, tuple(c * d for c in way), copies=False)  # the copies follow only in the trial of the whole
            here = _pair_at(trial, mine["line"], theirs["line"], m["at"], reach)
            trials[d] = here
            if here is None:
                return math.inf
            if aim != "layer":
                return here["gap_m"]
            ea, eb = (here["between"] if here["between"][0]["line"] == a["line"] else here["between"][::-1])
            ta, tb = (_trial_line(next(x for x in trial.lines if x.id == lid)) for lid in (a["line"], b["line"]))
            return _dot(_sub(tb.path.station_at(eb["at_m"]).point, ta.path.station_at(ea["at_m"]).point), way_ab)

        try:
            d = _solve(f, f0, target, first, most, NUDGE_TOL_M)
        except (ValueError, KeyError, ZeroDivisionError, StopIteration) as e:  # a curve the nudge spoils: not offered
            why_not.append(f"nudging anchor {k} of {mine['line']} spoils its curve ({e})")
            continue
        if d is None:
            why_not.append(f"no nudge of anchor {k} of {mine['line']} up to {_mm(most)} does it")
            continue
        here = trials.get(d)
        if here is None:  # the nudge found loses the meeting from sight: not offered
            why_not.append(f"nudging anchor {k} of {mine['line']} loses the meeting from sight before it does it")
            continue
        by = [round(c * d, 4) + 0.0 for c in way]
        trial, moved = _nudged(s, mine["line"], k, by)
        harm = _harm(s, trial, moved, (a["line"], b["line"]), mean_into=aim == "layer", stated_id=stated_id)
        if harm:
            why_not.append(f"nudging anchor {k} of {mine['line']} {_mm(d)} would do it, but " + "; ".join(harm))
            continue
        here = _pair_at(trial, mine["line"], theirs["line"], m["at"], reach)  # measured again as the command makes it (rounded, its copies with it): what the words promise is this, not the search's
        if here is None:
            why_not.append(f"nudging anchor {k} of {mine['line']} {_mm(d)}, as the table makes it, loses the meeting from sight")
            continue
        if aim == "touch" and here["gap_m"] > TOUCH_M + NUDGE_TOL_M:
            why_not.append(f"nudging anchor {k} of {mine['line']} {_mm(d)}, as the table makes it, leaves them {_mm(here['gap_m'])} apart")
            continue
        if aim != "layer" and here["gap_m"] < -TOUCH_M:
            why_not.append(f"nudging anchor {k} of {mine['line']} does not bring them face to face: this check's measure goes from apart to {_mm(-here['gap_m'])} into each other there")
            continue
        kinds = _kinds(here, trial)
        if aim == "layer":
            kinds = [x for x in kinds if x[0] == "lap"] or kinds
        if not kinds:
            why_not.append(f"nudging anchor {k} of {mine['line']} {_mm(d)} does it, but no kind of meeting this check knows fits what is then found")
            continue
        said = lies(s, way)
        towards = "up" if said["up_down"] == "above" else "down" if said["up_down"] == "below" else said["compass"]
        copies = sorted(moved - {mine["line"]})
        command = f"python -m bower.table nudge {folder} {mine['line']} {k} {by[0]:g} {by[1]:g} {by[2]:g}"
        if aim == "layer":
            result = f"the two then cross on one layer, {_mm(-here['gap_m'])} into each other"
        elif abs(here["gap_m"]) <= TOUCH_M:
            result = "the two then touch without passing into each other"
        else:
            result = f"the two then stand {_mm(here['gap_m'])} apart, the nearest this check can bring them"
        words = (f"Nudge anchor {k} of {mine['line']} {_mm(d)} {towards}{' (its copies ' + ', '.join(copies) + ' with it)' if copies else ''}: {result}, {WOULD[kinds[0][0]]}. "
                 f"Tried against this check, the stems' room, the table's own rules{_bent_too()}. {command}")
        move = {"do": "nudge", "line": mine["line"], "anchor": k, "by_m": by, "then": kinds[0][0], "found": {key: here[key] for key in ("between", "gap_m", "angle_deg", "word", "over_m", "ends", "lap") if key in here},
                "at": m["at"], "command": command, "words": words}
        if stated_id is None:  # a meeting it would be only once it is stated: the statement to make after it, as the trial found them
            ea, eb = here["between"]
            mid = f"MT.{ea['line']}.{eb['line']}"  # named by its pair, so that two such offers taken one after the other never restate each other's
            then = kinds[0][0]
            move["and_then"] = (f"python -m bower.table join {folder} {mid} {ea['line']}@{ea['at_m']:.4f} {eb['line']}@{eb['at_m']:.4f} --what={then}"
                                + (f" --over={round(together_m(here), 3):g}" if then == "bound" else ""))
            move["words"] = words + f" State it then, or it stays a meeting nothing holds: {move['and_then']}"
        return [move]
    if aim == "touch" and m["ends"] and stated_id is None:  # an end that nearly meets the other: brought onto its face, along its own way, along what it is stated to meet, or across
        move, more = _end_moves(s, folder, m, "touch")
        if move is not None:
            return [move]
        why_not += more
    aims = {"touch": "brings them face to face", "apart": "parts them", "layer": "brings them onto one layer"}
    if why_not and all(KINK in w for w in why_not):  # every nudge that would do it kinks a rib: said plainly, with the least bad, so that the cure is seen to be a redraw
        return [{"at": m["at"], "words": f"Every nudge of one anchor that would do it bends a timber tighter than it can be made, so the cure is to redraw a timber here, not to nudge one: {_least_kinked(why_not)}. "
                                        f"Each tried: {'; '.join(why_not)}. Redraw the curve near the meeting, move the other timber, put one on another face, or, if they are not meant to meet, draw them apart."}]
    least = _least_kinked(why_not)
    return [{"at": m["at"], "words": f"No nudge of one anchor of either timber that {aims[aim]} passes the trial: " + "; ".join(why_not) + "."
             + (f" Of those that bend a timber tighter than it can be made, {least}." if least else "")}] if why_not else []


END_FAR_M = 0.10  # an end moved further than this is a change to the design, and the offer says so: this tool's own figure (the same as the making check's for a cable's end)
END_FACE_AIM_M = 0.04  # how far an end brought onto another's face is to face it along the bolt: twice the least a bolt needs (BOLT_FACE_LEAST_M), so that it is not left on the edge. A choice of this tool
END_FACE_LEAST_M = 0.024  # the least an end brought onto another's face is tried facing it, where twice what a bolt needs bends it too far: a fifth over BOLT_FACE_LEAST_M. A choice of this tool
END_MOST_M = 0.6  # the furthest the end of a timber is tried moved onto another's face. A choice of this tool
_KINK_RE = re.compile(r"(\S+) would be " + KINK + r": bent to a ([\d.]+) m radius in its (\w+), where the least it can be made to is ([\d.]+) m")


def _least_kinked(why_not: list) -> str | None:
    """Of tries each said to bend a timber tighter than it can be made, the least bad (the one whose tightest bend comes nearest what can be made), in words; None where none is."""
    best = None
    for w in why_not:
        bends = [(float(r) / float(least), lid, float(r), way, float(least)) for lid, r, way, least in _KINK_RE.findall(w)]
        if not bends:
            continue
        worst = min(bends)
        if best is None or worst[0] > best[0][0]:
            best = (worst, w.split(" would do it", 1)[0].split(", but", 1)[0])
    if best is None:
        return None
    (_, lid, r, way, least), how = best
    return f"the least bad, {how}, bends {lid} to a {r:.2f} m radius in its {way}, where the least it can be made to is {least:.2f} m" + (" (just short of it)" if f"{r:.2f}" == f"{least:.2f}" else "")


def _ending(s: Structure, m: dict, st: dict | None = None):
    """The timber that ends at a meeting, where it ends (0 its start), and the other: (end line, at_start, other), or None. Read from the stated meeting where there is one."""
    lines = {x.id: x for x in s.lines}
    if st is not None:
        ends = _ends_of(st)
        if ends is None or any(lid not in lines for lid, _ in ends):
            return None
        (la, at_a), (lb, at_b) = ends
        found = [(lid, at, other) for (lid, at), other in (((la, at_a), lb), ((lb, at_b), la)) if min(at, structure.as_filed(lines[lid]).path.length - at) <= END_REACH_M]
        if not found:
            return None
        lid, at, other = found[0]
        return lid, at <= structure.as_filed(lines[lid]).path.length / 2.0, other
    (a, b) = m["between"]
    for mine, theirs in ((a, b), (b, a)):
        if mine["line"] in m["ends"] and mine["line"] != theirs["line"] and mine["line"] in lines:
            return mine["line"], mine["at_m"] <= structure.as_filed(lines[mine["line"]]).path.length / 2.0, theirs["line"]
    return None


def _end_far(d: float) -> str:
    return f"The end moves {d * 1000.0:.0f} mm, {'more than' if d > END_FAR_M + 1e-9 else 'within'} the {END_FAR_M * 1000.0:.0f} mm this tool calls a change to the design."


def _extended(s: Structure, line_id: str, at_start: bool, by_m: float) -> tuple[Structure, set, list]:
    """The structure with a timber run on (or cut back, below nothing) at one end, as the table's `extend` makes it: its copies with it, and everything stated along it kept where it is
    in space. (the structure, the lines that moved, what would fall off the piece as [(id, line, where)])."""
    from . import table as T  # the table's own run-on and its rule for what is held in place

    lines = {m.id: m for m in s.lines}
    pairs, homes = T._pairs(s), structure.home(s)
    old = structure.as_filed(lines[line_id]).path
    new = {line_id: T._run_on(old, at_start, by_m)}
    shifts = {line_id: (by_m if at_start else 0.0, new[line_id].length, old.length)}
    for other, sense in pairs.get(line_id, ()):
        if other in lines and line_id in homes and other in homes:
            there = structure.as_filed(lines[other]).path
            there_start = at_start if sense > 0 else not at_start
            new[other] = T._run_on(there, there_start, by_m)
            shifts[other] = (by_m if there_start else 0.0, new[other].length, there.length)
    things, _, fallen = T._held_in_place(s, shifts)
    fields = {}
    for kind, y, _ in things.values():
        fields.setdefault(kind, {})[y["id"]] = y
    changed = {kind: [by_id.get(x.get("id"), x) if isinstance(x, dict) else x for x in getattr(s, kind)] for kind, by_id in fields.items()}
    trial = replace(s, lines=[replace(x, path=new[x.id]) if x.id in new else x for x in s.lines], **changed)
    return trial, set(new), fallen


def _end_moves(s: Structure, folder, m: dict, aim: str, st: dict | None = None) -> tuple:
    """Tried nudges of the end anchor of a timber that ends at a meeting, that bring its end onto the other's face. Aim "face": a stated bolted meeting whose two face each other too little
    along the bolt, the end moved across the other's face to its middle and kept touching. Aim "touch": a near miss, the end moved along its own way, along a timber it is stated to meet near
    that end (slid along it), or straight across, until the two touch. (move or None, why each try did not pass, in words)."""
    ending = _ending(s, m, st)
    if ending is None:
        return None, []
    end_id, at_start, other_id = ending
    lines = {x.id: x for x in s.lines}
    member = lines[end_id]
    k = 0 if at_start else len(member.path.anchors) - 1
    e_line, o_line = structure.as_filed(member), structure.as_filed(lines[other_id])
    st_end = e_line.path.station_at(0.0 if at_start else e_line.path.length)
    p = st_end.point
    q = min(o_line.path.stations(0.005), key=lambda x: math.dist(p, x.point))
    la, lb = _line(member), _line(lines[other_id])
    reach = _reach(la, lb) + la.diag + lb.diag
    out_way = tuple(-c for c in st_end.tangent) if at_start else tuple(st_end.tangent)
    toward = _unit(_cross(st_end.tangent, q.tangent))
    if toward is not None and _dot(toward, _sub(q.point, p)) < 0:
        toward = tuple(-c for c in toward)

    def measured(by):  # a nudge as a vector, or a run on (or cut back) of the end as one figure: what the table's nudge, or its extend, makes
        if isinstance(by, (int, float)):
            trial, moved, fallen = _extended(s, end_id, at_start, by)
            if fallen:
                raise ValueError("it would leave " + ", ".join(sorted({who for who, _, _ in fallen})) + " off the piece")
        else:
            trial, moved = _nudged(s, end_id, k, by)
        return trial, moved, _pair_at(trial, end_id, other_id, m["at"], reach)

    tries = []  # (how in words, the nudge as a vector), in the order tried
    if aim == "face":
        if toward is None:
            return None, [f"{end_id} and {other_id} run alongside each other at its end, so there is no face across which to move it"]
        w = _sub(q.point, p)
        side = _sub(_sub(w, tuple(c * _dot(w, toward) for c in toward)), tuple(c * _dot(w, q.tangent) for c in q.tangent))

        def touching(frac):  # the end moved across by this share of the way to the other's middle, then along the bolt until the two touch (onto its face, where across they pass into each other)
            base = tuple(c * frac for c in side)

            def gap(d):
                try:
                    _, _, here = measured(tuple(b + c * d for b, c in zip(base, toward)))
                except (ValueError, KeyError, ZeroDivisionError, StructureError):
                    return math.inf
                return math.inf if here is None else here["gap_m"]

            g0 = gap(0.0)
            if not math.isfinite(g0) or abs(g0) <= NUDGE_TOL_M:
                return base
            sign = 1.0 if g0 > 0 else -1.0  # apart: towards it; into it: back out along the bolt
            d = _solve(lambda x: sign * gap(sign * x), sign * g0, 0.0, abs(g0), END_MOST_M, NUDGE_TOL_M)
            return base if d is None else tuple(b + c * sign * d for b, c in zip(base, toward))

        def faces(frac):  # how far they face each other along the bolt, once touching; nothing where the move leaves them apart or in each other
            try:
                trial, _, here = measured(touching(frac))
                return 0.0 if here is None or abs(here["gap_m"]) > TOUCH_M + NUDGE_TOL_M else (_facing_m(trial, st) or 0.0)
            except (ValueError, KeyError, ZeroDivisionError, StructureError):
                return 0.0

        tries.append(("across its face to the middle of it", touching(1.0)))
        if faces(1.0) >= END_FACE_AIM_M:
            for aim_m in (END_FACE_AIM_M, END_FACE_LEAST_M):  # the least move across that gives the bolt its wood, closed in on; then the least that gives it no more than it needs
                lo, hi = 0.0, 1.0
                for _ in range(8):
                    mid = (lo + hi) / 2.0
                    lo, hi = (lo, mid) if faces(mid) >= aim_m else (mid, hi)
                tries.insert(-1, ("across its face", touching(hi)))
    else:
        ways = [("run on along its own way", 1.0), ("cut back along its own way", -1.0)] if _table_has("extend") else []  # by the table's extend, which keeps what is stated along it where it is
        for x in _stated(s):
            ends = _ends_of(x)
            if ends is None or x.get("id") == (st or {}).get("id"):
                continue
            mine = [at for lid, at in ends if lid == end_id]
            partner = [(lid, at) for lid, at in ends if lid != end_id]
            if not mine or not partner or partner[0][0] == other_id or partner[0][0] not in lines:
                continue
            if abs(mine[0] - (0.0 if at_start else e_line.path.length)) > PIECE_M * 2:
                continue
            plid, pat = partner[0]
            tan = structure.as_filed(lines[plid]).path.station_at(min(max(pat, 0.0), structure.as_filed(lines[plid]).path.length)).tangent
            sense = 1.0 if _dot(tan, out_way) >= 0 else -1.0  # first the way its end points, then back
            ways.append((f"along {plid}, which it is stated to meet there ({x.get('id')})", tuple(sense * c for c in tan)))
            ways.append((f"back along {plid}, which it is stated to meet there ({x.get('id')})", tuple(-sense * c for c in tan)))
        if toward is not None:
            ways.append(("straight across towards it", toward))
        for how, way in ways:
            def f(d, way=way):
                try:
                    _, _, here = measured(way * d if isinstance(way, float) else tuple(c * d for c in way))
                except (ValueError, KeyError, ZeroDivisionError, StructureError):
                    return math.inf
                return math.inf if here is None else here["gap_m"]
            first = END_MOST_M / 2.0 ** max(0, math.floor(math.log2(END_MOST_M / max(m["gap_m"], TOUCH_M))))  # doubled, it comes to END_MOST_M itself
            try:
                d = _solve(f, m["gap_m"], 0.0, first, END_MOST_M, NUDGE_TOL_M)
            except (ValueError, KeyError, ZeroDivisionError, StopIteration):
                d = None
            if d is not None:
                tries.append((how, way * d if isinstance(way, float) else tuple(c * d for c in way)))
    why_not, seen = [], set()
    for how, by in tries:
        ran = isinstance(by, float)
        by = round(by, 4) if ran else [round(c, 4) + 0.0 for c in by]
        d = abs(by) if ran else math.sqrt(sum(c * c for c in by))
        what = f"{'running' if ran and by > 0 else 'cutting'} the end of {end_id} {_mm(d)} {'on' if by > 0 else 'back'} along its own way" if ran else f"moving the end of {end_id} {_mm(d)} {how} (anchor {k})"
        if d < NUDGE_STEP_M or what in seen:
            continue
        seen.add(what)
        if aim == "face" and not ran and toward is not None and abs(_dot(by, toward)) > NEAR_M:  # the lattice stays flush and one layer: an end stacked on another's face is never the cure
            why_not.append(f"{what} would lift its end {_mm(abs(_dot(by, toward)))} out of the layer onto {other_id}'s face, stacking it, and the lattice stays flush and one layer")
            continue
        try:
            trial, moved, here = measured(by)
        except (ValueError, KeyError, ZeroDivisionError, StructureError) as error:
            why_not.append(f"{what} spoils its curve ({error})")
            continue
        harm = _harm(s, trial, moved, (end_id, other_id), stated_id=(st or {}).get("id"))
        if harm:
            why_not.append(f"{what} would do it, but " + "; ".join(harm))
            continue
        if here is None or abs(here["gap_m"]) > TOUCH_M + NUDGE_TOL_M:
            why_not.append(f"{what}, as the table makes it, leaves them {'out of sight of each other' if here is None else _mm(abs(here['gap_m'])) + (' apart' if here['gap_m'] > 0 else ' into each other')}")
            continue
        copies = sorted(moved - {end_id})
        tried = f"Tried against this check, the stems' room, the table's own rules{_bent_too()}."
        with_copies = f" (its copies {', '.join(copies)} with it)" if copies else ""
        if ran:
            command = f"python -m bower.table extend {folder} {end_id} --{'start' if at_start else 'end'}={by:g}"
            head = (f"Bring the end of {end_id} onto {other_id}'s face: {'run' if by > 0 else 'cut'} it {_mm(d)} {'on' if by > 0 else 'back'} at its {'start' if at_start else 'end'}, "
                    f"{'straight along its way, ' if by > 0 else ''}everything stated along it kept where it is{with_copies}")
        else:
            said = lies(s, by)
            towards = "up" if said["up_down"] == "above" else "down" if said["up_down"] == "below" else said["compass"]
            command = f"python -m bower.table nudge {folder} {end_id} {k} {by[0]:g} {by[1]:g} {by[2]:g}"
            head = f"Bring the end of {end_id} onto {other_id}'s face: nudge its end anchor {k} {_mm(d)} {towards}, {how}{with_copies}"
        if aim == "face":
            face = _facing_m(trial, st)
            if face is None or face < BOLT_FACE_LEAST_M or _as_stated(st, here)[0] == "no":
                why_not.append(f"{what} leaves them facing each other along the bolt over {'what cannot be measured' if face is None else _mm(max(face, 0.0))}, not the {_mm(BOLT_FACE_LEAST_M)} a bolt needs")
                continue
            layer = ""
            words = f"{head}: seen along the bolt the two then face each other over {_mm(face)}, touching, and {st['id']} holds as the bolted meeting it is stated.{layer} {_end_far(d)} {tried} {command}"
            return {"do": "extend" if ran else "nudge", "line": end_id, "anchor": k, "by_m": by, "then": "bolted", "end_mm": round(d * 1000.0), "at": m["at"], "command": command, "words": words}, why_not
        kinds = _kinds(here, trial)
        if not kinds:
            why_not.append(f"{what} brings them together, but no kind of meeting this check knows fits what is then found")
            continue
        ea, eb = here["between"]
        then = kinds[0][0]
        and_then = (f"python -m bower.table join {folder} MT.{ea['line']}.{eb['line']} {ea['line']}@{ea['at_m']:.4f} {eb['line']}@{eb['at_m']:.4f} --what={then}"
                    + (f" --over={round(together_m(here), 3):g}" if then == "bound" else ""))
        words = f"{head}: the two then touch without passing into each other, {WOULD[then]}. {_end_far(d)} {tried} {command} State it then, or it stays a meeting nothing holds: {and_then}"
        return {"do": "extend" if ran else "nudge", "line": end_id, "anchor": k, "by_m": by, "then": then, "end_mm": round(d * 1000.0), "at": m["at"],
                "found": {key: here[key] for key in ("between", "gap_m", "angle_deg", "word", "over_m", "ends", "lap") if key in here}, "command": command, "and_then": and_then, "words": words}, why_not
    if not tries:
        why_not.append(f"no move of the end of {end_id} up to {_mm(END_MOST_M)} brings it onto {other_id}")
    return None, why_not


WOULD = {"bolted": "at an angle, so it would be a bolted meeting", "bound": "side by side, so it would be a bound meeting",
         "lap": "so it would be a lap", "splice": "end to end, so it would be a splice"}  # what a meeting found after a nudge would be, in words


def _cures(s: Structure, folder, st: dict, m: dict) -> list:
    """For a stated meeting this check says no to, at a place where the two do meet: the tried cures, each a move with its command.
    The meeting restated as a kind this check takes for what is found (a lap where they cross through each other, ...); a bolted meeting in each other's space nudged apart the
    shortest way out; a lap where they do not pass into each other nudged onto one layer. Where none passes, one move that says why."""
    (a, b) = m["between"]
    sid, what = st.get("id"), st.get("what")
    out, why_not = [], []
    for kind, why in _kinds(m, s):
        if kind == what:
            continue
        restated = {**st, "what": kind}
        over = st.get("over_m") if isinstance(st.get("over_m"), (int, float)) and not isinstance(st.get("over_m"), bool) else round(together_m(m), 3)
        if kind == "bound":
            restated["over_m"] = over
        if _as_stated(restated, m)[0] == "no":
            continue
        (la, at_a), (lb, at_b) = _ends_of(st)
        extra = (f" --over={over:g}" if kind == "bound" else "") + (f" --made={st['made']}" if st.get("made") in ("shop", "site") else "")
        command = f"python -m bower.table join {folder} {sid} {la}@{at_a:.4f} {lb}@{at_b:.4f} --what={kind}{extra}"
        kept = " Its note is not carried by the command: say it again." if st.get("note") else ""
        if kind == "lap":
            depth = -m["gap_m"]
            kept = f" The cut it takes: {a['line']} notched {_mm(LAP_SHARE * depth)} deep and {b['line']} {_mm((1 - LAP_SHARE) * depth)}, so that they lie flush." + kept
        out.append({"do": "join", "meeting": sid, "at": m["at"], "joins": st["joins"], "what": kind, "command": command,
                    "words": f"Restate {sid} as {'a ' if kind in ('lap', 'splice') else ''}{kind}: {why}. Tried: this check takes it.{kept} {command}"})
        break
    else:
        why_not.append(f"no other kind of meeting this check knows fits {a['line']} and {b['line']} as they are drawn there")
    aim = "apart" if (what == "bolted" and m["gap_m"] < -TOUCH_M) or (what == "bound" and m["gap_m"] < -BOUND_INTO_M) else "layer" if what == "lap" and m["gap_m"] >= -TOUCH_M and m["angle_deg"] >= RUNNING_DEG else None
    if aim:
        nudge = _nudges(s, folder, m, aim, stated_id=sid)
        if nudge and "command" in nudge[0]:
            move, then = nudge[0], nudge[0]["then"]
            holds = _as_stated(st, move["found"])[0] != "no"
            if holds and then != what:
                move["words"] = move["words"].replace(f", {WOULD[then]}.", f", and {sid} then holds as the {what} meeting it is stated.", 1)
            elif not holds:  # moved, it is still not what it is stated: the restatement to make after it, tried on what the nudge leaves
                (la, at_a), (lb, at_b) = _ends_of(st)
                over = round(together_m(move["found"]), 3)
                restate = f"python -m bower.table join {folder} {sid} {la}@{at_a:.4f} {lb}@{at_b:.4f} --what={then}" + (f" --over={over:g}" if then == "bound" else "")
                move["words"] = move["words"].replace(f", {WOULD[then]}.", f", {WOULD[then]}, not a {what} one.", 1) + f" Restate it then: {restate}"
                move["and_then"] = restate
            out.append(move)
        elif nudge:
            why_not.append(nudge[0]["words"])
    if what in ("bound", "bolted") and m["angle_deg"] >= RUNNING_DEG and _ending(s, m, st) is not None:  # an end that stops at the other at an angle: the house rule's flush lap, the end run on past it
        ran = _run_on(s, folder, st, m)
        if ran and "command" in ran[0]:
            out.insert(0, ran[0])
        elif ran and out:  # said beside the cures that pass, so that the designer sees why the lap is not among them
            out.append(ran[0])
        elif ran:
            why_not.append(ran[0]["words"])
    if out:
        return out
    return [{"at": m["at"], "words": f"No cure for {sid} passes its trial: " + "; ".join(w.rstrip(".") for w in why_not) + ". Move one of the timbers, or take the meeting away."}]


def _cut_most(s: Structure, end_line: str, other: str) -> float:
    """The most `_shortened` will cut back an end: half the line, or four times the two sections' larger sides."""
    lines = {x.id: x for x in s.lines}
    member, there = lines[end_line], lines[other]
    return min(member.path.length / 2.0, 4.0 * (max(member.width, member.depth) + max(there.width, there.depth)))


def _in_the_way(s: Structure, line_id: str, anchors: list) -> list[str]:
    """What the table would refuse a reshape of a line for, by its own rule (structure.faults, the faults the change makes): each fault in its words. Empty where it would take it."""
    try:
        given = [Anchor(tuple(a[0]), tuple(a[1]), tuple(a[2]), tuple(a[3]) if len(a) > 3 else None) for a in anchors]
        path = structure.path_of(given)
        trial = replace(s, lines=[replace(x, path=path) if x.id == line_id else x for x in s.lines])
        return new_faults(s, trial)  # by identity (kind, about): a fault whose figures only change is not one the cut makes
    except Exception as e:  # noqa: BLE001 - a cut whose trial cannot be read is said, not hidden
        return [f"the cut could not be tried against the structure's own rules ({e})"]


def _shortened(s: Structure, m: dict, end_line: str, other: str, cut: float):
    """The end of a line cut back along its own curve by the table's `extend` (a figure below nothing), everything stated along it kept where it is, with the cut grown until this check
    finds the two no longer in each other's space there: (cut, the structure so cut, the lines it moved, what would fall off the piece as [(id, line, where)]), or None where no cut up to
    `_cut_most` does it. The cut is offered as `extend <line> --start=-<m>` or `--end=-<m>`: a command a designer reads, never a list of anchors."""
    lines = {x.id: x for x in s.lines}
    member = lines[end_line]
    (mine,) = [e for e in m["between"] if e["line"] == end_line][:1]
    at_end = mine["to_m"] >= member.path.length - END_REACH_M
    _cut_memo = {}

    def cut_to(c: float):  # the structure with the end cut back by c, and whether the two are then still in each other's space there, and whether they still meet
        key = round(c, 7)
        if key not in _cut_memo:
            trial, moved, fallen = _extended(s, end_line, not at_end, -c)
            there = {x.id: x for x in trial.lines}
            found = [x for x in _between(_Line(there[end_line]), _line(there[other]), NEAR_M, TOUCH_M) if math.dist(x["at"], m["at"]) < PIECE_M + c]
            _cut_memo[key] = ((trial, moved, fallen), any(x["gap_m"] < -TOUCH_M for x in found), bool(found))
        return _cut_memo[key]

    def still_in(c: float) -> bool:
        return cut_to(c)[1]

    def tried(c: float):  # the cut structure, where this check then finds the two meeting and clear of each other there; else None (still in, or cut too far: they part and nothing is left to bolt)
        made, into, met = cut_to(c)
        return made if met and not into else None

    # the box test (`_stop_short`) can find an end clear that the search finds in the other timber: the search is what is offered against, so the cut is found by it
    most = _cut_most(s, end_line, other)
    lo, hi = 0.0, max(cut, FINE_STEP_M / 4.0)
    anchors = tried(hi) if cut > 0.0 else None
    if anchors is None:  # the box test's cut is short of what the search finds (or past it): grown until they are no longer in each other's space, then narrowed, and a touch more so that they meet face to face
        if not still_in(hi):
            lo, hi = 0.0, hi
        else:
            while hi <= most and still_in(hi):
                lo, hi = hi, hi * 2.0
            if hi > most:
                return None
        for _ in range(16):
            mid = (lo + hi) / 2.0
            lo, hi = (mid, hi) if still_in(mid) else (lo, mid)
        hi += TOUCH_M
        anchors = tried(hi)
        if anchors is None:
            return None
    hi = math.ceil(hi * 1000.0) / 1000.0  # to the millimetre the command gives, and tried at that figure
    made = tried(hi)
    if made is None:
        return None
    return (hi, *made)


BOLT_FACE_LEAST_M = 0.02  # the least stretch over which two bolted timbers face each other, seen along the bolt: a hole and wood round it. A choice of this tool
RUN_ON_MARGIN_M = 0.02  # how far a timber run on past another stands clear of its far face, so that the lap is cut across the whole of it. A choice of this tool
RUN_ON_MOST_M = 0.5  # how far a timber's end is tried run on, at most


def _facing(s: Structure, st: dict) -> dict:
    """How far a meeting's two face each other seen along a bolt, square to both: {"face": metres or None, "from_end": [least, most] metres from the end of the timber that ends there, or None,
    "by": which measure gave it}. The maker's own (pieces.facing_stretch, which the holes are set out by) where it can be read; otherwise this check's own, the overlap of the two
    seen along that line. Kept on disk while at_table looks, and in this process."""
    lines = {x.id: x for x in s.lines}
    ends = _ends_of(st)
    if ends is None or any(lid not in lines for lid, _ in ends):
        return {"face": None, "from_end": None, "by": None}

    def work():
        try:
            from . import pieces
        except ImportError:
            return _own_facing(s, ends)
        try:
            face, where = pieces.facing_stretch(s, st)
            return {"face": face, "from_end": where.get("from_end_m"), "by": "pieces.facing_stretch"}
        except (ValueError, StructureError, ZeroDivisionError):
            return {"face": None, "from_end": None, "by": None}

    key = (tuple((lid, round(at, 6)) for lid, at in ends), tuple(_stable(lines[lid]) for lid, _ in ends))
    if key in _FACES:
        return _FACES[key]
    answer = _kept_or("faces", _disk_key("face", [list(k) for k in key[0]], list(key[1])), work)
    _FACES[key] = answer
    return answer


_FACES: dict = {}  # what _facing gave, by the two lines as filed and the places on them


def _facing_m(s: Structure, st: dict) -> float | None:
    return _facing(s, st)["face"]


OWN_FACE_STEP_M = 0.004  # the grid this check's own facing measure looks on, used only where the maker's cannot be read


def _own_facing(s: Structure, ends) -> dict:
    """This check's own measure of how far two timbers face each other seen along a bolt square to both: each timber's solid within PIECE_M of the meeting, seen along that line
    on a grid of OWN_FACE_STEP_M, and the longest way across where both are seen."""
    lines = {x.id: structure.as_filed(x) for x in s.lines}
    (la, at_a), (lb, at_b) = ends
    a, b = lines[la], lines[lb]
    sa, sb = a.path.station_at(at_a), b.path.station_at(at_b)
    axis = _cross(sa.tangent, sb.tangent)
    n = math.sqrt(sum(c * c for c in axis))
    if n < math.sin(math.radians(RUNNING_DEG)):
        return {"face": None, "from_end": None, "by": "this check's own overlap"}
    axis = tuple(c / n for c in axis)
    u1 = tuple(c / max(1e-12, math.sqrt(sum(x * x for x in v))) for v in [_cross(axis, (1.0, 0.0, 0.0) if abs(axis[0]) < 0.9 else (0.0, 1.0, 0.0))] for c in v)
    u2 = _cross(axis, u1)

    def seen(line, at):
        cells = set()
        lo, hi = max(0.0, at - PIECE_M), min(line.path.length, at + PIECE_M)
        for k in range(int((hi - lo) / OWN_FACE_STEP_M) + 1):
            st = line.path.station_at(lo + k * OWN_FACE_STEP_M)
            for i in range(-4, 5):
                for j in range(-4, 5):
                    p = tuple(c + w * line.width / 2.0 * i / 4 + d * line.depth / 2.0 * j / 4 for c, w, d in zip(st.point, st.width_axis, st.depth_axis))
                    cells.add((round(sum(x * y for x, y in zip(p, u1)) / OWN_FACE_STEP_M), round(sum(x * y for x, y in zip(p, u2)) / OWN_FACE_STEP_M)))
        return cells

    both = seen(a, at_a) & seen(b, at_b)
    if not both:
        return {"face": 0.0, "from_end": None, "by": "this check's own overlap"}
    face = max(math.dist(p, q) for p in both for q in both) * OWN_FACE_STEP_M if len(both) < 400 else OWN_FACE_STEP_M * max(max(x for x, _ in both) - min(x for x, _ in both), max(y for _, y in both) - min(y for _, y in both))
    return {"face": face, "from_end": None, "by": "this check's own overlap"}


def _run_on(s: Structure, folder, st: dict, m: dict) -> list:
    """For a stated bolted meeting whose two do not face each other, where one ends at the other: the flush lap on one layer this timber's house rule asks for. The ending timber run on past
    the other, its end anchor moved along its own way by the least that carries its section clear across the other and RUN_ON_MARGIN_M more, tried against this check and the stems' room;
    then the meeting restated a lap cut half. One move with the restatement to make after it, or one that says why there is none."""
    (la, at_a), (lb, at_b) = _ends_of(st)
    lines = {x.id: x for x in s.lines}
    ending = [(lid, at, other) for (lid, at), other in (((la, at_a), lb), ((lb, at_b), la)) if min(at, structure.as_filed(lines[lid]).path.length - at) <= END_REACH_M]
    if not ending:
        return [{"at": m["at"], "words": f"Neither {la} nor {lb} ends where {st['id']} is, so neither can be run on past the other: move one, or restate it as another kind."}]
    end_id, end_at, other_id = ending[0]
    end_line, other = structure.as_filed(lines[end_id]), structure.as_filed(lines[other_id])
    at_start = end_at <= end_line.path.length / 2.0
    st_end = end_line.path.station_at(0.0 if at_start else end_line.path.length)
    out_way = tuple(-c for c in st_end.tangent) if at_start else tuple(st_end.tangent)
    half = math.hypot(end_line.width, end_line.depth) / 2.0
    stations = list(other.path.stations(0.005))

    def where(e):  # how far the end, run on straight by e, is outside the other timber, and whether it is past the other's centre line
        p = tuple(c + w * e for c, w in zip(st_end.point, out_way))
        q = min(stations, key=lambda x: math.dist(p, x.point))
        return structure.off_section(p, q, other), sum((a - b) * w for a, b, w in zip(p, q.point, out_way)) > 0.0

    entered, clear, out_e = False, None, None
    e = 0.0
    while e <= RUN_ON_MOST_M + 1e-9:
        off, past = where(e)
        entered = entered or off < 0.0
        if entered and past and off >= 0.0 and out_e is None:  # the middle of the end has come out of the far side: the shortest run on worth trying
            out_e = e
        if entered and past and off >= half:
            clear = e
            break
        e += FINE_STEP_M
    if out_e is not None and _table_has("extend"):  # the table runs a timber on: the run on searched from short to long, each length tried as the table makes it
        return _run_on_searched(s, folder, st, m, end_id, other_id, at_start, out_e)
    if clear is None:
        return [{"at": m["at"], "words": f"Run on along its own way, {end_id} never passes through {other_id} within {RUN_ON_MOST_M:g} m, so it cannot be lapped over it: move one of them so that they cross, or restate it as another kind."}]
    by_m = clear + RUN_ON_MARGIN_M
    k = 0 if at_start else len(lines[end_id].path.anchors) - 1
    by = tuple(round(w * by_m, 4) for w in out_way)
    try:
        trial, moved = _nudged(s, end_id, k, by)
    except (ValueError, StructureError) as error:
        return [{"at": m["at"], "words": f"Running {end_id} on past {other_id} does not hold together: {error}."}]
    grown = structure.as_filed(next(x for x in trial.lines if x.id == end_id)).path.length - end_line.path.length if at_start else 0.0
    shifted = []  # run on at its start, every distance along it grows: what is stationed along it, which the table keeps where it was in metres
    if at_start and grown > 0.0:
        def on_end(j):
            return isinstance(j, dict) and j.get("line") == end_id
        moved_meetings = []
        for x in _stated(s):
            if x is not st and any(on_end(j) for j in x.get("joins") or []):
                shifted.append(x.get("id"))
                x = {**x, "joins": [{**j, "at_m": j["at_m"] + grown} if on_end(j) and isinstance(j.get("at_m"), (int, float)) else j for j in x["joins"]]}
            moved_meetings.append(x)
        trial = replace(trial, meetings=moved_meetings)
        shifted += [c.get("id") for c in s.cables if isinstance(c, dict) and ((c.get("kind") == "span" and any(on_end(e) for e in c.get("ends") or []))
                                                                           or (c.get("kind") == "along" and c.get("line") == end_id and ((c.get("from_m") or 0.0) > 0.0 or c.get("to_m") is not None)))]
        shifted += [b.get("id") for b in s.bonds if isinstance(b, dict) and any(on_end(j) for j in b.get("joins") or [])]
        shifted += [x.get("id") for x in s.living_members if isinstance(x, dict) and x.get("along") == end_id]
    here = _pair_at(trial, la, lb, m["at"], max(NEAR_M, PIECE_M))
    lap = {"id": st["id"], "what": "lap", "joins": st["joins"], "cut_share": 0.5}
    if here is None or _as_stated(lap, here)[0] == "no":
        return [{"at": m["at"], "words": f"Run on {_mm(by_m)}, {end_id} still does not pass into {other_id} where a lap could be cut, tried: move one of them, or restate it as another kind."}]
    harm = _harm(s, trial, moved, (la, lb), mean_into=True, stated_id=st["id"])
    if harm:
        return [{"at": m["at"], "words": f"Running {end_id} on {_mm(by_m)} past {other_id}, to lap them, does not pass its trial: " + "; ".join(harm) + "."}]
    new_end = structure.as_filed(next(x for x in trial.lines if x.id == end_id))
    p_end = new_end.path.station_at(0.0 if at_start else new_end.path.length).point
    q = min((x for x in structure.as_filed(next(y for y in trial.lines if y.id == other_id)).path.stations(FINE_STEP_M)), key=lambda x: math.dist(p_end, x.point))
    proud = max(0.0, structure.off_section(p_end, q, other))
    ats = {e["line"]: e["at_m"] for e in here["between"]}
    command = f"python -m bower.table nudge {folder} {end_id} {k} {by[0]:g} {by[1]:g} {by[2]:g}"
    restate = f"python -m bower.table join {folder} {st['id']} {la}@{ats[la]:.4f} {lb}@{ats[lb]:.4f} --what=lap --cut=half"
    copies = sorted(moved - {end_id})
    words = (f"Run {end_id} on past {other_id}: nudge its end anchor {k} {_mm(by_m)} along its own way{' (its copies ' + ', '.join(copies) + ' with it)' if copies else ''}, "
             f"so that it crosses the whole of {other_id} and the middle of its end stands {_mm(proud)} proud of {other_id}'s far side, where the look changes; then lap the two flush on one layer, cut half from each "
             f"(a lap {_mm(-here['gap_m'])} deep in all). Tried against this check, the stems' room, the table's own rules{_bent_too()}")
    move = {"do": "nudge", "line": end_id, "anchor": k, "by_m": list(by), "then": "lap", "proud_mm": round(proud * 1000.0), "at": m["at"], "and_then": restate}
    if shifted:  # not to be taken as it stands: the table would leave these where they were in metres, on a timber now longer at its start
        move["shifts"] = {"by_m": round(grown, 4), "things": shifted}
        move["words"] = (words + f", with every distance along {end_id} grown by {_mm(grown)}. The table keeps {_and_words(shifted)} where {'it is' if len(shifted) == 1 else 'they are'} in metres along {end_id}, "
                         f"so it is not offered to take until a timber run on at its start carries them with it. {command} Restate it then: {restate}")
        return [move]
    move.update({"command": command, "words": f"{words}. {command} Restate it then: {restate}"})
    return [move]


RUN_ON_STEP_M = 0.05  # how much longer each further run on is tried than the one before. A choice of this tool
RUN_ON_TRIES = 5  # how many lengths of run on are tried, from the shortest up. A choice of this tool


def _bolts_to_try(st: dict) -> list:
    """The bolts a restated lap is asked about, in order: the stated one (for a meeting stated bolted), then each other in the catalogue; [None] where there is neither."""
    bolts = [st.get("with")] if st.get("with") and st.get("what") == "bolted" else [None]
    try:
        from . import pieces
        book = pieces.details_book() or {}
        listed = book.get("bolts") or {}
        listed = list(listed) if isinstance(listed, dict) else [x.get("id") for x in listed if isinstance(x, dict)]
        bolts += [x for x in listed if x and x not in bolts]
    except Exception:  # noqa: BLE001 - no catalogue: only the stated bolt is asked about
        pass
    return bolts


def _stub(line, at_start: bool, other) -> float:
    """How far a timber's end runs on past another it has crossed, along its longest edge: from where each of its four edges and its middle come out of the other to its end, the most."""
    st = line.path.station_at(0.0 if at_start else line.path.length)
    back = tuple(c for c in st.tangent) if at_start else tuple(-c for c in st.tangent)
    stations = [x for x in other.path.stations(0.005) if math.dist(x.point, st.point) <= RUN_ON_MOST_M + PIECE_M] or list(other.path.stations(0.005))
    most = 0.0
    for i, j in ((0, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
        base = tuple(c + w * line.width / 2.0 * i + d * line.depth / 2.0 * j for c, w, d in zip(st.point, st.width_axis, st.depth_axis))
        t = 0.0
        while t <= RUN_ON_MOST_M + PIECE_M:
            p = tuple(c + b * t for c, b in zip(base, back))
            q = min(stations, key=lambda x: math.dist(p, x.point))
            if structure.off_section(p, q, other) < 0.0:
                most = max(most, t)
                break
            t += 0.005
    return most


def _lengths_said(failed: list) -> str:
    """Each run on tried and why it did not pass, the lengths with the same reason said together: "at 120 and 170 mm, Y and Z would then pass into each other"."""
    by_why = {}
    for e, why in failed:
        by_why.setdefault(why, []).append(e)
    return "; ".join(f"at {_and_words([str(round(e * 1000.0)) for e in es])} mm, {why}" for why, es in by_why.items())


def _run_on_searched(s: Structure, folder, st: dict, m: dict, end_id: str, other_id: str, at_start: bool, out_e: float) -> list:
    """The run on past the other and flush lap, as the table's `extend` makes it, searched from short to long: first the least that brings the middle of the end out of the other's
    far side and RUN_ON_MARGIN_M more, then RUN_ON_STEP_M longer each time, RUN_ON_TRIES lengths at most and never past RUN_ON_MOST_M. Each length is tried against this check (the two then
    cross where a lap can be cut), the table's own rules and the stems' room (`_harm`, which names a third timber the run on would pass into), and the maker's check of the lap with the
    stated bolt, fewer of them, or another in the catalogue. The shortest that passes is offered as one change of two moves; where none does, what stood in the way at each length."""
    (la, at_a), (lb, at_b) = _ends_of(st)
    lines = {x.id: x for x in s.lines}
    end_line = structure.as_filed(lines[end_id])
    first = out_e + RUN_ON_MARGIN_M
    lengths = []
    for k in range(RUN_ON_TRIES):
        e = round(min(first + k * RUN_ON_STEP_M, RUN_ON_MOST_M), 4)
        if not lengths or e > lengths[-1] + 1e-6:
            lengths.append(e)
    lap = {"id": st["id"], "what": "lap", "joins": st["joins"], "cut_share": LAP_SHARE}
    bolts = _bolts_to_try(st)
    stated_count = st.get("count") if isinstance(st.get("count"), int) and st["count"] > 0 and st.get("what") == "bolted" else None
    stated_with = st.get("with") if st.get("what") == "bolted" else None
    pair = {la, lb}
    failed = []  # (length, why), each length that did not pass
    maker_only = True
    for added in lengths:
        try:
            trial, moved, fallen = _extended(s, end_id, at_start, added)
        except (ValueError, StructureError) as error:
            failed.append((added, f"it does not hold together ({error})"))
            maker_only = False
            continue
        if fallen:
            failed.append((added, "the table would leave " + _and_words(sorted({str(w) for w, _, _ in fallen})) + f" off {end_id}"))
            maker_only = False
            continue
        here = _pair_at(trial, la, lb, m["at"], max(NEAR_M, PIECE_M))
        if here is None or _as_stated(lap, here)[0] == "no":
            failed.append((added, f"its end is still in {other_id}, where a lap cannot be cut"))
            maker_only = False
            continue
        harm = _harm(s, trial, moved, (la, lb), mean_into=True, stated_id=st["id"])
        if harm:
            failed.append((added, "; ".join(harm)))
            maker_only = False
            continue
        ats = {e["line"]: e["at_m"] for e in here["between"]}
        base = {"id": st["id"], "what": "lap", "cut_share": LAP_SHARE, "joins": [{"line": la, "at_m": round(ats[la], 4)}, {"line": lb, "at_m": round(ats[lb], 4)}],
                **{k: st[k] for k in ("holds",) if st.get(k) is not None}}  # as the join restates it
        lapped_of = lambda lap_now: replace(trial, meetings=[lap_now if isinstance(x, dict) and x.get("id") == st["id"] else x for x in trial.meetings])  # noqa: E731 - the whole trial, the meeting restated:
        # the maker is asked of the whole design, never of the two alone (the cut of a lap is the whole design's order's; a fixing or route in the notch is the maker's no too)
        maker, fits, count = None, None, None
        tries = [(bolt, n) for bolt in bolts for n in ([stated_count] + list(range(stated_count - 1, 0, -1)) if stated_count and bolt else [stated_count])]
        none_fits = set()  # bolts the maker says not even one of fits here: fewer of them are not asked (they would give the same no, and the first refused is already kept)
        for bolt, n in tries:  # the stated bolts first, then fewer of them, then each other bolt in the catalogue: the first the maker's check says no to nothing of
            if bolt in none_fits:
                MAKER_SPARED.append((st["id"], bolt, n))
                continue
            lap_now = {**base, **({"with": bolt} if bolt else {}), **({"count": n} if n else {})}
            lapped = lapped_of(lap_now)
            maker_key = (lap_now, _order_key(lapped), json.dumps([lapped.cables, lapped.ties, lapped.routes], sort_keys=True, default=repr), _details_key())
            nos = _kept_or("faces", _disk_key("maker-first-id", *maker_key), lambda: {"nos": _maker_nos(lapped, st["id"])})["nos"]  # whether it says no: its first pass, by identity
            if not nos:
                fits, count = bolt, n
                break
            maker = maker or (lapped, maker_key, nos)
            if bolt and any(e.get("no_count_fits") for e in nos):
                none_fits.add(bolt)
        if fits is None and maker:
            lapped, maker_key, first = maker  # the words of the first refused, as the maker's whole answer says the same nos (by identity): asked only for the words shown
            said = _said_as(first, _kept_or("faces", _disk_key("maker-id", *maker_key), lambda: {"nos": _maker_nos(lapped, st["id"], cures=True)})["nos"])
            failed.append((added, f"the lap passes this check, but not the maker's with any bolt in the catalogue ({', '.join(b for b in bolts if b) or 'none listed'}): " + "; ".join(said)))
            continue
        restate = f"python -m bower.table join {folder} {st['id']} {la}@{ats[la]:.4f} {lb}@{ats[lb]:.4f} --what=lap --cut=half"
        if fits is not None and (fits != stated_with or count != stated_count):
            restate += f" --with={fits}" + (f" --count={count}" if count else "")
        new_end = structure.as_filed(next(x for x in trial.lines if x.id == end_id))
        p_end = new_end.path.station_at(0.0 if at_start else new_end.path.length).point
        other_now = structure.as_filed(next(y for y in trial.lines if y.id == other_id))
        q = min(other_now.path.stations(FINE_STEP_M), key=lambda x: math.dist(p_end, x.point))
        proud = max(0.0, structure.off_section(p_end, q, other_now))
        stub = _stub(new_end, at_start, other_now)
        copies = sorted(moved - {end_id})
        command = f"python -m bower.table extend {folder} {end_id} --{'start' if at_start else 'end'}={added:.4f}"
        stated_said = f"{stated_count or ''} {stated_with or ''}".strip()
        bolted = "" if not fits else (f", held with {count or ''} {fits}".replace("  ", " ") + ("" if (fits, count) == (stated_with, stated_count) else f", not the stated {stated_said}, for which the maker's check finds too little wood" if stated_with else ""))
        shorter = ""
        if failed:
            shorter = " A shorter run on was tried first and did not pass: " + _lengths_said(failed) + "."
        words = (f"Run {end_id} on {_mm(added)} past {other_id} at its {'start' if at_start else 'end'}, straight along its own way, everything stated along it kept where it is"
                 f"{' (its copies ' + ', '.join(copies) + ' with it)' if copies else ''}: a stub of {end_id} then stands proud of {other_id} by up to {_mm(stub)} along its longest edge "
                 f"(the middle of its end stands {_mm(proud)} proud of {other_id}'s far side). That stub shows, and how it looks "
                 f"is the designer's to judge. Then lap the two flush on one layer where they cross, {ats[la]:.2f} m along {la} and {ats[lb]:.2f} m along {lb}, cut half from each "
                 f"(a lap {_mm(-here['gap_m'])} deep in all){bolted}. The shortest run on of those tried that passes this check, the stems' room, the table's own rules{_bent_too().replace(' and ', ', ')} "
                 f"and the maker's check (the notch fits, no hole lands in it, the bolts have their wood).{shorter} {command} Restate it then: {restate}")
        return [{"do": "extend", "line": end_id, "end": "start" if at_start else "end", "by_m": round(added, 4), "then": "lap", "proud_mm": round(proud * 1000.0), "stub_mm": round(stub * 1000.0),
                 "at": m["at"], "command": command, "and_then": restate, "words": words}]
    said = _lengths_said(failed)
    if maker_only:
        return [{"at": m["at"], "words": f"Running {end_id} on past {other_id} and lapping them passes this check, but not the maker's with any bolt in the catalogue, at any length tried: {said}."}]
    return [{"at": m["at"], "words": f"Running {end_id} on past {other_id} to lap them, tried from {_mm(lengths[0])} to {_mm(lengths[-1])}, passes at no length: {said}. "
                                     f"Move what stands in the way, or redraw the end so that it crosses {other_id}, or restate it as another kind."}]


def _onto_face(s: Structure, folder, st: dict, m: dict) -> list:
    """For a stated bolted meeting whose two do not face each other enough along the bolt: the run on past the other and lap (`_run_on`), and where that is not offered, the end brought
    across onto the other's face (`_end_moves`), each tried. Where neither passes, the words of both."""
    ran = _run_on(s, folder, st, m)
    if any("command" in x for x in ran):
        return ran
    move, why_not = _end_moves(s, folder, m, "face", st)
    if move is not None:
        return [move] + ran
    if why_not and all(KINK in w or "stacking it" in w for w in why_not):
        return ran + [{"at": m["at"], "words": "The end can be brought onto the other's face only by " + ("stacking it, out of the layer" if any("stacking it" in w for w in why_not) else "bending it too tight")
                       + f", so the cure is to redraw it, not to nudge it: {'; '.join(why_not)}."}]
    return ran + ([{"at": m["at"], "words": "Nor does bringing the end onto the other's face pass its trial: " + "; ".join(why_not) + "."}] if why_not else [])


def _details_key() -> str:
    """The book of details as the maker reads it (pieces.details_book), for a key of what the maker said: a changed book is never served an old answer."""
    try:
        from . import pieces as P
        return json.dumps(P.details_book(), sort_keys=True, default=repr)
    except Exception:  # noqa: BLE001 - no book to read: said as such in the key
        return "no book"


def _table_has(move: str) -> bool:
    """Whether the table takes a move by this name (read from its list of moves, so that an offer is commanded only once the table can make it)."""
    try:
        from . import table as T
    except ImportError:
        return False
    return move in getattr(T, "MOVES", ())


MAKER_SPARED = []  # (meeting id, bolt, count) each try of fewer bolts not asked, since the maker said not even one of that bolt fits there: read by the tests, which count work
MAKER_ASKED = []  # (meeting id, cures) each time `_maker_nos` asked the maker's check afresh: read by the tests, which count work, never time


def _maker_nos(s: Structure, meeting_id: str, cures: bool = False) -> list:
    """What the maker's check (making.send) says no to about one meeting: [{"identity": [check, kind, about sorted, how many of that identity came before it + 1], "text": its words}],
    empty where it says none. Where it cannot be run here, one entry of identity ["maker", "not run", [meeting id], 1]: said, never taken as a pass.
    Asked as a first pass (cures False: none of the maker's own cures is tried inside this trial), which says no to the same things as the whole answer; its words may differ
    (a bolt short of wood: the whole answer adds the wider sections it tried), so the words a designer reads are asked with `cures` True, once, and matched by identity (_said_as)."""
    try:
        from . import making
        MAKER_ASKED.append((meeting_id, cures))
        _, notes, _ = making.send_check(s, cures=cures)
    except Exception as error:  # the maker's check could not be run here: said, not taken as a pass
        return [{"identity": ["maker", "not run", [meeting_id], 1], "text": f"the maker's check could not be run ({type(error).__name__})"}]
    out, seen = [], {}
    for n in notes:
        if n.get("says") != "no" or meeting_id not in (n.get("about") or []):
            continue
        base = (str(n.get("check")), str(n.get("kind") or kind_word(n)), tuple(sorted(str(a) for a in n.get("about") or [])))
        seen[base] = seen.get(base, 0) + 1
        entry = {"identity": [base[0], base[1], list(base[2]), seen[base]], "text": n.get("text", "")}
        would = (n.get("figures") or {}).get("would")
        if isinstance(would, dict) and "count" in would and would["count"] is None and isinstance(would.get("across"), dict):
            entry["no_count_fits"] = True  # the maker's own figure: too narrow across, seen along the bolt, for even one of this bolt (pieces: `would` count None, `across`); fewer cannot cure it
        out.append(entry)
    return out


def _said_as(first: list, whole: list) -> list:
    """The words a designer reads for the maker's first-pass nos (`first`), each in the whole answer's words for the same no by identity (`whole`), never matched by text;
    a no the whole answer does not give (it cured or folded it) keeps its first-pass words. Only the nos of the first pass are said: they decided the trial."""
    by_id = {json.dumps(e["identity"]): e["text"] for e in whole}
    return [by_id.get(json.dumps(e["identity"]), e["text"]) for e in first]


JUDGE_RAISES = False  # set to see a fault itself, where the look would say it could not judge: for the tests and for mending


def _judged(work, m: dict) -> list:
    """The moves worked out for a meeting, or, where working them out fails on a design this check did not foresee, one move that says it could not judge them: a check never stops a look."""
    try:
        return work()
    except Exception as error:  # noqa: BLE001 - whatever an odd design throws, the look goes on and says so
        if JUDGE_RAISES:
            raise
        return [{"at": m.get("at"), "words": f"This check could not work out a cure here ({type(error).__name__}: {error}), so it offers none: move the timbers by hand, and look again."}]


def _short(note: dict, words: str) -> dict:
    """A note with the short name of its kind of trouble (`short`): the same plain words for every open note of that kind, no ids, no figures. A fine note has none."""
    if note.get("says") != "fine":
        note["short"] = words
    return note


def _stated_short(what, says: str, unfacing: bool, m: dict) -> str:
    """The short name of the trouble at a stated meeting."""
    if says == "no":
        if what == "bolted":
            return "bolted with nothing to bolt through" if unfacing else "bolted, but they pass into each other"
        return {"lap": "a lap, but neither passes into the other", "bound": "bound, but not side by side", "splice": "a splice where two ends do not meet"}.get(what, "a meeting of no kind this check knows")
    return {"lap": "a lap to cut", "bolted": "a bolted meeting to make", "bound": "a binding to make", "splice": "a splice to cut"}.get(what, "a meeting to make")


def _found_short(m: dict) -> str:
    """The short name of the trouble where two timbers meet and nothing is stated."""
    if m["word"] == "near":
        return "two timbers nearly meet"
    if m["gap_m"] < -TOUCH_M and m["ends"] and m["word"] != "running_together":
        return "an end runs into another timber"
    return {"crossing": "two timbers cross, nothing stated", "running_together": "two timbers run together, nothing stated"}.get(m["word"], "two timbers touch, nothing stated")


def _and_words(names: list) -> str:
    names = [str(x) for x in names]
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def _as_stated(stated: dict, m: dict) -> tuple[str, str]:
    """What a stated meeting takes, set against what is found at its place."""
    (a, b), what, gap = m["between"], stated.get("what"), m["gap_m"]
    sid = stated["id"]
    where = f"{a['at_m']:.2f} m along {a['line']} and {b['at_m']:.2f} m along {b['line']}"
    into = gap < -TOUCH_M
    if what == "lap":
        if not into:
            return "no", f"{sid} is stated a lap, but {a['line']} and {b['line']} do not pass into each other there, {where}: {'they touch' if gap <= TOUCH_M else f'they are {_mm(gap)} apart'}, so there is nothing to lap."
        if m["word"] == "crossing" and "lap" in m:
            _, text, _ = _say({**m, "ends": []})
            return "costs", f"{sid} is stated a lap. " + text
        depth = -gap
        return "costs", (f"{sid} is stated a lap: {a['line']} and {b['line']} pass {_mm(depth)} into each other there, {where}, at {_deg(m['angle_deg'])}, "
                         f"so each is notched {_mm(LAP_SHARE * depth)} and {_mm((1 - LAP_SHARE) * depth)} deep if they are to lie flush. This is geometry only: nobody has asked whether what is left of each is enough.")
    if what == "bolted":
        if into:
            return "no", f"{sid} is stated bolted, but {a['line']} and {b['line']} pass {_mm(-gap)} into each other there, {where}, and a bolt cannot hold two timbers that are in each other's space (more than {_mm(TOUCH_M)} in, this tool's own tolerance for touching)."
        held = "face to face, with no gap between them" if gap <= TOUCH_M else f"through the {_mm(gap)} gap between them, which takes a spacer that thick"
        return "costs", f"{sid} is stated bolted: {a['line']} and {b['line']} meet at {_deg(m['angle_deg'])}, {where}, and are bolted {held}. Nothing here says which bolt, or whether it is enough."
    if what == "bound":
        if gap < -BOUND_INTO_M or m["angle_deg"] > BOUND_DEG:
            why = (f"they pass {_mm(-gap)} into each other" + (f" at {_deg(m['angle_deg'])} to each other" if m["angle_deg"] > BOUND_DEG else "")) if gap < -BOUND_INTO_M else f"they lie at {_deg(m['angle_deg'])} to each other"
            return "no", (f"{sid} is stated bound, but {a['line']} and {b['line']} are not side by side there, {where}: {why}. Bound timbers lie flank to flank, passing into each other by no more than "
                          f"{_mm(BOUND_INTO_M)} and within {BOUND_DEG:g} degrees of each other (both this tool's own choice); otherwise nothing can be glued or strapped without a cut nobody has stated.")
        over = stated.get("over_m")
        length = f"over the {over:g} m stated (they are found together over {together_m(m):.2f} m)" if isinstance(over, (int, float)) and not isinstance(over, bool) else f"over the {together_m(m):.2f} m they are found together"
        gap_words = f"passing {_mm(-gap)} into each other at most" if into else "against each other" if gap <= TOUCH_M else f"{_mm(gap)} apart at the closest"
        return "costs", f"{sid} is stated bound: {a['line']} and {b['line']} are bound {length}, {gap_words}, at {_deg(m['angle_deg'])} to each other. Nothing here says with what, or whether it holds."
    if what == "splice":
        ends = set(m["ends"])
        if a["line"] in ends and b["line"] in ends and a["line"] != b["line"]:
            return "costs", f"{sid} is stated a splice: an end of {a['line']} and an end of {b['line']} meet there, {where}, at {_deg(m['angle_deg'])}, over {max(m['over_m']):.2f} m. Nothing here says how the splice is cut or held."
        return "no", f"{sid} is stated a splice, but a splice is where two ends meet, and {' and '.join(sorted({a['line'], b['line']} - ends)) or 'neither'} has no end there, {where}."
    return "no", f"{sid} says it is {what!r}, which is none of lap, bolted, bound or splice."


# --- offers finished: two steps as one, and the wants each would break ---------------------------------

WANTS_TRIED = ("glue-lines", "largest-piece", "clear-height", "apart")  # the wants whose measure is this table's own and quick, and so tried with each offer; those the plants, the sun or the standing voices measure are not
_WEIGHED: dict = {}  # each line's glue lines as the maker's rule weighs it, by the line as filed
_WANTS_MEMO: dict = {}  # what each offer's trial did to the wants, by the offer's commands and everything the trial reads


def _verb(command: str) -> str:
    """A table command, said short: its move and what it is of ("nudge B4", "join MT.5")."""
    parts = command.split()
    return f"{parts[3]} {parts[5]}" if len(parts) > 5 else command


def _apply(s: Structure, command: str) -> Structure | None:
    """A table command made on a copy of the structure in memory, as the table would make it, for the moves offers here are made of (nudge, extend, join); None for any other."""
    import shlex

    try:
        args = shlex.split(command.replace("\\", "/"))[3:]
    except ValueError:
        return None
    if len(args) < 3:
        return None
    move, rest = args[0], args[2:]
    lines = {x.id for x in s.lines}
    try:
        if move == "nudge" and len(rest) == 5 and rest[0] in lines:
            return _nudged(s, rest[0], int(rest[1]), tuple(float(x) for x in rest[2:5]))[0]
        if move == "extend" and len(rest) == 2 and rest[0] in lines and rest[1].startswith(("--start=", "--end=")):
            key, _, value = rest[1].partition("=")
            trial, _, fallen = _extended(s, rest[0], key == "--start", float(value))
            return None if fallen else trial
        if move == "join" and len(rest) >= 4:
            mid, ends = rest[0], rest[1:3]
            opts = dict(a[2:].split("=", 1) for a in rest[3:] if a.startswith("--") and "=" in a)
            joins = [{"line": e.split("@")[0], "at_m": float(e.split("@")[1])} for e in ends]
            was = next((x for x in _stated(s) if x.get("id") == mid), {})
            meeting = {**{k: v for k, v in was.items() if k not in ("joins", "what")}, "id": mid, "what": opts.get("what", was.get("what")), "joins": joins}
            for key, field, kind in (("over", "over_m", float), ("with", "with", str), ("count", "count", int), ("made", "made", str), ("holds", "holds", str)):
                if key in opts:
                    meeting[field] = kind(opts[key])
            if "cut" in opts:
                meeting["cut_share"] = {"half": 0.5, "first": 1.0, "second": 0.0}.get(opts["cut"], None) if opts["cut"] in ("half", "first", "second") else float(opts["cut"])
            return replace(s, meetings=[x for x in s.meetings if not (isinstance(x, dict) and x.get("id") == mid)] + [meeting])
        if move == "restring" and len(rest) >= 2:  # a cable's fixing moved along (--from/--to; a span's as <line>@<m>), its copies with it as the table's restring carries them
            opts = dict(a[2:].split("=", 1) for a in rest[1:] if a.startswith("--") and "=" in a)
            cable = next((c for c in s.cables if isinstance(c, dict) and c.get("id") == rest[0]), None)
            if cable is None or not opts or set(opts) - {"from", "to"}:
                return None
            new = dict(cable)
            if cable.get("kind") == "span":
                ends = [dict(e) for e in cable.get("ends") or []]
                for k, key in ((0, "from"), (1, "to")):
                    if key in opts:
                        lid, _, at = opts[key].partition("@")
                        if lid not in lines:
                            return None
                        ends[k] = {"line": lid, "at_m": float(at)}
                new["ends"] = ends
            else:
                for key, field in (("from", "from_m"), ("to", "to_m")):
                    if key in opts:
                        new[field] = float(opts[key])
            return _with_copies_of(s, new)
    except (ValueError, KeyError, IndexError, TypeError, StructureError):
        return None
    return None


def _with_copies_of(s: Structure, cable: dict) -> Structure:
    """The structure with one cable changed, and each copy of it already there changed with it, by the table's own rule for a cable's copies (table._with_copies, as the
    table's restring carries them); the cable alone where the table cannot carry them here."""
    try:
        from . import table as T  # imported here, since the table imports this module
        made, _ = T._with_copies(s, cable)
    except Exception:  # noqa: BLE001 - copies that cannot be carried: the cable alone, and what is tried after says what it finds
        made = {cable["id"]: cable}
    return replace(s, cables=[made.get(c.get("id"), c) if isinstance(c, dict) else c for c in s.cables])


THREE_WORK = {"tried": 0}  # fixings moved clear of an offered lap's notch and the whole change tried: counted, so a test can count work


def _fixing_cleared(s: Structure, commands: list, laps: list, hit: list, folder) -> tuple[list, str] | None:
    """An offer that runs on and laps (`commands`) whose lap would be cut where a cable is fixed (`hit`): the fixing moved the least it needs along its own timber to clear
    the notch, then the offer's own moves, as one change. The place is found on the design with the run-on and the lap made, against the maker's notch there; the
    restring is put first, in the design's own measure along the timber (where the run-on lengthens that timber at its start, the fixing's place is shifted back by as
    much). Tried whole before it is offered: every move made in memory, and then no cable fixed in any lap's notch that was not so before. (restring commands, words), or
    None where no place clears it or the whole does not hold."""
    THREE_WORK["tried"] += 1
    made = s
    for c in commands:
        made = _apply(made, c) if made is not None else None
    if made is None:
        return None
    by_cable = {}
    said = []
    for cid, lid, at, mid in hit:
        place = notch_clear_place(made, lid, at)  # the maker's notch, the lap made: the offer is being built, not screened
        before = next((c for c in s.cables if isinstance(c, dict) and c.get("id") == cid), None)
        after = next((c for c in made.cables if isinstance(c, dict) and c.get("id") == cid), None)
        if place is None or before is None or after is None:
            return None
        k = next((i for i, (l_, a_) in enumerate(_fixing_places(after)) if l_ == lid and isinstance(a_, (int, float)) and abs(a_ - at) < 1e-9), None)
        if k is None:
            return None
        was = _fixing_places(before)[k][1]
        to = place[0] - (at - was)  # in the design's own measure along the timber, before the run-on
        by_cable.setdefault(cid, (before, {}))[1][k] = (lid, to)
        said.append(f"{cid}'s fixing on {lid} from {was:.2f} m to {to:.2f} m along it, {_mm(place[1])}, clear of {mid}'s notch with {_mm(NOTCH_CLEAR_M)} to spare (the maker's notch, worked out with the lap made)")
    restrings = []
    for cid, (cable, moved) in by_cable.items():
        if cable.get("kind") == "span":
            parts = [f"--{'from' if k == 0 else 'to'}={lid}@{to:.4f}" for k, (lid, to) in sorted(moved.items())]
        else:
            ends = {0: float(cable.get("from_m") or 0.0), 1: cable.get("to_m")}
            ends.update({k: to for k, (_, to) in moved.items()})
            if isinstance(ends[1], (int, float)) and ends[0] >= ends[1]:  # the fixing would pass the cable's other end
                return None
            parts = [f"--{'from' if k == 0 else 'to'}={to:.4f}" for k, (_, to) in sorted(moved.items())]
        restrings.append(f"python -m bower.table restring {folder} {cid} " + " ".join(parts))
    whole = s
    for c in restrings + commands:
        whole = _apply(whole, c) if whole is not None else None
    if whole is None:
        return None
    was_in = {(c, l_, m_) for c, l_, _, m_ in fixings_in_notches(s)}
    if any((c, l_, m_) not in was_in for c, l_, _, m_ in fixings_in_notches(whole)):
        return None
    harm = _moved_fixing_harm(s, whole, sorted(by_cable), folder)
    if harm:
        return "; ".join(harm)
    return restrings, "; ".join(said)


MOVED_FIXING_ASK = []  # (cable ids, which check) each time a moved fixing was put to the room or reach check: read by the tests, which count work


def _moved_fixing_harm(s: Structure, whole: Structure, cables: list, folder) -> list:
    """What moving these cables' fixings does that the room check (their spans clear, asked as a first pass) or the reach check (their fixings within reach) did not say
    of the design as drawn: each new no about one of them, by identity (check, kind, about), in the check's own words. Empty where neither says anything new."""
    out = []
    ids = set(cables)

    def nos(notes):
        found = {}
        for n in notes:
            if n.get("says") == "no" and ids & set(n.get("about") or []):
                key = (n.get("check"), n.get("kind") or kind_word(n), tuple(sorted(str(a) for a in n.get("about") or [])))
                found.setdefault(key, n.get("text", ""))
        return found

    try:
        from . import room
        MOVED_FIXING_ASK.append((tuple(cables), "room"))
        was, now = (nos(room.check(x, folder, tried=False, cures=False)[1]) for x in (s, whole))
        out += [f"the room check would then say: {now[k].rstrip('.')}" for k in now if k not in was]
    except Exception as error:  # noqa: BLE001 - a check that cannot be run here: said, not taken as a pass
        out.append(f"the room check could not be asked of it ({type(error).__name__})")
    try:
        from . import reach
        book = reach.book_of_care()
        MOVED_FIXING_ASK.append((tuple(cables), "reach"))
        reach._TRYING.append(True)  # its own lower-fixing offer is a cure: not looked for inside this trial
        try:
            was, now = (nos(reach.check(x, book, folder)[1]) for x in (s, whole))
        finally:
            reach._TRYING.pop()
        out += [f"the reach check would then say: {now[k].rstrip('.')}" for k in now if k not in was]
    except Exception as error:  # noqa: BLE001 - as above
        out.append(f"the reach check could not be asked of it ({type(error).__name__})")
    return out


def _want_readings(s: Structure, wants: list, folder) -> dict:
    """What the table's own measures read of a structure, for each want they measure: {want id: the reading wants.py makes of it (lo, hi, words), or words where none}."""
    from . import wants as W

    whats = {w["what"] for w in wants}
    notes = []
    if "glue-lines" in whats:
        book = _making_book()
        if book is not None:
            from . import making

            weighed = {}
            for x in s.lines:
                key = _stable(x)
                if key not in _WEIGHED:
                    if len(_WEIGHED) > MEMO_MOST:
                        _WEIGHED.clear()
                    try:
                        _WEIGHED[key] = making.weigh(making.laminate(structure.as_filed(x), book))
                    except Exception:  # noqa: BLE001 - a curve the maker's rule cannot read: not counted, as the maker's own count leaves it
                        _WEIGHED[key] = None
                if _WEIGHED[key] is not None:
                    weighed[x.id] = _WEIGHED[key]
            text, figures = making.count(weighed)
            notes.append({"check": "making.count", "about": [], "says": "fine", "text": text, "figures": figures})
    if "largest-piece" in whats:
        from . import travel

        notes += travel.check(s, travel.book(), None, folder=folder, cures=False)[1]  # travel.book_path decides where the book is read from
    if "clear-height" in whats and s.places:
        from . import places

        notes += places.check(s, cures=False)[1]  # the want reads only the clear-height figures: no nudge out of a place is solved inside this trial
    if "apart" in whats and s.blocks:
        from . import blocks

        notes += blocks.check(s, folder)[1]
    out = {}
    for w in wants:
        mine = [n for n in notes if n.get("check") == W.WHAT[w["what"]]["check"]]
        try:
            out[w["id"]] = W.READ[w["what"]](s, w, mine) if mine else None
        except Exception:  # noqa: BLE001 - a reading that cannot be made: nothing said of it
            out[w["id"]] = None
    return out


def _wants_of(s: Structure, folder) -> list:
    try:
        from . import wants as W
    except ImportError:
        return []
    try:
        found = W.of_(s, folder)
    except Exception:  # noqa: BLE001 - wants that cannot be read: none tried
        return []
    return [w for w in found if isinstance(w, dict) and isinstance(w.get("id"), str) and w.get("what") in WANTS_TRIED and not W._faults(s, w)]


def _broken(s: Structure, trial: Structure, wants: list, before: dict, folder) -> list:
    """The wants an offer's trial breaks: each that holds, or is not known, as drawn and is not held after it; or is not held and is taken further from what is wanted. [(id, words)]."""
    from . import wants as W

    after = _want_readings(trial, wants, folder)
    out = []
    for w in wants:
        b, a = before.get(w["id"]), after.get(w["id"])
        if not isinstance(a, dict):
            continue
        now = W._judge(a["lo"], a["hi"], w)
        was = W._judge(b["lo"], b["hi"], w) if isinstance(b, dict) else "unknown"
        worse = isinstance(b, dict) and ((w.get("most") is not None and a["lo"] > b["lo"] + W.EPS) or (w.get("least") is not None and a["hi"] < b["hi"] - W.EPS))
        if now == "no" and (was != "no" or worse):
            unit = W.WHAT[w["what"]]["unit"]
            out.append((w["id"], f"{w['id']} ({w['what']}, {W._wanted(w, unit)}): after it {a['words']}"))
    return out


NOTCH_CLEAR_M = 0.03  # a fixing this near a lap's notch, or in it, is in the way of the cut. A choice of this tool


NOTCH_ASK = []  # (meeting id, line) each time the maker's notch was asked (pieces.lap_notch), not served from what this check keeps: read by the tests, which count work
_NOTCH_KEPT: dict = {}  # {(the lap as stated, which timber, the whole design's order key): (from_m, to_m, by, why)}: the maker's notch asked once a lap and timber and design


def _order_key(s: Structure):
    """What the maker's cut of a lap turns on: the whole design's order, read by the maker's own key for it (pieces._state_key: every timber, the meetings as stated, the feet,
    the books), read afresh each time (a structure changed in place is never served an old key); None where it cannot be read, and then nothing is kept."""
    try:
        from . import pieces as P
        return repr(P._state_key(s))
    except Exception:  # noqa: BLE001 - a key that cannot be read: the notch asked afresh
        return None


def notch_of(s: Structure, st: dict, lid: str, trials=()) -> tuple | None:
    """Where a stated lap is cut along one of its two timbers, NOTCH_CLEAR_M more each side: (from_m, to_m, by, why), `by` "maker" or "approximated".

    The maker's notch (pieces.lap_notch, the figures only) where the lap is stated: along the timber, the slot's length there (its true width, a leaning timber's lean
    counted) and, where the other crosses at a skew, the slant of the slot across this timber's whole width. One fact, one place: the notch is the maker's, not worked
    out again here. Approximated (the other's larger side over the sine of their angle) only for a lap not yet stated, a trial of a join (its id in `trials`), or where
    the maker cuts no notch there as drawn; `why` says which."""
    lines = {x.id: x for x in s.lines}
    ends = _ends_of(st)
    if st.get("what") != "lap" or ends is None or any(x not in lines for x, _ in ends) or ends[0][0] == ends[1][0] or lid not in (ends[0][0], ends[1][0]):
        return None
    (la, at_a), (lb, at_b) = ends
    at, other = (at_a, lb) if lid == la else (at_b, la)
    key, stated = None, st.get("id") not in set(trials or ())
    if stated:
        order = _order_key(s)  # the cut as the order makes it turns on the whole design, not the lap's two timbers alone
        key = None if order is None else (json.dumps(st, sort_keys=True, default=repr), lid, order)
        if key is not None and key in _NOTCH_KEPT:
            return _NOTCH_KEPT[key]
        from . import pieces as P

        NOTCH_ASK.append((st.get("id"), lid))
        try:
            cut = P.lap_notch(s, st, lid, samples=False)
        except (KeyError, ValueError, TypeError, ZeroDivisionError, StructureError):
            cut = None
        if cut is not None and isinstance(cut.get("at_m"), (int, float)) and isinstance(cut.get("length_m"), (int, float)):
            half = cut["length_m"] / 2.0 + (cut.get("across_m") or 0.0) / 2.0 * abs(math.tan(math.radians(min(abs(cut.get("skew_deg") or 0.0), 80.0))))
            found = (cut["at_m"] - half - NOTCH_CLEAR_M, cut["at_m"] + half + NOTCH_CLEAR_M, "maker", "the maker's notch")
            if key is not None:
                if len(_NOTCH_KEPT) > MEMO_MOST:
                    _NOTCH_KEPT.clear()
                _NOTCH_KEPT[key] = found
            return found
    filed = {x: structure.as_filed(lines[x]) for x in (la, lb)}
    try:
        ta, tb = (filed[x].path.station_at(min(max(a, 0.0), filed[x].path.length)).tangent for x, a in ends)
    except ValueError:
        return None
    sin = max(math.sin(math.radians(_angle_deg(ta, tb))), 0.2)
    half = max(filed[other].width, filed[other].depth) / sin / 2.0 + NOTCH_CLEAR_M
    why = "approximated, the lap not stated yet" if not stated else "approximated, the maker cutting no notch there as drawn"
    found = (at - half, at + half, "approximated", why)
    if key is not None:
        _NOTCH_KEPT[key] = found
    return found


def notches(s: Structure, only_lines=None, trials=(), only_meetings=None) -> dict:
    """Where each stated lap is cut along each of its two timbers: {line: [(from_m, to_m, meeting id)]}, NOTCH_CLEAR_M more each side (notch_of: the maker's notch, or
    approximated for a lap in `trials`). Only along those lines, and of those meetings, where given: the maker is asked only of a timber something wants to know about,
    and always of the whole structure `s` (a lap's cut is a fact of the whole design's order, never of a part of it)."""
    out = {}
    for st in _stated(s):
        ends = _ends_of(st)
        if st.get("what") != "lap" or ends is None or (only_meetings is not None and st.get("id") not in only_meetings):
            continue
        for lid, _ in ends:
            if only_lines is not None and lid not in only_lines:
                continue
            cut = notch_of(s, st, lid, trials)
            if cut is not None:
                out.setdefault(lid, []).append((cut[0], cut[1], st.get("id")))
    return out


def _fixing_places(c: dict) -> list:
    return ([(e.get("line"), e.get("at_m")) for e in c.get("ends") or [] if isinstance(e, dict)] if c.get("kind") == "span" else
            [(c.get("line"), c.get("from_m") or 0.0)] + ([(c.get("line"), c["to_m"])] if isinstance(c.get("to_m"), (int, float)) else []))


def fixings_in_notches(s: Structure, only_meetings=None, trials=()) -> list:
    """Each cable fixing that lies in a stated lap's notch (or within NOTCH_CLEAR_M of it): (cable, line, at_m, meeting id). Only of those meetings, where given; the laps in
    `trials` are trials of a join, their notch approximated (notch_of)."""
    fixed = {lid for c in s.cables if isinstance(c, dict) for lid, _ in _fixing_places(c)}
    cut = notches(s, fixed, trials, only_meetings)  # asked of the whole structure: the notch is cut as the whole design's order makes it
    out = []
    for c in s.cables:
        if not isinstance(c, dict):
            continue
        places = [(e.get("line"), e.get("at_m")) for e in c.get("ends") or [] if isinstance(e, dict)] if c.get("kind") == "span" else                  [(c.get("line"), c.get("from_m") or 0.0)] + ([(c.get("line"), c["to_m"])] if isinstance(c.get("to_m"), (int, float)) else [])
        for lid, at in places:
            for lo, hi, mid in cut.get(lid, ()):
                if isinstance(at, (int, float)) and lo <= at <= hi and (only_meetings is None or mid in only_meetings):
                    out.append((c.get("id"), lid, at, mid))
    return out


def notch_clear_place(s: Structure, line_id: str, at: float, trials=()):
    """The nearest place along a timber, to a fixing at `at`, that lies in no stated lap's notch (nor within NOTCH_CLEAR_M of one): (metres along, how far from `at`), or None where the
    timber has no such place. The laps in `trials` are trials of a join, their notch approximated (notch_of)."""
    cut = notches(s, {line_id}, trials).get(line_id, [])
    member = next((x for x in s.lines if x.id == line_id), None)
    if member is None:
        return None
    length = structure.as_filed(member).path.length
    free = [x for lo, hi, _ in cut for x in (lo - 1e-3, hi + 1e-3) if 0.0 <= x <= length and not any(a <= x <= b for a, b, _ in cut)]
    if not any(a <= at <= b for a, b, _ in cut):
        return at, 0.0
    if not free:
        return None
    best = min(free, key=lambda x: abs(x - at))
    return best, abs(best - at)


def _notch_words(s: Structure, cid, lid, at, mid, verb: str = "would be", trials=()) -> str:
    """One fixing in a lap's notch, in words: which cable, where, how far it would have to move to clear the cut, and whose notch that is (the maker's, or approximated and why)."""
    place = notch_clear_place(s, lid, at, trials)
    clear = (f": it would have to move {_mm(place[1])}, to {place[0]:.2f} m along {lid}, to clear the cut" if place is not None
             else f", and nowhere along {lid} is clear of its notches")
    st = next((m for m in _stated(s) if m.get("id") == mid), None)
    cut = notch_of(s, st, lid, trials) if st is not None else None
    whose = "" if cut is None else f" (the notch {cut[0] + NOTCH_CLEAR_M:.2f} to {cut[1] - NOTCH_CLEAR_M:.2f} m along {lid}, {cut[3]}, and {_mm(NOTCH_CLEAR_M)} clear each side)"
    return f"{cid}'s fixing {at:.2f} m along {lid} {verb} in {mid}'s notch{whose}{clear}"


def notch_by(s: Structure, lid: str, mid, trials=()) -> str | None:
    """Whose notch a fixing was weighed against: "maker" or "approximated"."""
    st = next((m for m in _stated(s) if m.get("id") == mid), None)
    cut = notch_of(s, st, lid, trials) if st is not None else None
    return None if cut is None else cut[2]


UNDER_GROUND_M = 0.001  # how far below the ground a timber's centreline may dip, made, before an offer that does it is refused: a millimetre, for rounding. A choice of this tool


def _under_ground(s: Structure, trial: Structure) -> list:
    """Each timber that a trial puts further under the ground than the design had it, with how far its centreline then goes below: [(line, metres)]. The ground is flat at its level."""
    level = s.site.get("ground", {}).get("level_m", 0.0) if isinstance(s.site, dict) else 0.0
    was = {x.id: x.path for x in s.lines}

    def lowest(path) -> float:
        return min(st.point[2] for st in path.stations(0.02))

    out = []
    for x in trial.lines:
        if was.get(x.id) is x.path:
            continue
        low = lowest(x.path)
        before = lowest(was[x.id]) if x.id in was else level
        if low < level - UNDER_GROUND_M and low < before - UNDER_GROUND_M:
            out.append((x.id, level - low))
    return out


def _finish(s: Structure, folder, notes: list) -> None:
    """Each offer made whole: one of two commands carries them both (`commands`) and says first, in one line, that it is two moves made as one change; and each offer is tried, as the
    table would make it, against the wants this table measures itself, those it breaks named in its own words and sorted after the offers that break none."""
    wants = _wants_of(s, folder)
    before = _want_readings(s, wants, folder) if wants and any("command" in mv for n in notes for mv in n.get("moves") or []) else {}
    rest = None
    for n in notes:
        moves = n.get("moves") or []
        for mv in moves:
            if "command" not in mv:
                continue
            second = mv.get("and_then") or (mv.get("then") if isinstance(mv.get("then"), str) and mv["then"].startswith("python -m bower.table ") else None)
            commands = [mv["command"]] + ([second] if second else [])
            if second and "commands" not in mv:
                mv["commands"] = commands
                mv["words"] = f"Two moves, made as one change and judged once at the end: {_verb(commands[0])}, then {_verb(commands[1])}. " + mv["words"]
            laps = [c.split()[5] for c in commands if c.split()[3:4] == ["join"] and "--what=lap" in c]
            if laps and "notch" not in mv:  # the cut it states: no cable fixing is to be in its notch, on the structure as it is at the look
                trial = s
                for c in commands:
                    trial = _apply(trial, c) if trial is not None else None
                hit = fixings_in_notches(trial, set(laps), trials=set(laps)) if trial is not None else []  # a lap the offer states is a trial: its notch approximated, and said so
                if hit:
                    mv["notch"] = [list(h) for h in hit]
                    cleared = _fixing_cleared(s, commands, laps, hit, folder)
                    if cleared is None or isinstance(cleared, str):
                        said = "; ".join(_notch_words(trial, cid, lid, at, mid, trials=set(laps)) for cid, lid, at, mid in hit)
                        why = ("No move of that fixing along its timber clears the notch with the rest of this holding, tried." if cleared is None else
                               f"The fixing moved clear of the notch was tried, but {cleared}.")
                        mv["words"] = f"Not offered to take as it stands: {said}. {why} " + mv["words"]
                        for k2 in ("command", "commands", "and_then"):
                            mv.pop(k2, None)
                        continue
                    restrings, said = cleared
                    two = f"Two moves, made as one change and judged once at the end: {_verb(commands[0])}, then {_verb(commands[1])}. " if len(commands) == 2 else ""
                    words = mv["words"][len(two):] if two and mv["words"].startswith(two) else mv["words"]
                    commands = restrings + commands
                    count = {2: "Two", 3: "Three", 4: "Four", 5: "Five"}.get(len(commands), str(len(commands)))
                    mv["commands"], mv["command"] = commands, commands[0]
                    mv.pop("and_then", None)
                    mv["moved_fixings"] = [r.split()[5] for r in restrings]
                    mv["words"] = (f"{count} moves, made as one change and judged once at the end: " + ", then ".join(_verb(c) for c in commands)
                                   + f". First move {said}, so the lap is not cut where a cable is fixed; tried whole, every move made, and the room and reach checks say nothing new against the moved fixing. " + words)
            if "command" in mv and mv.get("do") not in ("restring",):
                made = s
                for c in commands:
                    made = _apply(made, c) if made is not None else None
                under = _under_ground(s, made) if made is not None else []
                if under:  # never offered: a timber put under the ground is not a design anyone can take
                    mv["words"] = (f"Not offered to take: made, it would put {', '.join(f'{lid} {_mm(d)}' for lid, d in under)} under the ground. " + mv["words"])
                    for k2 in ("command", "commands", "and_then"):
                        mv.pop(k2, None)
                    continue
            if not wants:
                continue
            if rest is None:
                rest = (_rest_of(s), tuple(_stable(x) for x in s.lines), str(folder))
            key = (tuple(commands), rest)
            if key not in _WANTS_MEMO:
                if len(_WANTS_MEMO) > MEMO_MOST:
                    _WANTS_MEMO.clear()
                trial = s
                for c in commands:
                    trial = _apply(trial, c) if trial is not None else None
                _WANTS_MEMO[key] = None if trial is None else _broken(s, trial, wants, before, folder)
            broke = _WANTS_MEMO[key]
            if broke:
                mv["breaks_wants"] = [wid for wid, _ in broke]
                mv["words"] = f"It breaks {'a want' if len(broke) == 1 else str(len(broke)) + ' wants'}: " + "; ".join(w for _, w in broke) + ". " + mv["words"]
        if any(mv.get("breaks_wants") for mv in moves):
            n["moves"] = sorted(moves, key=lambda mv: bool(mv.get("breaks_wants")))


def _passes(s: Structure) -> list:
    """The places the designer states two timbers pass each other on purpose (structure "passes", each {id, joins: two {line, at_m}, why}: `pass` at the table), kept apart from the
    meetings so that nothing reads them as a joint."""
    return [p for p in (getattr(s, "passes", None) or []) if isinstance(p, dict)]


def _pass_offer(s: Structure, folder, m: dict, taken: set) -> dict:
    """Under "did you mean them to meet?", the answer no: the command that states the two pass there on purpose, with the clear gap it would be stating. Words only where the table
    does not yet take the move (said so)."""
    (a, b) = m["between"]
    base = "PS." + str(m.get("id", "found.?")).removeprefix("found.")
    pid = next(name for name in [base] + [f"{base}{c}" for c in "abcdefghijklmnopqrstuvwxyz"] if name not in taken)
    clear = f"they pass {_mm(m['gap_m'])} clear there, {a['at_m']:.2f} m along {a['line']} and {b['at_m']:.2f} m along {b['line']}"
    if not _table_has("pass"):
        return {"words": f"If they pass each other on purpose: {clear}. Saying so waits on the tool: the table does not yet take a statement that two timbers pass each other."}
    taken.add(pid)
    command = f"python -m bower.table pass {folder} {pid} {a['line']}@{a['at_m']:.4f} {b['line']}@{b['at_m']:.4f}"
    return {"do": "pass", "pass": pid, "clear_m": round(m["gap_m"], 4), "command": command,
            "words": f"If they pass each other on purpose, say so: {clear}, and this check then holds them to it, saying no should they ever touch. {command}"}


def _pass_note(s: Structure, folder, m: dict, ps: dict, figures: dict, taken: set, cures: bool) -> dict:
    """The note of a found meeting where a pass is stated: fine with the clear gap where they are clear, no where they touch or run into each other, with this check's cures."""
    (a, b) = m["between"]
    why = f": {ps['why']}" if isinstance(ps.get("why"), str) and ps["why"].strip() else ""
    about = [ps["id"]] + list(dict.fromkeys([a["line"], b["line"]]))
    figures = {**figures, "pass": ps["id"], "clear_m": round(m["gap_m"], 4)}
    where = f"{a['at_m']:.2f} m along {a['line']} and {b['at_m']:.2f} m along {b['line']}"
    if m["gap_m"] > TOUCH_M:
        text = f"{a['line']} and {b['line']} pass {_mm(m['gap_m'])} clear of each other, {where}, as {ps['id']} states they do on purpose{why}."
        return _short(_placed(N.note(CHECK, about, "fine", text, figures), m), "timbers stated to pass each other")
    met = "touch" if m["gap_m"] >= -TOUCH_M else f"run {_mm(-m['gap_m'])} into each other"
    text = (f"{ps['id']} states that {a['line']} and {b['line']} pass each other there, but they {met}, {where}: they meet, so they do not pass. "
            f"Move one of them clear, or take the statement away (unpass) and say how they are held.")
    offers = _judged(lambda: _offer(s, folder, m, taken), m) if cures else None
    command = f"python -m bower.table unpass {folder} {ps['id']}" if _table_has("unpass") else None
    moves = [{"words": f"Take {ps['id']} away and state the meeting instead" + (f": {command}" if command else "."), **({"do": "unpass", "command": command} if command else {})}] + (offers or [])
    note = _short(_placed(N.note(CHECK, about, "no", text, figures, moves=moves), m), "timbers stated to pass that meet")
    if offers is None:
        note[CURES_KEY] = CURES_NOT_YET
    return note


def _pass_far(s: Structure, ps: dict, ends, swept: set) -> dict:
    """The note of a stated pass where the search finds the two nowhere near each other at that place: it holds, the gap said; or no, where the place cannot be read."""
    (la, at_a), (lb, at_b) = ends
    about = [ps["id"]] + [x for x in (la, lb) if x in swept]
    if la not in swept or lb not in swept:
        return _short(N.note(CHECK, about, "no", f"{ps['id']} states that {la} and {lb} pass each other, but {' and '.join(x for x in (la, lb) if x not in swept)} cannot be measured here."),
                      "timbers stated to pass that cannot be measured")
    apart, why = _apart_at(s, ends)
    if why or apart is None:
        return _short(N.note(CHECK, about, "no", f"{ps['id']} states that {la} at {at_a:.2f} m and {lb} at {at_b:.2f} m pass each other, but {why or 'how far apart they are cannot be measured'}."),
                      "timbers stated to pass that cannot be measured")
    text = f"{la} and {lb} pass about {_mm(apart) if apart < 1 else f'{apart:.2f} m'} clear of each other at {at_a:.2f} m along {la} and {at_b:.2f} m along {lb}, as {ps['id']} states they do on purpose."
    return _short(N.note(CHECK, about, "fine", text, {"pass": ps["id"], "clear_m": round(apart, 4)}), "timbers stated to pass each other")


@kinded
def check(s: Structure, found: list | None = None, folder=None, only=None, cures: bool = True) -> tuple[list, list, dict]:
    """Where every timber meets another, set against the meetings the designer has stated: the check run, its notes, and paint along each line where its meetings are.

    `found` is what `find` gave for this structure, where it has already been searched. `folder` is the working folder as it is to be named in a move's command (the structure's name where none is given).
    With `only` (line ids, as for a timber being dragged), only the pairs with one of those lines (or their copies, whose offers are shared) are worked out, and only the notes whose `about`
    names one of those lines are given, with the paint of those lines: the same notes, to the byte, as the whole answer's that name them. Its counts are of what was worked out.
    With `cures` False, no cure is tried and no meeting offered: each note says what it says and why, as in the whole answer, and where cures would be looked for it carries
    CURES_KEY: CURES_NOT_YET and only its plain moves. The same call with `cures` True gives the whole answer."""
    asked = None if only is None else set(only)
    comp = None if asked is None else asked | {c for lid in asked for c in _copy_map(s).get(lid, ())}
    if found is None:
        found = find(s, only=comp)
    elif comp is not None:
        found = [m for m in found if any(e["line"] in comp for e in m["between"])]
    folder = s.name if folder is None else folder
    _FAULTS.clear()  # kept only for the length of one look: a structure changed in place is never served what was kept of it
    _REST.clear()
    stated = _stated(s)
    taken = set(structure.things(s)) | {m.get("id") for m in stated} | {p.get("id") for p in _passes(s)}
    notes, said, met = [], {}, {}
    swept = set()
    for m in s.lines:
        try:
            structure.as_filed(m).path.station_at(0.0)
            swept.add(m.id)
        except ValueError:
            pass

    def heard(line_id, lo, hi, says):
        if hi - lo < PAINT_LEAST_M:  # widened about its middle so that it can be seen
            mid = (lo + hi) / 2.0
            lo, hi = mid - PAINT_LEAST_M / 2.0, mid + PAINT_LEAST_M / 2.0
        said.setdefault(line_id, []).append((lo, hi, says))
        met[line_id] = N.worst([w for w in (met.get(line_id), says) if w])

    passed = set()  # the stated passes a found meeting answered
    claimed = {}  # found id -> the stated meeting at its place
    done, copies = {}, _copy_map(s)  # the moves worked out for each found meeting, so that a copy of it is not tried again
    for st in stated:
        ends = _ends_of(st)
        if comp is not None and (ends is None or not any(line in comp for line, _ in ends)):  # not about the lines asked of
            continue
        if ends is None:
            notes.append(_short(N.note(CHECK, [st.get("id", "?")], "no", f"{st.get('id', 'A stated meeting')} does not name the two lines it joins and how far along each."), "a stated meeting that names no timbers"))
            continue
        (la, _), (lb, _) = ends
        if la in swept and lb in swept and not together(s, la, lb):
            text = f"{st['id']} is stated {st.get('what')!r} between {la} and {lb}, which are never there in the same year: {_stays(s, (la, lb))}."
            notes.append(_short(N.note(CHECK, [st["id"], la, lb], "no", text, {"meeting": st["id"], "years": {lid: list(stay(s, lid)) for lid in (la, lb)}},
                                moves=[{"words": "Take the meeting away, or keep one timber there until the other comes."}]), "a meeting of timbers never there together"))
            continue
        here = [m for m in found if m["id"] not in claimed and _at_place(ends, m)]
        if not here:
            apart, why = _apart_at(s, ends)
            (la, at_a), (lb, at_b) = ends
            about = [st["id"]] + [x for x in (la, lb) if x in swept]
            if why:
                text = f"{st['id']} is stated {st.get('what')!r} between {la} at {at_a:.2f} m and {lb} at {at_b:.2f} m, but {why}."
            elif apart >= NEAR_M:
                text = (f"{st['id']} is stated {st.get('what')!r} between {la} at {at_a:.2f} m and {lb} at {at_b:.2f} m, but nothing meets there: "
                        f"the two timbers are about {_mm(apart) if apart < 1 else f'{apart:.2f} m'} apart at those places, further than the {_mm(NEAR_M)} this tool calls near.")
            else:  # near by the rough measure between the two places, yet no meeting of the two found there: say where they are found, not that they are far
                pair = [m for m in found if {e["line"] for e in m["between"]} == {la, lb}]
                if pair:
                    best = min(pair, key=lambda m: sum(abs(at - e["at_m"]) for (line, at) in ends for e in m["between"] if e["line"] == line))
                    where = {e["line"]: e["at_m"] for e in best["between"]}
                    text = (f"{st['id']} is stated {st.get('what')!r} between {la} at {at_a:.2f} m and {lb} at {at_b:.2f} m, but the two are found meeting elsewhere: "
                            f"at {where[la]:.2f} m along {la} and {where[lb]:.2f} m along {lb}, more than {_mm(STATED_REACH_M)} along either from where it is stated.")
                else:
                    text = (f"{st['id']} is stated {st.get('what')!r} between {la} at {at_a:.2f} m and {lb} at {at_b:.2f} m, but this check finds the two neither touching nor near there, "
                            f"though a rough measure across, from one place to the other, makes them about {_mm(max(apart, 0.0))} apart: look at them there.")
            note = N.note(CHECK, about, "no", text, {"meeting": st["id"], "apart_m": None if apart is None else round(apart, 4)},
                          moves=[{"words": "Move the meeting to where the two timbers meet, or bring the timbers together there."}])
            _short(note, "a stated meeting where nothing meets")
            if not why:  # between the two places it is stated at
                pa, pb = (structure.as_filed(next(x for x in s.lines if x.id == lid)).path.station_at(at).point for lid, at in ends)
                note["at"] = [round((x + y) / 2.0, 4) + 0.0 for x, y in zip(pa, pb)]
            notes.append(note)
            for line_id, at in ends:
                if line_id in swept:
                    heard(line_id, at, at, "no")
            continue
        m = min(here, key=lambda m: sum(abs(at - e["at_m"]) for (_, at), e in zip(ends, m["between"])))
        claimed[m["id"]] = st
        says, text = _as_stated(st, m)
        figures = {"meeting": st["id"], "what": st.get("what"), "found": {k: m[k] for k in ("id", "between", "at", "gap_m", "angle_deg", "over_m", "word", "ends", "jointed_at")}}
        facing = None
        if st.get("what") == "bolted" and says != "no":  # a bolt needs the two to face each other, seen along it
            facing = _facing_m(s, st)
            if facing is not None and facing < BOLT_FACE_LEAST_M:
                (a, b) = m["between"]
                seen = "do not face each other at all" if facing <= 0.0 else f"face each other over only {_mm(facing)}"
                says, text = "no", (f"{st['id']} is stated bolted, but seen along the bolt (square to both) {a['line']} and {b['line']} {seen}, {a['at_m']:.2f} m along {a['line']} and {b['at_m']:.2f} m along {b['line']}: "
                                    f"there is room for no bolt. A bolt needs them to face each other over at least {_mm(BOLT_FACE_LEAST_M)} (this tool's own choice: a hole and wood round it).")
                figures["facing_m"] = facing
            else:
                facing = None
        if st.get("what") == "lap" and says == "costs":
            figures["notch_m"] = [round(LAP_SHARE * -m["gap_m"], 4), round((1 - LAP_SHARE) * -m["gap_m"], 4)]
        if st.get("what") == "lap":  # a cable fixed where the notch is cut: said in the lap's own note, with how far the fixing would have to move
            in_notch = fixings_in_notches(s, {st["id"]})
            if in_notch:
                text += " " + "; ".join(_notch_words(s, cid, lid, at, mid, "is") for cid, lid, at, mid in in_notch) + "."
                figures["fixings_in_notch"] = [{"cable": cid, "line": lid, "at_m": at, "clear_at_m": None if (p := notch_clear_place(s, lid, at)) is None else round(p[0], 3),
                                                "notch": notch_by(s, lid, mid)} for cid, lid, at, mid in in_notch]
        a, b = m["between"]
        text, figures = _while(s, m, text, figures)
        late = says == "no" and not cures
        tried = _judged(lambda: (_onto_face(s, folder, st, m) if facing is not None else _cures(s, folder, st, m)) if says == "no" and cures else [], m)
        note = _short(_placed(N.note(CHECK, [st["id"]] + list(dict.fromkeys([a["line"], b["line"]])), says, text, figures, moves=tried), m), _stated_short(st.get("what"), says, facing is not None, m))
        if late:
            note[CURES_KEY] = CURES_NOT_YET
        notes.append(note)
        for end in m["between"]:
            heard(end["line"], end["from_m"], end["to_m"], says)

    for m in found:
        if m["id"] in claimed:
            continue
        says, text, moves = _say(m)
        (a, b) = m["between"]
        about = [a["line"]] if a["line"] == b["line"] else [a["line"], b["line"]]
        figures = {k: m[k] for k in ("id", "between", "at", "gap_m", "angle_deg", "over_m", "word", "ends", "jointed_at")}
        if "lap" in m and m["word"] == "crossing" and says == "costs":
            depth = -m["gap_m"]
            figures["notch_m"] = [round(LAP_SHARE * depth, 4), round((1 - LAP_SHARE) * depth, 4)]
            figures["lap"] = m["lap"]
        text, figures = _while(s, m, text, figures)
        ps = next((p for p in _passes(s) if (ends := _ends_of(p)) and _at_place(ends, m)), None)
        if ps is not None:  # stated to pass each other on purpose: held to it, the clear gap printed
            passed.add(ps["id"])
            note = _pass_note(s, folder, m, ps, figures, taken, cures)
            notes.append(note)
            for end in m["between"]:
                heard(end["line"], end["from_m"], end["to_m"], note["says"])
            continue
        between = _filled_by(s, m, found) if m["word"] == "near" else None
        if between:  # a third timber lies between the two and meets both there: three stacked, not a near miss
            says, moves = "fine", []
            text = (f"{a['line']} and {b['line']} pass {_mm(m['gap_m'])} apart, {a['at_m']:.2f} m along {a['line']} and {b['at_m']:.2f} m along {b['line']}, with {between} between them, "
                    f"meeting both there: nothing to ask.")
            figures["between"] = between
        elif m["word"] == "near":
            text, more = _near_miss(s, m)
            figures.update(more)
            moves = [_pass_offer(s, folder, m, taken), {"words": f"If they are not meant to meet, draw them at least {_mm(figures['reach_m'])} apart."}]
        twin = _twin(m, done, copies) if m["word"] == "near" or m["gap_m"] < -TOUCH_M else None
        if between:  # nothing to cure
            offers = []
        elif not cures:  # the offers are their own stage
            offers = None
        elif twin is not None:  # a copy of one already worked out: its nudges move this one with it, so they are offered again as they are, not tried twice
            x, y, theirs = twin
            offers = [{**mv, "words": f"As for {x} and {y}, of which these are copies: " + mv["words"]} for mv in theirs if mv.get("do") == "nudge" or "command" not in mv and not mv.get("in_the_way")] + _offer(s, folder, m, taken, nudges=False)
        else:
            offers = _judged(lambda: _offer(s, folder, m, taken), m)
            done[(a["line"], b["line"])] = (m["gap_m"], offers)
        note = _short(_placed(N.note(CHECK, about, says, text, figures, moves=moves + (offers or [])), m), _found_short(m))
        if offers is None:
            note[CURES_KEY] = CURES_NOT_YET
        notes.append(note)
        for end in m["between"]:
            heard(end["line"], end["from_m"], end["to_m"], says)
    for ps in _passes(s):  # a pass stated where the search finds nothing: the two are further apart than it looks, so it holds, the gap said
        ends = _ends_of(ps)
        if ps.get("id") in passed or ends is None or (comp is not None and not any(line in comp for line, _ in ends)):
            continue
        notes.append(_pass_far(s, ps, ends, swept))
    counts = {word: 0 for word in N.SAYS}
    paint = {}
    for line in s.lines:
        if comp is not None and line.id not in comp:
            continue
        if line.id not in swept:
            counts["unknown"] += 1
            notes.append(_short(N.note(CHECK, line.id, "unknown", "The way its section faces is not known, so where it meets other timbers cannot be worked out."), "a timber whose facing is not known"))
            continue
        length = line.path.length
        steps = max(1, math.ceil(length / s.sample_spacing_m * (1 - 1e-6)))
        if line.id not in met:
            counts["unknown"] += 1
            notes.append(_short(N.note(CHECK, line.id, "unknown", "It touches no other timber: it stands by its foot alone, or it is not yet joined.", moves=[{"words": "Join it to another timber, or say what holds it."}]), "a timber that touches no other"))
            continue  # its note says so; nowhere on it is anything said, so it is not painted
        counts[met[line.id]] += 1
        letters = []
        for k in range(steps + 1):
            at = length * k / steps
            here = [w for lo, hi, w in said[line.id] if lo - length / steps / 2 <= at <= hi + length / steps / 2]
            letters.append(N.LETTER[N.worst(here)] if here else "f")  # f: nothing said here, the line keeps its own colour (as blender_table shows it) and any other check's word wins
        paint[line.id] = {"step_m": round(length / steps, 5), "says": "".join(letters)}
    tally = {word: sum(1 for m in found if m["word"] == word) for word in ("crossing", "touching", "running_together", "near")}
    checks = [{"id": CHECK, "asks": ASKS, "book": None, "lines": counts, "meetings": tally}] if s.lines else []
    for n in notes:  # who must answer: where timbers meet is the designer's to change at the table
        stated_cost = n["says"] == "costs" and str((n.get("figures") or {}).get("what")) in ("lap", "bolted", "bound", "splice")
        n.setdefault("waits_on", "engineer" if stated_cost else "designer")  # a stated meeting that costs is drawn: whether it is enough (what a notch leaves, which bolt, what binds) is the engineer's
    if asked is not None:
        notes = [n for n in notes if asked & set(n["about"])]
        paint = {lid: v for lid, v in paint.items() if lid in asked}
    if cures:
        _judged(lambda: _finish(s, folder, notes) or [], {"at": None})
    return checks, notes, paint
