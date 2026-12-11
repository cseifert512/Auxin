"""Can our line make each rib? Three questions about laminating a curved timber, answered while a form is drawn.

A curved rib is made of thin boards (lamellae) bent and glued. How tight a board will bend goes
with how thin it is, so a curve does not simply pass or fail: a tighter curve is made of
thinner boards, and more of them. This check says, for every line of a structure:

    making.laminate   how tight it bends, each of its two ways, where, and what lamellae that
                      takes; then what would take less and keep the curve (its section turned,
                      its curve laid in one plane, a slimmer section as two ribs), each move
                      tried against this check before it is offered and saying what the check
                      would then say; and last the easing, which straightens the curve
    making.twist      how far its section turns along it. Until the book says how a rib is
                      given twist, the answer is unknown, and says so
    making.length     whether it fits the bed it is formed on

and, of a structure of more than one line, one measure that judges nothing:

    making.count      what the curving takes all told: glue lines as drawn and as straight
                      ribs of the same sections would have, how many ribs bend two ways, the
                      thinnest board (`weigh`, `count`)

The look of a curve is the designer's to hold. This check says what a curve takes, and offers
ways to keep it that take less, before it offers to ease it.

A rib bends two ways. In the plane of its depth it is laminated first: lamellae are stacked
through the depth, each bent the thin way. In the plane of its width it is bent second: the
cured rib is sliced along its length into layers, and those are bent and glued again. Each way
has its own radius at every point of the line, taken from the line's curve and the way its
section faces there, and its own thickness of board.

Radius is measured at the inside of the bend, where the tightest board is: the line's own
radius less half the section. Every number comes from a book of figures (bower/book.py), and
every note names the figures it rests on. Nothing here changes a line.

Pure Python (no bpy).
"""
from __future__ import annotations

import json
import math

import numpy as np
from dataclasses import replace

from . import notes as N
from .book import Book
from .centreline import Anchor, BezierPath, cross, dot, mul, norm, reject, unit
from .member import Member
from .structure import Structure, path_of

LAMINATE, TWIST, LENGTH, COUNT = "making.laminate", "making.twist", "making.length", "making.count"
ASKS = {
    LAMINATE: "Can our line laminate each rib to its curve, and with what lamellae?",
    TWIST: "Can our line give each rib its twist?",
    LENGTH: "Does each rib fit the bed it is formed on?",
}
SHORT_UNKNOWN = "a figure the making book does not give"
KIND_CHECK = {  # each making note's kind, one fixed word: with its check and what it is about, it names the note before and after a move, whatever its figures
    (LAMINATE, "no"): "too_tight", (LAMINATE, "costs"): "tight", (LAMINATE, "fine"): "fine", (LAMINATE, "unknown"): "no_figure",
    (TWIST, "no"): "too_twisted", (TWIST, "costs"): "twisted", (TWIST, "fine"): "fine", (TWIST, "unknown"): "no_figure",
    (LENGTH, "no"): "too_long", (LENGTH, "costs"): "long", (LENGTH, "fine"): "fine", (LENGTH, "unknown"): "no_figure",
}
SHORT_CHECK = {  # the kind of each trouble, in plain words: the same for every note of that kind
    (LAMINATE, "no"): "a rib bent tighter than lamellae allow",
    (LAMINATE, "costs"): "a rib bent tight enough to cost",
    (TWIST, "no"): "a twist no figure allows",
    (TWIST, "costs"): "a twist that costs to make",
    (LENGTH, "no"): "a rib longer than the bed",
    (LENGTH, "costs"): "a rib that costs on the bed",
}
ASKS_COUNT = "What does the curving take, all told?"  # a measure, not a judgement: kept out of ASKS, which are asked of each line
TURN_STEP_DEG = 1.0  # the turns of a section that are weighed: every whole degree. A choice of this tool
TURN_LEAST_DEG = 1.0  # and a turn smaller than this is not offered
ONE_WAY_SLACK = 1e-4  # turns whose share of bending in one way is within this of the most are as good as each other in that: about half a degree either side of the best. A choice of this tool
ONE = {"lamellae": "lamella", "layers": "layer"}
POINT_M = 0.1  # a stretch shorter than this is told as a point
STEP_M = 0.1  # how far apart a line is looked at
TWIST_WORTH_SAYING_DEG = 5.0  # a line whose section swings less than this along its whole length is not asked about: too little twist for a maker to answer for, this tool's own guess until the book gives a figure
TWISTING_DEG_PER_M = 0.5  # and a stretch is painted as twisting where it turns faster than this
WAYS = (("deep", "depth", "lamella.standard_mm", "lamellae"), ("wide", "width", "layer.standard_mm", "layers"))


def bends(member: Member, step: float = STEP_M) -> list[dict]:
    """Along a line: how far along, how sharply it bends each of its two ways, and how fast its section turns.

    `deep` and `wide` are bends in 1/m (one over the radius of the line itself), in the plane
    of the section's depth and of its width; `kd` and `kw` are the same with their signs (which
    side of the section the bend is towards), so a turn of the section can be weighed without
    drawing it again. `turn` is in radians a metre.
    """
    path, out, before = member.path, [], None

    def bent(seg, t):
        t = min(max(t, 1e-6), 1.0 - 1e-6)
        velocity = path.velocity(seg, t)
        speed = norm(velocity)
        return mul(reject(path.acceleration(seg, t), mul(velocity, 1.0 / speed)), 1.0 / (speed * speed)) if speed > 1e-9 else (0.0, 0.0, 0.0)

    looked = [(st, [path._locate(st.s)]) for st in path.stations(step)]
    # every anchor between two pieces of curve is looked at too, from both sides: a curve can bend tighter on one side of an anchor than the other, and only
    # there; looked at every `step` alone, the tightest bend is found or missed by where the stations happen to fall (a timber run on, its stations moved, then bent tighter)
    n = path.TABLE_STEPS
    for seg in range(1, path.segment_count):
        s_ = path._lengths[seg * n]
        if all(abs(st.s - s_) > 1e-6 for st, _ in looked):
            looked.append((path._station(s_, seg, 0.0), [(seg - 1, 1.0), (seg, 0.0)]))
        else:
            st = min(looked, key=lambda x: abs(x[0].s - s_))
            st[1][:] = [(seg - 1, 1.0), (seg, 0.0)]
    looked.sort(key=lambda x: x[0].s)
    for st, sides in looked:
        bends_ = [bent(seg, t) for seg, t in sides]
        kd = max((dot(b, st.depth_axis) for b in bends_), key=abs)
        kw = max((dot(b, st.width_axis) for b in bends_), key=abs)
        turn = 0.0
        if before is not None and st.s > before.s:
            carried = unit(reject(before.depth_axis, st.tangent))
            turn = math.atan2(dot(cross(carried, st.depth_axis), st.tangent), dot(carried, st.depth_axis)) / (st.s - before.s)
        out.append({"s": st.s, "deep": abs(kd), "wide": abs(kw), "turn": turn, "kd": kd, "kw": kw})
        before = st
    if len(out) > 1:
        out[0]["turn"] = out[1]["turn"]
    return out


def boards(inner_m: float | None, size_m: float, standard_mm: float, book: Book) -> dict:
    """What boards a bend takes: what is said of it, the thickness, how many through the section, and by which rule.

    `inner_m` is the radius at the inside of the bend, or None for a straight piece. The line's
    own boards are as few as its standard thickness allows through the section.
    """
    fine, least, thinnest = book.value("bend.fine_ratio"), book.value("bend.least_ratio"), book.value("lamella.thinnest_mm") / 1000.0
    default = max(1, math.ceil(size_m / (standard_mm / 1000.0) - 1e-9))
    own = size_m / default
    if inner_m is None or inner_m >= fine * own:
        return {"says": "fine", "mm": own * 1000.0, "count": default, "default": default, "by": "bend.fine_ratio"}
    for rule, ratio in (("bend.fine_ratio", fine), ("bend.least_ratio", least)):
        if inner_m > 0 and inner_m / ratio >= thinnest:
            count = max(default, math.ceil(size_m / (inner_m / ratio) - 1e-9))
            return {"says": "costs", "mm": size_m / count * 1000.0, "count": count, "default": default, "by": rule}
    return {"says": "no", "mm": None, "count": None, "default": default, "by": "bend.least_ratio"}


def _stretches(along: list, flags: list) -> list:
    """The stretches of a line where a flag holds, as (from, to) in metres along it."""
    out, start = [], None
    for point, flag in zip(along, flags):
        if flag and start is None:
            start = point["s"]
        if not flag and start is not None:
            out.append((start, last))
            start = None
        last = point["s"]
    if start is not None:
        out.append((start, last))
    return out


def _strength(inner_m: float, mm: float, book: Book) -> float:
    ratio = inner_m / (mm / 1000.0)
    return 1.0 if ratio >= book.value("bend.full_strength_ratio") else round(0.76 + 0.001 * ratio, 3)


def laminate(member: Member, book: Book, along: list | None = None) -> dict:
    """One line against the bending rules: for each of its two ways what it takes, and what is said at each step along it."""
    along = bends(member) if along is None else along
    out = {"says": "fine", "along": ["fine"] * len(along)}
    for way, side, standard, word in WAYS:
        size = getattr(member, side)
        standard_mm = book.value(standard)
        inner = [None if p[way] < 1e-9 else 1.0 / p[way] - size / 2.0 for p in along]
        said = [boards(r, size, standard_mm, book)["says"] for r in inner]
        bent = [(r, p["s"]) for r, p in zip(inner, along) if r is not None]
        tight, at = min(bent) if bent else (None, 0.0)
        whole = boards(tight, size, standard_mm, book)  # one thickness serves a whole rib, so its tightest point decides
        ease_to = book.value("bend.fine_ratio") * size / whole["default"] + size / 2.0
        out[way] = {
            **whole,
            "word": word,
            "size_mm": size * 1000.0,
            "radius_m": None if tight is None else tight + size / 2.0,
            "inner_radius_m": tight,
            "at_m": at,
            "stretches": _stretches(along, [x != "fine" for x in said]),
            "fine_from_radius_m": ease_to,
            "least_radius_m": book.value("bend.least_ratio") * book.value("lamella.thinnest_mm") / 1000.0 + size / 2.0,  # the tightest any rule allows, with the thinnest boards
            "strength_factor": 1.0 if whole["mm"] is None or tight is None else _strength(tight, whole["mm"], book),
        }
        out["along"] = [N.worst(pair) for pair in zip(out["along"], said)]
        out["says"] = N.worst((out["says"], whole["says"]))
    return out


def weigh(found: dict) -> dict:
    """What a rib takes all told, from what `laminate` found of it: a measure to weigh one curve against another by.

        glue_lines           the joints between neighbouring boards seen on the end of the rib:
                             lamellae through its depth, each cut into its layers through its
                             width. None where a way of it is beyond every rule in the book
        glue_lines_straight  the same for a straight rib of its section, of the line's own boards
        thinnest_mm, thinnest  its thinnest board and whether it is a lamella or a layer
        ways_bent            how many of its two ways take more than the line's own boards
        rank                 the worst a way of it is said to be: 0 fine, 1 costs, 2 no

    Every figure comes from the boards the book's rules already gave: no price and no time.
    """
    def joints(d: int, w: int) -> int:
        return d * (w - 1) + w * (d - 1)

    deep, wide = found["deep"], found["wide"]
    made = None if deep["count"] is None or wide["count"] is None else joints(deep["count"], wide["count"])
    thin = min(((found[way]["mm"], ONE[word]) for way, _, _, word in WAYS if found[way]["mm"] is not None), default=(None, None))
    rank = max(("fine", "costs", "no").index(w["says"]) for w in (deep, wide))
    short = sum(max(0.0, w["least_radius_m"] - w["radius_m"]) for w in (deep, wide) if w["says"] == "no" and w.get("least_radius_m") is not None and w.get("radius_m") is not None)
    return {"glue_lines": made, "glue_lines_straight": joints(deep["default"], wide["default"]), "thinnest_mm": None if thin[0] is None else round(thin[0], 1), "thinnest": thin[1],
            "ways_bent": sum(1 for w in (deep, wide) if w["says"] != "fine"), "rank": rank, "short_mm": round(short * 1000.0, 1)}


def _key(weighed: dict) -> tuple:
    """How much a rib takes, for comparing: the worst that is said of it, then its glue lines, then (thicker is less) its thinnest board."""
    return (weighed["rank"], math.inf if weighed["glue_lines"] is None else weighed["glue_lines"], weighed.get("short_mm") or 0.0, -(weighed["thinnest_mm"] or 0.0))


def _turned_along(along: list, deg: float) -> list:
    """`bends` as they would be with the section turned `deg` about the centre line, the same turn all along."""
    c, s_ = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return [{**p, "deep": abs(c * p["kd"] + s_ * p["kw"]), "wide": abs(c * p["kw"] - s_ * p["kd"])} for p in along]


def best_turn(member: Member, book: Book, along: list | None = None) -> float:
    """The one turn of a line's section about its centre line, the same all along, in whole degrees from -89 to 90, that puts the most of its bending into one way of the section, and of those (a turn and the same turn and a quarter more put as much into one way) the one that takes the least by `weigh`; the smallest turn where several take as little.

    How much of a line's bending is in one way is the share, along it, of its bend squared that
    lies in its depth or its width, whichever has more at each step (so a tight place weighs
    more than an easy one). Weighing that first keeps a section from being tipped a few degrees
    only to slip the bend in its depth past a figure of the book, while putting a little into
    its width that the book lets pass.
    """
    along = bends(member) if along is None else along
    total = sum(p["kd"] ** 2 + p["kw"] ** 2 for p in along)
    if total < 1e-12:
        return 0.0
    shares = {}
    for k in range(1, int(round(180.0 / TURN_STEP_DEG)) + 1):
        deg = -90.0 + k * TURN_STEP_DEG
        shares[deg] = sum(max(p["deep"], p["wide"]) ** 2 for p in _turned_along(along, deg)) / total
    most = max(shares.values())
    best = None
    for deg, share in shares.items():
        if share >= most - ONE_WAY_SLACK:
            tried = (_key(weigh(laminate(member, book, _turned_along(along, deg)))), abs(deg))
            if best is None or tried < best[0]:
                best = (tried, deg)
    return best[1]


def turned(member: Member, deg: float) -> Member:
    """The line with its section turned `deg` about its centre line, the same turn at every anchor: each anchor's facing is the frame the solids use there (`BezierPath`'s station), turned, so the line keeps the twist it has.

    The sign, which the table's `reshape --turn=<degrees>` matches: a positive turn takes the
    depth axis towards the width axis (d' = d cos + w sin, w' = w cos - d sin, where width is depth
    cross tangent): a left-handed turn about the way the line runs, so anticlockwise seen from
    behind the start, looking the way it runs (and so `turned(line, -deg)` undoes it). The turn offer's command gives `deg` to one decimal."""
    path, c, s_ = member.path, math.cos(math.radians(deg)), math.sin(math.radians(deg))
    anchors = []
    for i, a in enumerate(path.anchors):
        st = path.station_at(path._lengths[i * BezierPath.TABLE_STEPS])
        anchors.append(Anchor(a.co, a.handle_left, a.handle_right, tuple(c * d + s_ * w for d, w in zip(st.depth_axis, st.width_axis))))
    return replace(member, path=path_of(anchors))


def off_plane(member: Member) -> tuple[float, tuple, tuple]:
    """How far a line's centre line leaves its own best plane, in mm, and that plane (a point on it and its normal), as bower/pieces.py finds them."""
    from . import pieces  # numpy, and only where a line is weighed for its plane

    origin, rot = pieces.frame(member)
    flat = pieces._flat(member, origin, rot)
    return float(max(abs(p[2]) for p in flat)) * 1000.0, tuple(float(c) for c in origin), tuple(float(c) for c in rot[2])


def laid_flat(member: Member, point: tuple, normal: tuple) -> Member:
    """The line with its anchors and handles moved square into a plane (a Bezier curve so moved lies in it, and its ends, on the plane already, stay), each anchor facing as it did."""
    def into(p):
        off = dot(tuple(a - b for a, b in zip(p, point)), normal)
        return tuple(a - off * n for a, n in zip(p, normal))

    return replace(member, path=path_of(Anchor(into(a.co), into(a.handle_left), into(a.handle_right), a.depth_axis) for a in member.path.anchors))


def faced_to(member: Member, normal: tuple, square: bool = False) -> Member:
    """The line faced to a plane at every anchor: its depth in the plane, square to the curve (or, `square`, along the plane's normal), on the side it faced before.

    Between anchors the solids' frame blends the anchors' facings, so a curve in the plane with
    its depth in the plane keeps it there all along, and bends in its depth alone.
    """
    path, anchors = member.path, []
    for i, a in enumerate(path.anchors):
        st = path.station_at(path._lengths[i * BezierPath.TABLE_STEPS])
        d = normal if square else cross(normal, st.tangent)
        if norm(d) < 1e-9:
            return member  # the curve runs square to the plane there: no way to face it in the plane
        d = unit(d)
        anchors.append(Anchor(a.co, a.handle_left, a.handle_right, d if dot(d, st.depth_axis) >= 0.0 else mul(d, -1.0)))
    return replace(member, path=path_of(anchors))


def _moved_mm(a: Member, b: Member, samples: int = 40) -> float:
    """The most any point of one curve is from the point as far along the other, in mm."""
    return max(math.dist(a.path.point_at(k / samples), b.path.point_at(k / samples)) for k in range(samples + 1)) * 1000.0


def _takes(found: dict) -> str:
    """What a rib takes each way, in a phrase."""
    parts = []
    for way, side, _, word in WAYS:
        w = found[way]
        boards_ = f"one {ONE[word]}" if w["count"] == 1 else f"{w['count']} {word}"
        if w["says"] == "no":
            parts.append(f"more than any rule in the book allows in its {side}")
        elif w["says"] == "fine":
            parts.append(f"the line's own {boards_} of {w['mm']:.0f} mm in its {side}")
        else:
            parts.append(f"{boards_} of {w['mm']:.0f} mm in its {side}" + (" (by the loosest rule only)" if w["by"] == "bend.least_ratio" else ""))
    return " and ".join(parts)


def _hanging(s: Structure | None, line_id: str) -> str:
    """What is on a line that a turn of its section moves, by name, as one clause; empty where nothing is (or no structure is given).

    The structure's own statements only: its stated meetings, the stems trained along it and the
    face each is on, the cables on it, the bonds and sensors on it, and its feet.
    """
    if s is None:
        return ""
    names = lambda xs: xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]  # noqa: E731
    parts = []
    met = [m.get("id") for m in s.meetings if isinstance(m, dict) and any(isinstance(j, dict) and j.get("line") == line_id for j in m.get("joins") or [])]
    if met:
        parts.append(f"it is in {names(met)}")
    for m in s.living_members:
        if isinstance(m, dict) and m.get("along") == line_id:
            parts.append(f"{m.get('id')} is trained on its {m.get('side')} face" if m.get("side") else f"{m.get('id')} is trained along it")
    for c in s.cables:
        if not isinstance(c, dict):
            continue
        if c.get("kind") == "along" and c.get("line") == line_id:
            parts.append(f"cable {c.get('id')} runs on its {c.get('side')}" if c.get("side") else f"cable {c.get('id')} runs along it")
        elif c.get("kind") == "span" and any(isinstance(e, dict) and e.get("line") == line_id for e in c.get("ends") or []):
            parts.append(f"cable {c.get('id')} is fixed to it")
    bonds = [b.get("id") for b in s.bonds if isinstance(b, dict) and any(isinstance(j, dict) and j.get("line") == line_id for j in b.get("joins") or [])]
    if bonds:
        parts.append(f"bond{'s' if len(bonds) > 1 else ''} {names(bonds)} join{'' if len(bonds) > 1 else 's'} it")
    sensors = [x.get("id") for x in s.sensors if isinstance(x, dict) and x.get("on") == line_id]
    if sensors:
        parts.append(f"sensor{'s' if len(sensors) > 1 else ''} {names(sensors)} {'are' if len(sensors) > 1 else 'is'} on it")
    feet = [f.get("id") for f in s.feet if isinstance(f, dict) and f.get("line") == line_id]
    if feet:
        parts.append(f"it stands on {names(feet)}")
    if not parts:
        return ""
    return names(parts) + (": each would have to be looked at again" if len(parts) > 1 or met and len(met) > 1 else ": it would have to be looked at again")


SECTION_STEP_MM = 5.0  # a slimmer section is offered in whole steps of this: a choice of this tool
LEAST_DEPTH = "section.least_depth_mm"  # what the book would call the least depth a rib may be made to, where it has one
SLIMMER_UNSEEN = "a slimmer rib moves more: try it and read what the sieve says"


def in_one_plane(line: Member, book: Book) -> dict:
    """The line laid in its own best plane and faced to it, exactly as the making check's plane offer tries it (`reshape --flat`).

    Where its centre line leaves that plane by more than one flat bed forms (pieces.FLAT_BED_MM),
    its anchors and handles are moved square into the plane, its ends kept; then every anchor is
    faced with its depth in the plane, square to the curve, or (where that takes less by this
    check) with its width in it. Gives {"member": the line so laid, "laid": whether the curve
    was moved, "square": whether its width (not its depth) lies in the plane, "plane_point",
    "plane_normal", "out_of_plane_mm": how far it left the plane before, "moved_mm": the most
    any point of it moved, "then": what this check's laminating says of it}.
    """
    from .pieces import FLAT_BED_MM  # one flat bed forms a centre line within this of its plane: bower/pieces.py's choice, not a figure of the making line

    out_mm, point, normal = off_plane(line)
    leaves = out_mm > FLAT_BED_MM
    flat = laid_flat(line, point, normal) if leaves else line
    tried = []
    for square in (False, True):
        member = faced_to(flat, normal, square)
        then = laminate(member, book)
        tried.append((_key(weigh(then)), square, member, then))
    _, square, member, then = min(tried, key=lambda x: x[:2])
    return {"member": member, "laid": leaves, "square": square, "plane_point": tuple(point), "plane_normal": tuple(normal), "out_of_plane_mm": out_mm, "moved_mm": _moved_mm(line, member), "then": then}


def flattened(line: Member, book: Book | None = None) -> Member:
    """The line as `reshape --flat` makes it: `in_one_plane(line, book)["member"]`, with the making book this checkout has where none is given (the plane offer of the check tried exactly this)."""
    if book is None:
        from .pieces import making_book

        book = making_book()
        if book is None:
            raise ValueError("there is no book of making figures, so which way to face a line laid in its plane cannot be chosen")
    return in_one_plane(line, book)["member"]


_RESHAPE_ARGS: dict = {}  # what table.py's reshape takes, kept by the file's size and time of change: read again whenever it changes


def _reshape_takes(arg: str) -> bool:
    """Whether the table's reshape takes this argument yet: read from table.py's text, not imported."""
    import ast
    from pathlib import Path

    path = Path(__file__).with_name("table.py")
    try:
        st = path.stat()
        key = (st.st_size, st.st_mtime_ns)
        if _RESHAPE_ARGS.get("key") != key:
            tree = ast.parse(path.read_text(encoding="utf-8"))
            args = {a.arg for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "reshape" for a in n.args.args + n.args.kwonlyargs}
            _RESHAPE_ARGS.clear()
            _RESHAPE_ARGS.update(key=key, args=args)
    except (OSError, SyntaxError):
        return False
    return arg in _RESHAPE_ARGS["args"]


_JOIN_ARGS: dict = {}  # the same of the table's join


def join_takes_fit() -> bool:
    """Whether the table's join takes --fit yet (its `join` has a `fit` argument): read from table.py's text, not imported. Until it does, a fit is offered in words only."""
    import ast
    from pathlib import Path

    path = Path(__file__).with_name("table.py")
    try:
        st = path.stat()
        key = (st.st_size, st.st_mtime_ns)
        if _JOIN_ARGS.get("key") != key:
            tree = ast.parse(path.read_text(encoding="utf-8"))
            args = {a.arg for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "join" for a in n.args.args + n.args.kwonlyargs}
            _JOIN_ARGS.clear()
            _JOIN_ARGS.update(key=key, args=args)
    except (OSError, SyntaxError):
        return False
    return "fit" in _JOIN_ARGS["args"]


def join_takes_uncut() -> bool:
    """Whether the table's join can state a binding with nothing cut (its `join` has an `uncut` argument, written as `"cut": "none"` on the meeting): read from table.py's
    text, not imported. Until it can, that way is said in words, not offered as a move."""
    join_takes_fit()  # reads join's arguments, kept by the file's size and time
    return "uncut" in (_JOIN_ARGS.get("args") or ())


def _binding_note(s: Structure, m: dict, details, joined, where: dict) -> tuple[str, dict, list]:
    """The unknown of a binding not made in the shop (where it is glued flank to flank, nothing cut): (text, figures, moves). Glue is only for the shop, so what holds it is
    not known, and so neither is what each timber is cut for. What can be stated: bolts through both flanks (the catalogue's that fit the wood, offered as commands), made in
    the shop instead (glued: then the two travel joined), or bound as they lie with nothing cut (a strap or a lashing: offered once the table's join can state it)."""
    mid = m.get("id")
    a, b = (e["line"] for e in m["joins"])
    on = ("made on site" if where["stated"] else "where it is made not stated, so taken as made on site, as it joins two pieces that travel apart" if where["made"] == "site"
          else "where it is made not stated (a binding is glued only where the design says the shop)")
    text = (f"{mid}: {a} and {b} are bound, {on}, and nothing is glued but in the shop: what holds them (bolts through both flanks, or a strap or lashing with nothing cut) is not stated, "
            "so what each timber is cut for is not known")
    fit = bolts_that_fit(s, m, details)
    no_bolt = _bolt_words(fit)
    if no_bolt:
        text += f". {no_bolt}"
    moves = _bolt_moves(fit, lambda bolt, n: joined(m, **{"with": bolt, "count": n}), tried=lambda bolt, n: _bolts_new_noes(s, m, details, bolt, n))
    if join_takes_uncut():
        moves.append({"do": "join", "words": f"Bind them as they lie, with nothing cut (a strap or a lashing): neither {a} nor {b} is cut for it. What binds them, and whether it holds, the book does not say.",
                      "command": joined(m, uncut="yes")})
    else:
        text += ". Bound as they lie with nothing cut (a strap or a lashing) cannot be stated yet: the table's join has no way to say it"
    import copy

    from . import pieces as P

    s2 = copy.copy(s)
    s2.meetings = [dict(x, made="shop") if isinstance(x, dict) and x.get("id") == mid else x for x in s.meetings]
    try:
        piece = P.joined_piece(s2, mid)  # what travelling joined does to the piece: the travel check's own box of it
    except Exception:  # noqa: BLE001 - the box is said where it can be measured; the move stands without it
        piece = None
    travel = f"{piece['words']}" if piece else f"{a} and {b} then travel joined, as one piece"
    moves.append({"do": "join", "words": f"Put it together in the shop{' instead' if where['stated'] else ''}, glued flank to flank, with nothing cut: {travel}.", "command": joined(m, made="shop"),
                  **({"piece_box_m": piece["box_m"]} if piece else {})})
    return text, {"bolts_fit": [{k: f[k] for k in ("bolt", "most")} for f in fit["fit"]]}, moves


def reshape_takes_section() -> bool:
    """Whether the table's reshape takes --section yet (its `reshape` has a `section` argument): read from table.py's text, not imported."""
    return _reshape_takes("section")


def _slimmer(line: Member, found: dict, book: Book, folder, then_words, best) -> tuple | None:
    """A slimmer section for a rib whose depth forces thin lamellae: the deepest that takes the line's own standard lamella at its tightest bend, its curve and facing kept. Tried against this check before it is offered; (sentence, move, key) or None."""
    w = found["deep"]
    if w["says"] == "fine" or w["radius_m"] is None:
        return None
    t = book.value("lamella.standard_mm") / 1000.0
    depth = line.depth
    if LEAST_DEPTH in book:
        floor, floor_words = book.value(LEAST_DEPTH) / 1000.0, f"no shallower than the book's least depth, {book.value(LEAST_DEPTH):.0f} mm"
    else:
        floor, floor_words = depth / 2.0, f"the book has no least depth for a rib, so no section under half its present depth ({depth * 500.0:.0f} mm) is offered"
    d = None
    for n in range(math.floor(depth * 1000.0 / SECTION_STEP_MM - 1e-9), 0, -1):  # the deepest, in whole steps under the present depth, whose own lamellae bend within the fine rule at its tightest
        x = n * SECTION_STEP_MM / 1000.0
        if x < floor - 1e-9:
            break
        if boards(w["radius_m"] - x / 2.0, x, t * 1000.0, book)["says"] == "fine":
            d = x
            break
    if d is None:
        return None
    k = boards(None, d, t * 1000.0, book)["count"]
    t = d / k
    member = replace(line, depth=d)
    then = laminate(member, book)
    wd = weigh(then)
    if then["deep"]["says"] != "fine" or _key(wd) >= best:
        return None
    size = f"{line.width * 1000.0:.0f}x{d * 1000.0:.0f}"
    words = (f"Make its section {size} mm (from {line.width * 1000.0:.0f}x{depth * 1000.0:.0f}), its curve and facing kept: its own {k} {'lamella' if k == 1 else 'lamellae'} of {t * 1000.0:.0f} mm "
             f"bend to its tightest within the fine rule; {then_words(then, wd)}. {floor_words[0].upper() + floor_words[1:]}. The standing sieve has not seen it: {SLIMMER_UNSEEN}.")
    move = {"do": "reshape", "line": line.id, "section_mm": [round(line.width * 1000.0, 1), round(d * 1000.0, 1)], "then": {"says": then["says"], **{k_: v for k_, v in wd.items() if k_ != "rank"}}, "words": words}
    if reshape_takes_section():
        move["command"] = f"python -m bower.table reshape {folder} {line.id} --section={size}"
    return f"With a slimmer section, {size} mm, it would take {_takes(then)}.", move, _key(wd)


def _family(s: Structure | None, line_id: str) -> int:
    """How many lines a move on this one changes: it and each copy of it in the other modules of its type (the table's reshape changes them all)."""
    if s is None:
        return 1
    from . import structure

    pairs = s.made.get("table", {}).get("copies") if isinstance(s.made, dict) else None
    copies = structure.copies(s) if pairs is None else pairs
    first = next((k for k, v in copies.items() if any(c == line_id for c, _ in v)), line_id)
    return 1 + len(copies.get(first, ()))


def _keeping(line: Member, found: dict, book: Book, along: list, folder, s: Structure | None = None) -> tuple[list, list]:
    """What would take less and keep the curve: sentences for the note, and moves, each tried against this check before it is offered."""
    now = weigh(found)
    said, moves, best = [], [], _key(now)
    glue_now = "it cannot be counted" if now["glue_lines"] is None else f"as drawn it takes {now['glue_lines']}"

    def then_words(then: dict, w: dict, curve: str = "the same curve") -> str:
        glue = "" if w["glue_lines"] is None else f"; {w['glue_lines']} glue lines, where {glue_now}"
        return f"{curve} then takes {_takes(then)}, and this check would say {then['says']}{glue}"

    family = _family(s, line.id)

    def would(w: dict) -> dict:
        """What the move would do to the whole structure, as figures: the change in its glue lines (the line and each copy of it), negative for fewer; None where either cannot be counted."""
        if w["glue_lines"] is None or now["glue_lines"] is None:
            return {"glue-lines": None}
        return {"glue-lines": (w["glue_lines"] - now["glue_lines"]) * family}

    hanging = _hanging(s, line.id)
    deg = best_turn(line, book, along)
    if abs(deg) >= TURN_LEAST_DEG:
        member = turned(line, deg)
        then = laminate(member, book)
        w = weigh(then)
        width_into_depth = found["wide"]["says"] != "fine" and then["wide"]["says"] == "fine"
        if _key(w) < best:
            best = _key(w)
            said.append(f"Turned {abs(deg):.0f} degrees about its centre line" + (", which puts the bend in its width into its depth," if width_into_depth else "") + f" the same curve would take {_takes(then)}.")
            moves.append({"do": "reshape", "line": line.id, "turn_deg": round(deg, 1), "then": {"says": then["says"], **{k: v for k, v in w.items() if k != "rank"}}, "would": would(w),
                          "command": f"python -m bower.table reshape {folder} {line.id} --turn={deg:.1f}",
                          "words": f"Turn its section {abs(deg):.0f} degrees about its centre line: {then_words(then, w)}" + (f". Turning it moves what is on it: {hanging}." if hanging else ".")})
        elif found["wide"]["says"] != "fine":
            said.append(f"Turning its section {abs(deg):.0f} degrees to put the bend in its width into its depth does not help: it would then take {_takes(then)}.")
    elif found["wide"]["says"] != "fine":  # the turn that would put the bend in its width into its depth, tried and said
        then = laminate(turned(line, 90.0), book)
        said.append(f"Turning its section 90 degrees to put the bend in its width into its depth does not help: it would then take {_takes(then)}.")
    from .pieces import FLAT_BED_MM  # one flat bed forms a centre line within this of its plane: bower/pieces.py's choice, not a figure of the making line

    laid = in_one_plane(line, book)
    out_mm, normal, leaves, square, member, then = laid["out_of_plane_mm"], laid["plane_normal"], laid["laid"], laid["square"], laid["member"], laid["then"]
    if leaves:
        said.append(f"Its centre line leaves its own plane by up to {out_mm:.0f} mm, and a rib in one plane bends one way only.")
    if _key(weigh(then)) < best:
        w = weigh(then)
        anchors = [[[round(c, 5) + 0.0 for c in p] for p in (a.co, a.handle_left, a.handle_right)] + [[round(c, 6) + 0.0 for c in a.depth_axis]] for a in member.path.anchors]
        facing = "its width" if square else "its depth"
        if leaves:
            short = f"Laid in that plane with {facing} in it all along, it would take {_takes(then)}."
            words = f"Lay its curve in one plane (no point of it moved more than {laid['moved_mm']:.0f} mm, its ends kept) with {facing} in that plane all along"
        else:
            short = f"Faced to the plane of its curve, {facing} in it all along, it would take {_takes(then)}."
            words = f"Face its section to the plane of its curve, {facing} in it all along (where now it turns out of it)"
        said.append(short)
        move = {"do": "reshape", "line": line.id, "anchors": anchors, "flat": True,
                "plane_normal": [round(c, 4) + 0.0 for c in normal], "moved_mm": round(laid["moved_mm"], 1), "then": {"says": then["says"], **{k: v for k, v in w.items() if k != "rank"}}, "would": would(w),
                "words": f"{words}: {then_words(then, w, 'the curve' if leaves else 'the same curve')}."}
        if _reshape_takes("flat"):  # a command once the table's reshape lays a line in its plane as `in_one_plane` does
            move["command"] = f"python -m bower.table reshape {folder} {line.id} --flat"
        moves.append(move)
    slimmer = _slimmer(line, found, book, folder, then_words, best)
    if slimmer is not None:
        said.append(slimmer[0])
        moves.append({**slimmer[1], "would": would(slimmer[1]["then"])})
        best = min(best, slimmer[2])
    for way, side, standard, word in WAYS:
        w = found[way]
        if w["says"] == "fine" or (way == "deep" and slimmer is not None):
            continue
        half = w["size_mm"] / 2000.0
        slim = boards(w["radius_m"] - half / 2.0, half, book.value(standard), book)
        if slim["says"] == "fine":
            words = f"Made as two ribs of {half * 1000.0:.0f} mm in its {side}, laid together, each would take the line's own {slim['count']} {word} of {slim['mm']:.0f} mm in that way."
            said.append(words)
            moves.append({"do": "slimmer", "line": line.id, "way": way, "size_mm": round(half * 1000.0, 1), "words": words})
    return said, moves


CURES_KEY = "cures"  # on a note from a first pass (cures=False): its cures were not looked for yet, as the meetings and room checks mark it
CURES_NOT_YET = "not looked for yet"
EASE_MARGIN = 1.01  # an eased curve is drawn to bend no tighter than its target radius and this much more, so the file's rounding cannot tip it back: a choice of this tool
EASE_SAMPLES = 24  # each piece of a curve between two anchors is weighed at this many points when it is eased
EASE_HOLD_WEIGHT = 20.0  # a held station (a meeting, a cable's end, a tie) moved counts this many times as much as the line moving, where an eased curve cannot keep them all: a choice of this tool
EASE_HOLD_MM = 2.0  # and one moved no more than this is kept where it is: this tool's own figure
EASE_REACH_M = 0.5  # the furthest an eased curve's anchors and handles are moved: a choice of this tool
EASE_ITERATIONS = 120  # the most steps the search for an eased curve takes, each time it is asked
EASE_WHOLE_ANCHORS = 6  # a line of more anchors than this is eased only near where it bends too tight: moving them all is too long a search for a look
EASE_STAGES = 3  # where easing all the way at once finds nothing, it is eased in this many steps
EASE_FAR_M = 0.10  # a line moved further than this to ease its bend is a change to the design, said so: this tool's own figure (as for a cable's end, and a meeting's)


def _held(s: Structure | None, line_id: str, length: float) -> list:
    """What holds a line at a station between its ends, which an eased curve must keep in place: its stated meetings, the span cables fixed to it and its ties.
    [(what, station m)], those at an end left out (an eased curve keeps its ends)."""
    if s is None:
        return []
    out = []
    for m in s.meetings:
        for j in (m.get("joins") or []) if isinstance(m, dict) else []:
            if isinstance(j, dict) and j.get("line") == line_id and isinstance(j.get("at_m"), (int, float)):
                out.append((f"meeting {m.get('id')}", float(j["at_m"])))
    for c in s.cables:
        if isinstance(c, dict) and c.get("kind") == "span":
            for e in c.get("ends") or []:
                if isinstance(e, dict) and e.get("line") == line_id and isinstance(e.get("at_m"), (int, float)):
                    out.append((f"cable {c.get('id')}'s end", float(e["at_m"])))
    for t in s.ties:
        if isinstance(t, dict) and t.get("line") == line_id and isinstance(t.get("at_m"), (int, float)):
            out.append((f"tie {t.get('id')}", float(t["at_m"])))
    return [(w, a) for w, a in out if POINT_M / 4.0 < a < length - POINT_M / 4.0]


def _controls(path: BezierPath) -> np.ndarray:
    """A curve's control points, one row of four for each piece between two anchors."""
    a = path.anchors
    return np.array([[a[i].co, a[i].handle_right, a[i + 1].handle_left, a[i + 1].co] for i in range(len(a) - 1)], dtype=float)


_EASE_T = np.linspace(0.0, 1.0, EASE_SAMPLES + 1)
_U = 1.0 - _EASE_T
_W0 = np.stack([_U ** 3, 3 * _U ** 2 * _EASE_T, 3 * _U * _EASE_T ** 2, _EASE_T ** 3], axis=1)  # Bernstein weights of a cubic's point, its first and its second derivative
_W1 = np.stack([-3 * _U ** 2, 3 * _U ** 2 - 6 * _U * _EASE_T, 6 * _U * _EASE_T - 3 * _EASE_T ** 2, 3 * _EASE_T ** 2], axis=1)
_W2 = np.stack([6 * _U, -12 * _U + 6 * _EASE_T, 6 * _U - 12 * _EASE_T, 6 * _EASE_T], axis=1)


def _bez(ctrl: np.ndarray):
    """Points, first and second derivatives of each piece at the weighing points: arrays (pieces, samples, 3)."""
    return np.einsum("sk,pkd->psd", _W0, ctrl), np.einsum("sk,pkd->psd", _W1, ctrl), np.einsum("sk,pkd->psd", _W2, ctrl)


def _at_shares(pts: np.ndarray, shares) -> np.ndarray:
    """Points of a curve (its weighing points, in order) at shares of its length, measured along the chords between them."""
    flat = pts.reshape(-1, 3)
    run = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(flat, axis=0), axis=1))])
    at = np.asarray(shares, dtype=float) * run[-1]
    return np.stack([np.interp(at, run, flat[:, k]) for k in range(3)], axis=1)


NO_SCIPY_WORDS = "An eased curve was not looked for: this Python has no scipy (Blender's has none); the table run outside Blender looks for it."


def has_scipy() -> bool:
    """Whether scipy can be imported here: the search for an eased curve needs it, and Blender's own Python has none. Asked each time, never kept, so a test can hide it."""
    import importlib.util
    import sys

    if "scipy" in sys.modules or "scipy.optimize" in sys.modules:
        return sys.modules.get("scipy") is not None and sys.modules.get("scipy.optimize", True) is not None
    try:
        return importlib.util.find_spec("scipy") is not None
    except (ImportError, ValueError):
        return False


_EASED_KEPT: dict = {}  # each search's answer, by the line's exact anchors, section, the radii asked and what holds it: trial copies of a folder ask the same of every line they did not change


def _eased(line: Member, radii: dict, held: list):
    """`_search_eased`, kept in this process: the answer is the same for the same line, radii and holds, whatever folder it is asked from. Read-only."""
    key = json.dumps([[[a.co, a.handle_left, a.handle_right, a.depth_axis] for a in line.path.anchors], line.width, line.depth, sorted(radii.items()), held], default=repr)
    if key not in _EASED_KEPT:
        if len(_EASED_KEPT) > 512:
            _EASED_KEPT.clear()
        _EASED_KEPT[key] = _search_eased(line, radii, held)
    return _EASED_KEPT[key]


def _search_eased(line: Member, radii: dict, held: list):
    """The least change of a line's anchors that brings its bend in each way to no tighter than `radii` gives ({"deep": m, "wide": m}): its two end points kept, each
    anchor's handles kept in one line through it (so the curve has no kink), and each station of `held` kept where it is in space as nearly as can be (held as the table's
    moves hold it: at its share of the line's length). The change is weighed as how far any point of the line moves from where it was, at the same share of its length, the
    furthest counted most; a held station moved counts EASE_HOLD_WEIGHT times as much. Each way is measured against the line's section as it faces now at the same place.
    Gives {"anchors": [[point, left, right]], "moved_m": the furthest a point moves, "held_m": how far each held station moves} or None where no curve was found
    (or where this Python has no scipy: `_ease_offer` asks has_scipy first and says so)."""
    try:
        from scipy.optimize import minimize
    except ImportError:
        return None

    path = line.path
    a = path.anchors
    n = len(a)
    if n < 2:
        return None
    co = np.array([x.co for x in a], dtype=float)
    hl = np.array([x.handle_left for x in a], dtype=float)
    hr = np.array([x.handle_right for x in a], dtype=float)
    ratio = [float(np.linalg.norm(hl[i] - co[i]) / max(np.linalg.norm(hr[i] - co[i]), 1e-9)) for i in range(n)]

    def unpack(x):
        """Interior anchors: their point and their right handle's offset (the left handle opposite it, as long as it was in proportion); the first anchor: its right
        handle; the last: its left handle. The two outer handles stay as they were beside their points, which do not move."""
        c, l_, r_ = co.copy(), hl.copy(), hr.copy()
        k = 0
        for i in range(n):
            if 0 < i < n - 1:
                c[i] = x[k:k + 3]
                k += 3
            d = x[k:k + 3]
            k += 3
            if i < n - 1:
                r_[i] = c[i] + d
                if i > 0:
                    l_[i] = c[i] - ratio[i] * d
            else:
                l_[i] = c[i] + d
        return c, l_, r_

    x0, owner = [], []  # owner: which anchor each figure of x belongs to
    for i in range(n):
        if 0 < i < n - 1:
            x0 += list(co[i])
            owner += [i] * 3
        x0 += list((hr[i] - co[i]) if i < n - 1 else (hl[i] - co[i]))
        owner += [i] * 3
    x0, owner = np.array(x0), np.array(owner)

    def ctrl_of(x):
        c, l_, r_ = unpack(x)
        return np.array([[c[i], r_[i], l_[i + 1], c[i + 1]] for i in range(n - 1)])

    # the control points are an affine map of x, so the weighing points and their derivatives are too: found once, then each step is a product
    base = ctrl_of(x0)
    probe = np.stack([(ctrl_of(x0 + e) - base).reshape(-1) for e in np.eye(len(x0))], axis=1)  # d(control points)/dx

    def linear(w):
        """The affine map from x to points weighted by w (samples x 4) on every piece: (matrix (pieces*samples*3, len x), offset)."""
        m = np.einsum("sk,pkdv->psdv", w, probe.reshape(n - 1, 4, 3, -1)).reshape(-1, len(x0))
        return m, np.einsum("sk,pkd->psd", w, base).reshape(-1) - m @ x0

    P, p0 = linear(_W0)
    D1, d10 = linear(_W1)
    D2, d20 = linear(_W2)
    length = path.length
    was = (P @ x0 + p0).reshape(-1, 3)
    run = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(was, axis=0), axis=1))])
    frames = [path.station_at(min(length, float(r) * length / max(run[-1], 1e-9))) for r in run]
    depth = np.array([st.depth_axis for st in frames], dtype=float)
    width = np.array([st.width_axis for st in frames], dtype=float)
    # a held station is weighed at the place on its piece where it is now (its share of the length, by the chords): near enough for a search, and the offer measures it exactly after
    pins = [h[1] / length for h in held]
    hold_rows = []
    for f in pins:
        k = int(min(max(np.searchsorted(run, f * run[-1]) - 1, 0), len(run) - 2))
        g = (f * run[-1] - run[k]) / max(run[k + 1] - run[k], 1e-12)
        hold_rows.append((k, g))
    H = np.zeros((3 * len(pins), len(x0)))
    h0 = np.zeros(3 * len(pins))
    for j, (k, g) in enumerate(hold_rows):
        for d in range(3):
            H[3 * j + d] = (1 - g) * P[3 * k + d] + g * P[3 * (k + 1) + d]
            h0[3 * j + d] = (1 - g) * p0[3 * k + d] + g * p0[3 * (k + 1) + d]
    pinned = H @ x0 + h0
    most = {w: 1.0 / (r * EASE_MARGIN) for w, r in radii.items()}
    scale = max(length, 1e-6)
    soft = 0.001 / scale  # a millimetre: the furthest and the held are measured smoothly below it, so the search can start from the line as it is

    def moved(x):
        return np.linalg.norm((P @ x + p0).reshape(-1, 3) - was, axis=1)

    def held_moved(x):
        return np.linalg.norm((H @ x + h0 - pinned).reshape(-1, 3), axis=1) if pins else np.zeros(0)

    def objective(x):
        dv = ((P @ x + p0).reshape(-1, 3) - was) / scale
        r = np.linalg.norm(dv, axis=1)
        g8 = np.mean(r ** 8) + soft ** 8
        f = g8 ** 0.125
        grad = (g8 ** -0.875) * ((r ** 6)[:, None] * dv).reshape(-1) @ P / (len(r) * scale)
        if pins:
            hv = (H @ x + h0 - pinned) / scale
            q = np.sqrt(np.sum(hv ** 2) + soft ** 2)
            f += EASE_HOLD_WEIGHT * q
            grad = grad + EASE_HOLD_WEIGHT * (hv @ H) / (q * scale)
        f += 1e-3 * float(np.mean((x - x0) ** 2)) / scale ** 2
        grad = grad + 2e-3 * (x - x0) / (len(x0) * scale ** 2)
        return float(f), grad

    def bend_room(x):
        d1, d2 = (D1 @ x + d10).reshape(-1, 3), (D2 @ x + d20).reshape(-1, 3)
        sp = np.maximum(np.linalg.norm(d1, axis=1), 1e-9)
        t = d1 / sp[:, None]
        k = (d2 - np.sum(d2 * t, axis=1)[:, None] * t) / sp[:, None] ** 2  # the bend, as a vector towards the inside
        out = []
        for way, axis in (("deep", depth), ("wide", width)):
            ax = axis - np.sum(axis * t, axis=1)[:, None] * t
            ax = ax / np.maximum(np.linalg.norm(ax, axis=1), 1e-9)[:, None]
            out.append((most[way] - np.abs(np.sum(k * ax, axis=1))) / most[way])
        return np.concatenate(out)

    reach = min(EASE_REACH_M, length / 3.0)  # no anchor or handle is moved further than this: an easing, not a new line
    goal = dict(most)

    def search(start, free):
        """The search over the figures of the anchors in `free` only, the rest held as they are."""
        idx = np.flatnonzero(np.isin(owner, sorted(free)))
        if not len(idx):
            return None

        def full(y):
            x = start.copy()
            x[idx] = y
            return x

        def obj(y):
            f, g = objective(full(y))
            return f, g[idx]

        moving = np.zeros((2, n - 1, EASE_SAMPLES + 1), dtype=bool)  # only the pieces whose anchors move are weighed: the rest bend as they did
        moving[:, [i for i in range(n - 1) if i in free or i + 1 in free]] = True
        moving = moving.reshape(-1)
        try:
            y = minimize(obj, start[idx], jac=True, method="SLSQP", bounds=[(x0[k] - reach, x0[k] + reach) for k in idx],
                         constraints=[{"type": "ineq", "fun": lambda y: bend_room(full(y))[moving]}], options={"maxiter": EASE_ITERATIONS, "ftol": 1e-9}).x
        except (ValueError, np.linalg.LinAlgError):
            return None
        return full(y)

    def fits(x):
        return x is not None and np.all(np.isfinite(x)) and bend_room(x).min() >= -1e-4

    room = bend_room(x0).reshape(2, n - 1, -1)
    tight = sorted({i for i in range(n - 1) if room[:, i].min() < 0.0})  # the pieces that bend too tight now
    near = {j for i in tight for j in (i, i + 1)}  # first only the anchors at their ends move, then one more each side, then all
    tried, x = [], None
    wider = {j for i in near for j in (i - 1, i, i + 1) if 0 <= j < n}
    for free in (near, wider) + ((set(range(n)),) if n <= EASE_WHOLE_ANCHORS else ()):
        if free in tried:
            continue
        tried.append(free)
        x = search(x0, free)
        if fits(x):
            break
    if not fits(x) and n <= EASE_WHOLE_ANCHORS:  # eased in stages, each from the last, where the whole way at once is too far for the search
        now = {}
        flat_room = bend_room(x0)
        half = len(flat_room) // 2
        for k, part in (("deep", flat_room[:half]), ("wide", flat_room[half:])):
            now[k] = goal[k] * (1.0 - float(part.min()))  # the tightest it bends now in that way, as a bend
        x = x0
        for j in range(1, EASE_STAGES + 1):
            for k in goal:
                most[k] = goal[k] if now[k] <= goal[k] else now[k] * (goal[k] / now[k]) ** (j / EASE_STAGES)
            got = search(x, set(range(n)))
            if got is None:
                break
            x = got
        most.update(goal)
    if not fits(x):
        return None
    c, l_, r_ = unpack(x)
    return {"anchors": [[list(c[i]), list(l_[i]), list(r_[i])] for i in range(n)], "moved_m": float(moved(x).max()), "held_m": [float(v) for v in held_moved(x)]}


def _eased_member(line: Member, anchors: list) -> Member:
    """The line on eased anchors, each faced as the table's reshape faces an anchor given its facing: the way it faced, turned square to the new curve; to the file's own figures."""
    out = []
    for a, (c, l_, r_) in zip(line.path.anchors, anchors):
        way = unit(tuple(q - p for p, q in zip(l_, r_)))
        d = unit(reject(a.depth_axis, way))
        out.append([[round(v, 5) + 0.0 for v in p] for p in (c, l_, r_)] + [[round(v, 6) + 0.0 for v in d]])
    return replace(line, path=path_of([Anchor(*(tuple(p) for p in x)) for x in out])), out


def _play_poor_mm() -> float:
    from .pieces import PLAY_POOR_MM

    return PLAY_POOR_MM


def _slots_looser(s: Structure, line: Member, member: Member) -> list:
    """The stated laps on a line whose straight slot would fit worse with the line reshaped (and its copies after it), past the poor-fit figure where it was not:
    [(meeting, piece, play mm before, play mm after)]. Only the pieces in a lap with it are looked at."""
    import copy

    from . import pieces as P

    laps = [m for m in s.meetings if isinstance(m, dict) and m.get("what") == "lap" and any(isinstance(j, dict) and j.get("line") == line.id for j in m.get("joins") or [])]
    if not laps:
        return []
    names = {j.get("line") for m in laps for j in m.get("joins") or [] if isinstance(j, dict)}
    s2 = copy.copy(s)
    s2.lines = _with_copies(s, line.id, member)

    from .structure import as_filed, meeting_faults

    def plays(x: Structure) -> dict:
        """Each notch's play in those pieces as its record carries it (machine_features' play_mm), read from the notch alone: a piece's holes and fixings are not worked out."""
        out = {}
        filed = {m.id: as_filed(m) for m in x.lines}
        for piece in (m for m in x.lines if m.id in names):
            for st in x.meetings:
                if not isinstance(st, dict) or st.get("what") != "lap" or not any(isinstance(j, dict) and j.get("line") == piece.id for j in st.get("joins") or []) or meeting_faults(st, filed):
                    continue
                notch, _ = P._notch_or_alone(x, st, piece.id)
                if notch is not None:
                    out[(st["id"], piece.id)] = round((notch["walls"]["play_m"] if notch.get("walls") is not None else notch["play_m"]) * 1000.0, 2)
        return out

    try:
        before, after = plays(s), plays(s2)
    except Exception:  # noqa: BLE001 - a piece the maker's check cannot cut is its own note; it says nothing here
        return []
    poor = _play_poor_mm()
    return sorted((mid, piece, before.get((mid, piece), 0.0), v) for (mid, piece), v in after.items() if v > poor and before.get((mid, piece), 0.0) <= poor)


TURN_SAME_DEG = 1.0  # two laps of one timber whose square turns are within this of each other are met by one turn (their mean): a choice of this tool
TURN_MOST_DEG = 45.0  # the turn to square a timber in a notch is looked for within this either way


def _lean_in(member: Member, at: float, n) -> float:
    """How far, in degrees, a timber's side faces lean from square to a notch's floor at `at` along it (`n` the notch's normal): the side faces are the pair more across the notch."""
    from . import pieces as P
    from .structure import as_filed

    st = as_filed(member).path.station_at(at)
    n = np.asarray(n, dtype=float)
    across = P._unit(np.cross(n, np.asarray(st.tangent)))
    wide = abs(float(np.dot(st.width_axis, across))) >= abs(float(np.dot(st.depth_axis, across)))
    side = np.asarray(st.width_axis if wide else st.depth_axis)
    return math.degrees(math.asin(max(-1.0, min(1.0, float(np.dot(side, n))))))


def _square_turn(member: Member, at: float, n) -> float:
    """The turn of a timber's section about its centre line (as `turned` takes it) that stands its side faces square to a notch's floor at `at`, within TURN_MOST_DEG.

    The notch's normal is square to the timber's centre line, so a turn about that line changes the lean by as much: a secant on the signed lean finds it in a few tries.
    A side face that changes over to the other pair partway is caught by the last try being judged, not trusted."""
    f = lambda d: _lean_in(member if d == 0.0 else turned(member, d), at, n)  # noqa: E731
    a, fa = 0.0, f(0.0)
    if abs(fa) < 1e-3:
        return 0.0
    b = max(-TURN_MOST_DEG, min(TURN_MOST_DEG, fa))
    fb = f(b)
    if abs(fb) > abs(fa):  # the turn runs the other way to the lean's sign
        b = -b
        fb = f(b)
    for _ in range(8):
        if abs(fb) < 1e-3 or abs(fb - fa) < 1e-12:
            break
        a, fa, b = b, fb, max(-TURN_MOST_DEG, min(TURN_MOST_DEG, b - fb * (b - a) / (fb - fa)))
        fb = f(b)
    return b if abs(fb) < abs(fa) else a


def turn_to_square(s: Structure, meeting_id: str, piece: str, book: Book | None, table: str = "python -m bower.table", folder_word: str | None = None, memo: dict | None = None) -> tuple[dict | None, str]:
    """For a stated lap whose straight slot in `piece` is loose: the turn of the OTHER timber's section, the same all along, that stands it square in `piece`'s notch,
    tried by laminate and by the meetings check before it is offered. Gives (the move, or None, and what the note says of it besides: why none is offered).

    Offered only where the turned timber laps one timber, or two whose notches want the same turn within TURN_SAME_DEG (their mean is offered); never where the
    turn makes its laminate verdict worse or makes a new no where it meets the others. Twisting it between two laps that want different turns is not offered."""
    import copy

    from . import pieces as P
    from .structure import compass_of, faces

    folder_word = s.name if folder_word is None else folder_word
    lines = {m.id: m for m in s.lines}
    meeting = next((m for m in s.meetings if isinstance(m, dict) and m.get("id") == meeting_id), None)
    if meeting is None or piece not in lines:
        return None, ""
    plain = lambda m: {k: v for k, v in m.items() if k != "fit"}  # noqa: E731  - the straight slot's notch: where the turn is measured
    here = P.lap_notch(s, plain(meeting), piece)
    if here is None:
        return None, ""
    other = here["other"]
    member = lines[other]
    laps = [m for m in s.meetings if isinstance(m, dict) and m.get("what") == "lap" and any(isinstance(j, dict) and j.get("line") == other for j in m.get("joins") or [])]
    wants = []  # (meeting, the timber whose notch holds `other`, its notch, the turn that squares it there)
    for m in laps:
        partner = next((j["line"] for j in m["joins"] if j.get("line") != other), None)
        no = P.lap_notch(s, plain(m), partner) if partner in lines else None
        if no is None:
            continue
        wants.append((m["id"], partner, no, _square_turn(member, no["to_start_m"], no["normal"])))
    mine = next((w for w in wants if w[0] == meeting_id), None)
    if mine is None:
        return None, ""
    lean = _lean_in(member, here["to_start_m"], here["normal"])
    if abs(mine[3]) < TURN_LEAST_DEG:
        return None, f"Turning {other}'s section would not help: it stands within {TURN_LEAST_DEG:g} degree of square in {piece}'s notch already, and the play is from its curve."
    if len(wants) > 2:
        return None, f"No turn of {other}'s section is offered: it laps {len(wants)} timbers, and this check offers one turn for one or two laps only."
    if len(wants) == 2 and abs(wants[0][3] - wants[1][3]) > TURN_SAME_DEG:
        twist = "the book holds no figure for how fast a rib's section may turn along it (twist.most_deg_per_m)" if book is None or "twist.most_deg_per_m" not in book else "this check does not work out a twist"
        a, b = wants
        return None, (f"No turn of {other}'s section is offered: to sit square it would turn {abs(a[3]):.1f} degrees in {a[1]}'s notch ({a[0]}) and {abs(b[3]):.1f} degrees in {b[1]}'s ({b[0]})"
                      + (", the other way," if a[3] * b[3] < 0 else "") + f" and one turn cannot meet both. Twisting it between the two is not offered: {twist}.")
    deg = sum(w[3] for w in wants) / len(wants)
    if book is None:
        return None, f"Turning {other}'s section {abs(deg):.1f} degrees would stand it square in {piece}'s notch, but it is not offered: there is no making book here to try it against."
    memo = {} if memo is None else memo
    key = (other, round(deg, 1))
    if key not in memo:  # the trial, once for a timber and a turn however many of its notches ask
        t = turned(member, deg)
        s2 = copy.copy(s)
        s2.lines = _with_copies(s, other, t)
        now, then = laminate(member, book), laminate(t, book)
        new = []
        if _key(weigh(then))[0] <= _key(weigh(now))[0] and len(s.lines) > 1:
            new = [n for k, n in _meetings_nos(s2, other).items() if k not in _meetings_nos(s, other)]
        worse = _slots_looser(s, member, t) if not new and _key(weigh(then))[0] <= _key(weigh(now))[0] else []
        memo[key] = (s2, now, then, new, worse)
    s2, now, then, new, worse = memo[key]
    w0, w1 = weigh(now), weigh(then)
    poor = P.PLAY_POOR_MM
    glue = ""
    if w1["glue_lines"] is not None and w0["glue_lines"] is not None and w1["glue_lines"] != w0["glue_lines"]:
        glue = f"{abs(w1['glue_lines'] - w0['glue_lines'])} " + ("more" if w1["glue_lines"] > w0["glue_lines"] else "fewer") + " glue lines"
    tried = f"Turning {other} {abs(deg):.1f} degrees would square it in {piece}'s notch but"
    if _key(w1)[0] > _key(w0)[0]:
        return None, f"{tried} this check would then say {then['says']} of it where it says {now['says']}: not offered."
    if new:
        return None, f"{tried} make a new no where it meets the others ({new[0].get('short') or new[0]['text'][:120]}): not offered."
    lap = []  # the lap it hangs on, both its notches, after the turn
    for lid in (piece, other):
        after = P.lap_notch(s2, plain(meeting), lid)
        if after is not None:
            lap.append((lid, after["play_m"] * 1000.0))
    over = [(lid, p_) for lid, p_ in lap if p_ > poor]
    worse = [x for x in worse if x[0] != meeting_id]  # the lap it hangs on is said once, above
    if over or worse:
        why = []
        if over:
            why.append("still leave " + " and ".join(f"{p_:.1f} mm in {lid}'s notch" for lid, p_ in over))
        if worse:
            why.append("loosen " + " and ".join(f"{mid} in {p_} to {after:.1f} mm" for mid, p_, _b, after in worse))
        if glue:
            why.append(f"add {w1['glue_lines'] - w0['glue_lines']} glue lines" if w1["glue_lines"] > w0["glue_lines"] else f"take {glue}")
        return None, f"{tried} {', and '.join(why)}: not offered (a fit is within {poor:g} mm, this tool's own figure)."
    toward = -np.asarray(here["normal"], dtype=float)  # from the turned timber into the notch's floor
    face_at = lambda x: max(x["faces"], key=lambda f: sum(a * b for a, b in zip(x["faces"][f]["normal"], toward)))  # noqa: E731
    f0, f1 = faces(s, other, here["to_start_m"]), faces(s2, other, here["to_start_m"])
    face = face_at(f1)
    n0, n1 = f0["faces"][face]["normal"], f1["faces"][face]["normal"]
    turn_here = math.degrees(math.acos(max(-1.0, min(1.0, sum(a * b for a, b in zip(n0, n1)) / max(1e-12, math.hypot(*n0) * math.hypot(*n1))))))
    moved = [(f, compass_of(s, f0["faces"][f]["normal"]), compass_of(s2, f1["faces"][f]["normal"])) for f in f0["faces"]]
    moved = [(f, a, b) for f, a, b in moved if a != b]
    seen = (f"{other}'s faces turn {turn_here:.1f} degrees at the notch; " + ("to the nearest point of the compass each still looks where it did" if not moved else
            "; ".join(f"its {f} face then looks {b} where it looks {a}" for f, a, b in moved)) + f", and its {face} face lies on {piece}'s notch floor")
    fixed = [c.get("id") for c in s.cables if isinstance(c, dict) and ((c.get("kind") == "along" and c.get("line") == other)
                                                                      or (c.get("kind") == "span" and any(isinstance(e, dict) and e.get("line") == other for e in c.get("ends") or [])))]
    cables = ("" if not fixed else " Cable" + ("s " + ", ".join(fixed[:-1]) + " and " + fixed[-1] + " are" if len(fixed) > 1 else " " + fixed[0] + " is") + f" fixed to {other}'s faces and turn{'s' if len(fixed) == 1 else ''} with it.")
    said_laps = []  # what each lap of the turned timber is left with, both its notches, against what it was
    for mid, partner, _no, _d in wants:
        m_ = next(m for m in s.meetings if isinstance(m, dict) and m.get("id") == mid)
        pair = [(P.lap_notch(s, plain(m_), lid), P.lap_notch(s2, plain(m_), lid)) for lid in (partner, other)]
        if any(a is None or b is None for a, b in pair):
            continue
        pair = [(a["play_m"] * 1000.0, b["play_m"] * 1000.0) for a, b in pair]
        if not pair:
            continue
        figs = f"{pair[0][1]:.1f} mm in {partner}'s notch" + (f" and {pair[1][1]:.1f} in {other}'s, where it was {pair[0][0]:.1f} and {pair[1][0]:.1f}" if len(pair) == 2 else f", where it was {pair[0][0]:.1f}")
        if all(b <= poor for _a, b in pair):
            said_laps.append(f"{mid} comes within the fit ({figs})" if any(a > poor for a, _b in pair) else f"{mid} stays within the fit ({figs})")
        else:
            said_laps.append(f"{mid} stays loose ({figs}): this turn does not cure it")
    both = " " + ". ".join(said_laps) + "."
    costs = "" if not glue else f" Turned, it takes {_takes(then)} where it now takes {_takes(now)}: {glue}, and this check says " + (f"{then['says']} still." if then["says"] == now["says"] else f"{then['says']} where it said {now['says']}.")
    words = (f"Turn {other}'s section {abs(deg):.1f} degrees about its centre line so it sits square in {piece}'s notch: it leans {abs(lean):.1f} degrees there now. "
             f"That shows: {seen}.{both} A fit is within {poor:g} mm, this tool's own figure.{cables}{costs} Tried by laminate and the meetings check.")
    return {"do": "reshape", "line": other, "turn_deg": round(deg, 1), "play_mm": {lid: round(p_, 1) for lid, p_ in lap}, "then": {"says": then["says"], **{k: v for k, v in w1.items() if k != "rank"}}, "words": words,
            "command": f"{table} reshape {folder_word} {other} --turn={deg:.1f}"}, ""


def _ease_offer(line: Member, found: dict, book: Book, folder, s: Structure | None, aim: str = "fine") -> tuple[dict | None, str]:
    """A move that eases a rib's bend until the line's own boards take it each way (`aim` "fine"), or, where no rule allows its bend, only until it can be laminated at all
    (`aim` "at_all": each way that says no eased to the tightest any rule allows, the least change that cures the no): its ends kept, and what holds it between them
    (`_held`) kept in place where any curve can keep it, tried against this check. Gives (the move, or None, and what the note says of it besides)."""
    at_all = aim == "at_all"
    ways = [w for w, *_ in WAYS if found[w]["says"] == "no"] if at_all else [w for w, *_ in WAYS if found[w]["says"] != "fine"]
    if not ways:
        return None, ""
    radii = ({w: (found[w]["least_radius_m"] if w in ways else (found[w]["radius_m"] or 1e6) / EASE_MARGIN) for w, *_ in WAYS} if at_all  # the other way kept no tighter than it is
             else {w: found[w]["fine_from_radius_m"] for w, *_ in WAYS})
    radius = max(radii[w] for w in ways)
    sides = {w: s_ for w, s_, *_ in WAYS}
    to = " and ".join(f"{radii[w]:.2f} m in its {sides[w]}" for w in ways)  # what its own boards take, each way it bends too tight
    if not has_scipy():  # Blender's own Python: the search needs scipy, which the table's own process must never need
        return None, NO_SCIPY_WORDS
    held = _held(s, line.id, line.path.length)
    got = _eased(line, radii, held)
    if got is None:
        which = "its anchors" if len(line.path.anchors) <= EASE_WHOLE_ANCHORS else "the anchors near where it bends too tight (it has too many to move them all in a look)"
        return None, f"No change of {which} that keeps its ends was found that eases it to {to}."
    member, anchors = _eased_member(line, got["anchors"])
    then = laminate(member, book)
    if at_all and any(then[w]["says"] == "no" for w, *_ in WAYS):
        return None, f"Eased to {to} by moving its anchors, no rule in the book would allow it still, so that is not offered."
    if not at_all and any(then[w]["says"] != "fine" for w, *_ in WAYS):
        return None, f"Eased to {to} by moving its anchors, it would still not take its own boards, so that is not offered."
    if at_all:  # the rest of what the maker judges of one line, tried too: no new no in its twist or its length on the bed
        new = _line_noes(member, book) - _line_noes(line, book)
        if new:
            return None, f"Eased to {to}, it could be laminated, but its {' and '.join(sorted(new))} would then say no, so that is not offered."
    moved = _moved_mm(line, member) / 1000.0
    far = moved > EASE_FAR_M + 1e-9
    shift = []
    for what, at in held:  # how far each held thing moves on the curve as the file will hold it
        p = line.path.station_at(at).point
        q = member.path.station_at(min(member.path.length, at * member.path.length / line.path.length)).point
        shift.append((math.dist(p, q), what))
    off = sorted(((d, w) for d, w in shift if d * 1000.0 > EASE_HOLD_MM), reverse=True)
    names = lambda xs: (lambda u: u[0] if len(u) == 1 else ", ".join(u[:-1]) + " and " + u[-1])(list(dict.fromkeys(xs)))  # noqa: E731
    line_words = f"no point of the line moves more than {moved * 1000.0:.0f} mm, {'more than' if far else 'within'} the {EASE_FAR_M * 1000.0:.0f} mm this tool calls a change to the design"
    if off:
        return None, (f"No change of its curve was found that eases it to {to} and keeps {names([w for _, w in shift])} where {'it is' if len(shift) == 1 else 'they are'}. "
                      f"The least bad found: {line_words}, and it moves " + "; ".join(f"{w} {d * 1000.0:.0f} mm" for d, w in off) + ", so it is not offered.")
    w = weigh(then)
    worse = _slots_looser(s, line, member) if s is not None else []
    loose = ("" if not worse else " A straight slot would then fit worse: " + "; ".join(f"{mid} in {piece}, {after:.1f} mm of play where it was {before:.1f} mm" for mid, piece, before, after in worse)
             + f" (more than {_play_poor_mm():g} mm, this tool's own figure for a poor fit).")
    kept = f", and {names([x for _, x in shift])} kept where {'it is' if len(shift) == 1 else 'they are'} (within {EASE_HOLD_MM:.0f} mm)" if shift else ""
    cost = "" if not at_all or then["says"] == "fine" else " It still costs: thinner boards than the line's own, which you may accept."
    margin = f" ({(EASE_MARGIN - 1.0) * 100.0:.0f}% past that, this tool's own margin, so the file's rounding cannot tip it back)"
    words = (f"Ease {line.id}'s bend{' so it can be laminated at all' if at_all else ''}: it moves at most {math.ceil(moved * 1000.0 - 1e-6):.0f} mm, a change to its curve. Its anchors moved so it bends nowhere tighter than {to}{margin}, its ends kept{kept}; {line_words}. "
             f"Then it takes {_takes(then)}, {w['glue_lines']} glue lines.{cost}{loose} The look is the designer's to judge: try it and look.")
    move = {"do": "ease", "line": line.id, "way": ways[0] if len(ways) == 1 else "both", "radius_m": round(radius, 3), "radii_m": {w: round(radii[w], 3) for w in ways}, "anchors": anchors, "moved_mm": round(moved * 1000.0, 1), "far": far,
            "held": [x for _, x in shift], "then": {"says": then["says"], **{k: v for k, v in w.items() if k != "rank"}}, "words": words,
            "command": f"python -m bower.table reshape {folder} {line.id} --anchors='{json.dumps(anchors, separators=(',', ':'))}'"}
    return move, ""


def _own_boards(w: dict, side: str, own_mm: float) -> str:
    """The limit a costing way is weighed against, as a person can picture it: the boards the line makes that way of the section (how many, how thick, laid face to face
    through it), and the tightest radius such boards take without cost (laminate's fine_from_radius_m, by the book's bend.fine_ratio)."""
    n = w["default"]
    boards = f"{n} {w['word']} of {own_mm:.0f} mm" if n != 1 else f"one {w['word'][:-1]} of {own_mm:.0f} mm"
    return (f", where the line would make its {side} of {boards}, glued face to face, and boards that thick bend without cost to "
            f"{_cm_up(w['fine_from_radius_m']):.2f} m and no tighter")


def failing_first(found: dict) -> list:
    """The ways a rib bends that are not fine, the worst first: a way no rule allows before one that costs, then the one bent tightest against the radius its own boards take.
    Gives WAYS rows."""
    rank = {"no": 0, "unknown": 1, "costs": 2}
    rows = [row for row in WAYS if found[row[0]]["says"] != "fine"]
    return sorted(rows, key=lambda row: (rank.get(found[row[0]]["says"], 3), found[row[0]]["radius_m"] / max(found[row[0]].get("fine_from_radius_m") or 1e-9, 1e-9)))


LAMINATE_SHORT = {  # a laminate note's short words: the way that fails named, no figures (the note's first sentence gives them)
    ("no", "depth"): "a rib's depth bent tighter than lamellae allow", ("no", "width"): "a rib's width bent tighter than layers allow",
    ("no", "both"): "a rib bent tighter than allowed, both ways",
    ("costs", "depth"): "a rib's depth bent tight enough to cost", ("costs", "width"): "a rib's width bent tight enough to cost",
    ("costs", "both"): "a rib bent costly tight, both ways",
}


def laminate_short(found: dict) -> str | None:
    """The short words of a line's laminate note, naming the way that gives the note its verdict (both, where both ways do)."""
    says = found.get("says")
    sides = [side for way, side, *_ in WAYS if isinstance(found.get(way), dict) and found[way].get("says") == says]
    if says not in ("no", "costs") or not sides:
        return None
    return LAMINATE_SHORT[says, sides[0] if len(sides) == 1 else "both"]


def _cm_up(m: float) -> float:
    """A radius in metres rounded up to the centimetre it is said in: a bend eased to the figure said is eased enough, never just short of it."""
    return math.ceil(m * 100.0 - 1e-6) / 100.0


def _spans(stretches: list, length: float) -> str:
    """Stretches along a line in words: a stretch shorter than POINT_M is a point ("at 1.8 m"), and one at an end is "at its start" or "at its end"."""
    out, ranged = [], False
    for a, b in stretches:
        if b - a < POINT_M:
            out.append("at its start" if a < POINT_M / 2.0 else "at its end" if b > length - POINT_M / 2.0 else f"at {(a + b) / 2.0:.1f} m")
        else:
            out.append(f"{a:.1f} to {b:.1f} m")
            ranged = True
    return " and ".join(out) + (" along it" if ranged else "")


def _in_words(line: Member, found: dict, book: Book, along: list | None = None, folder=None, s: Structure | None = None, cures: bool = True) -> tuple[str, list]:
    """A line's laminating answer in plain words, and the moves that would change it.

    First what the curve takes, then what would take less and keep it, and last the easing,
    which straightens it.
    """
    along = bends(line) if along is None else along
    said, ease = [], []
    for way, side, standard, _ in failing_first(found):  # the way that fails first, so the note's first sentence (and its short) names what fails, with its figure and the limit
        w = found[way]
        word, size, own = w["word"], w["size_mm"], w["size_mm"] / w["default"]
        opening = f"In its {side} ({size:.0f} mm) it bends to a radius of {w['radius_m']:.2f} m, tightest {w['at_m']:.1f} m along"
        if w["says"] == "costs" and w["by"] == "bend.fine_ratio":
            said.append(f"{opening}{_own_boards(w, side, own)}. That takes {word} of {w['mm']:.0f} mm, {w['count']} of them, where the line's own would be {w['default']} of {own:.0f} mm.")
        elif w["says"] == "costs":
            said.append(f"{opening}{_own_boards(w, side, own)}. Only the loosest rule in the book allows that, with {w['count']} {word} of {w['mm']:.0f} mm: a maker would call it hard work.")
        else:
            least = book.value("bend.least_ratio") * book.value("lamella.thinnest_mm") / 1000.0 + size / 2000.0
            said.append(f"{opening}, where no rule in the book allows tighter than {_cm_up(least):.2f} m with any {word}, even the thinnest of {book.value('lamella.thinnest_mm'):.0f} mm.")
            ease.append(({"do": "ease", "line": line.id, "way": way, "stretches_m": [[round(a, 2), round(b, 2)] for a, b in w["stretches"]], "radius_m": round(least, 3)}, f"ease {line.id}'s bend in its {side} to {_cm_up(least):.2f} m or more, straightening the curve, and it can be laminated at all."))
        spans = _spans(w["stretches"], line.path.length)
        ease.append(({"do": "ease", "line": line.id, "way": way, "stretches_m": [[round(a, 2), round(b, 2)] for a, b in w["stretches"]], "radius_m": round(w["fine_from_radius_m"], 3)}, f"ease {line.id}'s bend in its {side} to {_cm_up(w['fine_from_radius_m']):.2f} m or more ({spans}), straightening the curve, and the line's own {own:.0f} mm {word} do."))
    w = weigh(found)
    glue = "its glue lines cannot be counted, since no rule in the book allows its bend" if w["glue_lines"] is None else f"it takes {w['glue_lines']} glue lines, where a straight rib of its section would take {w['glue_lines_straight']}"
    thin = "" if w["thinnest_mm"] is None else f"; its thinnest {w['thinnest']} is {w['thinnest_mm']:.0f} mm"
    said.append(f"All told {glue}{thin}; it bends {'two ways' if w['ways_bent'] == 2 else 'one way'}.")
    keep_said, moves = _keeping(line, found, book, along, folder, s)
    said += keep_said
    eased, why_not = _ease_offer(line, found, book, folder, s) if ease and cures else (None, "")  # the easing is a cure: looked for only on a pass with cures
    if eased is None and cures and ease and has_scipy() and any(found[w]["says"] == "no" for w, *_ in WAYS):  # no curve its own boards take: the least easing that lets it be laminated at all
        eased, why_least = _ease_offer(line, found, book, folder, s, aim="at_all")
        why_not = " ".join(x for x in (why_not, why_least) if x)
    said.append("Or the bend can be eased, at the cost of the curve." if moves else "Easing the bend would do it, at the cost of the curve.")
    if why_not:
        said.append(why_not)
    lead = "Or e" if moves else "E"
    if eased is not None:  # offered as a move beside the words: the look is the designer's to judge
        moves.append({**eased, "words": lead + eased["words"][1:]})
        ease = [(m, w) for m, w in ease if m["radius_m"] < eased["radius_m"] - 1e-6]  # the words of an easing the move does not already make
        lead = "Or e"
    moves += [{**move, "words": lead + words[1:]} for move, words in ease]
    return " ".join(said), moves


def twist(along: list) -> tuple[float, float]:
    """How far a line's section swings round along it, in degrees, and the fastest it turns, in degrees a metre.

    The swing is between the two furthest ways the section faces, each measured about the line
    from how it faces at the start: a section that turns 19 degrees one way and then 34 back
    swings through 34.
    """
    turned, low, high = 0.0, 0.0, 0.0
    for a, b in zip(along, along[1:]):
        turned += (a["turn"] + b["turn"]) / 2.0 * (b["s"] - a["s"])
        low, high = min(low, turned), max(high, turned)
    return math.degrees(high - low), math.degrees(max((abs(p["turn"]) for p in along), default=0.0))


def waits_on(check_id: str, says: str) -> str | None:
    """Who must answer a making note: the maker where the book has no figure (an unknown here is always that), the designer where a rib does
    not fit the line or costs it and the table can reshape it; nobody where it is fine."""
    if says == "fine":
        return None
    return "maker" if says == "unknown" else "designer"


def _reshaped(line: Member, move: dict, book: Book) -> Member | None:
    """The line as a reshape move of this check makes it: turned, laid in its plane, or given its slimmer section."""
    if move.get("turn_deg") is not None:
        return turned(line, float(move["turn_deg"]))
    if move.get("flat"):
        return in_one_plane(line, book)["member"]
    if move.get("section_mm"):
        return replace(line, width=move["section_mm"][0] / 1000.0, depth=move["section_mm"][1] / 1000.0)
    if move.get("do") == "ease" and move.get("anchors"):
        return replace(line, path=path_of([Anchor(*(tuple(p) for p in a)) for a in move["anchors"]]))
    return None


def _meetings_nos(s: Structure, line_id: str) -> dict:
    from . import meetings

    _, found, _ = meetings.check(s, only=[line_id], cures=False)  # its nos, not their cures: whether a move makes a new no is all that is asked
    return {(n["check"], n.get("kind") or n["says"], tuple(sorted(map(str, n["about"])))): n for n in found if n["says"] == "no"}


def _with_copies(s: Structure, line_id: str, member: Member) -> list:
    """The structure's lines with one line changed and each copy of it in the other modules of its type carried after it, as the table's reshape carries them."""
    from . import structure

    homes = structure.home(s)
    pairs = s.made.get("table", {}).get("copies") if isinstance(s.made, dict) else None
    new = {line_id: member}
    if line_id in homes:
        into_point, into_way = structure._into(homes[line_id])
        for other, sense in (structure.copies(s) if pairs is None else pairs).get(line_id, ()):
            was = next((x for x in s.lines if x.id == other), None)
            if was is None or other not in homes:
                continue
            out_point, out_way = structure._out_of(homes[other])
            carried = path_of([Anchor(out_point(into_point(a.co)), out_point(into_point(a.handle_left)), out_point(into_point(a.handle_right)),
                                       None if a.depth_axis is None else out_way(into_way(a.depth_axis)))
                               for a in member.path.anchors])
            new[other] = replace(was, path=carried.reversed() if sense < 0 else carried)
    return [new.get(x.id, x) for x in s.lines]


def _tried_on_the_rest(s: Structure, line: Member, book: Book, text: str, moves: list) -> tuple[str, list]:
    """Each reshape this check offers, tried against where the line meets the others: one that would make a new no there (a turned section passing into the
    timber bound beside it) is not offered, and the note says why. The line is tried with its copies in the other modules of its type, which the reshape moves with it."""
    import copy

    tried = [m for m in moves if m.get("do") in ("reshape", "ease") and m.get("command")]
    if not tried or len(s.lines) < 2:
        return text, moves
    before = _meetings_nos(s, line.id)
    kept, refused = [], []
    for m in moves:
        member = _reshaped(line, m, book) if m in tried else None
        if member is None:
            kept.append(m)
            continue
        s2 = copy.copy(s)
        s2.lines = _with_copies(s, line.id, member)
        new = [n for k, n in _meetings_nos(s2, line.id).items() if k not in before]
        if new:
            head = m["words"].split(":")[0].rstrip(".")
            refused.append(f"Tried, the move to {head[0].lower() + head[1:]} would make a new no where it meets the others ({new[0].get('short') or new[0]['text'][:120]}), so it is not offered")
        else:
            kept.append(m)
    if refused:
        text = text + " " + "; ".join(refused) + "."
        if kept and all(m.get("do") == "ease" for m in kept) and kept[0]["words"].startswith("Or ease"):
            kept[0] = dict(kept[0], words="E" + kept[0]["words"][4:])
    return text, kept


def check(s: Structure, book: Book, step: float = STEP_M, folder=None, cures: bool = True) -> tuple[list, list, dict]:
    """Every line of a structure against the making line: the checks run, their notes, and what is said along each line.

    `folder` is the working folder as it is to be named in a move's command (the structure's
    name where none is given). With `cures` False it is a first pass: the same notes, but no cure is looked for (no eased curve offered, no
    reshape tried against the meetings check), each note that would carry one marked CURES_KEY: CURES_NOT_YET, and nothing kept; the same
    call with `cures` True gives the whole answer. Where the structure has more than one line, one more note
    measures what the curving takes all told (`COUNT`): it judges nothing, so it is marked as a
    measure, says fine in the file and paints nothing. Of one line, its own note says as much.
    """
    folder = s.name if folder is None else folder
    notes, paint, weighed = {}, {}, {}

    def tell(check_id: str, line: Member, says: str, text: str, figures: dict, rests_on, moves=()) -> None:
        """One note a line, with its own figures, even where lines get the same words: a note is about one thing, so adding a line never changes another's note (the table folds same-kind notes when it prints)."""
        if (check_id, line.id) not in notes:
            said = {}
            if check_id == LAMINATE:
                figures, said = _laminate_said(figures)
            notes[check_id, line.id] = N.note(check_id, line.id, says, text, figures, rests_on, moves) | {"waits_on": waits_on(check_id, says), "kind": KIND_CHECK.get((check_id, says), says)} | (
                {"figures_said": said} if said else {}) | (
                {"short": (laminate_short({"says": says, **figures}) if check_id == LAMINATE else None) or SHORT_CHECK.get((check_id, says)) or SHORT_UNKNOWN} if says in ("no", "costs", "unknown") else {}) | (
                {CURES_KEY: CURES_NOT_YET} if not cures and check_id == LAMINATE and says != "fine" else {})  # a first pass: the easing that would be offered was not looked for

    counts = {key: {word: 0 for word in N.SAYS} for key in ASKS}
    rules = [book.get(key) for key in ("bend.fine_ratio", "bend.least_ratio", "lamella.thinnest_mm", "lamella.standard_mm", "layer.standard_mm", "bend.full_strength_ratio")]
    bed = book.get("bed.length_m")
    can_twist = book.get("twist.most_deg_per_m") if "twist.most_deg_per_m" in book else None
    rests = {"rules": rules, "twist": [can_twist] if can_twist else [], "bed": [bed]}
    kept_path = _kept_path(folder)
    kept = _read_kept(kept_path)
    common = _common_key(s, book, step, folder)
    now_kept, asked = {}, []
    from .structure import as_filed

    for line in s.lines:
        key = _line_key(as_filed(line), s, common)  # keyed by the line as its file holds it: one read back is the same line
        answer = (kept.get(line.id) or {}).get("answer") if cures and (kept.get(line.id) or {}).get("key") == key else None  # what is kept is a pass with cures
        if answer is None:
            answer = json.loads(json.dumps(_line_answer(line, s, book, step, folder, can_twist, bed, cures)))  # as it would come back from disk, so a kept answer and a fresh one are the same to the word
            asked.append(line.id)
        now_kept[line.id] = {"key": key, "answer": answer}
        weighed[line.id] = answer["weighed"]
        for check_id, says in answer["says"].items():
            counts[check_id][says] += 1
        paint[line.id] = answer["paint"]
        for check_id, says, text, figures, rest, moves in answer["tells"]:
            if cures:
                text, moves = _tried_on_the_rest(s, line, book, text, moves)
            tell(check_id, line, says, text, figures, rests[rest], moves)
    if cures and kept_path is not None and (asked or set(kept) != set(now_kept)):
        _write_kept(kept_path, now_kept)
    check.asked = asked  # which lines were asked afresh on the last call (the rest were served from what was kept): for the tests
    checks = [{"id": key, "asks": asks, "book": book.name, "lines": counts[key]} for key, asks in ASKS.items()]
    out = list(notes.values())
    if len(s.lines) > 1:
        checks.append({"id": COUNT, "asks": ASKS_COUNT, "book": book.name, "structures": {"fine": 1, "costs": 0, "no": 0, "unknown": 0}})
        out.append(N.note(COUNT, [], "fine", *count(weighed), rules) | {"measure": True, "waits_on": None, "kind": "measure",
                                                                         "figures_said": {"glue_lines": {"words": "glue lines in all its ribs", "unit": "glue lines", "worse": "higher"}}})
    return checks, out, paint


def _laminate_said(figures: dict) -> tuple[dict, dict]:
    """A laminate note's figures a designer reads, named for the table to print a range or a try by (figures_said): the radius it bends to each way (worse lower,
    weighed against the radius the book's fine rule takes for that size, bend.fine_ratio times it), where along it is tightest, its glue lines and its lamellae.
    Gives (the figures with those keys added at the top, figures_said)."""
    figures, said = dict(figures), {}
    for way, name in (("deep", "in its depth"), ("wide", "across its width")):
        w = figures.get(way)
        if not isinstance(w, dict) or not isinstance(w.get("radius_m"), (int, float)):
            continue
        key = f"radius_{way}_m"
        figures[key] = w["radius_m"]
        said[key] = {"words": f"the radius it bends to {name}", "unit": "m", "worse": "lower"}
        if isinstance(w.get("fine_from_radius_m"), (int, float)):  # the limit is always the fine rule's (laminate's ease_to), whichever rule allowed the bend
            said[key].update(limit=w["fine_from_radius_m"], words=f"the radius it bends to {name} (weighed against the tightest the line's own boards take without cost, by the book's bend.fine_ratio)")
        if isinstance(w.get("mm"), (int, float)):  # the board it would need that way, which a designer accepts with the cost
            board = "lamella" if way == "deep" else "layer"
            figures[f"{board}_mm"] = w["mm"]
            said[f"{board}_mm"] = {"words": f"the {board} it needs {name}", "unit": "mm", "worse": "lower"}
    deep = figures.get("deep") if isinstance(figures.get("deep"), dict) else {}
    if isinstance(deep.get("at_m"), (int, float)):
        figures["tightest_at_m"] = deep["at_m"]
        said["tightest_at_m"] = {"words": "where along it it bends tightest in its depth", "unit": "m"}
    if isinstance(figures.get("glue_lines"), int):
        said["glue_lines"] = {"words": "glue lines in it", "unit": "glue lines", "worse": "higher"}
    if isinstance(deep.get("count"), int):
        figures["lamellae"] = deep["count"]
        said["lamellae"] = {"words": "lamellae through its depth", "unit": "lamellae", "worse": "higher"}
    return figures, said


KEPT_FILE = "making.kept.json"  # each line's answer, kept beside the voices' answers in the working folder, keyed by everything it reads
KEPT_SCHEMA = "bower.making-kept/1"
_CODE = None


def _code_hash() -> str:
    """A stamp of the code an answer comes from: this file and the ones whose geometry and choices it reads."""
    global _CODE
    if _CODE is None:
        import hashlib
        from pathlib import Path

        h = hashlib.sha256()
        here = Path(__file__).parent
        for name in ("making.py", "pieces.py", "centreline.py", "member.py", "structure.py", "notes.py"):
            path = here / name
            h.update(name.encode() + (path.read_bytes() if path.exists() else b""))
        _CODE = h.hexdigest()
    return _CODE + ("" if has_scipy() else ":no scipy")  # an answer made where no eased curve could be looked for is never served where one can


def _kept_path(folder):
    from pathlib import Path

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
    return out.get("lines", {}) if isinstance(out, dict) and out.get("schema") == KEPT_SCHEMA else {}


def _write_kept(path, lines: dict) -> None:
    import os

    part = path.with_name(path.name + ".part")
    try:
        part.write_text(json.dumps({"schema": KEPT_SCHEMA, "lines": lines}), encoding="utf-8")
        os.replace(part, path)
    except OSError:
        pass  # keeping is only for speed: a folder that cannot be written to is asked afresh each time


def _common_key(s: Structure, book: Book, step: float, folder) -> str:
    """What every line's answer reads alike: the code, the book's figures, the step, how the folder is named in a command, and whether the table's reshape takes --section."""
    figures = {k: [f.value, f.unit, f.status, f.source, f.read] for k in sorted(book.figures) for f in [book.get(k)]}
    return json.dumps([_code_hash(), book.name, figures, step, str(folder), reshape_takes_section(), _reshape_takes("flat")], sort_keys=True, default=repr)


def _line_key(line: Member, s: Structure, common: str) -> str:
    """A hash of everything one line's answer reads: the line as filed, what hangs on it that the answer names, the copies of it a move changes, and what every line reads alike."""
    import hashlib

    p = line.path
    me = [line.id, line.role, line.width, line.depth, line.parent, line.family, list(line.nodes), line.end_cut, line.start_cut,
          [[a.co, a.handle_left, a.handle_right, a.depth_axis] for a in p.anchors]]
    on = lambda xs, pred: [x for x in xs if isinstance(x, dict) and pred(x)]  # noqa: E731
    hangs = [on(s.meetings, lambda m: any(isinstance(j, dict) and j.get("line") == line.id for j in m.get("joins") or [])),
             on(s.living_members, lambda m: m.get("along") == line.id),
             on(s.cables, lambda c: c.get("line") == line.id or any(isinstance(e, dict) and e.get("line") == line.id for e in c.get("ends") or [])),
             on(s.bonds, lambda b: any(isinstance(j, dict) and j.get("line") == line.id for j in b.get("joins") or [])),
             on(s.sensors, lambda x: x.get("on") == line.id), on(s.feet, lambda f: f.get("line") == line.id), _family(s, line.id),
             on(s.ties, lambda t: t.get("line") == line.id)]  # what holds it in place, which an eased curve keeps
    return hashlib.sha256(json.dumps([common, me, hangs], sort_keys=True, default=repr).encode()).hexdigest()


def _line_noes(line: Member, book: Book, step: float = STEP_M) -> set:
    """Which of the twist and the bed say no of one line, by _line_answer's own rules: {"twist", "length on the bed"} or fewer."""
    along = bends(line, step)
    swing, fastest = twist(along)
    can_twist = book.get("twist.most_deg_per_m") if "twist.most_deg_per_m" in book else None
    out = set()
    if swing >= TWIST_WORTH_SAYING_DEG and can_twist and fastest > can_twist.value:
        out.add("twist")
    if "bed.length_m" in book and line.path.length > book.get("bed.length_m").value:
        out.add("length on the bed")
    return out


def _line_answer(line: Member, s: Structure, book: Book, step: float, folder, can_twist, bed, cures: bool = True) -> dict:
    """One line's whole answer, as plain figures: what it weighs, what each check says of it, its paint, and its notes (check, says, text, figures, which figures it rests on, moves)."""
    along = bends(line, step)
    found = laminate(line, book, along)
    weighed = weigh(found)
    swing, fastest = twist(along)
    twisted = swing >= TWIST_WORTH_SAYING_DEG
    twist_says = "fine" if not twisted or (can_twist and fastest <= can_twist.value) else ("no" if can_twist else "unknown")
    length_says = "fine" if line.path.length <= bed.value else "no"
    said = list(found["along"])
    if twist_says != "fine":
        said = [N.worst((x, twist_says)) if abs(math.degrees(p["turn"])) >= TWISTING_DEG_PER_M else x for x, p in zip(said, along)]
    if length_says != "fine":
        said = [N.worst((x, length_says)) for x in said]
    paint = {"step_m": round(line.path.length / max(1, len(along) - 1), 5), "says": "".join(N.LETTER[x] for x in said)}
    tells = []
    if found["says"] != "fine":
        text, moves = _in_words(line, found, book, along, folder, s, cures)
        figures = {"length_m": round(line.path.length, 3), **{way: {k: (round(v, 4) if isinstance(v, float) else v) for k, v in found[way].items() if k not in ("stretches", "word")} for way, *_ in WAYS},
                   **{k: v for k, v in weighed.items() if k != "rank"}, "failing": [side for _, side, *_ in failing_first(found)]}  # the ways it is not fine, the worst first
        tells.append((LAMINATE, found["says"], text, figures, "rules", moves))
    if twist_says != "fine":
        figures = {"swing_deg": round(swing, 1), "fastest_deg_per_m": round(fastest, 1)}
        if can_twist:
            text = f"Its section swings through {swing:.0f} degrees along it, {fastest:.0f} degrees a metre at the fastest, and the line gives a rib {can_twist.value:.0f} degrees a metre at most."
        else:
            text = f"Its section swings through {swing:.0f} degrees along it, {fastest:.0f} degrees a metre at the fastest. The book has no figure for how much twist the line can give a rib. Whether it can be made is the maker's to say."
        tells.append((TWIST, twist_says, text, figures, "twist", []))
    if length_says != "fine":
        pieces = math.ceil(line.path.length / bed.value)
        tells.append((LENGTH, "no", f"It is {line.path.length:.1f} m long and the bed is {bed.value:.0f} m: it is made in {pieces} and spliced.", {"length_m": round(line.path.length, 3)}, "bed",
                      [{"do": "splice", "line": line.id, "pieces": pieces, "words": f"Make it in {pieces} pieces and splice them."}]))
    return {"weighed": weighed, "says": {LAMINATE: found["says"], TWIST: twist_says, LENGTH: length_says}, "paint": paint, "tells": tells}


def count(weighed: dict) -> tuple[str, dict]:
    """What the curving of a whole structure takes, from each line's `weigh`: in words, and the figures."""
    counted = {k: w for k, w in weighed.items() if w["glue_lines"] is not None}
    left = [k for k in weighed if k not in counted]
    glue, straight = sum(w["glue_lines"] for w in counted.values()), sum(w["glue_lines_straight"] for w in counted.values())
    two = [k for k, w in weighed.items() if w["ways_bent"] == 2]
    thin = min(((w["thinnest_mm"], w["thinnest"], k) for k, w in weighed.items() if w["thinnest_mm"] is not None), default=None)
    n = len(weighed)
    text = f"The {n} ribs take {glue} glue lines where straight ribs of the same sections would take {straight}"
    if left:
        text += f" (not counting {', '.join(left)}, whose bend no rule in the book allows)"
    text += "; " + ("none of them bends two ways" if not two else f"{len(two)} of them bend{'s' if len(two) == 1 else ''} two ways")
    if thin is not None:
        text += f"; the thinnest {thin[1]} is {thin[0]:.0f} mm ({thin[2]})"
    figures = {"ribs": n, "glue_lines": glue, "glue_lines_straight": straight, "not_counted": left, "bend_two_ways": two,
               "thinnest_mm": None if thin is None else thin[0], "thinnest": None if thin is None else thin[1], "thinnest_in": None if thin is None else thin[2]}
    return text + ".", figures


# --- how a rib is laminated: the plan for the press ---------------------------------------

PLAN_SCHEMA = "bower.making-plan/1"
FORM_STEP_M = 0.25  # the press form is given at stations this far apart along the piece, and at each end and the tightest bend
LENGTH_STEP_M = 0.005  # a lamella's developed length is summed over steps this long
TRIM = "lamella.end_trim_mm"  # what the book would call the trim allowed at each end of a lamella, where it has one
FLAT_TURN_DEG = 1.0  # a section within this of square to its plane (or of lying in it) all along is formed flat: a choice of this tool
NOT_HERE_PLAN = {"springback": "no springback allowance: the book has no figure for it", "glue": "no glue: the book names none",
                 "open_time": "no open time: the book has no figure for it", "pressure": "no press pressure: the book has no figure for it"}


def _offset_length(path, way: str, off_m: float) -> float:
    """The developed length of a board whose middle runs `off_m` from the centre line along the section's depth (or width) axis, as the solids' frame carries it."""
    sts = path.stations(LENGTH_STEP_M)
    pts = [tuple(p + off_m * a for p, a in zip(st.point, st.depth_axis if way == "deep" else st.width_axis)) for st in sts]
    return sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))


SET_OUT_NOT = ("as drawn, with no springback allowance, no overbend and no trim: the book has no figures for them, and they are the maker's to give", "maker")


def bed_set_out(filed: Member, rot, marks: list, stack: dict) -> dict:
    """The form as it would lie on a flat bed, for each way the stack is bent (lamellae through the depth, layers through the width): the
    centre line in that bending plane as 2D points (x along the chord from the start, y off it, mm) at the plan's stations, and the stack's
    inner and outer faces the same way, with the chord and the rise. The bed's plane holds the chord and the section's axis that way
    (its mean along the piece); how far the true curve stands off it is said ("off_bed_mm"). Directions are given in the piece's frame."""
    import numpy as np

    path = filed.path
    sts = [path.station_at(x) for x in marks]
    pts = np.array([st.point for st in sts], dtype=float)
    start = pts[0]
    chord = pts[-1] - start
    length = float(np.linalg.norm(chord))
    ex = chord / length if length > 1e-9 else np.asarray(sts[0].tangent, dtype=float)
    R = np.asarray(rot, dtype=float)
    ways = []
    for word, way, axis_name, size in (("lamellae", "depth", "depth_axis", filed.depth), ("layers", "width", "width_axis", filed.width)):
        axes = np.array([getattr(st, axis_name) for st in sts], dtype=float)
        mean = axes.mean(axis=0)
        ey = mean - np.dot(mean, ex) * ex
        if np.linalg.norm(ey) < 1e-9:
            continue
        ey = ey / np.linalg.norm(ey)
        ez = np.cross(ex, ey)
        rel = pts - start
        xy = np.stack([rel @ ex, rel @ ey], axis=1)
        off = rel @ ez
        n2 = np.stack([axes @ ex, axes @ ey], axis=1)
        n2 = n2 / np.maximum(1e-12, np.linalg.norm(n2, axis=1))[:, None]
        turns = np.zeros(len(xy))  # which way the bend turns at each station, along the face's normal
        if len(xy) >= 3:
            second = xy[2:] - 2.0 * xy[1:-1] + xy[:-2]
            turns[1:-1] = np.einsum("ij,ij->i", second, n2[1:-1])
            turns[0], turns[-1] = turns[1], turns[-2]
        sign = np.where(turns >= 0.0, 1.0, -1.0)
        inner = xy + (sign * size / 2.0)[:, None] * n2
        outer = xy - (sign * size / 2.0)[:, None] * n2
        y = xy[:, 1]
        k = int(np.argmax(np.abs(y)))
        mm = lambda a: [[round(float(u) * 1000.0, 2) + 0.0, round(float(v) * 1000.0, 2) + 0.0] for u, v in a]  # noqa: E731
        ways.append({"bent_in": way, "of": word, "bed_x": [round(float(c), 6) + 0.0 for c in R @ ex], "bed_y": [round(float(c), 6) + 0.0 for c in R @ ey],
                     "at_m": [round(float(x), 6) for x in marks], "centre_mm": mm(xy), "inner_mm": mm(inner), "outer_mm": mm(outer),
                     "inner_side": ["+" if v > 0 else "-" for v in sign], "chord_mm": round(length * 1000.0, 1), "rise_mm": round(float(y[k]) * 1000.0, 1),
                     "rise_at_m": round(float(marks[k]), 3), "off_bed_mm": round(float(np.abs(off).max()) * 1000.0, 2)})
    for w in ways:
        if w["off_bed_mm"] > 0.1:
            w["says"] = (f"The true curve stands up to {w['off_bed_mm']:.1f} mm off this bed: that much of its shape is not in this set-out "
                         f"(its bend the other way, or its twist), and is formed some other way or not at all.")
    return {"ways": ways, "frame": "2D on the bed: x along the chord from the piece's start, y off it toward bed_y (both given in the piece's frame), mm",
            "not": {"words": SET_OUT_NOT[0], "waits_on": SET_OUT_NOT[1]}}


def plan(line: Member, book: Book) -> dict:
    """How a rib is laminated, worked out from its line each time and never stored: the stack, the press form, and what the book does not say.

    A piece is made from the first of its lines (bower/pieces.py), so this takes that line.
    Everything is in the piece's own frame as `pieces.frame` gives it: origin at its start, x
    along its chord, z the normal of its best plane, in millimetres.

        stack     for each way (depth: lamellae; width: layers) the count and thickness the book's
                  rule gives (`laminate`), and each board's developed length from the depth- (or
                  width-) face to the other, to the mm; with the book's end trim added where it
                  has a figure for it
        form      flat: stations along the piece (every FORM_STEP_M, each end, the tightest bend)
                  with x, y of the inside and the outside face and the tangent's angle. Out of its
                  plane or twisting: the same stations in three dimensions, the section's turn at
                  each, and a line saying a flat bed cannot form it
        tightest  the tightest radius of the centre line and where
        not_here  what a press needs that the book has no figure for. Nothing is invented
    """
    from . import pieces
    from .structure import as_filed

    filed = as_filed(line)
    path = filed.path
    origin, rot = pieces.frame(filed)
    local = lambda v: [round(float(sum(r * c for r, c in zip(row, v))) * 1000.0, 1) + 0.0 for row in rot]  # noqa: E731
    at = lambda p: local(tuple(a - b for a, b in zip(p, origin)))  # noqa: E731
    found = laminate(filed, book)
    trim = book.get(TRIM) if TRIM in book else None
    not_here = []
    stack = {}
    for way, side, standard, word in WAYS:
        w, size = found[way], getattr(filed, side)
        entry = {"says": w["says"], "count": w["count"], "thickness_mm": None if w["mm"] is None else round(w["mm"], 1), "by": w["by"], "size_mm": round(size * 1000.0, 1)}
        if w["count"]:
            t = size / w["count"]
            lengths = [round(_offset_length(path, way, -size / 2.0 + (k + 0.5) * t) * 1000.0) for k in range(w["count"])]
            entry["lengths_mm"] = lengths  # from the depth- (width-) face to the depth+ (width+) face
            if trim is not None:
                entry["cut_lengths_mm"] = [n + round(2 * trim.value) for n in lengths]
        else:
            entry["lengths_mm"] = None
        stack[word] = entry
    if trim is None:
        not_here.append(f"no end trim: the book has no figure for it ({TRIM}), so none is added to the lengths")
    along = bends(filed)
    k = [math.hypot(p["kd"], p["kw"]) for p in along]
    tight = max(range(len(along)), key=lambda i: k[i])
    tightest = {"radius_m": None if k[tight] < 1e-9 else round(1.0 / k[tight], 3), "at_m": round(along[tight]["s"], 3)}
    marks = sorted({0.0, path.length, along[tight]["s"], *(FORM_STEP_M * n for n in range(1, int(path.length / FORM_STEP_M - 1e-9) + 1))})
    out_mm = float(max(abs(p[2]) for p in pieces._flat(filed, origin, rot))) * 1000.0
    turns = [t for _, t in pieces._twist(filed, rot) if t is not None]
    in_plane = lambda t: min(abs(((t - target) + 90.0) % 180.0 - 90.0) for target in (0.0, 90.0))  # noqa: E731
    flat = out_mm <= pieces.FLAT_BED_MM and all(in_plane(t) <= FLAT_TURN_DEG for t in turns) and (not turns or max(turns) - min(turns) <= FLAT_TURN_DEG)
    bends_in = "deep" if not turns or abs(abs(turns[0]) - 90.0) <= FLAT_TURN_DEG else "wide"  # the axis that lies in the plane: the way it is bent on the bed
    stations = []
    for s in marks:
        st = path.station_at(s)
        p = along[min(range(len(along)), key=lambda i: abs(along[i]["s"] - s))]
        axis, half = (st.depth_axis, filed.depth / 2.0) if bends_in == "deep" else (st.width_axis, filed.width / 2.0)
        toward = p["kd"] if bends_in == "deep" else p["kw"]
        sign = 1.0 if toward >= 0.0 else -1.0  # the inside of the bend is the face the bend turns towards (the + face where it runs straight)
        inside = tuple(c + sign * half * a for c, a in zip(st.point, axis))
        outside = tuple(c - sign * half * a for c, a in zip(st.point, axis))
        face = ("depth" if bends_in == "deep" else "width") + ("+" if sign > 0 else "-")
        tangent = local(st.tangent)
        row = {"at_m": round(s, 3), "inside_face": face}
        if flat:
            ci, co = at(inside), at(outside)
            row.update({"inside_xy_mm": ci[:2], "outside_xy_mm": co[:2], "tangent_deg": round(math.degrees(math.atan2(tangent[1], tangent[0])), 2)})
        else:
            tt = st.tangent
            zt = tuple(a - dot(tuple(rot[2]), tt) * b for a, b in zip(rot[2], tt))
            turn = None if norm(zt) < 1e-9 else round(math.degrees(math.atan2(dot(cross(unit(zt), st.depth_axis), tt), dot(unit(zt), st.depth_axis))), 2)
            row.update({"centre_mm": at(st.point), "inside_mm": at(inside), "outside_mm": at(outside), "tangent": [round(c / 1000.0, 5) + 0.0 for c in tangent], "turn_deg": turn})
        stations.append(row)
    form = {"flat": flat, "bent_in": "depth" if bends_in == "deep" else "width", "out_of_plane_mm": round(out_mm, 1), "turn_from_deg": None if not turns else round(turns[0], 1), "turn_to_deg": None if not turns else round(turns[-1], 1), "stations": stations}
    if not flat:
        why = []
        if out_mm > pieces.FLAT_BED_MM:
            why.append(f"its centre line leaves its plane by {out_mm:.0f} mm")
        if turns and max(turns) - min(turns) > FLAT_TURN_DEG:
            why.append(f"its section turns from {turns[0]:.0f} to {turns[-1]:.0f} degrees from the plane's normal along it")
        elif turns and in_plane(turns[0]) > FLAT_TURN_DEG:
            why.append(f"its section stands {turns[0]:.0f} degrees from the plane's normal, neither square to the bed nor flat on it")
        rule = book.get("twist.most_deg_per_m") if "twist.most_deg_per_m" in book else None
        how = f"the book says the line gives a rib {rule.value:g} degrees of twist a metre at most, and nothing of how such a form is made" if rule else "nothing in the book says how a form out of one plane is made"
        form["says"] = f"A flat bed cannot form it: {' and '.join(why)}. {how[0].upper() + how[1:]}."
    set_out = bed_set_out(filed, rot, marks, stack)
    d, w_ = stack["lamellae"]["count"], stack["layers"]["count"]
    glue = {"lines": None, "area_m2": None} if not d or not w_ else {
        "lines": d * (w_ - 1) + w_ * (d - 1),  # the joints between neighbouring boards on the end of the rib, as `weigh` counts them
        "area_m2": round(((d - 1) * filed.width + (w_ - 1) * filed.depth) * path.length, 3)}  # the glued faces along it: each lamella joint across the width, each layer joint through the depth
    held = {key: [book.get(f).cited() for f in book.figures if f.startswith(key + ".")] for key in NOT_HERE_PLAN}
    for key, words in NOT_HERE_PLAN.items():
        if not held[key]:
            not_here.append(words)
    not_here.append("no machine's format")
    return {"schema": PLAN_SCHEMA, "line": line.id, "section_mm": [round(filed.width * 1000.0, 1), round(filed.depth * 1000.0, 1)], "length_m": round(path.length, 4),
            "frame": {"origin_m": [round(float(c), 6) + 0.0 for c in origin], "x": [round(float(c), 6) + 0.0 for c in rot[0]], "y": [round(float(c), 6) + 0.0 for c in rot[1]], "z": [round(float(c), 6) + 0.0 for c in rot[2]]},
            "stack": stack, "glue": glue, "trim": None if trim is None else trim.cited(), "tightest": tightest, "form": form, "set_out": set_out,
            "book": {key: v for key, v in held.items() if v}, "rests_on": [book.get(f).cited() for f in ("bend.fine_ratio", "bend.least_ratio", "lamella.thinnest_mm", "lamella.standard_mm", "layer.standard_mm")], "not_here": not_here}


def plan_words(p: dict) -> list:
    """Three or four lines of a plan, for a person at the press."""
    lam, lay = p["stack"]["lamellae"], p["stack"]["layers"]
    out = []
    if lam["count"] is None:
        out.append("  to laminate: no rule in the book allows its bend in its depth, so there is no stack")
    else:
        lengths = lam.get("cut_lengths_mm") or lam["lengths_mm"]
        cut = "cut" if "cut_lengths_mm" in lam else "developed, no end trim (the book has no figure)"
        layers = "" if lay["count"] is None else f"; in its width {lay['count']} layer{'s' if lay['count'] != 1 else ''} of {lay['thickness_mm']:.1f} mm"
        out.append(f"  to laminate: {lam['count']} lamellae of {lam['thickness_mm']:.1f} mm through its depth{layers}; lamellae {min(lengths)} to {max(lengths)} mm long, {cut}")
    t, f = p["tightest"], p["form"]
    tight = "straight" if t["radius_m"] is None else f"tightest radius {t['radius_m']:.2f} m at {t['at_m']:.2f} m"
    if f["flat"]:
        out.append(f"  the form: on a flat bed, bent in its {f['bent_in']}, {len(f['stations'])} stations (x, y of the inside and outside faces in its own frame); {tight}")
    else:
        out.append(f"  the form: {len(f['stations'])} stations in three dimensions with the section's turn at each; {tight}")
        out.append(f"  {f['says']}")
    for w in (p.get("set_out") or {}).get("ways") or []:
        out.append(f"  set out for its {w['bent_in']} bend: {len(w['centre_mm'])} points on a flat bed, chord {w['chord_mm']:.0f} mm, rise {w['rise_mm']:.0f} mm at {w['rise_at_m']:.2f} m"
                   + (f"; {w['says']}" if w.get("says") else "") + f"; {p['set_out']['not']['words']}")
    out.append("  not here: " + "; ".join(p["not_here"]))
    return out


# --- could a maker make each piece from what is stated -----------------------------------

SEND = "making.send"
ASKS_SEND = "Could a maker make each piece from what is stated?"


def send_check(s: Structure, book: Book | None = None, folder=None, details: dict | None = None, cures: bool = True) -> tuple[list, list, dict]:
    """The maker's verdict as a check at the table (making.send): a no for each thing that does not fit (bolts with no room, features in each
    other's way), a cost where a fit is poor, an unknown for each thing a maker needs and is not stated, each about the meeting, cable or foot
    it is of, with what could change it: a command where the move is a conventional one, words naming the catalogue's ids where the designer
    must choose. The same contract as `check`: (checks, notes, paint).

    With `cures` False it is a first pass, as the meetings and room checks give one: every note says what it says with no trial made (no turn
    tried, no cut to the curve tried, no clear place searched for a hole, no restring, no cables moved together, no other face for a route, no
    wider section for a bolt), and each note whose cures would be looked for carries CURES_KEY: CURES_NOT_YET and only its plain moves. Where the
    whole answer for this very state is already kept, that is given instead (nothing in it waits). The same call with `cures` True gives the whole answer."""
    from . import pieces as P
    from .structure import as_filed

    details = P.details_book() if details is None else details
    path = _kept_path(folder)
    path = None if path is None else path.with_name(SEND_KEPT_FILE)
    import hashlib

    key = hashlib.sha256(json.dumps([_code_hash(), str(folder), [repr(as_filed(m)) for m in s.lines], s.meetings, s.cables, s.feet, P.ties_of(s), details, s.containers, s.routes], sort_keys=True, default=repr).encode()).hexdigest()
    paths = [path] if path is None or cures else [path, path.with_name(SEND_FIRST_FILE)]  # a first pass takes the whole answer where it is kept, else its own
    for p_ in paths:
        if p_ is not None and p_.exists():
            try:
                kept = json.loads(p_.read_text(encoding="utf-8"))
                if kept.get("schema") == SEND_KEPT_SCHEMA and kept.get("key") == key:
                    send_check.asked = False
                    return kept["checks"], kept["notes"], {}
            except (OSError, ValueError):
                pass
    send_check.asked = True  # whether the last call was worked out afresh (not served from what was kept): for the tests
    checks, notes = _send(s, folder, details, cures)
    path = path if path is None or cures else path.with_name(SEND_FIRST_FILE)
    if path is not None:
        import os

        part = path.with_name(path.name + ".part")
        try:
            part.write_text(json.dumps({"schema": SEND_KEPT_SCHEMA, "key": key, "checks": checks, "notes": notes}), encoding="utf-8")
            os.replace(part, path)
        except OSError:
            pass
    return checks, notes, {}


def _runs(ids: list) -> str:
    """Ids in words, a run of one stem's numbers as first..last: T1..T5; else listed."""
    import re

    parts = [re.match(r"^(.*?)(\d+)$", x) for x in ids]
    if len(ids) > 2 and all(parts) and len({m.group(1) for m in parts}) == 1:
        nums = sorted(int(m.group(2)) for m in parts)
        if nums == list(range(nums[0], nums[0] + len(nums))):
            return f"{parts[0].group(1)}{nums[0]}..{parts[0].group(1)}{nums[-1]}"
    return ids[0] if len(ids) == 1 else ", ".join(ids[:-1]) + " and " + ids[-1]


SEND_KEPT_FILE = "making.send.kept.json"  # the maker's verdict, kept beside the making answers, keyed by everything it reads
SEND_FIRST_FILE = "making.send.first.kept.json"  # its first pass (cures=False), kept apart so it is never taken for the whole answer
SEND_KEPT_SCHEMA = "bower.making-send-kept/1"


def _route_command(table: str, folder_word: str, r: dict, stretch, face=None, as_=None, lengths: dict | None = None) -> str:
    """The table's route move that states a route again, one stretch changed (its face, how it runs) where given: given again, the table changes it."""
    legs = []
    for k, leg in enumerate(r.get("along") or []):
        f_, a_ = (face, as_) if k == stretch else (leg.get("face"), leg.get("as"))
        to = leg.get("to_m") if leg.get("to_m") is not None else (lengths or {}).get(leg["line"], 0.0)
        part = f"{leg['line']}:{float(leg.get('from_m') or 0.0):g}-{float(to):g}"
        legs.append(part + (f":{a_}" if a_ else "") + (f"@{f_}" if f_ else ""))
    cmd = f"{table} route {folder_word} {r['id']} --what={r.get('what')} --along={','.join(legs)} --serves={','.join(r.get('serves') or [])}"
    if isinstance(r.get("from"), list):
        cmd += " --from=" + ",".join(f"{float(v):g}" for v in r["from"])
    if isinstance(r.get("diameter_mm"), (int, float)):
        cmd += f" --diameter={float(r['diameter_mm']):g}"
    return cmd


MEETINGS_CHECK = "timber.meet"  # the check that owns whether two bolted timbers face each other
RESTRING_FAR_M = 0.10  # a cable's end moved further than this for a hole is a change to the design, said so: this tool's own figure


def _cable_length(s: Structure, cable: dict, lines: dict, ends: dict | None = None) -> float | None:
    """How long a cable runs, metres: along its timber between its ends, or straight between a span's two ends; `ends` moves some ({(line, old at): new at})."""
    ends = ends or {}

    def at(line_id, a):
        return next((v for (l_, a_), v in ends.items() if l_ == line_id and abs(a_ - a) < 1e-3), a)

    if cable.get("kind") == "span":
        es = cable.get("ends") or []
        if len(es) != 2 or not all(isinstance(e, dict) and e.get("line") in lines for e in es):
            return None
        pts = [np.asarray(lines[e["line"]].path.station_at(at(e["line"], float(e["at_m"]))).point) for e in es]
        return float(np.linalg.norm(pts[1] - pts[0]))
    line = lines.get(cable.get("line"))
    if line is None:
        return None
    a0 = float(cable.get("from_m") or 0.0)
    b0 = line.path.length if cable.get("to_m") is None else float(cable["to_m"])
    return abs(at(line.id, b0) - at(line.id, a0))


def _cable_note(s: Structure, cable: dict, ends: dict, feats_of: dict, filed_len: dict, details, add, restrung, run_of) -> None:
    """One note a cable whose fixings are in another's way, with the one restring that clears them all: the nearest places on its own face,
    or on another face where that moves it less; where it moves an end more than RESTRING_FAR_M, said so; and how much shorter or longer the cable runs."""
    import copy

    from . import pieces as P
    from .structure import SIDES, as_filed

    cid = cable["id"]
    lines = {m.id: as_filed(m) for m in s.lines}
    xs = [x for fs in ends.values() for x in fs]
    shorts = [x.get("short") for x in xs]
    short = max(dict.fromkeys(shorts), key=shorts.count)

    def tried(face):
        """Each end's nearest clear place with the cable on `face` (None: as drawn): {(line, at): to or None}."""
        if face is None:
            feats = feats_of
        else:
            s2 = copy.copy(s)
            s2.cables = [dict(c, side=face) if isinstance(c, dict) and c.get("id") == cid else c for c in s.cables]
            feats = {lid: P.machine_features(s2, next(m for m in s.lines if m.id == lid), details=details)["features"] for lid in {k[0] for k in ends}}
        out = {}
        for (lid, at) in ends:
            hole = next((f for f in feats[lid] if f["kind"] == "hole" and f.get("for") == cid and abs(f["at_m"] - at) < 1e-3), None)
            lo, hi = run_of(cable, lid, at, filed_len[lid])
            out[(lid, at)] = None if hole is None else P.clear_place(lid, filed_len[lid], feats[lid], details, hole, lo, hi)
        return out

    def far(moves):
        return max((abs(to - at) for (lid, at), to in moves.items()), default=0.0) if all(v is not None for v in moves.values()) else math.inf

    if len(ends) == 1 and any(x.get("short") != P.SHORT["end"] for x in xs):
        _either_way(s, cable, ends, xs, short, feats_of, filed_len, details, add, restrung, run_of)
        return
    best_face, best = None, tried(None)
    if far(best) > RESTRING_FAR_M and cable.get("kind") == "along":
        for face in SIDES:
            if face == cable.get("side"):
                continue
            other = tried(face)
            if far(other) < far(best) - 1e-9:
                best_face, best = face, other
    starts = sorted({lid for lid, _ in ends})
    piece = starts[0] if len(starts) == 1 else None
    if len(ends) == 2 and all(x.get("short") == P.SHORT["end"] for x in xs) and piece:
        text = f"{cid}: both its fixings sit too near {piece}'s ends"
    elif all(x.get("short") == P.SHORT["end"] for x in xs) and len(ends) == 1:
        (lid, at), = ends
        text = f"{cid}: its fixing at {lid}@{at:.3f} m sits too near {lid}'s {'start' if at < filed_len[lid] / 2.0 else 'end'}"
    else:
        text = f"{cid}: " + "; ".join(f"its fixing at {lid}@{at:.3f} m: " + ", ".join(dict.fromkeys(x.get("short") or "in the way" for x in fs)) for (lid, at), fs in ends.items())
    figures = {"faults": [x["text"] for x in xs], "move_mm": max(x["move_mm"] for x in xs), "has_end": any(x.get("short") == P.SHORT["end"] for x in xs)}
    decision = None  # where the cure breaks a want: a decision between two things asked for, the designer's
    moves = []
    if far(best) == math.inf:
        stuck = [(lid, at) for (lid, at), to in best.items() if to is None]
        on = " or ".join(dict.fromkeys(lid for lid, _ in stuck))
        moves.append({"do": "move", "words": f"No place along {on} within {cid}'s run clears its hole of every other feature and the ends ({', '.join(f'{lid}@{at:.3f} m' for lid, at in stuck)}), on any face: "
                      "move what is in its way instead, or the cable to another piece."})
    else:
        command = restrung(cable, best)
        if command and best_face:
            command += f" --side={best_face}"
        was, now = _cable_length(s, cable, lines), _cable_length(s, cable, lines, best)
        where = ", ".join(f"{lid}@{at:.3f} m to {to:.3f} m" for (lid, at), to in best.items())
        words = f"Move {cid}'s ends to the nearest places that clear everything ({where})" + (f", with it on its {best_face} face" if best_face else "") + ", in one restring"
        if was is not None and now is not None:
            change = now - was
            words += f": {cid} would run {now:.2f} m, " + (f"{abs(change):.2f} m {'shorter' if change < 0 else 'longer'}" if abs(change) >= 0.005 else "the same length")
        short_of = [w for w in s.wants if isinstance(w, dict) and w.get("what") == "cover" and w.get("of") == cid and w.get("as") is None
                    and isinstance(w.get("least"), (int, float)) and now is not None and now < float(w["least"]) - 1e-6]
        if short_of:  # a cable cut shorter than the cover a want asks of it: a decision between two things asked for. Nothing ever offers changing a want: the restring is offered alone, saying what it breaks
            w = short_of[0]
            by = f" by {w['by']}" if w.get("by") else ""
            words += f": it breaks {w['id']}, which asks at least {float(w['least']):.2f} m{by}, by {float(w['least']) - now:.2f} m (the table refuses a take that breaks a want)"
            decision = {"between": [cid, w["id"]], "want": w["id"], "least_m": float(w["least"]), "would_m": round(now, 3)}
            moved_mm = max((abs(to - at) for (_, at), to in best.items() if to is not None), default=0.0) * 1000.0
            text = (f"{text}. Moving its fixings {math.ceil(moved_mm - 1e-6):.0f} mm would clear them, and would leave {now:.2f} m of cable where {w['id']} asks at least {float(w['least']):.2f} m{by}: "
                    f"it is yours to say whether the cable shortens or the want gives; this tool does not offer changing what the design is for. A designer who decides the want gives states it first with `want`")
            if any("this tool's own figure" in str(x.get("text", "")) for x in xs):
                text += (". How far a fixing's hole is kept from a timber's end is this tool's own figure: the maker can give the fixing's end_mm in the book of details, "
                         "and a fixing that needs less may clear the ends where it is")
        if far(best) > RESTRING_FAR_M:
            between = [f"{f.get('for')}'s {f['kind']}" for (lid, at), to in best.items() if to is not None and abs(to - at) > RESTRING_FAR_M
                       for f in sorted(feats_of.get(lid, []), key=lambda f: f.get("at_m", 0.0)) if f.get("for") != cid and min(at, to) < f.get("at_m", -1.0) < max(at, to)]
            words += (f". That moves an end {far(best) * 1000.0:.0f} mm from where it is drawn, more than {RESTRING_FAR_M * 1000.0:.0f} mm (this tool's own figure): a change to the design for a hole"
                      + (f", past {', '.join(dict.fromkeys(between))}" if between else "")
                      + ("; no other face of the timber clears nearer" if cable.get("kind") == "along" else ""))
        moves.append({"do": "restring", "words": words + "."} | ({"command": command} if command else {}))
        figures["far_mm"] = round(far(best) * 1000.0)
        figures["ends_only"] = all(x.get("short") == P.SHORT["end"] for x in xs) and not best_face and far(best) <= RESTRING_FAR_M
        figures["moved_m"] = {f"{lid}@{at:.4f}": to for (lid, at), to in best.items()}
        if best_face:
            figures["side"] = best_face
    add([cid] + sorted({x["with"] for x in xs if x.get("with")}), "no", text, figures, moves, waits_on="designer", short=short, kind="cable_in_way", **({"decision": decision} if decision else {}))


def _cable_first(cable: dict, ends: dict, filed_len: dict, add, pending: dict) -> None:
    """A first pass's note of a cable whose fixings are in another's way: what is in the way, as _cable_note says it, with no clear place searched,
    no other face tried and no restring offered; its identity is the whole answer's (cable_in_way, the cable and what it is in the way of)."""
    from . import pieces as P

    cid = cable["id"]
    xs = [x for fs in ends.values() for x in fs]
    shorts = [x.get("short") for x in xs]
    short = max(dict.fromkeys(shorts), key=shorts.count)
    starts = sorted({lid for lid, _ in ends})
    piece = starts[0] if len(starts) == 1 else None
    all_ends = all(x.get("short") == P.SHORT["end"] for x in xs)
    if len(ends) == 2 and all_ends and piece:
        text = f"{cid}: both its fixings sit too near {piece}'s ends"
    elif all_ends and len(ends) == 1:
        (lid, at), = ends
        text = f"{cid}: its fixing at {lid}@{at:.3f} m sits too near {lid}'s {'start' if at < filed_len[lid] / 2.0 else 'end'}"
    else:
        text = f"{cid}: " + "; ".join(f"its fixing at {lid}@{at:.3f} m: " + ", ".join(dict.fromkeys(x.get("short") or "in the way" for x in fs)) for (lid, at), fs in ends.items())
    figures = {"faults": [x["text"] for x in xs], "move_mm": max(x["move_mm"] for x in xs), "has_end": any(x.get("short") == P.SHORT["end"] for x in xs)}
    add([cid] + sorted({x["with"] for x in xs if x.get("with")}), "no", text, figures, (), waits_on="designer", short=short, kind="cable_in_way", **pending)


def _either_way(s: Structure, cable: dict, ends: dict, xs: list, short, feats_of: dict, filed_len: dict, details, add, restrung, run_of) -> None:
    """One cable whose one fixing is in a notch's or another hole's way: the nearest clear place each way along its timber (to the millimetre, each tried as said),
    the faces clear there, and a restring to each, nearest first, with how far the fixing moves and how much shorter the cable, and the plant on it, gets."""
    import copy

    from . import pieces as P
    from .structure import SIDES, as_filed

    cid = cable["id"]
    (lid, at), = ends
    length = filed_len[lid]
    line = next(m for m in s.lines if m.id == lid)
    drawn = cable.get("side")
    faces = ([drawn] + [f for f in SIDES if f != drawn]) if cable.get("kind") == "along" else [drawn]
    kept = {}

    def feats_on(face):
        if face not in kept:
            if face == drawn:
                kept[face] = feats_of.get(lid, [])
            else:
                s2 = copy.copy(s)
                s2.cables = [dict(c, side=face) if isinstance(c, dict) and c.get("id") == cid else c for c in s.cables]
                kept[face] = P.machine_features(s2, line, details=details)["features"]
        return kept[face]

    def hole_on(face):
        return next((f for f in feats_on(face) if f["kind"] == "hole" and f.get("for") == cid and abs(f["at_m"] - at) < 1e-3), None)

    def clear_on(face, lo_, hi_):
        hole = hole_on(face)
        return None if hole is None else P.clear_place(lid, length, feats_on(face), details, hole, lo_, hi_)

    lo, hi = run_of(cable, lid, at, length)
    found = {}  # each way: (place, face, faces clear there)
    for way, (a, b) in (("start", (lo, at)), ("end", (at, hi))):
        best = None
        for face in faces:  # the drawn face first: another face only where it is clear nearer
            if best is not None:
                a, b = (max(a, best[0] + 0.001), b) if way == "start" else (a, min(b, best[0] - 0.001))
            if b < a - 1e-9:
                break
            x = clear_on(face, a, b)
            if x is not None and (best is None or abs(x - at) < abs(best[0] - at) - 1e-9):
                best = (x, face)
        if best is not None:
            found[way] = (best[0], best[1], [f for f in faces if clear_on(f, best[0], best[0]) == best[0]])
    lines = {m.id: as_filed(m) for m in s.lines}
    was = _cable_length(s, cable, lines)
    climbers = [p.get("id") for p in s.plants if isinstance(p, dict) and cid in (p.get("climbs") or [])]
    troubles = ", ".join(dict.fromkeys(x.get("short") or "in the way" for x in xs))

    def side_words(face, clear):
        if cable.get("kind") != "along" or not clear:
            return ""
        if len(clear) == len(faces):
            return " (clear there on any face)"
        return f" (clear there on its {' and '.join(c for c in clear if c)} face{'s' if len(clear) > 1 else ''})"

    places = []
    for way in ("start", "end"):
        if way in found:
            x, face, clear = found[way]
            places.append(f"{lid}@{x:.3f} m toward its {way}{side_words(face, clear)}")
        else:
            places.append(f"none toward its {way}" + (f" before {lid}'s {way}" if (lo if way == 'start' else hi) in (0.0, length) else f" within {cid}'s run"))
    text = f"{cid}: its fixing at {lid}@{at:.3f} m: {troubles}; the nearest clear places: " + "; ".join(places)
    figures = {"faults": [x["text"] for x in xs], "move_mm": max(x["move_mm"] for x in xs), "has_end": any(x.get("short") == P.SHORT["end"] for x in xs), "ends_only": False,
               "clear_m": {way: v[0] for way, v in found.items()}}
    moves = []
    decision = None  # where a cure breaks a want: a decision between two things asked for, the designer's
    if not found:
        moves.append({"do": "move", "words": f"No place along {lid} within {cid}'s run clears its hole of every other feature and the ends ({lid}@{at:.3f} m), on any face: "
                      "move what is in its way instead, or the cable to another piece."})
    for way, (x, face, clear) in sorted(found.items(), key=lambda kv: abs(kv[1][0] - at)):
        moved = abs(x - at)
        on = drawn if drawn in clear else face
        command = restrung(cable, {(lid, at): x})
        if command and on != drawn:
            command += f" --side={on}"
        held_by = list(dict.fromkeys(x_["with"] for x_ in xs if x_.get("with")))
        past = [f"{f.get('for')}'s {f['kind']}" for f in sorted(feats_of.get(lid, []), key=lambda f: f.get("at_m", 0.0))
                if f.get("for") != cid and f.get("for") not in held_by and min(at, x) < f.get("at_m", -1.0) < max(at, x)]
        words = (f"Move {cid}'s fixing at {lid}@{at:.3f} m {moved * 1000.0:.0f} mm toward {lid}'s {way}, to {lid}@{x:.3f} m"
                 + (f", clear of {_runs(held_by)}" if held_by else "") + (f" and past {', '.join(dict.fromkeys(past))}" if past else "")
                 + (f", with it on its {on} face" if on != drawn else ""))
        now = _cable_length(s, cable, lines, {(lid, at): x})
        if was is not None and now is not None:
            change = now - was
            words += f": {cid} would run {now:.2f} m, " + (f"{abs(change):.2f} m {'shorter' if change < 0 else 'longer'}" if abs(change) >= 0.005 else "the same length")
            if change <= -0.005 and climbers:
                words += f", so {_runs(climbers)} {'climbs' if len(climbers) == 1 else 'climb'} {abs(change):.2f} m less of it"
        short_of = [w for w in s.wants if isinstance(w, dict) and w.get("what") == "cover" and w.get("of") == cid and w.get("as") is None
                    and isinstance(w.get("least"), (int, float)) and now is not None and now < float(w["least"]) - 1e-6]
        if short_of:  # a cable cut shorter than the cover a want asks of it: a decision between two things asked for. Nothing ever offers changing a want: the restring is offered, saying what it breaks
            w = short_of[0]
            by = f" by {w['by']}" if w.get("by") else ""
            words += f". It breaks {w['id']}, which asks at least {float(w['least']):.2f} m{by}, by {float(w['least']) - now:.2f} m (the table refuses a take that breaks a want)"
            if decision is None:
                decision = {"between": [cid, w["id"]], "want": w["id"], "least_m": float(w["least"]), "would_m": round(now, 3)}
                text = (f"{text}. Moving the fixing would leave {now:.2f} m of cable where {w['id']} asks at least {float(w['least']):.2f} m{by}: it is yours to say whether the cable shortens or the want gives; "
                        "this tool does not offer changing what the design is for. A designer who decides the want gives states it first with `want`")
        if moved > RESTRING_FAR_M:
            words += f". That moves it more than {RESTRING_FAR_M * 1000.0:.0f} mm (this tool's own figure): a change to the design for a hole"
        moves.append({"do": "restring", "words": words + "."} | ({"command": command} if command else {}))
    if found:
        x, face, clear = min(found.values(), key=lambda v: abs(v[0] - at))
        figures["far_mm"] = round(abs(x - at) * 1000.0)
        figures["moved_m"] = {f"{lid}@{at:.4f}": x}
        if drawn not in clear:
            figures["side"] = face
    add([cid] + sorted({x["with"] for x in xs if x.get("with")}), "no", text, figures, moves, waits_on="designer", short=short, kind="cable_in_way", **({"decision": decision} if decision else {}))


def _moved_cable(cable: dict, moved: dict, length: float | None = None) -> dict:
    """A cable with its ends moved: `moved` is {"<line>@<at>": new at}, as a cable note's figures give it; `length`, an along cable's timber's, for an end left at the timber's end."""
    def to_of(line_id, at):
        return next((v for k, v in moved.items() if k.rsplit("@", 1)[0] == line_id and abs(float(k.rsplit("@", 1)[1]) - at) < 1e-3), None)

    c = dict(cable)
    if c.get("kind") == "span":
        c["ends"] = [dict(e, at_m=to_of(e.get("line"), float(e.get("at_m", -1))) or e.get("at_m")) for e in c.get("ends") or []]
        return c
    for key, unstated in (("from_m", 0.0), ("to_m", length)):
        at = float(c[key]) if c.get(key) is not None else unstated
        to = None if at is None else to_of(c.get("line"), at)
        if to is not None:
            c[key] = to
    return c


def _ends_together(s: Structure, notes: list, cables: dict, details, restrung) -> None:
    """The cables whose only trouble is a fixing too near a timber's end, each moved in to its nearest clear place: where all moved together were tried and every one
    then clears (two moved fixings can come near each other), one offer that moves them all, naming them, hangs on each cable's own note in place of its own restring
    (figures.together names them); else each keeps its own. The notes stay one a cable, as the first pass gives them."""
    import copy

    from . import pieces as P
    from .structure import as_filed

    group = [n for n in notes if n.get("kind") == "cable_in_way" and n["figures"].get("ends_only") and any(m.get("command") for m in n["moves"]) and not n.get("decision")]  # one whose cure breaks a want is the designer's decision: never folded into a cure of others
    if len(group) < 2:
        return
    ids = [n["about"][0] for n in group]
    s2 = copy.copy(s)
    lengths = {m.id: as_filed(m).path.length for m in s.lines}
    s2.cables = [_moved_cable(c, next(n for n in group if n["about"][0] == c.get("id"))["figures"]["moved_m"], lengths.get(c.get("line"))) if isinstance(c, dict) and c.get("id") in ids else c for c in s.cables]
    on = sorted({k.rsplit("@", 1)[0] for n in group for k in n["figures"]["moved_m"]})
    still = [x for lid in on for x in P.machine_features(s2, next(m for m in s2.lines if m.id == lid), details=details)["faults"] if x.get("clash") and x.get("for") in ids]
    if still:
        return
    commands = [restrung(cables[i], {(k.rsplit("@", 1)[0], float(k.rsplit("@", 1)[1])): v for k, v in n["figures"]["moved_m"].items()}) for i, n in zip(ids, group)]
    if not all(commands):
        return
    most = max(abs(v - float(k.rsplit("@", 1)[1])) for n in group for k, v in n["figures"]["moved_m"].items())
    import re

    runs = [r.group(1) for n in group for r in [re.search(r"(\S+ would run \d+\.\d+ m, (?:\d+\.\d+ m (?:shorter|longer)|the same length))", n["moves"][0]["words"])] if r]
    rest = [n for n in notes if n.get("kind") == "cable_in_way" and n["figures"].get("has_end") and n not in group]

    def why_not(n) -> str:
        cid, words = n["about"][0], n["moves"][0]["words"] if n["moves"] else ""
        if n.get("decision"):
            return f"{cid}, which would then be shorter than {n['decision']['want']} asks: yours to decide"
        if n["figures"].get("far_mm", 0) > RESTRING_FAR_M * 1000.0:
            return f"{cid}, whose end moves {n['figures']['far_mm']:.0f} mm, a change to the design: its own offer can be taken after this one"
        return f"{cid}, which is in another's way too: its own offer can be taken after this one"

    told = f"This cures {_runs(ids)}, {len(group)} of the {len(group) + len(rest)} cables with a fixing too near a timber's end" + (f"; not {'; nor '.join(why_not(n) for n in rest)}" if rest else "") + ". "
    move = {"do": "restring", "words": told + f"Move each of their fixings in from its timber's end to the nearest place that clears everything, at most {most * 1000.0:.0f} mm, all in one: tried together, every one then clears"
            + (f" ({'; '.join(runs)})." if runs else "."),
            "command": commands[0], "commands": commands}
    for n in group:  # each cable keeps its own note (a note is about one thing); the one move that cures them all hangs on each, the same commands, so the table numbers it once
        n["moves"] = [dict(move, commands=list(commands))]
        n["figures"]["together"] = list(ids)


def _echoed(s: Structure, meeting_id: str, about: list, kind: str) -> dict:
    """Which of the meetings check's notes a note of this check echoes, for a stated meeting: the no it gives of that meeting, asked of it (where the two timbers stand apart
    it says the meeting is stated where nothing meets, not that a bolt has nothing to bolt through); `kind` and `about` where it gives none."""
    from . import meetings

    lines = [a for a in about if a != meeting_id]
    try:
        _, found, _ = meetings.check(s, only=lines[:1] or None, cures=False)
    except Exception:  # noqa: BLE001 - the meetings check says its own trouble; this only names its note
        found = []
    for n in found:
        if n.get("says") == "no" and meeting_id in (n.get("about") or []):
            return {"check": MEETINGS_CHECK, "kind": n.get("kind") or meetings.kind_word(n), "about": sorted(map(str, n["about"]))}
    return {"check": MEETINGS_CHECK, "kind": kind, "about": sorted(about)}


BOLTS_TRIED_MOST = 6  # the most bolts of one size tried in one meeting when saying which fit: this tool's own cap
BOLTS_GUESS = 2  # where two or more fit, two are offered: this tool's own guess at the fewest that keep two timbers from turning about one bolt
BOLT_LOAD_WORDS = "It fits the wood at the catalogue's distances; whether it carries the load is an engineer's to say"


def bolts_that_fit(s: Structure, meeting: dict, details, widen: bool = True) -> dict:
    """Which of the catalogue's bolts fit the wood of one meeting, and how many of each, worked out by pieces.bolt_holes (the same edge, end and spacing distances its
    holes are judged by), counts tried from one up to BOLTS_TRIED_MOST, stopping at the first that does not fit. Gives {"fit": [{"bolt", "most", "offer"}] smallest bolt
    first, "unsaid": bolts whose catalogue entry gives no least edge distance, "why": why no bolt can be laid at all (or None), "short": words on what would make room
    where none fits (or None), "widen": the sections tried that take one of the smallest bolt (only with `widen`; a trial), "widen_bolt"}. Says nothing of the load."""
    from . import pieces as P

    bolts = (details or {}).get("bolts") or {}
    out = {"fit": [], "unsaid": [], "why": None, "short": None, "widen": [], "widen_bolt": None}
    if not bolts:
        out["why"] = "the book of details holds no bolt"
        return out
    first_miss = None
    for bid, b in sorted(bolts.items(), key=lambda kv: (kv[1].get("hole_mm") or 0, kv[0])):
        most = 0
        for n in range(1, BOLTS_TRIED_MOST + 1):
            h = P.bolt_holes(s, dict(meeting, **{"with": bid, "count": n}), details, trying=True)
            if h["why"]:
                out["why"] = h["why"]
                return out
            if h["fits"] is None:
                out["unsaid"].append(bid)
                break
            if not h["fits"]:
                if n == 1 and first_miss is None:
                    first_miss = (bid, b, h)
                break
            if h.get("clear") is False:  # the wood takes them, but no layout of that count keeps clear of what else is on the two timbers: not a count that fits
                if n == 1:
                    out["in_way"] = sorted(set(out.get("in_way") or []) | set(h.get("in_way") or []))
                break
            most = n
        if most:
            out["fit"].append({"bolt": bid, "most": most, "offer": min(BOLTS_GUESS, most)})
    if not out["fit"] and first_miss is None and out.get("in_way"):
        out["short"] = (f"the wood takes a bolt, but no place for one along the stretch where the two meet keeps the catalogue's distances from {', '.join(out['in_way'])}: "
                        "moving that, or a longer stretch, would make room")
    if not out["fit"] and first_miss is not None:
        bid, b, h = first_miss
        would = h.get("would") or {}
        x = would.get("across")
        if x:
            wide = ((P.bolt_holes(s, dict(meeting, **{"with": bid, "count": 1}), details, trying=False).get("would") or {}).get("across") or {}).get("widen") if widen else None  # the sections tried that take one: a trial, so not in a first pass
            out["widen"] = [(w_["line"], f"{w_['section_mm'][0]:g}x{w_['section_mm'][1]:g}") for w_ in wide or []]
            out["widen_bolt"] = bid
            out["short"] = (f"{x['line']} is {x['band_mm']:.0f} mm across, seen along the bolt, and even the smallest bolt the book holds, {bid}, wants {x['wants_mm']:g} mm of wood each side of its middle: "
                            f"a wider {x['line']} would make room")
        elif would.get("face_mm"):
            out["short"] = f"even one {bid}, the smallest bolt the book holds, wants the two to face each other over {would['face_mm']:.0f} mm, seen along the bolt: a longer overlap would make room"
        else:
            out["short"] = (f"even one {bid}, the smallest bolt the book holds, keeps only {h['edge_mm']:.0f} mm from an edge or end where the catalogue asks {b['edge_mm']:g} mm: "
                            "a wider section, or a longer stretch where they meet, would make room")
    return out


BOLT_TRIAL_WORK = {"tried": 0}  # bolt offers made on a copy and the two timbers' features asked again before they are listed: counted, as the rest


def _bolts_new_noes(s: Structure, meeting: dict, details, bolt: str, count: int) -> list:
    """The maker's noes that bolting `meeting` with `count` of `bolt` would make on its two timbers, tried on a copy (machine_features of each, asked again): each as
    (short, what it is about), none where the move makes no new no."""
    import copy

    from . import pieces as P

    BOLT_TRIAL_WORK["tried"] += 1
    s2 = copy.copy(s)
    s2.meetings = [dict(x, **{"with": bolt, "count": count}) if isinstance(x, dict) and x.get("id") == meeting.get("id") else x for x in s.meetings]
    new = []
    for e in meeting.get("joins") or []:
        pair = [next((m for m in st.lines if m.id == e.get("line")), None) for st in (s, s2)]
        if None in pair:
            continue
        ids = [{(x.get("short"), x.get("for"), x.get("with")) for x in P.machine_features(st, line, details=details, cures=False)["faults"] if x.get("says") == "no"} for st, line in zip((s, s2), pair)]
        new += [(sh, ", ".join(a for a in (f, w) if a)) for sh, f, w in sorted(ids[1] - ids[0], key=str) if (sh, ", ".join(a for a in (f, w) if a)) not in new]
    return new


def _extend_new_noes(s: Structure, meeting: dict, details, ext: dict) -> list:
    """The maker's noes that running one timber on (`ext`: pieces._bolt_extend's {"line", "end", "by_mm"}) would make, tried on a copy as the table's extend makes it: the
    features of that timber and of every timber the meeting joins asked again with no cure tried, each new no as (short, what it is about). The meeting's own no, which the
    run-on cures, is not new."""
    from . import meetings as Mt
    from . import pieces as P

    BOLT_TRIAL_WORK["tried"] += 1
    s2, _, _ = Mt._extended(s, ext["line"], ext["end"] == "start", ext["by_mm"] / 1000.0)
    ids = {ext["line"]} | {e.get("line") for e in meeting.get("joins") or []}
    new = []
    for lid in sorted(i for i in ids if i):
        pair = [next((m for m in st.lines if m.id == lid), None) for st in (s, s2)]
        if None in pair:
            continue
        got = [{(x.get("short"), x.get("for"), x.get("with")) for x in P.machine_features(st, line, details=details, cures=False)["faults"] if x.get("says") == "no"} for st, line in zip((s, s2), pair)]
        new += [(sh, ", ".join(a for a in (f, w) if a)) for sh, f, w in sorted(got[1] - got[0], key=str) if (sh, ", ".join(a for a in (f, w) if a)) not in new]
    return new


def _bolt_moves(fit: dict, command_of, reshape_of=None, tried=None) -> list:
    """One move a bolt that fits, each said as what it is: it fits the wood, and the load is an engineer's to say. `command_of(bolt, count)` gives its join command. Where none
    fits and wider sections were tried that take the smallest bolt, the reshape to them (`reshape_of(line, section)` gives each command), the bolt still to be named after.
    `tried(bolt, count)` gives the maker's new noes the bolts would make, asked on a copy: a bolt offer that makes one is not listed, and a line of words says so."""
    moves, said = [], []
    if tried is not None:
        kept = []
        for f in fit["fit"]:
            new = tried(f["bolt"], f["offer"])
            if new:
                said.append(f"{f['offer']} {f['bolt']} ({new[0][0]}: {new[0][1]})")
            else:
                kept.append(f)
        fit = dict(fit, fit=kept)
    if not fit["fit"] and fit.get("widen") and reshape_of is not None:
        secs, bid = fit["widen"], fit["widen_bolt"]
        commands = [reshape_of(lid, sec) for lid, sec in secs] + [command_of(bid, 1)]
        moves.append({"do": "reshape", "words": "Make " + " and ".join(f"{lid} {sec} mm" for lid, sec in secs) + f" and bolt it with 1 {bid}: tried, the bolt then has the wood it wants each side "
                      f"(tried for the bolt, not for the rest of the design). {BOLT_LOAD_WORDS}.", "command": commands[0], "commands": commands})
    for f in fit["fit"]:
        room = f"room for up to {f['most']}" if f["most"] > f["offer"] else ("only one fits, so the two could turn about it unless the joint holds otherwise" if f["most"] == 1 else f"room for {f['most']}")
        guess = "; two is this tool's own guess at the fewest that keep the two from turning about one bolt" if f["offer"] == BOLTS_GUESS else ""
        moves.append({"do": "join", "words": f"Bolt it with {f['offer']} {f['bolt']}, which {'fits' if f['offer'] == 1 else 'fit'} the wood ({room}); whether {'it carries' if f['offer'] == 1 else 'they carry'} the load is an engineer's to say{guess}.", "command": command_of(f["bolt"], f["offer"])})
    if said:
        moves.append({"do": "join", "words": f"Tried, bolting it with {' or '.join(said)} would make a new no on its timbers, so {'that is' if len(said) == 1 else 'those are'} not offered."})
    return moves


def _bolt_words(fit: dict) -> str:
    """What a note says where the book's bolts cannot be offered: why none can be laid, none fits and what would, or which bolts give no edge distance."""
    if fit["why"]:
        return f"No bolt can be offered: {fit['why']}"
    if fit["fit"]:
        return ""
    said = [fit["short"]] if fit["short"] else []
    if fit["unsaid"]:
        said.append(f"{' and '.join(fit['unsaid'])} {'give' if len(fit['unsaid']) > 1 else 'gives'} no least edge distance in the book, so whether {'they fit' if len(fit['unsaid']) > 1 else 'it fits'} is not said")
    return ("No bolt in the book of details fits here: " if fit["short"] else "No bolt can be offered: ") + "; ".join(said) if said else "No bolt in the book of details fits here"


CLASH_WORK = {"tried": 0}  # moves for two features too near each other, made on a copy and the piece asked again before they are offered: counted, as the rest


def _clash_moves(s: Structure, x: dict, cables: dict, meetings: dict, details, feats_of: dict, filed_len: dict, restrung, joined) -> list:
    """The moves for two features of one piece too near each other (x, a clash fault of pieces.clashes): where one is a cable's end, that end moved along the piece away from the
    other (a restring); where one is a meeting whose two timbers run together (bound, or bolted along a flank), the meeting restated with its place moved along both (a join).
    Each is made on a copy and the piece's features asked again (and the other timber's, for a meeting): offered only where that clash goes and no new no of the maker's comes.
    What neither covers stays words, saying the table has no move for it."""
    import copy

    from . import pieces as P
    from . import structure

    piece, mm = x["piece"], x["move_mm"]
    lines = {m.id: m for m in s.lines}

    def noes(st, lid):
        line = next((m for m in st.lines if m.id == lid), None)
        return set() if line is None else {(f.get("short"), f.get("for"), f.get("with")) for f in P.machine_features(st, line, details=details, cures=False)["faults"] if f.get("says") == "no"}

    def cured(s2, on):
        CLASH_WORK["tried"] += 1
        pair = {x.get("for"), x.get("with")}
        for lid in on:
            before, after = noes(s, lid), noes(s2, lid)
            if any({a, b} == pair for _, a, b in after) or after - before:
                return False
        return True

    moves, said = [], []
    for name in [n for n in (x.get("with"), x.get("for")) if n]:
        other = x["for"] if name == x.get("with") else x.get("with")
        mine = [f for f in feats_of.get(piece, []) if f.get("for") == name and f.get("kind") == "hole" and not f.get("threaded")]
        here = [f for f in feats_of.get(piece, []) if f.get("for") == other]
        if not mine or not here:
            continue
        f = min(mine, key=lambda g: abs(g["at_m"] - x["at_m"]) if name == x.get("for") else min(abs(g["at_m"] - h["at_m"]) for h in here))
        near = min(here, key=lambda h: abs(h["at_m"] - f["at_m"]))
        way = 1.0 if f["at_m"] >= near["at_m"] else -1.0  # away from the other
        if name in cables:
            c = cables[name]
            ends = [(e.get("line"), float(e["at_m"])) for e in c.get("ends") or [] if isinstance(e, dict) and isinstance(e.get("at_m"), (int, float))] if c.get("kind") == "span" else \
                   [(c.get("line"), float(c.get("from_m") or 0.0)), (c.get("line"), filed_len.get(c.get("line"), 0.0) if c.get("to_m") is None else float(c["to_m"]))]
            end = min([e for e in ends if e[0] == piece], key=lambda e: abs(e[1] - f["at_m"]), default=None)
            if end is None or abs(end[1] - f["at_m"]) > 0.002:
                continue
            to = round(end[1] + way * mm / 1000.0, 4)
            if not 0.0 <= to <= filed_len.get(piece, 0.0):
                continue
            c2 = copy.deepcopy(c)
            if c2.get("kind") == "span":
                for e in c2["ends"]:
                    if e.get("line") == piece and abs(float(e["at_m"]) - end[1]) < 1e-3:
                        e["at_m"] = to
            elif abs(float(c2.get("from_m") or 0.0) - end[1]) < 1e-3:
                c2["from_m"] = to
            else:
                c2["to_m"] = to
            s2 = copy.copy(s)
            s2.cables = [c2 if isinstance(k, dict) and k.get("id") == name else k for k in s.cables]
            command = restrung(c, {(piece, end[1]): to})
            if command and cured(s2, [piece]):
                words = f"Move {name}'s end on {piece} {mm:.0f} mm, from {end[1]:.3f} to {to:.3f} m, away from {other}: tried, the two then keep their distance and the maker finds no new fault on {piece}"
                was, now = _cable_length(s, c, lines), _cable_length(s, c, lines, {(piece, end[1]): to})
                short_of = [w for w in s.wants if isinstance(w, dict) and w.get("what") == "cover" and w.get("of") == name and w.get("as") is None
                            and isinstance(w.get("least"), (int, float)) and now is not None and now < float(w["least"]) - 1e-6]
                if short_of:  # nothing ever offers changing a want: the move is offered, saying what it breaks
                    words += f"; it breaks {short_of[0]['id']}, which asks at least {float(short_of[0]['least']):.2f} m of {name}, and {name} would run {now:.2f} m (the table refuses a take that breaks a want)"
                moves.append({"do": "restring", "words": words + ".", "command": command} | ({"breaks_wants": [short_of[0]["id"]]} if short_of else {}))
            else:
                said.append(f"moving {name}'s end {mm:.0f} mm was tried and does not clear it")
        elif name in meetings and meetings[name].get("what") in ("bound", "bolted"):
            m = meetings[name]
            js = [e for e in m.get("joins") or [] if isinstance(e, dict)]
            if len(js) != 2 or any(e.get("line") not in lines for e in js):
                continue
            st = {e["line"]: structure.as_filed(lines[e["line"]]).path.station_at(float(e["at_m"])) for e in js}
            t_here = np.asarray(st[piece].tangent)
            if np.linalg.norm(np.cross(t_here, np.asarray(st[[e["line"] for e in js if e["line"] != piece][0]].tangent))) >= math.sin(math.radians(P.M.RUNNING_DEG)):
                said.append(f"{name} is where two timbers cross, so its place is not this tool's to move")
                continue
            moved = [dict(e, at_m=round(float(e["at_m"]) + way * mm / 1000.0 * (1.0 if e["line"] == piece else float(np.sign(np.dot(t_here, np.asarray(st[e["line"]].tangent))) or 1.0)), 4)) for e in js]
            m2 = dict(m, joins=moved)
            s2 = copy.copy(s)
            s2.meetings = [m2 if isinstance(k, dict) and k.get("id") == name else k for k in s.meetings]
            if structure.meeting_faults(m2, {k: structure.as_filed(v) for k, v in lines.items()}) or not cured(s2, [e["line"] for e in js]):
                said.append(f"moving {name} {mm:.0f} mm along both its timbers was tried and does not clear it")
                continue
            moves.append({"do": "join", "words": f"Move {name} {mm:.0f} mm along {piece} (and {' and '.join(e['line'] for e in js if e['line'] != piece)} with it), away from {other}: "
                                                 f"tried, its holes then keep their distance and the maker finds no new fault on either timber.",
                          "command": joined(m2)})
    if not moves:
        moves.append({"do": "move", "words": f"Move {x['for']}" + (f" or {x['with']}" if x.get("with") else "") + f" {mm:.0f} mm along {piece}"
                      + (f" ({'; '.join(said)})" if said else "") + ": the table has no move that states it for what is in the way here."})
    return moves


def _send(s: Structure, folder, details, cures: bool = True) -> tuple[list, list]:
    from . import pieces as P
    from .structure import SIDES, meeting_faults, as_filed

    folder_word = s.name if folder is None else str(folder)
    table = "python -m bower.table"
    cat = details or {}
    ids = {k: sorted((cat.get(k) or {}).keys()) for k in ("bolts", "fixings", "shoes")}
    one_of = {k: ("<" + "|".join(v) + ">") if v else "<an id of the book of details: there is none>" for k, v in ids.items()}
    notes, seen = [], set()
    meetings = {m.get("id"): m for m in s.meetings}
    cables = {c.get("id"): c for c in s.cables if isinstance(c, dict)}
    routes = {r.get("id"): r for r in s.routes if isinstance(r, dict)}

    def add(about, says, text, figures=None, moves=(), waits_on="designer", short=None, *, kind, **more):
        key = (says, text)
        if key not in seen:
            seen.add(key)
            missing = list(more.pop("missing", None) or [])  # what a book lacks for it, by name: a field on every note (empty where it lacks nothing), never read off the words
            notes.append(N.note(SEND, about, says, text, figures or {}, (), list(moves)) | {"waits_on": waits_on, "kind": kind, "missing": missing} | ({"short": short} if short else {}) | more)

    def joined(m, **flags):
        ends = " ".join(f"{e['line']}@{float(e['at_m']):.4f}" for e in m["joins"])
        more = " ".join(f"--{k}={v}" for k, v in flags.items())
        return f"{table} join {folder_word} {m['id']} {ends} --what={m['what']} {more}".strip()

    def restrung(cable, moved: dict):
        """One restring for a cable, with every end of it that moves: `moved` is {(line, old at): new at}."""
        def to_of(line_id, at):
            return next((v for (l_, a_), v in moved.items() if l_ == line_id and abs(a_ - at) < 1e-3), None)

        if cable.get("kind") == "span":
            ends = [dict(e) for e in cable.get("ends") or []]
            if len(ends) != 2 or not all(isinstance(e, dict) for e in ends):
                return None
            for e in ends:
                to = to_of(e.get("line"), float(e.get("at_m", -1)))
                if to is not None:
                    e["at_m"] = to
            return f"{table} restring {folder_word} {cable['id']} --from={ends[0]['line']}@{float(ends[0]['at_m']):.4f} --to={ends[1]['line']}@{float(ends[1]['at_m']):.4f}"
        line_id = cable.get("line")
        length = filed_len.get(line_id, 0.0)
        a0 = float(cable.get("from_m") or 0.0)
        b0 = length if cable.get("to_m") is None else float(cable["to_m"])
        parts = [f"--{w}={to:.4f}" for w, at in (("from", a0), ("to", b0)) for to in [to_of(line_id, at)] if to is not None]
        return f"{table} restring {folder_word} {cable['id']} " + " ".join(parts) if parts else None

    def run_of(cable, line_id, at, length):
        """Where along its piece a cable's end may go: an along cable's end stays its side of the other end; a span's end anywhere on the piece."""
        if cable.get("kind") != "along":
            return 0.0, length
        a0 = float(cable.get("from_m") or 0.0)
        b0 = length if cable.get("to_m") is None else float(cable["to_m"])
        return (0.0, b0 - 0.001) if abs(at - a0) <= abs(at - b0) else (a0 + 0.001, length)

    # what does not fit, and what fits poorly: from each piece's features
    filed_len = {m.id: as_filed(m).path.length for m in s.lines}
    made = P.of(s, details=details, cures=cures)
    pending = {} if cures else {CURES_KEY: CURES_NOT_YET}  # a first pass: what marks a note whose cures were not looked for
    faults =[(piece, x) for piece in made for x in ((piece.get("making") or {}).get("features") or {}).get("faults") or []]
    feats_of = {piece["id"]: ((piece.get("making") or {}).get("features") or {}).get("features") or [] for piece in made}
    by_cable = {}  # each cable's faults, its ends in the order met: {cable: {(line, at): [fault, ...]}}
    for piece, x in faults:
        if x.get("clash") and x["for"] in cables and not x.get("threaded"):  # a threaded cable's hole goes where the cable passes: not cured by moving an end along this piece
            by_cable.setdefault(x["for"], {}).setdefault((x["piece"], x["at_m"]), []).append(x)
    told = set()
    word_of = {v: k for k, v in P.SHORT.items()}
    making_book, turns_tried = P.making_book(), {}  # a turn of one timber is tried once, however many of its notches ask

    def kind_of(x):
        return word_of.get(x.get("short"), "fault")

    for piece, x in faults:
        if x.get("clash") and x["for"] in cables and not x.get("threaded"):
            cid = x["for"]
            if cid not in told:
                told.add(cid)
                if cures:
                    _cable_note(s, cables[cid], by_cable[cid], feats_of, filed_len, details, add, restrung, run_of)
                else:  # a first pass: what is in the way, no clear place searched and no restring
                    _cable_first(cables[cid], by_cable[cid], filed_len, add, pending)
            continue
        about = [a for a in (x.get("for"), x.get("with")) if a] + ([x["piece"]] if kind_of(x) in ("loose", "curve_fit", "cut_unknown") and x.get("piece") else [])  # a slot left loose is in one of the lap's two pieces
        moves, extra = [], {}
        if x.get("route") and x["route"] in routes:
            r = routes[x["route"]]
            if x["says"] == "no" and x.get("clear"):
                moves.append({"do": "route", "words": f"Run it down {x['piece']}'s {x['clear']} face there instead: tried, it clears.",
                              "command": _route_command(table, folder_word, r, x["stretch"], face=x["clear"], as_="channel", lengths=filed_len)})
            add(about, x["says"], x["text"], {}, moves, waits_on=x.get("waits_on", "designer"), short=x.get("short"), kind=kind_of(x), **(pending if x["says"] == "no" else {}))
            continue
        if x.get("threaded") and x["for"] in cables:  # a hole for a cable threaded through a timber: it is where the cable passes
            c = cables[x["for"]]
            rest = [lid for lid in c.get("through") or [] if lid != x["piece"]]
            if x.get("clash"):
                moves.append({"do": "move", "words": (f"Move {x['with']} {x['move_mm']:.0f} mm along {x['piece']}, or s" if x.get("with") and x["with"] not in cables else "S")
                              + f"pan {x['for']} so it passes {x['piece']} {x['move_mm']:.0f} mm " + ("further from its start" if x.get("away", 1.0) > 0 else "nearer its start") + ": the hole is drilled where the cable passes."})
            elif kind_of(x) == "thread_hole":
                moves.append({"do": "detail", "words": f"The maker names the hole: thread_hole_mm (or thread_clearance_mm, added to the cable's diameter) on fixing {c.get('fixing')} in the book of details."
                              if c.get("fixing") else f"Name {x['for']}'s fixing, and the maker the hole it passes through (thread_hole_mm on that fixing in the book of details)."})
            elif kind_of(x) in ("thread_miss", "thread_edge"):
                moves.append({"do": "restring", "words": f"Move {x['for']}'s ends so its straight line passes through {x['piece']}" + (" nearer its centre line" if kind_of(x) == "thread_edge" else "")
                              + f", or take {x['piece']} out of what it is threaded through.", **({"command": f"{table} restring {folder_word} {x['for']} --through={','.join(rest)}"} if rest and kind_of(x) == "thread_miss" else {})})
        elif x.get("clash"):
            if cures:  # the move each way it can be stated, tried on a copy first; what has no move stays words
                moves += _clash_moves(s, x, cables, meetings, details, feats_of, filed_len, restrung, joined)
            else:
                moves.append({"do": "move", "words": f"Move {x['for']}" + (f" or {x['with']}" if x.get("with") else "") + f" {x['move_mm']:.0f} mm along {x['piece']}."})
                extra.update(pending)  # a first pass: the moves are not tried
        elif x.get("would") is not None and x["for"] in meetings:
            m, w = meetings[x["for"]], x["would"]
            if x.get("short") == P.SHORT["no_face"]:  # the meetings check owns this fact: said once, under it; this note says only what it adds, the bolts' wants
                from .meetings import kind_word

                about = [x["for"]] + list(dict.fromkeys(x.get("lines") or []))
                extra = {"echo_of": MEETINGS_CHECK, "echoes": _echoed(s, x["for"], about, kind_word({"short": P.SHORT["no_face"]}))}
                if w.get("face_mm"):
                    x = dict(x, text=f"{x['for']}: {m.get('count')} {m.get('with')} at the catalogue's distances want the two to face each other over {w['face_mm']:.0f} mm, seen along the bolt (that they do not is the meetings check's no)")
            if w.get("extend") and cures:  # a bolt too near a timber's end: that timber run on, tried on a copy for the maker's new noes before it is offered
                ext = w["extend"]
                new = _extend_new_noes(s, m, details, ext)
                command = f"{table} extend {folder_word} {ext['line']} --{ext['end']}={ext['by_mm'] / 1000.0:.3f}"
                if new:
                    moves.append({"do": "extend", "words": f"Tried, running {ext['line']} on {ext['by_mm']} mm at its {ext['end']} gives the bolt its end distance but makes a new no ({new[0][0]}: {new[0][1]}), so it is not offered."})
                else:
                    moves.append({"do": "extend", "words": f"Run {ext['line']} on {ext['by_mm']} mm at its {ext['end']}, straight on along the way its end points: tried, {m.get('count')} {m.get('with')} then "
                                  f"{'have' if m.get('count') != 1 else 'has'} the catalogue's end distance, and the maker finds no new no. The longer tip is the designer's to judge by eye.", "command": command})
            elif kind_of(x) == "bolt_end" and not cures:
                extra.update(pending)  # a first pass: the run-on is not tried
            if w.get("count"):
                moves.append({"do": "join", "words": f"Bolt it with {w['count']} {m.get('with')}.", "command": joined(m, **{"with": m.get("with"), "count": w["count"]})})
            if w.get("bolt"):
                moves.append({"do": "join", "words": f"Bolt it with {m.get('count')} {w['bolt']}.", "command": joined(m, **{"with": w["bolt"], "count": m.get("count")})})
            x_ = w.get("across") or {}
            if x_.get("widen"):
                secs = [(w_["line"], f"{w_['section_mm'][0]:g}x{w_['section_mm'][1]:g}") for w_ in x_["widen"]]
                moves.append({"do": "reshape", "words": "Make " + " and ".join(f"{lid} {sec} mm" for lid, sec in secs) + f", so {m.get('count')} {m.get('with')} have the wood they want each side: tried for the bolts, not for the rest of the design.",
                              "command": f"{table} reshape {folder_word} {secs[0][0]} --section={secs[0][1]}",
                              **({"commands": [f"{table} reshape {folder_word} {lid} --section={sec}" for lid, sec in secs]} if len(secs) > 1 else {})})  # the table takes each in turn
            if w.get("face_mm"):
                end = [e for e in m["joins"] if min(float(e["at_m"]), filed_len.get(e["line"], 0.0) - float(e["at_m"])) <= P.END_MEETING_M]
                other = [e["line"] for e in m["joins"] if e not in end]
                moves.append({"do": "draw", "words": f"Give the two a longer overlap: {w['face_mm']:.0f} mm where they face each other, seen along the bolt"
                              + (f". The meetings check offers the move: run {end[0]['line']}'s end on past {other[0]} and lap it, flush on one layer." if end and other else ".")})
        if not cures and (kind_of(x) == "loose" and x["for"] in meetings or x.get("short") == P.SHORT["narrow"] and x.get("would") is not None):
            extra.update(pending)  # a first pass: the cut to the curve and the turn, or a wider section for the bolt, are not tried
        elif kind_of(x) == "loose" and x["for"] in meetings:
            m = meetings[x["for"]]
            lean = f" (at most {x['curve_play_mm']:.1f} mm of play would remain beside {x.get('other')})" if x.get("curve_play_mm", 0.0) >= 0.05 else ""
            way = x.get("curve_way") or "drops in square to the floor"
            moves.append({"do": "join", "words": f"Cut the notch to the curve: its walls follow {x.get('other')}'s faces as it {way}, not straight sides{lean}. "
                          + ("" if way.startswith("drops") else P.BOTH_WAYS_WORDS)
                          + "That is five-axis work, which the fabricator must confirm they can cut."
                          + ("" if join_takes_fit() else " The table's join does not take --fit yet, so this is said, not offered as a move."),
                          **({"command": joined(m, fit=P.FIT_CURVE)} if join_takes_fit() else {})})
            if x.get("piece"):  # then: turn the timber in the notch so it stands square in it, where one turn does it and is tried
                try:
                    turn, why = turn_to_square(s, x["for"], x["piece"], making_book, table, folder_word, turns_tried)
                except Exception as error:  # noqa: BLE001 - the tool's own fault in trying one turn: said in the note, the rest answered
                    if P.CUT_RAISES:
                        raise
                    turn, why = None, f"No turn is offered: this tool could not try one ({type(error).__name__}), its own fault"
                if turn is not None:
                    moves.append(turn)
                elif why:
                    x = dict(x, text=f"{x['text']}. {why.rstrip('.')}")
        fig = {k: x[k] for k in ("move_mm", "would", "drilled", "fails") if k in x}  # fails: which of the catalogue's distances leaves a bolt no room, a field (pieces._bolt_fails)
        if isinstance(x.get("drilled"), dict):  # a skew or long hole: its two figures a designer reads, named (figures_said)
            d_, said = x["drilled"], {}
            for k, words, book_key in (("off_square_deg", "how far off square it is drilled", P.DRILL_FIGURES[0]), ("length_mm", "how long the hole runs", P.DRILL_FIGURES[1])):
                if isinstance(d_.get(k), (int, float)):
                    fig[k] = d_[k]
                    said[k] = {"words": words, "unit": "degrees" if k.endswith("deg") else "mm", "worse": "higher"}
                    if isinstance((d_.get("book") or {}).get(book_key), (int, float)):
                        said[k].update(limit=d_["book"][book_key], words=f"{words} (weighed against the making book's {book_key})")
            if said:
                extra = dict(extra, figures_said=said)
        add(about, x["says"], x["text"], fig, moves, waits_on=x.get("waits_on", "designer"), short=x.get("short"), kind=kind_of(x), missing=x.get("missing"), **extra)
    if cures:  # the cables moved together are a trial: a first pass leaves each its own note
        _ends_together(s, notes, cables, details, restrung)
    # what is not stated, of each meeting, cable and foot
    filed = {m.id: as_filed(m) for m in s.lines}
    for m in s.meetings:
        mid = m.get("id")
        if meeting_faults(m, filed):
            continue
        if m.get("what") == "lap" and m.get("with") is not None and isinstance(m.get("count"), int):
            add([mid], "unknown", f"{mid}: the catalogue says nothing of how many bolts a notched lap needs, if any (its shoulders bear some of what a bolt would): "
                f"{m['count']} {m['with']} is the design's word, for the engineer to confirm or the maker to say",
                waits_on="engineer", short="bolts in a lap the book says nothing of", kind="lap_bolts")
        if m.get("what") == "lap" and not isinstance(m.get("cut_share"), (int, float)):
            add([mid], "unknown", f"{mid}: how the lap's pass is shared between the two timbers is not stated, so neither notch's depth is known", short="a lap's cut not stated", kind="lap_cut",
                moves=[{"do": "join", "words": "State the lap's cut: half from each, or a share.", "command": joined(m, cut="half")}])
        elif m.get("what") == "bolted" or m.get("with") is not None:
            if m.get("with") is None or not isinstance(m.get("count"), int):
                fit = bolts_that_fit(s, m, details, widen=cures)
                no_bolt = _bolt_words(fit)
                add([mid], "unknown", f"{mid}: which bolt and how many are not stated" + (f". {no_bolt}" if no_bolt else ""), short="a meeting's bolts not stated", kind="bolts_unstated",
                    figures={"bolts_fit": [{k: f[k] for k in ("bolt", "most")} for f in fit["fit"]]},
                    moves=_bolt_moves(fit, lambda b, n: joined(m, **{"with": b, "count": n}), lambda lid, sec: f"{table} reshape {folder_word} {lid} --section={sec}", tried=lambda b, n, m=m: _bolts_new_noes(s, m, details, b, n)),
                    **(pending if not fit["fit"] and fit["short"] and fit["widen_bolt"] else {}))  # none fits: a wider section is tried only in the pass with cures
            elif m.get("with") not in (cat.get("bolts") or {}):
                found = bolts_that_fit(s, m, details, widen=False)
                n_ = m["count"]
                fit = dict(found, fit=[dict(f, offer=n_) for f in found["fit"] if f["most"] >= n_])  # as many as the design says, of a bolt the book holds that fits that many
                fewer = max(found["fit"], key=lambda f: (f["most"], -found["fit"].index(f)), default=None)
                no_bolt = "" if fit["fit"] else (f"No bolt the book holds fits {n_} here: the most is {fewer['most']} {fewer['bolt']}" if fewer else _bolt_words(found))
                if not fit["fit"] and fewer:
                    fit["fit"] = [dict(fewer, offer=fewer["most"])]
                add([mid], "unknown", f"{mid}: the bolt {m.get('with')!r} is not in the book of details" + (f". {no_bolt}" if no_bolt else ""), short="a bolt the book does not hold", kind="bolt_unknown",
                    moves=_bolt_moves(fit, lambda b, n: joined(m, **{"with": b, "count": n}), tried=lambda b, n, m=m: _bolts_new_noes(s, m, details, b, n)), waits_on="designer" if fit["fit"] or details else "maker")
        elif m.get("what") == "bound" and not (P.made_where(s, m)["stated"] and P.made_where(s, m)["made"] == "shop") and not P.bound_uncut(m):
            add([mid], "unknown", *_binding_note(s, m, details, joined, P.made_where(s, m)), short="what holds a binding not stated", kind="binding_unstated")
        elif m.get("what") == "splice":  # how a splice is cut cannot be stated at the table yet: a gap of this tool's own, which waits on nobody else
            add([mid], "unknown", f"{mid}: a splice, end to end. This tool cannot state how a splice is cut yet, so nothing is cut for it. A fabricator would make it one of three ways: "
                "a glued scarf (in the shop, the two ends cut to one long slope and glued), a halved splice (half of each end cut away and the two bolted through), "
                "or plates bolted through (steel plates on the faces, or one plate in a slot in the timber). Which one is a choice about how it looks as much as how it is made",
                waits_on="tool", short="a splice this tool cannot state yet", kind="splice_unstated")
        elif m.get("what") not in ("lap", "bolted", "bound"):
            add([mid], "unknown", f"{mid}: a {m.get('what')} joint: what to cut for it is not stated", short="a joint with nothing stated to cut", kind="joint_unstated",
                moves=[{"do": "join", "words": f"State it as a lap (--what=lap --cut=half) or bolted (--what=bolted --with={one_of['bolts']} --count=<n>)."}])
    for c in cables.values():
        if not c.get("fixing") or c["fixing"] not in (cat.get("fixings") or {}):
            what = "its fixing is not stated" if not c.get("fixing") else f"its fixing {c['fixing']!r} is not in the book of details"
            add([c["id"]], "unknown", f"{c['id']}: {what}" + ("" if ids["fixings"] else ": the book of details holds no fixing, which is the maker's to give"),
                short="a cable's fixing not stated" if not c.get("fixing") else "a fixing the book does not hold", kind="cable_fixing", waits_on="designer" if ids["fixings"] else "maker",
                moves=[{"do": "restring", "words": f"Fix it with {fx}: {(cat['fixings'][fx].get('what') or fx)}" + (", through the timber" if cat["fixings"][fx].get("through") else "") + ".",
                        "command": f"{table} restring {folder_word} {c['id']} --fixing={fx}"} for fx in ids["fixings"]])
        if c.get("kind") == "along" and c.get("side") not in SIDES:
            add([c["id"]], "unknown", f"{c['id']}: the face it runs on is not stated", short="a cable's face not stated", kind="cable_face",
                moves=[{"do": "restring", "words": f"Run it on its {side} face.", "command": f"{table} restring {folder_word} {c['id']} --side={side}"} for side in SIDES])
    shoe_moves = lambda f: [{"do": "foot", "words": f"Stand it on {sh}: {cat['shoes'][sh].get('what') or sh}" + (f", holding {'as a pin' if cat['shoes'][sh]['holds'] == 'pin' else cat['shoes'][sh]['holds']}" if cat["shoes"][sh].get("holds") else "") + ".",  # noqa: E731
                             "command": f"{table} foot {folder_word} {f.get('id')} --shoe={sh}"} for sh in ids["shoes"]]
    no_shoe = "" if ids["shoes"] else ": the book of details holds no shoe, which is the maker's to give"
    for f in s.feet:
        if isinstance(f, dict) and not P.foot_stated(f, details):
            add([f.get("id")], "unknown", f"{f.get('id')}: how the foot holds and what holds it are not stated{no_shoe}", short="a foot's hold not stated", kind="foot_hold",
                moves=shoe_moves(f), waits_on="designer" if ids["shoes"] else "maker")
        elif isinstance(f, dict) and isinstance(f.get("detail"), dict) and f["detail"].get("shoe") and f["detail"]["shoe"] not in (cat.get("shoes") or {}):
            add([f.get("id")], "unknown", f"{f.get('id')}: the shoe {f['detail']['shoe']!r} is not in the book of details{no_shoe}", short="a shoe the book does not hold", kind="shoe_unknown",
                moves=shoe_moves(f), waits_on="designer" if ids["shoes"] else "maker")
    ties = P.ties_of(s)
    anchors = sorted((cat.get("anchors") or {}).keys())
    bare = [str(t.get("id")) for t in ties if not P.tie_fixing(t)]
    for tid in bare:  # one note a tie: a note is about one thing, so one more tie adds one note and leaves the rest as they were
        if anchors:
            add([tid], "unknown", f"{tid}: no fixing is stated for it", short="a tie's fixing not stated", kind="tie_fixing",
                moves=[{"do": "tie", "words": f"Name its fixing: {table} tie {folder_word} {tid} ... --with=<{'|'.join(anchors)}>"}])
            continue
        add([tid], "unknown", f"{tid}: no fixing is stated, and the catalogue holds none for fixing a timber to a wall or building: what it is, the hole or plate it asks of the timber, and what it carries are the maker's to give",
            short="a tie's fixing not stated", waits_on="maker", kind="tie_fixing", missing=["anchors"])  # how its hole is drilled, if skew or long, is its own note (kind drilled)
    for t in ties:
        named = P.tie_fixing(t)
        if named and named not in (cat.get("anchors") or {}) and named not in (cat.get("fixings") or {}):
            add([t.get("id")], "unknown", f"{t.get('id')}: its fixing {named!r} is not in the book of details", short="a fixing the book does not hold", kind="tie_fixing_unknown",
                moves=[{"do": "tie", "words": f"Name a fixing the book holds: {table} tie {folder_word} {t.get('id')} ... --with=<{'|'.join(anchors) or 'none: the book holds no anchor'}>"}])
    heavy = [c for c in s.containers if isinstance(c, dict) and isinstance(c.get("on"), dict) and c["on"].get("line")]
    hangers = sorted((cat.get("hangers") or {}).values(), key=lambda h: h["holds_kg"])
    unhung = [c for c in heavy if isinstance(c.get("volume_l"), (int, float)) and not any(h["holds_kg"] >= float(c["volume_l"]) * P.SOIL_WET_KG_PER_L for h in hangers)]
    for c in unhung:  # one note a container, its own weight
        kg = float(c["volume_l"]) * P.SOIL_WET_KG_PER_L
        add([str(c.get("id"))], "unknown", f"{c.get('id')}: the catalogue holds no hanger made to carry it ({kg:.0f} kg, the soil wet at {P.SOIL_WET_KG_PER_L:g} kg a litre, this tool's own guess)"
            + ("" if not hangers else f"; its strongest carries {hangers[-1]['holds_kg']:g} kg") + ": what hangs it and the holes it asks of the timber are the maker's to give",
            short="a container with no hanger in the book", kind="no_hanger", waits_on="maker", figures={"kg": round(kg, 1)})
    for c in heavy:
        if c["on"].get("side") not in SIDES:
            add([c.get("id")], "unknown", f"{c.get('id')}: the face it hangs on is not stated", short="a container's face not stated", kind="container_face",
                moves=[{"do": "container", "words": f"Hang it on {c['on']['line']}'s {side} face.",
                        "command": f"{table} container {folder_word} {c.get('id')} {c['on']['line']}@{float(c['on'].get('at_m') or 0.0):.4f}" + (f" --volume={c['volume_l']:g}" if isinstance(c.get("volume_l"), (int, float)) else "") + f" --side={side}"}
                       for side in SIDES])
    for r in routes.values():
        if not isinstance(r.get("diameter_mm"), (int, float)):
            add([r.get("id")], "unknown", f"{r.get('id')}: the pipe's diameter is not stated, so how wide a channel or bore it asks is not known", short="a route's diameter not stated", kind="route_diameter",
                moves=[{"do": "route", "words": f"State it: {_route_command(table, folder_word, r, None, lengths={m.id: as_filed(m).path.length for m in s.lines})} --diameter=<mm>"}])
    for t in ties:  # one note a tie, naming what it is fixed to
        add([str(t.get("id"))], "unknown", f"Whether {t.get('id')} may be fixed to {t.get('to')}, and whether it can take it, is the site's to say.", waits_on="site", short="ties the site must allow", kind="site_ties")
    if details is None:
        add([], "unknown", "There is no book of details (book/details.json), so no bolt, fixing or shoe can be sized", moves=[{"do": "book", "words": "Give the book of details."}], waits_on="maker", short="no book of details", kind="no_book")
    if not notes:
        add([], "fine", "Every piece can be made from what is stated: nothing is in another's way, and every meeting, cable and foot is stated.", waits_on=None, kind="fine")
    counts = {w: sum(1 for n in notes if n["says"] == w) for w in N.SAYS}
    return [{"id": SEND, "asks": ASKS_SEND, "book": (details or {}).get("name"), "things": counts}], json.loads(json.dumps(notes))
