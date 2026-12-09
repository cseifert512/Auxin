"""A sketch of a structure folder in about a second, with no Blender: a picture an agent at the table can look at after any move.

    python -m bower.sketch <folder> --out=<file.png> [--view=<id>] [--from=<azimuth,elevation>]
        [--about=<id>] [--phase=<id>] [--check=<id>] [--marks] [--size=1400x900]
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
                 they give one, else the stock, as the window draws them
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
import sys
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
BED = (0.55, 0.45, 0.36)
PLANT = (0.20, 0.55, 0.22)
SENSOR = (0.15, 0.40, 0.85)
PERSON = (0.58, 0.58, 0.60)
CABLE = (0.38, 0.40, 0.43)
SKY = (0.975, 0.975, 0.965)
GROUND = (0.915, 0.92, 0.895)
LIGHT = (-0.35, -0.55, 0.76)  # from high in the south-west
GHOST_ALPHA = 0.22
LETTER_WORD = {"f": "fine", "c": "costs", "n": "no", "u": "unknown"}
STEP_M = 0.1  # how far apart a line's stations are drawn
STEM_STEP_M = 0.1
STEM_SIDES = 8
SENSOR_WIDTH_MM = 36.0  # a camera's sensor width, as Blender's default
BEARINGS = ((0, "north"), (45, "north-east"), (90, "east"), (135, "south-east"), (180, "south"), (225, "south-west"), (270, "west"), (315, "north-west"))
STRIP_ROW_PX = 22
TEXT_CHARS = 70


class SketchError(ValueError):
    """A sketch that cannot be drawn as asked, in words."""


# --- what is drawn ------------------------------------------------------------------------


class _Scene:
    """Everything to draw, as quads (four corners each), segments (cables) and the points each thing has, for finding it."""

    def __init__(self):
        self.quads, self.colours, self.out, self.edged, self.ghost = [], [], [], [], []
        self.segments = []  # (a, b, colour)
        self.over = []  # (a, b, colour): lines laid over everything, as the window lays one over a painted stem
        self.points = {}  # thing id -> list of points

    def quad(self, corners, colour, outward, edged=False, ghost=False):
        self.quads_of(np.asarray([corners], dtype=float), np.asarray([colour], dtype=float), np.asarray([outward], dtype=float), edged, ghost)

    def quads_of(self, corners, colours, outward, edged=False, ghost=False):
        """Many quads at once: corners (k, 4, 3), colours (k, 3), outward (k, 3)."""
        k = len(corners)
        self.quads.append(corners)
        self.colours.append(np.broadcast_to(np.asarray(colours, dtype=float), (k, 3)))
        self.out.append(outward)
        self.edged.append(np.full(k, edged))
        self.ghost.append(np.full(k, ghost))

    def arrays(self):
        if not self.quads:
            return np.zeros((0, 4, 3)), np.zeros((0, 3)), np.zeros((0, 3)), np.zeros(0, bool), np.zeros(0, bool)
        return tuple(np.concatenate(x) for x in (self.quads, self.colours, self.out, self.edged, self.ghost))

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
    scene.quads_of(corners, colours, corners.mean(axis=1) - mids, ghost=ghost)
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
            scene.quad((a, b, apex, apex), colour, (a + b + apex) / 3.0 - c)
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


def _thickness(s: Structure, found: dict | None, phase: str | None, member: dict) -> float | None:
    """A stem's thickness in the year shown, mm: the notes' low figure where they give one, else its stock's (as the window draws it)."""
    told = (found or {}).get("stems")
    said = told.get(member["id"], {}).get(phase) if isinstance(told, dict) and isinstance(told.get(member["id"]), dict) and phase else None
    low = said.get("low_mm") if isinstance(said, dict) else None
    if isinstance(low, (int, float)) and not isinstance(low, bool) and low > 0:
        return float(low)
    return structure.stock_diameter_mm(s, member)


def build(s: Structure, found: dict | None = None, phase: str | None = None, check: str | None = None) -> _Scene:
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
        scene.quads_of(corners, colours, corners.mean(axis=1) - mids, edged=True, ghost=ghost)
        for i, back in ((0, -1.0), (len(stations) - 1, 1.0)):  # its two ends
            scene.quad(rings[i], _colour_at(letters, stations[i].s, TIMBER), back * np.asarray(stations[i].tangent, dtype=float), edged=True, ghost=ghost)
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
            scene.segments.append((a, b, colour))
            along += step
        scene.place(cable["id"], pts)

    diameters = {}
    for member in s.living_members:
        if not isinstance(member, dict) or not isinstance(member.get("id"), str):
            continue
        d = _thickness(s, found, phase, member)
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
                    scene.over.append((p0, p1, colour))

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
                scene.quad((at, ring[k], ring[(k + 1) % len(ring)], at), BED, np.array([0.0, 0.0, 1.0]))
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


def _fitted(scene: _Scene, cam: Camera, fill: float = 0.86) -> Camera:
    """The camera moved along its line of sight until everything drawn spans `fill` of the picture."""
    pts = np.array([p for ps in scene.points.values() for p in ps], dtype=float)
    if not len(pts):
        return cam
    w, h = cam.size
    for _ in range(4):
        xy, z = cam.project(pts)
        if np.any(z <= 0.05):
            break
        span = max(np.abs(xy[:, 0] - w / 2.0).max() / (w / 2.0), np.abs(xy[:, 1] - h / 2.0).max() / (h / 2.0))
        lo, hi = pts.min(axis=0), pts.max(axis=0)
        target = (lo + hi) / 2.0
        distance = float(np.linalg.norm(cam.location - cam.target)) * span / fill
        cam = Camera(target - cam.forward * distance, target, cam.size, cam.lens_mm, cam.ortho_m)
    return cam


def _least_hidden(scene: _Scene, thing: str, size) -> tuple[Camera, str]:
    """The camera that sees one thing from the least hidden of eight bearings, close enough that it fills about a third of the picture."""
    centre, radius = _middle(scene, {thing})
    own = np.array(scene.points[thing], dtype=float)
    others = np.array([p for t, ps in scene.points.items() if t != thing for p in ps], dtype=float)
    best = None
    for bearing, name in BEARINGS:
        cam = _orbit(centre, radius, bearing, 25.0, size, fill=1.0 / 3.0)
        hidden = 0
        if len(others):
            (oxy, oz), (txy, tz) = cam.project(others), cam.project(own)
            for p, z in zip(txy, tz):  # how many of its points have something nearer the camera drawn close over them
                hidden += int(np.any((np.abs(oxy[:, 0] - p[0]) < 12) & (np.abs(oxy[:, 1] - p[1]) < 12) & (oz < z) & (oz > 0)))
        if best is None or hidden < best[0]:
            best = (hidden, cam, name)
    return best[1], best[2]


# --- drawing ------------------------------------------------------------------------------


def _font(px: int):
    try:
        return ImageFont.load_default(size=px)
    except TypeError:  # an older Pillow
        return ImageFont.load_default()


def _person(scene: _Scene, cam: Camera, s: Structure):
    """A standing figure 1.7 m tall at the structure's side, square to the camera, never in front of it."""
    centre, radius = _middle(scene)
    side = cam.right if abs(cam.right[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    side = _unit(np.array([side[0], side[1], 0.0]))
    pts = np.array([p for ps in scene.points.values() for p in ps], dtype=float)
    reach = float(((pts - centre) @ side).max()) if len(pts) else radius
    level = _level(s)
    foot = centre + side * (reach + 0.7)
    foot[2] = level
    across = side  # the figure faces the camera: its arms and legs spread along the picture
    up = np.array([0.0, 0.0, 1.0])
    paint = lambda a: PERSON  # noqa: E731
    for k in (-1, 1):
        _tube(scene, [foot + across * 0.09 * k, foot + across * 0.09 * k + up * 0.86], 0.06, paint, "person")  # legs
        _tube(scene, [foot + across * 0.23 * k + up * 1.40, foot + across * 0.27 * k + up * 0.82], 0.04, paint, "person")  # arms
    _tube(scene, [foot + up * 0.84, foot + up * 1.44], 0.17, paint, "person")  # body
    _ball(scene, foot + up * 1.585, 0.115, PERSON, "person")  # the head, its top at 1.70 m


def _ball(scene: _Scene, centre, radius: float, colour, thing: str):
    """A small round ball: eight bands of eight faces."""
    c = np.asarray(centre, dtype=float)
    lat = np.linspace(-math.pi / 2, math.pi / 2, 7)
    lon = np.linspace(0, 2 * math.pi, 9)
    grid = np.array([[c + radius * np.array([math.cos(a) * math.cos(b), math.cos(a) * math.sin(b), math.sin(a)]) for b in lon] for a in lat])
    corners = np.stack([grid[:-1, :-1], grid[1:, :-1], grid[1:, 1:], grid[:-1, 1:]], axis=2).reshape(-1, 4, 3)
    scene.quads_of(corners, colour, corners.mean(axis=1) - c)
    scene.place(thing, [c])


def draw(scene: _Scene, cam: Camera, s: Structure, marks: list | None = None, ground: bool = True) -> "Image.Image":
    """The picture: the ground, then every face back to front with flat shading and a thin darker edge, then the ghosts, then the marks."""
    w, h = cam.size
    big = Camera(cam.location, cam.target, (w * 2, h * 2), cam.lens_mm, cam.ortho_m)
    img = Image.new("RGB", (w * 2, h * 2), tuple(int(c * 255) for c in SKY))
    pen = ImageDraw.Draw(img)
    centre, radius = _middle(scene)
    level = _level(s)
    if ground:
        ring = _disc((centre[0], centre[1], level), radius * 1.5, 72)
        xy, z = big.project(ring)
        if np.all(z > 0.05):
            pen.polygon([tuple(p) for p in xy], fill=tuple(int(c * 255) for c in GROUND), outline=(205, 208, 198))
        north = s.site.get("north_deg") if isinstance(s.site, dict) else None
        if isinstance(north, (int, float)):
            a = math.radians(north)
            way = np.array([math.sin(a), math.cos(a), 0.0])
            tick = [np.array([centre[0], centre[1], level]) + way * radius * k for k in (1.38, 1.62, 1.75)]
            txy, tz = big.project(tick)
            if np.all(tz > 0.05):
                pen.line([tuple(txy[0]), tuple(txy[1])], fill=(120, 120, 115), width=4)
                pen.text(tuple(txy[2]), "N", fill=(110, 110, 105), font=_font(28), anchor="mm")
    quads, colours, out, edged, ghost = scene.arrays()
    if len(quads):
        xy, z = big.project(quads)
        centres = quads.mean(axis=1)
        if cam.ortho_m is None:
            facing = np.einsum("ij,ij->i", out, centres - cam.location) < 0
        else:
            facing = out @ cam.forward < 0
        keep = facing & np.all(z > 0.05, axis=1)
        normals = out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-12)
        light = np.asarray(LIGHT) / np.linalg.norm(LIGHT)
        shade = 0.62 + 0.38 * np.clip(normals @ light, 0.0, 1.0)
        fills = np.clip(colours * shade[:, None], 0, 1)
        depth = z.mean(axis=1)
        items = [(depth[i], 0, i) for i in np.nonzero(keep & ~ghost)[0]]
        if scene.segments:
            sa = np.asarray([[a, b] for a, b, _ in scene.segments], dtype=float)
            sxy, sz = big.project(sa)
            for i in range(len(sa)):
                if np.all(sz[i] > 0.05):
                    items.append((sz[i].mean(), 1, i))
        items.sort(key=lambda it: -it[0])
        f255, e255 = (fills * 255).astype(int), (fills * 0.62 * 255).astype(int)
        for _, kind, i in items:
            if kind == 0:
                corners = [tuple(p) for p in xy[i]]
                pen.polygon(corners, fill=tuple(f255[i]))
                if edged[i]:
                    pen.line([corners[0], corners[1]], fill=tuple(e255[i]), width=2)
                    pen.line([corners[2], corners[3]], fill=tuple(e255[i]), width=2)
            else:
                pen.line([tuple(sxy[i][0]), tuple(sxy[i][1])], fill=tuple(int(c * 255) for c in scene.segments[i][2]), width=3)
        ghosts = np.nonzero(keep & ghost)[0]
        if len(ghosts):
            layer = Image.new("RGB", img.size, (0, 0, 0))
            mask = Image.new("L", img.size, 0)
            lp, mp = ImageDraw.Draw(layer), ImageDraw.Draw(mask)
            for i in sorted(ghosts, key=lambda i: -depth[i]):
                corners = [tuple(p) for p in xy[i]]
                lp.polygon(corners, fill=tuple(f255[i]), outline=tuple(e255[i]))
                mp.polygon(corners, fill=int(255 * GHOST_ALPHA))
            img = Image.composite(layer, img, mask)
            pen = ImageDraw.Draw(img)
    if scene.over:
        oa = np.asarray([[a, b] for a, b, _ in scene.over], dtype=float)
        oxy, oz = big.project(oa)
        for i, (_, _, colour) in enumerate(scene.over):
            if np.all(oz[i] > 0.05):
                pen.line([tuple(oxy[i][0]), tuple(oxy[i][1])], fill=tuple(int(c * 255) for c in colour), width=5)
    for n, at, word in marks or []:
        (p,), (zz,) = big.project([at])
        if zz <= 0.05:
            continue
        colour = tuple(int(c * 255) for c in (FINE if word == "fine" else SAID[word]))
        r = 20
        pen.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=colour, outline=(255, 255, 255), width=3)
        pen.text((p[0], p[1]), str(n), fill=(255, 255, 255), font=_font(24), anchor="mm")
    return img.resize((w, h), Image.LANCZOS)


def _strip(img, rows: list) -> "Image.Image":
    """The picture with a strip under it: each mark's number, word and the start of its text."""
    if not rows:
        return img
    w, h = img.size
    out = Image.new("RGB", (w, h + STRIP_ROW_PX * len(rows) + 10), (255, 255, 255))
    out.paste(img, (0, 0))
    pen, font = ImageDraw.Draw(out), _font(14)
    for k, (n, word, text) in enumerate(rows):
        y = h + 6 + k * STRIP_ROW_PX
        colour = tuple(int(c * 255) for c in (FINE if word == "fine" else SAID[word]))
        pen.ellipse([8, y + 2, 24, y + 18], fill=colour)
        pen.text((16, y + 10), str(n), fill=(255, 255, 255), font=_font(11), anchor="mm")
        pen.text((32, y + 2), f"{word:8s} {text[:TEXT_CHARS]}{'...' if len(text) > TEXT_CHARS else ''}", fill=(40, 40, 40), font=font)
    return out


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


def _marks(found: dict | None, about: str | None, check: str | None = None) -> list:
    out = []
    for note in (found or {}).get("notes", []):
        if not isinstance(note, dict) or not isinstance(note.get("at"), list) or len(note["at"]) != 3:
            continue
        if (about is not None and about not in note.get("about", [])) or (check is not None and note.get("check") != check):
            continue
        out.append((len(out) + 1, note["at"], note.get("says", "unknown"), " ".join(str(note.get("text", "")).split())))
    return out


def sketch(folder, size=(1400, 900), view: str | None = None, bearing: tuple | None = None, about: str | None = None,
           phase: str | None = None, check: str | None = None, marks: bool = False, s: Structure | None = None, found: dict | None = None):
    """One picture of a folder, as the command draws it: (the image, its camera, what was said of the camera)."""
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
    scene = build(s, found, year, check)
    if about is not None and about not in scene.points:
        raise SketchError(f"Nothing in this structure called {about!r} can be drawn: give the id of a line, cable, stem, bond, bed, plant, sensor or module.")
    if chosen is not None:
        cam, said = _from_view(chosen, size), f"the view {chosen.get('id')}"
    elif about is not None:
        cam, name = _least_hidden(scene, about, size)
        said = f"{about} from the {name}"
    else:
        b, e = bearing if bearing is not None else (200.0, 22.0)
        centre, radius = _middle(scene)
        cam, said = _fitted(scene, _orbit(centre, radius, b, e, size)), f"from a bearing of {b:g} degrees, {e:g} degrees up"
    _person(scene, cam, s)
    shown = _marks(found, about, check) if marks else []
    img = draw(scene, cam, s, [(n, at, word) for n, at, word, _ in shown])
    if marks:
        img = _strip(img, [(n, word, text) for n, _, word, text in shown])
    return img, cam, f"{said}, {('year ' + str(structure.phase_years(s).get(year))) if year else 'no phases'}"


def turn(folder, n: int, size=(1400, 900), height_deg: float = 22.0, **choices) -> list:
    """n pictures round the structure, from bearings evenly apart starting from the south: [(bearing, image)]."""
    s, found = _read(folder)
    out = []
    for k in range(n):
        b = (180.0 + 360.0 * k / n) % 360.0
        img, _, _ = sketch(folder, size, bearing=(b, height_deg), s=s, found=found, **choices)
        out.append((b, img))
    return out


def sheet(pictures: list, width: int = 2100) -> "Image.Image":
    """Pictures on one, in a grid, each labelled with where it is seen from."""
    n = len(pictures)
    cols = math.ceil(math.sqrt(n * 1.5))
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
    known = {"out", "view", "from", "about", "phase", "check", "marks", "size", "turn", "sheet"}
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
        choices = {"about": opts.get("about") or None, "phase": opts.get("phase") or None, "check": opts.get("check") or None, "marks": "marks" in opts}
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
