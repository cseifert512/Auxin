"""Reach for care: can a gardener get to everything on a structure that has to be tended, and from what?

A trained tree is tended for decades. Every tie is let out as the stem thickens, every join is
looked at, the leader is tied on or cut at its tip, a climber is tied to its cable. This is the
building side of that: where each of those places is, how high above the ground under it, and
what a person would have to stand on to get to it. How often each is tended is the plant side's
to say: this holds no plant figure.

`tended(s)` lists the places, each:

    id        the place's own name: <member>.foot, <member>.tie<n>, <member>.tip, the bond's id,
              <cable>.end1 and <cable>.end2
    what      tie | bond | tip | foot_of_stem | cable_fixing
    of        the member, bond or cable it belongs to
    at        [x, y, z], metres
    height_m  above the ground under it (`site.ground`, flat at one level today)
    over      the bed or place it stands directly above, seen from above, or None
    along_m   for a member's own places, how far along the member it is from where it starts

How each is found, from structure.py's own working (`_stem`, the function `stem_points` samples,
`cable_points`, `bond_ends`), at the stem's centre at its stock's thickness:

    foot_of_stem  where a member that comes from its bed (`after` null) starts. A member that
                  grows on from another has no foot of its own
    tie           every `tie_every_m` along the member from where it starts: the first one
                  `tie_every_m` along it, the last the last whole step short of its tip. A tie
                  that would fall on the tip (within a millimetre) is the tip's. A member with
                  no `tie_every_m` has no ties, and its note says so
    tip           where the member's run ends
    bond          halfway between the bond's two ends (`bond_ends`)
    cable_fixing  each end of a cable some plant climbs (`climbs`). A cable is said to be fixed
                  to its timber, but the structure does not say where along its run it is held
                  between its ends (the standoffs of bower/lines.py are not carried into a
                  structure), so only its two ends are places here

`check(s, book)` answers in the form every check speaks (bower/notes.py), from the four figures
of book/care.json (`reach.ground_m`, `reach.steps_m`, `reach.tower_or_lift_m`,
`reach.planned_limit_m`):

    from the ground          fine
    from steps               costs
    from a tower or a lift   costs, said as the heavier thing it is
    between the tower or lift figure and the planned limit, where the limit is set higher:
                             unknown (nothing says how it would be reached)
    beyond the planned limit no
    no book, a figure missing, or figures out of order: unknown

Pure Python (no bpy).

    python -m bower.reach <structure folder>      says where every tended place is and what reaching it takes
"""
from __future__ import annotations

import math
import shlex
import sys
from pathlib import Path

from . import meetings
from . import notes as N
from . import structure
from .book import Book, BookError, read as read_book
from .structure import Structure, StructureError

CHECK = "care.reach"
ASKS = "Can a gardener get to everything that has to be tended, and from what?"
BOOK_FILE = Path(__file__).resolve().parents[1] / "book" / "care.json"
FIGURES = ("reach.ground_m", "reach.steps_m", "reach.tower_or_lift_m", "reach.planned_limit_m")
BANDS = ("ground", "steps", "tower", "between", "beyond", "unknown")  # in order of height, then the band where nothing can be said
SAYS = {"ground": "fine", "steps": "costs", "tower": "costs", "between": "unknown", "beyond": "no", "unknown": "unknown"}
FROM = {
    "ground": "from the ground",
    "steps": "from steps or a low platform",
    "tower": "only from a tower put up or a lift brought in",
    "between": "higher than a tower or a lift is taken to reach, with nothing said of how",
    "beyond": "out of reach of anything planned for",
    "unknown": "from what is not known",
}
SHORT = {"ground": "from the ground", "steps": "from steps", "tower": "from a tower or a lift", "between": "with nothing said of how", "beyond": "out of reach", "unknown": "not known"}
WHAT = {"tie": "a tie", "bond": "a join", "tip": "its tip", "foot_of_stem": "the foot of the stem", "cable_fixing": "a cable's fixing"}
STEP_M = 0.1  # how far apart a member is painted
SAMPLE_M = 0.05  # how finely two stems are followed when a lower place to join them is looked for; and the shortest run a lower end is offered for
GAP_M = 0.25  # when a lower end to a member's run is looked for, its height is followed at least this finely between its places
ON_TIP_M = 1e-3  # a tie this close to the tip is the tip's
MEET_M = 0.005  # two stems this much further apart than where their bond has them still meet, for a lower place to join them


def book_of_care(path=None) -> Book | None:
    """The book of care figures (book/care.json, or the one at `path`), or None where there is none. One that is there and faulty is refused, in words."""
    path = BOOK_FILE if path is None else Path(path)
    return read_book(path) if path.exists() else None


# --- where the places are -------------------------------------------------------------------


def _ground(s: Structure) -> float:
    ground = s.site.get("ground", {}) if isinstance(s.site, dict) else {}
    level = ground.get("level_m") if isinstance(ground, dict) else None
    return float(level) if isinstance(level, (int, float)) and not isinstance(level, bool) else 0.0


def _over(s: Structure, p) -> str | None:
    """The bed or place a point stands directly above, seen from above: a bed by its radius, a place by its solids' rings."""
    for bed in s.beds:
        at, r = bed.get("at_m") if isinstance(bed, dict) else None, bed.get("radius_m") if isinstance(bed, dict) else None
        if isinstance(at, (list, tuple)) and len(at) >= 2 and isinstance(r, (int, float)) and math.hypot(p[0] - at[0], p[1] - at[1]) <= r:
            return bed.get("id")
    for place in s.places:
        for solid in place.get("solids", []) if isinstance(place, dict) else []:
            if isinstance(solid, dict) and solid.get("type") == "ring" and isinstance(solid.get("centre_m"), (list, tuple)):
                d = math.hypot(p[0] - solid["centre_m"][0], p[1] - solid["centre_m"][1])
                if solid.get("inner_m", 0.0) <= d <= solid.get("outer_m", -1.0):
                    return place.get("id")
    return None


WORK = {"places": 0}  # places measured in this process, each once a look: read by the tests, which count work, never time


def _place(s: Structure, level: float, pid: str, what: str, of: str, p, along: float | None = None) -> dict:
    WORK["places"] += 1
    out = {"id": pid, "what": what, "of": of, "at": [round(c, 4) + 0.0 for c in p], "height_m": round(p[2] - level, 4) + 0.0, "over": _over(s, p)}
    if along is not None:
        out["along_m"] = round(along, 4) + 0.0
    return out


def _members(s: Structure) -> dict:
    return {m["id"]: m for m in s.living_members if isinstance(m, dict) and isinstance(m.get("id"), str)}


def _member_places(s: Structure, member: dict, level: float) -> list:
    """A member's own places, in the order it grows: its foot (where it has one), its ties, its tip. Refused (StructureError) where its run does not hold together."""
    at, run = structure._stem(s, member)
    d = structure.stock_diameter_mm(s, member) or 0.0
    mid, out = member["id"], []
    if member.get("after") is None:
        out.append(_place(s, level, f"{mid}.foot", "foot_of_stem", mid, at(0.0, d)[0], 0.0))
    every = member.get("tie_every_m")
    if isinstance(every, (int, float)) and not isinstance(every, bool) and every > 0:
        k = 1
        while k * every < run - ON_TIP_M:
            out.append(_place(s, level, f"{mid}.tie{k}", "tie", mid, at(k * every, d)[0], k * every))
            k += 1
    out.append(_place(s, level, f"{mid}.tip", "tip", mid, at(run, d)[0], run))
    return out


def _bond_place(s: Structure, bond: dict, level: float) -> dict:
    ends = structure.bond_ends(s, bond)
    middle = tuple((a + b) / 2.0 for a, b in zip(ends[0]["point"], ends[1]["point"]))
    return _place(s, level, bond["id"], "bond", bond["id"], middle)


def _climbed(s: Structure) -> list:
    """The cables some plant climbs, in the order the structure lists them."""
    named = {c for p in s.plants if isinstance(p, dict) for c in (p.get("climbs") or []) if isinstance(c, str)}
    return [c for c in s.cables if isinstance(c, dict) and c.get("id") in named]


def _gathered(s: Structure) -> tuple[list, list]:
    """Every tended place, and what could not be placed (thing id, why)."""
    level, places, skipped = _ground(s), [], []
    for member in _members(s).values():
        try:
            places += _member_places(s, member, level)
        except StructureError as error:
            skipped.append((member["id"], str(error)))
    for bond in s.bonds:
        if not isinstance(bond, dict) or not isinstance(bond.get("id"), str):
            continue
        try:
            places.append(_bond_place(s, bond, level))
        except StructureError as error:
            skipped.append((bond["id"], str(error)))
    for cable in _climbed(s):
        try:
            points = structure.cable_points(s, cable)
        except StructureError as error:
            skipped.append((cable["id"], str(error)))
            continue
        places += [_place(s, level, f"{cable['id']}.end{n}", "cable_fixing", cable["id"], p) for n, p in ((1, points[0]), (2, points[-1]))]
    return places, skipped


def tended(s: Structure) -> list[dict]:
    """Every place somebody has to get to, to tend what grows on the structure. A member, bond or cable whose place does not hold together is left out (the check says so)."""
    return _gathered(s)[0]


# --- what reaching them takes -------------------------------------------------------------------


def _figures(book: Book | None) -> tuple[dict | None, str]:
    """The four figures by id, or None and why they cannot be leaned on."""
    if book is None:
        return None, "There is no book of care figures (bower-blender/book/care.json), so nothing can say how high a gardener reaches from the ground, from steps, or from a tower or a lift."
    missing = [f for f in FIGURES if f not in book]
    if missing:
        return None, f"The book of care figures has no {', no '.join(missing)}, so nothing can say what reaching each place takes."
    figs = {f: book.get(f) for f in FIGURES}
    values = [figs[f].value for f in FIGURES[:3]]
    if not (0 < values[0] <= values[1] <= values[2]) or figs["reach.planned_limit_m"].value <= 0:
        return None, "The book's reach figures are out of order (each is to be no lower than the one before, from the ground up), so nothing can say what reaching each place takes."
    return figs, ""


def _heights_used(figs: dict) -> list:
    """The heights the bands are drawn at, each with its status in the book, as short sentences."""
    said = lambda f: f"{figs[f].value:g} m ({figs[f].status})"  # noqa: E731
    out = [f"The heights used, from the book of care: by hand from the ground up to {said('reach.ground_m')}; from steps up to {said('reach.steps_m')}; "
           f"from a tower or a lift up to {said('reach.tower_or_lift_m')}; beyond reach above {said('reach.planned_limit_m')}."]
    guesses = [f for f in FIGURES if figs[f].status == "guess"]
    if guesses:
        out.append(f"{'All four are' if len(guesses) == len(FIGURES) else f'{len(guesses)} of them are'} guesses: this tool's stand-ins, not read from a source, so a place's band can move when they are.")
    return out


def band(height: float, figs: dict | None) -> str:
    """Which band a height above the ground is in, by the book's figures (or unknown where there are none)."""
    if figs is None:
        return "unknown"
    ground, steps, tower, limit = (figs[f].value for f in FIGURES)
    if height > limit:
        return "beyond"
    if height <= ground:
        return "ground"
    if height <= steps:
        return "steps"
    if height <= tower:
        return "tower"
    return "between"


def _tally(places: list) -> dict:
    out = {b: 0 for b in BANDS}
    for p in places:
        out[p["band"]] += 1
    return {b: n for b, n in out.items() if n}


def _counted(tally: dict) -> str:
    return ", ".join(f"{n} {SHORT[b]}" for b, n in tally.items())


def _said(p: dict) -> str:
    over = f", over {p['over']}" if p.get("over") else ""
    along = f", {p['along_m']:.2f} m along {p['of']} from its start" if "along_m" in p else ""
    return f"{p['id']} ({WHAT[p['what']]}{along}): {p['height_m']:.2f} m up{over}, {FROM[p['band']]}."


def _whole_run(s: Structure, member: dict) -> float | None:
    """How long what a member follows is, for working out a new end to its run along it."""
    along = member.get("along")
    line = next((m for m in s.lines if m.id == along), None)
    if line is not None:
        return structure.as_filed(line).path.length
    cable = next((c for c in s.cables if isinstance(c, dict) and c.get("id") == along), None)
    return structure.cable_length(s, cable) if cable is not None else None


def _and_m(own: list) -> str:
    return " and ".join(f"{p['height_m']:.2f} m" for p in own)


def _fmt(x) -> str:
    return "" if x is None else f"{x:g}"


def _lower_end(s: Structure, folder: str, member: dict, figs: dict, figure_id: str, places: list, bonds_on: dict) -> dict | None:
    """A move that ends a member's run where it is last within one reach figure, from its start: the train command, every field given again."""
    try:
        at, run = structure._stem(s, member)
    except StructureError:
        return None
    level, top = _ground(s), figs[figure_id].value
    d = structure.stock_diameter_mm(s, member) or 0.0

    def high(a: float) -> float:
        return at(a, d)[0][2] - level

    # its own places are already worked out: fill any gap wider than GAP_M between them, then find the first that is too high and close in on where it crosses
    known = sorted({(p["along_m"], p["height_m"]) for p in places if "along_m" in p})
    if not known or known[0][0] > 1e-9:
        known.insert(0, (0.0, high(0.0)))
    marks = [known[0]]
    for a, h in known[1:]:
        gaps = math.ceil((a - marks[-1][0]) / GAP_M - 1e-9)
        base = marks[-1][0]
        marks += [(base + (a - base) * k / gaps, high(base + (a - base) * k / gaps)) for k in range(1, gaps)]
        marks.append((a, h))
    over = next((i for i, (_, h) in enumerate(marks) if h > top + 1e-9), None)
    if over is None or over == 0:
        return None
    low, up = marks[over - 1][0], marks[over][0]
    while up - low > 1e-4:
        mid = (low + up) / 2.0
        low, up = (mid, up) if high(mid) <= top + 1e-9 else (low, mid)
    last = round(low, 3)
    if high(last) > top + 1e-9:
        last = round(last - 0.001, 3)
    if last <= SAMPLE_M or last >= run - ON_TIP_M:
        return None
    length = _whole_run(s, member)
    if length is None:
        return None
    start, end = structure.run_ends(member, length)
    to_m = round(start + (1.0 if end >= start else -1.0) * last, 3)
    counts = member.get("counts")
    fields = {"from": _fmt(member.get("from_m")), "to": f"{to_m:g}", "side": member.get("side") or "", "gap": _fmt(member.get("gap_m")), "after": member.get("after") or "", "tie": _fmt(member.get("tie_every_m"))}
    command = f"python -m bower.table train {folder} {member['id']} {member['plant']} {member['along']} " + " ".join(f"--{k}={v}" for k, v in fields.items() if v != "")
    if isinstance(counts, dict) and counts.get("diameter_mm") is not None:
        command += f" --counts={counts['diameter_mm']:g}@{counts.get('by')}"
    cut = [p for p in places if p.get("along_m", 0.0) > last + 1e-9 and p["what"] == "tie"]
    off = sorted(bid for bid, at in bonds_on.items() if at > last + 1e-9)
    reach = "the ground" if figure_id == "reach.ground_m" else "steps"
    words = (f"End {member['id']}'s run {last:.2f} m along it from its start (to_m {to_m:g}, along {member['along']} measured from {member['along']}'s start), the last point within reach {'from ' + reach} ({top:g} m, {figs[figure_id].status}): "
             f"{len(cut)} of its ties and its present tip go, and its tip is then tended {FROM['ground' if figure_id == 'reach.ground_m' else 'steps']}.")
    if off:
        words += f" {', '.join(off)} would then be off the stem, and the move is refused until {'it is' if len(off) == 1 else 'they are'} moved or taken away."
    if isinstance(counts, dict):
        words += " Its counts is given again as a target given at the table."
    return {"do": "train", "living": member["id"], "to_m": to_m, "at": [round(c, 4) + 0.0 for c in at(last, d)[0]], "command": command, "words": words}


def _lower_bond(s: Structure, folder: str, bond: dict, figs: dict, here: dict) -> dict | None:
    """A move that puts a bond between two stems lower, where they still meet, by the bond command; or None where they meet nowhere lower that is easier to reach."""
    joins = bond.get("joins") or []
    if len(joins) != 2 or not all("living" in j for j in joins):
        return None
    members = _members(s)
    level = _ground(s)
    try:
        ends = structure.bond_ends(s, bond)
        runs = [structure.stem_points(s, members[j["living"]], spacing=SAMPLE_M) for j in joins]
    except (StructureError, KeyError):
        return None
    radii = [(end.get("diameter_mm") or 0.0) / 2000.0 for end in ends]
    meets_at = max(math.dist(ends[0]["point"], ends[1]["point"]) - sum(radii), 0.0) + MEET_M
    best = None
    for a, p, _ in runs[0]:
        for b, q, _ in runs[1]:
            if math.dist(p, q) - sum(radii) <= meets_at:
                h = (p[2] + q[2]) / 2.0 - level
                if best is None or h < best[0]:
                    best = (h, a, b, [round((x + y) / 2.0, 4) + 0.0 for x, y in zip(p, q)])
    if best is None or band(best[0], figs) == here["band"] or best[0] >= here["height_m"]:
        return None
    h, a, b, middle = best
    plan = ",".join(f"{step.get('state')}@{step.get('by')}" for step in bond.get("plan", []) if isinstance(step, dict))
    test = next((step.get("test", {}).get("what") for step in bond.get("plan", []) if isinstance(step, dict) and step.get("state") == "tested"), None)
    command = (f"python -m bower.table bond {folder} {bond['id']} {joins[0]['living']}@{a:.4f} {joins[1]['living']}@{b:.4f} "
               f"--how={bond.get('how')} --held={bond.get('held_by')} --bark={bond.get('bark')} --plan={plan}" + (f" --test={shlex.quote(test)}" if test else ""))
    words = f"Move the join down to where the two stems still meet, {a:.3f} m along {joins[0]['living']} and {b:.3f} m along {joins[1]['living']}, {h:.2f} m up: tended {FROM[band(h, figs)]}. Method and plan are given again as they are."
    return {"do": "bond", "bond": bond["id"], "at": middle, "joins": [{"living": joins[0]["living"], "at_m": round(a, 4)}, {"living": joins[1]["living"], "at_m": round(b, 4)}], "command": command, "words": words}


_TRYING = []  # set while a lower fixing is being tried, so that the trial's own look looks for none
FIX_STEP_M = 0.02  # how finely a cable's end is moved along its timber when a lower place for its fixing is looked for; the place is then closed in on to a millimetre. A choice of this tool


def _fixing_height(s: Structure, cable: dict, k: int) -> float:
    """How high above the ground one end of a cable is fixed (0 its first end, 1 its last), as the reach check measures it."""
    points = structure.cable_points(s, cable)
    return (points[0] if k == 0 else points[-1])[2] - _ground(s)


def _with_cable(s: Structure, cable: dict) -> Structure:
    """The structure with one cable changed, and its copies with it as the table's restring carries them."""
    from dataclasses import replace

    from . import table as T  # the table's own rule for a cable's copies; imported here, since the table imports this module

    try:
        made, _ = T._with_copies(s, cable)
    except Exception:  # noqa: BLE001 - copies that cannot be carried: the cable alone, and the trial says what it finds
        made = {cable["id"]: cable}
    return replace(s, cables=[made.get(c.get("id"), c) if isinstance(c, dict) else c for c in s.cables])


LEAST_CABLE_WORDS = ("No book (care, details) and no note of the plants' gives the least length of cable a plant can use, so this does not judge whether what is left is enough; "
                     "the other answers are to take the cable away (unstring, which takes it from every route on it too) or to tend it as it is, and the care book plans no way of tending above its {limit:g} m limit.")


def _climb_m(s: Structure, cable_id: str) -> float | None:
    """How long a cable is along itself, from its own start, as the table measures a climb (table._climb_length): the one measure a plant's stop is set against."""
    from . import table as T  # imported here, since the table imports this module

    return T._climb_length(s, cable_id)


def _on_the_cable(s: Structure, trial: Structure, cable: dict, k: int, folder: str, limit: float) -> tuple[list, list]:
    """What changing a cable's length does to the plants led up it and to the wants of cover that name it, read from the structure (never judged): sentences, and the table
    commands to make before the restring so that no route is left stopping past the cable's end (a stop set again to the cable's new end, or kept where it is in space when its
    start moves). The plant command gives each plant's taxon, bed and climbs again; the table keeps what is not given."""
    cid = cable["id"]
    was, now = _climb_m(s, cid), _climb_m(trial, cid)
    if was is None or now is None:
        return [], []
    said, commands = [], []
    climbing = [p for p in s.plants if isinstance(p, dict) and cid in (p.get("climbs") or [])]
    span = cable.get("kind") == "span"
    for p in climbing:
        climbs = [str(c) for c in p["climbs"]]
        if climbs[-1] != cid:
            nxt = climbs[climbs.index(cid) + 1]
            said.append(f"{p['id']} climbs {cid} on its way to {nxt}: {now:.2f} m of {cid} is left to it, of {was:.2f} m; the plants' check says whether it still gets across.")
            continue
        stop = p.get("stop_m")
        if not isinstance(stop, (int, float)):
            said.append(f"{p['id']}'s route ends on {cid}, climbing it to its end: {now:.2f} m of cable after this, of {was:.2f} m.")
            continue
        moves_start = k == 0 and not span
        new_stop = stop - (was - now) if moves_start else stop  # a stop is measured from the cable's own start: where the start moves, the same place is that much nearer it
        plant = f"python -m bower.table plant {folder} {p['id']} {p.get('taxon')} {p.get('bed')} {','.join(climbs)}"
        if 0.0 <= new_stop <= now + 1e-6:
            if moves_start and abs(new_stop - stop) > 0.005:
                commands.append(f"{plant} --stop={round(new_stop, 2):g}")
                said.append(f"{p['id']}'s route is told to stop {stop:.2f} m along {cid}, from {cid}'s start; the start moves, so the stop is set again to {round(new_stop, 2):.2f} m from the new start, the same place on the timber.")
            else:
                said.append(f"{p['id']}'s route stops {stop:.2f} m along {cid}, from {cid}'s start: still on the cable, {now - stop:.2f} m short of its new end.")
        elif new_stop > now and not span:
            to = math.floor(now * 1000.0) / 1000.0
            commands.append(f"{plant} --stop={to:g}")
            said.append(f"{p['id']}'s route is told to stop {stop:.2f} m along {cid}, from {cid}'s start, past the cable's new end ({now:.2f} m long): the stop is set to {to:.3f} m, its new end, as the first move of this offer.")
        else:
            where = "past the cable's end" if new_stop > now else "before the cable's new start"
            said.append(f"{p['id']}'s route is told to stop {stop:.2f} m along {cid}, from {cid}'s start: after this the stop is {where}; set it again (plant {p['id']} ... --stop=<m>).")
    for w in s.wants if isinstance(getattr(s, "wants", None), list) else []:
        if not isinstance(w, dict) or w.get("what") != "cover" or w.get("of") != cid or not isinstance(w.get("least"), (int, float)):
            continue
        by = f" by {w['by']}" if w.get("by") else ""
        if w.get("as") == "share":
            said.append(f"{w.get('id')} asks {w['least'] * 100:.0f}% of {cid}'s length covered{by}: {w['least'] * was:.2f} m of {was:.2f} m now, {w['least'] * now:.2f} m of {now:.2f} m after.")
        else:
            said.append(f"{w.get('id')} asks {w['least']:.2f} m of {cid} covered{by}; {now:.2f} m of cable would be left{', less than it asks' if now < w['least'] - 1e-9 else ''}.")
    if climbing and now < was - 1e-9:
        said.append(LEAST_CABLE_WORDS.format(limit=limit))
    return said, commands


def _lower_fixing(s: Structure, folder: str, cable: dict, figs: dict, book: Book | None) -> dict | None:
    """A move that fixes a cable's end lower, within the planned limit: its end moved along its own timber to the nearest place where it is low enough (an along cable's
    from or to, a span's end on its line), the restring command, tried on a copy of the structure with the reach check and the table's own rules. None where no place is found."""
    limit = figs["reach.planned_limit_m"].value
    span = cable.get("kind") == "span"
    try:
        heights = [_fixing_height(s, cable, k) for k in (0, 1)]
    except StructureError:
        return None
    lines = {m.id: m for m in s.lines}
    was_faults = set(meetings.fault_keys(s))  # the table's own faults by identity (kind, about), never by words
    out = []
    for k in (0, 1):
        if heights[k] <= limit + 1e-9:
            continue
        if span:
            end = cable["ends"][k]
            line = lines.get(end["line"])
            if line is None:
                continue
            here, length = float(end["at_m"]), structure.as_filed(line).path.length
            ways = [(here, 1.0), (here, -1.0)]
            lo_bound, hi_bound = 0.0, length
        else:
            here = float(cable["from_m"] if k == 0 else cable["to_m"])
            other = float(cable["to_m"] if k == 0 else cable["from_m"])
            ways = [(here, 1.0 if other > here else -1.0)]  # an along cable's end moves only towards its other end: it is shortened, never to less than SAMPLE_M
            lo_bound, hi_bound = (here, other - SAMPLE_M) if other > here else (other + SAMPLE_M, here)

        def at(a, k=k):
            if span:
                ends = [dict(e) for e in cable["ends"]]
                ends[k] = {**ends[k], "at_m": round(a, 4)}
                return {**cable, "ends": ends}
            return {**cable, ("from_m" if k == 0 else "to_m"): round(a, 3)}

        def high(a, k=k):
            try:
                return _fixing_height(s, at(a), k)
            except StructureError:
                return math.inf

        best = None
        for start, sign in ways:
            prev, a = start, start + sign * FIX_STEP_M
            while lo_bound - 1e-9 <= a <= hi_bound + 1e-9:
                if high(a) <= limit:
                    low_ok, up_bad = a, prev  # closed in on: the least move that is low enough
                    while abs(low_ok - up_bad) > 1e-3:
                        mid = (low_ok + up_bad) / 2.0
                        low_ok, up_bad = (mid, up_bad) if high(mid) <= limit else (low_ok, mid)
                    found = round(low_ok, 3)
                    if high(found) > limit:
                        found = round(found + sign * 0.001, 3)
                    if best is None or abs(found - start) < abs(best - start):
                        best = found
                    break
                prev, a = a, a + sign * FIX_STEP_M
        if best is None:
            continue
        new = at(best)
        trial = _with_cable(s, new)
        harm = meetings.new_faults(was_faults, trial)
        _TRYING.append(True)  # the trial's own look offers nothing again
        try:
            after = [n for n in check(trial, book, folder)[1] if n["about"] == [cable["id"]]]
        except Exception as e:  # noqa: BLE001 - the trial itself fails: not offered
            harm.append(f"the reach check cannot read it then ({e})")
            after = []
        finally:
            _TRYING.pop()
        still = heights[1 - k] > limit + 1e-9  # its other end is out of reach too: this move brings down one end, and says so
        if span and not harm:  # a span moved can run into a timber: the room check's spans, before and after
            from . import room

            def span_nos(x):
                kind_word = meetings.kind_word  # by identity (check, kind, about sorted): a span that runs into something else than before is a new no
                return {(n["check"], n.get("kind") or kind_word(n), tuple(sorted(map(str, n["about"])))) for n in room.check(x, folder, tried=False, cures=False)[1]
                        if n["check"] == room.SPANS and n["says"] == "no" and cable["id"] in n["about"]}
            if span_nos(trial) - span_nos(s):
                harm.append(f"{cable['id']} would then run through a timber or a stem")
        if harm or (any(n["says"] == "no" for n in after) and not still):
            continue
        new_h = high(best)
        band_after = band(new_h, figs)
        moved = abs(best - here)
        if span:
            line_id = cable["ends"][k]["line"]
            command = f"python -m bower.table restring {folder} {cable['id']} --{'from' if k == 0 else 'to'}={line_id}@{best:.4f}"
            how = f"Move {cable['id']}'s {'start' if k == 0 else 'end'} along the timber {line_id}, from {here:.2f} m to {best:.2f} m measured from {line_id}'s start"
        else:
            command = f"python -m bower.table restring {folder} {cable['id']} --{'from' if k == 0 else 'to'}={best:g}"
            how = (f"Shorten {cable['id']} at its {'start' if k == 0 else 'end'}: from {here:.2f} m to {best:.2f} m along the timber {cable['line']}, measured from {cable['line']}'s start "
                   f"({moved * 1000:.0f} mm)")
        was_m, now_m = _climb_m(s, cable["id"]), _climb_m(trial, cable["id"])
        left = "" if was_m is None or now_m is None or abs(was_m - now_m) < 0.005 else f", leaving {now_m:.2f} m of cable {cable['id']}, of its {was_m:.2f} m, for the plants to climb"
        copies = sorted(c.get("id") for c in trial.cables if isinstance(c, dict) and c not in s.cables and c.get("id") != cable["id"])
        plants_said, first = _on_the_cable(s, trial, cable, k, folder, limit)
        commands = first + [command]
        two = f"{len(commands)} moves, made as one change: {"the plants' stops" if len(first) > 1 else "the plant's stop"} first, then the cable. " if first else ""
        words = (f"{two}{how}: its fixing there is {new_h:.2f} m up, within the {limit:g} m planned limit ({figs['reach.planned_limit_m'].status}), "
                 f"{SHORT[band_after]}{', its copies ' + ', '.join(copies) + ' with it' if copies else ''}{left}.{' Its other end is still out of reach: bring that down too.' if still else ''}"
                 f"{''.join(' ' + x for x in plants_said)} Tried with this check and the table's own rules. {' then '.join(commands)}")
        move = {"_moved": moved, "do": "restring", "cable": cable["id"], ("from" if k == 0 else "to") + ("_end" if span else "_m"): ({"line": cable["ends"][k]["line"], "at_m": best} if span else best),
                "height_m": round(new_h, 3), "command": commands[0], "words": words}
        if first:
            move["commands"] = commands
        out.append(move)
    if not out:
        return None
    best = min(out, key=lambda mv: mv["_moved"])
    best.pop("_moved")
    return best


def _paint(run: float, marks: list) -> dict:
    """A member painted along its length: at each step, the answer of its nearest tended place."""
    count = max(1, math.ceil(run / STEP_M * (1 - 1e-6)))
    letters = []
    for j in range(count + 1):
        a = run * j / count
        _, b = min(marks, key=lambda m: abs(m[0] - a))
        letters.append(N.LETTER[SAYS[b]])
    return {"step_m": round(run / count, 5), "says": "".join(letters)}


NOT_LOOKED_AT = [
    "Whether there is ground to stand on under each place, or room beside the structure for steps, a tower or a lift, is not looked at.",
    "Whether anything is in the way between a person and a place (a timber, a bed, another stem, the leaves) is not looked at.",
    "The ground is taken to be flat at one level (site.ground); slopes are not looked at, and nor is the floor of a place a person might stand on: every height is above the ground.",
    "How often each place is tended, and what the plants need there, is the plant side's to say and is not looked at: every place counts once.",
    "A cable is fixed to its timber along its run, but the structure says where only at its two ends, so only those are counted; the climber tied in all along the cable is not.",
    "Each place is the stem's centre at its stock's thickness; as the stem thickens it moves out from its face by a few centimetres, which is not counted.",
]


def _first_and_last(s: Structure, places: list, members: dict):
    """How many places there are to tend in the first year and in the last, and the lines whose ties are not there, where the two counts differ; else None.
    A tie is on the timber its stem is trained along, and is not a place to tend in a year that timber is not there."""
    if not s.line_phases:
        return None
    years = structure.phase_years(s)
    if len(years) < 2:
        return None
    lines = {x.id for x in s.lines}
    out = []
    for phase in (min(years, key=years.get), max(years, key=years.get)):
        n, gone = 0, set()
        for p in places:
            along = members.get(p["of"], {}).get("along") if p["what"] == "tie" else None
            if along in lines:
                try:
                    there = structure.present(s, along, phase)
                except (KeyError, TypeError, AttributeError):  # its phases name no phase: the structure's fault to tell
                    there = True
                if not there:
                    gone.add(along)
                    continue
            n += 1
        out.append((years[phase], n, sorted(gone)))
    return out if out[0][1] != out[1][1] else None


@meetings.kinded
def check(s: Structure, book: Book | None, folder=None) -> tuple[list, list, dict]:
    """Every tended place and what reaching it takes: the check run, its notes, and paint along each living member.

    `folder` is the working folder as it is to be named in a move's command (the structure's name where none is given).
    """
    folder = s.name if folder is None else str(folder)
    places, skipped = _gathered(s)
    figs, why = _figures(book)
    rests = [figs[f] for f in FIGURES] if figs else []
    for p in places:
        p["band"] = band(p["height_m"], figs)
        p["says"] = SAYS[p["band"]]
    members = _members(s)
    if not places and not skipped:
        return [], [], {}
    notes, paint = [], {}
    by_member = {}
    for p in places:
        if p["what"] in ("tie", "tip", "foot_of_stem"):
            by_member.setdefault(p["of"], []).append(p)
    bond_places = {p["of"]: p for p in places if p["what"] == "bond"}
    bonds_on = {}  # member -> {bond: at_m along it}
    for bond in s.bonds:
        if isinstance(bond, dict) and bond.get("id") in bond_places:
            for j in bond.get("joins") or []:
                if "living" in j:
                    bonds_on.setdefault(j["living"], {})[bond["id"]] = j["at_m"]

    for thing, error in skipped:
        notes.append(N.note(CHECK, thing, "unknown", "Where it is does not hold together, so nothing can be said of reaching it.", {"why": error}))

    for mid, own in by_member.items():
        member = members[mid]
        tally = _tally(own)
        says = N.worst(p["says"] for p in own)
        top = max(own, key=lambda p: p["height_m"])
        no_ties = "" if any(p["what"] == "tie" for p in own) else " Nothing says how far apart it is tied (tie_every_m), so no ties are counted."
        if figs is None:
            text = f"{len(own)} places to tend, the highest {WHAT[top['what']]} at {top['height_m']:.2f} m; what reaching them takes is not known.{no_ties}"
        else:
            text = f"{len(own)} places to tend: {_counted(tally)}. The highest is {WHAT[top['what']]}, {top['height_m']:.2f} m up, {SHORT[top['band']]}.{no_ties}"
        moves = []
        if figs is not None and says != "fine":
            for figure_id in ("reach.ground_m", "reach.steps_m"):
                if top["height_m"] > figs[figure_id].value:
                    move = _lower_end(s, folder, member, figs, figure_id, own, bonds_on.get(mid, {}))
                    if move:
                        moves.append(move)
        if any(p["band"] == "tower" for p in own):
            more_tower = ["A tower is put up, or a lift brought in, for each visit to the places it reaches: a day's work planned ahead and often hired, with room and firm ground beside the structure."]
        else:
            more_tower = []
        figures = {"places": len(own), "by_band": tally, "highest_m": top["height_m"], "highest": top["id"]}
        notes.append(N.note(CHECK, mid, says, text, figures, rests_on=rests, moves=moves))
        notes[-1]["more"] = [_said(p) for p in own] + more_tower
        notes[-1]["at"] = top["at"]  # the highest of its places, the one its text names
        marks = [(p["along_m"], p["band"]) for p in own] + [(at, bond_places[bid]["band"]) for bid, at in bonds_on.get(mid, {}).items()]
        paint[mid] = _paint(own[-1]["along_m"], marks)

    for bid, p in bond_places.items():
        if p["band"] == "ground":
            continue
        bond = next(b for b in s.bonds if isinstance(b, dict) and b.get("id") == bid)
        stems = [j.get("living") or j.get("line") for j in bond.get("joins", [])]
        if figs is None:
            text = f"The join of {' and '.join(stems)} is {p['height_m']:.2f} m up; what reaching it takes is not known."
        else:
            text = f"The join of {' and '.join(stems)} is {p['height_m']:.2f} m up, tended {FROM[p['band']]}."
        moves = []
        if figs is not None:
            move = _lower_bond(s, folder, bond, figs, p)
            if move:
                moves.append(move)
        note = N.note(CHECK, [bid] + [x for x in stems if x], p["says"], text, {"height_m": p["height_m"], "band": p["band"]}, rests_on=rests, moves=moves)
        note["at"] = p["at"]
        note["more"] = [_said(p)] + ([] if moves or figs is None else ["The two stems meet nowhere lower that is easier to reach: to bring the join down, what they follow would have to cross lower."])
        notes.append(note)

    by_cable = {}
    for p in places:
        if p["what"] == "cable_fixing" and p["band"] != "ground":
            by_cable.setdefault(p["of"], []).append(p)
    for cid, own in by_cable.items():  # a cable's fixings above the ground: each cable told once, its worst end first
        own.sort(key=lambda p: -p["height_m"])
        says = N.worst(p["says"] for p in own)
        if figs is None:
            text = f"{cid} is fixed {_and_m(own)} up; what reaching it takes is not known."
        else:
            if len(own) == 1:
                text = f"{cid} is fixed {own[0]['height_m']:.2f} m up, {SHORT[own[0]['band']]}: a climber is tied to it there."
            elif len({p["band"] for p in own}) == 1:
                text = f"{cid}'s ends are fixed {_and_m(own)} up, both {SHORT[own[0]['band']]}: a climber is tied to it there."
            else:
                text = f"{cid}'s ends are fixed " + " and ".join(f"{p['height_m']:.2f} m up ({SHORT[p['band']]})" for p in own) + ": a climber is tied to it there."
        moves = []
        lower = _lower_fixing(s, folder, next(c for c in s.cables if isinstance(c, dict) and c.get("id") == cid), figs, book) if figs is not None and says == "no" and not _TRYING else None
        if lower is not None:
            moves.append(lower)
        elif figs is not None and says == "no":
            moves.append({"words": f"Fix {cid} lower, within {figs['reach.planned_limit_m'].value:g} m of the ground (its end on its timber moved down: span --at or restring), or let the plant stop short of its top end."})
        note = N.note(CHECK, [cid], says, text, {"heights_m": [p["height_m"] for p in own], "bands": [p["band"] for p in own], "band": own[0]["band"]}, rests_on=rests, moves=moves)
        note["at"] = own[0]["at"]
        note["more"] = [_said(p) for p in own]
        notes.append(note)

    tally = _tally(places)
    above = sum(n for b, n in tally.items() if b != "ground")
    whole = N.worst(p["says"] for p in places) if places else "unknown"
    if figs is None:
        text = f"{len(places)} places to tend; what reaching them takes is not known. {why}"
    else:
        text = f"{len(places)} places to tend: {_counted(tally)}. {above} of them need more than the ground to stand on, each counted once."
    figures = {"places": len(places), "by_band": tally, "above_ground": above}
    first_last = _first_and_last(s, places, members)
    if first_last:
        (y0, n0, _), (y1, n1, gone) = first_last
        text += f" In year {y0} there are {n0} to tend and in year {y1}, {n1}: a tie on timber that is not there is not tended ({', '.join(gone)})."
        figures["by_year"] = [[y0, n0], [y1, n1]]
    note = N.note(CHECK, [], whole if figs is None else "fine", text, figures, rests_on=rests)  # a tally of the places, not a judgement: each place's own note says no or costs
    if figs is not None:
        note["measure"] = True
    note["more"] = [_said(p) for p in sorted(places, key=lambda p: -p["height_m"])]
    notes.append(note)
    for n in notes:  # who must answer, and the short name of each kind of trouble
        worst_band = n["figures"].get("band") or next((b for b in ("beyond", "between", "tower", "steps") if (n["figures"].get("by_band") or {}).get(b)), None)
        if n["says"] == "unknown" and figs is None:
            n.setdefault("short", "how high a gardener reaches is not known")
            n.setdefault("waits_on", "site")
            continue
        if n["says"] == "unknown" and worst_band is None:
            n.setdefault("short", "a place to tend that does not hold together")
        elif n["says"] != "fine":
            n.setdefault("short", {"beyond": "a place to tend out of reach", "between": "a place to tend with no way to reach it", "tower": "a place to tend from a tower or lift",
                                   "steps": "a place to tend from steps"}.get(worst_band, "a place to tend"))
        if n["says"] == "no" and not any("command" in m or "words" in m for m in n["moves"]):
            n["moves"].append({"words": f"Bring it within {figs['reach.planned_limit_m'].value:g} m of the ground: end the stem lower, train it along a lower timber, or join it lower down."})
        n.setdefault("waits_on", "designer")

    counts = {word: 0 for word in N.SAYS}
    for p in places:
        counts[p["says"]] += 1
    counts["unknown"] += len(skipped)
    check_ = {"id": CHECK, "asks": ASKS, "book": book.name if book is not None and figs is not None else None, "places": counts, "bands": tally, "more": NOT_LOOKED_AT + ([why] if why else _heights_used(figs))}
    return [check_], notes, paint


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("python -m bower.reach <structure folder>")
    try:
        s = structure.read(sys.argv[1], sound=False)
        book = book_of_care()
    except (StructureError, BookError) as error:
        sys.exit(str(error))
    checks, found, _ = check(s, book, sys.argv[1])
    print(checks[0]["asks"] if checks else "Nothing on it is tended.")
    for n in found:
        print(f"  {n['says']:8s} {', '.join(n['about']) or s.name}: {n['text']}")
        for line in n.get("more", []):
            print(f"             {line}")
        for move in n.get("moves", []):
            print(f"             move: {move['words']}")
            if "command" in move:
                print(f"                   {move['command']}")
