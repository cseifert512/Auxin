"""The banyan: a building of flats and shops carried by one timber tree that is both trunks and hanging roots.

Read from the pavement up, a handful of trunks stand between the shop bays. Each trunk is a
bundle of long bent strips; going up, the bundle parts unevenly into branches, and branches of
neighbouring trunks lean across each other and cross over the middle floors, then turn back to
their own share of the top (crown shyness). Over the roof the strips curl over a rim and spread
into a woven crown that gathers again, limb by limb, into a ring over the open court.

Read from the crown down, the same strips hang from the crown and draw together as they fall,
as Frei Otto's wet wool threads do, into the trunks. A few strips stay single all the way down
(fine hanging roots), and one or two drop from the crown's ring through the court in the middle
of the flats. The canopy lifts on some sides and droops deep on others, over terraces it shades.

Every strip is one continuous piece (spliced by scarfs where it is longer than a piece can be)
from its foot on the pavement to its head housed in the side of the crown's ring.

The one surface. All the strips lie in one surface, so wherever two cross they cross flush and
are notched into one layer. The surface is described from the building's centre: at bearing
theta (radians anticlockwise from +x) its section is a line up from the pavement:
    curtain   from the pavement up to za(theta), the curtain line Rc(theta) (the shopfront offset
              out by curtain_m) with a slight waist or belly
    skirt     from za up to the rim height zr(theta), leaning out by the overhang O(theta) along a
              fair S (no bend at either end)
    curl      over the rim, a circle of radius rc(theta) turning from upright to heading inward
              and up at the rim slope beta(theta)
    crown     from the curl's end in to the ring, rising to ring_z_m, level at the ring
The overhang is given by side and the rim droops where the overhang is deep, so the canopy lifts
and droops round the building rather than curling at one radius all round.

How the strips are laid out (the layout works on rows, in height up the curtain and in fraction of
the way out across the crown):
    trunks    each trunk is a tree of bundles. A bundle splits unevenly; its two parts kick apart
              (they lean away from each other over a couple of metres), hold the kick a while, then
              turn toward the middle of their own share of the rim, as a branch does.
    the weave between neighbouring trunks the right-hand branch of one and the left-hand branch of
              the next may swap places (spec "weave"): they kick hard toward each other, hold the
              kick, cross as two bundles notched flush into each other, and go on to each other's
              side. A second, finer round of swaps between branches of different trunks happens
              higher up. Only these planned pairs ever cross in the curtain: every other pair keeps
              its order round the building, so the rest hangs without crossings.
    gathering low down the bundles keep their order; strips in a bundle lie side by side at the
              pitch (spaced by packers, never touching) and come together in long eye-shaped gaps.
    two layers a trunk of two_layer_from strips or more is two layers deep: the strips of its left
              branch lie in front, those of its right branch behind them, laminated face to face
              through the trunk. The two layers part sideways at the first split (the back layer
              slides out from behind the front) and the back layer comes forward into the surface
              once it is clear. So the big trunks are 0.4 m deep, not flat ribbons.
    legs      at the foot a trunk parts into two or three legs that splay out and in (mangrove
              prop roots); each leg is a slice through both layers.
    the crown strips leave the rim singly, one at each place round it, in the same order, and
              gather inward into limbs that split as a tree laid flat; each limb arrives square to
              the ring and every strip head is housed into the ring's outer side. Hoops cross the
              crown under the strips, notched flush.
    floors    each slab is drawn (preview_faces) inside the timber by slab_gap_m, and steps out as
              terraces between the trunks wherever no strip passes within head height above it.
              Under each slab an edge beam (a member) follows its edge, and the slab bears on the
              trunks through brackets (members): one from the inner face of every bundle the edge
              beam passes, bolted into the bundle and seated under the beam.

Members (all "primary")
    <id>.s.<hand>.<name>  strips. name t<K>n<NN> for strip NN of trunk K, f<J> for a fine root,
                          c<J> for a court root. <hand> (cw or ccw) is the strip's lap layer: trunks
                          alternate, so where branches of two trunks cross, one trunk's strips go in
                          first and are notched on the outer face. Family families.strip.
    <id>.ring.centre      the crown's ring, family "ring"
    <id>.ring.hoopN       crown hoops (N = 1 nearest the ring), family "hoop"
    <id>.edge.fK          the edge beam under the slab at floor K (K = 1 lowest; the roof last), family "edge"
    <id>.bracket.fK.NN    a bracket carrying edge beam K from a bundle, family "bracket"

A strip runs from its foot (start, cut level, on the ground or the court floor) to its head (end,
housed into the ring). Its foot and head share a node name with nothing and with the ring.

Joints (bower/joints.py, then here)
    cross_lap   strip over strip where planned branches cross, strip over hoop in the crown
    housing     each strip head let into the side of the ring (a court root into its underside)
    base        each strip foot on its footing
    scarf       splices; find_joints sets them out, and here each is moved, where that is possible
                with no piece over max_piece_length_m, to a floor (just under a slab edge) or the rim
    bracket     a bracket bolted to the inner face of a bundle
    seat        an edge beam seated on a bracket

Parameters (spec, also design/banyan_C.json)
    id                      no dots
    footprint               {"axes_m": [a, b], "squareness": p}: the flats' glass line, a superellipse
    curtain_m               how far out from the shopfront the trunks stand
    shops_z_m               the top of the shops (no strip crosses a door below this)
    floors_z_m, roof_z_m    slab levels (the first floor is the shops' roof) and the roof garden
    trunks                  [{"bearing_deg", "strips"}, ...] in bearing order: where each trunk
                            stands (between shop bays) and how many strips it holds
    two_layer_from          trunks with this many strips or more are two layers deep
    weave                   0 to 1: the share of the gaps between trunks whose branches swap, and
                            (at about half that) of the finer swaps higher up
    fine_roots              strips that hang single from the rim to the pavement, each in a gap
                            between trunks whose branches do not swap
    court                   {"axes_m", "roots"}: the open court in the middle of the floors and the
                            strips that drop into it from the crown's ring
    crown                   ring_z_m, ring_radius_m, rim_z_m (mean), curl_radius_m, rim_slope_deg,
                            overhang_m {"east", "north", "west", "south"} (east is +x), droop (metres
                            the rim falls per metre of extra overhang), lift_m (how much the rim
                            wanders up and down), limbs, hoops (fractions of the way out)
    terraces_m              [least, most] reach of a terrace beyond the glass line
    seed                    the hand: where splits fall, which gaps swap, how the rim wanders
    sections_m, pitch_m, slab_gap_m, slab_m, headroom_m, door_m, joints, limits   optional overrides

Pure Python with numpy (no bpy). Sections, gaps and floors are provisional concept values:
nothing here is a structural check.
"""
from __future__ import annotations

import math
from collections import defaultdict

import numpy as np

from .bending import bends
from .centreline import dot, norm, sub
from .envelope import closed_spline, spline
from .joints import Cut, Joint, find_joints
from .member import Member
from .topology import DesignError

# Provisional concept values, not engineered sizes or a supplier's limits.
SECTIONS_M = {"strip": [0.075, 0.2], "ring": [0.3, 0.4], "hoop": [0.075, 0.2], "edge": [0.2, 0.3], "bracket": [0.12, 0.24]}  # width, depth
FAMILIES = {"strip": "rib", "ring": "ring", "hoop": "hoop", "edge": "edge", "bracket": "bracket"}
JOINTS = {"lap_order": ["ring", "hoop", "cw", "ccw"], "lap_clearance_m": 0.003, "housing_depth_m": 0.05, "max_piece_length_m": 12.0, "cut_meshes": "none"}
LIMITS = {"through_depth_m": 1.5, "through_width_m": 2.0, "twist_deg_per_m": 30.0, "crossing_deg": 20.0}
PITCH_M = 0.135  # strip to strip, side by side in a bundle: wider than find_joints' reach, so bundled strips are not taken for crossings
SLAB_GAP_M = 0.3  # a slab's edge keeps this clear of the timber (and of the strips' sections)
SLAB_M = 0.3
HEADROOM_M = 2.4  # a terrace steps out only where no strip passes within this height above it
DOOR_M = 2.4

DZ = 0.25  # rows up the curtain
CROWN_ROWS = 64  # rows across the crown, ring to rim
GRID_BEARINGS = 720
SAMPLE_M = 0.35  # how far apart the points a strip is drawn through are
LEG_TOP_M = 4.0  # legs part below this
KICK_M = 2.5
RELAX_M = 2.8
BLEND_M = 6.0
RIM_GAP_M = 0.6  # least distance between two strips where they leave the rim  # a single strip settles onto its place at the rim over this


def _smooth5(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * t * (10.0 - 15.0 * t + 6.0 * t * t)


def _smooth3(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


class _Wave:
    """A smooth periodic function of bearing: a few cosine waves with seeded phases."""

    def __init__(self, rng, modes, amp):
        self.modes = np.asarray(modes, float)
        self.phase = rng.uniform(0.0, 2.0 * math.pi, len(modes))
        self.amp = rng.uniform(0.5, 1.0, len(modes)) * amp / np.arange(1, len(modes) + 1) ** 0.4

    def __call__(self, th):
        th = np.asarray(th, float)
        return np.sum(self.amp[:, None] * np.cos(self.modes[:, None] * th.ravel()[None, :] + self.phase[:, None]), axis=0).reshape(th.shape)


class _Fourier:
    """A periodic function of bearing fitted by least squares to samples, evaluated anywhere."""

    def __init__(self, th, values, modes=48):
        self.k = np.arange(1, modes + 1, dtype=float)
        a = np.concatenate([np.ones((len(th), 1)), np.cos(np.outer(th, self.k)), np.sin(np.outer(th, self.k))], axis=1)
        self.c = np.linalg.lstsq(a, values, rcond=None)[0]

    def __call__(self, th):
        th = np.asarray(th, float)
        flat = th.ravel()
        m = len(self.k)
        out = self.c[0] + np.cos(np.outer(flat, self.k)) @ self.c[1 : m + 1] + np.sin(np.outer(flat, self.k)) @ self.c[m + 1 :]
        return out.reshape(th.shape)


def _superellipse(a: float, b: float, p: float, phi):
    c, s = np.abs(np.cos(phi)) / a, np.abs(np.sin(phi)) / b
    return (c**p + s**p) ** (-1.0 / p)


class Surface:
    """The one surface every strip lies in. See the module docstring.

    Two patches: "hang" (the curtain, skirt and curl, by bearing and height z) and "crown" (by
    bearing and lam, the fraction of the way out from the ring to the curl's end). They meet at
    the curl's end, where both run inward at the rim slope.
    """

    def __init__(self, spec: dict, rng):
        fp, crown = spec["footprint"], spec["crown"]
        a, b = (float(v) for v in fp["axes_m"])
        p = float(fp["squareness"])
        self.axes, self.p = (a, b), p
        phi = np.linspace(0.0, 2.0 * math.pi, 4096, endpoint=False)
        r = _superellipse(a, b, p, phi)
        pts = np.stack([r * np.cos(phi), r * np.sin(phi)], 1)
        tan = np.roll(pts, -1, 0) - np.roll(pts, 1, 0)
        tan /= np.linalg.norm(tan, axis=1, keepdims=True)
        out = np.stack([tan[:, 1], -tan[:, 0]], 1)
        self.footprint = _Fourier(phi, r)
        off = pts + float(spec["curtain_m"]) * out
        th = np.mod(np.arctan2(off[:, 1], off[:, 0]), 2.0 * math.pi)
        order = np.argsort(th)
        grid = np.linspace(0.0, 2.0 * math.pi, 2048, endpoint=False)
        rc = np.interp(grid, th[order], np.linalg.norm(off, axis=1)[order], period=2.0 * math.pi)
        self.curtain = _Fourier(grid, rc)
        over = crown["overhang_m"]
        e, n, w, s = (float(over[k]) for k in ("east", "north", "west", "south"))
        self.o = ((e + n + w + s) / 4.0, (e - w) / 2.0, (n - s) / 2.0, (e + w - n - s) / 4.0)
        self.o_wave = _Wave(rng, [3, 4, 5], 0.45)
        self.lift = _Wave(rng, [1, 2, 3], float(crown.get("lift_m", 0.8)))
        self.curl_wave = _Wave(rng, [2, 3], 0.15)
        self.slope_wave = _Wave(rng, [2, 3, 4], math.radians(4.0))
        self.belly = _Wave(rng, [1, 2, 3], 0.35)
        self.rim_z, self.droop = float(crown["rim_z_m"]), float(crown.get("droop", 0.6))
        self.curl_r, self.rim_slope = float(crown["curl_radius_m"]), math.radians(float(crown["rim_slope_deg"]))
        self.ring_z, self.ring_r = float(crown["ring_z_m"]), float(crown["ring_radius_m"])

    # --- bearing-wise shape ---------------------------------------------------------------
    def params(self, th):
        th = np.asarray(th, float)
        o0, o1, s1, o2 = self.o
        overhang = np.maximum(o0 + o1 * np.cos(th) + s1 * np.sin(th) + o2 * np.cos(2.0 * th) + self.o_wave(th), 1.2)
        zr = self.rim_z - self.droop * (overhang - o0) + self.lift(th)
        height = np.maximum(5.0, np.sqrt(13.0 * overhang)) + 0.5
        rc = self.curl_r + self.curl_wave(th)
        beta = np.clip(self.rim_slope + self.slope_wave(th), math.radians(10.0), math.radians(35.0))
        curtain = self.curtain(th)
        rho_ce = curtain + overhang - rc * (1.0 - np.sin(beta))
        ring = self.ring_r * (1.0 + 0.08 * np.cos(2.0 * th))
        return {
            "curtain": curtain, "overhang": overhang, "zr": zr, "height": height, "za": zr - height, "rc": rc, "beta": beta,
            "zce": zr + rc * np.cos(beta), "rho_ce": rho_ce, "ring": ring, "span": rho_ce - ring, "belly": self.belly(th),
        }

    def hang_rho(self, th, z, p=None):
        p = self.params(th) if p is None else p
        z = np.asarray(z, float)
        s = _smooth5((z - p["za"]) / p["height"])
        low = p["belly"] * np.sin(math.pi * np.clip(z / p["za"], 0.0, 1.0)) ** 2
        rho = p["curtain"] + low + p["overhang"] * s
        psi = np.arcsin(np.clip((z - p["zr"]) / p["rc"], 0.0, 1.0))
        curl = p["curtain"] + p["overhang"] - p["rc"] + p["rc"] * np.cos(psi)
        return np.where(z > p["zr"], curl, rho)

    def crown_rz(self, th, lam, p=None):
        p = self.params(th) if p is None else p
        lam = np.asarray(lam, float)
        rho = p["ring"] + lam * p["span"]
        l2, l3 = lam * lam, lam * lam * lam
        z = (2 * l3 - 3 * l2 + 1) * self.ring_z + (3 * l2 - 2 * l3) * p["zce"] + (l3 - l2) * (-np.tan(p["beta"]) * p["span"])
        return rho, z

    def point(self, patch: str, th, m):
        th, m = np.broadcast_arrays(np.asarray(th, float), np.asarray(m, float))
        p = self.params(th)
        if patch == "hang":
            z = np.minimum(m, p["zce"])
            rho = self.hang_rho(th, z, p)
        else:
            rho, z = self.crown_rz(th, np.clip(m, 0.0, 1.0), p)
        return np.stack([rho * np.cos(th), rho * np.sin(th), z], -1)

    def frame(self, patch: str, th, m):
        """Point, d/dm, d/dtheta and the unit normal into the building (inward on the curtain, down under the crown)."""
        th, m = np.broadcast_arrays(np.asarray(th, float), np.asarray(m, float))
        h = 1e-4
        if patch == "hang":
            top = self.params(th)["zce"]
            lo, hi = np.maximum(m - 1e-3, 0.0), np.minimum(m + 1e-3, top)
        else:
            lo, hi = np.maximum(m - 1e-4, 0.0), np.minimum(m + 1e-4, 1.0)
        pm = (self.point(patch, th, hi) - self.point(patch, th, lo)) / np.maximum(hi - lo, 1e-12)[..., None]
        pt = (self.point(patch, th + h, m) - self.point(patch, th - h, m)) / (2 * h)
        n = np.cross(pm, pt) if patch == "hang" else np.cross(pt, pm)
        n /= np.linalg.norm(n, axis=-1, keepdims=True)
        return self.point(patch, th, m), pm, pt, n


class _Grid:
    """The surface's scale on a grid of rows and bearings: metres per radian round, metres per unit up a row."""

    def __init__(self, surface: Surface, patch: str, rows):
        self.th = np.linspace(0.0, 2.0 * math.pi, GRID_BEARINGS, endpoint=False)
        tt, mm = np.meshgrid(self.th, rows)
        _, pm, pt, _ = surface.frame(patch, tt, mm)
        self.g, self.sp = np.linalg.norm(pt, axis=-1), np.linalg.norm(pm, axis=-1)
        self.f = np.sum(pt * pm, axis=-1)  # round and up are not square to each other where the plan is not a circle
        self.cr = np.linalg.norm(np.cross(pt, pm), axis=-1)

    def skew(self, r: int, th):
        """The dot and the size of the cross product of the round and up directions there."""
        x = np.mod(th, 2.0 * math.pi)
        return np.interp(x, self.th, self.f[r], period=2.0 * math.pi), np.interp(x, self.th, self.cr[r], period=2.0 * math.pi)

    def at(self, r: int, th):
        x = np.mod(th, 2.0 * math.pi)
        return np.interp(x, self.th, self.g[r], period=2.0 * math.pi), np.interp(x, self.th, self.sp[r], period=2.0 * math.pi)


class _Node:
    """A bundle of strips between two splits: its strips left to right (front layer, then any back layer)."""

    def __init__(self, strands, level):
        self.strands, self.level = list(strands), level
        self.front, self.back = list(strands), []
        self.children, self.parent = [], None
        self.dur, self.kick, self.hold, self.relax = 0.0, 0.0, 0.0, RELAX_M
        self.m0 = self.m1 = 0.0
        self.trunk = None
        self.min_dur = 0.0
        self.hold_until = 0.0  # a bundle of a swap, and its parts, keep their lean until this height
        self.swap_sign = 0.0  # the way a swap's parts travel: a part splitting off before then never kicks against it
        self.theta = {}
        self.lean = {}
        self.swapped = None  # the node it swaps places with

    @property
    def leaf(self):
        return not self.children

    def leaves(self):
        if self.leaf:
            return [self]
        return [leaf for c in self.children for leaf in c.leaves()]

    def height(self):
        return 0 if self.leaf else 1 + max(c.height() for c in self.children)

    def walk(self):
        yield self
        for c in self.children:
            yield from c.walk()


def _split(strands, level, rng, two_layer: bool, kick_deg, first_m, step_m) -> _Node:
    node = _Node(strands, level)
    n = len(strands)
    if n == 1:
        return node
    if two_layer:
        k = (n + 1) // 2
        node.front, node.back = strands[:k], strands[k:]
    else:
        k = max(1, min(n - 1, int(round(n * rng.uniform(0.32, 0.68)))))
    node.dur = rng.uniform(*first_m) if level == 0 else max(step_m[1], step_m[0] * 0.86**level) * rng.uniform(0.8, 1.25)
    left = _split(strands[:k], level + 1, rng, False, kick_deg, first_m, step_m)
    right = _split(strands[k:], level + 1, rng, False, kick_deg, first_m, step_m)
    hold = rng.uniform(0.8, 2.2)  # both parts hold their kicks equally long, so they can only draw apart
    for child, sign in ((left, -1.0), (right, 1.0)):
        child.parent = node
        calm = 1.0 if level == 0 else 0.7 if level == 1 else 0.45  # deep splits part gently: the kick is for the big forks
        child.kick = sign * math.tan(math.radians(rng.uniform(*kick_deg) * calm + (4.0 if level == 0 else 0.0)))
        child.hold = hold * calm
    node.children = [left, right]
    return node


def _place(node: _Node, m0: float, dm: float, tops: dict, margin: float, step: float, room=None) -> None:
    """Set the height (or fraction) at which each bundle starts and splits, top-down."""
    node.m0 = m0
    if node.leaf:
        node.m1 = tops[node.strands[0]]
        return
    top = min((room or tops)[s] for s in node.strands)  # room: where the strips must be settled by, if not their tops
    share = (top - margin - m0) / node.height()  # the chain of splits below must all fit under the top
    if node.level == 0 and node.trunk is not None:  # a trunk forks at its own height; the splits above make room
        share = max(share, top - margin - m0 - (node.height() - 1) * 2.0 * step)
    m1 = m0 + max(step, min(node.dur, share), min(node.min_dur, top - margin - m0 - (node.height() - 1) * step))
    node.m1 = round(m1 / dm) * dm
    for c in node.children:
        _place(c, node.m1, dm, tops, margin, step, room)


def _integrate(node: _Node, th0: float, lean0: float, grid: _Grid, dm: float, target: float, m_top: float, kick_m: float, pair_top=None, settle: float = 0.0):
    """Follow a bundle's centre from its start to its split (or a strip to its top), row by row.

    The lean is the tangent of the angle between the bundle and the surface's meridian. It takes
    up the kick over kick_m and holds it; from there the bundle runs on a fair curve (a cubic in
    height) to the middle of its share at the top, arriving there with no lean. A bundle that
    splits before the top follows that curve as far as its split, and its parts set off from there.
    """
    r0 = int(round(node.m0 / dm))
    r1 = int(math.floor(node.m1 / dm + 1e-9)) if node.leaf else int(round(node.m1 / dm))
    th, ln, run = th0, lean0, 0.0
    node.theta[r0], node.lean[r0] = th, ln
    kick = node.kick
    if node.swap_sign and node.hold_until > node.m0 and kick * node.swap_sign < 0.0:
        kick = 0.0
    if kick * lean0 > 0.0:  # a part already leaning the way it would kick leans no further
        kick *= max(0.0, 1.0 - abs(lean0) / 0.45)
    plan = None
    remaining = ((m_top if pair_top is None else pair_top) - node.m0) * float(grid.at(r0, th)[1])  # a kick and its hold take no more than half the way to the top
    kick_m = min(kick_m, 0.3 * remaining)
    hold = min(node.hold, max(0.0, 0.5 * remaining - kick_m))
    if node.hold_until > node.m0:
        hold = max(hold, (node.hold_until - node.m0) * float(grid.at(r0, th)[1]) - kick_m)
    elif node.hold_until > 0.0 and node.swap_sign:  # a part of a swap splitting off once it is past: straight on to its place
        kick_m, hold = 0.0, 0.0
    for r in range(r0, r1):
        g, sp = (float(v) for v in grid.at(r, th))
        ds = sp * dm
        if plan is None and run + ds <= kick_m + hold:
            run += ds
            ln = lean0 + kick * float(_smooth3(min(1.0, run / kick_m)))
            th += ln * ds / g
        else:
            if plan is None:
                span = max(m_top - settle - r * dm, dm)
                plan = (r * dm, th, ln * sp / g * span, span)  # start, position, slope (per unit of the span), span
            m_s, th_s, slope, span = plan
            t = min(1.0, ((r + 1) * dm - m_s) / span)
            t2, t3 = t * t, t * t * t
            th = (2 * t3 - 3 * t2 + 1) * th_s + (t3 - 2 * t2 + t) * slope + (3 * t2 - 2 * t3) * target
            d = ((6 * t2 - 6 * t) * th_s + (3 * t2 - 4 * t + 1) * slope + (6 * t - 6 * t2) * target) / span
            g2, sp2 = (float(v) for v in grid.at(r + 1, th))
            ln = d * g2 / sp2
        node.theta[r + 1], node.lean[r + 1] = th, ln
    return th, ln


def _spread(theta, layer, planned, grid: _Grid, dm: float, least: float, sigma_rows: float, rim, rounds: int = 80, free_top: bool = False, free_start: bool = False) -> float:
    """Push apart neighbouring strips that come nearer than `least` (centre to centre, square to them).

    Row by row, strips are taken in their order round the building; a pair that is not planned to
    cross and sits nearer than `least` is pushed apart, half each way. The pushes are faired along
    each strip (a Gaussian over sigma_rows) before they are added, so a push never makes a kink;
    the rounds repeat until no pair is too near. A pair not planned to cross keeps the order it has
    at the rim (`rim`, each strip's bearing there) all the way down, so a pair found the wrong way
    round is pushed back past each other. Strips in the back layer of a trunk are left out until
    they come forward. Returns the largest shortfall left, in metres.
    """
    N, R = theta.shape
    two_pi = 2.0 * math.pi
    worst = 0.0
    crossing = np.zeros((N, N), dtype=bool)
    for a_, b_ in planned:
        crossing[a_, b_] = crossing[b_, a_] = True
    for _ in range(rounds):
        slope = np.zeros_like(theta)
        valid_all = ~np.isnan(theta)
        d = np.diff(theta, axis=1)
        slope[:, 1:] = np.where(np.isnan(d), 0.0, d)
        delta = np.zeros_like(theta)
        worst = 0.0
        for r in range(R):
            idx = np.where(valid_all[:, r])[0]
            if len(idx) < 2:
                continue
            th = np.mod(theta[idx, r], two_pi)
            o = np.argsort(th)
            ids, ths = idx[o], th[o]
            gap = np.mod(np.roll(ths, -1) - ths, two_pi)
            mid = ths + 0.5 * gap
            g, sp = grid.at(r, mid)
            f, cr = grid.skew(r, mid)
            dth = 0.5 * (slope[ids, r] + slope[np.roll(ids, -1), r]) / dm  # radians round per unit up, along the pair
            along = np.sqrt(np.maximum(sp * sp + 2.0 * f * dth + g * g * dth * dth, 1e-12))
            with np.errstate(divide="ignore", invalid="ignore"):
                stretch = np.nan_to_num(along / cr, nan=1.0 / g.mean(), posinf=1.0 / g.mean())
            # (a gap of d radians along a row lies d * cr / along apart, square to the strips)
            stretch = np.minimum(stretch, 3.0 / g)
            need = least * stretch
            short = need - gap
            # a pair is pushed only when nearer than a bundle's pitch allows, and then out past it
            for k in np.where(gap < (least - 0.004) * stretch)[0]:
                a, b = int(ids[k]), int(ids[(k + 1) % len(ids)])
                if (min(a, b), max(a, b)) in planned or max(layer[a, r], layer[b, r]) > 0.999:
                    continue
                worst = max(worst, float(short[k] * g[k]))
                push = short[k] + 0.015 * stretch[k]
                delta[a, r] -= 0.6 * push
                delta[b, r] += 0.6 * push
            # where a strip planned to cross lies between two that are not, those two are neighbours too
            nxt = np.roll(ids, -1)
            for k in np.where(crossing[ids, nxt])[0]:
                a = int(ids[k])
                for j in range(k + 2, k + 14):
                    c = int(ids[j % len(ids)])
                    if c == a:
                        break
                    if crossing[a, c]:
                        continue
                    gap_ac = (ths[j % len(ids)] - ths[k]) % two_pi
                    if gap_ac * g[k] < 1.0 and gap_ac < (least - 0.004) * stretch[k] and max(layer[a, r], layer[c, r]) <= 0.999:
                        push = least * stretch[k] - gap_ac + 0.015 * stretch[k]
                        worst = max(worst, float((least * stretch[k] - gap_ac) * g[k]))
                        delta[a, r] -= 0.6 * push
                        delta[c, r] += 0.6 * push
                    break
            for k in range(len(ids)):  # pairs the wrong way round
                a, b = int(ids[k]), int(ids[(k + 1) % len(ids)])
                if gap[k] * g[k] > 1.0 or math.remainder(rim[b] - rim[a], two_pi) >= 0.0 or (min(a, b), max(a, b)) in planned:
                    continue  # (neighbours a metre or more apart are the two ends of a row only partly filled)
                if max(layer[a, r], layer[b, r]) > 0.999:
                    continue
                push = gap[k] + need[k]
                worst = max(worst, float(push * g[k]))
                delta[a, r] += 0.6 * push
                delta[b, r] -= 0.6 * push
        if worst < 0.002:
            break
        for s in range(N):
            valid = np.where(valid_all[s])[0]
            if len(valid) < 8 or not np.any(delta[s, valid]):
                continue
            sm = np.clip(_gauss(delta[s, valid], sigma_rows) * 1.2, -0.02, 0.02)
            n = len(valid)
            ends = int(min(2 * sigma_rows, n // 4))
            w = np.ones(n)
            if ends > 0:
                ramp = 0.5 - 0.5 * np.cos(np.linspace(0.0, math.pi, ends))
                if not free_start:
                    w[:ends] = ramp
                if not free_top:
                    w[-ends:] = ramp[::-1]
            theta[s, valid] += sm * w
    return worst


def _limit_bend(rad, th, kmax: float):
    """Bring a closed curve, given as a radius on each ray, to no bend tighter than 1/kmax, only ever moving it inward.

    Along the curve (s, arc length) a near-round curve bends by about 1/r - b'' (b the radius on
    each ray). So the bend stays within kmax each way while b'' stays between lo = 1/r - kmax and
    hi = 1/r + kmax. Two steps get there, each only lowering b:
      1. dents too sharp: b becomes the lowest of the parabolas b_i + hi (s - s_i)^2 / 2, which
         widens each dent until its bottom is round enough;
      2. bulges too sharp: b becomes the highest of the parabolas of bend lo that fit under it,
         which rounds each bulge (and the creases step 1 left) with a parabola touching it smoothly.
    """
    r_lo, r_hi = float(np.min(rad)), float(np.max(rad))
    hi = 1.0 / r_hi + kmax
    lo = 1.0 / r_lo - kmax
    n = len(rad)
    s = th * float(np.mean(rad))
    period = 2.0 * math.pi * float(np.mean(rad))
    d = np.abs(s[:, None] - s[None, :])
    d = np.minimum(d, period - d)
    q = 0.5 * d * d
    b = np.min(rad[None, :] + hi * q, axis=1)
    e = np.min(b[None, :] - lo * q, axis=1)
    b = np.max(e[None, :] + lo * q, axis=1)
    del n
    return np.minimum(b, rad)


def _gauss_round(values, sigma: float):
    """A Gaussian smoothing of values that go once round (the last is next to the first)."""
    k = np.arange(-int(3 * sigma) - 1, int(3 * sigma) + 2)
    w = np.exp(-0.5 * (k / max(sigma, 1e-6)) ** 2)
    w /= w.sum()
    pad = len(k) // 2
    ext = np.concatenate([values[-pad:], values, values[:pad]])
    return np.convolve(ext, w, mode="valid")


def _unwrap(th: float, near: float) -> float:
    return th + 2.0 * math.pi * round((near - th) / (2.0 * math.pi))


def _gauss(values, sigma: float):
    k = np.arange(-int(3 * sigma), int(3 * sigma) + 1)
    w = np.exp(-0.5 * (k / sigma) ** 2)
    w /= w.sum()
    pad = len(k) // 2
    ext = np.concatenate([2 * values[0] - values[pad:0:-1], values, 2 * values[-1] - values[-2 : -pad - 2 : -1]]) if len(values) > pad + 1 else values
    if len(values) <= pad + 1:
        return values.copy()
    return np.convolve(ext, w, mode="valid")


def _merged(defaults: dict, given) -> dict:
    out = {k: (list(v) if isinstance(v, list) else v) for k, v in defaults.items()}
    out.update(given or {})
    return out


def _check(spec: dict) -> None:
    sid = spec.get("id", "")
    if not isinstance(sid, str) or not sid or "." in sid:
        raise DesignError(f"banyan id {sid!r} must be a name with no dots")
    floors = [float(z) for z in spec["floors_z_m"]]
    if not floors or any(b <= a for a, b in zip(floors, floors[1:])):
        raise DesignError(f"{sid}: floors_z_m must rise")
    roof = float(spec["roof_z_m"])
    if roof <= floors[-1] + 2.5:
        raise DesignError(f"{sid}: the roof ({roof} m) must stand a storey above the top floor ({floors[-1]} m)")
    if abs(floors[0] - float(spec["shops_z_m"])) > 1e-6:
        raise DesignError(f"{sid}: the first floor is the shops' roof, so floors_z_m must start at shops_z_m")
    trunks = spec["trunks"]
    if len(trunks) < 3:
        raise DesignError(f"{sid}: a banyan needs at least three trunks, not {len(trunks)}")
    bearings = [float(t["bearing_deg"]) % 360.0 for t in trunks]
    if any(b <= a for a, b in zip(bearings, bearings[1:])):
        raise DesignError(f"{sid}: trunks must be listed in rising bearing, each between 0 and 360 degrees")
    gaps = [b - a for a, b in zip(bearings, bearings[1:])] + [bearings[0] + 360.0 - bearings[-1]]
    if min(gaps) < 18.0:
        raise DesignError(f"{sid}: two trunks stand {min(gaps):.0f} degrees apart; leave at least 18 so a shop bay fits between them")
    for t in trunks:
        if not isinstance(t["strips"], int) or not 3 <= t["strips"] <= 24:
            raise DesignError(f"{sid}: every trunk needs 3 to 24 strips (a whole number), not {t['strips']}")
    if not 0.0 <= float(spec["weave"]) <= 1.0:
        raise DesignError(f"{sid}: weave must be between 0 and 1, not {spec['weave']}")
    fine = spec.get("fine_roots", 0)
    if not isinstance(fine, int) or not 0 <= fine <= len(trunks) // 2:
        raise DesignError(f"{sid}: fine_roots must be a whole number from 0 to {len(trunks) // 2}, not {fine}")
    crown = spec["crown"]
    if float(crown["ring_z_m"]) < roof + 4.0:
        raise DesignError(f"{sid}: the crown's ring ({crown['ring_z_m']} m) must stand at least 4 m above the roof garden ({roof} m)")
    if float(crown["rim_z_m"]) < floors[-1] + 3.0:
        raise DesignError(f"{sid}: the rim ({crown['rim_z_m']} m) must stand at least 3 m above the top floor")
    if float(crown["curl_radius_m"]) < LIMITS["through_depth_m"] + 0.3:
        raise DesignError(f"{sid}: a curl radius of {crown['curl_radius_m']} m bends the strips too tightly over the rim")
    if min(float(v) for v in crown["overhang_m"].values()) < 1.2 or max(float(v) for v in crown["overhang_m"].values()) > 8.0:
        raise DesignError(f"{sid}: every overhang must be between 1.2 and 8 m")
    court = spec["court"]
    a, b = (float(v) for v in spec["footprint"]["axes_m"])
    ca, cb = (float(v) for v in court["axes_m"])
    if not (0.0 < ca < float(crown["ring_radius_m"]) * 1.4 and 0.0 < cb and ca < a - 5.0 and cb < b - 5.0):
        raise DesignError(f"{sid}: the court must lie under the crown's ring and leave flats at least 5 m deep round it")
    if float(crown["ring_radius_m"]) < 2.5:
        raise DesignError(f"{sid}: the crown's ring must be at least 2.5 m in radius")


def build_banyan(spec: dict):
    """The banyan's members, joints and report. See the module docstring."""
    _check(spec)
    sid = spec["id"]
    sections = _merged(SECTIONS_M, spec.get("sections_m"))
    fam = _merged(FAMILIES, spec.get("families"))
    jcfg = _merged(JOINTS, spec.get("joints"))
    limits = _merged(LIMITS, spec.get("limits"))
    pitch = float(spec.get("pitch_m", PITCH_M))
    width, depth = (float(v) for v in sections["strip"])
    rng = np.random.default_rng(int(spec.get("seed", 1)))
    surface = Surface(spec, rng)
    crown = spec["crown"]

    # --- trunks, fine roots and their trees ---------------------------------------------------
    trunks = spec["trunks"]
    K = len(trunks)
    bearings = [math.radians(float(t["bearing_deg"])) for t in trunks]
    for k in range(1, K):
        while bearings[k] <= bearings[k - 1]:
            bearings[k] += 2.0 * math.pi
    two_from = int(spec.get("two_layer_from", 12))
    strands = []  # per strand: dict(name, kind, trunk)
    roots = []
    for k, t in enumerate(trunks):
        ids = list(range(len(strands), len(strands) + t["strips"]))
        for j, s in enumerate(ids):
            strands.append({"name": f"t{k + 1}n{j + 1:02d}", "kind": "trunk", "trunk": k})
        root = _split(ids, 0, rng, t["strips"] >= two_from, (11.0, 18.0), (4.6, 9.5), (4.0, 1.8))
        root.trunk = k
        roots.append(root)
    gaps = list(range(K))  # gap k lies between trunk k and trunk k+1
    order = sorted(gaps, key=lambda g: -((bearings[(g + 1) % K] + (2 * math.pi if g == K - 1 else 0.0)) - bearings[g]) * rng.uniform(0.8, 1.2))
    fine_gaps = sorted(order[: spec.get("fine_roots", 0)])
    fine = {}
    for j, g in enumerate(fine_gaps):
        s = len(strands)
        strands.append({"name": f"f{j + 1}", "kind": "fine", "trunk": None})
        node = _Node([s], 0)
        node.relax = 7.0
        node.kick = math.tan(math.radians(rng.uniform(-5.0, 5.0)))
        node.hold = 3.0
        lo, hi = bearings[g], bearings[(g + 1) % K] + (2 * math.pi if g == K - 1 else 0.0)
        node.ground = lo + (hi - lo) * rng.uniform(0.4, 0.6)
        fine[g] = node

    # level-1 bundles in order round the building, and the swaps between trunks
    weave = float(spec["weave"])
    seq1 = []
    for k, root in enumerate(roots):
        seq1 += root.children if root.children else [root]
        if k in fine:
            seq1.append(fine[k])
    swaps = []
    for g in range(K):
        if g in fine or rng.random() >= weave:
            continue
        a_node, b_node = roots[g].children[-1] if roots[g].children else None, roots[(g + 1) % K].children[0] if roots[(g + 1) % K].children else None
        if a_node is None or b_node is None:
            continue
        i, j = seq1.index(a_node), seq1.index(b_node)
        if (i + 1) % len(seq1) != j:
            continue
        seq1[i], seq1[j] = b_node, a_node
        swaps.append((1, a_node, b_node))
    seq2 = []
    for node in seq1:
        seq2 += node.children if node.children else [node]
    owner = {}
    for node in seq1:
        for c in (node.children or [node]):
            owner[id(c)] = node
    crossed = {frozenset((id(a), id(b))) for _, a, b in swaps}
    used = set()
    for i in range(len(seq2)):
        x, y = seq2[i], seq2[(i + 1) % len(seq2)]
        px, py = owner[id(x)], owner[id(y)]
        if px is py or id(x) in used or id(y) in used or x.leaf or y.leaf:
            continue
        if any(n in fine.values() for n in (px, py)) or frozenset((id(px), id(py))) in crossed:
            continue
        if px.trunk is None and px.parent is not None:
            pass
        if rng.random() >= float(spec.get("weave_fine", 0.0)):
            continue
        seq2[i], seq2[(i + 1) % len(seq2)] = y, x
        used.update((id(x), id(y)))
        swaps.append((2, x, y))
    for level, a_node, b_node in swaps:  # the pair kick hard toward each other and hold it until they are past
        for node, sign in ((a_node, 1.0), (b_node, -1.0)):
            node.kick = sign * math.tan(math.radians(rng.uniform(24.0, 40.0) if level == 1 else rng.uniform(27.0, 33.0)))
            node.hold = rng.uniform(4.0, 5.5) if level == 1 else rng.uniform(3.0, 4.0)
            node.dur = max(node.dur, KICK_M + node.hold + rng.uniform(3.5, 5.0))
        a_node.swapped, b_node.swapped = b_node, a_node
    final = []
    for node in seq2:
        final += [leaf.strands[0] for leaf in node.leaves()]
    n_hang = len(final)

    # the rim: one place for each strip, in the final order, gaps uneven, wider between branches
    branch1 = {}
    branch2 = {}
    for node in seq1:
        for s in node.strands:
            branch1[s] = id(node)
    for node in seq2:
        for s in node.strands:
            branch2[s] = id(node)
    # strips that share more of their tree hang closer: a root's last bundles stay together as
    # bundles of two or three at the rim, with wide gaps between bundles and wider between branches
    chain = {}
    for node in seq2:
        for leaf in node.leaves():
            line, nd = [], leaf.parent
            while nd is not None:
                line.append(id(nd))
                nd = nd.parent
            chain[leaf.strands[0]] = line[::-1]
    inc = 0.35 * rng.gamma(4.0, 0.25, n_hang)
    for b in range(n_hang):
        s, t = final[b], final[(b + 1) % n_hang]
        shared = 0
        for x, y in zip(chain[s], chain[t]):
            if x != y:
                break
            shared += 1
        deep = max(len(chain[s]), len(chain[t]))
        inc[b] += 0.45 if shared >= deep - 1 else 1.0 if shared >= deep - 2 else 1.9
        if branch1[s] != branch1[t]:
            inc[b] += 1.4
    pos = np.concatenate([[0.0], np.cumsum(inc)[:-1]])
    phi = 2.0 * math.pi * pos / inc.sum()
    anchors = []
    for k in range(K):
        mine = [phi[i] for i, s in enumerate(final) if strands[s]["trunk"] == k]
        anchors.append(math.atan2(np.mean(np.sin(mine)), np.mean(np.cos(mine))) % (2 * math.pi))
    a_sorted = np.argsort(anchors)
    start = int(np.argmin([anchors[k] for k in range(K)]))
    a_seq = [anchors[(start + j) % K] for j in range(K)]
    t_seq = [bearings[(start + j) % K] for j in range(K)]
    for j in range(1, K):
        while a_seq[j] <= a_seq[j - 1]:
            a_seq[j] += 2 * math.pi
        while t_seq[j] <= t_seq[j - 1]:
            t_seq[j] += 2 * math.pi
    del a_sorted
    a_ext = np.concatenate([np.array(a_seq) - 2 * math.pi, a_seq, np.array(a_seq) + 2 * math.pi])
    t_ext = np.concatenate([np.array(t_seq) - 2 * math.pi, t_seq, np.array(t_seq) + 2 * math.pi])
    warped = np.array([float(np.interp(phi[i] if phi[i] >= a_seq[0] else phi[i] + 2 * math.pi, a_ext, t_ext)) for i in range(n_hang)])
    # the pull toward the trunks is only half taken, or a sector with many strips would pack them tight
    turn = math.atan2(np.mean(np.sin(warped - phi)), np.mean(np.cos(warped - phi)))
    even = phi + turn
    even = even + 2 * math.pi * np.round((warped - even) / (2 * math.pi))
    warped = 0.5 * warped + 0.5 * even
    # no two places at the rim nearer than RIM_GAP_M: push apart, keeping the order
    rim_r = surface.params(warped)["rho_ce"]
    least = RIM_GAP_M / float(np.min(rim_r))
    for _ in range(200):
        step = (np.roll(warped, -1) - warped) % (2 * math.pi)
        short = np.minimum(step - least, 0.0)
        if short.min() > -1e-6:
            break
        warped += 0.5 * short
        warped -= 0.5 * np.roll(short, 1)
    rim_th = {s: float(warped[i]) for i, s in enumerate(final)}

    # --- the curtain: grow each tree up its rows -----------------------------------------------
    hp = surface.params(np.array([rim_th[s] for s in final]))
    tops = {s: float(hp["zce"][i]) for i, s in enumerate(final)}
    curl_of = {s: float(hp["zce"][i] - hp["zr"][i]) for i, s in enumerate(final)}  # strips run straight up the meridian round the curl
    settled = {s: tops[s] - curl_of[s] - 0.5 for s in final}
    rows_h = np.arange(0.0, max(tops.values()) + 2 * DZ, DZ)
    grid_h = _Grid(surface, "hang", rows_h)
    all_nodes = []

    def target_of(node, near):
        ths = [_unwrap(rim_th[s], near) for s in node.strands]
        return float(np.mean(ths))

    def grow(node, th0, lean0, near, pair_top=None):
        tgt = target_of(node, near)
        m_top = float(np.mean([tops[s] for s in node.strands]))
        if node.leaf:
            for s in node.strands:
                rim_th[s] = _unwrap(rim_th[s], near)
            tgt = rim_th[node.strands[0]]
        settle = float(np.mean([curl_of[s] for s in node.strands])) + 0.5 if node.leaf else 0.0
        th, ln = _integrate(node, th0, lean0, grid_h, DZ, tgt, m_top, KICK_M, pair_top, settle)
        all_nodes.append(node)
        if node.leaf:
            return
        r1 = int(round(node.m1 / DZ))
        g, _ = grid_h.at(r1, th)
        cos = 1.0 / math.sqrt(1.0 + ln * ln)
        layers = [node.front] + ([node.back] if node.back else [])
        for c in node.children:
            where = node.front if c.strands[0] in node.front else node.back
            idx = [where.index(s) for s in c.strands]
            off = ((idx[0] + idx[-1]) / 2.0 - (len(where) - 1) / 2.0) * pitch / (float(g) * cos)
            grow(c, th + off, ln, th, min(float(np.mean([tops[x] for x in cc.strands])) for cc in node.children))
        del layers

    for root in roots:
        _place(root, 0.0, DZ, tops, BLEND_M, 1.5, settled)
    for level, a_node, b_node in swaps:
        # both bundles of a swap hold their kicks until the same height, by which they are past each other
        start = max(a_node.m0, b_node.m0)
        ka, kb = a_node, b_node
        while ka.trunk is None:
            ka = ka.parent
        while kb.trunk is None:
            kb = kb.parent
        apart = math.remainder(bearings[kb.trunk] - bearings[ka.trunk], 2.0 * math.pi) % (2.0 * math.pi)
        g_mid = float(grid_h.at(int(start / DZ), bearings[ka.trunk] + 0.5 * apart)[0])
        settle_at = min(tops[x] - curl_of[x] - 0.5 for x in a_node.strands + b_node.strands)
        # each bundle leans hard enough, and long enough, to cover most of the way to its place at the rim
        ends = []
        for node, k_node in ((a_node, ka), (b_node, kb)):
            goal = math.atan2(np.mean([math.sin(rim_th[x]) for x in node.strands]), np.mean([math.cos(rim_th[x]) for x in node.strands]))
            travel = abs(math.remainder(goal - bearings[k_node.trunk], 2.0 * math.pi)) * g_mid
            room = max(settle_at - 10.0 - node.m0 - KICK_M, 3.0)
            lean = min(max(abs(node.kick), 0.7 * travel / (room + 0.5 * KICK_M)), math.tan(math.radians(40.0)))
            node.kick = math.copysign(lean, node.kick)
            ends.append(node.m0 + KICK_M + max(0.6 * travel / lean - 0.5 * KICK_M, 0.0))
        rel = abs(a_node.kick) + abs(b_node.kick)
        need = (0.75 * apart * g_mid + (len(a_node.strands) + len(b_node.strands) + 3) * pitch) / rel
        end = max(max(a_node.m0, b_node.m0) + KICK_M + need + 1.0, *ends)
        end = min(end, settle_at - 10.0)  # leaving each strip room to turn back up the meridian gently
        for node in (a_node, b_node):
            node.hold = end - node.m0 - KICK_M
            node.dur = max(node.dur, end - node.m0 + 1.0)
            for nd in node.walk():  # and every part of it keeps leaning until then, none turning back
                nd.hold_until = end
                if nd is not node:
                    nd.swap_sign = math.copysign(1.0, node.kick)
            _place(node, node.m0, DZ, tops, BLEND_M, 1.5, settled)
    for root in roots:
        grow(root, bearings[root.trunk], 0.0, bearings[root.trunk])
    for g_, node in fine.items():
        node.m0, node.m1 = 0.0, tops[node.strands[0]]
        grow(node, node.ground, 0.0, node.ground)

    R = len(rows_h)
    N = len(strands)
    theta = np.full((N, R), np.nan)
    layer = np.zeros((N, R))
    for node in all_nodes:
        rows = sorted(node.theta)
        stop = rows[-1] + 1 if node.leaf else int(round(node.m1 / DZ))
        for r in rows:
            if r >= stop:
                continue
            g, _ = grid_h.at(r, node.theta[r])
            cos = 1.0 / math.sqrt(1.0 + node.lean[r] ** 2)
            for lay, group in ((0, node.front), (1, node.back)):
                for j, s in enumerate(group):
                    theta[s, r] = node.theta[r] + (j - (len(group) - 1) / 2.0) * pitch / (float(g) * cos)
                    layer[s, r] = lay
    # the back layer of a two-layer trunk comes forward once it is clear of the front layer
    for root in roots:
        if not root.back:
            continue
        front_c, back_c = root.children
        clear = None
        for r in range(int(round(root.m1 / DZ)), R):
            fr = [theta[s, r] for s in front_c.strands if not np.isnan(theta[s, r])]
            bk = [theta[s, r] for s in back_c.strands if not np.isnan(theta[s, r])]
            if not fr or not bk:
                break
            g, _ = grid_h.at(r, np.mean(bk))
            if (min(bk) - max(fr)) * float(g) >= pitch + 0.03:
                clear = r
                break
        ramp = int(round(2.4 / DZ))
        for s in back_c.strands:
            for r in range(R):
                if clear is None or r < clear:
                    layer[s, r] = 1.0 if not np.isnan(theta[s, r]) else 0.0
                else:
                    layer[s, r] = float(0.5 + 0.5 * math.cos(math.pi * min(1.0, (r - clear) / ramp)))
    # the pairs planned to cross: every strip of one bundle of a swap with every strip of the other
    planned = set()
    for _, a_node, b_node in swaps:
        for s in a_node.strands:
            for t in b_node.strands:
                planned.add((min(s, t), max(s, t)))
    # fair each strip along its rows (the bundles' paths meet at their splits with no step, but not with one bend)
    for s in final:
        valid = np.where(~np.isnan(theta[s]))[0]
        if len(valid) < 8:
            continue
        seg = theta[s, valid]
        sm = _gauss(seg, 2.5)
        sm[:3] = seg[:3]
        hold = max(1, int(1.0 / DZ))
        sm[-hold:] = seg[-hold:]
        theta[s, valid] = sm

    rim_arr = np.array([rim_th.get(i, 0.0) for i in range(N)])
    hang_short = 0.0 if spec.get("_nospread") else _spread(theta, layer, planned, grid_h, DZ, PITCH_M, 1.2 / DZ, rim_arr, free_top=True)
    for s in final:  # the crown meets each strip where the spacing left it
        valid = np.where(~np.isnan(theta[s]))[0]
        rim_th[s] = float(theta[s, valid[-1]])

    # --- the crown: limbs from the ring, splitting out to single strips at the rim ----------------
    limbs_n = int(crown.get("limbs", 9))
    gap_after = sorted(range(n_hang), key=lambda b: -inc[b])

    def sizes_of(cut_list):
        return [(cut_list[(i + 1) % len(cut_list)] - cut_list[i]) % n_hang or n_hang for i in range(len(cut_list))]

    cuts = []
    for b in gap_after:  # limbs part where the rim's gaps are widest, none under five strips
        trial = sorted(cuts + [b])
        if len(trial) == 1 or min(sizes_of(trial)) >= 5:
            cuts = trial
        if len(cuts) == limbs_n:
            break
    while max(sizes_of(cuts)) > 1.6 * n_hang / limbs_n:  # and none much bigger than the rest
        i = int(np.argmax(sizes_of(cuts)))
        inside = [(cuts[i] + 5 + j) % n_hang for j in range(sizes_of(cuts)[i] - 9)]
        if not inside:
            break
        cuts = sorted(cuts + [max(inside, key=lambda b: inc[b])])
    limbs = []
    for i, c in enumerate(cuts):
        nxt = cuts[(i + 1) % len(cuts)]
        span = [(c + 1 + j) % n_hang for j in range((nxt - c) % n_hang or n_hang)]
        limbs.append([final[j] for j in span])
    rows_c = np.linspace(0.0, 1.0, CROWN_ROWS + 1)
    dmc = 1.0 / CROWN_ROWS
    grid_c = _Grid(surface, "crown", rows_c)
    span_mean = float(np.mean(surface.params(np.linspace(0, 2 * math.pi, 64, endpoint=False))["span"]))
    ctops = {s: 1.0 for s in final}
    crown_nodes = []
    theta_c = np.full((N, len(rows_c)), np.nan)

    def grow_c(node, th0, lean0, near):
        if node.leaf:
            tgt = _unwrap(rim_th[node.strands[0]], near)
        else:
            tgt = float(np.mean([_unwrap(rim_th[s], near) for s in node.strands]))
        th, ln = _integrate(node, th0, lean0, grid_c, dmc, tgt, 1.0, 1.8, None, 0.1 if node.leaf else 0.0)
        crown_nodes.append(node)
        if node.leaf:
            return
        r1 = int(round(node.m1 / dmc))
        g, _ = grid_c.at(r1, th)
        cos = 1.0 / math.sqrt(1.0 + ln * ln)
        for c in node.children:
            idx = [node.front.index(s) for s in c.strands]
            off = ((idx[0] + idx[-1]) / 2.0 - (len(node.front) - 1) / 2.0) * pitch / (float(g) * cos)
            grow_c(c, th + off, ln, th)

    # where each limb leaves the ring: under the middle of its strips at the rim, then pushed apart
    # round the ring so no two limbs overlap there
    ring_r0 = float(crown.get("ring_radius_m", 4.2))
    mids = np.unwrap([math.atan2(np.mean([math.sin(rim_th[s]) for s in limb]), np.mean([math.cos(rim_th[s]) for s in limb])) for limb in limbs])
    half_w = np.array([(len(limb) * pitch + 0.3) / (2.0 * ring_r0) for limb in limbs])
    for _ in range(400):
        nxt = np.roll(mids, -1) + np.where(np.arange(len(mids)) == len(mids) - 1, 2 * math.pi, 0.0)
        over = (half_w + np.roll(half_w, -1)) - (nxt - mids)
        over = np.maximum(over, 0.0)
        if over.max() < 1e-5:
            break
        mids -= 0.5 * over
        mids += 0.5 * np.roll(over, 1)
    for limb, mid in zip(limbs, mids):
        node = _split(limb, 0, rng, False, (3.0, 6.0), (1.0 / span_mean, 2.5 / span_mean), (2.0 / span_mean, 0.6 / span_mean))
        for nd in node.walk():
            nd.relax = 2.2
        _place(node, 0.0, dmc, ctops, 0.6, 0.4 / span_mean)
        grow_c(node, float(mid), 0.0, float(mid))
    for node in crown_nodes:
        rows = sorted(node.theta)
        stop = rows[-1] + 1 if node.leaf else int(round(node.m1 / dmc))
        for r in rows:
            if r >= stop:
                continue
            g, _ = grid_c.at(r, node.theta[r])
            cos = 1.0 / math.sqrt(1.0 + node.lean[r] ** 2)
            for j, s in enumerate(node.front):
                theta_c[s, r] = node.theta[r] + (j - (len(node.front) - 1) / 2.0) * pitch / (float(g) * cos)
    for s in final:
        seg = theta_c[s]
        sm = _gauss(seg, 2.0)
        sm[:2], sm[-3:] = seg[:2], seg[-3:]
        theta_c[s] = sm
    crown_short = _spread(theta_c, np.zeros_like(theta_c), set(), grid_c, dmc, PITCH_M, 1.0 / span_mean / dmc, rim_arr, free_start=True)  # heads slide round the ring

    # --- strips as members ----------------------------------------------------------------------
    members: list[Member] = []
    ring_id = f"{sid}.ring.centre"
    ring_w, ring_d = (float(v) for v in sections["ring"])
    housing = float(jcfg.get("housing_depth_m", 0.05))
    heads = []
    legs_report = []
    leg_of = {}
    for root in roots:  # each trunk parts into legs at its foot: slices through both layers
        n = len(root.strands)
        G = 1 if n < 8 else 2 if n < 14 else 3
        fronts = np.array_split(np.array(root.front), G)
        backs = np.array_split(np.array(root.back), G) if root.back else [np.array([], int)] * G
        pattern = {1: [0.0], 2: [0.9, -0.5], 3: [1.0, -0.45, 0.85]}[G]
        if G > 1 and rng.random() < 0.5:
            pattern = pattern[::-1]
        for gi in range(G):
            du = (gi - (G - 1) / 2.0) * rng.uniform(0.5, 0.75)
            dv = pattern[gi] * rng.uniform(0.85, 1.15)
            for s in list(fronts[gi]) + list(backs[gi]):
                leg_of[int(s)] = (du, dv)
        legs_report.append({"trunk": root.trunk + 1, "legs": G, "strips": n, "layers": 2 if root.back else 1})

    strip_pts = {}
    for s in final:
        info = strands[s]
        hand = "cw" if (info["trunk"] or 0) % 2 == 0 else "ccw"
        strip_id = f"{sid}.s.{hand}.{info['name']}"
        info["id"] = strip_id
        th_rim = rim_th[s]
        valid = np.where(~np.isnan(theta[s]))[0]
        zs_known = np.concatenate([rows_h[valid], [tops[s]]])
        th_known = np.concatenate([theta[s, valid], [th_rim]])
        lay_known = np.concatenate([layer[s, valid], [0.0]])
        zz = np.linspace(0.0, tops[s], max(50, int(tops[s] / 0.02)))
        prof = surface.hang_rho(np.full_like(zz, th_rim), zz)
        arc = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(prof), np.diff(zz)))])
        n_pts = max(8, int(math.ceil(arc[-1] / SAMPLE_M)))
        z_s = np.interp(np.linspace(0.0, arc[-1], n_pts + 1), arc, zz)
        th_s = np.interp(z_s, zs_known, th_known)
        lay_s = np.interp(z_s, zs_known, lay_known)
        P, _, pt, nrm = surface.frame("hang", th_s, z_s)
        P = P + nrm * (lay_s * depth)[:, None]
        if s in leg_of:
            du, dv = leg_of[s]
            ramp = _smooth3(1.0 - z_s / LEG_TOP_M)
            along = pt / np.linalg.norm(pt, axis=1, keepdims=True)
            outward = -nrm.copy()
            outward[:, 2] = 0.0
            outward /= np.linalg.norm(outward, axis=1, keepdims=True)
            P = P + along * (du * ramp)[:, None] + outward * (dv * ramp)[:, None]
        hang_pts, hang_axes = P, nrm
        # across the crown, rim to ring
        p_end = surface.params(np.array([theta_c[s, 0]]))
        lam_end = (ring_w / 2.0 - housing) / float(p_end["span"][0])
        lam_s = np.linspace(1.0, lam_end, max(6, int(math.ceil(float(np.mean(surface.params(np.array([th_rim]))["span"])) / SAMPLE_M))) + 1)[1:]
        th_c = np.interp(lam_s, rows_c, theta_c[s])
        Pc, _, _, nc = surface.frame("crown", th_c, lam_s)
        pts = np.concatenate([hang_pts, Pc])
        axes = np.concatenate([hang_axes, nc])
        strip_pts[strip_id] = (pts, axes, np.concatenate([z_s, np.full(len(lam_s), np.nan)]), np.concatenate([lay_s, np.zeros(len(lam_s))]))
        head = strip_id + ".head"
        heads.append(head)
        members.append(Member(strip_id, "primary", width, depth, spline([tuple(map(float, p)) for p in pts], [tuple(map(float, a)) for a in axes]), f"{sid}.s", fam["strip"], (strip_id + ".foot", head), None, (0.0, 0.0, -1.0)))

    # the court roots: from the ring's underside, down through the court to its floor
    court = spec["court"]
    ca, cb = (float(v) for v in court["axes_m"])
    court_roots = []
    ring_frame_th = np.linspace(0.0, 2.0 * math.pi, 400, endpoint=False)
    for j in range(int(court.get("roots", 0))):
        bearing = rng.uniform(0, 2 * math.pi) if j == 0 else court_roots[0][0] + math.pi + rng.uniform(-0.6, 0.6)
        Pr, _, _, nr = surface.frame("crown", np.array([bearing]), np.array([0.0]))
        top = Pr[0] + nr[0] * (ring_d / 2.0 - housing)
        k_in = 0.72
        foot = np.array([ca * k_in * math.cos(bearing), cb * k_in * math.sin(bearing), float(spec["shops_z_m"])])
        sway = rng.uniform(0.25, 0.45)
        phase = rng.uniform(0, 2 * math.pi)
        zs = np.linspace(foot[2], top[2], 70)
        f = (zs - foot[2]) / (top[2] - foot[2])
        bend = _smooth5(f)
        side = np.array([-math.sin(bearing), math.cos(bearing), 0.0])
        pts = foot[None, :] + (top - foot)[None, :] * bend[:, None]
        pts[:, 2] = zs
        pts += side[None, :] * (sway * np.sin(math.pi * f * 1.5 + phase) * np.sin(math.pi * f))[:, None]
        radial = np.array([math.cos(bearing), math.sin(bearing), 0.0])
        axes = np.tile(radial, (len(zs), 1))
        s = len(strands)
        strands.append({"name": f"c{j + 1}", "kind": "court", "trunk": None})
        strip_id = f"{sid}.s.cw.c{j + 1}"
        strands[s]["id"] = strip_id
        head = strip_id + ".head"
        heads.append(head)
        court_roots.append((bearing, strip_id))
        strip_pts[strip_id] = (pts, axes, zs, np.zeros(len(zs)))
        members.append(Member(strip_id, "primary", width, depth, spline([tuple(map(float, p)) for p in pts], [tuple(map(float, a)) for a in axes]), f"{sid}.s", fam["strip"], (strip_id + ".foot", head), None, (0.0, 0.0, -1.0)))

    # --- the ring and the hoops ------------------------------------------------------------------
    Pr, _, _, nr = surface.frame("crown", ring_frame_th, np.zeros_like(ring_frame_th))
    members.append(Member(ring_id, "primary", ring_w, ring_d, closed_spline([tuple(map(float, p)) for p in Pr[::4]], [tuple(map(float, a)) for a in nr[::4]]), f"{sid}.ring", fam["ring"], tuple(heads)))
    hoop_w, hoop_d = (float(v) for v in sections["hoop"])
    wob = _Wave(rng, [3, 5], 0.025)
    longest_piece = float(jcfg.get("max_piece_length_m", 12.0))

    def splices_fit(lam_try):
        # can a hoop at this fraction be cut into pieces no longer than the longest, each splice
        # between two strips with room for it? (strips cross the hoop at their bearing there)
        row = int(round(lam_try * CROWN_ROWS))
        ths = np.sort(np.mod([theta_c[x, row] for x in final if not np.isnan(theta_c[x, row])], 2 * math.pi))
        g_row = float(np.mean(grid_c.g[row]))
        gaps = (np.roll(ths, -1) - ths) % (2 * math.pi) * g_row
        windows = (ths[gaps > 0.9] + 0.5 * gaps[gaps > 0.9] / g_row) * g_row  # mid-gap where a splice fits, in metres round
        if len(windows) < 2:
            return False
        loop = 2 * math.pi * g_row
        wins = np.concatenate([windows, windows + loop])
        return bool(np.max(np.diff(wins)) < longest_piece - 1.0)

    for h, lam_h in enumerate(crown.get("hoops", [0.38, 0.68, 0.93]), start=1):
        for shift in (0.0, -0.02, 0.02, -0.04, 0.04, -0.06, -0.08, -0.1):
            if 0.05 < lam_h + shift < 0.97 and splices_fit(lam_h + shift):
                lam_h += shift
                break
        th = np.linspace(0.0, 2.0 * math.pi, 900, endpoint=False)
        lam = np.clip(lam_h + wob(th + h), 0.02, 0.98)
        Ph, _, _, nh = surface.frame("crown", th, lam)
        step = max(1, int(len(th) / max(24, np.sum(np.linalg.norm(np.diff(Ph, axis=0), axis=1)) / 0.5)))
        members.append(Member(f"{sid}.ring.hoop{h}", "primary", hoop_w, hoop_d, closed_spline([tuple(map(float, p)) for p in Ph[::step]], [tuple(map(float, a)) for a in nh[::step]]), f"{sid}.ring", fam["hoop"], ()))

    # --- floors: slabs inside the timber, terraces between trunks, edge beams and brackets --------
    by_strip = {m.id: m for m in members}
    dense = {k: (np.array([st.point for st in by_strip[k].path.stations(0.1)]), None, None, None) for k in strip_pts if k in by_strip}
    floors = _floors(spec, surface, dense, width, depth, rng, bearings)
    edge_w, edge_d = (float(v) for v in sections["edge"])
    br_w, br_d = (float(v) for v in sections["bracket"])
    slab_t = float(spec.get("slab_m", SLAB_M))
    brackets = []
    for K_, floor in enumerate(floors, start=1):
        beam = np.array(floor["beam_m"])
        zb = floor["z_m"] - slab_t - edge_d / 2.0
        beam_id = f"{sid}.edge.f{K_}"
        pts3 = [(float(x), float(y), zb) for x, y in beam]
        members.append(Member(beam_id, "primary", edge_w, edge_d, closed_spline(pts3, [(0.0, 0.0, 1.0)] * len(pts3)), f"{sid}.edge", fam["edge"], ()))
        floor["beam_id"] = beam_id
        # bundles the beam passes: strips at the beam's height, grouped where they lie side by side
        at = []
        for strip_id, (pts, axes, zs, lays) in strip_pts.items():
            if ".s.cw.c" in strip_id:
                continue
            zcol = pts[:, 2]
            k = np.where((zcol[:-1] <= zb) & (zcol[1:] > zb))[0]
            if not len(k):
                continue
            k = int(k[0])
            f = (zb - zcol[k]) / (zcol[k + 1] - zcol[k])
            p = pts[k] + f * (pts[k + 1] - pts[k])
            a = axes[k] + f * (axes[k + 1] - axes[k])
            lay = lays[k] + f * (lays[k + 1] - lays[k])
            at.append((math.atan2(p[1], p[0]) % (2 * math.pi), strip_id, p, a / np.linalg.norm(a), lay))
        at.sort()
        groups, cur = [], [at[0]] if at else []
        for prev, nxt in zip(at, at[1:]):
            if np.linalg.norm(nxt[2][:2] - prev[2][:2]) < pitch * 1.6:
                cur.append(nxt)
            else:
                groups.append(cur)
                cur = [nxt]
        if cur:
            groups.append(cur)
        if len(groups) > 1 and np.linalg.norm(groups[0][0][2][:2] - groups[-1][-1][2][:2]) < pitch * 1.6:
            groups[0] = groups[-1] + groups[0]
            groups.pop()
        j = 0
        for grp in groups:
            if len(grp) < 2:
                continue
            front = [g for g in grp if g[4] < 0.5] or grp
            mid = front[len(front) // 2]
            _, strip_id, p, a, lay = mid
            inner = 1.0 + (1.0 if any(g[4] > 0.5 for g in grp) else 0.0)
            start = p + a * (depth / 2.0 + (inner - 1.0) * depth)
            way = np.array([a[0], a[1], 0.0])
            way /= np.linalg.norm(way)
            # where the beam's centreline crosses the bracket's line, in plan
            d = beam - start[None, :2]
            along = d @ way[:2]
            across = d @ np.array([-way[1], way[0]])
            hit = np.where(np.sign(across[:-1]) != np.sign(across[1:]))[0]
            hit = [h for h in hit if along[h] > 0]
            if not hit:
                continue
            h = min(hit, key=lambda q: along[q])
            t = across[h] / (across[h] - across[h + 1])
            reach = along[h] + t * (along[h + 1] - along[h])
            if reach > 1.6:
                continue
            end_len = reach - (edge_w / 2.0 - housing)
            if end_len < 0.12:
                continue
            j += 1
            bid = f"{sid}.bracket.f{K_}.{j:02d}"
            end = start + way * end_len
            mid3 = (start + end) / 2.0
            path = spline([tuple(map(float, start)), tuple(map(float, mid3)), tuple(map(float, end))], [(0.0, 0.0, 1.0)] * 3)
            members.append(Member(bid, "primary", br_w, br_d, path, f"{sid}.bracket", fam["bracket"], (bid + ".bundle", bid + ".beam")))
            brackets.append({"id": bid, "floor": K_, "strip": strip_id, "bundle": [g[1] for g in grp], "start": start, "end": end, "beam": beam_id, "length_m": float(end_len)})
        floor["brackets"] = j

    # --- joints ----------------------------------------------------------------------------------
    timber = {"joints": jcfg}
    joints, _, _ = find_joints(members, timber)
    by_id = {m.id: m for m in members}
    court_ids = {cid for _, cid in court_roots}
    fixed = []
    for jt in joints:
        if jt.kind == "housing" and jt.members[0] in court_ids:  # a court root is let into the ring's underside
            cuts = (jt.cuts[0], Cut(jt.cuts[1].member, "housing", jt.cuts[1].at_m, round(width + 0.006, 3), "underside", housing, 0.0))
            jt = Joint(jt.id, jt.kind, jt.members, jt.at_m, 90.0, cuts, jt.review)
        fixed.append(jt)
    joints = fixed
    based = {jt.members[0] for jt in joints if jt.kind == "base"}
    for m in members:  # a raking foot (a leg splayed further than find_joints calls upright) still sits on its footing, cut level
        if ".s." in m.id and m.id not in based:
            st = m.path.station_at(0.0)
            rake = math.degrees(math.acos(max(-1.0, min(1.0, st.tangent[2]))))
            joints.append(Joint(f"base:{m.id}", "base", (m.id, ""), tuple(round(float(c), 3) for c in st.point), round(90.0 - rake, 1),
                                (Cut(m.id, "level", 0.0, 0.0, "start", 0.0, round(rake, 1)),)))
    for b in brackets:
        host = by_id[b["strip"]]
        st = min(host.path.stations(0.05), key=lambda q: norm(sub(q.point, tuple(b["start"]))))
        joints.append(Joint(f"bracket:{b['id']}:{b['strip']}", "bracket", (b["id"], b["strip"]), tuple(round(float(c), 3) for c in b["start"]), 90.0,
                            (Cut(b["id"], "square", 0.0, 0.0, "start", 0.0, 0.0), Cut(b["strip"], "housing", round(st.s, 3), round(br_w + 0.006, 3), "inner", 0.02, 0.0))))
        beam = by_id[b["beam"]]
        sb = min(beam.path.stations(0.1), key=lambda q: norm(sub(q.point, tuple(b["end"]))))
        joints.append(Joint(f"seat:{b['beam']}:{b['id']}", "seat", (b["beam"], b["id"]), tuple(round(float(c), 3) for c in b["end"]), 90.0,
                            (Cut(b["id"], "level", round(b["length_m"], 3), 0.0, "end", 0.0, 0.0), Cut(b["beam"], "housing", round(sb.s, 3), round(br_w + 0.006, 3), "side", housing, 0.0))))
    joints = _place_scarfs(joints, members, floors, strip_pts, float(jcfg["max_piece_length_m"]))

    report = _report(spec, surface, members, joints, floors, swaps, strands, final, roots, fine, court_roots, limbs, legs_report, brackets, planned, strip_pts, rim_th, tops, limits, pitch, width, depth)
    return members, joints, report


def _floors(spec, surface: Surface, strip_pts: dict, width: float, depth: float, rng, bearings) -> list:
    """Each slab's outline: inside the timber by the gap, stepping out as terraces between trunks."""
    gap = float(spec.get("slab_gap_m", SLAB_GAP_M))
    slab_t = float(spec.get("slab_m", SLAB_M))
    head = float(spec.get("headroom_m", HEADROOM_M))
    edge_d = float(spec.get("sections_m", {}).get("edge", SECTIONS_M["edge"])[1])
    reach_lo, reach_hi = (float(v) for v in spec.get("terraces_m", [1.2, 4.0]))
    half = 0.5 * math.hypot(width, depth)
    clear = gap + half + 0.03  # a little over, for the slab's edge between the rays it is drawn on
    court = spec["court"]
    ca, cb = (float(v) for v in court["axes_m"])
    # every strip point, as plan position and height (court roots apart: they stand in the court)
    pts = np.concatenate([p for sid_, (p, _, _, _) in strip_pts.items() if ".s.cw.c" not in sid_])
    court_pts = [p for sid_, (p, _, _, _) in strip_pts.items() if ".s.cw.c" in sid_]
    n = 720
    th = np.linspace(0.0, 2.0 * math.pi, n, endpoint=False)
    fp = surface.footprint(th)
    curtain = surface.curtain(th)
    levels = [float(z) for z in spec["floors_z_m"]] + [float(spec["roof_z_m"])]
    bays = sorted(b % (2 * math.pi) for b in bearings)
    out = []
    for f, z in enumerate(levels):
        roof = f == len(levels) - 1
        band = pts[(pts[:, 2] > z - slab_t - edge_d - 0.1) & (pts[:, 2] < z + head)]
        allow = np.full(n, np.inf)
        if len(band):
            bth = np.mod(np.arctan2(band[:, 1], band[:, 0]), 2 * math.pi)
            brho = np.hypot(band[:, 0], band[:, 1])
            for i in range(n):
                d = np.abs((bth - th[i] + math.pi) % (2 * math.pi) - math.pi) * brho
                near = d < clear
                if near.any():
                    # the slab's edge stays `clear` away from these points along its own ray and to each side
                    reach = brho[near] - np.sqrt(np.maximum(clear**2 - d[near] ** 2, 0.0))
                    allow[i] = min(allow[i], float(reach.min()))
        # what each storey wants: a terrace per bay between trunks, deep or shallow
        want = np.empty(n)
        wave = _Wave(rng, [1, 2, 3, 5], 0.6)
        depths = rng.uniform(reach_lo, reach_hi, len(bays))
        for i in range(n):
            k = int(np.searchsorted(bays, th[i])) % len(bays)
            lo, hi = bays[k - 1], bays[k]
            span = (hi - lo) % (2 * math.pi) or 2 * math.pi
            t = ((th[i] - lo) % (2 * math.pi)) / span
            lobe = math.sin(math.pi * t) ** 0.8
            want[i] = fp[i] + 1.0 + (depths[k] - 1.0) * lobe + 0.3 * wave(np.array([th[i]]))[0]
        if roof:
            want = fp + 0.6
        target = np.minimum(want, curtain + 1.6)
        r = np.minimum(target, allow)
        r = np.maximum(r, fp + 0.6) if not roof else r
        # a fair edge that never goes past what is allowed: the lower envelope of cones from each sample
        dist = np.abs((th[None, :] - th[:, None] + math.pi) % (2 * math.pi) - math.pi) * np.maximum(fp, 1.0)[None, :]
        r = np.min(np.minimum(r, allow)[None, :] + 0.9 * dist, axis=1)
        for _ in range(6):
            sm = 0.25 * np.roll(r, 1) + 0.5 * r + 0.25 * np.roll(r, -1)
            r = np.minimum(r, sm) if _ % 2 else np.minimum(sm, np.minimum(r, allow))
        r = np.minimum(r, allow)
        # the rays sample the edge; where a strip still comes too near between them, pull the edge in
        for _ in range(8):
            outline = np.stack([r * np.cos(th), r * np.sin(th)], 1)
            if not len(band):
                break
            signed, seg = _polygon_clearance_each(band[:, :2], outline)
            short = gap + 0.005 - (signed - half)
            bad = short > 0.0
            if not bad.any():
                break
            for k, sh in zip(seg[bad], short[bad]):
                for dk in range(-3, 5):
                    i = (k + dk) % n
                    r[i] = min(r[i], r[i] - sh - 0.01 * (1.0 - abs(dk - 0.5) / 4.0))
        outline = np.stack([r * np.cos(th), r * np.sin(th)], 1)
        # its edge beam: inside the slab's edge, faired with no bend tighter than 2.5 m
        # (a wide smoothing of the slab's edge, then smooth dents taken out of it wherever it is not
        # far enough inside: smooth curves added together, so nowhere a corner)
        limit = r - 0.22
        rays = 2.0 * math.pi * float(np.mean(r)) / n  # metres between rays
        b = _gauss_round(r - 0.3, 2.4 / rays)
        for _ in range(60):
            over = np.maximum(b - limit, 0.0)
            if over.max() < 1e-4:
                break
            b -= 2.0 * _gauss_round(over, 1.6 / rays) + 0.002
        b = np.minimum(b, limit)
        b = _limit_bend(b, th, 1.0 / 2.6)
        bb = np.stack([b * np.cos(th), b * np.sin(th)], 1)[::4]
        # the court: an ellipse, opened to clear the court roots
        cth = np.linspace(0, 2 * math.pi, 180, endpoint=False)
        crr = ca * cb / np.sqrt((cb * np.cos(cth)) ** 2 + (ca * np.sin(cth)) ** 2)
        for p in court_pts:
            q = p[(p[:, 2] > z - slab_t - edge_d - 0.1) & (p[:, 2] < z + head)]
            for x, y, _ in q:
                d = np.abs((cth - math.atan2(y, x) + math.pi) % (2 * math.pi) - math.pi) * math.hypot(x, y)
                near = d < clear
                crr[near] = np.maximum(crr[near], math.hypot(x, y) + np.sqrt(np.maximum(clear**2 - d[near] ** 2, 0.0)))
        court_q = [p[(p[:, 2] > z - slab_t - edge_d - 0.1) & (p[:, 2] < z + head)][:, :2] for p in court_pts]
        court_q = np.concatenate(court_q) if court_q else np.zeros((0, 2))
        for _ in range(8):  # and where a root still comes too near between the rays, open it a little more
            court_outline = np.stack([crr * np.cos(cth), crr * np.sin(cth)], 1)
            if not len(court_q):
                break
            signed, seg = _polygon_clearance_each(court_q, court_outline)
            short = gap + 0.005 - (-signed - half)
            bad = short > 0.0
            if not bad.any():
                break
            for k, sh in zip(seg[bad], short[bad]):
                for dk in range(-3, 5):
                    i = (k + dk) % len(crr)
                    crr[i] = max(crr[i], crr[i] + sh + 0.01)
        court_outline = np.stack([crr * np.cos(cth), crr * np.sin(cth)], 1)
        # how close the timber comes: every strip point in the band, to the slab's edge
        poly = outline
        near_gap = math.inf
        if len(band):
            near_gap = _polygon_clearance(band[:, :2], poly) - half
        for p in court_pts:
            q = p[(p[:, 2] > z - slab_t - edge_d - 0.1) & (p[:, 2] < z + head)]
            if len(q):
                near_gap = min(near_gap, _polygon_clearance(q[:, :2], court_outline, inside_is_clear=True) - half)
        area = 0.5 * abs(np.sum(outline[:, 0] * np.roll(outline[:, 1], -1) - np.roll(outline[:, 0], -1) * outline[:, 1]))
        area -= 0.5 * abs(np.sum(court_outline[:, 0] * np.roll(court_outline[:, 1], -1) - np.roll(court_outline[:, 0], -1) * court_outline[:, 1]))
        beyond = r - curtain
        out.append({
            "z_m": z, "roof": roof, "outline_m": outline.round(4).tolist(), "court_m": court_outline.round(4).tolist(), "beam_m": bb.round(4).tolist(),
            "area_m2": round(float(area), 1), "min_gap_m": round(float(near_gap), 3), "gap_m": gap,
            "deepest_reach_beyond_glass_m": round(float(np.max(r - fp)), 2), "terrace_beyond_trunk_line_m": round(float(np.max(beyond)), 2),
        })
    return out


def _polygon_clearance_each(points, poly):
    """Each point's distance to a closed polygon's edge (negative inside) and the edge segment nearest it."""
    a = poly
    b = np.roll(poly, -1, axis=0)
    ab = b - a
    best = np.full(len(points), np.inf)
    seg = np.zeros(len(points), dtype=int)
    for i in range(0, len(points), 2000):
        p = points[i : i + 2000]
        ap = p[:, None, :] - a[None, :, :]
        t = np.clip(np.sum(ap * ab[None], axis=2) / np.sum(ab * ab, axis=1)[None], 0.0, 1.0)
        d = np.linalg.norm(ap - t[..., None] * ab[None], axis=2)
        seg[i : i + 2000] = np.argmin(d, axis=1)
        best[i : i + 2000] = d.min(axis=1)
    x, y = points[:, 0][:, None], points[:, 1][:, None]
    xa, ya, xb, yb = a[:, 0][None], a[:, 1][None], b[:, 0][None], b[:, 1][None]
    crosses = ((ya > y) != (yb > y)) & (x < (xb - xa) * (y - ya) / np.where(yb - ya == 0, 1e-12, yb - ya) + xa)
    inside = np.sum(crosses, axis=1) % 2 == 1
    return np.where(inside, -best, best), seg


def _polygon_clearance(points, poly, inside_is_clear: bool = False) -> float:
    """Least distance from points to a closed polygon's edge, negative for a point inside it
    (or, with inside_is_clear, positive inside and negative outside)."""
    a = poly
    b = np.roll(poly, -1, axis=0)
    ab = b - a
    best = np.full(len(points), np.inf)
    for i in range(0, len(points), 2000):
        p = points[i : i + 2000]
        ap = p[:, None, :] - a[None, :, :]
        t = np.clip(np.sum(ap * ab[None], axis=2) / np.sum(ab * ab, axis=1)[None], 0.0, 1.0)
        d = np.linalg.norm(ap - t[..., None] * ab[None], axis=2).min(axis=1)
        best[i : i + 2000] = d
    # inside test, even-odd
    x, y = points[:, 0][:, None], points[:, 1][:, None]
    xa, ya, xb, yb = a[:, 0][None], a[:, 1][None], b[:, 0][None], b[:, 1][None]
    crosses = ((ya > y) != (yb > y)) & (x < (xb - xa) * (y - ya) / np.where(yb - ya == 0, 1e-12, yb - ya) + xa)
    inside = np.sum(crosses, axis=1) % 2 == 1
    signed = np.where(inside, -best, best)
    if inside_is_clear:
        signed = -signed
    return float(signed.min()) if len(signed) else math.inf


def _place_scarfs(joints, members, floors, strip_pts, longest: float):
    """Move each strip's scarfs, where that can be done with no piece over the longest, to a floor or the rim."""
    by_member = defaultdict(list)
    for j in joints:
        if j.kind == "scarf":
            by_member[j.members[0]].append(j)
    taken = defaultdict(list)
    for j in joints:
        if j.kind == "cross_lap":
            for c in j.cuts:
                taken[c.member].append(c.at_m)
    levels = [f["z_m"] for f in floors]
    by_id = {m.id: m for m in members}
    keep = [j for j in joints if not (j.kind == "scarf" and ".s." in j.members[0])]
    for member_id, mine in sorted(by_member.items()):
        m = by_id[member_id]
        if ".s." not in member_id:
            continue
        length = m.path.length
        stations = m.path.stations(0.1)
        zs = np.array([st.point[2] for st in stations])
        rhos = np.array([math.hypot(st.point[0], st.point[1]) for st in stations])
        laps = taken.get(member_id, [])

        def clear(si):
            return all(abs(si - q) > 0.45 for q in laps) and 1.0 < si < length - 1.0

        cands = []
        for z in levels:  # just under each slab's edge, where the floor's bracket can hold the splice
            for drop in (0.6, 0.8, 0.45, 1.0, 1.2, 1.5):
                k = np.where((zs[:-1] <= z - drop) & (zs[1:] > z - drop))[0]
                if len(k) and clear(stations[int(k[0])].s):
                    cands.append((stations[int(k[0])].s, f"floor {z:g}"))
                    break
        top = int(np.argmax(rhos))
        for dk in (0, 2, -2, 4, -4, 6, -6):  # at the rim, where the curtain turns into the crown
            if 0 < top + dk < len(stations) - 1 and clear(stations[top + dk].s):
                cands.append((stations[top + dk].s, "rim"))
                break
        cands += [(st.s, "crown") for st in stations[top + 5 :: 5] if clear(st.s)]  # and, if it must, out on the crown
        cands += [(st.s, "elsewhere") for st in stations[:top:5] if clear(st.s)]
        cands = sorted(set(cands))
        chosen, at = [], 0.0
        ok = True
        while length - at > longest - 0.05:
            reach = [c for c in cands if at + 1.0 < c[0] <= at + longest - 0.05]
            if not reach:
                ok = False
                break
            best = [c for c in reach if c[1] not in ("elsewhere",) and c[0] >= at + 0.5 * longest]
            chosen.append(max(best) if best else max(reach))
            at = chosen[-1][0]
        if not ok:
            keep += mine
            continue
        for k, (s, lab) in enumerate(chosen, start=1):
            p = m.path.station_at(s).point
            keep.append(Joint(f"scarf:{member_id}:{k}", "scarf", (member_id, member_id), tuple(round(c, 3) for c in p), 0.0, (Cut(member_id, "scarf", round(s, 3), round(4.0 * m.depth, 3), "side", round(m.width, 3), 0.0),), ""))
    # the closed members (hoops, edge beams): pieces round the loop, each splice clear of the laps
    for member_id, mine in sorted(by_member.items()):
        m = by_id[member_id]
        if ".s." in member_id or norm(sub(m.path.anchors[0].co, m.path.anchors[-1].co)) > 1e-6:
            continue
        length = m.path.length
        laps = taken.get(member_id, [])
        free = [st.s for st in m.path.stations(0.2) if all(min(abs(st.s - q), length - abs(st.s - q)) > 0.36 for q in laps)]
        if not free:
            continue
        pieces = max(2, math.ceil(length / (longest - 0.5)))
        best = None
        for start in free[:: max(1, len(free) // 40)]:
            chosen, at = [start], start
            while True:
                left = start + length - at
                if left <= longest - 0.05:
                    break
                reach = [((f - start) % length) + start for f in free]
                reach = [f for f in reach if at + 1.0 < f <= at + longest - 0.05]
                if not reach:
                    chosen = None
                    break
                chosen.append(max(reach))
                at = chosen[-1]
            if chosen and (best is None or len(chosen) < len(best)):
                best = chosen
        if best is None or len(best) > pieces + 2:
            continue
        keep = [j for j in keep if not (j.kind == "scarf" and j.members[0] == member_id)]
        for k, s in enumerate(sorted(x % length for x in best), start=1):
            p = m.path.station_at(s).point
            keep.append(Joint(f"scarf:{member_id}:{k}", "scarf", (member_id, member_id), tuple(round(c, 3) for c in p), 0.0, (Cut(member_id, "scarf", round(s, 3), round(4.0 * m.depth, 3), "side", round(m.width, 3), 0.0),), ""))
    order = {j.id: i for i, j in enumerate(joints)}
    keep.sort(key=lambda j: (order.get(j.id, len(order)), j.id))
    return keep


def _strand_clearance(strip_pts_members, laps, width: float):
    """Least centre-to-centre distance between strips that are not notched into each other there."""
    pts, owner = [], []
    for i, m in enumerate(strip_pts_members):
        st = m.path.stations(0.08)
        pts.append(np.array([s.point for s in st]))
        owner.append(np.full(len(st), i))
    P = np.concatenate(pts)
    O = np.concatenate(owner)
    cell = 0.25
    key = np.floor(P / cell).astype(np.int64)
    key -= key.min(axis=0)
    span = key.max(axis=0) + 3
    code = (key[:, 0] * span[1] + key[:, 1]) * span[2] + key[:, 2]
    order = np.argsort(code, kind="stable")
    sc = code[order]
    uniq, first, counts = np.unique(sc, return_index=True, return_counts=True)
    best = {}
    offsets = [(dx, dy, dz) for dx in (-1, 0, 1) for dy in (-1, 0, 1) for dz in (-1, 0, 1) if (dx, dy, dz) >= (0, 0, 0)]
    lap_at = defaultdict(list)
    for (a, b), p in laps:
        lap_at[(a, b)].append(np.array(p))
    for dx, dy, dz in offsets:
        nb = uniq + (dx * span[1] + dy) * span[2] + dz
        idx = np.searchsorted(uniq, nb)
        idx = np.minimum(idx, len(uniq) - 1)
        hit = uniq[idx] == nb
        ca, cb = np.where(hit)[0], idx[hit]
        na, nbc = counts[ca], counts[cb]
        tot = na * nbc
        if tot.sum() == 0:
            continue
        rep = np.repeat(np.arange(len(ca)), tot)
        local = np.arange(tot.sum()) - np.repeat(np.cumsum(tot) - tot, tot)
        ia = order[first[ca][rep] + local // nbc[rep]]
        ib = order[first[cb][rep] + local % nbc[rep]]
        diff = O[ia] != O[ib]
        ia, ib = ia[diff], ib[diff]
        d = np.linalg.norm(P[ia] - P[ib], axis=1)
        close = d < 0.2
        for x, y, dd in zip(ia[close], ib[close], d[close]):
            a, b = int(O[x]), int(O[y])
            if a > b:
                a, b, x, y = b, a, y, x
            if (a, b) in lap_at and any(np.linalg.norm(P[x] - q) < 0.6 for q in lap_at[(a, b)]):
                continue
            if (a, b) not in best or dd < best[(a, b)][0]:
                best[(a, b)] = (float(dd), P[x])
    return best


def _report(spec, surface, members, joints, floors, swaps, strands, final, roots, fine, court_roots, limbs, legs_report, brackets, planned, strip_pts, rim_th, tops, limits, pitch, width, depth) -> dict:
    sid = spec["id"]
    by_id = {m.id: m for m in members}
    strips = [m for m in members if ".s." in m.id]
    index = {m.id: i for i, m in enumerate(strips)}
    sid_of = {i: strands[i]["id"] for i in range(len(strands)) if "id" in strands[i]}
    kinds = defaultdict(int)
    for j in joints:
        kinds[j.kind] += 1
    laps = [j for j in joints if j.kind == "cross_lap"]
    planned_ids = {(sid_of[a], sid_of[b]) for a, b in planned}
    planned_ids |= {(b, a) for a, b in planned_ids}
    strip_strip = [j for j in laps if all(".s." in x for x in j.members)]
    unplanned = [j.id for j in strip_strip if tuple(j.members) not in planned_ids]
    hoop_laps = [j for j in laps if any(".ring.hoop" in x for x in j.members)]
    angles = [j.angle_deg for j in laps]
    lap_pairs = [((index[j.members[0]], index[j.members[1]]) if index[j.members[0]] < index[j.members[1]] else (index[j.members[1]], index[j.members[0]]), j.at_m) for j in strip_strip]
    close = _strand_clearance(strips, lap_pairs, width)
    nearest = min(close.items(), key=lambda kv: kv[1][0]) if close else None

    per_member, misses = {}, defaultdict(list)
    tight = {}
    for m in members:
        b = bends(m, 0.1)
        st_d, st_w = m.path.station_at(b["through_depth_at_m"]), m.path.station_at(b["through_width_at_m"])
        per_member[m.id] = {"family": m.family, "length_m": round(m.path.length, 3), "bends": b, "depth_at_z_m": round(st_d.point[2], 2), "width_at_z_m": round(st_w.point[2], 2)}
        if m.family not in tight:
            tight[m.family] = {"through_depth_m": None, "through_width_m": None, "twist_deg_per_m": 0.0}
        t = tight[m.family]
        for key in ("through_depth_m", "through_width_m"):
            if b[key] is not None and (t[key] is None or b[key] < t[key][0]):
                t[key] = (b[key], m.id, per_member[m.id]["depth_at_z_m" if key == "through_depth_m" else "width_at_z_m"])
        if b["twist_deg_per_m"] > (t["twist_deg_per_m"][0] if t["twist_deg_per_m"] else 0.0):
            t["twist_deg_per_m"] = (b["twist_deg_per_m"], m.id)
        if m.family in ("rib", "hoop", "ring", "edge"):
            if b["through_depth_m"] is not None and b["through_depth_m"] < limits["through_depth_m"]:
                misses["through_depth"].append(m.id)
            if b["through_width_m"] is not None and b["through_width_m"] < limits["through_width_m"]:
                misses["through_width"].append(m.id)
            if b["twist_deg_per_m"] > limits["twist_deg_per_m"]:
                misses["twist"].append(m.id)

    scarfs = [j for j in joints if j.kind == "scarf"]
    where = defaultdict(int)
    levels = [f["z_m"] for f in floors]
    for j in scarfs:
        if ".s." not in j.members[0]:
            where["edge beams and hoops" if (".edge." in j.members[0] or ".ring." in j.members[0]) else "other"] += 1
            continue
        z = j.at_m[2]
        rho = math.hypot(j.at_m[0], j.at_m[1])
        rim_rho = max(math.hypot(*st.point[:2]) for st in by_id[j.members[0]].path.stations(0.25))
        if any(q - 1.55 <= z <= q - 0.4 for q in levels):
            where["strips just under a floor"] += 1
        elif abs(rho - rim_rho) < 0.35:
            where["strips at the rim"] += 1
        elif z > min(levels[-1], 26.0) and rho < rim_rho:
            where["strips out on the crown"] += 1
        else:
            where["strips elsewhere"] += 1
    longest = float(spec.get("joints", {}).get("max_piece_length_m", JOINTS["max_piece_length_m"]))
    pieces = []
    for m in strips + [mm for mm in members if mm.family in ("edge", "hoop", "ring")]:
        at = sorted(c.at_m for j in scarfs if j.members[0] == m.id for c in j.cuts)
        closed = norm(sub(m.path.anchors[0].co, m.path.anchors[-1].co)) < 1e-6
        if closed:
            cuts = at + [at[0] + m.path.length] if at else [m.path.length]
            pieces.append(max(b - a for a, b in zip(cuts, cuts[1:])) if len(cuts) > 1 else m.path.length)
        else:
            cuts = [0.0] + at + [m.path.length]
            pieces.append(max(b - a for a, b in zip(cuts, cuts[1:])))

    # the shop doors: one in the middle of each bay between the things that stand on the pavement
    feet = []
    for m in strips:
        p = m.path.anchors[0].co
        if abs(p[2]) < 1e-6:
            feet.append((math.atan2(p[1], p[0]) % (2 * math.pi), m.id, p))
    feet.sort()
    clusters, cur = [], [feet[0]]
    for a, b in zip(feet, feet[1:]):
        if math.dist(a[2][:2], b[2][:2]) < 2.5:
            cur.append(b)
        else:
            clusters.append(cur)
            cur = [b]
    clusters.append(cur)
    if len(clusters) > 1 and math.dist(clusters[0][0][2][:2], clusters[-1][-1][2][:2]) < 2.5:
        clusters[0] = clusters[-1] + clusters[0]
        clusters.pop()
    door_w = float(spec.get("door_m", DOOR_M))
    doors = []
    low = []
    for m in strips:
        for st in m.path.stations(0.1):
            if st.point[2] < float(spec["shops_z_m"]):
                low.append(st.point)
    low = np.array(low)
    for i, c in enumerate(clusters):
        nxt = clusters[(i + 1) % len(clusters)]
        a = max(f[0] for f in c) if max(f[0] for f in c) - min(f[0] for f in c) < math.pi else max(f[0] for f in c if f[0] < math.pi)
        b = min(f[0] for f in nxt) if max(f[0] for f in nxt) - min(f[0] for f in nxt) < math.pi else min(f[0] for f in nxt if f[0] > math.pi)
        mid = (a + ((b - a) % (2 * math.pi)) / 2.0) % (2 * math.pi)
        r = float(surface.footprint(np.array([mid]))[0])
        centre = np.array([r * math.cos(mid), r * math.sin(mid)])
        out = np.array([math.cos(mid), math.sin(mid)])
        across = np.array([-out[1], out[0]])
        rel = low[:, :2] - centre
        a_out, a_across = rel @ out, rel @ across
        inside = (a_out > -0.2) & (a_out < 7.0)
        side = np.abs(a_across[inside]) - door_w / 2.0
        doors.append({"bearing_deg": round(math.degrees(mid), 1), "centre_m": centre.round(3).tolist(), "width_m": door_w, "nearest_strip_m": round(float(side.min()) if side.size else 99.0, 3),
                      "bay_m": round(float(((b - a) % (2 * math.pi)) * r), 2)})

    ring = by_id[f"{sid}.ring.centre"]
    ring_stations = ring.path.stations(0.05)
    ends = {}
    for m in strips:
        foot, head = m.path.anchors[0].co, m.path.anchors[-1].co
        d = min(norm(sub(head, st.point)) for st in ring_stations)
        ends[m.id] = {"foot_z_m": round(foot[2], 4), "head_to_ring_centreline_m": round(d, 3)}
    ths = np.linspace(0, 2 * math.pi, 360, endpoint=False)
    p = surface.params(ths)
    fp = surface.footprint(ths)
    # headroom over the roof garden: the crown above the roof slab's edge and inward
    roof_z = float(spec["roof_z_m"])
    head_min = math.inf
    for lam in np.linspace(0.0, 1.0, 41):
        rho, z = surface.crown_rz(ths, lam, p)
        over = rho <= fp + 0.6
        if over.any():
            head_min = min(head_min, float((z[over] - roof_z).min()))
    swaps_out = []
    for level, a_node, b_node in swaps:
        js = [j for j in strip_strip if tuple(j.members) in {(sid_of[a], sid_of[b]) for a in a_node.strands for b in b_node.strands} | {(sid_of[b], sid_of[a]) for a in a_node.strands for b in b_node.strands}]
        swaps_out.append({"level": level, "a": [sid_of[s] for s in a_node.strands], "b": [sid_of[s] for s in b_node.strands], "laps": len(js), "expected_laps": len(a_node.strands) * len(b_node.strands),
                          "z_m": [round(min(j.at_m[2] for j in js), 2), round(max(j.at_m[2] for j in js), 2)] if js else None})
    lengths = [m.path.length for m in strips]
    families = defaultdict(int)
    for m in members:
        families[m.family] += 1
    return {
        "id": sid,
        "seed": spec.get("seed", 1),
        "counts": dict(sorted(families.items())),
        "strips": {"trunk": sum(1 for s in strands if s["kind"] == "trunk"), "fine_roots": sum(1 for s in strands if s["kind"] == "fine"), "court_roots": sum(1 for s in strands if s["kind"] == "court"),
                   "length_m": [round(min(lengths), 2), round(max(lengths), 2)], "total_length_m": round(sum(lengths), 1)},
        "trunks": legs_report,
        "two_layers": "a trunk of two_layer_from strips or more is two layers deep: its left branch in front, its right branch behind, laminated face to face; the layers part sideways above the first split",
        "swaps": swaps_out,
        "crown_limbs": [len(l) for l in limbs],
        "joints_by_kind": dict(sorted(kinds.items())),
        "laps": {"total": len(laps), "strip_strip": len(strip_strip), "strip_hoop": len(hoop_laps), "planned_strip_strip": len(planned), "unplanned": unplanned,
                 "smallest_angle_deg": round(min(angles), 1) if angles else None, "reviews": [{"id": j.id, "review": j.review} for j in joints if j.review]},
        "nearest_unlapped_m": {"distance": round(nearest[1][0], 4), "pair": [strips[nearest[0][0]].id, strips[nearest[0][1]].id], "at_m": [round(float(c), 2) for c in nearest[1][1]]} if nearest else None,
        "bends": {f: {k: (v[0] if isinstance(v, tuple) else v) for k, v in t.items()} for f, t in tight.items()},
        "bends_where": {f: {k: v for k, v in t.items()} for f, t in tight.items()},
        "misses": {k: v for k, v in misses.items()},
        "scarfs": {"count": len(scarfs), "where": dict(where), "longest_piece_m": round(max(pieces), 2), "max_piece_length_m": longest},
        "ends": ends,
        "doors": doors,
        "floors": floors,
        "crown": {"rim_z_m": [round(float(p["zr"].min()), 2), round(float(p["zr"].max()), 2)], "overhang_m": [round(float(p["overhang"].min()), 2), round(float(p["overhang"].max()), 2)],
                  "ring_z_m": surface.ring_z, "headroom_over_roof_garden_m": round(head_min, 2)},
        "court_roots": [cid for _, cid in court_roots],
        "rim": {"order": [sid_of[s] for s in final], "bearing_deg": [round(math.degrees(rim_th[s]) % 360.0, 3) for s in final]},
        "brackets": len(brackets),
        "members": per_member,
    }


# --- the picture: floors, glass, terraces, the roof garden and climbers -------------------------
SLAB, GLASS, SHOP, DOOR, GREEN = (238, 233, 222), (204, 216, 216), (188, 204, 206), (92, 84, 74), (128, 150, 98)
FRAME = (150, 118, 84)
LEAVES = [(75, 104, 58), (93, 124, 66), (61, 88, 52), (111, 136, 74), (85, 112, 50), (129, 146, 84)]  # climbers, jittered (red kept odd)
SHRUBS = [(70, 98, 54), (86, 118, 62), (102, 130, 70), (64, 92, 60), (118, 140, 80)]  # shrubs on terraces and the roof, exact (red even)
FLOWERS = [(226, 196, 92), (214, 120, 96), (236, 226, 214), (184, 132, 170)]
CLEAR_M = 0.03  # no leaf comes nearer than this to a slab, the glass or the ground


class _Solid:
    """The building's solid parts for the planting: the rooms inside the glass (the footprint) up to the
    roof, every slab from its underside to its finished top, and the ground."""

    def __init__(self, spec, floors):
        a, b = (float(v) for v in spec["footprint"]["axes_m"])
        self.a, self.b, self.p = a, b, float(spec["footprint"]["squareness"])
        self.roof = float(spec["roof_z_m"])
        self.slab_t = float(spec.get("slab_m", SLAB_M))
        self.th = np.linspace(0.0, 2.0 * math.pi, 720, endpoint=False)
        self.levels = [f["z_m"] for f in floors]
        self.out_r = []
        for f in floors:
            o = np.array(f["outline_m"])
            ang = np.mod(np.arctan2(o[:, 1], o[:, 0]), 2 * math.pi)
            k = np.argsort(ang)
            self.out_r.append((ang[k], np.hypot(o[:, 0], o[:, 1])[k]))

    def footprint(self, th):
        return _superellipse(self.a, self.b, self.p, th)

    def outline(self, k, th):
        ang, rr = self.out_r[k]
        return np.interp(np.mod(th, 2 * math.pi), ang, rr, period=2 * math.pi)

    def clear(self, pts) -> bool:
        """True when every point keeps CLEAR_M from the ground, the rooms and every slab."""
        q = np.asarray(pts, dtype=float)
        x, y, z = q[:, 0], q[:, 1], q[:, 2]
        if np.any(z < CLEAR_M):
            return False
        th, rho = np.arctan2(y, x), np.hypot(x, y)
        if np.any((z < self.roof + CLEAR_M) & (rho < self.footprint(th) + CLEAR_M)):
            return False
        for k, zk in enumerate(self.levels):
            band = (z > zk - self.slab_t - CLEAR_M) & (z < zk + CLEAR_M)
            if np.any(band & (rho < self.outline(k, th) + CLEAR_M)):
                return False
        return True

    def over(self, k, pts, inset: float = 0.05) -> bool:
        """True when every point stands over slab k (inside its edge by `inset`), above its finished top."""
        q = np.asarray(pts, dtype=float)
        th, rho = np.arctan2(q[:, 1], q[:, 0]), np.hypot(q[:, 0], q[:, 1])
        top = self.levels[k + 1] - self.slab_t - CLEAR_M if k + 1 < len(self.levels) else math.inf
        return bool(np.all(rho < self.outline(k, th) - inset) and np.all(q[:, 2] > self.levels[k] + CLEAR_M) and np.all(q[:, 2] < top))


def _leaf(rng, centre, normal, size):
    """A leaf: a small diamond square to `normal`, drawn on the side `normal` points to."""
    nrm = np.asarray(normal, dtype=float)
    nrm = nrm / np.linalg.norm(nrm)
    u = np.cross(nrm, rng.normal(0, 1, 3))
    u /= np.linalg.norm(u)
    v = np.cross(nrm, u)
    c = np.asarray(centre, dtype=float)
    return [tuple(c - u * size * 0.5), tuple(c - v * size * 0.3), tuple(c + u * size * 0.5), tuple(c + v * size * 0.3)]


def preview_faces(spec: dict, members, report) -> list:
    """Slabs, glass, shopfronts and doors, the roof garden, shrubs on the terraces and climbers up the
    strips, as (corners, rgb) faces. No leaf or flower comes within CLEAR_M of the ground, the glass
    (and the rooms behind it) or a slab, and a shrub stays over the terrace or roof it grows on."""
    faces = []
    floors = report["floors"]
    levels = [f["z_m"] for f in floors]
    slab_t = float(spec.get("slab_m", SLAB_M))
    a, b = (float(v) for v in spec["footprint"]["axes_m"])
    p = float(spec["footprint"]["squareness"])
    solid = _Solid(spec, floors)

    def ring_faces(outer, inner, z, t, tone, top_tone=None):
        n, m = len(outer), len(inner)
        out = []
        ang_o = np.arctan2(outer[:, 1], outer[:, 0])
        ang_i = np.arctan2(inner[:, 1], inner[:, 0])
        for k in range(n):
            k2 = (k + 1) % n
            j = int(np.argmin(np.abs((ang_i - ang_o[k] + math.pi) % (2 * math.pi) - math.pi)))
            j2 = int(np.argmin(np.abs((ang_i - ang_o[k2] + math.pi) % (2 * math.pi) - math.pi)))
            o1, o2, i1, i2 = outer[k], outer[k2], inner[j], inner[j2]
            out.append(([(o1[0], o1[1], z), (o2[0], o2[1], z), (i2[0], i2[1], z), (i1[0], i1[1], z)], top_tone or tone))
            out.append(([(i1[0], i1[1], z - t), (i2[0], i2[1], z - t), (o2[0], o2[1], z - t), (o1[0], o1[1], z - t)], tuple(int(v * 0.8) for v in tone)))
            out.append(([(o1[0], o1[1], z - t), (o2[0], o2[1], z - t), (o2[0], o2[1], z), (o1[0], o1[1], z)], tone))
        for j in range(m):
            j2 = (j + 1) % m
            i1, i2 = inner[j], inner[j2]
            out.append(([(i2[0], i2[1], z - t), (i1[0], i1[1], z - t), (i1[0], i1[1], z), (i2[0], i2[1], z)], tone))
        return out

    for f in floors:
        outer = np.array(f["outline_m"])[::4]
        court = np.array(f["court_m"])[::2]
        faces += ring_faces(outer, court, f["z_m"], slab_t, SLAB, GREEN if f["roof"] else None)
    # glass: the flats' line at the footprint, storey by storey, with a timber mullion every 1.8 m or so;
    # round the court the same; shopfronts below
    th = np.linspace(0, 2 * math.pi, 240, endpoint=False)
    fp = _superellipse(a, b, p, th)
    gl = np.stack([fp * np.cos(th), fp * np.sin(th)], 1)
    seg = np.linalg.norm(np.roll(gl, -1, 0) - gl, axis=1)
    run = np.concatenate([[0.0], np.cumsum(seg)])
    mull = sorted(set(int(np.searchsorted(run, x)) % len(gl) for x in np.arange(0.0, run[-1] - 0.9, 1.8)))
    doors = [(math.radians(d["bearing_deg"]), d["width_m"]) for d in report["doors"]]
    for k, z in enumerate(levels[:-1]):
        top = levels[k + 1] - slab_t
        court = np.array(floors[k]["court_m"])[::2]
        for i in range(len(gl)):
            q, r = gl[i], gl[(i + 1) % len(gl)]
            faces.append(([(q[0], q[1], z), (r[0], r[1], z), (r[0], r[1], top), (q[0], q[1], top)], GLASS))
        for i in mull:
            q = gl[i]
            out = q / np.linalg.norm(q)
            side = np.array([-out[1], out[0]]) * 0.05
            c = q + out * 0.02
            faces.append(([(c[0] - side[0], c[1] - side[1], z), (c[0] + side[0], c[1] + side[1], z), (c[0] + side[0], c[1] + side[1], top), (c[0] - side[0], c[1] - side[1], top)], FRAME))
        for i in range(len(court)):
            q, r = court[i] * 0.97, court[(i + 1) % len(court)] * 0.97
            faces.append(([(r[0], r[1], z), (q[0], q[1], z), (q[0], q[1], top), (r[0], r[1], top)], GLASS))
    shop = _superellipse(a, b, p, th) - 0.4
    sh = np.stack([shop * np.cos(th), shop * np.sin(th)], 1)
    for i in range(len(sh)):
        q, r = sh[i], sh[(i + 1) % len(sh)]
        mid = math.atan2((q[1] + r[1]) / 2, (q[0] + r[0]) / 2)
        tone = SHOP
        for d, w in doors:
            if abs((mid - d + math.pi) % (2 * math.pi) - math.pi) * float(shop[i]) < w / 2.0:
                tone = DOOR
        faces.append(([(q[0], q[1], 0.0), (r[0], r[1], 0.0), (r[0], r[1], levels[0] - slab_t), (q[0], q[1], levels[0] - slab_t)], tone))

    rng = np.random.default_rng(int(spec.get("seed", 1)) + 101)
    # shrubs: in the terraces' bays, deeper bays fuller; and in clumps on the roof garden
    budget_s = int(spec.get("preview_shrub_leaves", 2400))
    shrub_leaves = 0
    clumps = []
    for k, f in enumerate(floors):
        ths = np.linspace(0, 2 * math.pi, 240, endpoint=False)
        reach = solid.outline(k, ths) - solid.footprint(ths)
        for i in range(0, 240, 3):
            if f["roof"]:
                if rng.random() < 0.18:
                    clumps.append((k, ths[i] + rng.normal(0, 0.01), rng.uniform(0.25, 0.85)))
            elif reach[i] > 1.2 and rng.random() < 0.2 + 0.12 * reach[i]:
                clumps.append((k, ths[i] + rng.normal(0, 0.01), rng.uniform(0.35, 0.8)))
    order = rng.permutation(len(clumps))
    for idx in order:
        if shrub_leaves >= budget_s:
            break
        k, t, where = clumps[idx]
        z0 = levels[k]
        fpr, outr = float(solid.footprint(t)), float(solid.outline(k, t))
        if floors[k]["roof"]:
            court_r = float(np.max(np.hypot(*np.array(floors[k]["court_m"]).T)))
            lo_r = court_r + 0.6
        else:
            lo_r = fpr + 0.35
        rad = rng.uniform(0.3, 0.6)
        rc = lo_r + rad + where * max(outr - 0.1 - rad - (lo_r + rad), 0.0)
        if rc + rad > outr - 0.08:
            continue
        cx, cy = rc * math.cos(t), rc * math.sin(t)
        hgt = rng.uniform(0.35, 1.0) * (0.8 if floors[k]["roof"] else 1.0)
        for _ in range(int(60 * rad)):
            d = rng.normal(0, 1, 3)
            d[2] = abs(d[2])
            d /= np.linalg.norm(d)
            cpt = np.array([cx, cy, z0 + 0.12]) + d * np.array([rad, rad, hgt]) * rng.uniform(0.55, 1.0)
            leaf = _leaf(rng, cpt, d + rng.normal(0, 0.4, 3), rng.uniform(0.18, 0.32))
            if not (solid.clear(leaf) and solid.over(k, leaf)):
                continue
            if rng.random() < 0.08:
                tone = FLOWERS[int(rng.integers(len(FLOWERS)))]
            else:
                tone = SHRUBS[int(rng.integers(len(SHRUBS)))]
            faces.append((leaf, tone))
            shrub_leaves += 1
    # climbers: from beds at the trunks' feet, up the strips, thinning as they rise; some strips bare
    budget = int(spec.get("preview_leaves", 4200))
    leaves = 0
    for m in members:
        if ".s." not in m.id or ".s.cw.c" in m.id:
            continue
        r = rng.random()
        vigour = 0.0 if r < 0.3 else (rng.uniform(0.3, 0.8) if r < 0.8 else rng.uniform(1.1, 1.6))
        if not vigour:
            continue
        reach = rng.uniform(7.0, 19.0)
        for st in m.path.stations(0.2):
            z = st.point[2]
            if z > reach + rng.normal(0, 1.2):
                break
            density = vigour * (math.exp(-z / 9.0) + 0.1)
            for _ in range(rng.poisson(density * 2.2)):
                if leaves >= budget:
                    break
                outward = -np.array(st.depth_axis)
                c = np.array(st.point) + rng.normal(0, 0.1, 3) + outward * 0.08
                leaf = _leaf(rng, c, outward + rng.normal(0, 0.6, 3), rng.uniform(0.22, 0.4))
                if not solid.clear(leaf):
                    continue
                tone = np.clip(np.array(LEAVES[int(rng.integers(len(LEAVES)))]) + rng.normal(0, 8, 3), 0, 255).astype(int)
                tone[0] |= 1  # odd red: a climber's, never a shrub's
                if tone[1] <= tone[0] + 4 or tone[1] <= tone[2] + 4:
                    tone[1] = max(tone[0], tone[2]) + 6
                faces.append((leaf, tuple(int(v) for v in tone)))
                leaves += 1
    return faces


if __name__ == "__main__":
    import json
    import sys

    with open(sys.argv[1], encoding="utf-8") as fh:
        _, _, rep = build_banyan(json.load(fh))
    rep.pop("members")
    for f in rep["floors"]:
        for key in ("outline_m", "court_m", "beam_m"):
            f.pop(key)
    rep.pop("ends")
    print(json.dumps(rep, indent=1, default=str))
