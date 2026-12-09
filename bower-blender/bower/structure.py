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
    feet       where a line meets the ground: which line, which end, where. `detail` is what
               holds it there, and is null until something is drawn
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
               the timber itself
    modules    a named set of things that repeats, or travels as one piece. Modules of one
               `type` are copies of each other: each says where it stands (`origin_m`), how far
               it is turned about the upright axis (`turn_deg`, anticlockwise seen from above)
               and whether it is `mirrored`, and a structure is refused where two of one type,
               each brought into its own frame, are not the same things to within a millimetre
    views      the cameras a design is judged from, with a season and a year where one is meant
    site       latitude, ground, soil, what stands nearby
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
KINDS = ("places", "feet", "beds", "cables", "plants", "modules", "views")  # each a list of things with IDs
TO_COME = ("meetings", "features", "living_members", "bonds", "containers", "routes", "sensors", "temporaries", "phases")
STATUSES = ("measured", "book", "given", "guess")
CABLE_KINDS = ("along", "span")
SIDES = {"depth+": ("depth", 1.0), "depth-": ("depth", -1.0), "width+": ("width", 1.0), "width-": ("width", -1.0)}  # which face a cable stands off
SURFACES = ("smooth", "textured")
CABLE_DERIVED = ("points_m", "length_m")  # written for a reader with no curves, never read back
ON_LINE_M = 1e-3  # how far past either end of its line a cable's distances may be and still be on it
# A ring is an upright ring-shaped block: about the upright line through `centre_m` (x, y), from radius `inner_m`
# (0 for a disc) to `outer_m`, from height `from_m` up to `to_m`. A solid may also say which `part` of its place it is.
SOLIDS = {"ring": ("centre_m", "inner_m", "outer_m", "from_m", "to_m")}
COLOURED = ("ground", "figure", "places", "beds", "families")  # what a dressing may give a flat colour to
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
    site: dict = field(default_factory=_site)
    dressing: dict = field(default_factory=dict)
    standing: dict = field(default_factory=lambda: {"status": "guess", "source": "not said"})
    made: dict = field(default_factory=dict)  # by what, when, from what: words, kept as given
    sample_spacing_m: float = 0.1  # how far apart the sampled points of each line are written
    exact: bool = True  # False where the timber was read from a file that does not say how each anchor's section faces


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


def things(s: Structure) -> dict:
    """Every thing in the structure by ID, as (kind, thing). A line's thing is its member."""
    out = {m.id: ("lines", m) for m in s.lines}
    for kind in KINDS:
        for thing in getattr(s, kind):
            if isinstance(thing, dict) and isinstance(thing.get("id"), str):
                out.setdefault(thing["id"], (kind, thing))
    return out


def faults(s: Structure) -> list[str]:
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

    for place in s.places:
        pid = place.get("id")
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

    for plant in s.plants:
        pid = plant.get("id")
        if not isinstance(plant.get("taxon"), str) or not plant["taxon"]:
            out.append(f"{pid}: a plant has a taxon, the plant library's id for it")
        if not named(plant.get("bed"), "beds"):
            out.append(f"{pid}: its bed {plant.get('bed')!r} is not a bed of this structure")
        climbs = plant.get("climbs")
        if not isinstance(climbs, list) or not climbs:
            out.append(f"{pid}: a plant is given at least one thing to climb (climbs), a cable or a line")
        else:
            out += [f"{pid}: climbs {step!r}, which is not a cable or a line of this structure" for step in climbs if not (isinstance(step, str) and named(step, "cables", "lines"))]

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

    if s.dressing:
        figure = s.dressing.get("scale_figure", {})
        if not (_number(s.dressing.get("ground_radius_m")) and s.dressing["ground_radius_m"] > 0 and _point(figure.get("position_m"), 2) and _number(figure.get("height_m")) and figure["height_m"] > 0):
            out.append("dressing: is a ground_radius_m and a scale_figure with its position_m (x, y) and height_m, or is left out")
        if _colours_wrong(s.dressing.get("colours", {})):
            out.append(f"dressing: colours are red, green and blue from 0 to 1, for any of {', '.join(COLOURED)}, families being one for each family of line")

    if s.standing.get("status") not in STATUSES or not isinstance(s.standing.get("source"), str):
        out.append(f"standing: says which of {STATUSES} holds for what does not say, and the source")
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
        "timber": {"file": TIMBER_FILE, "lines": len(s.lines), "sample_spacing_m": s.sample_spacing_m, "sha256": hashlib.sha256(timber).hexdigest()},
        "site": s.site,
        **{kind: getattr(s, kind) for kind in KINDS},
        "cables": [cable_record(s, cable) if isinstance(cable, dict) else cable for cable in s.cables],
        "dressing": s.dressing,
    }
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
    s = Structure(
        name=record["name"],
        lines=lines,
        **{kind: record.get(kind, []) for kind in KINDS},
        site=record["site"],
        dressing=record.get("dressing", {}),
        standing=record["standing"],
        made=record.get("made", {}),
        sample_spacing_m=record["timber"]["sample_spacing_m"],
        exact=exact,
    )
    if folder.name != s.name:
        raise StructureError(f"{s.name}: is in a folder called {folder.name!r}")
    return check(s) if sound else s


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
