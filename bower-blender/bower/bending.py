"""How a member bends, split the two ways a timber can be bent, and how fast its section twists.

`min_bend_radius` on a path gives one radius: the tightest the centreline turns, whichever way.
A rectangular section bends very differently the two ways. Bent through its depth (the bend
lies along the depth axis, the member arches toward its room face or away) the stiff way of the
section is bent; bent through its width (the bend lies along the width axis, the member curves
sideways in the surface it lies in) the thin way is. A joiner wants both, and the twist.

    through_depth_m     tightest radius of the bend along the depth axis (None: never bends that way)
    through_width_m     tightest radius of the bend along the width axis
    radius_over_depth   through_depth_m / member.depth: the section's thickness that way, in radii
    radius_over_width   through_width_m / member.width
    twist_deg_per_m     the fastest the section turns about the centreline, degrees per metre

Pure Python (no bpy). These are geometric quantities, not a fabrication check: the limits a
fabricator works to come from them and from how the piece is made (laminated, milled, steamed).
"""
from __future__ import annotations

import math

from .centreline import cross, dot, mul, norm, sub
from .member import Member


def _curvature_vector(path, s: float) -> tuple:
    """The centreline's curvature at arc length `s`, as a vector toward the centre of the bend (length 1/radius)."""
    seg, t = path._locate(s)
    v, a = path.velocity(seg, t), path.acceleration(seg, t)
    speed = norm(v)
    if speed < 1e-12:
        return (0.0, 0.0, 0.0)
    return mul(cross(cross(v, a), v), 1.0 / speed**4)


def bends(member: Member, step: float = 0.05) -> dict:
    """The tightest bend of a member each way, and its fastest twist, sampled every `step` metres."""
    path = member.path
    length = path.length
    count = max(2, math.ceil(length / step))
    worst_depth = worst_width = 0.0
    at_depth = at_width = 0.0
    twist, previous = 0.0, None
    for k in range(count + 1):
        s = length * k / count
        st = path.station_at(s)
        bend = _curvature_vector(path, s)
        kd, kw = abs(dot(bend, st.depth_axis)), abs(dot(bend, st.width_axis))
        if kd > worst_depth:
            worst_depth, at_depth = kd, s
        if kw > worst_width:
            worst_width, at_width = kw, s
        if previous is not None:
            # how far the depth axis has turned about the tangent since the last station
            turned = sub(st.depth_axis, mul(st.tangent, dot(st.depth_axis, st.tangent)))
            before = sub(previous.depth_axis, mul(st.tangent, dot(previous.depth_axis, st.tangent)))
            n1, n2 = norm(turned), norm(before)
            if n1 > 1e-9 and n2 > 1e-9:
                c = max(-1.0, min(1.0, dot(turned, before) / (n1 * n2)))
                twist = max(twist, math.degrees(math.acos(c)) / (s - previous.s))
        previous = st
    depth_r = 1.0 / worst_depth if worst_depth > 1e-9 else None
    width_r = 1.0 / worst_width if worst_width > 1e-9 else None
    return {
        "through_depth_m": None if depth_r is None else round(depth_r, 4),
        "through_depth_at_m": round(at_depth, 3),
        "through_width_m": None if width_r is None else round(width_r, 4),
        "through_width_at_m": round(at_width, 3),
        "radius_over_depth": None if depth_r is None else round(depth_r / member.depth, 1),
        "radius_over_width": None if width_r is None else round(width_r / member.width, 1),
        "twist_deg_per_m": round(twist, 2),
    }


def tightest(member: Member, step: float = 0.05) -> float | None:
    """The tightest radius either way: the smaller of the two in `bends`, None for a straight member."""
    b = bends(member, step)
    radii = [r for r in (b["through_depth_m"], b["through_width_m"]) if r is not None]
    return min(radii) if radii else None
