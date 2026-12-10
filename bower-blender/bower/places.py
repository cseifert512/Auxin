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
from dataclasses import replace

from . import meetings
from . import notes as N
from . import structure
from .structure import Structure, StructureError

CHECK = "place.clear"
ASKS = "Is each place clear to its headroom?"
STEP_M = 0.05  # how far apart each line, cable and stem is sampled. A choice of this tool
TOUCH_M = 0.001  # into a place by this or less is said to touch it, not to come in
CLEAR_TOL_M = 0.005  # into a place by no more than this is not said to come in: the drawing is not that exact, and nothing that rounds to nought is a no. A choice of this tool, said in each note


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
            if into > CLEAR_TOL_M and (worst is None or into > worst[0]):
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


def _mm(x: float) -> str:
    return f"{x * 1000:.0f} mm"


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
            f"the deepest {first['what']}, {_mm(first['into_m'])} in. {clear}")
    more = [f"{e['what']} ({KIND_WORDS[e['kind']]}) comes {_mm(e['into_m'])} into it, {e['at_m']:.2f} m along itself, at its lowest {e['lowest_m']:.2f} m above the floor." for e in enters]
    return "no", text, more


def _way_out(frame: dict, p, r: float):
    """The shortest way out of a place's box for a point: up, or out to the nearer side, as a unit vector on the ground or upright."""
    a, b = _local(frame, p)
    side_u, side_v, up = frame["half"][0] - abs(a) + r, frame["half"][1] - abs(b) + r, frame["top"] - (p[2] - r)
    if up <= side_u and up <= side_v:
        return (0.0, 0.0, 1.0)
    if side_u <= side_v:
        k = 1.0 if a >= 0 else -1.0
        return (frame["u"][0] * k, frame["u"][1] * k, 0.0)
    k = 1.0 if b >= 0 else -1.0
    return (frame["v"][0] * k, frame["v"][1] * k, 0.0)


def _deepest(s: Structure, frame: dict, line_id: str) -> float:
    """How far a timber comes into a place, at its deepest; nought or less where it is clear."""
    things = _things(s, {line_id})
    pts = next((pts for what, kind, pts in things if what == line_id), [])
    return max((_into(frame, p, r) for p, r, _ in pts), default=-math.inf)


def _nudged_out(s: Structure, folder, place: dict, frame: dict, e: dict) -> dict:
    """The tried nudge of one anchor of a timber that takes it out of a place: the anchor nearest where it is deepest in, moved the shortest way out
    (up, or out to the nearer side) until it is in by no more than the tolerance; tried against the meetings check, the table's own rules and every other place.
    A move with its command; or, where none passes, one that says why. The place is never what is moved."""
    from . import meetings as M

    lid, pid = e["what"], place.get("id", "?")
    member = next(m for m in s.lines if m.id == lid)
    k = min(range(len(member.path.anchors)), key=lambda i: math.dist(member.path.anchors[i].co, e["at"]))
    way = _way_out(frame, e["at"], 0.0)

    def f(d):
        trial, _ = M._nudged(s, lid, k, tuple(c * d for c in way), copies=False)
        return _deepest(trial, frame, lid)

    try:
        d = M._solve(f, e["into_m"], CLEAR_TOL_M / 2.0, max(e["into_m"], STEP_M / 10.0), max(1.0, 3.0 * e["into_m"]), CLEAR_TOL_M / 2.0)
    except (ValueError, KeyError, ZeroDivisionError, StopIteration) as err:
        return {"at": e["at"], "words": f"No nudge takes {lid} out of {pid}: nudging anchor {k} of it spoils its curve ({err}). Move {lid} by hand; {pid} stays where it is."}
    if d is None:
        return {"at": e["at"], "words": f"No nudge of anchor {k} of {lid} up to {max(1.0, 3.0 * e['into_m']):.2f} m, the shortest way out, takes it out of {pid}. Move {lid} by hand; {pid} stays where it is."}
    by = [round(c * d, 4) + 0.0 for c in way]
    trial, moved = M._nudged(s, lid, k, by)
    harm = M._harm(s, trial, moved, (lid, lid))
    for other in s.places:
        if not isinstance(other, dict) or "size" not in other or "at" not in other:
            continue
        try:
            there = _frame(s, other)
        except (KeyError, TypeError, ValueError, ZeroDivisionError):
            continue
        for x in sorted(moved):
            if _deepest(trial, there, x) > max(CLEAR_TOL_M, _deepest(s, there, x)):
                harm.append(f"{x} would then come into {other.get('id', '?')}")
    if harm:
        return {"at": e["at"], "words": f"Nudging anchor {k} of {lid} {_mm(d)} would take it out of {pid}, but " + "; ".join(harm) + f". Move {lid} by hand; {pid} stays where it is."}
    towards = "up" if way[2] > 0.5 else f"out to the nearer side of {pid}"
    copies = sorted(moved - {lid})
    command = f"python -m bower.table nudge {folder} {lid} {k} {by[0]:g} {by[1]:g} {by[2]:g}"
    return {"do": "nudge", "line": lid, "anchor": k, "by_m": by, "at": e["at"], "command": command,
            "words": (f"Nudge anchor {k} of {lid} {_mm(d)} {towards}{' (its copies ' + ', '.join(copies) + ' with it)' if copies else ''}: it then comes no more than {_mm(CLEAR_TOL_M)} into {pid}. "
                      f"Tried against this check, the meetings check, the stems' room and the table's own rules. {command}")}


def _as_box(s: Structure, folder, place: dict) -> dict:
    """For a place not given as a box: the `place` command that gives it one, filled in where the snapshot gives its size (rings about a centre: the square about the widest), with what the box then takes in said."""
    pid = place.get("id", "?")
    rings = [x for x in place.get("solids") or [] if isinstance(x, dict) and x.get("type") == "ring" and isinstance(x.get("centre_m"), list) and isinstance(x.get("outer_m"), (int, float))]
    if not rings:
        return {"words": f"Give {pid} as a box on the ground: python -m bower.table place {folder} {pid} --at=<x,y> --size=<width>x<depth> [--headroom=<m>]. The snapshot does not give its size, so the figures are the designer's."}
    widest = max(rings, key=lambda x: x["outer_m"])
    (x, y), side = widest["centre_m"][:2], 2.0 * widest["outer_m"]
    inner = min((r.get("inner_m") for r in rings if isinstance(r.get("inner_m"), (int, float))), default=None)
    command = f"python -m bower.table place {folder} {pid} --at={x:g},{y:g} --size={side:g}x{side:g}"
    box = {"id": pid, "at": [float(x), float(y)], "size": [float(side), float(side)], "turned": 0.0}  # as the table's place makes it
    trial = replace(s, places=[box if isinstance(p, dict) and p.get("id") == pid else p for p in s.places])
    refused = meetings.new_faults(s, trial)  # the table's own faults the box makes, by identity (kind, about), never by words
    hole = f" The box is the square about its widest ring, so it also takes in the {inner * 2:.2f} m across its middle, and what stands there will be said to come in." if inner else ""
    if refused:  # the table would refuse it: said, with the command, and not offered to take
        return {"place": pid, "in_the_way": refused,
                "words": (f"Give {pid} as a box on the ground, about the rings the snapshot gives it ({side:.2f} m across, centred at {x:g}, {y:g}), so that what comes into it is looked at. "
                          f"But the table would refuse the place command as things stand: {'; '.join(refused)}. The command, once that is cleared: {command}")}
    return {"do": "place", "place": pid, "command": command,
            "words": (f"Give {pid} as a box on the ground, about the rings the snapshot gives it ({side:.2f} m across, centred at {x:g}, {y:g}), so that what comes into it is looked at. "
                      f"With no --headroom the box is given the tool's {structure.PLACE_HEADROOM_M:.2f} m, a choice of the tool: add the room a person there needs.{hole} {command}")}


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


NUDGE_ASK = []  # (place, timber) each time a nudge out of a place was solved and tried (`_nudged_out`): read by the tests, which count work, never time


@meetings.kinded
def check(s: Structure, folder=None, cures: bool = True) -> tuple[list, list, dict]:
    """What comes into each place: the check run, its notes, and paint along each line where it comes into one. `folder` is the working folder as a move's command names it (the structure's name where none is given).
    With `cures` False it is a first pass: the same notes, but no nudge out of a place is solved or tried, and each note whose nudges would be looked for carries
    meetings.CURES_KEY: meetings.CURES_NOT_YET and only its plain moves. The same call with `cures` True gives the whole answer."""
    places = [p for p in s.places if isinstance(p, dict)]
    if not places:
        return tend(s, folder) + ({},)
    folder = s.name if folder is None else folder
    counts = {word: 0 for word in N.SAYS}
    notes, inside, tried = [], {}, {}
    years = structure.phase_years(s)
    phases = _phases(s)
    for place in places:
        pid = place.get("id", "?")
        if "size" not in place or "at" not in place:
            counts["unknown"] += 1
            notes.append(N.note(CHECK, pid, "unknown", f"{pid} is not given as a box on the ground (at, size), so what comes into it is not looked at.", moves=[_as_box(s, folder, place)]))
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
            figures = {"headroom_m": round(headroom, 3), "enters": enters, "clear_m": lowest["height_m"] if lowest else None, "clear_under": lowest["what"] if lowest else None,
                       "tolerance_m": CLEAR_TOL_M, "tolerance_is": "into the box by no more than this is not said to come in: a choice of this tool"}
            moves, later = [], False
            if says != "fine":
                for e in enters:
                    if e["kind"] == "timber":
                        if not cures:  # a first pass: the nudge out is not solved or tried
                            later = True
                            continue
                        if (pid, e["what"]) not in tried:
                            NUDGE_ASK.append((pid, e["what"]))
                            tried[(pid, e["what"])] = _nudged_out(s, folder, place, frame, e)
                        moves.append(tried[(pid, e["what"])])
                if any(e["kind"] != "timber" for e in enters):
                    moves.append({"words": f"Move each cable or stem that comes in out of the box, or above {headroom:.2f} m: the place stays where it is."})
            note = N.note(CHECK, [pid] + [e["what"] for e in enters], says, text, figures, moves=moves, phase=pid_phase if len(told) > 1 else None)
            note["at"] = enters[0]["at"] if enters else [round(frame["centre"][0], 4) + 0.0, round(frame["centre"][1], 4) + 0.0, round(frame["floor"] + headroom, 4) + 0.0]
            if more:
                note["more"] = more
            if later:
                note[meetings.CURES_KEY] = meetings.CURES_NOT_YET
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
            letters.append(N.LETTER["no"] if any(_into(f, p) > CLEAR_TOL_M for f in inside[m.id] for p in corners) else "f")
        paint[m.id] = {"step_m": round(length / steps, 5), "says": "".join(letters)}
    more = ["A place is a box on the ground, from its floor up to its headroom; what comes into it is timber, cable, and each stem at the thickness the design asks of it (its stock's where it asks none), not a stem as it will grow.",
            "How far a thing comes in is how far it would have to move to clear the box: up, or out to the nearer side.",
            f"Into the box by {_mm(CLEAR_TOL_M)} or less is not said to come in: a tolerance of this tool's choosing, since the drawing is not that exact."]
    for n in notes:  # who must answer: what comes into a place is the designer's to change at the table
        n.setdefault("waits_on", "designer")
        if n["says"] != "fine":  # the short name of its kind of trouble, the same for every note of the kind
            n.setdefault("short", "a place not given as a box" if "not given as a box" in n["text"] else "a place that does not hold together" if "does not hold together" in n["text"]
                         else "something comes into a place's headroom")
    tend_checks, tend_notes = tend(s, folder)
    return [{"id": CHECK, "asks": ASKS, "book": None, "places": counts, "more": more}] + tend_checks, notes + tend_notes, paint


# --- tending: each container is a place to tend: watered, looked at, and taken off -------------------------------------

TEND = "place.tend"
TEND_ASKS = "Can each container be tended: watered, looked at, and taken off when its time comes?"
TEND_SHORT = {"ground": "a container tended from the ground", "steps": "a container tended from steps", "tower": "a container tended from a tower or lift",
              "between": "a container higher than anything said reaches", "beyond": "a container out of reach", "unknown": "how a container is reached is not known"}


def tend(s: Structure, folder=None, book=None) -> tuple[list, list]:
    """place.tend: for each container, how high it is to be reached (its top, above the ground), and from what, in the words of the reach check (bower/reach.py, its book of care);
    whether a route waters it or someone must by hand; and in which year someone must reach it with it in hand, to take it off."""
    containers = [c for c in getattr(s, "containers", None) or [] if isinstance(c, dict) and isinstance(c.get("id"), str)]
    if not containers:
        return [], []
    from . import reach
    from . import room
    figs, why = reach._figures(reach.book_of_care() if book is None else book)
    level = reach._ground(s)
    years = structure.phase_years(s)
    counts = {word: 0 for word in N.SAYS}
    notes = []
    for c in containers:
        c, _ = room._faced(s, c, room._members_of(s))  # no face given in the file: where room.containers judges it
        box = room.container_box(s, c)
        if box is None:
            counts["unknown"] += 1
            note = N.note(TEND, c["id"], "unknown", f"{c['id']} has {room.container_missing(s, c)}, so how it is reached cannot be said.")
            note["short"], note["waits_on"] = "a container that does not hold together", "designer"
            notes.append(note)
            continue
        top = box["centre"][2] + box["half"][2] - level
        band = reach.band(top, figs)
        says = reach.SAYS[band]
        routes = [r["id"] for r in getattr(s, "routes", None) or [] if isinstance(r, dict) and c["id"] in (r.get("serves") or [])]
        watered = f"watered by {', '.join(routes)}" if routes else "watered by hand, since no route serves it"
        if c.get("until") in years:
            off = f"In year {years[c['until']]} ({c['until']}, its until) someone must reach it there, {reach.FROM[band]}, with it in hand: {c.get('volume_l', 0):g} l of soil, wet, to carry down."
        elif c.get("until_bond"):
            off = f"When {c['until_bond']} has held, someone must reach it there, {reach.FROM[band]}, with it in hand: {c.get('volume_l', 0):g} l of soil, wet, to carry down; nothing says which year."
        else:
            off = "Nothing says when it comes off (no until), so no year is named for carrying it down."
        text = f"{c['id']} is tended at {top:.2f} m above the ground (its top), {reach.FROM[band]}: {watered}, and looked at. {off}" + ("" if figs else f" {why}")
        figures = {"top_m": round(top, 3), "band": band, "served_by": routes, "off_year": years.get(c.get("until")), "volume_l": c.get("volume_l")}
        note = N.note(TEND, c["id"], says, text, figures, phase=c.get("until") if c.get("until") in years else None)
        note["at"] = [round(x, 4) + 0.0 for x in box["centre"]]
        if says != "fine":
            note["short"] = TEND_SHORT[band]
        note["waits_on"] = "site" if band == "unknown" else "designer"
        counts[says] += 1
        notes.append(note)
    more = ["How high a container is reached is its top above the ground: from there it is watered, looked at, and lifted off.", "The heights and their words are the reach check's (bower/reach.py), from its book of care."]
    return [{"id": TEND, "asks": TEND_ASKS, "book": "care" if figs else None, "containers": counts, "more": more}], notes
