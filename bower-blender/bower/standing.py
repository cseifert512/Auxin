"""Does the timber stand by itself, and how far does it move? A first, rough answer, for timber alone.

This is a sieve to put a design through before an engineer sees it, and never a sign-off. It
may say a design does not stand; it can never say that one does. Its answer is `no` or
`unknown`, and never fine or costs.

What it does
------------
Every timber line becomes a chain of straight beams between points along its curve, about
STEP_M apart, with a point added wherever a meeting, a foot or a given load falls on the line.
Each beam has the line's rectangular section, faced as the line faces there, and the twelve
ways its two ends can move (three shifts and three turns each). The beams are put together by
the direct stiffness method and solved, linear and elastic, for the timber's own weight and
for any loads given.

The beams are Timoshenko beams: they count the timber's give in shear as well as in bending.
Timber is soft in shear (its shear modulus is about a seventeenth of its stiffness along the
grain, against about two fifths for steel), so a short deep timber bends noticeably more than
the plain (Euler-Bernoulli) beam says. The element used is the exact one for a straight
prismatic Timoshenko beam (Przemieniecki's), so a chain of them is exact at its points for loads
at the points and for a load spread evenly along each beam.

Line ends that name the same node (a line's `nodes`, start then end) are drawn jointed there
and are joined at that point. Joints the structure states (its `meetings`: lap, bolted and
splice at the one point, bound over over_m centred on at_m) are joined too. Then where timbers
were found to meet (`meetings`, in the shape bower/meetings.py gives) a meeting whose word is
crossing or touching joins the two lines at that point (its at_m on each); running_together joins
them at points about STEP_M apart along the stretch they run together (from_m to to_m on each,
paired end to end the way the two run; where those are not given, over_m centred on at_m); near
joins nothing. Two joined points that
are apart (a touching meeting has a gap) are joined through a stiff arm between them. A foot
is a support at its line's end.

Two things nobody yet knows are bounded, not guessed. Every answer is worked out four times:

    every joint stiff (it carries moment fully), or every joint a pin (it carries none, about
    any axis), and every foot held fully, or every foot a pin.

The truth of a real joint or foot lies somewhere between. Where a case is a mechanism (a part
of the structure is free to move with nothing resisting, so under its load it would fall) that
is found from the stiffness itself, not by letting the solver blow up: the stiffness is solved
twice with a whisker of stiffness added to every freedom, a different whisker each time. What
moves elastically hardly changes between the two; what is free moves ten times as far with a
whisker ten times as small. The lines that move so are named. A free motion that the load does
not drive (a straight timber pinned at both ends, free to spin about its own length) is told as
loose, not as falling. Any other free motion the load does not drive at first (a frame on two
pinned feet tipping about the line between them) is counted as falling: the load would drive
it once it had moved, and a linear sum cannot tell tipping over from swinging back.

What it says
------------
`no` where, in the kindest case that stands (the one whose largest bending stress is least), a
bending stress is more than the timber's characteristic bending strength with no safety factor
at all; or where every case falls. `unknown` otherwise. Bending about the section's two axes is
put together as EN 1995-1-1 6.1.6 does (with km). The stress is taken at each beam's ends.

What it does not do: no load combinations, no safety factors, no factor for how long a load
lasts or how wet the timber is, no creep, no buckling or any other instability, no strength in
any joint or foot, no wind, snow or people unless they are given as loads, no counting-down of
curved glulam's strength, no shear or axial stress check. No living wood is in it: a plant
is neither load nor support here unless somebody gives it as a load.

Every material figure is from a book (book/standing.json) and every note names the figures it
rests on. Every given load must say how far it is to be trusted (its standing).

The trees, year by year (`living`, check standing.living). For each phase, two bounds. Lower:
living wood carries nothing; the timber alone, with the stems' weight on it where the plants'
voice gives their kind's weight. Upper: everything the design hopes for has happened; every
stem that counts as planned by then (bower/counts.py) is a round beam at its counts thickness,
at the low end of its kind's green stiffness, where structure.stem_points puts it, held to its
timber at every tie by a link that carries force and no moment, and every bond planned tested
by then joins its two stems. Each bound is solved four ways as the timber is, and says how far
it moves and its first natural frequency (lumped masses). Green wood's figures come only from
the plants' voice, run inside this one; its shear stiffness is taken at the timber's share of
its stiffness, a guess. A phase where no stem counts is solved once.

Paint says only what a designer can act on: no over the stretch that fails, nothing elsewhere.

It is a voice at the table (bower/voices.py), run as its own program, because the table runs
inside Blender, whose Python has no scipy:

    python <repo>/bower-blender/bower/standing.py <working folder>

reads the folder, finds where its timbers meet (bower/meetings.py, `find`), and prints one
bower.voice/1 object. It never imports into the table's own process.

Needs numpy and scipy. No bpy.
"""
from __future__ import annotations

if __name__ == "__main__" and not __package__:  # run as a file: be the bower package's module
    import sys as _sys
    from pathlib import Path as _Path

    _sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))
    import bower  # noqa: F401

    __package__ = "bower"

import math
import os
from dataclasses import dataclass, field
from pathlib import Path

try:
    import numpy as np
    import scipy.sparse as sp
    import scipy.sparse.linalg as spla
except ImportError as _missing:  # as a voice, say so in words; imported, fail as any import does
    if __name__ != "__main__":
        raise
    MISSING = _missing
else:
    MISSING = None

from . import counts
from . import notes as N
from . import structure
from .book import Book
from .book import read as read_book
from .structure import STATUSES, Structure

CHECK = "standing.timber"
ASKS = "Does the timber stand by itself, and how far does it move?"
BOOK_DIR_VARIABLE = "BOWER_STANDING_BOOK_DIR"  # where to look for standing.json instead of bower-blender/book (tests point it at a book of their own, or at nothing)
BOOK_PATH = Path(os.environ.get(BOOK_DIR_VARIABLE) or Path(__file__).resolve().parents[1] / "book") / "standing.json"
FIGURES = ("timber.class", "timber.E_mean_n_per_m2", "timber.G_mean_n_per_m2", "timber.density_kg_per_m3", "timber.fm_k_n_per_m2", "timber.km", "gravity_m_per_s2")

LABELS = {  # how each figure is named and shown where every answer's figures are said once
    "timber.E_mean_n_per_m2": ("Stiffness along the grain", 1e-6, "N/mm2"),
    "timber.G_mean_n_per_m2": ("Shear stiffness", 1e-6, "N/mm2"),
    "timber.density_kg_per_m3": ("Density", 1.0, "kg/m3"),
    "timber.fm_k_n_per_m2": ("Characteristic bending strength", 1e-6, "N/mm2"),
    "timber.km": ("Share of the second axis's bending counted (km)", 1.0, ""),
    "gravity_m_per_s2": ("Gravity", 1.0, "m/s2"),
}

STEP_M = 0.2  # how far apart the points of a line's chain of beams are, at most
PAINT_STEP_M = 0.1  # how far apart a line is painted
SNAP_M = 0.3 * STEP_M  # a point of the even chain this near a meeting, foot or load gives way to it
SAME_M = 1e-3  # two points on one line nearer than this are one point
SHEAR_SHAPE = 5.0 / 6.0  # the share of a rectangle's area that carries shear evenly: geometry, not a timber figure
ROUND_SHEAR_SHAPE = 0.9  # and of a solid circle's: geometry, not a plant figure
PUSH_FIGURE = "push.share"  # the book's share of its weight pushed sideways; where the book has none it is not pushed
PUSH_WAYS = ((1.0, 0.0, 0.0), (-1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, -1.0, 0.0))  # the four ways it is pushed, in plan: east, west, north, south
PUSH_WORDS = ("east", "west", "north", "south")
WHISKERS = (1e-12, 1e-11)  # the two whiskers of stiffness added to every freedom, as shares of its own stiffness
FREE_SHARE = 0.5  # a motion that grows by more than this share between the two whiskers is free (a pure one grows by 0.9)
NEARLY_SHARE = 0.1  # where nothing is bent to its strength, a piece moving more than this share of the whole's size is taken as not held too (this tool's own)
NOT_HELD_SHARE = 0.25  # a piece that moves more than this share of the whole frame's size (or of its own length, where longer) in a case is not held in it: a mechanism or nearly one, and no figure is given; a tenth catches posts merely bent past their strength, which the strength already says (a line of this tool's own)
MOVES_SHARE = 1e-3  # a line whose free motion is more than this share of the most any line moves is named as moving
TOPPLE_SHARE = 1e-6  # a free motion that shifts points of the centrelines by more than this share of (its turn x the structure's size) is not a spin in place
LOST_S = 14000  # beams' worth of losing joints one at a time, shared out by the model's size (the lines are always tried): fixed, so the same folder gives the same answer
LIVING_LOST_S = 8000  # beams' worth of asking what losing one bond does, with the trees at their most, shared out the same way
LOST_LEAST = 3
PLANTS_TIMEOUT_S = 8.0  # how long the plants' voice is waited for, inside this one

CASES = (("stiff", "fixed"), ("stiff", "pinned"), ("pinned", "fixed"), ("pinned", "pinned"))
CASE_WORDS = {
    ("stiff", "fixed"): "every joint stiff and every foot held fully",
    ("stiff", "pinned"): "every joint stiff and every foot a pin",
    ("pinned", "fixed"): "every joint a pin and every foot held fully",
    ("pinned", "pinned"): "every joint a pin and every foot a pin",
}
SIEVE = "This is a rough sieve, not an engineer's check: it can say a design does not stand, never that it does."


class StandingError(ValueError):
    """A load or a meeting the check cannot use, named."""


# --- the stick model -----------------------------------------------------------------------


@dataclass
class Frame:
    """Points, the straight beams between them, the joints that tie points together, and the feet.

    Built by `node` and `beam`, or from a structure by `frame_of`. Units are metres and newtons.
    """

    points: list = field(default_factory=list)  # (x, y, z)
    node_line: list = field(default_factory=list)  # the line each point is on
    node_at: list = field(default_factory=list)  # and how far along it
    beams: list = field(default_factory=list)  # (i, j, width axis hint, width, depth, line, arc length or None)
    joints: list = field(default_factory=list)  # pairs of points tied together
    roots: list = field(default_factory=list)
    alone: list = field(default_factory=list)  # stems standing where their timber was taken away  # points held as a pin in every case: the root of a stem whose timber is gone
    joint_labels: list = field(default_factory=list)  # for each pair, the joint it is part of, in words (one joint may tie several pairs)
    feet: list = field(default_factory=list)  # points that are feet
    stated_feet: dict = field(default_factory=dict)  # point -> "stiff" or "pin", where the foot's detail states how it holds
    joint_holds: dict = field(default_factory=dict)  # (point, point) of a joined pair -> "stiff" or "pin", where its meeting states how it holds
    moments: dict = field(default_factory=dict)  # point -> (Mx, My, Mz), N m: what a load hung off the centre line turns it by
    containers: dict = field(default_factory=dict)  # container id -> {"point", "weight_n", "arm_m", "face_m2", "beam"}: wet soil hung on it, in its years
    held_to: dict = field(default_factory=dict)  # point -> a stated tie to a block (a wall, a building): {"id", "line", "at_m", "to", "point", "holds"}, a support in every case
    forces: dict = field(default_factory=dict)  # point -> (Fx, Fy, Fz), N
    push_share: float | None = None  # where given, the share of its weight also pushed sideways, each of four ways in turn (loads 1 to 4 after its weight)
    per_m: dict = field(default_factory=dict)  # beam -> (qx, qy, qz), N/m, besides the timber's own weight
    joined: set = field(default_factory=set)  # lines joined to some other timber
    round_beams: dict = field(default_factory=dict)  # beam -> (diameter m, E, G, density): a round stem, not the timber
    ties: list = field(default_factory=list)  # (timber point, stem point): a tie that carries force and no moment, the timber's side holding the arm between them
    wind: list = field(default_factory=list)  # each a (beams, 3) push per m of arc, a load after its own weight (and after any sideways pushes)
    sources: dict = field(default_factory=dict)  # how many joints are drawn (a shared node), stated (a meeting in the structure) and found

    def node(self, point, line: str = "", at: float = 0.0) -> int:
        self.points.append(tuple(float(c) for c in point))
        self.node_line.append(line)
        self.node_at.append(float(at))
        return len(self.points) - 1

    def beam(self, i: int, j: int, width_axis, width: float, depth: float, line: str = "", arc: float | None = None) -> int:
        self.beams.append((i, j, tuple(float(c) for c in width_axis), float(width), float(depth), line, arc))
        return len(self.beams) - 1

    def push(self, i: int, force) -> None:
        self.forces[i] = tuple(a + float(b) for a, b in zip(self.forces.get(i, (0.0, 0.0, 0.0)), force))


def material(book: Book) -> dict:
    """The figures the solver uses, from the book."""
    return {
        "E": book.value("timber.E_mean_n_per_m2"),
        "G": book.value("timber.G_mean_n_per_m2"),
        "rho": book.value("timber.density_kg_per_m3"),
        "g": book.value("gravity_m_per_s2"),
        "fmk": book.value("timber.fm_k_n_per_m2"),
        "km": book.value("timber.km"),
    }


def torsion_constant(width: float, depth: float) -> float:
    """The torsion constant of a solid rectangle (Roark's approximation, within about half a percent of the exact series)."""
    a, c = max(width, depth), min(width, depth)
    return a * c**3 * (1.0 / 3.0 - 0.21 * (c / a) * (1.0 - c**4 / (12.0 * a**4)))


def _sym(k, r, c, v) -> None:
    k[:, r, c] = v
    k[:, c, r] = v


def _local_stiffness(L, A, Iy, Iz, J, E, G, shape=SHEAR_SHAPE):
    """Each beam's 12 by 12 stiffness in its own axes: x along it, y its width axis, z its depth axis.

    The freedoms are, at each end: shift along x, y, z, then turn about x, y, z. Timoshenko,
    the exact element for a straight prismatic beam.
    """
    m = len(L)
    k = np.zeros((m, 12, 12))
    ea, gj = E * A / L, G * J / L
    _sym(k, 0, 0, ea), _sym(k, 6, 6, ea), _sym(k, 0, 6, -ea)
    _sym(k, 3, 3, gj), _sym(k, 9, 9, gj), _sym(k, 3, 9, -gj)
    kga = shape * G * A
    # bending in the x-y plane: shift along y (1, 7), turn about z (5, 11), with Iz
    p = 12.0 * E * Iz / (kga * L**2)
    a = E * Iz / ((1.0 + p) * L**3)
    _sym(k, 1, 1, 12 * a), _sym(k, 7, 7, 12 * a), _sym(k, 1, 7, -12 * a)
    _sym(k, 1, 5, 6 * L * a), _sym(k, 1, 11, 6 * L * a), _sym(k, 5, 7, -6 * L * a), _sym(k, 7, 11, -6 * L * a)
    _sym(k, 5, 5, (4 + p) * L**2 * a), _sym(k, 11, 11, (4 + p) * L**2 * a), _sym(k, 5, 11, (2 - p) * L**2 * a)
    # bending in the x-z plane: shift along z (2, 8), turn about y (4, 10), with Iy
    p = 12.0 * E * Iy / (kga * L**2)
    b = E * Iy / ((1.0 + p) * L**3)
    _sym(k, 2, 2, 12 * b), _sym(k, 8, 8, 12 * b), _sym(k, 2, 8, -12 * b)
    _sym(k, 2, 4, -6 * L * b), _sym(k, 2, 10, -6 * L * b), _sym(k, 4, 8, 6 * L * b), _sym(k, 8, 10, 6 * L * b)
    _sym(k, 4, 4, (4 + p) * L**2 * b), _sym(k, 10, 10, (4 + p) * L**2 * b), _sym(k, 4, 10, (2 - p) * L**2 * b)
    return k


def _even_load(q, L):
    """What a load spread evenly along each beam (in its own axes, N/m) puts on its two ends: the fixed-end forces, exact for a Timoshenko beam too."""
    f = np.zeros((len(L), 12))
    for end in (0, 6):
        f[:, end : end + 3] = q * (L / 2.0)[:, None]
    m = L**2 / 12.0
    f[:, 5], f[:, 11] = q[:, 1] * m, -q[:, 1] * m
    f[:, 4], f[:, 10] = -q[:, 2] * m, q[:, 2] * m
    return f


@dataclass
class Solved:
    """One case of a frame, solved."""

    stands: bool
    free_lines: list  # lines that move freely in the motion the load drives, or would topple in (where it falls)
    loose_lines: list  # lines free only to spin about their own length, which the load does not drive
    how: str = "stands"  # stands | falls (the load drives a free motion) | topples (a free motion the load would drive once moved) | not held (it moves more than NOT_HELD_SHARE of a piece's length)
    shifts: np.ndarray | None = None  # (points, 6): each point's three shifts (m) and three turns (rad)
    ends: np.ndarray | None = None  # (beams, 12): the forces and moments at each beam's two ends, in its own axes
    sections: dict = field(default_factory=dict)  # A, Wy, Wz per beam
    reduced: tuple | None = None  # (stiffness on the free freedoms, the map from them to every freedom, which are free), for how it shakes


WORK = {"assembled": 0, "factorised": 0, "solved": 0, "modes": 0, "largest": 0}  # how much the sieve does: the same on any laptop at any load


def _counted_work_reset() -> None:
    for k in WORK:
        WORK[k] = 0


class _Counted:
    """A factorisation that counts its solves."""

    def __init__(self, lu):
        self.lu = lu

    def solve(self, rhs):
        WORK["solved"] += 1 if np.ndim(rhs) == 1 else np.shape(rhs)[1]
        return self.lu.solve(rhs)


def _lu(A):
    """Every factorisation the sieve does, counted, with the most unknowns it takes."""
    WORK["factorised"] += 1
    WORK["largest"] = max(WORK["largest"], int(A.shape[0]))
    return _Counted(spla.splu(A))


def assemble(frame: Frame, mat: dict) -> dict:
    """The beams' stiffness and loads put together, once for all four cases."""
    WORK["assembled"] += 1
    X = np.asarray(frame.points, dtype=float)
    n = len(X)
    bi = np.array([b[0] for b in frame.beams])
    bj = np.array([b[1] for b in frame.beams])
    hint = np.array([b[2] for b in frame.beams], dtype=float)
    width = np.array([b[3] for b in frame.beams])
    depth = np.array([b[4] for b in frame.beams])
    chord = X[bj] - X[bi]
    L = np.linalg.norm(chord, axis=1)
    if np.any(L < 1e-9):
        raise StandingError("two ends of a beam are at one point")
    arc = np.array([b[6] if b[6] is not None else l for b, l in zip(frame.beams, L)])
    ex = chord / L[:, None]
    ey = hint - np.sum(hint * ex, axis=1)[:, None] * ex
    ey /= np.linalg.norm(ey, axis=1)[:, None]
    ez = np.cross(ex, ey)
    R = np.stack([ex, ey, ez], axis=1)  # rows are the beam's own axes
    A = width * depth
    Iy, Iz = width * depth**3 / 12.0, depth * width**3 / 12.0
    J = np.array([torsion_constant(w, d) for w, d in zip(width, depth)])
    Wy, Wz = width * depth**2 / 6.0, depth * width**2 / 6.0
    E = np.full(len(L), mat["E"])
    G = np.full(len(L), mat["G"])
    rho = np.full(len(L), mat["rho"])
    shape = np.full(len(L), SHEAR_SHAPE)
    for b, (d, e, g, r) in frame.round_beams.items():  # a stem: a round section of living wood
        A[b], Iy[b], Iz[b], J[b] = math.pi * d**2 / 4.0, math.pi * d**4 / 64.0, math.pi * d**4 / 64.0, math.pi * d**4 / 32.0
        Wy[b] = Wz[b] = math.pi * d**3 / 32.0
        E[b], G[b], rho[b], shape[b] = e, g, r, ROUND_SHEAR_SHAPE
    k = _local_stiffness(L, A, Iy, Iz, J, E, G, shape)
    T = np.zeros((len(L), 12, 12))
    for blk in range(4):
        T[:, 3 * blk : 3 * blk + 3, 3 * blk : 3 * blk + 3] = R
    kg = np.transpose(T, (0, 2, 1)) @ k @ T

    # loads: the timber's own weight and any spread load, along each beam, scaled from its arc to its chord
    q = np.zeros((len(L), 3))
    q[:, 2] -= rho * mat["g"] * A
    for b, w in frame.per_m.items():
        q[b] += w
    q *= (arc / L)[:, None]
    dofs = np.concatenate([6 * bi[:, None] + np.arange(6), 6 * bj[:, None] + np.arange(6)], axis=1)
    rows = np.repeat(dofs, 12, axis=1).ravel()
    cols = np.tile(dofs, (1, 12)).ravel()
    K = sp.csr_matrix((kg.ravel(), (rows, cols)), shape=(6 * n, 6 * n))

    def load(qq, point_share=None):
        f_loc = _even_load(np.einsum("mij,mj->mi", R, qq), L)
        F_ = np.zeros(6 * n)
        np.add.at(F_, dofs.ravel(), np.einsum("mji,mj->mi", T, f_loc).ravel())
        for i, moment in frame.moments.items():
            F_[6 * i + 3 : 6 * i + 6] += moment
        for i, force in frame.forces.items():
            F_[6 * i : 6 * i + 3] += force
            if point_share is not None:  # a share of a point load's weight pushed sideways too
                F_[6 * i : 6 * i + 3] += point_share * max(-force[2], 0.0)
        return F_, f_loc

    F, f_local = load(q)
    loads = [(F, f_local)]
    f_beam = np.einsum("mji,mj->mi", T, f_local)  # each beam's share of the weight at its ends, to take a lost line's away
    if frame.push_share:
        down = np.maximum(-q[:, 2], 0.0)
        for way in PUSH_WAYS:
            w = np.asarray(way, dtype=float)
            loads.append(load(q + frame.push_share * down[:, None] * w[None, :], frame.push_share * w))
    for qq in frame.wind:  # a wind, on top of its own weight
        loads.append(load(q + np.asarray(qq, dtype=float) * (arc / L)[:, None]))
    sections = {"A": A, "Wy": Wy, "Wz": Wz}
    # lumped masses, for how it shakes: half of each beam's mass at each end, and its turning inertia
    mass = np.zeros(6 * n)
    m_beam = rho * A * arc
    turn = rho * arc * (Iy + Iz) / 2.0
    for end in (bi, bj):
        for d in range(3):
            np.add.at(mass, 6 * end + d, m_beam / 2.0)
            np.add.at(mass, 6 * end + 3 + d, turn / 2.0)
    return {"X": X, "n": n, "K": K, "F": F, "k": k, "kg": kg, "f_beam": f_beam, "T": T, "f_local": f_local, "loads": loads, "dofs": dofs, "sections": sections, "mass": mass}


def reduce(frame: Frame, built: dict, stiff_joints: bool, held: dict, joints=None) -> dict:
    """The frame's freedoms with its joints, ties and supports taken in: the map from them to every freedom (Tc), which are free, and the stiffness on those.

    `joints` is the list of joined pairs to use, the frame's own where none is given (one
    taken away, to ask what its loss does).
    """
    X, n, K = built["X"], built["n"], built["K"]
    joints = frame.joints if joints is None else joints
    parent = list(range(n))

    def root(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for a, b in joints:
        ra, rb = root(a), root(b)
        if ra != rb:
            parent[rb] = ra
    groups = {}
    for i in range(n):
        groups.setdefault(root(i), []).append(i)
    master = list(range(n))
    for members in groups.values():
        if len(members) > 1:
            first = next((i for i in members if i in held), members[0])
            for i in members:
                master[i] = first

    # a point joined only by pairs whose meetings state how they hold is held so in every case; the rest as the case says
    point_holds = {}
    for pair in joints:
        h = frame.joint_holds.get(tuple(pair)) if frame.joint_holds else None
        for i in pair:
            point_holds.setdefault(i, set()).add(h)
    stiff_at = {i: (hs == {"stiff"} or (stiff_joints and hs != {"pin"})) for i, hs in point_holds.items()}

    tied = set()  # stem points held to their timber by a tie: they follow its shifts and keep their own turns
    in_group = {i for members in groups.values() if len(members) > 1 for i in members}
    for line_point, stem_point in frame.ties:
        if stem_point not in in_group and master[stem_point] == stem_point:
            master[stem_point] = master[line_point]
            tied.add(stem_point)

    own = {}  # point -> index of its first own freedom, and how many it has
    count = 0
    for i in range(n):
        if master[i] == i:
            own[i], count = (count, 6), count + 6
        elif not stiff_at.get(i, stiff_joints) or i in tied:
            own[i], count = (count, 3), count + 3  # a pinned point keeps its own turns
    rT, cT, vT = [], [], []
    for i in range(n):
        m = master[i]
        if m == i:
            start, _ = own[i]
            for d in range(6):
                rT.append(6 * i + d), cT.append(start + d), vT.append(1.0)
            continue
        ms, _ = own[m]
        r = X[i] - X[m]
        for d in range(3):  # a shift of i is the shift of m and the turn of m across the arm between them
            rT.append(6 * i + d), cT.append(ms + d), vT.append(1.0)
        # (turn x arm): x = ty rz - tz ry, y = tz rx - tx rz, z = tx ry - ty rx
        for d, terms in enumerate((((4, r[2]), (5, -r[1])), ((5, r[0]), (3, -r[2])), ((3, r[1]), (4, -r[0])))):
            for td, v in terms:
                if v != 0.0:
                    rT.append(6 * i + d), cT.append(ms + td), vT.append(v)
        for d in range(3):
            if stiff_at.get(i, stiff_joints) and i not in tied:
                rT.append(6 * i + 3 + d), cT.append(ms + 3 + d), vT.append(1.0)
            else:
                rT.append(6 * i + 3 + d), cT.append(own[i][0] + d), vT.append(1.0)
    Tc = sp.csr_matrix((vT, (rT, cT)), shape=(6 * n, count))

    fixed = np.zeros(count, dtype=bool)
    for i, ways in held.items():
        m = master[i]
        start, _ = own[m]
        for d, h in enumerate(ways):
            if h:
                fixed[start + d] = True
    free = np.flatnonzero(~fixed)
    owner_line = np.empty(count, dtype=object)
    for i in range(n):
        if i in own:
            start, many = own[i]
            owner_line[start : start + many] = frame.node_line[i]
    Tf = Tc[:, free].tocsc()
    Kr = (Tf.T @ K @ Tf).tocsc()
    return {"Tc": Tc, "Tf": Tf, "count": count, "free": free, "Kr": Kr, "lines_of": owner_line[free]}


def _tipping(frame: Frame, X: np.ndarray, g: np.ndarray, loose_lines: list):
    """Of a free motion the load does not drive at first (as shifts and turns at every point): None where it only spins timbers in place, else the lines that would tip.

    A straight timber spinning about its own length moves no point of its centreline, and is
    only loose. Any other (a frame on pinned feet tipping about the line between them) the load
    does not push at first but would once it had moved: a linear sum cannot tell toppling from
    swinging back, so it is counted as falling, which is the side a sieve must err on.
    """
    size = float(np.linalg.norm(X.max(axis=0) - X.min(axis=0))) or 1.0
    shift = np.linalg.norm(g[:, :3], axis=1)
    turn = float(np.abs(g[:, 3:]).max())
    if shift.max() <= TOPPLE_SHARE * turn * size:
        return None
    by_line = {}
    for line, v in zip(frame.node_line, shift):
        by_line[line] = max(by_line.get(line, 0.0), v)
    most = max(by_line.values())
    return sorted(line for line, v in by_line.items() if v > MOVES_SHARE * most)


_SOLVED = None  # within one answer: each frame solved under each case once, kept by the frame's own content (see _frame_key), and read by every check that asks it again


def _frame_key(frame: Frame, *more) -> str:
    """What a frame is, every field of it, and how it is asked (material, joints, holds), as one short digest: two frames alike in all of it are solved alike."""
    import hashlib

    h = hashlib.sha1()
    for name in frame.__dataclass_fields__:
        h.update(name.encode())
        h.update(repr(getattr(frame, name)).encode())
    h.update(repr(more).encode())
    return h.hexdigest()


def solve(frame: Frame, mat: dict, stiff_joints: bool, held: dict, built: dict | None = None) -> Solved:
    if _SOLVED is None:
        return _solve(frame, mat, stiff_joints, held, built)
    key = _frame_key(frame, sorted(mat.items()), bool(stiff_joints), sorted(held.items()))
    if key not in _SOLVED:
        _SOLVED[key] = _solve(frame, mat, stiff_joints, held, built)
    return _SOLVED[key]


def _solve(frame: Frame, mat: dict, stiff_joints: bool, held: dict, built: dict | None = None) -> Solved:
    """Solve the frame for the timber's own weight and its loads, with every joint stiff or a pin and each held point held as `held` says.

    `held` maps a point to six true-or-false: whether each of its three shifts and three turns
    is held. A foot held fully is six trues; a foot that is a pin is three trues then three falses.
    `built` is what `assemble` gave for this frame, where it has been worked out already. Where
    the frame is pushed sideways too (`frame.push_share`), each of its loads is solved with the same
    factorisations, and `by_load` holds each answer, the weight alone first.
    """
    built = built or assemble(frame, mat)
    X, n, k, T, dofs = (built[key] for key in ("X", "n", "k", "T", "dofs"))
    red = reduce(frame, built, stiff_joints, held)
    Tc, Tf, count, free, Kr, lines_of = (red[key] for key in ("Tc", "Tf", "count", "free", "Kr", "lines_of"))
    loads = built["loads"]
    Fr = np.column_stack([Tf.T @ F for F, _ in loads])

    D = Kr.diagonal().copy()
    D[D <= 0] = max(float(D.max(initial=1.0)), 1.0)
    rng = np.random.default_rng(0)
    probe = np.sqrt(D) * rng.standard_normal(len(D))
    rhs = np.column_stack([Fr, probe])
    solved = []
    for whisker in WHISKERS:
        lu = _lu((Kr + sp.diags(whisker * D)).tocsc())
        solved.append(lu.solve(rhs))
    y1, y2 = (np.sqrt(D)[:, None] * u for u in solved)

    def free_lines(col: int) -> tuple[bool, list]:
        grown = y1[:, col] - y2[:, col]
        total = np.linalg.norm(y1[:, col])
        if total == 0.0 or np.linalg.norm(grown) <= FREE_SHARE * total:
            return False, []
        by_line = {}
        for line, v in zip(lines_of, grown):
            by_line[line] = by_line.get(line, 0.0) + v * v
        most = max(by_line.values())
        return True, sorted(line for line, v in by_line.items() if v > (MOVES_SHARE**2) * most)

    loose, loose_lines = free_lines(len(loads))
    tipping = None
    if loose:
        g = (Tf @ (solved[0][:, -1] - solved[1][:, -1])).reshape(n, 6)
        tipping = _tipping(frame, X, g, loose_lines)
    clean = None
    answers = []
    for c, (_, f_local) in enumerate(loads):
        falls, falling = free_lines(c)
        if falls:
            answers.append(Solved(False, falling, loose_lines, how="falls"))
            continue
        if tipping is not None:
            answers.append(Solved(False, tipping, sorted(set(loose_lines) - set(tipping)), how="topples"))
            continue
        if loose:
            u = solved[0][:, c]  # the load does not drive the free motion: the first whisker's answer, good to about five figures
        else:
            if clean is None:
                clean = _lu(Kr).solve(Fr)
            u = clean[:, c]
        ufull = Tf @ u
        ue = ufull[dofs]
        ends = np.einsum("mij,mj->mi", k, np.einsum("mij,mj->mi", T, ue)) - f_local
        loose_go = not_held(frame, ufull.reshape(n, 6))
        if not loose_go:  # past a tenth of the whole, with nothing bent to its strength to explain it: a mechanism nearly, not timber bending
            bent_most = float(bending_share(Solved(True, [], [], ends=ends, sections=built["sections"]), mat["fmk"], mat["km"]).max(initial=0.0))
            loose_go = not_held(frame, ufull.reshape(n, 6), NEARLY_SHARE) if bent_most < 1.0 else []
        if loose_go:
            answers.append(Solved(False, loose_go, loose_lines if loose else [], how="not held"))
            continue
        answers.append(Solved(True, [], loose_lines if loose else [], shifts=ufull.reshape(n, 6), ends=ends, sections=built["sections"], reduced=(Kr, Tc, free)))
    answers[0].by_load = answers
    return answers[0]


def not_held(frame: Frame, shifts, share: float | None = None) -> list:
    """The pieces that move more than NOT_HELD_SHARE of their own length under a load: where any
    does, the case is a mechanism or nearly one, held only by the stiffness's last digits, and
    its figures (metres of movement, hundreds of kilonewtons) mean nothing."""
    if shifts is None or not len(frame.node_line):
        return []
    lengths = frame.__dict__.get("_lengths")
    if lengths is None or len(lengths[1]) != len(frame.node_line):
        span = {}
        for line, at in zip(frame.node_line, frame.node_at):
            lo, hi = span.get(line, (at, at))
            span[line] = (min(lo, at), max(hi, at))
        size = _size(frame)  # a short arm on a tall post may swing far with the post and still be held: it is the whole that says what is far
        lengths = ({l: max(hi - lo, size, 1e-3) for l, (lo, hi) in span.items()}, list(frame.node_line))
        frame.__dict__["_lengths"] = lengths
    move = np.linalg.norm(np.asarray(shifts)[:, :3], axis=1)
    most = {}
    for line, m in zip(frame.node_line, move):
        most[line] = max(most.get(line, 0.0), float(m))
    share = NOT_HELD_SHARE if share is None else share
    return sorted(l for l, m in most.items() if m > share * lengths[0].get(l, 1.0))


def let_go(frame: Frame, lines, stiff: bool) -> list:
    """In words, what holds the pieces `lines` to the rest and to the ground: the joints between
    them and the pieces that stay, and the ties and feet on them, each with how it is taken. One
    of these lets them go."""
    lines = set(lines)
    on = {i for i, l in enumerate(frame.node_line) if l in lines}
    out = []
    for pair, label in zip(frame.joints, frame.joint_labels):
        a, b = pair
        if (a in on) != (b in on):
            hold = (frame.joint_holds or {}).get(pair) or (frame.joint_holds or {}).get((b, a))
            words = f"{label} ({'stated ' + hold if hold else 'not stated, taken ' + ('stiff' if stiff else 'as a pin')})"
            if words not in out:
                out.append(words)
    for i, tie in sorted(frame.held_to.items()):
        if i in on:
            out.append(f"the tie {tie['id']} ({tie.get('holds') or 'pin'})")
    for i in frame.feet:
        if i in on and i not in frame.held_to:
            hold = (frame.stated_feet or {}).get(i)
            out.append(f"{frame.node_line[i]}'s foot ({'stated ' + hold if hold else 'not stated'})")
    return out


def _sig(v: float) -> str:
    """A figure to two significant figures, never as 6.6e+02."""
    v = float(v)
    if v == 0 or not math.isfinite(v):
        return "0" if v == 0 else str(v)
    digits = 1 - int(math.floor(math.log10(abs(v))))
    r = round(v, digits)
    if digits <= 0:
        return f"{int(r)}"
    return f"{r:.{digits}f}".rstrip("0").rstrip(".")


def quick(frame: Frame, built: dict, Kr, Fr, Tf, lines_of) -> dict:
    """One load on one reduced stiffness, with one factorisation: whether it stands, the lines that fall where it does not, and every point's shifts where it does.

    For asking what each lost piece does, where many are asked: the whisker of stiffness is
    added once, and a free motion is told by its energy (with the whisker it takes up as much
    as the load puts in; an elastic one takes up a whisker's share of it).
    """
    D = Kr.diagonal().copy()
    keep = np.flatnonzero(D > 1e-9 * max(float(np.median(D)), 1e-30))  # freedoms left with no stiffness at all (a lost line's own) are struck out
    if len(keep) < len(D):
        Kr, Fr, Tf, lines_of, D = Kr[keep][:, keep], Fr[keep], Tf[:, keep], lines_of[keep], D[keep]
    rng = np.random.default_rng(0)
    probe = np.sqrt(D) * rng.standard_normal(len(D))
    whisker = WHISKERS[0]
    rhs = np.column_stack([Fr, probe])  # Fr may hold several loads, its weight first
    u = _lu((Kr + sp.diags(whisker * D)).tocsc()).solve(rhs)

    def free(col):
        x = u[:, col]
        put_in = abs(float(np.dot(rhs[:, col], x)))
        taken = whisker * float(np.dot(D * x, x))
        return put_in > 0 and taken > FREE_SHARE * put_in

    n = built["n"]
    if free(0):
        g = np.linalg.norm((Tf @ u[:, 0]).reshape(n, 6)[:, :3], axis=1)
        return {"stands": False, "falls_lines": _moving(frame, g)}
    if free(-1):
        tipping = _tipping(frame, built["X"], (Tf @ u[:, -1]).reshape(n, 6), [])
        if tipping is not None:
            return {"stands": False, "falls_lines": tipping}
    out = {"stands": True, "shifts": (Tf @ u[:, 0]).reshape(n, 6)}
    if rhs.shape[1] > 2:
        out["more"] = [(Tf @ u[:, c]).reshape(n, 6) for c in range(1, rhs.shape[1] - 1)]
    go = not_held(frame, out["shifts"])  # its own weight decides; a load after it that is not held is the caller's to tell (see not_held)
    if go:
        return {"stands": False, "falls_lines": go, "how": "not held"}
    return out


def _moving(frame: Frame, shift: np.ndarray) -> list:
    by_line = {}
    for line, v in zip(frame.node_line, shift):
        by_line[line] = max(by_line.get(line, 0.0), v)
    most = max(by_line.values()) if by_line else 0.0
    return sorted(line for line, v in by_line.items() if most > 0 and v > MOVES_SHARE * most)


def bending_share(s: Solved, fmk: float, km: float) -> np.ndarray:
    """At each beam's two ends (beams, 2): the bending stress about its two axes put together (EN 1995-1-1 6.1.6) as a share of the characteristic strength."""
    my = np.abs(s.ends[:, [4, 10]]) / s.sections["Wy"][:, None]
    mz = np.abs(s.ends[:, [5, 11]]) / s.sections["Wz"][:, None]
    return np.maximum(my + km * mz, km * my + mz) / fmk


# --- from a structure ----------------------------------------------------------------------


def _check_loads(s: Structure, loads) -> list:
    lines = {m.id: m for m in s.lines}
    out, wrong = [], []
    for k, load in enumerate(loads):
        name = f"load {k + 1}"
        if not isinstance(load, dict):
            wrong.append(f"{name}: is not a load")
            continue
        standing = load.get("standing")
        if not isinstance(standing, dict) or standing.get("status") not in STATUSES or not isinstance(standing.get("source"), str) or not standing["source"].strip():
            wrong.append(f"{name}: says how far it is to be trusted (standing: status one of {STATUSES}, and its source)")
        if load.get("line") not in lines:
            wrong.append(f"{name}: is on a line of the structure, not {load.get('line')!r}")
            continue
        vec = load.get("force_n", load.get("per_m_n"))
        if ("force_n" in load) == ("per_m_n" in load) or not (isinstance(vec, (list, tuple)) and len(vec) == 3 and all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in vec)):
            wrong.append(f"{name}: is either force_n [x, y, z] at at_m, or per_m_n [x, y, z] along the whole line")
            continue
        if "force_n" in load:
            at = load.get("at_m")
            if not (isinstance(at, (int, float)) and -SAME_M <= at <= lines[load["line"]].path.length + SAME_M):
                wrong.append(f"{name}: at_m is a distance along {load['line']}")
                continue
        out.append(load)
    if wrong:
        raise StandingError("; ".join(wrong))
    return out


def _stretch_pairs(lines: dict, la: str, fa: float, ta_: float, lb: str, fb: float, tb_: float) -> list:
    """Pairs of points about STEP_M apart along two stretches, end to end."""
    count = max(1, math.ceil(max(abs(ta_ - fa), abs(tb_ - fb)) / STEP_M))
    out = []
    for k in range(count + 1):
        sa, sb = fa + (ta_ - fa) * k / count, fb + (tb_ - fb) * k / count
        if -SAME_M <= sa <= lines[la].path.length + SAME_M and -SAME_M <= sb <= lines[lb].path.length + SAME_M:
            out.append(((la, sa), (lb, sb)))
    return out


def _centred(lines: dict, la: str, a: float, lb: str, b: float, over: float) -> list:
    """Pairs along `over` centred on a and b, the two run the same way along each other."""
    ta, tb = lines[la].path.station_at(a).tangent, lines[lb].path.station_at(b).tangent
    sign = 1.0 if sum(x * y for x, y in zip(ta, tb)) >= 0 else -1.0
    return _stretch_pairs(lines, la, a - over / 2.0, a + over / 2.0, lb, b - sign * over / 2.0, b + sign * over / 2.0)


STATED = ("lap", "bolted", "bound", "splice")
SAME_PLACE_M = 0.2  # a found meeting within this of a stated one along each of the same two lines is the same joint, joined once


def stated_meetings(s: Structure) -> list:
    """The joints the structure itself states (structure.json's `meetings`)."""
    return list(getattr(s, "meetings", None) or [])


def drawn_joints(s: Structure, named: bool = False) -> list:
    """Ends of lines that name the same node: the structure drawing them jointed there. Each as ((line, at), (line, at)), every other end tied to the first; with `named`, each with the node's name."""
    ends = {}
    for m in s.lines:
        nodes = tuple(m.nodes or ())
        if not nodes:
            continue
        for name, at in ((nodes[0], 0.0), (nodes[-1], m.path.length)):
            if isinstance(name, str) and name and (m.id, at) not in ends.get(name, []):
                ends.setdefault(name, []).append((m.id, at))
    out = []
    for name, at_ends in ends.items():
        first = at_ends[0]
        out += [((first, other), name) if named else (first, other) for other in at_ends[1:] if other[0] != first[0]]
    return out


def _joined_pairs(s: Structure, meetings, stated=None, tally: dict | None = None) -> list:
    """Each joint as the pairs of (line, at) it ties together, and in `tally` how many came from each source.

    Drawn joints first: line ends that name the same node (`drawn_joints`). Then the rest, each
    passed over where a joint already counted is at the same place.

    Stated joints (`stated`, the structure's own): lap, bolted and splice at the one point, bound
    at each station over over_m centred on at_m (the point alone where over_m is absent). Found
    meetings (`meetings`): one pair at a crossing or touching, one every STEP_M where two run
    together, none where near; a found meeting where a stated one is (same two lines, within
    SAME_PLACE_M along each) is passed over, so the joint is joined once.
    """
    lines = {m.id: m for m in s.lines}
    tally = {} if tally is None else tally
    tally.update(drawn=0, stated=0, found=0)
    drawn = drawn_joints(s, named=True)
    places = [pair for pair, _ in drawn]
    pairs = list(places)
    labels = [f"{other[0]}'s end at {name}" for (_, other), name in drawn]  # which joint each pair is part of, in words
    tally["drawn"] = len(places)

    def here(la, a, lb, b) -> bool:
        for (pa, x), (pb, y) in places:
            if (pa, pb) == (la, lb) and abs(x - a) <= SAME_PLACE_M and abs(y - b) <= SAME_PLACE_M:
                return True
            if (pa, pb) == (lb, la) and abs(x - b) <= SAME_PLACE_M and abs(y - a) <= SAME_PLACE_M:
                return True
        return False

    for meeting in (stated_meetings(s) if stated is None else stated):
        joins = meeting.get("joins") if isinstance(meeting, dict) else None
        if not isinstance(joins, list) or len(joins) != 2 or any(not isinstance(j, dict) or j.get("line") not in lines or not isinstance(j.get("at_m"), (int, float)) for j in joins) or meeting.get("what") not in STATED:
            raise StandingError(f"stated meeting {meeting.get('id') if isinstance(meeting, dict) else meeting!r}: joins two lines of the structure, each at_m along it, and is one of {STATED}")
        (la, a), (lb, b) = ((j["line"], float(j["at_m"])) for j in joins)
        if here(la, a, lb, b):
            continue
        places.append(((la, a), (lb, b)))
        tally["stated"] += 1
        over = meeting.get("over_m")
        before = len(pairs)
        if meeting["what"] == "bound" and isinstance(over, (int, float)) and over > 0:
            pairs += _centred(lines, la, a, lb, b, float(over))
        else:
            pairs.append(((la, a), (lb, b)))
        labels += [f"the {meeting['what']} joint {meeting.get('id')} ({la} with {lb})"] * (len(pairs) - before)

    for meeting in meetings or ():
        word = meeting.get("word")
        between = meeting.get("between") or []
        if word == "near":
            continue
        if len(between) != 2 or any(b.get("line") not in lines for b in between) or word not in ("crossing", "touching", "running_together"):
            raise StandingError(f"meeting {meeting.get('id')!r}: is between two lines of the structure, and is crossing, touching, running_together or near")
        (la, a), (lb, b) = ((x["line"], float(x["at_m"])) for x in between)
        if here(la, a, lb, b):
            continue
        tally["found"] += 1
        before = len(pairs)
        name = f"where {la} and {lb} {'cross' if word == 'crossing' else 'touch' if word == 'touching' else 'run together'} ({a:.2f} m along {la})"
        if word != "running_together":
            pairs.append(((la, a), (lb, b)))
            labels.append(name)
            continue
        stretch = [(x.get("from_m"), x.get("to_m")) for x in between]
        if all(isinstance(v, (int, float)) for pair in stretch for v in pair):
            (fa, ta_), (fb, tb_) = stretch  # the stretch each covers, paired end to end the way the two run
            ta, tb = lines[la].path.station_at(a).tangent, lines[lb].path.station_at(b).tangent
            if sum(x * y for x, y in zip(ta, tb)) < 0:
                fb, tb_ = tb_, fb
            pairs += _stretch_pairs(lines, la, fa, ta_, lb, fb, tb_)
        else:  # only how long: taken as centred on where they are closest
            over = meeting.get("over_m") or 0.0
            pairs += _centred(lines, la, a, lb, b, float(over[0] if isinstance(over, (list, tuple)) else over))
        labels += [name] * (len(pairs) - before)
    tally["labels"] = labels
    return pairs


def _places(length: float, extras) -> list:
    """Where the points of a line's chain go: evenly, at most STEP_M apart, with each extra place in and the even points near it out."""
    count = max(1, math.ceil(length / STEP_M * (1 - 1e-9)))
    even = [length * j / count for j in range(count + 1)]
    extras = sorted(min(max(e, 0.0), length) for e in extras)
    kept = []
    for e in extras:
        if not kept or e - kept[-1] > SAME_M:
            kept.append(e)
    out = [p for p in even if all(abs(p - e) > SNAP_M for e in kept) or p in (0.0, length)]
    out = sorted(set(out) | set(kept))
    merged = []
    for p in out:
        if merged and p - merged[-1] <= SAME_M:
            if p in kept or p in (0.0, length):
                merged[-1] = p
            continue
        merged.append(p)
    return merged


def _stated_id(label: str) -> str | None:
    """The meeting a joint's label names, where it is a stated one ("the bolted joint MT.5 (R1 with R6)" -> "MT.5")."""
    words = label.split(" ")
    return words[3] if len(words) > 3 and words[0] == "the" and words[1] in STATED and words[2] == "joint" else None


TIE_HEIGHTS = (0.5, 0.75, 0.95)  # the shares of a timber's length from its foot a tie is tried at: a choice of this tool's own
TIE_REACH_M = 1.5  # a block this near a timber is within reach of a tie: a figure of this tool's own, not a rule
TIE_WORDS = ("taken as a support at its station in every case and both bounds of the wind, the block taken as rigid and able to hold it: "
             "whether one may fix to a neighbour, and whether the neighbour can take it, is not this tool's to say")
NO_FIXING = "none"  # a block's "fixing" where nothing of ours may be fixed to it (`block <id> ... --fixing=none`): never tied to, never counted as holding anything
BARRED_WORDS = "nothing of ours may be fixed to {it} (it was stated so)"


def tie_blocks(s: Structure) -> list:
    """The blocks a tie may be tried to: every block with an id but those whose "fixing" is "none"."""
    return [b_ for b_ in s.blocks if isinstance(b_, dict) and b_.get("id") and b_.get("fixing") != NO_FIXING]


def barred_blocks(s: Structure) -> list:
    """The ids of the blocks nothing of ours may be fixed to ("fixing": "none"), sorted."""
    return sorted(str(b_["id"]) for b_ in s.blocks if isinstance(b_, dict) and b_.get("id") and b_.get("fixing") == NO_FIXING)


def barred_in_reach(s: Structure, X) -> list:
    """The barred blocks within TIE_REACH_M of a point: those a tie would have been tried to, were it allowed."""
    return sorted(str(b_["id"]) for b_ in s.blocks if isinstance(b_, dict) and b_.get("id") and b_.get("fixing") == NO_FIXING and block_nearest(s, b_, X)[1] <= TIE_REACH_M)


def _barred_words(ids) -> str:
    """'the east-wall, where nothing of ours may be fixed to it (it was stated so)', for one or several blocks."""
    ids = sorted(set(ids))
    return f"{_and(['the ' + b for b in ids])}, where {BARRED_WORDS.format(it='it' if len(ids) == 1 else 'them')}"


def stated_barred_ties(s: Structure) -> list:
    """Ties stated in structure.json to a block nothing of ours may be fixed to: [{"id", "line", "at_m", "to"}]. block_ties leaves them out, so none holds anything."""
    raw = list(getattr(s, "ties", None) or []) or list((getattr(s, "kept", None) or {}).get("top", {}).get("ties") or [])
    barred = set(barred_blocks(s))
    return [{"id": str(t_.get("id")), "line": t_.get("line"), "at_m": t_.get("at_m"), "to": t_.get("to")} for t_ in raw if isinstance(t_, dict) and t_.get("to") in barred]


def barred_tie_notes(s: Structure, folder: str | None, rests) -> list:
    """One note a tie stated to a block nothing of ours may be fixed to: the designer's no, with the untie that clears it (it changes nothing here, since the tie is not counted)."""
    where = folder or "<working folder>"
    out = []
    for t_ in stated_barred_ties(s):
        command = f"python -m bower.table untie {where} {t_['id']}"
        at = f" at {float(t_['at_m']):.2f} m along it" if isinstance(t_.get("at_m"), (int, float)) else ""
        text = (f"{t_['id']} ties {t_['line']}{at} to the {t_['to']}, but {BARRED_WORDS.format(it='it')}: the tie is not counted as holding anything here, "
                f"so every figure of this check is as if it were not there. Taking it away changes none of them.")
        out.append(N.note(WIND, [t_["id"], str(t_["to"])], "no", text, {"tie": t_["id"], "to": t_["to"], "fixing": NO_FIXING}, rests,
                          [{"do": "untie", "command": command, "tie": t_["id"], "words": f"Take {t_['id']} away (nothing of ours may be fixed to the {t_['to']}): {command}"}]) | {"waits_on": "designer"})
    return out


def block_ties(s: Structure) -> list:
    """The structure's ties to blocks (structure.json's "ties"), each {"id", "line", "at_m", "to", "point", "holds"}, those that name a line it has; the point on the block found where none is given."""
    raw = list(getattr(s, "ties", None) or []) or list((getattr(s, "kept", None) or {}).get("top", {}).get("ties") or [])  # the structure's kind; or, read by an older reader, carried through
    lines = {m.id: m for m in s.lines}
    blocks = {b.get("id"): b for b in s.blocks if isinstance(b, dict)}
    out = []
    for tie in raw:
        if not isinstance(tie, dict) or tie.get("line") not in lines or not isinstance(tie.get("at_m"), (int, float)):
            continue
        if (blocks.get(tie.get("to")) or {}).get("fixing") == NO_FIXING:  # nothing of ours may be fixed there: it holds nothing (barred_tie_notes says so)
            continue
        m = lines[tie["line"]]
        at = min(max(float(tie["at_m"]), 0.0), m.path.length)
        X = np.asarray(m.path.station_at(at).point, dtype=float)
        point = tie.get("point")
        if not (isinstance(point, (list, tuple)) and len(point) == 3) and tie.get("to") in blocks:
            point = block_nearest(s, blocks[tie["to"]], X)[0]
        out.append({"id": str(tie.get("id") or f"T{len(out) + 1}"), "line": tie["line"], "at_m": at, "to": str(tie.get("to") or "a neighbour"),
                    "point": [float(c) for c in point] if point is not None else [float(c) for c in X], "holds": "stiff" if tie.get("holds") == "stiff" else "pin"})
    return out


def block_nearest(s: Structure, block: dict, X) -> tuple[list, float]:
    """The nearest point of a block's box to a point, and how far, m."""
    from .structure import block_box

    box = np.asarray(block_box(s, block), dtype=float)
    o, ex, ey = box[0], box[1] - box[0], box[3] - box[0]
    lx, ly = float(np.linalg.norm(ex)), float(np.linalg.norm(ey))
    ex, ey = ex / lx, ey / ly
    d = np.asarray(X, dtype=float) - o
    u, v = min(max(float(d @ ex), 0.0), lx), min(max(float(d @ ey), 0.0), ly)
    z = min(max(float(X[2]), float(box[0][2])), float(box[4][2]))
    q = o + u * ex + v * ey
    q[2] = z
    return [round(float(c), 4) for c in q], float(np.linalg.norm(q - np.asarray(X, dtype=float)))


def _tie_way(tie: dict, X) -> np.ndarray:
    """The unit direction from the timber to the block along a tie: towards its point on the block, or level where the two meet."""
    d = np.asarray(tie["point"], dtype=float) - np.asarray(X, dtype=float)
    if np.linalg.norm(d) < 1e-6:
        d = np.array([1.0, 0.0, 0.0])
    return d / np.linalg.norm(d)


def _tie_force(tie: dict, X, R) -> dict:
    """What a tie carries under one load, from the push its support gives the timber (N): pulled (the block pulling the timber to it), pushed, sheared, kN."""
    n = _tie_way(tie, X)
    R = np.asarray(R[:3], dtype=float)
    along = float(R @ n)
    return {"pulled_kn": max(along, 0.0) / 1000, "pushed_kn": max(-along, 0.0) / 1000, "sheared_kn": float(np.linalg.norm(R - along * n)) / 1000}


def _tie_wind(tie: dict, X, rows: dict, bound: str) -> dict:
    """Of one tie's pushes by load in a bound: the hardest pull, push and shear, each with the direction its wind comes from, kN."""
    mine = {c: _tie_force(tie, X, r) for c, r in rows.items() if c > 0 and _wind_at(c)[1] == bound}
    if not mine:
        return {}
    out = {}
    for key, word in (("pulled_kn", "pulled_from"), ("pushed_kn", "pushed_from"), ("sheared_kn", "sheared_from")):
        c = max(mine, key=lambda c: mine[c][key])
        out[key], out[word] = round(mine[c][key], 4), COMPASS[_wind_at(c)[0]]
    return out


def _tie_names(frame: Frame) -> str:
    return _and([f"{t['id']} ({t['line']} at {t['at_m']:.2f} m to the {t['to']}, {'stiff' if t['holds'] == 'stiff' else 'a pin'})" for t in frame.held_to.values()])


def frame_of(s: Structure, meetings=(), loads=(), places: dict | None = None) -> tuple[Frame, dict]:
    """The stick model of a structure: the frame, and for each line the points along it (line -> list of (at, point index)). `places` adds points along lines (line -> distances), where something is to be fixed to them."""
    loads = _check_loads(s, loads)
    sources = {}
    pairs = _joined_pairs(s, meetings, tally=sources)
    extras = {m.id: [] for m in s.lines}
    for (la, a), (lb, b) in pairs:
        extras[la].append(a), extras[lb].append(b)
    lengths = {m.id: m.path.length for m in s.lines}
    for foot in s.feet:
        if isinstance(foot, dict) and foot.get("line") in extras:
            extras[foot["line"]].append(0.0 if foot.get("end") == "start" else lengths[foot["line"]])
    for load in loads:
        if "force_n" in load:
            extras[load["line"]].append(float(load["at_m"]))
    for line, ats in (places or {}).items():
        if line in extras:
            extras[line] += list(ats)
    ties = block_ties(s)
    for tie in ties:
        extras[tie["line"]].append(tie["at_m"])
    hung = [c for c in containers_now(s) if c["line"] in extras]
    for c in hung:
        extras[c["line"]].append(c["at_m"])
    frame, along = Frame(), {}
    frame.sources = sources
    for m in s.lines:
        places = _places(m.path.length, extras[m.id])
        stations = [m.path.station_at(p) for p in places]
        idx = [frame.node(st.point, m.id, p) for p, st in zip(places, stations)]
        along[m.id] = list(zip(places, idx))
        for k in range(len(idx) - 1):
            w = tuple(a + b for a, b in zip(stations[k].width_axis, stations[k + 1].width_axis))
            frame.beam(idx[k], idx[k + 1], w, m.width, m.depth, m.id, places[k + 1] - places[k])

    def nearest(line: str, at: float) -> int:
        return min(along[line], key=lambda pi: abs(pi[0] - at))[1]

    labels = sources.pop("labels", [])
    holds = {m.get("id"): m.get("holds") for m in stated_meetings(s) if isinstance(m, dict) and m.get("holds") in ("stiff", "pin")}
    for k, ((la, a), (lb, b)) in enumerate(pairs):
        frame.joints.append((nearest(la, a), nearest(lb, b)))
        frame.joint_labels.append(labels[k] if k < len(labels) else f"a joint of {la} and {lb}")
        said = _stated_id(frame.joint_labels[-1])
        if said in holds:
            frame.joint_holds[frame.joints[-1]] = holds[said]
        if la != lb:
            frame.joined |= {la, lb}
    for foot in s.feet:
        if isinstance(foot, dict) and foot.get("line") in along:
            frame.feet.append(nearest(foot["line"], 0.0 if foot.get("end") == "start" else lengths[foot["line"]]))
            detail = foot.get("detail")
            if isinstance(detail, dict) and detail.get("holds") in ("stiff", "pin"):
                frame.stated_feet[frame.feet[-1]] = detail["holds"]
    for tie in ties:
        frame.held_to[nearest(tie["line"], tie["at_m"])] = tie
    for c in hung:  # its weight at its station, and the turn of hanging it off the centre line on one face
        i = nearest(c["line"], c["at_m"])
        frame.push(i, (0.0, 0.0, -c["weight_n"]))
        r = np.asarray(c["arm"], dtype=float)
        frame.moments[i] = tuple(np.asarray(frame.moments.get(i, (0.0, 0.0, 0.0))) + np.cross(r, [0.0, 0.0, -c["weight_n"]]))
        b = next((k for k, bm in enumerate(frame.beams) if i in (bm[0], bm[1])), None)
        frame.containers[c["id"]] = {"point": i, "weight_n": c["weight_n"], "arm_m": c["arm_m"], "face_m2": c["face_m2"], "beam": b, "line": c["line"], "at_m": c["at_m"]}
    beams_of = {}
    for b, beam in enumerate(frame.beams):
        beams_of.setdefault(beam[5], []).append(b)
    for load in loads:
        if "force_n" in load:
            frame.push(nearest(load["line"], float(load["at_m"])), load["force_n"])
        else:
            for b in beams_of.get(load["line"], ()):
                frame.per_m[b] = tuple(x + float(y) for x, y in zip(frame.per_m.get(b, (0.0, 0.0, 0.0)), load["per_m_n"]))
    return frame, along


def held_feet(frame: Frame, feet: str) -> dict:
    """How each foot is held in a case: every foot held fully, or every foot a pin, except a foot whose detail states how it holds, which holds so in every case. Roots are pins."""
    fixed, pin = (True,) * 6, (True,) * 3 + (False,) * 3
    ways = fixed if feet == "fixed" else pin
    stated = getattr(frame, "stated_feet", None) or {}
    out = {i: pin for i in frame.roots}
    out.update({i: fixed if tie["holds"] == "stiff" else pin for i, tie in (getattr(frame, "held_to", None) or {}).items()})  # a tie to a block: held so in every case
    out.update({i: (fixed if stated[i] == "stiff" else pin) if i in stated else ways for i in frame.feet})
    return out


def _stated_feet_words(frame: Frame) -> str:
    """'1 foot states how it holds (A.foot, a pin); 1 is tried both ways, held fully and as a pin.', or nothing where none states it."""
    stated = getattr(frame, "stated_feet", None) or {}
    if not stated:
        return ""
    names = [f"{frame.node_line[i]}'s, {'stiff' if h == 'stiff' else 'a pin'}" for i, h in stated.items()]
    rest = len(frame.feet) - len(stated)
    n = len(stated)
    return (f"{n} {'foot states how it holds' if n == 1 else 'feet state how they hold'} ({'; '.join(names)}), held so in every case; "
            f"{rest} {'is' if rest == 1 else 'are'} tried both ways, held fully and as a pin.")


def run_cases(s: Structure, meetings=(), loads=(), book: Book | None = None) -> dict:
    """The four cases of a structure, each as plain figures: whether it stands, and where it moves and bends most."""
    book = book or read_book(BOOK_PATH)
    mat = material(book)
    frame, along = frame_of(s, meetings, loads)
    frame.push_share = book.value(PUSH_FIGURE) if PUSH_FIGURE in book else None
    lengths = {m.id: m.path.length for m in s.lines}
    out = {"frame": frame, "along": along, "cases": []}
    built = assemble(frame, mat)
    out["built"] = built
    zs = np.asarray(frame.points)[:, 2]
    height = float(zs.max() - zs.min()) if len(zs) else 0.0
    out["height_m"] = height
    for joints, feet in CASES:
        solved = solve(frame, mat, joints == "stiff", held_feet(frame, feet), built)
        case = {"joints": joints, "feet": feet, "words": CASE_WORDS[joints, feet], "stands": solved.stands, "how": solved.how, "falls_lines": solved.free_lines, "loose_lines": solved.loose_lines}
        if solved.stands:
            move = np.linalg.norm(solved.shifts[:, :3], axis=1)
            share = bending_share(solved, mat["fmk"], mat["km"])
            node_share = np.zeros(len(frame.points))
            for (i, j), (a, b) in zip(((bm[0], bm[1]) for bm in frame.beams), share):
                node_share[i], node_share[j] = max(node_share[i], a), max(node_share[j], b)
            per_line = {}
            for line, pts in along.items():
                idx = [i for _, i in pts]
                km = max(idx, key=lambda i: move[i])
                ks = max(idx, key=lambda i: node_share[i])
                per_line[line] = {
                    "move_m": float(move[km]), "move_at_m": frame.node_at[km], "move_share_of_length": float(move[km] / lengths[line]),
                    "stress_n_per_m2": float(node_share[ks] * mat["fmk"]), "stress_at_m": frame.node_at[ks], "stress_share": float(node_share[ks]),
                    "shares": [(at, float(node_share[i])) for at, i in pts],
                }
            case["lines"] = per_line
            case["worst_move"] = max(per_line, key=lambda l: per_line[l]["move_m"]) if per_line else None
            case["worst_stress"] = max(per_line, key=lambda l: per_line[l]["stress_share"]) if per_line else None
            case["share"] = max((v["stress_share"] for v in per_line.values()), default=0.0)
        if frame.push_share:
            case["push"] = _pushed(frame, mat, solved, height)
        out["cases"].append(case)
    return out


def _pushed(frame: Frame, mat: dict, solved: Solved, height: float) -> dict:
    """One case pushed sideways each of four ways: whether it stands every way, and the worst way's lean at the top and bending."""
    pushes = solved.by_load[1:]
    down = [(w, p) for w, p in zip(PUSH_WORDS, pushes) if not p.stands]
    if down or not solved.stands:
        w, p = down[0] if down else (PUSH_WORDS[0], solved)
        return {"stands": False, "way": w, "how": p.how, "falls_lines": p.free_lines}
    worst, ways = None, {}
    for w, p in zip(PUSH_WORDS, pushes):
        side = (p.shifts - solved.shifts)[:, :2]  # what the push adds, across: the lean
        lean = np.linalg.norm(side, axis=1)
        k = int(np.argmax(lean))
        ways[w] = round(float(lean[k]), 7)
        share = bending_share(p, mat["fmk"], mat["km"])
        b = int(np.unravel_index(np.argmax(share), share.shape)[0])
        entry = {"stands": True, "way": w, "move_m": float(lean[k]), "line": frame.node_line[k], "at_m": frame.node_at[k],
                 "share_of_height": float(lean[k] / height) if height > 0 else None,
                 "stress_share": float(share.max()), "stress_line": frame.beams[b][5]}
        if worst is None or (entry["move_m"], entry["stress_share"]) > (worst["move_m"], worst["stress_share"]):
            worst = dict(entry, stress_share=max(entry["stress_share"], worst["stress_share"] if worst else 0.0))
        else:
            worst["stress_share"] = max(worst["stress_share"], entry["stress_share"])
    worst["ways"] = ways
    return worst


# --- the check -----------------------------------------------------------------------------


def _mm(m: float) -> str:
    return f"{m * 1000:.2f} mm" if m < 0.001 else f"{m * 1000:.1f} mm" if m < 0.1 else f"{m:.2f} m"


def _pct(x: float) -> str:
    return f"{_sig(x * 100)}%" if x < 0.1 else f"{x * 100:.0f}%"


def _section_mm(w: float, d: float) -> str:
    """A section in words, from its width and depth in m: "100 mm by 140 mm" (never "100x140", which is the command's form, not a designer's)."""
    return f"{round(w * 1000):d} mm by {round(d * 1000):d} mm"


def _then_words(line: str, share: float, share_before: float, move: float, move_before: float) -> str:
    """What a tried move does to one timber, in words and with both figures named: the bending as a share of what it can take, then the movement, each after then before."""
    return (f"{line} is then bent to {_pct(share)} of what it can take in bending, where it was {_pct(share_before)}, "
            f"and it moves at most {_mm(move)} where it moved {_mm(move_before)}")


def _names(lines: list, most: int = 6) -> str:
    if len(lines) <= most:
        return ", ".join(lines)
    return f"{len(lines)} lines, among them {', '.join(lines[:3])}"


def _case_sentence(case: dict, line: str | None = None) -> str:
    """One case in one sentence."""
    head = case["words"][0].upper() + case["words"][1:]
    if not case["stands"]:
        moving = case["falls_lines"] if line is None else [line]
        if case.get("how") == "topples":
            return f"{head}: a mechanism ({_names(moving)} can tip with nothing resisting), counted as falling."
        if case.get("how") == "not held":
            return f"{head}: not held ({_names(moving)} would move more than {NEARLY_SHARE * 100:.0f}% of the whole's size with nothing bent to its strength, or {NOT_HELD_SHARE * 100:.0f}% in any case, a mechanism or nearly one), counted as falling; no figure is given."
        return f"{head}: falls as a mechanism ({_names(moving)} {'moves' if len(moving) == 1 else 'move'} with nothing resisting)."
    lm, ls = (line, line) if line else (case["worst_move"], case["worst_stress"])
    mv, st = case["lines"][lm], case["lines"][ls]
    loose = f" ({_names(case['loose_lines'])} only free to spin about {'its' if len(case['loose_lines']) == 1 else 'their'} own length)" if case["loose_lines"] and line is None else ""
    return (f"{head}: stands{loose}; moves at most {_mm(mv['move_m'])} ({lm}, {mv['move_at_m']:.2f} m along, {_pct(mv['move_share_of_length'])} of its length); "
            f"bent to {_pct(st['stress_share'])} of the strength ({ls}, {st['stress_at_m']:.2f} m along, {st['stress_n_per_m2'] / 1e6:.2f} N/mm2).")


def _best(case: dict, line: str | None = None) -> str:
    lm, ls = (line, line) if line else (case["worst_move"], case["worst_stress"])
    mv, st = case["lines"][lm], case["lines"][ls]
    return (f"at best ({case['words']}) it moves at most {_mm(mv['move_m'])}, at {lm} {mv['move_at_m']:.2f} m along, "
            f"and is bent to {_pct(st['stress_share'])} of the characteristic strength{'' if line or ls == lm else f' (at {ls})'}")


def _falling(cases: list, line: str | None = None) -> str:
    down = [c for c in cases if not c["stands"] and (line is None or line in c["falls_lines"])]
    if not down:
        return ""
    keys = {(c["joints"], c["feet"]) for c in down}
    if keys == {("stiff", "pinned"), ("pinned", "pinned")}:
        return "It falls whenever its feet are pins."
    if keys == {("pinned", "fixed"), ("pinned", "pinned")}:
        return "It falls whenever its joints are pins."
    if len(down) == len(cases):
        return ""
    return "It falls with " + ", and with ".join(c["words"] for c in down) + "."


def _case_figures(case: dict, line: str | None = None) -> dict:
    out = {"joints": case["joints"], "feet": case["feet"], "stands": case["stands"], "how": case["how"]}
    if not case["stands"]:
        out["falls_lines"] = case["falls_lines"]
        return out
    out["loose_lines"] = case["loose_lines"]
    for key, worst in (("move", case["worst_move"]), ("stress", case["worst_stress"])):
        name = line or worst
        v = case["lines"][name]
        if key == "move":
            out["move"] = {"line": name, "m": round(v["move_m"], 6), "at_m": round(v["move_at_m"], 3), "share_of_length": round(v["move_share_of_length"], 6)}
        else:
            out["stress"] = {"line": name, "n_per_mm2": round(v["stress_n_per_m2"] / 1e6, 3), "at_m": round(v["stress_at_m"], 3), "share_of_strength": round(v["stress_share"], 4)}
    return out


def _book_more(book: Book) -> list:
    """What is true of every answer, said once in the check's own entry."""
    cls = book.get("timber.class")
    out = [f"The timber is taken as {cls.unit.split(': ')[-1]}. That is a guess: nobody has specified the timber."]
    for key in FIGURES[1:]:
        f = book.get(key)
        name, scale, unit = LABELS[key]
        out.append(f"{name}: {f.value * scale:g}{' ' + unit if unit else ''}, {f.status}, from {f.source.split(', ')[0]} ({'read' if f.read else 'not opened'}).")
    out.append("Not looked at: load combinations, safety factors, how long a load lasts or how wet the timber is, creep, buckling or any other instability, "
               "the strength of any joint or foot, wind, snow or people unless given as loads, the weakening of curved glulam, shear and axial stress.")
    out.append("It joins only timbers that pass through or touch each other, or that the structure says are joined; each joint and foot is tried fully stiff and as a pin, and the truth lies between.")
    if PUSH_FIGURE in book:
        f = book.get(PUSH_FIGURE)
        out.append(f"Besides its own weight alone, it is asked again with {_share_words(f.value)} of its weight pushed sideways, east, west, north and south in turn, the worst way told ({f.status}, from {f.source.split(', ')[0]}, {'read' if f.read else 'not opened'}). "
                   "That is the allowance made for a frame not built quite plumb, to find a frame with nothing to stop it racking. It is not wind: wind, snow, people and anything hung on it are not asked.")
    out.append("It can say a design does not stand; it can never say that one does.")
    return out


def cable_words(s: Structure) -> str | None:
    """What the sieve does with the structure's cables, in one sentence: none where it has none."""
    if not s.cables:
        return None
    on = sum(1 for m in s.living_members if isinstance(m, dict) and m.get("along") in {c.get("id") for c in s.cables if isinstance(c, dict)})
    return (f"Its {len(s.cables)} cable{'s are' if len(s.cables) != 1 else ' is'} left out: no cable's weight, or the weight of what grows on it, is counted, and a cable that spans between timbers is given no part in holding anything up, "
            "since a taut cable is not a linear member and the sieve can only take help away, never add it." + (f" The {on} stem{'s' if on != 1 else ''} trained along cables {'are' if on != 1 else 'is'} left out with them." if on else ""))


def _share_words(share: float) -> str:
    return f"1/{1 / share:.0f}" if share > 0 and abs(1 / share - round(1 / share)) < 1e-6 else f"{share:g}"


def _push_sentence(case: dict, share: float) -> str:
    p = case.get("push")
    head = case["words"][0].upper() + case["words"][1:]
    if not p:
        return ""
    if not p["stands"]:
        return f"{head}, pushed {p['way']}: " + ("falls as a mechanism" if p.get("how") == "falls" else "a mechanism, counted as falling") + (f" ({_names(p['falls_lines'])})." if p.get("falls_lines") else ".")
    lean = f", 1/{1 / p['share_of_height']:.0f} of its height" if p.get("share_of_height") else ""
    return f"{head}, pushed {p['way']} (the worst way): leans {_mm(p['move_m'])} ({p['line']}, {p['at_m']:.2f} m along{lean}); bent to {_pct(p['stress_share'])} of the strength at most."


JOINT_TRIES_BEAMS = 6000  # beams' worth of trying which joints, stated stiff, would hold it up: fixed by the model's size, so the same folder gives the same answer
PROMISE = ("Stating a joint stiff is a promise that the maker and the engineer must keep, not a finding: the bolt count and spacing that make it so are theirs to confirm.")
STATING = "standing.stated"
ASKS_STATED = "Is enough stated about its joints and feet to say whether it stands?"
STATED_SHORT = "joints not stated: nobody can say it stands"


def counted_words(frame: Frame) -> str:
    """How many feet, joints and ties state how they hold, and how many are taken both ways: '5 feet as stated; 8 joints not stated, taken both ways'."""
    def n(k, one, many):
        return f"{k} {one if k == 1 else many}"

    fs = sum(1 for i in frame.feet if i in (frame.stated_feet or {}))
    labels, _ = _joint_labels_open(frame)
    stated = len({lab for pr, lab in zip(frame.joints, frame.joint_labels) if (frame.joint_holds or {}).get(tuple(pr))} - set(labels))
    bits = []
    if fs:
        bits.append(f"{n(fs, 'foot', 'feet')} as stated")
    if len(frame.feet) - fs:
        bits.append(f"{n(len(frame.feet) - fs, 'foot', 'feet')} not stated, taken both ways")
    if stated:
        bits.append(f"{n(stated, 'joint', 'joints')} as stated")
    if labels:
        bits.append(f"{n(len(labels), 'joint', 'joints')} not stated, taken both ways")
    if frame.held_to:
        bits.append(f"{n(len(frame.held_to), 'tie', 'ties')} as stated")
    return "; ".join(bits)


def _joint_labels_open(frame: Frame) -> tuple[list, dict]:
    """The joints (by label) of which some pair states nothing of how it holds, in order, and each label's pairs."""
    pairs_of = {}
    for pair, lab in zip(frame.joints, frame.joint_labels):
        pairs_of.setdefault(lab, []).append(tuple(pair))
    return [lab for lab, prs in pairs_of.items() if not all(frame.joint_holds.get(pr) for pr in prs)], pairs_of


def _all_stated(frame: Frame) -> bool:
    return bool(frame.joints) and all(frame.joint_holds.get(tuple(pr)) for pr in frame.joints) and all(i in frame.stated_feet for i in frame.feet)


def _stated_joints_words(frame: Frame) -> str:
    """'2 joints state how they hold (MT.1 stiff, MT.2 a pin), held so in every case; the other 3 are tried both ways.', or nothing where none does."""
    said = {}
    for pr, lab in zip(frame.joints, frame.joint_labels):
        h = frame.joint_holds.get(tuple(pr))
        if h:
            said.setdefault(_stated_id(lab) or lab, h)
    if not said:
        return ""
    rest = len(_joint_labels_open(frame)[0])
    n = len(said)
    return (f"{n} joint{'s state how they hold' if n != 1 else ' states how it holds'} ({', '.join(f'{k} stiff' if h == 'stiff' else f'{k} a pin' for k, h in said.items())}), held so in every case"
            + (f"; the other {rest} {'is' if rest == 1 else 'are'} tried both ways, stiff and as a pin." if rest else "."))


def deciding_joints(s: Structure, frame: Frame, built: dict, feet: str = "fixed", folder: str | None = None, book: Book | None = None) -> dict:
    """Where it falls with its joints as pins: the fewest joints that, stated stiff (the rest pins), hold it up, found by trying each alone, then building up one at a time.

    Gives {"each": [labels], "together": [labels] or None, "move_m": {label or "together": the most it then moves}, "tried": n, "of": n, "moves": [offers]}.
    """
    labels, pairs_of = _joint_labels_open(frame)
    held = held_feet(frame, feet)
    F = built["loads"][0][0]

    def tried(chosen):
        saved = dict(frame.joint_holds)
        for lab in chosen:
            for pr in pairs_of[lab]:
                frame.joint_holds[pr] = "stiff"
        try:
            red = reduce(frame, built, False, held)
            return quick(frame, built, red["Kr"], (red["Tf"].T @ F)[:, None], red["Tf"], red["lines_of"])
        finally:
            frame.joint_holds = saved

    allowed = max(LOST_LEAST, JOINT_TRIES_BEAMS // max(len(frame.beams), 1))
    out = {"each": [], "together": None, "move_m": {}, "share": {}, "tried": 0, "of": len(labels), "moves": []}
    mat = material(book) if book is not None else None
    near = {}
    for lab in labels[:allowed]:
        q = tried([lab])
        out["tried"] += 1
        if q["stands"]:
            out["each"].append(lab)
            out["move_m"][lab] = float(np.linalg.norm(q["shifts"][:, :3], axis=1).max())
            if mat is not None:
                out["share"][lab] = float(_bent(built, q["shifts"], 0, mat).max())
        else:
            near[lab] = len(q["falls_lines"])
    if not out["each"] and near:
        chosen, left = [], sorted(near, key=lambda lab: (near[lab], labels.index(lab)))
        while left and out["tried"] < 3 * allowed:
            best = None
            for lab in list(left):
                q = tried(chosen + [lab])
                out["tried"] += 1
                if q["stands"]:
                    out["together"] = chosen + [lab]
                    out["move_m"]["together"] = float(np.linalg.norm(q["shifts"][:, :3], axis=1).max())
                    if mat is not None:
                        out["share"]["together"] = float(_bent(built, q["shifts"], 0, mat).max())
                    break
                if best is None or len(q["falls_lines"]) < best[0]:
                    best = (len(q["falls_lines"]), lab)
                if out["tried"] >= 3 * allowed:
                    break
            if out["together"] or best is None:
                break
            chosen.append(best[1])
            left.remove(best[1])
    where = folder or s.name
    meetings = {m.get("id"): m for m in stated_meetings(s) if isinstance(m, dict)}
    sheet = _sheet_with(frame, book, held, [[lab] for lab in out["each"][:OFFERED]] or ([out["together"]] if out["together"] else []), pairs_of)
    for lab in (out["each"][:OFFERED] if out["each"] else out["together"] or []):
        ident = _stated_id(lab)
        if ident in meetings:
            m = meetings[ident]
            (ja, jb) = m["joins"][:2]
            command = f"python -m bower.table join {where} {ident} {ja['line']}@{float(ja['at_m']):.4f} {jb['line']}@{float(jb['at_m']):.4f} --what={m.get('what')} --holds=stiff"
        else:
            a, b = pairs_of[lab][0]
            command = (f"python -m bower.table join {where} <id> {frame.node_line[a]}@{frame.node_at[a]:.4f} {frame.node_line[b]}@{frame.node_at[b]:.4f} "
                       "--what=<lap|bolted|bound|splice> --holds=stiff")
        then = out["move_m"].get(lab, out["move_m"].get("together"))
        then_share = out["share"].get(lab, out["share"].get("together"))
        key = (lab,) if lab in out["each"] else tuple(out["together"])
        wind_said = ""
        if sheet and key in sheet["with"]:
            got = sheet["with"][key]
            name = ident or lab
            wind_said = (f"{name} stated stiff{'' if lab in out['each'] else ' with ' + _and([_stated_id(x) or x for x in out['together'] if x != lab])}: "
                         + (f"as a sheet bent to {_pct(got['share'])} (the wind from the {got['from']}), the other joints pins" if got["share"] is not None else "it still falls in a wind as a sheet, the other joints pins")
                         + (f"; with every joint stiff, {_pct(sheet['stiff'])}" if sheet["stiff"] is not None else "") + ". ")
        out["moves"].append({"do": "join", "command": command, "holds": "stiff",
                             "words": f"{wind_said}State {lab} stiff{'' if lab in out['each'] else ' (with the others named)'}: {command}. {PROMISE}",
                             "would": {"moves": None, "hums": None, "move_m": None if then is None else round(then, 6), "case": CASE_WORDS["pinned", feet] + (f", {ident} stiff" if ident else f", {lab} stiff"),
                                       "worst": {"stands": True, "move_m": None if then is None else round(then, 6), "share": None if then_share is None else round(then_share, 4)},
                                       **({"sheet_share": sheet["with"][key]["share"], "sheet_share_every_joint_stiff": sheet["stiff"]} if sheet and key in sheet["with"] else {})}})
    return out


def _sheet_with(frame: Frame, book: Book | None, held: dict, sets: list, pairs_of: dict) -> dict | None:
    """How hard the wind as a sheet (the worst of eight ways) bends it with each set of joints stated stiff and the rest pins, and with every joint stiff: None where the book has no wind."""
    if book is None or WIND_FIGURE not in book or not sets:
        return None
    mat = material(book)
    fr = Frame(**{f: getattr(frame, f) for f in frame.__dataclass_fields__})
    fr.push_share = None
    fr.wind = [w["sheet"] for w in wind_loads(fr, float(book.value(WIND_FIGURE)))]
    bl = assemble(fr, mat)
    cols = list(range(1, len(bl["loads"])))

    def worst(stiff):
        red = reduce(fr, bl, stiff, held)
        F = np.column_stack([bl["loads"][0][0]] + [bl["loads"][c][0] for c in cols])
        q = quick(fr, bl, red["Kr"], red["Tf"].T @ F, red["Tf"], red["lines_of"])
        if not q["stands"]:
            return {"share": None, "from": None}
        shares = [float(_bent(bl, u, c, mat).max()) for c, u in zip(cols, q["more"])]
        k = int(np.argmax(shares))
        return {"share": round(shares[k], 4), "from": COMPASS[k]}

    out = {"stiff": worst(True)["share"], "with": {}}
    saved = dict(fr.joint_holds)
    for chosen in sets:
        fr.joint_holds = dict(saved)
        for lab in chosen:
            for pr in pairs_of[lab]:
                fr.joint_holds[pr] = "stiff"
        out["with"][tuple(chosen)] = worst(False)
    fr.joint_holds = saved
    return out


def _stated_note(s: Structure, meetings, book: Book, frame: Frame, deciding: dict, kindest: dict | None, rests) -> dict:
    """standing.stated: the joints not stated make the worse bound fall, so nobody can say it stands. The fewest that, stated stiff, hold it up are one move, all its commands,
    tried whole, with what each check would then say; a single joint follows only where it alone holds it up."""
    import copy

    sets = [[lab] for lab in deciding["each"][:OFFERED]] if deciding["each"] else ([deciding["together"]] if deciding["together"] else [])
    best = None if kindest is None else {"stands": True, "move_m": round(kindest["lines"][kindest["worst_move"]]["move_m"], 6), "share": round(kindest["share"], 4)}
    by_lab = {}
    for lab, m in zip(deciding["each"][:OFFERED] if deciding["each"] else deciding["together"] or [], deciding["moves"]):
        by_lab[lab] = m
    moves, after = [], []
    for chosen in sets:
        ids = [_stated_id(lab) or lab for lab in chosen]
        key = chosen[0] if len(chosen) == 1 else "together"
        worst = {"stands": True, "move_m": round(deciding["move_m"][key], 6), "share": round(deciding["share"][key], 4) if key in deciding["share"] else None}
        people_after = None
        if all(_stated_id(lab) for lab in chosen) and s.lines:  # every one a stated meeting: ask the people of it as it would then be
            s2 = copy.copy(s)
            s2.meetings = [dict(m, holds="stiff") if isinstance(m, dict) and m.get("id") in ids else m for m in s.meetings]
            got = people_worst(s2, meetings, book)
            bounds = {k: v for k, v in got["bounds"].items()}
            if bounds and not any(v["falls"] for v in bounds.values()):
                shares = {k: max(v[x]["share"] for x in PEOPLE_KINDS if v.get(x)) for k, v in bounds.items()}
                hi, lo = max(shares.values()), min(shares.values())
                people_after = {"share_best": round(lo, 4), "share_worst": round(hi, 4), "says": "no" if lo >= 1 else "unknown" if hi >= 1 else "fine"}
        commands = [by_lab[lab]["command"] for lab in chosen]
        span = ids[0] if len(ids) == 1 else (f"{ids[0]} to {ids[-1]}" if len(ids) > 3 else _and(ids))
        lead = f"State {'this joint' if len(ids) == 1 else f'these {len(ids)} joints'} stiff ({span}): it then stands with every other joint a pin"
        clauses = [f"standing timber, at worst bent to {_pct(worst['share'])} under its own weight ({'a measure' if worst['share'] is not None and worst['share'] < 1 else 'past its strength'})" if worst["share"] is not None else "standing timber, it stands"]
        if people_after:
            pb, pw = people_after["share_best"], people_after["share_worst"]
            fig = _pct(pb) + " in both bounds" if abs(pb - pw) < 5e-4 else f"{_pct(pb)} at best and {_pct(pw)} at worst"
            clauses.append(f"a person on it, {fig} ({ {'fine': 'fine', 'unknown': 'still not known', 'no': 'no'}[people_after['says']] })")
        move = {"do": "join", "holds": "stiff", "command": commands[0], **({"commands": commands} if len(commands) > 1 else {}), "joints": ids,
                "words": f"{lead}. After it: {'; '.join(clauses)}. " + " ; ".join(commands) + f". {PROMISE}",
                "would": {"moves": None, "hums": None, "best": best, "worst": worst, **({"people": people_after} if people_after else {})}}
        moves.append(move)
        after.append({"lead": lead, "clauses": clauses})
    first = moves[0] if moves else None
    text = (f"With its joints as pins it falls, and they do not say how they hold ({counted_words(frame)}): so nobody can say it stands, and its other checks are unknown for it. "
            f"The first cure is to state them. " + (f"{after[0]['lead']}. After it: {'; '.join(after[0]['clauses'])}. " if after else "")
            + f"{PROMISE} Once stated, it waits on the engineer and the maker to make the joints so.")
    note = N.note(STATING, [], "unknown", text, {"counted": counted_words(frame), "chosen": first["joints"] if first else [], "best": best,
                                                "worst_after": first["would"]["worst"] if first else None, "people_after": first["would"].get("people") if first else None}, rests, moves)
    return note | {"waits_on": "designer", "short": STATED_SHORT, "_after": after}


def _deciding_words(d: dict) -> str:
    if d["each"]:
        names = d["each"]
        return (f"Stated stiff, {_and(names[:4]) + (f' or any of {len(names) - 4} more' if len(names) > 4 else '')} {'alone holds' if len(names) == 1 else 'each alone would hold'} it up "
                f"(it then moves at most {_mm(min(d['move_m'][n] for n in names))}). {PROMISE}")
    if d["together"]:
        return f"No one joint stated stiff holds it up; {_and(d['together'])} together would (it then moves at most {_mm(d['move_m']['together'])}). {PROMISE}"
    return f"No joint stated stiff, of the {d['tried']} tried among {d['of']}, holds it up: something else falls, such as a line with no foot."


def check(s: Structure, meetings=(), loads=(), book: Book | None = None, folder: str | None = None) -> tuple[list, list, dict]:
    """Whether the timber of a structure stands by itself, and what losing one piece does: the checks run, their notes, and what is said along each line.

    Where some line is there for some phases only (`structure.present`), every question is asked
    for each stretch of years in which the timber is the same, over the timber there then; and
    one piece lost is asked of the last year's timber. Otherwise as `_check_timber`.
    """
    if not s.lines:
        return [], [], {}
    book = book or read_book(BOOK_PATH)
    spans = stretches(s)
    if spans is None:
        checks, notes, paint, found = _check_timber(s, meetings, loads, book, folder)
        if cable_words(s):
            checks[0]["more"].insert(-1, cable_words(s))
        lost_checks, lost_notes, lost_paint = lost_check(s, found, book)
        paint.update(lost_paint)  # a line whose loss fells the rest is painted no whole
        return checks + lost_checks, notes + lost_notes, paint
    planned = counts.planned(s)
    years = structure.phase_years(s)
    all_notes, paint, tally, last = [], {}, {w: 0 for w in N.SAYS}, None
    for k, (pids, ids) in enumerate(spans):
        here = in_phase(s, ids)
        if not here.lines:
            continue
        given = [ld for ld in loads or () if ld.get("line") in ids]
        checks_k, notes_k, paint_k, found = _check_timber(here, meetings_in(meetings, ids), given, book, folder)
        living_counts = any(planned.get(pid) for pid in pids)
        words = _stretch_words(s, pids, ids, years, final=k == len(spans) - 1)
        for n in notes_k:
            n["text"] = f"{words}: " + n["text"][0].lower() + n["text"][1:]
            n["phase"] = pids[0]
            n["figures"]["phases"] = list(pids)
            n["figures"]["lines_here"] = sorted(ids)
            if n["says"] == "no" and living_counts:  # timber alone may fail where the trees are meant to take a share: that is asked in standing.living, never said no here
                n["says"] = "unknown"
                n["text"] = n["text"].replace(SIEVE, "Stems are planned to count as structure by then: what the trees could add is asked in standing.living. " + SIEVE)
        for line_id, painted in paint_k.items():
            if any(n["says"] == "no" and line_id in (n["about"] or [line_id]) for n in notes_k):
                paint.setdefault(line_id, painted)
        for word, count in checks_k[0]["lines"].items():
            tally[word] += count
        all_notes += notes_k
        last = (here, found, pids)
    more = _book_more(book)
    more.insert(-1, "Some timber is there for some years only, so each stretch of years in which the timber is the same is asked over the timber there then; a joint on a line that is not there is not there either. "
                    "Whether a year may lean on living wood at all is the designer's and an engineer's to decide, and nothing here decides it.")
    if cable_words(s):
        more.insert(-1, cable_words(s))
    checks = [{"id": CHECK, "asks": ASKS, "book": book.name, "lines": tally, "more": more}]
    here, found, pids = last
    lost_checks, lost_notes, lost_paint = lost_check(here, found, book)
    for n in lost_notes:
        n["text"] = f"Of the timber there in year {years[pids[0]]}, the last: " + n["text"][0].lower() + n["text"][1:]
        n["phase"] = pids[0]
    paint.update(lost_paint)
    return checks + lost_checks, all_notes + lost_notes, paint


def stretches(s: Structure):
    """Where some line is there for some phases only: each run of phases, in order of year, in which the same lines are there, as (phase ids, line ids). None where every line is there always."""
    if not s.line_phases or not s.phases:
        return None
    order = sorted((p for p in s.phases if isinstance(p, dict) and isinstance(p.get("year"), int)), key=lambda p: p["year"])
    out = []
    for phase in order:
        ids = frozenset(structure.lines_in(s, phase["id"]))
        if out and out[-1][1] == ids:
            out[-1][0].append(phase["id"])
        else:
            out.append(([phase["id"]], ids))
    return out


def in_phase(s: Structure, ids) -> Structure:
    """The structure with only these lines: their feet, the joints it states between them, and the bonds between what is left. Every stem is kept, its timber there or not."""
    from dataclasses import replace

    ids = set(ids)
    members = [m for m in s.living_members if isinstance(m, dict)]  # a stem outlives its timber: kept, and asked of only where the trees are at their most (bound_of)
    kept = {m.get("id") for m in members}

    def keeps(bond) -> bool:
        return all((e.get("line") in ids) if "line" in e else (e.get("living") in kept) for e in bond.get("joins") or [] if isinstance(e, dict))

    out = replace(s, lines=[m for m in s.lines if m.id in ids], feet=[f for f in s.feet if isinstance(f, dict) and f.get("line") in ids],
                  meetings=[m for m in s.meetings if isinstance(m, dict) and all(isinstance(j, dict) and j.get("line") in ids for j in m.get("joins") or [])],
                  living_members=members, bonds=[b for b in s.bonds if isinstance(b, dict) and keeps(b)], line_phases={})
    for key in ("containers", "_phases", "_without"):  # what is hung on it, and the years it is asked in, go with it
        if key in vars(s) and key not in vars(out):
            object.__setattr__(out, key, vars(s)[key])
    out.__dict__["_order"] = [p_.get("id") for p_ in sorted((p_ for p_ in s.phases if isinstance(p_, dict) and isinstance(p_.get("year"), int)), key=lambda p_: p_["year"])]
    return out


def meetings_in(meetings, ids) -> list:
    return [m for m in meetings or () if all(b.get("line") in ids for b in m.get("between") or [])]


def _stretch_words(s: Structure, pids: list, ids, years: dict, final: bool) -> str:
    """'From year 0 to year 5, with P.1 and P.2 in', 'From year 10, with P.1 and P.2 taken away'."""
    first, end = years[pids[0]], years[pids[-1]]
    when = f"From year {first}" if final else f"In year {first}" if len(pids) == 1 else f"From year {first} to year {end}"
    staying = [l for l in s.line_phases if l in ids]
    gone = [l for l in s.line_phases if l not in ids and (s.line_phases[l] or {}).get("until") and years[s.line_phases[l]["until"]] <= first]
    coming = [l for l in s.line_phases if l not in ids and l not in gone]
    parts = []
    if staying:
        parts.append(f"with {_and(staying)} in")
    if gone:
        going = [m.get("id") for m in s.meetings if isinstance(m, dict) and any(isinstance(j, dict) and j.get("line") in gone for j in m.get("joins") or [])]
        parts.append(f"with {_and(gone)} taken away" + (f" and the joint{'s' if len(going) != 1 else ''} {_and(going)} with {'it' if len(gone) == 1 else 'them'}" if going else ""))
    if coming:
        parts.append(f"before {_and(coming)} {'is' if len(coming) == 1 else 'are'} put in")
    return when + (", " + " and ".join(parts) if parts else "")


def _and(names: list) -> str:
    names = list(names)
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def _check_timber(s: Structure, meetings=(), loads=(), book: Book | None = None, folder: str | None = None) -> tuple[list, list, dict, dict]:
    """Whether the timber of a structure stands by itself under its own weight and the loads given: the check run, its notes, and what is said along each line.

    `meetings` are where timbers were found to meet, in the shape bower/meetings.py gives; the
    joints the structure states (its own `meetings`) are read from it. `loads` are
    {"line", "at_m", "force_n": [x, y, z]} or {"line", "per_m_n": [x, y, z]}, each with its
    "standing": {"status", "source"}. Refused, in words, where a load does not say its standing.
    """
    book = book or read_book(BOOK_PATH)
    rests_on = [book.get(f) for f in FIGURES] + ([book.get(PUSH_FIGURE)] if PUSH_FIGURE in book else [])
    found = run_cases(s, meetings, loads, book)
    cases, frame = found["cases"], found["frame"]
    one_way = _all_stated(frame)
    if one_way:  # every joint and foot states how it holds: the four cases are one
        cases = [dict(cases[0], words="every joint and foot held as stated")]
    standing = [c for c in cases if c["stands"]]
    kindest = min(standing, key=lambda c: c["share"]) if standing else None
    worst = max(standing, key=lambda c: c["share"]) if standing else None
    says = "no" if (kindest is None or kindest["share"] >= 1.0) else "unknown"
    every_case = bool(standing) and len(standing) == len(cases) and worst["share"] < 1.0
    if says == "unknown" and every_case:  # it stands in every case, both bounds, under the strength: a measure of what was found, with the sieve's caveat, not an open question
        says = "fine"
    pushed = [c for c in cases if c.get("push")]
    push_up = [c for c in pushed if c["push"]["stands"]]
    push_kind = min(push_up, key=lambda c: (c["push"]["stress_share"], c["push"]["move_m"])) if push_up else None
    share = frame.push_share
    if pushed and (push_kind is None or push_kind["push"]["stress_share"] >= 1.0):
        says = "no"

    # the structure's note
    ids = [m.id for m in s.lines]
    alone = [l for l in ids if l not in frame.joined]
    footed = {frame.node_line[i] for i in frame.feet}
    if kindest is None:
        first = "It falls in every case: no way of holding its joints and feet that the sieve tries keeps it up."
    elif says == "no":
        first = f"Even {_best(kindest)}: more than it can bear with no safety factor at all, so it does not stand as drawn."
    else:
        first = _best(kindest)[0].upper() + _best(kindest)[1:] + "."
    deciding, falls = None, _falling(cases)
    if falls == "It falls whenever its joints are pins.":
        deciding = deciding_joints(s, frame, found["built"], "fixed", folder, book)
        if deciding["moves"]:  # the cure is stating: said once, in a note of its own, which this one points to
            falls = f"It falls whenever its joints are pins: whether it stands waits on stating them ({STATING})."
        else:
            falls = falls + " " + _deciding_words(deciding)
    if one_way:
        sentences = ["Every joint and foot states how it holds, so it is asked the one way they state.", first, falls]
    else:
        sentences = [w for w in (_stated_feet_words(frame), _stated_joints_words(frame)) if w] + [first, falls]
    if frame.held_to:
        sentences.insert(0, f"Held by {'a tie' if len(frame.held_to) == 1 else f'{len(frame.held_to)} ties'}, {_tie_names(frame)}, each {TIE_WORDS}.")
    if pushed:
        if push_kind is None:
            sentences.append(f"Pushed sideways by {_share_words(share)} of its weight, it falls in every case: nothing stops it racking.")
        else:
            pk = push_kind["push"]
            lean = f", 1/{1 / pk['share_of_height']:.0f} of its height," if pk.get("share_of_height") else ""
            sentences.append(f"Pushed sideways by {_share_words(share)} of its weight, the worst way ({pk['way']}), it leans {_mm(pk['move_m'])} at {pk['line']}{lean} at best"
                             + (" and is bent past its strength." if pk["stress_share"] >= 1.0 else ".") + (" It falls that way " + ("whenever its feet are pins." if {(c['joints'], c['feet']) for c in pushed if not c['push']['stands']} == {('stiff', 'pinned'), ('pinned', 'pinned')} else "in some cases.") if len(push_up) < len(pushed) else ""))
    src = frame.sources
    if sum(src.values()):
        sentences.append(f"It is joined at {sum(src.values())} place{'s' if sum(src.values()) != 1 else ''}: {src['drawn']} drawn at a shared node, {src['stated']} stated as a meeting, {src['found']} found where timbers pass through or touch.")
    else:
        sentences.append("No joint is drawn, stated or found.")
    if alone:
        unfooted = [l for l in alone if l not in footed]
        sentences.append(f"{len(alone)} of {len(ids)} lines {'is' if len(alone) == 1 else 'are'} joined to no other timber and stand{'s' if len(alone) == 1 else ''} by {'its' if len(alone) == 1 else 'their'} foot alone"
                         + (f" ({_names(alone)})" if len(alone) <= 6 else "") + (f"; {_names(unfooted)} {'has' if len(unfooted) == 1 else 'have'} no foot either" if unfooted else "") + ".")
        if len(alone) * 2 > len(ids):
            sentences.append("The sieve joins only timbers that pass through or touch each other, or that the structure says are joined.")
    sentences.append(SIEVE)
    text = " ".join(x for x in sentences if x)
    more = [_case_sentence(c) for c in cases] + [x for x in (_push_sentence(c, share) for c in cases) if x]
    given = list(loads or ())
    if given:
        more.append(f"Besides its own weight it carries {len(given)} given load{'s' if len(given) != 1 else ''}: " + "; ".join(f"{ld['standing']['status']}, {ld['standing']['source']}" for ld in given) + ".")
    figures = {"cases": [_case_figures(c) for c in cases], "kindest": None if kindest is None else [kindest["joints"], kindest["feet"]],
               "joined_to_nothing": alone, "joints": dict(src),
               "loads": [dict(ld) for ld in given], "beams": len(frame.beams), "points": len(frame.points),
               "push": None if not pushed else {"share": share, "height_m": round(found["height_m"], 3), "cases": [dict(c["push"], joints=c["joints"], feet=c["feet"]) for c in pushed]},
               "weighed": [_weighed(l, f"bent, as a share of its characteristic strength, under its own weight, {c['words']}", v["stress_share"], 1.0, "share")
                           for c in cases if c["stands"] for l, v in sorted(c["lines"].items())]}
    moves = []
    if alone and len(alone) * 2 > len(ids):
        moves.append({"words": "Where timbers are meant to be held to each other, say so: state the joint in the structure (its meetings: lap, bolted, bound or splice)."})
    stated_note = None
    if deciding and deciding["moves"]:
        figures["deciding_joints"] = {k: deciding[k] for k in ("each", "together", "tried", "of")} | {"move_m": {k: round(v, 6) for k, v in deciding["move_m"].items()}}
        stated_note = _stated_note(s, meetings, book, frame, deciding, kindest, rests_on)
    if any(not c["stands"] for c in cases):
        moves.append({"words": "Where it falls: give the moving lines another foot, join them to a line that stands, or make the joints stiff."})
    if says == "no" and kindest is not None:
        moves.append({"words": "Where it is bent too hard: make the line deeper the way it bends, shorten its span with another foot or a joint, or carry less on it."})
    moves.append({"words": "Have an engineer check it: this check can only reject a design."})
    head = N.note(CHECK, [], says, text, figures, rests_on, moves)
    head["more"] = more
    if says == "fine":
        head["measure"] = True
    out_notes = [head]
    if stated_note is not None:
        head["echo_of"] = STATING
        out_notes.append(stated_note)

    # one note for each line that is the worst in some case
    named = []
    for c in cases:
        for l in ((c["worst_move"], c["worst_stress"]) if c["stands"] else (c["falls_lines"] if kindest is None else ())):
            if l not in named:
                named.append(l)
    tally = {word: 0 for word in N.SAYS}
    line_says = {}
    for m in s.lines:
        if kindest is not None:
            line_says[m.id] = "no" if kindest["lines"][m.id]["stress_share"] >= 1.0 else "fine" if every_case and all(c["lines"][m.id]["stress_share"] < 1.0 for c in cases) else "unknown"
        else:
            line_says[m.id] = "no" if all(m.id in c["falls_lines"] for c in cases) else "unknown"
        tally[line_says[m.id]] += 1
    for l in named:
        if kindest is None:
            first = f"{l} falls in every case."
        else:
            best = _best(kindest, l)
            first = f"{l} moves or bends most in at least one case; {best}" + (", more than it can bear with no safety factor." if line_says[l] == "no" else ".")
        text = " ".join(x for x in (first, _falling(cases, l), "A sieve, not an engineer's check.") if x)
        line_more = [_case_sentence(c, l) if (c["stands"] or l in c["falls_lines"]) else f"{c['words'][0].upper() + c['words'][1:]}: the structure falls, though {l} is not among the lines that move." for c in cases]
        note = N.note(CHECK, l, line_says[l], text, {"cases": [_case_figures(c, l) if (c["stands"] or l in c["falls_lines"]) else {"joints": c["joints"], "feet": c["feet"], "stands": False} for c in cases]}, rests_on)
        note["more"] = line_more
        if line_says[l] == "fine":
            note["measure"] = True
        if stated_note is not None and line_says[l] == "unknown":  # unknown only because the worse bound falls for want of stating
            note["echo_of"] = STATING
        out_notes.append(note)

    # paint: only where something is said that a designer can act on. A line is painted no over the
    # stretch whose stress is more than the strength in the kindest case that stands, or whole where
    # every case falls and it moves; the rest of a painted line is left as nothing said (f, which
    # the table shows as the timber's own colour and which never outweighs another check). A line
    # with nothing of that kind is not painted at all: unknown is said in the notes, not in colour.
    paint = {}
    for m in s.lines:
        if line_says[m.id] != "no":
            continue
        count = max(1, math.ceil(m.path.length / PAINT_STEP_M * (1 - 1e-9)))
        step = m.path.length / count
        if kindest is None:
            letters = "n" * (count + 1)
        else:
            shares = kindest["lines"][m.id]["shares"]
            letters = "".join("n" if min(shares, key=lambda a: abs(a[0] - j * step))[1] >= 1.0 else "f" for j in range(count + 1))
        paint[m.id] = {"step_m": round(step, 5), "says": letters}
    checks = [{"id": CHECK, "asks": ASKS, "book": book.name, "lines": tally, "more": _book_more(book)}]
    if stated_note is not None:
        checks.append({"id": STATING, "asks": ASKS_STATED, "book": book.name, "more": [PROMISE, "A cause said once: the other checks it makes unknown point to it (their echo_of)."]})
    return checks, out_notes, paint, found


# --- one piece lost -----------------------------------------------------------------------

LOST = "standing.lost"
ASKS_LOST = "If one piece is lost, does the rest still stand?"
DOUBLES = 2.0  # a loss that makes the rest move more than this many times as far is told
NOTICED = 1e-4  # and only where it then moves more than this share of the structure's size (a tenth of a millimetre a metre): twice nothing is nothing


def lost_pieces(frame: Frame, built: dict, lines=None, joints=True, budget_s: float | None = LOST_S) -> dict:
    # `joints`: True for every joint, False for none, or the labels of those to try
    """In the kindest case (joints stiff, feet held): each line taken away in turn, then each joint, and what the rest does.

    A lost line's beams are struck out of the assembled stiffness and its weight out of the load
    (no model is built again); a lost joint is a new reduction without it. Joints are tried while
    the model's size allows (`budget_s` beams' worth, shared out; None for every one); those not tried are said.
    """
    import time

    began = time.perf_counter()
    held = held_feet(frame, "fixed")
    red = reduce(frame, built, True, held)
    Tf, Kr, lines_of = red["Tf"], red["Kr"], red["lines_of"]
    F = built["F"]
    base = quick(frame, built, Kr, Tf.T @ F, Tf, lines_of)
    out = {"stands": base["stands"], "lines": {}, "joints": {}, "untried": []}
    if not base["stands"]:
        return out
    move0 = np.linalg.norm(base["shifts"][:, :3], axis=1)
    m0 = float(move0.max())
    n = built["n"]
    beams_of = {}
    for b, beam in enumerate(frame.beams):
        beams_of.setdefault(beam[5], []).append(b)
    names = list(dict.fromkeys(frame.node_line)) if lines is None else list(lines)
    dofs, kg, f_beam = built["dofs"], built["kg"], built["f_beam"]

    def told(result, gone_points) -> dict:
        if not result["stands"]:
            return {"falls": result["falls_lines"]}
        move = np.linalg.norm(result["shifts"][:, :3], axis=1)
        if gone_points:
            move[list(gone_points)] = 0.0
        k = int(np.argmax(move))
        return {"falls": [], "move_m": float(move[k]), "times": float(move[k] / m0) if m0 > 0 else 1.0, "line": frame.node_line[k], "at_m": frame.node_at[k]}

    for line in names:
        bs = beams_of.get(line, [])
        if not bs:
            continue
        rows = np.repeat(dofs[bs], 12, axis=1).ravel()
        cols = np.tile(dofs[bs], (1, 12)).ravel()
        K_line = sp.csr_matrix((kg[bs].ravel(), (rows, cols)), shape=(6 * n, 6 * n))
        F_line = np.zeros(6 * n)
        np.add.at(F_line, dofs[bs].ravel(), f_beam[bs].ravel())
        own = [i for i, l in enumerate(frame.node_line) if l == line]
        for i in own:
            if i in frame.forces:
                F_line[6 * i : 6 * i + 3] += frame.forces[i]
        result = quick(frame, built, (Kr - Tf.T @ K_line @ Tf).tocsc(), Tf.T @ (F - F_line), Tf, lines_of)
        if not result["stands"]:
            result["falls_lines"] = [l for l in result["falls_lines"] if l != line]
            if not result["falls_lines"]:  # only the lost line's own points, left floating: the rest stands
                result = {"stands": True, "shifts": np.zeros((n, 6))}
        out["lines"][line] = told(result, own)
    labels = list(dict.fromkeys(frame.joint_labels)) if joints is True else list(joints or [])
    allowed = len(labels) if budget_s is None else max(LOST_LEAST, int(budget_s) // max(len(frame.beams), 1))
    out["untried"], out["allowed"] = labels[allowed:], allowed
    for label in labels[:allowed]:
        kept = [pair for pair, lab in zip(frame.joints, frame.joint_labels) if lab != label]
        r2 = reduce(frame, built, True, held, kept)
        out["joints"][label] = told(quick(frame, built, r2["Kr"], r2["Tf"].T @ F, r2["Tf"], r2["lines_of"]), ())
    out["took_s"] = time.perf_counter() - began
    return out


def _lost_words(found: dict, size: float = 0.0) -> tuple[list, list, list]:
    """The pieces whose loss fells some of the rest, those whose loss more than doubles its movement, and those that leave it standing much as it was."""
    fells, doubles, fine = [], [], []
    for piece, r in found.items():
        if r["falls"]:
            fells.append((piece, r["falls"]))
        elif "times" not in r:  # only what bore on it alone went with it
            fine.append(piece)
        elif r["times"] > DOUBLES and r["move_m"] > NOTICED * size:
            doubles.append((piece, r))
        else:
            fine.append(piece)
    return fells, doubles, fine


def _size(frame: Frame) -> float:
    X = np.asarray(frame.points)
    return float(np.linalg.norm(X.max(axis=0) - X.min(axis=0))) if len(X) else 0.0


def _living_lost(frame: Frame, built: dict, stems: list, year: int) -> str:
    """One sentence: with the trees at their most in the last year, what losing one stem or one bond does."""
    bonds = [lab for lab in dict.fromkeys(frame.joint_labels) if lab.startswith("the bond ")]
    r = lost_pieces(frame, built, lines=stems, joints=bonds, budget_s=LIVING_LOST_S)
    if not r["stands"]:
        return f"By year {year}, with the trees at their most and every joint stiff and every foot held, it does not stand whole, so losing one stem or bond was not asked."
    told = {**r["lines"], **r["joints"]}
    fells, doubles, fine = _lost_words(told, _size(frame))
    parts = []
    if fells:
        parts.append("losing " + "; or ".join(f"{p} brings {_names(d)} down" for p, d in fells[:3]))
    if doubles:
        parts.append(f"losing {_names([p for p, _ in doubles])} makes it move more than twice as far")
    if fine and not fells and not doubles:
        parts.append(f"losing any one of the {len(fine)} stems and bonds tried leaves it standing, moving no more than twice as far")
    elif fine:
        parts.append(f"losing any one of the other {len(fine)} leaves it standing")
    untried = f" ({len(r['untried'])} bonds not tried: the model's size allows {r['allowed']})" if r["untried"] else ""
    return f"By year {year}, with the trees at their most: " + "; ".join(parts) + untried + "."


def _goes_with(frame: Frame, result: dict) -> dict:
    """For each piece lost (a line or a joint), the falling lines whose only way down was through it: with it gone, nothing joins them to a foot. Taken out of what falls and told apart (in place)."""
    footed = {frame.node_line[i] for i in list(frame.feet) + list(frame.roots)}
    links = [(frame.node_line[a], frame.node_line[b], lab) for (a, b), lab in zip(frame.joints, frame.joint_labels)]
    out = {}

    def grounded(without_line=None, without_label=None) -> set:
        """The lines joined to a foot, through joints, with one line or one joint gone."""
        reach = {l for l in footed if l != without_line}
        grew = True
        while grew:
            grew = False
            for la, lb, lab in links:
                if lab == without_label or without_line in (la, lb) or la == lb:
                    continue
                if (la in reach) != (lb in reach):
                    reach |= {la, lb}
                    grew = True
        return reach

    for kind, key in (("lines", "line"), ("joints", "label")):
        for piece, r in result[kind].items():
            if not r.get("falls"):
                continue
            reach = grounded(without_line=piece) if kind == "lines" else grounded(without_label=piece)
            gone = [l for l in r["falls"] if l not in reach]
            if gone:
                out[piece] = gone
                r["falls"] = [l for l in r["falls"] if l in reach]
    return out


def _goes_with_words(s: Structure, frame: Frame, goes_with: dict) -> list:
    """A branch goes with its stem, said once for the line and the joint it hangs from, with the share that goes where more than one piece goes: a measure, no judgement."""
    lengths = {m.id: m.path.length for m in s.lines}
    total = sum(lengths.values()) or 1.0
    links = {lab: {frame.node_line[a], frame.node_line[b]} for (a, b), lab in zip(frame.joints, frame.joint_labels)}
    lines = {k: v for k, v in goes_with.items() if k in lengths}
    joints = {k: v for k, v in goes_with.items() if k not in lengths}
    out, said_joints = [], set()
    for piece, gone in lines.items():
        through = [lab for lab, g in joints.items() if g == gone and piece in links.get(lab, set())]
        said_joints |= set(through)
        rest = [l for l in lengths if l != piece]
        if set(gone) >= set(rest):
            out.append(f"Losing {piece} takes all of it: everything bears on {piece}.")
            continue
        share = sum(lengths.get(l, 0.0) for l in gone) / total
        via = f", through {through[0].split(' (')[0]}," if through else ""
        either = "either" if through else "it"
        out.append(f"{_and(gone)} {'bears' if len(gone) == 1 else 'bear'} only on {piece}{via} so {'it goes' if len(gone) == 1 else 'they go'} with {either}"
                   + (f" ({_pct(share)} of the timber by length)." if len(gone) > 1 else "."))
    for lab, gone in joints.items():
        if lab not in said_joints:
            out.append(f"{_and(gone)} {'hangs' if len(gone) == 1 else 'hang'} only from {lab.split(' (')[0]}, so {'it goes' if len(gone) == 1 else 'they go'} with it.")
    return out[:5]


def lost_check(s: Structure, found_cases: dict, book: Book) -> tuple[list, list, dict]:
    """standing.lost: what losing one line, or one joint, does to the rest, in the kindest case."""
    frame, built = found_cases["frame"], found_cases["built"]
    result = lost_pieces(frame, built)
    tally = {w: 0 for w in N.SAYS}
    rests_on = [book.get(f) for f in FIGURES]
    if not result["stands"]:
        tally["unknown"] += 1
        note = N.note(LOST, [], "fine", "With every joint stiff and every foot held it does not stand whole, so nothing can be said of losing one piece of it. " + SIEVE, {}, rests_on) | {"measure": True}
        return [{"id": LOST, "asks": ASKS_LOST, "book": book.name, "lines": tally}], [note], {}
    size = _size(frame)
    goes_with = _goes_with(frame, result)
    fells, doubles, fine = _lost_words(result["lines"], size)
    jfells, jdoubles, jfine = _lost_words(result["joints"], size)
    says = "no" if fells or jfells else "fine"  # where no one loss brings anything down, how much more the rest moves is a measure, not an open question
    sentences = []  # what fails first
    for piece, down in fells[:4]:
        sentences.append(f"Losing {piece} brings {_names(down)} down.")
    if len(fells) > 4:
        sentences.append(f"{len(fells) - 4} more lines bring some of it down when lost.")
    if doubles:
        sentences.append(f"Losing {'any one of ' if len(doubles) > 1 else ''}{_names([p for p, _ in doubles])} makes the rest move more than twice as far.")
    if result["joints"] or result["untried"]:
        if jfells:
            sentences.append("Losing " + "; or ".join(f"{p} brings {_names(d)} down" for p, d in jfells[:3]) + ".")
        if jdoubles:
            sentences.append(f"Losing {len(jdoubles)} joint{'s' if len(jdoubles) != 1 else ''} makes it move more than twice as far.")
        if not jfells and not jdoubles and result["joints"]:
            sentences.append(f"No single joint lost of the {len(result['joints'])} tried brings any of it down.")
        if result["untried"]:
            sentences.append(f"{len(result['untried'])} joint{'s were' if len(result['untried']) != 1 else ' was'} not tried: the model's size allows {result['allowed']}.")
    whole = [p for p in fine if p not in goes_with]  # what is lost alone, nothing going with it
    if whole:
        everyone = len(whole) == len(result["lines"])
        sentences.append("Losing any one line leaves the rest standing." if everyone else f"Losing {'any one of ' if len(whole) > 1 else ''}{_names(whole, 8)} leaves the rest standing.")
    sentences += _goes_with_words(s, frame, goes_with)
    sentences.append("Asked only with every joint stiff and every foot held" + (f" ({counted_words(frame)}: a stated pin is a pin here too)" if counted_words(frame) else "") + ". A sieve, not an engineer's check.")
    more = [f"Losing {p} brings down {', '.join(d)}." for p, d in fells] + [f"Losing {p} brings down {', '.join(d)}." for p, d in jfells]
    more += [f"Losing {p}: the rest moves {r['times']:.1f} times as far, {_mm(r['move_m'])} at {r['line']} {r['at_m']:.2f} m along." for p, r in doubles + jdoubles]
    figures = {"lines": {p: {k: (round(v, 6) if isinstance(v, float) else v) for k, v in r.items()} for p, r in result["lines"].items()},
               "joints": {p: {k: (round(v, 6) if isinstance(v, float) else v) for k, v in r.items()} for p, r in result["joints"].items()},
               "joints_untried": result["untried"], "goes_with": goes_with}
    for m in s.lines:
        tally["no" if any(p == m.id for p, _ in fells) else "fine"] += 1
    note = N.note(LOST, [p for p, _ in fells], says, " ".join(sentences), figures, rests_on,
                  [{"words": f"Give {p}'s load another way down: a second foot, or a joint to a line that stands without it."} for p, _ in fells[:3]])
    if says == "fine":
        note["measure"] = True
    if result["untried"]:
        more.append(f"Not tried: losing {', '.join(result['untried'])}.")
    note["more"] = more
    paint = {}
    for p, _ in fells:
        m = next(x for x in s.lines if x.id == p)
        count = max(1, math.ceil(m.path.length / PAINT_STEP_M * (1 - 1e-9)))
        paint[p] = {"step_m": round(m.path.length / count, 5), "says": "n" * (count + 1)}
    return [{"id": LOST, "asks": ASKS_LOST, "book": book.name, "lines": tally}], [note], paint


# --- what each foot holds and each join carries ---------------------------------------------

FEET = "standing.feet"
ASKS_FEET = "What does each foot have to hold?"
FORCES = "standing.forces"
ASKS_FORCES = "What does each stated join have to carry?"
FLOOR_WORDS = "Under its own weight and the sideways share alone: no wind, snow or people, so a floor under the real figure, never the figure."
COMPASS = ("east", "north-east", "north", "north-west", "west", "south-west", "south", "south-east")


def free_id(s, prefix: str, also=()) -> str:
    """The structure's own free id (structure.free_id), also clear of the ties a file keeps."""
    return structure.free_id(s, prefix, set(also) | {t_["id"] for t_ in block_ties(s)})


def _kn(newtons: float) -> str:
    v = abs(newtons) / 1000.0
    return _sig(v) if v >= 1e-6 else "0"


def _compass(x: float, y: float) -> str:
    return COMPASS[int(round(math.degrees(math.atan2(y, x)) / 45.0)) % 8]


def _residual(built: dict, answer: Solved, c: int) -> np.ndarray:
    """What holds each freedom where it is, beyond what the beams and the load do: at a held point, its support's push; at a joined point, the joint's (6n)."""
    return built["K"] @ answer.shifts.ravel() - built["loads"][c][0]


def _load_words(c: int) -> str:
    return "own weight" if c == 0 else f"pushed {PUSH_WORDS[c - 1]}"


def foot_holds(frame: Frame, built: dict, solved: Solved) -> dict:
    """For each foot (and root) point that carries its own support: under each load (its weight, then each way it is pushed), the push its support gives it (Fx, Fy, Fz, Mx, My, Mz about the point), N and Nm."""
    Kr, Tc, free = solved.reduced
    Tc = Tc.tocsr()
    out = {}
    for c, answer in enumerate(getattr(solved, "by_load", None) or [solved]):
        if not answer.stands:
            continue
        rr = Tc.T @ _residual(built, answer, c)
        for i in list(frame.feet) + list(frame.roots):
            row = [Tc.getrow(6 * i + d) for d in range(6)]
            if any(r.nnz != 1 or abs(r.data[0] - 1.0) > 1e-12 for r in row[:3]):
                continue  # held through another point of its joint, which carries its support
            out.setdefault(i, []).append([float(rr[r.indices[0]]) if r.nnz == 1 and abs(r.data[0] - 1.0) < 1e-12 else 0.0 for r in row])
    return out


def _points(frame: Frame) -> np.ndarray:
    X = getattr(frame, "_X", None)
    if X is None or len(X) != len(frame.points):
        X = frame._X = np.asarray(frame.points, dtype=float)
    return X


def _tangent(frame: Frame, i: int) -> np.ndarray:
    X = _points(frame)
    beams_at = getattr(frame, "_beams_at", None)
    if beams_at is None:
        beams_at = {}
        for b in frame.beams:
            beams_at.setdefault(b[0], []).append(b)
            beams_at.setdefault(b[1], []).append(b)
        frame._beams_at = beams_at
    for b in beams_at.get(i, ()):
        if i in (b[0], b[1]) and frame.node_line[b[0]] == frame.node_line[b[1]] == frame.node_line[i]:
            d = X[b[1]] - X[b[0]]
            return d / (np.linalg.norm(d) or 1.0)
    return np.array([0.0, 0.0, 1.0])


def _carry_cache(built: dict, solved: Solved) -> dict:
    """What every joint's figures are read from, once per solved case: whether each point leads its group, and each load's residuals."""
    cache = getattr(solved, "_carries", None)
    if cache is None:
        Kr, Tc, free = solved.reduced
        Tc = Tc.tocsr()
        ptr, idx, data = Tc.indptr, Tc.indices, Tc.data
        n = len(ptr) // 6
        lead = np.zeros(n, dtype=bool)
        for i in range(n):
            r = [(ptr[6 * i + d], ptr[6 * i + d + 1]) for d in range(3)]
            lead[i] = all(e - s0 == 1 and abs(data[s0] - 1.0) < 1e-12 for s0, e in r) and idx[r[1][0]] == idx[r[0][0]] + 1 and idx[r[2][0]] == idx[r[0][0]] + 2
        answers = getattr(solved, "by_load", None) or [solved]
        cache = {"lead": lead, "r": [_residual(built, ans, c).reshape(-1, 6) if ans.stands else None for c, ans in enumerate(answers)]}
        solved._carries = cache
    return cache


def _label_pairs(frame: Frame) -> dict:
    got = getattr(frame, "_label_pairs", None)
    if got is None:
        got = {}
        for pair, lab in zip(frame.joints, frame.joint_labels):
            got.setdefault(lab, []).append(pair)
        frame._label_pairs = got
    return got


def join_carries(frame: Frame, built: dict, solved: Solved, label: str) -> list | None:
    """Under each load, what a joint carries from its first timber to its second: (force along the first, force across, moment), N and Nm, summed over its pairs about their middle."""
    pairs = _label_pairs(frame).get(label)
    if not pairs:
        return None
    cache = _carry_cache(built, solved)
    lead = cache["lead"]
    X = _points(frame)
    centre = X[[i for pair in pairs for i in pair]].mean(axis=0)
    along = _tangent(frame, pairs[0][0])
    followers = {}
    for a, b in pairs:  # the push the joint gives the point that follows (on the second timber, or back from it)
        node, sign = (a, -1.0) if lead[b] and not lead[a] else (b, 1.0)
        followers.setdefault(node, sign)
    nodes = np.fromiter(followers, dtype=int)
    signs = np.fromiter(followers.values(), dtype=float)[:, None]
    arms = X[nodes] - centre
    out = []
    for r in cache["r"]:
        if r is None:
            out.append(None)
            continue
        rf, rm = r[nodes, :3], r[nodes, 3:]
        f = (signs * rf).sum(axis=0)
        m = (signs * (rm + np.cross(arms, rf))).sum(axis=0)
        ax = float(np.dot(f, along))
        out.append((ax, float(np.linalg.norm(f - ax * along)), float(np.linalg.norm(m))))
    return out


def _foot_name(s: Structure, frame: Frame, i: int) -> str:
    line = frame.node_line[i]
    f = next((f for f in s.feet if isinstance(f, dict) and f.get("line") == line), None)
    return (f["id"], f"{line}'s foot") if f else (line, f"the root of {line}")


FOOT_OWN, FOOT_WIND = "own weight", "wind"  # the two kinds of case a foot's figures are kept under: each case one dict of the same fields, read by every sentence that speaks of the foot
FOOT_SHORT = "foot"  # the figures' key for the foot's name as said ("T3's foot")
FOOT_FIELDS = ("kind", "case", "held_down_kn", "bears_kn", "side_kn", "side_way")  # what every case of a foot gives, whatever its kind: held_down_kn >= 0 is what holds it down


def _foot_cases(figures: dict, kind: str | None = None) -> dict:
    """A foot note's cases, each the one dict its figures are read from: {key: case}, of one kind where `kind` is given."""
    return {k: v for k, v in (figures or {}).items() if isinstance(v, dict) and v.get("kind") in ((kind,) if kind else (FOOT_OWN, FOOT_WIND))}


def _foot_text(figures: dict, no_wind: str | None = None) -> str:
    """The words of a foot's note, every figure read from its cases (figures), each named with its case."""
    short = figures.get(FOOT_SHORT) or "the foot"
    own, wind_ = _foot_cases(figures, FOOT_OWN), _foot_cases(figures, FOOT_WIND)

    def most(cases, key):
        return max(cases.values(), key=lambda v: v.get(key) or 0.0) if cases else None
    parts = []
    d = most(own, "held_down_kn")
    parts.append(f"must be held down by {_sig(d['held_down_kn'])} kN ({d['when']})" if d and d["held_down_kn"] > 0 else "is never pulled up")
    u = most(own, "bears_kn")
    if u:
        parts.append(f"bears at most {_sig(u['bears_kn'])} kN ({u['when']})")
    sd = most(own, "side_kn")
    if sd and sd["side_kn"] > 0:
        parts.append(f"is pushed {_sig(sd['side_kn'])} kN sideways, {sd['side_way']} ({sd['when']})")
    t = most(own, "turning_knm")
    parts.append(f"takes {_sig(t['turning_knm'])} kNm turning ({t['when']})" if t and (t.get("turning_knm") or 0.0) >= 1e-6 else "takes no turning (a pin)")
    text = f"Under its own weight, {short} " + ", ".join(parts) + "."
    if wind_:
        first = next(iter(wind_.values()))
        bits = [f"{WIND_BOUND_WORDS[v['bound']]}, " + (f"held down by {_sig(v['held_down_kn'])} kN (the wind from the {v['up_from']})" if v["held_down_kn"] > 0 else "never pulled up")
                + f" and pushed {_sig(v['side_kn'])} kN sideways (the wind from the {v['side_from']})" for v in sorted(wind_.values(), key=lambda v: WIND_BOUNDS.index(v["bound"]))]
        text += f" In a steady wind of {first['pressure']} (standing.wind), with its own weight ({first['when']}): " + "; ".join(bits) + "; in leaf it is somewhere between the two."
    m = most(own | wind_, "held_down_kn")
    if wind_:
        text += (f" The most it must be held down by is {_sig(m['held_down_kn'])} kN, {m['case']}" + (f", the wind from the {m['up_from']}" if m.get("kind") == FOOT_WIND else "") + "."
                 if m and m["held_down_kn"] > 0 else " It is never pulled up, under its own weight or in the wind.")
        return text + " No snow or people."
    return text + (f" {no_wind}" if no_wind else " A floor: no wind, snow or people.")


def _foot_words(rows: list) -> tuple[str, dict, bool]:
    up = max(range(len(rows)), key=lambda c: rows[c][2])
    down = min(range(len(rows)), key=lambda c: rows[c][2])
    side = max(range(len(rows)), key=lambda c: math.hypot(rows[c][0], rows[c][1]))
    turn = max(range(len(rows)), key=lambda c: float(np.linalg.norm(rows[c][3:])))
    lifts = rows[down][2] < 0
    sx, sy = -rows[side][0], -rows[side][1]  # the way the structure pushes the foot
    parts = []
    if lifts:
        parts.append(f"must hold it down by {_kn(rows[down][2])} kN ({_load_words(down)})")
    if rows[up][2] > 0:
        parts.append(f"push up {_kn(rows[up][2])} kN ({_load_words(up)})")
    if math.hypot(sx, sy) > 0:
        parts.append(f"hold {_kn(math.hypot(sx, sy))} kN sideways, the structure pushing it {_compass(sx, sy)} ({_load_words(side)})")
    if float(np.linalg.norm(rows[turn][3:])) >= 1e-3:
        parts.append(f"take {_kn(float(np.linalg.norm(rows[turn][3:])))} kNm turning ({_load_words(turn)})")
    else:
        parts.append("take no turning (it is a pin)")
    if float(np.linalg.norm(rows[turn][3:])) < 1e-3:
        rows = [list(r[:3]) + [0.0, 0.0, 0.0] for r in rows]
    figures = {"up_kn": round(rows[up][2] / 1000, 4), "down_kn": round(min(rows[down][2], 0.0) / 1000, 4), "side_kn": round(math.hypot(sx, sy) / 1000, 4), "side_way": _compass(sx, sy),
               "turning_knm": round(float(np.linalg.norm(rows[turn][3:])) / 1000, 4), "by_load": [[round(v / 1000, 5) for v in r] for r in rows]}
    return ", ".join(parts), figures, lifts


def timber_bounds(s: Structure, found, book: Book) -> dict:
    """Timber alone in the first and the last year (or as drawn), solved as the living bounds are, for what the feet hold and the joins carry."""
    mat, push = material(book), (book.value(PUSH_FIGURE) if PUSH_FIGURE in book else None)
    phases = sorted((p for p in s.phases if isinstance(p, dict) and isinstance(p.get("year"), int)), key=lambda p: p["year"])
    spans = stretches(s)
    out = {}
    for p in ([phases[0], phases[-1]] if phases else [{"id": None, "year": 0}]):
        here, met = s, found
        if spans is not None and p["id"] is not None:
            ids = next(i for pids, i in spans if p["id"] in pids)
            here, met = in_phase(s, ids), meetings_in(found, ids)
        out[p["id"]] = {"lower": bound_of(here, met, mat, {}, p["id"], p["year"], False, shear_ratio_figure(book).value, s, push=push)}
    return out


def feet_and_forces(s: Structure, keep: dict, book: Book) -> tuple[list, list]:
    """standing.feet and standing.forces, from bounds already solved (`keep`, by phase: lower and upper, as living keeps them)."""
    if not s.lines or not keep:
        return [], []
    phases = sorted((p for p in s.phases if isinstance(p, dict) and isinstance(p.get("year"), int)), key=lambda p: p["year"])
    ids = [p["id"] for p in phases if p["id"] in keep] or [next(iter(keep))]
    first, last = ids[0], ids[-1]
    name = {p["id"]: p.get("name") or p["id"] for p in phases}
    rests = [book.get(f) for f in FIGURES] + ([book.get(PUSH_FIGURE)] if PUSH_FIGURE in book else [])
    hung = containers_of(s, book)
    def carried(pid):
        return tuple(c["id"] for c in hung if c["years"] is None or pid in c["years"])
    readings = [(first, "lower", "timber alone")]
    for before, pid in zip(ids, ids[1:]):  # a year a container is hung or taken off is read too: what the feet carry changes with it
        if carried(pid) != carried(before) and keep.get(pid, {}).get("lower"):
            readings.append((pid, "lower", "timber alone"))
    if keep.get(last, {}).get("upper"):
        readings += [r for r in [(last, "lower", "timber alone")] if r not in readings] + [(last, "upper", "the trees at their most")]
    def with_words(pid, words):
        cs = carried(pid)
        return words + (f", with {_and(list(cs))} hung on it" if cs else ", no container hung" if hung else "")
    readings = [(pid, bound, with_words(pid, words)) for pid, bound, words in readings]
    case = ("stiff", "fixed")
    held, tied = {}, {}
    for pid, bound, words in readings:
        cases, built, solved_by, _, _, frame = keep[pid][bound]
        sv = solved_by.get(case)
        if sv is None or not sv.stands:
            continue
        if frame.held_to:  # what each tie carries under its own weight, in the same readings as the feet
            holds = _holds_by_load(frame, built, sv)
            for i, tie in frame.held_to.items():
                if 0 in holds.get(i, {}):
                    tied.setdefault(tie["id"], (tie, []))[1].append((pid, words, _tie_force(tie, frame.points[i], holds[i][0])))
        for i, rows in foot_holds(frame, built, sv).items():
            held.setdefault(_foot_name(s, frame, i), []).append((pid, words, rows, [round(float(c), 4) for c in frame.points[i]]))
    feet_notes = []
    for foot, said in held.items():
        ident, short = foot
        texts, figures = [], {}
        for pid, words, rows, at in said:
            when = f"{name.get(pid, pid) if pid else 'as drawn'}, {words}"
            w, fig, lf = _foot_words(rows)
            texts.append(f"{when}: {w}.")
            figures[f"{pid or 'as drawn'}.{words}"] = fig | {"kind": FOOT_OWN, "case": f"under its own weight ({when})", "when": when, "held_down_kn": round(max(-fig["down_kn"], 0.0), 4), "bears_kn": round(max(fig["up_kn"], 0.0), 4)}
        figures[FOOT_SHORT] = short
        text = _foot_text(figures)
        lifts = any(v["held_down_kn"] > 0 for v in _foot_cases(figures, FOOT_OWN).values())
        note = N.note(FEET, [ident], "fine", text, figures, rests) | {"at": said[0][3], "measure": True, "lifts": lifts, "more": texts + [FLOOR_WORDS]}
        feet_notes.append(note)
    feet_notes.sort(key=lambda n: not n["lifts"])
    for n in feet_notes:
        n.pop("lifts")
    for tid, (tie, said) in tied.items():
        bits, figures = [], {}
        for pid, words, f_ in said:
            when = f"{name.get(pid, pid) if pid else 'as drawn'}, {words}"
            bits.append(f"{when}: pulled {_sig(f_['pulled_kn'])} kN, pushed {_sig(f_['pushed_kn'])} kN, sheared {_sig(f_['sheared_kn'])} kN")
            figures[f"{pid or 'as drawn'}.{words}"] = {k: round(v, 4) for k, v in f_.items()}
        text = (f"{tid} ({tie['line']} at {tie['at_m']:.2f} m to the {tie['to']}, {'stiff' if tie.get('holds') == 'stiff' else 'a pin'}) under its own weight: "
                + "; ".join(bits) + ". A floor: no wind, snow or people.")
        feet_notes.append(N.note(FEET, [tid], "fine", text, figures, rests) | {"measure": True, "more": [FLOOR_WORDS]})

    force_notes, unstated = [], 0
    for pid, bound in ((first, "lower"), (last, "upper")):
        if bound not in keep.get(pid, {}):
            continue
        cases, built, solved_by, _, _, frame = keep[pid][bound]
        labels = list(dict.fromkeys(frame.joint_labels))
        for label in labels:
            stated = any(label.startswith(f"the {w} joint ") for w in STATED)
            bond = label.startswith("the bond ")
            if bound == "lower" and pid == first and not stated and not bond and not label.startswith("the stem "):
                unstated += 1
            if not (stated and bound == "lower") and not (bond and bound == "upper"):
                continue
            per_case = {}
            for (joints, feet), sv in solved_by.items():
                if not sv.stands:
                    continue
                got = join_carries(frame, built, sv, label)
                if got:
                    worst = max((c for c in range(len(got)) if got[c]), key=lambda c: max(abs(got[c][0]), got[c][1], got[c][2] * 4))
                    per_case[joints, feet] = (worst, got[worst])
            if not per_case:
                continue
            X = np.asarray(frame.points)
            pairs = [pair for pair, lab in zip(frame.joints, frame.joint_labels) if lab == label]
            at = [round(float(c), 4) for c in X[[i for pr in pairs for i in pr]].mean(axis=0)]
            kindest = per_case.get(("stiff", "fixed")) and ("stiff", "fixed")
            worst_case = max(per_case, key=lambda k: max(abs(per_case[k][1][0]), per_case[k][1][1], per_case[k][1][2] * 4))
            pin = next((k for k in (("pinned", "fixed"), ("pinned", "pinned")) if k in per_case), None)
            first_line = frame.node_line[pairs[0][0]]

            def said(k):
                c, (ax, sh, mo) = per_case[k]
                return f"{CASE_WORDS[k]}, {_kn(ax)} kN along {first_line}, {_kn(sh)} kN across and {_kn(mo)} kNm ({_load_words(c)})"

            parts = [f"at best ({said(kindest)})" if kindest else None, f"at worst ({said(worst_case)})" if worst_case != kindest else None, f"as a pin ({said(pin)})" if pin and pin not in (kindest, worst_case) else None]
            ident = label.split(" ")[3] if stated else label.split(" ")[2]
            text = f"{label[4].upper() + label[5:] if stated else 'The bond ' + ident}{'' if bound == 'lower' else ' (' + name.get(pid, '') + ', the trees at their most)'} carries: " + "; ".join(x for x in parts if x) + ("; in the other cases it falls, so there is nothing to read" if len(per_case) == 1 else "") + ". " + FLOOR_WORDS
            figures = {f"{j}.{f}": {"load": _load_words(c), "along_kn": round(ax / 1000, 4), "across_kn": round(sh / 1000, 4), "moment_knm": round(mo / 1000, 4)} for (j, f), (c, (ax, sh, mo)) in per_case.items()}
            figures["size"] = max(max(abs(v[1][0]), v[1][1], v[1][2] * 4) for v in per_case.values())
            force_notes.append(N.note(FORCES, [ident], "fine", text, figures, rests) | {"at": at, "measure": True})
    force_notes.sort(key=lambda n: -n["figures"]["size"])
    checks = []
    if feet_notes:
        checks.append({"id": FEET, "asks": ASKS_FEET, "book": book.name, "more": ["Each foot's push is the reaction in the case where every joint is stiff and every foot held (with feet as pins there is no turning, and the rest shares out differently); a foot that states how it holds is held so, and gives that one answer.", FLOOR_WORDS]})
    if force_notes or unstated:
        more = [FLOOR_WORDS]
        if unstated:
            more.append(f"{unstated} place{'s' if unstated != 1 else ''} where the sieve joins timbers itself (nothing states a joint there) {'are' if unstated != 1 else 'is'} left out.")
        checks.append({"id": FORCES, "asks": ASKS_FORCES, "book": book.name, "more": more})
    return checks, feet_notes + force_notes



# --- which timbers the trees could take over from -------------------------------------------

SPARE = "standing.spare"
ASKS_SPARE = "Which timbers could come out, and when?"
SPARE_BEAMS = 6000  # how many timbers are tried is worked out from the model's size: this many beams' worth of solving, shared out (every timber with --spare=all)
SPARE_LEAST = 2
SPARE_GUARD_S = 30.0  # a guard only: past this it stops, and says so
SPARE_WORDS = "Nothing says the trees will carry that; an engineer and a test decide."
SPARE_ALL_WORDS = ("Every timber here can go with the timber alone still standing, so there is nothing for the trees to take over: they could only take over a timber the rest needs. "
                   "A frame with less timber in it, or one where a timber is made temporary and its job is given to a bonded stem, is where that would show.")
SPARE_NONE = "No timber here is one the trees could take over: each is either spare without them or needed with them."
OFFERED = 3
KINDEST = (("stiff", "fixed"),)


def _copies_of(s: Structure, line: str) -> list:
    pairs = s.made.get("table", {}).get("copies") if isinstance(s.made, dict) else None
    pairs = pairs if pairs is not None else structure.copies(s)
    names = {m.id for m in s.lines}
    return [other for other, _ in pairs.get(line, ()) if other in names]


def _kindest_move(bound) -> float | None:
    case = next((c for c in bound[0] if (c["joints"], c["feet"]) == KINDEST[0]), None)
    return case["move_m"] if case and case["stands"] else None


def spare_order(s: Structure, ids) -> list:
    """The fixed order timbers are tried in, from the structure alone: the first copy of each module's lines (by id), then the rest by id; a copy goes with its first."""
    ids = sorted(ids)
    firsts, rest, covered = [], [], set()
    for line in ids:
        if line in covered:
            continue
        copies = [c for c in _copies_of(s, line) if c in ids]
        covered |= {line, *copies}
        (firsts if copies else rest).append(line)
    return firsts + rest


def spare(s: Structure, meetings, plants, book: Book, keep: dict | None = None, folder: str | None = None, of: str | None = None, every: bool = False, cache: dict | None = None) -> tuple[list, list]:
    """standing.spare: each timber taken away in turn (with its copies and joints, as `stays` would), timber alone and with the trees at their most, in the kindest case.

    Split three ways: timbers the rest stands without even with timber alone (spare under its own weight: said, never offered); timbers whose loss the
    timber alone feels (falls, or moves more than twice as far) and the trees at their most make good, bringing it back within twice what the rest moves with it
    (ranked and offered as `stays --until`); and the rest (needed).
    """
    import time

    began = time.perf_counter()
    phases = sorted((p for p in s.phases if isinstance(p, dict) and isinstance(p.get("year"), int)), key=lambda p: p["year"])
    if not s.lines or not phases or not isinstance(plants, dict):
        return [], []
    where = folder or "<working folder>"
    head = {"id": SPARE, "asks": ASKS_SPARE, "book": book.name,
            "more": ["Each timber is taken away with its copies and the joints it states, as stays would, with every joint stiff and every foot held; a stem trained along it then stands alone on its root, a pin.",
                     "How many are tried is fixed by the model's size, in a fixed order: the same folder always gives the same answer.",
                     f"Every timber tried, however long it takes: python bower/standing.py {where} --spare=all"]}
    rests = [book.get(f) for f in FIGURES]
    planned = counts.planned(s)
    counting = [p for p in phases[1:] if planned.get(p["id"])]
    if not counting:
        text = ("No stem counts as structure in any year, so no timber can be handed over to the trees yet. A stem counts once it has a thickness to reach by a year (its counts) "
                f"and a bond to it is stated and planned tested: python -m bower.table bond {where} <bond id> <member>@<at_m> <member or line:<line>>@<at_m> --how= --held= --bark= --plan=held@<phase>,tested@<phase> --test=<what>.")
        return [head], [N.note(SPARE, [], "fine", text, {}, rests) | {"measure": True, "kind": "nothing_to_try"}]
    mat, ratio = material(book), shear_ratio_figure(book).value
    name = {p["id"]: p.get("name") or p["id"] for p in phases}
    years = {p["id"]: p["year"] for p in phases}
    spans = stretches(s)

    def ids_at(pid):
        return set(next(i for pids, i in spans if pid in pids)) if spans is not None else {m.id for m in s.lines}

    def frame_at(pid, ids):
        return (in_phase(s, ids) if spans is not None or ids != {m.id for m in s.lines} else s), meetings_in(meetings, ids)

    solved, full = {}, {}
    lower_cache = cache.setdefault("spare.lower", {}) if cache is not None else {}  # timber alone does not change with a bond: shared between asks

    def bound(pid, gone, upper, diameters=None):
        key = (pid, frozenset(gone), upper, None if diameters is None else tuple(sorted(diameters.items())))
        if not upper and key in lower_cache:
            return lower_cache[key]
        if key not in solved:
            ids = ids_at(pid) - set(gone)
            here, met = frame_at(pid, ids)
            got = bound_of(here, met, mat, plants, pid, years[pid], upper, ratio, s if upper else None, cases=KINDEST, diameters=diameters)
            solved[key] = _kindest_move(got)
            if upper:
                full[key] = got  # kept, for the first frequency of what is offered
            if not upper:
                lower_cache[key] = solved[key]
        return solved[key]

    def kept_move(pid, which):
        b = (keep or {}).get(pid, {}).get(which)
        return _kindest_move(b) if b is not None else bound(pid, (), which == "upper")

    def rest_moves(pid, which, gone):
        """With every timber in, the most the rest moves (the timber that stays, and the stems trained along what goes): what a trial measures."""
        b = (keep or {}).get(pid, {}).get(which)
        sv = b[2].get(KINDEST[0]) if b else None
        if sv is None or not sv.stands:
            return kept_move(pid, which)
        stems = {m.get("id") for m in s.living_members if isinstance(m, dict) and m.get("along") in gone} if which == "upper" else set()
        idx = [i for i, l in enumerate(b[5].node_line) if l in (ids_at(pid) - gone) | stems]
        return float(np.linalg.norm(sv.shifts[idx, :3], axis=1).max()) if idx else None

    last = counting[-1]["id"]
    already = {l: v.get("until") for l, v in s.line_phases.items() if isinstance(v, dict) and v.get("until") in name}
    order = spare_order(s, [l for l in ids_at(last) if l not in already])
    upper_last = (keep or {}).get(last, {}).get("upper")
    size = len(upper_last[5].beams) if upper_last else sum(max(1, int(m.path.length / STEP_M)) for m in s.lines)
    allowed = len(order) if every else min(len(order), max(SPARE_LEAST, SPARE_BEAMS // max(size, 1)))
    spare_alone, handed, needed, stopped = [], [], [], None
    for k, line in enumerate(order[:allowed]):
        if time.perf_counter() - began > SPARE_GUARD_S and not every:
            stopped = k
            break
        gone = {line, *_copies_of(s, line)}
        low, low0 = bound(last, gone, False), rest_moves(last, "lower", gone)
        if low is not None and low0 and low <= DOUBLES * low0:
            spare_alone.append(line)  # the rest stands without it on timber alone: nothing for the trees to take over
            continue
        earliest = None
        for p in reversed(counting):  # it must stay out from that year on
            if bound(p["id"], gone, True) is None:
                break
            earliest = p["id"]
        if earliest is None:
            needed.append(line)
            continue
        up, up0 = bound(earliest, gone, True), rest_moves(earliest, "upper", gone)
        if up0 and up > DOUBLES * up0:  # it stands, but the trees do not bring it back: they would not be taking its part
            needed.append(line)
            continue
        handed.append((up / (up0 or up), line, earliest, up, bound(earliest, gone, False), bound(earliest, (), False)))
    tried = order[:allowed if stopped is None else stopped]
    handed.sort()
    notes = []
    for times, line, pid, up, low, low_all in handed[:OFFERED]:
        copies = _copies_of(s, line)
        gone = {line, *copies}
        command = f"python -m bower.table stays {where} {line} --until={pid}"
        lone = "falls as a mechanism" if low is None else f"moves {_mm(low)}, against {_mm(low_all)} with it"
        text = (f"{line}{' (and its copies ' + _and(copies) + ')' if copies else ''} could come out at {name[pid]}, if the trees take over its part. With every joint stiff and every foot held, "
                f"timber alone without it {lone}: that is what the trees would have to make good. With the trees at their most it would move {_mm(up)}, {times:.2f} times what the rest moves with it.")
        figures = {"until": pid, "upper_move_m": round(up, 9), "times": round(times, 4), "timber_alone_move_m": None if low is None else round(low, 9)}
        g = (keep or {}).get(pid, {}).get("grown")
        if g is not None:
            here = in_phase(s, ids_at(pid) - gone)
            grown = grown_diameters(s, plants, pid, [m for m in planned.get(pid, []) if any(x.get("id") == m for x in here.living_members if isinstance(x, dict))], of)
            if not grown["stale"]:
                gm = bound(pid, gone, True, grown["low"])
                text += f" With the trees as the simulator grew them ({GROWN_WORDS}), it " + ("falls as a mechanism." if gm is None else f"would move {_mm(gm)}.")
                figures["grown_move_m"] = None if gm is None else round(gm, 9)
        move = {"do": "stays", "line": line, "until": pid, "command": command, "words": f"Take {line} away at {name[pid]}: {command}"}
        before_move = kept_move(pid, "upper")
        with_all = (keep or {}).get(pid, {}).get("upper") or full.get((pid, frozenset(), True, None))
        sv0 = with_all[2].get(KINDEST[0]) if with_all else None
        got = full.get((pid, frozenset(gone), True, None))
        sv1 = got[2].get(KINDEST[0]) if got else None
        move["would"] = _would(before_move, up, first_frequency(sv0, with_all[1]) if sv0 is not None and sv0.stands else None,
                               first_frequency(sv1, got[1]) if sv1 is not None and sv1.stands else None)
        notes.append(N.note(SPARE, [line], "unknown", f"{text} {SPARE_WORDS}", figures, rests, [move], phase=pid) | {"kind": "could_take_over"})
    parts = []
    if not handed:
        parts.append(SPARE_NONE)
    elif len(handed) > OFFERED:
        parts.append(f"{len(handed) - OFFERED} more could come out if the trees take over their part: {_names([h[1] for h in handed[OFFERED:]])}.")
    if needed:
        parts.append(f"Needed even with the trees at their most: {_names(needed)}.")
    parts.append(f"Tried {len(tried)} of {len(order)}, in this order: {', '.join(tried)}" + ("; the rest not tried." if len(tried) < len(order) else "."))
    if stopped is not None:
        parts.append(f"It stopped early, after {SPARE_GUARD_S:g} s.")
    spare_tries = (len(already) if every else max(SPARE_LEAST, SPARE_BEAMS // max(size, 1)) - len(tried)) if stopped is None else 0
    for line, pid in already.items():
        if line not in {m.id for m in s.lines}:
            continue
        upper = pid in [p["id"] for p in counting]
        without = kept_move(pid, "upper" if upper else "lower")
        with_it = None
        if spare_tries > 0:  # what its going does, while the model's size allows: the same year with it put back
            spare_tries -= 1
            ids = ids_at(pid) | {line}
            here, met = frame_at(pid, ids)
            with_it = _kindest_move(bound_of(here, met, mat, plants, pid, years[pid], upper, ratio, s if upper else None, cases=KINDEST))
        said = "falls as a mechanism" if without is None else f"moves {_mm(without)}"
        said += "" if with_it is None else f", against {_mm(with_it)} with it"
        parts.append(f"{line} is already taken away at {name[pid]}: then, {'with the trees at their most' if upper else 'with timber alone'}, it {said}" + ("" if with_it is not None else " (with it, not tried)") + ".")
    notes.append(N.note(SPARE, [], "fine", " ".join(parts) + (" " + SPARE_WORDS if handed else ""), {"handed_over": [h[1] for h in handed], "needed": needed, "tried": tried, "of": len(order)}, rests) | {"measure": True, "kind": "tried"})  # what was tried: each offer is its own note
    if spare_alone:
        notes.append(N.note(SPARE, [], "fine", f"Under its own weight alone the rest stands without any one of {_and(spare_alone)} (with timber alone, every joint stiff and every foot held, moving no more than twice as far): "
                            "no wind, snow or people are in that, so it is no reason to leave one out.", {"spare_alone": spare_alone}, rests) | {"measure": True, "kind": "spare_alone"})
    if every:
        head["more"].append(f"Every timber tried: it took {time.perf_counter() - began:.1f} s.")
    return [head], notes


# --- where a bond would let the trees take part --------------------------------------------

BONDS = "standing.bonds"
ASKS_BONDS = "Where would a bond let the trees take part?"
BONDS_BEAMS = 1000  # how many bonds are tried is worked out from the model's size: this many beams' worth of solving, shared out (every one with --spare=all)
BONDS_LEAST = 0
REACH_M = 0.05  # two stems, or a stem and a timber, whose surfaces come within this of each other at the thickness asked could be tied together: a choice of this tool, geometry, not a plant figure
SAMPLE_M = 0.05

def room_bonds(s: Structure, folder: str) -> list:
    """The bonds the room check offers (two stems that run into each other), its moves as given."""
    from . import room

    _, notes, _ = room.check(s, folder)
    return [m for n in notes for m in n.get("moves") or [] if m.get("do") == "bond"]


def _stem_samples(s: Structure, member: dict) -> list:
    d = (member.get("counts") or {}).get("diameter_mm") if isinstance(member.get("counts"), dict) else None
    try:
        return [(a, np.asarray(p, dtype=float)) for a, p, _ in structure.stem_points(s, member, d, SAMPLE_M)]
    except Exception:  # noqa: BLE001  a run that does not hold together is the room check's to tell
        return []


def _closest(one: list, other: list) -> tuple[float, float, float]:
    """The closest two samples: (distance, where along the first, where along the second)."""
    A = np.array([p for _, p in one])
    B = np.array([p for _, p in other])
    d = np.linalg.norm(A[:, None, :] - B[None, :, :], axis=2)
    i, j = np.unravel_index(int(np.argmin(d)), d.shape)
    return float(d[i, j]), one[i][0], other[j][0]


def _bond_move(s: Structure, folder: str, bond_id: str, mid: str, at_a: float, end: dict, how: str, words: str) -> dict:
    """A move stating a bond from a stem to a stem or a line, in the table's own command."""
    from . import room

    members = {m["id"]: m for m in s.living_members if isinstance(m, dict)}
    first, tested = room._plan(s, members[mid], members.get(end.get("living"), members[mid]))
    first, tested = (first, tested) if first else ("y0", "y0")
    other = end["living"] if "living" in end else f"line:{end['line']}"
    command = (f"python -m bower.table bond {folder} {bond_id} {mid}@{at_a:.4f} {other}@{end['at_m']:.4f} --how={how} --held=tied --bark=left "
               f"--plan=held@{first},tested@{tested} --test=\"{room.TEST_WHAT}\"")
    return {"do": "bond", "bond": bond_id, "joins": [{"living": mid, "at_m": round(at_a, 4)}, {k: (round(v, 4) if k == "at_m" else v) for k, v in end.items()}], "how": how, "held_by": "tied", "bark": "left",
            "plan": [{"state": "held", "by": first}, {"state": "tested", "by": tested, "test": {"what": room.TEST_WHAT}}], "command": command, "words": f"{words} {command}"}


def _with_copies(s: Structure, bond: dict) -> list:
    """A bond and its copies between the copies of what it joins in the other modules of its type, as the table makes them (a line drawn the other way is measured from its other end)."""
    out = [bond]
    if not s.modules:
        return out
    likes, homes = structure.copies(s), structure.home(s)
    lengths = {m.id: m.path.length for m in s.lines}
    ends = bond["joins"]
    names = [e.get("living", e.get("line")) for e in ends]
    by_module = {}
    for k, name in enumerate(names):
        for other, sense in likes.get(name, ()):
            module = homes.get(other if other in homes else next((m.get("along") for m in s.living_members if isinstance(m, dict) and m.get("id") == other), None))
            if isinstance(module, dict):
                by_module.setdefault(module.get("id"), {})[k] = (other, sense)
    for module_id, got in by_module.items():
        if len(got) != len(ends):
            continue
        joins = []
        for k, e in enumerate(ends):
            other, sense = got[k]
            at = e["at_m"] if "living" in e or sense == 1 else lengths.get(other, e["at_m"]) - e["at_m"]
            joins.append({("living" if "living" in e else "line"): other, "at_m": at})
        out.append({**bond, "id": f"{bond['id']}.{module_id}", "joins": joins})
    return out


def _bond_of(move: dict) -> dict:
    return {"id": move["bond"], "joins": [dict(j) for j in move["joins"]], "how": move["how"], "held_by": move["held_by"], "bark": move["bark"], "plan": [dict(x) for x in move["plan"]]}


def _trees_share(bound) -> float | None:
    """The trees' share of the work the structure stores bending and stretching under its own weight, in the kindest case."""
    cases, built, solved_by, _, _, frame = bound
    sv = solved_by.get(KINDEST[0])
    if sv is None or not sv.stands or not frame.round_beams:
        return None if sv is None or not sv.stands else 0.0
    u = sv.shifts.ravel()[built["dofs"]]
    work = 0.5 * np.einsum("bi,bij,bj->b", u, built["kg"], u)
    total = float(work.sum())
    return float(work[list(frame.round_beams)].sum() / total) if total > 0 else None


def _blank_stems(s: Structure, members: dict, claims: set, has_target, candidates: list, order: list, samples: dict, gaps: dict, lines: dict, where: str, rests) -> list:
    """For each stem joined to nothing: the place a bond was tried that does most for it, or the first place within reach not tried, or how far the nearest thing is."""
    out = []
    for mid in sorted(members):
        if mid in claims or not has_target(mid):
            continue
        mine = [r for r in order if mid in {j.get("living") for j in r["move"]["joins"]}]
        if mine:
            r = mine[0]
            text = (f"{mid} is joined to nothing, so it cannot count. Of the places tried, {r['move']['bond']} does most for it: {r['move']['words'].split(' python -m')[0]}"
                    + (f" The structure would then move {_mm(r['move_m'])}." if r["move_m"] is not None else ""))
            out.append(N.note(BONDS, [mid], "unknown", text, {"bond": r["move"]["bond"], "tried": True}, rests, [r["move"]]))
            continue
        near = [mv for _, mv in candidates if mid in {j.get("living") for j in mv["joins"]}]
        if near:
            mv = near[0]
            out.append(N.note(BONDS, [mid], "unknown", f"{mid} is joined to nothing, so it cannot count. A place within reach, not tried here: {mv['words'].split(' python -m')[0]}", {"tried": False}, rests, [mv] if mv.get("bond") else []))
            continue
        far = [(g, b if a == mid else a) for (a, b), (g, _, _) in gaps.items() if mid in (a, b)]
        for line in lines.values():
            if line.id != members[mid].get("along") and samples.get(mid):
                pts = [(u, np.asarray(line.path.station_at(u).point, dtype=float)) for u in np.arange(0.0, line.path.length + 1e-9, 4 * SAMPLE_M)]
                d, _, _ = _closest(samples[mid], pts)
                far.append((d - members[mid]["counts"]["diameter_mm"] / 2000.0 - max(line.width, line.depth) / 2.0, line.id))
        if far:
            g, what = min(far)
            text = f"{mid} is joined to nothing, and no stem or timber is within reach of it ({REACH_M * 1000:g} mm): the nearest, {what}, is {max(g, 0.0):.2f} m off. A stem trained to cross another, or along a timber, is what a bond needs."
        else:
            text = f"{mid} is joined to nothing, and there is nothing else to bond it to."
        out.append(N.note(BONDS, [mid], "unknown", text, {"tried": False}, rests))
    return out


def bonds(s: Structure, meetings, plants, book: Book, keep: dict | None = None, folder: str | None = None, of: str | None = None, every: bool = False,
          cache: dict | None = None, offered_by_room: list | None = None, spare_notes: list | None = None) -> tuple[list, list]:
    """standing.bonds: each place a bond could go, stated as planned tested (its stems counting at their thickness), solved in the last year with the trees at their most, against what is there now."""
    phases = sorted((p for p in s.phases if isinstance(p, dict) and isinstance(p.get("year"), int)), key=lambda p: p["year"])
    if not s.lines or not phases or not isinstance(plants, dict):
        return [], []
    where = folder or "<working folder>"
    head = {"id": BONDS, "asks": ASKS_BONDS, "book": book.name,
            "more": ["Each bond is put in as planned tested by the last year, with every stem it joins counting at the thickness asked of it, and solved with the trees at their most, every joint stiff and every foot held.",
                     f"The places come from the room check (two stems that run into each other: its very command), then each stem's own timber where it claims no bond, then stems and timbers whose surfaces come within {REACH_M * 1000:g} mm of each other (a choice of this tool).",
                     "How many are tried is fixed by the model's size, in a fixed order.", f"Every one tried: python bower/standing.py {where} --spare=all"]}
    rests = [book.get(f) for f in FIGURES]
    members = {m["id"]: m for m in s.living_members if isinstance(m, dict) and isinstance(m.get("id"), str)}
    if not members:
        return [head], [N.note(BONDS, [], "fine", f"There are no stems, so there is nowhere for a bond: train a stem along a timber first (python -m bower.table train {where} ...).", {}, rests)]
    last = phases[-1]
    pid, year = last["id"], last["year"]
    spans = stretches(s)
    ids = set(next(i for pids, i in spans if pid in pids)) if spans is not None else {m.id for m in s.lines}
    lines = {m.id: m for m in s.lines if m.id in ids}
    mat, ratio = material(book), shear_ratio_figure(book).value
    bonded_pairs = {frozenset(e.get("living", "line:" + str(e.get("line"))) for e in b.get("joins") or []) for b in s.bonds if isinstance(b, dict)}
    claims = {e.get("living") for b in s.bonds if isinstance(b, dict) for e in b.get("joins") or [] if "living" in e}
    taken = set(structure.things(s))
    fresh = (f"BD.{n}" for n in range(1, 100_000) if f"BD.{n}" not in taken)

    from dataclasses import replace

    def solve_with(extra: list):
        here_s = replace(s, bonds=list(s.bonds) + extra)
        here = in_phase(here_s, ids) if spans is not None else here_s
        return bound_of(here, meetings_in(meetings, ids), mat, plants, pid, year, True, ratio, here_s, cases=KINDEST), here_s

    base = (keep or {}).get(pid, {}).get("upper") or solve_with([])[0]
    size = len(base[5].beams)
    too_big = not every and BONDS_BEAMS // max(size, 1) < max(BONDS_LEAST, 1)
    candidates = []  # moves, in a fixed order

    def has_target(mid):
        c = members[mid].get("counts")
        return isinstance(c, dict) and isinstance(c.get("diameter_mm"), (int, float)) and c.get("by") in {p["id"] for p in phases}
    for mid in sorted(members):  # a stem trained along a timber that claims no bond: bonded to that timber near its far end
        m = members[mid]
        line = lines.get(m.get("along"))
        if mid in claims or line is None or not has_target(mid) or m.get("after"):
            continue
        start, end = structure.run_ends(m, line.path.length)
        run = abs(end - start)
        a = max(0.0, run - 0.1 * run)
        grows = 1.0 if end >= start else -1.0
        candidates.append(("its own timber", _bond_move(s, where, "", mid, a, {"line": line.id, "at_m": start + grows * a}, "side_by_side",
                                                         f"Bond {mid} to {line.id}, the timber it is trained along, near its far end, so that it counts.")))
    samples = {mid: [(a, x) for a, x in _stem_samples(s, m) if not m.get("after") or a > 0.2] for mid, m in sorted(members.items()) if has_target(mid)}  # a stem grown on from another starts at it: not near it there
    gaps = {}
    stems = sorted(samples)
    for k, a in enumerate(stems):
        for b in stems[k + 1:]:
            if samples[a] and samples[b] and frozenset((a, b)) not in bonded_pairs:
                d, at_a, at_b = _closest(samples[a], samples[b])
                gaps[a, b] = (d - (members[a]["counts"]["diameter_mm"] + members[b]["counts"]["diameter_mm"]) / 2000.0, at_a, at_b)
    if offered_by_room is None:  # the room check offers a bond only where two stems run into each other: asked only where some do
        offered_by_room = room_bonds(s, where) if any(g[0] < 0 for g in gaps.values()) else []
    candidates[:0] = [("the room check", move) for move in offered_by_room]
    near, nearest = [], None
    for (a, b), (gap, at_a, at_b) in gaps.items():
            if nearest is None or gap < nearest[0]:
                nearest = (gap, a, b)
            if gap <= REACH_M and not any({j.get("living") for j in x[1]["joins"]} == {a, b} for x in candidates):
                from . import room
                move = room.offered_bond(s, where, members[a], at_a, members[b], at_b, "")
                near.append(("two stems near", move))
    line_pts = {}
    boxes = {}
    for mid in stems:
        if samples[mid]:
            P = np.array([x for _, x in samples[mid]])
            boxes[mid] = (P.min(axis=0), P.max(axis=0))
    for mid in stems:
        m = members[mid]
        for line in sorted(lines.values(), key=lambda x: x.id):
            if line.id == m.get("along") or not samples[mid] or frozenset((mid, "line:" + line.id)) in bonded_pairs:
                continue
            if line.id not in line_pts:  # each timber sampled once
                line_pts[line.id] = [(u, np.asarray(line.path.station_at(u).point, dtype=float)) for u in np.arange(0.0, line.path.length + 1e-9, 2 * SAMPLE_M)]
            pts = line_pts[line.id]
            L = np.array([x for _, x in pts])
            lo, hi = boxes[mid]
            reach = REACH_M + max(line.width, line.depth) + m["counts"]["diameter_mm"] / 1000.0
            if np.any(L.min(axis=0) > hi + reach) or np.any(L.max(axis=0) < lo - reach):
                continue
            d, at_a, at_b = _closest(samples[mid], pts)
            gap = d - m["counts"]["diameter_mm"] / 2000.0 - max(line.width, line.depth) / 2.0
            if gap <= REACH_M:
                near.append(("a stem near a timber", _bond_move(s, where, "", mid, at_a, {"line": line.id, "at_m": at_b}, "crossed",
                                                                f"Bond {mid} to {line.id}, which it passes {max(gap, 0.0) * 1000:.0f} mm from, {at_a:.2f} m along it and {at_b:.2f} m along {line.id}.")))
    candidates += near

    b_move, b_sv = _kindest_move(base), base[2].get(KINDEST[0])
    b_share = _trees_share(base)
    allowed = len(candidates) if every else 0 if too_big else min(len(candidates), max(BONDS_LEAST, BONDS_BEAMS // max(size, 1)))
    results = []
    for k, (source, move) in enumerate(candidates[:allowed]):
        if not move["bond"]:
            move = {**move, "bond": next(fresh)}
            move["command"] = move["command"].replace(" bond " + where + "  ", f" bond {where} {move['bond']} ", 1)
            move["words"] = move["words"].replace(" bond " + where + "  ", f" bond {where} {move['bond']} ", 1)
        got, here_s = solve_with(_with_copies(s, _bond_of(move)))
        mv = _kindest_move(got)
        sv = got[2].get(KINDEST[0])
        share = _trees_share(got)
        fall = (1.0 - mv / b_move) if mv is not None and b_move else (1.0 if mv is not None and b_move is None else -1.0)
        results.append({"source": source, "move": move, "move_m": mv, "frequency_hz": None, "share": share, "fall": fall, "with": here_s, "bound": got})
    if spare_notes is None:
        spare_notes = spare(s, meetings, plants, book, keep, folder, of, cache=cache)[1]
    now_said = next((x["figures"] for x in spare_notes if x["figures"].get("tried") is not None), {})
    before = set(now_said.get("handed_over", []))
    alone = set(next((x["figures"]["spare_alone"] for x in spare_notes if x["figures"].get("spare_alone")), []))
    all_spare = bool(now_said.get("tried")) and len(now_said["tried"]) == now_said.get("of") and set(now_said["tried"]) <= alone
    for r in results:  # the point of it: with each, does some timber become one the trees could take over? (timber alone is shared between the asks)
        after_keep = {pid: {"upper": r["bound"], **({"lower": keep[pid]["lower"]} if keep and keep.get(pid, {}).get("lower") else {})}}
        after = spare(r["with"], meetings, plants, book, after_keep, folder, of, every, cache)[1]
        r["summary"] = next((x for x in after if x["figures"].get("tried") is not None), {"figures": {}})
        r["takes_over"] = [l for l in r["summary"]["figures"].get("handed_over", []) if l not in before]
    order = sorted(results, key=lambda r: (-len(r["takes_over"]), -r["fall"]))
    doing = [r for r in order if r["takes_over"] or r["fall"] > MEASURABLE]  # ranked by the timbers it would let the trees take over, then by what the movement falls by
    b_freq = first_frequency(b_sv, base[1]) if b_move is not None and doing else None
    for r in doing[:OFFERED]:  # the first frequency, for those named
        sv = r["bound"][2].get(KINDEST[0])
        r["frequency_hz"] = first_frequency(sv, r["bound"][1]) if r["move_m"] is not None else None
    notes = []
    now = (f"now it moves {_mm(b_move)}" if b_move is not None else "now it falls as a mechanism") + (f", first frequency {b_freq:.1f} Hz" if b_freq else "") + (f", the trees taking {_pct(b_share)} of the work" if b_share else "")
    for r in doing[:OFFERED]:
        bond_id = r["move"]["bond"]
        text = (f"{bond_id}: {r['move']['words'].split(' python -m')[0].split(': they meet')[0].rstrip('.')}. By {last.get('name') or pid}, with it tested and its stems counting, it would move "
                + (f"{_mm(r['move_m'])}" if r["move_m"] is not None else "nothing: it falls") + (f", first frequency {r['frequency_hz']:.1f} Hz" if r["frequency_hz"] else "")
                + (f", the trees taking {_pct(r['share'])} of the work" if r["share"] is not None else "") + f"; {now}.")
        figures = {"bond": bond_id, "source": r["source"], "move_m": r["move_m"], "frequency_hz": r["frequency_hz"], "trees_share": r["share"], "fall": round(r["fall"], 4)}
        if r["takes_over"]:
            text += f" With {bond_id} tested by {last.get('name') or pid}, {_and(r['takes_over'])} {'becomes a timber' if len(r['takes_over']) == 1 else 'become timbers'} the trees could take over."
        else:
            text += f" Even with {bond_id}, no timber becomes one the trees could take over (of the {len(r['summary']['figures'].get('tried', []))} tried)."
        figures["takes_over"] = r["takes_over"]
        r["move"]["would"] = _would(b_move, r["move_m"], b_freq, r["frequency_hz"])
        notes.append(N.note(BONDS, [bond_id], "unknown", f"{text} {SPARE_WORDS}", figures, rests, [r["move"]], phase=pid) | {"at": structure_point(s, r["move"])})
    if order and not any(r["takes_over"] for r in order):
        parts_none = "No bond tried makes any timber one the trees could take over."
    else:
        parts_none = ""
    notes += _blank_stems(s, members, claims, has_target, candidates, order, samples, gaps, lines, where, rests)
    parts = []
    if too_big:
        parts.append(f"At {size} beams the model is too big to try a bond within the voice's time, so none is tried here: python bower/standing.py {where} --spare=all tries every place a bond could go.")
    if not candidates:
        parts.append(f"No stem passes within reach of another stem or a timber, and every stem claims a bond already." + (f" The nearest two stems, {nearest[1]} and {nearest[2]}, come within {max(nearest[0], 0.0):.2f} m of each other at the thickness asked." if nearest else "")
                     + " A stem trained to cross another is what a bond needs.")
    elif not near and not any(src == "the room check" for src, _ in candidates) and nearest is not None:
        parts.append(f"No two stems come within reach: the nearest, {nearest[1]} and {nearest[2]}, come within {max(nearest[0], 0.0):.2f} m of each other at the thickness asked. A stem trained to cross another is what a bond needs.")
    rest_doing = len(doing) - min(len(doing), OFFERED)
    parts.append(f"Tried {len(results)} of {len(candidates)}" + (f", in this order: {', '.join(r['move']['bond'] + ' (' + r['source'] + ')' for r in results)}" if results else "") + ("; the rest not tried." if len(results) < len(candidates) else "."))
    if results:
        parts.append(f"Of those tried, {rest_doing} more do something and {len(results) - len(doing)} nothing" + ("." if doing else ": no bond tried here lets the trees take part."))
    if parts_none:
        parts.append(parts_none)
        if all_spare:
            parts.append(SPARE_ALL_WORDS)
    notes.append(N.note(BONDS, [], "fine", " ".join(parts), {"tried": [r["move"]["bond"] for r in results], "of": len(candidates), "doing": [r["move"]["bond"] for r in doing]}, rests) | {"measure": True})  # what was tried: each offer is its own note
    return [head], notes


def structure_point(s: Structure, move: dict) -> list | None:
    end = move["joins"][0]
    member = next((m for m in s.living_members if isinstance(m, dict) and m.get("id") == end.get("living")), None)
    if member is None:
        return None
    try:
        from . import room
        return room.stem_point(s, member, float(end["at_m"]), (member.get("counts") or {}).get("diameter_mm") or 0.0)
    except Exception:  # noqa: BLE001
        return None



# --- which joins would do most ---------------------------------------------------------------

JOINS = "standing.joins"
ASKS_JOINS = "Which joins would do most for it?"
JOINS_BUDGET_S = 1.0  # kept for callers that name it; how many are tried is fixed by size (JOINS_BEAMS), None tries every one
JOINS_BEAMS = 40000  # beams' worth of joining tried, shared out over the candidates
JOINS_LEAST = 3
JOINS_GUARD_S = 30.0
JOIN_SPRING = 1e4  # a join is a spring across it this many times the stiffest freedom's own stiffness: stiff enough to be a joint, soft enough to solve
MEASURABLE = 0.01  # a join that cuts neither the greatest movement nor the lean by this share, and stops no case falling, does nothing measurable


def _met_words(m: dict) -> str:
    (a, b), gap = m["between"], m.get("gap_m")
    apart = f"{_mm(abs(gap))} apart" if isinstance(gap, (int, float)) and gap > 0 else "touching"
    verb = {"near": f"pass {apart}", "touching": "touch", "crossing": "cross", "running_together": f"run together, {apart}"}.get(m["word"], m["word"])
    return f"joining {a['line']} to {b['line']} where they {verb}, {a['at_m']:.2f} m along {a['line']}"


def _measures(frame: Frame, q: dict, lines=()) -> tuple[float, float, float]:
    """The greatest movement under its own weight, the greatest lean (sideways, what the push adds) any way it is pushed, and the most these lines move."""
    moves = np.linalg.norm(q["shifts"][:, :3], axis=1)
    lean = max((float(np.linalg.norm((p - q["shifts"])[:, :2], axis=1).max()) for p in q.get("more", [])), default=0.0)
    own = [i for i, line in enumerate(frame.node_line) if line in lines]
    return float(moves.max()), lean, float(moves[own].max()) if own else 0.0


def _rayleigh_hz(built: dict, shifts) -> float | None:
    """The first frequency by Rayleigh's method, from the shape a structure takes under its own weight: sqrt(sum m g u_z / sum m |u|^2) / 2 pi. Close to the lowest mode where that sways like the sag."""
    m = np.asarray(built["mass"]).reshape(-1, 6)[:, :3]
    u = np.asarray(shifts)[:, :3]
    work = -float(np.sum(m[:, 2] * u[:, 2])) * 9.81
    stored = float(np.sum(m * u * u))
    return math.sqrt(work / stored) / (2 * math.pi) if work > 0 and stored > 0 else None


def _would(move_before, move_after, hz_before, hz_after) -> dict:
    """What an offer would do, as figures: the change in the structure's most movement (mm, less is negative) and in its first frequency (Hz); None where one side falls or has none."""
    return {"moves": None if move_before is None or move_after is None else round((move_after - move_before) * 1000.0, 3),
            "hums": None if hz_before is None or hz_after is None else round(hz_after - hz_before, 3)}


def _join_candidates(s: Structure, found, folder=None, quick_offers: bool = False) -> tuple[dict, list, list]:
    """The meetings nothing states that the room offers to join: (offer by meeting id, those meetings, [(meeting, the pairs of points it would join)]).

    `quick_offers` takes only the meetings a kind of join fits as found, each with the room's own join move, without the room's whole look (its nudges, cuts and cures, which take seconds on a large structure)."""
    from . import meetings as M

    found = list(found or ())
    offers = {}
    if quick_offers:
        ends = [e for e in (M._ends_of(st) for st in M._stated(s)) if e is not None]
        taken = set(structure.things(s)) | {st.get("id") for st in M._stated(s)}
        for m in found:
            if any(M._at_place(e, m) for e in ends) or (m["word"] == "near" and m["gap_m"] > M.NEAR_M) or not M._kinds(m):
                continue
            for move in M._offer(s, folder or s.name, m, taken, nudges=False):
                if move.get("do") == "join":
                    offers[m["id"]] = move
    else:
        for n in M.check(s, found, folder)[1]:
            for move in n.get("moves") or []:
                if move.get("do") == "join" and isinstance(n.get("figures"), dict) and n["figures"].get("id"):
                    offers[n["figures"]["id"]] = move
    open_ = [m for m in found if m["id"] in offers]
    candidates = []
    for m in open_:
        tally = {}
        word = "running_together" if offers[m["id"]].get("what") == "bound" else "touching" if m["word"] == "near" else m["word"]
        as_met = dict(m, word=word)  # joined as the offered join would join it: bound along the stretch found, else at the one place
        pairs = _joined_pairs(s, [as_met], stated=[], tally=tally)[tally["drawn"]:]
        if pairs:
            candidates.append((m, pairs))
    return offers, open_, candidates


def joins(s: Structure, found, book: Book, folder=None, budget_s: float = JOINS_BUDGET_S) -> tuple[list, list]:
    """standing.joins: each found meeting that nothing states, joined (stiff) one at a time in the kindest case and in each case that falls, ranked by what it does."""
    import time

    from . import meetings as M

    began = time.perf_counter()
    found = list(found or ())
    offers, open_, candidates = _join_candidates(s, found, folder, quick_offers=True)  # the room's own join offer for each open meeting, without its whole look: the same offers
    # (asked side by side on every working folder at hand), without the maker's check of every stated meeting, which took all of the 128 s this check took on a screen
    rests = [book.get(f) for f in FIGURES] + ([book.get(PUSH_FIGURE)] if PUSH_FIGURE in book else [])
    more = ["A sieve's ranking under the timber's own weight and the sideways push, each join taken as stiff: what holds two timbers, and whether they are held at all, is the designer's to state."]
    head = {"id": JOINS, "asks": ASKS_JOINS, "book": book.name, "more": more}
    if not open_:
        text = "Every place where two timbers come within reach of each other is already stated as a meeting." if found else "No two timbers come within reach of each other, so there is no join to rank."
        return [head], [N.note(JOINS, [], "fine", text, {}, rests) | {"measure": True}]  # nothing is open: there is no join to offer
    places = {}
    for _, pairs in candidates:
        for (la, a), (lb, b) in pairs:
            places.setdefault(la, []).append(a), places.setdefault(lb, []).append(b)
    frame, along = frame_of(s, (), (), places)  # joined only where drawn or stated: every found meeting open
    frame.push_share = book.value(PUSH_FIGURE) if PUSH_FIGURE in book else None
    mat = material(book)
    built = assemble(frame, mat)
    loads = np.column_stack([F for F, _ in built["loads"]])

    def nearest(line, at):
        return min(along[line], key=lambda pi: abs(pi[0] - at))[1]

    X, n = built["X"], built["n"]
    factored = {}

    def factor(stiff, feet, all_loads):
        """One case, factorised once with its whisker of stiffness: each join is then a low-rank change to it (a stiff spring across the joint, by Woodbury's identity)."""
        red = reduce(frame, built, stiff, held_feet(frame, feet), frame.joints)
        Kr, Tf = red["Kr"], red["Tf"]
        D = Kr.diagonal().copy()
        D[D <= 0] = max(float(D.max(initial=1.0)), 1.0)
        probe = np.sqrt(D) * np.random.default_rng(0).standard_normal(len(D))
        rhs = np.column_stack([Tf.T @ (loads if all_loads else loads[:, :1]), probe])
        lu = _lu((Kr + sp.diags(WHISKERS[0] * D)).tocsc())
        return {"lu": lu, "Tf": Tf, "D": D, "rhs": rhs, "y0": lu.solve(rhs), "spring": JOIN_SPRING * float(D.max()), "stiff": stiff}

    def across(pairs, stiff) -> sp.csr_matrix:
        """How far each joined pair of points moves apart (and turns apart, where the joint is stiff), from every point's shifts and turns."""
        rows, cols, vals, r_ = [], [], [], 0
        for i, j in pairs:
            r = X[j] - X[i]
            for d, terms in enumerate((((4, -r[2]), (5, r[1])), ((5, -r[0]), (3, r[2])), ((3, -r[1]), (4, r[0])))):
                rows += [r_, r_]
                cols += [6 * j + d, 6 * i + d]
                vals += [1.0, -1.0]
                for td, v in terms:
                    rows.append(r_), cols.append(6 * i + td), vals.append(-v)
                r_ += 1
            if stiff:
                for d in range(3):
                    rows += [r_, r_]
                    cols += [6 * j + 3 + d, 6 * i + 3 + d]
                    vals += [1.0, -1.0]
                    r_ += 1
        return sp.csr_matrix((vals, (rows, cols)), shape=(r_, 6 * n))

    def ask(stiff, feet, extra, all_loads):
        key = (stiff, feet, all_loads)
        if key not in factored:
            factored[key] = factor(stiff, feet, all_loads)
        c = factored[key]
        y = c["y0"]
        if extra:
            U = (across(extra, stiff) @ c["Tf"]).T.toarray()
            Z = c["lu"].solve(U)
            S = np.eye(U.shape[1]) / c["spring"] + U.T @ Z
            y = y - Z @ np.linalg.solve(S, U.T @ y)
        rhs, D = c["rhs"], c["D"]

        def free(col):
            put_in = abs(float(np.dot(rhs[:, col], y[:, col])))
            return put_in > 0 and WHISKERS[0] * float(np.dot(D * y[:, col], y[:, col])) > FREE_SHARE * put_in

        Tf = c["Tf"]
        if free(0):
            return {"stands": False}
        if free(-1) and _tipping(frame, X, (Tf @ y[:, -1]).reshape(n, 6), []) is not None:
            return {"stands": False}
        out = {"stands": True, "shifts": (Tf @ y[:, 0]).reshape(n, 6)}
        if all_loads:
            out["more"] = [(Tf @ y[:, k]).reshape(n, 6) for k in range(1, rhs.shape[1] - 1)]
        if not_held(frame, out["shifts"]):
            return {"stands": False, "how": "not held"}
        return out

    base = ask(True, "fixed", [], True)
    falling, falls_lines = [], {}
    for j, f in CASES:
        if (j, f) == ("stiff", "fixed"):
            continue
        whole = solve(frame, mat, j == "stiff", held_feet(frame, f), built)
        if not whole.stands:
            falling.append((j, f))
            falls_lines[j, f] = set(whole.free_lines)
    # lines held together already (drawn or stated): a join can stop a fall only where every falling line is held to the two it joins
    parent = {line: line for line in frame.node_line}

    def root(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for a, b in frame.joints:
        parent[root(frame.node_line[a])] = root(frame.node_line[b])
    base_move, base_lean, _ = _measures(frame, base) if base["stands"] else (None, None, None)
    results, untried, stopped_early = [], [], False
    allowed = len(candidates) if budget_s is None else max(JOINS_LEAST, JOINS_BEAMS // max(len(frame.beams), 1))  # fixed by the model's size, so the same folder gives the same answer
    untried = [c[0] for c in candidates[allowed:]]
    for k, (m, pairs) in enumerate(candidates[:allowed]):
        if budget_s is not None and time.perf_counter() - began > JOINS_GUARD_S:  # a guard only, said in words
            untried = [c[0] for c in candidates[k:]]
            stopped_early = True
            break
        extra = [(nearest(la, a), nearest(lb, b)) for (la, a), (lb, b) in pairs]
        q = ask(True, "fixed", extra, True)
        r = {"m": m, "stops": [], "move": None, "lean": None, "own": None, "extra": extra}
        if not base["stands"] and q["stands"]:
            r["stops"].append(("stiff", "fixed"))
        ids = {e["line"] for e in m["between"]}
        if q["stands"]:
            r["shifts"] = q["shifts"]
            r["move"], r["lean"], r["own"] = _measures(frame, q, ids)
            r["own_before"] = _measures(frame, base, ids)[2] if base["stands"] else None
        held_with = {root(line) for line in ids}
        for j, f in falling:
            if any(root(line) not in held_with for line in falls_lines[j, f]):
                continue  # something else falls too, joined to neither: this join cannot stop it
            if ask(j == "stiff", f, extra, False)["stands"]:
                r["stops"].append((j, f))
        cut_move = (1 - r["move"] / base_move) if base_move and r["move"] is not None else 0.0
        cut_lean = (1 - r["lean"] / base_lean) if base_lean and r["lean"] is not None else 0.0
        cut_own = (1 - r["own"] / r["own_before"]) if r.get("own_before") and r["own"] is not None else 0.0
        r["cut"] = (cut_move, cut_lean, cut_own)
        results.append(r)
    results.sort(key=lambda r: (-len(r["stops"]), -round(r["cut"][0], 4), -round(r["cut"][1], 4), -round((r.get("own_before") or 0) - (r["own"] or 0), 5)))  # then the cut in what the two joined move, where no single join changes the greatest
    doing = [r for r in results if r["stops"] or max(r["cut"]) >= MEASURABLE]
    nothing = len(results) - len(doing)

    copies = structure.copies(s) if s.modules else {}
    home = structure.home(s) if s.modules else {}
    groups = []
    for r in doing:
        sign = (tuple(r["stops"]), round((r["move"] or 0) * 1e4), round((r["lean"] or 0) * 1e5), round((r["own"] or 0) * 1e4))
        (a, b) = r["m"]["between"]
        for g in groups:
            if g["sign"] == sign:
                fa, fb = (e["line"] for e in g["first"]["m"]["between"])
                like = {o for o, _ in copies.get(fa, [])}, {o for o, _ in copies.get(fb, [])}
                if (a["line"] in like[0] and b["line"] in like[1]) or (a["line"] in like[1] and b["line"] in like[0]):
                    g["copies"].append((home.get(a["line"]) or {}).get("id", "another module"))
                else:
                    g["same"].append(r)
                break
        else:
            groups.append({"sign": sign, "first": r, "copies": [], "same": []})

    def said(g) -> str:
        r = g["first"]
        what = []
        if r["stops"]:
            what.append("it stops falling " + " and ".join(CASE_WORDS[c] for c in r["stops"]))
        if r["move"] is not None and base_move and r["cut"][0] >= MEASURABLE:
            what.append(f"the greatest movement falls from {_mm(base_move)} to {_mm(r['move'])}")
        if r["lean"] is not None and base_lean and r["cut"][1] >= MEASURABLE:
            what.append(f"the lean when pushed from {_mm(base_lean)} to {_mm(r['lean'])}")
        if not what and r["cut"][2] >= MEASURABLE:
            a, b = (e["line"] for e in r["m"]["between"])
            what.append(f"the most {a} and {b} move falls from {_mm(r['own_before'])} to {_mm(r['own'])}")
        tail = (f" (and its cop{'y' if len(g['copies']) == 1 else 'ies'} in {_and(sorted(set(g['copies'])))})" if g["copies"] else "") + (f" (and {len(g['same'])} more that do the same)" if g["same"] else "")
        return f"{_met_words(r['m'])}{tail}: " + ", ".join(what)

    top = groups[:3]
    sentences = [said(g)[0].upper() + said(g)[1:] + "." for g in top] or ["No single join of the open meetings does anything measurable."]
    if nothing:
        sentences.append(f"{nothing} of the {len(results)} open meeting{'s' if len(results) != 1 else ''} tried {'does' if nothing == 1 else 'do'} nothing measurable joined.")
    if untried:
        sentences.append(f"{len(untried)} not tried: the model's size allows {allowed} here" + (", and it stopped early, after " + f"{JOINS_GUARD_S:g} s" if stopped_early else "") + f" (every one: python bower/standing.py {folder or '<working folder>'} --spare=all).")
        more.append(f"Not tried: {', '.join(m['id'] for m in untried)}.")
    if base["stands"]:
        more.append(f"Joined only where drawn or stated, with every joint stiff and every foot held, it moves at most {_mm(base_move)} and leans {_mm(base_lean)} at most when pushed.")
        if doing and not any(r["stops"] or r["cut"][0] >= MEASURABLE for r in doing):
            sentences.insert(len(top), f"No single join changes its greatest movement ({_mm(base_move)}): other timbers move as far.")
    more += [said(g)[0].upper() + said(g)[1:] + "." for g in groups[3:]]
    moves = []
    base_hz = _rayleigh_hz(built, base["shifts"]) if base["stands"] else None
    for g in top:
        r = g["first"]
        mv = dict(offers[r["m"]["id"]])
        mv["at"] = r["m"]["at"]
        # what it would do, as figures; the first frequency by Rayleigh's method from the shape it takes under its own weight, both ways alike (no new factorisation)
        mv["would"] = _would(base_move, r["move"], base_hz, _rayleigh_hz(built, r["shifts"]) if r.get("shifts") is not None else None)
        moves.append(mv)
    figures = {"open": len(open_), "tried": len(results), "untried": [m["id"] for m in untried], "nothing_measurable": nothing,
               "base": {"move_m": base_move, "lean_m": base_lean, "falls": [list(c) for c in falling]},
               "ranked": [{"meeting": r["m"]["id"], "stops_falling": [list(c) for c in r["stops"]], "move_m": r["move"], "lean_m": r["lean"]} for r in results]}
    note = N.note(JOINS, [], "unknown", " ".join(sentences), figures, rests, moves)
    if top:
        note["at"] = top[0]["first"]["m"]["at"]
    return [head], [note]



# --- what a wind does ----------------------------------------------------------------------

WIND = "standing.wind"
ASKS_WIND = "What does a wind do to it, bare and in full leaf?"
WIND_FIGURE = "wind.pressure_pa"  # the book's steady wind pressure, in pascals; where the book has none, the wind is not asked
WIND_BEAMS = 3000  # beams' worth of trying joins and feet against the wind, shared out by the model's size: fixed, so the same folder gives the same answer
WIND_LEAST = 2
WIND_OFFERED = 3
WIND_BOUNDS = ("bare", "sheet")
WIND_BOUND_WORDS = {"bare": "bare", "sheet": "as a sheet"}
WIND_WORDS = "A steady push: no gusts, no dynamics, no snow, no people; an engineer sets the wind for the site and decides whether it stands."
WIND_MORE = ("The wind is one steady pressure, the same everywhere on it, from each of eight directions in turn: no gusts, no dynamics (nothing of how it sways or shakes in a wind, "
             "nor how a flexible thing catches more as it moves), no snow, no people, and no shelter from anything near it.")
WIND_HOW = {
    "bare": "Bare: the pressure on each timber's own area as the wind sees it (the width of its section across the wind, times the length of it that faces the wind), pushing the way the wind blows. "
            "A floor: leaves, stems and anything hung on it only add to it.",
    "sheet": "As a sheet: the pressure on the whole outline of the structure as the wind sees it (the outline drawn round its centrelines, as if a cover were solid across all of it, holes and hollows too), "
             "shared out along the timbers by their length. A ceiling: the most a full cover could catch.",
}


def wind_loads(frame: Frame, pressure: float) -> list:
    """For each of eight directions (east first, then round by north, as COMPASS): the wind's push along every beam, bare and as a sheet, N per m of its arc, and the areas they come from."""
    X = np.asarray(frame.points, dtype=float)
    bi = np.array([b[0] for b in frame.beams])
    bj = np.array([b[1] for b in frame.beams])
    hint = np.array([b[2] for b in frame.beams], dtype=float)
    width = np.array([b[3] for b in frame.beams], dtype=float)
    depth = np.array([b[4] for b in frame.beams], dtype=float)
    chord = X[bj] - X[bi]
    L = np.linalg.norm(chord, axis=1)
    ex = chord / L[:, None]
    ey = hint - np.sum(hint * ex, axis=1)[:, None] * ex
    ey /= np.linalg.norm(ey, axis=1)[:, None]
    ez = np.cross(ex, ey)
    arc = np.array([b[6] if b[6] is not None else l for b, l in zip(frame.beams, L)])
    round_d = {b: d for b, (d, *_rest) in frame.round_beams.items()}
    total = float(arc.sum()) or 1.0
    out = []
    for k, name in enumerate(COMPASS):
        a = math.radians(45.0 * k)
        w = -np.array([math.cos(a), math.sin(a), 0.0])  # a wind from the east blows west
        across = w[None, :] - (ex @ w)[:, None] * ex
        facing = np.linalg.norm(across, axis=1)
        v = across / np.maximum(facing, 1e-12)[:, None]
        seen = width * np.abs(np.sum(ez * v, axis=1)) + depth * np.abs(np.sum(ey * v, axis=1))
        for b, d in round_d.items():
            seen[b] = d
        bare_per_m = pressure * seen * facing
        bare_m2 = float(np.sum(seen * facing * arc))
        h = np.array([-w[1], w[0], 0.0])
        outline = 0.0
        try:
            from scipy.spatial import ConvexHull

            outline = float(ConvexHull(np.column_stack([X @ h, X[:, 2]])).volume)  # in two dimensions, its area
        except Exception:  # noqa: BLE001  all in one line as the wind sees it: no outline but the timbers' own
            outline = 0.0
        sheet_m2 = max(outline, bare_m2)
        sheet = np.tile(pressure * sheet_m2 / total * w, (len(L), 1))
        for c in (getattr(frame, "containers", None) or {}).values():  # a container's face catches the wind as a sheet too, on the timber it hangs from
            if c["beam"] is not None:
                sheet[c["beam"]] += pressure * c["face_m2"] * w / arc[c["beam"]]
                sheet_m2 += c["face_m2"]
        out.append({"from": name, "toward": w, "bare": bare_per_m[:, None] * w[None, :], "sheet": sheet, "bare_m2": bare_m2, "sheet_m2": sheet_m2})
    return out


def _holds_by_load(frame: Frame, built: dict, solved: Solved) -> dict:
    """As foot_holds, kept by load, and for every foot: foot point -> {load index: (Fx, Fy, Fz, Mx, My, Mz)}, for the loads under which it stands.

    A foot whose point moves with another point of its joint (held through it) is given the push its joint's support gives, about that point; where two feet share one
    support so, each is given it, and `frame._shared_feet` names them."""
    Kr, Tc, free = solved.reduced
    Tc = Tc.tocsr()
    ptr, idx, data = Tc.indptr, Tc.indices, Tc.data
    n = len(ptr) // 6

    def single(r):
        return idx[ptr[r]] if ptr[r + 1] - ptr[r] == 1 and abs(data[ptr[r]] - 1.0) < 1e-12 else None

    leader = {}  # the first own freedom of each point that leads its joint -> the point
    for j in range(n):
        c0 = single(6 * j)
        if c0 is not None and single(6 * j + 1) == c0 + 1 and single(6 * j + 2) == c0 + 2:
            leader[c0] = j
    where = {}
    for i in list(frame.feet) + list(frame.roots) + list(getattr(frame, "held_to", None) or {}):
        ones = [idx[k] for k in range(ptr[6 * i], ptr[6 * i + 1]) if abs(data[k] - 1.0) < 1e-12 and idx[k] in leader]
        if ones:
            where[i] = ones[0]
    shared = {}
    for i, c0 in where.items():
        shared.setdefault(c0, []).append(i)
    frame._shared_feet = {i: [j for j in shared[c0] if j != i] for i, c0 in where.items() if len(shared[c0]) > 1 and i not in frame.held_to}
    out = {}
    for c, answer in enumerate(solved.by_load):
        if not answer.stands:
            continue
        rr = Tc.T @ _residual(built, answer, c)
        for i, c0 in where.items():
            turns = [float(rr[c0 + 3 + d]) if c0 + 3 + d < len(rr) and leader.get(c0) is not None and single(6 * leader[c0] + 3 + d) == c0 + 3 + d else 0.0 for d in range(3)]
            out.setdefault(i, {})[c] = [float(rr[c0 + d]) for d in range(3)] + turns
    return out


def _wind_at(c: int) -> tuple[int, str]:
    """Load c of a wind frame (its own weight first) as (direction, bound)."""
    return (c - 1) // 2, WIND_BOUNDS[(c - 1) % 2]


def _wind_frame(s: Structure, meetings, pressure: float, places: dict | None = None, ways=None):
    """The frame with the wind's loads on it after its own weight (each direction bare, then as a sheet, or only `ways`, a list of (direction, bound)), assembled."""
    frame, along = frame_of(s, meetings, (), places)
    frame.push_share = None
    winds = wind_loads(frame, pressure)
    frame.wind = [winds[k][b] for k in range(len(COMPASS)) for b in WIND_BOUNDS] if ways is None else [winds[k][b] for k, b in ways]
    return frame, along, winds


def _foot_wind(rows: dict, bound: str) -> dict:
    """Of one foot's pushes by load: the hardest pull up (the hold-down), the hardest push down and the hardest push sideways, each with the direction its wind comes from, kN."""
    mine = {c: r for c, r in rows.items() if c > 0 and _wind_at(c)[1] == bound}
    if not mine:
        return {}
    up = max(mine, key=lambda c: -mine[c][2])
    down = max(mine, key=lambda c: mine[c][2])
    side = max(mine, key=lambda c: math.hypot(mine[c][0], mine[c][1]))
    sx, sy = -mine[side][0], -mine[side][1]
    return {"down_kn": round(min(mine[up][2], 0.0) / 1000, 4), "pulled_up_kn": round(max(-mine[up][2], 0.0) / 1000, 4), "up_from": COMPASS[_wind_at(up)[0]],
            "pushed_down_kn": round(max(mine[down][2], 0.0) / 1000, 4), "down_from": COMPASS[_wind_at(down)[0]],
            "side_kn": round(math.hypot(sx, sy) / 1000, 4), "side_way": _compass(sx, sy), "side_from": COMPASS[_wind_at(side)[0]],
            "weight_kn": round(rows[0][2] / 1000, 4) if 0 in rows else None,
            "turning_knm": round(max(math.hypot(r[3], r[4]) for r in mine.values()) / 1000, 4) if all(len(r) >= 5 for r in mine.values()) else None}  # the most it is turned, about a level axis: nothing on a pin


def _feet_in_wind(feet_notes: list, wind_feet: dict) -> None:
    """Put the wind's pushes on each foot into its standing.feet note, so that a want reads the worst of its own weight and the wind, and says which (in place)."""
    pressure = wind_feet.get("_pressure")
    for n in feet_notes:
        if n.get("check") != FEET or not n.get("about"):
            continue
        if n["about"][0] not in wind_feet:
            if pressure and n["figures"].get(FOOT_SHORT):
                n["text"] = _foot_text(n["figures"], "A floor: no snow or people, and no wind, which standing.wind gives for the feet of the last year's timber only.")
            continue
        w = wind_feet[n["about"][0]]
        when = f"{w.get('phase_name') or w['phase'] or 'as drawn'}, timber alone"
        for b in WIND_BOUNDS:
            fw = w.get(b)
            if not fw:
                continue
            key = f"{w['phase'] or 'as drawn'}.wind {WIND_BOUND_WORDS[b]}"
            n["figures"][key] = {"down_kn": fw["down_kn"], "side_kn": fw["side_kn"], "side_way": fw["side_way"], "up_from": fw["up_from"], "side_from": fw["side_from"], "load": f"own weight and wind {WIND_BOUND_WORDS[b]}",
                                 "kind": FOOT_WIND, "bound": b, "pressure": pressure, "when": when, "case": f"in a steady wind {WIND_BOUND_WORDS[b]}, with its own weight ({when})",
                                 "held_down_kn": round(max(fw["pulled_up_kn"], 0.0), 4), "bears_kn": round(max(fw.get("pushed_down_kn") or 0.0, 0.0), 4)}
        cases = _foot_cases(n["figures"])
        if cases:  # which case holds it down hardest: a key into its cases, never a second copy of the figure
            k = max(cases, key=lambda k: cases[k]["held_down_kn"])
            n["figures"]["held_down_most"] = k if cases[k]["held_down_kn"] > 0 else None
        if n["figures"].get(FOOT_SHORT):
            n["text"] = _foot_text(n["figures"])


HOLD_TIE_ALONG_M = (0.5, 1.0, 2.0)  # how far along a timber from its foot a tie is tried, to hold the foot down: a choice of this tool's own
HOLD_TRIALS = 9  # the most ties tried in one answer to hold feet down: a cap of this tool's own
HOLD_SHOE_WORDS = "No foot detail is offered: this check reads no figure for how hard a shoe in the book of details holds a foot down."


def _hold_wants(s: Structure) -> list:
    """The structure's hold-down wants that set a most: [(want, foot id, most kN)]."""
    return [(w, w["of"], float(w["most"])) for w in (getattr(s, "wants", None) or []) if isinstance(w, dict) and w.get("what") == "hold-down"
            and isinstance(w.get("of"), str) and isinstance(w.get("most"), (int, float)) and not isinstance(w.get("most"), bool)]


def hold_offers(s: Structure, meetings, book: Book, wind_feet: dict, folder: str | None = None) -> dict:
    """Where a foot must be held down by more than a want of it allows, in the wind as a sheet: a tie from its timber to a block beside it, tried on a copy at
    HOLD_TIE_ALONG_M from the foot, every trial the wind check's own solve; offered only where it brings that foot within the want.
    Gives {foot id: {"moves", "words", "tried"}}, and "_tried": the count of trials."""
    out, tried = {}, 0
    wanted = [(w, f, most) for w, f, most in _hold_wants(s) if f in wind_feet and (wind_feet[f].get("sheet") or {}).get("pulled_up_kn", 0.0) > most]
    if not wanted or WIND_FIGURE not in book:
        return {"_tried": 0}
    pressure = float(book.get(WIND_FIGURE).value)
    mat = material(book)
    spans = stretches(s)
    here, met = (s, meetings) if spans is None else (in_phase(s, spans[-1][1]), meetings_in(meetings, spans[-1][1]))
    where = folder or "<working folder>"
    blocks = tie_blocks(s)
    for want, f, most in wanted:
        foot_ = next((x for x in s.feet if isinstance(x, dict) and x.get("id") == f), None)
        line = next((m for m in here.lines if foot_ and m.id == foot_.get("line")), None)
        if line is None:
            continue
        before = {b: (wind_feet[f].get(b) or {}).get("pulled_up_kn", 0.0) for b in WIND_BOUNDS}
        short = f"{line.id}'s foot"
        L = line.path.length
        got, offers, reached, barred = [], [], False, set()
        for along in HOLD_TIE_ALONG_M:
            if along > L or tried >= HOLD_TRIALS:
                continue
            at = round(along if foot_.get("end") == "start" else L - along, 3)
            X = np.asarray(line.path.station_at(at).point, dtype=float)
            barred |= set(barred_in_reach(s, X))
            reach = sorted(((block_nearest(s, b_, X), b_["id"]) for b_ in blocks), key=lambda r: (r[0][1], r[1]))
            if not reach or reach[0][0][1] > TIE_REACH_M:
                continue
            reached = True
            (point, gap), to = reach[0]
            tid = free_id(s, "TY")
            tie = {"id": tid, "line": line.id, "at_m": at, "to": to, "point": point, "holds": "pin"}
            from dataclasses import replace as _replace
            copy_ = _replace(here, ties=list(getattr(here, "ties", None) or []) + [tie])
            frame, _, _ = _wind_frame(copy_, met, pressure)
            built = assemble(frame, mat)
            sv = solve(frame, mat, True, held_feet(frame, "fixed"), built)
            tried += 1
            if not sv.stands:
                continue
            holds = _holds_by_load(frame, built, sv)
            i = next((i for i in holds if i not in frame.held_to and _foot_name(copy_, frame, i)[0] == f), None)
            ti = next((k for k, t_ in frame.held_to.items() if t_["id"] == tid), None)
            if i is None or ti is None:
                continue
            after = {b: (_foot_wind(holds[i], b) or {}).get("pulled_up_kn", 0.0) for b in WIND_BOUNDS}
            force = _tie_wind(frame.held_to[ti], frame.points[ti], holds.get(ti, {}), "sheet")
            got.append((along, at, to, gap, tid, after, force))
        for along, at, to, gap, tid, after, force in sorted(got, key=lambda g: (g[5]["sheet"], g[0])):
            if after["sheet"] <= most:
                within = f"{short} then needs holding down by {_sig(after['sheet'])} kN at most as a sheet and {_sig(after['bare'])} kN bare, within the {most:g} kN the want {want['id']} allows"
                cures = "held"
            elif before["bare"] > most >= after["bare"]:
                within = f"{short} then needs holding down by {_sig(after['bare'])} kN bare, within the {most:g} kN the want {want['id']} allows, and {_sig(after['sheet'])} kN as a sheet, still past it"
                cures = "floor"
            else:
                continue
            command = f"python -m bower.table tie {where} {tid} {line.id}@{at:.2f} --to={to}"
            brings = (f"; the tie pulled {_sig(force.get('pulled_kn', 0.0))} kN, pushed {_sig(force.get('pushed_kn', 0.0))} kN and sheared {_sig(force.get('sheared_kn', 0.0))} kN at most as a sheet" if force else "")
            said = (f"{line.id} tied to the {to} {along:g} m along it from its foot ({gap:.2f} m from the {to}): {within}{brings}. "
                    f"What the tie puts on the {to}, and whether the {to} can take it, is not this tool's to say")
            move = {"do": "tie", "command": command, "tie": tid, "line": line.id, "at_m": at, "to": to, "words": f"{said}: {command}",
                    "would": {"against": f"hold-down of {f} (want {want['id']}, at most {most:g} kN)", "foot": f, "want": want["id"], "most_kn": most, "cures": cures,
                              "held_down_kn_before": {b: round(v, 4) for b, v in before.items()}, "held_down_kn_after": {b: round(v, 4) for b, v in after.items()},
                              **({"tie_kn": {k: round(v, 4) for k, v in force.items() if k.endswith("_kn")}} if force else {}),
                              "weighed": [_weighed(f, f"held down, in a steady wind {WIND_BOUND_WORDS[b]}", after[b], most, "kN") for b in WIND_BOUNDS]}}
            offers.append((said, move))
        ways = f"ties tried {_and([f'{a:g}' for a in HOLD_TIE_ALONG_M])} m along {line.id} from its foot (this tool's own choice), {tried} trial{'s' if tried != 1 else ''} so far of at most {HOLD_TRIALS} an answer (this tool's own cap)"
        if offers:
            words = f"What would hold it down within the want {want['id']} (at most {most:g} kN), {ways}: " + "; ".join(x for x, _ in offers) + "."
        elif reached:
            words = f"No tie brings it within the want {want['id']} (at most {most:g} kN): {ways}."
        elif barred:
            words = f"No tie is tried to hold it down: within {TIE_REACH_M:g} m of {line.id} near its foot (a reach of this tool's own) stands only {_barred_words(barred)}."
        else:
            words = f"No block stands within {TIE_REACH_M:g} m of {line.id} near its foot (a reach of this tool's own), so no tie is tried to hold it down."
        if barred and not offers:
            words += (f" What else would hold it down is a foot that does so by its own weight or by an anchor in the ground, which an engineer sizes for the site; "
                      f"this check does not try one.")
        out[f] = {"moves": [m for _, m in offers], "words": f"{words} {HOLD_SHOE_WORDS}", "tried": len(got), **({"barred": sorted(barred)} if barred else {})}
    out["_tried"] = tried
    return out


def _held_in(feet_notes: list, offers: dict, s: Structure | None = None) -> None:
    """Put what would hold each foot down into its own note (in place): the words, and the moves, each tried; and each case's hold-down as a weighed figure."""
    for n in feet_notes:
        if n.get("check") == FEET and n.get("about") and n["figures"].get(FOOT_SHORT):
            limit = _hold_limit(s, n["about"][0]) if s is not None else None
            n["figures"]["weighed"] = [_weighed(n["about"][0], f"held down, {v['case']}" if v["kind"] == FOOT_OWN else f"held down, in a steady wind {WIND_BOUND_WORDS[v['bound']]}",
                                                v["held_down_kn"], limit, "kN") for v in _foot_cases(n["figures"]).values()]
    for n in feet_notes:
        if n.get("check") == FEET and n.get("about") and n["about"][0] in offers and n["about"][0] != "_tried":
            got = offers[n["about"][0]]
            n["text"] = f"{n['text']} {got['words']}"
            n["moves"] = list(n.get("moves") or []) + got["moves"]
            n["figures"]["hold_tried"] = got["tried"]
            if got.get("barred"):
                n["figures"]["barred_blocks"] = got["barred"]  # within a tie's reach, but nothing of ours may be fixed to them
                if not n["moves"]:
                    n["waits_on"] = "engineer"  # what else would hold it down (a foot heavy or anchored enough) is an engineer's to size


WEIGHED_FIELDS = ("of", "what", "value", "limit", "worse", "unit")  # one figure a standing note weighs: the same field names in every standing note, for a try to set before against after


def _weighed(of: str, what: str, value, limit, unit: str, worse: str = "higher", **more) -> dict:
    """One figure as every standing note gives it: what it is of, what it measures (with its case, the same words before and after a move), its value, its limit
    (None where nothing sets one), which way is worse ("higher"), its unit; `more` (such as wind_from) never names it."""
    return {"of": of, "what": what, "value": None if value is None else round(float(value), 4), "limit": limit, "worse": worse, "unit": unit, **more}


def _hold_limit(s: Structure, foot_id: str):
    """The most a hold-down want of this foot allows, kN, or None where no want sets one."""
    return min((most for _, f, most in _hold_wants(s) if f == foot_id), default=None)


def _bent(built: dict, shifts, c: int, mat: dict) -> np.ndarray:
    """Each beam's bending at its two ends as a share of the strength (beams, 2), from every point's shifts under load c: for an answer `quick` gives, which keeps no end forces."""
    ue = np.asarray(shifts).ravel()[built["dofs"]]
    ends = np.einsum("mij,mj->mi", built["k"], np.einsum("mij,mj->mi", built["T"], ue)) - built["loads"][c][1]
    from types import SimpleNamespace

    return bending_share(SimpleNamespace(ends=ends, sections=built["sections"]), mat["fmk"], mat["km"])


def _worst_bent(frame: Frame, share: np.ndarray, c: int) -> dict:
    """Where a load bends a structure most: the share, the line, how far along, the point, the wind's direction."""
    b, e = (int(x) for x in np.unravel_index(int(np.argmax(share)), share.shape))
    i = frame.beams[b][e]
    return {"share": float(share[b, e]), "line": frame.beams[b][5], "at_m": round(frame.node_at[i], 3), "point": i, "from": COMPASS[_wind_at(c)[0]] if c > 0 else None, "c": c}


CANTILEVER_SHARE = 0.15  # bent most within this share of its length (or 0.3 m) of its own foot: at its foot, a choice of this tool
CANTILEVER_TURN = 0.25  # and its foot turned by at least this share of (the wind's sideways push on it x its height): a post held up by its foot alone gives a half, a braced frame a tenth


def _from_the_ground(frame: Frame, bent: dict, holds: dict) -> bool:
    """Whether the worst bending is a post acting as a cantilever from the ground: bent most at or near its own foot, and that foot holding the wind's push by turning,
    not by the frame bracing it (its turning at least CANTILEVER_TURN of the push on it times its height)."""
    feet = [i for i in frame.feet if frame.node_line[i] == bent["line"]]
    mine = [i for i, l in enumerate(frame.node_line) if l == bent["line"]]
    length = max(frame.node_at[i] for i in mine)
    near = [i for i in feet if abs(frame.node_at[i] - bent["at_m"]) <= max(0.3, CANTILEVER_SHARE * length)]
    X = np.asarray(frame.points)
    height = float(X[mine, 2].max() - X[mine, 2].min())
    for i in near:
        rows = holds.get(i, {})
        if bent["c"] not in rows or 0 not in rows or height <= 0:
            continue
        r = np.asarray(rows[bent["c"]]) - np.asarray(rows[0])  # what the wind adds
        push = math.hypot(r[0], r[1])
        if push > 0 and float(np.linalg.norm(r[3:])) >= CANTILEVER_TURN * push * height:
            return True
    return False


def bent_words(by: dict, near: list, frame: Frame | None = None, barred: list = ()) -> list:
    """Which piece is bent most, and where, in each bound; and, where it is a post at its foot, what that means for the cure.
    `near` are the blocks a tie may go to; `barred` those beside it that nothing of ours may be fixed to, which are never offered as a cure."""
    out, said = [], []
    for b in WIND_BOUNDS:
        r = by[b].get("bent")
        if r:
            said.append(f"{WIND_BOUND_WORDS[b]}, {r['line']} {_pct(r['share'])}, {r['at_m']:.2f} m along (the wind from the {r['from']})")
    held = {}
    for t_ in ((frame.held_to.values()) if frame is not None else ()):
        held.setdefault(t_["line"], []).append(f"{t_['at_m']:.2f} m to the {t_['to']}")
    sheet = by["sheet"].get("bent")
    if said:
        lead = f"{sheet['line']} is held at {_and(held[sheet['line']])}: " if sheet and sheet["line"] in held else ""
        out.append(lead + ("bent most: " if lead else "Bent most: ") + "; ".join(said) + ".")
    if sheet and sheet["cantilever"]:
        tie = f"a tie to {_and(['the ' + b for b in near]) if near else 'something beside it that may be fixed to'}"
        out.append((f"As a sheet it is {sheet['line']} at its foot: the post is bending as a cantilever from the ground, so the cure is a deeper section at the foot or {tie}, not joints. "
                    + (f"A tie is tried where a block stands within {TIE_REACH_M:g} m of it (a reach of this tool's own)." if near else
                       "" if barred else "No block stands beside it, so no tie is tried.")).strip())  # beside a block nothing may be fixed to: wind() says why no tie is tried, once
    return out


def wind(s: Structure, meetings, book: Book, folder: str | None = None) -> tuple[list, list, dict]:
    """standing.wind: the last year's timber under a steady wind from eight ways, bare (a floor) and as a sheet (a ceiling). Gives (checks, notes, each foot's figures by bound for standing.feet)."""
    if not s.lines:
        return [], [], {}
    rests = [book.get(f) for f in FIGURES] + ([book.get(WIND_FIGURE)] if WIND_FIGURE in book else [])
    more = [WIND_HOW["bare"], WIND_HOW["sheet"],
            "Asked of the last year's timber alone, under its own weight and the wind together, every joint stiff; every foot held fully, then every foot a pin (a foot that states how it holds, held so). "
            "Living wood carries nothing and catches nothing here: in leaf it is somewhere between the two bounds. Directions are the drawing's, y to the north.",
            "Each foot's push is what its support must give: pulled up (a hold-down, what a footing is sized by), pushed down, and pushed sideways.",
            WIND_MORE, WIND_WORDS]
    head = {"id": WIND, "asks": ASKS_WIND, "book": book.name, "more": more}
    if WIND_FIGURE not in book:
        return [head], [N.note(WIND, [], "unknown", f"The book gives no wind pressure ({WIND_FIGURE}, in pascals), so what a wind does is not asked. An engineer sets it for the site. {WIND_WORDS}", {}, rests)], {}
    fig = book.get(WIND_FIGURE)
    pressure = float(fig.value)
    spans = stretches(s)
    here, met = (s, meetings) if spans is None else (in_phase(s, spans[-1][1]), meetings_in(meetings, spans[-1][1]))
    phases = sorted((p for p in s.phases if isinstance(p, dict) and isinstance(p.get("year"), int)), key=lambda p: p["year"])
    pid = phases[-1]["id"] if phases else None
    mat = material(book)
    frame, along, winds = _wind_frame(here, met, pressure)
    built = assemble(frame, mat)
    solved = {feet: solve(frame, mat, True, held_feet(frame, feet), built) for feet in ("fixed", "pinned")}
    fixed = solved["fixed"]
    beside = [b.get("id") for b in s.blocks if isinstance(b, dict) and b.get("id")]
    near, barred = [b["id"] for b in tie_blocks(s)], barred_blocks(s)  # a tie may go only to the first; the second shelter it all the same
    shelter = (f" Nothing near it is counted as shelter: the wind is taken to reach it whole, though the block{'s' if len(beside) != 1 else ''} {_and(beside)} beside it would change the wind on it."
               if beside else " Nothing near it is counted as shelter.")
    p_words = f"A steady wind of {pressure:g} Pa ({fig.status}; the book's {WIND_FIGURE})"
    if not fixed.stands:
        text = f"{p_words}: not asked, since under its own weight alone it does not stand with every joint stiff and every foot held (standing.timber says so).{shelter} {WIND_WORDS}"
        return [head], [N.note(WIND, [], "fine", text, {"pressure_pa": pressure}, rests) | {"measure": True}], {}  # standing.timber says it does not stand: nothing more is open here
    by = {}
    for bound in WIND_BOUNDS:
        cs = [c for c in range(1, len(fixed.by_load)) if _wind_at(c)[1] == bound]
        falls = [COMPASS[_wind_at(c)[0]] for c in cs if not fixed.by_load[c].stands]
        pin_falls = [COMPASS[_wind_at(c)[0]] for c in cs if not solved["pinned"].by_load[c].stands]
        not_held_ = {}
        for c in cs:
            a = fixed.by_load[c]
            if not a.stands and a.how == "not held":
                not_held_.setdefault(tuple(a.free_lines), []).append(COMPASS[_wind_at(c)[0]])
        worst, share, bent, per_line = None, 0.0, None, {}
        for c in cs:
            a = fixed.by_load[c]
            if not a.stands:
                continue
            move = np.linalg.norm(a.shifts[:, :3], axis=1)
            km = int(np.argmax(move))
            bs = bending_share(a, mat["fmk"], mat["km"])
            for bi, sh in enumerate(bs.max(axis=1)):  # each timber's worst, from any way the wind comes
                ln = frame.beams[bi][5]
                if float(sh) > per_line.get(ln, (-1.0,))[0]:
                    per_line[ln] = (float(sh), COMPASS[_wind_at(c)[0]])
            here_bent = _worst_bent(frame, bs, c)
            share = max(share, here_bent["share"])
            if bent is None or here_bent["share"] > bent["share"]:
                bent = here_bent
            if worst is None or move[km] > worst["move_m"]:
                worst = {"move_m": float(move[km]), "line": frame.node_line[km], "at_m": round(frame.node_at[km], 3), "from": COMPASS[_wind_at(c)[0]], "c": c}
        by[bound] = {"worst": worst, "share": share, "bent": bent, "falls_from": falls, "pinned_falls_from": pin_falls, "per_line": per_line,
                     "not_held": [{"lines": list(ls), "from": ways, "let_go": let_go(frame, ls, True)} for ls, ways in not_held_.items()],
                     "area_m2": {w["from"]: round(w[f"{bound}_m2"], 3) for w in winds}}
    holds = _holds_by_load(frame, built, fixed)
    for bound in WIND_BOUNDS:
        if by[bound]["bent"] is not None:
            by[bound]["bent"]["cantilever"] = _from_the_ground(frame, by[bound]["bent"], holds)
    feet, ties = {}, {}
    for i, tie in frame.held_to.items():
        rows = holds.get(i, {})
        ties[tie["id"]] = {"line": tie["line"], "at_m": round(tie["at_m"], 3), "to": tie["to"], "holds": tie["holds"], **{b: _tie_wind(tie, frame.points[i], rows, b) for b in WIND_BOUNDS}}
    for i, rows in holds.items():
        if i in frame.held_to:
            continue
        ident, short = _foot_name(s, frame, i)
        feet[ident] = {"short": short, "at": [round(float(c), 4) for c in frame.points[i]], **{b: _foot_wind(rows, b) for b in WIND_BOUNDS}}
        if getattr(frame, "_shared_feet", {}).get(i):  # one support under two feet: each is given the whole of it
            for b in WIND_BOUNDS:
                feet[ident][b]["shares_its_support_with"] = [_foot_name(s, frame, j)[0] for j in frame._shared_feet[i]]

    # what it says, each bound in turn
    def bound_words(b: str) -> str:
        r = by[b]
        if r["falls_from"]:
            loose = {w for x in r["not_held"] for w in x["from"]}
            falls = [w for w in r["falls_from"] if w not in loose]
            bits = ([f"it falls with the wind from the {_and(falls)}"] if falls else []) + [
                f"it is not held with the wind from the {_and(x['from'])}: {_and(x['lines'])} would move more than {NEARLY_SHARE * 100:.0f}% of the whole's size with nothing bent to its strength, or {NOT_HELD_SHARE * 100:.0f}% in any case, "
                f"so no figure is given; what holds {'it' if len(x['lines']) == 1 else 'them'} is {_and(x['let_go']) if x['let_go'] else 'nothing'}, and one of these lets {'it' if len(x['lines']) == 1 else 'them'} go"
                for x in r["not_held"]]
            return f"{WIND_BOUND_WORDS[b]}, " + "; ".join(bits) + ", even with every joint and foot not stated held fully"
        w = r["worst"]
        return f"{WIND_BOUND_WORDS[b]}, it moves at most {_mm(w['move_m'])} ({w['line']}, {w['at_m']:.2f} m along, the wind from the {w['from']}) and is bent to {_pct(r['share'])} of the characteristic strength"

    def feet_words(b: str) -> str:
        if by[b]["falls_from"] or not feet:
            return ""
        up = max(feet, key=lambda f: feet[f][b].get("pulled_up_kn", 0.0))
        side = max(feet, key=lambda f: feet[f][b].get("side_kn", 0.0))
        fu, fs = feet[up][b], feet[side][b]
        pulled = (f"{feet[up]['short']} is pulled up {_sig(fu['pulled_up_kn'])} kN (the wind from the {fu['up_from']})" if fu.get("pulled_up_kn", 0.0) > 0
                  else "no foot is pulled up")
        return f"{WIND_BOUND_WORDS[b][0].upper() + WIND_BOUND_WORDS[b][1:]}, {pulled}, and {feet[side]['short']} is pushed {_sig(fs['side_kn'])} kN sideways (the wind from the {fs['side_from']})."

    def pin_words() -> str:
        bare, sheet = by["bare"]["pinned_falls_from"], by["sheet"]["pinned_falls_from"]
        if not solved["pinned"].stands:
            return "On pinned feet it does not stand even under its own weight (standing.timber), so no wind is asked of it on pins."
        if not bare and not sheet:
            return "On pinned feet it still stands in every wind asked."
        if bare:
            return f"On pinned feet it falls with the wind from the {_and(bare)}, bare already."
        return f"On pinned feet it stands bare, and falls as a sheet with the wind from the {_and(sheet)}."

    bare_no = bool(by["bare"]["falls_from"]) or by["bare"]["share"] >= 1.0
    sheet_no = bool(by["sheet"]["falls_from"]) or by["sheet"]["share"] >= 1.0
    says = "no" if bare_no else "unknown" if sheet_no else "fine"
    def end(b):
        if by[b]["falls_from"]:
            return "it is not held" if set(by[b]["falls_from"]) <= {w for x in by[b]["not_held"] for w in x["from"]} else "it falls"
        return f"it is bent to {_pct(by[b]['share'])} of the timber's characteristic strength"

    lead = {"no": f"Even bare, {end('bare')}{'' if by['bare']['falls_from'] else ', past it'}: no. ",
            "unknown": (f"Bare it stands and as a sheet {end('sheet')}: the two bounds straddle standing, so it is not known. " if by["sheet"]["falls_from"] else
                        f"Bent to {_pct(by['bare']['share'])} of the strength bare and {_pct(by['sheet']['share'])} as a sheet: the two bounds straddle the strength, so it is not known. "),
            "fine": ""}[says]
    sentences = [f"{lead}{p_words}: {bound_words('bare')}; {bound_words('sheet')}."]
    sentences += [w for w in (feet_words("bare"), feet_words("sheet")) if w]
    def tie_words(b: str) -> str:
        if by[b]["falls_from"] or not ties:
            return ""
        each = [f"{tid} pulled {_sig(v[b]['pulled_kn'])} kN (the wind from the {v[b]['pulled_from']}), pushed {_sig(v[b]['pushed_kn'])} kN ({v[b]['pushed_from']}), sheared {_sig(v[b]['sheared_kn'])} kN ({v[b]['sheared_from']})"
                for tid, v in ties.items() if v[b]]
        return f"Ties {WIND_BOUND_WORDS[b]}: " + "; ".join(each) + "."

    if ties:
        sentences.append(f"Held by {'a tie' if len(ties) == 1 else f'{len(ties)} ties'}, {_tie_names(frame)}, each {TIE_WORDS}.")
        sentences += [w for w in (tie_words("bare"), tie_words("sheet")) if w]
    sentences += bent_words(by, near, frame, barred)
    sentences.append(pin_words())
    if counted_words(frame):
        sentences.append(f"Its feet bounded so: {counted_words(frame)}; every joint stiff in a wind.")
    sentences.append(shelter.strip())

    # what would do most against it: a join of an open meeting, or a foot held stiff, tried under the worst wind as a sheet
    moves, tried = _wind_offers(here, met, book, pressure, by, frame, built, solved, folder, rests)
    if moves:
        sentences.append("What would help most against the wind as a sheet, best first: " + "; ".join(m["said"] for m in moves) + ".")
    if barred and not near and not tried.get("barred") and (by["sheet"].get("bent") or {}).get("cantilever"):
        sentences.append("No block that may be fixed to stands within reach of it, so no tie is tried.")
    if tried.get("barred"):  # a block within a tie's reach that nothing of ours may be fixed to: never offered, and said once
        sentences.append(f"No tie from {tried['bent_line']} is tried to {_barred_words(tried['barred'])}, though {'it stands' if len(tried['barred']) == 1 else 'they stand'} "
                         f"within {TIE_REACH_M:g} m of it (a reach of this tool's own).")
        within = [m for m in moves if (m["move"].get("would") or {}).get("share_after") is not None and m["move"]["would"]["share_after"] < 1.0]
        if says != "fine" and not within:
            sentences.append(f"Without a tie to {_and(['the ' + b for b in tried['barred']])}, nothing this check tries brings it within the timber's strength as a sheet. "
                             f"What else would help is a timber braced to {tried['bent_line']} from the ground or from another timber, or a section deeper than the half again this check tries: "
                             f"draw one and look again.")
    if tried.get("left_out"):
        sentences.append("Not offered, since each would put timbers into each other's space where a meeting holds them: " + "; ".join(tried["left_out"]) + ".")
    sentences.append(WIND_WORDS)
    figures = {"pressure_pa": pressure, "pressure": fig.cited(), "phase": pid,
               **{b: {"falls_from": r["falls_from"], "pinned_falls_from": r["pinned_falls_from"], "share_of_strength": round(r["share"], 4), "area_m2": r["area_m2"],
                      "bent_most": None if not r["bent"] else {k: r["bent"][k] for k in ("line", "at_m", "share", "from", "cantilever")},
                      **({"move_m": round(r["worst"]["move_m"], 6), "line": r["worst"]["line"], "at_m": r["worst"]["at_m"], "from": r["worst"]["from"]} if r["worst"] else {})}
                  for b, r in by.items()},
               "feet": {f: {b: v[b] for b in WIND_BOUNDS} for f, v in feet.items()}, "ties": ties, "tried": tried,
               "weighed": [_weighed(ln, f"bent, as a share of its characteristic strength, in a steady wind {WIND_BOUND_WORDS[b]}", sh, 1.0, "share", wind_from=way)
                           for b in WIND_BOUNDS for ln, (sh, way) in sorted(by[b]["per_line"].items())]
                          + [_weighed(f, f"held down, in a steady wind {WIND_BOUND_WORDS[b]}", v[b].get("pulled_up_kn"), _hold_limit(s, f), "kN") for f, v in feet.items() for b in WIND_BOUNDS if v[b]]}
    note = N.note(WIND, [], says if says != "fine" else "fine", " ".join(sentences), figures, rests, [m["move"] for m in moves])
    if says == "fine":
        note["measure"] = True
    if by["sheet"]["worst"]:
        km = int(np.argmax(np.linalg.norm(fixed.by_load[by["sheet"]["worst"]["c"]].shifts[:, :3], axis=1)))
        note["at"] = [round(float(c), 4) for c in frame.points[km]]
    notes = [note]
    if ties:  # who may fix to a neighbour, and whether it can take it: the site's to answer, said once
        worst = max(ties, key=lambda tid: max(ties[tid]["sheet"].get(k, 0.0) for k in ("pulled_kn", "pushed_kn", "sheared_kn")) if ties[tid]["sheet"] else 0.0)
        blocks = sorted({v["to"] for v in ties.values()})
        notes.append(N.note(WIND, list(ties), "unknown",
                            f"Held to {_and(['the ' + b for b in blocks])} by {_and(list(ties))}: whether one may fix to {'it' if len(blocks) == 1 else 'them'}, and whether {'it' if len(blocks) == 1 else 'they'} can take "
                            f"what the ties carry (at most, {worst} as a sheet: pulled {_sig(ties[worst]['sheet'].get('pulled_kn', 0))} kN, pushed {_sig(ties[worst]['sheet'].get('pushed_kn', 0))} kN, "
                            f"sheared {_sig(ties[worst]['sheet'].get('sheared_kn', 0))} kN), is not this tool's to say. Here each block is taken as rigid and able to hold it.",
                            {"ties": list(ties), "blocks": blocks}, rests) | {"waits_on": "site"})
    for n in notes:
        if pid:
            n["phase"] = pid
    return [head], notes, {f: {"phase": pid, "phase_name": (phases[-1].get("name") or pid) if phases else None, **{b: v[b] for b in WIND_BOUNDS}} for f, v in feet.items()} | ({"_pressure": f"{pressure:g} Pa, {fig.status}"} if feet else {})


CLASH_M = 0.001  # the room's own tolerance for touching: two timbers more than this far into each other are in each other's space


def section_breaks(s: Structure, sections: dict) -> list:
    """Where a new section (line -> (width, depth), m) would make the maker's laminate rule say no of a line it does not say no of now: [{"check", "of", "before", "after"}].
    Read with the maker's own rule and book (making.laminate); where this checkout has no book of making figures, nothing is said (an empty list)."""
    from dataclasses import replace as _replace

    from . import making, pieces

    book = pieces.making_book()
    if book is None:
        return []
    out = []
    for line, (w, d) in sections.items():
        m = next((x for x in s.lines if x.id == line), None)
        if m is None:
            continue
        try:
            before, after = making.laminate(m, book)["says"], making.laminate(_replace(m, width=w, depth=d), book)["says"]
        except (KeyError, ValueError):  # a book that lacks a figure the rule reads: nothing said
            return []
        if after == "no" and before != "no":
            out.append({"check": "making.laminate", "of": line, "before": before, "after": after})
    return out


def section_clashes(s: Structure, sections: dict) -> list:
    """Where a new section (line -> (width, depth), m) would put two timbers into each other's space that were not: [(line, line, mm into each other)].
    A section that does is not offered: a stated meeting would then hold two timbers that pass through each other, which no maker can make."""
    from dataclasses import replace as _replace

    from . import meetings as M

    if not sections:
        return []
    def gaps(x):
        out = {}
        for m in M.find(x):
            pair = tuple(sorted(e["line"] for e in m.get("between") or [])) or tuple(sorted(m.get("lines") or []))
            if len(pair) == 2 and isinstance(m.get("gap_m"), (int, float)):
                out[pair] = min(out.get(pair, math.inf), float(m["gap_m"]))
        return out
    before = gaps(s)
    after = gaps(_replace(s, lines=[_replace(m, width=sections[m.id][0], depth=sections[m.id][1]) if m.id in sections else m for m in s.lines]))
    return sorted((a, b, round(-g * 1000)) for (a, b), g in after.items() if g < -CLASH_M and before.get((a, b), math.inf) >= -CLASH_M and (a in sections or b in sections))


def _clash_words(clashes: list) -> str:
    return _and([f"{a} and {b} {mm} mm" for a, b, mm in clashes])


def _section_tries(w: float, d: float) -> list:
    """The sections a timber is tried at against the wind: half as deep again, and half as wide again, to the next 20 mm, in m."""
    up = lambda x: math.ceil(x * 1.5 / 0.02 - 1e-9) * 0.02  # noqa: E731
    return [(w, up(d)), (up(w), d)]


def _wind_offers(s: Structure, meetings, book: Book, pressure: float, by: dict, frame: Frame, built: dict, solved: dict, folder, rests) -> tuple[list, dict]:
    """What does most against the wind as a sheet where it bends it most: a join of an open meeting, a foot held stiff, a deeper section for the piece bent most; each tried,
    ranked by how hard it is then bent. Gives ([{"move", "said"}], what was tried)."""
    mat = material(book)
    bent = by["sheet"].get("bent")
    worst = by["sheet"]["worst"]
    k = COMPASS.index(bent["from"] if bent else worst["from"] if worst else (by["sheet"]["falls_from"] or ["east"])[0])
    c = 1 + 2 * k + WIND_BOUNDS.index("sheet")
    where = folder or "<working folder>"
    results = []

    def asked(fr, bl, held, joints=None, col=None):
        """(most it moves, its shifts under its weight, the most it is bent) under the one wind, or None where it falls."""
        cols = [c if col is None else col] if not isinstance(col, (list, tuple, range)) else list(col)  # several: every way the wind comes from, the worst of them
        red = reduce(fr, bl, True, held, joints)
        F = np.column_stack([bl["loads"][0][0]] + [bl["loads"][k_][0] for k_ in cols])
        q = quick(fr, bl, red["Kr"], red["Tf"].T @ F, red["Tf"], red["lines_of"])
        if not q["stands"] or any(not_held(fr, u_) for u_ in q["more"]):  # not held under the wind: no figure
            return None
        shares = [_bent(bl, u_, k_, mat) for u_, k_ in zip(q["more"], cols)]
        w_ = int(np.argmax([float(sh.max()) for sh in shares]))
        return max(float(np.linalg.norm(u_[:, :3], axis=1).max()) for u_ in q["more"]), q["shifts"], float(shares[w_].max()), shares[w_]

    def entry(kind, base, got, base_hz, hz_built, **more):
        r = {"kind": kind, "base": base[0] if base else None, "base_share": base[2] if base else None, "base_hz": base_hz,
             "stops": got is not None and base is None, "move": got[0] if got else None, "share": got[2] if got else None,
             "hz": _rayleigh_hz(hz_built, got[1]) if got else None, **more}
        r["cut"] = (1 - r["share"] / r["base_share"]) if r["base_share"] and r["share"] is not None else 0.0
        r["cut_move"] = (1 - r["move"] / r["base"]) if r["base"] and r["move"] is not None else 0.0
        return r

    # a foot held stiff, where the feet are pins
    pinned = solved["pinned"]
    base_pin = None
    sheet_cols = [1 + 2 * j_ + WIND_BOUNDS.index("sheet") for j_ in range(len(COMPASS))]  # every way, as a sheet: an offer promises the worst of them
    if pinned.stands and all(pinned.by_load[c_].stands for c_ in sheet_cols):
        a_s = [pinned.by_load[c_] for c_ in sheet_cols]
        base_pin = (max(float(np.linalg.norm(a.shifts[:, :3], axis=1).max()) for a in a_s), pinned.shifts, max(float(bending_share(a, mat["fmk"], mat["km"]).max()) for a in a_s))
    base_pin_hz = _rayleigh_hz(built, pinned.shifts) if pinned.stands else None
    open_feet = [i for i in frame.feet if i not in (frame.stated_feet or {})] if pinned.stands else []  # where it falls on pins under its own weight, that is standing.timber's to say, not the wind's
    for i in open_feet:
        held = held_feet(frame, "pinned")
        held[i] = (True,) * 6
        ident, short = _foot_name(s, frame, i)
        results.append(entry("foot", base_pin, asked(frame, built, held, col=sheet_cols), base_pin_hz, built, id=ident, short=short))

    # a join of an open meeting, every foot held
    offers, open_, candidates = _join_candidates(s, meetings, folder, quick_offers=True)
    tried_joins, untried = 0, 0
    if candidates:
        places = {}
        for _, pairs in candidates:
            for (la, a_), (lb, b_) in pairs:
                places.setdefault(la, []).append(a_), places.setdefault(lb, []).append(b_)
        fr2, along2, _ = _wind_frame(s, (), pressure, places, ways=[(j_, "sheet") for j_ in range(len(COMPASS))])
        bl2 = assemble(fr2, mat)
        held2 = held_feet(fr2, "fixed")
        every_way = range(1, 1 + len(COMPASS))
        base2 = asked(fr2, bl2, held2, fr2.joints, col=every_way)
        allowed = max(WIND_LEAST, WIND_BEAMS // max(len(fr2.beams), 1))
        untried = max(0, len(candidates) - allowed)

        def nearest(line, at):
            return min(along2[line], key=lambda pi: abs(pi[0] - at))[1]

        for m, pairs in candidates[:allowed]:
            extra = [(nearest(la, a_), nearest(lb, b_)) for (la, a_), (lb, b_) in pairs]
            tried_joins += 1
            results.append(entry("join", base2, asked(fr2, bl2, held2, fr2.joints + extra, col=every_way), _rayleigh_hz(bl2, base2[1]) if base2 else None, bl2, m=m))

    # a deeper section for the piece bent most, and for every piece bent past its strength, every foot held: the whole line, since a line has one section
    tried_sections, left_out = 0, []
    if bent:
        held = held_feet(frame, "fixed")
        a_ = solved["fixed"].by_load[c]
        by_line = {}
        for bi, sh in enumerate(bending_share(a_, mat["fmk"], mat["km"]).max(axis=1)):
            by_line[frame.beams[bi][5]] = max(by_line.get(frame.beams[bi][5], 0.0), float(sh))
        past = sorted((l for l, v in by_line.items() if v >= 1.0), key=lambda l: (-by_line[l], l))
        base = (worst["move_m"] if worst else None, None, bent["share"])
        base_hz = _rayleigh_hz(built, solved["fixed"].shifts)
        for lines in [[bent["line"]]] + ([past] if len(past) > 1 else []):
            best = None
            for way in (0, 1):  # half as deep again, or half as wide again
                sections = {}
                for line in lines:
                    first = next(bm for bm in frame.beams if bm[5] == line)
                    sections[line] = _section_tries(first[3], first[4])[way]
                clash = section_clashes(s, sections)
                if clash:  # it would put timbers into each other: no cure
                    left_out.append(f"{_and([f'{l} made {_section_mm(w_, d_)}' for l, (w_, d_) in sections.items()]) if len(sections) <= 3 else f'{len(sections)} timbers half as deep or wide again'} ({_clash_words(clash)} into each other)")
                    continue
                fr3 = Frame(**{f: getattr(frame, f) for f in frame.__dataclass_fields__})
                fr3.beams = [(bm[0], bm[1], bm[2], *sections[bm[5]], bm[5], bm[6]) if bm[5] in sections else bm for bm in frame.beams]
                fr3.wind = [w["sheet"] for w in wind_loads(fr3, pressure)]  # every way it comes from: what the offer promises is the worst of them, as the check finds it again
                bl3 = assemble(fr3, mat)
                got = asked(fr3, bl3, held, None, col=range(1, 1 + len(fr3.wind)))
                tried_sections += 1
                r = entry("section", base, got, base_hz, bl3, lines=lines, sections=sections, own_before=max(by_line[l] for l in lines))
                if got is not None:
                    r["own"] = max(float(got[3][bi].max()) for bi, bm in enumerate(fr3.beams) if bm[5] in sections)
                r["breaks"] = section_breaks(s, sections)  # the maker's laminate rule says no of these at the new section, and not now
                mark = "own" if len(lines) == 1 else "share"  # one piece: what it does for that piece; several: for the whole
                if best is None or (r.get(mark) is not None and (best.get(mark) is None or (bool(r["breaks"]), r[mark]) < (bool(best["breaks"]), best[mark]))):
                    best = r  # one that makes no new no of the maker's first, then the one that does most
            if best is not None:  # none, where every section tried would put timbers into each other
                best["always"] = True
                results.append(best)

    # a tie to a block within reach of the piece bent most, at three heights, every foot as it is held; never to a block nothing of ours may be fixed to
    tried_ties, barred_near = 0, set()
    if bent:
        line = bent["line"]
        m = next(x for x in s.lines if x.id == line)
        L = m.path.length
        foot_at_end = any(isinstance(f, dict) and f.get("line") == line and f.get("end") != "start" for f in s.feet)
        used = {t_["id"] for t_ in block_ties(s)}
        base = (worst["move_m"] if worst else None, None, bent["share"])
        base_hz = _rayleigh_hz(built, solved["fixed"].shifts)
        blocks = tie_blocks(s)
        for share in TIE_HEIGHTS:
            at = round(L * (1 - share) if foot_at_end else L * share, 3)
            X = np.asarray(m.path.station_at(at).point, dtype=float)
            barred_near |= set(barred_in_reach(s, X))
            reach = sorted(((block_nearest(s, b_, X), b_["id"]) for b_ in blocks), key=lambda r: (r[0][1], r[1]))
            if not reach or reach[0][0][1] > TIE_REACH_M:
                continue
            (point, gap), to = reach[0]
            tid = free_id(s, "T", used)
            tie = {"id": tid, "line": line, "at_m": at, "to": to, "point": point, "holds": "pin"}
            fr4, along4, _ = _wind_frame(s, meetings, pressure, {line: [at]}, ways=[(j_, "sheet") for j_ in range(len(COMPASS))])  # every way: the worst, as the check finds it again
            i = min(along4[line], key=lambda pi: abs(pi[0] - at))[1]
            fr4.held_to[i] = tie
            bl4 = assemble(fr4, mat)
            held4 = held_feet(fr4, "fixed")
            red = reduce(fr4, bl4, True, held4)
            F = np.column_stack([bl4["loads"][0][0]] + [bl4["loads"][j_][0] for j_ in range(1, 1 + len(COMPASS))])
            q = quick(fr4, bl4, red["Kr"], red["Tf"].T @ F, red["Tf"], red["lines_of"])
            tried_ties += 1
            got, force = None, None
            if q["stands"] and not any(not_held(fr4, u_) for u_ in q["more"]):
                shares = [_bent(bl4, u_, j_ + 1, mat) for j_, u_ in enumerate(q["more"])]
                w_ = int(np.argmax([float(sh.max()) for sh in shares]))
                u, share_ = q["more"][w_], shares[w_]
                got = (max(float(np.linalg.norm(u_[:, :3], axis=1).max()) for u_ in q["more"]), q["shifts"], float(share_.max()), share_)
                forces = [_tie_force(tie, fr4.points[i], (bl4["K"] @ u_.ravel() - bl4["loads"][j_ + 1][0])[6 * i:6 * i + 3]) for j_, u_ in enumerate(q["more"])]
                force = {key_: max(f_[key_] for f_ in forces) for key_ in ("pulled_kn", "pushed_kn", "sheared_kn")}  # the most it carries, from any way
            r = entry("tie", base, got, base_hz, bl4, tie=tie, gap=gap, force=force, own_before=bent["share"])
            if got is not None:
                r["own"] = max(float(got[3][bi].max()) for bi, bm in enumerate(fr4.beams) if bm[5] == line)
            r["always"] = True
            results.append(r)

    doing = [r for r in results if r["stops"] or r["cut"] >= MEASURABLE or r["cut_move"] >= MEASURABLE or r.get("always")]
    doing = [r for r in doing if r["stops"] or r["share"] is None or r["base_share"] is None or r["share"] <= r["base_share"] or r["share"] < 1.0]  # nothing that bends it harder, past its strength, is offered, whatever it does to the movement
    doing = [r for r in doing if not r.get("breaks") or (r["share"] is not None and r["share"] < 1.0 and (r["stops"] or (r["base_share"] or 0.0) >= 1.0))]  # one that makes a new no of the maker's is listed only where it cures a no here
    doing.sort(key=lambda r: (bool(r.get("breaks")), not r["stops"], round(r["share"], 3) if r["share"] is not None else math.inf, r.get("own", math.inf), r["kind"], str(r.get("id") or r.get("lines") or (r["tie"]["at_m"] if r.get("tie") else None) or r["m"]["id"])))  # and last
    out = []
    gust = "guessed" if WIND_FIGURE in book and book.get(WIND_FIGURE).status == "guess" else "book's"  # the steady wind's pressure: this tool's guess unless the book says otherwise

    def mm_by(sec: str) -> str:  # "100x140" -> "100 mm by 140 mm"
        w_, d_ = sec.split("x")
        return f"{w_} mm by {d_} mm"
    for r in doing[:WIND_OFFERED] + [x for x in doing[WIND_OFFERED:] if x["kind"] in ("section", "tie")]:
        asked = f"under the {gust} wind, taken as a solid sheet, the timber worked hardest is asked for {_pct(r['share']) if r['share'] is not None else ''} of what it can take in bending"
        did = (f"it then stands: {asked}" if r["stops"] else
               f"{asked}, where it was {_pct(r['base_share'])}, and it moves at most {_mm(r['move'])} where it moved {_mm(r['base'])}" if r["share"] is not None and r["base"] is not None else
               f"{asked}, where it was {_pct(r['base_share'])}" if r["share"] is not None else "under the wind taken as a solid sheet it still falls")
        if r["kind"] == "foot":
            move = {"do": "foot", "command": f"python -m bower.table foot {where} {r['id']} --holds=stiff --what=<words>",
                    "words": f"State {r['short']} held stiff: python -m bower.table foot {where} {r['id']} --holds=stiff --what=<what holds it>"}
            said = f"{r['short']} held stiff (the other feet pins): {did}"
        elif r["kind"] == "join":
            move = dict(offers[r["m"]["id"]])
            move["at"] = r["m"]["at"]
            a_, b_ = (e["line"] for e in r["m"]["between"])
            said = f"{a_} joined to {b_} at {r['m']['between'][0]['at_m']:.2f} m along {a_}: {did}"
        elif r["kind"] == "tie":
            tie = r["tie"]
            command = f"python -m bower.table tie {where} {tie['id']} {tie['line']}@{tie['at_m']:.2f} --to={tie['to']}"
            move = {"do": "tie", "command": command, "tie": tie["id"], "line": tie["line"], "at_m": tie["at_m"], "to": tie["to"],
                    "words": f"Tie {tie['line']} to the {tie['to']} at {tie['at_m']:.2f} m ({r['gap']:.2f} m from it; the {tie['to']} taken as rigid and able to hold it, which is not this tool's to say): {command}"}
            f_ = r["force"]
            said = (f"{tie['line']} tied to the {tie['to']} {tie['at_m']:.2f} m along it: {did}" + (f" ({tie['line']} itself {_pct(r['own'])}, where it was {_pct(r['own_before'])})" if r.get("own") is not None else "")
                    + (f"; the tie is pulled at most {_sig(f_['pulled_kn'])} kN, pushed {_sig(f_['pushed_kn'])} kN and sheared {_sig(f_['sheared_kn'])} kN" if f_ else ""))
        else:
            secs = {l: f"{round(w * 1000):d}x{round(d * 1000):d}" for l, (w, d) in r["sections"].items()}
            now = {l: next(f"{round(bm[3] * 1000):d}x{round(bm[4] * 1000):d}" for bm in frame.beams if bm[5] == l) for l in secs}
            commands = [f"python -m bower.table reshape {where} {l} --section={sec}" for l, sec in secs.items()]
            move = {"do": "reshape", "command": commands[0], **({"commands": commands} if len(commands) > 1 else {}),
                    "words": "; ".join(f"{l} from {mm_by(now[l])} to {mm_by(secs[l])}" for l in secs) + ": " + "; ".join(commands)}
            own = (f" ({_and(list(secs)) if len(secs) <= 3 else 'those timbers'} {'itself' if len(secs) == 1 else 'themselves'} at most {_pct(r['own'])}, where {'it was' if len(secs) == 1 else 'they were'} {_pct(r['own_before'])})"
                   if r.get("own") is not None else "")
            same = len(set(secs.values())) == 1
            made = (f"{_and(list(secs))} made {mm_by(next(iter(secs.values())))}" if same and len(secs) <= 3 else
                    _and([f"{l} made {mm_by(v)}" for l, v in secs.items()]) if len(secs) <= 3 else f"{len(secs)} timbers, each half as deep or as wide again ({_and(list(secs)[:3])} among them)")
            said = f"{made}: {did}{own}"
            if r.get("breaks"):  # said first: it cures this, and makes a new no of the maker's
                said = (f"cures this but makes a new no, since {_and([b_['of'] for b_ in r['breaks']])} would then bend tighter than any lamellae allow (the maker's rule, tried on a copy): " + said)
        move["would"] = _would(r["base"], r["move"], r["base_hz"], r["hz"])
        move["would"].update(against=f"the wind from the {COMPASS[k]}, as a sheet", share_before=None if r["base_share"] is None else round(r["base_share"], 4),
                             share_after=None if r["share"] is None else round(r["share"], 4),
                             **({"tie_kn": {k: round(v, 4) for k, v in r["force"].items()}} if r.get("force") else {}),
                             **({"breaks": list(r["breaks"])} if r.get("breaks") else {}))
        move["words"] = f"{said[0].upper() + said[1:]}. " + move["words"]
        out.append({"move": move, "said": said})
    return out, {"feet": len(open_feet), "joins": tried_joins, "joins_untried": untried, "sections": tried_sections, "ties": tried_ties, "measurable": len(doing), "left_out": left_out,
                 "barred": sorted(barred_near), "bent_line": bent["line"] if bent else None}


# --- containers of wet soil hung on it ---------------------------------------------------------

CONTAINERS = "standing.containers"
ASKS_CONTAINERS = "What does each container of wet soil do to what carries it?"
CONTAINER_FIGURES = {"soil": ("soil.wet_density_kg_m3", 1600.0), "empty": ("container.empty_kg_per_l", 0.1)}  # the book's figure, and this tool's own guess where the book has none
SIDES = {"width+": ("width", 1), "width-": ("width", -1), "depth+": ("depth", 1), "depth-": ("depth", -1)}
CONTAINER_WORDS = ("Saturated growing media vary widely in weight: the maker of the container says what it holds wet. It hangs at its station off the centre line, half the timber's "
                   "section and half the container's depth out on the face it is on, so it bends and twists the timber.")


def _container_figure(book: Book | None, key: str) -> tuple[float, str]:
    name, guess = CONTAINER_FIGURES[key]
    if book is not None and name in book:
        f = book.get(name)
        return float(f.value), f"{f.status}, the book's {name}"
    return guess, f"guess, this tool's own: the book has no {name}"


def _phase_order(s: Structure) -> list:
    got = [p.get("id") for p in sorted((p for p in s.phases if isinstance(p, dict) and isinstance(p.get("year"), int)), key=lambda p: p["year"])]
    return got or list(vars(s).get("_order") or [])


def containers_of(s: Structure, book: Book | None = None) -> list:
    """Each container hung on a timber: {"id", "line", "at_m", "side", "volume_l", "size_mm", "weight_n", "arm", "arm_m", "face_m2", "years": phase ids it is carried in or None (always), "kept"}.
    One on a block loads nothing of ours and is left out."""
    raw = getattr(s, "containers", None)
    if raw is None:
        raw = (getattr(s, "kept", None) or {}).get("top", {}).get("containers") or []
    lines = {m.id: m for m in s.lines}
    soil, _ = _container_figure(book or _BOOK_CACHE(), "soil")
    empty, _ = _container_figure(book or _BOOK_CACHE(), "empty")
    order = _phase_order(s)
    out = []
    for c in raw:
        on = c.get("on") if isinstance(c, dict) else None
        if not isinstance(on, dict) or on.get("line") not in lines or not isinstance(on.get("at_m"), (int, float)):
            continue
        m = lines[on["line"]]
        at = min(max(float(on["at_m"]), 0.0), m.path.length)
        st = m.path.station_at(at)
        side = on.get("side") if on.get("side") in SIDES else "width+"
        axis, sign = SIDES[side]
        normal = np.asarray(st.width_axis if axis == "width" else st.depth_axis, dtype=float) * sign
        size = [float(v) / 1000 for v in (c.get("size_mm") or [300, 300, 300])][:3] + [0.3] * max(0, 3 - len(c.get("size_mm") or []))
        arm_m = (m.width if axis == "width" else m.depth) / 2 + size[1] / 2
        volume = float(c.get("volume_l") or 0.0)
        weight = (volume / 1000 * soil + volume * empty) * 9.81
        if c.get("until"):
            took = "until its phase says"
        elif c.get("until_bond"):
            took = "for good: its bond has no year yet, so it is taken to stay"
        else:
            took = "for good"
        start = order.index(c["from"]) if c.get("from") in order else 0
        stop = order.index(c["until"]) if c.get("until") in order else len(order)
        years = order[start:stop] if order else None
        out.append({"id": str(c.get("id") or f"C{len(out) + 1}"), "line": m.id, "at_m": at, "side": side, "volume_l": volume, "size_m": size, "weight_n": weight,
                    "arm": normal * arm_m, "arm_m": arm_m, "face_m2": size[0] * size[2], "years": years, "took": took,
                    "given": {k: c.get(k) for k in ("size_mm", "from", "until", "until_bond", "why") if c.get(k) is not None}, "first_phase": order[0] if order else None})
    return out


_BOOKS = {}


def _BOOK_CACHE():
    """The book at BOOK_PATH, read once (None where there is none: this tool's own guesses)."""
    key = str(BOOK_PATH)
    if key not in _BOOKS:
        try:
            _BOOKS[key] = read_book(BOOK_PATH)
        except Exception:  # noqa: BLE001
            _BOOKS[key] = None
    return _BOOKS[key]


def containers_now(s: Structure) -> list:
    """The containers hung on it in the years it is asked in (`_phases`, set by the year by year bounds), less any asked without (`_without`); with no years given, every one, as in its years at once."""
    asked = vars(s).get("_phases")
    without = set(vars(s).get("_without") or ())
    return [c for c in containers_of(s) if c["id"] not in without and (asked is None or c["years"] is None or set(asked) & set(c["years"]))]


def with_years(s: Structure, phases=None, without=()) -> Structure:
    """The same structure, asked in these years only (None: every container at once), and without these containers."""
    import copy

    out = copy.copy(s)
    out.__dict__["_phases"] = list(phases) if phases is not None else None
    out.__dict__["_without"] = list(without)
    return out


def _carried_words(c: dict, names: dict) -> str:
    if c["years"] is None:
        return "always (no phases)"
    if not c["years"]:
        return "in no year"
    g = c.get("given", {})
    first = c.get("first_phase")
    on = f"from {names.get(g['from'], g['from'])}" if g.get("from") and g["from"] != first else "from the start"  # as the table and the plants say it: the year it goes on, the year it comes off
    if g.get("until"):
        return f"{on}, off at {names.get(g['until'], g['until'])}"
    if g.get("until_bond"):
        return f"{on}, until {g['until_bond']} joins it ({c['took']})"
    return f"{on}, for good"


def _line_bound(frame: Frame, built: dict, mat: dict, stiff: bool, held: dict, line: str):
    """Its own weight in one bound: None where it falls, else (the most its line moves, the most its line is bent, the most anything is bent)."""
    red = reduce(frame, built, stiff, held)
    q = quick(frame, built, red["Kr"], (red["Tf"].T @ built["loads"][0][0])[:, None], red["Tf"], red["lines_of"])
    if not q["stands"]:
        return None
    u = q["shifts"]
    share = _bent(built, u, 0, mat).max(axis=1)
    mine = [i for i, l in enumerate(frame.node_line) if l == line]
    beams = [b for b, bm in enumerate(frame.beams) if bm[5] == line]
    return float(np.linalg.norm(u[mine, :3], axis=1).max()), float(share[beams].max()), float(share.max())


def containers(s: Structure, meetings, book: Book, folder: str | None = None, stated_open: bool = False) -> tuple[list, list]:
    """standing.containers: for each container, in the first year it is carried, its timber with it and without it, in both bounds (as stated where stated); the worst leads."""
    hung = containers_of(s, book)
    if not hung:
        return [], []
    soil, s_said = _container_figure(book, "soil")
    empty, e_said = _container_figure(book, "empty")
    rests = [book.get(f) for f in FIGURES] + [book.get(CONTAINER_FIGURES[k][0]) for k in CONTAINER_FIGURES if CONTAINER_FIGURES[k][0] in book]
    more = [f"Its weight: its volume of wet soil at {soil:g} kg/m3 ({s_said}) and the empty container at {empty:g} kg a litre ({e_said}). {CONTAINER_WORDS}",
            "Each is asked in the first year it is carried, on the timber there that year, with every container carried then; and again without it. "
            "The timber, wind and people checks take every container on at once, as in its years; the year by year bounds take each only in its years.",
            "As a sheet the wind also catches each container's broad face, whichever way it blows (a ceiling)."]
    head = {"id": CONTAINERS, "asks": ASKS_CONTAINERS, "book": book.name, "more": more}
    mat = material(book)
    names = {p.get("id"): p.get("name") or p.get("id") for p in s.phases if isinstance(p, dict)}
    spans = stretches(s)
    rows = []
    for c in hung:
        if c["years"] == []:
            continue
        pid = c["years"][0] if c["years"] else None
        base = s if spans is None or pid is None else in_phase(s, structure.lines_in(s, pid))
        if c["line"] not in {m.id for m in base.lines}:
            continue
        met = meetings if spans is None or pid is None else meetings_in(meetings, {m.id for m in base.lines})
        got = {}
        for key, here in (("with", with_years(base, [pid] if pid else None)), ("without", with_years(base, [pid] if pid else None, [c["id"]]))):
            frame, along = frame_of(here, met, (), {c["line"]: [c["at_m"]]})
            built = assemble(frame, mat)
            bounds = {"stated": (True, "fixed")} if _all_stated(frame) else PEOPLE_BOUNDS
            got[key] = {b: _line_bound(frame, built, mat, stiff, held_feet(frame, feet), c["line"]) for b, (stiff, feet) in bounds.items()}
            if key == "with":
                got["frame"], got["built"] = frame, built
        rows.append({"c": c, "pid": pid, **got})
    if not rows:
        return [head], []

    def share(r, key, b):
        v = r[key].get(b)
        return None if v is None else v[1]

    first = next(iter(rows[0]["with"]))
    rows.sort(key=lambda r: -(share(r, "with", first) or math.inf))
    notes = []
    for r in rows:
        c = r["c"]
        bounds = list(r["with"])
        top = r["with"][bounds[0]]
        low = r["with"].get("worst", top)
        if top is None:
            says = "no" if r["without"][bounds[0]] is not None else "unknown"
        elif top[1] >= 1.0:
            says = "no"
        elif low is None or low[1] >= 1.0:
            says = "unknown"
        else:
            says = "fine"
        echo = stated_open and low is None and top is not None
        bits = []
        for b in bounds:
            w, wo = r["with"][b], r["without"][b]
            words = PEOPLE_BOUND_WORDS[b]
            if w is None:
                bits.append(f"{words}, it falls" + (" with it and without it" if wo is None else " with it, and stands without it"))
            else:
                bits.append(f"{words}, {c['line']} with it is bent to {_pct(w[1])} of what it can take in bending and moves at most {_mm(w[0])}"
                            + (f", where without it {_pct(wo[1])} and {_mm(wo[0])}" if wo else ", where without it it falls"))
        text = (f"{c['id']}, {c['volume_l']:g} litres of wet soil on {c['line']} at {c['at_m']:.2f} m ({c['side']} face), weighs {_sig(c['weight_n'] / 1000)} kN, hung {c['arm_m'] * 1000:.0f} mm off the centre line "
                f"(it turns the timber by {_sig(c['weight_n'] * c['arm_m'] / 1000)} kNm); carried {_carried_words(c, names)}. With it and without it: " + "; ".join(bits) + "."
                + (f" At worst it falls with its joints as pins, which waits on stating them ({STATING})." if echo else ""))
        moves, tried = ([], {"tried": 0}) if says == "fine" else _container_offers(s, meetings, book, r, folder)  # a measure offers nothing: there is nothing to cure
        if moves:
            text += " What would help most, best first: " + "; ".join(m["said"] for m in moves) + "."
        figures = {"weight_kn": round(c["weight_n"] / 1000, 4), "arm_m": round(c["arm_m"], 4), "years": c["years"], "took": c["took"], "line": c["line"], "at_m": c["at_m"],
                   "bounds": {b: {"with": None if r["with"][b] is None else {"move_m": round(r["with"][b][0], 6), "share": round(r["with"][b][1], 4)},
                                  "without": None if r["without"][b] is None else {"move_m": round(r["without"][b][0], 6), "share": round(r["without"][b][1], 4)}} for b in bounds},
                   "tried": tried,
                   "weighed": [_weighed(c["line"], f"bent, as a share of its characteristic strength, with {c['id']} hung on it, {PEOPLE_BOUND_WORDS[b]}", r["with"][b][1], 1.0, "share")
                               for b in bounds if r["with"][b] is not None]}
        n = N.note(CONTAINERS, [c["id"], c["line"]], says, text, figures, rests, [m["move"] for m in moves])
        if says == "fine":
            n["measure"], n["waits_on"] = True, None
        else:
            n["waits_on"] = "designer" if moves else "engineer"
            n["short"] = "a container may break what carries it" if says == "no" else "a container's timber may break at worst"
        if echo:
            n["echo_of"] = STATING
        if r["pid"]:
            n["phase"] = r["pid"]
        notes.append(n)
    return [head], notes


def _container_offers(s: Structure, meetings, book: Book, r: dict, folder) -> tuple[list, dict]:
    """For one container, tried with every joint and foot not stated held fully: a station nearer a foot or a joint, the other face, a tie, a deeper section. Best first by how hard its timber is then bent."""
    mat = material(book)
    c, pid = r["c"], r["pid"]
    where = folder or "<working folder>"
    frame = r["frame"]
    base = r["with"].get("best") or r["with"].get("stated")
    if base is None:
        return [], {"tried": 0}
    spans = stretches(s)
    timber = s if spans is None or pid is None else in_phase(s, structure.lines_in(s, pid))
    raw = [dict(x) for x in (getattr(s, "containers", None) or (s.kept or {}).get("top", {}).get("containers") or [])]

    def tried(change, extra=None, tweak=None):
        here = with_years(timber, [pid] if pid else None)
        mine = [dict(x, on=dict(x["on"])) if isinstance(x, dict) and x.get("id") == c["id"] else x for x in raw]
        for x in mine:
            if isinstance(x, dict) and x.get("id") == c["id"]:
                change(x)
        here.__dict__["containers"] = mine
        if "kept" in vars(here) and here.kept:
            here.kept = dict(here.kept, top=dict(here.kept.get("top", {}), containers=mine))
        line = next(x for x in mine if isinstance(x, dict) and x.get("id") == c["id"])["on"]["line"]
        fr, along = frame_of(here, meetings if spans is None else meetings_in(meetings, {m.id for m in timber.lines}), (), extra or {})
        if tweak:
            tweak(fr, along)
        bl = assemble(fr, mat)
        stiff, feet = (True, "fixed")
        return _line_bound(fr, bl, mat, stiff, held_feet(fr, feet), c["line"])

    results = []
    m = next(x for x in s.lines if x.id == c["line"])
    stations = sorted({frame.node_at[i] for pr in frame.joints for i in pr if frame.node_line[i] == c["line"]}
                      | {frame.node_at[i] for i in frame.feet if frame.node_line[i] == c["line"]})
    near = sorted((st for st in stations if abs(st - c["at_m"]) > 0.05), key=lambda st: abs(st - c["at_m"]))[:1]
    for st in near:
        at = round(min(max(st + (0.15 if st < m.path.length / 2 else -0.15), 0.0), m.path.length), 3)  # beside the joint or foot, not on it
        got = tried(lambda x, at=at: x["on"].__setitem__("at_m", at))
        if got:
            results.append({"kind": "station", "at_m": at, "got": got})
    other = {"width+": "width-", "width-": "width+", "depth+": "depth-", "depth-": "depth+"}[c["side"]]
    got = tried(lambda x: x["on"].__setitem__("side", other))
    if got:
        results.append({"kind": "face", "side": other, "got": got})
    blocks = tie_blocks(s)  # never one nothing of ours may be fixed to
    if blocks:
        X = np.asarray(m.path.station_at(c["at_m"]).point, dtype=float)
        (point, gap), to = min(((block_nearest(s, b_, X), b_["id"]) for b_ in blocks), key=lambda q: (q[0][1], q[1]))
        if gap <= TIE_REACH_M:
            used = {t_["id"] for t_ in block_ties(s)}
            tid = free_id(s, "T", used)
            tie = {"id": tid, "line": c["line"], "at_m": c["at_m"], "to": to, "point": point, "holds": "pin"}

            def tie_on(fr, along, tie=tie):
                fr.held_to[min(along[c["line"]], key=lambda pi: abs(pi[0] - c["at_m"]))[1]] = tie
            got = tried(lambda x: None, {c["line"]: [c["at_m"]]}, tie_on)
            if got:
                results.append({"kind": "tie", "tie": tie, "gap": gap, "got": got})
    first = next(bm for bm in frame.beams if bm[5] == c["line"])
    w, d = _section_tries(first[3], first[4])[0]

    def deeper(fr, along):
        fr.beams = [(bm[0], bm[1], bm[2], w, d, bm[5], bm[6]) if bm[5] == c["line"] else bm for bm in fr.beams]
    got = None if section_clashes(s, {c["line"]: (w, d)}) or section_breaks(s, {c["line"]: (w, d)}) else tried(lambda x: None, None, deeper)  # one that puts timbers into each other, or makes a new no of the maker's, is no cure
    if got:
        results.append({"kind": "section", "w": w, "d": d, "got": got})
    def cut(q):
        return max(1 - q["got"][1] / base[1] if base[1] else 0.0, 1 - q["got"][0] / base[0] if base[0] else 0.0)

    results = [q for q in results if cut(q) >= MEASURABLE and (not base[1] or q["got"][1] <= base[1] or q["got"][1] < 1.0)]  # what does nothing measurable, or bends it harder past its strength, is not offered
    results.sort(key=lambda q: (round(q["got"][1], 4), round(q["got"][0], 6), q["kind"]))
    out = []
    g = c.get("given", {})
    keep = f" --volume={c['volume_l']:g}" + (f" --size={'x'.join(f'{v:g}' for v in g['size_mm'])}" if g.get("size_mm") else "") + "".join(
        f" --{k.replace('_', '-')}={g[k]}" for k in ("from", "until", "until_bond") if g.get(k))  # the move given again changes it: all it was, but where it hangs
    for q in results:
        did = _then_words(c["line"], q["got"][1], base[1], q["got"][0], base[0])
        if q["kind"] == "station":
            command = f"python -m bower.table container {where} {c['id']} {c['line']}@{q['at_m']:.2f} --side={c['side']}{keep}"
            said, move = f"{c['id']} moved to {q['at_m']:.2f} m along {c['line']}, beside a joint or foot: {did}", {"do": "container", "command": command}
        elif q["kind"] == "face":
            command = f"python -m bower.table container {where} {c['id']} {c['line']}@{c['at_m']:.2f} --side={q['side']}{keep}"
            said, move = f"{c['id']} on the {q['side']} face: {did}", {"do": "container", "command": command}
        elif q["kind"] == "tie":
            tie = q["tie"]
            command = f"python -m bower.table tie {where} {tie['id']} {tie['line']}@{tie['at_m']:.2f} --to={tie['to']}"
            said, move = f"{c['line']} tied to the {tie['to']} at {c['id']}: {did}", {"do": "tie", "command": command}
        else:
            sec = f"{round(q['w'] * 1000):d}x{round(q['d'] * 1000):d}"  # the command's form
            command = f"python -m bower.table reshape {where} {c['line']} --section={sec}"
            said, move = f"{c['line']} made {_section_mm(q['w'], q['d'])}, where it is {_section_mm(first[3], first[4])}: {did}", {"do": "reshape", "command": command}
        move["words"] = f"{said[0].upper() + said[1:]}. {command}"
        move["would"] = dict(_would(base[0], q["got"][0], None, None), against=f"{c['id']} hung on {c['line']}", share_before=round(base[1], 4), share_after=round(q["got"][1], 4))
        out.append({"move": move, "said": said})
    return out, {"tried": len(results)}


# --- what people do to it -------------------------------------------------------------------

PEOPLE = "standing.people"
ASKS_PEOPLE = "If someone hangs from it or leans on it, does it hold?"
PEOPLE_FIGURES = {"weight": ("people.weight_kn", 1.0), "reach": ("people.reach_m", 2.3), "push": ("people.push_kn", 0.5)}  # the book's figure, and this tool's own guess where the book has none
PEOPLE_STEP_M = 0.5  # stations a person is tried at, about this far apart along each timber: a choice of this tool's own
LEAN_BAND_M = (0.8, 1.4)  # how high above the ground a person leans or pushes on a timber: a choice of this tool's own
PEOPLE_KINDS = ("hung", "leaned")
PEOPLE_KIND_WORDS = {"hung": "hung from", "leaned": "leaned on"}
PEOPLE_WORDS = ("Not judged: anything that can be climbed brings what is above it within reach; cables are left out, so a person pulling on a cable is not here; "
                "one person, still: no crowd, no swinging or dropping on to it (no dynamics); an engineer sets the real loads.")
PEOPLE_BOUNDS = {"best": (True, "fixed"), "worst": (False, "pinned")}
PEOPLE_BOUND_WORDS = {"best": "at best (every joint and foot not stated held fully)", "worst": "at worst (every joint and foot not stated a pin)",
                      "stated": "as stated (every joint and foot states how it holds)"}


def _people_figure(book: Book, key: str) -> tuple[float, str]:
    """A person figure, in kN or m, and its standing in words: the book's, or this tool's own guess where the book has none."""
    name, guess = PEOPLE_FIGURES[key]
    if name in book:
        f = book.get(name)
        return float(f.value), f"{f.status}, the book's {name}"
    return guess, f"guess, this tool's own: the book has no {name}"


def _level_square(tangent) -> list:
    """The level directions square to a timber: two each way, or, where it stands upright, each way along x and along y."""
    t = np.asarray(tangent, dtype=float)
    h = np.cross(t, [0.0, 0.0, 1.0])
    if np.linalg.norm(h) < 0.2:  # within about 12 degrees of upright: every level way is square to it
        return [np.array(v, float) for v in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0))]
    h = h / np.linalg.norm(h)
    return [h, -h]


def people_stations(s: Structure, book: Book) -> list:
    """Where a person is tried: [{"kind", "line", "at_m", "up_m", "force_n"}], every timber about every PEOPLE_STEP_M, hung from where it is within reach and leaned on in the band."""
    weight, _ = _people_figure(book, "weight")
    reach, _ = _people_figure(book, "reach")
    push, _ = _people_figure(book, "push")
    level = s.site.get("ground", {}).get("level_m", 0.0) if isinstance(s.site, dict) else 0.0
    out = []
    for m in s.lines:
        L = m.path.length
        n = max(1, int(round(L / PEOPLE_STEP_M)))
        for k in range(n + 1):
            at = round(L * k / n, 4)
            st = m.path.station_at(at)
            up = float(st.point[2]) - level
            if 0.0 <= up <= reach:
                out.append({"kind": "hung", "line": m.id, "at_m": at, "up_m": round(up, 3), "force_n": [0.0, 0.0, -weight * 1000.0]})
            if LEAN_BAND_M[0] <= up <= LEAN_BAND_M[1]:
                for way in _level_square(st.tangent):
                    out.append({"kind": "leaned", "line": m.id, "at_m": at, "up_m": round(up, 3), "force_n": [float(c) for c in way * push * 1000.0], "way": _compass(*way[:2])})
    return out


def _people_solve(frame: Frame, built: dict, mat: dict, stiff: bool, held: dict, F: np.ndarray):
    """Its own weight and each person load (columns of F, full freedoms) on one factorisation: None where it falls under its own weight, else (shifts under its weight, [each person's own shifts])."""
    red = reduce(frame, built, stiff, held)
    Fr = red["Tf"].T @ np.column_stack([built["loads"][0][0], F])
    q = quick(frame, built, red["Kr"], Fr, red["Tf"], red["lines_of"])
    if not q["stands"]:
        return None
    return q["shifts"], q.get("more", [])


def _person_case(frame: Frame, built: dict, mat: dict, u0, up, col) -> dict:
    """What one person does: how far it moves (their share alone), and the piece bent most with its own weight, as a share of the strength."""
    share = _bent(built, u0 + up, 0, mat)
    b, e = (int(x) for x in np.unravel_index(int(np.argmax(share)), share.shape))
    move = np.linalg.norm(up[:, :3], axis=1)
    k = int(np.argmax(move))
    return {**col, "share": float(share[b, e]), "bent_line": frame.beams[b][5], "bent_at_m": round(frame.node_at[frame.beams[b][e]], 3),
            "move_m": float(move[k]), "moves_line": frame.node_line[k], "moves_at_m": round(frame.node_at[k], 3)}


def _people_frame(s: Structure, meetings, stations: list, extra: dict | None = None):
    """The frame with a point at every station (and at `extra`, line -> distances), assembled later."""
    places = {}
    for c in stations:
        places.setdefault(c["line"], []).append(c["at_m"])
    for line, ats in (extra or {}).items():
        places.setdefault(line, []).extend(ats)
    frame, along = frame_of(s, meetings, (), places)
    frame.push_share = None
    return frame, along


def _people_loads(frame: Frame, along: dict, n: int, stations: list) -> np.ndarray:
    F = np.zeros((6 * n, len(stations)))
    for j, c in enumerate(stations):
        i = min(along[c["line"]], key=lambda pi: abs(pi[0] - c["at_m"]))[1]
        F[6 * i:6 * i + 3, j] = c["force_n"]
    return F


def people_worst(s: Structure, meetings, book: Book, stations: list | None = None) -> dict:
    """For each bound (best and worst, or as stated where everything states how it holds): whether it stands under its own weight, and the worst hung and worst leaned case.
    Also, for the best bound: what each foot and tie is given by a person at most. Gives {"bounds": {...}, "feet": {...}, "ties": {...}, "frame", "built", "along", "stations"}."""
    stations = people_stations(s, book) if stations is None else stations
    mat = material(book)
    frame, along = _people_frame(s, meetings, stations)
    built = assemble(frame, mat)
    F = _people_loads(frame, along, built["n"], stations)
    bounds = {"stated": (True, "fixed")} if _all_stated(frame) else PEOPLE_BOUNDS
    out = {"bounds": {}, "feet": {}, "ties": {}, "frame": frame, "built": built, "along": along, "stations": stations, "F": F}
    for name, (stiff, feet) in bounds.items():
        got = _people_solve(frame, built, mat, stiff, held_feet(frame, feet), F) if stations else None
        if stations and got is None:
            out["bounds"][name] = {"falls": True}
            continue
        r = {"falls": False}
        if got is not None:
            u0, more = got
            cases = [_person_case(frame, built, mat, u0, up, c) for up, c in zip(more, stations)]
            line_of = np.asarray([bm[5] for bm in frame.beams])
            for kind in PEOPLE_KINDS:
                mine = [(c, up) for c, up in zip(cases, more) if c["kind"] == kind]
                r[kind] = max((c for c, _ in mine), key=lambda c: (c["share"], c["move_m"])) if mine else None
                if mine:  # the most any one person of this kind bends each timber: a figure per timber, named the same before and after a move
                    most = np.max(np.stack([_bent(built, u0 + up, 0, mat).max(axis=1) for _, up in mine]), axis=0)
                    r.setdefault("per_line", {})[kind] = {l: float(most[line_of == l].max()) for l in sorted(set(line_of.tolist()))}
            if name != "worst":  # what a person gives each foot and tie, every joint stiff and every foot held fully
                U = np.column_stack([up.ravel() for up in more])
                RR = built["K"] @ U - F
                X = np.asarray(frame.points)
                for i in frame.feet:
                    rows = RR[6 * i:6 * i + 6]
                    ident, short = _foot_name(s, frame, i)
                    out["feet"][ident] = {"short": short, "pulled_up_kn": round(max(float((-rows[2]).max()), 0.0) / 1000, 4), "pushed_down_kn": round(max(float(rows[2].max()), 0.0) / 1000, 4),
                                          "side_kn": round(float(np.hypot(rows[0], rows[1]).max()) / 1000, 4), "turned_knm": round(float(np.linalg.norm(rows[3:6], axis=0).max()) / 1000, 4)}
                for i, tie in frame.held_to.items():
                    forces = [_tie_force(tie, X[i], RR[6 * i:6 * i + 3, j]) for j in range(RR.shape[1])]
                    out["ties"][tie["id"]] = {k: round(max(f[k] for f in forces), 4) for k in ("pulled_kn", "pushed_kn", "sheared_kn")}
        out["bounds"][name] = r
    return out


def _people_case_words(c: dict) -> str:
    what = f"{c['line']} {PEOPLE_KIND_WORDS[c['kind']]} at {c['at_m']:.2f} m ({c['up_m']:.2f} m up{', pushed ' + c['way'] if c.get('way') else ''})"
    return (f"{what}: it moves {_mm(c['move_m'])} ({c['moves_line']}, {c['moves_at_m']:.2f} m along), and {c['bent_line']} is bent to {_pct(c['share'])} of the characteristic strength "
            f"{c['bent_at_m']:.2f} m along it")


def people(s: Structure, meetings, book: Book, folder: str | None = None, stated_open: bool = False) -> tuple[list, list]:
    """standing.people: one person hung from every timber within reach, and one leaning on every timber in the band, each alone, on the last year's timber; the worst said in each bound, with what would help."""
    if not s.lines:
        return [], []
    weight, w_said = _people_figure(book, "weight")
    reach, r_said = _people_figure(book, "reach")
    push, p_said = _people_figure(book, "push")
    rests = [book.get(f) for f in FIGURES] + [book.get(PEOPLE_FIGURES[k][0]) for k in PEOPLE_FIGURES if PEOPLE_FIGURES[k][0] in book]
    loads_words = (f"One person's weight, {weight:g} kN ({w_said}), hung at each station within reach ({reach:g} m above the ground, {r_said}), each alone; "
                   f"a level push of {push:g} kN ({p_said}) at each station {LEAN_BAND_M[0]:g} to {LEAN_BAND_M[1]:g} m up (a band of this tool's own), each way square to the timber, each alone; "
                   f"stations about every {PEOPLE_STEP_M:g} m (this tool's own).")
    more = [loads_words, "Each with its own weight, on the last year's timber alone: living wood carries nothing here. Its own weight and every person are solved on one factorisation of each bound.",
            "What a person gives each foot and tie is said with every joint stiff and every foot held fully.", PEOPLE_WORDS]
    head = {"id": PEOPLE, "asks": ASKS_PEOPLE, "book": book.name, "more": more}
    spans = stretches(s)
    here, met = (s, meetings) if spans is None else (in_phase(s, spans[-1][1]), meetings_in(meetings, spans[-1][1]))
    phases = sorted((p for p in s.phases if isinstance(p, dict) and isinstance(p.get("year"), int)), key=lambda p: p["year"])
    pid = phases[-1]["id"] if phases else None
    got = people_worst(here, met, book)
    if not got["stations"]:
        n = N.note(PEOPLE, [], "fine", f"No timber is within reach ({reach:g} m above the ground) or in the band a person leans on, so no one is hung from it or leans on it here. {PEOPLE_WORDS}", {"stations": 0}, rests)
        return [head], [n | {"measure": True, "waits_on": None}]
    B = got["bounds"]
    names = list(B)
    first = names[0]
    if B[first]["falls"]:
        n = N.note(PEOPLE, [], "fine", f"Not asked: under its own weight alone it does not stand {PEOPLE_BOUND_WORDS[first]} (standing.timber says so). {PEOPLE_WORDS}", {"stations": len(got["stations"])}, rests)
        return [head], [n | {"measure": True, "waits_on": None}]

    def worst_of(name):
        r = B[name]
        return None if r["falls"] else max((r[k] for k in PEOPLE_KINDS if r.get(k)), key=lambda c: c["share"])

    top = worst_of(first)
    low = worst_of("worst") if "worst" in B else top
    if top["share"] >= 1.0:
        says = "no"
    elif low is None or low["share"] >= 1.0:
        says = "unknown"
    else:
        says = "fine"
    sentences = []
    echo = stated_open and low is None  # the worse bound falls for want of stating its joints: said once, in standing.stated
    lead = {"no": f"Even {PEOPLE_BOUND_WORDS[first]}, one person bends it past its strength: no. ",
            "unknown": (f"At best it holds one person; at worst it falls with its joints as pins, which waits on stating them ({STATING}). " if echo else
                        "At best it holds one person, and at worst it falls already under its own weight: the bounds straddle it, so it is not known. " if low is None else
                        f"One person bends it to {_pct(top['share'])} of the strength at best and {_pct(low['share'])} at worst: the bounds straddle the strength, so it is not known. "),
            "fine": ""}[says]
    for kind in PEOPLE_KINDS:
        bits = []
        for name in names:
            r = B[name]
            if r["falls"]:
                if not echo:
                    bits.append(f"{PEOPLE_BOUND_WORDS[name]}, it falls under its own weight already")
            elif r.get(kind):
                bits.append(f"{PEOPLE_BOUND_WORDS[name]}, the worst is {_people_case_words(r[kind])}")
        if bits:
            sentences.append(f"{'Someone hanging from it' if kind == 'hung' else 'Someone leaning on it'}: " + "; ".join(bits) + ".")
        else:
            sentences.append("No timber is within reach to hang from." if kind == "hung" else f"No timber is {LEAN_BAND_M[0]:g} to {LEAN_BAND_M[1]:g} m up to lean on.")
    sentences[0] = lead + sentences[0]
    if counted_words(got["frame"]):
        sentences.append(f"Bounded so: {counted_words(got['frame'])}.")
    sentences.append(loads_words)
    feet, ties = got["feet"], got["ties"]
    if feet:
        up = max(feet, key=lambda f: feet[f]["pulled_up_kn"])
        turn = max(feet, key=lambda f: feet[f]["turned_knm"])
        sentences.append(f"A person gives a foot at most: {feet[up]['short']} pulled up {_sig(feet[up]['pulled_up_kn'])} kN, {feet[turn]['short']} turned {_sig(feet[turn]['turned_knm'])} kNm (every joint stiff, every foot held fully).")
    if ties:
        tw = max(ties, key=lambda t_: max(ties[t_].values()))
        sentences.append(f"And a tie at most: {tw} pulled {_sig(ties[tw]['pulled_kn'])} kN, pushed {_sig(ties[tw]['pushed_kn'])} kN, sheared {_sig(ties[tw]['sheared_kn'])} kN, the block taken as rigid and able to hold it.")
    moves, tried = ([], {}) if says == "fine" or low is None and top["share"] < 1.0 else _people_offers(here, met, book, got, top, folder)
    # a measure offers nothing; nor does a note that holds a person at best and is unknown only because at worst it falls under its own weight: that cure is the timber's (stating its joints or feet), said there
    if moves:
        sentences.append(f"What would help most against {top['line']} {PEOPLE_KIND_WORDS[top['kind']]} at {top['at_m']:.2f} m, best first: " + "; ".join(m["said"] for m in moves) + ".")
    sentences.append(PEOPLE_WORDS)

    def fig(c):
        return None if c is None else {k: (round(v, 6) if isinstance(v, float) else v) for k, v in c.items()}

    figures = {"weight_kn": weight, "reach_m": reach, "push_kn": push, "stations": len(got["stations"]), "phase": pid, "worst_kind": top["kind"],
               "bounds": {name: ({"falls": True} if B[name]["falls"] else {k: fig(B[name].get(k)) for k in PEOPLE_KINDS}) for name in names},
               "feet": {f: {k: v for k, v in d.items() if k != "short"} for f, d in feet.items()}, "ties": ties, "tried": tried,
               "weighed": [_weighed(l, f"bent, as a share of its characteristic strength, by one person {'hanging from any timber within reach' if kind == 'hung' else 'leaning on any timber'}, at the worst place for this one, {PEOPLE_BOUND_WORDS[name]}", v, 1.0, "share")
                           for name in names if not B[name]["falls"] for kind in PEOPLE_KINDS for l, v in (B[name].get("per_line") or {}).get(kind, {}).items()]}
    note = N.note(PEOPLE, [top["line"]], says, " ".join(sentences), figures, rests, [m["move"] for m in moves])
    if says == "fine":
        note["measure"], note["waits_on"] = True, None
    else:
        note["waits_on"] = "designer" if says == "no" and moves else "engineer"
    if echo:
        note["echo_of"] = STATING
    X = got["frame"].points[min(got["along"][top["line"]], key=lambda pi: abs(pi[0] - top["at_m"]))[1]]
    note["at"] = [round(float(c), 4) for c in X]
    if pid:
        note["phase"] = pid
    return [head], [note]


def _people_offers(s: Structure, meetings, book: Book, got: dict, top: dict, folder) -> tuple[list, dict]:
    """What would do most against the worst person, every joint stiff and every foot held fully: a deeper section for the piece it bends most, a tie to a block within reach,
    a join of an open meeting; each tried on that one person, ranked by how hard it is then bent."""
    mat = material(book)
    where = folder or "<working folder>"
    col = {k: top[k] for k in ("kind", "line", "at_m", "up_m", "force_n") if k in top}
    stations = got["stations"]
    base = (top["move_m"], top["share"])
    results = []

    def tried(fr, along):
        bl = assemble(fr, mat)
        F = _people_loads(fr, along, bl["n"], [col])
        r = _people_solve(fr, bl, mat, True, held_feet(fr, "fixed"), F)
        if r is None:
            return None
        u0, (up,) = r
        c = _person_case(fr, bl, mat, u0, up, col)
        return c, bl, up, F

    # a deeper or wider section for the piece bent most: the whole line
    line = top["bent_line"]
    first = next(bm for bm in got["frame"].beams if bm[5] == line)
    best = None
    for w, d in _section_tries(first[3], first[4]):
        if section_clashes(s, {line: (w, d)}) or section_breaks(s, {line: (w, d)}):  # it would put timbers into each other, or make a new no of the maker's: not offered here
            continue
        fr, along = _people_frame(s, meetings, [col])
        fr.beams = [(bm[0], bm[1], bm[2], w, d, bm[5], bm[6]) if bm[5] == line else bm for bm in fr.beams]
        r = tried(fr, along)
        if r and (best is None or r[0]["share"] < best["share"]):
            best = {"kind": "section", "share": r[0]["share"], "move": r[0]["move_m"], "w": w, "d": d, "line": line}
    if best:
        results.append(best)

    # a tie to a block within reach of the piece bent most, at three heights
    m = next(x for x in s.lines if x.id == line)
    L = m.path.length
    foot_at_end = any(isinstance(f, dict) and f.get("line") == line and f.get("end") != "start" for f in s.feet)
    used = {t_["id"] for t_ in block_ties(s)}
    blocks = tie_blocks(s)  # never one nothing of ours may be fixed to
    for share in TIE_HEIGHTS if blocks else ():
        at = round(L * (1 - share) if foot_at_end else L * share, 3)
        X = np.asarray(m.path.station_at(at).point, dtype=float)
        (point, gap), to = min(((block_nearest(s, b_, X), b_["id"]) for b_ in blocks), key=lambda r: (r[0][1], r[1]))
        if gap > TIE_REACH_M:
            continue
        tid = free_id(s, "T", used)
        tie = {"id": tid, "line": line, "at_m": at, "to": to, "point": point, "holds": "pin"}
        fr, along = _people_frame(s, meetings, [col], {line: [at]})
        i = min(along[line], key=lambda pi: abs(pi[0] - at))[1]
        fr.held_to[i] = tie
        r = tried(fr, along)
        if r:
            c, bl, up, F = r
            R = (bl["K"] @ up.ravel() - F[:, 0])[6 * i:6 * i + 3]
            results.append({"kind": "tie", "share": c["share"], "move": c["move_m"], "tie": tie, "gap": gap, "force": _tie_force(tie, fr.points[i], R)})

    # a join of an open meeting
    offers, open_, candidates = _join_candidates(s, meetings, folder, quick_offers=True)
    allowed = max(WIND_LEAST, WIND_BEAMS // max(len(got["frame"].beams), 1))
    joins = 0
    for mt, pairs in candidates[:allowed]:
        extra = {}
        for (la, a_), (lb, b_) in pairs:
            extra.setdefault(la, []).append(a_), extra.setdefault(lb, []).append(b_)
        fr, along = _people_frame(s, meetings, [col], extra)
        near = lambda ln, at: min(along[ln], key=lambda pi: abs(pi[0] - at))[1]  # noqa: E731
        fr.joints = fr.joints + [(near(la, a_), near(lb, b_)) for (la, a_), (lb, b_) in pairs]
        fr.joint_labels = fr.joint_labels + [f"the offered join {mt['id']}"] * len(pairs)
        r = tried(fr, along)
        joins += 1
        if r:
            results.append({"kind": "join", "share": r[0]["share"], "move": r[0]["move_m"], "m": mt})

    doing = [r for r in results if (r["kind"] in ("section", "tie") or (1 - r["share"] / base[1]) >= MEASURABLE) and (r["share"] <= base[1] or r["share"] < 1.0)]  # nothing that bends it harder past its strength
    doing.sort(key=lambda r: (round(r["share"], 3), r["kind"], str(r.get("line") or (r["tie"]["at_m"] if r.get("tie") else r["m"]["id"]))))
    out = []
    against = f"one person {PEOPLE_KIND_WORDS[top['kind']]} {top['line']} at {top['at_m']:.2f} m"
    for r in doing[:WIND_OFFERED + 2]:
        did = (f"the timber worked hardest is then bent to {_pct(r['share'])} of what it can take in bending, where it was {_pct(base[1])}, "
               f"and it moves at most {_mm(r['move'])} where it moved {_mm(base[0])}")
        if r["kind"] == "section":
            sec = f"{round(r['w'] * 1000):d}x{round(r['d'] * 1000):d}"  # the command's form
            command = f"python -m bower.table reshape {where} {r['line']} --section={sec}"
            move = {"do": "reshape", "command": command, "words": f"{r['line']} from {_section_mm(first[3], first[4])} to {_section_mm(r['w'], r['d'])}: {command}"}
            said = f"{r['line']} made {_section_mm(r['w'], r['d'])}: {did}"
        elif r["kind"] == "tie":
            tie = r["tie"]
            command = f"python -m bower.table tie {where} {tie['id']} {tie['line']}@{tie['at_m']:.2f} --to={tie['to']}"
            move = {"do": "tie", "command": command, "tie": tie["id"], "line": tie["line"], "at_m": tie["at_m"], "to": tie["to"],
                    "words": f"Tie {tie['line']} to the {tie['to']} at {tie['at_m']:.2f} m ({r['gap']:.2f} m from it; the {tie['to']} taken as rigid and able to hold it, which is not this tool's to say): {command}"}
            f_ = r["force"]
            said = f"{tie['line']} tied to the {tie['to']} {tie['at_m']:.2f} m along it: {did}; the tie is pulled at most {_sig(f_['pulled_kn'])} kN, pushed {_sig(f_['pushed_kn'])} kN and sheared {_sig(f_['sheared_kn'])} kN"
        else:
            move = dict(offers[r["m"]["id"]])
            move["at"] = r["m"]["at"]
            a_, b_ = (e["line"] for e in r["m"]["between"])
            said = f"{a_} joined to {b_} at {r['m']['between'][0]['at_m']:.2f} m along {a_}: {did}"
        move["would"] = _would(base[0], r["move"], None, None)
        move["would"].update(against=against, share_before=round(base[1], 4), share_after=round(r["share"], 4), **({"tie_kn": {k: round(v, 4) for k, v in r["force"].items()}} if r.get("force") else {}))
        move["words"] = f"{said[0].upper() + said[1:]}. " + move["words"]
        out.append({"move": move, "said": said})
    return out, {"sections": 2, "ties": sum(1 for r in results if r["kind"] == "tie"), "joins": joins, "joins_untried": max(0, len(candidates) - allowed), "measurable": len(doing)}


# --- the trees, year by year --------------------------------------------------------------

LIVING = "standing.living"
ASKS_LIVING = "How much could the trained trees add, year by year?"
HOPE_WORDS = "if every stem reaches its thickness and every join carries; nothing says they will"
TAKING_PART = "a reading between the two would be the trees taking part"


def _nearest_at(along: list, at: float) -> int:
    return min(along, key=lambda pi: abs(pi[0] - at))[1]


def first_frequency(solved: Solved, built: dict) -> float | None:
    """The lowest natural frequency (Hz) of a standing case, from lumped masses (shift-invert eigsh). None where nothing has mass."""
    return first_mode(solved, built, shape=False)[0]


def first_mode(solved: Solved, built: dict, shape: bool = True):
    """The lowest natural frequency (Hz) of a standing case and, with `shape`, how far each point moves in it (a share of the most): (None, None) where nothing has mass."""
    Kr, Tc, free = solved.reduced
    M = (Tc.T @ sp.diags(built["mass"]) @ Tc).tocsr()[free][:, free]
    if M.diagonal().sum() <= 0.0 or Kr.shape[0] < 3:
        return None, None
    k = min(Kr.shape[0] - 2, 6 + 2 * len(solved.loose_lines))
    # a fixed start and a tolerance of a ten-thousandth: ARPACK from a random start now and then took tens of seconds to settle
    how = {"k": k, "M": M.tocsc(), "sigma": -1.0, "which": "LM", "v0": np.ones(Kr.shape[0]), "tol": 1e-4, "maxiter": 400 * k}
    try:
        WORK["modes"] += 1
        WORK["largest"] = max(WORK["largest"], int(Kr.shape[0]))
        values, vectors = spla.eigsh(Kr.tocsc(), **how)
    except spla.ArpackNoConvergence as stuck:
        values, vectors = stuck.eigenvalues, stuck.eigenvectors
    if not shape:
        values = sorted(v for v in values if v > 1e-2)  # a spin in place has none: passed over
        return (math.sqrt(values[0]) / (2.0 * math.pi) if values else None), None
    good = [j for j in np.argsort(values) if values[j] > 1e-2]
    if not good:
        return None, None
    j = good[0]
    seen = None
    for jj in (g for g in good if values[g] <= values[j] * (1.0 + SAME_MODE) ** 2):  # modes as low as the first, within SAME_MODE (two like posts each swaying alone): any mix of them is the first, so each place is told the most it sees in any
        u = np.zeros(Tc.shape[1])
        u[free] = vectors[:, jj]
        moves = np.linalg.norm((Tc @ u).reshape(-1, 6)[:, :3], axis=1)
        moves = moves / (moves.max() or 1.0)
        seen = moves if seen is None else np.maximum(seen, moves)
    return math.sqrt(values[j]) / (2.0 * math.pi), seen


def green_figures(plants: dict, taxon: str) -> dict:
    """What the plants' voice says of a kind's green wood: stiffness (the low end, N/m2) and weight (kg/m3), each None where it does not say."""
    g = ((plants or {}).get("green_wood") or {}).get(taxon) or {}
    stiff = g.get("stiffness_mpa") if isinstance(g.get("stiffness_mpa"), dict) else None
    low = stiff.get("low") if stiff else None
    weight = g.get("weight_kg_m3")
    weight = weight.get("value") if isinstance(weight, dict) else weight
    why, more = str(g.get("why") or ""), " ".join(str(x) for x in g.get("more") or [])
    unread = "not read" in more or "not read" in why
    status = g.get("standing") if g.get("standing") in STATUSES else "guess"
    if unread or "branches" in why:
        status = "guess"  # measured on branches, or a source nobody opened: a guess for a trained stem
    return {"E": float(low) * 1e6 if isinstance(low, (int, float)) and low > 0 else None, "rho": float(weight) if isinstance(weight, (int, float)) and weight > 0 else None,
            "status": status, "source": (stiff or {}).get("from") or "the plants' voice", "why": why, "unread": unread}


def _stem_figure(fig: dict, taxon: str):
    from .book import Figure

    return Figure(f"green_wood.{taxon}.stiffness_low", fig["E"] / 1e6, "MPa, green wood's stiffness along the grain, the low end", fig["status"], f"the plants' voice: {fig['source']}", not fig["unread"], "How stiff a trained stem is taken to be in the upper bound.", fig["why"])


def shear_ratio_figure(book: Book):
    from .book import Figure

    ratio = book.value("timber.G_mean_n_per_m2") / book.value("timber.E_mean_n_per_m2")
    return Figure("green_wood.shear_ratio", ratio, "share, a stem's shear stiffness over its stiffness along the grain", "guess", "the timber's own share (book/standing.json, E over G) taken for green wood: nobody has said what it is for a living stem", False, "How stiff a stem is taken to be in shear and twist.")


def _stem_load_d(plants: dict, member: dict, phase: str, s: Structure) -> float | None:
    said = (((plants or {}).get("stems") or {}).get(member["id"]) or {}).get(phase) or {}
    d = said.get("high_mm") if isinstance(said.get("high_mm"), (int, float)) else said.get("low_mm")
    if isinstance(d, (int, float)) and d > 0:
        return float(d)
    return structure.stock_diameter_mm(s, member)


def _tested_bonds(s: Structure, phase_year: int) -> list:
    years = structure.phase_years(s)
    out = []
    for bond in s.bonds:
        if not isinstance(bond, dict):
            continue
        tested, parted = counts._tested_span(bond, years)
        if tested is not None and tested <= phase_year and (parted is None or phase_year < parted):
            out.append(bond)
    return out


def bound_of(s: Structure, meetings, mat: dict, plants: dict, phase: str, year: int, upper: bool, shear_ratio: float, whole: Structure | None = None, push: float | None = None, diameters: dict | None = None, cases=None):
    """One bound at one phase: the frame, solved four ways. Gives (cases, frame, along, built, solved by case)."""
    if phase is not None and vars(s).get("_phases") is None:  # a container is carried only in its years
        s = with_years(s, [phase], vars(s).get("_without") or ())
    members = {m["id"]: m for m in s.living_members if isinstance(m, dict) and isinstance(m.get("id"), str)}
    taxa = {p.get("id"): p.get("taxon") for p in s.plants if isinstance(p, dict)}
    counting = counts.planned(s).get(phase, []) if upper else []
    lines = {m.id: m for m in s.lines}
    gone = {m.id: m for m in (whole.lines if whole is not None else ()) if m.id not in lines}  # timber taken away by this year: a stem along it stands alone
    runs, places, alone = {}, {}, set()
    for mid in counting:
        member = members[mid]
        line = lines.get(member.get("along"))
        if line is None and member.get("along") in gone:
            line = gone[member["along"]]
            alone.add(mid)
        if line is None:
            continue  # along a cable: not modelled
        start, end = structure.run_ends(member, line.path.length)
        grows, run = (1.0 if end >= start else -1.0), abs(end - start)
        tie = float(member.get("tie_every_m") or 0.0)
        ties = [k * tie for k in range(int(run / tie + 1e-9) + 1)] if tie > 0 else [0.0, run]
        if ties[-1] < run - SAME_M:
            ties.append(run)
        runs[mid] = (line.id, start, grows, run, ties)
        if mid not in alone:
            places.setdefault(line.id, []).extend(start + grows * a for a in ties)
    bonds = _tested_bonds(s, year) if upper else []
    for bond in bonds:
        for end in bond.get("joins") or []:
            if "line" in end and end["line"] in lines:
                places.setdefault(end["line"], []).append(float(end["at_m"]))
    frame, along = frame_of(s, meetings, (), places)
    frame.push_share = push  # where given, each case is also pushed sideways (for what a strain sensor would see)
    # the stems' weight on their lines, where their kind's weight is known (the lower bound; the upper carries it in the stems)
    if not upper:
        beams_of = {}
        for b, beam in enumerate(frame.beams):
            beams_of.setdefault(beam[5], []).append(b)
        for member in members.values():
            fig = green_figures(plants, taxa.get(member.get("plant")))
            line = lines.get(member.get("along"))
            d = _stem_load_d(plants, member, phase, s)
            if fig["rho"] is None or line is None or not d:
                continue
            start, end = sorted(structure.run_ends(member, line.path.length))
            w = fig["rho"] * mat["g"] * math.pi * (d / 1000.0) ** 2 / 4.0
            for b in beams_of.get(line.id, ()):
                mid_at = (frame.node_at[frame.beams[b][0]] + frame.node_at[frame.beams[b][1]]) / 2.0
                if start <= mid_at <= end:
                    frame.per_m[b] = tuple(x + y for x, y in zip(frame.per_m.get(b, (0.0, 0.0, 0.0)), (0.0, 0.0, -w)))
    stem_along = {}
    for mid, (line_id, start, grows, run, ties) in runs.items():
        member = members[mid]
        fig = green_figures(plants, taxa.get(member.get("plant")))
        d_mm = float((diameters or {}).get(mid) or member["counts"]["diameter_mm"])  # as grown where given, else the thickness it must reach
        extra = list(ties) + [float(e["at_m"]) for bond in bonds for e in bond.get("joins") or [] if e.get("living") == mid]
        at_points = _places(run, extra)
        place = structure._stem(whole if mid in alone else s, member)[0]
        pts = [place(a, d_mm) for a in at_points]
        idx = [frame.node(pt, mid, a) for a, (pt, _) in zip(at_points, pts)]
        stem_along[mid] = list(zip(at_points, idx))
        for k in range(len(idx) - 1):
            tangent = np.subtract(pts[k + 1][0], pts[k][0])
            hint = np.cross(tangent, (0.0, 0.0, 1.0))
            if np.linalg.norm(hint) < 1e-9 * np.linalg.norm(tangent):
                hint = np.cross(tangent, (1.0, 0.0, 0.0))
            b = frame.beam(idx[k], idx[k + 1], hint, d_mm / 1000.0, d_mm / 1000.0, mid, at_points[k + 1] - at_points[k])
            frame.round_beams[b] = (d_mm / 1000.0, fig["E"], fig["E"] * shear_ratio, fig["rho"] or 0.0)
        if mid in alone:  # its ties went with its timber; its root holds it, from the bed
            if member.get("after") is None:
                frame.roots.append(idx[0])
            continue
        for a in ties:
            frame.ties.append((_nearest_at(along[line_id], start + grows * a), _nearest_at(stem_along[mid], a)))
    for mid in stem_along:  # a stem that grows on from another is one with it where it starts
        parent = members[mid].get("after")
        if parent in stem_along:
            frame.joints.append((stem_along[parent][-1][1], stem_along[mid][0][1]))
            frame.joint_labels.append(f"the stem {mid} growing on from {parent}")
    for bond in bonds:
        ends = []
        for end in bond.get("joins") or []:
            if end.get("living") in stem_along:
                ends.append(_nearest_at(stem_along[end["living"]], float(end["at_m"])))
            elif end.get("line") in along:
                ends.append(_nearest_at(along[end["line"]], float(end["at_m"])))
        if len(ends) == 2:
            frame.joints.append(tuple(ends))
            frame.joint_labels.append(f"the bond {bond.get('id')}")
    built = assemble(frame, mat)
    out, solved_by = [], {}
    for joints, feet in cases or CASES:
        solved = solve(frame, mat, joints == "stiff", held_feet(frame, feet), built)
        case = {"joints": joints, "feet": feet, "words": CASE_WORDS[joints, feet], "stands": solved.stands, "how": solved.how, "falls_lines": solved.free_lines}
        if solved.stands:
            timber = [i for line, pts in along.items() for _, i in pts] + [i for mid in alone for _, i in stem_along[mid]]  # and a stem standing where its timber was
            move = np.linalg.norm(solved.shifts[timber, :3], axis=1)
            k = int(np.argmax(move))
            case.update(move_m=float(move[k]), line=frame.node_line[timber[k]], at_m=frame.node_at[timber[k]])
        out.append(case)
        solved_by[joints, feet] = solved
    frame.alone = sorted(alone)
    return out, built, solved_by, len(runs), len(bonds), frame


GROWN_WORDS = "a guess resting on the plant library's provisional assumptions"


def grown_diameters(s: Structure, plants, phase: str, counting: list, of: str | None = None) -> dict:
    """The stems' thickness as the simulator grew them, in one phase: what the plants' voice gives (its `stems`, the figure the table prints as how thick the plants say each stem is), where it says `grown`.

    Gives {"low": {member: mm}, "high": {...}, "missing": [members with no grown figure, taken at their stock's thickness], "stale": words or None}.
    """
    out = {"low": {}, "high": {}, "missing": [], "stale": None}
    if not isinstance(plants, dict):
        return out
    if of and plants.get("of") and plants["of"] != of:
        out["stale"] = "the plants' voice answered for another state of the folder, so what it grew is not used"
        return out
    members = {m["id"]: m for m in s.living_members if isinstance(m, dict)}
    for mid in counting:
        said = ((plants.get("stems") or {}).get(mid) or {}).get(phase) or {}
        if said.get("from") == "grown" and isinstance(said.get("low_mm"), (int, float)):
            out["low"][mid] = float(said["low_mm"])
            out["high"][mid] = float(said["high_mm"] if isinstance(said.get("high_mm"), (int, float)) else said["low_mm"])
        else:
            out["missing"].append(mid)
            stock = structure.stock_diameter_mm(s, members[mid]) if mid in members else None
            if stock:
                out["low"][mid] = out["high"][mid] = float(stock)
    return out


def any_grown(s: Structure, plants) -> bool:
    return isinstance(plants, dict) and any(e.get("from") == "grown" for years in (plants.get("stems") or {}).values() if isinstance(years, dict) for e in years.values() if isinstance(e, dict))


def _band(lo: float, hi: float, fmt) -> str:
    return fmt(lo) if abs(hi - lo) <= 1e-9 * max(abs(lo), 1e-30) or fmt(lo) == fmt(hi) else f"{fmt(lo)} to {fmt(hi)}"


def sharing_words(s: Structure, counting: list, year: int, alone=()) -> tuple[str, dict]:
    """What kind of share the trees take in a year, from the model: whether any stem or bond bridges two timbers, two stems, or stands on a root where its timber was, or whether all of it is stems tied along the timber they are trained on."""
    members = {m["id"]: m for m in s.living_members if isinstance(m, dict)}
    along = {mid: members[mid].get("along") for mid in counting if mid in members}
    bridges = []
    for mid in counting:  # a stem growing on from another that lies along another timber joins the two
        parent = members.get(mid, {}).get("after")
        if parent in along and along[parent] != along[mid]:
            bridges.append(f"{mid} grows on from {parent}, from {along[parent]} to {along[mid]}")
    for bond in _tested_bonds(s, year):
        ends = bond.get("joins") or []
        lines = [along.get(e.get("living")) if "living" in e else e.get("line") for e in ends]
        stems = [e.get("living") for e in ends if "living" in e]
        if len(lines) == 2 and None not in lines and lines[0] != lines[1]:
            if len(stems) == 2:
                bridges.append(f"{bond.get('id')} joins {stems[0]} (along {lines[0]}) to {stems[1]} (along {lines[1]})")
            else:
                bridges.append(f"{bond.get('id')} joins {stems[0]} (along {lines[0]}) to the timber {lines[1]}")
    rooted = [f"{mid} stands on its root where {along.get(mid)} was" if members.get(mid, {}).get("after") is None else f"{mid} stands where {along.get(mid)} was, held by the stem it grows from and its bonds" for mid in alone]
    figures = {"bridges": bridges + rooted}
    if not bridges and not rooted:
        return "All of the trees' share is stems tied along the timber they are trained on: no stem or bond joins two timbers or two stems.", figures
    said = bridges + rooted
    return "The trees' share bridges: " + "; ".join(said[:4]) + (f"; and {len(said) - 4} more" if len(said) > 4 else "") + ".", figures


def movement_wants(s: Structure) -> list:
    """The design's `moves` and `hums` wants: what standing.living's figures are read by."""
    return [w for w in getattr(s, "wants", None) or [] if isinstance(w, dict) and w.get("what") in ("moves", "hums") and w.get("id")]


def living(s: Structure, meetings, plants, book: Book, keep: dict | None = None, folder: str | None = None, of: str | None = None) -> tuple[list, list]:
    """standing.living: for each phase, the movement and first frequency of the structure with timber alone and with the trees at their most."""
    phases = sorted((p for p in s.phases if isinstance(p, dict) and isinstance(p.get("year"), int)), key=lambda p: p["year"])
    if not phases or not (s.living_members or movement_wants(s)):  # with no stem, only where a want reads movement or frequency by a year: timber alone is still its figure
        return [], []
    tally = {w: 0 for w in N.SAYS}
    base_rests = [book.get(f) for f in FIGURES]
    if not isinstance(plants, dict):
        why = plants if isinstance(plants, str) else "it gave no answer"
        tally["unknown"] += 1
        notes = [N.note(LIVING, [], "unknown", f"The plants' voice could not be asked ({why}), so nothing is known of the green wood: this answers for the timber alone, and says nothing of what the trees could add.")]
        return [{"id": LIVING, "asks": ASKS_LIVING, "book": book.name, "phases": tally}], notes
    mat = material(book)
    ratio_fig = shear_ratio_figure(book)
    push = book.value(PUSH_FIGURE) if PUSH_FIGURE in book else None
    taxa = {p.get("id"): p.get("taxon") for p in s.plants if isinstance(p, dict)}
    members = {m["id"]: m for m in s.living_members if isinstance(m, dict) and isinstance(m.get("id"), str)}
    planned = counts.planned(s)
    weights_known = all(green_figures(plants, taxa.get(m.get("plant")))["rho"] is not None for m in members.values())
    kinds = sorted({taxa.get(m.get("plant")) for m in members.values() if taxa.get(m.get("plant"))})
    stem_figs = [_stem_figure(green_figures(plants, k), k) for k in kinds if green_figures(plants, k)["E"] is not None]
    lower_cache = {}
    notes = []
    spans = stretches(s)
    whole = s
    grown_any = any_grown(s, plants)
    for phase in phases:
        pid, year = phase["id"], phase["year"]
        s, found_here, timber_words = whole, meetings, ""
        if spans is not None:  # that year's timber only
            ids = next(i for pids, i in spans if pid in pids)
            s, found_here = in_phase(whole, ids), meetings_in(meetings, ids)
            gone = [l for l in whole.line_phases if l not in ids]
            timber_words = f", with {_and(gone)} gone" if gone else ""
        members_here = {m["id"]: m for m in s.living_members if isinstance(m, dict) and isinstance(m.get("id"), str)}
        key = (frozenset(m.id for m in s.lines), tuple(sorted((mid, _stem_load_d(plants, m, pid, s)) for mid, m in members_here.items())) if weights_known else None)
        if key not in lower_cache:
            lower_cache[key] = bound_of(s, found_here, mat, plants, pid, year, False, ratio_fig.value, push=push)
        low_cases, low_built, low_solved, _, _, _ = lower_cache[key]
        if keep is not None:  # what was solved, for the sensors to read off
            keep[pid] = {"lower": lower_cache[key]}
        standing_low = [c for c in low_cases if c["stands"]]
        kind_low = min(standing_low, key=lambda c: c["move_m"]) if standing_low else None
        f_low = first_frequency(low_solved[kind_low["joints"], kind_low["feet"]], low_built) if kind_low else None
        more = [f"Timber alone, {c['words']}: " + (f"moves at most {_mm(c['move_m'])} ({c['line']}, {c['at_m']:.2f} m along)." if c["stands"] else "falls as a mechanism.") for c in low_cases]
        if not weights_known:
            more.append("The green wood's weight is not known for every kind, so the stems' weight is left off the timber: that flatters the timber-alone bound.")
        name = (phase.get("name") or pid) + timber_words
        low_words = f"with timber alone it moves at most {_mm(kind_low['move_m'])} ({kind_low['line']}, {kind_low['at_m']:.2f} m along)" if kind_low else "with timber alone it falls in every case"
        count_here = [mid for mid in planned.get(pid, []) if mid in members and mid in members_here]
        rests = base_rests + (stem_figs + [ratio_fig] if count_here else [])
        figures = {"phase": pid, "year": year, "counting": count_here, "lower": {"cases": low_cases, "frequency_hz": f_low}}
        if not count_here:
            text = f"{name}: no stem counts as structure yet as planned, so the trees add nothing; {low_words}" + (f", first frequency {f_low:.1f} Hz." if f_low else ".")
            if grown_any:
                g = grown_diameters(whole, plants, pid, list(members_here), of)
                got = [m for m in members_here if m not in g["missing"]]
                if g["stale"]:
                    text += " " + g["stale"][0].upper() + g["stale"][1:] + "."
                elif got and year > 0:
                    asked = sorted({float(members_here[m]["counts"]["diameter_mm"]) for m in got if isinstance(members_here[m].get("counts"), dict)})
                    mm = [g["low"][m] for m in got] + [g["high"][m] for m in got]
                    text += (f" The simulator grew the stems to {_band(min(mm), max(mm), lambda v: f'{v:.0f}')} mm at the foot by now" + (f" where {_band(asked[0], asked[-1], lambda v: f'{v:g}')} mm was asked" if asked else "")
                             + f" ({GROWN_WORDS}), but as grown they add nothing either: a stem counts as structure only once a bond to it is planned tested, and none is.")
                    figures["grown"] = {"low_mm": {m: g["low"][m] for m in got}, "high_mm": {m: g["high"][m] for m in got}, "counts": False}
            notes.append(N.note(LIVING, [], "unknown", text, figures, rests, phase=pid) | {"more": more})
            tally["unknown"] += 1
            continue
        missing = sorted({taxa.get(members[mid].get("plant")) or "?" for mid in count_here if green_figures(plants, taxa.get(members[mid].get("plant")))["E"] is None})
        if missing:
            text = f"{name}: {low_words}. With the trees at their most it is unknown: the plants' voice gives no stiffness for the green wood of {', '.join(missing)}, so {len(count_here)} stem{'s' if len(count_here) != 1 else ''} that count{'s' if len(count_here) == 1 else ''} cannot be put in."
            notes.append(N.note(LIVING, count_here, "unknown", text, figures, rests, phase=pid) | {"more": more})
            tally["unknown"] += 1
            continue
        upper_bound = bound_of(s, found_here, mat, plants, pid, year, True, ratio_fig.value, whole, push=push)
        up_cases, up_built, up_solved, n_stems, n_bonds, up_frame = upper_bound
        if keep is not None:
            keep[pid]["upper"] = upper_bound
        more += [f"Trees at their most, {c['words']}: " + (f"moves at most {_mm(c['move_m'])} ({c['line']}, {c['at_m']:.2f} m along)." if c["stands"] else "falls as a mechanism.") for c in up_cases]
        more.append(f"At their most: {n_stems} stem{'s' if n_stems != 1 else ''} at the thickness each must reach, at the low end of its kind's stiffness, tied to its timber at every tie by a link that carries force and no moment, and {n_bonds} join{'s' if n_bonds != 1 else ''} planned tested by then.")
        if not weights_known:
            more.append("The stems' weight is not known, so they are massless in the upper bound: that flatters its frequency.")
        if phase is phases[-1]:
            more.append(_living_lost(up_frame, up_built, count_here, year))
        same = (kind_low["joints"], kind_low["feet"]) if kind_low else None
        up_same = next((c for c in up_cases if (c["joints"], c["feet"]) == same and c["stands"]), None)
        standing_up = [c for c in up_cases if c["stands"]]
        kind_up = min(standing_up, key=lambda c: c["move_m"]) if standing_up else None
        f_up = first_frequency(up_solved[kind_up["joints"], kind_up["feet"]], up_built) if kind_up else None
        figures["upper"] = {"cases": up_cases, "frequency_hz": f_up, "stems": n_stems, "bonds": n_bonds, "standing_alone": list(up_frame.alone)}
        held_up = [(lo, up) for lo, up in zip(low_cases, up_cases) if not lo["stands"] and up["stands"]]  # cases where timber alone falls and the trees at their most would hold it
        if kind_low is None and kind_up is not None:
            parts = [f"{name}: timber alone falls as a mechanism; with the trees at their most it stands and moves {_mm(kind_up['move_m'])} ({kind_up['words']}). Nothing says the trees will carry that."]
        else:
            parts = [f"{name}: {low_words}" + (f"; with the trees at their most, {_mm(up_same['move_m'])}." if up_same else "; with the trees at their most it " + ("stands only in other cases." if kind_up else "falls in every case."))]
            if held_up:
                lo, up = min(held_up, key=lambda pair: pair[1]["move_m"])
                parts.append(f"{lo['words'][0].upper() + lo['words'][1:]}, timber alone falls as a mechanism; with the trees at their most it stands and moves {_mm(up['move_m'])}. Nothing says the trees will carry that.")
        if up_frame.alone:
            more.append(f"{_and(up_frame.alone)} {'stands' if len(up_frame.alone) == 1 else 'stand'} where {'its timber was' if len(up_frame.alone) == 1 else 'their timber was'}: at {'its' if len(up_frame.alone) == 1 else 'their'} counts thickness, held by {'its' if len(up_frame.alone) == 1 else 'their'} bonds and by the root alone, "
                        "taken as a pin in every case (a guess: nobody has said how stiff a root is in the ground, and a pin is the side a sieve must err on). Its ties went with the timber: no stem is tied to any other timber.")
        if up_same and kind_low and kind_low["move_m"] > 0:
            off = max(0.0, 1.0 - up_same["move_m"] / kind_low["move_m"])
            figures["could_take_off"] = round(off, 4)
            parts.append(f"The trees could take up to {_pct(off)} off the movement by year {year}, {HOPE_WORDS}.")
        if f_low and f_up:
            parts.append(f"First frequency {f_low:.1f} Hz with timber alone and {f_up:.1f} Hz with the trees at their most: {TAKING_PART}.")
        kind_words, kind_figures = sharing_words(s, count_here, year, up_frame.alone)
        parts.append(kind_words)
        figures["sharing"] = kind_figures
        if grown_any:
            grown = grown_diameters(whole, plants, pid, count_here, of)
            if grown["stale"]:
                parts.append(grown["stale"][0].upper() + grown["stale"][1:] + ".")
            elif any(mid not in grown["missing"] for mid in count_here):
                said = {}
                for end in ("low", "high"):
                    if end == "high" and grown["high"] == grown["low"]:
                        said["high"] = said["low"]
                        continue
                    g = bound_of(s, found_here, mat, plants, pid, year, True, ratio_fig.value, whole, push=push, diameters=grown[end])
                    gc = {(c["joints"], c["feet"]): c for c in g[0]}
                    case = gc.get(same) if same and gc.get(same, {}).get("stands") else next((c for c in g[0] if c["stands"]), None)
                    sv = g[2][case["joints"], case["feet"]] if case else None
                    said[end] = (case, first_frequency(sv, g[1]) if sv is not None else None)
                    if keep is not None and end == "low":
                        keep[pid]["grown"] = g
                asked = sorted({float(members[mid]["counts"]["diameter_mm"]) for mid in count_here})
                grown_mm = [grown["low"][m] for m in count_here if m in grown["low"] and m not in grown["missing"]] + [grown["high"][m] for m in count_here if m in grown["high"] and m not in grown["missing"]]
                head = f"With the trees as the simulator grew them ({_band(min(grown_mm), max(grown_mm), lambda v: f'{v:.0f}')} mm at the foot where {_band(asked[0], asked[-1], lambda v: f'{v:g}')} mm was asked; {GROWN_WORDS})"
                lo, hi = said["low"], said["high"]
                if lo[0] is None:
                    parts.append(f"{head}: it falls in every case.")
                else:
                    move = _band(lo[0]["move_m"], hi[0]["move_m"] if hi[0] else lo[0]["move_m"], _mm)
                    freq = _band(lo[1], hi[1] or lo[1], lambda v: f"{v:.1f}") + " Hz" if lo[1] else ""
                    parts.append(f"{head}: {move}" + (f", {freq}" if freq else "") + ".")
                if grown["missing"]:
                    parts.append(f"{_and(grown['missing'])} {'has' if len(grown['missing']) == 1 else 'have'} no grown figure and {'is' if len(grown['missing']) == 1 else 'are'} taken as bought, at the stock's thickness.")
                more.append("As grown: the plants' voice gives each stem's thickness at its foot only, from the simulator (grown, a guess); the foot's figure is taken all along the stem, which flatters it, since a stem thins towards its tip.")
                figures["grown"] = {"low_mm": grown["low"], "high_mm": grown["high"], "missing": grown["missing"],
                                    "move_m": [None if x[0] is None else x[0]["move_m"] for x in (lo, hi)], "frequency_hz": [lo[1], hi[1]]}
        notes.append(N.note(LIVING, count_here, "unknown", " ".join(parts), figures, rests, phase=pid) | {"more": more})
        tally["unknown"] += 1
    head = {"id": LIVING, "asks": ASKS_LIVING, "book": book.name, "phases": tally}
    if not grown_any:
        where = f"bower-blender/{folder}" if folder else "<working folder>"
        head["more"] = [f"Nothing has been grown for the folder as it stands, so the stems are not read as the simulator would grow them: node drawings-in-code/table/grow.mjs {where} grows it (a heavy job, minutes), and the plants' voice then gives each stem's thickness by year."]
    return [head], notes


# --- what each sensor would read --------------------------------------------------------------

SENSORS = "standing.sensors"
ASKS_SENSORS = "What would each sensor read, and is it where there is something to read?"
SENSOR_SAME_M = 0.1  # a sensor reading the same thing within this of a place is already there
SENSOR_FIGURE = "sensor.share"  # the book's share of the most a place must see to be worth reading
READ_HERE = ("movement", "strain")
SAME_MODE = 0.02  # natural frequencies this close are taken as one
TELLS_APART = 0.1  # a reading that differs by more than this share between the two bounds tells them apart: a guess at what an instrument could see


def _bending_by_point(frame: Frame, solved: Solved, mat: dict) -> np.ndarray:
    """How hard each point is bent, the most over its weight alone and each way it is pushed, as a share of the strength."""
    out = np.zeros(len(frame.points))
    for load in getattr(solved, "by_load", None) or [solved]:
        if not load.stands:
            continue
        share = bending_share(load, mat["fmk"], mat["km"])
        for (i, j, *_), (a, b) in zip(frame.beams, share):
            out[i], out[j] = max(out[i], a), max(out[j], b)
    return out


_SEEN = {}  # (a solved case, what is read) -> (first frequency, what each point sees, the case itself, kept alive so its id is not reused)


def _what_it_sees(bound, sensor: dict, point, mat: dict) -> dict | None:
    """In one bound, the kindest case's: the first frequency and the share of the most that the sensor's place sees (of the first mode's movement, or of the bending), and where on the same thing sees most."""
    cases, built, solved_by, _, _, frame = bound
    standing = [c for c in cases if c["stands"]]
    if not standing:
        return {"stands": False}
    kind = min(standing, key=lambda c: c["move_m"])
    solved = solved_by[kind["joints"], kind["feet"]]
    key = (id(solved), sensor["reads"])
    if key not in _SEEN:  # each bound's mode and bending worked out once, however many sensors read it
        f, mode = first_mode(solved, built)
        _SEEN[key] = (f, mode if sensor["reads"] == "movement" else _bending_by_point(frame, solved, mat), solved)
    f, seen, _ = _SEEN[key]
    if seen is None:
        return {"stands": True, "frequency_hz": f, "share": None}
    most = float(seen.max()) or 1.0
    X = np.asarray(frame.points)
    here = int(np.argmin(np.linalg.norm(X - np.asarray(point), axis=1)))
    on = {sensor["on"]} | set(sensor.get("_ends") or ())
    same = [i for i, line in enumerate(frame.node_line) if line in on]
    best = max(same, key=lambda i: seen[i]) if same else None
    return {"stands": True, "frequency_hz": f, "share": float(seen[here] / most), "raw": float(seen[here]) if sensor["reads"] == "strain" else None, "case": kind["words"],
            "best": None if best is None else {"on": frame.node_line[best], "at_m": round(frame.node_at[best], 3), "share": float(seen[best] / most), "at": [round(float(c), 4) for c in X[best]]}}


def _new_sensor_id(s: Structure) -> str:
    taken = set(structure.things(s))
    return next(f"SN.{n}" for n in range(1, 100_000) if f"SN.{n}" not in taken)


def _sense_move(s: Structure, folder: str, on: str, at_m: float, reads: str, at, words: str) -> dict:
    """A move that puts a new sensor at a place: the one command the table takes."""
    sid = _new_sensor_id(s)
    command = f"python -m bower.table sense {folder} {sid} {on} --at={at_m:.3f} --reads={reads}"
    return {"do": "sense", "sensor": sid, "on": on, "at_m": round(at_m, 3), "reads": reads, "at": at, "command": command, "words": f"{words} {command}"}


def _tell_apart(keep: dict, pid, mat: dict) -> dict | None:
    """Where on the timber, and reading what, a sensor would tell the two bounds apart most in one year: the widest gap between them (each place's reading under its own weight, with timber alone and with the trees at their most), as a share of the most it reads with timber alone."""
    if not keep.get(pid, {}).get("upper"):
        return None
    sides = []
    for name in ("lower", "upper"):
        cases, built, solved_by, _, _, frame = keep[pid][name]
        c = solved_by.get(("stiff", "fixed"))
        if c is None or not c.stands:
            return None
        sides.append((frame, np.linalg.norm(c.shifts[:, :3], axis=1), _bending_by_point(frame, c, mat)))
    (fl, ml, bl), (fu, mu, bu) = sides
    Xl, Xu = np.asarray(fl.points), np.asarray(fu.points)
    best = None
    for i in range(len(Xl)):  # the lower bound holds timber only
        k = int(np.argmin(np.linalg.norm(Xu - Xl[i], axis=1)))
        for reads, low, up in (("movement", ml, mu), ("strain", bl, bu)):
            most = float(low.max()) or 1.0
            gap = abs(float(low[i]) - float(up[k])) / most
            if best is None or gap > best["gap"]:
                best = {"reads": reads, "on": fl.node_line[i], "at_m": fl.node_at[i], "at": [round(float(c), 4) for c in Xl[i]], "gap": gap, "low": float(low[i]), "up": float(up[k])}
    return best


def _first_mode_place(low) -> tuple[str, dict]:
    """Where the first mode moves most in the kindest case of a bound, in words and figures."""
    cases, built, solved_by, _, _, frame = low
    standing = [c for c in cases if c["stands"]]
    if not standing:
        return "", {}
    kind = min(standing, key=lambda c: c["move_m"])
    _, mode = first_mode(solved_by[kind["joints"], kind["feet"]], built)
    if mode is None:
        return "", {}
    k = int(np.argmax(mode))
    at = [round(float(c), 4) for c in frame.points[k]]
    return (f" Its first mode moves most at {frame.node_line[k]}, {frame.node_at[k]:.2f} m along: the place one would go, though it would not tell the trees taking part.",
            {"most": {"on": frame.node_line[k], "at_m": round(frame.node_at[k], 3), "at": at}})


def sensors(s: Structure, meetings, plants, book: Book, keep: dict | None = None, folder: str | None = None) -> tuple[list, list]:
    """standing.sensors: what each sensor that reads movement or strain would read, year by year in each bound, and whether its place sees enough of it to be worth reading."""
    _SEEN.clear()
    if not s.sensors and not s.living_members:
        return [], []
    tally = {w: 0 for w in N.SAYS}
    notes = []
    mat = material(book)
    share_fig = book.get(SENSOR_FIGURE) if SENSOR_FIGURE in book else None
    rests = [book.get(f) for f in FIGURES] + ([share_fig] if share_fig else [])
    phases = sorted((p for p in s.phases if isinstance(p, dict) and isinstance(p.get("year"), int)), key=lambda p: p["year"]) or [{"id": None, "name": "As drawn", "year": 0}]
    if keep is None and isinstance(plants, dict) and s.living_members and s.phases:  # the living bounds were not worked out: work them out
        keep = {}
        living(s, meetings, plants, book, keep)
    if keep is None or not all(p["id"] in keep for p in phases if p["id"] is not None):  # and where they cannot be: timber alone, each year
        keep, push, spans = {}, (book.value(PUSH_FIGURE) if PUSH_FIGURE in book else None), stretches(s)
        for p in phases:
            here, found_here = s, meetings
            if spans is not None and p["id"] is not None:
                ids = next(i for pids, i in spans if p["id"] in pids)
                here, found_here = in_phase(s, ids), meetings_in(meetings, ids)
            keep[p["id"]] = {"lower": bound_of(here, found_here, mat, plants if isinstance(plants, dict) else {}, p["id"], p["year"], False, shear_ratio_figure(book).value, push=push)}
    last = phases[-1]
    folder = s.name if folder is None else folder
    readers = [x for x in s.sensors if isinstance(x, dict) and x.get("reads") in READ_HERE]
    tells = []  # for each sensor that reads movement or strain, whether its reading differs between the two bounds in some year
    for sensor in s.sensors:
        if not isinstance(sensor, dict):
            continue
        sid, reads, on = sensor.get("id"), sensor.get("reads"), sensor.get("on")
        try:
            point = structure.sensor_point(s, sensor)
        except (KeyError, structure.StructureError, TypeError, ValueError):
            notes.append(N.note(SENSORS, [sid], "unknown", f"{sid}: where it is cannot be worked out (is {on!r} a line, a living member or a bond, and at_m along it?), so nothing can be said of what it would read."))
            tally["unknown"] += 1
            continue
        if reads not in READ_HERE:
            notes.append(N.note(SENSORS, [sid], "fine", f"{sid} reads {reads}: the standing sieve has nothing to say of that.") | {"at": point, "measure": True})
            tally["fine"] += 1
            continue
        bond = next((b for b in s.bonds if isinstance(b, dict) and b.get("id") == on), None)
        probe = dict(sensor, _ends=[e.get("living") or e.get("line") for e in (bond or {}).get("joins") or []])
        where = f"on {on}" + (f", {float(sensor['at_m']):.2f} m along" if "at_m" in sensor else "")
        more, by_year = [], {}
        for p in phases:
            seen = {name: _what_it_sees(b, probe, point, mat) for name, b in keep[p["id"]].items()}
            by_year[p["id"]] = seen
            words = []
            for name, label in (("lower", "timber alone"), ("upper", "the trees at their most"), ("grown", "the trees as grown")):
                w = seen.get(name)
                if w is None:
                    continue
                if not w["stands"]:
                    words.append(f"with {label} it falls in every case")
                    continue
                band = f"{w['frequency_hz']:.1f} Hz, " if reads == "movement" and w["frequency_hz"] else ""
                words.append(f"with {label} {band}its place sees {_pct(w['share'])} of the most" if w["share"] is not None else f"with {label} {band}nothing moves")
            more.append(f"{p['name']}: " + "; ".join(words) + ".")
        apart = False
        for seen in by_year.values():
            lo, up = seen.get("lower"), seen.get("upper")
            if lo and up and lo.get("stands") and up.get("stands"):
                if reads == "movement" and lo.get("frequency_hz") and up.get("frequency_hz"):
                    apart |= abs(up["frequency_hz"] / lo["frequency_hz"] - 1) > SAME_MODE
                elif reads == "strain" and lo.get("raw") and up.get("raw") is not None:
                    apart |= abs(up["raw"] / lo["raw"] - 1) > TELLS_APART
        tells.append(apart)
        final = by_year[last["id"]]
        shares = {name: w["share"] for name, w in final.items() if name in ("lower", "upper") and w and w.get("stands") and w.get("share") is not None}
        what = "the first mode's movement" if reads == "movement" else "the bending under its own weight and pushed sideways"
        figures = {"reads": reads, "on": on, "years": {str(k): v for k, v in by_year.items()}, "share_needed": share_fig.value if share_fig else None}
        if share_fig is None or not shares:
            text = f"{sid} ({reads}, {where}): " + ("no book share says how much a place must see, so whether it is worth reading is not said." if share_fig is None else "nothing stands in the last year to read.")
            notes.append(N.note(SENSORS, [sid], "unknown", text, figures, rests) | {"at": point, "more": more})
            tally["unknown"] += 1
            continue
        weak = {name: v for name, v in shares.items() if v < share_fig.value}
        both = "lower" in shares and "upper" in shares  # trained stems in play: a sensor's worth is how far apart the two bounds read at its place
        f_apart = reads == "movement" and both and final["lower"].get("frequency_hz") and final["upper"].get("frequency_hz") and abs(final["upper"]["frequency_hz"] / final["lower"]["frequency_hz"] - 1) > SAME_MODE and not weak  # a frequency is read only where the place moves in both
        tells_here = both and (abs(shares["upper"] - shares["lower"]) >= share_fig.value or f_apart)
        if both and (tells_here or len(weak) < 2):
            weak = {}  # it tells the bounds apart, or sees enough in one of them: too little only where it sees little in both
        f_band = [final[name]["frequency_hz"] for name in ("lower", "upper") if final.get(name, {}) and final[name].get("frequency_hz")]
        band = (f" a first frequency of {f_band[0]:.1f} Hz with timber alone" + (f" and {f_band[1]:.1f} Hz with the trees at their most" if len(f_band) > 1 else "") + ";") if reads == "movement" and f_band else ""
        seen_words = " and ".join(f"{_pct(v)} ({'timber alone' if name == 'lower' else 'trees at their most'})" for name, v in shares.items())
        if weak:
            best = next((final[name]["best"] for name in ("upper", "lower") if final.get(name) and final[name].get("best")), None)
            already = best and next((x.get("id") for x in s.sensors if isinstance(x, dict) and x.get("reads") == reads and x.get("on") == best["on"] and isinstance(x.get("at_m"), (int, float)) and abs(x["at_m"] - best["at_m"]) <= SENSOR_SAME_M), None)
            go = (f" {already} is already where there is most to read: no place on {best['on']} sees more." if already else f" On {best['on']}, the place at {best['at_m']:.2f} m along sees {_pct(best['share'])}.") if best else ""
            text = f"{sid} ({reads}, {where}): by {last['name'].lower() if last['id'] else 'as drawn'} its place sees only {seen_words} of {what}, less than the {_pct(share_fig.value)} the book asks (a guess).{go}"
            best = None if already else best  # never offered where one already reads the same thing
            moves = [_sense_move(s, folder, best["on"], best["at_m"], reads, best["at"], f"Put a new sensor reading {reads} {best['at_m']:.2f} m along {best['on']}, where it sees more; {sid} can then be taken away (python -m bower.table unsense {folder} {sid}).")] if best else []
            notes.append(N.note(SENSORS, [sid], "costs", text, figures, rests, moves) | {"at": point, "more": more})
            tally["costs"] += 1
        else:
            when = f"by {last['name'].lower()}" if last["id"] else "as drawn"
            text = f"{sid} ({reads}, {where}): {when}," + (f" it would read{band}" if band else "") + f" its place sees {seen_words} of {what}."
            grown_w = final.get("grown")
            if grown_w and grown_w.get("stands"):
                text += " As grown it would read " + (f"{grown_w['frequency_hz']:.1f} Hz, " if reads == "movement" and grown_w.get("frequency_hz") else "") + f"its place seeing {_pct(grown_w['share'])} ({GROWN_WORDS})."
                figures["grown"] = {"share": grown_w["share"], "frequency_hz": grown_w.get("frequency_hz")}
            if tells_here:
                lo_w = f"{final['lower']['frequency_hz']:.1f} Hz against {final['upper']['frequency_hz']:.1f} Hz" if f_apart else f"{_pct(shares['lower'])} against {_pct(shares['upper'])}"
                text += f" It would tell the trees taking part: {lo_w}."
                figures["tells_apart"] = True
            notes.append(N.note(SENSORS, [sid], "fine", text, figures, rests) | {"at": point, "more": more, "measure": True})
            tally["fine"] += 1
    if s.living_members and not any(tells):
        with_upper = [p["id"] for p in phases if keep.get(p["id"], {}).get("upper")]
        where = _tell_apart(keep, with_upper[-1], mat) if with_upper else None
        head = "No sensor on it would tell the two bounds apart: each would read the same with timber alone and with the trees at their most." if readers else "No sensor on it reads movement or strain, so nothing on it would show whether the trees take part."
        if where is None or where["gap"] < TELLS_APART:
            counting = any(counts.planned(s).values())
            why = (f"nowhere on the timber does a reading differ by {_pct(TELLS_APART)} between them" if with_upper
                   else "no stem counts as structure in any year as planned, so the two bounds are the same" if not counting
                   else "the trees at their most could not be worked out (the plants' voice was not heard)")
            note = N.note(SENSORS, [], "fine", f"{head} Nowhere would: {why}." + ("" if readers else _first_mode_place(keep[last["id"]]["lower"])[0]), {}, rests) | {"measure": True}
            if not readers:
                figures = _first_mode_place(keep[last["id"]]["lower"])[1]
                note["figures"] = figures
                if figures:
                    note["at"] = figures["most"]["at"]
        else:
            name = next(p["name"] for p in phases if p["id"] == with_upper[-1])
            fmt = _mm if where["reads"] == "movement" else _pct
            said = "movement under its own weight" if where["reads"] == "movement" else "bending under its own weight"
            text = (f"{head} One reading {where['reads']} {where['at_m']:.2f} m along {where['on']} would tell them apart most: by {name.lower()} its {said} would be {fmt(where['low'])} with timber alone "
                    f"and {fmt(where['up'])} with the trees at their most, {_pct(where['gap'])} of the most apart.")
            move = _sense_move(s, folder, where["on"], where["at_m"], where["reads"], where["at"], f"Put a sensor reading {where['reads']} {where['at_m']:.2f} m along {where['on']}.")
            note = N.note(SENSORS, [where["on"]], "unknown", text, {"tell_apart": where}, rests, [move]) | {"at": where["at"]}
        notes.append(note)
        tally["unknown"] += 1
    if not notes:
        return [], []
    more = ["A sensor that reads movement is told the first natural frequency each bound gives, in the kindest case, and how much of the first mode's movement its place sees, as a share of the place that moves most; one that reads strain, how hard its place is bent under its own weight and pushed sideways, as a share of the place bent hardest. A sensor between the two bounds' readings would be the trees taking part; nothing here says where in the band it will read."]
    if share_fig:
        more.append(f"A place that sees less than {_pct(share_fig.value)} of the most is said to cost: {share_fig.status}, from {share_fig.source.split(', ')[0]}.")
    return [{"id": SENSORS, "asks": ASKS_SENSORS, "book": book.name, "sensors": tally, "more": more}], notes



def plants_answer(folder) -> dict | str:
    """The plants' voice's answer about a folder, run by its own command from the registry; or why it could not be had, in words."""
    import json
    import subprocess

    from . import voices

    voice = voices.VOICES.get("plants")
    if not voice:
        return "there is no plants' voice in the registry"
    try:
        run = subprocess.run([*voice["run"], str(folder)], capture_output=True, timeout=PLANTS_TIMEOUT_S, stdin=subprocess.DEVNULL, **voices._quiet())
    except (OSError, subprocess.TimeoutExpired) as error:
        return f"it could not be run: {type(error).__name__}"
    if run.returncode != 0:
        return f"it stopped with exit code {run.returncode}"
    try:
        out = json.loads(run.stdout.decode("utf-8"))
    except ValueError:
        return "it did not print one JSON object"
    return out if isinstance(out, dict) else "it did not print an answer"


# --- the voice ----------------------------------------------------------------------------

VOICE = "standing"
VOICE_SCHEMA = "bower.voice/1"


REPO_ROOT = Path(__file__).resolve().parents[2]
MADE_BY = __import__("hashlib").sha256(Path(__file__).read_bytes()).hexdigest()[:12]  # a stamp of this voice's own code: an answer kept from other code is asked again


def _scrub(text: str, folder: Path | None = None) -> str:
    """A message with no absolute path in it: notes travel, and a path holds a user's name. Paths in the repository are said from its top, any other by its last part."""
    import re

    for root in (str(REPO_ROOT), str(REPO_ROOT).replace("\\", "/")):
        text = text.replace(root + "\\", "").replace(root + "/", "").replace(root, ".")
    if folder is not None:
        text = text.replace(str(folder), folder.name)
    slash = "[" + re.escape("\\/") + "]"
    return re.sub("(?:[A-Za-z]:" + slash + "|/(?:Users|home|tmp|var)/)[^\\s'\"]*", lambda m: re.split(slash + "+", m.group(0).rstrip("\\/"))[-1], text)


def _book_words() -> str:
    if os.environ.get(BOOK_DIR_VARIABLE):
        return f"standing.json in the folder {BOOK_DIR_VARIABLE} names"
    return "bower-blender/book/standing.json"


def _folder_words(folder: Path) -> str:
    """The folder as a move's command names it: from bower-blender where it is inside it, else by its name (never an absolute path)."""
    try:
        return Path(folder).resolve().relative_to(REPO_ROOT / "bower-blender").as_posix()
    except ValueError:
        return Path(folder).name


PARTS = {"is": "standing", "would": "standing.would"}  # what it is (timber, lost, living, feet, forces) and what would change it (joins, sensors, spare, bonds): two voices, side by side


def made_by(part: str | None = None) -> str:
    """A stamp of this voice's own code, and of which part of it answers."""
    import hashlib

    return MADE_BY if part is None else hashlib.sha256(Path(__file__).read_bytes() + part.encode()).hexdigest()[:12]


ENGINEER = "standing.engineer"
ASKS_ENGINEER = "Has an engineer seen it?"


def _after_from_the_others(notes: list) -> None:
    """Into standing.stated's first offer, what the wind and one piece lost would say once it is stated: neither asks a joint as a pin, so stating does not change them (in place)."""
    stated = next((n for n in notes if n.get("check") == STATING and n.get("_after")), None)
    if stated is None or not stated["moves"]:
        return
    extra = []
    wind_n = next((n for n in notes if n.get("check") == WIND and n.get("figures", {}).get("bare")), None)
    if wind_n:
        f = wind_n["figures"]
        word = {"fine": "a measure", "unknown": "still not known: that is the wind's own", "no": "no: that is the wind's own"}[wind_n["says"]]
        extra.append(f"the wind, {_pct(f['bare']['share_of_strength'])} bare and {_pct(f['sheet']['share_of_strength'])} as a sheet ({word})")
    lost_n = next((n for n in notes if n.get("check") == LOST), None)
    if lost_n:
        extra.append("one piece lost, " + ("unchanged: no one loss brings anything down (a measure)" if lost_n["says"] == "fine" else "unchanged: a loss still brings something down (no)" if lost_n["says"] == "no" else "unchanged"))
    if not extra:
        return
    first = stated["moves"][0]
    a = stated["_after"][0]
    old = f"After it: {'; '.join(a['clauses'])}."
    new = f"After it: {'; '.join(a['clauses'] + extra)}."
    first["words"] = first["words"].replace(old, new, 1)
    stated["text"] = stated["text"].replace(old, new, 1)


WORST_NAMED = (PEOPLE, LOST, LIVING)  # one note each, whose `about` named the timbers worst off in it: they are kept in "names", and the note is about the whole


def kind_of(note: dict) -> str:
    """The note's own kind, a short fixed word: never a figure, a year or a case. With its check and what it is about (sorted), it names the
    note within one answer, and stays the same when only its figures change (a different timber moving most is the same note, its figures
    naming the timber)."""
    if note.get("kind"):
        return note["kind"]
    check, about, fig = note.get("check"), note.get("about") or [], note.get("figures") if isinstance(note.get("figures"), dict) else {}
    if check == CHECK:
        return "could_not_work_it_out" if (note.get("text") or "").startswith("The standing sieve could not") else "moves_or_bends_most" if about else "stands"
    if check == WIND:
        return "site" if about else "wind"
    if check == FEET:
        return "tie" if any(isinstance(v, dict) and "pulled_kn" in v for v in fig.values()) else "foot"
    if check == SENSORS:
        return "where_to_sense" if "tell_apart" in fig else "sees" if about else "nowhere_reads"
    if check == BONDS:
        return "bonds" if not about else "stem_unjoined" if isinstance(fig.get("tried"), bool) else "bond_does"
    return {STATING: "stating", LOST: "one_lost", PEOPLE: "people", CONTAINERS: "weight", FORCES: "carries", LIVING: "trees_add", ENGINEER: "unseen",
            JOINS: "join_most", SPARE: "spare"}.get(check, "note")


def _kinds(notes: list) -> None:
    """Every note its kind (in place); a check that says one kind for several stretches of years takes each stretch's first phase on it
    (stands.y0, stands.y10: a phase's name, which a change of figures leaves alone)."""
    for n in notes:
        if n.get("check") in WORST_NAMED and n.get("about"):
            n["names"], n["about"] = list(n["about"]), []
        n["kind"] = kind_of(n)
    phases = {}
    for n in notes:
        phases.setdefault((n["check"], n["kind"]), set()).add(n.get("phase"))
    for n in notes:
        if len(phases[(n["check"], n["kind"])]) > 1 and n.get("phase"):
            n["kind"] = f"{n['kind']}.{n['phase']}"


def note_key(note: dict) -> tuple:
    """What names a note within one answer: its check, its kind, what it is about."""
    return (note.get("check"), note.get("kind"), tuple(sorted(note.get("about") or [])))


def short_of(note: dict) -> str | None:
    """The kind of trouble an open note is about, in at most eight plain words, with no ids or figures: the same words for every note of that kind from that check. None for a fine note."""
    if note.get("says") not in ("no", "costs", "unknown"):
        return None
    check, says, text, fig = note.get("check"), note["says"], note.get("text") or "", note.get("figures") or {}
    if check == CHECK:
        if text.startswith("The standing sieve could not work it out"):
            return "the standing sieve could not work it out"
        if note.get("about"):
            if says == "no":
                return "this timber is bent past its strength"
            return "this timber falls in some cases" if "falls" in text.split("; at best")[-1] or "It falls" in text else "a sieve cannot say this timber holds"
        if says == "no":
            return "falls in every case tried" if "falls in every case" in text else "bent past its strength under its own weight"
        if "falls whenever its joints are pins" in text:
            return "falls when its joints are pins"
        if "whenever its feet are pins" in text:
            return "falls when its feet are pins"
        return "stands, but a sieve cannot say it holds"
    if check == LOST:
        return "losing one piece makes it fall" if says == "no" else "losing one piece doubles the movement"
    if check == WIND:
        if note.get("waits_on") == "site":
            return "may fix to the neighbour: the site's to say"
        if (note.get("figures") or {}).get("fixing") == NO_FIXING:
            return "tied where nothing may be fixed"
        if WIND_FIGURE in text and "gives no wind pressure" in text:
            return "the book gives no wind to ask"
        return "even bare, a wind may break it" if says == "no" else "a wind as a sheet may break it"
    if check == ENGINEER:
        return "no engineer has seen it"
    if check == CONTAINERS:
        return note.get("short") or "a container may break what carries it"
    if check == PEOPLE:
        if says == "no":
            return "one person may break it"
        return "someone leaning on it may break it" if fig.get("worst_kind") == "leaned" else "someone hanging from it may break it"
    if check == JOINS:
        return "an open meeting could be joined"
    if check == SPARE:
        return "the trees could take over a timber"
    if check == BONDS:
        return "a stem is joined to nothing" if "joined to nothing" in text else "a bond would let the trees take part"
    if check == LIVING:
        return "the plants' voice could not be asked" if "could not be asked" in text else "whether the trees hold it is open"
    if check == SENSORS:
        if says == "costs":
            return "a sensor sits where it sees little"
        if "cannot be worked out" in text:
            return "a sensor's place cannot be found"
        if note.get("moves"):
            return "no sensor tells the two bounds apart"
        return "what a sensor would read is not said"
    return "the standing sieve leaves this open"


def waits_on(note: dict) -> str | None:
    """Who must answer a note next: the designer where a commanded offer (state a foot, state a joint, a join, a section, a bond) would change the answer;
    the engineer where it is whether something holds and no move settles it; nobody where it is fine. Never the maker: whether a thing can be made is not asked here."""
    if note.get("says") == "fine":
        return None
    if any(isinstance(m, dict) and (m.get("command") or m.get("commands")) for m in note.get("moves") or []):
        return "designer"
    return "engineer"


ONLY_KEYS = {CHECK: "timber", LOST: "timber", STATING: "timber", JOINS: "joins", LIVING: "living", SENSORS: "sensors", SPARE: "spare", BONDS: "bonds",
             FEET: "feet", FORCES: "feet", WIND: "wind", PEOPLE: "people", CONTAINERS: "containers", ENGINEER: "engineer"}  # a check named in --only, and the work it is part of


def only_keys(only) -> set | None:
    """The works asked for by `only` (check ids such as standing.timber, or bare words such as timber), and what they cannot be said without:
    people and containers read the timber's (whether stating is open), feet read the year-by-year bounds and the wind. None where everything is asked."""
    if only is None:
        return None
    words = [w.strip() for w in (only.split(",") if isinstance(only, str) else only) if w and w.strip()]
    keys = set()
    for w in words:
        key = ONLY_KEYS.get(w) or ONLY_KEYS.get(f"standing.{w}") or (w if w in set(ONLY_KEYS.values()) else None)
        if key is None:
            raise StandingError(f"--only names checks of this voice ({', '.join(sorted(ONLY_KEYS))}), not {w!r}")
        keys.add(key)
    return keys


NEEDS = {"timber": {"wind"}, "people": {"timber"}, "containers": {"timber"}, "feet": {"wind", "living"}, "spare": {"living"}, "bonds": {"spare", "living"}, "sensors": {"living"}}
# what each work reads of another's, so that a check asked alone gives the very note it gives with the rest: what stating settles (a timber note) says what the
# wind would then say; people and containers say whether stating is open; the feet carry the wind's figures and the year-by-year bounds


def needed_by(asked: set) -> set:
    """`asked` and everything it reads, all the way down."""
    out, todo = set(asked), list(asked)
    while todo:
        for k in NEEDS.get(todo.pop(), ()):
            if k not in out:
                out.add(k)
                todo.append(k)
    return out


# --- an offer tried against a want of movement or frequency ----------------------------------------

WANT_TRIALS = 6  # the most offers tried against the movement and frequency wants in one answer, each a solve of every year: this tool's own cap
WANT_BOUNDS = {"timber-alone": ("lower",), "trees-at-most": ("upper",), "structure": ("lower", "upper")}  # what a `moves` or `hums` want is of, and the bounds of standing.living it reads
WANT_SIDE_WORDS = {"lower": "low", "upper": "high"}  # timber alone is the low end of would.before and would.after, the trees at their most the high end


def _want_figure(notes: list, want: dict) -> dict | None:
    """What a `moves` or `hums` want reads of standing.living's notes, as the wants check reads it: for the want's year, each bound it is of, the kindest case that stands (mm) or the
    first frequency (Hz). {"lower": v, "upper": v}, where the trees count for nothing by then the upper is the lower; None where the year has no note or a bound has no figure."""
    note = next((n for n in notes if n.get("check") == LIVING and n.get("phase") == want.get("by")), None)
    sides = WANT_BOUNDS.get(want.get("of"))
    if note is None or sides is None:
        return None
    f = note.get("figures") or {}
    got = {"lower": f.get("lower"), "upper": f.get("upper") if isinstance(f.get("upper"), dict) else f.get("lower")}
    out = {}
    for side in sides:
        b = got[side] if isinstance(got[side], dict) else {}
        if want["what"] == "hums":
            v = b.get("frequency_hz")
        else:
            standing_ = [c["move_m"] for c in b.get("cases") or [] if isinstance(c, dict) and c.get("stands") and isinstance(c.get("move_m"), (int, float))]
            v = min(standing_) * 1000.0 if standing_ else None
        if not isinstance(v, (int, float)) or not math.isfinite(v):
            return None  # it falls in every case, or the bound has no frequency: nothing to set before against after
        out[side] = float(v)
    return out


def _want_gap(want: dict, fig: dict) -> float:
    """How far a figure is from what the want asks, in its unit: 0 where every bound it reads is within it."""
    least, most = want.get("least"), want.get("most")
    return sum(max(0.0, (least - v) if isinstance(least, (int, float)) else 0.0, (v - most) if isinstance(most, (int, float)) else 0.0) for v in fig.values())


def _want_span(fig: dict):
    """A want's figure as would.before or would.after: a number for one bound, {"low", "high"} for both (timber alone low, the trees at their most high)."""
    if len(fig) == 1:
        return round(next(iter(fig.values())), 4)
    return {WANT_SIDE_WORDS[k]: round(v, 4) for k, v in fig.items()}


def _join_of(command: str) -> dict | None:
    """The meeting a `join` command states, read back from the command: {"id", "what", "joins"}; None where it is not one."""
    words = command.split()
    if "join" not in words:
        return None
    i = words.index("join")
    try:
        mid, ends = words[i + 2], [w for w in words[i + 3:] if not w.startswith("--")][:2]
        joins = [{"line": e.rsplit("@", 1)[0], "at_m": float(e.rsplit("@", 1)[1])} for e in ends]
    except (IndexError, ValueError):
        return None
    what = next((w.split("=", 1)[1] for w in words if w.startswith("--what=")), None)
    return {"id": mid, "what": what, "joins": joins} if len(joins) == 2 else None


def wants_tried(s: Structure, found, plants, book: Book, said: dict, folder: str | None = None) -> None:
    """Every join and bond this sieve offers, tried against each `moves` or `hums` want the design states and does not meet: the offer made on a copy, standing.living asked
    again, and the want's own figure (its year, its bound, the kindest case that stands) set before against after. An offer that brings it nearer what is wanted carries
    would = {"against": <want id>, "before", "after", "unit"} (a copy of the offer for every further want); what was tried is said on the first note as wants_tried."""
    from dataclasses import replace as _replace

    wants = movement_wants(s)
    living_notes = said.get("living", ([], []))[1]
    offering = [n for key in ("joins", "bonds") for n in said.get(key, ([], []))[1]]
    if not wants or not living_notes or not offering or (s.living_members and not isinstance(plants, dict)):
        return
    plants = plants if isinstance(plants, dict) else {}  # no stem: nothing of the plants is read
    open_ = []
    for w in wants:
        fig = _want_figure(living_notes, w)
        if fig is not None and _want_gap(w, fig) > 0:
            open_.append((w, fig))
    if not open_:
        return
    candidates, seen = [], set()
    for n in offering:
        for mv in n.get("moves") or []:
            if mv.get("do") in ("join", "bond") and mv.get("command") and mv["command"] not in seen:
                seen.add(mv["command"])
                candidates.append((n, mv))
    tried = candidates[:WANT_TRIALS]
    if not tried:
        return
    after_of = {}
    for n, mv in tried:
        if mv["do"] == "join":
            meeting = _join_of(mv["command"])
            if meeting is None:
                continue
            s2 = _replace(s, meetings=list(s.meetings) + [meeting])
        else:
            s2 = _replace(s, bonds=list(s.bonds) + [_bond_of(mv)])
        after_of[mv["command"]] = living(s2, found, plants, book, None, folder, None)[1]  # no state: a copy has no grown run of its own
    for w, before in open_:
        unit = "Hz" if w["what"] == "hums" else "mm"
        cured = 0
        for n, mv in tried:
            notes_after = after_of.get(mv["command"])
            after = None if notes_after is None else _want_figure(notes_after, w)
            if after is None or _want_gap(w, after) >= _want_gap(w, before) * (1 - MEASURABLE):
                continue  # it does not bring this want measurably nearer: not offered under it
            would = {"against": w["id"], "before": _want_span(before), "after": _want_span(after), "unit": unit}
            if isinstance(mv.get("would"), dict) and mv["would"].get("against"):
                n["moves"].append(dict(mv, would=dict(mv["would"], **would)))  # a further want: a copy of the offer, the same command
            else:
                mv["would"] = dict(mv.get("would") or {}, **would)
            cured += 1
        kinds = sorted({mv["do"] for _, mv in tried})
        offering[0].setdefault("wants_tried", {})[w["id"]] = {
            "tried": len(tried), "cured": cured, "untried": max(0, len(candidates) - len(tried)),
            "words": ((f"the one offered {kinds[0]} was made on a copy and asked again" if len(tried) == 1 else
                       f"{len(tried)} offered {' and '.join(k + 's' for k in kinds)} were each made on a copy and asked again")
                      + (f" ({len(candidates) - len(tried)} more not tried: at most {WANT_TRIALS} an answer, a cap of this tool's own)" if len(candidates) > len(tried) else ""))}


def answer(folder, every_spare: bool = False, part: str | None = None, only=None) -> dict:
    """The voice's answer about a working folder: the whole, or one part of it (`part` "is" or "would"). Whatever goes wrong is told as one unknown note, in words.

    `only` asks a named few of its checks (standing.timber,standing.people), running nothing else that they do not read: each note is the
    note the whole would give, asked on its own (what it reads of another check's work is worked out too, and named in `pulled_in`), and
    `took_by` says how long each work took. Within one answer a frame asked again under the same case is solved once (see _SOLVED)."""
    import json
    import subprocess
    import time

    global _SOLVED
    began = time.perf_counter()
    _counted_work_reset()
    _SOLVED = {}  # emptied again on the way out: nothing kept from one answer to the next
    try:
        return _answer(folder, every_spare, part, only, began)
    finally:
        _SOLVED = None


def _answer(folder, every_spare, part, only, began) -> dict:
    import json
    import subprocess
    import time

    folder = Path(folder)
    is_, would = part in (None, "is"), part in (None, "would")
    asked = only_keys(only)
    run = None if asked is None else needed_by(asked)
    took_by = {}

    def want(*keys) -> bool:  # worked out: asked, or read by what was asked
        return run is None or any(k in run for k in keys)

    def said_out(key) -> bool:  # given back
        return asked is None or key in asked

    def timed(key, fn):
        t0 = time.perf_counter()
        out = fn()
        took_by[key] = round(time.perf_counter() - t0, 3)
        return out
    try:
        of = N.state(folder)
    except OSError:
        of = ""
        trouble = f"The folder {folder.name} cannot be read as a structure (it holds no structure.json and centrelines.json), so nothing can be said of whether its timber stands."
    else:
        trouble = None
    checks, notes, paint = [], [], {}
    if trouble is None and not BOOK_PATH.exists():
        trouble = f"There is no book of figures for the timber ({_book_words()}), so nothing can be said of whether it stands: no figure is used without a book."
    if trouble is None:
        asking = None
        try:
            from . import meetings, voices

            s = structure.read(folder, sound=False)
            needs_plants = (is_ and want("living", "feet")) or (would and want("sensors", "spare", "bonds"))
            if s.living_members and s.phases and voices.VOICES.get("plants") and needs_plants:  # the plants' voice is asked at once, and heard after the timber is solved
                try:
                    asking = subprocess.Popen([*voices.VOICES["plants"]["run"], str(folder)], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, **voices._quiet())
                except OSError as error:
                    asking = f"it could not be started: {type(error).__name__}"
            book = read_book(BOOK_PATH)
            found = meetings.find(s)
            said = {}  # each check's (checks, notes), put in the whole's order at the end

            if is_ and want("timber"):
                c, n, paint = timed("timber", lambda: check(s, found, book=book, folder=_folder_words(folder)))
                said["timber"] = (c, n)
            if would and want("joins"):
                spans = stretches(s)
                last_timber = s if spans is None else in_phase(s, spans[-1][1])
                said["joins"] = timed("joins", lambda: joins(last_timber, found if spans is None else meetings_in(found, spans[-1][1]), book, _folder_words(folder), None if every_spare else JOINS_BUDGET_S))
            plants, kept = None, None
            if asking is not None:
                if isinstance(asking, str):
                    plants = asking
                else:
                    try:
                        out, _ = asking.communicate(timeout=PLANTS_TIMEOUT_S)
                        plants = json.loads(out.decode("utf-8")) if asking.returncode == 0 else f"it stopped with exit code {asking.returncode}"
                    except subprocess.TimeoutExpired:
                        asking.kill()
                        plants = f"it did not answer within {PLANTS_TIMEOUT_S:g} s"
                    except ValueError:
                        plants = "it did not print one JSON object"
                kept = {}
                said["living"] = timed("living", lambda: living(s, found, plants, book, kept, _folder_words(folder), of))  # what would change it reads the bounds too
            elif not s.living_members and s.phases and movement_wants(s) and ((is_ and want("living")) or (would and want("joins"))):
                said["living"] = timed("living", lambda: living(s, found, {}, book, None, _folder_words(folder), of))  # no stem: timber alone, for the wants that read it; no plant is asked
            if would and want("sensors") and (s.sensors or s.living_members):
                said["sensors"] = sensors(s, found, plants, book, kept, _folder_words(folder))
            if would and plants is not None and want("spare", "bonds"):
                spare_cache = {}
                said["spare"] = spare(s, found, plants, book, kept, _folder_words(folder), of, every_spare, spare_cache)
                said["bonds"] = bonds(s, found, plants, book, kept, _folder_words(folder), of, every_spare, spare_cache, None, said["spare"][1])
            if would and "living" in said and want("joins", "bonds"):
                timed("wants", lambda: wants_tried(s, found, plants, book, said, _folder_words(folder)))  # a join or bond offered, tried against a movement or frequency want
            if is_:
                if want("feet"):
                    said["feet"] = timed("feet", lambda: feet_and_forces(s, kept or timber_bounds(s, found, book), book))
                if want("wind"):
                    wc, wn, wind_feet = timed("wind", lambda: wind(s, found, book, _folder_words(folder)))
                    said["wind"] = (wc, wn + barred_tie_notes(s, _folder_words(folder), [book.get(f) for f in FIGURES]))
                    if "feet" in said:
                        _feet_in_wind(said["feet"][1], wind_feet)
                        _held_in(said["feet"][1], timed("hold", lambda: hold_offers(s, found, book, wind_feet, _folder_words(folder))), s)
                open_ = any(n.get("check") == STATING for n in said.get("timber", ([], []))[1])
                if want("people"):
                    said["people"] = timed("people", lambda: people(s, found, book, _folder_words(folder), stated_open=open_))
                if want("containers"):
                    said["containers"] = timed("containers", lambda: containers(s, found, book, _folder_words(folder), stated_open=open_))
            mine = ("timber", "wind", "people", "containers", "living", "feet") if part == "is" else ("joins", "sensors", "spare", "bonds") if part == "would" else ("timber", "wind", "people", "containers", "joins", "living", "sensors", "spare", "bonds", "feet")
            if is_:  # what stating settles reads the wind's and the loss's notes: put in before any is left out
                _after_from_the_others([n for key in mine for n in said.get(key, ([], []))[1]])
            for key in mine:
                if not said_out(key):  # read by what was asked, not asked itself
                    continue
                c, n = said.get(key, ([], []))
                checks, notes = checks + c, notes + n
        except Exception as error:  # noqa: BLE001  a voice answers in words, never with a traceback
            if isinstance(asking, subprocess.Popen) and asking.poll() is None:
                asking.kill()
            import traceback
            where = [f"{Path(f.filename).name}:{f.lineno} {f.name}" for f in traceback.extract_tb(error.__traceback__)][-3:]  # where, without a path, so it can be found again
            trouble = _scrub(f"The standing sieve could not work it out: {type(error).__name__}: {error} (at {', '.join(where)})", folder)
            checks, notes, paint = [], [], {}
    if trouble is not None:
        notes = [N.note(CHECK, [], "unknown", trouble)]
        checks = [{"id": CHECK, "asks": ASKS, "book": None, "lines": {w: 0 for w in N.SAYS}}]
    if is_ and trouble is None and (checks if asked is None else "engineer" in asked):  # once, for the whole: whatever this sieve finds, the engineer's look is still to come
        checks.append({"id": ENGINEER, "asks": ASKS_ENGINEER, "book": None})
        notes.append(N.note(ENGINEER, [], "unknown", "No engineer has seen it. Every figure here is a rough sieve's: an engineer checks the whole, its joints, its feet and the loads on it, before it is built.",
                            {}) | {"waits_on": "engineer", "short": "no engineer has seen it"})
    _kinds(notes)
    for n in notes:
        n.pop("_after", None)
        if n.get("echo_of") == STATING and n.get("says") == "unknown":  # unknown only for want of stating: it waits on whoever states, as standing.stated does
            n["waits_on"] = "designer"
        if "waits_on" not in n:  # a note that names who it waits on (the site, for a tie) keeps it
            n["waits_on"] = waits_on(n)
        if "short" not in n and short_of(n):
            n["short"] = short_of(n)
    return {"schema": VOICE_SCHEMA, "voice": PARTS.get(part, VOICE), "of": of, "made_by": made_by(part), "took_s": round(time.perf_counter() - began, 3), "took_by": took_by, **({"only": sorted(asked), "pulled_in": sorted(run - asked)} if asked is not None else {}), "work": dict(WORK), "checks": checks, "notes": notes, "paint": paint if is_ else {}}


def main(argv) -> int:
    import json
    import sys

    every = "--spare=all" in argv
    part = next((a.split("=", 1)[1] for a in argv if a.startswith("--part=")), None)
    only = next((a.split("=", 1)[1] for a in argv if a.startswith("--only=")), None)
    argv = [a for a in argv if a != "--spare=all" and not a.startswith("--part=") and not a.startswith("--only=")]
    if len(argv) != 1 or part not in (None, *PARTS):
        print("python bower/standing.py <working folder> [--part=is|would] [--spare=all] [--only=standing.timber,standing.people]", file=sys.stderr)
        return 2
    try:
        only_keys(only)
    except StandingError as error:
        print(error, file=sys.stderr)
        return 2
    if MISSING is not None:
        print(f"The standing sieve needs numpy and scipy, and the Python that ran it lacks one: {MISSING}", file=sys.stderr)
        return 1
    print(json.dumps(answer(argv[0], every, part, only)))
    return 0


_bound, _meetings_in, _shear_ratio_figure = bound_of, meetings_in, shear_ratio_figure  # the old names, kept working

if __name__ == "__main__":
    import sys

    sys.exit(main(sys.argv[1:]))
