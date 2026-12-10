"""Does anything pass through a neighbour, and how far off does the structure stand?

A block (`s.blocks`) is a solid that is not ours: a wall, a building, a kerb. It is a box on the
ground, `at` x, y, `size` width and depth, `turned` degrees anticlockwise from above, from
`base_m` up to `height_m` above the ground (structure.block_box). This looks at

    a timber    its section's corners, sampled every places.STEP_M along it
    a cable     at its own thickness
    a stem      each living member at the thickness the design asks of it (its stock's where it
                asks none): the planned stem

and says, for each block:
    no          where anything of the structure is inside it: what, how far in (how far it would
                have to move to come out), and where; one note for the block
    a measure   the nearest the structure comes to it, and where: never a judgement, since how far
                off a structure should stand from a wall is not this tool's to say

Where lines come and go (line_phases) it says this for each year a line comes or goes, as
bower/places.py does. Paint: along each line, no where it is inside a block.

Answers in the form every check speaks (bower/notes.py), in travel.check's shape.

The structure does not yet read blocks (the table is to add the kind, with structure.block_box);
until it does, `of` reads them from the folder's structure.json where a folder is given, and
`box` works out the eight corners itself by the rule written for block_box: the four on the
ground at `base_m` first, anticlockwise from above, then the four at `height_m`.

Pure Python (no bpy).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from . import meetings
from . import notes as N
from . import places as P
from . import structure
from .structure import Structure

CHECK = "site.blocks"
ASKS = "Does anything pass through a neighbour, and how far off does the structure stand?"
TOUCH_M = 0.001  # inside a block by this or less is said to touch it


def of(s: Structure, folder=None) -> list:
    """The structure's blocks: its own `blocks` where it has them, else those in the folder's structure.json, else none."""
    own = getattr(s, "blocks", None)
    if isinstance(own, list):
        return [b for b in own if isinstance(b, dict)]
    if folder is not None:
        path = Path(folder) / structure.STRUCTURE_FILE
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return []
        return [b for b in record.get("blocks") or [] if isinstance(b, dict)]
    return []


def box(s: Structure, block: dict) -> list:
    """A block's eight corners, [x, y, z]: structure.block_box where the structure has it, else the same rule worked out here."""
    if hasattr(structure, "block_box"):
        return structure.block_box(s, block)
    level = s.site.get("ground", {}).get("level_m", 0.0) if isinstance(s.site, dict) else 0.0
    (x, y), (w, d) = block["at"], block["size"]
    turn = math.radians(block.get("turned") or 0.0)
    c, si = math.cos(turn), math.sin(turn)
    low, top = level + float(block.get("base_m") or 0.0), level + float(block["height_m"])
    ground = [(x + c * u - si * v, y + si * u + c * v) for u, v in ((-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2))]
    return [[round(px, 6), round(py, 6), low] for px, py in ground] + [[round(px, 6), round(py, 6), top] for px, py in ground]


def frame(corners: list) -> dict:
    """A box from its eight corners, as places._frame gives a place's: centre, ground axes, half sizes, floor and top."""
    c0, c1, c3 = corners[0], corners[1], corners[3]
    w, d = math.dist(c0[:2], c1[:2]), math.dist(c0[:2], c3[:2])
    return {"centre": (sum(p[0] for p in corners[:4]) / 4.0, sum(p[1] for p in corners[:4]) / 4.0), "u": ((c1[0] - c0[0]) / w, (c1[1] - c0[1]) / w),
            "v": ((c3[0] - c0[0]) / d, (c3[1] - c0[1]) / d), "half": (w / 2.0, d / 2.0), "floor": corners[0][2], "top": corners[4][2], "box": corners}


def inside(f: dict, p, r: float = 0.0) -> float:
    """How far a point, or a ball of radius r about it, is inside a block: how far it would have to move to come out. At or below nothing it is outside."""
    a, b = P._local(f, p)
    return min(f["half"][0] - abs(a) + r, f["half"][1] - abs(b) + r, f["top"] - (p[2] - r), (p[2] + r) - f["floor"])


def apart(f: dict, p, r: float = 0.0) -> float:
    """How far a point, or a ball of radius r about it, is from a block (nothing where it touches or is inside)."""
    a, b = P._local(f, p)
    dx, dy = max(abs(a) - f["half"][0], 0.0), max(abs(b) - f["half"][1], 0.0)
    dz = max(f["floor"] - p[2], p[2] - f["top"], 0.0)
    return max(0.0, math.sqrt(dx * dx + dy * dy + dz * dz) - r)


def _look(f: dict, things: list) -> tuple[list, dict | None]:
    """What is inside one block, deepest first, each {what, kind, into_m, at, at_m}; and the nearest the rest comes, {what, kind, apart_m, at, at_m}."""
    enters, nearest = [], None
    for what, kind, pts in things:
        worst = None
        for p, r, along in pts:
            into = inside(f, p, r)
            if into > TOUCH_M and (worst is None or into > worst[0]):
                worst = (into, p, along)
            gap = apart(f, p, r)
            if nearest is None or gap < nearest["apart_m"]:
                nearest = {"what": what, "kind": kind, "apart_m": round(gap, 3), "at": [round(c, 4) + 0.0 for c in p], "at_m": round(along, 3)}
        if worst is not None:
            enters.append({"what": what, "kind": kind, "into_m": round(worst[0], 3), "at": [round(c, 4) + 0.0 for c in worst[1]], "at_m": round(worst[2], 3)})
    enters.sort(key=lambda e: -e["into_m"])
    return enters, nearest


@meetings.kinded
def check(s: Structure, folder=None) -> tuple[list, list, dict]:
    """What passes through each block and how far off the structure stands: the check run, its notes, and paint along each line where it is inside a block."""
    blocks = of(s, folder)
    if not blocks:
        return [], [], {}
    years = structure.phase_years(s)
    phases = P._phases(s)
    counts = {word: 0 for word in N.SAYS}
    notes, through = [], {}
    for block in blocks:
        bid = str(block.get("id", "?"))
        try:
            f = frame(box(s, block))
        except (KeyError, TypeError, ValueError, ZeroDivisionError):
            counts["unknown"] += 1
            notes.append(N.note(CHECK, bid, "unknown", f"{bid} does not hold together as a box (at, size, height_m), so nothing can be said of it."))
            continue
        told = []
        for pid in phases:
            there = {m.id for m in s.lines if P._there(s, m.id, pid)}
            enters, nearest = _look(f, P._things(s, there))
            if told and told[-1][1] == enters and told[-1][2] == nearest:
                continue
            told.append((pid, enters, nearest))
        worst = "fine"
        what = block.get("note") or "a neighbour"
        for n, (pid, enters, nearest) in enumerate(told):
            when = ""
            if len(told) > 1:
                until = told[n + 1][0] if n + 1 < len(told) else None
                when = f"From year {years[pid]}" + (f" until year {years[until]}" if until else "") + ": "
            phase = pid if len(told) > 1 else None
            if enters:
                names = [e["what"] for e in enters]
                who = P._and(names) if len(names) <= 4 else ", ".join(names[:3]) + f" and {len(names) - 3} more"
                first = enters[0]
                text = f"{when}{who} {'passes' if len(names) == 1 else 'pass'} through {bid} ({what}), which is not ours to cut: the deepest {first['what']}, {first['into_m']:.2f} m in, {first['at_m']:.2f} m along itself."
                note = N.note(CHECK, [bid] + names, "no", text, {"block": bid, "enters": enters},
                              moves=[{"words": f"Move what passes through out of {bid}: each by at least how far it is in."}], phase=phase)
                note["at"] = first["at"]
                note["more"] = [f"{e['what']} ({P.KIND_WORDS[e['kind']]}) is {e['into_m']:.2f} m inside it, {e['at_m']:.2f} m along itself." for e in enters]
                notes.append(note)
                worst = "no"
                for e in enters:
                    if e["kind"] == "timber":
                        through.setdefault(e["what"], []).append(f)
            if nearest is not None:
                gap = "touches it" if nearest["apart_m"] <= TOUCH_M else f"comes within {nearest['apart_m']:.2f} m of it"
                text = f"{when}The nearest the structure comes to {bid} ({what}): {nearest['what']} {gap}, {nearest['at_m']:.2f} m along itself."
                note = N.note(CHECK, [bid, nearest["what"]], "fine", text, {"block": bid, "nearest": nearest}, phase=phase)
                note["measure"] = True  # a measure, not a judgement: how far off a structure should stand is not said here
                note["at"] = nearest["at"]
                notes.append(note)
        counts[worst] += 1
    paint = {}
    for m in s.lines:
        if m.id not in through:
            continue
        line = structure.as_filed(m)
        length = line.path.length
        steps = max(1, math.ceil(length / s.sample_spacing_m * (1 - 1e-6)))
        letters = []
        for k in range(steps + 1):
            st = line.path.station_at(length * k / steps)
            corners = [tuple(c + sw * w * line.width / 2.0 + sd * dd * line.depth / 2.0 for c, w, dd in zip(st.point, st.width_axis, st.depth_axis)) for sw in (-1, 1) for sd in (-1, 1)]
            letters.append(N.LETTER["no"] if any(inside(f, p) > TOUCH_M for f in through[m.id] for p in corners) else "f")
        paint[m.id] = {"step_m": round(length / steps, 5), "says": "".join(letters)}
    more = ["A block is a solid that is not ours (a wall, a building, a kerb): nothing of the structure may pass through it.",
            "How far off the structure stands from each is a measure: what is far enough is not this check's to say.",
            "What passes through is timber, cable, and each stem at the thickness the design asks of it, not a stem as it will grow."]
    for n in notes:  # who must answer: what passes into a neighbour the table can move; a neighbour not known, or how near is near enough, is the site's
        n.setdefault("waits_on", "designer" if n["says"] == "no" else "site")
        if n["says"] != "fine":  # the short name of its kind of trouble, the same for every note of the kind
            n.setdefault("short", "something passes into a neighbour" if n["says"] == "no" else "a neighbour that does not hold together")
    return [{"id": CHECK, "asks": ASKS, "book": None, "blocks": counts, "more": more}], notes, paint
