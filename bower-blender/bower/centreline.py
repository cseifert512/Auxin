"""Member centrelines as piecewise cubic Bezier paths.

Pure Python: no bpy and no numpy, so the same code runs inside Blender and in a
plain interpreter. Units are metres; axes are Z up, Y north.

A path carries a section-orientation hint at each anchor (`depth_axis`), so the
frame along a member is stated by whatever generated the path instead of being
guessed from curvature, which flips at inflections and is undefined on straights.
"""
from __future__ import annotations

import math
from bisect import bisect_right
from dataclasses import dataclass

Vec = tuple[float, float, float]


def add(a: Vec, b: Vec) -> Vec:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def sub(a: Vec, b: Vec) -> Vec:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def mul(a: Vec, s: float) -> Vec:
    return (a[0] * s, a[1] * s, a[2] * s)


def dot(a: Vec, b: Vec) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a: Vec, b: Vec) -> Vec:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def norm(a: Vec) -> float:
    return math.sqrt(dot(a, a))


def unit(a: Vec) -> Vec:
    length = norm(a)
    if length < 1e-12:
        raise ValueError("cannot normalise a zero-length vector")
    return mul(a, 1.0 / length)


def reject(v: Vec, axis: Vec) -> Vec:
    """The part of `v` perpendicular to the unit vector `axis`."""
    return sub(v, mul(axis, dot(v, axis)))


def solved(lower, diagonal, upper, right) -> list:
    """The solution of a tridiagonal system whose right-hand sides are vectors (the Thomas algorithm)."""
    count = len(diagonal)
    diagonal, right = list(diagonal), [tuple(r) for r in right]
    for i in range(1, count):
        w = lower[i] / diagonal[i - 1]
        diagonal[i] -= w * upper[i - 1]
        right[i] = sub(right[i], mul(right[i - 1], w))
    out = [None] * count
    out[-1] = mul(right[-1], 1.0 / diagonal[-1])
    for i in range(count - 2, -1, -1):
        out[i] = mul(sub(right[i], mul(out[i + 1], upper[i])), 1.0 / diagonal[i])
    return out


def fair(values, steps, start: Vec | None = None, end: Vec | None = None, closed: bool = False) -> tuple[list, list]:
    """The fair curve through `values` set `steps` apart: the values it passes through, and its slope at each.

    Between each two values the curve is one cubic, and where two cubics meet their slope and the
    rate at which the slope changes both carry through: nothing steps anywhere along it. This is
    the curve a thin batten takes when it is sprung through the values. Used for the points of a
    centreline (where the rate the slope changes is the bend) and for the way a section faces
    along it (where it is the rate the section turns).

    An end is free unless a slope is given for it: the batten carries no bend there. With a slope
    given (`start`, `end`) the curve leaves that end with that slope and with no bend either, so
    it can run on from something straight without a step. One batten cannot be held to both and
    still pass through every value, so the value next to that end is let go: it comes back where
    the batten puts it. A closed curve (`closed`, `steps` one for each value, the last back to the
    first) has no ends.
    """
    count = len(values)
    values = [tuple(v) for v in values]
    zero = (0.0, 0.0, 0.0)
    if closed:
        lower = [1.0 / steps[i - 1] for i in range(count)]
        upper = [1.0 / steps[i] for i in range(count)]
        diagonal = [2.0 * (lower[i] + upper[i]) for i in range(count)]
        right = [mul(add(mul(sub(values[i], values[i - 1]), lower[i] ** 2), mul(sub(values[(i + 1) % count], values[i]), upper[i] ** 2)), 3.0) for i in range(count)]
        # The first and last equations each reach round to the other end. Solved as a tridiagonal
        # system put right by one correction (Sherman and Morrison).
        gamma = -diagonal[0]
        trimmed = list(diagonal)
        trimmed[0] -= gamma
        trimmed[-1] -= lower[0] * upper[-1] / gamma
        y = solved(lower, trimmed, upper, right)
        z = solved(lower, trimmed, upper, [(gamma, 0.0, 0.0)] + [zero] * (count - 2) + [(upper[-1], 0.0, 0.0)])
        scale = 1.0 + z[0][0] + lower[0] * z[-1][0] / gamma
        carry = mul(add(y[0], mul(y[-1], lower[0] / gamma)), 1.0 / scale)
        return values, [sub(y[i], mul(carry, z[i][0])) for i in range(count)]
    if count < 2 + (start is not None) + (end is not None):
        raise ValueError("too few values to leave an end with a given slope and no bend")
    last = count - 1
    # Each equation: lower * slope before + diagonal * slope here + upper * slope after = a sum of the values.
    lower, diagonal, upper = [0.0] * count, [0.0] * count, [0.0] * count
    weights = [{} for _ in range(count)]  # the right-hand side: value index -> its weight
    extra = [zero] * count  # and what is added to it outright
    for i in range(1, last):
        a, b = 1.0 / steps[i - 1], 1.0 / steps[i]
        lower[i], diagonal[i], upper[i] = a, 2.0 * (a + b), b
        weights[i] = {i - 1: -3.0 * a * a, i: 3.0 * (a * a - b * b), i + 1: 3.0 * b * b}
    if start is None:  # no bend: 2 m0 + m1 = 3 (v1 - v0) / h0
        diagonal[0], upper[0], weights[0] = 2.0, 1.0, {0: -3.0 / steps[0], 1: 3.0 / steps[0]}
    else:
        diagonal[0], extra[0] = 1.0, tuple(start)
    if end is None:
        diagonal[last], lower[last], weights[last] = 2.0, 1.0, {last - 1: -3.0 / steps[-1], last: 3.0 / steps[-1]}
    else:
        diagonal[last], extra[last] = 1.0, tuple(end)
    # A value that is let go is where no bend at its end puts it: v1 = v0 + h0 (2 m0 + m1) / 3, and
    # v[last - 1] = v[last] - h (2 m[last] + m[last - 1]) / 3. Put into every equation that names it.
    for given, free, held, sign, step in ((start, 1, 0, 1.0, steps[0]), (end, last - 1, last, -1.0, steps[-1])):
        if given is None:
            continue
        for i in range(count):
            w = weights[i].pop(free, 0.0)
            if not w:
                continue
            weights[i][held] = weights[i].get(held, 0.0) + w
            extra[i] = add(extra[i], mul(given, sign * w * 2.0 * step / 3.0))
            shift = sign * w * step / 3.0  # of the free value's own slope, taken to the left-hand side
            if i == free:
                diagonal[i] -= shift
            elif i == free + 1:
                lower[i] -= shift
            else:
                upper[i] -= shift
    right = []
    for i in range(count):
        total = extra[i]
        for k, w in weights[i].items():
            total = add(total, mul(values[k], w))
        right.append(total)
    slopes = solved(lower, diagonal, upper, right)
    if start is not None:
        values[1] = add(values[0], mul(add(mul(slopes[0], 2.0), slopes[1]), steps[0] / 3.0))
    if end is not None:
        values[last - 1] = sub(values[last], mul(add(mul(slopes[last], 2.0), slopes[last - 1]), steps[-1] / 3.0))
    return values, slopes


@dataclass(frozen=True)
class Anchor:
    """One Bezier anchor: a point, its two handles and the section depth direction there.

    `depth_axis` is only needed by paths that carry a section (members); envelope
    boundary curves leave it unset.
    """

    co: Vec
    handle_left: Vec
    handle_right: Vec
    depth_axis: Vec | None = None


@dataclass(frozen=True)
class Station:
    """A sample on a path with an orthonormal section frame (width x depth = tangent)."""

    s: float  # arc length from the start, m
    point: Vec
    tangent: Vec
    depth_axis: Vec
    width_axis: Vec


class BezierPath:
    """An open chain of cubic Bezier segments through `anchors`."""

    TABLE_STEPS = 64  # parameter steps per segment in the arc-length table

    def __init__(self, anchors):
        self.anchors = tuple(anchors)
        if len(self.anchors) < 2:
            raise ValueError("a path needs at least two anchors")
        self._lengths = self._arc_table()
        self._faces = None

    @property
    def segment_count(self) -> int:
        return len(self.anchors) - 1

    @property
    def length(self) -> float:
        return self._lengths[-1]

    def _controls(self, seg: int):
        a, b = self.anchors[seg], self.anchors[seg + 1]
        return a.co, a.handle_right, b.handle_left, b.co

    def point(self, seg: int, t: float) -> Vec:
        p0, p1, p2, p3 = self._controls(seg)
        u = 1.0 - t
        w0, w1, w2, w3 = u * u * u, 3 * u * u * t, 3 * u * t * t, t * t * t
        return tuple(w0 * p0[k] + w1 * p1[k] + w2 * p2[k] + w3 * p3[k] for k in range(3))

    def velocity(self, seg: int, t: float) -> Vec:
        p0, p1, p2, p3 = self._controls(seg)
        u = 1.0 - t
        w0, w1, w2 = 3 * u * u, 6 * u * t, 3 * t * t
        return tuple(
            w0 * (p1[k] - p0[k]) + w1 * (p2[k] - p1[k]) + w2 * (p3[k] - p2[k]) for k in range(3)
        )

    def acceleration(self, seg: int, t: float) -> Vec:
        p0, p1, p2, p3 = self._controls(seg)
        u = 1.0 - t
        return tuple(
            6 * (u * (p2[k] - 2 * p1[k] + p0[k]) + t * (p3[k] - 2 * p2[k] + p1[k])) for k in range(3)
        )

    def curvature(self, seg: int, t: float) -> float:
        v = self.velocity(seg, t)
        return norm(cross(v, self.acceleration(seg, t))) / norm(v) ** 3

    def _arc_table(self) -> list[float]:
        """Cumulative arc length at every 1/TABLE_STEPS of parameter (Simpson's rule per step)."""
        n = self.TABLE_STEPS
        lengths = [0.0]
        for seg in range(self.segment_count):
            for j in range(n):
                t0, t1 = j / n, (j + 1) / n
                speeds = (
                    norm(self.velocity(seg, t0))
                    + 4 * norm(self.velocity(seg, 0.5 * (t0 + t1)))
                    + norm(self.velocity(seg, t1))
                )
                lengths.append(lengths[-1] + (t1 - t0) / 6.0 * speeds)
        return lengths

    def _locate(self, s: float) -> tuple[int, float]:
        """Segment index and parameter at arc length `s`."""
        lengths, n = self._lengths, self.TABLE_STEPS
        i = min(max(bisect_right(lengths, s) - 1, 0), len(lengths) - 2)
        u = (i + (s - lengths[i]) / (lengths[i + 1] - lengths[i])) / n
        seg = min(int(u), self.segment_count - 1)
        return seg, min(max(u - seg, 0.0), 1.0)

    def _facing(self) -> tuple:
        """How the section faces along the path: at each anchor its arc length, the way it faces and the rate that changes.

        The way a section faces is given at the anchors. Between them it is carried by a fair curve
        over arc length (`fair`), so the rate at which a section turns never steps: blended in a
        straight line from one anchor to the next, that rate would step at every anchor, and each
        edge of the timber would have a slight crease there. Where the path starts or ends with
        anchors that all face one way (a leg) the section faces that way all along them, and
        begins to turn only gradually where they end.
        """
        if self._faces is None:
            axes = [a.depth_axis for a in self.anchors]
            if any(a is None for a in axes):
                raise ValueError("this path has no depth axes, so it cannot give section frames")
            n, last = self.TABLE_STEPS, len(axes) - 1
            at = [self._lengths[i * n] for i in range(last + 1)]
            steps = [b - a for a, b in zip(at, at[1:])]
            still = (0.0, 0.0, 0.0)

            def same(i: int, j: int) -> bool:
                return norm(sub(axes[i], axes[j])) < 1e-12

            lead = 0
            while lead < last and same(lead + 1, 0):
                lead += 1
            tail = last
            while tail > lead and same(tail - 1, last):
                tail -= 1
            slopes = [still] * (last + 1)
            if tail > lead:
                closed = last >= 3 and not lead and tail == last and norm(sub(self.anchors[0].co, self.anchors[-1].co)) < 1e-6 and same(0, last)
                if closed:
                    _, round_ = fair(axes[:-1], steps, closed=True)
                    slopes = round_ + [round_[0]]
                else:
                    leaving, arriving = (still if lead else None), (still if tail < last else None)
                    if tail - lead + 1 < 2 + (leaving is not None) + (arriving is not None):
                        leaving = arriving = None  # too few anchors between two legs to turn that gently
                    axes[lead : tail + 1], slopes[lead : tail + 1] = fair(axes[lead : tail + 1], steps[lead:tail], leaving, arriving)
            self._faces = (at, axes, slopes)
        return self._faces

    def _station(self, s: float, seg: int, t: float) -> Station:
        tangent = unit(self.velocity(seg, t))
        at, axes, slopes = self._facing()
        step = at[seg + 1] - at[seg]
        u = min(1.0, max(0.0, (s - at[seg]) / step))
        u2, u3 = u * u, u * u * u
        hint = add(
            add(mul(axes[seg], 2.0 * u3 - 3.0 * u2 + 1.0), mul(axes[seg + 1], 3.0 * u2 - 2.0 * u3)),
            add(mul(slopes[seg], (u3 - 2.0 * u2 + u) * step), mul(slopes[seg + 1], (u3 - u2) * step)),
        )
        depth = unit(reject(hint, tangent))
        return Station(s, self.point(seg, t), tangent, depth, cross(depth, tangent))

    def stations(self, max_spacing: float) -> list[Station]:
        """Frames at equal arc-length intervals no longer than `max_spacing`, ends included.

        The limit has 1 ppm of slack so that a 5 m path approximated to within a
        micron still divides into 100 intervals of 0.05 m rather than 101.
        """
        count = max(1, math.ceil(self.length / max_spacing * (1 - 1e-6)))
        return [self._station(s, *self._locate(s)) for s in (self.length * j / count for j in range(count + 1))]

    def station_at(self, s: float) -> Station:
        """The frame at arc length `s` from the start."""
        s = min(max(s, 0.0), self.length)
        return self._station(s, *self._locate(s))

    def point_at(self, fraction: float) -> Vec:
        """The point at `fraction` of the path's arc length (0 is the start, 1 the end)."""
        return self.point(*self._locate(fraction * self.length))

    def reversed(self) -> "BezierPath":
        """The same curve traversed from its end to its start."""
        return BezierPath(Anchor(a.co, a.handle_right, a.handle_left, a.depth_axis) for a in reversed(self.anchors))

    def points_uniform_parameter(self, resolution: int) -> list[Vec]:
        """Points at `resolution` equal parameter steps per segment, as Blender evaluates a Bezier spline."""
        points = [self.anchors[0].co]
        for seg in range(self.segment_count):
            points.extend(self.point(seg, j / resolution) for j in range(1, resolution + 1))
        return points

    def min_bend_radius(self) -> tuple[float | None, float]:
        """Tightest sampled radius of curvature and the arc length where it occurs.

        Sampled at the arc-length table's density. The radius is None for a straight path.
        """
        n = self.TABLE_STEPS
        worst, at = 0.0, 0.0
        for i, s in enumerate(self._lengths):
            seg = min(i // n, self.segment_count - 1)
            k = self.curvature(seg, i / n - seg)
            if k > worst:
                worst, at = k, s
        return (1.0 / worst if worst > 1e-12 else None), at


def plane_path(origin: Vec, direction: Vec, segments) -> BezierPath:
    """A path in the vertical plane through `origin` along the horizontal unit vector `direction`.

    `segments` are cubics in plane coordinates, four (distance, height) points each, every one
    starting where the last ended. The section depth axis is the in-plane normal on the right of
    travel, which is the underside of a rising rib.
    """

    def lift(p):
        return (origin[0] + direction[0] * p[0], origin[1] + direction[1] * p[0], origin[2] + p[1])

    def normal(a, b):
        td, tz = b[0] - a[0], b[1] - a[1]
        length = math.hypot(td, tz)
        return (direction[0] * tz / length, direction[1] * tz / length, -td / length)

    first = segments[0]
    anchors = [Anchor(lift(first[0]), lift(first[0]), lift(first[1]), normal(first[0], first[1]))]
    for k, (_, _, p2, p3) in enumerate(segments):
        leaving = segments[k + 1][1] if k + 1 < len(segments) else p3
        anchors.append(Anchor(lift(p3), lift(p2), lift(leaving), normal(p2, p3)))
    return BezierPath(anchors)


def arc_path(
    start: Vec,
    start_tangent: Vec,
    bend_toward: Vec,
    radius: float,
    length: float,
    max_segment_angle: float = math.radians(45),
) -> BezierPath:
    """A circular arc leaving `start` along `start_tangent` and curving toward `bend_toward`.

    The arc is built from cubic Beziers of at most `max_segment_angle` each, which
    keeps the radial error under 5e-6 x radius. Section depth lies in the plane of
    curvature and points at the centre of the arc (the intrados side).
    """
    t0 = unit(start_tangent)
    d = unit(reject(bend_toward, t0))
    sweep = length / radius
    count = max(1, math.ceil(sweep / max_segment_angle - 1e-9))
    step = sweep / count
    handle = 4.0 / 3.0 * math.tan(step / 4.0) * radius
    centre = add(start, mul(d, radius))
    anchors = []
    for i in range(count + 1):
        phi = i * step
        to_centre = sub(mul(d, math.cos(phi)), mul(t0, math.sin(phi)))
        tangent = add(mul(d, math.sin(phi)), mul(t0, math.cos(phi)))
        co = sub(centre, mul(to_centre, radius))
        anchors.append(Anchor(co, sub(co, mul(tangent, handle)), add(co, mul(tangent, handle)), to_centre))
    return BezierPath(anchors)
