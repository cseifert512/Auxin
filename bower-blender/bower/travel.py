"""Can each module travel? Made in a workshop, taken to site on a lorry: what that takes, module by module.

The unit of travel is a module: all its lines' solids, each line its rectangular section swept
along its curve and turned as its facing says (the solids bower/meetings.py measures). Where a
structure has no modules the whole of it is one unit, and the note says so; lines in no module
of a structure that has modules travel together as one more unit.

For each unit:

    box      the smallest box found that it fits in, turned any way it could be laid on a lorry
             (a module standing six metres tall travels lying down). The search turns it through
             many ways up, and for each finds the box flat against an edge of its outline seen
             from above; it is a search, not a proof that nothing smaller exists. Each line is
             sampled every SAMPLE_M along its length, so a bend bulging between two samples is
             missed by a few millimetres at most
    way up   which way it travels: as it stands, on its side (and which side up), or tilted;
             and which lines it rests on
    weight   its timber's volume (each line's section times its length, laps not taken off)
             times the density in the book

What travels as one piece is only what the structure says is held together: lines joined by a
stated meeting (bower/structure.py `meetings`: a lap or splice stays shut on the road; a bolted or
bound one holds too, unless opened for travel). Timbers found to touch, cross or run together, or
drawn to one node at their ends, with nothing stated between them are not taken to be held, and
then the answer is unknown: the whole module is given only as a figure for someone who means to
assemble it in the workshop, and the largest timber loose beside it (curved timbers nest: how
many go to a load is not worked out). Otherwise each module is told as the pieces its stated
meetings make, shut; then, where one of those fits no lorry, with the bolted and bound ones
opened. `no` is kept for a single piece that fits nothing in the book.

`check(s, book)` sets each piece against book/travel.json:

    fits a standard lorry bed                       costs: one standard lorry, laid as said,
                                                    and how many to a load
    over the bed, within the largest load the book
    allows                                          costs: a wide, long or high load, and the
                                                    notice, escort or low-loader it needs
    over the largest load, or heavier than a lorry
    carries                                         no: which dimension is over and by how much,
                                                    and, where the structure states its meetings,
                                                    whether opening the bolted and bound ones
                                                    splits it into pieces that each fit
    no book, or a figure missing                    unknown

Never fine: travel on a real road with a real haulier is not this check's to promise. One note
for each type of module, naming the modules of that type that travel alike. Nothing is painted.

Pure Python (no bpy).

    python -m bower.travel <structure folder>     says how each module would travel
"""
from __future__ import annotations

import json
import math
import re
import sys
from dataclasses import replace
from pathlib import Path

from . import meetings
from . import notes as N
from . import structure
from .book import Book, BookError, read as read_book
from .structure import Structure, StructureError

CHECK = "make.travel"
ASKS = "Can each module travel to site on a lorry, and what does it take?"
BOOK_FILE = Path(__file__).resolve().parents[1] / "book" / "travel.json"
FIGURES = (
    "lorry.bed_length_m", "lorry.bed_width_m", "lorry.load_height_m", "lorry.payload_kg",
    "load.notice_width_m", "load.notice_length_m", "load.escort_width_m",
    "load.largest_width_m", "load.largest_length_m", "road.bridge_clearance_m", "lowloader.deck_height_m",
    "timber.density_kg_m3",
    "crane.lorry_lift_kg", "crane.lorry_reach_m", "crane.site_lift_kg", "crane.site_reach_m",
)
SAMPLE_M = 0.2  # how far apart each line's section is sampled for the box. A choice of this tool, not a measurement
UPS = 90  # how many ways up are tried before the best few are refined. A choice of this tool
ON_BED_M = 0.01  # a line this close to the bottom of the box is said to rest on the bed. A choice of this tool
ALIKE_M = 0.001  # two modules of one type whose boxes and timber agree to within this travel alike. A choice of this tool
MADE = ("shop", "site")  # where a stated meeting is made (structure.MEETING_MADE): in the shop it holds its two timbers together on the lorry, on site it does not
OPENED = ("bolted", "bound")  # stated meetings that can be undone for travel; a lap is glued and a splice made for good, so they stay together


BOOK_VARIABLE = "BOWER_TRAVEL_BOOK_DIR"  # where travel.json is read from instead of bower-blender/book, where it is set (tests point it at a book of their own, or at nothing)


def book_path() -> Path:
    """The one place that decides where the book of travel figures is read from: travel.json in the folder BOWER_TRAVEL_BOOK_DIR names, where it is set,
    else bower-blender/book/travel.json. The table, the maker and the lift all read the book through book() and so through here."""
    import os

    folder = os.environ.get(BOOK_VARIABLE)
    return Path(folder) / "travel.json" if folder else BOOK_FILE


def book_words() -> str:
    """Where the book was looked for, in words a designer reads (never an absolute path)."""
    import os

    return f"travel.json in the folder {BOOK_VARIABLE} names" if os.environ.get(BOOK_VARIABLE) else "bower-blender/book/travel.json"


def book(path=None) -> Book | None:
    """The book of travel figures (book_path(): book/travel.json, or the one in the folder BOWER_TRAVEL_BOOK_DIR names; or the one at `path`), or None where
    there is none. One that is there and faulty is refused, in words. With none, every figure of travel's is unknown, named: no figure has a default."""
    path = book_path() if path is None else Path(path)
    return read_book(path) if path.exists() else None


FIGURE_WORDS = {"lorry.bed_length_m": "a standard lorry bed's length", "lorry.bed_width_m": "a standard lorry bed's width", "lorry.load_height_m": "the height a load may stand on a lorry",
                "lorry.payload_kg": "what a lorry carries", "load.notice_width_m": "the width past which a load needs notice", "load.notice_length_m": "the length past which a load needs notice",
                "load.escort_width_m": "the width past which it needs an escort", "load.largest_width_m": "the widest load allowed", "load.largest_length_m": "the longest load allowed",
                "road.bridge_clearance_m": "the clearance under a bridge", "lowloader.deck_height_m": "a low-loader's deck height", "timber.density_kg_m3": "the timber's density",
                "crane.lorry_lift_kg": "what a lorry's crane lifts", "crane.lorry_reach_m": "how far a lorry's crane reaches", "crane.site_lift_kg": "what a site crane lifts", "crane.site_reach_m": "how far a site crane reaches"}


def unknown_figures(bk: Book | None) -> list:
    """The travel figures the book does not give (every one of them where there is no book): each one unknown, never a default."""
    return [f for f in FIGURES if bk is None or f not in bk]


# --- the solids ---------------------------------------------------------------------------


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _unit(a):
    n = math.sqrt(_dot(a, a))
    return (a[0] / n, a[1] / n, a[2] / n)


def _corners(line) -> list:
    """The corners of a line's section every SAMPLE_M along it, ends included."""
    hw, hd = line.width / 2.0, line.depth / 2.0
    out = []
    for st in line.path.stations(SAMPLE_M):
        for sw, sd in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
            out.append(tuple(p + sw * hw * w + sd * hd * d for p, w, d in zip(st.point, st.width_axis, st.depth_axis)))
    return out


def _sphere_ways(n: int, half: bool) -> list:
    """`n` ways spread evenly over the sphere (or the upper half of it)."""
    out, golden = [], math.pi * (3.0 - math.sqrt(5.0))
    for k in range(n):
        z = 1.0 - (k + 0.5) / n if half else 1.0 - 2.0 * (k + 0.5) / n
        r = math.sqrt(max(0.0, 1.0 - z * z))
        out.append((r * math.cos(golden * k), r * math.sin(golden * k), z))
    return out


_EXTREME_WAYS = _sphere_ways(120, False) + [(1.0, 0, 0), (-1.0, 0, 0), (0, 1.0, 0), (0, -1.0, 0), (0, 0, 1.0), (0, 0, -1.0)]


def _outermost(points: list) -> list:
    """The points that are furthest out in any of many ways: all that a box round them can rest on, very nearly."""
    keep = set()
    for u0, u1, u2 in _EXTREME_WAYS:  # the same sums as _dot, in the same order, so the same point wins: the first furthest
        dots = [p[0] * u0 + p[1] * u1 + p[2] * u2 for p in points]
        keep.add(dots.index(max(dots)))
    return [points[k] for k in sorted(keep)]


def _hull2(pts: list) -> list:
    """The outline round points in a plane (convex hull), anticlockwise."""
    pts = sorted(set(pts))
    if len(pts) <= 2:
        return pts

    def turn(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and turn(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and turn(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def _boxes_up(points: list, up) -> list:
    """For one way up: each box flat against an edge of the outline seen from above, as (length, width, height, length axis, width axis)."""
    WORK["ways"] += 1
    up = _unit(up)
    e1 = _unit(_cross(up, (1.0, 0.0, 0.0) if abs(up[0]) < 0.9 else (0.0, 1.0, 0.0)))
    e2 = _cross(up, e1)
    heights = [_dot(p, up) for p in points]
    height = max(heights) - min(heights)
    hull = _hull2([(_dot(p, e1), _dot(p, e2)) for p in points])
    out = []
    edges = list(zip(hull, hull[1:] + hull[:1])) or [((0.0, 0.0), (1.0, 0.0))]
    for a, b in edges:
        dx, dy = b[0] - a[0], b[1] - a[1]
        n = math.hypot(dx, dy)
        if n < 1e-12:
            continue
        cx, cy = dx / n, dy / n
        along = [x * cx + y * cy for x, y in hull]
        across = [-x * cy + y * cx for x, y in hull]
        la, lb = max(along) - min(along), max(across) - min(across)
        ax_a = tuple(cx * p + cy * q for p, q in zip(e1, e2))
        ax_b = tuple(-cy * p + cx * q for p, q in zip(e1, e2))
        out.append((la, lb, height, ax_a, ax_b) if la >= lb else (lb, la, height, ax_b, ax_a))
    return out


def _key(box, fig) -> tuple:
    """How good a way of laying it is: within a standard bed first (lowest, then least floor taken), then within the largest load (narrowest, shortest, lowest), then least over."""
    l, w, h = box[:3]
    if fig is None:
        return (0, l * w * h, h)
    if l <= fig["lorry.bed_length_m"] and w <= fig["lorry.bed_width_m"] and h <= fig["lorry.load_height_m"]:
        return (0, h, l * w)  # laid as low as it will go, as a haulier lays a load, then on the least floor
    if l <= fig["load.largest_length_m"] and w <= fig["load.largest_width_m"] and h <= fig["highest_load_m"]:
        return (1, w, l, h)
    return (2, max(l / fig["load.largest_length_m"], w / fig["load.largest_width_m"], h / fig["highest_load_m"]), w, l)


KEPT_FILE = "travel.kept.json"  # each best box worked out, kept in the working folder, keyed by a hash of everything it reads (the points, the book's figures, this file)
KEPT_SCHEMA = "bower.travel-kept/1"
_DISK = {}  # while check looks with a folder: what was kept, what this look uses, how many were worked out afresh
_CODE = []


def _code_hash() -> str:
    if not _CODE:
        import hashlib

        _CODE.append(hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    return _CODE[0]


def _kept_path(folder):
    try:
        here = Path(folder)
        return here / KEPT_FILE if here.is_dir() and (here / "structure.json").exists() else None
    except (TypeError, OSError):
        return None


def _read_kept(path) -> dict:
    if path is None or not path.exists():
        return {}
    try:
        out = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return out.get("boxes", {}) if isinstance(out, dict) and out.get("schema") == KEPT_SCHEMA else {}


def _write_kept(path, boxes: dict) -> None:
    import os

    part = path.with_name(path.name + ".part")
    try:
        part.write_text(json.dumps({"schema": KEPT_SCHEMA, "boxes": boxes}), encoding="utf-8")
        os.replace(part, path)
    except OSError:
        pass  # keeping is only for speed: a folder that cannot be written to is asked afresh each time


def _as_read(box: dict) -> dict:
    """A box as it comes back from disk, its three ways as tuples: a fresh box is given the same way, so the two are the same to the figure."""
    box = json.loads(json.dumps(box))
    return {**box, "up": tuple(box["up"]), "along": tuple(box["along"]), "across": tuple(box["across"])}


def best_box(points: list, fig=None) -> dict:
    """The best box found for a set of points, as the book would have it laid: {length_m, width_m, height_m, up, along, across}.
    While `check` looks with a working folder, each is kept there on disk by a hash of the points, the figures and this file, and never worked out twice."""
    if not _DISK:
        return _best_box(points, fig)
    import hashlib

    key = hashlib.sha256(repr((_code_hash(), [tuple(p) for p in points], sorted((fig or {}).items()))).encode("utf-8")).hexdigest()
    box = _DISK["was"].get(key)
    if box is None:
        box = json.loads(json.dumps(_best_box(points, fig)))
        _DISK["asked"] += 1
    _DISK["used"][key] = box
    return _as_read(box)


WORK = {"boxes": 0, "ways": 0}  # how much work best_box has done in this process: boxes worked out afresh, ways up laid. Read by the tests, which count work, never time


def _best_box(points: list, fig=None) -> dict:
    WORK["boxes"] += 1
    pts = _outermost(points)
    tried = []
    for up in _sphere_ways(UPS, True) + [(0.0, 0.0, 1.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)]:
        for box in _boxes_up(pts, up):
            tried.append((_key(box, fig), box, up))
    tried.sort(key=lambda t: t[0])
    best = tried[0]
    for _, _, start in tried[:3]:  # the best few ways up, turned a little at a time while that does better
        up, step = start, math.radians(6.0)
        while step > math.radians(0.2):
            better = None
            for k in range(8):
                turn = 2 * math.pi * k / 8
                e1 = _unit(_cross(up, (1.0, 0.0, 0.0) if abs(up[0]) < 0.9 else (0.0, 1.0, 0.0)))
                e2 = _cross(up, e1)
                way = _unit(tuple(u * math.cos(step) + (a * math.cos(turn) + b * math.sin(turn)) * math.sin(step) for u, a, b in zip(up, e1, e2)))
                for box in _boxes_up(pts, way):
                    if better is None or _key(box, fig) < better[0]:
                        better = (_key(box, fig), box, way)
            if better[0] < best[0]:
                best, up = better, better[2]
            else:
                step /= 2.0
    _, (l, w, h, along, across), up = best
    up = _unit(up)
    return {"length_m": l, "width_m": w, "height_m": h, "up": up, "along": along, "across": across}


def _way_up(up) -> str:
    """Which way up it travels, in words, from the way that is up on the lorry (in the structure's own axes: x east, y north, z up)."""
    tilt = math.degrees(math.acos(max(-1.0, min(1.0, up[2]))))
    if tilt <= 15.0:
        return "standing as it is built"
    if tilt >= 165.0:
        return "upside down"
    if 75.0 <= tilt <= 105.0:
        bearing = math.degrees(math.atan2(up[0], up[1])) % 360.0
        names = ("north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west")
        return f"lying on its side, its {names[int((bearing + 22.5) // 45) % 8]} side up"
    return f"tilted {tilt:.0f} degrees from standing"


# --- the units --------------------------------------------------------------------------------


def units(s: Structure) -> tuple[list, str]:
    """What travels as one: each module's lines, or the whole structure where it has no modules; and a sentence where it has none."""
    lines = {m.id for m in s.lines}
    out, placed = [], set()
    for module in s.modules:
        if not isinstance(module, dict) or not isinstance(module.get("members"), list):
            continue
        own = [x for x in module["members"] if x in lines and x not in placed]
        if own:
            out.append({"id": str(module.get("id")), "type": module.get("type"), "lines": own})
            placed.update(own)
    left = [m.id for m in s.lines if m.id not in placed]
    if not out:
        return [{"id": s.name, "type": None, "lines": left}], "The structure has no modules, so the whole of it is taken as one load."
    if left:
        out.append({"id": "lines in no module", "type": None, "lines": left})
    return out, ""


_MEASURED: dict = {}  # within one check: each set of lines measured once, however many pieces and trials of a split hold the same lines (a piece's box rests on its lines alone)


def _measure(s: Structure, unit: dict, fig) -> dict:
    key = (frozenset(unit["lines"]), tuple(m.id for m in s.lines if m.id in set(unit["lines"])))
    if key not in _MEASURED:
        _MEASURED[key] = _measured(s, unit, fig)
    return {**unit, **_MEASURED[key]}


def _measured(s: Structure, unit: dict, fig) -> dict:
    lines = {m.id: structure.as_filed(m) for m in s.lines if m.id in set(unit["lines"])}
    points, whose = [], []
    for lid, line in lines.items():
        corners = _corners(line)
        points += corners
        whose += [lid] * len(corners)
    box = best_box(points, fig)
    heights = [_dot(p, box["up"]) for p in points]
    low = min(heights)
    rests = sorted({lid for lid, h in zip(whose, heights) if h - low <= ON_BED_M})
    volume = sum(line.width * line.depth * line.path.length for line in lines.values())
    return {"box": box, "rests_on": rests, "volume_m3": volume, "section": least_section(points, box)}


SECTION_RINGS_DEG = (5.0, 10.0, 20.0, 30.0, 45.0)  # how far off the piece's own long axis the carrying directions tried lie. A choice of this tool
SECTION_AROUND = 12  # how many directions on each ring. A choice of this tool
SECTION_TURN_DEG = 2.0  # the step of the scan of turns of the rectangle round each projection (and every edge of the projection's outline besides). A choice of this tool
SECTION_WORDS = ("the smallest opening found that the piece passes through carried straight, its two sides in metres, narrower first: found over {n} carrying directions "
                 "(its own long axis, and rings {rings} degrees off it), each with its outline's rectangle scanned through every {turn:g} degrees of turn and flush with each edge; "
                 "a search, so an upper bound: a finer search, or turning the piece as it goes, could pass a smaller opening")


def _rect2(hull: list, turns: list) -> list:
    """The rectangles round an outline in a plane, one for each turn (radians) and one flush with each of its edges: each (narrower side, wider side)."""
    angles = list(turns)
    for a, b in zip(hull, hull[1:] + hull[:1]):
        if a != b:
            angles.append(math.atan2(b[1] - a[1], b[0] - a[0]))
    out = []
    for t in angles:
        c, s_ = math.cos(t), math.sin(t)
        along = [x * c + y * s_ for x, y in hull]
        across = [-x * s_ + y * c for x, y in hull]
        sides = sorted((max(along) - min(along), max(across) - min(across)))
        out.append((sides[0], sides[1]))
    return out


def least_section(points: list, box: dict) -> dict:
    """The smallest opening a piece passes through carried straight: {"m": [narrower, wider] in metres, "directions": how many carrying directions were tried, "words"}.
    Each direction tried is the piece's own long axis (the box's length) or one on a ring round it (SECTION_RINGS_DEG, SECTION_AROUND on each); for each, the points are seen along it and
    the rectangle round their outline is scanned through turns. The one kept is the one whose wider side is least, then its narrower, of those no larger either way than the box's two
    smaller sides (the box itself, seen along its length, is always one of them): never larger than box_m's two smaller sides. A search: an upper bound."""
    pts = _outermost(points)
    along = _unit(box["along"])
    side_a = _unit(box["across"])
    side_b = _unit(box["up"])
    small = sorted((box["width_m"], box["height_m"]))
    ways = [along]
    for ring in SECTION_RINGS_DEG:
        r = math.radians(ring)
        for k in range(SECTION_AROUND):
            t = 2.0 * math.pi * k / SECTION_AROUND
            ways.append(_unit(tuple(math.cos(r) * u + math.sin(r) * (math.cos(t) * a + math.sin(t) * b) for u, a, b in zip(along, side_a, side_b))))
    turns = [math.radians(SECTION_TURN_DEG * k) for k in range(int(round(90.0 / SECTION_TURN_DEG)))]
    best = (small[1], small[0])  # the box itself: its width and height, seen along its length
    for d in ways:
        e1 = _unit(_cross(d, (1.0, 0.0, 0.0) if abs(d[0]) < 0.9 else (0.0, 1.0, 0.0)))
        e2 = _cross(d, e1)
        hull = _hull2([(_dot(p, e1), _dot(p, e2)) for p in pts])
        if len(hull) < 3:
            continue
        for a, b in _rect2(hull, turns):
            if a <= small[0] + 1e-9 and b <= small[1] + 1e-9 and (b, a) < best:
                best = (b, a)
    rings = ", ".join(f"{r:g}" for r in SECTION_RINGS_DEG)
    return {"m": [round(best[1], 3), round(best[0], 3)], "directions": len(ways), "words": SECTION_WORDS.format(n=len(ways), rings=rings, turn=SECTION_TURN_DEG)}


def _groups(lines: list, joins) -> list:
    """Lines in connected groups, each joined pair (a, b) holding two together; in the order the lines are given."""
    group = {lid: {lid} for lid in lines}
    for a, b in joins:
        if a in group and b in group and group[a] is not group[b]:
            both = group[a] | group[b]
            for lid in both:
                group[lid] = both
    out, seen = [], set()
    for lid in lines:
        if lid not in seen:
            out.append([x for x in lines if x in group[lid]])
            seen.update(out[-1])
    return out


def held(s: Structure, unit: dict, found: list, unstated: str = "shop") -> dict:
    """What the structure says holds a unit's timbers together, and where it says nothing.

        shut      the pieces its stated meetings make, every one kept shut. A meeting made on
                  site (`made`: "site") holds nothing on the lorry; one made in the shop does; one
                  that does not say is taken as `unstated` says ("shop" or "site")
        opened    the pieces once the stated bolted and bound meetings are opened for the road
        unsaid    pairs of its lines found to touch, cross or run together, or drawn to one node at their ends, with no meeting stated between them there
        unmade    the stated meetings inside it that do not say where they are made
    """
    from . import meetings as M

    own = list(unit["lines"])
    inside = set(own)
    stated = [m for m in (getattr(s, "meetings", None) or []) if isinstance(m, dict) and (ends := M._ends_of(m)) and all(line in inside for line, _ in ends)]
    pair = lambda m: tuple(line for line, _ in M._ends_of(m))  # noqa: E731
    holding = [m for m in stated if (m.get("made") or unstated) == "shop"]
    shut = _groups(own, [pair(m) for m in holding])
    opened = _groups(own, [pair(m) for m in holding if m.get("what") not in OPENED])
    unsaid = set()
    for m in found:
        a, b = (e["line"] for e in m["between"])
        if a in inside and b in inside and a != b and m["word"] != "near" and not any(M._at_place(M._ends_of(st), m) for st in stated):
            unsaid.add(tuple(sorted((a, b))))
    lines = {x.id: x for x in s.lines}
    stated_pairs = {tuple(sorted(pair(m))) for m in stated}
    for i, a in enumerate(own):
        for b in own[i + 1:]:
            ends_a, ends_b = lines[a].nodes[:1] + lines[a].nodes[-1:], lines[b].nodes[:1] + lines[b].nodes[-1:]
            if set(ends_a) & set(ends_b) and tuple(sorted((a, b))) not in stated_pairs:
                unsaid.add(tuple(sorted((a, b))))
    beyond = set()  # its timbers found meeting timbers outside it, with nothing stated there
    every = [m for m in (getattr(s, "meetings", None) or []) if isinstance(m, dict) and M._ends_of(m)]
    for m in found:
        a, b = (e["line"] for e in m["between"])
        if m["word"] != "near" and (a in inside) != (b in inside) and not any(M._at_place(M._ends_of(st), m) for st in every):
            beyond.add(a if a in inside else b)
    return {"shut": shut, "opened": opened, "unsaid": sorted(unsaid), "beyond": sorted(beyond), "unmade": [m.get("id") for m in stated if m.get("made") not in MADE]}


# --- the check --------------------------------------------------------------------------------


def _figures(bk: Book | None) -> tuple[dict | None, list, str]:
    if bk is None:
        return None, [], (f"There is no book of travel figures ({book_words()}), so nothing can say what lorry, load or crane a module would need, nor what it weighs: "
                          f"unknown are {', '.join(FIGURE_WORDS[f] for f in FIGURES)} ({', '.join(FIGURES)}).")
    missing = [f for f in FIGURES if f not in bk]
    if missing:
        return None, [], (f"The book of travel figures ({book_words()}) gives no figure for {', nor for '.join(FIGURE_WORDS[f] for f in missing)} ({', '.join(missing)}), "
                          "so nothing can say what travelling takes: none of its figures is guessed.")
    fig = {f: bk.value(f) for f in FIGURES}
    # no height is set in law for a load (the abnormal-loads rules read set none): the highest a load stands is taken as what passes under a bridge on a low-loader
    fig["highest_load_m"] = fig["road.bridge_clearance_m"] - fig["lowloader.deck_height_m"]
    return fig, [bk.get(f) for f in FIGURES], ""


def _m(x: float) -> str:
    return f"{x:.2f} m"


def _over(box: dict, limits: tuple) -> list:
    return [f"{name} {_m(v)}, {_m(v - lim)} over the {_m(lim)}" for name, v, lim in zip(("length", "width", "height"), (box["length_m"], box["width_m"], box["height_m"]), limits) if v > lim + 1e-9]


def _takes(l: float, w: float, h: float, fig: dict) -> list:
    """What a load over a standard bed and within the largest load takes, by the book's figures: each as a few words with the figure it passes."""
    bed = (fig["lorry.bed_length_m"], fig["lorry.bed_width_m"], fig["lorry.load_height_m"])
    takes = []
    if w > fig["load.escort_width_m"]:
        takes.append(f"an escort, being wider than {_m(fig['load.escort_width_m'])}")
    elif w > fig["load.notice_width_m"]:
        takes.append(f"notice given before it travels, being wider than {_m(fig['load.notice_width_m'])}")
    if l > fig["load.notice_length_m"]:
        takes.append(f"notice for a long load, being longer than {_m(fig['load.notice_length_m'])}")
    if h > bed[2]:
        takes.append(f"a low-loader, being higher than the {_m(bed[2])} a standard bed takes")
    if w > bed[1] and w <= fig["load.notice_width_m"]:
        takes.append(f"a load wider than the {_m(bed[1])} bed, overhanging it")
    if l > bed[0] and l <= fig["load.notice_length_m"]:
        takes.append(f"an extending trailer, being longer than the {_m(bed[0])} bed")
    return takes


def _needs(word: str, vfig: dict, fig) -> str:
    """What one measured piece needs to travel, by the travel book, as words that follow "it": the lorry it needs, or what is over the largest load the book allows."""
    if fig is None:
        return "needs a lorry that is unknown without the travel figures"
    l, w, h = vfig["box_m"]
    if word == "no" and "over_largest" not in vfig:
        return f"weighs more than the {fig['lorry.payload_kg']:g} kg a lorry carries, by the travel book"
    if word == "no":
        return f"fits no lorry in the travel book: {' and '.join(vfig['over_largest'])} of the largest load it allows"
    if "over_bed" in vfig:
        return f"needs a wide, long or high load, by the travel book: {'; '.join(_takes(l, w, h, fig))}"
    return f"needs one standard lorry, by the travel book's bed ({_m(fig['lorry.bed_length_m'])} by {_m(fig['lorry.bed_width_m'])}, loaded to {_m(fig['lorry.load_height_m'])} high)"


def _piece_words(lines: list) -> str:
    """A piece by every timber in it: "the timber T2 alone", or "16 timbers joined in the shop (T2, T3, ...)"."""
    return f"the timber {lines[0]} alone" if len(lines) == 1 else f"{len(lines)} timbers joined in the shop ({', '.join(lines)})"


def _largest_figures(word: str, vfig: dict, piece: dict, fig) -> dict:
    """The largest piece of a reading as figures another check reads without working anything out: its timbers, its box (long, wide, high as it travels), how it is laid, its weight where the book gives a density, its word and what it needs."""
    out = {"lines": list(piece["lines"]), "box_m": list(vfig["box_m"]), "laid": vfig.get("laid"), "says": word, "needs": _needs(word, vfig, fig)}
    if fig is not None:
        out["kg"] = round(piece["volume_m3"] * fig["timber.density_kg_m3"])  # whole kilograms, as every sentence says it
    return out


def _largest_said(big: dict) -> str:
    """The largest piece of a reading in words: which timbers, its three sizes, its weight, what it needs."""
    l, w, h = big["box_m"]
    kg = f", about {big['kg']} kg" if "kg" in big else ""
    return f"{_piece_words(big['lines'])}, {l:.2f} m long, {w:.2f} m wide and {h:.2f} m high as it travels, {big['laid']}{kg}; it {big['needs']}"


def _reading_said(n: int, big: dict) -> str:
    """A reading in brief: how many pieces, and its largest by name."""
    return f"{'one piece' if n == 1 else f'{n} pieces'}, the largest {_largest_said(big)}"


def _reading_brief(n: int, big: dict) -> str:
    """Another reading, shorter, to follow the reading as stated in a note's text: how many pieces, the largest by its timbers and its length, and the lorry it needs."""
    return f"{'one piece' if n == 1 else f'{n} pieces'}, the largest {', '.join(big['lines'])}, {big['box_m'][0]:.2f} m long; it {big['needs'].split(', by the travel book')[0]}"


def _verdict(u: dict, fig) -> tuple[str, str, dict]:
    """What travelling takes for one measured unit: the word, the words, the figures."""
    box = u["box"]
    l, w, h = box["length_m"], box["width_m"], box["height_m"]
    size = f"fits in a box {_m(l)} long, {_m(w)} wide and {_m(h)} high, {_way_up(box['up'])}, resting on {', '.join(u['rests_on'])}"
    figures = {"box_m": [round(l, 3), round(w, 3), round(h, 3)], "laid": _way_up(box["up"]), "up": [round(c, 4) for c in box["up"]], "rests_on": u["rests_on"], "volume_m3": round(u["volume_m3"], 4)}
    if fig is None:
        return "unknown", f"{size}; its timber is {u['volume_m3']:.3f} m3. What lorry, load or crane it needs, and what it weighs, cannot be said without the book of travel figures.", figures
    kg = u["volume_m3"] * fig["timber.density_kg_m3"]
    figures["kg"] = round(kg, 1)
    weight = f"about {kg:.0f} kg ({u['volume_m3']:.3f} m3 of timber at the book's density, laps not taken off)"
    if kg <= fig["crane.lorry_lift_kg"]:
        lift = f"A lorry's own crane lifts it at up to {fig['crane.lorry_reach_m']:g} m."
    elif kg <= fig["crane.site_lift_kg"]:
        lift = f"It is heavier than a lorry's own crane lifts at {fig['crane.lorry_reach_m']:g} m: it needs the small site crane, which lifts it at up to {fig['crane.site_reach_m']:g} m."
    else:
        lift = f"It is heavier than either crane in the book lifts at its reach: a bigger crane is needed."
    if kg > fig["lorry.payload_kg"]:
        return "no", f"{size}; it weighs {weight}, more than the {fig['lorry.payload_kg']:g} kg a lorry carries.", figures
    bed = (fig["lorry.bed_length_m"], fig["lorry.bed_width_m"], fig["lorry.load_height_m"])
    largest = (fig["load.largest_length_m"], fig["load.largest_width_m"], fig["highest_load_m"])
    if l <= bed[0] and w <= bed[1] and h <= bed[2]:
        side = int(bed[0] // l) * int(bed[1] // w)
        many = max(1, min(side, int(fig["lorry.payload_kg"] // kg) if kg > 0 else side))
        figures["to_a_load"] = many
        return "costs", (f"{size}, and weighs {weight}. It goes on one standard lorry; {many} to a load, side by side on the bed and not stacked "
                         f"({'the bed' if many == side else 'the weight a lorry carries'} is what limits it). {lift}"), figures
    if l <= largest[0] and w <= largest[1] and h <= largest[2]:
        figures["over_bed"] = _over(box, bed)
        return "costs", f"{size}, and weighs {weight}. It is over a standard lorry bed ({'; '.join(_over(box, bed))}), so it goes as a wide, long or high load: it takes {'; '.join(_takes(l, w, h, fig))}. {lift}", figures
    figures["over_largest"] = _over(box, largest)
    return "no", (f"{size}, and weighs {weight}. It fits no lorry in the book: {'; '.join(_over(box, largest))} of the largest load the book allows "
                  f"(its height a bridge clearance less a low-loader's deck: no height limit is set in what was read)."), figures


def _size(u: dict) -> tuple:
    """How large a measured piece is, to choose the largest: the box it travels in, then its timber, then its length."""
    box = u["box"]
    return (round(box["length_m"] * box["width_m"] * box["height_m"], 6), round(u["volume_m3"], 6), box["length_m"])


def _hardest(u: dict, fig) -> tuple:
    """How hard a measured piece is to carry, to choose the one a note heads with: the kind of load it needs (a standard bed, the largest load, beyond), then its size."""
    box = u["box"]
    return (_key((box["length_m"], box["width_m"], box["height_m"]), fig)[0], *_size(u))


def _largest(measured: list) -> dict:
    return max(measured, key=_size)


def _headline(word: str, figures: dict, fig) -> str:
    """The one figure about a measured piece that matters most, as a few words."""
    l, w, h = figures["box_m"]
    if word == "no" and "over_largest" not in figures:
        return f"{figures['kg']:.0f} kg, more than a lorry carries"
    if word == "no":
        over = figures["over_largest"][0]  # e.g. "width 5.06 m, 0.06 m over the 5.00 m"
        name, rest = over.split(" ", 1)
        size, by = rest.split(", ", 1)
        return f"{size} {dict(length='long', width='wide', height='high')[name]}, {by.split(' over')[0]} over the largest load in the book"
    box = f"{l:.2f} m long, {w:.2f} m wide and {h:.2f} m high as it travels, {figures['laid']}" if "laid" in figures else f"{l:.2f} by {w:.2f} by {h:.2f} m"
    if word == "costs" and "over_bed" in figures:
        return f"{box}: a wide, long or high load"
    if word == "costs":
        return f"{box}: on one standard lorry"
    return box


def _module(s: Structure, unit: dict, fig, found: list) -> tuple[str, str, dict, list]:
    """What can honestly be said of how one module travels: the word, two sentences at most, the figures, and the rest as short sentences.
    The text names the module as {OF} ("the 12 timbers of {OF}") and {WHO} ("{WHO} travels"), filled in by `check`."""
    whole = _measure(s, unit, fig)
    hold = held(s, unit, found)
    measure = lambda lines: _measure(s, {"id": "piece", "type": None, "lines": lines}, fig)  # noqa: E731
    count = len(unit["lines"])
    lines = {x.id: x for x in s.lines}
    loose = measure([max(unit["lines"], key=lambda lid: (lines[lid].path.length, lines[lid].width * lines[lid].depth))])  # the longest timber, measured alone
    loose_word, _, loose_fig = _verdict(loose, fig)
    lb = loose["box"]
    loose_kg = f" and {loose_fig['kg']:.0f} kg" if "kg" in loose_fig else ""
    whole_word, whole_text, whole_fig = _verdict(whole, fig)
    figures = {"timbers": count, "whole": {**whole_fig, "says": whole_word}, "largest_timber": {**loose_fig, "line": loose["lines"][0], "says": loose_word}}
    more = []
    if count > 1:
        more.append(f"Assembled whole in the workshop, it {whole_text[0].lower() + whole_text[1:]}")
    more.append(f"Its largest timber loose, {loose['lines'][0]}, fits in a box {_m(lb['length_m'])} by {_m(lb['width_m'])} by {_m(lb['height_m'])}.")
    more.append("Curved timbers nest, so how many loose timbers go to a load is not worked out.")
    if hold["beyond"]:
        figures["meets_outside"] = hold["beyond"]
        more.append(f"Its timbers {_names(hold['beyond'])} also meet timbers of another module with nothing stated there; travelling apart, those meetings are made on site.")
    if hold["unsaid"]:
        figures["unsaid"] = [list(p) for p in hold["unsaid"]]
        joined = sorted({lid for p in hold["unsaid"] for lid in p})
        n_pairs = len(hold["unsaid"])
        more.insert(0, f"{n_pairs} pair{'s' if n_pairs != 1 else ''} of its timbers ({_names(joined)}) {'meet' if n_pairs != 1 else 'meets'}, or {'are' if n_pairs != 1 else 'is'} drawn to one node, with no meeting stated there.")
        alone = [lid for lid in unit["lines"] if lid not in joined and any(piece == [lid] for piece in hold["shut"])]
        if alone:
            more.insert(1, f"{len(alone)} of its timbers meet no other timber of it at all, and would travel loose.")
        some = "some of " if len(hold["shut"]) < count else ""
        whole_says = f" Assembled whole it would be {_headline(whole_word, whole_fig, fig)}; its" if count > 1 else " Its"
        text = (f"Nothing says how {some}the {count} timbers of {{OF}} are held to each other, so what travels as one piece is not known."
                f"{whole_says} largest loose timber is {lb['length_m']:.2f} m long{loose_kg}.")
        return "unknown", text, figures, more
    unmade = hold["unmade"]
    alt_hold = held(s, unit, found, unstated="site") if unmade else None
    if alt_hold is None or alt_hold["shut"] == hold["shut"]:
        word, text, extra, more_here, _, _ = _pieces(s, unit, hold, fig, count, measure, more)
        figures.update(extra)
        if unmade:
            more_here.append(f"{len(unmade)} of its stated meetings ({_names(unmade)}) do not say whether they are made in the shop or on site; either way it travels as said.")
        return word, text, figures, more_here
    taken = f" ({_names(unmade)} not saying where {'it is' if len(unmade) == 1 else 'they are'} made, taken as made in the shop)"
    word, text, extra, more_here, head, brief = _pieces(s, unit, hold, fig, count, measure, list(more), taken)
    alt_word, alt_text, alt_extra, alt_more, alt_head, alt_brief = _pieces(s, unit, alt_hold, fig, count, measure, [])
    figures.update(extra)
    figures["stated"]["taken_as_shop"] = unmade
    figures["unmade"] = unmade
    figures["if_made_on_site"] = {"says": alt_word, **{k: v for k, v in alt_extra.items() if k not in ("stated", "readings")}}
    figures.setdefault("readings", []).append({"reading": "unsaid made on site", "words": f"{_names(unmade)} made on site instead of in the shop", "pieces": alt_extra["stated"]["pieces"], "largest": alt_extra["stated"]["largest"]})
    where = f"{len(unmade)} of its stated meetings ({_names(unmade)}) do not say whether they are made in the shop or on site (join --made=shop or --made=site says which), and what travels turns on it."
    if word == alt_word:
        told = more_here + [where, f"If they were made on site instead, it would travel as {alt_brief}; given because where they are made is not stated."]
        return word, text, figures, told
    told = [where, f"Taken as made in the shop, it travels as {brief}."] + more_here + [f"Taken as made on site, it travels as {alt_brief}."] + alt_more
    return "unknown", (f"Where {len(unmade)} of the stated meetings of {{OF}} are made is not said, and what travels turns on it. "
                       f"Made in the shop the largest piece is {head}; made on site it is {alt_head}."), figures, told


def _piece_entry(v: tuple, p: dict) -> dict:
    """One travelling piece as figures another check reads: its timbers, its word, its box as laid on a lorry (long, wide, high, m), the smallest opening it passes carried straight
    (least_section_m, narrower first, m: an upper bound, its words once in the note's figures as least_section_words) and how many carrying directions that search tried."""
    out = {"lines": p["lines"], "says": v[0], "box_m": v[2].get("box_m")}
    if isinstance(p.get("section"), dict):
        out["least_section_m"] = list(p["section"]["m"])
        out["least_section_directions"] = p["section"]["directions"]
    return out


def _pieces(s: Structure, unit: dict, hold: dict, fig, count: int, measure, more: list, taken: str = "") -> tuple:
    """How a module travels as the meetings that hold it on the lorry make its pieces: the word, the text ({WHO} for its name), figures to add, the short sentences, the largest piece's
    headline, and the reading in brief (how many pieces, the largest by name). The text leads with the reading as stated, its largest piece named; `taken` is said after "As stated"
    (which meetings are taken as made where); a reading that brings the pieces onto a lorry follows it, labelled."""
    figures = {}
    shut = [measure(piece) for piece in hold["shut"]]
    said = [(_verdict(p, fig), p) for p in shut]
    if len(shut) == 1 and count > 1 and more and more[0].startswith("Assembled whole"):
        more.pop(0)  # the one stated piece is the whole, said below
    figures["pieces"] = [_piece_entry(v, p) for v, p in said]
    figures["least_section_words"] = SECTION_WORDS.format(n=1 + len(SECTION_RINGS_DEG) * SECTION_AROUND, rings=", ".join(f"{r:g}" for r in SECTION_RINGS_DEG), turn=SECTION_TURN_DEG)
    biggest = lambda pairs: max(pairs, key=lambda vp: _hardest(vp[1], fig))  # noqa: E731  the largest is the hardest to carry: a long thin trunk before a squat crossing that fills more box
    n = len(shut)
    (word, text, vfig), piece = biggest(said)
    big = _largest_figures(word, vfig, piece, fig)
    figures["stated"] = {"pieces": n, "largest": big}  # the design as stated: each meeting where it is stated to be made (one that does not say, taken as made in the shop)
    head = f"As stated{taken}, {{WHO}} travels as {'one piece' if n == 1 else f'{n} pieces'}"
    if all(v[0] != "no" for v, _ in said):
        more.insert(0, f"The largest piece ({_names(piece['lines'])}) {text[0].lower() + text[1:]}")
        return word, f"{head}{', ' if n == 1 else '; the largest is '}{_largest_said(big)}.", figures, more, _headline(word, vfig, fig), _reading_said(n, big)
    opened = [measure(piece) for piece in hold["opened"]]
    said_open = [(_verdict(p, fig), p) for p in opened]
    figures["opened"] = [_piece_entry(v, p) for v, p in said_open]
    over = [(v, p) for v, p in said if v[0] == "no"]
    more.insert(0, f"With every stated meeting kept shut, the piece {_names(over[0][1]['lines'])} {over[0][0][1][0].lower() + over[0][0][1][1:]}")
    which = "" if n == 1 else f", {len(over)} of which {'fits' if len(over) == 1 else 'fit'} no lorry in the book"
    stated_said = f"{head}{which}{', ' if n == 1 else '; the largest is '}{_largest_said(big)}"
    if len(opened) > len(shut) and all(v[0] != "no" for v, _ in said_open):
        (o_word, o_text, o_vfig), o_piece = biggest(said_open)
        o_big = _largest_figures(o_word, o_vfig, o_piece, fig)
        figures["readings"] = [{"reading": "bolted and bound opened", "words": "every bolted and bound meeting opened for the road, made on site instead", "pieces": len(opened), "largest": o_big}]
        more.insert(1, f"If every bolted and bound meeting were opened for the road, made on site instead, the largest piece ({_names(o_piece['lines'])}) {o_text[0].lower() + o_text[1:]}")
        return o_word, (f"{stated_said}. It goes only with every bolted and bound meeting opened for the road, made on site instead: "
                        f"{_reading_brief(len(opened), o_big)}."), figures, more, _headline(o_word, o_vfig, fig), _reading_said(n, big)
    if any(m.get("what") in OPENED for m in (getattr(s, "meetings", None) or []) if isinstance(m, dict)):
        more.append("Opening its stated bolted and bound meetings does not part it enough.")
    return "no", f"{stated_said}.", figures, more, _headline("no", over[0][0][2], fig), _reading_said(n, big)


def _names(lines: list) -> str:
    return ", ".join(lines) if len(lines) <= 4 else f"{', '.join(lines[:3])} and {len(lines) - 3} more"


def _in_the_first_year(s: Structure) -> tuple[Structure, str | None]:
    """The structure as it is in its first year, and a sentence naming the lines left out, or the structure as it is and None where every line is there then."""
    years = structure.phase_years(s)
    if not s.line_phases or not years:
        return s, None
    first = min(years, key=years.get)
    there, later = [], []
    for line in s.lines:
        try:
            (there if structure.present(s, line.id, first) else later).append(line)
        except (KeyError, TypeError, AttributeError):  # its phases name no phase: the structure's fault to tell
            there.append(line)
    if not later:
        return s, None
    ids = [x.id for x in later]
    return replace(s, lines=there), f"What travels is what is there in year {years[first]}: {', '.join(ids)} {'is' if len(ids) == 1 else 'are'} not there then, and {'is' if len(ids) == 1 else 'are'} left out."


@meetings.kinded
def check(s: Structure, bk: Book | None, found: list | None = None, folder=None, cures: bool = True) -> tuple[list, list, dict]:
    """How each module would travel: the check run, its notes, and nothing painted.

    A piece is only what the structure says is held together. `found` is what bower/meetings.py's
    `find` gave for this structure, where it has already been searched (at the table it has).
    With `folder` a working folder, every box worked out is kept there (KEPT_FILE) by all it reads.
    With `cures` False the split of a piece that fits no lorry (most of a cold look's work) is not tried: its note says what it says and carries
    meetings.CURES_KEY: meetings.CURES_NOT_YET in place of the move, as the meetings check's first pass does. A first pass never drops a kept box it did not use."""
    path = _kept_path(folder)
    if path is None:
        return _check(s, bk, found, folder, cures)
    was = _read_kept(path)
    _DISK.clear()
    _DISK.update({"was": was, "used": {}, "asked": 0})
    try:
        out = _check(s, bk, found, folder, cures)
    finally:
        used, asked = _DISK["used"], _DISK["asked"]
        _DISK.clear()
    check.asked = asked  # how many boxes were worked out afresh on the last look with a folder: for the tests
    if not cures:  # a first pass: what it did not look at is kept for the whole look to come
        used = {**was, **used}
    if asked or set(used) != set(was):
        _write_kept(path, used)
    return out


SPLIT_WORK = {"tried": 0}  # meetings tried made on site, to bring the largest piece onto a lorry: read by the tests, which count work, never time


def _split_cure(s: Structure, unit: dict, fig, found: list, folder) -> dict | None:
    """Where a piece as stated fits no lorry, the cure a designer makes: say where it comes apart. Each meeting made in the shop inside that piece is tried made on site instead,
    and the one that leaves the smallest largest piece, on a lorry, is offered as a move ("said" holds the sentence for the note). None where no one meeting does it."""
    from dataclasses import replace as _replace

    from . import meetings as M

    measure = lambda lines: _measure(s, {"id": "piece", "type": None, "lines": lines}, fig)  # noqa: E731
    hold = held(s, unit, found)
    over = [p for p in hold["shut"] if _verdict(measure(p), fig)[0] == "no"]
    if not over:
        return None
    inside = set(over[0])
    best = None
    for m in getattr(s, "meetings", None) or []:
        ends = M._ends_of(m) if isinstance(m, dict) else None
        if not ends or not all(line in inside for line, _ in ends) or (m.get("made") or "shop") != "shop":
            continue
        SPLIT_WORK["tried"] += 1
        trial = _replace(s, meetings=[{**x, "made": "site"} if x is m else x for x in s.meetings])
        pieces = [measure(p) for p in held(trial, unit, found)["shut"]]
        said = [_verdict(p, fig) for p in pieces]
        if any(v[0] == "no" for v in said):
            continue
        largest = max(pieces, key=lambda u: _hardest(u, fig))
        if best is None or _hardest(largest, fig) < _hardest(best[1], fig):
            best = (m, largest, _verdict(largest, fig))
    names = _names(sorted(inside))
    if best is None:
        return {"said": f"The cure is to split it: no one meeting inside the piece {names} made on site instead of in the shop brings every piece onto a lorry, tried; say where it comes apart (join with --made=site), at more than one place.",
                "words": f"Split the piece {names} where it can come apart: state two or more of its meetings made on site (join with --made=site). No single one does it, tried."}
    m, largest, (word, _, vfig) = best
    (la, at_a), (lb, at_b) = M._ends_of(m)
    command = _site_command(s, m, folder)
    head = _headline(word, vfig, fig)
    return {"said": f"The cure is to split it: make {m['id']} ({m.get('what')}, {la} to {lb}) on site, not in the shop, and the hardest piece to carry is then {head}, tried.",
            "do": "join", "meeting": m["id"], "made": "site", "command": command,
            "words": f"Split it where {m['id']} joins {la} and {lb}: make that meeting on site, not in the shop, and no piece is then beyond every lorry in the book; the hardest to carry is {head}. Of the meetings tried made on site one at a time, this leaves the easiest hardest piece to carry. Tried against the travel check. {command}"}


def _site_command(s: Structure, m: dict, folder) -> str:
    """The table's command that states a meeting made on site (cut in the shop, put together on site), keeping all else it states."""
    from . import meetings as M

    (la, at_a), (lb, at_b) = M._ends_of(m)
    keep = "".join(f" --{flag}={m[key]:g}" if isinstance(m.get(key), (int, float)) else f" --{flag}={m[key]}" for flag, key in (("over", "over_m"), ("with", "with"), ("count", "count"), ("holds", "holds")) if m.get(key) is not None)
    if m.get("cut_share") is not None:
        keep += f" --cut={m['cut_share']:g}"
    return f"python -m bower.table join {folder or s.name} {m['id']} {la}@{at_a:g} {lb}@{at_b:g} --what={m.get('what')}{keep} --made=site"


SITE_NOT_OPENED = ("splice",)  # a meeting made for good (a glued scarf): never offered made on site instead, to open a piece
SITE_WORK = {"tried": 0}  # meetings tried made on site to open a piece (site_moves), in either pass: read by the tests
SITE_CURES = "nothing of travel's"  # what a move of site_moves cures: it is offered beside the check's answer, for a want (a gate, the pieces) to try, never as a cure of this check's


def _site_moves(s: Structure, unit: dict, fig, found: list, folder) -> list:
    """For every travelling piece of more than one timber, the moves that open it: each meeting inside it made in the shop (a splice aside: made for good) stated made on site instead,
    as the table's command, with what the piece then becomes (its pieces' box_m and least_section_m). Marked as curing nothing of travel's (`cures`). Not offered where a piece it makes
    would then fit no lorry in the book (a rule of travel's own). Empty where what travels as one piece is not known (meetings unsaid)."""
    from dataclasses import replace as _replace

    from . import meetings as M

    hold = held(s, unit, found)
    if hold["unsaid"]:
        return []
    measure = lambda lines: _measure(s, {"id": "piece", "type": None, "lines": lines}, fig)  # noqa: E731
    out = []
    for piece in hold["shut"]:
        if len(piece) < 2:
            continue
        inside = set(piece)
        for m in getattr(s, "meetings", None) or []:
            ends = M._ends_of(m) if isinstance(m, dict) else None
            if not ends or not all(line in inside for line, _ in ends) or (m.get("made") or "shop") != "shop" or m.get("what") in SITE_NOT_OPENED:
                continue
            SITE_WORK["tried"] += 1
            trial = _replace(s, meetings=[{**x, "made": "site"} if x is m else x for x in s.meetings])
            after =[p for p in held(trial, unit, found)["shut"] if set(p) <= inside]
            if len(after) < 2:
                continue  # another meeting still holds the piece together: this one alone does not open it
            said = [(_verdict(measure(p), fig), measure(p)) for p in after]
            if fig is not None and any(v[0] == "no" for v, _ in said):
                continue
            (la, _), (lb, _) = ends
            entries = [_piece_entry(v, p) for v, p in said]
            parts = "; ".join(f"{', '.join(e['lines'])} {e['box_m'][0]:.2f} m long, passing an opening of {e['least_section_m'][0]:.2f} by {e['least_section_m'][1]:.2f} m carried straight" for e in entries)
            command = _site_command(s, m, folder)
            out.append({"do": "join", "meeting": m["id"], "what": m.get("what"), "made": "site", "piece": list(piece), "cures": SITE_CURES, "command": command, "pieces_after": entries,
                        "words": (f"Make {m['id']} ({m.get('what')}, {la} to {lb}) on site: cut in the shop, put together on site. The piece {_names(list(piece))} then travels as {len(after)} pieces: {parts}. "
                                  f"It cures nothing of how the pieces travel by lorry; it is given for what an opening or a size of piece asks. {command}")})
    return out


def _figures_said(figures: dict) -> tuple[dict, dict]:
    """The figures of a travel note a designer reads and may accept a cost by, named for the table (figures_said, as the maker's notes give them): how many pieces it travels as and
    its largest piece's three sides and weight, as stated, and as the reading with its bolted and bound meetings opened where the note gives one. Each is put at the top of the figures
    (a plain number, as the table reads a figure), so that a cost accepted lapses only when one of these changes, never by its sentence. Gives (the figures with those keys, figures_said)."""
    figures, said = dict(figures), {}
    readings = [("stated", "", "as stated", figures.get("stated"))] + [("opened", "opened_", "with every bolted and bound meeting opened for the road", r)
                                                                         for r in figures.get("readings") or [] if isinstance(r, dict) and r.get("reading") == "bolted and bound opened"]
    for name, prefix, how, reading in readings:
        if not isinstance(reading, dict) or not isinstance(reading.get("largest"), dict):
            continue
        big = reading["largest"]
        if isinstance(reading.get("pieces"), int):
            figures[f"{prefix}pieces_count"] = reading["pieces"]
            said[f"{prefix}pieces_count"] = {"words": f"how many pieces it travels as, {how}", "unit": "pieces", "worse": "higher"}
        for k, side in enumerate(("long", "wide", "high")):
            if isinstance(big.get("box_m"), list) and len(big["box_m"]) == 3:
                figures[f"{prefix}largest_{side}_m"] = big["box_m"][k]
                said[f"{prefix}largest_{side}_m"] = {"words": f"how {side} its largest piece is as it travels, {how}", "unit": "m", "worse": "higher"}
        if isinstance(big.get("kg"), (int, float)):
            figures[f"{prefix}largest_kg"] = big["kg"]
            said[f"{prefix}largest_kg"] = {"words": f"what its largest piece weighs, {how}", "unit": "kg", "worse": "higher"}
    return figures, said


def _check(s: Structure, bk: Book | None, found: list | None = None, folder=None, cures: bool = True) -> tuple[list, list, dict]:
    _MEASURED.clear()  # kept for one check only: the lines' geometry is the structure's as it is now
    if not s.lines:
        return [], [], {}
    s, first_year = _in_the_first_year(s)
    if not s.lines:  # nothing there in the first year: nothing travels then
        return [], [], {}
    if first_year is not None:
        there = {x.id for x in s.lines}
        found = None if found is None else [m for m in found if all(e["line"] in there for e in m["between"])]
    fig, rests, why = _figures(bk)
    unit_list, none_said = units(s)
    if found is None:
        from . import meetings as M
        found = M.find(s)
    told = []
    for unit in unit_list:
        try:
            told.append((unit, *_module(s, unit, fig, found)))
        except (ValueError, StructureError) as error:
            told.append((unit, "unknown", "{WHO} cannot be measured: its lines do not hold together.", {}, [str(error)]))
    # one note for each type of module: modules of one type whose answers agree travel alike
    groups = []
    for entry in told:
        unit, says, _, figures, _ = entry

        def alike(g):
            other = g[0]
            return (unit.get("type") is not None and other[0].get("type") == unit.get("type") and other[1] == says and "whole" in figures and "whole" in other[3]
                    and all(abs(a - b) <= ALIKE_M for a, b in zip(figures["whole"]["box_m"], other[3]["whole"]["box_m"])) and abs(figures["whole"]["volume_m3"] - other[3]["whole"]["volume_m3"]) <= ALIKE_M)
        home = next((g for g in groups if alike(g)), None)
        if home is None:
            groups.append([entry])
        else:
            home.append(entry)
    notes, counts = [], {word: 0 for word in N.SAYS}
    for group in groups:
        unit, says, text, figures, more = group[0]
        ids = [g[0]["id"] for g in group]
        name = f"each of {' and '.join(ids)}" if len(ids) > 1 else (unit["id"] if unit["id"] != s.name else "the structure")
        text = text.replace("{OF}", name).replace("{WHO}", name)
        text = text[0].upper() + text[1:]
        more = ([f"{' and '.join(ids)} travel alike: one note for all of them."] if len(ids) > 1 else []) + ([none_said] if none_said else []) + more + (
            [why] if fig is None and why else [])  # which figures are unknown, named in the note the designer reads, not only in the check's words
        splits = fig is not None and any(p.get("says") == "no" for p in figures.get("pieces") or [])
        cure = _split_cure(s, unit, fig, found, folder) if splits and cures else None
        if cure is not None:  # said plainly in the note, its detail behind it and in its move
            said = cure.pop("said")
            text = text.rstrip(".") + "; the cure for the piece that fits no lorry is to split it where it comes apart, as its move says."
            more = [said] + more
        site = _site_moves(s, unit, fig, found, folder)  # in a first pass too: a few boxes, and a want reads them from either
        if site:
            figures = {**figures, "site_moves": site}
        figures, said = _figures_said(figures)
        note = N.note(CHECK, ids, says, text, figures, rests_on=rests, moves=[cure] if cure else ())
        if said:
            note["figures_said"] = said
        if splits and not cures:
            note[meetings.CURES_KEY] = meetings.CURES_NOT_YET
        note["more"] = [one for line in more for one in re.split(r"(?<=\.) +(?=[A-Z0-9])", line)]  # each its own short sentence
        notes.append(note)
        counts[says] += len(ids)
    more = ["Travel on a real road with a real haulier is not this check's to promise, so it never says fine: at best it says what a lorry load takes.",
            "A piece is only what the structure says is held together: timbers that meet with nothing stated between them are not taken to be held.",
            "Loads are counted side by side on the bed, never stacked, and without the packing, straps or frames a load needs."] + ([why] if why else []) + (
            [first_year] if first_year else [])
    for n in notes:  # who must answer: with no lorry in the book it waits on the maker's figures; with one, how a module is cut is the designer's
        n.setdefault("waits_on", "maker" if fig is None else "designer")
        if n["says"] != "fine":  # the short name of its kind of trouble, the same for every note of the kind
            text = n["text"]
            n.setdefault("short", "how it travels needs the lorry figures" if "book of travel figures" in text
                         else "how its timbers are held is not said" if "are held to each other" in text else "where its meetings are made is not said" if "is not said" in text
                         else "a piece heavier than a lorry carries" if "kg a lorry carries" in text else "a piece that fits no lorry" if "fits no lorry" in text
                         else "pieces as stated fit no lorry" if n["says"] == "no" else "over a standard lorry bed" if "over a standard lorry bed" in text
                         else "a lorry load to arrange" if n["says"] == "costs" else "how it travels cannot be said")
    head = {"id": CHECK, "asks": ASKS, "book": bk.name if fig is not None else None, "modules": counts, "more": more}
    if unknown_figures(bk):  # named only where some are unknown, so a whole book's answer is as it was
        head["unknown_figures"] = unknown_figures(bk)
    return [head], notes, {}


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("python -m bower.travel <structure folder>")
    try:
        s = structure.read(sys.argv[1], sound=False)
        bk = book()
    except (StructureError, BookError) as error:
        sys.exit(str(error))
    checks, found, _ = check(s, bk)
    print(checks[0]["asks"] if checks else "It has no timber.")
    for n in found:
        print(f"  {n['says']:8s} {', '.join(n['about'])}: {n['text']}")
    for line in checks[0]["more"] if checks else []:
        print(f"  ({line})")
