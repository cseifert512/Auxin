"""How a lapped lattice can go together: lines of entry, how far laps must open, where members would break.

At a lap one member lies outside the other. The notch in the outer member has walls that are the
sides of the inner one, and the notch in the inner member has walls that are the sides of the outer
one. Both pairs of walls stand square to the roof at that place.

The outer member goes on to every member inside it at once, along one straight line. Where that
line leaves the plane of a wall, the wall is in the way and has to open: from nothing at the floor
of the notch to (the notch's depth x the tangent of the angle) at the face. The notch in the outer
member opens at its room-side face, the notch in the inner member at its top face.

So any group of laps that one piece goes on to together has a best line, and with that line an
opening at each lap. This module finds both, and from them the fewest pieces a member can come in
for no lap to open by more than is allowed.

An opening need not show. It can be cut as a gap, the notch wider at its face. Or it can be taken
off the member that passes through the notch: that member keeps its full width at the face and is
narrower by the opening at mid-depth, the notch's wall leans to match, and the joint is tight on
both faces of the lattice. Either way the piece goes on along the same line. What the second costs
is timber inside the joint, so an opening is also given here as a share of that member's width.

`scripts/lattice_entry.py` prints what this finds for a snapshot and draws it. With --solids it also
checks these sums against the snapshot's finished timbers, by pulling each member back along its
line and finding where it first cuts into a neighbour.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

import numpy as np
from scipy.optimize import minimize


@dataclass(frozen=True)
class Lap:
    id: str
    inner: str  # member ID: the one cut on its outer face
    outer: str  # the one that lies outside it, cut on its inner face
    at_inner: float  # where along each, m
    at_outer: float
    out_inner: np.ndarray  # the way out of the roof there, as each member's own section has it (unit)
    out_outer: np.ndarray
    across_inner: np.ndarray  # each member's width axis there: square to its sides
    across_outer: np.ndarray
    cut_inner: float  # depth of the notch in each, m
    cut_outer: float
    where: np.ndarray

    def swapped(self) -> "Lap":
        """The same lap with the other member outside."""
        return Lap(self.id, self.outer, self.inner, self.at_outer, self.at_inner, self.out_outer, self.out_inner, self.across_outer, self.across_inner, self.cut_outer, self.cut_inner, self.where)


def laps(snap) -> list[Lap]:
    """Every lap of a snapshot at which one member lies outside the other."""
    by_id = snap.by_id

    def station(m, at):
        return min(int(np.searchsorted(m.s, min(max(at, 0.0), m.length))), len(m.s) - 1)

    found = []
    for j in snap.joints:
        if j["kind"] != "cross_lap" or {j["a_face"], j["b_face"]} != {"outer", "inner"}:
            continue
        lo, hi = ("a", "b") if j["a_face"] == "outer" else ("b", "a")  # a notch in a member's outer face takes the member outside it
        low, high = by_id[j[f"member_{lo}"]], by_id[j[f"member_{hi}"]]
        i, k = station(low, float(j[f"{lo}_at_m"])), station(high, float(j[f"{hi}_at_m"]))
        found.append(Lap(
            j["id"], low.id, high.id, float(j[f"{lo}_at_m"]), float(j[f"{hi}_at_m"]), -low.D[i], -high.D[k], low.W[i], high.W[k],
            float(j[f"{lo}_depth_m"]), float(j[f"{hi}_depth_m"]), np.array([float(j["x_m"]), float(j["y_m"]), float(j["z_m"])]),
        ))
    return found


def by_outer(found: list[Lap]) -> dict:
    """For each member that lies outside others: the laps it goes on to, in order along it."""
    on = defaultdict(list)
    for lap in found:
        on[lap.outer].append(lap)
    for group in on.values():
        group.sort(key=lambda lap: lap.at_outer)
    return dict(on)


def openings(line: np.ndarray, group: list[Lap]) -> tuple[np.ndarray, np.ndarray]:
    """How far each lap's walls must open for a piece to come off along `line`: at the room-side face, and at the top face (m)."""
    room = np.array([lap.cut_outer * abs(line @ lap.across_inner) / max(line @ lap.out_inner, 1e-6) for lap in group])
    top = np.array([lap.cut_inner * abs(line @ lap.across_outer) / max(line @ lap.out_outer, 1e-6) for lap in group])
    return room, top


def best_line(group: list[Lap], room_weight: float = 1.0, top_weight: float = 1.0) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The line along which a piece goes on to these laps with the least opening at the worst of them, and the openings.

    The weights say how much an opening on each face matters: a heavier room side moves the opening to the top.
    """
    mean = np.mean([lap.out_outer for lap in group], axis=0)
    mean /= np.linalg.norm(mean)
    u = np.cross(mean, (0.0, 0.0, 1.0))
    u = u / np.linalg.norm(u) if np.linalg.norm(u) > 1e-6 else np.array([1.0, 0.0, 0.0])
    v = np.cross(mean, u)

    def line(x):
        e = mean + x[0] * u + x[1] * v
        return e / np.linalg.norm(e)

    def worst(x):
        room, top = openings(line(x), group)
        return max((room * room_weight).max(), (top * top_weight).max())

    starts = ((0.0, 0.0), (0.2, 0.0), (-0.2, 0.0), (0.0, 0.2), (0.0, -0.2))
    found = min((minimize(worst, start, method="Nelder-Mead", options={"xatol": 1e-5, "fatol": 1e-7, "maxiter": 400}) for start in starts), key=lambda r: r.fun)
    e = line(found.x)
    return (e, *openings(e, group))


def pieces(group: list[Lap], allow_room: float, allow_top: float, meet_on_laps: bool = False) -> list[list[Lap]]:
    """The fewest pieces one member's laps fall into if no lap may open by more than is allowed on each face.

    Taking laps in order for as long as they fit gives the fewest, because a lap added never lets the others open less.

    With `meet_on_laps` two pieces meet over a crossing, where the member that crosses hides the break from the
    room: the lap they meet on then belongs to both. Where two neighbouring laps cannot share a line, the break
    stays between them.
    """

    def fits(laps_of_piece):
        if len(laps_of_piece) < 2:
            return True
        _, room, top = best_line(laps_of_piece, 1.0 / allow_room, 1.0 / allow_top)
        return room.max() <= allow_room + 1e-9 and top.max() <= allow_top + 1e-9

    out, piece = [], []
    for lap in group:
        if not piece or fits(piece + [lap]):
            piece = piece + [lap]
            continue
        out.append(piece)
        piece = [piece[-1], lap] if meet_on_laps and fits([piece[-1], lap]) else [lap]
    out.append(piece)
    return out


def layers(found: list[Lap]) -> dict:
    """Each lapped member's layer, 0 the innermost: one more than the highest layer it lies outside. Empty where the order runs in a loop."""
    inside = defaultdict(set)
    members = set()
    for lap in found:
        inside[lap.outer].add(lap.inner)
        members |= {lap.inner, lap.outer}
    level, waiting = {}, set(members)
    while waiting:
        ready = {m for m in waiting if inside[m] <= level.keys()}
        if not ready:
            return {}
        for m in ready:
            level[m] = 1 + max((level[x] for x in inside[m]), default=-1)
        waiting -= ready
    return level
