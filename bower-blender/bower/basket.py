"""The basket: a tower of flats whose outside is one woven timber shell.

Two hands of long strands spiral up round a stack of floors and cross each other
flush, notched into one layer. The weave is tighter low and opens as it rises,
so its almond-shaped holes are smaller near the ground. A level ring runs in the
shell at every floor: the edge the balconies hang from. A sill ring carries the
strands at the base and a crown rim is seated on their heads at the top, round a
roof garden. The floors stand inside, set back from the shell, so every flat has
a balcony between its glass and the weave. The basket stands on something else
(an arcade of shops): this module builds only the shell and the floor outlines.

Members (all "primary")
    <id>.s.cw.NN     strands that turn clockwise as they climb (seen from above), family families.strand
    <id>.s.ccw.NN    strands that turn counter-clockwise as they climb
    <id>.ring.fK     the ring in the shell at floor K (K = 1 lowest), family families.ring
    <id>.ring.base   the sill: a level ring under the strands' feet, family families.sill
    <id>.ring.top    the rim: a level collar seated on the strands' heads, family families.rim

A strand runs from the sill (its start, the foot) to the rim (its end, the head).
Strands and floor rings lie in the shell with their section's depth square to it,
toward the room, and all have one depth, so they cross flush. The sill and rim
lie level (depth vertical), as the room generator's crown ring does.

IDs are stable: a strand is named by its hand and the place its foot stands on
the sill, a floor ring by its floor, so a rebuild gives the same names.

Joints (found by bower/joints.py, except the feet)
    cross_lap    strand over strand, and strand over floor ring: flush, each notched half its depth
    crown_seat   each strand's head let into the underside of the rim
    seat         each strand's foot, cut level, let into the top of the sill (made here)
    scarf        splices in strands and rings longer than max_piece_length_m
A strand's foot and head share a node name with the sill and the rim, so those
pairs are jointed and never lapped.

The shell. In plan its outline is the superellipse |x/a|^p + |y/b|^p = 1
(a, b = axes_m, p = squareness: 2 is an ellipse, toward 4 a rounded rectangle),
turned by bearing_deg about centre_m. A place round it is t in [0, 1), the
fraction of its perimeter from the a axis, counter-clockwise. At height z the
outline is scaled by s(z), the fair curve (a batten's) through `profile`: that is
the waist, the swell, the pinch under the rim and the rim's flare. So the shell
is S(t, z) = centre + s(z) O(t), at height z.

The weave rule. With N strands per hand, cw strand i stands at
t = i/N - w(z) and ccw strand j at t = (j + 1/2)/N + w(z): their feet interleave
half a step apart, so no two strands start at one point. A cw and a ccw strand
cross where w is an odd multiple of 1/(4N); those are the rows of crossings, N
crossings in each. Halfway between two rows (w a multiple of 1/(2N)) no two
strands cross, and that is where each ring goes, so a ring never passes through
a crossing and three members never meet at one point. w is 0 at the base, steps
up by rows[f]/(2N) from each ring to the next (so stretch f, between two rings,
holds rows[f] rows of crossings) and reaches sum(rows)/(2N) at the top, where the
heads interleave too. Between those knots w is the fair curve through them; it
must climb all the way. More rows in a stretch make the strands flatter there
and the holes smaller.

Parameters (spec, also design/basket_C.json)
    id                 no dots
    centre_m, bearing_deg, axes_m, squareness     the plan outline at scale 1
    base_z_m, top_z_m  the sill and the rim
    profile            [[z, scale], ...] covering base to top
    floors_z_m         levels strictly between base and top, rising, each with a floor ring
    standoff_m         how far inside the shell the floor edge stands, in plan, where the shell comes
                       nearest it over the storey above
    strands            strands of each hand
    rows               rows of crossings in each stretch, base to floor 1, ..., last floor to top
    families           {"strand", "ring", "rim", "sill"}: the family of each kind of member
    sections_m, bend_floor_m, joints, crown        optional overrides of the defaults below

Pure Python (no bpy). Sections and floors are provisional concept values:
nothing here is a structural or fabrication check.
"""
from __future__ import annotations

import math
from bisect import bisect_right
from collections import defaultdict

from .bending import bends
from .centreline import cross, dot, fair, mul, norm, sub, unit
from .envelope import closed_spline, spline
from .joints import Cut, Joint, find_joints
from .member import Member
from .topology import DesignError

# Provisional concept values, not engineered sizes or a supplier's limits.
SECTIONS_M = {"rib": [0.08, 0.22], "fill": [0.07, 0.22], "ring": [0.1, 0.22], "crown": [0.28, 0.1], "sill": [0.28, 0.22]}  # width, depth
BEND_FLOOR_M = {"rib": 0.6, "fill": 0.6, "ring": 0.9, "crown": 0.99, "sill": 0.99}  # tightest radius before a member is reported too tight
JOINTS = {"lap_order": ["ring", "hoop", "cw", "ccw"], "lap_clearance_m": 0.003, "housing_depth_m": 0.05, "max_piece_length_m": 12.0, "cut_meshes": "none"}
CROWN = {"seat_m": 0.03}  # how far heads are let into the rim, and feet into the sill
FAMILIES = {"strand": "rib", "ring": "ring", "rim": "crown", "sill": "sill"}

STRAND_SPACING_M = 0.2  # how far apart the points a strand is drawn through are
RING_SPACING_M = 0.3
FLOOR_SPACING_M = 0.5
OUTLINE_STEPS = 4096  # polar steps in the table that turns a fraction of the perimeter into a place


class _Batten:
    """The fair curve (a batten sprung through the knots) of one value against another, with its slope."""

    def __init__(self, xs, ys):
        self.xs = [float(x) for x in xs]
        values, slopes = fair([(float(y), 0.0, 0.0) for y in ys], [b - a for a, b in zip(self.xs, self.xs[1:])])
        self.ys, self.ms = [v[0] for v in values], [m[0] for m in slopes]

    def _piece(self, x: float):
        i = min(max(bisect_right(self.xs, x) - 1, 0), len(self.xs) - 2)
        h = self.xs[i + 1] - self.xs[i]
        return i, h, (x - self.xs[i]) / h

    def __call__(self, x: float) -> float:
        i, h, u = self._piece(x)
        u2, u3 = u * u, u * u * u
        return (2 * u3 - 3 * u2 + 1) * self.ys[i] + (u3 - 2 * u2 + u) * h * self.ms[i] + (3 * u2 - 2 * u3) * self.ys[i + 1] + (u3 - u2) * h * self.ms[i + 1]

    def slope(self, x: float) -> float:
        i, h, u = self._piece(x)
        u2 = u * u
        return (6 * u2 - 6 * u) / h * self.ys[i] + (3 * u2 - 4 * u + 1) * self.ms[i] + (6 * u - 6 * u2) / h * self.ys[i + 1] + (3 * u2 - 2 * u) * self.ms[i + 1]


class Outline:
    """The plan outline at scale 1: a superellipse, turned and placed, walked by fraction of its perimeter."""

    def __init__(self, axes, squareness: float, centre, bearing_deg: float):
        self.a, self.b, self.p = float(axes[0]), float(axes[1]), float(squareness)
        self.centre = (float(centre[0]), float(centre[1]))
        angle = math.radians(bearing_deg)
        self.cos, self.sin = math.cos(angle), math.sin(angle)
        self.phis = [2.0 * math.pi * k / OUTLINE_STEPS for k in range(OUTLINE_STEPS + 1)]
        pts = [self._local(phi) for phi in self.phis]
        self.along = [0.0]
        for p, q in zip(pts, pts[1:]):
            self.along.append(self.along[-1] + math.hypot(q[0] - p[0], q[1] - p[1]))
        self.perimeter = self.along[-1]

    def radius(self, phi: float) -> float:
        c, s = abs(math.cos(phi)) / self.a, abs(math.sin(phi)) / self.b
        return (c**self.p + s**self.p) ** (-1.0 / self.p)

    def _local(self, phi: float):
        r = self.radius(phi)
        return (r * math.cos(phi), r * math.sin(phi))

    def _turn(self, v):
        return (self.cos * v[0] - self.sin * v[1], self.sin * v[0] + self.cos * v[1])

    def phi(self, t: float) -> float:
        d = (t % 1.0) * self.perimeter
        k = min(max(bisect_right(self.along, d) - 1, 0), OUTLINE_STEPS - 1)
        return self.phis[k] + (self.phis[k + 1] - self.phis[k]) * (d - self.along[k]) / (self.along[k + 1] - self.along[k])

    def t_of_phi(self, phi: float) -> float:
        phi %= 2.0 * math.pi
        k = min(int(phi / (2.0 * math.pi) * OUTLINE_STEPS), OUTLINE_STEPS - 1)
        return (self.along[k] + (self.along[k + 1] - self.along[k]) * (phi - self.phis[k]) / (self.phis[k + 1] - self.phis[k])) / self.perimeter

    def t_of_point(self, x: float, y: float) -> float:
        """The fraction of the perimeter in the direction of a plan point, seen from the centre."""
        dx, dy = x - self.centre[0], y - self.centre[1]
        lx, ly = self.cos * dx + self.sin * dy, -self.sin * dx + self.cos * dy
        return self.t_of_phi(math.atan2(ly, lx))

    def at(self, t: float):
        """O(t) relative to the centre (turned), and O'(t), its rate of change with t (length = perimeter)."""
        phi = self.phi(t)
        h = 1e-6
        p, q = self._local(phi - h), self._local(phi + h)
        dx, dy = q[0] - p[0], q[1] - p[1]
        speed = math.hypot(dx, dy)
        return self._turn(self._local(phi)), self._turn((dx / speed * self.perimeter, dy / speed * self.perimeter))

    def plan_radius(self, t: float, scale: float = 1.0) -> float:
        """The radius of curvature of the outline in plan at t, at a scale."""
        h = 1e-4
        (_, d0), (_, d1) = self.at(t - h), self.at(t + h)
        turn = math.atan2(d0[0] * d1[1] - d0[1] * d1[0], d0[0] * d1[0] + d0[1] * d1[1])
        return math.inf if abs(turn) < 1e-15 else scale * 2.0 * h * self.perimeter / abs(turn)


class Shell:
    """The shell surface S(t, z) = centre + s(z) O(t), at height z."""

    def __init__(self, outline: Outline, profile):
        self.outline = outline
        self.scale = _Batten([p[0] for p in profile], [p[1] for p in profile])

    def point(self, t: float, z: float):
        o, _ = self.outline.at(t)
        s, c = self.scale(z), self.outline.centre
        return (c[0] + s * o[0], c[1] + s * o[1], z)

    def frame(self, t: float, z: float):
        """S, dS/dt, dS/dz and the unit normal into the building."""
        o, d = self.outline.at(t)
        s, ds, c = self.scale(z), self.scale.slope(z), self.outline.centre
        point = (c[0] + s * o[0], c[1] + s * o[1], z)
        st, sz = (s * d[0], s * d[1], 0.0), (ds * o[0], ds * o[1], 1.0)
        inward = mul(unit(cross(st, sz)), -1.0)
        assert inward[0] * o[0] + inward[1] * o[1] < 0.0, "the shell's normal should point in toward the axis"
        return point, st, sz, inward

    def plan_normal(self, t: float):
        """The outline's outward normal in plan at t (the same at every scale)."""
        _, d = self.outline.at(t)
        length = math.hypot(d[0], d[1])
        return (d[1] / length, -d[0] / length)


def _merged(defaults: dict, given) -> dict:
    out = {k: (list(v) if isinstance(v, list) else v) for k, v in defaults.items()}
    out.update(given or {})
    return out


def _check(spec: dict) -> None:
    sid = spec.get("id", "")
    if not isinstance(sid, str) or not sid or "." in sid:
        raise DesignError(f"basket id {sid!r} must be a name with no dots")
    base, top = float(spec["base_z_m"]), float(spec["top_z_m"])
    if top <= base:
        raise DesignError(f"{sid}: the top ({top} m) must be above the base ({base} m)")
    floors = [float(z) for z in spec["floors_z_m"]]
    levels = [base] + floors + [top]
    if any(b <= a for a, b in zip(levels, levels[1:])):
        raise DesignError(f"{sid}: floors_z_m must rise, each strictly between the base ({base} m) and the top ({top} m)")
    rows = spec["rows"]
    if len(rows) != len(floors) + 1:
        raise DesignError(f"{sid}: rows needs one count per stretch, {len(floors) + 1} for {len(floors)} floors, not {len(rows)}")
    if any(not isinstance(r, int) or r < 1 for r in rows):
        raise DesignError(f"{sid}: every stretch needs at least one row of crossings (a whole number), not {rows}")
    n = spec["strands"]
    if not isinstance(n, int) or n < 6:
        raise DesignError(f"{sid}: strands per hand must be a whole number of at least 6, not {n}")
    profile = spec["profile"]
    zs = [float(p[0]) for p in profile]
    if len(profile) < 2 or any(b <= a for a, b in zip(zs, zs[1:])):
        raise DesignError(f"{sid}: the profile needs two or more points at rising heights")
    if zs[0] > base + 1e-9 or zs[-1] < top - 1e-9:
        raise DesignError(f"{sid}: the profile runs {zs[0]} to {zs[-1]} m and must cover the base ({base} m) to the top ({top} m)")
    if any(float(p[1]) <= 0.0 for p in profile):
        raise DesignError(f"{sid}: every scale in the profile must be above 0")
    if not 1.5 <= float(spec["squareness"]) <= 6.0:
        raise DesignError(f"{sid}: squareness must be between 1.5 (pointed) and 6 (nearly square), not {spec['squareness']}")
    if min(spec["axes_m"]) <= 0.0:
        raise DesignError(f"{sid}: both axes must be above 0")


def _crossing_rows(w: _Batten, n: int, total: int, base: float, top: float):
    """Height of every w level k/(4N), k = 0 .. 2 total, by bisection (w climbs)."""

    def z_of(level: float) -> float:
        lo, hi = base, top
        for _ in range(60):
            mid = 0.5 * (lo + hi)
            lo, hi = (mid, hi) if w(mid) < level else (lo, mid)
        return 0.5 * (lo + hi)

    return [z_of(k / (4.0 * n)) for k in range(2 * total + 1)]


def build_basket(spec: dict):
    """The basket's members, joints and report. See the module docstring."""
    _check(spec)
    sid = spec["id"]
    fam = _merged(FAMILIES, spec.get("families"))
    sections = _merged(SECTIONS_M, spec.get("sections_m"))
    floors_bend = _merged(BEND_FLOOR_M, spec.get("bend_floor_m"))
    jcfg = _merged(JOINTS, spec.get("joints"))
    crown = _merged(CROWN, spec.get("crown"))
    for kind, family in fam.items():
        if family not in sections:
            raise DesignError(f"{sid}: no section for the {kind} family {family!r}")
    n, rows = spec["strands"], list(spec["rows"])
    base, top = float(spec["base_z_m"]), float(spec["top_z_m"])
    floors = [float(z) for z in spec["floors_z_m"]]
    standoff = float(spec["standoff_m"])
    seat = float(crown["seat_m"])

    outline = Outline(spec["axes_m"], spec["squareness"], spec.get("centre_m", (0.0, 0.0)), spec.get("bearing_deg", 0.0))
    shell = Shell(outline, spec["profile"])
    levels = [base] + floors + [top]
    for k in range(400):  # the profile's batten may dip between its points
        z = base + (top - base) * k / 399
        if shell.scale(z) <= 0.0:
            raise DesignError(f"{sid}: the profile's curve falls to a scale of 0 or less near {z:.2f} m")

    # The weave: w at each ring, the batten through them, and a dense check that it climbs.
    knots, cum = [0.0], 0
    for r in rows:
        cum += r
        knots.append(cum / (2.0 * n))
    w = _Batten(levels, knots)
    for f, (z0, z1) in enumerate(zip(levels, levels[1:])):
        for k in range(201):
            z = z0 + (z1 - z0) * k / 200
            if w.slope(z) <= 0.0:
                name = ("the base" if f == 0 else f"floor {f}") + " to " + ("the top" if f == len(floors) else f"floor {f + 1}")
                raise DesignError(f"{sid}: the weave stops climbing in the stretch from {name} (near {z:.2f} m): the rows {rows} change too sharply for the floor heights")

    members: list[Member] = []
    sill_id, rim_id = f"{sid}.ring.base", f"{sid}.ring.top"

    def add(member_id, kind, parent, path, nodes, end_cut=None, start_cut=None):
        family = fam[kind]
        width, depth = sections[family]
        members.append(Member(member_id, "primary", float(width), float(depth), path, parent, family, tuple(nodes), end_cut, start_cut))

    # --- strands --------------------------------------------------------------------------
    fine = 1200
    zs = [base + (top - base) * k / fine for k in range(fine + 1)]
    feet, heads = [], []
    for hand, sense in (("cw", -1.0), ("ccw", 1.0)):
        for i in range(n):
            t0 = (i + (0.5 if hand == "ccw" else 0.0)) / n

            def course(z):
                return t0 + sense * w(z)

            speeds = []
            for z in zs:
                _, st, sz, _ = shell.frame(course(z), z)
                rate = sense * w.slope(z)
                speeds.append(norm(tuple(sz[k] + st[k] * rate for k in range(3))))
            run = [0.0]
            for a, b, za, zb in zip(speeds, speeds[1:], zs, zs[1:]):
                run.append(run[-1] + 0.5 * (a + b) * (zb - za))
            count = max(4, math.ceil(run[-1] / STRAND_SPACING_M))
            points, axes = [], []
            for k in range(count + 1):
                d = run[-1] * k / count
                j = min(max(bisect_right(run, d) - 1, 0), fine - 1)
                z = zs[j] + (zs[j + 1] - zs[j]) * (d - run[j]) / (run[j + 1] - run[j])
                z = base if k == 0 else top if k == count else z
                p, _, _, inward = shell.frame(course(z), z)
                points.append(p)
                axes.append(inward)
            strand_id = f"{sid}.s.{hand}.{i:02d}"
            foot, head = strand_id + ".foot", strand_id + ".head"
            feet.append(foot)
            heads.append(head)
            # cut level at both ends: the foot stands on the sill, the head seats into the rim's underside
            add(strand_id, "strand", f"{sid}.s", spline(points, axes), (foot, head), end_cut=(0.0, 0.0, 1.0), start_cut=(0.0, 0.0, -1.0))

    # --- floor rings, sill and rim ---------------------------------------------------------
    def round_at(z: float, spacing: float):
        count = max(12, math.ceil(outline.perimeter * shell.scale(z) / spacing))
        return [k / count for k in range(count)]

    for K, z in enumerate(floors, start=1):
        frames = [shell.frame(t, z) for t in round_at(z, RING_SPACING_M)]
        ring_id = f"{sid}.ring.f{K}"
        add(ring_id, "ring", f"{sid}.ring", closed_spline([f[0] for f in frames], [f[3] for f in frames]), (ring_id,))

    # The sill and the rim lie level. Each is centred, in plan, on the shell where the strands pass
    # into it (the sill's top face, the rim's underside), so a level-cut end sits in the middle of it.
    up = (0.0, 0.0, 1.0)
    sill_depth, rim_depth = float(sections[fam["sill"]][1]), float(sections[fam["rim"]][1])
    into_sill, into_rim = base + seat, top - seat  # the feet are let into the sill's top, the heads into the rim's underside, by the seat
    for ring_id, kind, z_face, z_at, nodes in ((sill_id, "sill", into_sill, into_sill - sill_depth / 2.0, feet), (rim_id, "rim", into_rim, into_rim + rim_depth / 2.0, heads)):
        ts = round_at(z_face, RING_SPACING_M)
        pts = [shell.point(t, z_face)[:2] + (z_at,) for t in ts]
        add(ring_id, kind, f"{sid}.ring", closed_spline(pts, [up] * len(pts)), nodes)

    # --- joints ----------------------------------------------------------------------------
    timber = {"joints": jcfg, "crown": crown}
    joints, _, _ = find_joints(members, timber)
    by_id = {m.id: m for m in members}
    clearance = float(jcfg.get("lap_clearance_m", 0.001))
    hosts = {ring_id: by_id[ring_id].path.stations(0.05) for ring_id in (sill_id, rim_id)}

    def footprint(m: Member, s: float, ring_id: str, z_face: float):
        """Where a strand's level-cut end meets a face of the sill or rim: its end station, the
        nearest station of the ring, and the end's section there, along and across the ring."""
        st = m.path.station_at(s)
        near = min(hosts[ring_id], key=lambda q: norm(sub(q.point, st.point)))
        corners = []
        for sw in (-1, 1):
            for sd in (-1, 1):
                c = tuple(st.point[k] + sw * m.width / 2.0 * st.width_axis[k] + sd * m.depth / 2.0 * st.depth_axis[k] for k in range(3))
                slide = (z_face - c[2]) / st.tangent[2]
                corners.append(tuple(c[k] + slide * st.tangent[k] for k in range(3)))
        along = [dot(sub(c, near.point), near.tangent) for c in corners]
        across = [dot(sub(c, near.point), near.width_axis) for c in corners]
        return st, near, {"along_m": max(along) - min(along), "across_m": [min(across), max(across)]}

    footprints = {"foot_on_sill": {}, "head_in_rim": {}}
    for m in members:
        if not m.id.startswith(f"{sid}.s."):
            continue
        st, near, footprints["foot_on_sill"][m.id] = footprint(m, 0.0, sill_id, into_sill)
        footprints["head_in_rim"][m.id] = footprint(m, m.path.length, rim_id, into_rim)[2]
        angle = math.degrees(math.acos(min(1.0, abs(dot(st.tangent, near.tangent)))))
        joints.append(
            Joint(
                f"seat:{m.id}:{sill_id}", "seat", (m.id, sill_id), tuple(round(c, 3) for c in st.point), round(angle, 1),
                (Cut(m.id, "level", 0.0, 0.0, "start", 0.0, 0.0), Cut(sill_id, "housing", round(near.s, 3), round(footprints["foot_on_sill"][m.id]["along_m"] + 2.0 * clearance, 3), "top", seat, round(90.0 - angle, 1))),
            )
        )

    report = _report(spec, members, joints, shell, w, levels, rows, n, floors_bend, standoff, footprints)
    return members, joints, report


def _report(spec, members, joints, shell, w, levels, rows, n, floors_bend, standoff, footprints) -> dict:
    sid = spec["id"]
    outline = shell.outline
    base, top = levels[0], levels[-1]
    total = sum(rows)
    families = defaultdict(list)
    for m in members:
        families[m.family].append(m)
    kinds = defaultdict(int)
    for j in joints:
        kinds[j.kind] += 1

    # per stretch: lean of the strands, and the holes between rows of crossings
    rz = _crossing_rows(w, n, total, base, top)  # rz[k]: height of w = k/(4N); rows at odd k, rings at even k
    stretches, start_row = [], 0
    for f, (z0, z1) in enumerate(zip(levels, levels[1:])):
        lean_s, lean_v = [], []
        for kz in range(12):
            z = z0 + (z1 - z0) * (kz + 0.5) / 12
            for kt in range(24):
                t = kt / 24 - w(z)
                _, st, sz, _ = shell.frame(t, z)
                tangent = unit(tuple(sz[k] - st[k] * w.slope(z) for k in range(3)))
                lean_s.append(math.degrees(math.acos(min(1.0, dot(tangent, unit(sz))))))
                lean_v.append(math.degrees(math.acos(min(1.0, tangent[2]))))
        widths, heights = [], []
        for r in range(start_row, start_row + rows[f]):
            k = 2 * r + 1
            z = rz[k]
            widths.append(shell.scale(z) * outline.perimeter / n)
            heights.append(rz[min(k + 2, 2 * total)] - rz[max(k - 2, 0)])  # vertex to vertex; the first and last rows are cut off by the sill and the rim
        start_row += rows[f]
        stretches.append({
            "from_z_m": round(z0, 3), "to_z_m": round(z1, 3), "rows": rows[f],
            "row_z_m": [round(rz[2 * r + 1], 3) for r in range(start_row - rows[f], start_row)],
            "lean_in_shell_deg": [round(min(lean_s), 1), round(max(lean_s), 1)],
            "lean_from_vertical_deg": [round(min(lean_v), 1), round(max(lean_v), 1)],
            "hole_width_m": [round(min(widths), 3), round(max(widths), 3)],
            "hole_height_m": [round(min(heights), 3), round(max(heights), 3)],
        })

    per_member, tight_d, tight_w, twist, too_tight = {}, {}, {}, {}, []
    for m in members:
        b = bends(m)
        per_member[m.id] = {"family": m.family, "length_m": round(m.path.length, 3), "bends": b}
        for table, key in ((tight_d, "through_depth_m"), (tight_w, "through_width_m")):
            if b[key] is not None and (m.family not in table or b[key] < table[m.family][0]):
                table[m.family] = (b[key], m.id)
        if m.family not in twist or b["twist_deg_per_m"] > twist[m.family][0]:
            twist[m.family] = (b["twist_deg_per_m"], m.id)
        radii = [r for r in (b["through_depth_m"], b["through_width_m"]) if r is not None]
        if radii and min(radii) < floors_bend.get(m.family, 0.0):
            too_tight.append(m.id)

    strands = [m for m in members if m.id.startswith(f"{sid}.s.")]
    lengths = [m.path.length for m in strands]
    laps = [j for j in joints if j.kind == "cross_lap"]
    strand_laps = sum(1 for j in laps if all(x.startswith(f"{sid}.s.") for x in j.members))
    floor_rings = [m for m in members if m.id.startswith(f"{sid}.ring.f")]

    # The floors. A floor's edge stands standoff_m inside the shell where the shell comes nearest it
    # over the storey above (to the next floor, or the top), not only at its own level: where the shell
    # pinches in above a floor, the floor's edge steps back with it, so the shell never runs through
    # the glass line. To first order the shell at height z stands (s(z) - s(floor)) O.n further out
    # along the outline's normal than it does at the floor.
    floors = []
    for z0, z1 in zip(levels, levels[1:]):
        s0 = shell.scale(z0)
        heights = [z0 + (z1 - z0) * k / 32 for k in range(33)]
        narrowest = min(shell.scale(z) for z in heights)
        count = max(24, math.ceil(outline.perimeter * s0 / FLOOR_SPACING_M))
        pts, worst = [], (math.inf, z0)
        for k in range(count):
            t = k / count
            o, _ = outline.at(t)
            p = shell.point(t, z0)
            nx, ny = shell.plan_normal(t)
            reach = o[0] * nx + o[1] * ny
            inset = standoff + max(0.0, (s0 - narrowest) * reach)
            pts.append((p[0] - inset * nx, p[1] - inset * ny))
            for z in heights:
                gap = inset + (shell.scale(z) - s0) * reach
                if gap < worst[0]:
                    worst = (gap, z)
        area = 0.5 * abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1])))
        floors.append({
            "z_m": round(z0, 3), "outline_m": [[round(x, 4), round(y, 4)] for x, y in pts], "area_m2": round(area, 2),
            "shell_gap_m": standoff, "storey_to_z_m": round(z1, 3), "storey_min_gap_m": round(worst[0], 3), "storey_min_gap_at_z_m": round(worst[1], 3),
        })

    by_family = {}
    for family, group in sorted(families.items()):
        length = sum(m.path.length for m in group)
        by_family[family] = {
            "count": len(group),
            "length_m": round(length, 2),
            "volume_m3": round(sum(m.width * m.depth * m.path.length for m in group), 3),
            "tightest_through_depth_m": tight_d.get(family, (None, ""))[0],
            "tightest_through_width_m": tight_w.get(family, (None, ""))[0],
            "max_twist_deg_per_m": twist.get(family, (0.0, ""))[0],
            "bend_floor_m": floors_bend.get(family),
        }
    seated = {}
    for key, ring_id in (("foot_on_sill", f"{sid}.ring.base"), ("head_in_rim", f"{sid}.ring.top")):
        prints = footprints[key].values()
        if prints:
            across = [c for f in prints for c in f["across_m"]]
            seated[key] = {"along_m": round(max(f["along_m"] for f in prints), 3), "across_m": [round(min(across), 3), round(max(across), 3)], "half_width_m": round(next(m for m in members if m.id == ring_id).width / 2.0, 3)}

    return {
        "id": sid,
        "strands_per_hand": n,
        "rows": rows,
        "perimeter_at_scale_1_m": round(outline.perimeter, 3),
        "counts": {family: len(group) for family, group in sorted(families.items())},
        "joints_by_kind": dict(sorted(kinds.items())),
        "laps": {
            "expected_strand_strand": n * total, "found_strand_strand": strand_laps,
            "expected_strand_ring": 2 * n * len(floor_rings), "found_strand_ring": len(laps) - strand_laps,
            "expected": n * total + 2 * n * len(floor_rings), "found": len(laps),
        },
        "stretches": stretches,
        "strand_length_m": [round(min(lengths), 3), round(max(lengths), 3)],
        "families": by_family,
        "max_twist_deg_per_m": max(b["max_twist_deg_per_m"] for b in by_family.values()),
        "too_tight": too_tight,
        "reviews": [{"id": j.id, "kind": j.kind, "review": j.review} for j in joints if j.review],
        "seated_ends": seated,
        "floors": floors,
        "members": per_member,
    }


if __name__ == "__main__":
    import json
    import sys

    with open(sys.argv[1], encoding="utf-8") as fh:
        _, _, rep = build_basket(json.load(fh))
    rep.pop("members")
    for f in rep["floors"]:
        f.pop("outline_m")
    print(json.dumps(rep, indent=1))
