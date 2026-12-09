"""The CLT block: a calm block of flats in cross-laminated timber, wearing a Bower facade of bent timber.

Two things, drawn differently.

The block is plain and honest: CLT wall panels on a module with their joints showing, slab edges
at every floor, shopfronts on the ground storey and a top floor set back behind a roof terrace.
Its finish (pale limewash, warm honey larch, natural CLT or timber weathered silver-grey) and its window
rhythm (upright punched windows, long low ones, or each flat its own irregular plan) come with its
character. Windows are planned flat by flat, each flat's plan held up the stack, and then fitted
round the timber: where a strip stands in front of the wall, that bay is solid CLT, and a window
in the way slides along its flat, narrows, or is left out, so a person in a flat looks out past a
tree, not through a grille. By default the party walls stand behind the trees. It is not timber
members: preview_faces draws it, and the report lists every wall panel (face, storey, width,
height, openings) so that it can be costed.

The facade is members, and every piece of it has a job. Trees of bent strips stand on the
pavement in front of the piers between shop bays, planted at their feet. Each side of a tree is a
cup of nested branches of one to three strips. The outermost branch peels off lowest, sweeps
furthest out and climbs highest; each branch inside it peels higher, reaches less far and ends
lower, inside the one outside it, so a tree is a vase of sweeps with plain wall above its trunk,
never a column of uprights. Every strip is one continuous curve: it leaves its trunk gradually
(its lean grows from nothing, so strips branch and never butt), turns most near its fork,
straightens toward its tip with a slow waver of its own, and arrives at its rail from below at a
slant, housed there. Nothing runs straight for longer than about a storey and nothing turns
through an elbow. Between two trees the outermost branches reach past the middle of the gap, so
the crowns knit: they cross once or twice high up, in flush laps at 28 degrees or more. A strip
that finds no room to branch inside the strips outside it is not grown, and the report says so
(strips_not_grown).

The trees thin hard as they climb: inner branches end on the middle floors, the outermost a
storey or two from the top, each on a short rail that holds a balcony or a planter at its tip. A
tree at a corner keeps its tips out past the turn and ends below the parapet: nothing wraps a
corner, and no tree ends in a cap, a ring or a cluster of uprights. The plants make the canopy,
not the timber.

How the trees grow is the block's character (CHARACTERS): "espalier", a few big trees on warm
larch whose crowns knit where they meet; "quiet", one or two trees and some balconies on a silver-grey
weathered wall, nothing crossing; "climbing_frame", smaller trees closer together on limewash whose
strips, above their forks, ease toward a swaying field in both hands and cross into a light
lattice (strips of one hand never cross, strips of the two hands always cross well, 28 degrees or
more).

Rails run only where branches end, centred on their heads: long enough to hold a balcony (a deck
from the slab edge to the rail, reached by a door in the plain wall between trees) or a planter
hung on the rail. Every balcony has a door behind it; one that would not gives up its deck and
keeps its planter. No rail turns a corner. Steel ties hold the facade back to the CLT at every
slab edge (see TIE): at a rail's ends and along it, and on single strips where no rail runs.
Every end lands on something: a foot on its footing, a head housed into a rail, the top rail or
the ledger, a rail's end on a tie.

The pergola is off unless a spec asks for it ("pergola": true), and then it is only where a
terrace is behind the facade: the outermost branches there bend back over the parapet and run
nearly level at about 2.35 m over the terrace, well under the top floor's roof, to a ledger on
the top floor's wall above its doors, and carry wisteria. Otherwise nothing stands above the
parapet.

Where crossings would be shallow, strips would run too close, or a strip would leave the end of
the facade, the strip that gives way is stopped at the highest rail below the trouble (seeded,
so a seed changes which). That is how the lattice is kept makeable (strips_left_out).

Planting (drawn by preview_faces, so the picture and the web scene show it): each tree carries
its own climber (ivy, wisteria, climbing hydrangea, a vine or clematis, neighbours different),
thick at the foot and thinning as it climbs, each strip planted to its own height so that some
upper timber stays bare; climbers also climb from every planter, trailing plants hang from the
troughs, shrubs stand in the beds at the trunks' feet, a pergola is covered, and the roof and
terrace have shrubs. No leaf grows inside the building (LEAF_CLEAR_M).

Members ("primary" unless said)
    <id>.s.cw.b<B>q<QQ>    a strip of bundle B that leans toward the facade's far end as it climbs, family "rib"
    <id>.s.ccw.b<B>q<QQ>   a strip that leans back toward its start
    <id>.ring.f<K><a>      a rail at the edge of slab K (K = 1 is the first floor), family "ring"
    <id>.ring.top<a>       the top rail, at the parapet, where strips stop at the top
    <id>.ring.ledger<face> the pergola's ledger on the top floor's wall
    <id>.tie.<level>.<NN>  a steel arm from a slab edge to a rail or a strip, "secondary", family "tie"
Strips and rails lie in the facade surface with their depth square to it (toward the building)
and all have one depth, so every crossing is a flush cross lap in one layer. Strips of a bundle
share the bundle's foot node (they are glued side by side up to where they part: "bundle"
joints, made here), a strip's head shares a node with the rail it stops on (housing), and a tie
shares a node with what it holds.

The facade surface. u runs along the street faces in order (south, east, north, west round the
block, as many as `facade_faces` names, the first from its left-hand corner seen from the
street), round a rounded corner between faces; v is height. On a face the surface is a plane
standing d off the CLT, at a corner a quarter cylinder; over the terrace the pergola continues it,
bending back (radius PERGOLA bend) and then running level to the ledger. Every piece is
developable and u, v measure true lengths on it, so the strips are designed flat in (u, v) and
mapped on: their angles and bends in the plane are their angles and bends in the surface.

Parameters (spec, also design/clt_C.json)
    id                   no dots
    footprint_m          [length along x, depth along y], centred on centre_m
    ground_storey_m      the shop storey, ground to first floor
    storey_m, storeys    the storeys of flats above it; the last floor level is the top floor (or the roof)
    top_floor            {"setback_m", "height_m", "faces"} or null: set back from those faces behind a terrace
    facade_faces         the faces that wear the facade, in order round the block (one to three)
    facade_ends_m        how far in from the free ends of those faces the lattice stops [start, end]
    standoff_m           clear gap from the CLT face to the inner face of the timber
    bundles              the trees: [{"u_m": metres along the facade, or "corner", "strips": count}, ...]
    climb_m              how high the lattice climbs (null: to the parapet and, with a pergola, over it)
    pergola              true or false (default false)
    flats_m              {face: [party wall positions along the face]}; a face not given is split at its trees
    seed                 a whole number: lattice, rails, windows and plants all follow it
    character            "espalier" (the default), "climbing_frame" or "quiet": sets the keys below
    crown, reach, lean_top_deg, density, balconies, wall, windows, climbers
                         a character's settings, any of which a spec may override (see CHARACTERS)
    sections_m, joints   optional overrides of the defaults below

Pure Python (no bpy). Sections, ties and the plant numbers are provisional concept values: this
sets out a makeable geometry, it is not a structural or horticultural check.
"""
from __future__ import annotations

import json
import math
import random
from collections import defaultdict

from .bending import bends
from .envelope import spline
from .joints import Cut, Joint, find_joints
from .member import Member
from .topology import DesignError

# Provisional concept values, not engineered sizes or a supplier's limits.
SECTIONS_M = {"rib": [0.08, 0.2], "ring": [0.1, 0.2], "tie": [0.06, 0.06]}  # width (in the surface), depth (square to it)
JOINTS = {"lap_order": ["ring", "hoop", "cw", "ccw"], "lap_clearance_m": 0.003, "housing_depth_m": 0.05, "max_piece_length_m": 12.0, "cut_meshes": "none"}
LIMITS = {"through_depth_m": 1.5, "through_width_m": 2.0, "twist_deg_per_m": 30.0, "crossing_deg": 20.0}  # what a strip must meet
TIE = "galvanised steel arm, 60 x 60 x 5 square hollow section, bolted to a plate on the CLT slab edge and through-bolted to a forked bracket on the timber's inner face"
LEDGER = "glulam ledger bolted along the top floor's wall above its door heads"
# The pergola bends back over the parapet and runs level at about 2.35 m over the terrace, a little
# above head height and well under the top floor's roof: where its bend starts above the terrace
# floor, its radius and ramp, its gap to the top floor's wall.
PERGOLA = {"rise_m": 0.45, "bend_radius_m": 1.6, "ramp_m": 0.6, "ledger_gap_m": 0.12}
PERGOLA_MAX_M = 2.9  # no pergola timber stands higher than this over the terrace
TOP_DOOR_HEAD_M = 2.1  # the top floor's doors and windows stop here over the terrace, under the ledger
DEFAULTS = {
    "centre_m": [0.0, 0.0], "ground_storey_m": 4.5, "storey_m": 3.2, "storeys": 6,
    "top_floor": {"setback_m": 3.0, "height_m": 3.2}, "facade_faces": ["south", "east"], "facade_ends_m": [3.4, 3.4],
    "standoff_m": 1.4, "climb_m": None, "pergola": False, "flats_m": {}, "seed": 1, "character": "espalier",
}

# A block's character: how its trees grow and what the block behind them looks like. A spec names
# one and may override any of its keys (density, balconies, wall, windows, climbers).
#   crown        "fan": each side of a tree is a cup of nested sweeps on its own side, and only the
#                outermost branches reach across to knit with the next tree's; "weave": above their
#                forks the strips ease toward a swaying field, both hands, and cross into a light lattice
#   reach        how far a tree spreads, as a share of the room to the next tree (toward a free end,
#                and in a weave everywhere)
#   lean_top_deg in a weave, the swaying field's mean lean and how far it sways either side
#   density      {"low": scales every bundle's strip count, "high": share of each side's strips in its
#                outermost branch, which climbs highest (one or two strips)}
#   balconies    the chance a branch's rail holds a balcony rather than a planter (first floors, top floors)
#   wall         the CLT's finish, a key of WALLS
#   windows      "punched" (upright windows, narrow doors), "wide" (long low windows, sliding doors) or
#                "mixed" (each flat its own calm, irregular plan)
#   climbers     the climbers the bundles are planted with, in turn along the facade (keys of CLIMBERS)
CHARACTERS = {
    "espalier": {"crown": "fan", "reach": [0.5, 0.65], "lean_top_deg": [12.0, 2.5], "density": {"low": 0.8, "high": 0.12},
                 "balconies": [0.85, 0.6], "wall": "larch", "windows": "punched", "climbers": ["ivy", "wisteria", "hydrangea", "vine"]},
    "climbing_frame": {"crown": "weave", "reach": [0.8, 1.0], "lean_top_deg": [17.0, 4.0], "density": {"low": 0.7, "high": 0.3},
                       "balconies": [0.9, 0.7], "wall": "limewash", "windows": "wide", "climbers": ["vine", "clematis", "hydrangea", "ivy"]},
    "quiet": {"crown": "fan", "reach": [0.45, 0.6], "lean_top_deg": [8.0, 2.0], "density": {"low": 0.75, "high": 0.15},
              "balconies": [0.7, 0.4], "wall": "silvered", "windows": "wide", "climbers": ["wisteria", "ivy", "hydrangea"]},
}

GAP_M = 0.01  # between strips side by side in a bundle
CORNER = {"radius_m": 1.65, "ramp_m": 0.9}  # the facade turns a corner at this radius, its bend growing and dying over the ramp at each end
SPARE_M = 0.06  # the facade surface stands this much further out than the standoff needs
DV = 0.05  # height step the strips are designed on
SPACING_M = 0.3  # how far apart the points a strip or rail is drawn through are
AIM_DEG = 28.0  # crossings are designed to this, a margin over LIMITS["crossing_deg"]
NEAR_M = 0.03  # strips that do not cross keep their centres a strip width and this apart
HEAD_CLEAR_M = 0.3  # a strip stops on a rail at least this far along it from any other strip
END_CLEAR_M = 0.45  # a rail ends at least this far from any strip, so the tie at its end has room
LEAN_CAP_DEG = 62.0
MATE_M = 0.36  # strips of one branch stand this far apart once turned up
BRANCHES_PER_SIDE = 3  # a tree's side has at most this many branches besides its leaders: fewer and bolder
BRANCH_GAP_M = 1.5  # and branches at least this, so a rail can end between them and a window sits between them
RAMP_PER_RAD = 3.4  # metres of climb a strip's peel takes per radian of its greatest lean: a crisp fork
WAVER_DEG = (6.0, 9.0)  # how much a branch wavers from side to side as it climbs, so no long strip runs straight
EASY_SLANT = 0.42  # a branch is set to end where its tip lies about this far out per metre it climbs past its fork
REACH_MAX_M = 6.0  # toward a free end of the facade a tree reaches no further than this
NO_ROOM = "no room to branch inside the strips outside it"
SLANT = math.radians(12.0)  # every strip arrives at its rail at least this far off upright, from below at a slant
MIN_PEEL = math.radians(20.0)  # every strip peels off its trunk at least this much, so none climbs as a straight rod
CONVERGE = 1.25  # how a branch eases from its peel toward its tip: most of its turn near the fork, straightening toward the tip
TIE_SPACING_M = 2.4
FACE_ORDER = ("south", "east", "north", "west")


# ---- the block ------------------------------------------------------------------------------


class _Face:
    """One CLT wall face: its left-hand corner seen from outside, the way along it, its outward normal, its length."""

    def __init__(self, name, corner, e, n, length):
        self.name, self.corner, self.e, self.n, self.length = name, corner, e, n, length

    def at(self, s, z, out=0.0):
        return (self.corner[0] + self.e[0] * s + self.n[0] * out, self.corner[1] + self.e[1] * s + self.n[1] * out, z)


class _Block:
    """The CLT block's dimensions and levels."""

    def __init__(self, spec):
        self.hx, self.hy = float(spec["footprint_m"][0]) / 2.0, float(spec["footprint_m"][1]) / 2.0
        cx, cy = (float(c) for c in spec["centre_m"])
        self.centre = (cx, cy)
        self.ground = float(spec["ground_storey_m"])
        self.storey = float(spec["storey_m"])
        self.floors = [self.ground + k * self.storey for k in range(int(spec["storeys"]) + 1)]  # the last is the top floor's level
        self.terrace = self.floors[-1]
        top = spec.get("top_floor")
        self.setback = float(top["setback_m"]) if top else 0.0
        self.top_height = float(top["height_m"]) if top else 0.0
        self.roof = self.terrace + self.top_height
        self.setback_faces = tuple(top.get("faces", spec["facade_faces"])) if top else ()
        hx, hy = self.hx, self.hy
        self.faces = {
            "south": _Face("south", (cx - hx, cy - hy), (1.0, 0.0), (0.0, -1.0), 2 * hx),
            "east": _Face("east", (cx + hx, cy - hy), (0.0, 1.0), (1.0, 0.0), 2 * hy),
            "north": _Face("north", (cx + hx, cy + hy), (-1.0, 0.0), (0.0, 1.0), 2 * hx),
            "west": _Face("west", (cx - hx, cy + hy), (0.0, -1.0), (-1.0, 0.0), 2 * hy),
        }

    def top_box(self):
        """The set-back top floor in plan: (x0, x1, y0, y1)."""
        cx, cy = self.centre
        x0, x1, y0, y1 = cx - self.hx, cx + self.hx, cy - self.hy, cy + self.hy
        sb = self.setback
        return (x0 + sb * ("west" in self.setback_faces), x1 - sb * ("east" in self.setback_faces), y0 + sb * ("south" in self.setback_faces), y1 - sb * ("north" in self.setback_faces))

    def inside(self, q, margin=0.0):
        """Whether a point is inside the building's solid (the block up to its terrace, the top floor up
        to its roof, each with its floor or roof finish), with margin to spare."""
        cx, cy = self.centre
        x, y, z = q
        if abs(x - cx) < self.hx + margin and abs(y - cy) < self.hy + margin and -margin < z < self.terrace + 0.05 + margin:
            return True
        x0, x1, y0, y1 = self.top_box()
        top = self.roof + 0.05 if self.top_height > 0 else self.terrace + 0.05
        return x0 - margin < x < x1 + margin and y0 - margin < y < y1 + margin and -margin < z < top + margin

    def outside_distance(self, x, y):
        """How far a plan point is outside the block's footprint (0 inside)."""
        cx, cy = self.centre
        dx, dy = max(abs(x - cx) - self.hx, 0.0), max(abs(y - cy) - self.hy, 0.0)
        return math.hypot(dx, dy)


# ---- the facade surface -----------------------------------------------------------------------


class _Piece:
    def __init__(self, kind, u0, u1, face, **kw):
        self.kind, self.u0, self.u1, self.face = kind, u0, u1, face
        self.__dict__.update(kw)


def _corner_table(radius: float, ramp: float, step: float = 0.01):
    """A quarter turn whose bend grows evenly from nothing, holds at `radius` and dies away again, in plan.

    A spline cannot follow a straight line running into a circle: the bend would have to start at
    once. Along this curve it starts from nothing, so the rails and strips drawn round it follow it.
    Returns points (x along the first face, y in toward the block, from the curve's start), the
    heading at each, the curve's length, and its end point.
    """
    arc = math.pi / 2.0 * radius - ramp
    length = 2.0 * ramp + arc
    n = int(math.ceil(length / step))
    xs, ys, hs = [0.0], [0.0], [0.0]
    x = y = h = 0.0
    for k in range(n):
        s = (k + 0.5) * length / n
        bend = (s / ramp if s < ramp else 1.0 if s < ramp + arc else (length - s) / ramp) / radius
        dh = bend * length / n
        x += math.cos(h + dh / 2.0) * length / n
        y += math.sin(h + dh / 2.0) * length / n
        h += dh
        xs.append(x)
        ys.append(y)
        hs.append(h)
    return xs, ys, hs, length


class _Facade:
    """The surface the lattice lies in: S(u, v) and its outward normal, with the pergola over the terrace."""

    def __init__(self, block: _Block, names, d: float, vb: float, rp: float, ledger_inward: float):
        self.d, self.vb, self.rp = d, vb, rp
        self.pieces = []
        xs, ys, hs, clen = _corner_table(CORNER["radius_m"], CORNER["ramp_m"])
        reach = xs[-1]  # how far before the offset faces' meeting point the turn starts, and after it ends
        self.corner_reach = reach
        u = 0.0
        for i, name in enumerate(names):
            f = block.faces[name]
            s0 = reach - d if i > 0 else 0.0
            s1 = f.length + d - reach if i < len(names) - 1 else f.length
            self.pieces.append(_Piece("line", u, u + s1 - s0, f, s0=s0))
            u += s1 - s0
            if i < len(names) - 1:
                start = (f.corner[0] + f.e[0] * s1 + f.n[0] * d, f.corner[1] + f.e[1] * s1 + f.n[1] * d)
                self.pieces.append(_Piece("curve", u, u + clen, f, start=start, table=(xs, ys, hs), clen=clen, end_corner=(f.corner[0] + f.e[0] * f.length, f.corner[1] + f.e[1] * f.length)))
                u += clen
        self.length = u
        # over the parapet the surface bends back as gradually as it turns a corner, then runs level to the ledger
        self.bend = _corner_table(rp, PERGOLA["ramp_m"])
        self.arc_len = self.bend[3]
        self.bend_rise, self.bend_in = self.bend[0][-1], self.bend[1][-1]
        self.v_ledger = vb + self.arc_len + (ledger_inward - self.bend_in)

    def _bend(self, t: float):
        """(rise, inward, heading from upright) at a distance t round the pergola's bend."""
        xs, ys, hs, length = self.bend
        if t >= length:
            return self.bend_rise, self.bend_in + (t - length), math.pi / 2.0
        f = t / length * (len(xs) - 1)
        k = min(int(f), len(xs) - 2)
        g = f - k
        return xs[k] + (xs[k + 1] - xs[k]) * g, ys[k] + (ys[k + 1] - ys[k]) * g, hs[k] + (hs[k + 1] - hs[k]) * g

    def _curve(self, p: _Piece, u: float):
        """Plan point, outward normal and direction along u, on a corner piece."""
        xs, ys, hs = p.table
        t = min(max((u - p.u0) / p.clen, 0.0), 1.0) * (len(xs) - 1)
        k = min(int(t), len(xs) - 2)
        f = t - k
        x, y, h = xs[k] + (xs[k + 1] - xs[k]) * f, ys[k] + (ys[k + 1] - ys[k]) * f, hs[k] + (hs[k + 1] - hs[k]) * f
        e, m = p.face.e, (-p.face.n[0], -p.face.n[1])  # along the first face, and in toward the block
        point = (p.start[0] + e[0] * x + m[0] * y, p.start[1] + e[1] * x + m[1] * y)
        along = (e[0] * math.cos(h) + m[0] * math.sin(h), e[1] * math.cos(h) + m[1] * math.sin(h))
        return point, (along[1] * (e[0] * m[1] - e[1] * m[0]), -along[0] * (e[0] * m[1] - e[1] * m[0])), along

    def piece(self, u: float) -> _Piece:
        for p in self.pieces:
            if u <= p.u1:
                return p
        return self.pieces[-1]

    def base(self, u: float):
        """Plan point of the surface at u, its outward normal and its direction along u."""
        p = self.piece(u)
        f = p.face
        if p.kind == "line":
            s = p.s0 + (u - p.u0)
            return (f.corner[0] + f.e[0] * s + f.n[0] * self.d, f.corner[1] + f.e[1] * s + f.n[1] * self.d), f.n, f.e
        return self._curve(p, u)

    def frame(self, u: float, v: float):
        """The surface point at (u, v) and its outward unit normal."""
        (bx, by), o, _ = self.base(u)
        if v <= self.vb or self.piece(u).kind != "line":
            return (bx, by, v), (o[0], o[1], 0.0)
        rise, inward, a = self._bend(v - self.vb)
        normal = (o[0] * math.cos(a), o[1] * math.cos(a), math.sin(a))
        return (bx - o[0] * inward, by - o[1] * inward, self.vb + rise), normal

    def along_v(self, u: float, v: float):
        """The surface's direction of increasing v at (u, v)."""
        (_, _), o, _ = self.base(u)
        if v <= self.vb or self.piece(u).kind != "line":
            return (0.0, 0.0, 1.0)
        a = self._bend(v - self.vb)[2]
        return (-o[0] * math.sin(a), -o[1] * math.sin(a), math.cos(a))

    def wall(self, u: float, z: float):
        """The point on the CLT behind facade station u, at height z: square behind on a face, in along the normal at a corner."""
        p = self.piece(u)
        f = p.face
        if p.kind == "line":
            return f.at(p.s0 + (u - p.u0), z)
        (x, y), o, _ = self._curve(p, u)
        c = p.end_corner  # the CLT corner; its two faces are the lines through it along e and along n
        t_ = 0.0
        for a in (f.n, f.e):  # a CLT face is the line where (point - corner) . a = 0; the ray enters the CLT past both
            along = o[0] * a[0] + o[1] * a[1]
            if along > 1e-9:
                t_ = max(t_, ((x - c[0]) * a[0] + (y - c[1]) * a[1]) / along)
        return (x - o[0] * t_, y - o[1] * t_, z)

    def corner_gap(self) -> float:
        """The nearest the surface comes to a CLT corner, in plan."""
        gap = math.inf
        for p in self.pieces:
            if p.kind == "curve":
                c = p.end_corner
                for k in range(201):
                    (x, y), _, _ = self._curve(p, p.u0 + p.clen * k / 200)
                    gap = min(gap, math.hypot(x - c[0], y - c[1]))
        return gap

    def on_face(self, u: float):
        """(face name, distance along it) of the CLT behind u, or (None, None) at a corner."""
        p = self.piece(u)
        return (p.face.name, p.s0 + (u - p.u0)) if p.kind == "line" else (None, None)

    def u_of(self, name: str, s: float):
        """The facade station in front of a point along a face, or None if the facade does not run there."""
        for p in self.pieces:
            if p.kind == "line" and p.face.name == name and p.s0 - 1e-9 <= s <= p.s0 + (p.u1 - p.u0) + 1e-9:
                return p.u0 + s - p.s0
        return None


# ---- the spec -----------------------------------------------------------------------------------


def _merged(defaults: dict, given) -> dict:
    out = {k: (list(v) if isinstance(v, list) else dict(v) if isinstance(v, dict) else v) for k, v in defaults.items()}
    out.update(given or {})
    return out


def _spec(spec: dict) -> dict:
    """The spec with defaults filled in, checked."""
    s = _merged(DEFAULTS, spec)
    sid = s.get("id", "")
    if not isinstance(sid, str) or not sid or "." in sid:
        raise DesignError(f"clt_block id {sid!r} must be a name with no dots")
    if s["character"] not in CHARACTERS:
        raise DesignError(f"{sid}: character must be one of {', '.join(CHARACTERS)}, not {s['character']!r}")
    char = CHARACTERS[s["character"]]
    for key, value in char.items():
        if key == "density":
            s["density"] = _merged(value, spec.get("density"))
        elif spec.get(key) is None:
            s[key] = list(value) if isinstance(value, list) else value
    if s["wall"] not in WALLS:
        raise DesignError(f"{sid}: wall must be one of {', '.join(WALLS)}, not {s['wall']!r}")
    if s["windows"] not in ("punched", "wide", "mixed"):
        raise DesignError(f"{sid}: windows must be punched, wide or mixed, not {s['windows']!r}")
    if not s["climbers"] or any(c not in CLIMBERS for c in s["climbers"]):
        raise DesignError(f"{sid}: climbers must be some of {', '.join(CLIMBERS)}, not {s['climbers']!r}")
    fp = s.get("footprint_m")
    if not fp or len(fp) != 2 or min(float(x) for x in fp) < 8.0:
        raise DesignError(f"{sid}: footprint_m must be two lengths of at least 8 m, not {fp}")
    if not isinstance(s["storeys"], int) or not 1 <= s["storeys"] <= 14:
        raise DesignError(f"{sid}: storeys must be a whole number from 1 to 14, not {s['storeys']}")
    if not 3.5 <= float(s["ground_storey_m"]) <= 6.0 or not 2.8 <= float(s["storey_m"]) <= 4.0:
        raise DesignError(f"{sid}: the shop storey must be 3.5 to 6 m and a storey of flats 2.8 to 4 m")
    faces = list(s["facade_faces"])
    if not 1 <= len(faces) <= 3 or len(set(faces)) != len(faces) or any(f not in FACE_ORDER for f in faces):
        raise DesignError(f"{sid}: facade_faces must be one to three of {FACE_ORDER}, each once, not {faces}")
    start = FACE_ORDER.index(faces[0])
    if faces != [FACE_ORDER[(start + k) % 4] for k in range(len(faces))]:
        raise DesignError(f"{sid}: facade_faces must follow each other round the block ({', '.join(FACE_ORDER)}), not {faces}")
    if not 1.0 <= float(s["standoff_m"]) <= 3.0:
        raise DesignError(f"{sid}: standoff_m must be 1 to 3 m, not {s['standoff_m']}")
    if not isinstance(s["seed"], int):
        raise DesignError(f"{sid}: seed must be a whole number, not {s['seed']!r}")
    if not 0.0 <= float(s["density"]["high"]) <= 1.0 or not 0.3 <= float(s["density"]["low"]) <= 2.0:
        raise DesignError(f"{sid}: density high is a share from 0 to 1 and low a scale from 0.3 to 2, not {s['density']}")
    bundles = s.get("bundles") or []
    if not bundles:
        raise DesignError(f"{sid}: the facade needs at least one bundle")
    for b in bundles:
        n = b.get("strips")
        if not isinstance(n, int) or not 4 <= n <= 40:
            raise DesignError(f"{sid}: a bundle has 4 to 40 strips, not {n!r}")
        if not (isinstance(b.get("u_m"), (int, float)) or b.get("u_m") == "corner"):
            raise DesignError(f"{sid}: a bundle's u_m is metres along the facade or \"corner\", not {b.get('u_m')!r}")
    if s["top_floor"]:
        top = s["top_floor"]
        if not 1.5 <= float(top["setback_m"]) <= 6.0:
            raise DesignError(f"{sid}: the top floor's setback must be 1.5 to 6 m, not {top['setback_m']}")
    return s


# ---- design in the plane of the facade ------------------------------------------------------------


def _smooth(x: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    return x * x * (3.0 - 2.0 * x)


class _Strip:
    """One strip designed in (u, v): u at every DV of height from the ground up, its lean, and where it stops."""

    def __init__(self, sid, b, side, rank, q, us, th, zp, vigour):
        self.id = f"{sid}.s.{'cw' if side > 0 else 'ccw'}.b{b}q{q:02d}"
        self.bundle, self.side, self.rank, self.q = b, side, rank, q
        self.us, self.th, self.zp, self.vigour = us, th, zp, vigour
        self.v_end = None  # set by the design
        self.end = None  # "rail", "top" or "ledger"
        self.cut_by = None  # what stopped it lower than planned, if anything

    def k_end(self) -> int:
        return int(math.floor(self.v_end / DV + 1e-9))

    def u_at(self, v: float) -> float:
        k = min(int(math.floor(v / DV + 1e-9)), len(self.us) - 2)
        t = (v - k * DV) / DV
        return self.us[k] + (self.us[k + 1] - self.us[k]) * t


def _design(spec: dict) -> dict:
    """Everything about the facade that is decided in the plane: strips, rails, ties, shops. Deterministic."""
    key = json.dumps(spec, sort_keys=True)
    if key in _CACHE:
        return _CACHE[key]
    s = _spec(spec)
    sid = s["id"]
    rng = random.Random(s["seed"] * 7919 + 17)
    block = _Block(s)
    sections = _merged(SECTIONS_M, s.get("sections_m"))
    w, depth = (float(x) for x in sections["rib"])
    standoff = float(s["standoff_m"])
    d = standoff + depth / 2.0 + SPARE_M
    pitch = w + GAP_M
    has_top = bool(s["top_floor"])
    pergola = bool(s["pergola"]) and has_top and s["climb_m"] is None
    vb = block.terrace + PERGOLA["rise_m"]
    ledger_inward = d + block.setback - PERGOLA["ledger_gap_m"]
    facade = _Facade(block, s["facade_faces"], d, vb, PERGOLA["bend_radius_m"], ledger_inward)
    if pergola and ledger_inward < facade.bend_in + 0.5:
        pergola = False
    gap_at_corner = facade.corner_gap() - depth / 2.0
    if gap_at_corner < standoff - 0.05:
        raise DesignError(f"{sid}: the facade's corner comes within {gap_at_corner:.2f} m of the CLT, short of the standoff of {standoff} m")
    ends = [float(x) for x in s["facade_ends_m"]]
    u_min, u_max = ends[0], facade.length - ends[1]

    # levels: a rail at the edge of every slab of flats, and the top rail at the parapet
    slab = block.floors[:-1]
    levels = [(f"f{k + 1}", z - 0.15) for k, z in enumerate(slab)]
    top_v = block.terrace + 0.35
    climb = s["climb_m"]
    if climb is not None and float(climb) < top_v:
        levels = [(name, v) for name, v in levels if v <= float(climb)]
        if len(levels) < 2:
            raise DesignError(f"{sid}: climb_m {climb} leaves the lattice fewer than two floors to climb")
        top_name, top_v = levels[-1]
    else:
        top_name = "top"
        levels.append(("top", top_v))
    level_v = dict(levels)
    v_course = facade.v_ledger + 0.2 if pergola else top_v + 0.2
    nv = int(math.ceil(v_course / DV)) + 2

    # bundles, in order along the facade
    bundles = []
    corners = [p for p in facade.pieces if p.kind == "curve"]
    for b in s["bundles"]:
        if b["u_m"] == "corner":
            if not corners:
                raise DesignError(f"{sid}: a bundle stands at the corner, but the facade has none")
            u = (corners[0].u0 + corners[0].u1) / 2.0
        else:
            u = float(b["u_m"])
        n = max(4, int(round(b["strips"] * float(s["density"]["low"]))))
        half = (n - 1) / 2.0 * pitch
        if not u_min + half + 0.5 <= u <= u_max - half - 0.5:
            raise DesignError(f"{sid}: a bundle at u = {u:.2f} m does not stand inside the lattice, which runs {u_min:.2f} to {u_max:.2f} m")
        bundles.append({"u": u, "n": n})
    bundles.sort(key=lambda b: b["u"])
    for a, b in zip(bundles, bundles[1:]):
        if b["u"] - a["u"] < 4.0:
            raise DesignError(f"{sid}: bundles at u = {a['u']:.2f} and {b['u']:.2f} m stand closer than 4 m")

    # how a strip climbs. Every strip is one continuous sweep: it climbs with its tree, which wavers a
    # little as it climbs, peels off with its lean growing from nothing, and then eases toward the lean
    # it ends with. It turns most near its fork and straightens toward its tip, with a slow waver of its
    # own on the way, and arrives at its rail from below at a slant (SLANT or more). In a "fan" crown it
    # eases to a share of its peel, or, with less far to go, peels gently, or with less still curves
    # back in toward its tip like a lyre. In a "weave" crown it eases instead toward a swaying field,
    # both hands, so the crowns cross into a light lattice. Nothing runs straight for longer than about
    # a storey and nothing turns through an elbow.
    weave = s["crown"] == "weave"
    top_mean, top_sway = (math.radians(float(x)) for x in s["lean_top_deg"])
    waves = {side: (rng.uniform(12.0, 19.0), rng.uniform(0.0, 2 * math.pi), side * rng.uniform(0.07, 0.13)) for side in (1, -1)}
    sways = [(rng.uniform(8.0, 12.0), rng.uniform(0.0, 2 * math.pi), math.radians(rng.uniform(1.5, 2.5))) for _ in bundles]  # each tree wavers as it climbs

    def field(side, u, v):
        lam, psi, rise = waves[side]
        return top_mean + top_sway * math.sin(2 * math.pi * u / lam + psi + rise * v)

    cap = math.radians(LEAN_CAP_DEG)

    def course(u0, side, bi, zp, th1, after, v_aim, wob):
        """A strip's u at every DV of height, and its lean. Below zp it climbs with its tree; from zp it
        peels off, its own lean growing from nothing toward th1, and then eases, over the rest of its
        climb to v_aim, toward after(u, v): quickly at first and slowly toward its tip. `wob` is its own
        waver (wavelength, phase, amplitude), which grows past the fork and dies away before the tip."""
        us, th = [0.0] * nv, [0.0] * nv
        u = u0
        lam, psi, amp = sways[bi]
        wl, wpsi, wamp = wob
        peel = max(2.0, RAMP_PER_RAD * abs(th1))
        v1 = zp + 0.5 * peel
        span = max(2.0, v_aim - v1)
        for k in range(nv):
            v = k * DV
            us[k] = u
            tree = amp * math.sin(2 * math.pi * v / lam + psi) * _smooth(v / 2.5)
            g = _smooth((v - zp) / peel)
            t = min(1.0, max(0.0, (v - v1) / span))
            ease = 1.0 - (1.0 - t) ** CONVERGE
            own = th1 + (after(u, v) - th1) * ease + wamp * (math.sin(2 * math.pi * (v - zp) / wl + wpsi) + 0.45 * math.sin(4.6 * math.pi * (v - zp) / wl + 2.0 * wpsi)) * _smooth((v - v1) / 1.5) * _smooth((v_aim - v) / 4.5)
            lean = max(-cap, min(cap, tree + side * g * own))
            th[k] = lean
            u += math.tan(lean) * DV
        return us, th

    def travel(us, u0, side, v):
        return side * (us[min(nv - 1, int(round(v / DV)))] - u0)

    strips = []
    left_out = []  # strips that found no room to branch
    plan = []  # (strip, the level it is meant to end on)
    high = float(s["density"]["high"])
    rail_names = [name for name, _ in levels if name != top_name]
    flat_top = rail_names[-1] if rail_names else top_name  # the highest slab edge: a corner tree's leaders end here, below the parapet
    corner_trees = {bi for bi, b in enumerate(bundles) if facade.piece(b["u"]).kind == "curve"}
    order_of = [name for name, _ in levels]
    for bi, b in enumerate(bundles):
        u_b, n = b["u"], b["n"]
        left_room = (u_b - bundles[bi - 1]["u"]) / 2.0 if bi > 0 else u_b - u_min - 0.5
        right_room = (bundles[bi + 1]["u"] - u_b) / 2.0 if bi < len(bundles) - 1 else u_max - 0.5 - u_b
        n_left = int(round(n * left_room / (left_room + right_room))) + (rng.choice((-1, 0, 1)) if 0 < bi < len(bundles) - 1 else 0)
        n_left = max(2, min(n - 2, n_left))
        b["n_left"] = n_left
        at_corner = bi in corner_trees
        for side, count, room, end in ((-1, n_left, left_room, bi == 0), (1, n - n_left, right_room, bi == len(bundles) - 1)):
            # the side's strips, outermost first, in branches of ones, twos and threes. The branches nest:
            # the outermost peels lowest, sweeps furthest out and climbs highest (between trees it reaches
            # across to cross the next tree's, so the crowns knit near the top); each branch inside it
            # peels higher, reaches less far and ends lower, inside the one outside it, so the tree is a
            # cup of nested sweeps with plain wall above its trunk, never a column of uprights
            first = max(1, min(count - 1, 2, int(round(high * count))))  # the outermost branch, which climbs highest
            others = count - first
            n_branch = min(BRANCHES_PER_SIDE, max(1, int(math.ceil(others / 2.5)))) if others else 0
            sizes = [others // n_branch + (1 if k < others % n_branch else 0) for k in range(n_branch)] if n_branch else []
            if len(sizes) > 1 and rng.random() < 0.5 and sizes[0] > 1:  # not too even: one branch a strip thinner, the next thicker
                sizes[0] -= 1
                sizes[1] += 1
            sizes = [first] + sizes
            groups = len(sizes)
            branch_of = [g for g, size in enumerate(sizes) for _ in range(size)]
            mate = [r - sum(sizes[:branch_of[r]]) for r in range(count)]  # 0 is a branch's outermost strip
            # each branch peels off at one height, the outer ones lowest
            z_lo, z_hi = rng.uniform(2.4, 3.0), rng.uniform(4.2, 5.0) if at_corner else rng.uniform(5.0, 6.4)  # a corner tree's branches have further to go round the turn: they part lower
            steps = [rng.gammavariate(1.6, 1.0) + 0.3 for _ in range(groups)]
            run = [sum(steps[: k + 1]) for k in range(groups)]
            z_branch = [z_lo + (z_hi - z_lo) * (x - run[0]) / max(1e-9, run[-1] - run[0]) for x in run] if groups > 1 else [z_lo]
            # where each branch's tip stands, out from the trunk's middle: the outermost furthest (past
            # the middle of the gap to the next tree, or within the side's room at a free end or a
            # corner), each one inside it a share nearer
            piece = facade.piece(u_b)
            clear_of_turn = (piece.u1 - u_b if side > 0 else u_b - piece.u0) + END_CLEAR_M + 0.5 if at_corner else 0.0
            share = rng.uniform(*s["reach"])
            if end or at_corner:
                x0 = max(min(room * min(share + 0.2, 0.85), REACH_MAX_M + clear_of_turn), clear_of_turn + 2.4)
            else:
                x0 = room * rng.uniform(1.2, 1.32) if not weave else room * share * 1.45
            x_last = max(clear_of_turn + 0.9, 1.4 + MATE_M * (sizes[-1] - 1), 0.3 * room)
            if weave:  # a climbing frame's branches all reach well across, so the crowns cross into a lattice
                x_last = max(x_last, 0.75 * x0)
            tips = [x0 * (x_last / x0) ** (g / max(1, groups - 1)) for g in range(groups)] if x0 > x_last else [x_last] * groups
            for g in reversed(range(groups - 1)):  # each branch's strips all outside the next branch in
                tips[g] = max(tips[g], tips[g + 1] + MATE_M * (sizes[g] - 1) + 0.9)
            # the level each branch ends on: the outermost at the top (a corner tree's below the parapet);
            # each one inside it where it can sweep out to its tip at an easy slant, and never above the
            # branch outside it
            ok = [name for name, _ in levels if level_v[name] >= 6.0 and not (at_corner and name == top_name)]
            ends_at = {}
            prev = len(ok) - 1
            for g in range(groups):
                if g == 0 and not (end or at_corner):
                    ends_at[g] = ok[prev]  # it reaches across to the next tree, near the top
                    continue
                ideal = z_branch[g] + max(RAMP_PER_RAD * MIN_PEEL + 2.0, tips[g] / EASY_SLANT)
                k = min(range(len(ok)), key=lambda k: abs(level_v[ok[k]] - ideal))
                if weave:  # a climbing frame's branches climb long, so the field carries them across each other
                    k = max(k, len(ok) - 1 - g)
                if g > 0:
                    k = min(k, max(0, prev - 1))
                ends_at[g] = ok[k]
                prev = k
            wobs = [(rng.uniform(6.0, 8.5), rng.uniform(0.0, 2 * math.pi), math.radians(rng.uniform(*WAVER_DEG))) for _ in range(groups)]  # each branch's own slow waver
            mode = ["sweep"] * groups
            branch_e = [rng.uniform(0.3, 0.4) for _ in range(groups)]  # the slant each branch ends at, as a share of its peel's lean: one for all its strips, so they stay side by side
            def shaped(u0, zp, g, want, level, first_of_branch):
                """The strip's course: just enough lean to reach its tip at its level (a storey higher if it cannot)."""
                for _ in range(3):
                    v_aim = level_v[level]
                    e = branch_e[g] * min(1.0, 9.0 / max(1.0, v_aim - zp))  # a long branch turns further, so its long reach still reads as a curve
                    # what the search varies: in a weave the peel's lean, easing to the field; in a fan the
                    # peel's lean, easing to a share of it, or, where even a gentle peel would take it too
                    # far, the lean it ends with, curving back in toward its tip like a lyre
                    if weave:
                        def solve(c):
                            return course(u0, side, bi, zp, c, lambda u, v: field(side, u, v), v_aim, wobs[g])
                        lo = math.radians(3.0)
                    else:
                        if first_of_branch:  # the branch's outermost strip decides its shape, and its mates follow, so they never cross
                            us, _ = course(u0, side, bi, zp, MIN_PEEL, lambda u, v: max(SLANT, e * MIN_PEEL), v_aim, wobs[g])
                            us2, _ = course(u0, side, bi, zp, math.radians(3.0), lambda u, v: SLANT, v_aim, wobs[g])
                            mode[g] = "sweep" if travel(us, u0, side, v_aim) <= want else "gentle" if travel(us2, u0, side, v_aim) <= want else "lyre"
                        if mode[g] == "sweep":  # it peels as much as it needs and eases to a share of that
                            def solve(c):
                                return course(u0, side, bi, zp, c, lambda u, v: max(SLANT, e * c), v_aim, wobs[g])
                            lo = MIN_PEEL
                        elif mode[g] == "gentle":  # it has not far to go: it peels gently and arrives at an easy slant
                            def solve(c):
                                return course(u0, side, bi, zp, c, lambda u, v: SLANT, v_aim, wobs[g])
                            lo = math.radians(3.0)
                        else:  # less far still: it peels out and curves back in toward its tip, a lyre, arriving at a slant the other way
                            def solve(c):
                                return course(u0, side, bi, zp, c, lambda u, v: -SLANT, v_aim, wobs[g])
                            lo = math.radians(3.0)
                    hi = cap
                    for _ in range(26):  # how much it leans: just enough to reach its tip
                        c = 0.5 * (lo + hi)
                        us, _ = solve(c)
                        lo, hi = (c, hi) if travel(us, u0, side, v_aim) < want else (lo, c)
                    c = 0.5 * (lo + hi)
                    us, th = solve(c)
                    k_lv = order_of.index(level)
                    if c < 0.85 * cap or k_lv + 1 >= len(order_of) or (at_corner and order_of[k_lv + 1] == top_name):
                        break
                    level = order_of[k_lv + 1]  # it cannot reach so far so soon: it ends a storey higher
                return us, th, c, level

            def inside_by(us, us_out, k_end):
                """How far a strip stays inside the one outside it, at worst, from the ground to its tip."""
                return min(side * (us_out[k] - us[k]) for k in range(0, k_end + 1))

            outside = []  # the strips outside this one on this side: (us, its tip's k, its branch)
            for r in range(count):
                g = branch_of[r]
                q = r if side < 0 else n - 1 - r  # q counts across the bundle from its start side
                u0 = u_b + (q - (n - 1) / 2.0) * pitch
                zp = z_branch[g] + 0.15 * mate[r]
                tip0, level0 = tips[g] - MATE_M * mate[r], ends_at[g]
                for attempt in range(3):  # if it cannot nest, its branch parts from the trunk higher, and if still not, it is left out
                    tip, level, short = tip0, level0, 0.0
                    for _ in range(12):  # each strip nests inside the ones outside it: if it would cross or crowd them, it reaches less far
                        us, th, c, level = shaped(u0, zp, g, tip - side * (u0 - u_b), level, mate[r] == 0)
                        k_tip = int(round(level_v[level] / DV))
                        short = 0.0  # how much nearer the trunk it must stay, against every strip outside it on this side
                        for us_o, k_o, g_o in outside:
                            k_chk = min(k_tip, k_o)
                            margin = inside_by(us, us_o, k_chk)
                            at_tip = side * (us_o[k_chk] - us[k_chk])
                            need = (0.0 if weave else HEAD_CLEAR_M + 0.05) if g_o == g or weave else (0.45 if k_tip > k_o else 0.7)  # in a weave the field carries the strips out: they only keep clear of each other
                            short = max(short, need - at_tip, pitch - 0.002 - margin)
                        if short <= 0.0:
                            break
                        least = clear_of_turn + 0.2 - MATE_M * mate[r] if at_corner else 0.5  # a corner tree's tips stay out past the turn
                        if tip <= least + 1e-6:
                            k_lv = order_of.index(level)
                            if mate[r] > 0 or k_lv + 1 >= len(order_of) or (at_corner and order_of[k_lv + 1] == top_name):
                                break
                            level = order_of[k_lv + 1]  # it can reach no less far: it ends a storey higher, where the branch outside it has gone further
                            continue
                        tip = max(least, tip - max(0.1, short))
                    if short <= 0.0 or mate[r] > 0:
                        break
                    z_branch[g] += 1.6
                    zp = z_branch[g]
                if short > 0.0:
                    left_out.append({"strip": f"{sid}.s.{'cw' if side > 0 else 'ccw'}.b{bi}q{q:02d}", "why": NO_ROOM})
                    rng.random()
                    continue
                if mate[r] == 0:
                    tips[g] = tip
                st = _Strip(sid, bi, side, r, q, us, th, zp, rng.random())
                st.leader, st.branch = g == 0, g
                st.knit = g == 0 and not end and not at_corner
                st.v_aim = level_v[level]
                st.fork = zp + max(2.0, RAMP_PER_RAD * max(abs(c), MIN_PEEL))
                strips.append(st)
                plan.append((st, level))
                ends_at[g] = level
                outside.append((us, int(round(level_v[level] / DV)), g))

    # planned ends: each tree thins hard as it climbs. Every branch ends on a rail that holds a balcony
    # or a planter at its tip, the inner ones lowest, the outermost highest. A strip whose planned rail
    # has no room ends on the next one down that has.
    by_id = {st.id: st for st in strips}
    for st, level in plan:
        st.v_end = level_v[level]
        st.end = "top" if level == "top" else "rail"

    def present(v, but=None):
        return [o for o in strips if o is not but and o.v_end is not None and o.v_end >= v - 1e-9]

    def clear(st, v):
        """Whether a strip may stop on a rail at v: clear of every other strip, with room for the rail's ends both sides."""
        u = st.u_at(v)
        if not u_min + 0.3 <= u <= u_max - 0.3:
            return False
        if any(p.kind == "curve" and p.u0 - 0.5 < u < p.u1 + 0.5 for p in facade.pieces):
            return False  # no head in a corner: nothing wraps a corner
        others = sorted(o.u_at(v) for o in present(v, st))
        if any(abs(x - u) < HEAD_CLEAR_M for x in others):
            return False
        crowded = [(x - 0.2, y + 0.2) for x, y in zip(others, others[1:]) if y - x < 0.25]
        for side in (-1, 1):
            for k in range(35):
                x = u + side * (END_CLEAR_M + 0.05 * k)
                if all(abs(o - x) >= END_CLEAR_M for o in others) and not any(a < x < b for a, b in crowded) and u_min - 0.2 <= x <= u_max + 0.2:
                    break
            else:
                return False
        return True

    for st, level in sorted(plan, key=lambda t: (level_v[t[1]], t[0].id)):
        k0 = order_of.index(level)
        tries = [k0] + [k for k in range(k0 - 1, -1, -1)]  # never higher: above its tip a strip's course is not designed to be built
        for k in tries:
            v = level_v[order_of[k]]
            if v < st.fork + 1.0 or (order_of[k] == top_name and st.bundle in corner_trees):
                continue
            if clear(st, v):
                st.v_end, st.end = v, ("top" if order_of[k] == "top" else "rail")
                break

    # find the trouble: shallow crossings, strips too close, strips leaving the facade
    def troubles(a, b):
        """(height, kind) of each place two strips meet badly, lowest first."""
        out = []
        top = min(a.v_end, b.v_end)
        kt = int(math.floor(top / DV + 1e-9))
        same = a.bundle == b.bundle
        near = w + (0.004 if same else NEAR_M)
        ua, ub, ta, tb = a.us, b.us, a.th, b.th
        prev = ua[0] - ub[0]
        low_from, crossed = None, False
        for k in range(1, kt + 1):
            du = ua[k] - ub[k]
            if (du > 0) != (prev > 0) and prev != 0.0:
                angle = abs(math.degrees(ta[k - 1] - tb[k - 1]))
                v = (k - 1) * DV + DV * prev / (prev - du)
                crossed = True
                if angle < AIM_DEG:
                    out.append((v, "shallow"))
                elif v > min(a.v_end, b.v_end) - 0.3 or v < 0.5:
                    out.append((v, "at an end"))
            gap = abs(du) * math.cos(0.5 * (ta[k] + tb[k]))
            if gap < near:
                if low_from is None:
                    low_from, crossed = k, False
            elif low_from is not None:
                if not crossed:
                    out.append((low_from * DV, "close"))
                low_from = None
            prev = du
        if low_from is not None and not crossed and kt - low_from > 2:
            out.append((low_from * DV, "close"))
        ga = abs(a.u_at(top) - b.u_at(top)) * math.cos(0.5 * (ta[kt] + tb[kt]))
        if ga < near + 0.02 and not any(abs(v - top) < 0.3 for v, _ in out):  # a head right beside the other strip, or crossing it
            out.append((top, "at an end"))
        return out

    def exits(a):
        for k in range(0, a.k_end() + 1):
            if not u_min + 0.15 <= a.us[k] <= u_max - 0.15:
                return k * DV
        return None

    def stop(st, v_trouble, why):
        """Stop a strip at the highest rail clear of the trouble; False if there is none."""
        for name, v in sorted(levels, key=lambda x: -x[1]):
            if v > v_trouble - 0.35 or v > st.v_end + 1e-9 or v < 4.0:
                continue
            if clear(st, v):
                st.v_end, st.end = v, ("top" if name == "top" else "rail")
                st.cut_by = why
                return True
        return False

    removed = list(left_out)

    def resolve(only_above=None):
        for _ in range(12):
            found = []
            live = [st for st in strips if st.v_end is not None]
            span = {st.id: (min(st.us[: st.k_end() + 1]), max(st.us[: st.k_end() + 1])) for st in live}
            for i, a in enumerate(live):
                v = exits(a)
                if v is not None:
                    found.append((v, a, None, "leaves the facade"))
                for b in live[i + 1:]:
                    (a0, a1), (b0, b1) = span[a.id], span[b.id]
                    if a0 > b1 + 0.3 or b0 > a1 + 0.3:
                        continue
                    for v, kind in troubles(a, b):
                        if only_above is None or v > only_above:
                            found.append((v, a, b, kind))
            if not found:
                return
            found.sort(key=lambda t: (t[0], t[1].id, t[2].id if t[2] else ""))
            for v, a, b, kind in found:
                if a.v_end is None or a.v_end < v - 1e-9 or (b is not None and (b.v_end is None or b.v_end < v - 1e-9)):
                    continue  # already stopped below it
                if only_above is not None:  # a pergola strip gives way back to the top rail
                    for st in sorted((x for x in (a, b) if x is not None and x.end == "ledger"), key=lambda x: x.vigour):
                        st.v_end, st.end, st.cut_by = top_v, "top", f"{kind} in the pergola"
                        break
                    continue
                order = [a] if b is None else sorted((a, b), key=lambda x: (x.vigour, x.id))
                why = kind if b is None else f"{kind} with {(b if order[0] is a else a).id}"
                if not any(stop(st, v, why) for st in order):
                    victim = order[0]
                    victim.v_end, victim.cut_by = None, why
                    removed.append({"strip": victim.id, "why": why + "; no rail below to stop on"})
        raise DesignError(f"{sid}: the lattice could not be made clear of shallow crossings in twelve passes")

    resolve()
    strips = [st for st in strips if st.v_end is not None]

    # the pergola: every leader that reaches the top on a face with a terrace behind runs on over the
    # parapet, low and nearly level, to a ledger on the top floor's wall, and carries a climber
    pergola_zones = []
    if pergola:
        for p in facade.pieces:
            if p.kind == "line" and p.face.name in block.setback_faces:
                lo, hi = max(p.u0 + (1.5 if p.u0 > 0 else 0.0), u_min + 1.0), min(p.u1 - (1.5 if p.u1 < facade.length else 0.0), u_max - 1.0)
                if hi - lo > 3.0:
                    pergola_zones.append((lo, hi, p.face.name))
        for st in strips:
            if st.end != "top" or not st.leader:
                continue  # a branch that found no lower rail stops at the parapet's planter
            u_top, u_led = st.u_at(top_v), st.u_at(facade.v_ledger)
            zone = next((z for z in pergola_zones if z[0] <= u_top <= z[1]), None)
            if zone and zone[0] <= u_led <= zone[1]:
                st.v_end, st.end = facade.v_ledger, "ledger"
        resolve(only_above=top_v + 0.3)

    # rails: only where branches end. Each branch's rail runs from just inside its heads out past
    # them, away from the trunk: far enough to hold a balcony (reached by a door in the plain wall
    # between trees), or a little way, to hold a planter. Two branches that meet hold one balcony.
    def cluster_zones(v):
        here = sorted(o.u_at(v) for o in present(v) if o.v_end > v + 1e-9)
        zones = []
        for x, y in zip(here, here[1:]):
            if y - x < 0.25:
                zones.append((x - 0.2, y + 0.2))
        return zones

    lo_share, hi_share = (float(x) for x in s["balconies"])
    rail_seed = rng.random()
    flat_levels = [name for name, _ in levels if name != "top"]

    def build_rails():
        rng_r = random.Random(rail_seed)
        rails = []
        for name, v in levels:
            heads = sorted((st.u_at(v), st.id, st.side) for st in strips if abs(st.v_end - v) < 1e-9 and st.end in ("rail", "top"))
            live = sorted(o.u_at(v) for o in strips if o.v_end > v + 1e-9)
            clusters = []
            for h in heads:
                if clusters and h[0] - clusters[-1][-1][0] < 1.6:
                    clusters[-1].append(h)
                else:
                    clusters.append([h])
            li = flat_levels.index(name) if name in flat_levels else len(flat_levels)
            share = lo_share + (hi_share - lo_share) * li / max(1, len(flat_levels) - 1)
            spans = []
            for cl in clusters:
                us = [h[0] for h in cl]
                out = 1 if sum(h[2] for h in cl) >= 0 else -1  # away from the trunk
                balcony = name != "top" and rng_r.random() < share
                reach = rng_r.uniform(2.4, 3.6) if balcony else rng_r.uniform(1.0, 1.4)
                inner = reach * rng_r.uniform(0.42, 0.58)  # the branch holds its balcony or planter from below, near its middle
                back, reach = inner, reach - inner
                spans.append([min(us) - (back if out > 0 else reach), max(us) + (reach if out > 0 else back), balcony])
            spans.sort()
            merged = []
            for a, b, balc in spans:
                if merged and a < merged[-1][1] + 1.2:
                    merged[-1][1] = max(merged[-1][1], b)
                    merged[-1][2] = merged[-1][2] or balc
                else:
                    merged.append([a, b, balc])
            zones = cluster_zones(v) + [(p.u0 - 0.2, p.u1 + 0.2) for p in facade.pieces if p.kind == "curve"]  # and never round a corner
            pieces = []
            for a, b, balc in merged:  # rails stay out of the bundles, where strips stand closer than notches allow
                bits = [[max(a, u_min - 0.2), min(b, u_max + 0.2)]]
                for z0, z1 in zones:
                    nxt = []
                    for x0, x1 in bits:
                        if z1 <= x0 or z0 >= x1:
                            nxt.append([x0, x1])
                        else:
                            if z0 - x0 > 0.3:
                                nxt.append([x0, z0])
                            if x1 - z1 > 0.3:
                                nxt.append([z1, x1])
                    bits = nxt
                pieces += [bit + [balc] for bit in bits]

            head_us = [u for u, _, _ in heads]

            def free(x):
                """Whether a rail may end at x: clear of every strip and head, outside the bundles, inside the lattice."""
                if any(p.kind == "curve" and p.u0 - 0.15 < x < p.u1 + 0.15 for p in facade.pieces):
                    return False  # never in a corner, where a free end would kink the rail
                return u_min - 0.2 <= x <= u_max + 0.2 and all(abs(u - x) >= END_CLEAR_M for u in live + head_us) and not any(z0 < x < z1 for z0, z1 in zones)

            ends_found = []
            for x0, x1, balc in pieces:  # each end is moved, the least it can be, to where it lands on its tie and on nothing else
                own = [u for u in head_us if x0 - 0.05 <= u <= x1 + 0.05]
                if not own:
                    continue  # a rail is there for the branches that end on it
                lo_end, hi_end = min(own) - END_CLEAR_M, max(own) + END_CLEAR_M
                curves = [(pc.u0, pc.u1) for pc in facade.pieces if pc.kind == "curve"]

                def same_side(x, at=own[0]):  # an end never jumps across a corner from its heads
                    return not any(min(x, at) < c1 and max(x, at) > c0 for c0, c1 in curves)
                starts = [x for x in (x0 + k * 0.05 * sign for k in range(90) for sign in (1, -1)) if x <= lo_end and free(x) and same_side(x)]
                stops = [x for x in (x1 + k * 0.05 * sign for k in range(90) for sign in (1, -1)) if x >= hi_end and free(x) and same_side(x)]
                if not starts or not stops:
                    continue
                x0 = min(starts, key=lambda x: (abs(x - x0), x))
                x1 = min(stops, key=lambda x: (abs(x - x1), x))
                if x1 - x0 >= 1.0:
                    ends_found.append([x0, x1, balc])
            ends_found.sort()
            joined = []
            for x0, x1, balc in ends_found:  # pieces that now overlap become one
                if joined and x0 <= joined[-1][1] + 0.05:
                    joined[-1][1] = max(joined[-1][1], x1)
                    joined[-1][2] = joined[-1][2] or balc
                else:
                    joined.append([x0, x1, balc])
            letter = 0
            for x0, x1, balc in joined:
                own_ids = [i for u, i, _ in heads if x0 - 0.05 <= u <= x1 + 0.05]
                rid = f"{sid}.ring.{name}{chr(97 + letter)}"
                letter += 1
                balcony = balc and x1 - x0 >= 2.0
                rails.append({"id": rid, "level": name, "v": v, "u0": x0, "u1": x1, "heads": own_ids, "balcony": balcony, "trough": True})
        return rails

    for _ in range(8):
        rails = build_rails()
        covered = {i for r in rails for i in r["heads"]}
        lost = [st for st in strips if st.end in ("rail", "top") and st.id not in covered]
        if not lost:
            break
        for st in lost:  # no room for a rail under its head: it stops at the next rail down, or is left out
            if not stop(st, st.v_end + 0.34, (st.cut_by or "") + "; no room for its rail"):
                removed.append({"strip": st.id, "why": f"no room for a rail under its head at {st.v_end:.2f} m or lower"})
                st.v_end = None
        strips = [st for st in strips if st.v_end is not None]
    covered = {i for r in rails for i in r["heads"]}
    for st in strips:
        if st.end in ("rail", "top") and st.id not in covered:
            raise DesignError(f"{sid}: strip {st.id} stops at v = {st.v_end:.2f} m with no rail under its head")

    # the ledger on each face that has a pergola
    ledgers = []
    for lo, hi, name in pergola_zones:
        on = sorted((st.u_at(facade.v_ledger), st.id) for st in strips if st.end == "ledger" and lo - 0.5 <= st.u_at(facade.v_ledger) <= hi + 0.5)
        if on:
            p = next(pc for pc in facade.pieces if pc.kind == "line" and pc.face.name == name)
            ledgers.append({"id": f"{sid}.ring.ledger{name}", "face": name, "v": facade.v_ledger, "u0": max(p.u0 + 0.3, on[0][0] - 0.6), "u1": min(p.u1 - 0.3, on[-1][0] + 0.6), "heads": [i for _, i in on]})

    # every crossing, in the plane: for setting ties clear of laps
    laps_on = defaultdict(list)
    live = sorted(strips, key=lambda st: st.id)
    for i, a in enumerate(live):
        for b in live[i + 1:]:
            top = min(a.v_end, b.v_end)
            prev = a.us[0] - b.us[0]
            for k in range(1, int(top / DV) + 1):
                du = a.us[k] - b.us[k]
                if (du > 0) != (prev > 0) and prev != 0.0:
                    v = (k - 1) * DV + DV * prev / (prev - du)
                    laps_on[a.id].append(v)
                    laps_on[b.id].append(v)
                prev = du
    for r in rails:
        for st in strips:
            if st.v_end > r["v"] + 1e-9 and r["u0"] <= st.u_at(r["v"]) <= r["u1"]:
                laps_on[st.id].append(r["v"])
                laps_on[r["id"]].append(st.u_at(r["v"]))

    # ties: at every slab edge, to the rails and to single strips where no rail runs
    ties = []
    tie_levels = [(name, v) for name, v in levels]
    for name, v in tie_levels:
        on_level = [r for r in rails if r["level"] == name]
        count = 0

        def add_tie(host, u_host, note):
            nonlocal count
            ties.append({"id": f"{sid}.tie.{name}.{count:02d}", "node": f"{sid}.t.{name}.{count:02d}", "host": host, "u": u_host, "v": v, "note": note})
            count += 1

        for r in on_level:  # a rail: a tie near each end and along it
            busy = laps_on[r["id"]] + [by_id[i].u_at(v) for i in r["heads"]]
            n_span = max(1, math.ceil((r["u1"] - r["u0"] - 0.3) / TIE_SPACING_M))
            want = [r["u0"] + 0.15 + (r["u1"] - r["u0"] - 0.3) * k / n_span for k in range(n_span + 1)]
            for k, x in enumerate(want):
                options = [x + dx for dx in (0.0, 0.1, -0.1, 0.2, -0.2, 0.3, -0.3, 0.45, -0.45)]
                options = [y for y in options if r["u0"] + 0.1 <= y <= r["u1"] - 0.1 and all(abs(y - b) >= 0.2 for b in busy)]
                if options:
                    add_tie(r["id"], options[0], "rail")
        u = u_min + rng.uniform(0.3, 1.5)
        while u < u_max:  # elsewhere: a strip passing the slab edge near every tie position
            if not any(r["u0"] - 0.6 <= u <= r["u1"] + 0.6 for r in on_level):
                best = None
                for st in strips:
                    if st.v_end < v + 0.4:
                        continue
                    x = st.u_at(v)
                    if abs(x - u) > 0.9 or any(r["u0"] - 0.3 <= x <= r["u1"] + 0.3 for r in on_level):
                        continue
                    if any(abs(c - v) < 0.3 for c in laps_on[st.id]):
                        continue
                    score = abs(x - u) + (0.0 if st.us[min(len(st.us) - 1, int(v / DV))] == st.us[0] else 0.05)
                    if best is None or score < best[0]:
                        best = (score, st, x)
                if best:
                    add_tie(best[1].id, best[2], "strip")
            u += TIE_SPACING_M + rng.uniform(-0.4, 0.4)

    # shops on the ground storey: piers at the bundles, bays between, and a door where no strip stands
    shops = {}
    for p in facade.pieces:
        if p.kind != "line":
            continue
        f = p.face
        piers = [0.0, f.length]
        for b in bundles:
            name, s_b = facade.on_face(b["u"])
            if name == f.name:
                piers.append(s_b)
        piers = sorted(set(round(x, 3) for x in piers))
        bays = []
        srng = random.Random(s["seed"] * 31 + FACE_ORDER.index(f.name))
        for a, b in zip(piers, piers[1:]):
            n = max(1, int(round((b - a) / 5.0)))
            cuts = [a] + sorted(a + (b - a) * (k + srng.uniform(-0.15, 0.15)) / n for k in range(1, n)) + [b]
            for x, y in zip(cuts, cuts[1:]):
                x0, x1 = x + (0.3 if x > 0 else 0.45), y - (0.3 if y < f.length else 0.45)
                if x1 - x0 > 1.8:
                    bays.append([x0, x1])
        # where strips stand below the first floor, on this face
        taken = []
        for st in strips:
            for k in range(0, int(4.5 / DV) + 1):
                name, s_f = facade.on_face(st.us[k])
                if name == f.name:
                    taken.append(s_f)
        doors = []
        for x0, x1 in bays:
            blocked = sorted((t - w / 2 - 0.25, t + w / 2 + 0.25) for t in taken if x0 - 0.4 < t < x1 + 0.4)
            free, at = [], x0 + 0.1
            for a, b in blocked:
                if a > at:
                    free.append((at, min(a, x1 - 0.1)))
                at = max(at, b)
            if at < x1 - 0.1:
                free.append((at, x1 - 0.1))
            free = [(a, b) for a, b in free if b - a >= 1.3]
            if free:
                a, b = max(free, key=lambda g: g[1] - g[0])
                mid = (a + b) / 2.0 + srng.uniform(-0.25, 0.25) * max(0.0, b - a - 1.3)
                doors.append([round(mid - 0.55, 3), round(mid + 0.55, 3)])
            else:
                doors.append(None)
        shops[f.name] = {"bays": [[round(a, 3), round(b, 3)] for a, b in bays], "doors": doors}

    out = {
        "spec": s, "block": block, "facade": facade, "strips": strips, "bundles": bundles, "rails": rails, "ledgers": ledgers, "ties": ties,
        "levels": levels, "top_v": top_v, "pergola": pergola, "u_range": (u_min, u_max), "shops": shops, "removed": removed,
        "sections": sections, "pitch": pitch, "d": d, "gap_at_corner": gap_at_corner, "pergola_zones": pergola_zones,
    }
    out["layout"] = _layout(out)
    # each bundle's climber, in turn along the facade from a seeded start, so neighbours differ
    names = list(s["climbers"])
    first = random.Random(s["seed"] * 7 + 5).randrange(len(names))
    out["climbers"] = [names[(first + bi) % len(names)] for bi in range(len(bundles))]
    _CACHE.clear()
    _CACHE[key] = out
    return out


_CACHE: dict = {}


# ---- the block's walls, flat by flat ----------------------------------------------------------------


def _flats(s, block, facade, bundles, name):
    """Party walls along a face: as the spec gives them, or else at the trees that stand in front of
    the face (so each tree's crown spreads over the solid wall either side of a party wall), with any
    flat wider than 9 m split evenly."""
    given = (s.get("flats_m") or {}).get(name)
    length = block.faces[name].length
    if given:
        return [0.0] + [float(x) for x in given] + [length]
    walls = [0.0]
    for b in sorted(bundles, key=lambda b: b["u"]):
        face, at = facade.on_face(b["u"]) if facade else (None, None)
        if face == name and 3.0 < at < length - 3.0:
            walls.append(at)
    walls.append(length)
    out = [0.0]
    for a, b in zip(walls, walls[1:]):
        n = max(1, int(math.ceil((b - a) / 9.0 - 1e-9)))
        out += [a + (b - a) * k / n for k in range(1, n + 1)]
    return out


def _window_plan(seed, name, bounds, storey, z, storey_h, rhythm, head=2.45):
    """A storey's windows on one face, flat by flat, each flat's plan held up the stack. rhythm
    "punched": upright windows evenly along the flat; "wide": one or two long low windows; "mixed":
    each flat its own calm, irregular plan. Openings come as (from, to, sill, head, kind)."""
    out = []
    for k, (a, b) in enumerate(zip(bounds, bounds[1:])):
        width = b - a
        frs = random.Random(seed * 1009 + FACE_ORDER.index(name) * 97 + k * 13)
        if rhythm == "punched":
            ww = frs.uniform(0.9, 1.15)
            n = max(1, int(round((width - 0.9) / 2.3)))
            gap = (width - n * ww) / (n + 1)
            sill = frs.choice((0.6, 0.75, 0.75))
            for i in range(n):
                s0 = a + gap + i * (ww + gap)
                out.append((s0, s0 + ww, z + sill, z + min(head, 2.4), "window"))
            continue
        if rhythm == "wide":
            n = 1 if width < 6.5 else 2
            ww = min(frs.uniform(2.4, 3.4), (width - 0.9 * (n + 1)) / n)
            if ww < 1.2:
                n, ww = 1, max(0.9, width - 1.2)
            gap = (width - n * ww) / (n + 1)
            for i in range(n):
                s0 = a + gap + i * (ww + gap)
                out.append((s0, s0 + ww, z + 0.95, z + min(head, 2.3), "window"))
            continue
        n = 1 if width < 3.6 else 2 if width < 6 else 3
        widths = [frs.uniform(0.9, 1.4) for _ in range(n)]
        widths[frs.randrange(n)] = min(frs.uniform(2.2, 3.2), width - 1.2 * (n - 1) - 1.2)
        widths = [max(0.8, x) for x in widths]
        used = sum(widths)
        weights = [frs.gammavariate(2.5, 1.0) for _ in range(n + 1)]
        spare = max(0.3, width - used - 0.9)
        gaps = [0.45 + spare * g / sum(weights) for g in weights]
        x = a + gaps[0]
        for i in range(n):
            ww = widths[i]
            shift = frs.uniform(-0.5, 0.5) if storey % 2 == 1 and i == n - 1 and frs.random() < 0.6 else 0.0
            s0 = min(max(x + shift, a + 0.35), b - 0.35 - ww)
            if ww > 2:
                out.append((s0, s0 + ww, z + 0.75, z + min(head, 2.45), "window"))
            else:
                hb = 0.9 if (i + k) % 3 else 1.4
                out.append((s0, s0 + ww, z + hb, z + min(head, 2.4), "window"))
            x += ww + gaps[i + 1]
    return out


def _free(lo, hi, taken):
    """The stretches of [lo, hi] clear of the taken (a, b) intervals."""
    out, at = [], lo
    for a, b in sorted(taken):
        if b <= at:
            continue
        if a > at:
            out.append((at, min(a, hi)))
        at = max(at, b)
        if at >= hi:
            break
    if at < hi:
        out.append((at, hi))
    return [(a, b) for a, b in out if b - a > 1e-6]


def _fit_openings(plan, bounds, blocked, stats, near=2.0):
    """Each opening of a storey's plan, kept where it is if no strip stands in front of it, else
    slid along its flat (at most `near`) to where none does, else narrowed to fit (not under 0.8 m),
    else left out: that bay stays solid wall."""
    out = []
    for a, b in zip(bounds, bounds[1:]):
        mine = sorted(o for o in plan if a <= (o[0] + o[1]) / 2.0 <= b)
        placed = []
        for s0, s1, zb, zt, kind in mine:
            ww = s1 - s0
            taken = blocked + [(p[0] - 0.3, p[1] + 0.3) for p in placed]
            free = _free(a + 0.35, b - 0.35, taken)
            if any(f0 <= s0 + 1e-9 and s1 <= f1 + 1e-9 for f0, f1 in free):
                placed.append((s0, s1, zb, zt, kind))
                continue
            fits = [(min(max(s0, f0), f1 - ww), f0, f1) for f0, f1 in free if f1 - f0 >= ww]
            fits = [x for x in fits if abs(x[0] - s0) <= near]
            if fits:
                x = min(fits, key=lambda t: abs(t[0] - s0))[0]
                placed.append((x, x + ww, zb, zt, kind))
                stats["moved"] += 1
                continue
            narrow = [(f0, f1) for f0, f1 in free if f1 - f0 >= 0.8 and min(abs(f0 - s0), abs(f1 - s1), abs((f0 + f1) / 2 - (s0 + s1) / 2)) <= near + 0.5]
            if narrow:
                f0, f1 = max(narrow, key=lambda f: f[1] - f[0])
                w2 = min(ww, f1 - f0)
                x = min(max((s0 + s1) / 2.0 - w2 / 2.0, f0), f1 - w2)
                placed.append((x, x + w2, zb, zt, kind))
                stats["narrowed"] += 1
                continue
            stats["dropped"] += 1
        if mine and not placed:  # a flat keeps a window wherever the strips leave room for one
            free = [f for f in _free(a + 0.35, b - 0.35, blocked) if f[1] - f[0] >= 0.8]
            if free:
                f0, f1 = max(free, key=lambda f: f[1] - f[0])
                s0, s1, zb, zt, kind = mine[0]
                w2 = min(s1 - s0, f1 - f0)
                x = (f0 + f1) / 2.0 - w2 / 2.0
                placed.append((x, x + w2, zb, zt, kind))
                stats["dropped"] -= 1
                stats["moved"] += 1
        out += placed
    return out


def _strip_bands(dsn):
    """Where each strip stands in front of the CLT: {face: [(s along the face, z)]}, sampled every 0.1 m of height."""
    facade, block = dsn["facade"], dsn["block"]
    out = defaultdict(list)
    for st in dsn["strips"]:
        top = min(st.v_end, facade.vb)
        for k in range(0, int(top / DV) + 1, 2):
            u, z = st.us[k], k * DV
            name, at = facade.on_face(u)
            if name is not None:
                out[name].append((at, z))
                continue
            p = facade.wall(u, z)  # round a corner: the strip stands in front of the CLT corner, on both faces
            for f in block.faces.values():
                s = (p[0] - f.corner[0]) * f.e[0] + (p[1] - f.corner[1]) * f.e[1]
                off = (p[0] - f.corner[0]) * f.n[0] + (p[1] - f.corner[1]) * f.n[1]
                if abs(off) < 0.03 and -0.01 <= s <= f.length + 0.01:
                    out[f.name].append((s, z))
    return out


def _panel_joints(face_len, holes, module=3.0, start=0.9):
    js, x = [], start
    while x < face_len - 0.3:
        best = x
        for dx in sorted((k * 0.1 for k in range(-9, 10)), key=abs):
            if not any(s0 - 0.08 < x + dx < s1 + 0.08 for s0, s1, *_ in holes):
                best = x + dx
                break
        if best - (js[-1] if js else 0.0) >= 0.9 and face_len - best >= 0.9:  # no panel narrower than 0.9 m
            js.append(round(best, 3))
        x += module
    return js


GLASS_CLEAR_M = 0.25  # no window or door glass comes nearer a strip in front of it than this, square to the wall


def _layout(dsn) -> dict:
    """Walls, openings and panels of the block, every face and storey. Windows are planned flat by
    flat and then fitted round the strips, so that no glass stands behind timber; a balcony that
    has no door behind it gets one, or gives up its deck and holds a planter."""
    if "layout" in dsn:
        return dsn["layout"]
    s, block, facade = dsn["spec"], dsn["block"], dsn["facade"]
    seed = s["seed"]
    rails = dsn["rails"]
    level_z = {f"f{k + 1}": z for k, z in enumerate(block.floors[:-1])}
    w = float(dsn["sections"]["rib"][0])
    bands = _strip_bands(dsn)
    stats = {"moved": 0, "narrowed": 0, "dropped": 0, "doors_added": 0, "balconies_given_up": 0}

    def behind(r):
        """The (face, from, to) stretches of CLT behind a rail."""
        out = []
        for p in facade.pieces:
            if p.kind != "line" or p.u1 < r["u0"] or p.u0 > r["u1"]:
                continue
            a, b = max(p.u0, r["u0"]), min(p.u1, r["u1"])
            if b - a > 0.3:
                out.append((p.face.name, p.s0 + a - p.u0, p.s0 + b - p.u0))
        return out

    def is_balcony(name, z, sm):
        return any(r["balcony"] and abs(level_z.get(r["level"], -9) - z) < 0.01 and any(f == name and a - 0.2 < sm < b + 0.2 for f, a, b in behind(r)) for r in rails)

    def blocked_at(name, z0, z1):
        cut = w / 2.0 + GLASS_CLEAR_M
        spans = sorted((x - cut, x + cut) for x, z in bands.get(name, ()) if z0 - 0.05 <= z <= z1 + 0.05)
        merged = []
        for a, b in spans:
            if merged and a <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], b)
            else:
                merged.append([a, b])
        return [tuple(x) for x in merged]

    walls, panels = [], []
    storeys = {}
    for name in FACE_ORDER:
        f = block.faces[name]
        bounds = _flats(s, block, facade, dsn["bundles"], name)
        set_back = name in block.setback_faces
        # the shop storey
        if name in dsn["shops"]:
            holes = [(a, b, 0.0, 3.55, "shop") for a, b in dsn["shops"][name]["bays"]]
        else:
            n = max(1, int(f.length // 7))
            holes = []
            r = random.Random(seed * 3 + FACE_ORDER.index(name))
            for k in range(n):
                c = f.length * (k + 0.5) / n + r.uniform(-1.0, 1.0)
                holes.append((c - 0.6, c + 0.6, 0.0, 2.4, "door") if k == n // 2 else (c - 0.7, c + 0.7, 1.0, 2.6, "window"))
        walls.append({"face": name, "storey": 0, "z0": 0.0, "z1": block.ground - 0.3, "holes": holes, "joints": _panel_joints(f.length, holes) if name not in dsn["shops"] else []})
        # flats: planned, fitted round the strips, a door wherever a balcony is
        for k, z in enumerate(block.floors[:-1]):
            plan = _window_plan(seed, name, bounds, k, z, block.storey, s["windows"])
            blocked = blocked_at(name, z + 0.05, z + 2.45)
            holes = _fit_openings(plan, bounds, blocked, stats)
            doors = []
            for s0, s1, zb, zt, kind in holes:
                if is_balcony(name, z, (s0 + s1) / 2.0):
                    if s["windows"] == "mixed" and s1 - s0 > 1.6 or s["windows"] != "mixed":
                        doors.append((s0, s1, z + 0.05, zt, "door"))
                        continue
                doors.append((s0, s1, zb, zt, kind))
            storeys[(name, k)] = {"holes": doors, "blocked": blocked, "bounds": bounds, "z": z}
        # the top floor: set back behind the terrace (its openings under the pergola's ledger), or flush on the other faces
        if block.top_height > 0:
            z = block.terrace
            if set_back:
                x0, x1, y0, y1 = block.top_box()
                length = (x1 - x0) if name in ("south", "north") else (y1 - y0)
                r = random.Random(seed * 5 + FACE_ORDER.index(name))
                holes, x = [], r.uniform(0.6, 1.4)
                while x < length - 1.5:
                    ww = r.choice((1.2, 1.4, 2.6, 3.4, 1.4))
                    if x + ww > length - 0.6:
                        break
                    holes.append((x, x + ww, z + 0.1, z + TOP_DOOR_HEAD_M, "door" if ww > 2 else "window"))
                    x += ww + r.uniform(1.0, 2.4)
                storeys[(name, "top")] = {"holes": holes, "length": length, "z": z, "top": True}
            else:
                plan = _window_plan(seed + 1, name, bounds, len(block.floors), z, block.top_height, s["windows"])
                holes = _fit_openings(plan, bounds, blocked_at(name, z + 0.05, z + 2.45), stats)
                storeys[(name, "top")] = {"holes": holes, "z": z}
    # every balcony has a door behind it: one is added in the plain wall behind it if it has none,
    # else the balcony gives up its deck and holds a planter
    for r in rails:
        if not r["balcony"]:
            continue
        z = level_z.get(r["level"])
        k = block.floors.index(z) if z in block.floors else None
        if k is None or k >= len(block.floors) - 1:
            r["balcony"] = False
            continue
        spans = behind(r)
        if any(h[4] == "door" and a - 0.2 < (h[0] + h[1]) / 2 < b + 0.2 for name, a, b in spans for h in storeys[(name, k)]["holes"]):
            continue
        added = False
        width = 1.8 if s["windows"] == "wide" else 0.95
        for name, a, b in sorted(spans, key=lambda t: -(t[2] - t[1])):
            st_ = storeys[(name, k)]
            for fa, fb in zip(st_["bounds"], st_["bounds"][1:]):
                taken = st_["blocked"] + [(h[0] - 0.3, h[1] + 0.3) for h in st_["holes"]]
                for f0, f1 in _free(max(a, fa + 0.35), min(b, fb - 0.35), taken):
                    ww = min(width, f1 - f0)
                    if ww >= 0.85:
                        x = (f0 + f1) / 2.0 - ww / 2.0
                        st_["holes"].append((x, x + ww, z + 0.05, z + 2.4, "door"))
                        added = True
                        break
                if added:
                    break
            if added:
                break
        if added:
            stats["doors_added"] += 1
        else:
            r["balcony"] = False
            stats["balconies_given_up"] += 1
    for name in FACE_ORDER:
        f = block.faces[name]
        for k, z in enumerate(block.floors[:-1]):
            holes = sorted(storeys[(name, k)]["holes"])
            walls.append({"face": name, "storey": k + 1, "z0": z + 0.05, "z1": block.floors[k + 1] - 0.3, "holes": holes,
                          "joints": _panel_joints(f.length, holes, start=0.9 if name in ("south", "north") else 1.65)})
        if block.top_height > 0:
            top = storeys[(name, "top")]
            z = block.terrace
            if top.get("top"):
                walls.append({"face": name, "storey": len(block.floors), "z0": z + 0.05, "z1": block.roof, "holes": top["holes"], "joints": _panel_joints(top["length"], top["holes"]), "top": True, "length": top["length"]})
            else:
                walls.append({"face": name, "storey": len(block.floors), "z0": z + 0.05, "z1": block.roof, "holes": top["holes"], "joints": _panel_joints(f.length, top["holes"])})
    walls.sort(key=lambda wl: (FACE_ORDER.index(wl["face"]), wl["storey"]))
    for wl in walls:
        length = wl.get("length", block.faces[wl["face"]].length)
        cuts = [0.0] + [j for j in wl["joints"] if 0.0 < j < length] + [length]
        if not wl["joints"]:  # the shop storey: a panel over each pier and each bay
            cuts = sorted({0.0, length} | {x for a, b, *_ in wl["holes"] for x in (a, b)})
        for a, b in zip(cuts, cuts[1:]):
            inside = [(round(h[1] - h[0], 2), round(h[3] - h[2], 2), h[4]) for h in wl["holes"] if a - 0.01 <= (h[0] + h[1]) / 2 <= b + 0.01]
            panels.append({"face": wl["face"], "storey": wl["storey"], "from_m": round(a, 3), "width_m": round(b - a, 3), "height_m": round(wl["z1"] - wl["z0"] + 0.3, 3), "openings": [[x, y] for x, y, _ in inside], "opening_kinds": [k for _, _, k in inside]})
    return {"walls": walls, "panels": panels, "openings": stats}


# ---- building the members ------------------------------------------------------------------------------


def _course_points(st: _Strip, v_end: float):
    """(u, v) points along a strip's course, about SPACING_M apart, ending exactly at v_end."""
    pts = [(st.us[0], 0.0)]
    acc, prev = 0.0, (st.us[0], 0.0)
    kmax = int(math.floor(v_end / DV + 1e-9))
    for k in range(1, kmax + 1):
        cur = (st.us[k], k * DV)
        acc += math.hypot(cur[0] - prev[0], DV)
        prev = cur
        if acc >= SPACING_M - 1e-9:
            pts.append(cur)
            acc = 0.0
    end = (st.u_at(v_end), v_end)
    if math.hypot(end[0] - pts[-1][0], end[1] - pts[-1][1]) < 0.12:
        pts[-1] = end
    else:
        pts.append(end)
    return pts


def _line_points(facade, u0, u1, v):
    pts, u = [], u0
    while u < u1 - 1e-9:
        pts.append(u)
        u += 0.1 if facade.piece(u).kind == "curve" or facade.piece(min(u1, u + SPACING_M)).kind == "curve" else SPACING_M
    pts.append(u1)
    if len(pts) > 2 and pts[-1] - pts[-2] < 0.08:
        pts.pop(-2)
    return [(u, v) for u in pts]


def build_clt_block(spec: dict):
    """The CLT block's facade members, joints and report. See the module docstring."""
    dsn = _design(spec)
    s, facade = dsn["spec"], dsn["facade"]
    sid = s["id"]
    sections = dsn["sections"]
    jcfg = _merged(JOINTS, s.get("joints"))
    members = []
    tie_nodes = defaultdict(list)
    for t in dsn["ties"]:
        tie_nodes[t["host"]].append(t["node"])
    rail_of_head = {}
    for r in dsn["rails"] + dsn["ledgers"]:
        for h in r["heads"]:
            rail_of_head[h] = r["id"]

    def mapped(points):
        pts, axes = [], []
        for u, v in points:
            p, n = facade.frame(u, v)
            pts.append(p)
            axes.append((-n[0], -n[1], -n[2]))
        return pts, axes

    rw, rd = (float(x) for x in sections["rib"])
    for st in sorted(dsn["strips"], key=lambda x: x.id):
        pts, axes = mapped(_course_points(st, st.v_end))
        head = f"{sid}.h.{st.id.split('.')[-1]}"
        u_end = st.u_at(st.v_end)
        end_cut = facade.along_v(u_end, st.v_end)
        nodes = (f"{sid}.b{st.bundle}",) + tuple(tie_nodes[st.id]) + (head,)
        members.append(Member(st.id, "primary", rw, rd, spline(pts, axes), f"{sid}.s", "rib", nodes, end_cut, (0.0, 0.0, -1.0)))
    gw, gd = (float(x) for x in sections["ring"])
    for r in dsn["rails"] + dsn["ledgers"]:
        pts, axes = mapped(_line_points(facade, r["u0"], r["u1"], r["v"]))
        nodes = (r["id"],) + tuple(f"{sid}.h.{h.split('.')[-1]}" for h in r["heads"]) + tuple(tie_nodes[r["id"]])
        members.append(Member(r["id"], "primary", gw, gd, spline(pts, axes), f"{sid}.ring", "ring", nodes))
    tw, td = (float(x) for x in sections["tie"])
    for t in dsn["ties"]:
        p, n = facade.frame(t["u"], t["v"])
        host_depth = rd if ".s." in t["host"] else gd
        face = (p[0] - n[0] * host_depth / 2.0, p[1] - n[1] * host_depth / 2.0, p[2])
        wall = facade.wall(t["u"], t["v"])
        mid = tuple((a + b) / 2.0 for a, b in zip(wall, face))
        members.append(Member(t["id"], "secondary", tw, td, spline([wall, mid, face], [(0.0, 0.0, 1.0)] * 3), f"{sid}.tie", "tie", (t["node"],)))

    joints, _, _ = find_joints(members, {"joints": jcfg})
    by_id = {m.id: m for m in members}
    # strips side by side in a bundle, glued and bolted up to where they part
    by_bundle = defaultdict(list)
    for st in dsn["strips"]:
        by_bundle[st.bundle].append(st)
    pitch = dsn["pitch"]
    for b, group in sorted(by_bundle.items()):
        group.sort(key=lambda x: x.q)
        for a, c in zip(group, group[1:]):
            if c.q != a.q + 1:
                continue
            k = 0
            while k < min(a.k_end(), c.k_end()) and abs(abs(a.us[k] - c.us[k]) - pitch) < 0.01:
                k += 1
            run = k * DV
            if run > 0.5:
                joints.append(Joint(f"bundle:{a.id}:{c.id}", "bundle", (a.id, c.id), tuple(round(x, 3) for x in by_id[a.id].path.station_at(run / 2).point), 0.0,
                                    (Cut(a.id, "glue", round(run / 2, 3), round(run, 3), "side", 0.0, 0.0), Cut(c.id, "glue", round(run / 2, 3), round(run, 3), "side", 0.0, 0.0))))
    for t in dsn["ties"]:
        tie = by_id[t["id"]]
        host = by_id[t["host"]]
        end = tie.path.station_at(tie.path.length).point
        at = min(host.path.stations(0.05), key=lambda q: sum((a - b) ** 2 for a, b in zip(q.point, end)))
        joints.append(Joint(f"tie:{t['id']}:{host.id}", "tie", (t["id"], host.id), tuple(round(x, 3) for x in end), 90.0,
                            (Cut(t["id"], "square", round(tie.path.length, 3), 0.0, "end", 0.0, 0.0), Cut(host.id, "bracket", round(at.s, 3), 0.12, "inner", 0.0, 0.0))))
    report = _report(dsn, members, joints)
    return members, joints, report


def _report(dsn, members, joints) -> dict:
    s, block = dsn["spec"], dsn["block"]
    sid = s["id"]
    kinds = defaultdict(int)
    for j in joints:
        kinds[j.kind] += 1
    laps = [j for j in joints if j.kind == "cross_lap"]
    fam = defaultdict(list)
    for m in members:
        fam[m.family].append(m)
    per_member, families = {}, {}
    for family, group in sorted(fam.items()):
        tight_d = tight_w = None
        twist = 0.0
        for m in group:
            b = bends(m, 0.1) if family != "tie" else {"through_depth_m": None, "through_width_m": None, "twist_deg_per_m": 0.0}
            per_member[m.id] = {"family": family, "length_m": round(m.path.length, 3), "bends": b}
            if b["through_depth_m"] is not None and (tight_d is None or b["through_depth_m"] < tight_d[0]):
                tight_d = (b["through_depth_m"], m.id)
            if b["through_width_m"] is not None and (tight_w is None or b["through_width_m"] < tight_w[0]):
                tight_w = (b["through_width_m"], m.id)
            twist = max(twist, b["twist_deg_per_m"])
        families[family] = {
            "count": len(group), "length_m": round(sum(m.path.length for m in group), 2),
            "volume_m3": round(sum(m.width * m.depth * m.path.length for m in group), 3),
            "tightest_through_depth_m": tight_d, "tightest_through_width_m": tight_w, "max_twist_deg_per_m": round(twist, 2),
        }
    layout = _layout(dsn)
    strips = dsn["strips"]
    ends = defaultdict(int)
    for st in strips:
        ends[st.end] += 1
    shortest = defaultdict(list)
    for j in laps:
        for c in j.cuts:
            shortest[c.member].append(c.at_m)
    crowded = 0
    for member_id, at in shortest.items():
        at.sort()
        crowded += sum(1 for a, b in zip(at, at[1:]) if b - a < 0.2)
    timber_faces = sum(4 * max(1, math.ceil(m.path.length / 0.2 * (1 - 1e-6))) + 2 for m in members)
    return {
        "id": sid,
        "seed": s["seed"],
        "block": {"footprint_m": s["footprint_m"], "floors_z_m": block.floors, "roof_z_m": block.roof, "terrace_z_m": block.terrace, "setback_m": block.setback, "setback_faces": list(block.setback_faces)},
        "facade": {
            "faces": s["facade_faces"], "standoff_m": s["standoff_m"], "surface_offset_m": round(dsn["d"], 3), "corner_radius_m": CORNER["radius_m"],
            "clear_gap_at_corner_m": round(dsn["gap_at_corner"], 3), "u_range_m": [round(x, 3) for x in dsn["u_range"]], "length_m": round(dsn["facade"].length, 3),
            "pergola": dsn["pergola"], "ledger_z_m": round(dsn["facade"].vb + dsn["facade"].bend_rise, 3) if dsn["pergola"] else None,
            "levels": [[name, round(v, 3)] for name, v in dsn["levels"]],
        },
        "bundles": [{"u_m": round(b["u"], 3), "strips": b["n"], "leaning_back": b["n_left"], "face_at": dsn["facade"].on_face(b["u"])[0] or "corner",
                     "plan_m": [round(c, 3) for c in dsn["facade"].frame(b["u"], 0.0)[0][:2]]} for b in dsn["bundles"]],
        "strip_ends": dict(ends),
        "stopped_to_keep_it_makeable": [{"strip": st.id, "at_m": round(st.v_end, 2), "why": st.cut_by} for st in strips if st.cut_by],
        "strips_left_out": [x for x in dsn["removed"] if x["why"] != NO_ROOM],  # given up to keep the lattice makeable
        "strips_not_grown": [x for x in dsn["removed"] if x["why"] == NO_ROOM],  # no room to branch inside the strips outside them: the tree has that many fewer
        "counts": {f: len(g) for f, g in sorted(fam.items())},
        "joints_by_kind": dict(sorted(kinds.items())),
        "laps": len(laps),
        "smallest_crossing_deg": min((j.angle_deg for j in laps), default=None),
        "laps_crowded_within_0_2_m": crowded,
        "scarfs": kinds.get("scarf", 0),
        "families": families,
        "max_twist_deg_per_m": max(v["max_twist_deg_per_m"] for v in families.values()),
        "reviews": [{"id": j.id, "kind": j.kind, "review": j.review} for j in joints if j.review],
        "ties": {"count": len(dsn["ties"]), "what": TIE, "on_rails": sum(1 for t in dsn["ties"] if t["note"] == "rail"), "on_strips": sum(1 for t in dsn["ties"] if t["note"] == "strip"),
                 "per_level": {name: sum(1 for t in dsn["ties"] if t["id"].split(".")[2] == name) for name, _ in dsn["levels"]}},
        "ledger": LEDGER if dsn["ledgers"] else None,
        "rails": [{"id": r["id"], "level": r["level"], "u_m": [round(r["u0"], 2), round(r["u1"], 2)], "heads": len(r["heads"]), "balcony": r["balcony"], "trough": r["trough"]} for r in dsn["rails"]],
        "character": {"name": s["character"], "crown": s["crown"], "wall": s["wall"], "windows": s["windows"], "climbers": dsn["climbers"]},
        "strips_per_bundle": [{"at_foot": b["n"] - sum(1 for x in dsn["removed"] if f".b{bi}q" in x["strip"]), "above_half_height": sum(1 for st in strips if st.bundle == bi and st.v_end > dsn["top_v"] / 2.0),
                               "at_the_top": sum(1 for st in strips if st.bundle == bi and st.end in ("top", "ledger"))} for bi, b in enumerate(dsn["bundles"])],
        "balconies": sum(1 for r in dsn["rails"] if r["balcony"]),
        "openings_fitted_round_the_strips": layout["openings"],
        "shops": dsn["shops"],
        "panels": layout["panels"],
        "panel_count": len(layout["panels"]),
        "timber_faces_at_0_2_m": timber_faces,
        "limits": LIMITS,
        "members": per_member,
    }


# ---- the picture: the block, balconies and plants ------------------------------------------------------------

GLASS = (104, 116, 120)
SHOP = (150, 166, 170)
DOOR = (96, 84, 70)
FRAME = (120, 96, 72)
SLAB = (238, 232, 220)
SOIL = (74, 56, 40)
TROUGH = (176, 136, 96)
STEEL = (118, 122, 126)
PAVING = (214, 210, 200)
LEAF_CLEAR_M = 0.03  # no leaf comes nearer the building's walls, floors or roofs than this
GREENS = [(72, 104, 54), (92, 124, 60), (58, 90, 50), (112, 138, 70), (84, 116, 78), (100, 120, 52), (66, 98, 70)]
WISTERIA = [(170, 150, 210), (190, 172, 222), (150, 130, 196)]
HYDRANGEA = [(238, 234, 222), (228, 226, 210)]
CLEMATIS = [(222, 160, 168), (196, 150, 196)]
AUTUMN = [(168, 84, 52), (190, 112, 58)]  # a few turning leaves on the vine
FLOWERS = [(240, 236, 226), (186, 160, 204), (222, 160, 168), (236, 214, 150)] + HYDRANGEA + CLEMATIS + AUTUMN  # every plant colour that is not green
# The CLT's finish: wall, reveal, panel joint, slab edge, slab soffit.
WALLS = {
    "natural": [(232, 220, 197), (224, 210, 184), (150, 132, 108), (220, 206, 180), (200, 186, 160)],
    "limewash": [(238, 235, 228), (226, 222, 212), (172, 166, 156), (228, 224, 214), (208, 204, 194)],
    "larch": [(216, 188, 148), (206, 177, 136), (150, 120, 88), (230, 216, 192), (208, 190, 162)],  # natural larch cladding, warm honey
    "silvered": [(184, 172, 154), (172, 160, 142), (112, 102, 88), (222, 212, 196), (200, 190, 172)],  # timber left to weather, grey with the warmth still in it (a dark brown stain read as brick, a cold grey as concrete)
}
# The climbers, as drawn: leaf greens, leaf size (m), how thick they grow at the foot, the height
# over which they thin (so most are thick low and thin high), how high they reach at most, and
# their flowers (colours, share of leaves, and how they hang).
CLIMBERS = {
    "ivy": {"greens": [(52, 82, 44), (60, 92, 50), (46, 74, 42), (66, 96, 56)], "size": (0.1, 0.2), "thick": 1.3, "thin_m": 11.0, "reach_m": 24.0, "flowers": None},
    "wisteria": {"greens": [(110, 140, 70), (124, 150, 78), (98, 128, 62)], "size": (0.14, 0.26), "thick": 0.8, "thin_m": 14.0, "reach_m": 22.0, "flowers": (WISTERIA, 0.2, "hang")},
    "hydrangea": {"greens": [(80, 116, 60), (92, 126, 66), (72, 106, 56)], "size": (0.16, 0.28), "thick": 1.0, "thin_m": 7.0, "reach_m": 13.0, "flowers": (HYDRANGEA, 0.16, "head")},
    "vine": {"greens": [(104, 128, 54), (118, 134, 58), (92, 118, 50)], "size": (0.18, 0.32), "thick": 0.75, "thin_m": 16.0, "reach_m": 26.0, "flowers": (AUTUMN, 0.07, "leaf")},
    "clematis": {"greens": [(96, 132, 66), (108, 140, 74)], "size": (0.1, 0.18), "thick": 0.7, "thin_m": 9.0, "reach_m": 16.0, "flowers": (CLEMATIS, 0.14, "star")},
}
FACE_BUDGET = 150000


def preview_faces(spec: dict, members, report) -> list:
    """The CLT block, balconies, troughs, beds and plants as (corners, rgb) faces, for scripts/street_preview.py."""
    dsn = _design(spec)
    s, block, facade = dsn["spec"], dsn["block"], dsn["facade"]
    faces = []
    CLT, CLT2, JOINT, SLAB_EDGE, SOFFIT = WALLS[s["wall"]]  # the block's finish

    def quad(a, b, c, d, tone, both=False):
        faces.append(([a, b, c, d], tone))
        if both:
            faces.append(([d, c, b, a], tone))

    def box(p0, ex, ey, ez, tone):
        c = [tuple(p0[k] + i * ex[k] + j * ey[k] + l * ez[k] for k in range(3)) for l in (0, 1) for j in (0, 1) for i in (0, 1)]
        for f in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)):
            quad(*[c[i] for i in f], tone)

    def flat(x0, x1, y0, y1, z, tone, step=1.5, both=False):
        nx, ny = max(1, math.ceil((x1 - x0) / step)), max(1, math.ceil((y1 - y0) / step))
        for i in range(nx):
            for j in range(ny):
                a, b = x0 + (x1 - x0) * i / nx, x0 + (x1 - x0) * (i + 1) / nx
                c, d = y0 + (y1 - y0) * j / ny, y0 + (y1 - y0) * (j + 1) / ny
                quad((a, c, z), (b, c, z), (b, d, z), (a, d, z), tone, both)

    def wall(f_corner, e, n, length, z0, z1, holes, joints, glass=GLASS, reveal=0.28):
        def p(sx, z, out=0.0):
            return (f_corner[0] + e[0] * sx + n[0] * out, f_corner[1] + e[1] * sx + n[1] * out, z)

        xs = {0.0, length} | {h[0] for h in holes} | {h[1] for h in holes} | set(joints)
        xs = sorted(x for x in xs if 0 <= x <= length)
        fine = []
        for a, b in zip(xs, xs[1:]):
            k = max(1, math.ceil((b - a) / 1.5))
            fine += [a + (b - a) * i / k for i in range(k)]
        fine.append(length)
        zs = sorted({z0, z1} | {min(max(h[2], z0), z1) for h in holes} | {min(max(h[3], z0), z1) for h in holes})
        zf = []
        for a, b in zip(zs, zs[1:]):
            k = max(1, math.ceil((b - a) / 1.6))
            zf += [a + (b - a) * i / k for i in range(k)]
        zf.append(z1)
        for a, b in zip(fine, fine[1:]):
            for c, d in zip(zf, zf[1:]):
                sm, zm = 0.5 * (a + b), 0.5 * (c + d)
                if any(h[0] < sm < h[1] and h[2] < zm < h[3] for h in holes):
                    continue
                quad(p(a, c), p(b, c), p(b, d), p(a, d), CLT)
        for s0, s1, zb, zt, kind in holes:
            r = -reveal
            quad(p(s0, zb), p(s0, zt), p(s0, zt, r), p(s0, zb, r), CLT2)
            quad(p(s1, zb, r), p(s1, zt, r), p(s1, zt), p(s1, zb), CLT2)
            quad(p(s0, zt), p(s1, zt), p(s1, zt, r), p(s0, zt, r), CLT2)
            if zb > z0 + 0.01:
                quad(p(s0, zb, r), p(s1, zb, r), p(s1, zb), p(s0, zb), (240, 232, 214))
            k = max(1, math.ceil((s1 - s0) / 1.4))
            tone = glass if kind != "door" else (GLASS if s1 - s0 > 1.6 else (110, 96, 80))
            for i in range(k):
                a, b = s0 + (s1 - s0) * i / k, s0 + (s1 - s0) * (i + 1) / k
                quad(p(a, zb, r), p(b, zb, r), p(b, zt, r), p(a, zt, r), tone)
            bars = [s0 + (s1 - s0) * i / k for i in range(1, k)] if s1 - s0 > 1.9 else []
            for x in bars:
                quad(p(x - 0.03, zb, r + 0.02), p(x + 0.03, zb, r + 0.02), p(x + 0.03, zt, r + 0.02), p(x - 0.03, zt, r + 0.02), FRAME)
        for x in joints:  # panel joints, broken at the openings
            cuts = sorted((h[2], h[3]) for h in holes if h[0] - 0.02 < x < h[1] + 0.02)
            z = z0
            for zb, zt in cuts + [(z1, z1)]:
                if zb - z > 0.05:
                    quad(p(x - 0.014, z, 0.006), p(x + 0.014, z, 0.006), p(x + 0.014, zb, 0.006), p(x - 0.014, zb, 0.006), JOINT)
                z = max(z, zt)

    layout = _layout(dsn)
    x0, x1, y0, y1 = block.top_box()
    for wl in layout["walls"]:
        f = block.faces[wl["face"]]
        if wl.get("top"):
            corner = {"south": (x0, y0), "east": (x1, y0), "north": (x1, y1), "west": (x0, y1)}[wl["face"]]
            wall(corner, f.e, f.n, wl["length"], wl["z0"], wl["z1"], wl["holes"], wl["joints"])
            continue
        wall(f.corner, f.e, f.n, f.length, wl["z0"], wl["z1"], wl["holes"], wl["joints"], glass=SHOP if wl["storey"] == 0 and wl["face"] in dsn["shops"] else GLASS, reveal=0.4 if wl["storey"] == 0 else 0.28)
        if wl["storey"] == 0 and wl["face"] in dsn["shops"]:  # doors in the shopfronts, a fascia above
            for door in dsn["shops"][wl["face"]]["doors"]:
                if door:
                    a, b = door
                    quad(f.at(a, 0.02, -0.37), f.at(b, 0.02, -0.37), f.at(b, 2.5, -0.37), f.at(a, 2.5, -0.37), DOOR)
            quad(f.at(0, 3.55), f.at(f.length, 3.55), f.at(f.length, 3.55, 0.05), f.at(0, 3.55, 0.05), CLT2)
    # slab edges at every floor, a little proud; the parapet round the terrace; roofs
    for name in FACE_ORDER:
        f = block.faces[name]
        levels = block.floors if name in block.setback_faces else block.floors + [block.roof]
        for z in levels:
            k = max(1, math.ceil(f.length / 1.5))
            for i in range(k):
                a, b = f.length * i / k, f.length * (i + 1) / k
                quad(f.at(a, z - 0.3, 0.04), f.at(b, z - 0.3, 0.04), f.at(b, z + 0.05, 0.04), f.at(a, z + 0.05, 0.04), SLAB_EDGE)
                quad(f.at(a, z - 0.3), f.at(b, z - 0.3), f.at(b, z - 0.3, 0.04), f.at(a, z - 0.3, 0.04), SOFFIT)
        top = block.terrace + 1.1 if name in block.setback_faces else block.roof + 0.3
        base = block.terrace + 0.05 if name in block.setback_faces else block.roof + 0.05
        wall(f.corner, f.e, f.n, f.length, base, top, [], [])
        k = max(1, math.ceil(f.length / 1.5))
        for i in range(k):
            a, b = f.length * i / k, f.length * (i + 1) / k
            quad(f.at(a, top, 0.0), f.at(b, top, 0.0), f.at(b, top, -0.25), f.at(a, top, -0.25), SLAB_EDGE)
    cx, cy = block.centre
    X0, X1, Y0, Y1 = cx - block.hx, cx + block.hx, cy - block.hy, cy + block.hy
    if block.top_height > 0:
        flat(X0, X1, Y0, Y1, block.terrace + 0.05, (214, 204, 184))
        flat(x0, x1, y0, y1, block.roof + 0.3, (226, 220, 206))
        for name, (a, b, e, n) in {"south": ((x0, y0), x1 - x0, (1, 0), (0, -1)), "east": ((x1, y0), y1 - y0, (0, 1), (1, 0))}.items():
            if name in block.setback_faces:
                k = max(1, math.ceil(b / 1.5))
                for i in range(k):
                    p0 = (a[0] + e[0] * b * i / k, a[1] + e[1] * b * i / k)
                    p1 = (a[0] + e[0] * b * (i + 1) / k, a[1] + e[1] * b * (i + 1) / k)
                    quad((p0[0] + n[0] * 0.05, p0[1] + n[1] * 0.05, block.roof), (p1[0] + n[0] * 0.05, p1[1] + n[1] * 0.05, block.roof),
                         (p1[0] + n[0] * 0.05, p1[1] + n[1] * 0.05, block.roof + 0.3), (p0[0] + n[0] * 0.05, p0[1] + n[1] * 0.05, block.roof + 0.3), SLAB_EDGE)
    else:
        flat(X0, X1, Y0, Y1, block.roof + 0.3, (226, 220, 206))
    flat(X0 - 3.0, X1 + 3.0, Y0 - 3.0, Y0, -0.02, PAVING, 3.0)
    flat(X1, X1 + 3.0, Y0, Y1 + 0.0, -0.02, PAVING, 3.0)

    # ties: steel, drawn over the members' own sweep so they read grey
    for t in dsn["ties"]:
        p, n = facade.frame(t["u"], t["v"])
        wallp = facade.wall(t["u"], t["v"])
        host_d = 0.1
        end = (p[0] - n[0] * host_d, p[1] - n[1] * host_d)
        ex = (end[0] - wallp[0], end[1] - wallp[1], 0.0)
        side = (-n[1] * 0.0375, n[0] * 0.0375, 0.0)
        box((wallp[0] - side[0], wallp[1] - side[1], t["v"] - 0.0375), ex, (2 * side[0], 2 * side[1], 0.0), (0.0, 0.0, 0.075), STEEL)
        box((wallp[0] - side[0] * 2.4, wallp[1] - side[1] * 2.4, t["v"] - 0.09), (n[0] * 0.02, n[1] * 0.02, 0.0), (4.8 * side[0], 4.8 * side[1], 0.0), (0.0, 0.0, 0.18), STEEL)

    # balconies: a deck from the slab edge to the rail; and on every rail a planter, on the deck's
    # outer edge or, where there is no balcony, hung on the rail itself
    troughs = []
    for r in dsn["rails"]:
        if not (r["balcony"] or r["trough"]):
            continue
        z = r["v"] + 0.15 if r["balcony"] else r["v"] + 0.1
        u = r["u0"] + 0.1
        while u < r["u1"] - 0.1 - 1e-6:
            v_ = min(r["u1"] - 0.1, u + (0.4 if facade.piece(u).kind == "curve" or facade.piece(min(r["u1"], u + 1.2)).kind == "curve" else 1.2))
            pa, na = facade.frame(u, z)
            pb, nb = facade.frame(v_, z)
            ao = (pa[0] - na[0] * 0.12, pa[1] - na[1] * 0.12, z)
            bo = (pb[0] - nb[0] * 0.12, pb[1] - nb[1] * 0.12, z)
            if r["balcony"]:
                ai, bi = facade.wall(u, z), facade.wall(v_, z)
                quad(ai, bi, bo, ao, SLAB, both=True)
                dn = 0.2
                quad((ao[0], ao[1], z - dn), (bo[0], bo[1], z - dn), bo, ao, (222, 214, 198), both=True)
                quad((ai[0], ai[1], z - dn), (bi[0], bi[1], z - dn), (bo[0], bo[1], z - dn), (ao[0], ao[1], z - dn), (210, 202, 186), both=True)
            if r["trough"]:
                ti = 0.42
                a0 = (ao[0] - na[0] * ti, ao[1] - na[1] * ti, z)
                b0 = (bo[0] - nb[0] * ti, bo[1] - nb[1] * ti, z)
                h = 0.48
                quad(ao, bo, (bo[0], bo[1], z + h), (ao[0], ao[1], z + h), TROUGH, both=True)
                quad(a0, b0, (b0[0], b0[1], z + h), (a0[0], a0[1], z + h), TROUGH, both=True)
                quad((a0[0], a0[1], z + h * 0.9), (b0[0], b0[1], z + h * 0.9), (bo[0], bo[1], z + h * 0.9), (ao[0], ao[1], z + h * 0.9), SOIL, both=True)
                if not r["balcony"]:
                    quad(a0, b0, bo, ao, TROUGH, both=True)
            u = v_
        if r["trough"]:
            troughs.append((r["u0"] + 0.1, r["u1"] - 0.1, z, r["balcony"]))
    # beds round each bundle's foot
    for b in dsn["bundles"]:
        half = b["n"] * dsn["pitch"] / 2.0 + 0.5
        pa, na = facade.frame(b["u"] - half, 0.0)
        pb, nb = facade.frame(b["u"] + half, 0.0)
        ia = (pa[0] - na[0] * 0.5, pa[1] - na[1] * 0.5, 0.0)
        ib = (pb[0] - nb[0] * 0.5, pb[1] - nb[1] * 0.5, 0.0)
        oa = (pa[0] + na[0] * 0.5, pa[1] + na[1] * 0.5, 0.0)
        ob = (pb[0] + nb[0] * 0.5, pb[1] + nb[1] * 0.5, 0.0)
        hh = 0.42
        up = lambda q: (q[0], q[1], hh)
        quad(oa, ob, up(ob), up(oa), (150, 138, 120), both=True)
        quad(ib, ia, up(ia), up(ib), (150, 138, 120), both=True)
        quad(ia, oa, up(oa), up(ia), (150, 138, 120), both=True)
        quad(ob, ib, up(ib), up(ob), (150, 138, 120), both=True)
        quad(up(ia), up(ib), up(ob), up(oa), SOIL, both=True)

    # plants. Each bundle carries its own climber, neighbours different; a climber is thick at the
    # foot and thins as it climbs, each strip planted to its own height (some upper timber stays
    # bare); climbers also grow up from every planter, trailing plants hang from the troughs, shrubs
    # stand in the beds at the trunks' feet, and the pergola is covered
    budget = int(FACE_BUDGET * 0.96) - len(faces) - int((report or {}).get("timber_faces_at_0_2_m") or sum(4 * math.ceil(m.path.length / 0.2) + 2 for m in members))
    budget = max(4000, min(55000, budget))
    prng = random.Random(s["seed"] * 104729 + 3)
    phase = [prng.uniform(0, 6.28) for _ in range(6)]
    leaves = []
    climber_of = dict(enumerate(dsn["climbers"]))

    def patch(u, z):
        return 0.6 + 0.4 * math.sin(0.37 * u + phase[0]) * math.sin(0.29 * z + phase[1]) + 0.25 * math.sin(0.9 * u + 0.6 * z + phase[2])

    def green(z, bright=0.0, greens=GREENS):
        g = greens[prng.randrange(len(greens))]
        return tuple(int(max(0, min(255, g[k] + prng.gauss(0, 6) + bright * (18, 20, 6)[k]))) for k in range(3))

    def leaf(p, n, size, tone, over=None):
        """One leaf, unless it would be inside the building or below the ground, or (for a shrub) not
        over the roof or terrace it grows on: a plant never grows through the building."""
        nn = [n[k] + prng.gauss(0, 0.45) for k in range(3)]
        ln = math.sqrt(sum(c * c for c in nn)) or 1.0
        nn = [c / ln for c in nn]
        r = [prng.gauss(0, 1) for _ in range(3)]
        a = (nn[1] * r[2] - nn[2] * r[1], nn[2] * r[0] - nn[0] * r[2], nn[0] * r[1] - nn[1] * r[0])
        la = math.sqrt(sum(c * c for c in a)) or 1.0
        a = tuple(c / la for c in a)
        b = (nn[1] * a[2] - nn[2] * a[1], nn[2] * a[0] - nn[0] * a[2], nn[0] * a[1] - nn[1] * a[0])
        L, W = size, size * prng.uniform(0.45, 0.7)
        pts = [tuple(p[k] - a[k] * L * 0.5 for k in range(3)), tuple(p[k] - a[k] * L * 0.05 - b[k] * W * 0.5 for k in range(3)),
               tuple(p[k] + a[k] * L * 0.5 for k in range(3)), tuple(p[k] - a[k] * L * 0.05 + b[k] * W * 0.5 for k in range(3))]
        if any(q[2] < 0.0 or block.inside(q, LEAF_CLEAR_M) for q in pts):
            return
        if over is not None and not all(over(q) for q in pts):
            return
        leaves.append((pts, tone))

    def flower(p, n, sp, z):
        """A climber's flower at p: wisteria hangs, hydrangea holds a flat head, clematis a star, a vine turns a leaf."""
        tones, _, how = sp["flowers"]
        if how == "hang":
            hang = prng.uniform(0.25, 0.5)
            for i in range(6):
                leaf((p[0] + prng.gauss(0, 0.03), p[1] + prng.gauss(0, 0.03), p[2] - 0.08 - hang * i / 6), (n[0] + 0.3, n[1], 0.2), 0.09, tones[prng.randrange(len(tones))])
        elif how == "head":
            for _ in range(5):
                leaf((p[0] + prng.gauss(0, 0.06), p[1] + prng.gauss(0, 0.06), p[2] + prng.gauss(0, 0.04)), (n[0], n[1], 0.8), 0.08, tones[prng.randrange(len(tones))])
        elif how == "star":
            leaf(p, n, 0.11, tones[prng.randrange(len(tones))])
        else:
            leaf(p, n, prng.uniform(*sp["size"]), tones[prng.randrange(len(tones))])

    strips = sorted(dsn["strips"], key=lambda x: x.id)
    # how high each strip is planted: most well up the trunk, some leaders left bare above the
    # middle floors, so the plants make the crown and the timber above it stays light
    planted = {}
    for st in strips:
        sp = CLIMBERS[climber_of[st.bundle]]
        r = prng.random()
        top = min(st.v_end, dsn["top_v"] + 0.3)
        planted[st.id] = min(top, sp["reach_m"] * (prng.uniform(0.25, 0.5) if r < 0.25 else prng.uniform(0.6, 1.05)))
    stations = []
    for st in strips:
        sp = CLIMBERS[climber_of[st.bundle]]
        k_step = max(1, int(0.12 / DV))
        for k in range(0, int(min(st.v_end, dsn["top_v"] + 0.3) / DV) + 1, k_step):
            u, z = st.us[k], k * DV
            rho = 0.0
            if z <= planted[st.id]:
                fade = _smooth((planted[st.id] - z) / 1.5)
                rho += 3.4 * sp["thick"] * math.exp(-z / sp["thin_m"]) * fade
            for t0, t1, tz, _ in troughs:  # climbing up from a planter the strip passes
                if t0 - 0.4 < u < t1 + 0.4 and tz - 0.2 < z < tz + 3.0:
                    rho += 1.6 * math.exp(-(z - tz) / 1.4)
            rho *= max(0.0, patch(u, z)) ** 1.4
            if rho > 0.0:
                stations.append((st, u, z, rho, sp))
    trough_len = sum(b - a for a, b, _, _ in troughs)
    pergola_len = sum(st.v_end - dsn["top_v"] for st in strips if st.end == "ledger")
    fixed = int(trough_len / 0.4 * 0.75 * 14 + trough_len / 0.4 * 4 + 300 * len(dsn["bundles"]) + pergola_len / 0.12 * 7.5 + 14 * 120 + 9 * 200)
    want = sum(st_rho for _, _, _, st_rho, _ in stations) * 1.1
    scale = max(0.15, min(4.5, (budget - fixed) / max(1.0, want)))
    for st, u, z, rho, sp in stations:
        cnt = int(rho * 1.1 * scale + prng.random())
        p, n = facade.frame(u, z)
        dirn = facade.base(u)[2]
        bloom_share = sp["flowers"][1] if sp["flowers"] else 0.0
        for _ in range(cnt):
            off = prng.uniform(0.02, 0.24)
            sw = prng.gauss(0, 0.17 + 0.05 * math.exp(-z / 6.0))
            q = (p[0] + n[0] * off + dirn[0] * sw, p[1] + n[1] * off + dirn[1] * sw, p[2] + prng.gauss(0, 0.06))
            if z > 1.5 and prng.random() < bloom_share * 0.6:
                flower(q, n, sp, z)
                continue
            size = prng.uniform(*sp["size"]) * (1.15 - 0.35 * min(1, z / 25))
            leaf(q, n, size, green(z, prng.random() * min(1, z / 25) * 0.6, sp["greens"]))
    for t0, t1, tz, balcony in troughs:  # trailing plants over the lips, some long and flowering, a mound in each trough
        u = t0 + prng.uniform(0, 0.4)
        while u < t1:
            base_p, n = facade.frame(u, tz + 0.46)
            if prng.random() < 0.75:
                ln = prng.uniform(0.3, 1.0) if prng.random() < 0.6 else prng.uniform(1.2, 2.4)
                bloom = prng.random() < 0.3
                tone_f = FLOWERS[prng.randrange(4)]
                steps = max(2, int(ln / 0.08 * scale ** 0.5))
                for i in range(steps):
                    t = i / (steps - 1)
                    q = (base_p[0] - n[0] * 0.15 + n[0] * (0.06 + 0.05 * math.sin(t * 3)) + prng.gauss(0, 0.05), base_p[1] - n[1] * 0.15 + n[1] * (0.06 + 0.05 * math.sin(t * 3)) + prng.gauss(0, 0.05), base_p[2] - t * ln + prng.gauss(0, 0.05))
                    leaf(q, n, prng.uniform(0.09, 0.17), tone_f if bloom and prng.random() < 0.3 else green(tz, 0.2))
            for _ in range(4):
                p2, n2 = facade.frame(u + prng.uniform(-0.3, 0.3), tz + 0.52 + prng.uniform(0, 0.3))
                inset = 0.12 + prng.uniform(0.0, 0.3)
                leaf((p2[0] - n2[0] * inset, p2[1] - n2[1] * inset, p2[2]), (n2[0], n2[1], 0.6), prng.uniform(0.15, 0.24), green(tz, 0.4))
            u += prng.uniform(0.22, 0.45)
    for bi, b in enumerate(dsn["bundles"]):  # the beds: low planting, and a shrub at each end
        half = b["n"] * dsn["pitch"] / 2.0 + 0.5
        for _ in range(120):
            p, n = facade.frame(b["u"] + prng.gauss(0, 0.6), 0.42 + abs(prng.gauss(0, 0.3)))
            off = prng.uniform(-0.5, 0.45)
            leaf((p[0] + n[0] * off, p[1] + n[1] * off, p[2]), (n[0], n[1], 0.5), prng.uniform(0.15, 0.26), green(0))
        for end in (-1, 1):
            p, n = facade.frame(b["u"] + end * (half - 0.35), 0.42)
            hgt = prng.uniform(0.6, 1.3)
            for _ in range(int(110 * hgt)):
                r, a = prng.uniform(0, 0.2 + 0.4 * hgt), prng.uniform(0, 6.28)
                lift = prng.uniform(0.0, 1.0)
                q = (p[0] + r * math.cos(a) * (1.0 - 0.4 * lift), p[1] + r * math.sin(a) * (1.0 - 0.4 * lift), 0.45 + lift * hgt)
                leaf(q, (math.cos(a), math.sin(a), 0.7), prng.uniform(0.14, 0.24), green(1, 0.3, GREENS[2:]) if bi % 2 else green(1, 0.0, GREENS[:3]))
    for st in strips:  # the pergola: covered by the tree's climber from the planter at the parapet, wisteria hanging
        if st.end != "ledger":
            continue
        sp = CLIMBERS["wisteria"]
        v = dsn["top_v"]
        while v < st.v_end:
            u = st.u_at(v)
            p, n = facade.frame(u, v)
            o = facade.base(u)[1]
            n = (o[0], o[1], -0.4)  # leaves hang toward the street, so they are seen from below
            for _ in range(4 if prng.random() < 0.6 else 6):
                spread = (prng.gauss(0, 0.22), prng.gauss(0, 0.22))
                q = (p[0] + n[0] * prng.uniform(0.0, 0.2) + spread[0], p[1] + n[1] * prng.uniform(0.0, 0.2) + spread[1], p[2] + n[2] * 0.12 + prng.gauss(0, 0.06))
                leaf(q, n, prng.uniform(*sp["size"]), green(26, 0.4, sp["greens"]))
            if v > facade.vb + 0.4 and prng.random() < 0.3:
                flower((p[0] + prng.gauss(0, 0.2), p[1] + prng.gauss(0, 0.2), p[2] - 0.1), n, sp, v)
            v += 0.12
    # shrubs on the terrace and the roof garden, each kept over what it grows on
    rx0, rx1, ry0, ry1 = block.top_box() if block.top_height > 0 else (X0, X1, Y0, Y1)

    def on_roof(q):
        return rx0 + 0.1 < q[0] < rx1 - 0.1 and ry0 + 0.1 < q[1] < ry1 - 0.1

    def on_terrace(q):
        return X0 + 0.15 < q[0] < X1 - 0.15 and Y0 + 0.15 < q[1] < Y1 - 0.15

    for _ in range(14):
        hx, hy = prng.uniform(x0 + 1, x1 - 1), prng.uniform(y0 + 1, y1 - 1)
        hgt = prng.uniform(0.4, 1.6)
        for _ in range(int(90 * hgt)):
            r, a = prng.uniform(0, 0.6 + 0.5 * hgt), prng.uniform(0, 6.28)
            leaf((hx + r * math.cos(a), hy + r * math.sin(a), block.roof + 0.2 + prng.uniform(0.0, 1) * hgt), (math.cos(a), math.sin(a), 0.9), prng.uniform(0.18, 0.3), green(27, 0.6), over=on_roof)
    if block.top_height > 0:
        for _ in range(9):
            if prng.random() < 0.6 and "south" in block.setback_faces:
                hx, hy = prng.uniform(X0 + 1, X1 - 2), Y0 + prng.uniform(0.6, block.setback - 0.6)
            else:
                hx, hy = X1 - prng.uniform(0.6, block.setback - 0.6), prng.uniform(Y0 + 1, Y1 - 1)
            hgt = prng.uniform(0.6, 2.2)
            for _ in range(int(100 * hgt)):
                r, a = prng.uniform(0, 0.5 + 0.35 * hgt), prng.uniform(0, 6.28)
                leaf((hx + r * math.cos(a), hy + r * math.sin(a), block.terrace + 0.1 + prng.uniform(0.1, 1) * hgt), (math.cos(a), math.sin(a), 0.7), prng.uniform(0.16, 0.28), green(24, 0.6), over=on_terrace)
    return faces + leaves


if __name__ == "__main__":
    import sys

    with open(sys.argv[1], encoding="utf-8") as fh:
        _, _, rep = build_clt_block(json.load(fh))
    for key in ("members", "panels", "shops", "rails"):
        rep.pop(key)
    print(json.dumps(rep, indent=1, default=str))
