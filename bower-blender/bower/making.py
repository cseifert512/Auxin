"""Can our line make each rib? Three questions about laminating a curved timber, answered while a form is drawn.

A curved rib is made of thin boards (lamellae) bent and glued. How tight a board will bend goes
with how thin it is, so a curve does not simply pass or fail: a tighter curve is made of
thinner boards, and more of them. This check says, for every line of a structure:

    making.laminate   how tight it bends, each of its two ways, where, what lamellae that
                      takes, and what would have to give for the line's own lamellae to do
    making.twist      how far its section turns along it. Until the book says how a rib is
                      given twist, the answer is unknown, and says so
    making.length     whether it fits the bed it is formed on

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

from . import notes as N
from .book import Book
from .centreline import cross, dot, mul, norm, reject, unit
from .member import Member
from .structure import Structure

LAMINATE, TWIST, LENGTH = "making.laminate", "making.twist", "making.length"
ASKS = {
    LAMINATE: "Can our line laminate each rib to its curve, and with what lamellae?",
    TWIST: "Can our line give each rib its twist?",
    LENGTH: "Does each rib fit the bed it is formed on?",
}
STEP_M = 0.1  # how far apart a line is looked at
TWIST_WORTH_SAYING_DEG = 1.0  # a line that turns less than this along its whole length is not twisted
TWISTING_DEG_PER_M = 0.5  # and a stretch is painted as twisting where it turns faster than this
WAYS = (("deep", "depth", "lamella.standard_mm", "lamellae"), ("wide", "width", "layer.standard_mm", "layers"))


def bends(member: Member, step: float = STEP_M) -> list[dict]:
    """Along a line: how far along, how sharply it bends each of its two ways, and how fast its section turns.

    `deep` and `wide` are bends in 1/m (one over the radius of the line itself), in the plane
    of the section's depth and of its width. `turn` is in radians a metre.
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
        out.append({"s": st.s, "deep": abs(dot(bend, st.depth_axis)), "wide": abs(dot(bend, st.width_axis)), "turn": turn})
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


def _in_words(line: Member, found: dict, book: Book) -> tuple[str, list]:
    """A line's laminating answer in plain words, and the moves that would change it."""
    said, moves = [], []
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
            moves.append({"do": "ease", "line": line.id, "way": way, "stretches_m": [[round(a, 2), round(b, 2)] for a, b in w["stretches"]], "radius_m": round(least, 3), "words": f"Ease the bend in its {side} to {least:.2f} m or more and it can be laminated at all."})
        spans = " and ".join(f"{a:.1f} to {b:.1f} m" for a, b in w["stretches"])
        moves.append({"do": "ease", "line": line.id, "way": way, "stretches_m": [[round(a, 2), round(b, 2)] for a, b in w["stretches"]], "radius_m": round(w["fine_from_radius_m"], 3), "words": f"Ease the bend in its {side} to {w['fine_from_radius_m']:.2f} m or more ({spans} along it) and the line's own {own:.0f} mm {word} do."})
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


def check(s: Structure, book: Book, step: float = STEP_M) -> tuple[list, list, dict]:
    """Every line of a structure against the making line: the checks run, their notes, and what is said along each line."""
    notes, paint = {}, {}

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
        turned, fastest = twist(along)
        twisted = turned >= TWIST_WORTH_SAYING_DEG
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
            text, moves = _in_words(line, found, book)
            figures = {"length_m": round(line.path.length, 3), **{way: {k: (round(v, 4) if isinstance(v, float) else v) for k, v in found[way].items() if k not in ("stretches", "word")} for way, *_ in WAYS}}
            tell(LAMINATE, line, found["says"], text, figures, rules, moves)
        if twist_says != "fine":
            figures = {"swing_deg": round(turned, 1), "fastest_deg_per_m": round(fastest, 1)}
            if can_twist:
                text = f"Its section swings through {turned:.0f} degrees along it, {fastest:.0f} degrees a metre at the fastest, and the line gives a rib {can_twist.value:.0f} a metre at most."
            else:
                text = f"Its section swings through {turned:.0f} degrees along it, {fastest:.0f} degrees a metre at the fastest. The book has no figure for how the line gives a rib twist, so nothing can be said."
            tell(TWIST, line, twist_says, text, figures, [can_twist] if can_twist else [])
        if length_says != "fine":
            pieces = math.ceil(line.path.length / bed.value)
            tell(LENGTH, line, "no", f"It is {line.path.length:.1f} m long and the bed is {bed.value:.0f} m: it is made in {pieces} and spliced.", {"length_m": round(line.path.length, 3)}, [bed], [{"do": "splice", "line": line.id, "pieces": pieces, "words": f"Make it in {pieces} pieces and splice them."}])
    checks = [{"id": key, "asks": asks, "book": book.name, "lines": counts[key]} for key, asks in ASKS.items()]
    return checks, list(notes.values()), paint
