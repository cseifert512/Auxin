"""Read a snapshot and measure its members for a fabricator's price.

A glulam bender prices a curved member from its section, its length, how tightly it bends and
whether it bends one way or two. A member here is a centre line with a rectangular section
whose depth axis is given along it, so its bending splits exactly into two parts:

    in the depth direction   the centre line turns toward the section's depth axis
                             (laminations stacked through the depth h)
    in the width direction   it turns toward the width axis (laminations stacked through b)

and its twist is how fast the depth axis turns about the centre line. All three are measured on
the snapshot's exact Bezier curves, not on sampled points.

A centre line in a snapshot is a chain of short cubics. In a snapshot made since the model's
curves were faired (December 2026) the bend runs through every join without a step, and the
tightest radius at a point is the piece's own. In an earlier one the bend steps at every join,
so the tightest radius at a single point is tighter than the piece is as a whole: a rib is under
800 mm radius for under 40 mm of its length. `Member.step` is the largest step in a member's
bend at a join, and `Snapshot.fair` says whether any member has one. A radius is also measured
as a template would read it, over a gauge length of half a metre: the circle through the points
a quarter of a metre either side of a station. That is the radius scheduled first, with the
radius at a point beside it. Nothing is refitted or smoothed here.

Members that are the same shape, or mirror images of each other, are one part type: one bending
form, or a form and its mirror.
"""
from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from scipy.interpolate import CubicSpline

FAIR_STEP = 0.01  # 1/m: a step in bend smaller than this at a join is none. A snapshot's control points are rounded to 0.01 mm, which alone leaves up to 0.002; an unfaired rib steps by over 1
FAMILY_ORDER = ("arch", "hoop", "rib", "fill", "fine", "ring", "crown")
MARK = {"arch": "AR", "hoop": "HP", "rib": "RB", "fill": "FL", "fine": "FN", "ring": "RG", "crown": "CR"}
FAMILY_NAME = {
    "arch": "Arch half",
    "hoop": "Hoop",
    "rib": "Spiral rib",
    "fill": "Second-tier rib",
    "fine": "Short rib",
    "ring": "Roof ring",
    "crown": "Crown ring",
}
FAMILY_ROLE = {
    "arch": "The roof's edge. Two to a bay, mitred to each other at the apex; the foot stands at a pier.",
    "hoop": "Follows the arch inside it, lying in the roof, from pier to pier.",
    "rib": "Runs from the crown ring down the lantern and out across the canopy.",
    "fill": "Starts at a roof ring part-way up the lantern and runs out across the canopy.",
    "fine": "Starts at the outer roof ring and runs to the arch.",
    "ring": "A closed ring lying in the roof, where a tier of ribs starts.",
    "crown": "The closed flat ring at the top, which the heads of the ribs are let into.",
}
STEPS_PER_SEGMENT = 60
STRAIGHT_M = 200.0  # a radius above this is drawn and scheduled as straight
GAUGE_M = 0.5  # the length a bending radius is read over: about one of the cubics a centre line is made of


@dataclass
class Member:
    id: str
    family: str
    width: float
    depth: float
    closed: bool
    bezier: np.ndarray  # anchors x (co, handle_left, handle_right) x 3
    row: dict  # its row of members.csv
    s: np.ndarray = None  # arc length at each dense station
    P: np.ndarray = None  # centre line
    T: np.ndarray = None  # tangent
    D: np.ndarray = None  # depth axis
    W: np.ndarray = None  # width axis
    kd: np.ndarray = None  # curvature in the depth direction, 1/m, signed
    kw: np.ndarray = None  # curvature in the width direction
    tau: np.ndarray = None  # twist rate, rad/m
    kd_gauge: np.ndarray = None  # the same two curvatures read over the gauge length; NaN within half a gauge of an open end
    kw_gauge: np.ndarray = None
    step: float = 0.0  # the largest step in bend at a join of the centre line, 1/m
    scarfs: list = field(default_factory=list)  # (station, length) of each splice
    ends: tuple = ("", "")
    mark: str = ""
    hand: str = ""

    @property
    def length(self) -> float:
        return float(self.s[-1])

    def radius(self, k: np.ndarray) -> float:
        worst = float(np.nanmax(np.abs(k)))
        return 1.0 / worst if worst > 1.0 / STRAIGHT_M else float("inf")

    @property
    def r_depth(self) -> float:
        """Tightest radius in the depth direction, read over the gauge length."""
        return self.radius(self.kd_gauge)

    @property
    def r_width(self) -> float:
        return self.radius(self.kw_gauge)

    @property
    def r_point(self) -> float:
        """Tightest radius at a single point of the curve as modelled, both directions together."""
        return self.radius(np.hypot(self.kd, self.kw))

    @property
    def twist_deg(self) -> np.ndarray:
        """The section's turn about the centre line, from the start, at each station."""
        steps = 0.5 * (self.tau[1:] + self.tau[:-1]) * np.diff(self.s)
        return np.degrees(np.concatenate([[0.0], np.cumsum(steps)]))

    @property
    def twist_rate_deg(self) -> float:
        """The most the section turns over any gauge length."""
        turn, half = self.twist_deg, GAUGE_M / 2.0
        if self.length <= GAUGE_M:
            return float(np.ptp(turn))
        at = self.s[(self.s >= half) & (self.s <= self.length - half)]
        return float(np.abs(np.interp(at + half, self.s, turn) - np.interp(at - half, self.s, turn)).max())

    def corners(self, spacing: float = 0.0) -> np.ndarray:
        """The four edges of the swept section: 4 x stations x 3, going round the section.

        `spacing` thins the stations to about that far apart along the member; 0 keeps them all.
        """
        if spacing > 0.0:
            wanted = np.linspace(0.0, self.length, max(2, int(round(self.length / spacing)) + 1))
            idx = np.unique(np.abs(self.s[None, :] - wanted[:, None]).argmin(axis=1))
        else:
            idx = np.arange(len(self.s))
        P, W, D = self.P[idx], self.W[idx] * self.width / 2.0, self.D[idx] * self.depth / 2.0
        return np.stack([P - W - D, P + W - D, P + W + D, P - W + D])

    def frame(self):
        """Axes to lay the piece out in: u along it, v across it in its plane of best fit, w out of that plane."""
        centred = self.P - self.P.mean(axis=0)
        _, _, vt = np.linalg.svd(centred, full_matrices=False)
        w = vt[2]
        if self.closed:
            u = vt[0]
        else:
            chord = self.P[-1] - self.P[0]
            u = chord - chord.dot(w) * w
            u /= np.linalg.norm(u)
        v = np.cross(w, u)
        mid = (self.P - self.P[0]) @ v
        if not self.closed and mid[np.abs(mid).argmax()] < 0:  # draw it bulging upward
            v, w = -v, -w
        if self.closed and w[2] < 0:  # a ring is seen from above
            u, w = -u, -w
            v = np.cross(w, u)
        return u, v, w

    def layout(self) -> dict:
        """The piece's size as laid out in its own frame, in metres."""
        u, v, w = self.frame()
        centre = (self.P - self.P[0]) @ np.stack([u, v, w]).T
        solid = (self.corners().reshape(-1, 3) - self.P[0]) @ np.stack([u, v, w]).T
        return {
            "chord": float(centre[-1, 0] - centre[0, 0]),  # as drawn: in the plane the piece lies nearest to
            "rise": float(np.ptp(centre[:, 1])),
            "out_of_plane": float(np.ptp(centre[:, 2])),
            "box": tuple(float(x) for x in np.ptp(solid, axis=0)),
        }

    def pieces(self) -> list[float]:
        """Lengths of the pieces it is made in, each with the scarf lap it carries at a spliced end."""
        if not self.scarfs:
            return [self.length]
        at = sorted(a for a, _ in self.scarfs)
        lap = self.scarfs[0][1]
        if self.closed:
            spans = [(b - a) % self.length or self.length for a, b in zip(at, at[1:] + at[:1])]
            return [span + lap for span in spans]
        cuts = [0.0] + at + [self.length]
        return [b - a + (lap / 2.0) * ((a > 0) + (b < self.length)) for a, b in zip(cuts, cuts[1:])]


def _evaluate(bezier: np.ndarray):
    """Points, unit tangents and curvature vectors of a chain of cubics, from their exact derivatives."""
    P, T, K = [], [], []
    last = len(bezier) - 2
    for i in range(len(bezier) - 1):
        p0, p1, p2, p3 = bezier[i][0], bezier[i][2], bezier[i + 1][1], bezier[i + 1][0]
        t = np.linspace(0.0, 1.0, STEPS_PER_SEGMENT + 1)[: None if i == last else -1, None]
        u = 1.0 - t
        point = u**3 * p0 + 3 * u * u * t * p1 + 3 * u * t * t * p2 + t**3 * p3
        vel = 3 * u * u * (p1 - p0) + 6 * u * t * (p2 - p1) + 3 * t * t * (p3 - p2)
        acc = 6 * u * (p2 - 2 * p1 + p0) + 6 * t * (p3 - 2 * p2 + p1)
        speed = np.linalg.norm(vel, axis=1, keepdims=True)
        speed[speed < 1e-9] = 1e-9
        tangent = vel / speed
        P.append(point)
        T.append(tangent)
        K.append((acc - (acc * tangent).sum(axis=1, keepdims=True) * tangent) / speed**2)
    return np.vstack(P), np.vstack(T), np.vstack(K)


def _bend_step(bezier: np.ndarray, closed: bool) -> float:
    """The largest step in bend where two of a chain's cubics meet, 1/m: nothing, on a fair curve."""

    def bend(vel, acc):
        return np.cross(np.cross(vel, acc), vel) / np.linalg.norm(vel) ** 4

    ends = []
    for a, b in zip(bezier[:-1], bezier[1:]):
        p0, p1, p2, p3 = a[0], a[2], b[1], b[0]
        ends.append((bend(3 * (p1 - p0), 6 * (p2 - 2 * p1 + p0)), bend(3 * (p3 - p2), 6 * (p3 - 2 * p2 + p1))))
    steps = [np.linalg.norm(after[0] - before[1]) for before, after in zip(ends[:-1], ends[1:])]
    if closed and len(ends) > 1:
        steps.append(np.linalg.norm(ends[0][0] - ends[-1][1]))
    return float(max(steps, default=0.0))


def _measure(m: Member, points: np.ndarray, depth_axes: np.ndarray) -> None:
    m.P, m.T, K = _evaluate(m.bezier)
    m.step = _bend_step(m.bezier, m.closed)
    m.s = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(m.P, axis=0), axis=1))])
    sampled = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))])
    sampled *= m.s[-1] / sampled[-1]
    D = np.stack([np.interp(m.s, sampled, depth_axes[:, i]) for i in range(3)], axis=1)
    D -= (D * m.T).sum(axis=1, keepdims=True) * m.T
    m.D = D / np.linalg.norm(D, axis=1, keepdims=True)
    m.W = np.cross(m.T, m.D)
    m.kd, m.kw = (K * m.D).sum(axis=1), (K * m.W).sum(axis=1)
    m.tau = (np.gradient(m.D, m.s, axis=0) * m.W).sum(axis=1)

    half, length = GAUGE_M / 2.0, m.s[-1]

    along = CubicSpline(m.s, m.P)  # only to read points between stations: the stations are 50 mm apart at most

    def at(stations):
        return along(stations % length if m.closed else np.clip(stations, 0.0, length))

    before, after = at(m.s - half), at(m.s + half)
    sagitta = m.P - (before + after) / 2.0
    reach = (((before - m.P) ** 2).sum(axis=1) + ((after - m.P) ** 2).sum(axis=1)) / 2.0  # on a circle, 2 x sagitta / reach is 1 / radius exactly
    m.kd_gauge = 2.0 * (sagitta * m.D).sum(axis=1) / reach
    m.kw_gauge = 2.0 * (sagitta * m.W).sum(axis=1) / reach
    if not m.closed:
        short = (m.s < half) | (m.s > length - half)
        m.kd_gauge[short] = np.nan
        m.kw_gauge[short] = np.nan


END_WORDS = {
    ("square", "start"): "foot stands on its footing",
    ("square", "end"): "foot stands on its footing",
    ("mitre", "end"): "mitred to its other half at the apex",
    ("level", "end"): "head let into the crown ring",
}


def _ends(m: Member, joints: list[dict]) -> tuple[str, str]:
    """What each end of a member meets, in words, from the joint schedule."""
    found = {"start": "", "end": ""}
    for j in joints:
        for side, other in (("a", "b"), ("b", "a")):
            if j[f"member_{side}"] != m.id or j[f"{side}_face"] not in found:
                continue
            face, op = j[f"{side}_face"], j[f"{side}_operation"]
            if (op, face) in END_WORDS:
                found[face] = END_WORDS[(op, face)]
            elif op == "shoulder":
                into = j[f"member_{other}"]
                what = "an arch" if ".arch." in into else "a roof ring" if ".ring." in into else "a hoop" if "hoop" in into else into
                found[face] = f"{'foot' if face == 'start' else 'head'} housed into {what}"
    return found["start"], found["end"]


@dataclass
class PartType:
    mark: str
    family: str
    members: list  # of Member; the first is the one drawn
    hands: Counter

    @property
    def rep(self) -> Member:
        return self.members[0]

    @property
    def quantity(self) -> int:
        return len(self.members)

    def cuts(self) -> dict:
        """Cuts made in one member of this type (the commonest count), and in all of them."""
        out = {}
        for key, column in (("laps", None), ("housings", "housings"), ("other", "other_cuts")):
            if column is None:
                counts = [int(m.row["laps_cut_on_outer_face"]) + int(m.row["laps_cut_on_inner_face"]) for m in self.members]
            else:
                counts = [int(m.row[column]) for m in self.members]
            out[key] = (Counter(counts).most_common(1)[0][0], sum(counts))
        return out

    @property
    def bending(self) -> str:
        m = self.rep
        twisted = abs(m.twist_deg).max() > 1.0
        one_way = np.isinf(m.r_depth) or np.isinf(m.r_width)
        if m.closed and m.layout()["out_of_plane"] < 0.02:
            return "flat ring, section turning" if twisted else "flat ring, bent one way"
        if one_way and not twisted:
            return "one way"
        return "two ways, with twist" if twisted else "two ways"


@dataclass
class Snapshot:
    name: str
    folder: Path
    manifest: dict
    design: dict
    members: list
    joints: list
    types: list
    milled: dict | None = None  # member ID -> (vertices, triangles): the finished timbers, where the snapshot has them
    edges: dict | None = None  # member ID -> the drawn edges of its finished timber

    @property
    def by_id(self) -> dict:
        return {m.id: m for m in self.members}

    @property
    def fair(self) -> bool:
        """True where no member's bend steps at a join of its centre line."""
        return max(m.step for m in self.members) < FAIR_STEP

    def entry(self) -> dict:
        """Whether the lapped lattice can go together from whole members.

        At a lap one member lies outside the other. The walls of each notch are the sides of the member that crosses,
        and those stand square to the roof there: the outer member goes on along the roof's normal at that lap, give or
        take what the clearance allows over the notch's depth. A member that lies outside two or more others goes on to
        all of them at once, so one straight line has to serve every one of those laps. Where the roof turns between
        them, a wall leans from that line by the notch's depth times the tangent of the angle.

        `members` is how many members lie outside two or more others; `free` how many of them go on along one line
        within the clearance; `turn_deg` the most the roof turns between the laps of one member; `lean_m` the most a
        wall leans from the best line; `ordered` whether "lies outside" never runs in a loop, so that the members can
        be placed one after another, inner ones first."""
        by_id = self.by_id
        clearance = float(self.design["timber"]["joints"].get("lap_clearance_m", 0.001))

        def station(m, at):
            return min(int(np.searchsorted(m.s, min(max(at, 0.0), m.length))), len(m.s) - 1)

        laps, outside = defaultdict(list), defaultdict(set)
        for j in self.joints:
            if j["kind"] != "cross_lap" or {j["a_face"], j["b_face"]} != {"outer", "inner"}:
                continue
            inner, outer = ("a", "b") if j["a_face"] == "outer" else ("b", "a")  # a notch in a member's outer face takes the member outside it
            low, high = by_id[j[f"member_{inner}"]], by_id[j[f"member_{outer}"]]
            i, k = station(low, float(j[f"{inner}_at_m"])), station(high, float(j[f"{outer}_at_m"]))
            normal = np.cross(low.T[i], high.T[k])
            normal /= np.linalg.norm(normal)
            laps[high.id].append((normal if normal @ high.D[k] > 0 else -normal, float(j[f"{outer}_depth_m"])))
            outside[low.id].add(high.id)
        found = {"members": 0, "free": 0, "turn_deg": 0.0, "lean_m": 0.0}
        for cut in laps.values():
            if len(cut) < 2:
                continue
            normals, depths = np.array([n for n, _ in cut]), np.array([d for _, d in cut])
            line = normals.mean(axis=0)
            line /= np.linalg.norm(line)
            lean = float((depths * np.tan(np.arccos(np.clip(normals @ line, -1.0, 1.0)))).max())
            found["members"] += 1
            found["free"] += lean <= clearance
            found["lean_m"] = max(found["lean_m"], lean)
            found["turn_deg"] = max(found["turn_deg"], float(np.degrees(np.arccos(np.clip(normals @ normals.T, -1.0, 1.0))).max()))
        placed, waiting = set(), {key for key in outside} | {m for v in outside.values() for m in v}
        under = defaultdict(set)
        for low, highs in outside.items():
            for high in highs:
                under[high].add(low)
        while True:  # place whatever has nothing unplaced beneath it; what is left over at the end lies in a loop
            ready = {m for m in waiting if under[m] <= placed}
            if not ready:
                break
            placed |= ready
            waiting -= ready
        found["ordered"] = not waiting
        return found


def _same_shape(a: Member, b: Member) -> bool:
    """True where two members are the same shape or mirror images: their bending and twist agree all along."""
    if abs(a.length - b.length) > 0.004 or a.width != b.width or a.depth != b.depth:
        return False
    at = np.linspace(0.0, 1.0, 60)
    for values, tolerance in (("kd", 0.03), ("kw", 0.03), ("tau", 0.03)):
        pa = np.interp(at, a.s / a.length, np.abs(getattr(a, values)))
        pb = np.interp(at, b.s / b.length, np.abs(getattr(b, values)))
        if np.abs(pa - pb).max() > tolerance:
            return False
    return True


def _its_own_mirror(m: Member) -> bool:
    """True where a member reads the same from either end, as a hoop does about the middle of its bay."""
    return all(np.abs(np.abs(k) - np.abs(k[::-1])).max() < 0.05 for k in (np.interp(np.linspace(0, m.length, 60), m.s, v) for v in (m.kd, m.kw)))


def _hand(m: Member) -> str:
    """Which of two mirror images a member is: by the way its section turns, or failing that the way it bends sideways."""
    turn = m.twist_deg[-1]
    if m.closed or (abs(turn) <= 1.0 and _its_own_mirror(m)):
        return ""
    if abs(turn) > 1.0:
        return "A" if turn > 0 else "B"
    sideways = float(np.trapezoid(m.kw, m.s))
    if abs(sideways) > 0.02:
        return "A" if sideways > 0 else "B"
    return ""


def load(folder: Path) -> Snapshot:
    folder = Path(folder)
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    design = json.loads((folder / "design.json").read_text(encoding="utf-8"))
    centre = json.loads((folder / "centrelines.json").read_text(encoding="utf-8"))
    with open(folder / "members.csv", newline="", encoding="utf-8") as f:
        rows = {r["id"]: r for r in csv.DictReader(f)}
    with open(folder / "joints.csv", newline="", encoding="utf-8") as f:
        joints = list(csv.DictReader(f))

    scarfs = defaultdict(list)
    for j in joints:
        if j["kind"] == "scarf":
            scarfs[j["member_a"]].append((float(j["a_at_m"]), float(j["a_length_m"])))

    members = []
    for c in centre["members"]:
        m = Member(
            id=c["id"],
            family=c["family"],
            width=c["width_m"],
            depth=c["depth_m"],
            closed=c["closed"],
            bezier=np.array(c["bezier_m"], dtype=float),
            row=rows[c["id"]],
            scarfs=scarfs[c["id"]],
        )
        _measure(m, np.array(c["points_m"], dtype=float), np.array(c["depth_axes"], dtype=float))
        m.ends = _ends(m, joints)
        m.hand = _hand(m)
        members.append(m)

    types = []
    for family in FAMILY_ORDER:
        groups: list[list[Member]] = []
        for m in sorted((m for m in members if m.family == family), key=lambda m: (-m.length, m.id)):
            for g in groups:
                if _same_shape(g[0], m):
                    g.append(m)
                    break
            else:
                groups.append([m])
        for n, g in enumerate(groups, 1):
            mark = f"{MARK[family]}{n}"
            for m in g:
                m.mark = mark
            types.append(PartType(mark, family, g, Counter(m.hand for m in g)))
    finished = edges = None
    if (folder / "bower.glb").exists():
        from . import milled

        meshes = milled.read(folder / "bower.glb")
        if all(m.id in meshes for m in members):
            finished = {m.id: meshes[m.id] for m in members}
            edges = {key: milled.edges(*mesh) for key, mesh in finished.items()}
    return Snapshot(manifest["name"], folder, manifest, design, members, joints, types, finished, edges)
