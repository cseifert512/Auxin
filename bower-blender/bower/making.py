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

import math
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
ASKS_COUNT = "What does the curving take, all told?"  # a measure, not a judgement: kept out of ASKS, which are asked of each line
TURN_STEP_DEG = 1.0  # the turns of a section that are weighed: every whole degree. A choice of this tool
TURN_LEAST_DEG = 1.0  # and a turn smaller than this is not offered
ONE_WAY_SLACK = 1e-4  # turns whose share of bending in one way is within this of the most are as good as each other in that: about half a degree either side of the best. A choice of this tool
ONE = {"lamellae": "lamella", "layers": "layer"}
STEP_M = 0.1  # how far apart a line is looked at
TWIST_WORTH_SAYING_DEG = 1.0  # a line that turns less than this along its whole length is not twisted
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
    for st in path.stations(step):
        seg, t = path._locate(st.s)
        t = min(max(t, 1e-6), 1.0 - 1e-6)
        velocity = path.velocity(seg, t)
        speed = norm(velocity)
        bend = mul(reject(path.acceleration(seg, t), mul(velocity, 1.0 / speed)), 1.0 / (speed * speed)) if speed > 1e-9 else (0.0, 0.0, 0.0)
        turn = 0.0
        if before is not None and st.s > before.s:
            carried = unit(reject(before.depth_axis, st.tangent))
            turn = math.atan2(dot(cross(carried, st.depth_axis), st.tangent), dot(carried, st.depth_axis)) / (st.s - before.s)
        kd, kw = dot(bend, st.depth_axis), dot(bend, st.width_axis)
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
    return {"glue_lines": made, "glue_lines_straight": joints(deep["default"], wide["default"]), "thinnest_mm": None if thin[0] is None else round(thin[0], 1), "thinnest": thin[1],
            "ways_bent": sum(1 for w in (deep, wide) if w["says"] != "fine"), "rank": rank}


def _key(weighed: dict) -> tuple:
    """How much a rib takes, for comparing: the worst that is said of it, then its glue lines, then (thicker is less) its thinnest board."""
    return (weighed["rank"], math.inf if weighed["glue_lines"] is None else weighed["glue_lines"], -(weighed["thinnest_mm"] or 0.0))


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


def _keeping(line: Member, found: dict, book: Book, along: list, folder) -> tuple[list, list]:
    """What would take less and keep the curve: sentences for the note, and moves, each tried against this check before it is offered."""
    now = weigh(found)
    said, moves, best = [], [], _key(now)
    glue_now = "it cannot be counted" if now["glue_lines"] is None else f"as drawn it takes {now['glue_lines']}"

    def then_words(then: dict, w: dict, curve: str = "the same curve") -> str:
        glue = "" if w["glue_lines"] is None else f"; {w['glue_lines']} glue lines, where {glue_now}"
        return f"{curve} then takes {_takes(then)}, and this check would say {then['says']}{glue}"

    deg = best_turn(line, book, along)
    if abs(deg) >= TURN_LEAST_DEG:
        member = turned(line, deg)
        then = laminate(member, book)
        w = weigh(then)
        if _key(w) < best:
            best = _key(w)
            said.append(f"Turned {abs(deg):.0f} degrees about its centre line, the same curve would take {_takes(then)}.")
            moves.append({"do": "reshape", "line": line.id, "turn_deg": round(deg, 1), "then": {"says": then["says"], **{k: v for k, v in w.items() if k != "rank"}},
                          "command": f"python -m bower.table reshape {folder} {line.id} --turn={deg:.1f}",
                          "words": f"Turn its section {abs(deg):.0f} degrees about its centre line: {then_words(then, w)}."})
    from .pieces import FLAT_BED_MM  # one flat bed forms a centre line within this of its plane: bower/pieces.py's choice, not a figure of the making line

    out_mm, point, normal = off_plane(line)
    leaves = out_mm > FLAT_BED_MM
    if leaves:
        said.append(f"Its centre line leaves its own plane by up to {out_mm:.0f} mm, and a rib in one plane bends one way only.")
    flat = laid_flat(line, point, normal) if leaves else line
    tried = []
    for square in (False, True):
        member = faced_to(flat, normal, square)
        then = laminate(member, book)
        tried.append((_key(weigh(then)), square, member, then))
    key, square, member, then = min(tried, key=lambda x: x[:2])
    if key < best:
        w = weigh(then)
        anchors = [[[round(c, 5) + 0.0 for c in p] for p in (a.co, a.handle_left, a.handle_right)] + [[round(c, 6) + 0.0 for c in a.depth_axis]] for a in member.path.anchors]
        facing = "its width" if square else "its depth"
        if leaves:
            short = f"Laid in that plane with {facing} in it all along, it would take {_takes(then)}."
            words = f"Lay its curve in one plane (no point of it moved more than {_moved_mm(line, member):.0f} mm, its ends kept) with {facing} in that plane all along"
        else:
            short = f"Faced to the plane of its curve, {facing} in it all along, it would take {_takes(then)}."
            words = f"Face its section to the plane of its curve, {facing} in it all along (where now it turns out of it)"
        said.append(short)
        moves.append({"do": "reshape", "line": line.id, "anchors": anchors,  # in words only, with no command, until the table's reshape keeps each anchor's facing as given
                      "plane_normal": [round(c, 4) + 0.0 for c in normal], "moved_mm": round(_moved_mm(line, member), 1), "then": {"says": then["says"], **{k: v for k, v in w.items() if k != "rank"}},
                      "words": f"{words}: {then_words(then, w, 'the curve' if leaves else 'the same curve')}."})
    for way, side, standard, word in WAYS:
        w = found[way]
        if w["says"] == "fine":
            continue
        half = w["size_mm"] / 2000.0
        slim = boards(w["radius_m"] - half / 2.0, half, book.value(standard), book)
        if slim["says"] == "fine":
            words = f"Made as two ribs of {half * 1000.0:.0f} mm in its {side}, laid together, each would take the line's own {slim['count']} {word} of {slim['mm']:.0f} mm in that way."
            said.append(words)
            moves.append({"do": "slimmer", "line": line.id, "way": way, "size_mm": round(half * 1000.0, 1), "words": words})
    return said, moves


def _in_words(line: Member, found: dict, book: Book, along: list | None = None, folder=None) -> tuple[str, list]:
    """A line's laminating answer in plain words, and the moves that would change it.

    First what the curve takes, then what would take less and keep it, and last the easing,
    which straightens it.
    """
    along = bends(line) if along is None else along
    said, ease = [], []
    for way, side, standard, _ in WAYS:
        w = found[way]
        if w["says"] == "fine":
            continue
        word, size, own = w["word"], w["size_mm"], w["size_mm"] / w["default"]
        opening = f"In its {side} ({size:.0f} mm) it bends to a radius of {w['radius_m']:.2f} m, tightest {w['at_m']:.1f} m along."
        if w["says"] == "costs" and w["by"] == "bend.fine_ratio":
            said.append(f"{opening} That takes {word} of {w['mm']:.0f} mm, {w['count']} of them, where the line's own would be {w['default']} of {own:.0f} mm.")
        elif w["says"] == "costs":
            said.append(f"{opening} Only the loosest rule in the book allows that, with {w['count']} {word} of {w['mm']:.0f} mm: a maker would call it hard work.")
        else:
            least = book.value("bend.least_ratio") * book.value("lamella.thinnest_mm") / 1000.0 + size / 2000.0
            said.append(f"{opening} No rule in the book allows that with any {word}: with the thinnest, {book.value('lamella.thinnest_mm'):.0f} mm, the tightest is {least:.2f} m.")
            ease.append(({"do": "ease", "line": line.id, "way": way, "stretches_m": [[round(a, 2), round(b, 2)] for a, b in w["stretches"]], "radius_m": round(least, 3)}, f"ease the bend in its {side} to {least:.2f} m or more, straightening the curve, and it can be laminated at all."))
        spans = " and ".join(f"{a:.1f} to {b:.1f} m" for a, b in w["stretches"])
        ease.append(({"do": "ease", "line": line.id, "way": way, "stretches_m": [[round(a, 2), round(b, 2)] for a, b in w["stretches"]], "radius_m": round(w["fine_from_radius_m"], 3)}, f"ease the bend in its {side} to {w['fine_from_radius_m']:.2f} m or more ({spans} along it), straightening the curve, and the line's own {own:.0f} mm {word} do."))
    w = weigh(found)
    glue = "its glue lines cannot be counted, since no rule in the book allows its bend" if w["glue_lines"] is None else f"it takes {w['glue_lines']} glue lines, where a straight rib of its section would take {w['glue_lines_straight']}"
    thin = "" if w["thinnest_mm"] is None else f"; its thinnest {w['thinnest']} is {w['thinnest_mm']:.0f} mm"
    said.append(f"All told {glue}{thin}; it bends {'two ways' if w['ways_bent'] == 2 else 'one way'}.")
    keep_said, moves = _keeping(line, found, book, along, folder)
    said += keep_said
    said.append("Or the bend can be eased, at the cost of the curve." if moves else "Easing the bend would do it, at the cost of the curve.")
    lead = "Or e" if moves else "E"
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


def check(s: Structure, book: Book, step: float = STEP_M, folder=None) -> tuple[list, list, dict]:
    """Every line of a structure against the making line: the checks run, their notes, and what is said along each line.

    `folder` is the working folder as it is to be named in a move's command (the structure's
    name where none is given). Where the structure has more than one line, one more note
    measures what the curving takes all told (`COUNT`): it judges nothing, so it is marked as a
    measure, says fine in the file and paints nothing. Of one line, its own note says as much.
    """
    folder = s.name if folder is None else folder
    notes, paint, weighed = {}, {}, {}

    def tell(check_id: str, line: Member, says: str, text: str, figures: dict, rests_on, moves=()) -> None:
        """Lines that get the same answer word for word share one note: they are one shape to the maker."""
        if (check_id, text) in notes:
            notes[check_id, text]["about"].append(line.id)
        else:
            notes[check_id, text] = N.note(check_id, line.id, says, text, figures, rests_on, moves)

    counts = {key: {word: 0 for word in N.SAYS} for key in ASKS}
    rules = [book.get(key) for key in ("bend.fine_ratio", "bend.least_ratio", "lamella.thinnest_mm", "lamella.standard_mm", "layer.standard_mm", "bend.full_strength_ratio")]
    bed = book.get("bed.length_m")
    can_twist = book.get("twist.most_deg_per_m") if "twist.most_deg_per_m" in book else None
    for line in s.lines:
        along = bends(line, step)
        found = laminate(line, book, along)
        weighed[line.id] = weigh(found)
        swing, fastest = twist(along)
        twisted = swing >= TWIST_WORTH_SAYING_DEG
        twist_says = "fine" if not twisted or (can_twist and fastest <= can_twist.value) else ("no" if can_twist else "unknown")
        length_says = "fine" if line.path.length <= bed.value else "no"
        counts[LAMINATE][found["says"]] += 1
        counts[TWIST][twist_says] += 1
        counts[LENGTH][length_says] += 1

        said = list(found["along"])
        if twist_says != "fine":
            said = [N.worst((x, twist_says)) if abs(math.degrees(p["turn"])) >= TWISTING_DEG_PER_M else x for x, p in zip(said, along)]
        if length_says != "fine":
            said = [N.worst((x, length_says)) for x in said]
        paint[line.id] = {"step_m": round(line.path.length / max(1, len(along) - 1), 5), "says": "".join(N.LETTER[x] for x in said)}

        if found["says"] != "fine":
            text, moves = _in_words(line, found, book, along, folder)
            figures = {"length_m": round(line.path.length, 3), **{way: {k: (round(v, 4) if isinstance(v, float) else v) for k, v in found[way].items() if k not in ("stretches", "word")} for way, *_ in WAYS},
                       **{k: v for k, v in weighed[line.id].items() if k != "rank"}}
            tell(LAMINATE, line, found["says"], text, figures, rules, moves)
        if twist_says != "fine":
            figures = {"swing_deg": round(swing, 1), "fastest_deg_per_m": round(fastest, 1)}
            if can_twist:
                text = f"Its section swings through {swing:.0f} degrees along it, {fastest:.0f} degrees a metre at the fastest, and the line gives a rib {can_twist.value:.0f} a metre at most."
            else:
                text = f"Its section swings through {swing:.0f} degrees along it, {fastest:.0f} degrees a metre at the fastest. The book has no figure for how the line gives a rib twist, so nothing can be said."
            tell(TWIST, line, twist_says, text, figures, [can_twist] if can_twist else [])
        if length_says != "fine":
            pieces = math.ceil(line.path.length / bed.value)
            tell(LENGTH, line, "no", f"It is {line.path.length:.1f} m long and the bed is {bed.value:.0f} m: it is made in {pieces} and spliced.", {"length_m": round(line.path.length, 3)}, [bed], [{"do": "splice", "line": line.id, "pieces": pieces, "words": f"Make it in {pieces} pieces and splice them."}])
    checks = [{"id": key, "asks": asks, "book": book.name, "lines": counts[key]} for key, asks in ASKS.items()]
    out = list(notes.values())
    if len(s.lines) > 1:
        checks.append({"id": COUNT, "asks": ASKS_COUNT, "book": book.name, "structures": {"fine": 1, "costs": 0, "no": 0, "unknown": 0}})
        out.append(N.note(COUNT, [], "fine", *count(weighed), rules) | {"measure": True})
    return checks, out, paint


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
