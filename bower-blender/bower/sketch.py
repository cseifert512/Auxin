"""A sketch of a structure folder in about a second, with no Blender: a picture an agent at the table can look at after any move.

    python -m bower.sketch <folder> --out=<file.png> [--view=<id>] [--from=<azimuth,elevation>]
        [--about=<id>] [--note=<n>] [--phase=<id>] [--check=<id>] [--marks] [--stems=known|planned|bought] [--size=1400x900]
    python -m bower.sketch <folder> --turn=<n> --out=<stem> [--sheet] [the same choices]

It needs Pillow and numpy (Blender's own Python has numpy but not Pillow: run it from the
machine's Python). It is a sketch, not a rendering: flat faces from one light, painted back
to front, drawn at twice the size and shrunk for smooth edges.

What it draws, from the folder alone (structure.json, centrelines.json, and notes.json where
there is one):
    the ground   a faint disc, with a north tick where the site gives north (`north_deg`)
    timber       each line as its real section swept along it: four faces between stations of
                 the line as filed, the frames meetings.py measures, so a twist reads
    cables       thin lines
    stems        round tubes at their thickness in the year shown: the notes' `stems` where
                 they give one, else the stock, as the window draws them (--stems=known); with
                 --stems=planned at the target each is meant to reach by then (its counts), the
                 default with --marks --check=room.stems or a --note on a room note, since that
                 is the thickness those notes are about; with --stems=bought, as bought
    bonds        bands where their two ends meet, as the window draws them
    beds, plants beds as discs on the ground; each plant a small green mark at its bed
    sensors      small blue marks
    a person     a plain standing figure 1.7 m tall, beside the structure and never in front
    a line not there in the year shown is a faint ghost.

Timber is a pale neutral and stems a bark brown; over them, what the checks say (on a stem,
as a line laid over it, as the window does, since a painted stem vanishes into its rib): the notes'
`paint` (one check's own with --check; with the year's `paint_by_phase` merged in where
there is one), in the window's colours. With --marks every note that carries `at` gets a
numbered dot, and a strip under the picture (which makes it taller than --size) lists each
number, word and the start of its text; with --about only the notes about that thing, and
with --check only that check's.

The camera: a view from structure.json (the first where none is named); --from orbits the
middle of everything, from a compass bearing (0 from the north, 90 from the east) and a
height in degrees, at a distance that fits it all; --about looks at one thing from the
least hidden of eight bearings, close enough that it fills about a third of the picture.
The year shown is --phase, else the view's year where a phase has it, else the first phase.
"""
from __future__ import annotations

import json
import math
import re
import sys
import textwrap
import time
from pathlib import Path

import numpy as np

from . import notes as N
from . import structure
from .structure import Structure, StructureError

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:  # said in words by the command
    Image = ImageDraw = ImageFont = None

# The window's colours for what the checks say, copied from bower/blender_table.py (SAID and FINE_LINE), which needs Blender and is not imported here.
SAID = {"costs": (0.95, 0.60, 0.08), "no": (0.84, 0.15, 0.13), "unknown": (0.52, 0.45, 0.82)}
FINE = (0.18, 0.86, 0.36)  # blender_table.py FINE_LINE: fine, where a mark or a cable's line is coloured
# The window's bond band, copied from bower/blender_structure.py (BOND_BAND, STEM_UNSIZED_MM), which needs Blender.
BOND_BAND = {"clear": 1.15, "wall": 0.18, "least_m": 0.004}
STEM_UNSIZED_MM = 4.0

TIMBER = (0.87, 0.84, 0.77)  # a pale neutral
BARK = (0.45, 0.31, 0.19)  # a bark brown
LIGHT_BARK = (0.80, 0.66, 0.48)  # a clearly lighter bark: the second of two stems told apart
BED = (0.55, 0.45, 0.36)
PLANT = (0.20, 0.55, 0.22)
SENSOR = (0.15, 0.40, 0.85)
PERSON = (0.58, 0.58, 0.60)
CABLE = (0.38, 0.40, 0.43)
MEASURE = (0.55, 0.55, 0.58)  # a note that measures and does not judge
SKY = (0.975, 0.975, 0.965)
GROUND = (0.915, 0.92, 0.895)
LIGHT = (-0.35, -0.55, 0.76)  # from high in the south-west
GHOST_ALPHA = 0.22
RIM = 2  # a face edged only where it turns away from the eye: an outline
LETTER_WORD = {"f": "fine", "c": "costs", "n": "no", "u": "unknown"}
STEP_M = 0.1  # how far apart a line's stations are drawn
STEM_STEP_M = 0.1
STEM_SIDES = 8
SENSOR_WIDTH_MM = 36.0  # a camera's sensor width, as Blender's default
BEARINGS = ((0, "north"), (45, "north-east"), (90, "east"), (135, "south-east"), (180, "south"), (225, "south-west"), (270, "west"), (315, "north-west"))
STRIP_ROW_PX = 22
LABEL_WAYS = (-90, -60, -120, -30, -150, 0, 180, 30, 150, 60, 120, 90, -75, -105, -45, -135)  # where a label is moved to, degrees from the right, the picture's y downward
TEXT_CHARS = 70
ROOM_CHECK = "room.stems"  # bower/room.py's check, whose notes judge each stem at the thickness it is meant to reach


class SketchError(ValueError):
    """A sketch that cannot be drawn as asked, in words."""


# --- what is drawn ------------------------------------------------------------------------


class _Scene:
    """Everything to draw, as quads (four corners each), segments (cables) and the points each thing has, for finding it."""

    def __init__(self):
        self.quads, self.colours, self.out, self.edged, self.ghost, self.owners = [], [], [], [], [], []
        self.unsized = []  # stems drawn as bought because nothing gives their thickness in the year shown
        self.planned = []  # stems drawn at the thickness each is meant to reach
        self.segments = []  # (a, b, colour)
        self.over = []  # (a, b, colour): lines laid over everything, as the window lays one over a painted stem
        self.points = {}  # thing id -> list of points

    def quad(self, corners, colour, outward, edged=False, ghost=False, owner=None):
        self.quads_of(np.asarray([corners], dtype=float), np.asarray([colour], dtype=float), np.asarray([outward], dtype=float), edged, ghost, owner)

    def quads_of(self, corners, colours, outward, edged=False, ghost=False, owner=None):
        """Many quads at once: corners (k, 4, 3), colours (k, 3), outward (k, 3)."""
        k = len(corners)
        self.quads.append(corners)
        self.colours.append(np.broadcast_to(np.asarray(colours, dtype=float), (k, 3)))
        self.out.append(outward)
        self.edged.append(np.full(k, int(edged)))
        self.ghost.append(np.full(k, ghost))
        self.owners.append(np.full(k, "" if owner is None else str(owner), dtype=object))

    def arrays(self):
        if not self.quads:
            return np.zeros((0, 4, 3)), np.zeros((0, 3)), np.zeros((0, 3)), np.zeros(0, int), np.zeros(0, bool), np.zeros(0, dtype=object)
        return tuple(np.concatenate(x) for x in (self.quads, self.colours, self.out, self.edged, self.ghost, self.owners))

    def recolour(self, owner: str, colour):
        """One thing's faces in one colour, with a thin dark edge along its outline."""
        for k, o in enumerate(self.owners):
            if len(o) and o[0] == owner:
                self.colours[k] = np.broadcast_to(np.asarray(colour, dtype=float), (len(o), 3))
                self.edged[k] = np.full(len(o), RIM)

    def fade_all_but(self, keep: set):
        """Everything that is not one of `keep` made a ghost."""
        self.ghost = [g | ~np.isin(o, list(keep)) for g, o in zip(self.ghost, self.owners)]
        self.segments = [(a, b, c, o) if o in keep else (a, b, tuple(1 - (1 - x) * GHOST_ALPHA for x in c), o) for a, b, c, o in self.segments]
        self.over = [x for x in self.over if x[3] in keep]

    def merge(self, other: "_Scene"):
        for name in ("quads", "colours", "out", "edged", "ghost", "owners", "segments", "over"):
            getattr(self, name).extend(getattr(other, name))
        for thing, pts in other.points.items():
            self.place(thing, pts)

    def place(self, thing, pts):
        self.points.setdefault(thing, []).extend(tuple(p) for p in pts)


def _letters(paint: dict, thing: str):
    entry = paint.get(thing)
    if not isinstance(entry, dict) or not entry.get("says"):
        return None
    return entry.get("step_m") or 0.0, entry["says"]


def _colour_at(letters, along: float, own):
    if letters is None:
        return own
    step, says = letters
    k = 0 if step <= 0 else min(len(says) - 1, max(0, round(along / step)))
    word = LETTER_WORD.get(says[k], "fine")
    return own if word == "fine" else SAID[word]


def _unit(v):
    n = np.linalg.norm(v)
    return v / n if n > 1e-12 else v


def _tube(scene: _Scene, pts: list, radius: float, colour_of, thing: str, ghost=False):
    """A round tube through points: STEM_SIDES faces between rings, its frame carried along so it does not twist."""
    p = np.asarray(pts, dtype=float)
    if len(p) < 2:
        return
    t = np.gradient(p, axis=0)
    t = t / np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-12)
    ref = np.array([0.0, 0.0, 1.0]) if abs(t[0][2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    n = _unit(np.cross(t[0], ref))
    angles = np.arange(STEM_SIDES) * 2 * math.pi / STEM_SIDES
    ns, bs = np.empty_like(p), np.empty_like(p)
    for i in range(len(p)):  # the frame carried along
        n = n - (n @ t[i]) * t[i]
        n = n / max(math.sqrt(n @ n), 1e-12)
        ns[i] = n
    bs = np.cross(t, ns)
    cos, sin = np.cos(angles), np.sin(angles)
    rings = p[:, None, :] + radius * (cos[None, :, None] * ns[:, None, :] + sin[None, :, None] * bs[:, None, :])  # (stations, sides, 3)
    along = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    k2 = np.roll(np.arange(STEM_SIDES), -1)
    corners = np.stack([rings[:-1], rings[1:], rings[1:][:, k2], rings[:-1][:, k2]], axis=2).reshape(-1, 4, 3)
    mids = np.repeat((p[:-1] + p[1:]) / 2.0, STEM_SIDES, axis=0)
    colours = np.repeat(np.asarray([colour_of((along[i] + along[i + 1]) / 2.0) for i in range(len(p) - 1)], dtype=float), STEM_SIDES, axis=0)
    scene.quads_of(corners, colours, corners.mean(axis=1) - mids, ghost=ghost, owner=thing)
    scene.place(thing, pts)


def _blob(scene: _Scene, centre, radius: float, colour, thing: str, height: float | None = None):
    """A small mark: an eight-sided double pyramid."""
    c = np.asarray(centre, dtype=float)
    h = radius if height is None else height
    ring = [c + radius * np.array([math.cos(a), math.sin(a), 0.0]) for a in (2 * math.pi * k / 8 for k in range(8))]
    top, bottom = c + [0, 0, h], c - [0, 0, h]
    for k in range(8):
        a, b = ring[k], ring[(k + 1) % 8]
        for apex in (top, bottom):
            scene.quad((a, b, apex, apex), colour, (a + b + apex) / 3.0 - c, owner=thing)
    scene.place(thing, [c])


def _disc(centre, radius: float, sides: int = 32):
    c = np.asarray(centre, dtype=float)
    return [c + radius * np.array([math.cos(a), math.sin(a), 0.0]) for a in (2 * math.pi * k / sides for k in range(sides))]


def _merged(paint: dict, more: dict) -> dict:
    """Two paints as one, the most pressing kept at each step: bower/table.py's merged_paint, copied so that this does not load the table."""
    out = dict(paint)
    for thing_id, entry in more.items():
        if thing_id not in out:
            out[thing_id] = dict(entry)
            continue
        long, short = sorted((out[thing_id], entry), key=lambda e: len(e["says"]), reverse=True)
        n, k = len(long["says"]), len(short["says"])
        nearest = [short["says"][0 if n == 1 or k == 1 else round(i * (k - 1) / (n - 1))] for i in range(n)] if k else list(long["says"])
        out[thing_id] = {"step_m": long["step_m"], "says": "".join(N.LETTER[N.worst((N.WORD[a], N.WORD[b]))] for a, b in zip(long["says"], nearest))}
    return out


def _paint(found: dict | None, phase: str | None, check: str | None) -> dict:
    found = found or {}
    if check is not None:
        by_check = found.get("paint_by_check") if isinstance(found.get("paint_by_check"), dict) else {}
        if check not in by_check and not any(c.get("id") == check for c in found.get("checks", []) if isinstance(c, dict)):
            known = sorted(set(by_check) | {c.get("id") for c in found.get("checks", []) if isinstance(c, dict) and c.get("id")})
            raise SketchError(f"The notes say nothing of a check {check!r}" + (f": the checks in them are {', '.join(known)}." if known else ", and there are no notes beside this folder."))
        return by_check.get(check, {})
    paint = found.get("paint") if isinstance(found.get("paint"), dict) else {}
    by_phase = found.get("paint_by_phase") if isinstance(found.get("paint_by_phase"), dict) else {}
    more = by_phase.get(phase) if phase and isinstance(by_phase.get(phase), dict) else {}
    return _merged(paint, more) if more else paint


def _thickness(s: Structure, found: dict | None, phase: str | None, member: dict) -> tuple[float | None, bool]:
    """A stem's thickness in the year shown, mm: the notes' low figure where they give one, else its stock's (as the window draws it); and whether it is known for that year."""
    told = (found or {}).get("stems")
    said = told.get(member["id"], {}).get(phase) if isinstance(told, dict) and isinstance(told.get(member["id"]), dict) and phase else None
    low = said.get("low_mm") if isinstance(said, dict) else None
    if isinstance(low, (int, float)) and not isinstance(low, bool) and low > 0:
        return float(low), True
    return structure.stock_diameter_mm(s, member), isinstance(said, dict) and said.get("from") == "stock"


STEMS = ("known", "planned", "bought")  # how thick the stems are drawn: as the notes know them for the year (else as bought), at the target each is meant to reach by then, or as bought


def _planned(s: Structure, member: dict, phase: str | None) -> float | None:
    """The thickness a stem is meant to reach (its counts target), where that is due at or before the year shown; else None."""
    counts = member.get("counts")
    d = counts.get("diameter_mm") if isinstance(counts, dict) else None
    if not isinstance(d, (int, float)) or isinstance(d, bool) or d <= 0:
        return None
    years = structure.phase_years(s)
    by = counts.get("by")
    if phase in years and by in years and years[by] > years[phase]:
        return None
    return float(d)


def build(s: Structure, found: dict | None = None, phase: str | None = None, check: str | None = None, stems: str = "known") -> _Scene:
    """Everything the sketch draws, for the year `phase` and the paint of `check` (all checks where None)."""
    scene = _Scene()
    paint = _paint(found, phase, check)
    years = structure.phase_years(s)
    for line in s.lines:
        filed = structure.as_filed(line)
        try:
            stations = filed.path.stations(STEP_M)
        except ValueError:  # its facing is not known: drawn as a tube on its centre line
            pts = [filed.path.point(k, t) for k in range(filed.path.segment_count) for t in np.linspace(0, 1, 12)]
            _tube(scene, pts, max(line.width, line.depth) / 2.0, lambda a: TIMBER, line.id)
            continue
        ghost = False
        if s.line_phases and phase in years:
            try:
                ghost = not structure.present(s, line.id, phase)
            except (KeyError, TypeError, AttributeError):
                ghost = False
        letters = _letters(paint, line.id)
        hw, hd = line.width / 2.0, line.depth / 2.0
        P = np.array([st.point for st in stations], dtype=float)
        W = np.array([st.width_axis for st in stations], dtype=float) * hw
        D = np.array([st.depth_axis for st in stations], dtype=float) * hd
        rings = np.stack([P + W + D, P - W + D, P - W - D, P + W - D], axis=1)  # (stations, 4 corners, 3)
        k2 = np.array([1, 2, 3, 0])
        corners = np.stack([rings[:-1], rings[1:], rings[1:][:, k2], rings[:-1][:, k2]], axis=2).reshape(-1, 4, 3)
        mids = np.repeat((P[:-1] + P[1:]) / 2.0, 4, axis=0)
        colours = np.repeat(np.asarray([_colour_at(letters, (a.s + b.s) / 2.0, TIMBER) for a, b in zip(stations, stations[1:])], dtype=float), 4, axis=0)
        scene.quads_of(corners, colours, corners.mean(axis=1) - mids, edged=True, ghost=ghost, owner=line.id)
        for i, back in ((0, -1.0), (len(stations) - 1, 1.0)):  # its two ends
            scene.quad(rings[i], _colour_at(letters, stations[i].s, TIMBER), back * np.asarray(stations[i].tangent, dtype=float), edged=True, ghost=ghost, owner=line.id)
        scene.place(line.id, P)

    for cable in s.cables:
        if not isinstance(cable, dict) or not isinstance(cable.get("id"), str):
            continue
        try:
            pts = structure.cable_points(s, cable, STEP_M)
        except (StructureError, KeyError, TypeError, ValueError):
            continue
        letters = _letters(paint, cable["id"])
        along = 0.0
        for a, b in zip(pts, pts[1:]):
            step = math.dist(a, b)
            colour = _colour_at(letters, along + step / 2.0, CABLE)
            colour = FINE if letters is not None and colour == CABLE else colour
            scene.segments.append((a, b, colour, cable["id"]))
            along += step
        scene.place(cable["id"], pts)

    diameters = {}
    for member in s.living_members:
        if not isinstance(member, dict) or not isinstance(member.get("id"), str):
            continue
        d, told = _thickness(s, found, phase, member)
        planned = _planned(s, member, phase) if stems == "planned" else None
        if stems == "bought":
            d, told = structure.stock_diameter_mm(s, member), True
        elif planned is not None:
            d, told = planned, True
            scene.planned.append(member["id"])
        if not told:
            scene.unsized.append(member["id"])
        diameters[member["id"]] = d
        try:
            run = structure.stem_points(s, member, d or 0.0, STEM_STEP_M)
        except (StructureError, KeyError, TypeError, ValueError):
            continue
        letters = _letters(paint, member["id"])
        pts = [p for _, p, _ in run]
        _tube(scene, pts, (d or STEM_UNSIZED_MM) / 2000.0, lambda a: BARK, member["id"])  # a stem keeps its bark: painted, it vanished into its rib in the window
        if letters is not None:  # what is said of it is a line laid over it, as in the window
            for (a0, p0, _), (a1, p1, _) in zip(run, run[1:]):
                colour = _colour_at(letters, (a0 + a1) / 2.0, None)
                if colour is not None:
                    scene.over.append((p0, p1, colour, member["id"]))

    for bond in s.bonds:
        if not isinstance(bond, dict) or not isinstance(bond.get("id"), str):
            continue
        try:
            place = _bond_place(s, bond, diameters)
        except (StructureError, KeyError, TypeError, ValueError, StopIteration):
            continue
        centre, axis, outer, height = place
        colour = _colour_at(_letters(paint, bond["id"]), 0.0, (0.93, 0.90, 0.80))
        _tube(scene, [centre - axis * height / 2.0, centre + axis * height / 2.0], outer, lambda a, colour=colour: colour, bond["id"])

    level = _level(s)
    beds = {}
    for bed in s.beds:
        if isinstance(bed, dict) and isinstance(bed.get("at_m"), list):
            at = np.array([bed["at_m"][0], bed["at_m"][1], level + 0.004])
            beds[bed.get("id")] = at
            ring = _disc(at, float(bed.get("radius_m") or 0.3), 24)
            for k in range(len(ring)):  # a flat disc, as a fan of thin quads
                scene.quad((at, ring[k], ring[(k + 1) % len(ring)], at), BED, np.array([0.0, 0.0, 1.0]), owner=bed.get("id"))
            scene.place(bed.get("id"), ring)
    for plant in s.plants:
        if isinstance(plant, dict) and plant.get("bed") in beds:
            _blob(scene, beds[plant["bed"]] + [0, 0, 0.06], 0.05, PLANT, plant.get("id"), 0.06)
    for sensor in s.sensors:
        if isinstance(sensor, dict):
            try:
                _blob(scene, structure.sensor_point(s, sensor), 0.025, SENSOR, sensor.get("id"))
            except (StructureError, KeyError, TypeError, ValueError):
                continue
    for module in s.modules:
        if isinstance(module, dict) and isinstance(module.get("members"), list):
            scene.place(str(module.get("id")), [p for x in module["members"] for p in scene.points.get(x, [])])
    return scene


def _bond_place(s: Structure, bond: dict, diameters: dict):
    """The window's band (bower/blender_structure.py bond_place): its middle, its axis, its outside radius, its height."""
    ends, points, sizes = structure.bond_ends(s, bond), [], []
    for end in ends:
        if "member" in end:
            member = end["member"]
            d = diameters.get(member["id"]) if diameters.get(member["id"]) is not None else end["diameter_mm"]
            point, tangent = structure._stem(s, member)[0](next(j["at_m"] for j in bond["joins"] if j.get("living") == member["id"]), d or 0.0)
            points.append((np.asarray(point, dtype=float), np.asarray(tangent, dtype=float)))
            sizes.append((d or STEM_UNSIZED_MM) / 2000.0)
        else:
            points.append((np.asarray(end["point"], dtype=float), np.asarray(end["tangent"], dtype=float)))
    (a, ta), (b, tb) = points
    between = b - a
    length = float(np.linalg.norm(between))
    axis = between / length if length > 1e-6 else np.cross(ta, tb)
    if np.linalg.norm(axis) < 1e-9:
        axis = np.cross(ta, [0.0, 0.0, 1.0]) if abs(ta[2]) < 0.9 else np.cross(ta, [1.0, 0.0, 0.0])
    r = max(sizes) if sizes else STEM_UNSIZED_MM / 2000.0
    inner = BOND_BAND["clear"] * r
    return (a + b) / 2.0, _unit(axis), inner + max(BOND_BAND["wall"] * r, BOND_BAND["least_m"]), length + r


def _level(s: Structure) -> float:
    ground = s.site.get("ground") if isinstance(s.site, dict) else None
    level = ground.get("level_m") if isinstance(ground, dict) else None
    return float(level) if isinstance(level, (int, float)) else 0.0


# --- the camera ---------------------------------------------------------------------------


class Camera:
    """Where the picture is seen from: a place, what it looks at, and a lens (perspective) or a width seen (ortho), for a picture `size` pixels."""

    def __init__(self, location, target, size, lens_mm: float = 35.0, ortho_m: float | None = None):
        self.location, self.target = np.asarray(location, dtype=float), np.asarray(target, dtype=float)
        self.size, self.lens_mm, self.ortho_m = size, lens_mm, ortho_m
        f = _unit(self.target - self.location)
        up = np.array([0.0, 0.0, 1.0]) if abs(f[2]) < 0.999 else np.array([0.0, 1.0, 0.0])
        r = _unit(np.cross(f, up))
        self.forward, self.right, self.up = f, r, np.cross(r, f)
        w, h = size
        self.focal = lens_mm / SENSOR_WIDTH_MM * max(w, h)  # the sensor fits the longer side, as Blender's does

    def to_camera(self, points):
        p = np.asarray(points, dtype=float) - self.location
        return np.stack([p @ self.right, p @ self.up, p @ self.forward], axis=-1)

    def project(self, points):
        """Each point's place in the picture, pixels from the top left, and its depth (m in front of the camera)."""
        c = self.to_camera(points)
        w, h = self.size
        if self.ortho_m is not None:
            k = w / self.ortho_m
            x, y = w / 2.0 + c[..., 0] * k, h / 2.0 - c[..., 1] * k
        else:
            z = np.maximum(c[..., 2], 1e-6)
            x, y = w / 2.0 + self.focal * c[..., 0] / z, h / 2.0 - self.focal * c[..., 1] / z
        return np.stack([x, y], axis=-1), c[..., 2]

    def half_angle(self) -> float:
        """Half the angle the shorter side of the picture sees."""
        return math.atan(min(self.size) / 2.0 / self.focal)


def _from_view(view: dict, size) -> Camera:
    if view.get("projection") == "ortho":
        return Camera(view["location_m"], view["target_m"], size, ortho_m=float(view.get("ortho_scale_m") or 10.0))
    return Camera(view["location_m"], view["target_m"], size, lens_mm=float(view.get("lens_mm") or 35.0))


def _orbit(centre, radius: float, bearing: float, height_deg: float, size, lens_mm: float = 35.0, fill: float = 1.0) -> Camera:
    """A camera on a bearing (degrees: 0 from the north, 90 from the east) and a height, looking at `centre`, far enough that a sphere of `radius` fills `fill` of the shorter side."""
    probe = Camera((0, -1, 0), (0, 0, 0), size, lens_mm)
    distance = radius / math.sin(probe.half_angle() * fill) * 1.05
    b, e = math.radians(bearing), math.radians(height_deg)
    way = np.array([math.sin(b) * math.cos(e), math.cos(b) * math.cos(e), math.sin(e)])
    return Camera(np.asarray(centre) + way * distance, centre, size, lens_mm)


def _middle(scene: _Scene, things=None):
    pts = np.array([p for thing, ps in scene.points.items() if things is None or thing in things for p in ps], dtype=float)
    if len(pts) == 0:
        return np.zeros(3), 1.0
    lo, hi = pts.min(axis=0), pts.max(axis=0)
    centre = (lo + hi) / 2.0
    return centre, max(float(np.linalg.norm(pts - centre, axis=1).max()), 0.25)


def _points(scene: _Scene, things=None):
    return np.array([p for thing, ps in scene.points.items() if (things is None and thing != "person") or (things is not None and thing in things) for p in ps], dtype=float)


def _in_the_way(scene: _Scene, cam: Camera, target, keep: set) -> int:
    """How many faces of other things lie between the camera and the target points, over where the target is drawn."""
    quads, _, _, _, _, owners = scene.arrays()
    if not len(quads) or not len(target):
        return 0
    txy, tz = cam.project(target)
    lo, hi = txy.min(axis=0), txy.max(axis=0)
    cxy, cz = cam.project(quads.mean(axis=1))
    inside = (cxy[:, 0] >= lo[0]) & (cxy[:, 0] <= hi[0]) & (cxy[:, 1] >= lo[1]) & (cxy[:, 1] <= hi[1]) & (cz > 0.05) & (cz < float(np.median(tz)))
    return int(np.count_nonzero(inside & ~np.isin(owners, list(keep))))


def _fitted(scene: _Scene, cam: Camera, fill: float = 0.86, pts=None) -> Camera:
    """The camera moved along its line of sight until the points (everything drawn, where none are given) span `fill` of the picture."""
    pts = _points(scene) if pts is None else np.asarray(pts, dtype=float)
    if not len(pts):
        return cam
    w, h = cam.size
    lo, hi = pts.min(axis=0), pts.max(axis=0)
    target = (lo + hi) / 2.0
    cam = Camera(target - cam.forward * float(np.linalg.norm(cam.location - cam.target)), target, cam.size, cam.lens_mm, cam.ortho_m)
    for _ in range(5):
        xy, z = cam.project(pts)
        if np.any(z <= 0.05):
            cam = Camera(target - cam.forward * float(np.linalg.norm(cam.location - cam.target)) * 2.0, target, cam.size, cam.lens_mm, cam.ortho_m)
            continue
        span = max(np.abs(xy[:, 0] - w / 2.0).max() / (w / 2.0), np.abs(xy[:, 1] - h / 2.0).max() / (h / 2.0), 1e-3)
        distance = float(np.linalg.norm(cam.location - cam.target)) * span / fill
        cam = Camera(target - cam.forward * distance, target, cam.size, cam.lens_mm, cam.ortho_m)
    return cam


def _touching(s: Structure, found: dict | None, thing: str) -> set:
    """The things that touch one: what a stem is trained along and grows from, the bonds and plants on it; the stems and cables along a line and the lines it meets; what a bond or cable joins."""
    out = {thing}
    for m in s.living_members:
        if not isinstance(m, dict):
            continue
        if m.get("id") == thing:
            out |= {m.get("along"), m.get("after"), m.get("plant")}
        elif thing in (m.get("along"), m.get("after")):
            out.add(m.get("id"))
    for bond in s.bonds:
        if isinstance(bond, dict):
            joined = {j.get("living") or j.get("line") for j in bond.get("joins") or [] if isinstance(j, dict)}
            if thing in joined or bond.get("id") == thing:
                out |= joined | {bond.get("id")}
    for cable in s.cables:
        if isinstance(cable, dict) and thing in (cable.get("id"), cable.get("line")):
            out |= {cable.get("id"), cable.get("line")}
    for m in (found or {}).get("meetings", []) or []:
        lines = [e.get("line") for e in m.get("between", []) if isinstance(e, dict)] if isinstance(m, dict) else []
        if thing in lines:
            out |= set(lines)
    return {x for x in out if isinstance(x, str)}


# --- the figure ---------------------------------------------------------------------------


def _figure_at(foot, side) -> _Scene:
    """A standing figure 1.7 m tall, square to `side`."""
    fig = _Scene()
    up = np.array([0.0, 0.0, 1.0])
    paint = lambda a: PERSON  # noqa: E731
    for k in (-1, 1):
        _tube(fig, [foot + side * 0.09 * k, foot + side * 0.09 * k + up * 0.86], 0.06, paint, "person")  # legs
        _tube(fig, [foot + side * 0.23 * k + up * 1.40, foot + side * 0.27 * k + up * 0.82], 0.04, paint, "person")  # arms
    _tube(fig, [foot + up * 0.84, foot + up * 1.44], 0.17, paint, "person")  # body
    _ball(fig, foot + up * 1.585, 0.115, PERSON, "person")  # the head, its top at 1.70 m
    return fig


def _place_figure(scene: _Scene, cam: Camera, s: Structure, around=None) -> _Scene | None:
    """The figure beside the structure (or beside `around`, points), whole in the picture and in front of nothing; None where no place for it is found."""
    pts = _points(scene) if around is None else np.asarray(around, dtype=float)
    centre = (pts.min(axis=0) + pts.max(axis=0)) / 2.0
    side = _unit(np.array([cam.right[0], cam.right[1], 0.0])) if abs(cam.right[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    back = _unit(np.array([cam.forward[0], cam.forward[1], 0.0])) if np.linalg.norm(cam.forward[:2]) > 1e-6 else np.array([0.0, 1.0, 0.0])
    level = _level(s)
    quads, _, _, _, _, owners = scene.arrays()
    cxy, cz = cam.project(quads.mean(axis=1)) if len(quads) else (np.zeros((0, 2)), np.zeros(0))
    w, h = cam.size
    margin = 0.03 * min(w, h)
    best = None
    spans = {k: float(((pts - centre) @ (k * side)).max()) for k in (1, -1)}
    deep = float(((pts - centre) @ back).max())
    tries = [(k * side, spans[k] + gap, 0.0) for gap in (0.7, 1.4, 0.35) for k in (1, -1)] + [(k * side, spans[k] * f, deep + 0.6) for f in (0.6, 0.2) for k in (1, -1)]
    for way, out, behind in tries:
        foot = centre + way * out + back * behind
        foot[2] = level
        fig = _figure_at(foot, side)
        corners = np.concatenate(fig.quads).reshape(-1, 3)
        xy, z = cam.project(corners)
        if np.any(z <= 0.05) or xy[:, 0].min() < margin or xy[:, 0].max() > w - margin or xy[:, 1].min() < margin or xy[:, 1].max() > h - margin:
            continue
        lo, hi = xy.min(axis=0), xy.max(axis=0)
        hides = int(np.count_nonzero((cxy[:, 0] >= lo[0]) & (cxy[:, 0] <= hi[0]) & (cxy[:, 1] >= lo[1]) & (cxy[:, 1] <= hi[1]) & (cz > float(z.min())))) if len(cz) else 0
        if best is None or hides < best[0]:
            best = (hides, fig)
        if hides == 0:
            break
    return None if best is None else best[1]


def _ball(scene: _Scene, centre, radius: float, colour, thing: str):
    """A small round ball: eight bands of eight faces."""
    c = np.asarray(centre, dtype=float)
    lat = np.linspace(-math.pi / 2, math.pi / 2, 7)
    lon = np.linspace(0, 2 * math.pi, 9)
    grid = np.array([[c + radius * np.array([math.cos(a) * math.cos(b), math.cos(a) * math.sin(b), math.sin(a)]) for b in lon] for a in lat])
    corners = np.stack([grid[:-1, :-1], grid[1:, :-1], grid[1:, 1:], grid[:-1, 1:]], axis=2).reshape(-1, 4, 3)
    scene.quads_of(corners, colour, corners.mean(axis=1) - c, owner=thing)
    scene.place(thing, [c])


# --- drawing ------------------------------------------------------------------------------


def _font(px: int):
    try:
        return ImageFont.load_default(size=px)
    except TypeError:  # an older Pillow
        return ImageFont.load_default()


def _rgb(colour) -> tuple:
    return tuple(int(round(c * 255)) for c in colour)


def _word_colour(word: str):
    return MEASURE if word == "measure" else FINE if word == "fine" else SAID[word]


def draw(scene: _Scene, cam: Camera, s: Structure, ground: bool = True) -> "Image.Image":
    """The picture: the ground, the ghosts faintly, then every face back to front with flat shading and a thin darker edge, then the lines laid over stems."""
    w, h = cam.size
    big = Camera(cam.location, cam.target, (w * 2, h * 2), cam.lens_mm, cam.ortho_m)
    img = Image.new("RGB", (w * 2, h * 2), _rgb(SKY))
    pen = ImageDraw.Draw(img)
    centre, radius = _middle(scene)
    level = _level(s)
    if ground:
        ring = _disc((centre[0], centre[1], level), radius * 1.5, 72)
        xy, z = big.project(ring)
        if np.all(z > 0.05):
            pen.polygon([tuple(p) for p in xy], fill=_rgb(GROUND), outline=(205, 208, 198))
        north = s.site.get("north_deg") if isinstance(s.site, dict) else None
        if isinstance(north, (int, float)):
            a = math.radians(north)
            way = np.array([math.sin(a), math.cos(a), 0.0])
            tick = [np.array([centre[0], centre[1], level]) + way * radius * k for k in (1.38, 1.62, 1.75)]
            txy, tz = big.project(tick)
            if np.all(tz > 0.05):
                pen.line([tuple(txy[0]), tuple(txy[1])], fill=(120, 120, 115), width=4)
                pen.text(tuple(txy[2]), "N", fill=(110, 110, 105), font=_font(28), anchor="mm")
    quads, colours, out, edged, ghost, _ = scene.arrays()
    if len(quads):
        xy, z = big.project(quads)
        centres = quads.mean(axis=1)
        facing = (np.einsum("ij,ij->i", out, centres - cam.location) < 0) if cam.ortho_m is None else (out @ cam.forward < 0)
        keep = facing & np.all(z > 0.05, axis=1)
        normals = out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-12)
        light = np.asarray(LIGHT) / np.linalg.norm(LIGHT)
        fills = np.clip(colours * (0.62 + 0.38 * np.clip(normals @ light, 0.0, 1.0))[:, None], 0, 1)
        depth = z.mean(axis=1)
        eye = (cam.location - centres) if cam.ortho_m is None else -cam.forward[None, :]
        eye = eye / np.maximum(np.linalg.norm(eye, axis=1, keepdims=True), 1e-12)
        rim = np.abs(np.einsum("ij,ij->i", normals, eye)) < 0.4  # nearly edge-on: the outline
        f255, e255 = (fills * 255).astype(int), (fills * 0.62 * 255).astype(int)
        ghosts = np.nonzero(keep & ghost)[0]
        if len(ghosts):  # behind everything, faint
            layer, mask = Image.new("RGB", img.size, (0, 0, 0)), Image.new("L", img.size, 0)
            lp, mp = ImageDraw.Draw(layer), ImageDraw.Draw(mask)
            for i in ghosts[np.argsort(-depth[ghosts])]:
                corners = [tuple(p) for p in xy[i]]
                lp.polygon(corners, fill=tuple(f255[i]))
                mp.polygon(corners, fill=int(255 * GHOST_ALPHA))
            img = Image.composite(layer, img, mask)
            pen = ImageDraw.Draw(img)
        items = [(depth[i], 0, i) for i in np.nonzero(keep & ~ghost)[0]]
        if scene.segments:
            sxy, sz = big.project(np.asarray([[a, b] for a, b, _, _ in scene.segments], dtype=float))
            items += [(sz[i].mean(), 1, i) for i in range(len(scene.segments)) if np.all(sz[i] > 0.05)]
        items.sort(key=lambda it: -it[0])
        for _, kind, i in items:
            if kind == 0:
                corners = [tuple(p) for p in xy[i]]
                pen.polygon(corners, fill=tuple(f255[i]))
                if edged[i] == 1 or (edged[i] == RIM and rim[i]):
                    pen.line([corners[0], corners[1]], fill=tuple(e255[i]) if edged[i] == 1 else (40, 28, 18), width=2)
                    pen.line([corners[2], corners[3]], fill=tuple(e255[i]) if edged[i] == 1 else (40, 28, 18), width=2)
            else:
                pen.line([tuple(sxy[i][0]), tuple(sxy[i][1])], fill=_rgb(scene.segments[i][2]), width=3)
    if scene.over:
        oxy, oz = big.project(np.asarray([[a, b] for a, b, _, _ in scene.over], dtype=float))
        for i, (_, _, colour, _) in enumerate(scene.over):
            if np.all(oz[i] > 0.05):
                pen.line([tuple(oxy[i][0]), tuple(oxy[i][1])], fill=_rgb(colour), width=5)
    return img.resize((w, h), Image.LANCZOS)


def _labels(img, cam: Camera, marks: list) -> list:
    """Each mark's number where it can be read: a small dot at its true place, and its numbered label there, or moved out to clear space on a thin leader line where labels would overlap. Gives the numbers that are out of the picture, and where each label was put."""
    pen, font = ImageDraw.Draw(img), _font(13)
    w, h = img.size
    r, dot = 10, 3
    places, gone = [], []
    for n, at, word in marks:
        (p,), (z,) = cam.project([at])
        if z <= 0.05 or not (0 <= p[0] < w and 0 <= p[1] < h):
            gone.append(n)
            continue
        places.append((n, p, word))
    trues = np.array([p for _, p, _ in places]) if places else np.zeros((0, 2))
    put = []
    for k, (n, p, word) in enumerate(places):
        def free(q):
            if not (r + 2 <= q[0] <= w - r - 2 and r + 2 <= q[1] <= h - r - 2):
                return False
            if any(math.dist(q, o) < 2 * r + 3 for o in put):
                return False
            others = np.delete(trues, k, axis=0)
            return not len(others) or np.min(np.linalg.norm(others - q, axis=1)) > r + dot + 2
        spot = tuple(p) if free(p) else None
        for ring in range(26, 260, 18):
            if spot is not None:
                break
            for a in LABEL_WAYS:  # upward first, then fanning out either way
                q = (p[0] + ring * math.cos(math.radians(a)), p[1] + ring * math.sin(math.radians(a)))
                if free(q):
                    spot = q
                    break
        spot = spot or tuple(p)
        put.append(spot)
        colour = _rgb(_word_colour(word))
        if math.dist(spot, p) > 1:
            pen.line([tuple(p), spot], fill=(70, 70, 70), width=1)
            pen.ellipse([p[0] - dot, p[1] - dot, p[0] + dot, p[1] + dot], fill=colour, outline=(255, 255, 255))
        pen.ellipse([spot[0] - r, spot[1] - r, spot[0] + r, spot[1] + r], fill=colour, outline=(255, 255, 255), width=2)
        pen.text(spot, str(n), fill=(255, 255, 255), font=font, anchor="mm")
    return gone, put


ALONG = re.compile(r",?\s*(\d+(?:\.\d+)?) m along ([\w.+\-]+)(?: and (\d+(?:\.\d+)?) m along ([\w.+\-]+))?")


def _lead(text: str, about: str | None) -> str:
    """A note's text led by its place ("4.86 m along: ..."), the place taken from where it said it, and the subject's own name dropped where the text opens with it alone."""
    m = ALONG.search(text)
    if m:
        a, b = m.group(1), m.group(3)
        place = f"{a} m along" if b is None or b == a else f"{a} and {b} m along"
        rest = (text[: m.start()] + text[m.end():]).strip()
        rest = re.sub(r"\s+,", ",", rest)
        text = f"{place}: {rest}"
    if about and text.split(": ", 1)[-1].startswith(about + " ") and not text.split(": ", 1)[-1].startswith(about + " and "):
        head, _, body = text.rpartition(": ") if ": " in text and m else ("", "", text)
        body = body[len(about) + 1:]
        text = f"{head}: {body}" if head else body
    return text


def _strip(img, rows: list, gone: list) -> "Image.Image":
    """The picture with a strip under it: each mark's number, word and text led by its place, on up to two lines; in two columns past twelve."""
    if not rows:
        return img
    w, h = img.size
    cols = 2 if len(rows) > 12 else 1
    per = math.ceil(len(rows) / cols)
    colw = w // cols
    chars = max(30, int((colw - 110) / 7.2))
    row_h = 36
    out = Image.new("RGB", (w, h + row_h * per + 10), (255, 255, 255))
    out.paste(img, (0, 0))
    pen, font = ImageDraw.Draw(out), _font(13)
    for k, (n, word, text) in enumerate(rows):
        x, y = (k // per) * colw, h + 6 + (k % per) * row_h
        lines = textwrap.wrap(text + (" (out of the picture)" if n in gone else ""), chars) or [""]
        if len(lines) > 2:
            lines = [lines[0], textwrap.shorten(" ".join(lines[1:]), chars, placeholder="...")]
        pen.ellipse([x + 8, y + 1, x + 26, y + 19], fill=_rgb(_word_colour(word)))
        pen.text((x + 17, y + 10), str(n), fill=(255, 255, 255), font=_font(11), anchor="mm")
        pen.text((x + 32, y + 2), word, fill=(90, 90, 90), font=font)
        for j, line in enumerate(lines):
            pen.text((x + 96, y + 2 + j * 16), line, fill=(40, 40, 40), font=font)
    return out


def _legend(img, words: list) -> "Image.Image":
    """A thin strip under the picture: the colours used, with their words."""
    w, h = img.size
    out = Image.new("RGB", (w, h + 26), (255, 255, 255))
    out.paste(img, (0, 0))
    pen, font = ImageDraw.Draw(out), _font(13)
    x = 10
    for word in words:
        pen.rectangle([x, h + 7, x + 22, h + 19], fill=_rgb(TIMBER if word == "fine" else _word_colour(word)), outline=(150, 150, 150))
        label = "fine (the timber's own colour)" if word == "fine" else word
        pen.text((x + 28, h + 6), label, fill=(40, 40, 40), font=font)
        x += 40 + int(pen.textlength(label, font=font))
    return out


def _caption(img, text: str):
    """Small lines at the top left, on a pale band so they read over anything: one, or more where it is wider than the picture."""
    pen, font = ImageDraw.Draw(img, "RGBA"), _font(13)
    lines, line = [], ""
    for part in text.split("; "):
        trial = f"{line}; {part}" if line else part
        if line and pen.textlength(trial, font=font) > img.size[0] - 24:
            lines.append(line + ";")
            line = part
        else:
            line = trial
    lines.append(line)
    width = max(pen.textlength(x, font=font) for x in lines)
    pen.rectangle([4, 4, 12 + width, 8 + 17 * len(lines)], fill=(255, 255, 255, 200))
    for k, x in enumerate(lines):
        pen.text((8, 6 + 17 * k), x, fill=(50, 50, 50), font=font)


# --- the sketch, as asked -----------------------------------------------------------------


def _read(folder) -> tuple[Structure, dict | None]:
    folder = Path(folder)
    try:
        s = structure.read(folder, sound=False)
    except StructureError as error:
        raise SketchError(f"{folder} cannot be read as a structure: {error}") from None
    path = folder / N.NOTES_FILE
    found = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
    return s, found


def _phase(s: Structure, phase: str | None, view: dict | None) -> str | None:
    ids = [p["id"] for p in s.phases if isinstance(p, dict) and isinstance(p.get("id"), str)]
    if phase is not None:
        if phase not in ids:
            raise SketchError(f"There is no phase {phase!r} in this structure" + (f": its phases are {', '.join(ids)}." if ids else ": it has no phases."))
        return phase
    years = structure.phase_years(s)
    if view and isinstance(view.get("year"), int):
        hit = next((p for p in ids if years.get(p) == view["year"]), None)
        if hit:
            return hit
    return ids[0] if ids else None


def _marks(found: dict | None, about: str | None, check: str | None = None, whole: bool = False) -> list:
    """The notes that carry a place, numbered: (n, at, word, text), only those about `about` and of `check` where given; with `whole`, the notes themselves."""
    out, notes = [], []
    for note in (found or {}).get("notes", []):
        if not isinstance(note, dict) or not isinstance(note.get("at"), list) or len(note["at"]) != 3:
            continue
        if (about is not None and not set(about.split(",")) & set(note.get("about", []))) or (check is not None and note.get("check") != check):
            continue
        word = "measure" if note.get("measure") else note.get("says", "unknown")
        out.append((len(out) + 1, note["at"], word, " ".join(str(note.get("text", "")).split())))
        notes.append(note)
    return notes if whole else out


def _caption_text(s: Structure, folder, found: dict | None, year: str | None, check: str | None, painted: bool, scene: _Scene, figure: bool, stems: str = "known") -> str:
    said = [Path(folder).name if folder else s.name]
    if year:
        phase = next(p for p in s.phases if isinstance(p, dict) and p.get("id") == year)
        said.append(f"year {phase.get('year')} ({phase.get('name')})")
    else:
        said.append("no phases")
    if check is not None:
        asks = next((c.get("asks") for c in (found or {}).get("checks", []) if isinstance(c, dict) and c.get("id") == check), check)
        said.append(f"painted by: {asks}" + ("" if painted else " (it paints nothing: its notes are the marks)"))
    else:
        said.append("painted by: everything the checks say" if painted else "not painted")
    if scene.planned:
        said.append("stems drawn at the thickness each is meant to reach, which nothing says they will")
    elif stems == "bought" and s.living_members:
        said.append("stems drawn as bought")
    if scene.unsized and year:
        y = structure.phase_years(s).get(year)
        some = "stems" if len(scene.unsized) == len([m for m in s.living_members if isinstance(m, dict)]) else f"{len(scene.unsized)} stems"
        said.append(f"{some} drawn as bought: no thickness is known for year {y}")
    if not figure:
        said.append("no figure: it does not fit whole in this picture")
    return "; ".join(said)


def _about_camera(scene: _Scene, target, keep: set, size, bearing=None, fill: float = 0.5) -> list:
    """Cameras that frame the target points to fill `fill` of the picture, from the eight bearings (or the one given), the one with least in the way first: [(faces in the way, bearing, camera)]."""
    centre = (target.min(axis=0) + target.max(axis=0)) / 2.0
    radius = max(float(np.linalg.norm(target - centre, axis=1).max()), 0.3)
    out = []
    for b, _ in ([(bearing[0], None)] if bearing else BEARINGS):
        e = bearing[1] if bearing else 25.0
        cam = _fitted(scene, _orbit(centre, radius, b, e, size), fill, target)
        out.append((_in_the_way(scene, cam, target, keep), b, cam))
    return sorted(out, key=lambda x: x[0])


def sketch(folder, size=(1400, 900), view: str | None = None, bearing: tuple | None = None, about: str | None = None,
           phase: str | None = None, check: str | None = None, marks: bool = False, note: int | None = None,
           s: Structure | None = None, found: dict | None = None, nth: int = 0, stems: str | None = None):
    """One picture of a folder, as the command draws it: (the image, its camera, what was said of the camera). `nth` picks the next least hidden bearing for --about."""
    if Image is None:
        raise SketchError("bower.sketch needs Pillow, which this Python does not have: pip install pillow")
    if s is None:
        s, found = _read(folder)
    views = {v.get("id"): v for v in s.views if isinstance(v, dict)}
    chosen = None
    if view is not None:
        if view not in views:
            raise SketchError(f"There is no view {view!r} in structure.json" + (f": its views are {', '.join(str(v) for v in views)}." if views else ": it has none."))
        chosen = views[view]
    elif bearing is None and about is None and views:
        chosen = next(iter(views.values()))
    year = _phase(s, phase, chosen)
    shown = _marks(found, about, check) if marks or note is not None else []
    if note is not None and not any(n == note for n, _, _, _ in shown):
        raise SketchError(f"There is no note {note} with a place" + (f" about {about}" if about else "") + (f": the notes are numbered 1 to {len(shown)}." if shown else ": none has one."))
    if stems is None:  # the room check's notes are about the thickness each stem is meant to reach: drawn at that
        of_note = _marks(found, about, check, whole=True)[note - 1].get("check") if note is not None else None
        stems = "planned" if (marks and check == ROOM_CHECK) or of_note == ROOM_CHECK else "known"
    if stems not in STEMS:
        raise SketchError(f"--stems is one of {', '.join(STEMS)}, not {stems!r}")
    scene = build(s, found, year, check, stems)
    painted = bool(_paint(found, year, check))
    abouts = about.split(",") if about else []
    for one in abouts:
        if one not in scene.points:
            raise SketchError(f"Nothing in this structure called {one!r} can be drawn: give the id of a line, cable, stem, bond, bed, plant, sensor or module.")
    stems_of = {m.get("id") for m in s.living_members if isinstance(m, dict)}
    pair = [x for x in abouts if x in stems_of] if len(abouts) == 2 else []
    if note is not None:
        pair = [x for x in _marks(found, about, check, whole=True)[note - 1].get("about", []) if x in stems_of]
    pair = pair[:2] if len(pair) >= 2 else []
    if pair:  # two stems told apart: the first in bark, the second lighter, each with its thin dark edge
        scene.recolour(pair[0], BARK)
        scene.recolour(pair[1], LIGHT_BARK)
    around = None
    if chosen is not None:
        cam, said = _from_view(chosen, size), f"the view {chosen.get('id')}"
    elif about is not None:
        keep = set(abouts).union(*(_touching(s, found, one) for one in abouts))
        target = _points(scene, set(abouts))
        if note is not None:
            at = np.asarray(next(a for n, a, _, _ in shown if n == note), dtype=float)
            near = target[np.linalg.norm(target - at, axis=1) < 1.0]
            target = np.vstack([near, [at + d for d in np.eye(3) * 0.4], [at - d for d in np.eye(3) * 0.4]])
            keep |= set(_marks(found, about, check, whole=True)[note - 1].get("about", []))  # what the note is about is kept whole too
        cams = _about_camera(scene, target, set(abouts) | set(pair), size, bearing)  # least hidden by anything else, its own timber too
        hidden, b, cam = cams[min(nth, len(cams) - 1)]
        name = min(BEARINGS, key=lambda bn: min(abs(bn[0] - b), 360 - abs(bn[0] - b)))[1]
        said = f"{about}{f' at note {note}' if note is not None else ''} from the {name}"
        scene.fade_all_but(keep | {"person"})
        around = target
    else:
        b, e = bearing if bearing is not None else (200.0, 22.0)
        centre, radius = _middle(scene)
        cam, said = _fitted(scene, _orbit(centre, radius, b, e, size)), f"from a bearing of {b:g} degrees, {e:g} degrees up"
    fig = _place_figure(scene, cam, s, around)
    if fig is None and chosen is None and about is None:  # an orbit: moved back until the figure fits beside it too
        side = _unit(np.array([cam.right[0], cam.right[1], 0.0]))
        pts = _points(scene)
        centre = (pts.min(axis=0) + pts.max(axis=0)) / 2.0
        foot = centre + side * (float(((pts - centre) @ side).max()) + 0.7)
        foot[2] = _level(s)
        fig = _figure_at(foot, side)
        cam = _fitted(scene, cam, 0.86, np.vstack([pts, np.concatenate(fig.quads).reshape(-1, 3)]))
    if fig is not None:
        scene.merge(fig)
    img = draw(scene, cam, s)
    gone = _labels(img, cam, [(n, at, word) for n, at, word, _ in shown])[0] if marks else []
    _caption(img, _caption_text(s, folder, found, year, check, painted, scene, fig is not None, stems) + (f"; {pair[0]} dark, {pair[1]} light" if pair else ""))
    if painted:
        words = ["fine", "costs", "no", "unknown"] + (["measure"] if any(w == "measure" for _, _, w, _ in shown) else [])
        img = _legend(img, words)
    if marks:
        img = _strip(img, [(n, word, _lead(text, abouts[0] if len(abouts) == 1 else None)) for n, _, word, text in shown], gone)
    return img, cam, f"{said}, {('year ' + str(structure.phase_years(s).get(year))) if year else 'no phases'}"


def turn(folder, n: int, size=(1400, 900), height_deg: float = 22.0, **choices) -> list:
    """n pictures round the structure, from bearings evenly apart starting from the south; or, with `about`, its n least hidden close views: [(bearing, image)]."""
    s, found = _read(folder)
    out = []
    for k in range(n):
        if choices.get("about"):
            img, cam, _ = sketch(folder, size, s=s, found=found, nth=k, **choices)
            b = (math.degrees(math.atan2(-cam.forward[0], -cam.forward[1]))) % 360.0
        else:
            b = (180.0 + 360.0 * k / n) % 360.0
            img, _, _ = sketch(folder, size, bearing=(b, height_deg), s=s, found=found, **choices)
        out.append((b, img))
    return out


def sheet(pictures: list, width: int = 2100) -> "Image.Image":
    """Pictures on one, in a grid, each labelled with where it is seen from."""
    n = len(pictures)
    cols = 2 if n == 4 else math.ceil(math.sqrt(n * 1.5))  # four as two by two
    rows = math.ceil(n / cols)
    w0, h0 = pictures[0][1].size
    cw = width // cols
    ch = round(h0 * cw / w0)
    out = Image.new("RGB", (cw * cols, (ch + 26) * rows), (255, 255, 255))
    pen, font = ImageDraw.Draw(out), _font(16)
    for k, (b, img) in enumerate(pictures):
        x, y = (k % cols) * cw, (k // cols) * (ch + 26)
        out.paste(img.resize((cw, ch), Image.LANCZOS), (x, y))
        off = lambda bn: min(abs(bn[0] - b), 360 - abs(bn[0] - b))  # noqa: E731
        nearest = min(BEARINGS, key=off)
        name, exact = nearest[1], "" if off(nearest) < 1 else f" ({b:.0f} degrees)"
        pen.text((x + 8, y + ch + 4), f"from the {name}{exact}", fill=(40, 40, 40), font=font)
    return out


def _size(text: str) -> tuple:
    try:
        w, h = (int(x) for x in text.lower().split("x"))
        assert w > 0 and h > 0
        return w, h
    except (ValueError, AssertionError):
        raise SketchError(f"--size is a width and height in pixels, such as 1400x900, not {text!r}") from None


def main(argv) -> int:
    if Image is None:
        print("bower.sketch needs Pillow, which this Python does not have: pip install pillow (Blender's own Python has none: run it from the machine's Python).")
        return 1
    args = [a for a in argv if not a.startswith("--")]
    opts = dict((a[2:].split("=", 1) + [""])[:2] for a in argv if a.startswith("--"))
    known = {"out", "view", "from", "about", "phase", "check", "marks", "size", "turn", "sheet", "note", "stems"}
    wrong = sorted(set(opts) - known)
    if len(args) != 1 or "out" not in opts or wrong:
        print(__doc__.split("\n\n")[1] if not wrong else f"bower.sketch does not know {', '.join('--' + w for w in wrong)}.")
        return 2
    began = time.perf_counter()
    try:
        size = _size(opts.get("size") or "1400x900")
        bearing = None
        if opts.get("from"):
            try:
                bearing = tuple(float(x) for x in opts["from"].split(","))
                assert len(bearing) == 2
            except (ValueError, AssertionError):
                raise SketchError(f"--from is a bearing and a height in degrees, such as 200,25, not {opts['from']!r}") from None
        note = None
        if opts.get("note"):
            try:
                note = int(opts["note"])
            except ValueError:
                raise SketchError(f"--note is the number of a note as the marks number them, not {opts['note']!r}") from None
        choices = {"about": opts.get("about") or None, "phase": opts.get("phase") or None, "check": opts.get("check") or None, "marks": "marks" in opts, "note": note, "stems": opts.get("stems") or None}
        if "sheet" in opts and not opts.get("turn") and choices["about"]:
            opts["turn"] = "4"  # four close views of the thing
        if opts.get("turn"):
            try:
                n = int(opts["turn"])
                assert 0 < n <= 36
            except (ValueError, AssertionError):
                raise SketchError(f"--turn is how many pictures round, from 1 to 36, not {opts['turn']!r}") from None
            pictures = turn(args[0], n, size, **choices)
            stem = Path(opts["out"])
            stem = stem.with_suffix("") if stem.suffix.lower() == ".png" else stem
            written = []
            for k, (_, img) in enumerate(pictures):
                path = stem.parent / f"{stem.name}_{k:03d}.png"
                img.save(path)
                written.append(path)
            if "sheet" in opts:
                path = stem.parent / f"{stem.name}_sheet.png"
                sheet(pictures).save(path)
                written.append(path)
            print(f"wrote {len(written)} pictures in {time.perf_counter() - began:.2f} s: {', '.join(str(p) for p in written)}")
            return 0
        img, _, said = sketch(args[0], size, opts.get("view") or None, bearing, **choices)
        img.save(opts["out"])
        print(f"wrote {opts['out']} ({said}) in {time.perf_counter() - began:.2f} s")
        return 0
    except SketchError as error:
        print(error)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
