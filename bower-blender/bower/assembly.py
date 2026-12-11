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
from . import structure

try:
    from . import standing as S
except ImportError as _no_standing:  # Blender's own Python has no scipy: the order's solves cannot run there, but the bench order the cut reads (numpy alone) can
    S = None
    STANDING_MISSING = _no_standing
else:
    STANDING_MISSING = None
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


def _lifts(s: Structure, ids: list, made: dict) -> list:
    """The lifts: pieces joined in the shop go up as one, in the fixed order of their first piece. `made` is where each meeting is made (pieces.made_all): what travels as one piece is one lift."""
    root = {i: i for i in ids}

    def find(i):
        while root[i] != i:
            root[i] = root[root[i]]
            i = root[i]
        return i

    for m in s.meetings:
        if isinstance(m, dict) and made[m.get("id")]["made"] == "shop":
            ends = [j.get("line") for j in m.get("joins") or [] if isinstance(j, dict)]
            if len(ends) == 2 and all(e in root for e in ends):
                root[find(ends[0])] = find(ends[1])
    groups = {}
    for i in ids:
        groups.setdefault(find(i), []).append(i)
    return list(groups.values())


def _bears(s: Structure, lift: list, up: set, made: dict) -> tuple[list, list]:
    """What a lift bears on: its own feet (by line), and the meetings made on site (pieces.made_all) with pieces already up (id, what, its piece, the other)."""
    feet = [f.get("line") for f in s.feet if isinstance(f, dict) and f.get("line") in lift]
    met = []
    for m in s.meetings:
        if not isinstance(m, dict) or made[m.get("id")]["made"] == "shop":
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
    from .pieces import made_all, ties_of

    made = made_all(s)  # where each meeting is made: the one answer, as the travel check and the arrivals read it

    ties = [t for t in ties_of(s) if t.get("line") in all_ids and isinstance(t.get("at_m"), (int, float))]
    for t in ties:  # a tie holds its piece to its block from the step the piece goes up, in both cases of the feet: kept beside the feet as ("tie", line, at)
        stated["tie", t["line"], float(t["at_m"])] = "fixed" if t.get("holds") == "stiff" else "pinned"

    def release(step_no: int, case: str, skip=()) -> None:
        for line in sorted((x for x in propped[case] if x not in skip), key=lambda x: rank[x]):  # a lift's props come away together: its pieces are one
            if line not in propped[case]:
                continue
            k = propped[case][line]
            rest = {case: [x for x in propped[case] if propped[case][x] != k]}
            if _ok(_solve(whole, up, rest, mat, push, (case,), stated)[case], most_mm):
                for x in [x for x in propped[case] if propped[case][x] == k]:
                    propped[case].pop(x)
                steps[k]["cases"][case]["prop_until"] = step_no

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
        waiting = _lifts(s, [x for x in all_ids if x in here and x not in up], made)
        while waiting:
            able = []
            for lift in waiting:
                feet, met = _bears(s, lift, set(up), made)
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
                    "shop": [m.get("id") for m in s.meetings if isinstance(m, dict) and made[m.get("id")]["made"] == "shop" and all(j.get("line") in lift for j in m.get("joins") or [])],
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
        for k in sorted(set(propped[case].values())):  # one entry a propped lift, by its first piece: its props come away together
            lift = [x for x in steps[k]["pieces"] if propped[case].get(x) == k]
            line = steps[k]["pieces"][0]
            group, todo = set(lift), list(lift)
            while todo:
                for y in joined[todo.pop()] - group:
                    group.add(y)
                    todo.append(y)
            r = _solve(whole, up, {case: [x for x in propped[case] if propped[case][x] != k]}, mat, push, (case,), stated)[case]
            to_the_end[case][line] = {"falls": r["falls"], "moves_mm": r["moves_mm"], "group": sorted(group, key=lambda x: rank[x]), "whole": len(group) == len(up),
                                      "outside": sorted((x for x in up if x not in group), key=lambda x: rank[x]), "pieces": steps[k]["pieces"]}
    return {"schema": SCHEMA, "of": s.name, "steps": steps, "never": never, "still_propped": {case: sorted(propped[case], key=lambda x: rank[x]) for case in FEET}, "to_the_end": to_the_end,
            "untried": untried, "tried_per_step": TRIED_PER_STEP, "most_movement_mm": most_mm,
            "taken_shop": [mid for st in steps for mid in st.get("shop") or [] if not made[mid]["stated"]],
            "cases": {case: f"every joint stiff and {FEET_WORDS[case]}" for case in FEET}, "feet": len(s.feet), "feet_stated": feet_stated, "ties": len(ties),
            "chosen_by": "the fewest props with every foot a pin, step by step; ties by the fixed order"}


def _mm(x: float) -> str:
    return f"{x:.1f} mm" if x < 10.0 else f"{x:.0f} mm"


def _names(xs: list) -> str:
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def _case_words(st: dict, case: str, n: int, steps_total: int, most_mm) -> str:
    c = st["cases"][case]
    one = len(st.get("feet") or []) == 1  # one foot under the lift, whether it is one timber or a piece put together in the shop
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
    who = f"The piece of {_names(st['pieces'])}, put together in the shop," if len(st["pieces"]) > 1 and st.get("shop") else _names(st["pieces"])
    when = f" in year {st['year']}" if st.get("year") is not None else ""
    if st["taken_away"]:
        trees = _bound_words(st["trees"], stated is not None) if st.get("trees") else f"not asked: {st.get('trees_why')}"
        return f"{n}. {who} taken away{when}: timber alone {_bound_words(st['cases'], stated is not None)}; with the trees at their most, {trees}."
    bears = []
    if st.get("feet"):
        footed = st["feet"] if isinstance(st["feet"], list) else st["pieces"]
        holds = sorted({HOLDS_WORDS[stated[x]] for x in footed if x in stated}, key=lambda w: w != "stiff") if stated is not None else []
        how = f", stated {' and '.join(holds)}" if holds else ""
        bears.append(f"on its foot{how}" if len(st["pieces"]) == 1 else f"on {footed[0]}'s foot{how}" if len(footed) == 1 else f"on the feet of {_names(footed)}{how}")
    bears += [f"{JOINED.get(j['what'], 'joined to')} {j['with']} ({j['meeting']})" for j in st["joins_made"]]
    for to in dict.fromkeys(t["to"] for t in st.get("ties") or []):
        bears.append(f"tied to {to} ({', '.join(t['tie'] for t in st['ties'] if t['to'] == to)})")
    lifted = f" {st['lifted']['words']}" if st.get("lifted") else ""
    if stated is not None:
        c = st["cases"]["fixed"]
        footed = (st["feet"] if isinstance(st.get("feet"), list) else []) if st.get("feet") else []
        on_stiff = [x for x in footed if stated.get(x) == "fixed"]
        over = f", more than the book's {most_mm:g} mm" if most_mm is not None and c["stands"] and c["moves_mm"] > most_mm else ""
        if c["stands"] and on_stiff and not st["joins_made"]:  # joined to nothing that is up: it stands on its stated feet alone, which nothing here checks
            feet_w = "its foot holds" if len(footed) == 1 else "its feet hold"
            said = f"stands alone (moves {_mm(c['moves_mm'])}{over}) only if {feet_w} stiff while it is let go: the feet's own detail is not checked here"
        else:
            said = f"stands ({'alone, ' if n == 1 else ''}moves {_mm(c['moves_mm'])}{over})" if c["stands"] else "falls"
        if c.get("propped"):
            said += ": prop it " + (f"until step {c['prop_until']}" if c["prop_until"] else "to the end")
        return f"{n}. {who}{when} {', '.join(bears)}: {said}.{lifted}"
    return f"{n}. {who}{when} {', '.join(bears)}: {_case_words(st, 'fixed', n, steps_total, most_mm)}; {_case_words(st, 'pinned', n, steps_total, most_mm)}.{lifted}"


SHORT.update({"lift_unknown": "what lifts each piece not known"})
TRAVEL_BOOK_VARIABLE = "BOWER_TRAVEL_BOOK_DIR"
LIFT_FIGURES = ("timber.density_kg_m3", "crane.lorry_lift_kg", "crane.lorry_reach_m", "crane.site_lift_kg", "crane.site_reach_m")  # the travel book's figures a lift is read against


def lifted(s: Structure, steps: list) -> list:
    """What each lifted piece is, read from the travel check's own measure of it (travel._measure, its box and timber): its box, its mass where the travel book gives a
    density, and whether a crane in that book lifts it. Sets each step's "lifted" (figures and words) and gives the notes: one unknown, waiting on the site, naming the
    figures the book lacks, where it lacks any."""
    from . import travel as T

    try:
        bk = T.book()  # travel.book_path() decides where it is read from (a test points BOWER_TRAVEL_BOOK_DIR at a book of its own, or at nothing)
    except (OSError, BookError):
        bk = None
    have = {f: bk.value(f) for f in LIFT_FIGURES if bk is not None and f in bk}
    missing = [f for f in LIFT_FIGURES if f not in have]
    T._MEASURED.clear()  # travel keeps its measures for one of its own checks: the lines as they are now
    for st in steps:
        if st.get("taken_away"):
            continue
        u = T._measure(s, {"lines": list(st["pieces"])}, None)
        box = u["box"]
        dims = sorted((box["length_m"], box["width_m"], box["height_m"]), reverse=True)
        fig = {"box_m": [round(x, 3) for x in dims], "volume_m3": round(u["volume_m3"], 4), "kg": None, "crane": None}
        size = f"{dims[0]:.2f} by {dims[1]:.2f} by {dims[2]:.2f} m (the travel check's box)"
        if "timber.density_kg_m3" not in have:
            words = f"Lifted: {size}, {u['volume_m3']:.3f} m3 of timber; its mass is unknown: " + ("the travel book holds no timber density (timber.density_kg_m3)." if bk is not None else "there is no travel book here to give the timber's density (timber.density_kg_m3).")
        else:
            kg = u["volume_m3"] * have["timber.density_kg_m3"]
            fig["kg"] = round(kg, 1)
            if "crane.lorry_lift_kg" in have and kg <= have["crane.lorry_lift_kg"]:
                fig["crane"], crane = "lorry", f"a lorry's own crane lifts it" + (f" at up to {have['crane.lorry_reach_m']:g} m" if "crane.lorry_reach_m" in have else "")
            elif "crane.site_lift_kg" in have and kg <= have["crane.site_lift_kg"]:
                fig["crane"], crane = "site", f"it needs the small site crane" + (f", which lifts it at up to {have['crane.site_reach_m']:g} m" if "crane.site_reach_m" in have else "")
            elif "crane.lorry_lift_kg" in have and "crane.site_lift_kg" in have:
                fig["crane"], crane = "bigger", "it is heavier than either crane in the travel book lifts at its reach: a bigger crane is needed"
            else:
                crane = "what crane lifts it is not known (the travel book gives no crane's lift)"
            words = f"Lifted: {size}, about {kg:.0f} kg ({u['volume_m3']:.3f} m3 at the travel book's density, laps not taken off); {crane}."
        st["lifted"] = {**fig, "words": words}
    T._MEASURED.clear()
    if not missing:
        return []
    n = N.note(CHECK, [], "unknown", f"What lifts each piece is not known in full: " + ("the travel book gives" if bk is not None else "there is no travel book here, so") + f" no {', no '.join(missing)}. Each step says the piece's box and timber; "
               "its mass and the crane it needs wait on those figures.", {"missing": missing}, [], [{"do": "book", "words": f"Give the travel book {', '.join(missing)} (the site's crane, and the timber's density)."}])
    n.update({"waits_on": "site", "kind": "lift_unknown", "short": SHORT["lift_unknown"]})
    return [n]


def _apart(s: Structure) -> str | None:
    """Where a structure with one travel piece falls into several only for want of a stated meeting between them: one line naming, for each piece after the first,
    the nearest two timbers between it and those before, that nothing joins. None where it holds together or its modules split it by design."""
    from . import travel as T

    units, _ = T.units(s)
    if len(units) != 1:
        return None
    ids = [m.id for m in s.lines]
    pairs = [tuple(j.get("line") for j in m.get("joins") or [] if isinstance(j, dict)) for m in s.meetings if isinstance(m, dict)]
    groups = T._groups(ids, [p for p in pairs if len(p) == 2])
    if len(groups) < 2:
        return None
    pts = {m.id: [st.point for st in structure.as_filed(m).path.stations(0.1)] for m in s.lines}

    def gap(a, b):
        return min(sum((x - y) ** 2 for x, y in zip(p, q)) for p in pts[a] for q in pts[b])

    said = []
    for k in range(1, len(groups)):
        before = [x for g in groups[:k] for x in g]
        a, b = min(((a, b) for a in before for b in groups[k]), key=lambda ab: gap(*ab))
        said.append(f"{a} to {b}")
    return f"It goes up as {len(groups)} pieces because nothing joins " + ", nor ".join(said) + ": nothing states that they travel together or apart."


def props_needed(steps: list, case: str) -> dict:
    """How many steps need a prop in one case of the feet, and the most props standing at once (and which)."""
    propped = [k for k, st in enumerate(steps) if st["cases"][case].get("propped")]
    most, at_once = 0, []
    for k in range(len(steps)):
        now = [p for j in propped if j <= k and (steps[j]["cases"][case]["prop_until"] or len(steps) + 1) > k + 1 for p in steps[j]["pieces"]]
        if len(now) > most:
            most, at_once = len(now), now
    return {"steps_propped": len(propped), "most_at_once": most, "at_once": at_once}


ARRIVE_MOST_DEG = 30.0  # a piece on a foot that must come into a lap more than this from plumb is asked about: whether its foot takes that approach. This tool's own figure
COMPASS = ("north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west")
SHORT.update({"arrives_sideways": "a post that must slide onto its foot", "one_motion": "two laps no one motion meets"})
WORK["ways"] = 0  # lap ways weighed: counted, as the rest


def _down(s: Structure):
    """Straight down, and north, in site coordinates, from the structure's stated axes (up +Z and north +Y where it states none)."""
    import numpy as np

    axes = getattr(s, "axes", None) or {}
    word = lambda w, d: (lambda t: (-1.0 if t.startswith("-") else 1.0) * np.eye(3)["XYZ".index(t.lstrip("+-").upper()[0])])(str(w or d))  # noqa: E731
    try:
        up, north = word(axes.get("up"), "+Z"), word(axes.get("north"), "+Y")
    except (ValueError, IndexError):
        up, north = np.eye(3)[2], np.eye(3)[1]
    return -up, north


def _laid_words(d, down, north) -> str:
    """Which side of a piece goes down, for it to lie with the site direction `d` straight down: by the compass the side faces as the piece stands, and how far it is tilted."""
    import math

    import numpy as np

    flat = d - float(np.dot(d, down)) * down
    if np.linalg.norm(flat) < 0.5:  # mostly up or down already
        return "as it stands" if float(np.dot(d, down)) > 0 else "upside down"
    east = np.cross(north, -down)
    bearing = math.degrees(math.atan2(float(np.dot(flat, east)), float(np.dot(flat, north)))) % 360.0
    tilt = math.degrees(math.asin(max(-1.0, min(1.0, float(np.dot(d, down))))))
    t = round(abs(tilt))
    return f"on its {COMPASS[int((bearing + 22.5) // 45) % 8]} side" + (f", tilted {t} degree{'s' if t != 1 else ''}" if t >= 1 else "")


def _arrives_words(piece: str, mid: str, v, down, north) -> tuple[str, str | None]:
    """How a piece comes into a lap, as a person pictures it: coming down so many degrees from plumb (0 to 90), or rising into it from below so many degrees from straight up,
    and the compass way it moves across; gives (the words, the compass way or None where it moves straight up or down)."""
    import math

    import numpy as np

    v = np.asarray(v, dtype=float)
    ang = math.degrees(math.acos(max(-1.0, min(1.0, float(np.dot(v, down))))))
    flat = v - float(np.dot(v, down)) * down
    towards = None
    if np.linalg.norm(flat) > 0.05:
        east = np.cross(north, -down)
        towards = COMPASS[int((math.degrees(math.atan2(float(np.dot(flat, east)), float(np.dot(flat, north)))) % 360.0 + 22.5) // 45) % 8]
    way = "" if towards is None else f", moving towards the {towards}"
    if ang > 95.0:
        return f"{piece} has to rise into {mid} from below, {180.0 - ang:.0f} degrees from straight up{way},", towards
    if ang >= 85.0:
        return f"{piece} comes into {mid} sideways, {ang:.0f} degrees from plumb{way},", towards
    return f"{piece} comes down into {mid} {ang:.0f} degrees from plumb{way},", towards


def _folder_words(folder) -> str:
    """The folder as a move's command names it: from bower-blender where it is inside it, else as given by name (never an absolute path)."""
    try:
        return Path(folder).resolve().relative_to(REPO_ROOT / "bower-blender").as_posix()
    except ValueError:
        return Path(folder).name


BENCH_TRIES_MOST = 20000  # partial orders of laying a shop piece's timbers that are tried before the search stops and says so: a choice of this tool
SHORT.update({"bench_order": "no order lays a shop piece's laps"})
WORK["bench"] = 0  # partial orders of laying tried, all shop pieces: counted, as the rest


def bench_order(s: Structure, group: list, shop: list, down) -> dict:
    """An order of laying a shop piece's timbers on the bench such that each one laid makes its laps with those already there in ONE motion, each lap within its fit:
    the play that motion leaves (pieces.lap_play_along, both notches cut for it) at most pieces.PLAY_POOR_MM (this tool's own figure), or the play the lap's own way
    leaves where that is more. A timber making one lap comes in along that lap's own way. Of the orders that do, the one with fewest timbers coming up from below
    (against `down`, the way the piece lies); where none does, the order whose worst lap is least over its fit. Searched depth first, partial orders cut off as soon as
    they cannot beat the best, at most BENCH_TRIES_MOST of them.

    Gives {order, steps: [{piece, laps, motion, play_mm, fit_mm, over_mm, from_below}], ok, tried, capped, opposed: [(piece, [laps])]}: `opposed` names a timber
    two of whose laps it must enter moving opposite ways (it passes in front of one and behind the other), which can never be laid after both."""
    import math

    import numpy as np

    from . import pieces as P

    down = np.asarray(down, dtype=float)

    def motion(w, piece):  # the way `piece` comes into the lap, the other lying still
        return np.asarray(w["way"]) if piece == w["first"] else -np.asarray(w["way"])

    group = sorted(group)  # ties between equally good orders go to the timbers' names, never to the order they were listed in
    lap_of = {}
    for mid, m, w in shop:
        for piece in (w["first"], w["second"]):
            lap_of.setdefault(piece, []).append((mid, m, w))
    opposed = []
    for piece in group:
        mine = lap_of.get(piece, [])
        for i in range(len(mine)):
            for j in range(i + 1, len(mine)):
                if float(np.dot(motion(mine[i][2], piece), motion(mine[j][2], piece))) < 0.0:
                    pair = sorted([mine[i], mine[j]], key=lambda x: x[0])
                    opposed.append((piece, [x[0] for x in pair], [x[2]["second"] if piece == x[2]["first"] else x[2]["first"] for x in pair]))
    kept = {}
    lap_key = {mid: P._laps_key(s, [(mid, m)]) for mid, m, _ in shop}  # what each lap's notches turn on: its statement and its two timbers' geometry

    def step(piece, laid, records=False):
        made = [(mid, m, w) for mid, m, w in lap_of.get(piece, []) if (w["second"] if piece == w["first"] else w["first"]) in laid]
        key = (piece, frozenset(mid for mid, _, _ in made), records)
        if key in kept:
            return kept[key]
        whole = None if any(lap_key[mid] is None for mid, _, _ in made) else (piece, frozenset((mid, lap_key[mid]) for mid, _, _ in made), records, P.PLAY_POOR_MM)
        if whole is not None and whole in _STEP_KEPT:  # worked out before for the same laps and timbers (another state, the other way up, a trial that leaves them alone): taken up
            kept[key] = _laid_way(_STEP_KEPT[whole])
            return kept[key]
        WORK["steps"] += 1
        kept[key] = _step_out(piece, made, records)
        if whole is not None:
            if len(_STEP_KEPT) >= P.FACE_KEPT_MOST * 8:
                _STEP_KEPT.pop(next(iter(_STEP_KEPT)))
            _STEP_KEPT[whole] = kept[key]
        return kept[key]

    def _laid_way(st):
        """A kept step as this piece lies: its motion, plays and fits turn on its laps alone; only whether it comes up from below turns on the way the piece lies."""
        if st.get("_motion") is None:
            return st
        below = float(np.dot(st["_motion"], down)) < 0.0
        return st if st["from_below"] == below else dict(st, from_below=below)

    def _step_out(piece, made, records):
        if not made:
            out = {"piece": piece, "laps": [], "with": [], "motion": None, "play_mm": {}, "fit_mm": {}, "over_mm": 0.0, "from_below": False}
        else:
            if len(made) == 1:  # one lap: along its own way, as its records cut it alone (its play is worked out only for the order chosen)
                best = motion(made[0][2], piece)
                v = P.lap_play(s, made[0][1], P.ALONE) if records else 0.0
                got, alone, over, fit = {made[0][0]: 0.0 if v is None else v}, None, 0.0, {made[0][0]: P.lap_fit_m(s, made[0][1]) if records else 0.0}
            else:  # one motion for all: pieces' one search (the shadow's while searching, then the records' for the order chosen), so what is said is what the records cut
                found = P.one_motion(s, piece, [(mid, m) for mid, m, _ in made], records=records)
                if not records and found["over_m"] <= 1e-12:  # within every fit by the shadow: held to what the records would cut, so the order chosen is one its pieces go together in
                    found = P.one_motion(s, piece, [(mid, m) for mid, m, _ in made], records=True)
                best = found["motion"] if found["motion"] is not None else motion(made[0][2], piece)
                got = {k: (math.inf if v is None else v) for k, v in found["play_m"].items()}
                alone, over, fit = found["alone_m"], found["over_m"], found["fit_m"]
            out = {"piece": piece, "laps": sorted(got), "with": sorted(w["second"] if piece == w["first"] else w["first"] for _, _, w in made), "motion": [round(float(x), 4) for x in best], "play_mm": {k: (None if math.isinf(v) else round(v * 1000.0, 1)) for k, v in got.items()},
                   "fit_mm": {k: round(fit[k] * 1000.0, 1) for k in got}, "over_mm": math.inf if math.isinf(over) else over * 1000.0, "from_below": float(np.dot(best, down)) < 0.0,
                   "alone_mm": None if alone is None else {k: (None if v is None else round(v * 1000.0, 1)) for k, v in alone.items()}, "_motion": best,
                   "over_by_mm": {k: (None if math.isinf(v) else round(max(0.0, v - fit[k]) * 1000.0, 2)) for k, v in got.items()}}
        return out

    best = {"key": None, "steps": None}
    tried, capped = 0, False

    def go(laid: list, steps: list, over: float, below: int):
        nonlocal tried, capped
        if len(laid) == len(group):
            key = (over, below)
            if best["key"] is None or key < best["key"]:
                best.update(key=key, steps=list(steps))
            return
        for piece in group:
            if piece in laid:
                continue
            if tried >= BENCH_TRIES_MOST:
                capped = True
                return
            tried += 1
            WORK["bench"] += 1
            st = step(piece, set(laid))
            o, b = max(over, st["over_mm"]), below + (1 if st["from_below"] else 0)
            if best["key"] is not None and (o, b) >= best["key"]:
                continue
            go(laid + [piece], steps + [st], o, b)

    go([], [], 0.0, 0)
    steps = best["steps"] or []
    steps = [step(st["piece"], set(x["piece"] for x in steps[:k]), records=True) for k, st in enumerate(steps)]  # the order chosen, said as its records cut it
    worst = max([st["over_mm"] for st in steps] or [0.0]) if best["key"] is not None else None
    return {"order": [st["piece"] for st in steps], "steps": steps, "ok": worst is not None and worst <= 1e-9, "tried": tried, "capped": capped, "opposed": opposed,
            "worst_over_mm": worst}


def _poor_mm_words() -> str:
    from .pieces import PLAY_POOR_MM

    return f"{PLAY_POOR_MM:g}"


def _bench_words(group: list, bench: dict, laid: str | None) -> tuple[str, str]:
    """The bench order in words: (the line said among the order note's, or the no's text where no order does). `laid` is how the piece lies where that is not as already said."""
    names = _names
    at = {p_: k for k, p_ in enumerate(bench["order"])}

    def meant(piece, others):
        """What an opposed pair means in the order found: which of the two it goes onto and which goes onto it."""
        before = [o for o in others if at.get(o, -1) < at.get(piece, -1)]
        after = [o for o in others if o not in before]
        if len(before) == 1:
            return f" In this order it goes onto {before[0]}, and {after[0]} goes onto it from the other side."
        if not after:
            return " In the order found it comes after both, and that is where it fails."
        return f" In this order it is laid before {names(after)}, which come to it from its two sides."

    opp = "".join(f" {piece}'s notches for {names(mids)} face opposite ways (it lies against {others[0]} on one face and {others[1]} on the opposite face), so it cannot be laid after both."
                  + (meant(piece, others) if bench["order"] else "") for piece, mids, others in bench["opposed"])
    cap = f" The search stopped at its cap of {BENCH_TRIES_MOST} partial orders, so a better one may exist." if bench["capped"] else ""
    tried = f" ({bench['tried']} partial orders tried.)"
    order = ", ".join(bench["order"])
    if bench["ok"]:
        below = [st for st in bench["steps"] if st["from_below"]]
        lead = "In this order" if laid is None else f"Laid {laid}, in this order"
        head = f"{lead} each lap drops in: {order}." if not below else f"{lead} each lap goes in in one motion: {order}."
        apart = [st["piece"] for st in bench["steps"][1:] if not st["laps"]]
        if apart:
            head += f" {names(apart)} {'is' if len(apart) == 1 else 'are'} laid touching nothing yet, for timbers laid later to come onto."
        under = "".join(f" {st['piece']} comes up into {names(st['with'])} from below ({names(st['laps'])}): turn what lies on the bench over before it is laid, or bring it in from below." for st in below)
        if bench["capped"]:
            shared = " The order is not certain, so no lap is cut for a motion it shares: each is cut for its own way in."
        else:
            from . import pieces as P

            shared = "".join(" " + P.together_words(st["laps"][0], {"piece": st["piece"], "laps": st["laps"], "with": st["with"], "where": "shop",
                                                                     "play_m": {k: (None if v is None else v / 1000.0) for k, v in st["play_mm"].items()},
                                                                     "alone_m": {k: (None if v is None else v / 1000.0) for k, v in (st.get("alone_mm") or {}).items()}}).strip()
                             for st in bench["steps"] if len(st["laps"]) >= 2)
        return head + opp + under + shared + cap + tried, ""
    bad = [st for st in bench["steps"] if st["over_mm"] > 1e-9]
    said = "; ".join(f"{st['piece']} makes {names(st['laps'])} at once: " + ", ".join(
        (f"it cannot enter {k}" if v is None else f"{k} {v:.1f} mm" + (f", {st['over_by_mm'][k]:.2f} over" if (st.get("over_by_mm") or {}).get(k) else ""))
        for k, v in sorted(st["play_mm"].items())) for st in bad)
    between = sorted({p_ for p_, _m, _o in bench["opposed"]} & {st["piece"] for st in bad})
    opp = (f" {names(between)} {'lies' if len(between) == 1 else 'lie'} between timbers lapped on opposite faces." if between else "")
    return "", (f"{names(group)}: no bench order makes each timber's laps in one motion within their fit ({_poor_mm_words()} mm, this tool's own figure, or what a lap's own way in leaves). "
                f"Best found, {order}: {said}." + opp + " So each lap is cut for its own way in." + cap + tried)


_BENCH_KEPT: dict = {}
_STEP_KEPT: dict = {}  # one step of a bench order (a timber laid onto those already there), by what it turns on: the laps it makes (statement and timbers' geometry) and the fit figure; never the lie (from_below is read again for the way the piece lies)
WORK["steps"] = 0  # bench steps worked out afresh, not taken up: counted, as the rest
WORK["benches"] = 0  # a shop piece's bench orders searched afresh (both ways up), not served from what is kept: counted, as the rest


def _all_laps(s: Structure) -> dict:
    """Every stated lap that cuts notches, by id: (meeting, its way alone as pieces.lap_way gives it)."""
    from . import pieces as P

    laps = {}
    for m in s.meetings:
        if isinstance(m, dict) and m.get("what") == "lap" and m.get("id"):
            w = P.lap_way(s, m)
            WORK["ways"] += 1
            if w is not None:
                laps[m["id"]] = (m, w)
    return laps


def _shop_benches(s: Structure, laps: dict | None = None, made: dict | None = None) -> list:
    """Each shop piece (the timbers one travel piece holds together by shop laps, by name), how it is laid for its laps to drop in nearest straight down, and the bench
    order of laying its timbers (bench_order, both ways up; the better kept): [{group, shop: [(lap, way)], best, down, same_way_up, bench}]. Kept by what each turns on: its
    timbers' names, its laps as stated (joins, cut share, fit, where made) and their timbers' geometry, so a move elsewhere searches no bench again (WORK["benches"])."""
    import math

    import numpy as np

    from . import pieces as P
    from . import travel as T

    down, north = _down(s)
    where = P.made_all(s)
    if laps is None:
        laps = _all_laps(s)
    if made is None:
        made = {mid: where[mid]["made"] for mid in laps}
    units, _ = T.units(s)
    out = []
    for u in units:
        own = set(u["lines"])
        holding = [m for m in s.meetings if isinstance(m, dict) and where[m.get("id")]["made"] == "shop" and len([j for j in m.get("joins") or [] if isinstance(j, dict) and j.get("line") in own]) == 2]
        for group in sorted((sorted(g) for g in T._groups(u["lines"], [tuple(j["line"] for j in m["joins"]) for m in holding])), key=lambda g: g[0]):
            shop = [(mid, w) for mid, (m, w) in sorted(laps.items()) if made[mid] == "shop" and w["first"] in group and w["second"] in group]
            if not shop:
                continue
            lk = P._laps_key(s, [(mid, laps[mid][0]) for mid, _ in shop])
            key = None if lk is None else (lk, tuple(group), tuple(made[mid] for mid, _ in shop), tuple(float(x) for x in down), BENCH_TRIES_MOST, P.PLAY_POOR_MM)
            if key is not None and key in _BENCH_KEPT:
                out.append(_BENCH_KEPT[key])
                continue
            WORK["benches"] += 1
            axes = [w["way"] for _, w in shop]

            def worst(d, axes=axes):
                return min(abs(float(np.dot(d, a))) for a in axes)

            tries = [np.asarray(a) for a in axes] + [P._unit(sum((a if float(np.dot(a, axes[0])) >= 0 else -a) for a in axes))]
            best = max(tries, key=worst)
            e1 = P._unit(np.cross(best, north if abs(float(np.dot(best, north))) < 0.9 else down))
            e2 = np.cross(best, e1)
            step = 0.1
            while step > 1e-4:
                moved = False
                for dv in (e1, -e1, e2, -e2):
                    c = P._unit(best + step * dv)
                    if worst(c) > worst(best) + 1e-12:
                        best, moved = c, True
                        break
                if not moved:
                    step /= 2.0
            if float(np.dot(best, down)) < 0:  # of the two ways along the line, the side nearer the ground as it stands goes down
                best = -best
            with_m = [(mid, laps[mid][0], w) for mid, w in shop]
            benches = [(bench_order(s, group, with_m, d), d, k) for k, d in enumerate((best, -best))]
            bench, d_, k_ = min(benches, key=lambda b: (not b[0]["ok"], b[0]["worst_over_mm"] or 0.0, sum(1 for st in b[0]["steps"] if st["from_below"]), b[2]))
            entry = {"group": group, "shop": shop, "best": best, "down": d_, "same_way_up": k_ == 0, "bench": bench}
            if key is not None:
                if len(_BENCH_KEPT) >= P.FACE_KEPT_MOST:
                    _BENCH_KEPT.pop(next(iter(_BENCH_KEPT)))
                _BENCH_KEPT[key] = entry
            out.append(entry)
    return out


def together(s: Structure, found: dict | None = None) -> list:
    """Which laps the order makes in one motion: [{piece, laps, where (shop or site), motion (site, or None for pieces to search)}], each a timber that makes two or more laps
    at once. In the shop, from each shop piece's bench order (only where the order is found within every lap's fit and the search did not stop at its cap: otherwise no motion
    is given and each lap is cut for its own way). On site, from the order's steps: `found` where the caller has it; else the order is worked out with the standing book only
    where some timber has two or more laps made on site (without the book, none). pieces.cut_ways asks this; it must never ask for the cut (pieces refuses)."""
    from . import pieces as P

    laps = _all_laps(s)
    where = P.made_all(s)
    made = {mid: where[mid]["made"] for mid in laps}
    out = []
    for sb in _shop_benches(s, laps, made):
        b = sb["bench"]
        if not b["ok"] or b["capped"]:
            continue
        for st in b["steps"]:
            if len(st["laps"]) >= 2:
                out.append({"piece": st["piece"], "laps": list(st["laps"]), "where": "shop", "motion": st["_motion"]})
    site = sorted(mid for mid in laps if made[mid] == "site")
    count = {}
    for mid in site:
        for e in laps[mid][0]["joins"]:
            count[e["line"]] = count.get(e["line"], 0) + 1
    if not any(v >= 2 for v in count.values()):
        return out
    if found is None:
        if S is None:  # which laps one lift makes together on site is read off the order's solves: said where it is asked, never guessed as each alone
            raise RuntimeError(f"which laps are made in one motion on site is read off the order, whose solves need scipy, and this Python has none ({STANDING_MISSING})")
        if not S.BOOK_PATH.exists():
            return out
        book = S.read_book(S.BOOK_PATH)
        found = order(s, book, book.value(PROP_FIGURE) if PROP_FIGURE in book else None)
    for st in found.get("steps") or []:
        if st.get("taken_away"):
            continue
        by_piece = {}
        for j in st.get("joins_made") or []:
            if j.get("what") == "lap" and j.get("meeting") in laps and made[j["meeting"]] == "site":
                by_piece.setdefault(j["piece"], []).append(j["meeting"])
        for piece in sorted(by_piece):
            if len(by_piece[piece]) >= 2:
                out.append({"piece": piece, "laps": sorted(by_piece[piece]), "where": "site", "motion": None})
    return out


def arrivals(s: Structure, found: dict) -> tuple[list, dict]:
    """How each lap is made, read from the way its notches are cut (pieces.lap_way): notes, and the figures.

    Where a lap is made: as the meeting states (`made`); where it does not say, as the travel check takes it: within one travel unit, made in the shop (an unstated
    meeting holds its timbers together on the lorry); between two units, on site. A lap made in the shop is made on a bench with the travel piece lying any way up,
    so its laps are weighed for the way the piece should lie for them to drop in nearest straight down (a measure). A lap made on site is made as the order goes:
    each lifted piece comes into the laps it makes with pieces up along their ways; a piece landing on its own foot that must come in more than ARRIVE_MOST_DEG from plumb
    is an unknown that waits on the designer; and where one lift makes two or more laps, one motion is searched for that meets them all, and each lap's play on it is said,
    a no where any would need more than pieces.PLAY_POOR_MM (this tool's own figure)."""
    import math

    import numpy as np

    from . import notes as N_
    from . import pieces as P
    from . import travel as T

    down, north = _down(s)
    units, _ = T.units(s)
    where = P.made_all(s)  # where each meeting is made: the one answer the order is grouped by too
    laps, made, why = {}, {}, {}
    for m in s.meetings:
        if not isinstance(m, dict) or m.get("what") != "lap" or not m.get("id"):
            continue
        way = P.lap_way(s, m)
        WORK["ways"] += 1
        if way is None:
            continue
        laps[m["id"]] = (m, way)
        made[m["id"]], why[m["id"]] = where[m["id"]]["made"], where[m["id"]]["why"]
    notes, figures = [], {"laps": {mid: {"made": made[mid], "why": why[mid], "way": [round(float(x), 4) for x in w["way"]], "fit": w["fit"], "off_square_deg": round(w["off_square_deg"], 1)}
                                   for mid, (m, w) in laps.items()}, "shop": [], "site": []}
    if not laps:
        return notes, figures

    def motion(w, piece):  # the way `piece` comes in, the other standing
        return w["way"] if piece == w["first"] else -w["way"]

    def plumb(v):
        return math.degrees(math.acos(max(-1.0, min(1.0, float(np.dot(v, down))))))

    # in the shop: each travel piece laid so its laps drop in nearest straight down (either timber may be the one laid first, so a lap's way is a line, not a sense)
    if laps:  # the shop pieces and their bench orders: the one answer together() gives pieces for the cut
        for sb in _shop_benches(s, laps, made):
            group, shop, best, bench, d_ = sb["group"], sb["shop"], sb["best"], sb["bench"], sb["down"]
            each = {mid: math.degrees(math.acos(min(1.0, abs(float(np.dot(best, w["way"])))))) for mid, w in shop}
            laid = _laid_words(best, down, north)
            figures["shop"].append({"pieces": group, "laps": sorted(each), "down": [round(float(x), 4) for x in best], "laid": laid, "off_down_deg": {k_: round(v, 1) for k_, v in each.items()}})
            most = max(1, math.ceil(max(each.values())))
            reasons = {}
            for mid, _ in sorted(shop):
                reasons.setdefault(why[mid], []).append(mid)
            text = (f"{_names(group)}: cut and put together in the shop, travelling as one piece. Laid {laid}, {'its one lap drops' if len(each) == 1 else 'each of its laps drops'} in within {most} degree{'s' if most != 1 else ''} of straight down ("
                    + ", ".join(f"{mid} {v:.0f}" for mid, v in sorted(each.items())) + "). Where "
                    + "; ".join(f"{_names(mids)} {'is' if len(mids) == 1 else 'are'} made: {r}" for r, mids in reasons.items()) + ".")
            # the order of laying its timbers: each laid makes its laps in one motion; of the two ways up it may lie, the one fewer timbers come up into from below
            laid_now = None if sb["same_way_up"] else f"the other way up ({_laid_words(d_, down, north)}) for the order"
            line, no = _bench_words(group, bench, laid_now)
            figures["shop"][-1]["bench"] = {"order": bench["order"], "ok": bench["ok"], "tried": bench["tried"], "capped": bench["capped"], "down": [round(float(x), 4) for x in d_],
                                            "opposed": [{"piece": p_, "laps": m_, "with": o_} for p_, m_, o_ in bench["opposed"]],
                                            "steps": [{k: v for k, v in st.items() if k not in ("over_mm", "_motion")} | {"over_mm": None if st["over_mm"] == math.inf else round(st["over_mm"], 1)} for st in bench["steps"]]}
            if line:
                text = text + " " + line
            n = N_.note(CHECK, sorted(each), "fine", text, figures["shop"][-1], [])
            n.update({"measure": True, "waits_on": None, "kind": "laid_for_laps"})
            notes.append(n)
            if no:
                over = sorted({k for st in bench["steps"] if st["over_mm"] > 1e-9 for k in st["laps"]})
                n = N_.note(CHECK, [p_ for p_ in group] + over, "no", no, figures["shop"][-1]["bench"], [],
                            [{"do": "join", "words": f"Put one of {_names(over)} together on site, still cut in the shop (join ... --made=site), so its timbers travel apart"
                              + (f", or change which timber lies over which so that one of {_names(sorted({p_ for p_, _m, _o in bench['opposed']}))} lies against both the others on the same face." if bench["opposed"] else ".")}])
                n.update({"waits_on": "designer", "kind": "bench_order", "short": SHORT["bench_order"]})
                notes.append(n)
    # on site: as the order goes
    for k, st in enumerate(found.get("steps") or []):
        if st.get("taken_away"):
            continue
        by_piece = {}
        for j in st.get("joins_made") or []:
            if j.get("what") == "lap" and j.get("meeting") in laps and made[j["meeting"]] == "site":
                by_piece.setdefault(j["piece"], []).append(j["meeting"])
        for piece, mids in by_piece.items():
            ways = [(mid, motion(laps[mid][1], piece)) for mid in mids]
            for mid, v in ways:
                ang = plumb(v)
                said, towards = _arrives_words(piece, mid, v, down, north)
                figures["site"].append({"step": k + 1, "piece": piece, "lap": mid, "arrives": [round(float(x), 4) for x in v], "from_plumb_deg": round(ang, 1), "on_foot": piece in (st.get("feet") or []),
                                        "rises": ang > 95.0, "off_vertical_deg": round(min(ang, 180.0 - ang), 1), "towards": towards})  # from_plumb_deg 0 to 180 from straight down; the rest as a person pictures it
                if piece in (st.get("feet") or []) and ang > ARRIVE_MOST_DEG:
                    rises = (" A piece lowered onto its foot cannot rise into a lap: as the order puts it up, it cannot go in that way." if ang > 95.0 else "")
                    n = N_.note(CHECK, [piece, mid], "unknown", f"{said} while it lands on its foot (step {k + 1}).{rises} How a foot takes a piece coming in so far from plumb cannot be stated "
                                f"yet: a gap of this tool's own. Over {ARRIVE_MOST_DEG:g} degrees is asked about: this tool's own figure. {mid} is put together on site, cut in the shop: {why[mid]}.",
                                figures["site"][-1], [])
                    n.update({"waits_on": "tool", "kind": "arrives_sideways", "short": SHORT["arrives_sideways"]})  # check() tries making the lap in the shop, and where that cures it, offers it: the designer's then
                    notes.append(n)
            if len(ways) < 2:
                continue

            mo = P.one_motion(s, piece, [(mid, laps[mid][0]) for mid, _ in ways])  # pieces' one search: what is said here is what the records cut
            best = mo["motion"] if mo["motion"] is not None else ways[0][1]
            got = mo["play_m"]
            over = sorted(mid for mid, v in got.items() if v is None or v > mo["fit_m"][mid] + 1e-12)
            said = ", ".join(f"{mid} {'cannot be entered' if v is None or math.isinf(v) else f'{v * 1000.0:.1f} mm'}" for mid, v in sorted(got.items()))
            fig = {"step": k + 1, "piece": piece, "laps": sorted(got), "motion": [round(float(x), 4) for x in best], "from_plumb_deg": round(plumb(best), 1),
                   "play_mm": {mid: (None if v is None or math.isinf(v) else round(v * 1000.0, 1)) for mid, v in got.items()},
                   "alone_mm": {mid: (None if v is None else round(v * 1000.0, 1)) for mid, v in mo["alone_m"].items()}}
            if over:
                n = N_.note(CHECK, [piece] + sorted(got), "no", f"{piece} makes {_names(sorted(got))} at once (step {k + 1}), and no one motion meets them: "
                            f"the best leaves {said}, more than the fit at {', '.join(over)} ({_poor_mm_words()} mm, this tool's own figure, or the play its own way in leaves where that is more). "
                            "So no one motion is cut: each lap is cut for its own way in.", fig, [],
                            [{"do": "join", "words": f"Put one of {', '.join(sorted(got))} together in the shop, cut there too, so its timbers travel joined; or put {piece} up before the pieces it laps, so each lap is made on its own way in."}])
                n.update({"waits_on": "designer", "kind": "one_motion", "short": SHORT["one_motion"]})
            else:
                n = N_.note(CHECK, [piece] + sorted(got), "fine", f"{piece} makes {', '.join(sorted(got))} at once (step {k + 1}): one motion, {plumb(best):.0f} degrees from plumb, meets them. "
                            + P.together_words(sorted(got)[0], {"piece": piece, "laps": sorted(got), "with": sorted(e["line"] for mid in got for e in laps[mid][0]["joins"] if e["line"] != piece),
                                                                 "where": "site", "play_m": got, "alone_m": mo["alone_m"]}).strip(), fig, [])
                n.update({"measure": True, "waits_on": None, "kind": "one_motion"})
            notes.append(n)
    return notes, figures


WORK["shop_tried"] = 0  # laps tried made in the shop, the order worked out again for each, to cure a piece coming into one from the side: counted, as the rest


def _sideways_tried(s: Structure, book: Book, folder, most_mm, plants, way_notes: list) -> None:
    """For each piece that comes into a lap from the side while it lands on its foot (arrives_sideways), the lap made in the shop instead, tried: the order and the
    arrivals worked out again on a copy. Where that piece then makes no lap from the side and no other no or unknown comes, the move is offered (`join ... --made=shop`)
    and the note waits on the designer; otherwise a move of words only says what the trial found, and the note stays this tool's own gap. Changes the notes in place."""
    import copy

    from . import pieces as P

    side = [n for n in way_notes if n.get("kind") == "arrives_sideways" and len(n.get("about") or []) == 2]
    if not side:
        return
    before = {(n.get("kind"), tuple(n["about"])) for n in way_notes if n["says"] in ("no", "unknown")}
    meetings = {m.get("id"): m for m in s.meetings if isinstance(m, dict)}
    word = s.name if folder is None else _folder_words(folder)
    tried = {}
    for n in side:
        piece, mid = n["about"]
        m = meetings.get(mid)
        if m is None:
            continue
        if mid not in tried:
            WORK["shop_tried"] += 1
            s2 = copy.copy(s)
            s2.meetings = [dict(x, made="shop") if isinstance(x, dict) and x.get("id") == mid else x for x in s.meetings]
            try:
                f2 = order(s2, book, most_mm, plants)
                n2, _ = arrivals(s2, f2)
                after = {(x.get("kind"), tuple(x["about"])): x.get("short") or x.get("kind") for x in n2 if x["says"] in ("no", "unknown")}
                tried[mid] = ({k: v for k, v in after.items() if k not in before}, after, f2.get("never") or [], P.joined_piece(s2, mid))
            except Exception as error:  # noqa: BLE001 - a trial the tool cannot work out is said, never the whole order lost
                tried[mid] = f"{type(error).__name__}"
        r = tried[mid]
        others = sorted(e["line"] for e in m.get("joins") or [] if isinstance(e, dict))
        joined = " and ".join(others)
        if isinstance(r, tuple) and ("arrives_sideways", (piece, mid)) not in r[1] and not r[0] and not r[2]:
            ends = " ".join(f"{e['line']}@{float(e['at_m']):.4f}" for e in m["joins"])
            n["moves"] = [{"do": "join", "command": f"python -m bower.table join {word} {mid} {ends} --what=lap --made=shop",
                           "words": f"Put {mid} together in the shop as well as cut it there: "
                                    + (f"{r[3]['words']}." if r[3] else f"{joined} then travel joined.")
                                    + f" Tried: the order then lands no piece on its foot from the side into {mid}, and nothing new is asked."}]
            if r[3]:
                n["moves"][0]["piece_box_m"] = r[3]["box_m"]
            n["waits_on"] = "designer"
        else:
            found = ("this tool could not work out the order with it (" + r + ")" if isinstance(r, str) else
                     f"{piece} still comes into {mid} from the side" if ("arrives_sideways", (piece, mid)) in r[1] else
                     "then " + "; ".join(sorted({f"{v}: {', '.join(a)}" for (_, a), v in r[0].items()})) + ", would be asked" if r[0] else "a piece could then never be placed")
            n["moves"] = [{"do": "join", "words": f"Making {mid} in the shop was tried: {found}, so it is not offered. Nothing at the table states the order of putting up."}]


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
    lift_notes = lifted(s, found["steps"])  # each lifted piece's box and mass, as the travel check measures it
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
    first = next((st for st in found["steps"] if not st["taken_away"]), None)
    if first is not None:
        k_ = len(first.get("feet") or [])
        tail.append(f"The first to go up is the piece with the most to bear on (its feet, and joins to what is already up): {_names(first['pieces'])}, on {k_} foot." if k_ == 1 else
                    f"The first to go up is the piece with the most to bear on (its feet, and joins to what is already up): {_names(first['pieces'])}, on {k_} feet.")
    apart = _apart(s)
    if apart:
        tail.append(apart)
    taken = sorted(found.get("taken_shop") or [], key=lambda x: [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", str(x))])
    if taken:
        kinds = {m.get("what") for m in s.meetings if isinstance(m, dict) and m.get("id") in set(taken)}
        word = ("lap" if kinds == {"lap"} else "meeting") + ("s" if len(taken) > 1 else "")
        tail.append(f"The {word} {_names(taken)} {'are' if len(taken) > 1 else 'is'} taken as made in the shop, since {'none states' if len(taken) > 1 else 'it does not state'} where {'it is' if len(taken) == 1 else 'they are'} made "
                    f"and {'each joins' if len(taken) > 1 else 'it joins'} two timbers of one travel piece: what travels as one piece goes up as one lift. Stated made on site (join ... --made=site), each timber would be lifted by itself; that order is not worked out here.")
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

    def piece_of(line: str, case: str) -> str:  # a propped lift is named as the piece it is
        ps = ends[case][line].get("pieces") or [line]
        return line if len(ps) == 1 else f"the piece of {_names(ps)}"

    def why(line: str, case: str) -> str:
        e = ends[case][line]
        if e["moves_mm"] is not None:  # it would stand, but move more than the book allows
            return f"since without it {piece_of(line, case)} moves {_mm(e['moves_mm'])}, more than the book's {most_mm:g} mm"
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
        who = piece_of(line, cases[0])
        lead = f"{who[0].upper() + who[1:]} stays propped to the end {where}, {why(line, cases[0])}."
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
    way_notes, way_figures = arrivals(s, found)  # how each lap is made: in the shop, laid; on site, how each piece arrives
    _sideways_tried(s, book, folder, most_mm, plants, way_notes)
    notes[0]["figures"] = dict(notes[0].get("figures") or {}, laps=way_figures)
    counted = {x for case in FEET for x in ends[case]} | set(found["never"])
    for n in way_notes:
        if n.get("measure"):  # how a piece lies in the shop, or one motion that meets a lift's laps: said among the order's lines, judging nothing
            notes[0]["more"] = list(notes[0].get("more") or []) + [n["text"]]
            continue
        notes.append(n)
        piece = n["about"][0] if n["about"] else None
        if n["says"] in ("no", "unknown") and piece in by_id and piece not in counted:
            tally[n["says"]] += 1
            counted.add(piece)
    notes += lift_notes  # what the travel book lacks to say what lifts each piece: about no one piece, so counted in no line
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
        if S is None or S.MISSING is not None:
            print(f"The order needs numpy and scipy, and the Python that ran it lacks one: {STANDING_MISSING if S is None else S.MISSING}", file=sys.stderr)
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
