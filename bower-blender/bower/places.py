"""Is each place clear to its headroom? What comes into the room a place is for.

A place (`s.places`, given as a box: `at`, `size`, `turned`, `headroom_m`) is a box on the
ground, from the ground up to its headroom (structure.place_box): a bench, a path, a table, the
room people use. This looks at what of the structure comes into that box:

    a timber    its section, sampled every STEP_M along it
    a cable     at its own thickness
    a stem      each living member at the thickness the design asks of it (counts.diameter_mm),
                or its stock's where it asks none: the planned stem, not one grown

and says, for each place, what comes in, how far (how far it would have to move to clear the box:
up, or out to the nearer side), and where; and the clear height over the place, the lowest any of
them comes above its floor, whether or not it is inside the headroom. Where lines come and go
(line_phases) it says this for each year a line comes or goes, in a note for that phase.

Fine where nothing comes in. No where anything does: the room is the design's to keep, and this
says only that something is in it as drawn. It says nothing of whether the headroom asked for is
the right one.

Answers in the form every check speaks (bower/notes.py), in travel.check's shape: (checks, notes,
paint), the paint along each line where it comes into a place.

Pure Python (no bpy).
"""
from __future__ import annotations

import math

from . import notes as N
from . import structure
from .structure import Structure, StructureError

CHECK = "place.clear"
ASKS = "Is each place clear to its headroom?"
STEP_M = 0.05  # how far apart each line, cable and stem is sampled. A choice of this tool
TOUCH_M = 0.001  # into a place by this or less is said to touch it, not to come in


def _frame(s: Structure, place: dict):
    """A place's box as its centre on the ground, its two ground axes, its half sizes and its floor and top heights."""
    box = structure.place_box(s, place)
    c0, c1, c3 = box[0], box[1], box[3]
    w, d = math.dist(c0[:2], c1[:2]), math.dist(c0[:2], c3[:2])
    u = ((c1[0] - c0[0]) / w, (c1[1] - c0[1]) / w)
    v = ((c3[0] - c0[0]) / d, (c3[1] - c0[1]) / d)
    centre = (sum(p[0] for p in box[:4]) / 4.0, sum(p[1] for p in box[:4]) / 4.0)
    return {"centre": centre, "u": u, "v": v, "half": (w / 2.0, d / 2.0), "floor": box[0][2], "top": box[4][2], "box": box}


def _local(frame: dict, p) -> tuple[float, float]:
    dx, dy = p[0] - frame["centre"][0], p[1] - frame["centre"][1]
    return dx * frame["u"][0] + dy * frame["u"][1], dx * frame["v"][0] + dy * frame["v"][1]


def _into(frame: dict, p, r: float = 0.0) -> float:
    """How far a point, or a ball of radius r about it, is inside a place's box: how far it would have to move to clear it (up, or out to the nearer side). At or below nothing it is outside."""
    a, b = _local(frame, p)
    low = p[2] - r
    if p[2] + r < frame["floor"]:
        return -math.inf
    return min(frame["half"][0] - abs(a) + r, frame["half"][1] - abs(b) + r, frame["top"] - low)


def _over(frame: dict, p, r: float = 0.0) -> float | None:
    """How high above a place's floor a point (less r) is, where it is over the place's footprint; None where it is not over it."""
    a, b = _local(frame, p)
    if abs(a) > frame["half"][0] + r or abs(b) > frame["half"][1] + r or p[2] + r < frame["floor"]:
        return None
    return max(0.0, p[2] - r - frame["floor"])


def _things(s: Structure, lines_there: set) -> list:
    """Everything that might come into a place, each (id, kind, [(point, radius, distance along it)]), sampled once."""
    out = []
    for m in s.lines:
        if m.id not in lines_there:
            continue
        line = structure.as_filed(m)
        pts = []
        for st in line.path.stations(STEP_M):
            for sw in (-1.0, 1.0):
                for sd in (-1.0, 1.0):
                    pts.append((tuple(c + sw * w * line.width / 2.0 + sd * dd * line.depth / 2.0 for c, w, dd in zip(st.point, st.width_axis, st.depth_axis)), 0.0, st.s))
        out.append((m.id, "timber", pts))
    for cable in s.cables:
        if not isinstance(cable, dict):
            continue
        held_by = [cable.get("line")] if cable.get("kind") == "along" else [end.get("line") for end in cable.get("ends") or [] if isinstance(end, dict)]
        if not all(lid in lines_there for lid in held_by):  # a cable goes with the timber it is fixed to
            continue
        try:
            points = structure.cable_points(s, cable, STEP_M)
        except (StructureError, KeyError, TypeError, ValueError):
            continue
        r = (cable.get("diameter_mm") or 0.0) / 2000.0
        along, pts = 0.0, []
        for k, p in enumerate(points):
            along += math.dist(points[k - 1], p) if k else 0.0
            pts.append((tuple(p), r, along))
        out.append((cable.get("id"), "cable", pts))
    for member in s.living_members:
        if not isinstance(member, dict) or (member.get("along") in {x.id for x in s.lines} and member.get("along") not in lines_there):
            continue
        counts = member.get("counts")
        d = counts.get("diameter_mm") if isinstance(counts, dict) else None
        d = d if isinstance(d, (int, float)) and not isinstance(d, bool) and d > 0 else structure.stock_diameter_mm(s, member)
        try:
            run = structure.stem_points(s, member, d, STEP_M)
        except (StructureError, KeyError, TypeError, ValueError):
            continue
        r = (d or 0.0) / 2000.0
        out.append((member.get("id"), "stem", [(tuple(p), r, a) for a, p, _ in run]))
    return out


def _look(frame: dict, things: list) -> tuple[list, dict | None]:
    """What comes into one place, deepest first, each {what, kind, into_m, lowest_m, at, at_m}; and what is lowest over it, {what, height_m}, or None where nothing is."""
    enters, lowest = [], None
    for what, kind, pts in things:
        worst, low = None, None
        for p, r, along in pts:
            into = _into(frame, p, r)
            if into > TOUCH_M and (worst is None or into > worst[0]):
                worst = (into, p, along)
            h = _over(frame, p, r)
            if h is not None and (low is None or h < low):
                low = h
        if worst is not None:
            low_in = min(h for h in (_over(frame, p, r) for p, r, _ in pts) if h is not None)
            enters.append({"what": what, "kind": kind, "into_m": round(worst[0], 3), "lowest_m": round(low_in, 3), "at": [round(c, 4) + 0.0 for c in worst[1]], "at_m": round(worst[2], 3)})
        if low is not None and (lowest is None or low < lowest["height_m"]):
            lowest = {"what": what, "height_m": round(low, 3)}
    enters.sort(key=lambda e: -e["into_m"])
    return enters, lowest


def _and(words: list) -> str:
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


KIND_WORDS = {"timber": "timber", "cable": "cable", "stem": "a stem at its planned thickness"}


def _say(pid: str, headroom: float, enters: list, lowest: dict | None, when: str) -> tuple[str, str, list]:
    """A place's word, its text (two sentences at most) and the short sentences behind it."""
    clear = (f"The clear height over it is {lowest['height_m']:.2f} m, under {lowest['what']}." if lowest else "Nothing of the structure is over it.")
    if not enters:
        return "fine", f"{when}Nothing comes into the {headroom:.2f} m of headroom over {pid}. {clear}", []
    names = [e["what"] for e in enters]
    first = enters[0]
    who = _and(names) if len(names) <= 4 else ", ".join(names[:3]) + f" and {len(names) - 3} more"
    text = (f"{when}{who} {'comes' if len(names) == 1 else 'come'} into the {headroom:.2f} m of headroom over {pid}, "
            f"the deepest {first['what']}, {first['into_m']:.2f} m in. {clear}")
    more = [f"{e['what']} ({KIND_WORDS[e['kind']]}) comes {e['into_m']:.2f} m into it, {e['at_m']:.2f} m along itself, at its lowest {e['lowest_m']:.2f} m above the floor." for e in enters]
    return "no", text, more


def _phases(s: Structure) -> list:
    """The phases to look in, in order of year: each where a line comes or goes, and the first; [None] where no line comes or goes."""
    years = structure.phase_years(s)
    if not s.line_phases or not years:
        return [None]
    order = sorted(years, key=years.get)
    out, was = [], None
    for pid in order:
        there = frozenset(m.id for m in s.lines if _there(s, m.id, pid))
        if there != was:
            out.append(pid)
            was = there
    return out


def _there(s: Structure, line_id: str, pid) -> bool:
    if pid is None:
        return True
    try:
        return structure.present(s, line_id, pid)
    except (KeyError, TypeError, AttributeError):  # its phases name no phase of the structure: the structure's fault to tell
        return True


def check(s: Structure) -> tuple[list, list, dict]:
    """What comes into each place: the check run, its notes, and paint along each line where it comes into one."""
    places = [p for p in s.places if isinstance(p, dict)]
    if not places:
        return [], [], {}
    counts = {word: 0 for word in N.SAYS}
    notes, inside = [], {}
    years = structure.phase_years(s)
    phases = _phases(s)
    for place in places:
        pid = place.get("id", "?")
        if "size" not in place or "at" not in place:
            counts["unknown"] += 1
            notes.append(N.note(CHECK, pid, "unknown", f"{pid} is not given as a box on the ground (at, size), so what comes into it is not looked at."))
            continue
        try:
            frame = _frame(s, place)
        except (KeyError, TypeError, ValueError, ZeroDivisionError):
            counts["unknown"] += 1
            notes.append(N.note(CHECK, pid, "unknown", f"{pid}'s box does not hold together (at, size), so what comes into it cannot be looked at."))
            continue
        headroom = frame["top"] - frame["floor"]
        told = []
        for pid_phase in phases:
            there = {m.id for m in s.lines if _there(s, m.id, pid_phase)}
            enters, lowest = _look(frame, _things(s, there))
            if told and told[-1][1] == enters and told[-1][2] == lowest:
                continue
            told.append((pid_phase, enters, lowest))
        worst = "fine"
        for n, (pid_phase, enters, lowest) in enumerate(told):
            when = ""
            if len(told) > 1:
                until = told[n + 1][0] if n + 1 < len(told) else None
                when = f"From year {years[pid_phase]}" + (f" until year {years[until]}" if until else "") + ": "
            says, text, more = _say(pid, headroom, enters, lowest, when)
            figures = {"headroom_m": round(headroom, 3), "enters": enters, "clear_m": lowest["height_m"] if lowest else None, "clear_under": lowest["what"] if lowest else None}
            moves = [] if says == "fine" else [{"words": f"Move what comes in out of the box, raise it above {headroom:.2f} m, or move or shrink {pid} (place --at, --size, --headroom)."}]
            note = N.note(CHECK, [pid] + [e["what"] for e in enters], says, text, figures, moves=moves, phase=pid_phase if len(told) > 1 else None)
            note["at"] = enters[0]["at"] if enters else [round(frame["centre"][0], 4) + 0.0, round(frame["centre"][1], 4) + 0.0, round(frame["floor"] + headroom, 4) + 0.0]
            if more:
                note["more"] = more
            notes.append(note)
            worst = N.worst([worst, says])
            for e in enters:
                if e["kind"] == "timber":
                    inside.setdefault(e["what"], []).append(frame)
        counts[worst] += 1
    paint = {}
    for m in s.lines:
        if m.id not in inside:
            continue
        line = structure.as_filed(m)
        length = line.path.length
        steps = max(1, math.ceil(length / s.sample_spacing_m * (1 - 1e-6)))
        letters = []
        for k in range(steps + 1):
            st = line.path.station_at(length * k / steps)
            corners = [tuple(c + sw * w * line.width / 2.0 + sd * dd * line.depth / 2.0 for c, w, dd in zip(st.point, st.width_axis, st.depth_axis)) for sw in (-1, 1) for sd in (-1, 1)]
            letters.append(N.LETTER["no"] if any(_into(f, p) > TOUCH_M for f in inside[m.id] for p in corners) else "f")
        paint[m.id] = {"step_m": round(length / steps, 5), "says": "".join(letters)}
    more = ["A place is a box on the ground, from its floor up to its headroom; what comes into it is timber, cable, and each stem at the thickness the design asks of it (its stock's where it asks none), not a stem as it will grow.",
            "How far a thing comes in is how far it would have to move to clear the box: up, or out to the nearer side."]
    return [{"id": CHECK, "asks": ASKS, "book": None, "places": counts, "more": more}], notes, paint
