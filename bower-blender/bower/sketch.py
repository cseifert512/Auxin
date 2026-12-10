"""A sketch of a structure folder in about a second, with no Blender: a picture an agent at the table can look at after any move.

    python -m bower.sketch <folder> --out=<file.png> [--view=<id>] [--from=<azimuth,elevation>]
        [--about=<id>] [--note=<n>] [--phase=<id>] [--check=<id>] [--marks] [--stems=known|planned|bought] [--size=1400x900]
        [--plain] [--plan] [--costs] [--unknown]
    python -m bower.sketch <folder> --turn=<n> --out=<stem> [--sheet] [the same choices]
    python -m bower.sketch <folder> --years --out=<stem> [--sheet] [the same choices]   one picture for each year, framed alike
    python -m bower.sketch <folder> --near=<line>,<line> --out=<file.png>   where two lines come nearest, the gap as a dimension in mm, with a view from above
    python -m bower.sketch <folder> --piece=<id> --out=<file.png>   one piece alone, drawn from bower.pieces' own figures: its notches, holes, foot and lamellae
    python -m bower.sketch <folder> --assembly [--steps=3-6] --out=<file.png>   the order of putting up from bower.assembly, a panel a step, props and falls drawn
    python -m bower.sketch <folder> --needs --sheet --out=<file.png>   where the design stands on one sheet: the painted picture with its marks, the plan, the years, the moves offered
    python -m bower.sketch <folder> --try=<n>[,<n>...] | --try='<move>[, <move>...]' [--try=...] --out=<file or stem> [--sheet] [--years] [--wait=<s>|all] [the same choices]
        what `try` takes: offer numbers, or moves short ('restring S11 --through=B1,P2') or whole, several by commas.
        The structure as those moves would leave it, made on a scratch copy and thrown away (the folder is not touched): how it is
        now as the faint ghost, what the moves make or change drawn full and outlined violet, what they take away a faint red ghost,
        the rest quiet (with --plain only the ghost tells them apart); outlined red only a no the moves bring, a no there before painted as ever,
        the moves in their own words in the caption and the three weighed figures that moved most under it; --sheet, now and after
        side by side from one camera; --years (with --sheet), the tried design through its years

It needs Pillow and numpy (Blender's own Python has numpy but not Pillow: run it from the
machine's Python). It is a sketch, not a rendering: flat faces from one light, painted back
to front, drawn at twice the size and shrunk for smooth edges.

What it draws, from the folder alone (structure.json, centrelines.json, and notes.json where
there is one):
    the ground   a faint disc, with a north tick where the site gives north (`north_deg`)
    timber       each line as its real section swept along it: four faces between stations of
                 the line as filed, the frames meetings.py measures, so a twist reads
    cables       lines at least 2 pixels wide, in a blue-green that reads against timber, drawn
                 a little off the face they are on so that the face does not hide them; spans too
    places       each place (`places`, a box on the ground up to its headroom) as a faint box,
                 named
    blocks       each neighbour (`blocks`: a wall, a building) as a plain pale solid, named, never
                 painted; one that stands between the eye and the structure is drawn faint, and
                 the caption says it is seen through from behind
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
    plants       where the plants' voice (voice.plants.json) has `plants.cover`, each plant's
                 route in green as far as it covers in the year shown when slow, paler on to as
                 far as it covers when fast; where it has none, nothing is drawn or said

What is painted is what needs the designer, as the short look (look --needs) draws the line: every no,
and an unknown where its note offers a move with a command (a move at the table would answer it).
The rest are counted in the legend: costs, painted with --costs, since nearly every curved rib costs
something and orange all over hides the rest; unknowns nothing at the table can answer, painted with
--unknown. Each numbered offer of a painted note gets a small numbered mark (the number take uses) at
the note's place, else the middle of what it is about, listed under the picture (not with --marks,
whose numbers are the notes' own). With --check and --costs, costs are graded light
to dark by that check's own figure where its notes carry one, and the legend gives the two ends.
With --plain nothing is painted: timber in its own colour, stems in bark, no outlines. With
--plan the picture is straight down, with no perspective, a metre grid on the ground and north.
Anything whose word is no (painted no anywhere along it, or a note saying no about it) has a red
outline round it, so that it is seen at any size.

Timber is a pale neutral and stems a bark brown; over them, what the checks say (on a stem,
as a line laid over it, as the window does, since a painted stem vanishes into its rib): the notes'
`paint` (one check's own with --check; with the year's `paint_by_phase` merged in where
there is one), in the window's colours. With --marks every note that carries `at` gets a
numbered dot, and a strip under the picture (which makes it taller than --size) lists each
number, word and the start of its text; notes with no place are listed after them with no dot,
led by what they are about ("whole line W.1: ..."), all but those that say fine; with --about
only the notes about that thing, and with --check only that check's.

The camera: a view from structure.json (the first where none is named); --from orbits the
middle of everything, from a compass bearing (0 from the north, 90 from the east) and a
height in degrees, at a distance that fits it all; --about looks at one thing from the
least hidden of eight bearings, close enough that it fills about a third of the picture.
The year shown is --phase, else the view's year where a phase has it, else the first phase.
"""
from __future__ import annotations

import contextlib
import json
import math
import re
import sys
import textwrap
import time
from pathlib import Path

import numpy as np

from . import blocks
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
CABLE = (0.02, 0.42, 0.52)  # a blue-green, dark enough to read against pale timber and against the sky
CABLE_PX = 5  # a cable's width drawn at twice the size: 2.5 pixels in the picture
TIE = (0.30, 0.31, 0.34)  # a tie to a block: dark grey steel, apart from the blue-green cables
TIE_PX = 7  # a tie is a rod, thicker than a cable
CABLE_OFF_M = 0.012  # how much further off its face a cable along a line is drawn than it is, so that the face does not hide it
PLACE_EDGE = (0.47, 0.56, 0.72)  # a place's box: faint
PLACE_PX = 2
GREEN_SLOW = (0.12, 0.56, 0.18)  # a plant's route as far as it covers when slow
GREEN_FAST = (0.60, 0.84, 0.55)  # and on to as far as it covers when fast
COVER_CHECK = "plants.cover"
TRIED = (0.62, 0.22, 0.86)  # what a tried move makes or changes: the live page's violet (view3d.mjs GHOST)
GONE = (0.85, 0.35, 0.3)  # what a tried move takes away: the live page's faint red (view3d.mjs GONE)
NO_RIM_PX = 7  # the red outline round a thing whose word is no, at twice the size: 3 pixels in the picture
GRID = (0.80, 0.81, 0.78)
BLOCK = (0.93, 0.925, 0.91)  # a neighbour (a wall, a building): plain and pale, never painted
BOX_FACES = ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))  # a box's six faces by its corners, each anticlockwise seen from outside
MEASURE = (0.55, 0.55, 0.58)  # a note that measures and does not judge
SKY = (0.975, 0.975, 0.965)
GROUND = (0.915, 0.92, 0.895)
LIGHT = (-0.35, -0.55, 0.76)  # from high in the south-west
GHOST_ALPHA = 0.22
RIM = 2  # a face edged only where it turns away from the eye: an outline
LETTER_WORD = {"f": "fine", "c": "costs", "n": "no", "u": "unknown"}  # any other letter ("." below) is not painted: the thing's own colour
QUIET_LETTER = "."  # a step whose word is not painted (costs, unless --costs is given)
RANK_ALL = "ncuf."  # the most pressing kept where two paints meet, as bower/notes.py PRESSING orders them
RANK_NEEDS = "nucf."  # the same where costs are not painted: an unknown is kept over a cost, so that it is not hidden under one
COSTS_LIGHT = (0.99, 0.86, 0.62)  # costs graded by a figure: the least
COSTS_DARK = (0.60, 0.29, 0.02)  # and the most
GRADE_FIRST = ("glue_lines",)  # the figure costs are graded by where a check's notes carry it; else the one most of them carry that differs from note to note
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
        self.missing = {}  # stem id -> what the plants' voice says is missing for its thickness that year, in its words
        self.planned = []  # stems drawn at the thickness each is meant to reach
        self.segments = []  # (a, b, colour)
        self.over = []  # (a, b, colour): lines laid over everything, as the window lays one over a painted stem
        self.points = {}  # thing id -> list of points
        self.places = []  # (id, its eight corners)
        self.blocks = []  # (id, its eight corners): neighbours, not ours
        self.routes = []  # (a, b, colour): a plant's route, laid over everything
        self.alarm = set()  # things whose word is no: outlined in red
        self.tried = set()  # things a tried move makes or changes: outlined in the page's violet
        self.sources = {}  # stem id -> (mm drawn, where that comes from), as Blender's panel says it
        self.grade = None  # costs graded by a check's figure (`grade`), where they are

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
        self.segments = [(a, b, c, o, *rest) if o in keep else (a, b, tuple(1 - (1 - x) * GHOST_ALPHA for x in c), o, *rest) for a, b, c, o, *rest in self.segments]
        self.alarm &= keep
        self.tried &= keep
        self.over = [x for x in self.over if x[3] in keep]

    def merge(self, other: "_Scene"):
        for name in ("quads", "colours", "out", "edged", "ghost", "owners", "segments", "over", "places", "routes", "blocks"):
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


def _word_at(letters, along: float) -> str | None:
    """The word painted at a place along a thing; None where nothing is painted there."""
    if letters is None:
        return None
    step, says = letters
    k = 0 if step <= 0 else min(len(says) - 1, max(0, round(along / step)))
    return LETTER_WORD.get(says[k])


def _colour_at(letters, along: float, own, tone=None):
    """The colour at a place along a thing: its own where fine or not painted, else the window's colour for the word (`tone` for costs, where they are graded)."""
    word = _word_at(letters, along)
    if word in (None, "fine"):
        return own
    return tone if word == "costs" and tone is not None else SAID[word]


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


def _merged(paint: dict, more: dict, rank: str = RANK_ALL) -> dict:
    """Two paints as one, the most pressing kept at each step (by `rank`, most pressing first): bower/table.py's merged_paint, copied so that this does not load the table."""
    out = dict(paint)
    for thing_id, entry in more.items():
        if thing_id not in out:
            out[thing_id] = dict(entry)
            continue
        long, short = sorted((out[thing_id], entry), key=lambda e: len(e["says"]), reverse=True)
        n, k = len(long["says"]), len(short["says"])
        nearest = [short["says"][0 if n == 1 or k == 1 else round(i * (k - 1) / (n - 1))] for i in range(n)] if k else list(long["says"])
        out[thing_id] = {"step_m": long["step_m"], "says": "".join(min(a, b, key=lambda x: rank.index(x) if x in rank else len(rank)) for a, b in zip(long["says"], nearest))}
    return out


def _quiet_costs(paint: dict) -> dict:
    """A paint with its costs not painted: each step that says costs left in the thing's own colour."""
    return {thing: {**entry, "says": entry["says"].replace("c", QUIET_LETTER)} for thing, entry in paint.items() if isinstance(entry, dict) and isinstance(entry.get("says"), str)}


def _book(found: dict, check: str) -> str:
    """Where a check's own paint is kept in paint_by_check: under its id, else under its book (the making checks paint as one, "making")."""
    by_check = found.get("paint_by_check") if isinstance(found.get("paint_by_check"), dict) else {}
    if check in by_check:
        return check
    book = next((c.get("book") for c in found.get("checks", []) if isinstance(c, dict) and c.get("id") == check), None)
    return book if isinstance(book, str) and book in by_check else check


def _commanded(note: dict) -> bool:
    """Whether a note offers a move the table can make as it stands: one with a command."""
    return any(isinstance(m, dict) and isinstance(m.get("command"), str) and m["command"] for m in note.get("moves") or [])


def _answerable(found: dict | None, check: str | None = None) -> set:
    """The things an unknown note is about that offers a move with a command (of `check` where given): the unknowns a move at the table would answer, as the short look (look --needs) keeps them."""
    return {x for n in (found or {}).get("notes", []) if isinstance(n, dict) and n.get("says") == "unknown" and (check is None or n.get("check") == check) and _commanded(n)
            for x in n.get("about", []) if isinstance(x, str)}


def unknowns_unanswerable(found: dict | None, check: str | None = None) -> int:
    """How many notes say unknown and offer no move with a command (of `check` where given): nothing to do about them at the table."""
    return sum(1 for n in (found or {}).get("notes", []) if isinstance(n, dict) and n.get("says") == "unknown" and (check is None or n.get("check") == check) and not _commanded(n))


def _quiet_unknowns(paint: dict, keep: set) -> dict:
    """A paint with its unknowns left in the thing's own colour, but on the things in `keep`."""
    return {thing: (entry if thing in keep else {**entry, "says": entry["says"].replace("u", QUIET_LETTER)}) for thing, entry in paint.items() if isinstance(entry, dict) and isinstance(entry.get("says"), str)}


VOICE_CHECKS = {"voice.plants": ("plants.", "living.", "bond.", "grown."), "voice.standing": ("standing.", "site."), "voice.standing.would": ("standing.",)}  # the checks whose paint a voice's key in paint_by_check holds; else those named after the voice


def _of_key(found: dict, key: str | None, check_id: str) -> bool:
    """Whether a check's notes are painted under a key of paint_by_check: its own id, its book, or the voice it speaks in. None is any."""
    if key is None or check_id == key:
        return True
    if key.startswith("voice."):
        return check_id.startswith(VOICE_CHECKS.get(key, (key[len("voice."):] + ".",)))
    return any(isinstance(c, dict) and c.get("id") == check_id and c.get("book") == key for c in found.get("checks", []))


def _answerable_under(found: dict, key: str | None, check: str | None = None) -> set:
    """The things an unknown note offering a move with a command is about, of the checks painted under `key` (and of `check` where given)."""
    return {x for n in found.get("notes", []) if isinstance(n, dict) and n.get("says") == "unknown" and _commanded(n) and (check is None or n.get("check") == check)
            and _of_key(found, key, str(n.get("check"))) for x in n.get("about", []) if isinstance(x, str)}


def _paint(found: dict | None, phase: str | None, check: str | None, costs: bool = True, unknown: bool = True) -> dict:
    """What is painted: `_paint_all`; unless `unknown`, an unknown is painted only where the check that paints it has an unknown note offering a move with a command
    about that thing, so a rib with one answerable unknown paints only that check's unknowns on it, not every check's. A no always paints."""
    found = found or {}
    if unknown:
        return _paint_all(found, phase, check, costs)
    by_check = found.get("paint_by_check") if isinstance(found.get("paint_by_check"), dict) else {}
    if not by_check:  # no paint kept by check: by thing
        return _quiet_unknowns(_paint_all(found, phase, check, costs), _answerable(found, check))
    if check is not None:
        _paint_all(found, phase, check, costs)  # refuses, in words, a check the notes say nothing of
        key = _book(found, check)
        paint = _quiet_unknowns(by_check.get(key, {}), _answerable_under(found, key, check))
        return paint if costs else _quiet_costs(paint)
    by_phase = found.get("paint_by_phase") if isinstance(found.get("paint_by_phase"), dict) else {}
    more = by_phase.get(phase) if phase and isinstance(by_phase.get(phase), dict) else {}
    out = {}
    for key, source in list(by_check.items()) + ([(None, more)] if more else []):
        if isinstance(source, dict):
            mine = _quiet_unknowns({t: e for t, e in source.items() if isinstance(e, dict) and isinstance(e.get("says"), str) and e["says"]}, _answerable_under(found, key))
            out = _merged(out, mine, RANK_ALL if costs else RANK_NEEDS)
    return out if costs else _quiet_costs(out)


def _paint_all(found: dict | None, phase: str | None, check: str | None, costs: bool = True) -> dict:
    """What is painted: one check's own paint, or every check's with the year's merged in; with costs painted only where `costs`, else no and unknown alone (fine as it is)."""
    found = found or {}
    by_check = found.get("paint_by_check") if isinstance(found.get("paint_by_check"), dict) else {}
    if check is not None:
        if check not in by_check and not any(c.get("id") == check for c in found.get("checks", []) if isinstance(c, dict)):
            known = sorted(set(by_check) | {c.get("id") for c in found.get("checks", []) if isinstance(c, dict) and c.get("id")})
            raise SketchError(f"The notes say nothing of a check {check!r}" + (f": the checks in them are {', '.join(known)}." if known else ", and there are no notes beside this folder."))
        paint = by_check.get(_book(found, check), {})
        return paint if costs else _quiet_costs(paint)
    paint = found.get("paint") if isinstance(found.get("paint"), dict) else {}
    by_phase = found.get("paint_by_phase") if isinstance(found.get("paint_by_phase"), dict) else {}
    more = by_phase.get(phase) if phase and isinstance(by_phase.get(phase), dict) else {}
    if costs:
        return _merged(paint, more) if more else paint
    if by_check:  # from each check's own paint: the merged paint keeps a cost over an unknown, and would hide the unknown under a cost that is not painted
        out = {}
        for source in list(by_check.values()) + ([more] if more else []):
            if isinstance(source, dict):
                out = _merged(out, {t: e for t, e in source.items() if isinstance(e, dict) and isinstance(e.get("says"), str) and e["says"]}, RANK_NEEDS)
        return _quiet_costs(out)
    return _quiet_costs(_merged(paint, more, RANK_NEEDS) if more else paint)


def _painted(paint: dict) -> bool:
    """Whether a paint paints anything: a step that is not left in the thing's own colour."""
    return any(isinstance(e, dict) and str(e.get("says", "")).strip(QUIET_LETTER) for e in paint.values())


def costs_noted(found: dict | None, check: str | None = None) -> int:
    """How many notes say costs (of `check` where given)."""
    return sum(1 for n in (found or {}).get("notes", []) if isinstance(n, dict) and n.get("says") == "costs" and (check is None or n.get("check") == check))


def _numbers(figures, prefix: str = "", depth: int = 0) -> dict:
    """A note's figures as plain numbers by their names, a dict within a dict named with a dot ("deep.count"); lists are passed over."""
    out = {}
    if not isinstance(figures, dict) or depth > 1:
        return out
    for key, value in figures.items():
        name = f"{prefix}{key}"
        if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
            out[name] = float(value)
        elif isinstance(value, dict):
            out.update(_numbers(value, name + ".", depth + 1))
    return out


def grade(found: dict | None, check: str, paint: dict) -> dict:
    """Costs graded by one check's own figure: {"by": the figure's name, "tones": {thing: colour}, "ends": ((value, thing), (value, thing)), "unfigured": [things]},
    or {"why": words} where its notes that say costs carry no figure that differs from one to another. Each thing painted costs takes the largest figure of the notes about it."""
    notes = [n for n in (found or {}).get("notes", []) if isinstance(n, dict) and n.get("check") == check and n.get("says") == "costs"]
    painted = {t for t, e in paint.items() if isinstance(e, dict) and "c" in str(e.get("says", ""))}
    held = [(n, _numbers(n.get("figures")), [x for x in n.get("about", []) if x in painted]) for n in notes]
    held = [h for h in held if h[2]]
    if not held:
        return {"why": f"no note of {check} that says costs is about a thing it paints, so costs are painted in one colour"}
    names = list(dict.fromkeys(k for _, nums, _ in held for k in nums))
    varied = [k for k in names if len({nums[k] for _, nums, _ in held if k in nums}) > 1]
    if not varied:
        return {"why": f"the notes of {check} that say costs carry no figure that differs from one to another, so costs are painted in one colour"}
    by = next((k for k in GRADE_FIRST if k in varied), None) or max(varied, key=lambda k: (sum(k in nums for _, nums, _ in held), -names.index(k)))
    value = {}
    for _, nums, things in held:
        if by in nums:
            for t in things:
                value[t] = max(value.get(t, -math.inf), nums[by])
    lo_t, hi_t = min(value, key=lambda t: (value[t], t)), max(value, key=lambda t: (value[t], t))
    lo, hi = value[lo_t], value[hi_t]
    tones = {t: tuple(a + (b - a) * ((v - lo) / (hi - lo) if hi > lo else 0.5) for a, b in zip(COSTS_LIGHT, COSTS_DARK)) for t, v in value.items()}
    return {"by": by, "tones": tones, "ends": ((lo, lo_t), (hi, hi_t)), "unfigured": sorted(painted - set(value))}


# Blender's panel's rule for how thick a stem is drawn in a year, and where that comes from in its words: bower/blender_table.py
# _figure, FROM_WORDS, NOT_KNOWN_WORDS and thickness, copied exactly (that module needs Blender), with _living written out.
def _figure(value) -> float | None:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0 else None


FROM_WORDS = {"stock": "as bought", "observed": "measured on stems of this kind", "grown": "as grown by the simulator, a guess"}  # where a stem's thickness in a year comes from (notes.json stems[..][..]["from"]), in the panel's words
NOT_KNOWN_WORDS = "not known: drawn as bought"


def _living(s) -> list:
    return [m["id"] for m in s.living_members if isinstance(m, dict) and isinstance(m.get("id"), str)]


STATUS_WORDS = {"guess": "a guess", "given": "given", "estimated": "an estimate", "measured": "measured", "unknown": "not known"}  # a figure's status (bower notes' `status`) in plain words
THICK_CHECK = "living.thick"  # the plants' voice's check whose notes carry each stem's thickness by year (figures thickness_by_phase)


def _told(s, found: dict | None) -> dict:
    """What the notes say of each stem's thickness by year: their `stems`, with what the plants' voice's living.thick notes say (figures thickness_by_phase) for any year `stems` does not give."""
    told = (found or {}).get("stems")
    told = {k: dict(v) for k, v in told.items() if isinstance(v, dict)} if isinstance(told, dict) else {}
    for note in (found or {}).get("notes", []):
        if not isinstance(note, dict) or note.get("check") != THICK_CHECK:
            continue
        by_phase = (note.get("figures") or {}).get("thickness_by_phase")
        if not isinstance(by_phase, dict):
            continue
        for member_id in note.get("about", []):
            if isinstance(member_id, str):
                mine = told.setdefault(member_id, {})
                for year, said in by_phase.items():
                    if isinstance(said, dict):
                        mine.setdefault(year, said)
    return told


def missing(s, found: dict | None, year: str | None) -> dict:
    """For each stem whose thickness is not known in a year, what the plants' voice says is missing for it, in its own words (`missing`), where it says."""
    told = _told(s, found)
    out = {}
    for member_id in _living(s):
        said = (told.get(member_id) or {}).get(year) if year else None
        if isinstance(said, dict) and _figure(said.get("low_mm")) is None and isinstance(said.get("missing"), str) and said["missing"].strip():
            out[member_id] = said["missing"].strip().rstrip(".")
    return out


def thickness(s, found: dict | None, year: str) -> tuple[dict, list, dict]:
    """How thick each stem is drawn in a year, by member id in mm, from what the notes say of it (`stems`, its low figure); the stems nothing says the thickness of that year; and where each one's thickness comes from, in plain words.

    Where the notes give no figure for a stem that year, its figure is None and it is drawn at
    its stock's thickness. Where they say it is the stock's ("from": "stock"), that is a known
    thickness, the size it went in at. Blender holds no figure of its own for how a stem thickens.
    """
    told = _told(s, found)
    out, unknown, sources = {}, [], {}
    for member_id in _living(s):
        per_year = told.get(member_id) if isinstance(told.get(member_id), dict) else {}
        said = per_year.get(year) if year and isinstance(per_year.get(year), dict) else {}
        out[member_id] = _figure(said.get("low_mm"))
        if not year:
            continue
        if out[member_id] is not None and said.get("from") in FROM_WORDS:
            sources[member_id] = FROM_WORDS[said["from"]]
            high = _figure(said.get("high_mm"))
            if said["from"] != "stock" and high is not None and high > out[member_id]:  # drawn at the low end of what is said
                sources[member_id] += f", the low figure of {out[member_id]:g} to {high:g} mm"
            if said["from"] != "stock" and said.get("status") in STATUS_WORDS:
                sources[member_id] += f" ({STATUS_WORDS[said['status']]})"
        elif out[member_id] is None and said.get("from") == "stock":
            sources[member_id] = FROM_WORDS["stock"]  # the size it went in at: known, drawn at the stock's thickness
        elif out[member_id] is not None:
            sources[member_id] = "said in the notes, with nothing said of where it comes from"
        else:
            unknown.append(member_id)
            sources[member_id] = NOT_KNOWN_WORDS
    return out, unknown, sources


def _thickness(s: Structure, found: dict | None, phase: str | None, member: dict, panel=None) -> tuple[float | None, bool, str | None]:
    """A stem's thickness in the year shown, mm, by the panel's rule (`thickness`): the notes' low figure where they give one, else its stock's; whether it is known for that year; and where it comes from, in the panel's words."""
    out, unknown, sources = panel if panel is not None else thickness(s, found, phase)
    mid = member["id"]
    d = out.get(mid)
    return (d if d is not None else structure.stock_diameter_mm(s, member)), mid not in unknown and bool(phase), sources.get(mid)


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


def build(s: Structure, found: dict | None = None, phase: str | None = None, check: str | None = None, stems: str = "known", plain: bool = False, cover: dict | None = None,
          costs: bool = False, unknown: bool = False) -> _Scene:
    """Everything the sketch draws, for the year `phase` and the paint of `check` (all checks where None; nothing with `plain`); costs painted only where `costs`,
    graded by the check's own figure where a check is named. `cover` is the plants' voice's answer (voice.plants.json), whose plants.cover notes give each plant's route."""
    scene = _Scene()
    paint = {} if plain else _paint(found, phase, check, costs, unknown)
    scene.grade = grade(found, check, paint) if costs and check is not None and not plain else None
    tones = (scene.grade or {}).get("tones") or {}
    if not plain:
        scene.alarm = _alarmed(found, paint, check, phase)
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
        tone = tones.get(line.id)
        colours = np.repeat(np.asarray([_colour_at(letters, (a.s + b.s) / 2.0, TIMBER, tone) for a, b in zip(stations, stations[1:])], dtype=float), 4, axis=0)
        scene.quads_of(corners, colours, corners.mean(axis=1) - mids, edged=True, ghost=ghost, owner=line.id)
        for i, back in ((0, -1.0), (len(stations) - 1, 1.0)):  # its two ends
            scene.quad(rings[i], _colour_at(letters, stations[i].s, TIMBER, tone), back * np.asarray(stations[i].tangent, dtype=float), edged=True, ghost=ghost, owner=line.id)
        scene.place(line.id, P)

    for cable in s.cables:
        if not isinstance(cable, dict) or not isinstance(cable.get("id"), str):
            continue
        drawn = {**cable, "off_m": float(cable.get("off_m") or 0.0) + CABLE_OFF_M} if cable.get("kind") == "along" else cable  # off its face, so the face does not hide it
        try:
            pts = structure.cable_points(s, drawn, STEP_M)
        except (StructureError, KeyError, TypeError, ValueError):
            continue
        letters = _letters(paint, cable["id"])
        along = 0.0
        for a, b in zip(pts, pts[1:]):
            step = math.dist(a, b)
            colour = FINE if _word_at(letters, along + step / 2.0) == "fine" else _colour_at(letters, along + step / 2.0, CABLE, tones.get(cable["id"]))
            scene.segments.append((a, b, colour, cable["id"], CABLE_PX))
            along += step
        scene.place(cable["id"], pts)

    lines_by_id = {m.id: m for m in s.lines}
    for tie in s.ties:  # a timber held to a block: a short dark rod from its station to the block's point
        if not isinstance(tie, dict) or tie.get("line") not in lines_by_id or not isinstance(tie.get("at_m"), (int, float)):
            continue
        point = tie.get("point")
        if not (isinstance(point, (list, tuple)) and len(point) == 3 and all(isinstance(v, (int, float)) for v in point)):
            continue
        try:
            start = tuple(structure.as_filed(lines_by_id[tie["line"]]).path.station_at(float(tie["at_m"])).point)
        except (StructureError, KeyError, TypeError, ValueError):
            continue
        tid = str(tie.get("id") or f"{tie['line']}@{tie['at_m']}")
        letters = _letters(paint, tid)
        scene.segments.append((start, tuple(float(v) for v in point), _colour_at(letters, 0.0, TIE, tones.get(tid)), tid, TIE_PX))
        scene.place(tid, [start, tuple(float(v) for v in point)])

    diameters = {}
    panel = thickness(s, found, phase)
    lacking = missing(s, found, phase)
    for member in s.living_members:
        if not isinstance(member, dict) or not isinstance(member.get("id"), str):
            continue
        d, told, source = _thickness(s, found, phase, member, panel)
        planned = _planned(s, member, phase) if stems == "planned" else None
        if stems == "bought":
            d, told = structure.stock_diameter_mm(s, member), True
        elif planned is not None:
            d, told = planned, True
            scene.planned.append(member["id"])
        if not told:
            scene.unsized.append(member["id"])
            if member["id"] in lacking:
                scene.missing[member["id"]] = lacking[member["id"]]
        elif stems == "known" and source and d:
            scene.sources[member["id"]] = (d, source)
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
                colour = _colour_at(letters, (a0 + a1) / 2.0, None, tones.get(member["id"]))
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
        colour = _colour_at(_letters(paint, bond["id"]), 0.0, (0.93, 0.90, 0.80), tones.get(bond["id"]))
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
    for place in s.places:
        if isinstance(place, dict) and "at" in place and "size" in place:
            try:
                corners = np.asarray(structure.place_box(s, place), dtype=float)
            except (KeyError, TypeError, ValueError):
                continue
            pid = str(place.get("id"))
            scene.places.append((pid, corners))
            for i, j in PLACE_EDGES:
                scene.segments.append((corners[i], corners[j], PLACE_EDGE, pid, PLACE_PX))
            scene.place(pid, corners)
    for block in blocks.of(s):
        try:
            corners = np.asarray(blocks.box(s, block), dtype=float)
        except (KeyError, TypeError, ValueError):
            continue
        bid = str(block.get("id"))
        scene.blocks.append((bid, corners))
        middle = corners.mean(axis=0)
        for face in BOX_FACES:
            quad = corners[list(face)]
            scene.quad(quad, BLOCK, quad.mean(axis=0) - middle, edged=True, owner=bid)
        scene.place(bid, corners)
    scene.alarm -= {bid for bid, _ in scene.blocks}  # a neighbour is never painted
    scene.routes = _routes(s, cover, phase)
    for module in s.modules:
        if isinstance(module, dict) and isinstance(module.get("members"), list):
            scene.place(str(module.get("id")), [p for x in module["members"] for p in scene.points.get(x, [])])
    return scene


PLACE_EDGES = ((0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6), (6, 7), (7, 4), (0, 4), (1, 5), (2, 6), (3, 7))  # a box's twelve edges, by its corners as structure.place_box gives them


def _alarmed(found: dict | None, paint: dict, check: str | None, phase: str | None) -> set:
    """The things whose word is no: painted no anywhere along them, or named by a note that says no (of the check shown, and of the year shown where the note has one)."""
    out = {thing for thing, entry in paint.items() if isinstance(entry, dict) and "n" in str(entry.get("says", ""))}
    for note in (found or {}).get("notes", []):
        if not isinstance(note, dict) or note.get("says") != "no" or (check is not None and note.get("check") != check):
            continue
        if note.get("phase") is not None and phase is not None and note["phase"] != phase:
            continue
        out |= {x for x in note.get("about", []) if isinstance(x, str)}
    return out


def _along(s: Structure, on: str, a: float, b: float) -> list:
    """Points along a line's centre line or a cable from a to b metres (either way round), STEP_M apart; [] where it is neither."""
    lines = {m.id: m for m in s.lines}
    if on in lines:
        path = structure.as_filed(lines[on]).path
        a, b = (min(max(x, 0.0), path.length) for x in (a, b))
        n = max(1, math.ceil(abs(b - a) / STEP_M))
        return [np.asarray(path.station_at(a + (b - a) * k / n).point, dtype=float) for k in range(n + 1)]
    cable = next((c for c in s.cables if isinstance(c, dict) and c.get("id") == on), None)
    if cable is None:
        return []
    try:
        pts = [np.asarray(p, dtype=float) for p in structure.cable_points(s, cable, STEP_M)]
    except (StructureError, KeyError, TypeError, ValueError):
        return []
    run = np.concatenate([[0.0], np.cumsum([np.linalg.norm(q - p) for p, q in zip(pts, pts[1:])])])
    n = max(1, math.ceil(abs(b - a) / STEP_M))
    out = []
    for k in range(n + 1):
        x = min(max(a + (b - a) * k / n, 0.0), run[-1])
        i = min(int(np.searchsorted(run, x, side="right")) - 1, len(pts) - 2)
        f = 0.0 if run[i + 1] <= run[i] else (x - run[i]) / (run[i + 1] - run[i])
        out.append(pts[i] + (pts[i + 1] - pts[i]) * f)
    return out


def _routes(s: Structure, cover: dict | None, phase: str | None) -> list:
    """Each plant's route as the plants' voice gives it (plants.cover: figures route, by_phase), as lines to lay over everything:
    green as far as it covers in the year shown when slow, paler on to as far as it covers when fast. [] where there is no such answer."""
    if not isinstance(cover, dict) or not any(isinstance(c, dict) and c.get("id") == COVER_CHECK for c in cover.get("checks", [])):
        return []
    out = []
    for note in cover.get("notes", []):
        if not isinstance(note, dict) or note.get("check") != COVER_CHECK:
            continue
        figures = note.get("figures") if isinstance(note.get("figures"), dict) else {}
        reach = (figures.get("by_phase") or {}).get(phase) if isinstance(figures.get("by_phase"), dict) else None
        if not isinstance(reach, dict):
            continue
        slow, fast = (float(reach.get(k) or 0.0) for k in ("slow_m", "fast_m"))
        done = 0.0
        for leg in figures.get("route") or []:
            if not isinstance(leg, dict):
                continue
            a, b = float(leg.get("from_m") or 0.0), float(leg.get("to_m") or 0.0)
            ends = leg.get("between")
            if leg.get("on") is None and isinstance(ends, list) and len(ends) == 2:  # a straight run between two points, as from a bed to where it climbs
                p0, p1 = (np.asarray(e, dtype=float) for e in ends)
                n = max(1, math.ceil(float(np.linalg.norm(p1 - p0)) / STEP_M))
                pts = [p0 + (p1 - p0) * k / n for k in range(n + 1)]
            else:
                pts = _along(s, leg.get("on"), a, b)
            for p, q in zip(pts, pts[1:]):
                step = float(np.linalg.norm(q - p))
                mid = done + step / 2.0
                if mid <= slow:
                    out.append((p, q, GREEN_SLOW))
                elif mid <= fast:
                    out.append((p, q, GREEN_FAST))
                done += step
    return out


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


def draw(scene: _Scene, cam: Camera, s: Structure, ground: bool = True, plan: bool = False) -> "Image.Image":
    """The picture: the ground (with a metre grid and north, for a plan), the ghosts faintly, then every face back to front with flat shading and a thin darker edge,
    then the lines laid over stems and the plants' routes, a red outline round anything whose word is no, and each place's name."""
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
        if plan:
            _grid(pen, big, centre, radius, level)
        north = s.site.get("north_deg") if isinstance(s.site, dict) else None
        if plan:
            _north_arrow(pen, big, north)
        elif isinstance(north, (int, float)):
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
        # every face and line through one depth buffer, a pixel at a time, so whatever is nearest at a pixel is what shows there whatever the size of the faces
        # (a painter's sort by each face's middle puts a wide wall in front of a post standing before it)
        canvas = _DepthCanvas(img, big)
        solid = np.nonzero(keep & ~ghost)[0]
        canvas.faces(xy[solid], z[solid], f255[solid])
        lined = solid[(edged[solid] == 1) | ((edged[solid] == RIM) & rim[solid])]
        edge_colour = np.where((edged[lined] == 1)[:, None], e255[lined], np.array([40, 28, 18]))
        for a, b in ((0, 1), (2, 3)):
            canvas.lines(xy[lined, a], xy[lined, b], z[lined, a], z[lined, b], edge_colour, np.full(len(lined), 2), EDGE_LIFT_M)
        if scene.segments:
            sxy, sz = big.project(np.asarray([[a, b] for a, b, *_ in scene.segments], dtype=float))
            ok = np.all(sz > 0.05, axis=1)
            colours = np.array([_rgb(seg[2]) for seg in scene.segments]).reshape(-1, 3)
            widths = np.array([seg[4] if len(seg) > 4 else 3 for seg in scene.segments])
            canvas.lines(sxy[ok, 0], sxy[ok, 1], sz[ok, 0], sz[ok, 1], colours[ok], widths[ok], LINE_LIFT_M)
        img = canvas.image()
        global DRAWN
        DRAWN = dict(canvas.counts, faces_given=int(len(quads)), faces_turned_away=int(np.count_nonzero(~facing)))
        pen = ImageDraw.Draw(img)
    if scene.over:
        oxy, oz = big.project(np.asarray([[a, b] for a, b, _, _ in scene.over], dtype=float))
        for i, (_, _, colour, _) in enumerate(scene.over):
            if np.all(oz[i] > 0.05):
                pen.line([tuple(oxy[i][0]), tuple(oxy[i][1])], fill=_rgb(colour), width=5)
    if scene.routes:
        rxy, rz = big.project(np.asarray([[a, b] for a, b, _ in scene.routes], dtype=float))
        for i, (_, _, colour) in enumerate(scene.routes):
            if np.all(rz[i] > 0.05):
                pen.line([tuple(rxy[i][0]), tuple(rxy[i][1])], fill=_rgb(colour), width=7)
    if scene.tried and len(quads):  # what a try makes or changes, in the page's violet; a no it brings is outlined red over it
        img = _outlined(img, big, scene, keep, scene.tried, TRIED)
        pen = ImageDraw.Draw(img)
    if scene.alarm and len(quads):
        img = _outlined(img, big, scene, keep)
        pen = ImageDraw.Draw(img)
    for pid, corners in scene.places + scene.blocks:
        top = corners[4:].mean(axis=0) if not plan else corners[:4].mean(axis=0)
        (pxy,), (pz,) = big.project([top])
        if pz > 0.05:
            pen.text(tuple(pxy), pid, fill=_rgb(tuple(c * 0.7 for c in PLACE_EDGE)), font=_font(26), anchor="mb" if not plan else "mm")
    return img.resize((w, h), Image.LANCZOS)


EDGE_LIFT_M = 0.01  # a face's drawn edge wins over a face this much behind it at the same pixel (its own face, a neighbour sharing the edge). A choice of this tool
LINE_LIFT_M = 0.03  # a cable or route wins over a face this much behind it: a cable laid on a post shows. Under any timber's thickness. A choice of this tool


DRAWN = {}  # the work the last picture took: faces filled, faces off the picture or turned away, pixels tested. Read by the tests
CHUNK_PX = 3_000_000  # pixels tested at once, at most: the memory one batch takes. A choice of this tool


class _DepthCanvas:
    """A picture with a depth for every pixel: a face or line is laid only where it is nearer the eye than what is there. Depth is metres in front of the camera; across a
    face it is found where its corners put it (its inverse varies evenly across the picture in perspective, itself in an ortho view), kept within the corners' own.
    Faces are filled as triangles and lines as thick strokes, every pixel in each one's own box tested at once with array operations, in batches; nothing pixel by pixel."""

    def __init__(self, img, cam: Camera):
        self.rgb = np.array(img.convert("RGB"), dtype=np.uint8)
        self.h, self.w = self.rgb.shape[:2]
        self.depth = np.full(self.h * self.w, np.inf)
        self.ortho = cam.ortho_m is not None
        self.counts = {"faces_filled": 0, "faces_off": 0, "lines_drawn": 0, "pixels_tested": 0, "pixels_laid": 0}

    def _v(self, z):
        return np.asarray(z, dtype=float) if self.ortho else 1.0 / np.asarray(z, dtype=float)

    def _boxes(self, lo, hi):
        x0 = np.clip(np.floor(lo[:, 0]).astype(int), 0, self.w)
        y0 = np.clip(np.floor(lo[:, 1]).astype(int), 0, self.h)
        x1 = np.clip(np.ceil(hi[:, 0]).astype(int) + 1, 0, self.w)
        y1 = np.clip(np.ceil(hi[:, 1]).astype(int) + 1, 0, self.h)
        return x0, y0, np.maximum(x1 - x0, 0), np.maximum(y1 - y0, 0)

    def _batches(self, area):
        """Runs of items whose boxes together hold at most CHUNK_PX pixels (an item bigger than that alone)."""
        start, total = 0, 0
        for k, a in enumerate(area.tolist()):
            if total and total + a > CHUNK_PX:
                yield start, k
                start, total = k, 0
            total += a
        if start < len(area):
            yield start, len(area)

    def _lay(self, idx, d, colours):
        self.counts["pixels_tested"] += len(idx)
        nearer = d < self.depth[idx]
        idx, d, colours = idx[nearer], d[nearer], colours[nearer]
        if not len(idx):
            return
        np.minimum.at(self.depth, idx, d)  # the nearest at each pixel, then its colour
        won = d <= self.depth[idx]
        self.rgb.reshape(-1, 3)[idx[won]] = colours[won]
        self.counts["pixels_laid"] += int(won.sum())

    def faces(self, xy, z, colours, counted: bool = True):
        """Faces of four corners each: xy (k, 4, 2) pixels, z (k, 4) depths, colours (k, 3). Each is two triangles, grown half a pixel so that a thin face still shows."""
        xy, z, colours = np.asarray(xy, dtype=float).reshape(-1, 4, 2), np.asarray(z, dtype=float).reshape(-1, 4), np.asarray(colours).reshape(-1, 3).astype(np.uint8)
        if not len(xy):
            return
        lo, hi = xy.min(axis=1) - 1, xy.max(axis=1) + 1
        on = (hi[:, 0] >= 0) & (hi[:, 1] >= 0) & (lo[:, 0] < self.w) & (lo[:, 1] < self.h)
        if counted:
            self.counts["faces_off"] += int(np.count_nonzero(~on))
            self.counts["faces_filled"] += int(np.count_nonzero(on))
        xy, z, colours = xy[on], z[on], colours[on]
        tri = np.concatenate([xy[:, [0, 1, 2]], xy[:, [0, 2, 3]]])
        tz = self._v(np.concatenate([z[:, [0, 1, 2]], z[:, [0, 2, 3]]]))
        tc = np.concatenate([colours, colours])
        p = [tri[:, k] for k in range(3)]
        d = [p[(k + 1) % 3] - p[k] for k in range(3)]
        area = d[0][:, 0] * (p[2] - p[0])[:, 1] - d[0][:, 1] * (p[2] - p[0])[:, 0]
        big = np.abs(area) > 1e-3
        p, d, tz, tc, area = [x[big] for x in p], [x[big] for x in d], tz[big], tc[big], area[big]
        sign = np.sign(area)
        # each edge as a half-plane grown by half a pixel: a x + b y + c >= 0
        half = []
        for k in range(3):
            n = np.maximum(np.hypot(d[k][:, 0], d[k][:, 1]), 1e-9)
            half.append((-sign * d[k][:, 1] / n, sign * d[k][:, 0] / n, sign * (d[k][:, 1] * p[k][:, 0] - d[k][:, 0] * p[k][:, 1]) / n + 0.5))
        # the depth's plane across the picture, from the corners: v = P x + Q y + R
        cross = [d[k][:, 1] * p[k][:, 0] - d[k][:, 0] * p[k][:, 1] for k in range(3)]
        P = -(d[1][:, 1] * tz[:, 0] + d[2][:, 1] * tz[:, 1] + d[0][:, 1] * tz[:, 2]) / area
        Q = (d[1][:, 0] * tz[:, 0] + d[2][:, 0] * tz[:, 1] + d[0][:, 0] * tz[:, 2]) / area
        R = (cross[1] * tz[:, 0] + cross[2] * tz[:, 1] + cross[0] * tz[:, 2]) / area
        vlo, vhi = tz.min(axis=1), tz.max(axis=1)
        allp = np.stack(p, axis=1)
        x0, y0, bw, bh = self._boxes(allp.min(axis=1) - 1, allp.max(axis=1) + 1)
        # a span of pixels on each row of each triangle: only those inside are tested
        rt = np.repeat(np.arange(len(area)), bh)
        cy = (np.arange(int(bh.sum())) - np.repeat(np.cumsum(bh) - bh, bh) + y0[rt]) + 0.5
        lo, hi = x0[rt] + 0.5, x0[rt] + bw[rt] - 0.5
        for a, b, c in half:
            a, rest = a[rt], b[rt] * cy + c[rt]
            with np.errstate(divide="ignore", invalid="ignore"):
                edge = -rest / a
            lo = np.where(a > 1e-9, np.maximum(lo, edge), lo)
            hi = np.where(a < -1e-9, np.minimum(hi, edge), hi)
            hi = np.where((np.abs(a) <= 1e-9) & (rest < 0), -np.inf, hi)
        first = np.ceil(lo - 0.5).astype(np.int64)
        count = np.maximum(np.floor(np.where(np.isfinite(hi), hi, -1e9) - 0.5).astype(np.int64) - first + 1, 0)
        rows = np.nonzero(count)[0]
        rt, cy, first, count = rt[rows], cy[rows], first[rows], count[rows]
        rv, rp = Q[rt] * cy + R[rt], P[rt]
        for a, b in self._batches(count):
            n = count[a:b]
            row = np.repeat(np.arange(a, b), n)
            px = np.arange(int(n.sum())) - np.repeat(np.cumsum(n) - n, n) + first[row]
            v = np.clip(rv[row] + rp[row] * (px + 0.5), vlo[rt[row]], vhi[rt[row]])
            py = (cy[row] - 0.5).astype(np.int64)
            self._lay(py * self.w + px, v if self.ortho else 1.0 / v, tc[rt[row]])

    def lines(self, a, b, za, zb, colours, widths, lift: float):
        """Thick lines: a, b (k, 2) pixels, za, zb (k,) depths, colours (k, 3), widths (k,) pixels; each laid `lift` m nearer than it is. Each is filled as a thin flat
        strip, the width across it (less the half pixel every face is grown by), its depth running evenly from one end to the other."""
        a, b = np.asarray(a, dtype=float).reshape(-1, 2), np.asarray(b, dtype=float).reshape(-1, 2)
        if not len(a):
            return
        self.counts["lines_drawn"] += len(a)
        way = b - a
        length = np.hypot(way[:, 0], way[:, 1])
        way = np.where(length[:, None] > 1e-9, way / np.maximum(length, 1e-9)[:, None], np.array([1.0, 0.0]))
        half = np.maximum(np.asarray(widths, dtype=float) / 2.0 - 0.5, 0.25)[:, None]
        across = np.stack([-way[:, 1], way[:, 0]], axis=1) * half
        a, b = a - way * half * 0.5, b + way * half * 0.5  # a little past each end, so that lines meeting at a corner close up
        za, zb = np.asarray(za, dtype=float) - lift, np.asarray(zb, dtype=float) - lift
        zmin = 1e-3
        quads = np.stack([a - across, b - across, b + across, a + across], axis=1)
        self.faces(quads, np.stack([np.maximum(za, zmin), np.maximum(zb, zmin), np.maximum(zb, zmin), np.maximum(za, zmin)], axis=1), colours, counted=False)

    def image(self):
        return Image.fromarray(self.rgb, "RGB")


def _outlined(img, big: Camera, scene: _Scene, keep, things: set | None = None, colour=None) -> "Image.Image":
    """A red outline round each thing whose word is no (or round `things`, in `colour`), outside its own shape, so that it is seen at any size: its drawn faces and lines, grown by NO_RIM_PX, less themselves."""
    from PIL import ImageChops, ImageFilter
    things = scene.alarm if things is None else things
    quads, _, _, _, _, owners = scene.arrays()
    mask = Image.new("L", img.size, 0)
    mp = ImageDraw.Draw(mask)
    xy, z = big.project(quads)
    for i in np.nonzero(keep & np.isin(owners, list(things)))[0]:
        mp.polygon([tuple(p) for p in xy[i]], fill=255)
    for seg in scene.segments:
        if seg[3] in things:
            sxy, sz = big.project(np.asarray([seg[0], seg[1]], dtype=float))
            if np.all(sz > 0.05):
                mp.line([tuple(sxy[0]), tuple(sxy[1])], fill=255, width=(seg[4] if len(seg) > 4 else 3) + 2)
    grown = mask
    for _ in range(NO_RIM_PX):  # grown a pixel at a time: the same as one wide filter, and far quicker
        grown = grown.filter(ImageFilter.MaxFilter(3))
    ring = ImageChops.subtract(grown, mask)
    red = Image.new("RGB", img.size, _rgb(tuple(c * 0.85 for c in SAID["no"])) if colour is None else _rgb(colour))
    return Image.composite(red, img, ring)


THROUGH_SHARE = 0.02  # a neighbour that stands between the eye and more than this share of the structure is seen through. A choice of this tool


def _seen_through(scene: _Scene, cam: Camera) -> list:
    """The neighbours (blocks) that stand between the eye and the structure, so that drawn solid they would hide it."""
    if not scene.blocks:
        return []
    named = {bid for bid, _ in scene.blocks} | {"person"} | {pid for pid, _ in scene.places}
    pts = np.array([p for thing, ps in scene.points.items() if thing not in named for p in ps], dtype=float)
    if not len(pts):
        return []
    pts = pts[:: max(1, len(pts) // 3000)]
    eyes = np.broadcast_to(cam.location, pts.shape) if cam.ortho_m is None else pts - cam.forward[None, :] * 1000.0
    out = []
    for bid, corners in scene.blocks:
        f = blocks.frame(corners.tolist())
        def local(q):
            d = q[:, :2] - np.asarray(f["centre"])
            return np.stack([d @ np.asarray(f["u"]), d @ np.asarray(f["v"]), q[:, 2]], axis=1)
        a, b = local(np.asarray(eyes, dtype=float)), local(pts)
        lo = np.array([-f["half"][0], -f["half"][1], f["floor"]])
        hi = np.array([f["half"][0], f["half"][1], f["top"]])
        d = b - a
        with np.errstate(divide="ignore", invalid="ignore"):
            t0, t1 = (lo - a) / d, (hi - a) / d
        near = np.nanmax(np.where(np.isnan(np.minimum(t0, t1)), -np.inf, np.minimum(t0, t1)), axis=1)
        far = np.nanmin(np.where(np.isnan(np.maximum(t0, t1)), np.inf, np.maximum(t0, t1)), axis=1)
        flat = (np.abs(d) < 1e-12) & ((a < lo) | (a > hi))
        within = np.all((b >= lo) & (b <= hi), axis=1)  # a point inside it passes through it, which the blocks check says; it is not seen through
        hit = (near <= far) & (far > 0.0) & (near < 0.999) & ~flat.any(axis=1) & ~within
        if np.count_nonzero(hit) > THROUGH_SHARE * np.count_nonzero(~within):
            out.append(bid)
    return out


def _grid(pen, big: Camera, centre, radius: float, level: float) -> None:
    """A metre grid on the ground under a plan, over the ground's disc."""
    lo, hi = math.floor(centre[0] - radius * 1.5), math.ceil(centre[0] + radius * 1.5)
    lo_y, hi_y = math.floor(centre[1] - radius * 1.5), math.ceil(centre[1] + radius * 1.5)
    for x in range(lo, hi + 1):
        a, b = big.project([[x, lo_y, level], [x, hi_y, level]])[0]
        pen.line([tuple(a), tuple(b)], fill=_rgb(GRID), width=2 if x % 5 else 3)
    for y in range(lo_y, hi_y + 1):
        a, b = big.project([[lo, y, level], [hi, y, level]])[0]
        pen.line([tuple(a), tuple(b)], fill=_rgb(GRID), width=2 if y % 5 else 3)


def _north_arrow(pen, big: Camera, north) -> None:
    """North on a plan, at the top right: from the site's north (`north_deg`), else the drawing's +y, which the caption says."""
    a = math.radians(north if isinstance(north, (int, float)) else 0.0)
    way = np.array([math.sin(a), math.cos(a), 0.0])
    (p, q), _ = big.project([big.target, big.target + way])
    d = (q - p) / max(float(np.linalg.norm(q - p)), 1e-9)
    w, _ = big.size
    base = np.array([w - 110.0, 150.0])
    tip, tail = base + d * 60, base - d * 60
    side = np.array([-d[1], d[0]]) * 18
    pen.line([tuple(tail), tuple(tip)], fill=(90, 90, 85), width=5)
    pen.polygon([tuple(tip + d * 14), tuple(tip - d * 20 + side), tuple(tip - d * 20 - side)], fill=(90, 90, 85))
    pen.text(tuple(tip + d * 44), "N", fill=(80, 80, 75), font=_font(32), anchor="mm")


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
        rest = re.sub(r"\s*\(\s*[,;]?\s*\)", "", rest)  # brackets the place was taken out of
        rest = re.sub(r",\s*,", ",", rest)
        text = f"{place}: {rest}"
    tail = text.split(": ", 1)[-1] if m else text
    if about and tail.startswith(about + " ") and not tail.startswith((about + " and ", about + " is ", about + " says ")):
        head, _, body = text.partition(": ") if ": " in text and m else ("", "", text)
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
        lines = textwrap.wrap(text + (" (out of the picture)" if n is not None and n in gone else ""), chars) or [""]
        if len(lines) > 2:
            lines = [lines[0], textwrap.shorten(" ".join(lines[1:]), chars, placeholder="...")]
        if n is not None:  # a note with no place has no dot
            pen.ellipse([x + 8, y + 1, x + 26, y + 19], fill=_rgb(_word_colour(word)))
            pen.text((x + 17, y + 10), str(n), fill=(255, 255, 255), font=_font(11), anchor="mm")
        pen.text((x + 32, y + 2), word, fill=(90, 90, 90), font=font)
        for j, line in enumerate(lines):
            pen.text((x + 96, y + 2 + j * 16), line, fill=(40, 40, 40), font=font)
    return out


def _fmt_figure(v: float) -> str:
    return f"{v:.0f}" if abs(v - round(v)) < 1e-9 else f"{v:.3g}"


def legend_items(words: list, unpainted="", graded: dict | None = None) -> list:
    """The legend's items, each (swatch, words): a swatch is a colour, a pair of colours (light to dark), or None (words alone)."""
    items = []
    for word in words:
        if word == "costs" and graded and graded.get("tones"):
            (lo, lo_t), (hi, hi_t) = graded["ends"]
            name = graded["by"].replace("_", " ").replace(".", " ")
            label = f"costs, light to dark by {name}: {_fmt_figure(lo)} ({lo_t}) to {_fmt_figure(hi)} ({hi_t})"
            if graded.get("unfigured"):
                label += f"; {len(graded['unfigured'])} with no such figure in the middle tone"
            items.append(((COSTS_LIGHT, COSTS_DARK), label))
        elif word == "costs" and graded and graded.get("why"):
            items.append((SAID["costs"], f"costs: {graded['why']}"))
        else:
            items.append((TIMBER if word == "fine" else _word_colour(word), "fine (the timber's own colour)" if word == "fine" else word))
    for left in ([unpainted] if isinstance(unpainted, str) else unpainted or []):
        if left:
            items.append((None, left))
    return items


def _legend(img, words: list, unpainted="", graded: dict | None = None) -> "Image.Image":
    """A strip under the picture: the colours used, with their words; what is not painted, in words; costs graded, with the two ends and their figures. More rows where it is wider than the picture."""
    w, h = img.size
    measure, font = ImageDraw.Draw(img), _font(13)
    rows, x = [[]], 10
    for swatch, label in legend_items(words, unpainted, graded):
        width = (0 if swatch is None else 28 + (22 if isinstance(swatch[0], tuple) else 0)) + int(measure.textlength(label, font=font)) + 12
        if rows[-1] and x + width > w - 10:
            rows.append([])
            x = 10
        rows[-1].append((x, swatch, label))
        x += width
    out = Image.new("RGB", (w, h + 8 + 20 * len(rows)), (255, 255, 255))
    out.paste(img, (0, 0))
    pen = ImageDraw.Draw(out)
    for r, row in enumerate(rows):
        y = h + 7 + 20 * r
        for x, swatch, label in row:
            if swatch is None:
                pen.text((x, y - 1), label, fill=(90, 90, 90), font=font)
                continue
            if isinstance(swatch[0], tuple):  # light to dark
                for k in range(44):
                    f = k / 43
                    pen.line([(x + k, y), (x + k, y + 12)], fill=_rgb(tuple(a + (b - a) * f for a, b in zip(*swatch))))
                pen.rectangle([x, y, x + 43, y + 12], outline=(150, 150, 150))
                tx = x + 50
            else:
                pen.rectangle([x, y, x + 22, y + 12], fill=_rgb(swatch), outline=(150, 150, 150))
                tx = x + 28
            pen.text((tx, y - 1), label, fill=(40, 40, 40), font=font)
    return out


def _caption(img, text: str):
    """Small lines at the top left, on a pale band so they read over anything: one, or more where it is wider than the picture."""
    pen, font = ImageDraw.Draw(img, "RGBA"), _font(13)
    lines, line = [], ""
    room = img.size[0] - 24
    for part in text.split("; "):
        trial = f"{line}; {part}" if line else part
        if line and pen.textlength(trial, font=font) > room:
            lines.append(line + ";")
            line = part
        else:
            line = trial
        while pen.textlength(line, font=font) > room and " " in line:  # one part wider than the picture: broken between words
            words = line.split(" ")
            k = len(words) - 1
            while k > 1 and pen.textlength(" ".join(words[:k]), font=font) > room:
                k -= 1
            lines.append(" ".join(words[:k]))
            line = " ".join(words[k:])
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
    if not isinstance(getattr(s, "blocks", None), list):  # until the structure reads its neighbours itself
        s.blocks = blocks.of(s, folder)
    path = folder / N.NOTES_FILE
    found = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
    return s, found


def _cover(folder) -> dict | None:
    """The plants' voice's answer beside a folder (voice.plants.json), or None where there is none or it cannot be read."""
    path = Path(folder) / "voice.plants.json" if folder else None
    if path is None or not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


KIND_OF = {"lines": "line", "living_members": "stem", "cables": "cable", "places": "place", "bonds": "bond", "beds": "bed", "plants": "plant", "modules": "module", "meetings": "meeting", "sensors": "sensor"}


def _placeless(s: Structure, found: dict | None, about: str | None, check: str | None) -> list:
    """The notes with no place, about `about` and of `check` where given, as rows with no number: (None, word, "whole line W.1: ..."); those that say fine counted in one row at the end."""
    known = structure.things(s)
    rows, fine = [], 0
    for note in (found or {}).get("notes", []):
        if not isinstance(note, dict) or (isinstance(note.get("at"), list) and len(note["at"]) == 3):
            continue
        if (about is not None and not set(about.split(",")) & set(note.get("about", []))) or (check is not None and note.get("check") != check):
            continue
        if note.get("says") == "fine":
            fine += 1
            continue
        whom = [x for x in note.get("about", []) if isinstance(x, str)]
        kind = KIND_OF.get(known[whom[0]][0], "thing") if whom and whom[0] in known else None
        lead = f"whole {kind} {whom[0]}" if kind else (", ".join(whom) if whom else note.get("check", "the whole"))
        rows.append((None, "measure" if note.get("measure") else note.get("says", "unknown"), f"{lead}: {' '.join(str(note.get('text', '')).split())}"))
    if fine:
        rows.append((None, "fine", f"and {fine} note{'s' if fine != 1 else ''} with no place that say{'s' if fine == 1 else ''} fine"))
    return rows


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


def _caption_text(s: Structure, folder, found: dict | None, year: str | None, check: str | None, painted: bool, scene: _Scene, figure: bool, stems: str = "known",
                  plain: bool = False, plan: bool = False, costs: bool = False) -> str:
    said = [Path(folder).name if folder else s.name]
    if plan:
        north = s.site.get("north_deg") if isinstance(s.site, dict) else None
        said.append("plan, straight down; grid of 1 m" + ("" if isinstance(north, (int, float)) else "; north taken as up the drawing (+y): the site says none"))
    if year:
        phase = next(p for p in s.phases if isinstance(p, dict) and p.get("id") == year)
        said.append(f"year {phase.get('year')} ({phase.get('name')})")
    else:
        said.append("no phases")
    if plain:
        said.append("plain: nothing painted")
    elif check is not None:
        asks = next((c.get("asks") for c in (found or {}).get("checks", []) if isinstance(c, dict) and c.get("id") == check), check)
        said.append(f"painted by: {asks}" + ("" if painted else " (it paints nothing: its notes are the marks)") + ("" if costs else "; costs not painted"))
    else:
        said.append(("painted by: everything the checks say" if costs else "painted: what needs you (no and unknown); costs not painted") if painted else "not painted")
    if scene.planned:
        said.append("stems drawn at the thickness each is meant to reach, which nothing says they will")
    elif stems == "bought" and s.living_members:
        said.append("stems drawn as bought")
    if scene.unsized and year:
        y = structure.phase_years(s).get(year)
        some = "stems" if len(scene.unsized) == len([m for m in s.living_members if isinstance(m, dict)]) else f"{len(scene.unsized)} stems"
        said.append(f"{some} drawn as bought: no thickness is known for year {y}")
        by_text = {}
        for mid in scene.unsized:
            if mid in scene.missing:
                by_text.setdefault(scene.missing[mid], []).append(mid)
        for text, ids in by_text.items():
            who = "for each" if len(ids) == len(scene.unsized) else f"for {_names(ids)}"
            said.append(f"{who} the plants' voice is missing {text[:1].lower() + text[1:]}")
    if scene.sources:
        by = {}
        for mid, (d, source) in scene.sources.items():
            by.setdefault((round(d), source), []).append(mid)
        for (d, source), ids in by.items():
            who = ids[0] if len(ids) == 1 else f"{ids[0]} and {len(ids) - 1} more"
            said.append(f"{who} drawn {d} mm: {source}")
    if scene.routes:
        said.append("green: as far as each plant covers by then when slow, paler on to when fast (the plants' voice)")
    if not figure and not plan:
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


def _offer_words(offer: dict) -> str:
    """An offered move in a line, as the short look lists it: what it is of where its words do not say, then its words to the end of their first sentence or colon."""
    words = str(offer.get("words") or "")
    about = offer.get("about") or []
    named = "" if not about or any(a in words.split(":")[0] for a in about) else ", ".join(about[:3]) + ": "
    first = re.split(r"(?<=[.:])\s", words, 1)[0].rstrip(":").rstrip(".")
    return named + (first[:1].lower() + first[1:] if named else first)


def _offer_marks(scene: _Scene, folder, found: dict | None, check: str | None, costs: bool, unknown: bool) -> list:
    """A mark for each numbered offer (the number take uses) of a note that is painted: (n, place, word, its words), the place the note's `at`, else the middle of what it is about.
    None where the notes are stale for the folder or not numbered, since the numbers would not be what take takes."""
    found = found or {}
    if not found.get("offers") or found.get("unnumbered") or (folder is not None and (Path(folder) / N.NOTES_FILE).exists() and not N.fresh(folder, found)):
        return []
    notes = found.get("notes", [])

    def painted(n: dict) -> bool:
        if check is not None and n.get("check") != check:
            return False
        says = n.get("says")
        return says == "no" or (says == "unknown" and (unknown or _commanded(n))) or (says == "costs" and costs)
    out = []
    for offer in found["offers"]:
        if not isinstance(offer, dict) or not offer.get("n"):
            continue
        mine = [notes[k] for k in offer.get("notes") or [offer.get("note")] if isinstance(k, int) and 0 <= k < len(notes) and isinstance(notes[k], dict) and painted(notes[k])]
        if not mine:
            continue
        at = next((n["at"] for n in mine if isinstance(n.get("at"), list) and len(n["at"]) == 3), None)
        if at is None:
            pts = [p for n in mine for x in n.get("about", []) for p in scene.points.get(x, [])]
            if not pts:
                continue
            pts = np.asarray(pts, dtype=float)
            middle = (pts.min(axis=0) + pts.max(axis=0)) / 2.0
            at = [float(c) for c in pts[int(np.argmin(np.linalg.norm(pts - middle, axis=1)))]]  # the point of it nearest its middle, so the mark is on it
        out.append((offer["n"], at, N.worst(n.get("says") for n in mine), _offer_words(offer)))
    return out


# --- the wind, drawn: what each foot must hold, from the wind check's own figures ----------------------------

WIND_CHECK = "standing.wind"
COMPASS = {"north": 0, "north-east": 45, "east": 90, "south-east": 135, "south": 180, "south-west": 225, "west": 270, "north-west": 315}  # the drawing's: y to the north
WIND_UP = (0.72, 0.16, 0.10)
WIND_SIDE = (0.12, 0.32, 0.70)
WIND_BOUNDS = (("sheet", 11, 0.45), ("bare", 3, 1.0))  # (bound, width px, how much of its colour): the sheet thick and pale, the bare timber thin and full, laid over it
WIND_ARROW_SHARE = 0.35  # the longest arrow of each kind, as a share of the structure's radius. A choice of this tool


def _compass(word):
    a = COMPASS.get(str(word))
    return None if a is None else np.array([math.sin(math.radians(a)), math.cos(math.radians(a)), 0.0])


def _nice(v: float) -> float:
    """A round figure (1, 2 or 5 times a power of ten) at or above v."""
    if v <= 0:
        return 1.0
    k = 10 ** math.floor(math.log10(v))
    return next(m * k for m in (1, 2, 5, 10) if m * k >= v - 1e-12)


def wind_note(found: dict | None, year: str | None) -> dict | None:
    notes = [n for n in (found or {}).get("notes", []) if isinstance(n, dict) and n.get("check") == WIND_CHECK and isinstance(n.get("figures"), dict)]
    return next((n for n in notes if n.get("phase") == year), notes[0] if notes else None)


def wind_arrows(s: Structure, found: dict | None, year: str | None, radius: float) -> dict:
    """What the wind check's figures say each foot must hold, as arrows to draw: {"arrows": [(start, end, colour, width, kind)], "worst": [...], "kn_per_m": {...},
    "missing": [words], "phase"}. Only the notes' figures are read; a figure not there is not drawn, and named in `missing`."""
    note = wind_note(found, year)
    if note is None:
        return {"arrows": [], "worst": [], "kn_per_m": {}, "missing": [f"{WIND_CHECK} has no notes here: python -m bower.table look <folder> --check={WIND_CHECK}"], "phase": None}
    feet_said = note["figures"].get("feet") if isinstance(note["figures"].get("feet"), dict) else {}
    places = {f.get("id"): f.get("at_m") for f in s.feet if isinstance(f, dict)}
    missing, pushes = [], []  # (foot, bound, kind, kN signed or sized, way)
    for foot in places:
        said = feet_said.get(foot)
        if not isinstance(said, dict):
            missing.append(f"{foot}: no figures")
            continue
        for bound, _, _ in WIND_BOUNDS:
            got = said.get(bound) if isinstance(said.get(bound), dict) else {}
            down = got.get("down_kn")
            if isinstance(down, (int, float)):
                pushes.append((foot, bound, "up", -float(down), None))
            else:
                missing.append(f"{foot}: up or down {bound}")
            side, way = got.get("side_kn"), _compass(got.get("side_way"))
            if isinstance(side, (int, float)) and (way is not None or not side):
                pushes.append((foot, bound, "side", float(side), way))
            else:
                missing.append(f"{foot}: sideways {bound}")
    for foot in feet_said:
        if foot not in places:
            missing.append(f"{foot}: figures for a foot not in this structure")
    out = {"arrows": [], "worst": [], "kn_per_m": {}, "missing": missing, "phase": note.get("phase")}
    for kind in ("up", "side"):
        biggest = max((abs(v) for _, _, k, v, _ in pushes if k == kind), default=0.0)
        out["kn_per_m"][kind] = _nice(biggest / max(radius * WIND_ARROW_SHARE, 1e-6)) if biggest > 0 else None
    for bound, width, keep in WIND_BOUNDS:
        for foot, b, kind, v, way in pushes:
            if b != bound or not v or not isinstance(places.get(foot), list):
                continue
            at = np.asarray(places[foot], dtype=float)
            length = abs(v) / out["kn_per_m"][kind]
            colour = _wash(WIND_UP if kind == "up" else WIND_SIDE, keep)
            if kind == "up":
                start, end = (at, at + [0, 0, length]) if v > 0 else (at + [0, 0, length], at)
            else:
                start, end = at, at + way * length
            out["arrows"].append((start, end, colour, width, kind, foot, bound, v))
    for bound, _, _ in WIND_BOUNDS:  # the wind that pulls a foot up hardest, for each bound
        best = max((((said.get(bound) or {}).get("pulled_up_kn") or 0.0, foot, (said.get(bound) or {}).get("up_from")) for foot, said in feet_said.items() if isinstance(said, dict)),
                   key=lambda x: x[0], default=(0.0, None, None))  # the first of equals, in the check's own order
        if best[0] > 0 and _compass(best[2]) is not None:
            out["worst"].append((bound, best[2], best[1], best[0]))
    return out


def _arrow(pen, p, q, colour, width: int) -> None:
    p, q = np.asarray(p, dtype=float), np.asarray(q, dtype=float)
    d = q - p
    n = float(np.hypot(*d))
    if n < 1.0:
        return
    u = d / n
    head = max(8.0, width * 2.2)
    back = q - u * head
    side = np.array([-u[1], u[0]]) * head * 0.55
    pen.line([tuple(p), tuple(back)], fill=colour, width=width)
    pen.polygon([tuple(q), tuple(back + side), tuple(back - side)], fill=colour)


def draw_wind(img, cam: Camera, s: Structure, got: dict, centre, radius: float) -> list:
    """The feet's arrows and the worst winds' compass arrows laid over a picture; gives the lines for its legend."""
    pen, font = ImageDraw.Draw(img, "RGBA"), _font(13)
    level = _level(s)
    for start, end, colour, width, *_ in got["arrows"]:
        (a, b), z = cam.project([start, end])
        if np.all(z > 0.05):
            _arrow(pen, a, b, _rgb(colour), width)
    # the worst winds as a compass in the picture's lower left corner, each arrow the way that wind blows as seen from here
    w, h = img.size
    hub = np.array([70.0, h - 70.0])
    if got["worst"]:
        pen.ellipse([hub[0] - 46, hub[1] - 46, hub[0] + 46, hub[1] + 46], outline=(150, 150, 150), width=1)
        north = _compass("north")
        (c0, c1), _ = cam.project([np.asarray(centre), np.asarray(centre) + north])
        nd = (c1 - c0) / max(float(np.hypot(*(c1 - c0))), 1e-9)
        pen.text(tuple(hub + nd * 58), "N", fill=(110, 110, 105), font=font, anchor="mm")
    said = []
    for bound, frm, foot, kn in got["worst"]:
        way = -_compass(frm)  # it blows away from where it comes from
        (c0, c1), _ = cam.project([np.asarray(centre), np.asarray(centre) + way])
        d = (c1 - c0) / max(float(np.hypot(*(c1 - c0))), 1e-9)
        _arrow(pen, hub - d * 40, hub + d * 40, (60, 60, 60), 9 if bound == "sheet" else 3)
        said.append(f"from the {frm} ({foot} pulled up {kn:.1f} kN {'as a sheet' if bound == 'sheet' else 'bare'})")
        top = next((e for st, e, _, _, kind, f, bd, v in got["arrows"] if f == foot and bd == bound and kind == "up"), None)
        if top is not None:
            (p,), (zz,) = cam.project([top])
            if zz > 0.05:
                pen.text(tuple(p + (6, -14 if bound == "sheet" else 4)), f"{foot}: {kn:.1f} kN {'as a sheet' if bound == 'sheet' else 'bare'}", fill=_rgb(WIND_UP), font=font)
    lines = []
    up, side = got["kn_per_m"].get("up"), got["kn_per_m"].get("side")
    if up or side:
        lines.append("Wind at the feet, from " + WIND_CHECK + " (only its figures): red up or down, blue sideways (the way the foot is pushed); thin dark: bare timber (a floor); thick pale: as a solid sheet (a ceiling).")
        lines.append("Scale: " + "; ".join(x for x in ((f"up or down, 1 m of arrow = {up:g} kN" if up else ""), (f"sideways, 1 m of arrow = {side:g} kN" if side else "")) if x)
                     + ".")
    if got["worst"]:
        lines.append("Compass, lower left: the wind that pulls a foot up hardest, the way it blows, thick as a sheet, thin bare:")
        lines += [f"    {x}" for x in said]
    return lines


def sketch(folder, size=(1400, 900), view: str | None = None, bearing: tuple | None = None, about: str | None = None,
           phase: str | None = None, check: str | None = None, marks: bool = False, note: int | None = None,
           s: Structure | None = None, found: dict | None = None, nth: int = 0, stems: str | None = None, plain: bool = False, plan: bool = False,
           keep: dict | None = None, cover: dict | None = None, ghost: Structure | None = None, moved: set | None = None, also: str = "", costs: bool = False,
           unknown: bool = False, offered: bool = True, alarm: set | None = None, tried: set | None = None):
    """One picture of a folder, as the command draws it: (the image, its camera, what was said of the camera). `nth` picks the next least hidden bearing for --about.

    `alarm`, where given, is what is outlined red in place of everything a no names (a try's picture: only what its noes newly name); `tried` is outlined in the page's violet.

    `keep`, where given, holds the camera, the figure and the ghosting chosen: given back filled where empty, and used as they are where filled, so that several
    pictures (one for each year) are framed alike. `cover` is the plants' voice's answer to draw from, where not the one beside the folder.
    `ghost` is the structure as it was before some moves, drawn as a faint ghost where it differs (`moved`, the ids the moves changed); with `moved`, and
    not `plain`, what the moves did not change is drawn quiet. `also` is said at the end of the caption. Costs are painted only where `costs`; with `check`, graded by its figure."""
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
    if check == WIND_CHECK and phase is None and wind_note(found, None) is not None:  # the year the wind is asked of, unless another is asked for
        year = wind_note(found, None).get("phase") or year
    shown = _marks(found, about, check) if marks or note is not None else []
    if note is not None and not any(n == note for n, _, _, _ in shown):
        raise SketchError(f"There is no note {note} with a place" + (f" about {about}" if about else "") + (f": the notes are numbered 1 to {len(shown)}." if shown else ": none has one."))
    if stems is None:  # the room check's notes are about the thickness each stem is meant to reach: drawn at that
        of_note = _marks(found, about, check, whole=True)[note - 1].get("check") if note is not None else None
        stems = "planned" if (marks and check == ROOM_CHECK) or of_note == ROOM_CHECK else "known"
    if stems not in STEMS:
        raise SketchError(f"--stems is one of {', '.join(STEMS)}, not {stems!r}")
    scene = build(s, found, year, check, stems, plain=plain, cover=_cover(folder) if cover is None else cover, costs=costs, unknown=unknown)
    if alarm is not None and not plain:
        scene.alarm = set(alarm) - {bid for bid, _ in scene.blocks}
    if tried:
        scene.tried = set(tried) & set(scene.points)
    if moved is not None and not plain:
        _quiet(scene, moved)
    if ghost is not None:
        then_year = year if year in structure.phase_years(ghost) else None
        then = build(ghost, None, then_year, None, stems, plain=True, cover={})
        _ghost_of(scene, then, moved if moved is not None else None, gone=(set(then.points) - set(scene.points)) if tried is not None else None)
    shown_paint = _paint(found, year, check, costs, unknown)
    painted = _painted(shown_paint) and not plain
    needs_none = painted and not any(set(str(e.get("says", ""))) & set("nu" + ("c" if costs else "")) for e in shown_paint.values() if isinstance(e, dict))
    costs_left = 0 if costs or plain else costs_noted(found, check)
    unknowns_left = 0 if unknown or plain else unknowns_unanswerable(found, check)
    offers = [] if plain or marks or note is not None or not offered else _offer_marks(scene, folder, found, check, costs, unknown)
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
    kept = keep if keep is not None and "cam" in keep else None
    if kept is not None:
        cam, said = kept["cam"], kept["said"]
        if kept.get("fade") is not None:
            scene.fade_all_but(kept["fade"])
    elif plan:
        pts = _points(scene, set(abouts)) if abouts else _points(scene)
        lo, hi = pts.min(axis=0), pts.max(axis=0)
        centre = (lo + hi) / 2.0
        w, h = size
        width = max(hi[0] - lo[0], (hi[1] - lo[1]) * w / h, 1.0) * 1.15
        cam, said = Camera(centre + np.array([0.0, 0.0, 100.0]), centre, size, ortho_m=width), "a plan, straight down" + (f" on {about}" if about else "")
    elif chosen is not None:
        cam, said = _from_view(chosen, size), f"the view {chosen.get('id')}"
    elif about is not None:
        keep_ = set(abouts).union(*(_touching(s, found, one) for one in abouts))
        target = _points(scene, set(abouts))
        if note is not None:
            at = np.asarray(next(a for n, a, _, _ in shown if n == note), dtype=float)
            near = target[np.linalg.norm(target - at, axis=1) < 1.0]
            target = np.vstack([near, [at + d for d in np.eye(3) * 0.4], [at - d for d in np.eye(3) * 0.4]])
            keep_ |= set(_marks(found, about, check, whole=True)[note - 1].get("about", []))  # what the note is about is kept whole too
        cams = _about_camera(scene, target, set(abouts) | set(pair), size, bearing)  # least hidden by anything else, its own timber too
        hidden, b, cam = cams[min(nth, len(cams) - 1)]
        name = min(BEARINGS, key=lambda bn: min(abs(bn[0] - b), 360 - abs(bn[0] - b)))[1]
        said = f"{about}{f' at note {note}' if note is not None else ''} from the {name}"
        scene.fade_all_but(keep_ | {"person"})
        around = target
        fade = keep_ | {"person"}
    else:
        b, e = bearing if bearing is not None else (200.0, 22.0)
        centre, radius = _middle(scene)
        cam, said = _fitted(scene, _orbit(centre, radius, b, e, size)), f"from a bearing of {b:g} degrees, {e:g} degrees up"
    if kept is not None:
        fig = kept.get("fig")
    else:
        fig = None if plan else _place_figure(scene, cam, s, around)
    if kept is None and fig is None and chosen is None and about is None and not plan:  # an orbit: moved back until the figure fits beside it too
        side = _unit(np.array([cam.right[0], cam.right[1], 0.0]))
        pts = _points(scene)
        centre = (pts.min(axis=0) + pts.max(axis=0)) / 2.0
        foot = centre + side * (float(((pts - centre) @ side).max()) + 0.7)
        foot[2] = _level(s)
        fig = _figure_at(foot, side)
        cam = _fitted(scene, cam, 0.86, np.vstack([pts, np.concatenate(fig.quads).reshape(-1, 3)]))
    if keep is not None and kept is None:
        keep.update({"cam": cam, "said": said, "fig": fig, "fade": locals().get("fade")})
    if fig is not None:
        scene.merge(fig)
    behind = _seen_through(scene, cam)
    for bid in behind:  # a neighbour between the eye and the structure is drawn faint, and the caption says so
        scene.ghost = [g | (o == bid) for g, o in zip(scene.ghost, scene.owners)]
    img = draw(scene, cam, s, plan=plan)
    gone = _labels(img, cam, [(n, at, word) for n, at, word, _ in shown])[0] if marks else []
    if offers:
        gone = _labels(img, cam, [(n, at, word) for n, at, word, _ in offers])[0]
    wind_lines = []
    words_said = _caption_text(s, folder, found, year, check, painted, scene, fig is not None, stems, plain, plan, costs)
    if check == WIND_CHECK:
        centre_, radius_ = _middle(scene)
        got = wind_arrows(s, found, year, radius_)
        wind_lines = draw_wind(img, cam, s, got, centre_, radius_)
        if got["phase"] and got["phase"] != year:
            words_said += f"; the wind is asked of {got['phase']}, not this year: arrows from {got['phase']}"
        if got["missing"]:
            words_said += "; not given by the wind check, so not drawn: " + ", ".join(got["missing"][:6]) + (f" and {len(got['missing']) - 6} more" if len(got["missing"]) > 6 else "")
    if needs_none and check is None:
        words_said = words_said.replace("what needs you (no and unknown)", "what needs you (no and unknown), and nothing here does", 1)
    _caption(img, words_said + (f"; {pair[0]} dark, {pair[1]} light" if pair else "")
             + "".join(f"; seen through {bid} from behind it: {bid} drawn faint" for bid in behind) + also)
    if painted or costs_left or unknowns_left:
        words = ["fine"] + (["costs"] if costs else []) + ["no", "unknown"] + (["measure"] if any(w == "measure" for _, _, w, _ in shown) else [])
        left = ([f"costs: {costs_left} note{'' if costs_left == 1 else 's'}, not painted (--costs)"] if costs_left else []) + \
               ([f"unknown with nothing to do at the table: {unknowns_left} note{'' if unknowns_left == 1 else 's'}, not painted (--unknown)"] if unknowns_left else [])
        img = _legend(img, words, left, scene.grade)
    if offers:
        img = _strip(img, [(n, word, text) for n, _, word, text in offers], gone)
    if wind_lines:
        img = _foot(img, wind_lines)
    if marks:
        img = _strip(img, [(n, word, _lead(text, abouts[0] if len(abouts) == 1 else None)) for n, _, word, text in shown] + _placeless(s, found, about, check), gone)
    return img, cam, f"{said}, {('year ' + str(structure.phase_years(s).get(year))) if year else 'no phases'}"


# --- a move shown as a shape: the structure as some moves would leave it, against how it is now -----------

QUIET = 0.4  # how much of its own colour a thing the moves did not change keeps, washed towards white: the eye goes to what changed. A choice of this tool


def _wash(colour, keep: float = QUIET):
    return tuple(1.0 - (1.0 - c) * keep for c in colour)


def _quiet(scene: _Scene, moved: set) -> None:
    """Everything the moves did not change drawn quiet: its faces and lines washed towards white, its edges with them."""
    for k, owners in enumerate(scene.owners):
        still = ~np.isin(owners, list(moved)) & (owners != "")
        if still.any():
            colours = np.array(scene.colours[k], dtype=float)
            colours[still] = 1.0 - (1.0 - colours[still]) * QUIET
            scene.colours[k] = colours
    scene.segments = [seg if seg[3] in moved else (seg[0], seg[1], _wash(seg[2]), *seg[3:]) for seg in scene.segments]
    scene.over = [x if x[3] in moved else (x[0], x[1], _wash(x[2]), x[3]) for x in scene.over]


def _ghost_of(scene: _Scene, then: _Scene, moved: set | None, gone: set | None = None) -> None:
    """How it was, laid in as a faint ghost: only what the moves changed (everything, where `moved` is None), its cables washed. What is in `gone` (taken away) is ghosted in the page's faint red."""
    gone = gone or set()
    for k, owners in enumerate(then.owners):
        mine = np.ones(len(owners), bool) if moved is None else np.isin(owners, list(moved))
        if not mine.any():
            continue
        scene.quads.append(then.quads[k][mine])
        colours = np.array(then.colours[k], dtype=float)[mine]
        if gone:
            colours[np.isin(owners[mine], list(gone))] = GONE
        scene.colours.append(colours)
        scene.out.append(then.out[k][mine])
        scene.edged.append(np.zeros(int(mine.sum()), int))
        scene.ghost.append(np.ones(int(mine.sum()), bool))
        scene.owners.append(np.full(int(mine.sum()), "", dtype=object))  # never outlined, never found as the thing itself
    scene.segments += [(a, b, _wash(GONE if o in gone else c, 0.25 if o not in gone else 0.6), "", *rest) for a, b, c, o, *rest in then.segments if moved is None or o in moved]
    for thing, pts in then.points.items():
        if moved is None or thing in moved:
            scene.place(f"{thing} (before)", pts)  # framed in, so a thing moved out of the picture is still seen


def _filed_line(m) -> tuple:
    return (m.width, m.depth, tuple((tuple(a.co), tuple(a.handle_left), tuple(a.handle_right), None if a.depth_axis is None else tuple(a.depth_axis)) for a in m.path.anchors))


MOVED_KINDS = ("cables", "living_members", "bonds", "places", "beds", "plants", "sensors", "blocks", "meetings")


def moved_by(before: Structure, after: Structure) -> set:
    """The ids of what differs between two states of a structure: lines whose curve, section or years differ, things written differently, things there in only one,
    and what hangs on a changed line (a stem or cable along it, a bond on such a stem) with it."""
    out = set()
    la, lb = {m.id: m for m in before.lines}, {m.id: m for m in after.lines}
    for i in set(la) | set(lb):
        x, y = la.get(i), lb.get(i)
        if x is None or y is None or _filed_line(x) != _filed_line(y) or before.line_phases.get(i) != after.line_phases.get(i):
            out.add(i)
    for kind in MOVED_KINDS:
        da = {t.get("id"): t for t in getattr(before, kind, None) or [] if isinstance(t, dict)}
        db = {t.get("id"): t for t in getattr(after, kind, None) or [] if isinstance(t, dict)}
        for i in set(da) | set(db):
            if json.dumps(da.get(i), sort_keys=True, default=str) != json.dumps(db.get(i), sort_keys=True, default=str):
                out.add(i)
    for s in (before, after):
        for kind in ("cables", "living_members"):
            out |= {t["id"] for t in getattr(s, kind) if isinstance(t, dict) and isinstance(t.get("id"), str) and (t.get("along") in out or t.get("line") in out)}
        out |= {b["id"] for b in s.bonds if isinstance(b, dict) and isinstance(b.get("id"), str) and any(isinstance(j, dict) and (j.get("living") in out or j.get("line") in out) for j in b.get("joins") or [])}
    out.discard(None)
    return out


def _commands(folder, what: list) -> list:
    """Moves as commands for this folder: each a number from its last look (the offer's command) or a command as given. Refused in words where a number is not one offered now."""
    found = N.read(folder)
    out = []
    for item in what:
        if str(item).strip().isdigit():
            if found is None or not N.fresh(folder, found) or found.get("unnumbered"):
                raise SketchError("the folder has changed since the look whose numbers these are, so they may no longer be what was offered: look again (python -m bower.table look), and try numbers from that")
            offers = {o["n"]: o for o in found.get("offers", [])}
            if int(item) not in offers:
                raise SketchError(f"no move {item} is offered: {len(offers)} are")
            out.append(offers[int(item)]["command"])
        else:
            out.append(str(item))
    return out


@contextlib.contextmanager
def tried(folder, what: list, wait_s: float | None = 2.0):
    """The structure as some moves would leave it, in a scratch copy that is thrown away after: yields (the scratch folder, the journal entries of the moves made, those refused, the notes there).
    Through the table's `trying` where it has one; else the folder's two files copied as `table.try_moves` copies them. Nothing in the folder changes."""
    from . import table as T

    if hasattr(T, "trying") and hasattr(T, "_commands_for"):  # as `try` takes them: offer numbers, short moves and whole ones, an offer of several moves tried whole
        try:
            T._commands_for(folder, list(what))  # each refused, in words, before anything is made
        except (T.TableError, StructureError) as error:
            raise SketchError(str(error)) from None
        told = {}
        try:
            with T.trying(folder, list(what), told) as scratch:
                scratch = Path(scratch)
                did = T.journal(scratch)
                found = N.read(scratch)
                if found is None or not N.fresh(scratch, found):
                    found = T.look(scratch, wait_s=wait_s, numbered=False)
                yield scratch, did, list(told.get("refused") or []), found
        except (T.TableError, StructureError) as error:
            raise SketchError(str(error)) from None
        return
    commands = _commands(folder, what)
    try:
        words = [T._command_args(folder, c) for c in commands]  # each refused, in words, before anything is made
    except (T.TableError, StructureError) as error:
        raise SketchError(str(error)) from None
    refused = []
    if hasattr(T, "trying"):
        with T.trying(folder, commands) as scratch:
            scratch = Path(scratch)
            did = T.journal(scratch)[-len(commands):]
            found = N.read(scratch)
            if found is None or not N.fresh(scratch, found):
                found = T.look(scratch, wait_s=wait_s, numbered=False)
            yield scratch, did, refused, found
        return
    import shutil
    import tempfile
    s = structure.read(folder, sound=False)
    scratch = Path(tempfile.mkdtemp(prefix="bower-sketch-try-")) / s.name
    try:
        scratch.mkdir()
        for name in (structure.STRUCTURE_FILE, structure.TIMBER_FILE):
            shutil.copyfile(Path(folder) / name, scratch / name)
        for n, args in enumerate(words, 1):
            try:
                T._move([args[0], str(scratch)] + list(args[2:]))
            except (T.TableError, StructureError) as error:
                refused.append(f"move {n} was refused, so the rest were tried without it: {error}")
        did = T.journal(scratch)
        found = T.look(scratch, wait_s=wait_s, numbered=False)
        yield scratch, did, refused, found
    finally:
        shutil.rmtree(scratch.parent, ignore_errors=True)


DONE = {"reshape": "reshaped", "move": "moved", "nudge": "moved", "train": "trained", "retrain": "retrained", "bond": "bonded", "join": "joined", "draw": "drawn",
        "remove": "taken away", "stays": "given its years", "phase": "phases added", "place": "placed", "want": "wanted", "string": "strung", "plant": "planted",
        "restring": "restrung", "span": "spanned", "extend": "extended", "tie": "tied", "resection": "given a new section", "unstring": "taken away", "unplant": "taken out"}


def tried_words(entries: list) -> str:
    """What was tried, in one line, from each move's verb and thing: "tried: 7 moves (E.1, E.2, ...: sections turned)", or each thing with its own verb where they differ."""
    said = []
    for e in entries:
        thing = e.get("thing") or e.get("line") or e.get("plant") or e.get("cable") or "?"
        verb = "sections turned" if "section turned" in str(e.get("facing", "")) else DONE.get(e.get("did"), str(e.get("did", "moved")).replace("_", " "))
        said.append((str(thing), verb))
    if not said:
        return "tried: no move was made"
    head = f"tried: {len(said)} move{'s' if len(said) != 1 else ''}"
    verbs = list(dict.fromkeys(v for _, v in said))
    if len(verbs) == 1:
        return f"{head} ({', '.join(x for x, _ in said)}: {verbs[0]})"
    things = lambda v: [x for x, w in said if w == v]  # noqa: E731
    return f"{head} ({', '.join(f'{_names(things(v))} {v}' for v in verbs)})"  # commas inside, so that the caption, broken at its semicolons, keeps it on one line


def most_moved(before: dict | None, after: dict | None, n: int = 3) -> list:
    """The figures a try weighs (the table's own, `table._weighed`) that moved most, by how far each moved against its size: lines 'who (check): label before -> after'."""
    from . import table as T

    def table_of(found):
        out = {}
        for note in (found or {}).get("notes", []):
            for label, value in T._weighed(note.get("figures")).items():
                out[(note["check"], tuple(note["about"]), note.get("phase"), label)] = value
        return out
    was, now = table_of(before), table_of(after)
    ranked = []
    for key in set(was) & set(now):
        a, b = was[key], now[key]
        if abs(a - b) > 1e-9 * max(1.0, abs(a)):
            ranked.append((abs(a - b) / max(abs(a), abs(b), 1e-9), key, a, b))
    ranked.sort(key=lambda r: (-r[0], str(r[1])))
    fmt = lambda v: f"{v:.3g}" if isinstance(v, float) else str(v)  # noqa: E731
    out = []
    for _, (check_id, about, phase, label), a, b in ranked[:n]:
        who = (", ".join(about[:2]) + (f" and {len(about) - 2} more" if len(about) > 2 else "")) or "the structure"
        out.append(f"{who} ({check_id}{', ' + phase if phase else ''}): {label}  {fmt(a)} -> {fmt(b)}")
    return out


def _foot(img, lines: list) -> "Image.Image":
    """Lines of text in a band under a picture."""
    font = _font(15)
    out = Image.new("RGB", (img.width, img.height + 10 + 21 * len(lines)), (255, 255, 255))
    out.paste(img, (0, 0))
    pen = ImageDraw.Draw(out)
    for k, line in enumerate(lines):
        pen.text((10, img.height + 6 + 21 * k), line, fill=(40, 40, 40), font=font)
    return out


def _no_keys(note: dict) -> set:
    """The ways a no is known as the same no before and after a try: the table's own key, and its check, what it is about and its year (the try's notes and the folder's can differ in kind)."""
    from . import table as T
    keys = {("loose", note.get("check"), tuple(sorted(str(a) for a in note.get("about") or [])), note.get("phase"))}
    if hasattr(T, "note_key"):
        keys.add(T.note_key(note))
    return keys


def noes_brought(before: dict | None, after: dict | None) -> tuple[list, int, int]:
    """The noes a try brings, set against the folder's: (the noes after that were not there before, how many there before are there still, how many there before are gone)."""
    def noes(found):
        return [n for n in (found or {}).get("notes", []) if isinstance(n, dict) and n.get("says") == "no"]
    was, now = noes(before), noes(after)
    was_keys = set().union(*(_no_keys(n) for n in was)) if was else set()
    now_keys = set().union(*(_no_keys(n) for n in now)) if now else set()
    brought = [n for n in now if not (_no_keys(n) & was_keys)]
    stays = sum(1 for n in was if _no_keys(n) & now_keys)
    return brought, stays, len(was) - stays


def _try_key(brought: list, stays: int, cured: int, moved: set, plain: bool) -> str:
    """What a try's picture's outlines are, for its caption: the violet, the red, and the noes there before."""
    if plain:
        return "; outlined violet: what the moves make or change"
    named = sorted({str(a) for n in brought for a in n.get("about") or []})
    red = (f"; outlined red: a no the moves bring ({len(brought)}, on {_names(named[:6])}{f' and {len(named) - 6} more' if len(named) > 6 else ''})" if brought
           else "; the moves bring no new no")
    old = (f"; {stays} no there before and still there: painted as in the plain picture, not outlined" if stays else "") + (f"; {cured} no there before gone" if cured else "")
    return "; outlined violet: what the moves make or change" + red + old


def try_pictures(folder, what: list, size=(1400, 900), view: str | None = None, bearing: tuple | None = None, side_by_side: bool = False, in_years: bool = False,
                 wait_s: float | None = 2.0, **choices) -> list:
    """Pictures of a folder as some moves would leave it, made on a scratch copy: [(label, image)]. One picture, with how it is now as the ghost; or, `side_by_side`, now and after from
    one camera; or, `in_years`, the tried design through its years. Under the picture after: the three weighed figures that moved most. Nothing in the folder changes.

    What the moves make or change is outlined in the live page's violet, what they take away ghosted in its faint red. Only a no the moves bring is outlined red: a no that was there
    before is painted as the plain picture paints it, and the caption counts each."""
    before_s, before_found = _read(folder)
    with tried(folder, what, wait_s) as (scratch, did, refused, after_found):
        after_s, _ = _read(scratch)
        moved = moved_by(before_s, after_s)
        brought, stays, cured = noes_brought(before_found, after_found)
        alarm = {str(a) for n in brought for a in n.get("about") or []}
        ids = lambda s: {m.id for m in s.lines} | {str(t.get("id")) for kind in MOVED_KINDS for t in getattr(s, kind, None) or [] if isinstance(t, dict)}  # noqa: E731
        tried_things, taken = moved & ids(after_s), moved & (ids(before_s) - ids(after_s))
        as_now = dict(choices)
        choices = {**choices, "alarm": alarm, "tried": tried_things}
        told = "; " + tried_words(did) + (f" ({len(refused)} refused: the try's own report says why)" if refused else "")  # one line: the full words are the try's report's
        key_now = "" if choices.get("plain") else "; what the moves change drawn full, the rest quiet"
        key = ("; how it is now: the faint ghost" + (f"; taken away ({_names(sorted(taken))}): a faint red ghost" if taken else "") if not side_by_side else "") \
            + key_now + _try_key(brought, stays, cured, moved, bool(choices.get("plain")))
        weighed = most_moved(before_found, after_found)
        foot = (["Moved most, before -> after (the try's weighed figures):"] + ["  " + w for w in weighed]) if weighed else ["None of the figures a try weighs moved (or a voice had not answered when the try ended)."]
        moved_most = ("; moved most: " + "; ".join(w.strip() for w in weighed)) if weighed else "; none of the figures a try weighs moved"
        if in_years:  # a sheet scales each picture alike, so what moved most is said in the last label, not in a band under it
            pictures = years(scratch, size, view, bearing, ghost=before_s, moved=moved, also=told + key, **choices)
            return pictures[:-1] + [(pictures[-1][0] + moved_most, pictures[-1][1])]
        keep = {}
        img, _, _ = sketch(scratch, size, view, bearing, s=after_s, found=after_found, keep=keep, ghost=None if side_by_side else before_s, moved=moved, also=told + key, **choices)
        if not side_by_side:
            return [("after", _foot(img, foot))]
        now, _, _ = sketch(folder, size, view, bearing, s=before_s, found=before_found, keep=keep, moved=moved, also="; now, before the moves tried" + key_now, **as_now)
        return [("now, before the moves tried", now), ("after the moves tried" + moved_most, img)]


# --- a near miss, seen: where two timbers come nearest, and the gap between them -----------------

DIMENSION = (0.10, 0.10, 0.12)  # the gap's dimension line and its figure
INSET = 0.34  # the view from above, as a share of the picture's width. A choice of this tool


def nearest(s: Structure, a: str, b: str) -> dict:
    """Where two lines come nearest: {"at_a", "at_b" (m along each), "pa", "pb" (their centre-line points), "clear_m" (surface to surface, less than nought where they pass into each other),
    "how" (in words: where the figure comes from), "lies" (meetings' words for which way b lies, or None)}. From the table's own meetings measure (meetings.how_near) where it has one;
    else the nearest points of the two centre lines, less the half sections, which the words say."""
    lines = {m.id: m for m in s.lines}
    for x in (a, b):
        if x not in lines:
            raise SketchError(f"There is no line {x!r} in this structure: --near is two of its lines, such as --near={s.lines[0].id},{s.lines[-1].id}" if s.lines else "This structure has no lines.")
    if a == b:
        raise SketchError("--near is two different lines")
    pa_path, pb_path = structure.as_filed(lines[a]).path, structure.as_filed(lines[b]).path
    try:
        from . import meetings
        said = meetings.how_near(s, a, b) if hasattr(meetings, "how_near") else None
    except Exception:  # noqa: BLE001 - the measure could not say: the centre lines are used, and the words say so
        said = None
    if said:
        at_a, at_b = float(said["at_m"]), float(said["other_at_m"])
        how = "surface to surface, as the meetings check measures it" + (" (between straight pieces of section: a little under the truth)" if said.get("measured") == "boxes" else "")
        clear, lies = float(said["clear_m"]), said.get("lies")
    else:
        sa = [st for st in pa_path.stations(STEP_M / 2)]
        sb = [st for st in pb_path.stations(STEP_M / 2)]
        A, B = np.array([x.point for x in sa]), np.array([x.point for x in sb])
        d = np.linalg.norm(A[:, None, :] - B[None, :, :], axis=2)
        i, j = np.unravel_index(int(np.argmin(d)), d.shape)
        at_a, at_b = sa[i].s, sb[j].s
        clear = float(d[i, j]) - (lines[a].depth + lines[b].depth) / 4.0 - (lines[a].width + lines[b].width) / 4.0
        how, lies = "centre line to centre line, less the half sections: a rough figure, since the meetings measure gave none", None
    pa, pb = np.asarray(pa_path.station_at(at_a).point, dtype=float), np.asarray(pb_path.station_at(at_b).point, dtype=float)
    return {"at_a": at_a, "at_b": at_b, "pa": pa, "pb": pb, "clear_m": clear, "how": how, "lies": lies,
            "ta": np.asarray(pa_path.station_at(at_a).tangent, dtype=float), "tb": np.asarray(pb_path.station_at(at_b).tangent, dtype=float)}


def _across(got: dict) -> np.ndarray:
    """The way across the gap: square to both lines where they cross at an angle, along what joins the two points where they run side by side."""
    n = np.cross(got["ta"], got["tb"])
    d = got["pb"] - got["pa"]
    if np.linalg.norm(n) > 0.05:
        n = _unit(n)
        return n if n @ d >= 0 else -n
    flat = d - (d @ got["ta"]) * got["ta"]
    return _unit(flat) if np.linalg.norm(flat) > 1e-9 else _unit(np.cross(got["ta"], [0.0, 0.0, 1.0]))


def _dimension(img, cam: Camera, p, q, label: str) -> None:
    """A dimension between two points: a line with a tick at each end and its figure beside it, on a pale ground so it reads over anything."""
    (a, b), z = cam.project(np.asarray([p, q], dtype=float))
    if np.any(z <= 0.05):
        return
    pen, font = ImageDraw.Draw(img, "RGBA"), _font(14)
    d = b - a
    length = float(np.linalg.norm(d))
    u = d / length if length > 1e-6 else np.array([1.0, 0.0])
    side = np.array([-u[1], u[0]])
    if length < 14:  # too short to draw between: arrows from outside, pointing in
        for end, way in ((a, -u), (b, u)):
            pen.line([tuple(end), tuple(end + way * 22)], fill=_rgb(DIMENSION), width=2)
    pen.line([tuple(a), tuple(b)], fill=_rgb(DIMENSION), width=2)
    for end in (a, b):
        pen.line([tuple(end - side * 7), tuple(end + side * 7)], fill=_rgb(DIMENSION), width=2)
    at = (a + b) / 2.0 + side * 18
    w = pen.textlength(label, font=font)
    pen.rectangle([at[0] - w / 2 - 4, at[1] - 10, at[0] + w / 2 + 4, at[1] + 10], fill=(255, 255, 255, 225))
    pen.text(tuple(at), label, fill=_rgb(DIMENSION), font=font, anchor="mm")


NEAR_TILT_DEG = 30.0  # two timbers that cross are seen from across the face where they meet, this far to one side, so each is seen at its width and the gap still reads


def near(folder, a: str, b: str, size=(1400, 900), phase: str | None = None, seen: dict | None = None, **choices) -> "Image.Image":
    """A close picture of where two lines come nearest: seen square to the gap (both lines across the picture, the gap between them in it), both full and the rest faint,
    the gap drawn as a dimension in mm, and a small view from above in a corner. The caption says where along each, how the figure was had, and which way the second lies."""
    if Image is None:
        raise SketchError("bower.sketch needs Pillow, which this Python does not have: pip install pillow")
    s, found = _read(folder)
    got = nearest(s, a, b)
    year = _phase(s, phase, None)
    scene = build(s, found, year, None, choices.get("stems") or "known", plain=choices.get("plain", False), cover=_cover(folder), costs=choices.get("costs", False), unknown=choices.get("unknown", False))
    scene.fade_all_but({a, b})
    across = _across(got)
    sides = [got["ta"] + got["tb"], got["ta"] - got["tb"]]
    look = max(sides, key=lambda v: float(np.linalg.norm(v)))  # both lines seen across the picture
    look = look - (look @ across) * across  # square to the gap, so the gap is seen at its length
    look = _unit(look) if np.linalg.norm(look) > 1e-9 else _unit(np.cross(across, [0.0, 0.0, 1.0]))
    crossing = bool(np.linalg.norm(np.cross(got["ta"], got["tb"])) > 0.05)
    if crossing:  # they cross at an angle (a lap, a crossing): seen along the edge of the face they meet on, both are a sliver
        tilt = math.radians(NEAR_TILT_DEG)
        look = _unit(across * math.cos(tilt) + look * math.sin(tilt))
    middle = (got["pa"] + got["pb"]) / 2.0
    reach = max(0.5, 8.0 * abs(got["clear_m"]), max(m.depth for m in s.lines if m.id in (a, b)) * 5.0)
    around = np.array([p for x in (a, b) for p in scene.points.get(x, []) if np.linalg.norm(np.asarray(p) - middle) <= reach] + [middle], dtype=float)
    cams = []
    for way in (look, -look):  # from the side with less of the rest in the way
        cam = _fitted(scene, Camera(middle - way * reach * 4.0, middle, size, 50.0), 0.8, around)
        cams.append((_in_the_way(scene, cam, around, {a, b}), cam))
    cam = min(cams, key=lambda c: c[0])[1]
    if seen is not None:  # for a test: the camera, the scene and the part of each line it was framed on
        seen.update(cam=cam, scene=scene, around=around, reach=reach, middle=middle)
    img = draw(scene, cam, s)
    clear = got["clear_m"]
    label = f"{clear * 1000:.0f} mm clear" if clear >= 0 else f"{-clear * 1000:.0f} mm into each other"
    half = across * abs(clear) / 2.0
    _dimension(img, cam, middle - half, middle + half, label)
    w, h = size
    iw = int(w * INSET)
    ih = int(iw * h / w)
    top = Camera(middle + np.array([0.0, 0.0, 50.0]), middle, (iw, ih), ortho_m=reach * 2.2)
    small = draw(scene, top, s, ground=False)
    flat = np.array([across[0], across[1], 0.0])
    flat = flat / np.linalg.norm(flat) * abs(clear) / 2.0 if np.linalg.norm(flat) > 1e-6 else flat
    level = float(np.linalg.norm(across[:2]))  # how much of the way across is level, and so seen from above
    _dimension(small, top, middle - flat, middle + flat, f"{abs(clear) * 1000:.0f} mm" if level >= 0.7 else f"{abs(clear) * 1000 * level:.0f} mm of it level; the rest up and down")
    ImageDraw.Draw(small).text((6, 4), "from above", fill=(60, 60, 60), font=_font(13))
    ImageDraw.Draw(small).rectangle([0, 0, iw - 1, ih - 1], outline=(150, 150, 150), width=2)
    img.paste(small, (w - iw - 8, h - ih - 8))
    lies = got.get("lies") or {}
    where = (f"; {b} lies {lies['up_down']}" + (f", to the {lies['compass']}" if lies.get("compass") and lies.get("up_down") == "level" else f" and to the {lies['compass']}" if lies.get("compass") else "") + f" of {a}") if lies else ""
    _caption(img, f"{Path(folder).name}; {a} and {b} come nearest {got['at_a']:.2f} m along {a} and {got['at_b']:.2f} m along {b}: {label}, {got['how']}{where}; "
                  + ("seen from across the face where they cross, a little to one side" if crossing else "seen square to the gap") + f", {a} and {b} full and the rest faint; the corner: from above")
    return img


# --- one piece, as a machine is told to make it: drawn from the pieces module's own figures ----------

CUT = (0.60, 0.42, 0.24)  # the cut wood at a notch's bottom
CUT_WALL = (0.74, 0.56, 0.36)  # and its walls
STEEL = (0.55, 0.57, 0.60)
HOLE = (0.10, 0.25, 0.70)
LAMELLA_LINE = (0.35, 0.28, 0.20)


def piece_figures(folder, piece_id: str) -> tuple[dict, list]:
    """What the pieces module says of one piece, by running it as a command (its insides are not used): (its --json record, the lines its --features prints). Refused in words where it says no such piece."""
    import subprocess
    here = Path(__file__).resolve().parents[1]
    where = str(Path(folder).resolve())
    asked = [sys.executable, "-m", "bower.pieces", where, f"--piece={piece_id}"]
    got = subprocess.run(asked + ["--json"], cwd=here, capture_output=True, text=True, encoding="utf-8")
    if got.returncode != 0:
        raise SketchError((got.stdout or got.stderr).strip() or f"bower.pieces said nothing of {piece_id}")
    try:
        record = json.loads(got.stdout)
    except json.JSONDecodeError:
        raise SketchError(f"bower.pieces did not answer in JSON for {piece_id}: {got.stdout.strip()[:200]}") from None
    record = record[0] if isinstance(record, list) and record else record
    words = subprocess.run(asked + ["--features"], cwd=here, capture_output=True, text=True, encoding="utf-8")
    return record, [x.rstrip() for x in (words.stdout or "").splitlines() if x.strip()]


def _twist_at(twist: list, along: float) -> float:
    pts = [(float(a), float(d)) for a, d in twist or [] if isinstance(a, (int, float)) and isinstance(d, (int, float))]
    if not pts:
        return -90.0
    if along <= pts[0][0]:
        return pts[0][1]
    for (a0, d0), (a1, d1) in zip(pts, pts[1:]):
        if along <= a1:
            return d0 + (d1 - d0) * ((along - a0) / (a1 - a0) if a1 > a0 else 0.0)
    return pts[-1][1]


def piece_solid(record: dict) -> dict:
    """The piece's solid in its own frame (metres), from its record alone: the centre line (`flat`), its section (`section_mm`, width by depth) turned by `twist_deg`
    (the depth in the piece's plane at -90). {"P": points, "W": width axes, "D": depth axes, "along": m, "width", "depth"}."""
    P = np.asarray(record.get("flat") or [], dtype=float)
    if len(P) < 2:
        raise SketchError(f"bower.pieces gives no centre line for {record.get('id')}")
    width, depth = (float(x) / 1000.0 for x in (record.get("section_mm") or [60, 140])[:2])
    T = np.gradient(P, axis=0)
    T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-12)
    z = np.array([0.0, 0.0, 1.0])
    along = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    D, W = np.empty_like(P), np.empty_like(P)
    for i in range(len(P)):
        n = _unit(np.cross(z, T[i]))
        th = math.radians(_twist_at(record.get("twist_deg"), along[i]))
        D[i] = _unit(-math.sin(th) * n + math.cos(th) * z)
        W[i] = _unit(np.cross(T[i], D[i]))
    return {"P": P, "W": W, "D": D, "T": T, "along": along, "width": width, "depth": depth}


def _piece_scene(solid: dict, feats: list) -> _Scene:
    """The piece as quads (four faces between stations and its two ends), and its foot as a plate beyond the end it stands on."""
    scene = _Scene()
    P, W, D = solid["P"], solid["W"] * solid["width"] / 2.0, solid["D"] * solid["depth"] / 2.0
    rings = np.stack([P + W + D, P - W + D, P - W - D, P + W - D], axis=1)
    k2 = np.array([1, 2, 3, 0])
    corners = np.stack([rings[:-1], rings[1:], rings[1:][:, k2], rings[:-1][:, k2]], axis=2).reshape(-1, 4, 3)
    mids = np.repeat((P[:-1] + P[1:]) / 2.0, 4, axis=0)
    scene.quads_of(corners, TIMBER, corners.mean(axis=1) - mids, edged=True, owner="piece")
    for i, back in ((0, -1.0), (len(P) - 1, 1.0)):
        scene.quad(rings[i], TIMBER, back * solid["T"][i], edged=True, owner="piece")
    scene.place("piece", P)
    for f in feats:
        if f.get("kind") != "foot":
            continue
        i = 0 if f.get("end") == "start" else len(P) - 1
        out = -solid["T"][0] if i == 0 else solid["T"][-1]
        hw, hd = solid["width"] / 2.0 + 0.03, solid["depth"] / 2.0 + 0.03
        e = P[i]
        box = [e + s1 * hw * solid["W"][i] + s2 * hd * solid["D"][i] + o * out for o in (0.0, 0.012) for s1, s2 in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
        box = np.asarray(box)
        middle = box.mean(axis=0)
        for face in BOX_FACES:
            quad = box[list(face)]
            scene.quad(quad, STEEL, quad.mean(axis=0) - middle, edged=True, owner="foot")
        scene.place("foot", box)
    return scene


NOTCH_KEYS = ("bottom_centre_mm", "along", "across", "normal", "length_mm")
NOTCH_SLACK_MM = 2.0  # how far two figures of one notch may differ and still be said to agree: rounding only. A choice of this tool
V1_WORDS = "this pieces output is bower.features/1: the notch's run across the piece is not given"


def _station(solid: dict, at_m: float) -> int:
    return int(np.argmin(np.abs(solid["along"] - float(at_m))))


def notch_shape(f: dict, solid: dict) -> dict:
    """A notch as it would be cut, in metres in the piece's frame: {"floor", "mouth"} (four corners each: a slot running along `run`, `slot_mm` wide square to it,
    across the piece's face to its edges, or stopping where `stops_mm` says, its floor at `bottom_centre_mm` and `depth_mm` below the face along `normal`), "red" (polygons
    where the feature disagrees with the piece), "said" (each disagreement in words), "schema" (1 or 2). From bower.features/2's keys where the feature has them; else, said,
    the slot from `skew_deg` and the piece's own section, through."""
    c = np.asarray(f["bottom_centre_mm"], dtype=float) / 1000.0
    a, x, n = (_unit(np.asarray(f[k], dtype=float)) for k in ("along", "across", "normal"))
    deep = float(f.get("depth_mm") or 0.0) / 1000.0
    i = _station(solid, f.get("at_m", 0.0))
    section_across = abs(x @ solid["W"][i]) * solid["width"] + abs(x @ solid["D"][i]) * solid["depth"]
    said, red = [], []
    if isinstance(f.get("run"), list) and _num_ok(f.get("slot_mm")):
        schema, r = 2, _unit(np.asarray(f["run"], dtype=float))
        slot = float(f["slot_mm"]) / 1000.0
        across = float(f["across_mm"]) / 1000.0 if _num_ok(f.get("across_mm")) else section_across
        if abs(across - section_across) * 1000.0 > NOTCH_SLACK_MM:
            said.append(f"{f['for']}: across_mm says the face is {across * 1000:.0f} mm wide, the piece's section {section_across * 1000:.0f} mm")
        through = f.get("through", True) is not False
        stops = [float(v) / 1000.0 for v in (f.get("stops_mm") or [0.0, 0.0])[:2]] if not through else [0.0, 0.0]
    else:
        schema = 1
        skew = math.radians(float(f.get("skew_deg") or 0.0))
        r = _unit(math.cos(skew) * x + math.sin(skew) * a)
        slot = float(f["length_mm"]) / 1000.0 * abs(math.cos(skew))
        across, through, stops = section_across, True, [0.0, 0.0]
        said.append(f"{f['for']}: {V1_WORDS}; drawn from its skew and the piece's own section, right through")
    r = _unit(r - (r @ n) * n)  # on the floor
    side = _unit(np.cross(n, r))
    rx = float(r @ x)
    floor = []
    if abs(rx) < 1e-6:  # it runs along the piece: it never crosses the face
        said.append(f"{f['for']}: its slot runs along the piece, not across it")
        rx = 1e-6
    for e, s in ((1, 1), (1, -1), (-1, -1), (-1, 1)):
        q = c + s * (slot / 2.0) * side
        t = (e * across / 2.0 - (q - c) @ x) / rx
        stop = stops[0] if e > 0 else stops[1]
        t -= e * math.copysign(1.0, rx) * stop
        floor.append(q + r * t)
    floor = np.array(floor)
    if not through and sum(stops) * abs(rx) >= across - 1e-6:  # the stops are along its run, which crosses the face at a slant
        said.append(f"{f['for']}: it stops {stops[0] * 1000:.0f} and {stops[1] * 1000:.0f} mm short of the edges along its run, more than the {across / abs(rx) * 1000:.0f} mm its run takes across the {across * 1000:.0f} mm face, so nothing is cut")
        red.append(floor)
    mouth = floor + n * deep
    taken, need = float(f["length_mm"]) / 1000.0, slot / max(abs(rx), 1e-6)  # a slot crossing the piece at a slant takes more of its length than its own width
    if schema == 2 and abs(need - taken) * 1000.0 > NOTCH_SLACK_MM:
        said.append(f"{f['for']}: length_mm says {taken * 1000:.0f} mm along the piece; a {slot * 1000:.0f} mm slot on that run takes {need * 1000:.0f}")
    half = abs(n @ solid["W"][i]) * solid["width"] / 2.0 + abs(n @ solid["D"][i]) * solid["depth"] / 2.0
    off = float((mouth.mean(axis=0) - solid["P"][i]) @ n) - half
    if abs(off) * 1000.0 > NOTCH_SLACK_MM:
        said.append(f"{f['for']}: its mouth lies {abs(off) * 1000:.0f} mm {'outside' if off > 0 else 'inside'} the piece's face: the floor and the depth do not meet the face")
        red.append(mouth)
    if deep >= 2.0 * half - 1e-6:
        said.append(f"{f['for']}: {deep * 1000:.0f} mm deep in a piece {2 * half * 1000:.0f} mm thick there: it would cut right through")
        red.append(floor)
    return {"floor": floor, "mouth": mouth, "red": red, "said": said, "schema": schema, "through": through}


def _num_ok(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 0


def _draw_features(img, cam: Camera, solid: dict, feats: list, plan: dict | None) -> list:
    """Each feature laid over the picture from its own numbers: a notch as a cut-out (its walls and bottom), drawn faint where its mouth looks away; a hole as a ring with its axis;
    the lamellae on the end that faces the eye. Gives what is said of them in the picture (notches on the far face)."""
    pen = ImageDraw.Draw(img, "RGBA")
    font = _font(12)
    said, far = [], []
    for f in feats:
        if f.get("kind") != "notch" or not all(k in f for k in NOTCH_KEYS):
            continue
        shape = notch_shape(f, solid)
        bottom, mouth = shape["floor"], shape["mouth"]
        said += [x for x in shape["said"] if x not in said]
        if isinstance(f.get("play_mm"), (int, float)) and f["play_mm"] > 0.5:
            said.append(f"{f['for']}: the cut leaves up to {f['play_mm']:.1f} mm of play beside {f.get('other', 'the other timber')}")
        facing = float(np.asarray(f["normal"], dtype=float) @ (cam.location - mouth.mean(axis=0))) > 0 if cam.ortho_m is None else float(np.asarray(f["normal"]) @ -cam.forward) > 0
        (b2, bz), (m2, mz) = cam.project(bottom), cam.project(mouth)
        if np.any(bz <= 0.05) or np.any(mz <= 0.05):
            continue
        if not facing:
            far.append(f["for"])
            pen.polygon([tuple(p) for p in m2], outline=_rgb(CUT) + (150,), width=1)
            continue
        walls = [(np.mean(np.concatenate([bz[[i, (i + 1) % 4]], mz[[i, (i + 1) % 4]]])), [tuple(b2[i]), tuple(b2[(i + 1) % 4]), tuple(m2[(i + 1) % 4]), tuple(m2[i])]) for i in range(4)]
        pen.polygon([tuple(p) for p in b2], fill=_rgb(CUT) + (255,))
        for _, quad in sorted(walls, key=lambda w: -w[0]):
            pen.polygon(quad, fill=_rgb(CUT_WALL) + (200,), outline=(60, 40, 25, 255))
        pen.polygon([tuple(p) for p in m2], outline=(40, 25, 15, 255), width=2)
        for poly in shape["red"]:  # where the feature disagrees with the piece
            (r2, rz) = cam.project(poly)
            if np.all(rz > 0.05):
                pen.polygon([tuple(p) for p in r2], fill=_rgb(SAID["no"]) + (110,), outline=_rgb(SAID["no"]) + (255,), width=3)
        centre = m2.mean(axis=0)
        pen.text((centre[0], centre[1] - 14), f["for"], fill=(40, 25, 15), font=font, anchor="mb")
    for f in feats:
        if f.get("kind") != "hole" or not isinstance(f.get("centre_mm"), list):
            continue
        c = np.asarray(f["centre_mm"], dtype=float) / 1000.0
        axis = f.get("axis")
        (p,), (pz,) = cam.project([c])
        if pz <= 0.05:
            continue
        if isinstance(axis, list):
            (q,), _ = cam.project([c + np.asarray(axis, dtype=float) * 0.05])
            pen.line([tuple(p), tuple(q)], fill=_rgb(HOLE), width=2)
        pen.ellipse([p[0] - 6, p[1] - 6, p[0] + 6, p[1] + 6], outline=_rgb(HOLE), width=2)
        pen.text((p[0] + 9, p[1] + 2), f"hole: {', '.join(f.get('not_stated') or []) or 'all'} not stated", fill=_rgb(HOLE), font=font)
    for f in feats:
        if f.get("kind") == "foot":
            i = 0 if f.get("end") == "start" else len(solid["P"]) - 1
            (p,), (pz,) = cam.project([solid["P"][i] - solid["D"][i] * (solid["depth"] / 2.0 + 0.05)])
            if pz > 0.05:
                detail = f.get("detail")
                words = f"foot {f.get('for')}: " + (", ".join(str(v) for v in detail.values()) if isinstance(detail, dict) else "its detail not stated")
                pen.text(tuple(p), words, fill=(60, 60, 65), font=font, anchor="mt")
    stack = (plan or {}).get("stack") or {}
    if stack:  # the lamellae on the end that faces the eye: each lamella across the depth, each layer across the width
        ends = [0, len(solid["P"]) - 1]
        i = max(ends, key=lambda k: float((-solid["T"][0] if k == 0 else solid["T"][-1]) @ (cam.location - solid["P"][k])))
        e, Wv, Dv = solid["P"][i], solid["W"][i] * solid["width"] / 2.0, solid["D"][i] * solid["depth"] / 2.0
        for key, vary, keep in (("lamellae", Dv, Wv), ("layers", Wv, Dv)):
            n = int((stack.get(key) or {}).get("count") or 0)
            for k in range(1, n):
                f = -1.0 + 2.0 * k / n
                (a, b), z = cam.project([e + vary * f - keep, e + vary * f + keep])
                if np.all(z > 0.05):
                    pen.line([tuple(a), tuple(b)], fill=_rgb(LAMELLA_LINE), width=1)
        la, ly = stack.get("lamellae") or {}, stack.get("layers") or {}
        said.append(f"lamellae shown on its {'start' if i == 0 else 'end'}: {la.get('count', '?')} of {la.get('thickness_mm', '?')} mm in its depth, {ly.get('count', '?')} of {ly.get('thickness_mm', '?')} mm in its width")
    if far:
        said.append(f"notches on the far face drawn faint: {', '.join(far)}")
    return said


def pieces_figures(folder) -> dict:
    """What the pieces module says of every piece, by running it twice as a command: {piece id: (its --json record, the lines its --features prints)}."""
    import subprocess
    here = Path(__file__).resolve().parents[1]
    asked = [sys.executable, "-m", "bower.pieces", str(Path(folder).resolve())]
    got = subprocess.run(asked + ["--json"], cwd=here, capture_output=True, text=True, encoding="utf-8")
    try:
        records = json.loads(got.stdout)
    except json.JSONDecodeError:
        raise SketchError(f"bower.pieces did not answer in JSON: {(got.stdout or got.stderr).strip()[:200]}") from None
    words = subprocess.run(asked + ["--features"], cwd=here, capture_output=True, text=True, encoding="utf-8").stdout or ""
    lines, current = {}, None
    for line in words.splitlines():
        m = re.match(r"^(\S+): ", line)
        if m and not line.startswith(" "):
            current = m.group(1)
        if current and line.strip():
            lines.setdefault(current, []).append(line.rstrip())
    return {r.get("id"): (r, lines.get(r.get("id"), [])) for r in (records if isinstance(records, list) else [records]) if isinstance(r, dict)}


def piece_sheet(folder, piece_id: str, size=(1400, 900), figures: tuple | None = None) -> "Image.Image":
    """One piece alone as the pieces module would tell a machine to make it, drawn from its record and never from the structure: the whole piece, and a close view of its busiest
    notch, side by side, each feature drawn from its own numbers, with a line for each feature under them in the words `bower.pieces --features` prints."""
    if Image is None:
        raise SketchError("bower.sketch needs Pillow, which this Python does not have: pip install pillow")
    record, words = figures if figures is not None else piece_figures(folder, piece_id)  # figures: read once for every piece (pieces_figures), where given
    making = record.get("making") or {}
    feats = ((making.get("features") or {}).get("features")) or []
    solid = piece_solid(record)
    scene = _piece_scene(solid, feats)
    blank = type("Site", (), {"site": {}})()
    notches = [f for f in feats if f.get("kind") == "notch" and isinstance(f.get("bottom_centre_mm"), list)]
    normals = [np.asarray(f["normal"], dtype=float) for f in notches if isinstance(f.get("normal"), list)]
    side = 1.0 if not normals or sum(float(n[2]) for n in normals) >= 0 else -1.0  # from the face most notches open on
    centre, radius = _middle(scene)
    pts = _points(scene)
    way = _unit(np.array([0.25, -0.55, side * 1.0]))
    whole_cam = _fitted(scene, Camera(centre + way * radius * 4.0, centre, size, 50.0), 0.9, pts)
    whole = draw(scene, whole_cam, blank, ground=False)
    said = _draw_features(whole, whole_cam, solid, feats, making.get("plan"))
    copy = "" if record.get("id") == piece_id else f" (a copy of {record.get('id')}: its features are that piece's)"
    _caption(whole, f"{record.get('id')}{copy}; {record.get('length_m', 0):.3f} m, {' x '.join(f'{x:g}' for x in record.get('section_mm') or [])} mm; drawn from bower.pieces' own figures (making.features, its centre line and section), not from the structure"
                    + "".join(f"; {x}" for x in said))
    pictures = [(f"{record.get('id')}, the whole piece", whole)]
    if notches:
        def busy(f):
            return (sum(1 for g in feats if g is not f and abs(float(g.get("at_m", 0)) - float(f["at_m"])) < 0.3), float(f.get("length_mm") or 0.0))
        f = max(notches, key=busy)
        shape = notch_shape(f, solid)
        bottom, mouth = shape["floor"], shape["mouth"]
        middle = (bottom.mean(axis=0) + mouth.mean(axis=0)) / 2.0
        n = np.asarray(f["normal"], dtype=float)
        look = _unit(n * 1.0 + np.asarray(f["across"], dtype=float) * 0.45 + np.asarray(f["along"], dtype=float) * 0.25)
        reach = max(float(f["length_mm"]), float(f.get("across_mm") or 0.0), solid["depth"] * 1000.0) / 1000.0 * 2.2
        near_pts = np.vstack([bottom, mouth, [p for p in pts if np.linalg.norm(p - middle) < reach]])
        close_cam = _fitted(scene, Camera(middle + look * reach * 3.0, middle, size, 50.0), 0.85, near_pts)
        close = draw(scene, close_cam, blank, ground=False)
        close_said = _draw_features(close, close_cam, solid, [f] + [g for g in feats if g.get("kind") != "notch"], making.get("plan"))
        bit = next((w.strip() for w in words if f" notch for {f['for']} " in w), "")
        _caption(close, f"close on {f['for']}, the busiest notch: {bit}" + "".join(f"; {x}" for x in close_said if not x.startswith("lamellae")))
        pictures.append((f"close on the notch for {f['for']} ({f['other']}), {f['at_m']:.3f} m along", close))
    out = sheet(pictures)
    return _foot(out, ["What a machine is told (python -m bower.pieces --features):"] + [("  " + w if not w.startswith(" ") else w) for w in words])


# --- the order of putting up, as pictures: one panel a step, from one view ----------------------

GOING_UP = (0.13, 0.52, 0.62)  # what goes up in a step: coloured, apart from the window's words
PROP = (0.30, 0.30, 0.32)
PROP_PX = 7
JOIN_MARK = (0.85, 0.45, 0.05)
CASE_WORDS = {"fixed": "feet holding stiff", "pinned": "feet that only pin"}


def assembly_figures(folder) -> tuple[dict, dict, list]:
    """What bower.assembly says of a folder, by running it as a command: (its --json answer, its sentence for each step by number, its other lines). Refused in words where it says nothing."""
    import subprocess
    here = Path(__file__).resolve().parents[1]
    where = str(Path(folder).resolve())
    got = subprocess.run([sys.executable, "-m", "bower.assembly", where, "--json"], cwd=here, capture_output=True, text=True, encoding="utf-8")
    try:
        record = json.loads(got.stdout)
    except json.JSONDecodeError:
        raise SketchError(f"bower.assembly gave no order for {Path(folder).name}: {(got.stdout or got.stderr).strip()[:300]}") from None
    words = subprocess.run([sys.executable, "-m", "bower.assembly", where], cwd=here, capture_output=True, text=True, encoding="utf-8").stdout or ""
    sentences, other = {}, []
    for line in words.splitlines():
        m = re.match(r"\s+(\d+)\. (.*)", line)
        if m:
            sentences[int(m.group(1))] = m.group(2).strip()
        elif line.strip():
            other.append(line.strip())
    return record, sentences, other


def _steps_range(text: str | None, n: int) -> list:
    """The steps asked, by number from 1: all, or a range such as 3-6, or one."""
    if not text:
        return list(range(1, n + 1))
    m = re.fullmatch(r"\s*(\d+)\s*(?:-\s*(\d+))?\s*", text)
    if not m:
        raise SketchError(f"--steps is a step or a range of them, such as 3-6, not {text!r}")
    a, b = int(m.group(1)), int(m.group(2) or m.group(1))
    if not 1 <= a <= b <= n:
        raise SketchError(f"--steps={text}: the order has steps 1 to {n}")
    return list(range(a, b + 1))


def _high_end(s: Structure, line_id: str):
    line = next((m for m in s.lines if m.id == line_id), None)
    if line is None:
        return None
    path = structure.as_filed(line).path
    ends = [np.asarray(path.station_at(x).point, dtype=float) for x in (0.0, path.length)]
    return max(ends, key=lambda p: p[2])


def _join_point(s: Structure, meeting_id: str):
    st = next((m for m in s.meetings if isinstance(m, dict) and m.get("id") == meeting_id), None)
    lines = {m.id: m for m in s.lines}
    pts = []
    for j in (st or {}).get("joins") or []:
        if isinstance(j, dict) and j.get("line") in lines and isinstance(j.get("at_m"), (int, float)):
            pts.append(np.asarray(structure.as_filed(lines[j["line"]]).path.station_at(float(j["at_m"])).point, dtype=float))
    return np.mean(pts, axis=0) if pts else None


def assembly_panels(folder, size=(1400, 900), steps: str | None = None, record: dict | None = None, sentences: dict | None = None) -> list:
    """One picture for each step of the order of putting up, from one view chosen once for the whole structure: [(label, image)]. What is already up plain, what goes up in
    the step coloured, what is not yet up faint, the joins made in it marked, a prop where a case calls for one (a strut to the ground from the piece's high end, kept until the
    step it is to stay to), a piece that falls in a case in red; labelled with the assembly's own sentence. A last picture for what is never put up or stays propped to the end."""
    if record is None:
        record, sentences, _ = assembly_figures(folder)
    sentences = sentences or {}
    s, _ = _read(folder)
    all_steps = record.get("steps") or []
    if not all_steps:
        raise SketchError(f"bower.assembly gives no steps for {Path(folder).name}")
    asked = _steps_range(steps, len(all_steps))
    lines = {m.id for m in s.lines}
    level = _level(s)
    base = build(s, None, None, plain=True)
    views = [v for v in s.views if isinstance(v, dict)]
    centre, radius = _middle(base)
    cam = _from_view(views[0], size) if views else _fitted(base, _orbit(centre, radius, 200.0, 22.0, size))  # one view for every step, so the eye can follow
    props = []  # (case, piece, from step, until step)
    for k, step in enumerate(all_steps, 1):
        for case, said in (step.get("cases") or {}).items():
            if isinstance(said, dict) and said.get("propped"):
                for piece in said.get("falls") or step.get("pieces") or []:
                    props.append((case, piece, k, said.get("prop_until") or len(all_steps)))
    out = []
    for k in asked:
        step = all_steps[k - 1]
        before = [x for st in all_steps[:k - 1] for x in st.get("pieces") or [] if not st.get("taken_away")]
        gone = {x for st in all_steps[:k] for x in st.get("pieces") or [] if st.get("taken_away")}
        now = [x for x in step.get("pieces") or [] if x in lines]
        falls = {x for said in (step.get("cases") or {}).values() if isinstance(said, dict) for x in said.get("falls") or []}
        scene = build(s, None, None, plain=True)
        up = (set(before) - gone) | (set(now) if not step.get("taken_away") else set())
        for kk, owners in enumerate(scene.owners):  # the lines not up yet, and everything not a line (stems, cables, bonds), faint
            faint = np.isin(owners, list(lines - up)) | (~np.isin(owners, list(lines)) & (owners != ""))
            scene.ghost[kk] = scene.ghost[kk] | faint
        scene.segments = [seg if seg[3] in up else (seg[0], seg[1], _wash(seg[2], 0.25), *seg[3:]) for seg in scene.segments]
        for x in now:
            scene.recolour(x, SAID["no"] if x in falls else GOING_UP)
        standing = [(case, piece, until) for case, piece, start, until in props if start <= k <= until and piece in up]
        for case, piece, until in standing:
            top = _high_end(s, piece)
            if top is not None:
                out_way = np.array([top[0] - centre[0], top[1] - centre[1], 0.0])
                out_way = _unit(out_way) if np.linalg.norm(out_way) > 1e-6 else np.array([1.0, 0.0, 0.0])
                foot = np.array([top[0], top[1], level]) + out_way * max(0.4, (top[2] - level) * 0.3)
                scene.segments.append((top, foot, PROP, "prop", PROP_PX))
        img = draw(scene, cam, s)
        pen, font = ImageDraw.Draw(img, "RGBA"), _font(13)
        for j in step.get("joins_made") or []:
            at = _join_point(s, j.get("meeting")) if isinstance(j, dict) else None
            if at is None:
                continue
            (p,), (z,) = cam.project([at])
            if z > 0.05:
                pen.ellipse([p[0] - 9, p[1] - 9, p[0] + 9, p[1] + 9], outline=_rgb(JOIN_MARK), width=3)
                pen.text((p[0] + 12, p[1] - 8), f"{j.get('meeting')} ({j.get('what')})", fill=_rgb(JOIN_MARK), font=font)
        for case, piece, until in standing:
            top = _high_end(s, piece)
            (p,), (z,) = cam.project([top])
            if z > 0.05:
                pen.text((p[0] + 10, p[1] + 6), f"prop under {piece} ({CASE_WORDS.get(case, case)}), until step {until}", fill=_rgb(PROP), font=font)
        if step.get("taken_away"):
            for x in step.get("pieces") or []:
                pts = base.points.get(x)
                if pts:
                    (p,), (z,) = cam.project([np.asarray(pts, dtype=float).mean(axis=0)])
                    if z > 0.05:
                        pen.text(tuple(p), f"{x} taken away", fill=(90, 90, 90), font=font, anchor="mm")
        _caption(img, f"{Path(folder).name}; step {k} of {len(all_steps)}" + ("; red: falls in a case" if falls else ""))
        out.append((f"{k}. {sentences.get(k) or ', '.join(step.get('pieces') or [])}", img))
    never = [x for x in record.get("never") or [] if isinstance(x, str)]
    to_end = {case: list(v) for case, v in (record.get("still_propped") or {}).items() if v}
    if (never or to_end) and asked[-1] == len(all_steps):
        scene = build(s, None, None, plain=True)
        for x in never:
            scene.recolour(x, SAID["no"])
        for case, pieces in to_end.items():
            for piece in pieces:
                top = _high_end(s, piece)
                if top is not None:
                    scene.segments.append((top, np.array([top[0], top[1], level]), PROP, "prop", PROP_PX))
        img = draw(scene, cam, s)
        words = ([f"never put up: {', '.join(never)}"] if never else []) + [f"still propped at the end with {CASE_WORDS.get(c, c)}: {', '.join(v)}" for c, v in to_end.items()]
        _caption(img, f"{Path(folder).name}; at the end")
        out.append(("; ".join(words), img))
    return out


ASSEMBLY_LEGEND = ["Coloured: goes up in this step. Plain: already up. Faint: not up yet (stems, cables and bonds always faint). Red: falls in a case.",
                   "prop: a grey strut to the ground from a piece's high end, with the case that calls for it and until which step. Orange ring: a join made in this step."]


def assembly_sheet(folder, size=(1400, 900), steps: str | None = None) -> "Image.Image":
    """The order of putting up on one sheet: a panel a step (wrapped to rows), each under the assembly's own sentence, and the legend under them."""
    record, sentences, other = assembly_figures(folder)
    panels = assembly_panels(folder, size, steps, record, sentences)
    head = next((x for x in other if x.startswith("[")), "")
    return _foot(sheet(panels), ([head] if head else []) + ASSEMBLY_LEGEND)


def changes(s: Structure, phase: str, before: str | None) -> str:
    """What differs in a year from the year before, in plain words, from the structure alone: the lines that come or go, the bonds whose plan changes state, the stems first due to reach their thickness."""
    said = []
    if before is not None:
        came = [m.id for m in s.lines if _present(s, m.id, phase) and not _present(s, m.id, before)]
        went = [m.id for m in s.lines if not _present(s, m.id, phase) and _present(s, m.id, before)]
        if came:
            said.append(f"{_names(came)} {'comes' if len(came) == 1 else 'come'}")
        if went:
            said.append(f"{_names(went)} {'is' if len(went) == 1 else 'are'} taken away")
    for bond in s.bonds:
        if isinstance(bond, dict):
            states = [step.get("state") for step in bond.get("plan") or [] if isinstance(step, dict) and step.get("by") == phase]
            if states:
                said.append(f"{bond.get('id')} is to be {' and '.join(str(x).replace('_', ' ') for x in states)}")
    due = [(m["id"], m["counts"]["diameter_mm"]) for m in s.living_members if isinstance(m, dict) and isinstance(m.get("counts"), dict) and m["counts"].get("by") == phase and m["counts"].get("diameter_mm")]
    if due:
        sizes = sorted({d for _, d in due})
        said.append(f"{_names([i for i, _ in due])} {'is' if len(due) == 1 else 'are'} first to be {' or '.join(f'{d:g}' for d in sizes)} mm thick")
    if before is None:
        return "the first year" + (": " + "; ".join(said) if said else "")
    return "; ".join(said) if said else "nothing in the structure changes"


def _present(s: Structure, line_id: str, phase: str) -> bool:
    if not s.line_phases:
        return True
    try:
        return structure.present(s, line_id, phase)
    except (KeyError, TypeError, AttributeError):
        return True


def _names(ids: list) -> str:
    return ids[0] if len(ids) == 1 else (", ".join(ids[:-1]) + " and " + ids[-1] if len(ids) <= 4 else f"{', '.join(ids[:3])} and {len(ids) - 3} more")


def years(folder, size=(1400, 900), view: str | None = None, bearing: tuple | None = None, **choices) -> list:
    """One picture for each phase, in order of year, from the same camera and framing (chosen once, on the last year, where every line is placed whether there or a ghost):
    [(label, image)], each label its year and name and what differs from the year before. No check is run; notes that are stale for the folder are not drawn from."""
    s, found = _read(folder)
    cover = _cover(folder)
    stale = found is not None and not N.fresh(folder, found)
    if stale or (cover is not None and cover.get("of") not in (None, N.state(folder))):
        found, cover, stale = (None if stale else found), None, True
    order = sorted(structure.phase_years(s).items(), key=lambda kv: kv[1])
    if not order:
        raise SketchError("This structure has no phases, so it has no years to show.")
    keep = {}
    sketch(folder, size, view, bearing, s=s, found=found, keep=keep, cover=cover or {}, phase=order[-1][0], **choices)  # framed once
    out, before = [], None
    for pid, year in order:
        img, _, _ = sketch(folder, size, view, bearing, s=s, found=found, keep=keep, cover=cover or {}, phase=pid, **choices)
        if stale:
            _caption_below(img, "the voices' answers are stale for this state of the folder: drawn from the structure alone")
        name = next((p.get("name") for p in s.phases if isinstance(p, dict) and p.get("id") == pid), pid)
        out.append((f"year {year} ({name}): {changes(s, pid, before)}", img))
        before = pid
    return out


def _caption_below(img, text: str) -> None:
    pen, font = ImageDraw.Draw(img, "RGBA"), _font(13)
    w = pen.textlength(text, font=font)
    pen.rectangle([4, 26, 12 + w, 44], fill=(255, 240, 200, 220))
    pen.text((8, 28), text, fill=(90, 60, 20), font=font)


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
    font = _font(16)
    measure = ImageDraw.Draw(Image.new("RGB", (1, 1)))

    def wrapped(text: str) -> list:  # whole words, as many lines as the picture's width needs, all in one size
        lines, line = [], ""
        for word in text.split():
            trial = f"{line} {word}".strip()
            if line and measure.textlength(trial, font=font) > cw - 16:
                lines.append(line)
                line = word
            else:
                line = trial
        return lines + [line] if line else lines or [""]

    labels = [wrapped(b) if isinstance(b, str) else None for b, _ in pictures]
    band = max([26] + [6 + 20 * len(ls) for ls in labels if ls])  # every label's band as tall as the longest
    out = Image.new("RGB", (cw * cols, (ch + band) * rows), (255, 255, 255))
    pen = ImageDraw.Draw(out)
    for k, (b, img) in enumerate(pictures):
        x, y = (k % cols) * cw, (k // cols) * (ch + band)
        out.paste(img.resize((cw, ch), Image.LANCZOS), (x, y))
        if labels[k] is not None:  # a label of its own: a year and what changes in it
            for j, line in enumerate(labels[k]):
                pen.text((x + 8, y + ch + 4 + j * 20), line, fill=(40, 40, 40), font=font)
            continue
        off = lambda bn: min(abs(bn[0] - b), 360 - abs(bn[0] - b))  # noqa: E731
        nearest = min(BEARINGS, key=off)
        name, exact = nearest[1], "" if off(nearest) < 1 else f" ({b:.0f} degrees)"
        pen.text((x + 8, y + ch + 4), f"from the {name}{exact}", fill=(40, 40, 40), font=font)
    return out


def needs_sheet(folder, size=(1400, 900), view: str | None = None, bearing: tuple | None = None, **choices) -> "Image.Image":
    """Where the design stands, on one sheet: the painted picture with its numbered marks, the plan, and the years side by side, the moves offered listed under them (each numbered as take takes it)."""
    s, found = _read(folder)
    first, _, _ = sketch(folder, size, view, bearing, s=s, found=found, **choices)
    plan, _, _ = sketch(folder, size, s=s, found=found, plan=True, offered=False, **{k: v for k, v in choices.items() if k != "check"})
    pictures = [("as it stands, painted by what needs you, with the moves offered marked", first), ("plan", plan)]
    if structure.phase_years(s):
        pictures += years(folder, size, view, bearing, offered=False, **{k: v for k, v in choices.items() if k != "check"})  # the moves are marked once, on the first
    tall = max(img.height for _, img in pictures)
    padded = []
    for label, img in pictures:  # each on a white ground as tall as the tallest, so that the sheet scales them alike
        ground = Image.new("RGB", (img.width, tall), (255, 255, 255))
        ground.paste(img, (0, 0))
        padded.append((label, ground))
    out = sheet(padded)
    fresh = found is not None and not found.get("unnumbered") and N.fresh(folder, found)
    offers = [o for o in (found or {}).get("offers", []) if isinstance(o, dict) and o.get("n")] if fresh else []
    lines = ([f"Moves offered ({len(offers)}), taken by number (python -m bower.table take {Path(folder).as_posix()} <n>):"] + [f"  [{o['n']}] {_offer_words(o)}" for o in offers]) if offers else \
        (["The notes are stale for this state of the folder, so no move is numbered: look again (python -m bower.table look)."] if found and not fresh else ["No move is offered."])
    return _foot(out, lines)


def _size(text: str) -> tuple:
    try:
        w, h = (int(x) for x in text.lower().split("x"))
        assert w > 0 and h > 0
        return w, h
    except (ValueError, AssertionError):
        raise SketchError(f"--size is a width and height in pixels, such as 1400x900, not {text!r}") from None


def split_tries(value: str) -> list:
    """One --try= as the moves it names, as `try` takes them: offer numbers (by commas or spaces), a move short ('restring S11 --through=B1,P2') or whole, several by commas.
    A comma starts a new move only where what follows is a number or begins with a move's name (or python): a comma inside a move (--through=B1,P2, --to=x,y,z) stays in it."""
    from . import table as T
    value = value.strip()
    if re.fullmatch(r"\d+([\s,]+\d+)*", value):
        return re.split(r"[\s,]+", value)
    moves = set(getattr(T, "MOVES", ())) | {"python"}
    out = []
    for piece in value.split(","):
        bare = piece.strip()
        first = bare.split()[0] if bare.split() else ""
        if not out or first in moves or (bare.isdigit() and out[-1].isdigit()):  # a number after a move's comma is the move's own (--to=0.5,1,2)
            out.append(bare)
        else:
            out[-1] += "," + piece
    return [x.strip() for x in out if x.strip()]


def main(argv) -> int:
    if Image is None:
        print("bower.sketch needs Pillow, which this Python does not have: pip install pillow (Blender's own Python has none: run it from the machine's Python).")
        return 1
    args = [a for a in argv if not a.startswith("--")]
    opts = dict((a[2:].split("=", 1) + [""])[:2] for a in argv if a.startswith("--"))
    trying = []  # --try may be given more than once: numbers (several to one, by commas) or a command, in order
    for a in argv:
        if a.startswith("--try="):
            trying += split_tries(a[len("--try="):])
    known = {"out", "view", "from", "about", "phase", "check", "marks", "size", "turn", "sheet", "note", "stems", "plain", "plan", "years", "try", "wait", "costs", "unknown", "near", "needs", "piece", "assembly", "steps"}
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
        choices = {"about": opts.get("about") or None, "phase": opts.get("phase") or None, "check": opts.get("check") or None, "marks": "marks" in opts, "note": note, "stems": opts.get("stems") or None, "plain": "plain" in opts, "plan": "plan" in opts, "costs": "costs" in opts, "unknown": "unknown" in opts}
        Path(opts["out"]).parent.mkdir(parents=True, exist_ok=True)  # a folder for the picture, where it is not there yet
        if "assembly" in opts:
            img = assembly_sheet(args[0], size, opts.get("steps") or None)
            img.save(opts["out"])
            print(f"wrote {opts['out']} (the order of putting up, a panel a step) in {time.perf_counter() - began:.2f} s")
            return 0
        if opts.get("piece"):
            img = piece_sheet(args[0], opts["piece"], size)
            img.save(opts["out"])
            print(f"wrote {opts['out']} (the piece {opts['piece']} as bower.pieces would have it made) in {time.perf_counter() - began:.2f} s")
            return 0
        if opts.get("near"):
            pair = [x.strip() for x in opts["near"].split(",") if x.strip()]
            if len(pair) != 2:
                raise SketchError(f"--near is two lines, such as --near=R1,R5, not {opts['near']!r}")
            img = near(args[0], pair[0], pair[1], size, choices["phase"], stems=choices["stems"], plain=choices["plain"], costs=choices["costs"], unknown=choices["unknown"])
            img.save(opts["out"])
            print(f"wrote {opts['out']} ({pair[0]} and {pair[1]} where they come nearest) in {time.perf_counter() - began:.2f} s")
            return 0
        if "needs" in opts:
            img = needs_sheet(args[0], size, opts.get("view") or None, bearing, check=choices["check"], costs=choices["costs"], unknown=choices["unknown"], stems=choices["stems"])
            img.save(opts["out"])
            print(f"wrote {opts['out']} (where the design stands: the picture, the plan, the years and the moves offered) in {time.perf_counter() - began:.2f} s")
            return 0
        if "try" in opts:
            if not trying or any(not x for x in trying):
                raise SketchError("--try is what `try` takes: the numbers of offered moves from the folder's last look (--try=3,5), or moves short or whole (--try='restring S11 --through=B1,P2'), several by commas; it may be given more than once")
            wait = opts.get("wait") or "2"
            try:
                wait_s = None if wait == "all" else max(0.0, float(wait))
            except ValueError:
                raise SketchError("--wait= is a number of seconds, or all") from None
            in_years = "years" in opts
            if in_years:
                choices.pop("phase")
            pictures = try_pictures(args[0], trying, size, opts.get("view") or None, bearing, side_by_side="sheet" in opts and not in_years, in_years=in_years, wait_s=wait_s, **choices)
            stem = Path(opts["out"])
            stem = stem.with_suffix("") if stem.suffix.lower() == ".png" else stem
            written = []
            if len(pictures) == 1:
                path = stem.with_suffix(".png")
                pictures[0][1].save(path)
                written.append(path)
            else:
                for k, (_, img) in enumerate(pictures):
                    path = stem.parent / f"{stem.name}_{k:03d}.png"
                    img.save(path)
                    written.append(path)
                if "sheet" in opts:
                    path = stem.parent / f"{stem.name}_sheet.png"
                    sheet(pictures).save(path)
                    written.append(path)
            print(f"wrote {len(written)} picture{'s' if len(written) != 1 else ''} in {time.perf_counter() - began:.2f} s: {', '.join(str(p) for p in written)} (the folder is unchanged)")
            return 0
        if "years" in opts:
            choices.pop("phase")
            pictures = years(args[0], size, opts.get("view") or None, bearing, **choices)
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
