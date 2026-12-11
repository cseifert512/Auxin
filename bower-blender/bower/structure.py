"""Structures: one folder that says what a structure is, for every check, drawing and plant run to read.

    <name>/
        structure.json     everything that is not a timber curve (this module's format, SCHEMA)
        centrelines.json   the timber lines

`centrelines.json` is the file a snapshot holds (bower/snapshot.py, "bower.centrelines/1"), with
the same keys for each line, so code that reads a snapshot's lines reads a structure's. Two
differences. A line here has no `room`, which is the room generator's word. And each line
carries three things a snapshot's leaves out, without which a timber cannot be built again from
the file: the way its section faces at each anchor of its curve (`anchor_depth_axes`), and the
planes its two ends are cut to (`start_cut`, `end_cut`). A file without them can still be read
(`read_timber`): the facing is then taken from the sampled `depth_axes`, the ends are square,
and the read says that it is not exact.

`structure.json` holds the kinds of thing below. This is the first version. It holds what the
first frozen form needed; the kinds still to come are named in TO_COME and are refused until each
has a shape of its own.

    places     where people are: a bench, a table, a floor. `level_m` is the surface they use,
               `clear_above_m` the height that must stay clear above it, `solids` what is built
               Or, what the design is for, as a box on the ground: `at` (x, y), `size` (width,
               depth, metres), `turned` (degrees anticlockwise from above), `headroom_m`, `note`
               (see place_box)
    feet       where a line meets the ground: which line, which end, where. `detail` is what
               holds it there: null until stated, then {"holds": stiff or pin, "what": words}
    beds       soil in the ground that a plant roots in: where, how wide, how deep
    cables     thin cables for plants to climb, each fixed to the timber and so said in terms
               of it, so that it goes where its timber goes. Two kinds:
                 along  beside one line, from `from_m` to `to_m` along it (`to_m` null: to its
                        end), held `off_m` off one face of its section (`side`: depth+, depth-,
                        width+ or width-, the section's depth and width axes at each point)
                        to the cable's centre
                 span   straight from a point on one line's centre line to a point on
                        another's, each `at_m` along its line. Several spans make a net
               Each has `diameter_mm`, may say its `surface` (smooth or textured), and has a
               `standing` with its source. Its points are never kept: they are worked out
               from the lines (`cable_points`), and written to the file beside what defines
               the cable, as `points_m` and `length_m`, for a reader that has no curves
    plants     one plant each: its `taxon` (the plant library's id for it, not checked here:
               this code holds no plant biology), its `bed`, and what it is given to climb
               (`climbs`), in order from the ground: cables, or lines where it is to climb
               the timber itself. A tree trained as a living member climbs nothing, and its
               `climbs` may be empty. A plant may say what goes in the ground, `stock`
               (`diameter_mm`, `length_m`, `age_years`, each null where not said, and a
               `standing`), and how it is to be cut, `cut`, in the plant library's words (CUTS).
               Both are the design's choices, not biology
    phases     the times the design is looked at: `id`, `name` and `year`, a count of growing
               seasons after planting, in order of year with each year once
    living_members
               a stem trained along a line or a cable, as the plant is meant to grow it: its
               `plant`, what it goes `along`, from `from_m` to `to_m`, each a distance along
               that from its start, or null for its far end. It runs from `from_m` to `to_m`,
               so a `from_m` beyond its `to_m` runs against its line, and everything worked out
               for it is in the order it grows, from where it starts. Along a line it lies on one face of the section (`side`, as a
               cable's) with `gap_m` clear between that face and its bark on the day it goes
               in; along a cable it lies on the cable, and has no side or gap. `after` is the
               member of the same plant it grows on from, null where it comes from the bed.
               `tie_every_m` is how far apart it is tied. `counts` is the thickness it must
               reach before it counts as structure: `diameter_mm`, by which phase (`by`), and a
               `standing` that says who gave it; null where nothing has been asked of it.
               Distances along a member (a bond's or the record's `at_m`) are measured along
               what it follows, from where the member starts, so it goes where its line goes.
               Written beside it for a reader with no curves, and never read back: `points_m`,
               its centre line at the stock's thickness (`centre_at_mm`; where the plant's stock
               has no diameter, null, and the points are the line its bark is tied along),
               `length_m`, and the tightest bend on its run, `tightest_bend_m` (a radius, null
               where it runs straight) and where that is, `tightest_bend_at_m`
    bonds      a join meant between two stems, or a stem and a timber: `joins`, two ends, each
               `{"living": member, "at_m": ...}` or, for one end at most, `{"line": line,
               "at_m": ...}`. `how` (crossed, side_by_side), `held_by` (tied, screwed) and
               `bark` (left, cut) are the method, in the plant library's words. `plan` is the
               ladder the design hopes for, each step `{"state": ..., "by": phase}`, from
               planned, held, grown_over, tested and parted, never back down it; a tested
               step names its `test` (`{"what": ...}`). What happened is not kept here but in
               the folder's record (bower/record.py). Written beside it, never read back:
               `ends_m`, where each end is (a stem's centre at the stock's thickness, a line's
               centre line); `gap_mm`, clear between the two barks (or bark and timber) at the
               thickness they go in, null with `gap_unknown` saying why where a stock has no
               diameter; and `angle_deg`, the angle the two cross at, 0 to 90
    meetings   what the designer says holds two timbers together: `joins`, two ends, each
               `{"line": ..., "at_m": ...}`, and `what` (lap, bolted, bound or splice), with
               `over_m`, the length along each that is bound, where it says one. Written beside
               it, never read back: `ends_m`, the two points on the centre curves; `gap_mm`, about
               how far apart the two timbers' faces are there (bower/meetings.py), below nothing
               where they run into each other, null with `gap_unknown` saying why where that
               cannot be said; and `angle_deg`, 0 to 90. Two timbers stated to meet that are far
               apart are not refused: the meetings check says so
    sensors    something fixed to the structure to read it: `on`, a line, a living member or a
               bond; `at_m`, how far along it (left out on a bond, which is one place); `reads`
               (movement, strain, moisture, sap, temperature or light); and an optional `note`.
               Where it is is worked out (`sensor_point`), never kept
    lines      (beside the timber, not a list) when a line is there, where it is not there
               always: `{"<line id>": {"phases": {"from": phase or null, "until": phase or
               null}}}`, there from the start of `from` and taken away at the start of `until`
    modules  a named set of things that repeats, or travels as one piece. Modules of one
               `type` are copies of each other: each says where it stands (`origin_m`), how far
               it is turned about the upright axis (`turn_deg`, anticlockwise seen from above)
               and whether it is `mirrored`, and a structure is refused where two of one type,
               each brought into its own frame, are not the same things to within a millimetre
    views      the cameras a design is judged from, with a season and a year where one is meant
    site       latitude, ground, soil, what stands nearby. `latitude_deg` is degrees north of the
               equator (south below nothing), null where none has been given. `north_deg`, where
               given, is the way true north lies, in degrees clockwise from +Y seen from above
               (+Y is the drawing's north; 0 where that is true north too), from 0 up to 360;
               left out where none has been given. `standing`, where there is one, says of each of
               these by name who gave it and how it is known ({"latitude_deg": {"status": ...,
               "source": ...}})
    planted_on the day the structure was planted (YYYY-MM-DD), which turns each phase's year into a
               date for setting the record against (bower/counts.py). Left out where none is
               given yet
    dressing   what is drawn in a view and is no part of the structure: the ground, a figure,
               flat colours to tell things apart

Every thing has an `id`, and no two things in a structure share one, lines included: things name
each other by ID alone. Any thing may carry a `note` in words, and a `status` with its `source`:
whether a figure in it was measured, comes from a book, was given by someone, or is a guess.
`standing` at the top says which of those holds for everything that does not say.

A folder that is frozen is never written over: `write` refuses, and a changed structure is a new
name. A working copy is written with `replace=True`. A working copy may also be unsound for a
while, as anything is while it is being drawn: read and written with `sound=False`, its faults
are things to be told about (`faults`), not reasons to refuse it. A frozen one is always sound.

Metres, Z up, Y north. Pure Python (no bpy).

    python -m bower.structure <folder>      says what a structure folder holds, or what is wrong with it
"""
from __future__ import annotations

import bisect
import hashlib
import json
import math
import os
import sys
import time
from collections import Counter
from dataclasses import dataclass, field, replace as _replace
from functools import lru_cache
from pathlib import Path

from .centreline import Anchor, BezierPath, unit
from .member import ROLES, Member

SCHEMA = "bower.structure/1"
TIMBER_SCHEMA = "bower.centrelines/1"  # bower/snapshot.py's CENTRELINE_SCHEMA
STRUCTURE_FILE, TIMBER_FILE = "structure.json", "centrelines.json"
AXES = {"up": "+Z", "north": "+Y"}
KINDS = ("places", "feet", "beds", "cables", "plants", "modules", "views", "phases", "living_members", "bonds", "meetings", "sensors", "blocks", "wants", "ties", "containers", "routes", "passes")  # each a list of things with IDs
LATER_KINDS = ("phases", "living_members", "bonds", "meetings", "sensors", "blocks", "wants", "ties", "containers", "routes", "passes")  # written only where there are any, so a structure without them is written as it was before they came
TO_COME = ("features", "temporaries")
SENSOR_READS = ("movement", "strain", "moisture", "sap", "temperature", "light")  # what a sensor on the structure reads
MEETING_WHATS = ("lap", "bolted", "bound", "splice")  # what the designer says holds two timbers together
FOOT_HOLDS = ("stiff", "pin")  # what a foot's detail holds: stiff (fixed against turning) or as a pin; read by the standing sieve and the order of putting up
MEETING_MADE = ("shop", "site")  # where a stated meeting is made: in the shop, so the two travel as one piece, or on site
MEETING_FITS = ("curve", "slot")  # how a lap's notch is cut: its walls following the crossing timber (five-axis work the fabricator must confirm), or straight sides; unstated is the straight slot
MEETING_DERIVED = ("ends_m", "gap_mm", "gap_unknown", "angle_deg")  # written for a reader with no curves, never read back
STATUSES = ("measured", "book", "given", "guess")
# The plant library's own words (Horti-code-ture/packages/core/src/living): how a stem is cut, and how two are joined
CUTS = ("not_cut", "pollarded", "coppiced", "pleached", "clipped")
HOWS, HELD_BY, BARKS = ("crossed", "side_by_side"), ("tied", "screwed"), ("left", "cut")
PLAN_STATES = ("planned", "held", "grown_over", "tested", "parted")  # a bond's plan climbs this ladder, and parted can only end it
LIVING_DERIVED = ("points_m", "length_m", "centre_at_mm", "tightest_bend_m", "tightest_bend_at_m")  # written for a reader with no curves, never read back
BOND_DERIVED = ("ends_m", "gap_mm", "gap_unknown", "angle_deg")
BEND_STEP_M, BEND_SPAN = 0.02, 5  # a bend is read off points this far apart, as the circle through a point and the points this many steps either side
STRAIGHT_M = 1000.0  # a bend wider than this is straight
CABLE_KINDS = ("along", "span")
SIDES = {"depth+": ("depth", 1.0), "depth-": ("depth", -1.0), "width+": ("width", 1.0), "width-": ("width", -1.0)}  # which face a cable stands off
SURFACES = ("smooth", "textured")
CABLE_DERIVED = ("points_m", "length_m")  # written for a reader with no curves, never read back
ON_LINE_M = 1e-3  # how far past either end of its line a cable's distances may be and still be on it
# A ring is an upright ring-shaped block: about the upright line through `centre_m` (x, y), from radius `inner_m`
# (0 for a disc) to `outer_m`, from height `from_m` up to `to_m`. A solid may also say which `part` of its place it is.
SOLIDS = {"ring": ("centre_m", "inner_m", "outer_m", "from_m", "to_m")}
COLOURED = ("ground", "figure", "places", "beds", "families")  # what a dressing may give a flat colour to
READ_KEYS = {"schema", "name", "units", "axes", "made", "standing", "planted_on", "timber", "site", "dressing", "lines", *KINDS}  # what this reader reads; any other key of structure.json is kept as it is
TIMBER_NOTE = "Centrelines are the members; solids are derived from them. Sections are provisional concept values."


class StructureError(ValueError):
    """A structure that does not hold together, or a folder that is not one. The message lists every fault found."""


def _site() -> dict:
    return {"latitude_deg": None, "ground": {"type": "flat", "level_m": 0.0}, "soil": None, "nearby": []}


@dataclass
class Structure:
    name: str
    lines: list  # of bower.member.Member
    places: list = field(default_factory=list)
    feet: list = field(default_factory=list)
    beds: list = field(default_factory=list)
    cables: list = field(default_factory=list)
    plants: list = field(default_factory=list)
    modules: list = field(default_factory=list)
    views: list = field(default_factory=list)
    phases: list = field(default_factory=list)
    living_members: list = field(default_factory=list)
    bonds: list = field(default_factory=list)
    meetings: list = field(default_factory=list)
    sensors: list = field(default_factory=list)
    blocks: list = field(default_factory=list)  # what is not ours: a wall, a building, a kerb, as a box (see block_box); never in a module, never copied
    ties: list = field(default_factory=list)  # a line held to a block (a wall, a building) at a station: {"id", "line", "at_m", "to": block id, "point": [x, y, z] on the block, "holds": pin or stiff, "why"}
    containers: list = field(default_factory=list)  # soil above the ground for adding plants at height, taken off when they have joined those below: {"id", "on": {"line", "at_m", "side"} or {"block", "point"}, "volume_l", "size_mm", "from", "until", "until_bond", "why"}: what waters it is said by a route's serves, nowhere else
    passes: list = field(default_factory=list)  # two timbers stated to pass each other on purpose, not joined: {"id", "joins": [{"line", "at_m"}, {"line", "at_m"}] (as a meeting's), "why"}; never a meeting, so no check reads it as a joint
    routes: list = field(default_factory=list)  # a conduit through or on the members (water, nutrient, sensor, power): {"id", "what", "from", "along": [{"line", "from_m", "to_m", "as", "face"}], "serves", "diameter_mm"}
    wants: list = field(default_factory=list)  # what the design is for, as a figure some measure gives (bower/wants.py judges them)
    line_phases: dict = field(default_factory=dict)  # line id -> {"from": phase id or None, "until": phase id or None}: when it is there (see present)
    site: dict = field(default_factory=_site)
    dressing: dict = field(default_factory=dict)
    standing: dict = field(default_factory=lambda: {"status": "guess", "source": "not said"})
    made: dict = field(default_factory=dict)  # by what, when, from what: words, kept as given
    planted_on: str | None = None  # the day it was planted, YYYY-MM-DD, or None where none is given
    sample_spacing_m: float = 0.1  # how far apart the sampled points of each line are written
    exact: bool = True  # False where the timber was read from a file that does not say how each anchor's section faces
    kept: dict = field(default_factory=dict)  # what the file holds that this reader has no kind or field for, carried through unchanged: {"top": {key: value}, "order": [keys], "lines": {line id: {key: value}}}


# --- timber lines ------------------------------------------------------------------------


@lru_cache(maxsize=4096)
def _kept_path(anchors: tuple) -> BezierPath:
    return BezierPath(anchors)


def path_of(anchors) -> BezierPath:
    """The path through these anchors, worked out once for each set of anchors and kept.

    Most of what it costs to read a structure is each line's table of lengths. At a table the
    same structure is read many times a minute with one or two lines changed, so a line that
    has not changed costs nothing to read again. A path is never changed once made, so the
    same one can stand for every line that has these anchors.
    """
    anchors = tuple(anchors)
    try:
        return _kept_path(anchors)
    except TypeError:  # anchors given as lists cannot be looked up
        return BezierPath(anchors)


def _rounded(values, places: int) -> tuple:
    return tuple(round(float(v), places) + 0.0 for v in values)  # adding nothing turns a rounded -0.0 into 0.0


def as_filed(member: Member) -> Member:
    """The member as a file holds it: its curve to a hundredth of a millimetre, its facing to a millionth.

    Everything written about a line is taken from this, so a line read back from a file is the
    line the file's own samples were taken from, and writing it again gives the same file.
    """
    anchors = [Anchor(_rounded(a.co, 5), _rounded(a.handle_left, 5), _rounded(a.handle_right, 5), None if a.depth_axis is None else _rounded(a.depth_axis, 6)) for a in member.path.anchors]
    start_cut, end_cut = (None if cut is None else _rounded(cut, 6) for cut in (member.start_cut, member.end_cut))
    return _replace(member, path=path_of(anchors), start_cut=start_cut, end_cut=end_cut)


def line_record(member: Member, spacing: float) -> dict:
    """One line as centrelines.json holds it."""
    m = as_filed(member)
    anchors, stations = m.path.anchors, m.path.stations(spacing)
    if any(a.depth_axis is None for a in anchors):
        raise StructureError(f"{m.id}: a line needs the way its section faces at every anchor")
    return {
        "id": m.id,
        "parent": m.parent,
        "role": m.role,
        "family": m.family,
        "width_m": m.width,
        "depth_m": m.depth,
        "length_m": round(m.path.length, 4),
        "closed": sum((a - b) ** 2 for a, b in zip(anchors[0].co, anchors[-1].co)) < 1e-12,
        "nodes": list(m.nodes),
        "points_m": [[round(c, 4) for c in st.point] for st in stations],
        "depth_axes": [[round(c, 4) for c in st.depth_axis] for st in stations],
        "bezier_m": [[list(p) for p in (a.co, a.handle_left, a.handle_right)] for a in anchors],
        "anchor_depth_axes": [list(a.depth_axis) for a in anchors],
        "start_cut": None if m.start_cut is None else list(m.start_cut),
        "end_cut": None if m.end_cut is None else list(m.end_cut),
    }


def timber_record(lines, spacing: float) -> dict:
    """centrelines.json for these lines."""
    return {"schema": TIMBER_SCHEMA, "units": "m", "axes": dict(AXES), "sample_spacing_m": spacing, "note": TIMBER_NOTE, "members": [line_record(m, spacing) for m in lines]}


def _facing_at_anchors(bezier, points, axes) -> list:
    """The way a section faces at each anchor, read off the sampled facings: for a file that does not give it."""
    bare = BezierPath(Anchor(tuple(co), tuple(left), tuple(right)) for co, left, right in bezier)
    last, out = len(points) - 1, []
    for i in range(len(bezier)):
        at = bare._lengths[i * BezierPath.TABLE_STEPS] / bare.length * last  # the samples are evenly spaced along the line
        j = min(int(at), last - 1)
        out.append(unit(tuple(a + (b - a) * (at - j) for a, b in zip(axes[j], axes[j + 1]))))
    return out


def lines_from(record: dict) -> tuple[list, bool]:
    """The lines of a centrelines.json as members, and whether they are exactly the lines that were written."""
    if record.get("schema") != TIMBER_SCHEMA or record.get("units") != "m" or record.get("axes") != AXES:
        raise StructureError(f"not a {TIMBER_SCHEMA} file in metres with Z up and Y north")
    lines, exact = [], True
    for c in record["members"]:
        facing = c.get("anchor_depth_axes")
        if facing is None or "start_cut" not in c or "end_cut" not in c:
            exact = False
        if facing is None:
            facing = _facing_at_anchors(c["bezier_m"], c["points_m"], c["depth_axes"])
        anchors = [Anchor(tuple(co), tuple(left), tuple(right), tuple(axis)) for (co, left, right), axis in zip(c["bezier_m"], facing)]
        cuts = [None if c.get(key) is None else tuple(c[key]) for key in ("end_cut", "start_cut")]
        lines.append(Member(c["id"], c["role"], c["width_m"], c["depth_m"], path_of(anchors), c.get("parent"), c.get("family", ""), tuple(c.get("nodes", ())), *cuts))
    return lines, exact


def read_timber(folder) -> tuple[list, bool]:
    """The timber lines of any folder that holds a centrelines.json: a structure, a snapshot or a trial."""
    return lines_from(json.loads((Path(folder) / TIMBER_FILE).read_text(encoding="utf-8")))


def ground_ends(lines, level: float = 0.0, within: float = 1e-3) -> list[dict]:
    """A foot for every end of a line that stands on the ground, with nothing yet said about what holds it.

    A foot takes the name of the line's node at that end where the line has one and no other
    foot has taken it (two lines can share a node), and otherwise the line's own name and end.
    """
    feet, taken = [], {m.id for m in lines}
    for line in lines:
        m = as_filed(line)
        for end, anchor, node in (("start", m.path.anchors[0], m.nodes[:1]), ("end", m.path.anchors[-1], m.nodes[-1:])):
            if abs(anchor.co[2] - level) > within:
                continue
            name = node[0] if len(m.nodes) > 1 and node[0] not in taken else f"{m.id}.{end}.foot"
            taken.add(name)
            feet.append({"id": name, "line": m.id, "end": end, "at_m": list(anchor.co), "detail": None})
    return feet


# --- what holds together -----------------------------------------------------------------


def _number(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _point(x, size: int = 3) -> bool:
    return isinstance(x, (list, tuple)) and len(x) == size and all(_number(c) for c in x)


def free_id(s: Structure, prefix: str, also=()) -> str:
    """The first of prefix1, prefix2, ... that names nothing in the structure, of any kind (lines, feet, ties, beds, containers, everything), nor any of `also`.
    Every new id a check offers, or a move makes up, comes from here: an offer naming a tie T1 where a timber is called T1 is refused when taken."""
    used = set(things(s)) | {str(x) for x in also}
    return next(f"{prefix}{n}" for n in range(1, 1_000_000) if f"{prefix}{n}" not in used)


def things(s: Structure) -> dict:
    """Every thing in the structure by ID, as (kind, thing). A line's thing is its member."""
    out = {m.id: ("lines", m) for m in s.lines}
    for kind in KINDS:
        for thing in getattr(s, kind):
            if isinstance(thing, dict) and isinstance(thing.get("id"), str):
                out.setdefault(thing["id"], (kind, thing))
    return out


def faults(s: Structure) -> list[str]:
    """Everything that does not hold together, in words: the words of `fault_notes`, one source, so that the two never part. An empty list is a sound structure."""
    return [n["words"] for n in fault_notes(s)]


def fault_notes(s: Structure) -> list[dict]:
    """Everything that does not hold together, each fault as {"kind", "about" (sorted), "words"}, in the order `faults` gives them. `about` is the thing a fault is said of (the
    words before its first ": "), `kind` the rest of its words with every figure and quoted value put as "#" and "<value>": the same fault whose figures change in a trial
    keeps its kind and about, so a trial is weighed against the design by (kind, about), never by words. The words are those the checks below have always given."""
    import re

    def plain(text: str) -> str:
        text = re.sub(r"(?<!\w)'(?:[^'\\]|\\.)*?'(?!\w)|(?<!\w)\"(?:[^\"\\]|\\.)*?\"(?!\w)", "<value>", text)  # a quoted value as given; never the ' of "a structure's"
        return re.sub(r"(?<![\w.])-?\d+(?:\.\d+)?(?:e-?\d+)?(?![\w.])", "#", text)  # a figure; never a digit inside a name (MT.1, A2)

    out = []
    for words in _fault_words(s):
        head, sep, rest = words.partition(": ")
        about, kind = ([plain(head)], plain(rest)) if sep else ([], plain(words))
        out.append({"kind": kind, "about": sorted(about), "words": words})
    return out


def _fault_words(s: Structure) -> list[str]:
    """Everything that does not hold together, in words. An empty list is a sound structure.

    This is whether the file makes sense, not whether the building does: that every thing named
    is there, that a foot is where its line ends, that two copies of a module are alike.
    """
    out = []
    if not isinstance(s.name, str) or not s.name or any(c in s.name for c in '/\\ :*?"<>|'):
        out.append(f"name {s.name!r}: a structure's name is its folder's, with no spaces or slashes")
    if not s.lines:
        out.append("a structure has at least one line")

    shapeless = [kind for kind in KINDS if not isinstance(getattr(s, kind), list)] + [name for name in ("site", "dressing", "standing", "made") if not isinstance(getattr(s, name), dict)]
    if shapeless:  # nothing below can be looked at
        return out + [f"{name}: is a {'list of things' if name in KINDS else 'set of named values'}" for name in shapeless]

    seen = Counter(m.id for m in s.lines)
    for m in s.lines:
        if m.role not in ROLES:
            out.append(f"{m.id}: role {m.role!r} is not one of {ROLES}")
        if not (m.width > 0 and m.depth > 0):
            out.append(f"{m.id}: a section has a width and a depth above nothing")
    for kind in KINDS:
        for n, thing in enumerate(getattr(s, kind)):
            if not isinstance(thing, dict) or not isinstance(thing.get("id"), str) or not thing["id"]:
                out.append(f"{kind}[{n}]: every thing has an id")
                continue
            seen[thing["id"]] += 1
            if "status" in thing and thing["status"] not in STATUSES:
                out.append(f"{thing['id']}: status {thing['status']!r} is not one of {STATUSES}")
    out += [f"{thing_id}: {count} things have this id" for thing_id, count in seen.items() if count > 1]
    if any(not isinstance(thing, dict) for kind in KINDS for thing in getattr(s, kind)):
        return out
    known = things(s)

    def named(thing_id, *kinds) -> bool:
        return thing_id in known and (not kinds or known[thing_id][0] in kinds)

    for block in s.blocks:
        out += [f"{block.get('id')}: {fault}" for fault in _block_faults(block)]
    for place in s.places:
        pid = place.get("id")
        if "size" in place:  # where people are, as a box on the ground (see place_box)
            out += [f"{pid}: {fault}" for fault in _place_box_faults(place)]
            continue
        if not isinstance(place.get("word"), str) or not _number(place.get("level_m")):
            out.append(f"{pid}: a place has a word for what it is and the level of the surface people use")
        if place.get("clear_above_m") is not None and not (_number(place["clear_above_m"]) and place["clear_above_m"] > 0):
            out.append(f"{pid}: clear_above_m is a height, or null where none has been asked for")
        for solid in place.get("solids", []):
            out += [f"{pid}: {fault}" for fault in _solid_faults(solid)]

    filed = {m.id: as_filed(m) for m in s.lines}
    for foot in s.feet:
        fid = foot.get("id")
        if not named(foot.get("line"), "lines") or foot.get("end") not in ("start", "end") or not _point(foot.get("at_m")):
            out.append(f"{fid}: a foot names a line, which end of it, and where")
            continue
        detail = foot.get("detail")
        if detail is not None and not (isinstance(detail, dict) and detail.get("holds") in FOOT_HOLDS and isinstance(detail.get("what", ""), str)):
            out.append(f"{fid}: its detail is null (not stated) or says what it holds ({' or '.join(FOOT_HOLDS)}) and, in words, what it is")
        end = filed[foot["line"]].path.anchors[0 if foot["end"] == "start" else -1].co
        if math.dist(end, foot["at_m"]) > 1e-3:
            out.append(f"{fid}: is {math.dist(end, foot['at_m']):.3f} m from the {foot['end']} of {foot['line']}")

    for bed in s.beds:
        if not _point(bed.get("at_m")) or not (_number(bed.get("radius_m")) and bed["radius_m"] > 0):
            out.append(f"{bed.get('id')}: a bed has a place and a radius")
        if bed.get("depth_m") is not None and not (_number(bed["depth_m"]) and bed["depth_m"] > 0):
            out.append(f"{bed.get('id')}: depth_m is a depth of soil, or null where none has been given")

    for cable in s.cables:
        out += [f"{cable.get('id')}: {fault}" for fault in _cable_faults(cable, filed)]
        through = cable.get("through") if isinstance(cable, dict) else None
        out += [f"{cable.get('id')}: through names {t!r}, which is not a line of this structure" for t in through if isinstance(t, str) and t not in filed] if isinstance(through, list) else []

    trained = {member.get("plant") for member in s.living_members}
    for plant in s.plants:
        pid = plant.get("id")
        if not isinstance(plant.get("taxon"), str) or not plant["taxon"]:
            out.append(f"{pid}: a plant has a taxon, the plant library's id for it")
        if not named(plant.get("bed"), "beds", "containers"):
            out.append(f"{pid}: its bed {plant.get('bed')!r} is not a bed or a container of this structure")
        climbs = plant.get("climbs")
        if not isinstance(climbs, list) or (not climbs and pid not in trained and not isinstance(plant.get("stock"), dict)):  # a tree with its stock and no stem yet is to be trained: the table says so, as unknown
            out.append(f"{pid}: a plant is given at least one thing to climb (climbs), a cable or a line, or is trained as a living member")
        else:
            out += [f"{pid}: climbs {step!r}, which is not a cable or a line of this structure" for step in climbs if not (isinstance(step, str) and named(step, "cables", "lines"))]
        out += [f"{pid}: {fault}" for fault in _plant_faults(plant)]

    out += _phase_faults(s.phases)
    out += _line_phase_faults(s)
    out += [f"{sensor.get('id')}: {fault}" for sensor in s.sensors for fault in _sensor_faults(s, sensor, known, filed)]
    for member in s.living_members:
        out += [f"{member.get('id')}: {fault}" for fault in _living_faults(s, member, known, filed)]
    for bond in s.bonds:
        out += [f"{bond.get('id')}: {fault}" for fault in _bond_faults(s, bond, known, filed)]
    for meeting in s.meetings:
        out += [f"{meeting.get('id')}: {fault}" for fault in meeting_faults(meeting, filed)]
    blocks = {b.get("id") for b in s.blocks if isinstance(b, dict)}
    for tie in s.ties:
        out += [f"{tie.get('id') if isinstance(tie, dict) else tie}: {fault}" for fault in tie_faults(tie, filed, blocks)]
    for container in s.containers:
        out += [f"{container.get('id')}: {fault}" for fault in container_faults(s, container, known, filed, blocks)]
    for route in s.routes:
        out += [f"{route.get('id')}: {fault}" for fault in route_faults(route, known, filed)]
    for passing in s.passes:
        out += [f"{passing.get('id')}: {fault}" for fault in pass_faults(passing, filed)]

    home = {}
    for module in s.modules:
        mid = module.get("id")
        if not isinstance(module.get("type"), str) or not _point(module.get("origin_m")) or not isinstance(module.get("members"), list):
            out.append(f"{mid}: a module has a type, the place it stands and its members")
            continue
        for member in module["members"]:
            if not named(member):
                out.append(f"{mid}: its member {member!r} is not in this structure")
            elif known[member][0] == "modules":
                out.append(f"{mid}: a module is not a member of a module")
            elif member in home:
                out.append(f"{member}: is in both {home[member]} and {mid}")
            else:
                home[member] = mid
    by_type = {}
    for module in s.modules:
        if isinstance(module.get("type"), str) and _point(module.get("origin_m")) and isinstance(module.get("members"), list):
            if not _number(module.get("turn_deg", 0.0)) or not isinstance(module.get("mirrored", False), bool):
                out.append(f"{module.get('id')}: turn_deg is a number of degrees and mirrored is true or false")
                continue
            by_type.setdefault(module["type"], []).append(module)
    for kind, copies in by_type.items():
        first = _makeup(copies[0], known)
        for other in copies[1:]:
            fault = _unlike(first, _makeup(other, known))
            if fault:
                out.append(f"{other['id']}: is not a copy of {copies[0]['id']}, though both are {kind!r}: {fault}")

    for view in s.views:
        vid = view.get("id")
        if view.get("projection") not in ("persp", "ortho") or not _point(view.get("location_m")) or not _point(view.get("target_m")):
            out.append(f"{vid}: a view is persp or ortho, from a place, towards a place")
            continue
        if math.dist(view["location_m"], view["target_m"]) < 1e-6:
            out.append(f"{vid}: looks at the place it stands")
        size = "lens_mm" if view["projection"] == "persp" else "ortho_scale_m"
        if not (_number(view.get(size)) and view[size] > 0):
            out.append(f"{vid}: a {view['projection']} view has {size}")
        if view.get("year") is not None and not (isinstance(view["year"], int) and view["year"] >= 0):
            out.append(f"{vid}: year is a count of years from planting, or null")
        if view.get("season") is not None and not isinstance(view["season"], str):
            out.append(f"{vid}: season is a word, or null")

    ground = s.site.get("ground", {}) if isinstance(s.site, dict) else {}
    if ground.get("type") != "flat" or not _number(ground.get("level_m")):
        out.append("site: this version holds flat ground at one level")
    latitude = s.site.get("latitude_deg") if isinstance(s.site, dict) else None
    if latitude is not None and not (_number(latitude) and -90.0 <= latitude <= 90.0):
        out.append("site: latitude_deg is between -90 and 90, or null where none has been given")
    north = s.site.get("north_deg") if isinstance(s.site, dict) else None
    if north is not None and not (_number(north) and 0.0 <= north < 360.0):
        out.append("site: north_deg is the way true north lies, in degrees clockwise from +Y, from 0 up to 360, or left out where none has been given")
    told = s.site.get("standing") if isinstance(s.site, dict) else None
    if told is not None and (not isinstance(told, dict) or any(not isinstance(said, dict) or said.get("status") not in STATUSES or not isinstance(said.get("source"), str) for said in told.values())):
        out.append(f"site: its standing says of each thing by name which of {STATUSES} holds and the source")

    if s.dressing:
        figure = s.dressing.get("scale_figure", {})
        if not (_number(s.dressing.get("ground_radius_m")) and s.dressing["ground_radius_m"] > 0 and _point(figure.get("position_m"), 2) and _number(figure.get("height_m")) and figure["height_m"] > 0):
            out.append("dressing: is a ground_radius_m and a scale_figure with its position_m (x, y) and height_m, or is left out")
        if _colours_wrong(s.dressing.get("colours", {})):
            out.append(f"dressing: colours are red, green and blue from 0 to 1, for any of {', '.join(COLOURED)}, families being one for each family of line")

    if s.standing.get("status") not in STATUSES or not isinstance(s.standing.get("source"), str):
        out.append(f"standing: says which of {STATUSES} holds for what does not say, and the source")
    if s.planted_on is not None and planting_date(s.planted_on) is None:
        out.append(f"planted_on {s.planted_on!r}: is the day it was planted, as YYYY-MM-DD, or is left out where none is given")
    if not (_number(s.sample_spacing_m) and s.sample_spacing_m > 0):
        out.append("sample_spacing_m: a distance above nothing")
    return out


def _cable_faults(cable: dict, filed: dict) -> list[str]:
    """What is wrong with one cable, each fault in words without the cable's id. `filed` is the lines as filed, by id."""
    out = []
    kind = cable.get("kind")
    if kind not in CABLE_KINDS:
        return [f"a cable is {' or '.join(CABLE_KINDS)}, not {kind!r}"]

    def on(line, at, word) -> bool:
        if not isinstance(line, str) or line not in filed:
            out.append(f"its line {line!r} is not a line of this structure")
            return False
        length = filed[line].path.length
        if not (_number(at) and -ON_LINE_M <= at <= length + ON_LINE_M):
            out.append(f"{word} {at!r} is not on {line}, which is {length:.3f} m long")
            return False
        return True

    if kind == "along":
        line, start, end = cable.get("line"), cable.get("from_m"), cable.get("to_m")
        if on(line, start, "from_m") and (end is None or on(line, end, "to_m")):
            length = filed[line].path.length
            if not start < (length if end is None else end) - 1e-9:
                out.append(f"runs from {start} to {'its end' if end is None else end} along {line}: a cable runs forward along its line, from_m before to_m")
        if cable.get("side") not in SIDES:
            out.append(f"side {cable.get('side')!r} is not one of {tuple(SIDES)}")
        if not (_number(cable.get("off_m")) and cable["off_m"] > 0):
            out.append("off_m is how far the cable's centre stands off the face of its line, above nothing")
        elif _number(cable.get("diameter_mm")) and cable["off_m"] < cable["diameter_mm"] / 2000.0 - 1e-12:
            out.append(f"stands {cable['off_m']} m off the face of its line, which a cable {cable['diameter_mm']} mm thick does not clear: its centre is at least half its thickness off ({cable['diameter_mm'] / 2000.0} m)")
    else:
        ends = cable.get("ends")
        if not isinstance(ends, list) or len(ends) != 2 or not all(isinstance(end, dict) for end in ends):
            out.append("a span has two ends, each a line and how far along it (at_m)")
        elif all([on(end.get("line"), end.get("at_m"), "at_m") for end in ends]):
            a, b = (filed[end["line"]].path.station_at(end["at_m"]).point for end in ends)
            if math.dist(a, b) < 1e-3:
                out.append("its two ends are in one place")
        through = cable.get("through")
        if through is not None and not (isinstance(through, list) and through and all(isinstance(t, str) for t in through)):
            out.append("through is the timbers a span passes through, each drilled for it, as a list of line ids, or is left out")
    if kind == "along" and cable.get("through") is not None:
        out.append("through is said only of a span: a cable along a line does not pass through a timber")
    if not (_number(cable.get("diameter_mm")) and cable["diameter_mm"] > 0):
        out.append("diameter_mm is a thickness above nothing")
    if cable.get("surface") is not None and cable["surface"] not in SURFACES:
        out.append(f"surface is one of {SURFACES}, or left out where nothing is said")
    standing = cable.get("standing")
    if not isinstance(standing, dict) or standing.get("status") not in STATUSES or not isinstance(standing.get("source"), str) or not standing["source"].strip():
        out.append(f"standing says which of {STATUSES} holds for its figures, and the source")
    return out


def cable_points(s: Structure, cable: dict, spacing: float | None = None) -> list:
    """Where a cable runs: its points from one end to the other, worked out from the lines as filed.

    A cable along a line is at each point `point + axis * sign * (half the section that way +
    off_m)`, the axis being the section's depth or width axis there, sampled at most `spacing`
    apart (the structure's own spacing where none is given). A span is the straight run between
    its two ends, sampled the same way. Refused, in words, for a cable that does not hold together.
    """
    lines = {m.id: m for m in s.lines}
    names = {cable.get("line")} if cable.get("kind") == "along" else {end.get("line") for end in cable.get("ends") or [] if isinstance(end, dict)}
    filed = {i: as_filed(lines[i]) for i in names if isinstance(i, str) and i in lines}
    wrong = _cable_faults(cable, filed)
    if wrong:
        raise StructureError(f"{cable.get('id')}: " + "; ".join(wrong))
    spacing = s.sample_spacing_m if spacing is None else spacing
    if cable["kind"] == "span":
        a, b = (filed[end["line"]].path.station_at(end["at_m"]).point for end in cable["ends"])
        count = max(1, math.ceil(math.dist(a, b) / spacing * (1 - 1e-6)))
        return [tuple(p + (q - p) * j / count for p, q in zip(a, b)) for j in range(count + 1)]
    m = filed[cable["line"]]
    path = m.path
    start = min(max(cable["from_m"], 0.0), path.length)
    end = path.length if cable["to_m"] is None else min(max(cable["to_m"], 0.0), path.length)
    way, sign = SIDES[cable["side"]]
    off = sign * ((m.depth if way == "depth" else m.width) / 2.0 + cable["off_m"])
    count = max(1, math.ceil((end - start) / spacing * (1 - 1e-6)))
    out = []
    for j in range(count + 1):
        st = path.station_at(start + (end - start) * j / count)
        axis = st.depth_axis if way == "depth" else st.width_axis
        out.append(tuple(p + a * off for p, a in zip(st.point, axis)))
    return out


def cable_length(s: Structure, cable: dict, spacing: float | None = None) -> float:
    """How long a cable is: along its points at that spacing (a tenth of the structure's where none is given)."""
    points = cable_points(s, cable, s.sample_spacing_m / 10.0 if spacing is None else spacing)
    return sum(math.dist(a, b) for a, b in zip(points, points[1:]))


def cable_record(s: Structure, cable: dict) -> dict:
    """One cable as structure.json holds it: what defines it, then its points and length, worked out. A cable that does not hold together is written with neither."""
    try:
        points = cable_points(s, cable)
    except StructureError:
        return {**cable, "points_m": None, "length_m": None}
    return {**cable, "points_m": [[round(c, 4) + 0.0 for c in p] for p in points], "length_m": round(sum(math.dist(a, b) for a, b in zip(points, points[1:])), 4)}


def _standing_wrong(standing) -> bool:
    return not isinstance(standing, dict) or standing.get("status") not in STATUSES or not isinstance(standing.get("source"), str) or not standing["source"].strip()


def _plant_faults(plant: dict) -> list[str]:
    """What is wrong with what a plant says of its stock and its cutting, each fault in words without the plant's id."""
    out, stock = [], plant.get("stock")
    if stock is not None:
        if not isinstance(stock, dict):
            return ["stock is what goes in the ground: diameter_mm, length_m and age_years, with its standing"]
        for key in ("diameter_mm", "length_m"):
            if stock.get(key) is not None and not (_number(stock[key]) and stock[key] > 0):
                out.append(f"stock: {key} is a size above nothing, or null where none is said")
        if stock.get("age_years") is not None and not (_number(stock["age_years"]) and stock["age_years"] >= 0):
            out.append("stock: age_years is a count of years, or null where none is said")
        if _standing_wrong(stock.get("standing")):
            out.append(f"stock: its standing says which of {STATUSES} holds for its figures, and the source")
    if plant.get("cut") is not None and plant["cut"] not in CUTS:
        out.append(f"cut {plant['cut']!r} is not one of the plant library's words {CUTS}")
    if "stop_m" in plant and not (_number(plant["stop_m"]) and plant["stop_m"] >= 0 and plant.get("climbs")):
        out.append("stop_m is how far along its last support its route ends, in metres, and is said only of a plant that climbs something")
    return out


def planting_date(text):
    """A planting date as a date, or None where it is not one written as YYYY-MM-DD."""
    from datetime import date

    try:
        return date.fromisoformat(text) if isinstance(text, str) and len(text) == 10 else None
    except ValueError:
        return None


def _year(phase) -> int | None:
    year = phase.get("year") if isinstance(phase, dict) else None
    return year if isinstance(year, int) and not isinstance(year, bool) and year >= 0 else None


def phase_years(s: Structure) -> dict:
    """Each phase's year, by its id."""
    return {p["id"]: _year(p) for p in s.phases if isinstance(p, dict) and isinstance(p.get("id"), str) and _year(p) is not None}


def present(s: Structure, line_id: str, phase_id: str) -> bool:
    """Whether a line is there in a phase: from the start of its `from` (the first, where null) until the start of its `until` (never taken away, where null). A line with no phases is there always."""
    stay = s.line_phases.get(line_id)
    if not stay:
        return True
    years = phase_years(s)
    year = years[phase_id]
    start, until = stay.get("from"), stay.get("until")
    return (start is None or years[start] <= year) and (until is None or year < years[until])


def lines_in(s: Structure, phase_id: str) -> list:
    """The ids of the lines there in a phase, in the structure's order."""
    return [m.id for m in s.lines if present(s, m.id, phase_id)]


def _sensor_faults(s: Structure, sensor: dict, known: dict, filed: dict) -> list[str]:
    """What is wrong with a sensor, without its id."""
    out = []
    on = sensor.get("on")
    kind = known.get(on, (None,))[0] if isinstance(on, str) else None
    if sensor.get("reads") not in SENSOR_READS:
        out.append(f"reads {sensor.get('reads')!r}, which is not one of {SENSOR_READS}")
    if sensor.get("note") is not None and not isinstance(sensor["note"], str):
        out.append("its note is words, or left out")
    if set(sensor) - {"id", "on", "at_m", "reads", "note"}:
        out.append(f"holds {', '.join(sorted(set(sensor) - {'id', 'on', 'at_m', 'reads', 'note'}))}, which a sensor has no place for")
    if kind not in ("lines", "living_members", "bonds"):
        return out + [f"is on {on!r}, which is not a line, a living member or a bond of this structure"]
    if kind == "bonds":
        return out + (["is on a bond, which is one place: it has no at_m"] if "at_m" in sensor else [])
    length = filed[on].path.length if kind == "lines" else _run_length(s, known[on][1], filed)
    at = sensor.get("at_m")
    if not _number(at):
        out.append(f"says how far along {on} it is (at_m), in metres")
    elif length is not None and not -ON_LINE_M <= at <= length + ON_LINE_M:
        out.append(f"is {at:g} m along {on}, which runs {length:.3f} m")
    return out


def sensor_point(s: Structure, sensor: dict) -> list:
    """Where a sensor is, [x, y, z]: on a line's centre line, on a stem's centre at its stock's thickness, or at the middle of a bond's two ends."""
    known = things(s)
    kind, thing = known[sensor["on"]]
    if kind == "lines":
        point = as_filed(thing).path.station_at(float(sensor["at_m"])).point
    elif kind == "living_members":
        point = _stem(s, thing)[0](float(sensor["at_m"]), stock_diameter_mm(s, thing) or 0.0)[0]
    else:
        ends = bond_ends(s, thing)
        point = tuple((a + b) / 2.0 for a, b in zip(ends[0]["point"], ends[1]["point"]))
    return [round(float(c), 4) for c in point]


def _line_phase_faults(s: Structure) -> list[str]:
    """What is wrong with when each line is there."""
    if not isinstance(s.line_phases, dict):
        return ["lines: is a set of lines by id, each with when it is there (phases)"]
    out, years, ids = [], phase_years(s), {m.id for m in s.lines}
    for line_id, stay in s.line_phases.items():
        if line_id not in ids:
            out.append(f"{line_id}: says when it is there, but is not a line of this structure")
            continue
        if not isinstance(stay, dict) or set(stay) - {"from", "until"}:
            out.append(f"{line_id}: its phases say from which phase it is there and until which, each a phase id or null, and nothing else")
            continue
        wrong = [f"{key} {stay.get(key)!r}" for key in ("from", "until") if stay.get(key) is not None and stay.get(key) not in years]
        if wrong:
            out.append(f"{line_id}: its phases name {' and '.join(wrong)}, which {'is not a phase' if len(wrong) == 1 else 'are not phases'} of this structure")
            continue
        start, until = stay.get("from"), stay.get("until")
        if start is not None and until is not None and years[until] <= years[start]:
            out.append(f"{line_id}: is taken away at {until} (year {years[until]}), which is not later than {start} (year {years[start]}), when it comes")
    return out


def _phase_faults(phases: list) -> list[str]:
    out, last = [], None
    for phase in phases:
        pid = phase.get("id")
        if not isinstance(phase.get("name"), str) or not phase["name"].strip() or _year(phase) is None:
            out.append(f"{pid}: a phase has a name and a year, a whole count of growing seasons after planting")
            continue
        if last is not None and phase["year"] <= last["year"]:
            word = "is the same year as" if phase["year"] == last["year"] else "comes after"
            out.append(f"{pid}: phases are in order of year, each year once, and {pid} (year {phase['year']}) {word} {last['id']} (year {last['year']})")
            continue
        last = phase
    return out


def _run_faults(s: Structure, member: dict, filed: dict) -> tuple[list, str | None, float | None]:
    """What is wrong with where a living member runs, without its id; and what it follows ("lines" or "cables") and how long that is."""
    along = member.get("along")
    cable = next((c for c in s.cables if isinstance(c, dict) and c.get("id") == along), None) if isinstance(along, str) else None
    if isinstance(along, str) and along in filed:
        kind, length = "lines", filed[along].path.length
    elif cable is not None:
        try:
            points = cable_points(s, cable, s.sample_spacing_m / 10.0)
        except StructureError:
            return [f"it goes along {along}, a cable that does not hold together"], None, None
        kind, length = "cables", sum(math.dist(a, b) for a, b in zip(points, points[1:]))
    else:
        return [f"it goes along {along!r}, which is not a line or a cable of this structure"], None, None
    out, start, end = [], member.get("from_m"), member.get("to_m")
    for word, at in (("from_m", start), ("to_m", end)):
        if at is not None and not (_number(at) and -ON_LINE_M <= at <= length + ON_LINE_M):
            out.append(f"{word} {at!r} runs off the end of {along}, which is {length:.3f} m long")
    if not out and abs((length if start is None else start) - (length if end is None else end)) <= 1e-9:
        out.append(f"runs from {'its far end' if start is None else start} to {'its far end' if end is None else end} along {along}: a member runs from one place to another, and from_m and to_m are the same place")
    if kind == "lines":
        if member.get("side") not in SIDES:
            out.append(f"side {member.get('side')!r} is not one of {tuple(SIDES)}")
        if not (_number(member.get("gap_m")) and member["gap_m"] >= 0):
            out.append("gap_m is the clear gap between the face and the bark on the day it goes in, nought or more")
    elif member.get("side") is not None or member.get("gap_m") is not None:
        out.append("it goes along a cable and lies on it: side and gap_m are for a member along a line, and are null or left out")
    return out, kind, length


def _living_faults(s: Structure, member: dict, known: dict, filed: dict) -> list[str]:
    """What is wrong with one living member, each fault in words without its id."""
    out = _run_faults(s, member, filed)[0]
    mid, plant = member.get("id"), member.get("plant")
    if not (plant in known and known[plant][0] == "plants"):
        out.append(f"its plant {plant!r} is not a plant of this structure")
    after = member.get("after")
    if after is not None:
        if not (after in known and known[after][0] == "living_members"):
            out.append(f"it grows on from {after!r}, which is not a living member of this structure")
        elif after == mid:
            out.append("it grows on from itself")
        elif known[after][1].get("plant") != plant:
            out.append(f"it grows on from {after}, a member of another plant")
        else:
            seen, at = {mid}, after
            while at in known and known[at][0] == "living_members" and at not in seen:
                seen.add(at)
                at = known[at][1].get("after")
            if at == mid:
                out.append("the members it grows on from come round to itself")
    if member.get("tie_every_m") is not None and not (_number(member["tie_every_m"]) and member["tie_every_m"] > 0):
        out.append("tie_every_m is how far apart it is tied, above nothing, or null")
    counts = member.get("counts")
    if counts is not None:
        if not isinstance(counts, dict) or not (_number(counts.get("diameter_mm")) and counts["diameter_mm"] > 0) or _standing_wrong(counts.get("standing")):
            out.append(f"counts is the thickness it must reach (diameter_mm), the phase by which (by) and a standing that says which of {STATUSES} holds and its source, or null")
        if isinstance(counts, dict) and counts.get("by") not in phase_years(s):
            out.append(f"counts by {counts.get('by')!r}, which is not a phase of this structure")
    return out


def run_ends(member: dict, length: float) -> tuple[float, float]:
    """Where a living member starts and ends along what it follows, null being the far end, each held on it."""
    start, end = (length if member.get(key) is None else min(max(member[key], 0.0), length) for key in ("from_m", "to_m"))
    return start, end


def _run_length(s: Structure, member: dict, filed: dict) -> float | None:
    """How far a living member runs, or nothing where where it runs does not hold together."""
    wrong, _, length = _run_faults(s, member, filed)
    if wrong:
        return None
    start, end = run_ends(member, length)
    return abs(end - start)


def _joins_faults(s: Structure, bond: dict, known: dict, filed: dict) -> list[str]:
    """What is wrong with the two ends of a bond, without its id."""
    joins = bond.get("joins")
    if not isinstance(joins, list) or len(joins) != 2 or not all(isinstance(end, dict) for end in joins):
        return ["a bond joins exactly two things, each a living member or a line, and how far along it (at_m)"]
    out, kinds = [], []
    for end in joins:
        at = end.get("at_m")
        if ("living" in end) == ("line" in end):
            out.append("each end of a bond is a living member or a line, not both or neither")
            kinds.append(None)
        elif "living" in end:
            kinds.append("living")
            name = end["living"]
            if not (isinstance(name, str) and name in known and known[name][0] == "living_members"):
                out.append(f"its end on {name!r} is not on a living member of this structure")
                continue
            run = _run_length(s, known[name][1], filed)
            if run is not None and not (_number(at) and -ON_LINE_M <= at <= run + ON_LINE_M):
                out.append(f"its end at {at!r} m is off {name}, which runs {run:.3f} m")
        else:
            kinds.append("line")
            name = end["line"]
            if not (isinstance(name, str) and name in filed):
                out.append(f"its end on {name!r} is not on a line of this structure")
                continue
            length = filed[name].path.length
            if not (_number(at) and -ON_LINE_M <= at <= length + ON_LINE_M):
                out.append(f"its end at {at!r} m is off {name}, which is {length:.3f} m long")
    if kinds == ["line", "line"]:
        out.append("joins two lines: a bond has a living member at one end at least")
    if kinds == ["living", "living"] and joins[0]["living"] == joins[1]["living"]:
        out.append(f"joins {joins[0]['living']} to itself")
    return out


def _bond_faults(s: Structure, bond: dict, known: dict, filed: dict) -> list[str]:
    """What is wrong with one bond, each fault in words without its id."""
    out = _joins_faults(s, bond, known, filed)
    for key, words in (("how", HOWS), ("held_by", HELD_BY), ("bark", BARKS)):
        if bond.get(key) not in words:
            out.append(f"{key} {bond.get(key)!r} is not one of the plant library's words {words}")
    plan, years = bond.get("plan"), phase_years(s)
    if not isinstance(plan, list) or not plan or not all(isinstance(step, dict) for step in plan):
        return out + ["its plan is a list of steps, each a state and the phase it is reached by"]
    last_year, last_rung = None, -1
    for n, step in enumerate(plan):
        state, by = step.get("state"), step.get("by")
        if state not in PLAN_STATES:
            out.append(f"its plan's state {state!r} is not one of {PLAN_STATES}")
            continue
        if state == "tested":
            test = step.get("test")
            if not (isinstance(test, dict) and isinstance(test.get("what"), str) and test["what"].strip()):
                out.append(f"its plan has it tested by {by} and names no test: a tested step says what the test is to be (test: {{\"what\": ...}})")
        if by not in years:
            out.append(f"its plan has {state} by {by!r}, which is not a phase of this structure")
            continue
        if last_year is not None and years[by] < last_year:
            out.append(f"its plan's phases are out of order: {state} by {by} (year {years[by]}) after a step due by year {last_year}")
        rung = PLAN_STATES.index(state)
        if state == "parted" and n != len(plan) - 1:
            out.append("its plan goes on after parted")
        elif state != "parted" and rung <= last_rung:
            out.append(f"its plan goes back down, or stays on, the ladder {PLAN_STATES[:4]}: {state} after {PLAN_STATES[last_rung]}")
        last_year, last_rung = max(years[by], last_year if last_year is not None else years[by]), max(rung, last_rung)
    return out


def stock_diameter_mm(s: Structure, member: dict) -> float | None:
    """How thick a living member's plant is when it goes in, or nothing where its stock does not say."""
    plant = next((p for p in s.plants if isinstance(p, dict) and p.get("id") == member.get("plant")), None)
    stock = plant.get("stock") if plant else None
    d = stock.get("diameter_mm") if isinstance(stock, dict) else None
    return d if _number(d) and d > 0 else None


def _stem(s: Structure, member: dict):
    """A function from a distance along a living member and a thickness (mm) to its centre there and the way it runs, and how far it runs.

    Along a line the bark is held `gap_m` off the face it lies on, so a thicker stem's centre
    is further out from that face. Along a cable the stem's centre is the cable's. A distance
    along it is from where it starts, the way it grows, and so is the way it runs: against its
    line where its from_m is beyond its to_m.
    """
    filed = {m.id: as_filed(m) for m in s.lines if m.id == member.get("along")}
    wrong, kind, length = _run_faults(s, member, filed)
    if wrong:
        raise StructureError(f"{member.get('id')}: " + "; ".join(wrong))
    start, end = run_ends(member, length)
    run, grows = abs(end - start), (1.0 if end >= start else -1.0)
    if kind == "lines":
        m = filed[member["along"]]
        way, sign = SIDES[member["side"]]
        face = (m.depth if way == "depth" else m.width) / 2.0 + member["gap_m"]

        def at(a: float, diameter_mm: float):
            st = m.path.station_at(start + grows * min(max(a, 0.0), run))
            off = sign * (face + diameter_mm / 2000.0)
            tangent = st.tangent if grows > 0 else tuple(-c for c in st.tangent)
            return tuple(p + q * off for p, q in zip(st.point, st.depth_axis if way == "depth" else st.width_axis)), tangent

        return at, run
    cable = next(c for c in s.cables if isinstance(c, dict) and c.get("id") == member["along"])
    points = cable_points(s, cable, s.sample_spacing_m / 10.0)
    along = [0.0]
    for p, q in zip(points, points[1:]):
        along.append(along[-1] + math.dist(p, q))

    def at(a: float, diameter_mm: float):
        d = start + grows * min(max(a, 0.0), run)
        i = min(max(bisect.bisect_right(along, d) - 1, 0), len(points) - 2)
        f = (d - along[i]) / (along[i + 1] - along[i]) if along[i + 1] > along[i] else 0.0
        return tuple(p + (q - p) * f for p, q in zip(points[i], points[i + 1])), unit(tuple(grows * (q - p) for p, q in zip(points[i], points[i + 1])))

    return at, run


def stem_points(s: Structure, member: dict, diameter_mm: float | None = None, spacing: float | None = None) -> list:
    """Where a living member runs, start to end, at most `spacing` apart (the structure's own where none is given): each (distance along it, centre, the way it runs).

    For a stem `diameter_mm` thick: where none is given, the plant's stock, and where that has
    none, no thickness at all, which is the line its bark is tied along. Refused, in words, for
    a member whose run does not hold together.
    """
    at, run = _stem(s, member)
    d = (stock_diameter_mm(s, member) or 0.0) if diameter_mm is None else diameter_mm
    spacing = s.sample_spacing_m if spacing is None else spacing
    count = max(1, math.ceil(run / spacing * (1 - 1e-6)))
    return [(run * j / count, *at(run * j / count, d)) for j in range(count + 1)]


def _circle_radius(a, b, c) -> float:
    """The radius of the circle through three points: endless where they are in a line."""
    ab, ac = tuple(q - p for p, q in zip(a, b)), tuple(q - p for p, q in zip(a, c))
    twice_area = math.sqrt(sum(v * v for v in (ab[1] * ac[2] - ab[2] * ac[1], ab[2] * ac[0] - ab[0] * ac[2], ab[0] * ac[1] - ab[1] * ac[0])))
    return math.inf if twice_area < 1e-15 else math.dist(a, b) * math.dist(b, c) * math.dist(c, a) / (2.0 * twice_area)


def _bend_and_length(s: Structure, member: dict) -> tuple[float | None, float | None, float]:
    """The tightest bend on a living member's run (a radius, None where straight), where it is, and the stem's own length, at the stock's thickness."""
    points = stem_points(s, member, spacing=BEND_STEP_M)
    k = min(BEND_SPAN, (len(points) - 1) // 2)
    tightest, where = math.inf, None
    for i in range(k, len(points) - k) if k else ():
        r = _circle_radius(points[i - k][1], points[i][1], points[i + k][1])
        if r < tightest:
            tightest, where = r, points[i][0]
    length = sum(math.dist(p[1], q[1]) for p, q in zip(points, points[1:]))
    return (None, None, length) if tightest > STRAIGHT_M else (tightest, where, length)


def living_record(s: Structure, member: dict) -> dict:
    """One living member as structure.json holds it: what defines it, then its run worked out. One that does not hold together is written with nothing worked out."""
    try:
        points = stem_points(s, member)
        tightest, where, length = _bend_and_length(s, member)
    except StructureError:
        return {**member, **{key: None for key in LIVING_DERIVED}}
    return {
        **member,
        "points_m": [[round(c, 4) + 0.0 for c in p] for _, p, _ in points],
        "length_m": round(length, 4),
        "centre_at_mm": stock_diameter_mm(s, member),
        "tightest_bend_m": None if tightest is None else round(tightest, 3),
        "tightest_bend_at_m": None if where is None else round(where, 3),
    }


def off_section(point, st, line: Member) -> float:
    """How far a point is outside a timber's section at one of its stations: below nothing where it is inside."""
    u = tuple(p - q for p, q in zip(point, st.point))
    a = abs(sum(x * y for x, y in zip(u, st.width_axis))) - line.width / 2.0
    b = abs(sum(x * y for x, y in zip(u, st.depth_axis))) - line.depth / 2.0
    return max(a, b) if a <= 0 and b <= 0 else math.hypot(max(a, 0.0), max(b, 0.0))


def bond_ends(s: Structure, bond: dict) -> list:
    """Each end of a bond: its `point` (a stem's centre at its stock's thickness, a line's centre line), the way it runs there (`tangent`), and its `member` and `diameter_mm`, or its `line` and `station`."""
    known, filed = things(s), {m.id: as_filed(m) for m in s.lines}
    wrong = _joins_faults(s, bond, known, filed)
    if wrong:
        raise StructureError(f"{bond.get('id')}: " + "; ".join(wrong))
    out = []
    for end in bond["joins"]:
        if "living" in end:
            member = known[end["living"]][1]
            d = stock_diameter_mm(s, member)
            point, tangent = _stem(s, member)[0](end["at_m"], d or 0.0)
            out.append({"point": point, "tangent": tangent, "member": member, "diameter_mm": d})
        else:
            st = filed[end["line"]].path.station_at(end["at_m"])
            out.append({"point": st.point, "tangent": st.tangent, "line": filed[end["line"]], "station": st})
    return out


def bond_record(s: Structure, bond: dict) -> dict:
    """One bond as structure.json holds it: what defines it, then where its ends are, the gap between them as they go in, and the angle they cross at."""
    try:
        ends = bond_ends(s, bond)
    except StructureError:
        return {**bond, "ends_m": None, "gap_mm": None, "gap_unknown": "the bond does not hold together", "angle_deg": None}
    stems = [end for end in ends if "member" in end]
    bare = [end["member"].get("plant") for end in stems if end["diameter_mm"] is None]
    gap, unknown = None, None
    if bare:
        unknown = f"{' and '.join(dict.fromkeys(bare))} {'have' if len(set(bare)) > 1 else 'has'} no stock diameter, so the gap at the thickness they go in is not known"
    elif len(stems) == 2:
        gap = math.dist(ends[0]["point"], ends[1]["point"]) - (stems[0]["diameter_mm"] + stems[1]["diameter_mm"]) / 2000.0
    else:
        line = next(end for end in ends if "line" in end)
        gap = off_section(stems[0]["point"], line["station"], line["line"]) - stems[0]["diameter_mm"] / 2000.0
    cos = abs(sum(a * b for a, b in zip(ends[0]["tangent"], ends[1]["tangent"])))
    return {
        **bond,
        "ends_m": [[round(c, 4) + 0.0 for c in end["point"]] for end in ends],
        "gap_mm": None if gap is None else round(gap * 1000.0, 1) + 0.0,
        "gap_unknown": unknown,
        "angle_deg": round(math.degrees(math.acos(min(1.0, cos))), 2) + 0.0,
    }


PASS_KEYS = ("id", "joins", "why")


def pass_faults(passing: dict, filed: dict) -> list[str]:
    """What does not hold together in a stated pass (two timbers that pass each other on purpose, not joined): its two ends, as a meeting's, each on its line; its why, words."""
    joins = passing.get("joins")
    if not isinstance(joins, list) or len(joins) != 2 or not all(isinstance(end, dict) for end in joins):
        return ["a pass names exactly two places, each {\"line\": ..., \"at_m\": ...}"]
    out = []
    for end in joins:
        line, at = end.get("line"), end.get("at_m")
        if line not in filed:
            out.append(f"passes {line!r}, which is not a line of this structure")
        elif not _number(at):
            out.append(f"its place on {line} says no distance along it (at_m)")
        elif not -ON_LINE_M <= at <= filed[line].path.length + ON_LINE_M:
            out.append(f"its place at {at:g} m is off {line}, which runs {filed[line].path.length:.3f} m")
    if not out and joins[0]["line"] == joins[1]["line"]:
        out.append(f"both its places are on {joins[0]['line']}: a pass is of two timbers")
    if passing.get("why") is not None and not isinstance(passing["why"], str):
        out.append("its why is words, or left out")
    return out


def meeting_faults(meeting: dict, filed: dict) -> list[str]:
    """What does not hold together in a stated meeting. Two timbers stated to meet that are far apart are not a fault here: the meetings check says so."""
    out = []
    joins = meeting.get("joins")
    if not isinstance(joins, list) or len(joins) != 2 or not all(isinstance(end, dict) for end in joins):
        return ["a meeting joins exactly two ends, each {\"line\": ..., \"at_m\": ...}"]
    for end in joins:
        line, at = end.get("line"), end.get("at_m")
        if line not in filed:
            out.append(f"meets {line!r}, which is not a line of this structure")
        elif not _number(at):
            out.append(f"its end on {line} says no distance along it (at_m)")
        elif not -ON_LINE_M <= at <= filed[line].path.length + ON_LINE_M:
            out.append(f"its end at {at:g} m is off {line}, which runs {filed[line].path.length:.3f} m")
    if not out and joins[0]["line"] == joins[1]["line"] and abs(joins[0]["at_m"] - joins[1]["at_m"]) <= ON_LINE_M:
        out.append(f"both its ends are at one place on {joins[0]['line']}")
    if meeting.get("what") not in MEETING_WHATS:
        out.append(f"what holds it is one of {', '.join(MEETING_WHATS)}, not {meeting.get('what')!r}")
    if meeting.get("over_m") is not None and not (_number(meeting["over_m"]) and meeting["over_m"] > 0):
        out.append("over_m is a length along each timber, or is left out")
    if meeting.get("made") is not None and meeting["made"] not in MEETING_MADE:
        out.append(f"where it is made is one of {', '.join(MEETING_MADE)}, or left out, not {meeting['made']!r}")
    if meeting.get("cut_share") is not None:  # a lap: the share of the pass cut out of the first timber named, the rest out of the second; never millimetres, since the pass changes when a line moves
        if meeting.get("what") != "lap":
            out.append("only a lap is cut: cut_share is for a lap")
        elif not (_number(meeting["cut_share"]) and 0.0 <= meeting["cut_share"] <= 1.0):
            out.append("cut_share is the share of the pass cut out of the first timber, from 0 to 1")
    if meeting.get("fit") is not None:
        if meeting.get("what") != "lap":
            out.append("only a lap has a notch to fit: fit is for a lap")
        elif meeting["fit"] not in MEETING_FITS:
            out.append(f"how a lap's notch fits is one of {', '.join(MEETING_FITS)}, or left out, not {meeting['fit']!r}")
    if meeting.get("with") is not None and not isinstance(meeting["with"], str):  # a bolt of the book of details, by its id: which ids it holds is the book's to say
        out.append("with is the id of a bolt in the book of details, or is left out")
    if meeting.get("count") is not None and (meeting.get("with") is None or not isinstance(meeting["count"], int) or isinstance(meeting["count"], bool) or meeting["count"] < 1):
        out.append("count is a whole number of the bolts given in with, one or more, or is left out")
    if meeting.get("holds") is not None and meeting["holds"] not in FOOT_HOLDS:  # how the joint holds, as a foot's detail says it: read by the standing sieve, which solves both where it is not stated
        out.append(f"holds is {' or '.join(FOOT_HOLDS)}, or is left out (not stated)")
    if meeting.get("why") is not None and not isinstance(meeting["why"], str):
        out.append("why is the reason for it, in words, or is left out")
    return out


def meeting_record(s: Structure, meeting: dict) -> dict:
    """One stated meeting as structure.json holds it: what defines it, then the two points on the centre curves, about how far apart the two timbers' faces are there, and the angle they meet at."""
    filed = {m.id: as_filed(m) for m in s.lines}
    if meeting_faults(meeting, filed):
        return {**meeting, "ends_m": None, "gap_mm": None, "gap_unknown": "the meeting does not hold together", "angle_deg": None}
    from . import meetings as M  # it reads this module, so it is asked here, when a meeting is written

    ends = [(end["line"], float(end["at_m"])) for end in meeting["joins"]]
    stations = [filed[line].path.station_at(at) for line, at in ends]
    gap, why = M._apart_at(s, ends)
    cos = abs(sum(a * b for a, b in zip(stations[0].tangent, stations[1].tangent)))
    return {
        **meeting,
        "ends_m": [[round(c, 4) + 0.0 for c in st.point] for st in stations],
        "gap_mm": None if gap is None else round(gap * 1000.0, 1) + 0.0,
        "gap_unknown": why,
        "angle_deg": round(math.degrees(math.acos(min(1.0, cos))), 2) + 0.0,
    }


def _colours_wrong(colours) -> bool:
    if not isinstance(colours, dict) or set(colours) - set(COLOURED) or not isinstance(colours.get("families", {}), dict):
        return True
    every = [c for key, c in colours.items() if key != "families"] + list(colours.get("families", {}).values())
    return not all(_point(c) and all(0.0 <= v <= 1.0 for v in c) for c in every)


def _solid_faults(solid) -> list[str]:
    if not isinstance(solid, dict) or solid.get("type") not in SOLIDS:
        return [f"a solid is one of {sorted(SOLIDS)}, not {solid.get('type') if isinstance(solid, dict) else solid!r}"]
    if not _point(solid.get("centre_m"), 2) or not all(_number(solid.get(key)) for key in SOLIDS["ring"][1:]):
        return [f"a ring has {', '.join(SOLIDS['ring'])}, its centre being (x, y)"]
    if not (0.0 <= solid["inner_m"] < solid["outer_m"] and solid["from_m"] < solid["to_m"]):
        return ["a ring's outer radius is past its inner one, and its top above its underside"]
    return []


COPY_WITHIN_M = 1e-3  # how far a point of a copy may be from where the first of its type has it
COPY_FACING = 1e-6  # and how far the cosine between two facings may be from one (about a twelfth of a degree)
COPY_STATIONS = 8  # a line is compared at this many equal steps along it


def _into(module: dict):
    """Two functions that bring a point, and a direction, into a module's own frame.

    A module stands in the structure as its own frame mirrored first (x for -x) where `mirrored`,
    then turned by `turn_deg` about the upright axis (anticlockwise seen from above), then moved
    to `origin_m`. This undoes those in turn.
    """
    origin, turn = module["origin_m"], math.radians(module.get("turn_deg", 0.0))
    cos, sin, flip = math.cos(turn), math.sin(turn), -1.0 if module.get("mirrored", False) else 1.0

    def way(v):
        return (flip * (cos * v[0] + sin * v[1]), -sin * v[0] + cos * v[1], v[2])

    def point(p):
        return way(tuple(a - b for a, b in zip(p, origin)))

    return point, way


def _makeup(module: dict, known: dict) -> list:
    """What a module is made of, each thing in the module's own frame, for telling whether another is a copy of it.

    Each thing is (its id, its kind, its sizes, its points, its facings, its end cuts). A line's
    points are along it, start to end, with the way its section faces at each.
    """
    point, way = _into(module)
    lift = module["origin_m"][2]
    out = []
    for member in module["members"]:
        if member not in known or known[member][0] == "modules":
            continue
        kind, thing = known[member]
        if kind == "lines":
            path = thing.path
            stations = [path.station_at(path.length * k / COPY_STATIONS) for k in range(COPY_STATIONS + 1)]
            cuts = tuple(None if cut is None else way(cut) for cut in (thing.start_cut, thing.end_cut))
            out.append((member, kind, (thing.width, thing.depth), [point(st.point) for st in stations], [way(st.depth_axis) for st in stations], cuts))
        elif kind == "places":
            solids = [solid for solid in thing.get("solids", []) if not _solid_faults(solid)]
            sizes = [thing["level_m"] - lift if _number(thing.get("level_m")) else 0.0]
            for solid in solids:  # heights are measured from where the module stands
                sizes += [solid["inner_m"], solid["outer_m"], solid["from_m"] - lift, solid["to_m"] - lift]
            out.append((member, f"places, {thing.get('word')}", tuple(sizes), [point((*solid["centre_m"], lift)) for solid in solids], [], ()))
        elif _point(thing.get("at_m")):  # a foot or a bed
            sizes = (thing.get("radius_m") or 0.0, thing.get("depth_m") or 0.0) if kind == "beds" else ()
            out.append((member, kind, sizes, [point(thing["at_m"])], [], ()))
    return out


def _out_of(module: dict):
    """Two functions that take a point, and a direction, from a module's own frame to where it stands: `_into` undone."""
    origin, turn = module["origin_m"], math.radians(module.get("turn_deg", 0.0))
    cos, sin, flip = math.cos(turn), math.sin(turn), -1.0 if module.get("mirrored", False) else 1.0

    def way(v):
        return (cos * flip * v[0] - sin * v[1], sin * flip * v[0] + cos * v[1], v[2])

    def point(p):
        return tuple(a + b for a, b in zip(way(p), origin))

    return point, way


def _like(a: tuple, b: tuple) -> int:
    """Whether two things of two modules, each in its own module's frame, are the same thing: 1, or -1 for a line drawn from its other end, or 0."""
    if a[1] != b[1] or len(a[2]) != len(b[2]) or len(a[3]) != len(b[3]) or not all(_number(v) for v in a[2] + b[2]):
        return 0
    if any(abs(x - y) > 1e-6 for x, y in zip(a[2], b[2])):
        return 0

    def plane(x, y) -> bool:  # two facings, or two cuts: one way or its opposite is the same face
        return (x is None) == (y is None) and (x is None or 1.0 - abs(sum(p * q for p, q in zip(x, y))) < COPY_FACING)

    for sense, points, facings, cuts in ((1, b[3], b[4], b[5]), (-1, b[3][::-1], b[4][::-1], b[5][::-1])):  # a line may be drawn from either end
        if all(math.dist(p, q) <= COPY_WITHIN_M for p, q in zip(a[3], points)) and all(plane(x, y) for x, y in zip(a[4], facings)) and all(plane(x, y) for x, y in zip(a[5], cuts)):
            return sense
    return 0


def _alike(a: tuple, b: tuple) -> bool:
    return _like(a, b) != 0


def copies(s: Structure) -> dict:
    """For each thing that has a copy in another module of its type: its copies, as (the other thing, 1 or -1).

    -1 is a line drawn from its other end. Things are paired as the structure stands, so this
    is asked of a structure whose modules are still copies of each other: a thing with no like
    in another module is left out.
    """
    known, by_type, out = things(s), {}, {}
    for module in s.modules:
        if isinstance(module.get("type"), str) and _point(module.get("origin_m")) and isinstance(module.get("members"), list):
            by_type.setdefault(module["type"], []).append(module)
    for group in by_type.values():
        made = [_makeup(module, known) for module in group]
        for i, first in enumerate(made):
            for j, other in enumerate(made):
                if i == j:
                    continue
                left = list(other)
                for thing in first:
                    found = next(((candidate, sense) for candidate in left for sense in (_like(thing, candidate),) if sense), None)
                    if found:
                        left.remove(found[0])
                        out.setdefault(thing[0], []).append((found[0][0], found[1]))
    return out


def home(s: Structure) -> dict:
    """The module each thing is in, by the thing's ID.

    A thing is in the modules that list it. A cable is also in the module of the line it is
    fixed to (a span: of both its lines, where they are in one), and a plant in its bed's,
    without either being listed.
    """
    out = {member: module for module in s.modules if isinstance(module.get("members"), list) for member in module["members"]}
    for cable in s.cables:
        if not isinstance(cable, dict) or not isinstance(cable.get("id"), str) or cable["id"] in out:
            continue
        lines = [cable.get("line")] if cable.get("kind") == "along" else [end.get("line") for end in cable.get("ends") or [] if isinstance(end, dict)]
        modules = [out.get(line) if isinstance(line, str) else None for line in lines]
        if modules and all(m is not None for m in modules) and len({m.get("id") for m in modules}) == 1:
            out[cable["id"]] = modules[0]
    for container in s.containers:  # hung on a line: in that line's module
        on = container.get("on") if isinstance(container, dict) else None
        if isinstance(container, dict) and isinstance(container.get("id"), str) and container["id"] not in out and isinstance(on, dict) and isinstance(on.get("line"), str) and on["line"] in out:
            out[container["id"]] = out[on["line"]]
    for route in s.routes:  # along lines of one module: in that module
        lines = [x.get("line") for x in route.get("along") or [] if isinstance(x, dict)] if isinstance(route, dict) else []
        modules = [out.get(line) if isinstance(line, str) else None for line in lines]
        if isinstance(route, dict) and isinstance(route.get("id"), str) and route["id"] not in out and modules and all(m is not None for m in modules) and len({m.get("id") for m in modules}) == 1:
            out[route["id"]] = modules[0]
    for plant in s.plants:
        if isinstance(plant, dict) and isinstance(plant.get("id"), str) and plant["id"] not in out and isinstance(plant.get("bed"), str) and plant["bed"] in out:
            out[plant["id"]] = out[plant["bed"]]
    return out


def _unlike(first: list, other: list) -> str:
    """Why `other` is not a copy of `first`, or nothing where it is: every thing of each has its like in the other."""
    count = Counter(thing[1] for thing in first), Counter(thing[1] for thing in other)
    if count[0] != count[1]:
        return f"{dict(count[1])} against {dict(count[0])}"
    left = list(first)
    for thing in other:
        like = next((candidate for candidate in left if _alike(candidate, thing)), None)
        if like is None:
            return f"{thing[0]} is like nothing there, once each is brought into its own module's frame"
        left.remove(like)
    return ""


def check(s: Structure) -> Structure:
    found = faults(s)
    if found:
        raise StructureError(f"{s.name}: " + "; ".join(found))
    return s


# --- the folder --------------------------------------------------------------------------


def _put_in_place(part: Path, target: Path, tries: int = 40) -> None:
    """Put a finished file where it goes, whole. On Windows this is refused for the instant someone else has the old file open, so it is tried again for up to a second."""
    for n in range(tries):
        try:
            os.replace(part, target)
            return
        except PermissionError:
            if n == tries - 1:
                raise
            time.sleep(0.025)


def write(s: Structure, folder, replace: bool = False, sound: bool = True) -> dict:
    """Write the structure as a folder and give back its structure.json.

    The folder's name is the structure's. A folder that is already there is left alone unless
    `replace` says it is a working copy, and only a working copy may be written unsound.
    """
    if sound or not replace:
        check(s)
    folder = Path(folder)
    if folder.name != s.name:
        raise StructureError(f"{s.name}: is written to a folder of its own name, not {folder.name!r}")
    if folder.exists() and any(folder.iterdir()) and not replace:
        raise StructureError(f"{s.name}: is already there. A frozen structure is never written over: a changed one is a new name")
    folder.mkdir(parents=True, exist_ok=True)
    timber = json.dumps(timber_record(s.lines, s.sample_spacing_m), separators=(",", ":")).encode("utf-8")
    record = {
        "schema": SCHEMA,
        "name": s.name,
        "units": "m",
        "axes": dict(AXES),
        "made": s.made,
        "standing": s.standing,
        **({"planted_on": s.planted_on} if s.planted_on is not None else {}),
        "timber": {"file": TIMBER_FILE, "lines": len(s.lines), "sample_spacing_m": s.sample_spacing_m, "sha256": hashlib.sha256(timber).hexdigest()},
        "site": s.site,
        **{kind: getattr(s, kind) for kind in KINDS if kind not in LATER_KINDS or getattr(s, kind)},
        "cables": [cable_record(s, cable) if isinstance(cable, dict) else cable for cable in s.cables],
        "dressing": s.dressing,
    }
    if s.line_phases:  # when a line is there, kept beside the timber so its file and hash are as they were
        record["lines"] = {line_id: {"phases": stay} for line_id, stay in s.line_phases.items()}
    kept = s.kept if isinstance(s.kept, dict) else {}
    here = {m.id for m in s.lines}
    for line_id, more in (kept.get("lines") or {}).items():  # a line's keys this reader has no field for, back where they were
        if line_id in here:
            entry = {k: v for k, v in more.items() if k != "phases" or line_id in s.line_phases}  # in the file's own order, its phases as they now are
            if line_id in s.line_phases:
                entry["phases"] = s.line_phases[line_id]
            record.setdefault("lines", {})[line_id] = entry
    for key, value in (kept.get("top") or {}).items():  # a kind this reader does not know yet: carried as it is
        record[key] = value
    order = kept.get("order") or []
    if order:  # each key where the file had it; a new one after
        record = {**{k: record[k] for k in order if k in record}, **{k: v for k, v in record.items() if k not in order}}
    if s.living_members:
        record["living_members"] = [living_record(s, member) if isinstance(member, dict) else member for member in s.living_members]
    if s.bonds:
        record["bonds"] = [bond_record(s, bond) if isinstance(bond, dict) else bond for bond in s.bonds]
    if s.meetings:
        record["meetings"] = [meeting_record(s, meeting) if isinstance(meeting, dict) else meeting for meeting in s.meetings]
    # Each file is written beside itself and then put in place whole, so that whoever is reading a
    # working copy while it is written sees the old file or the new one and never half of one.
    for name, content in ((TIMBER_FILE, timber), (STRUCTURE_FILE, (json.dumps(record, indent=1) + "\n").encode("utf-8"))):
        (folder / (name + ".part")).write_bytes(content)
        _put_in_place(folder / (name + ".part"), folder / name)
    return record


def read(folder, sound: bool = True) -> Structure:
    """The structure a folder holds, checked. With `sound` off a working copy is given back as it is: ask `faults` of it."""
    folder = Path(folder)
    if not (folder / STRUCTURE_FILE).exists():
        raise StructureError(f"{folder.name}: has no {STRUCTURE_FILE}. A snapshot's timber alone is read with read_timber")
    record = json.loads((folder / STRUCTURE_FILE).read_text(encoding="utf-8"))
    if record.get("schema") != SCHEMA or record.get("units") != "m" or record.get("axes") != AXES:
        raise StructureError(f"{folder.name}: is not a {SCHEMA} structure in metres with Z up and Y north")
    early = sorted(key for key in record if key in TO_COME)
    if early:
        raise StructureError(f"{folder.name}: holds {', '.join(early)}, which {SCHEMA} has no shape for yet")
    missing = [key for key in ("name", "standing", "timber", "site") if key not in record]
    if missing or not all(key in record["timber"] for key in ("sha256", "sample_spacing_m")):
        raise StructureError(f"{folder.name}: its {STRUCTURE_FILE} lacks {', '.join(missing) or 'the hash or the spacing of its timber'}")
    timber = (folder / TIMBER_FILE).read_bytes()
    if hashlib.sha256(timber).hexdigest() != record["timber"]["sha256"]:
        raise StructureError(f"{folder.name}: its {TIMBER_FILE} is not the one this structure was written with")
    lines, exact = lines_from(json.loads(timber.decode("utf-8")))
    if isinstance(record.get("cables"), list):  # in memory a cable holds only what defines it: its points are worked out from the lines
        record["cables"] = [{k: v for k, v in cable.items() if k not in CABLE_DERIVED} if isinstance(cable, dict) else cable for cable in record["cables"]]
    for kind, derived in (("living_members", LIVING_DERIVED), ("bonds", BOND_DERIVED), ("meetings", MEETING_DERIVED)):  # and so are a living member's run, a bond's ends and a meeting's
        if isinstance(record.get(kind), list):
            record[kind] = [{k: v for k, v in thing.items() if k not in derived} if isinstance(thing, dict) else thing for thing in record[kind]]
    s = Structure(
        name=record["name"],
        lines=lines,
        **{kind: record.get(kind, []) for kind in KINDS},
        site=record["site"],
        dressing=record.get("dressing", {}),
        standing=record["standing"],
        made=record.get("made", {}),
        planted_on=record.get("planted_on"),
        sample_spacing_m=record["timber"]["sample_spacing_m"],
        exact=exact,
        line_phases={k: (v["phases"] if isinstance(v, dict) and "phases" in v else v) for k, v in record["lines"].items() if not (isinstance(v, dict) and "phases" not in v and v)} if isinstance(record.get("lines"), dict) else record.get("lines", {}),  # a line's phases; its other keys are kept apart
        kept={"top": {k: v for k, v in record.items() if k not in READ_KEYS}, "order": list(record),
              "lines": {k: dict(v) for k, v in record["lines"].items() if isinstance(v, dict) and set(v) - {"phases"}} if isinstance(record.get("lines"), dict) else {}},
    )
    if folder.name != s.name:
        raise StructureError(f"{s.name}: is in a folder called {folder.name!r}")
    return check(s) if sound else s


FACE_WORDS = ("up", "down", "towards the middle", "away from the middle", "clockwise", "anticlockwise")  # the ways a face can look, in words; the last two round the middle, seen from above
FACE_TURNS_DEG = 30.0  # a face that turns more than this along its line is said to, with its words at each end


def middle_of(s: Structure, line_id: str) -> tuple:
    """The upright axis a line's faces are told against, as a point (x, y): its module's origin, or where the structure has no module for it, the middle of its feet (of its lines' ends where it has none)."""
    module = home(s).get(line_id)
    if module is not None and _point(module.get("origin_m")):
        return tuple(module["origin_m"][:2])
    points = [f["at_m"] for f in s.feet if isinstance(f, dict) and _point(f.get("at_m"))] or [a.co for m in s.lines for a in (m.path.anchors[0], m.path.anchors[-1])]
    return (sum(p[0] for p in points) / len(points), sum(p[1] for p in points) / len(points))


def _face_normals(st) -> dict:
    return {"width+": st.width_axis, "width-": tuple(-c for c in st.width_axis), "depth+": st.depth_axis, "depth-": tuple(-c for c in st.depth_axis)}


def _ways(point, middle, beside=None) -> dict:
    """The six ways of FACE_WORDS at a point, as unit directions; towards and round the middle are level. A point on the middle's axis is told as if it stood at `beside` (the line's middle)."""
    inward = (middle[0] - point[0], middle[1] - point[1], 0.0)
    size = math.hypot(inward[0], inward[1])
    if size < 1e-3 and beside is not None:
        inward = (middle[0] - beside[0], middle[1] - beside[1], 0.0)
        size = math.hypot(inward[0], inward[1])
    inward = (inward[0] / size, inward[1] / size, 0.0) if size > 1e-9 else (0.0, 0.0, 0.0)
    round_ = (inward[1], -inward[0], 0.0)  # anticlockwise seen from above, about the middle
    return {"up": (0.0, 0.0, 1.0), "down": (0.0, 0.0, -1.0), "towards the middle": inward, "away from the middle": tuple(-c for c in inward),
            "anticlockwise": round_, "clockwise": tuple(-c for c in round_)}


def _word_of(normal, ways) -> str:
    return max(FACE_WORDS, key=lambda w: sum(a * b for a, b in zip(normal, ways[w])))


COMPASS = ("north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west")
COMPASS_LEVEL = 0.5  # a face whose normal is more up than this (its sine) faces up or down, not a compass point. A choice of this tool


def north_deg(s: Structure) -> float:
    """Where true north lies, degrees clockwise from +Y seen from above: the site's, or 0 (+Y) where none is given."""
    north = s.site.get("north_deg") if isinstance(s.site, dict) else None
    return float(north) if _number(north) else 0.0


def bearing_of(s: Structure, way) -> float | None:
    """A direction's compass bearing, degrees clockwise from true north seen from above; None where it is upright."""
    if math.hypot(way[0], way[1]) < 1e-9:
        return None
    return (math.degrees(math.atan2(way[0], way[1])) - north_deg(s)) % 360.0


def compass_of(s: Structure, normal) -> str:
    """The compass point a face looks towards (one of COMPASS), or up or down where it looks more up or down than level."""
    size = math.sqrt(sum(c * c for c in normal)) or 1.0
    if normal[2] / size > COMPASS_LEVEL:
        return "up"
    if normal[2] / size < -COMPASS_LEVEL:
        return "down"
    return COMPASS[int(((bearing_of(s, normal) or 0.0) + 22.5) // 45.0) % 8]


def faces(s: Structure, line, at_m: float | None = None) -> dict:
    """A line's four faces in words, at `at_m` along it (its middle where not said), from the frame its solid is drawn with.

    Gives back:
        at_m     where it was told
        faces    for each of width+, width-, depth+, depth-: the way its outward normal points
                 (`normal`) and the word of FACE_WORDS it most nearly is (`word`)
        up, down, towards the middle, away from the middle
                 which face most nearly looks that way
        turns    each face that turns more than FACE_TURNS_DEG from one end of the line to the
                 other: how far (`deg`) and its word at the start and at the end
    Towards the middle is towards the upright axis through the line's module's origin
    (`middle_of`). A face that is upright on a line that is level has no towards: its word
    is then up or down.
    """
    line = next(m for m in s.lines if m.id == line) if isinstance(line, str) else line
    m = as_filed(line)
    middle = middle_of(s, m.id)
    at = m.path.length / 2.0 if at_m is None else min(max(float(at_m), 0.0), m.path.length)

    centre = m.path.station_at(m.path.length / 2.0).point

    def told(st) -> dict:
        ways = _ways(st.point, middle, centre)
        return {face: {"normal": [round(c, 4) + 0.0 for c in normal], "word": _word_of(normal, ways), "compass": compass_of(s, normal)} for face, normal in _face_normals(st).items()}

    here = m.path.station_at(at)
    said = told(here)
    out = {"line": m.id, "at_m": round(at, 4), "faces": said}
    ways = _ways(here.point, middle, centre)
    for word in FACE_WORDS[:4]:
        out[word] = max(said, key=lambda face: sum(a * b for a, b in zip(said[face]["normal"], ways[word])))
    start, end = (told(m.path.station_at(x)) for x in (0.0, m.path.length))
    out["turns"] = {}
    for face in said:
        cos = sum(a * b for a, b in zip(start[face]["normal"], end[face]["normal"])) / max(1e-12, math.hypot(*start[face]["normal"]) * math.hypot(*end[face]["normal"]))
        deg = math.degrees(math.acos(max(-1.0, min(1.0, cos))))
        if deg > FACE_TURNS_DEG:
            out["turns"][face] = {"deg": round(deg, 1), "start": start[face]["word"], "end": end[face]["word"], "start_compass": start[face]["compass"], "end_compass": end[face]["compass"]}
    return out


def face_named(s: Structure, line_id: str, word: str, from_m: float | None = None, to_m: float | None = None) -> str | None:
    """The face (width+, width-, depth+, depth-) that looks the way a word says, at the middle of a run along the line; None where the word is not one of them.

    Takes up, down, towards-middle (towards, in), away (away-from-middle, out), clockwise and anticlockwise.
    """
    words = {"up": "up", "down": "down", "towards-middle": "towards the middle", "towards": "towards the middle", "in": "towards the middle", "inward": "towards the middle",
             "away": "away from the middle", "away-from-middle": "away from the middle", "out": "away from the middle", "outward": "away from the middle",
             "clockwise": "clockwise", "anticlockwise": "anticlockwise"}
    key = words.get(str(word).strip().lower().replace(" ", "-").replace("towards-the-middle", "towards-middle").replace("away-from-the-middle", "away-from-middle"))
    compass = str(word).strip().lower() if str(word).strip().lower() in COMPASS[::2] else None
    if key is None and compass is None:
        return None
    line = next(m for m in s.lines if m.id == line_id)
    length = as_filed(line).path.length
    start = 0.0 if from_m is None else float(from_m)
    end = length if to_m is None else float(to_m)
    told = faces(s, line, (start + end) / 2.0)
    if compass is not None:  # within 45 degrees of the compass point, or none: "" then, for the caller to say where each faces
        want = COMPASS.index(compass) * 45.0
        best = None
        for face, said in told["faces"].items():
            bearing = bearing_of(s, said["normal"])
            if bearing is None or abs(said["normal"][2]) > COMPASS_LEVEL:  # a face said up or down is not taken by a compass word
                continue
            off = abs((bearing - want + 180.0) % 360.0 - 180.0)
            if off <= 45.0 and (best is None or off < best[0]):
                best = (off, face)
        return best[1] if best else ""
    if key in told:
        return told[key]
    ways = _ways(as_filed(line).path.station_at((start + end) / 2.0).point, middle_of(s, line_id), as_filed(line).path.station_at(length / 2.0).point)
    return max(told["faces"], key=lambda face: sum(a * b for a, b in zip(told["faces"][face]["normal"], ways[key])))


PLACE_KEYS = ("id", "at", "size", "turned", "headroom_m", "note")


def _place_box_faults(place: dict) -> list:
    out = []
    at, size = place.get("at"), place.get("size")
    if not (isinstance(at, list) and len(at) == 2 and all(_number(v) for v in at)):
        out.append("a place is at x,y on the ground (at)")
    if not (isinstance(size, list) and len(size) == 2 and all(_number(v) and v > 0 for v in size)):
        out.append("a place has a size, its width and depth in metres, each above nothing")
    if place.get("turned") is not None and not _number(place["turned"]):
        out.append("turned is degrees, anticlockwise from above")
    if place.get("headroom_m") is not None and not (_number(place["headroom_m"]) and place["headroom_m"] > 0):
        out.append("headroom_m is a height above the ground, or left out")
    if place.get("note") is not None and not isinstance(place["note"], str):
        out.append("its note is words")
    return out  # a key it has no field for is kept as it is, and said (unread) by the table


PLACE_HEADROOM_M = 2.2  # the headroom of a place that says none. A choice of this tool, not a rule
BLOCK_KEYS = ("id", "at", "size", "turned", "height_m", "base_m", "note", "fixing")
BLOCK_FIXINGS = ("none",)  # a block's "fixing": "none" where nothing of ours may be fixed to it (never tied to, never counted as holding anything); left out, nothing is said
WANT_KEYS = ("id", "what", "of", "by", "least", "most", "note", "as", "opening_m", "months")  # what each means, and whether it holds together, is bower/wants.py's to say


TIE_KEYS = ("id", "line", "at_m", "to", "point", "holds", "why", "with")  # with: the anchor that fixes it, an id of the book of details (pieces.tie_fixing reads it)


def tie_faults(tie, filed: dict, blocks: set) -> list:
    """What does not hold together in a tie: a line of the structure and a station on it, a block it is held to, the point on the block, how it holds, and why, each in words."""
    if not isinstance(tie, dict):
        return ["a tie is a line held to a block: id, line, at_m, to, point, holds"]
    out = []
    line, at = tie.get("line"), tie.get("at_m")
    if line not in filed:
        out.append(f"its line {line!r} is not a line of this structure")
    elif not (_number(at) and -ON_LINE_M <= at <= filed[line].path.length + ON_LINE_M):
        out.append(f"at_m {at!r} is not on {line}, which is {filed[line].path.length:.3f} m long")
    if tie.get("to") not in blocks:
        out.append(f"it is held to {tie.get('to')!r}, which is not a block of this structure")
    if not _point(tie.get("point")):
        out.append("point is where on the block it is held, as x, y, z in metres")
    if tie.get("holds") not in FOOT_HOLDS:
        out.append(f"holds is one of {FOOT_HOLDS}")
    if tie.get("why") is not None and not isinstance(tie.get("why"), str):
        out.append("why is words, or is left out")
    if tie.get("with") is not None and not (isinstance(tie.get("with"), str) and tie["with"].strip()):
        out.append("with is the id of the anchor that fixes it, or is left out")
    out += [f"holds {key!r}, which a tie does not" for key in tie if key not in TIE_KEYS]
    return out


CONTAINER_KEYS = ("id", "on", "volume_l", "size_mm", "from", "until", "until_bond", "why")  # what waters it is a route's serves: said in one place
ROUTE_KEYS = ("id", "what", "from", "along", "serves", "diameter_mm")
STRETCH_KEYS = ("line", "from_m", "to_m", "as", "face")
ROUTE_WHAT = ("water", "nutrient", "sensor", "power")  # what a route carries
ROUTE_AS = ("channel", "bore", "clipped")  # a groove in a face, a hole along the middle, or fixed on a face
ROUTE_FOLLOWS_M = 0.3  # how far the end of one stretch of a route may be from the start of the next and still follow on. A choice of this tool


def container_faults(s, container, known: dict, filed: dict, blocks: set) -> list:
    """What does not hold together in a container: where it hangs (a station on a face of a line, or a point on a block), its soil, when it is there and when it comes off, and what waters it, each in words."""
    if not isinstance(container, dict):
        return ["a container is soil hung above the ground: id, on, volume_l"]
    out = []
    on = container.get("on")
    if isinstance(on, dict) and "line" in on:
        line, at = on.get("line"), on.get("at_m")
        if line not in filed:
            out.append(f"it hangs on {line!r}, which is not a line of this structure")
        elif not (_number(at) and -ON_LINE_M <= at <= filed[line].path.length + ON_LINE_M):
            out.append(f"at_m {at!r} is not on {line}, which is {filed[line].path.length:.3f} m long")
        if on.get("side") is not None and on["side"] not in SIDES:
            out.append(f"its side is one of {', '.join(SIDES)}, or left out")
        out += [f"on holds {key!r}, which a container hung on a line does not" for key in on if key not in ("line", "at_m", "side")]
    elif isinstance(on, dict) and "block" in on:
        if on.get("block") not in blocks:
            out.append(f"it hangs on {on.get('block')!r}, which is not a block of this structure")
        if not _point(on.get("point")):
            out.append("point is where on the block it hangs, as x, y, z in metres")
        out += [f"on holds {key!r}, which a container hung on a block does not" for key in on if key not in ("block", "point")]
    else:
        out.append('on is where it hangs: {"line", "at_m", "side"} or {"block", "point"}')
    if not (_number(container.get("volume_l")) and container["volume_l"] > 0):
        out.append("volume_l is how much soil it holds, in litres")
    if container.get("size_mm") is not None and not (_point(container["size_mm"]) and all(v > 0 for v in container["size_mm"])):
        out.append("size_mm is its width, depth and height in millimetres, or left out")
    years = phase_years(s)
    for key in ("from", "until"):
        if container.get(key) is not None and container[key] not in years:
            out.append(f"{key} {container[key]!r} is not a phase of this structure")
    if container.get("from") in years and container.get("until") in years and years[container["until"]] <= years[container["from"]]:
        out.append(f"it comes off ({container['until']}) no later than it goes up ({container['from']})")
    if container.get("until_bond") is not None and known.get(container["until_bond"], ("",))[0] != "bonds":
        out.append(f"until_bond {container['until_bond']!r} is not a bond of this structure")
    if container.get("why") is not None and not isinstance(container["why"], str):
        out.append("why is words, or is left out")
    out += [f"holds {key!r}, which a container does not" for key in container if key not in CONTAINER_KEYS]
    return out


def route_faults(route, known: dict, filed: dict) -> list:
    """What does not hold together in a route: what it carries, its stretches along the lines (each following on from the last), what it serves, each in words."""
    if not isinstance(route, dict):
        return ["a route is a conduit along the members: id, what, along, serves"]
    out = []
    if route.get("what") not in ROUTE_WHAT:
        out.append(f"what it carries is one of {', '.join(ROUTE_WHAT)}")
    if route.get("from") is not None and not _point(route["from"]):
        out.append("from is where it comes from, as x, y, z in metres, or left out")
    along = route.get("along")
    if not isinstance(along, list) or not along:
        out.append('along is its stretches, at least one: {"line", "from_m", "to_m", "as", "face"}')
        along = []
    ends = []
    for n, stretch in enumerate(along, 1):
        if not isinstance(stretch, dict):
            out.append(f"stretch {n} is not a stretch along a line")
            ends.append(None)
            continue
        line = stretch.get("line")
        if line not in filed:
            out.append(f"stretch {n} runs along {line!r}, which is not a line of this structure")
            ends.append(None)
            continue
        length = filed[line].path.length
        for key in ("from_m", "to_m"):
            if not (_number(stretch.get(key)) and -ON_LINE_M <= stretch[key] <= length + ON_LINE_M):
                out.append(f"stretch {n}: {key} {stretch.get(key)!r} is not on {line}, which is {length:.3f} m long")
        if stretch.get("as") not in ROUTE_AS:
            out.append(f"stretch {n}: as is one of {', '.join(ROUTE_AS)}")
        if stretch.get("as") in ("channel", "clipped") and stretch.get("face") not in SIDES:
            out.append(f"stretch {n}: a {stretch.get('as')} is on a face, one of {', '.join(SIDES)}")
        if stretch.get("as") == "bore" and stretch.get("face") is not None:
            out.append(f"stretch {n}: a bore runs along the middle, on no face")
        out += [f"stretch {n} holds {key!r}, which a stretch does not" for key in stretch if key not in STRETCH_KEYS]
        ok = all(_number(stretch.get(k)) and -ON_LINE_M <= stretch[k] <= length + ON_LINE_M for k in ("from_m", "to_m"))
        ends.append((filed[line].path.station_at(min(max(stretch["from_m"], 0.0), length)).point, filed[line].path.station_at(min(max(stretch["to_m"], 0.0), length)).point) if ok else None)
    for n in range(1, len(ends)):
        if ends[n - 1] is not None and ends[n] is not None:
            gap = math.dist(ends[n - 1][1], ends[n][0])
            if gap > ROUTE_FOLLOWS_M:
                a, b = along[n - 1], along[n]
                out.append(f"it jumps {gap:.2f} m from {a['line']} at {a['to_m']:.2f} m to {b['line']} at {b['from_m']:.2f} m: one stretch follows on from the last within {ROUTE_FOLLOWS_M} m (this tool's own figure)")
    serves = route.get("serves")
    if not isinstance(serves, list):
        out.append("serves names the containers, beds or sensors it serves")
    else:
        out += [f"it serves {x!r}, which is not a container, a bed or a sensor of this structure" for x in serves if known.get(x, ("",))[0] not in ("containers", "beds", "sensors")]
    if route.get("diameter_mm") is not None and not (_number(route["diameter_mm"]) and route["diameter_mm"] > 0):
        out.append("diameter_mm is its diameter in millimetres, or left out")
    out += [f"holds {key!r}, which a route does not" for key in route if key not in ROUTE_KEYS]
    return out


def _block_faults(block: dict) -> list:
    out = [fault.replace("a place", "a block") for fault in _place_box_faults({k: v for k, v in block.items() if k not in ("height_m", "base_m")})]
    if not (_number(block.get("height_m")) and block["height_m"] > 0):
        out.append("a block has a height above the ground (height_m)")
    if block.get("base_m") is not None and not (_number(block["base_m"]) and (not _number(block.get("height_m")) or block["base_m"] < block["height_m"])):
        out.append("base_m is the height its underside stands at, below its top, or left out")
    if block.get("fixing") is not None and block["fixing"] not in BLOCK_FIXINGS:
        out.append(f"fixing is {' or '.join(repr(f) for f in BLOCK_FIXINGS)} (nothing of ours may be fixed to it), or left out, not {block['fixing']!r}")
    return out


def block_box(s: Structure, block: dict) -> list:
    """A block's eight corners, [x, y, z]: the four at its base (`base_m` above the ground) first, anticlockwise from above, then the four at `height_m`."""
    level = s.site.get("ground", {}).get("level_m", 0.0) if isinstance(s.site, dict) else 0.0
    (x, y), (w, d) = block["at"], block["size"]
    turn = math.radians(block.get("turned") or 0.0)
    c, si = math.cos(turn), math.sin(turn)
    low, top = level + float(block.get("base_m") or 0.0), level + float(block["height_m"])
    ground = [(x + c * u - si * v, y + si * u + c * v) for u, v in ((-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2))]
    return [[round(px, 6), round(py, 6), low] for px, py in ground] + [[round(px, 6), round(py, 6), top] for px, py in ground]


def place_box(s: Structure, place: dict) -> list:
    """A place's eight corners, [x, y, z], from the ground up to its headroom: the four on the ground first, anticlockwise from above, then the four above them. Only for a place given as a box (at, size)."""
    level = s.site.get("ground", {}).get("level_m", 0.0) if isinstance(s.site, dict) else 0.0
    (x, y), (w, d) = place["at"], place["size"]
    turn = math.radians(place.get("turned") or 0.0)
    c, si = math.cos(turn), math.sin(turn)
    top = level + (place.get("headroom_m") or PLACE_HEADROOM_M)
    ground = [(x + c * u - si * v, y + si * u + c * v) for u, v in ((-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2))]
    return [[round(px, 6), round(py, 6), level] for px, py in ground] + [[round(px, 6), round(py, 6), top] for px, py in ground]


def summary(s: Structure) -> dict:
    """What a structure holds, counted."""
    points = [a.co for m in s.lines for a in m.path.anchors]
    return {
        "name": s.name,
        "lines": len(s.lines),
        "lines_by_family": dict(sorted(Counter(m.family for m in s.lines).items())),
        "timber_length_m": round(sum(m.path.length for m in s.lines), 1),
        "timber_m3": round(sum(m.width * m.depth * m.path.length for m in s.lines), 3),
        **{kind: len(getattr(s, kind)) for kind in KINDS},
        "modules_by_type": dict(sorted(Counter(m["type"] for m in s.modules).items())),
        "bounds_m": {"min": [round(min(p[k] for p in points), 2) for k in range(3)], "max": [round(max(p[k] for p in points), 2) for k in range(3)]},
        "standing": s.standing,
        "timber_exact": s.exact,
    }


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("python -m bower.structure <folder>")
    try:
        print(json.dumps(summary(read(sys.argv[1])), indent=1))
    except StructureError as error:
        sys.exit(str(error))
