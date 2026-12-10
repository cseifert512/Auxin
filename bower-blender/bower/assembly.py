"""In what order can it be put up, and what has to be propped meanwhile? (check `site.order`)

    python -m bower.assembly <folder> [--json]     the order in words (or as figures)
    python bower/assembly.py <folder>              the voice: one JSON answer, as bower/standing.py gives

Nobody can plan a day on site, or a robot's sequence, from a finished form. This works out an
order, every time from the structure, never stored.

A step is one piece set in place; a module's copy is its own step. Pieces joined in the shop
(a stated meeting `made: shop`) are one lift and go up as one step. A piece may go up when it
has somewhere to bear: its own foot, or a stated meeting with a piece already up.

Whether the part-built timber stands is asked of the standing sieve (bower/standing.py), not
made again here: the structure with only the pieces up (`in_phase`), joined only where it
states a join between them, under its own weight and the book's sideways share each of four
ways (`push.share`), every joint stiff. Each step is solved twice: every foot holding stiff,
and every foot only a pin. A PROP holds both ends of a piece that are not on a foot, as pins,
until the first step after which the part-built timber stands without it, and moves no more
than the book's figure `prop.most_movement_mm`; props are kept apart in the two cases. That
figure is given to `check` with no default; where the book has none, nothing is judged by
movement: every piece that leans is listed with how far, and only a fall calls for a prop.

Of the pieces that may go up at a step, the one that needs no new prop with pinned feet goes
first, ties by the fixed order below: the fewest props with pinned feet, chosen step by step.

Timber that comes later (`stays --from`) goes up in its year; timber that goes (`--until`) is a
step taken away, asked in that year's two bounds as `standing.living` asks them: timber alone,
and the trees at their most (from the plants' voice), each in both cases of the feet.

The answer: one note with the order as a numbered list, one measure of the props in each case
(how many steps need one and the most at once), and `no` only of a piece that can never be
placed, having nothing to bear on. Both of the first two are measures (they judge nothing).

To stay quick, of the pieces that may go up at a step only the first TRIED_PER_STEP in the fixed
order are tried (most to bear on first, then the standing sieve's own order: a module's first
copy, then by name); the note says how many were not.

Needs numpy and scipy, as the standing sieve does. No bpy.
"""
from __future__ import annotations

_AS_FILE = False
if __name__ == "__main__" and not __package__:  # run as a file: be the bower package's module, and answer as a voice
    import sys as _sys
    from pathlib import Path as _Path

    _sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))
    import bower  # noqa: F401

    __package__ = "bower"
    _AS_FILE = True

import hashlib
import json
import re
import sys
from pathlib import Path

from . import notes as N
from . import standing as S
from . import structure
from .book import Book, BookError
from .structure import Structure, StructureError

CHECK = "site.order"
SHORT = {  # the kind of each trouble this check finds, in plain words: the same for every note of that kind
    "propped": "a piece propped until the end",
    "propped_unknown": "propped until the end unless its feet hold",
    "never": "a piece with nothing to bear on",
    "no_book": "no book of standing figures",
    "no_order": "no order could be worked out",
}
ASKS = "In what order can it be put up, and what has to be propped meanwhile?"
SCHEMA = "bower.assembly/1"
PROP_FIGURE = "prop.most_movement_mm"
TRIED_PER_STEP = 2  # of the pieces that may go up at a step, only this many (in the fixed order) are solved to choose between: a fixed rule, so the same folder gives the same order
JOINED = {"lap": "lapped to", "bolted": "bolted to", "bound": "bound to", "splice": "spliced to"}


def _lifts(s: Structure, ids: list) -> list:
    """The lifts: pieces joined in the shop go up as one, in the fixed order of their first piece."""
    root = {i: i for i in ids}

    def find(i):
        while root[i] != i:
            root[i] = root[root[i]]
            i = root[i]
        return i

    for m in s.meetings:
        if isinstance(m, dict) and m.get("made") == "shop":
            ends = [j.get("line") for j in m.get("joins") or [] if isinstance(j, dict)]
            if len(ends) == 2 and all(e in root for e in ends):
                root[find(ends[0])] = find(ends[1])
    groups = {}
    for i in ids:
        groups.setdefault(find(i), []).append(i)
    return list(groups.values())


def _bears(s: Structure, lift: list, up: set) -> tuple[list, list]:
    """What a lift bears on: its own feet (by line), and the stated site meetings with pieces already up (id, what, its piece, the other)."""
    feet = [f.get("line") for f in s.feet if isinstance(f, dict) and f.get("line") in lift]
    met = []
    for m in s.meetings:
        if not isinstance(m, dict) or m.get("made") == "shop":
            continue
        ends = [j.get("line") for j in m.get("joins") or [] if isinstance(j, dict)]
        if len(ends) != 2:
            continue
        for a, b in (ends, ends[::-1]):
            if a in lift and b in up:
                met.append((m.get("id"), m.get("what"), a, b))
    return sorted(set(feet)), met


def _part(whole, ids) -> tuple:
    """The stick model of the part-built timber, cut from the whole structure's (`standing.frame_of`, made once): the points and beams of the pieces up, the joints between two of them, their feet. The same as `frame_of` of the structure with only those pieces (`in_phase`), but for the points the absent pieces' joints added along a piece, which only make its chain of beams finer."""
    frame, along = whole
    ids = set(ids)
    keep = [i for i, line in enumerate(frame.node_line) if line in ids]
    new = {i: k for k, i in enumerate(keep)}
    part = S.Frame()
    part.points = [frame.points[i] for i in keep]
    part.node_line = [frame.node_line[i] for i in keep]
    part.node_at = [frame.node_at[i] for i in keep]
    part.beams = [(new[b[0]], new[b[1]], *b[2:]) for b in frame.beams if b[0] in new and b[1] in new]
    pairs = [(k, (a, b)) for k, (a, b) in enumerate(frame.joints) if a in new and b in new]
    part.joints = [(new[a], new[b]) for _, (a, b) in pairs]
    part.joint_labels = [frame.joint_labels[k] for k, _ in pairs if k < len(frame.joint_labels)]
    part.feet = [new[i] for i in frame.feet if i in new]
    part.joined = {frame.node_line[a] for _, (a, b) in pairs} | {frame.node_line[b] for _, (a, b) in pairs}
    return part, {line: [(at, new[i]) for at, i in pts] for line, pts in along.items() if line in ids}


FEET = ("fixed", "pinned")  # each step is solved twice: every foot held stiff, and every foot a pin; every joint stiff in both
FEET_WORDS = {"fixed": "every foot held stiff", "pinned": "every foot a pin"}
PIN = (True,) * 3 + (False,) * 3  # a prop holds where it touches as a pin


def stated_feet(s: Structure) -> dict:
    """How each foot that states its detail holds, by (line, end): "fixed" for `holds: stiff`, "pinned" for `holds: pin`."""
    out, details = {}, None
    if any(isinstance(f, dict) and isinstance(f.get("detail"), dict) and f["detail"].get("shoe") and not f["detail"].get("holds") for f in s.feet):
        from . import pieces  # a foot that names a shoe holds as the catalogue's shoe does, unless it says otherwise

        try:
            details = pieces.details_book()
        except (OSError, ValueError):
            details = None
    for f in s.feet:
        d = f.get("detail") if isinstance(f, dict) else None
        if isinstance(d, dict) and d.get("shoe") and not d.get("holds"):
            from . import pieces

            d = pieces.foot_detail(f, details)
        if isinstance(d, dict) and d.get("holds") in ("stiff", "pin"):
            out[f.get("line"), f.get("end")] = "fixed" if d["holds"] == "stiff" else "pinned"
    return out


_BUILT = {}  # the last part-built frame assembled
WORK = {"assembled": 0, "solved": 0}  # how much was worked out since the process began: part-built frames assembled, cases solved. Counted, for a test to hold the work to, never a time


def _solve(whole, ids, propped: dict, mat: dict, push, feet=FEET, stated=None) -> dict:
    """The part-built timber with these pieces up, in each case of the feet with that case's props: whether it stands (weight and every push) and the most any point moves, mm."""
    import numpy as np

    key = (id(whole), id(mat), tuple(ids), push)
    if _BUILT.get("key") != key:  # the same part-built timber asked again (its other case of the feet, or with other props) is assembled once
        frame, along = _part(whole, ids)
        frame.push_share = push
        _BUILT.clear()
        WORK["assembled"] += 1
        _BUILT.update(key=key, held_alive=(whole, mat), made=(frame, along, S.assemble(frame, mat)))  # kept alive, so their ids are not reused while cached
    frame, along, built = _BUILT["made"]
    out = {}
    for case in feet:
        held = S.held_feet(frame, case)
        for i in frame.feet:  # a foot that states how it holds is held so in both cases
            how = (stated or {}).get((frame.node_line[i], "start" if frame.node_at[i] < 1e-3 else "end"))
            if how is not None:
                held[i] = (True,) * 6 if how == "fixed" else PIN
        for key, how in (stated or {}).items():  # a tie holds at the point of its piece's chain nearest its station
            if len(key) == 3 and key[0] == "tie" and key[1] in along:
                _, i = min(along[key[1]], key=lambda p: abs(p[0] - key[2]))
                held[i] = (True,) * 6 if how == "fixed" else PIN
        for line in propped.get(case, ()):
            if line in along:
                for _, i in (along[line][0], along[line][-1]):
                    held.setdefault(i, PIN)
        solved = S.solve(frame, mat, True, held, built)
        WORK["solved"] += 1
        answers = getattr(solved, "by_load", None) or [solved]
        if not all(a.stands for a in answers):
            falls = next(a for a in answers if not a.stands)
            out[case] = {"stands": False, "moves_mm": None, "falls": sorted(set(falls.free_lines))}
        else:
            move = max(float(np.linalg.norm(a.shifts[:, :3], axis=1).max()) for a in answers)
            out[case] = {"stands": True, "moves_mm": round(move * 1000.0, 1), "falls": []}
    return out


def _ok(r: dict, most_mm) -> bool:
    return r["stands"] and (most_mm is None or r["moves_mm"] <= most_mm)


def _bounds_of_removal(s: Structure, left: list, phase: str, year: int, plants, book: Book, mat: dict, push, found) -> dict:
    """What is left once a piece is taken away, in that year's two bounds as `standing.living` asks them: timber alone (the year's stems' weight on their timber), and the trees at their most (each stem that counts by then, at the thickness it must reach). Each in both cases of the feet."""
    from . import counts

    cases = tuple(("stiff", f) for f in FEET)
    ratio = S.shear_ratio_figure(book).value
    here, met = S.in_phase(s, left), S.meetings_in(found, left)

    def read(bound):
        return {feet: {"stands": c["stands"], "moves_mm": round(c["move_m"] * 1000.0, 1) if c["stands"] else None, "falls": sorted(set(c.get("falls_lines") or ()))} for (_, feet), c in zip(cases, bound[0])}

    out = {"timber": read(S.bound_of(here, met, mat, plants if isinstance(plants, dict) else {}, phase, year, False, ratio, push=push, cases=cases)), "trees": None, "trees_why": None}
    members = {m["id"]: m for m in here.living_members if isinstance(m, dict) and isinstance(m.get("id"), str)}
    if not isinstance(plants, dict):
        out["trees_why"] = f"the plants' voice could not be asked ({plants or 'no folder was given'})"
        return out
    counting = [mid for mid in counts.planned(s).get(phase, []) if mid in members]
    if not counting:
        out["trees_why"] = "no stem counts as structure by then, so the trees add nothing"
        return out
    taxa = {p.get("id"): p.get("taxon") for p in s.plants if isinstance(p, dict)}
    missing = sorted({taxa.get(members[m].get("plant")) or "?" for m in counting if S.green_figures(plants, taxa.get(members[m].get("plant")))["E"] is None})
    if missing:
        out["trees_why"] = f"the plants' voice gives no stiffness for the green wood of {', '.join(missing)}"
        return out
    out["trees"] = read(S.bound_of(here, met, mat, plants, phase, year, True, ratio, s, push=push, cases=cases))
    out["trees_counting"] = counting
    return out


def order(s: Structure, book: Book, most_mm, plants=None) -> dict:
    """The order, as plain figures: steps (each its pieces, what they bear on, the joins made, and for each case of the feet whether the part-built timber stands without a new prop, how far it moves, and the step its prop stays until), the pieces never placed, and what was not tried. `plants` is the plants' voice's answer (or why there is none), for a removal's bound with the trees at their most."""
    mat = S.material(book)
    whole = S.frame_of(S.in_phase(s, [m.id for m in s.lines]), ())  # every piece, every join it states, once: each part-built frame is cut from it
    push = book.value(S.PUSH_FIGURE) if S.PUSH_FIGURE in book else None
    phases = sorted((p for p in s.phases if isinstance(p, dict) and isinstance(p.get("year"), int)), key=lambda p: p["year"])
    all_ids = [m.id for m in s.lines]
    copies, fixed = structure.copies(s), []
    for line in S.spare_order(s, all_ids):  # a module's first copy, then the rest by name; each copy straight after its first
        fixed += [x for x in [line] + [c for c, _ in copies.get(line, ())] if x in all_ids and x not in fixed]
    fixed += [x for x in sorted(all_ids) if x not in fixed]
    rank = {line: k for k, line in enumerate(fixed)}
    steps, up, untried = [], [], 0
    propped = {case: {} for case in FEET}
    stays = s.line_phases or {}
    stages = [(None, None)] if not phases or not stays else [(p["id"], p["year"]) for p in phases]
    found = None
    stated = stated_feet(s)
    feet_stated = len(stated)
    from .pieces import ties_of

    ties = [t for t in ties_of(s) if t.get("line") in all_ids and isinstance(t.get("at_m"), (int, float))]
    for t in ties:  # a tie holds its piece to its block from the step the piece goes up, in both cases of the feet: kept beside the feet as ("tie", line, at)
        stated["tie", t["line"], float(t["at_m"])] = "fixed" if t.get("holds") == "stiff" else "pinned"

    def release(step_no: int, case: str, skip=()) -> None:
        for line in sorted((x for x in propped[case] if x not in skip), key=lambda x: rank[x]):
            rest = {case: [x for x in propped[case] if x != line]}
            if _ok(_solve(whole, up, rest, mat, push, (case,), stated)[case], most_mm):
                steps[propped[case].pop(line)]["cases"][case]["prop_until"] = step_no

    for phase, year in stages:
        here = set(all_ids) if phase is None else set(structure.lines_in(s, phase))
        if phase is not None:
            for line in sorted((x for x in up if x not in here), key=lambda x: rank[x]):  # taken away this year
                up.remove(line)
                for case in FEET:
                    propped[case].pop(line, None)
                if found is None:
                    from . import meetings

                    found = meetings.find(s)
                bounds = _bounds_of_removal(s, list(up), phase, year, plants, book, mat, push, found)
                steps.append({"pieces": [line], "taken_away": True, "year": year, "bears_on": [], "joins_made": [],
                              "cases": {case: {**bounds["timber"][case], "prop_until": None} for case in FEET},
                              "trees": bounds["trees"], "trees_why": bounds["trees_why"]})
                for case in FEET:
                    release(len(steps), case)
        waiting = _lifts(s, [x for x in all_ids if x in here and x not in up])
        while waiting:
            able = []
            for lift in waiting:
                feet, met = _bears(s, lift, set(up))
                if feet or met:
                    able.append((-(len(feet) + len(met)), min(rank[x] for x in lift), lift, feet, met))
            if not able:
                break
            able.sort(key=lambda a: a[:2])
            untried += max(0, len(able) - TRIED_PER_STEP)
            best = None
            for _, k, lift, feet, met in able[:TRIED_PER_STEP]:  # the first in the fixed order that needs no new prop with pinned feet; if none, the first
                r = _solve(whole, up + lift, {"pinned": list(propped["pinned"])}, mat, push, ("pinned",), stated)
                if best is None:
                    best = (lift, feet, met, r)
                if _ok(r["pinned"], most_mm):
                    best = (lift, feet, met, r)
                    break
            lift, feet, met, r = best
            r = {**_solve(whole, up + lift, {"fixed": list(propped["fixed"])}, mat, push, ("fixed",), stated), **r}
            waiting.remove(lift)
            up += lift
            step = {"pieces": lift, "taken_away": False, "year": year if phase is not None and stays and any(stays.get(x, {}).get("from") == phase for x in lift) else None,
                    "bears_on": [f"{x}'s foot" for x in feet] + [f"{b} ({mid})" for mid, _, _, b in met], "feet": feet,
                    "joins_made": [{"meeting": mid, "what": what, "piece": a, "with": b} for mid, what, a, b in met],
                    "ties": [{"tie": t.get("id"), "to": t.get("to"), "piece": t["line"]} for t in ties if t["line"] in lift],
                    "shop": [m.get("id") for m in s.meetings if isinstance(m, dict) and m.get("made") == "shop" and all(j.get("line") in lift for j in m.get("joins") or [])],
                    "cases": {case: {**r[case], "propped": False, "prop_until": None} for case in FEET}}
            steps.append(step)
            for case in FEET:
                if not _ok(r[case], most_mm):
                    for x in lift:
                        propped[case][x] = len(steps) - 1
                    step["cases"][case]["propped"] = True
                    step["cases"][case]["propped_moves_mm"] = _solve(whole, up, {case: list(propped[case])}, mat, push, (case,), stated)[case]["moves_mm"]
                release(len(steps), case, skip=lift if step["cases"][case]["propped"] else ())
    never = [x for x in all_ids if x not in up and not any(x in st["pieces"] for st in steps)]
    joined = {x: set() for x in up}  # what is up at the end, and what each piece is joined to
    for m in s.meetings:
        ends = [j.get("line") for j in (m.get("joins") or []) if isinstance(j, dict)] if isinstance(m, dict) else []
        if len(ends) == 2 and all(e in joined for e in ends) and ends[0] != ends[1]:
            joined[ends[0]].add(ends[1])
            joined[ends[1]].add(ends[0])
    to_the_end = {case: {} for case in FEET}
    for case in FEET:
        for line in sorted(propped[case], key=lambda x: rank[x]):
            group, todo = {line}, [line]
            while todo:
                for y in joined[todo.pop()] - group:
                    group.add(y)
                    todo.append(y)
            r = _solve(whole, up, {case: [x for x in propped[case] if x != line]}, mat, push, (case,), stated)[case]
            to_the_end[case][line] = {"falls": r["falls"], "moves_mm": r["moves_mm"], "group": sorted(group, key=lambda x: rank[x]), "whole": len(group) == len(up),
                                      "outside": sorted((x for x in up if x not in group), key=lambda x: rank[x])}
    return {"schema": SCHEMA, "of": s.name, "steps": steps, "never": never, "still_propped": {case: sorted(propped[case], key=lambda x: rank[x]) for case in FEET}, "to_the_end": to_the_end,
            "untried": untried, "tried_per_step": TRIED_PER_STEP, "most_movement_mm": most_mm,
            "cases": {case: f"every joint stiff and {FEET_WORDS[case]}" for case in FEET}, "feet": len(s.feet), "feet_stated": feet_stated, "ties": len(ties),
            "chosen_by": "the fewest props with every foot a pin, step by step; ties by the fixed order"}


def _mm(x: float) -> str:
    return f"{x:.1f} mm" if x < 10.0 else f"{x:.0f} mm"


def _names(xs: list) -> str:
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def _case_words(st: dict, case: str, n: int, steps_total: int, most_mm) -> str:
    c = st["cases"][case]
    one = len(st["pieces"]) == 1 and st.get("feet")
    if case == "fixed":
        where = "if its foot holds it stiff" if one else "if the feet hold stiff"
    else:
        where = "on a foot that only pins it" if one else "on feet that only pin"
    if c["stands"]:
        said = f"stands ({'alone, ' if n == 1 else ''}moves {_mm(c['moves_mm'])}" + (f", more than the book's {most_mm:g} mm" if most_mm is not None and c["moves_mm"] > most_mm else "") + ")"
    else:
        said = "falls"
    said = f"{said} {where}" if case == "fixed" else f"{where}, {said}"
    if c.get("propped"):
        said += ": prop it " + (f"until step {c['prop_until']}" if c["prop_until"] else "to the end")
    return said


def _bound_words(b: dict, as_stated: bool = False) -> str:
    f, p = b["fixed"], b["pinned"]
    if as_stated:  # every foot stated: the two cases are one
        return f"stands, moves {_mm(f['moves_mm'])}, on the feet as stated" if f["stands"] else "falls, on the feet as stated"
    if f["stands"] and p["stands"]:
        return f"stands, moves {_mm(f['moves_mm'])} if the feet hold stiff, {_mm(p['moves_mm'])} on feet that only pin"
    if f["stands"]:
        return f"stands if the feet hold stiff (moves {_mm(f['moves_mm'])}), falls on feet that only pin"
    return "falls even if the feet hold stiff"


HOLDS_WORDS = {"fixed": "stiff", "pinned": "pin"}


def step_words(n: int, st: dict, most_mm, steps_total: int = 0, stated: dict | None = None) -> str:
    """One step in words. `stated` is how each foot holds, by line (from `stated_feet`), where every foot of the structure states it:
    the two cases are then one, and the step says the one that is stated."""
    who = _names(st["pieces"]) + (f" as one lift (joined in the shop: {_names(st['shop'])})" if len(st["pieces"]) > 1 and st.get("shop") else "")
    when = f" in year {st['year']}" if st.get("year") is not None else ""
    if st["taken_away"]:
        trees = _bound_words(st["trees"], stated is not None) if st.get("trees") else f"not asked: {st.get('trees_why')}"
        return f"{n}. {who} taken away{when}: timber alone {_bound_words(st['cases'], stated is not None)}; with the trees at their most, {trees}."
    bears = []
    if st.get("feet"):
        footed = st["feet"] if isinstance(st["feet"], list) else st["pieces"]
        holds = sorted({HOLDS_WORDS[stated[x]] for x in footed if x in stated}, key=lambda w: w != "stiff") if stated is not None else []
        how = f", stated {' and '.join(holds)}" if holds else ""
        bears.append(f"on its foot{how}" if len(st["pieces"]) == 1 else f"on the feet of {_names(footed)}{how}")
    bears += [f"{JOINED.get(j['what'], 'joined to')} {j['with']} ({j['meeting']})" for j in st["joins_made"]]
    for to in dict.fromkeys(t["to"] for t in st.get("ties") or []):
        bears.append(f"tied to {to} ({', '.join(t['tie'] for t in st['ties'] if t['to'] == to)})")
    if stated is not None:
        c = st["cases"]["fixed"]
        said = f"stands ({'alone, ' if n == 1 else ''}moves {_mm(c['moves_mm'])}" + (f", more than the book's {most_mm:g} mm" if most_mm is not None and c["moves_mm"] > most_mm else "") + ")" if c["stands"] else "falls"
        if c.get("propped"):
            said += ": prop it " + (f"until step {c['prop_until']}" if c["prop_until"] else "to the end")
        return f"{n}. {who}{when} {', '.join(bears)}: {said}."
    return f"{n}. {who}{when} {', '.join(bears)}: {_case_words(st, 'fixed', n, steps_total, most_mm)}; {_case_words(st, 'pinned', n, steps_total, most_mm)}."


def props_needed(steps: list, case: str) -> dict:
    """How many steps need a prop in one case of the feet, and the most props standing at once (and which)."""
    propped = [k for k, st in enumerate(steps) if st["cases"][case].get("propped")]
    most, at_once = 0, []
    for k in range(len(steps)):
        now = [p for j in propped if j <= k and (steps[j]["cases"][case]["prop_until"] or len(steps) + 1) > k + 1 for p in steps[j]["pieces"]]
        if len(now) > most:
            most, at_once = len(now), now
    return {"steps_propped": len(propped), "most_at_once": most, "at_once": at_once}


def check(s: Structure, book: Book | None, folder=None, *, most_mm, plants=None) -> tuple[list, list, dict]:
    """The order as notes: `most_mm` is the book's `prop.most_movement_mm`, or None where it has none (given, with no default). `plants` is the plants' voice's answer; where not given and a folder is, it is asked when a piece is taken away while stems grow. Gives (checks, notes, paint) as the other checks do; it paints nothing."""
    if not s.lines:
        return [{"id": CHECK, "asks": ASKS, "book": None, "lines": {"fine": 0, "costs": 0, "no": 0, "unknown": 0}}], [], {}
    if book is None:
        return ([{"id": CHECK, "asks": ASKS, "book": None, "lines": {"fine": 0, "costs": 0, "no": 0, "unknown": 1}}],
                [N.note(CHECK, [], "unknown", "There is no book of standing figures, so whether the part-built timber stands cannot be asked, and no order is given.") | {"waits_on": "engineer", "short": SHORT["no_book"], "kind": "no_book"}], {})
    if plants is None and s.living_members and any((v or {}).get("until") for v in (s.line_phases or {}).values()):
        plants = S.plants_answer(folder) if folder is not None else "no folder was given to ask it about"
    found = order(s, book, most_mm, plants)
    rests = [book.get(f) for f in S.FIGURES if f in book] + ([book.get(S.PUSH_FIGURE)] if S.PUSH_FIGURE in book else []) + ([book.get(PROP_FIGURE)] if PROP_FIGURE in book else [])
    total = len(found["steps"])
    n_feet, n_stated = found["feet"], found["feet_stated"]
    all_stated = {line: holds for (line, _), holds in stated_feet(s).items()} if n_feet and n_stated == n_feet else None
    lines = [step_words(k + 1, st, most_mm, total, all_stated) for k, st in enumerate(found["steps"])]
    head = (("Its one foot does not state how it holds, so it is tried stiff and as a pin." if n_feet == 1 else f"Of the {n_feet} feet, none states how it holds, so each is tried stiff and as a pin.") if not n_stated else
            ("Its one foot states how it holds, and is held as stated." if n_feet == 1 else f"All {n_feet} feet state how they hold, and each is held as stated.") if n_stated == n_feet else
            f"Of the {n_feet} feet, {n_stated} state{'s' if n_stated == 1 else ''} how {'it holds and is' if n_stated == 1 else 'they hold and are'} held so in both cases; the rest are tried stiff and as pins.")
    tail = []
    if most_mm is None:
        tail.append("The book has no figure for how far a part-built piece may move, so every piece that leans is listed with how far, and only a fall calls for a prop.")
    tail.append("Every foot states how it holds, so each step is said once, on the feet as stated, with every joint stiff. A prop holds a piece's two ends as pins." if all_stated is not None else
                "Every step is solved twice, with every joint stiff: feet holding stiff, and feet that only pin. A prop holds a piece's two ends as pins.")
    tail.append("The order is chosen to need the fewest props with pinned feet, step by step, ties broken by the fixed order (most to bear on, then a module's first copy, then by name).")
    if any(st["taken_away"] for st in found["steps"]):
        tail.append("A piece taken away is asked in that year's two bounds, as standing.living asks them, with no prop standing.")
    if found["untried"]:
        tail.append(f"Of the pieces that could go up at each step, only the first {TRIED_PER_STEP} were tried: {found['untried']} choice{' was' if found['untried'] == 1 else 's were'} not.")
    props = {case: props_needed(found["steps"], case) for case in FEET}
    by_id = {m.id: m for m in s.lines}
    feet_at = {}  # where each footed piece's foot is: as the foot says, else that end of its line
    for f in s.feet:
        if isinstance(f, dict) and f.get("line") in by_id and f.get("line") not in feet_at:
            anchors = by_id[f["line"]].path.anchors
            feet_at[f["line"]] = list(f["at_m"]) if isinstance(f.get("at_m"), (list, tuple)) and len(f["at_m"]) == 3 else list((anchors[0] if f.get("end") == "start" else anchors[-1]).co)
    ends = found["to_the_end"]

    def why(line: str, case: str) -> str:
        e = ends[case][line]
        if e["moves_mm"] is not None:  # it would stand, but move more than the book allows
            return f"since without it {line} moves {_mm(e['moves_mm'])}, more than the book's {most_mm:g} mm"
        if e["whole"]:
            return f"since without it all that is up falls {'on pins' if case == 'pinned' else 'even on stiff feet'}" if not e["falls"] or len(e["falls"]) > 3 else f"since without it {_names(e['falls'])} fall{'s' if len(e['falls']) == 1 else ''}"
        g = e["group"]
        return f"since {g[0]} is joined to nothing else" if len(g) == 1 else f"since {_names(g)} are joined only to each other"

    def case_said(case: str, lead: str) -> str:
        items = [(k, st) for k, st in enumerate(found["steps"]) if st["cases"][case].get("propped")]
        if not items:
            return f"{lead} none needs a prop"
        said = []
        for k, st in items[:4]:
            c = st["cases"][case]
            said.append(f"{_names(st['pieces'])} until step {c['prop_until']}" if c["prop_until"] else f"{_names(st['pieces'])} to the end, {why(st['pieces'][0], case)}" if st["pieces"][0] in ends[case] else f"{_names(st['pieces'])} to the end")
        more = f" and {len(items) - 4} more" if len(items) > 4 else ""
        return f"{lead} {len(items)} {'does' if len(items) == 1 else 'do'}: {', '.join(said)}{more}"

    text = (f"{total} step{'s' if total != 1 else ''}; " + case_said("fixed", "on the feet as stated") + "." if all_stated is not None else
            f"{total} step{'s' if total != 1 else ''}; " + case_said("fixed", "with feet holding stiff") + "; " + case_said("pinned", "on pins") + ".")
    gone_falls = [st for st in found["steps"] if st["taken_away"] and not st["cases"]["fixed"]["stands"]]
    if gone_falls:
        text = text[:-1] + f"; taking {_names([st['pieces'][0] for st in gone_falls])} away, what is left falls even on stiff feet."
    if len(text) > 400:
        text = text[:396].rsplit(" ", 1)[0] + " ..."
    figures = {k: found[k] for k in ("steps", "untried", "tried_per_step", "most_movement_mm", "cases", "chosen_by", "feet", "feet_stated", "to_the_end")} | {"props": props}
    notes = [N.note(CHECK, [], "fine", text, figures, rests) | {"measure": True, "more": [head] + lines + tail, "waits_on": None, "kind": "order"}]
    tally = {"fine": 0, "costs": 0, "no": len(found["never"]), "unknown": 0}
    for line in dict.fromkeys(x for case in FEET for x in ends[case]):
        cases = [case for case in FEET if line in ends[case]]
        e = ends[cases[0]][line]
        group_feet = [f for f in s.feet if isinstance(f, dict) and f.get("line") in e["group"]]
        stated_pins = group_feet and all(isinstance(f.get("detail"), dict) and f["detail"].get("holds") == "pin" for f in group_feet)
        says = "costs" if "fixed" in cases or stated_pins else "unknown"
        where = "even on stiff feet" if "fixed" in cases else "on pinned feet"
        lead = f"{line} stays propped to the end {where}, {why(line, cases[0])}."
        if says == "unknown":
            lead += " Whether it must rests on how the feet hold, which is not stated."
        cures = []
        if not e["whole"] and e["outside"]:
            cures.append(f"state a meeting from {_names(e['group'])} to a piece already up ({', '.join(e['outside'][:3]) + ', ...' if len(e['outside']) > 3 else _names(e['outside'])})")
        if "fixed" not in cases:
            footed = [x for x in ([line] + e["group"]) if x in feet_at]
            footed = list(dict.fromkeys(footed))
            if footed and footed[0] == line:
                cures.append(f"state {line}'s foot as holding stiff")
            elif footed:
                cures.append(f"state a foot of {', '.join(footed[:3]) + ', ...' if len(footed) > 3 else ('either ' + _names(footed).replace(' and ', ' or ') if len(footed) == 2 else _names(footed).replace(' and ', ' or '))} as holding stiff")
        if not cures:
            cures.append("state a meeting to a piece that braces it, or a stiffer join")
        moves = [{"do": "meet" if c.startswith("state a meeting") else "foot", "words": c[0].upper() + c[1:] + "."} for c in cures]
        n = N.note(CHECK, [line], says, lead + " Could: " + "; or ".join(cures) + ".", {"cases": cases, **e}, rests, moves)
        n["waits_on"] = "designer" if says == "unknown" else "engineer"  # how the feet hold is not stated; or whether it holds without the prop
        n["kind"] = "propped_unknown" if says == "unknown" else "propped"  # one fixed word: with the check and its line, it names the note before and after a move
        n["short"] = SHORT[n["kind"]]
        if line in feet_at and feet_at[line] is not None:
            n["at"] = feet_at[line]
        notes.append(n)
        tally[says] += 1
    if found["never"]:
        for line in found["never"]:
            n = N.note(CHECK, [line], "no", f"{line} can never be placed: it has nothing to bear on, no foot and no stated meeting with a piece that goes up.", {}, rests,
                       [{"do": "meet", "words": "State a meeting with a piece that goes up, or give it a foot."}])
            n["waits_on"] = "designer"
            n["short"], n["kind"] = SHORT["never"], "never"
            first = next((m for m in s.lines if m.id == line), None)
            if first is not None:
                n["at"] = [round(c, 4) for c in first.path.anchors[0].co]
            notes.append(n)
    return [{"id": CHECK, "asks": ASKS, "book": book.name, "lines": {**tally, "fine": len(s.lines) - tally["no"] - tally["costs"] - tally["unknown"]}}], notes, {}


# --- the voice ----------------------------------------------------------------------------

VOICE = "assembly"
VOICE_SCHEMA = "bower.voice/1"
REPO_ROOT = Path(__file__).resolve().parents[2]
MADE_BY = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()[:12]  # a stamp of this voice's own code


def _scrub(text: str, folder: Path) -> str:
    """A message with no absolute path in it: notes travel, and a path holds a user's name."""
    for root in (str(REPO_ROOT), str(REPO_ROOT).replace("\\", "/")):
        text = text.replace(root + "\\", "").replace(root + "/", "").replace(root, ".")
    text = text.replace(str(folder), folder.name)
    slash = "[" + re.escape("\\/") + "]"
    return re.sub("(?:[A-Za-z]:" + slash + "|/(?:Users|home|tmp|var)/)[^\\s'\"]*", lambda m: re.split(slash + "+", m.group(0).rstrip("\\/"))[-1], text)


def answer(folder) -> dict:
    """The voice's answer about a working folder, in the shape the standing voice gives. Whatever goes wrong is told as one unknown note, in words."""
    import time

    began = time.perf_counter()
    folder = Path(folder)
    checks, notes, paint, trouble = [], [], {}, None
    try:
        of = N.state(folder)
    except OSError:
        of = ""
        trouble = f"The folder {folder.name} cannot be read as a structure (it holds no structure.json and centrelines.json), so no order can be given."
    if trouble is None and not S.BOOK_PATH.exists():
        trouble = "There is no book of standing figures, so whether the part-built timber stands cannot be asked, and no order is given."
    if trouble is None:
        try:
            s = structure.read(folder, sound=False)
            book = S.read_book(S.BOOK_PATH)
            checks, notes, paint = check(s, book, folder, most_mm=book.value(PROP_FIGURE) if PROP_FIGURE in book else None)
        except Exception as error:  # noqa: BLE001  a voice answers in words, never with a traceback
            trouble = _scrub(f"The order could not be worked out: {type(error).__name__}: {error}", folder)
    if trouble is not None:
        notes = [N.note(CHECK, [], "unknown", trouble) | {"waits_on": "engineer" if "book of standing" in trouble else "designer" if "cannot be read" in trouble else None,
                                                          "short": SHORT["no_book"] if "book of standing" in trouble else SHORT["no_order"],
                                                          "kind": "no_book" if "book of standing" in trouble else "no_order"}]
        checks = [{"id": CHECK, "asks": ASKS, "book": None, "lines": {w: 0 for w in N.SAYS}}]
        paint = {}
    return {"schema": VOICE_SCHEMA, "voice": VOICE, "of": of, "made_by": MADE_BY, "took_s": round(time.perf_counter() - began, 3), "checks": checks, "notes": notes, "paint": paint}


def main(argv, as_voice: bool = False) -> int:
    if as_voice:  # python bower/assembly.py <folder>: one JSON answer, as a voice
        if len(argv) != 1:
            print("python bower/assembly.py <working folder>", file=sys.stderr)
            return 2
        if S.MISSING is not None:
            print(f"The order needs numpy and scipy, and the Python that ran it lacks one: {S.MISSING}", file=sys.stderr)
            return 1
        print(json.dumps(answer(argv[0])))
        return 0
    args = [a for a in argv if not a.startswith("--")]
    opts = {a[2:] for a in argv if a.startswith("--")}
    if len(args) != 1 or opts - {"json"}:
        print(__doc__.split("\n\n")[1])
        return 2
    try:
        s = structure.read(args[0], sound=False)
        book = S.read_book(S.BOOK_PATH) if S.BOOK_PATH.exists() else None
    except (StructureError, BookError) as error:
        print(error)
        return 1
    most = book.value(PROP_FIGURE) if book is not None and PROP_FIGURE in book else None
    if "json" in opts:
        plants = S.plants_answer(args[0]) if s.living_members and any((v or {}).get("until") for v in (s.line_phases or {}).values()) else None
        print(json.dumps(order(s, book, most, plants) if book is not None else {"schema": SCHEMA, "of": s.name, "steps": None, "says": "no book of standing figures"}, indent=1))
        return 0
    checks, notes, _ = check(s, book, args[0], most_mm=most)
    print(ASKS)
    for n in notes:
        print(f"  [{'measure' if n.get('measure') else n['says']}] {n['text']}")
        for line in n.get("more") or []:
            print(f"      {line}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], as_voice=_AS_FILE))
