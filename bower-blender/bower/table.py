"""The table: a working copy of a structure that a hand, an agent and the checks all work on at once.

A frozen structure is never changed. To design, a working copy is begun from one (`start`).
Whoever is at the table changes the working copy: a hand moving a curve in an open Blender
(bower/blender_table.py), or an agent calling the moves here. Each change is written to the
folder at once, and the checks answer about the folder as it then stands (`look`), so the
answer to "can this be made" is on the model within a second of the line that asked it moving,
whoever moved it. Nothing here knows which program is showing the structure.

    <working folder>/
        structure.json, centrelines.json   the structure as it stands (bower/structure.py)
        notes.json                         what the checks say of it (bower/notes.py), year by
                                           year where it has phases
        voice.<id>.json                    the last answer of each check that lives outside
                                           this code (bower/voices.py), gathered into notes.json
        journal.jsonl                      every change: who made it, to what, and how it was
                                           before, so that it can be taken back

Three things are kept true by every move, because they follow from what a thing is:

    copies stay copies    a line in a module is moved in every module of that type, and a
                          cable strung on it is strung on each of its copies
    feet stay on ends     a foot goes with the end of its line
    facing stays          a moved line's section keeps facing the way it faced, turned no
                          more than the line's new direction asks

A cable is said in terms of the timber it is fixed to (bower/structure.py), so a moved line
takes its cables with it and nothing more need be done for them. So is a living member, and a
bond is said in terms of the members it joins, so a moved line takes its stems and their bonds
with it too: their runs, ends, gaps and angles are worked out again on every write. A plant is
given what it climbs by name, and is not moved by anything. A tree trained along a line that
has copies is trained along each copy too, as a plant of the same kind in a bed of the copy's
module, and a bond between two members is put between their copies where both have one in the
same module; taking any of them away, or back, takes the copies with it.

A working copy may be unsound for a while. What does not hold together is told as notes, like
any other answer, and is refused only when the copy is frozen (`freeze`). A move that is wrong
in itself (a cable off the end of its line, a plant in no bed) is refused when it is made;
one that leaves something else wrong (a cable taken away that a plant was climbing) is not.

Pure Python (no bpy).

    python -m bower.table start <frozen folder> <working folder> [--again]
    python -m bower.table look <working folder> [--phase=<id>]   run the checks now and say what they say (of one year)
    python -m bower.table said <working folder> [--phase=<id>]   say what the notes beside it say (of one year)
                                       (--more: each note's evidence too, under its text)
    python -m bower.table counts <working folder>        what counts as structure in each year, as planned and as recorded
    python -m bower.table watch <working folder>         keep answering as the folder changes
    python -m bower.table nudge <working folder> <line> <anchor> <dx> <dy> <dz>
    python -m bower.table string <working folder> <line> [--side= --off= --diameter= --from= --to= --id=]
    python -m bower.table unstring <working folder> <cable>
    python -m bower.table plant <working folder> <plant id> <taxon> <bed> <climbs,comma,separated or -> [--stock-diameter= --stock-length= --stock-age= --cut=]
    python -m bower.table unplant <working folder> <plant id>
    python -m bower.table phase <working folder> <phase id> <year> <name>
    python -m bower.table train <working folder> <member id> <plant> <line or cable> [--from= --to= --side= --gap= --after= --tie= --counts=<mm>@<phase>]
    python -m bower.table bond <working folder> <bond id> <member>@<at_m> <member or line:<line>>@<at_m> --how= --held= --bark= --plan=<state>@<phase>,... [--test=<what>]
    python -m bower.table untrain|unbond|unphase <working folder> <id>
    python -m bower.table record <working folder> '<json line>'      add what happened to the record (bower/record.py)
    python -m bower.table planted <working folder> <YYYY-MM-DD or ->  the day it was planted (- takes it away)
    python -m bower.table back <working folder>          take the last change back
    python -m bower.table freeze <working folder> <new frozen folder>
"""
from __future__ import annotations

import copy
import json
import math
import shutil
import sys
import time
from dataclasses import replace as _replace
from datetime import datetime, timezone
from pathlib import Path

from . import counts as C
from . import making
from . import notes as N
from . import record as R
from . import room
from . import structure
from . import voices
from .book import Book, read as read_book
from .centreline import Anchor, BezierPath, add, norm, reject, sub, unit
from .structure import Structure, StructureError

BOOKS = Path(__file__).resolve().parents[1] / "book"
JOURNAL_FILE = "journal.jsonl"
SOUND = "file.sound"
ASKS_SOUND = "Does the description hold together?"
CABLE_DEFAULTS = {"from_m": 0.0, "to_m": None, "side": "depth+", "off_m": 0.05, "diameter_mm": 4.0}  # a cable put along a line where nothing else is said
CABLE_FIELDS = ("from_m", "to_m", "side", "off_m", "diameter_mm", "surface", "standing", "note")  # what a cable along a line may be given
SPAN_FIELDS = ("diameter_mm", "surface", "standing", "note")  # and a span


class TableError(ValueError):
    """A move that cannot be made at the table."""


def book_of_making() -> Book:
    return read_book(BOOKS / "making.json")


def read(folder) -> Structure:
    """The working copy as it stands, sound or not."""
    return structure.read(folder, sound=False)


def start(frozen, working, replace: bool = False) -> Structure:
    """Begin a working copy of a frozen structure. The frozen one is only read."""
    working = Path(working)
    s = structure.read(frozen)
    ids = {m.id for m in s.lines}
    # Which line is whose copy is read off the frozen structure once, while every module is a true copy, and kept:
    # at the table a copy is then a fact about two lines, and holds while their shapes are for a moment apart.
    pairs = {line: [[other, sense] for other, sense in likes if other in ids] for line, likes in structure.copies(s).items() if line in ids}
    pairs.update(_paired_cables(s, pairs))
    pairs.update(_paired_trees(s, pairs))
    s = _replace(s, name=working.name, made={**s.made, "table": {"begun_from": s.name, "begun": _now(), "copies": pairs}})
    structure.write(s, working, replace=replace)
    old = [working / name for name in (N.NOTES_FILE, JOURNAL_FILE)] + list(working.glob("voice.*.json")) + list(working.glob("voice.*.json.part"))
    for path in old:
        if path.exists():
            path.unlink()
    return s


def freeze(working, frozen) -> Structure:
    """Freeze the working copy as a new structure. Refused, in words, while anything in it does not hold together.

    Only the structure is frozen, with its record as it stands: notes, voices' answers and the
    journal are about the working copy and stay with it.
    """
    frozen = Path(frozen)
    s = read(working)
    R.read(working, s)  # a record that does not hold together is not frozen
    at_table = {key: value for key, value in s.made.get("table", {}).items() if key != "copies"}
    s = _replace(s, name=frozen.name, made={**s.made, "table": {**at_table, "frozen": _now()}})
    structure.write(s, frozen)
    if (Path(working) / R.RECORD_FILE).exists():
        shutil.copyfile(Path(working) / R.RECORD_FILE, frozen / R.RECORD_FILE)
    return s


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# --- the checks ---------------------------------------------------------------------------


def look(folder, book: Book | None = None, ask: bool = True, registry: dict | None = None, timeout_s: float = voices.TIMEOUT_S) -> dict:
    """Run every check on the working copy as it stands and write what they say beside it.

    The checks here are run in this process. Checks that live outside it (`voices`) are asked
    first and waited for, no longer than `timeout_s`, where `ask` holds; without it only their
    answers already in the folder are gathered. A voice that has something to say of the
    structure and has not answered for it as it now stands, or failed, is told as one note that
    says unknown: never as silence, and never as fine.
    """
    began = time.perf_counter()
    s = read(folder)
    registry = voices.VOICES if registry is None else registry
    if ask:
        voices.ask(folder, registry, s, timeout_s)
    checks, found, paint = making.check(s, book or book_of_making())
    more_checks, more_found, _ = room.check(s, folder)
    checks, found = checks + more_checks, found + more_found
    counted_checks, counted_notes, counted = C.check(s, folder)
    checks, found = checks + counted_checks, found + counted_notes
    by_phase, stems = {}, {}
    known, faults = structure.things(s), structure.faults(s)
    for fault in faults:
        about = fault.split(":", 1)[0]
        found.append(N.note(SOUND, [about] if about in known else [], "no", fault))
    now, heard = N.state(folder), {}
    for voice_id, voice in voices.due(s, registry).items():
        answer = voices.answer_of(folder, voice_id) or {}
        took = answer.get("took_s")
        if answer.get("of") == now and not answer.get("failed") and not voices._out_of_shape(voice_id, answer):
            checks += answer["checks"]
            found += [{"figures": {}, "rests_on": [], "moves": [], **n} for n in answer["notes"]]
            paint = merged_paint(paint, answer.get("paint", {}))
            for phase_id, more in answer.get("paint_by_phase", {}).items():
                by_phase[phase_id] = merged_paint(by_phase.get(phase_id, {}), more)
            for member, years in answer.get("stems", {}).items():
                stems.setdefault(member, {}).update(years)
            heard[voice_id] = {"answered": True, "took_s": took}
            continue
        if answer.get("of") == now:
            why = answer.get("failed") or voices._out_of_shape(voice_id, answer)
            text = f"The {voice_id} voice ({voice['asks']}) failed, so nothing is known of what it would say: {why}"
        else:
            why = "it has not answered for the structure as it now stands"
            text = f"The {voice_id} voice ({voice['asks']}) has not yet answered for the structure as it now stands, so nothing is known of what it would say."
        found.append(N.note(f"voice.{voice_id}", [], "unknown", text))
        checks.append({"id": f"voice.{voice_id}", "asks": voice["asks"], "book": None, "answered": False})
        heard[voice_id] = {"answered": False, "took_s": took, "why": why}
    checks.append({"id": SOUND, "asks": ASKS_SOUND, "book": None, "faults": len(faults)})
    phases = [{"id": p.get("id"), "name": p.get("name"), "year": p.get("year")} for p in s.phases if isinstance(p, dict)]
    return N.write(folder, checks, found, paint, time.perf_counter() - began, heard, phases=phases, paint_by_phase=by_phase, stems=stems, counts=counted if phases else None)


def paint_for(found: dict, phase_id: str | None = None) -> dict:
    """What is shown along each thing for one year: the paint that is about no year, with that year's merged in, the most pressing kept at each step."""
    paint = found.get("paint", {})
    return paint if phase_id is None else merged_paint(paint, found.get("paint_by_phase", {}).get(phase_id, {}))


def merged_paint(paint: dict, more: dict) -> dict:
    """Two checks' paint as one. Where both paint one thing, each is brought to the longer of the two (the nearest step) and the most pressing answer is kept at each step."""
    out = dict(paint)
    for thing_id, entry in more.items():
        if thing_id not in out:
            out[thing_id] = dict(entry)
            continue
        long, short = sorted((out[thing_id], entry), key=lambda e: len(e["says"]), reverse=True)  # a bond is one letter with step_m 0, and is brought to the longer the same way
        n, k = len(long["says"]), len(short["says"])
        nearest = [short["says"][0 if n == 1 or k == 1 else round(i * (k - 1) / (n - 1))] for i in range(n)] if k else list(long["says"])
        out[thing_id] = {"step_m": long["step_m"], "says": "".join(N.LETTER[N.worst((N.WORD[a], N.WORD[b]))] for a, b in zip(long["says"], nearest))}
    return out


def looked(folder) -> dict:
    """What the checks say of the working copy as it stands: the notes beside it where they are fresh, a new look where they are not."""
    found = N.read(folder)
    return found if N.fresh(folder, found) else look(folder)


def _tally(check: dict) -> str:
    """What a check counted, under whatever key it counts (lines, plants, stems, bonds, faults ...)."""
    for key, value in check.items():
        if isinstance(value, dict) and value and set(value) <= set(N.SAYS) and all(isinstance(n, int) for n in value.values()):
            return ", ".join(f"{n} {word}" for word, n in value.items() if n)
    if isinstance(check.get("faults"), int):
        return f"{check['faults']} faults"
    return "has not answered" if check.get("answered") is False else ""


def _year_name(found: dict, phase_id: str) -> str:
    phase = next((p for p in found.get("phases", []) if p.get("id") == phase_id), None)
    if phase is None:
        return f"{phase_id}, which is not a phase of the structure"
    return f"{phase.get('name')} ({phase_id}, year {phase.get('year')})"


def _note_words(n: dict, more: bool = False) -> list:
    names = (", ".join(n["about"][:3]) + (f" and {len(n['about']) - 3} more" if len(n["about"]) > 3 else "")) or "the structure"
    out = [f"[{n['says']}] {names}: {n['text']}" + ("  (rests on a guess)" if n.get("guess") else "")]
    out += [f"      {sentence}" for sentence in (n.get("more") or [])] if more else []
    return out + [f"    could: {move['words']}" for move in n.get("moves", [])]


def _stems_words(found: dict, phase_id: str) -> list:
    out = []
    for member, years in sorted(found.get("stems", {}).items()):
        if phase_id not in years:
            continue
        entry = years[phase_id]
        low, high, source = entry.get("low_mm"), entry.get("high_mm"), entry.get("from")
        size = "not known" if low is None and high is None else f"{low:g} mm" if low == high else f"{low:g} to {high:g} mm" if low is not None and high is not None else f"at least {low:g} mm" if low is not None else f"at most {high:g} mm"
        out.append(f"{member} {size}" + (f" ({source})" if source else ""))
    return [f"    how thick the plants say each stem is: {'; '.join(out)}"] if out else []


def in_words(found: dict, phase: str | None = None, more: bool = False) -> str:
    """Notes as lines of plain text, most pressing first.

    With `phase`, only the notes about that year and those about no one year, and it says which
    year it is showing. Without, every note, grouped by the year it is about. With `more`, each
    note's evidence (`more`) is printed indented under it; without, only its text.
    """
    def words(n):
        return _note_words(n, more)

    phases = [p.get("id") for p in found.get("phases", [])]
    if phase is not None and phase not in phases:
        raise TableError(f"{phase!r} is not a phase of the structure: its phases are {', '.join(phases) or 'none'}")
    out = [f"Showing {_year_name(found, phase)}: the notes about that year, and those about no one year."] if phase is not None else []
    out += [f"{check['asks']}  {_tally(check)}".rstrip() for check in found["checks"]]
    notes = found["notes"] if phase is None else [n for n in found["notes"] if n.get("phase") in (None, phase)]
    grouped = [n for n in notes if n.get("phase") is None]
    if phase is not None:
        out += [line for n in notes for line in words(n)]
        out += _stems_words(found, phase)
    elif not phases and not any(n.get("phase") for n in notes):
        out += [line for n in notes for line in words(n)]
    else:
        if grouped:
            out.append("About no one year:")
            out += [line for n in grouped for line in words(n)]
        others = list(dict.fromkeys(phases + [n["phase"] for n in notes if n.get("phase") and n["phase"] not in phases]))
        for phase_id in others:
            these = [n for n in notes if n.get("phase") == phase_id]
            stems = _stems_words(found, phase_id)
            if these or stems:
                out.append(f"About {_year_name(found, phase_id)}:")
                out += [line for n in these for line in words(n)] + stems
    silent = [f"{voice_id} ({said.get('why', 'not answered')})" for voice_id, said in found.get("voices", {}).items() if not said.get("answered")]
    if silent:
        out.append("Not answered: " + "; ".join(silent))
    return "\n".join(out)


# --- moves --------------------------------------------------------------------------------


def _curve(path: BezierPath) -> dict:
    return {"bezier_m": [[list(p) for p in (a.co, a.handle_left, a.handle_right)] for a in path.anchors], "anchor_depth_axes": [list(a.depth_axis) for a in path.anchors]}


def _path(curve: dict) -> BezierPath:
    return structure.path_of(Anchor(tuple(co), tuple(left), tuple(right), tuple(axis)) for (co, left, right), axis in zip(curve["bezier_m"], curve["anchor_depth_axes"]))


def _direction(anchors, i: int):
    """The way a line runs at one of its anchors, from its handles, or from its neighbours where its handles have no length."""
    a = anchors[i]
    for way in (sub(a.handle_right, a.co), sub(a.co, a.handle_left), sub(anchors[min(i + 1, len(anchors) - 1)].co, anchors[max(i - 1, 0)].co)):
        if norm(way) > 1e-9:
            return unit(way)
    raise TableError("a line cannot be told which way it runs where two of its anchors are in one place")


def faced(old: BezierPath, anchors) -> list:
    """New anchors given the facing of the line they replace.

    An anchor that has not moved keeps its facing to the last digit. One that has moved keeps
    the way its section faced, turned no more than the line's new direction there asks. Where
    the line has more or fewer anchors than it had, each takes the facing of the old line at
    its nearest point.
    """
    anchors = [Anchor(tuple(a.co), tuple(a.handle_left), tuple(a.handle_right), a.depth_axis) for a in anchors]
    same_count = len(anchors) == len(old.anchors)
    stations = None if same_count else old.stations(0.05)
    out = []
    for i, a in enumerate(anchors):
        before = old.anchors[i] if same_count else None
        if before is not None and (a.co, a.handle_left, a.handle_right) == (before.co, before.handle_left, before.handle_right):
            out.append(before)
            continue
        hint = before.depth_axis if before is not None else min(stations, key=lambda st: norm(sub(st.point, a.co))).depth_axis
        if a.depth_axis is not None:
            hint = a.depth_axis
        flat = reject(hint, _direction(anchors, i))
        if norm(flat) < 1e-6:
            raise TableError("a line cannot be turned to run straight along the way its own section faces")
        out.append(Anchor(a.co, a.handle_left, a.handle_right, unit(flat)))
    return out


def _carried(path: BezierPath, here: dict, there: dict, sense: int) -> BezierPath:
    """A line of one module as its copy in another module of the same type."""
    into_point, into_way = structure._into(here)
    out_point, out_way = structure._out_of(there)
    anchors = [Anchor(out_point(into_point(a.co)), out_point(into_point(a.handle_left)), out_point(into_point(a.handle_right)), out_way(into_way(a.depth_axis))) for a in path.anchors]
    carried = structure.path_of(anchors)
    return carried.reversed() if sense < 0 else carried


def _put(folder, s: Structure, new: dict, entry: dict, things: dict | None = None, pairs: dict | None = None, own=(), fields: dict | None = None, in_order: bool = False) -> list:
    """Write a change into the working copy, and journal it so that it can be taken back.

    `new` is lines' new curves, by line; their feet go with them. `things` is cables and
    plants, by id, each (its kind, the thing as it is to be or None where it goes, and where
    in its list it goes where it is not there now: at the end where that is None). `pairs` is
    which thing is whose copy, where that changes. `fields` is what the structure says of
    itself at the top of its file (planted_on), by name. Where a fault in the changed structure
    is about one of `own`, the change is refused and nothing is written. Things are changed
    in order of where they go, or in the order given where `in_order` (a change taken back is
    undone in the reverse of the order it was made, so that several taken from one list go
    back where each was).
    """
    things, entry = things or {}, {"at": _now(), **entry}
    was = {m.id: _curve(structure.as_filed(m).path) for m in s.lines if m.id in new}
    s.lines = [_replace(m, path=new[m.id]) if m.id in new else m for m in s.lines]
    filed = {m.id: structure.as_filed(m) for m in s.lines if m.id in new}
    for foot in s.feet:
        if isinstance(foot, dict) and foot.get("line") in filed and foot.get("end") in ("start", "end"):
            foot["at_m"] = list(filed[foot["line"]].path.anchors[0 if foot["end"] == "start" else -1].co)
    told = {}
    for thing_id, (kind, thing, index) in (things.items() if in_order else sorted(things.items(), key=lambda item: (item[1][2] is None, item[1][2] or 0))):
        listed = getattr(s, kind)
        at = next((n for n, x in enumerate(listed) if isinstance(x, dict) and x.get("id") == thing_id), None)
        told[thing_id] = {"kind": kind, "index": at, "was": copy.deepcopy(listed[at]) if at is not None else None, "now": copy.deepcopy(thing)}
        if at is not None and thing is None:
            del listed[at]
        elif at is not None:
            listed[at] = thing
        elif thing is not None:
            listed.insert(len(listed) if index is None else min(index, len(listed)), thing)
    for name, value in (fields or {}).items():
        entry.setdefault("fields", {})[name] = {"was": getattr(s, name), "now": value}
        setattr(s, name, value)
    if pairs is not None:
        table = s.made.setdefault("table", {})
        entry["copies"] = {"was": copy.deepcopy(table.get("copies")), "now": copy.deepcopy(pairs)}
        table["copies"] = pairs
    wrong = [fault for fault in structure.faults(s) if fault.split(":", 1)[0] in own]
    if wrong:
        raise TableError("; ".join(wrong))
    structure.write(s, folder, replace=True, sound=False)
    entry["lines"] = {i: {"was": was[i], "now": _curve(filed[i].path)} for i in new}
    if told:
        entry["things"] = told
    with open(Path(folder) / JOURNAL_FILE, "a", encoding="utf-8", newline="\n") as journal:
        journal.write(json.dumps(entry, separators=(",", ":")) + "\n")
    return list(new) + list(things) + list(fields or {})


def move(folder, line_id: str, anchors, by: str = "hand") -> list:
    """Give a line a new curve, and give back every line that changed with it.

    `anchors` are the line's new anchors, start to end. One with no facing is given the
    facing of the line it replaces (`faced`). The line's copies in other modules of its type
    follow it, and its feet stay on its ends.
    """
    s = read(folder)
    lines = {m.id: m for m in s.lines}
    if line_id not in lines:
        raise TableError(f"{line_id!r} is not a line of {s.name}")
    new = {line_id: structure.path_of(faced(lines[line_id].path, anchors))}
    homes = structure.home(s)
    pairs = s.made.get("table", {}).get("copies")
    for other, sense in (structure.copies(s) if pairs is None else pairs).get(line_id, ()):
        if other in lines and line_id in homes and other in homes:
            new[other] = _carried(new[line_id], homes[line_id], homes[other], sense)
    return _put(folder, s, new, {"by": by, "did": "move", "line": line_id})


def nudge(folder, line_id: str, anchor: int, by_m, who: str = "agent") -> list:
    """Move one anchor of a line, its handles with it, by so many metres each way."""
    s = read(folder)
    line = next((m for m in s.lines if m.id == line_id), None)
    if line is None:
        raise TableError(f"{line_id!r} is not a line of {s.name}")
    anchors = list(line.path.anchors)
    if not -len(anchors) <= anchor < len(anchors):
        raise TableError(f"{line_id} has {len(anchors)} anchors")
    a, by_m = anchors[anchor], tuple(float(v) for v in by_m)
    anchors[anchor] = Anchor(add(a.co, by_m), add(a.handle_left, by_m), add(a.handle_right, by_m), None)
    return move(folder, line_id, anchors, who)


def journal(folder) -> list:
    path = Path(folder) / JOURNAL_FILE
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()] if path.exists() else []


def back(folder, by: str = "agent") -> list:
    """Take the last change back, and give back the lines that changed."""
    entries = journal(folder)
    if not entries:
        raise TableError("nothing has been changed at this table")
    last = entries[-1]
    s = read(folder)
    things = {thing_id: (said["kind"], said["was"], said["index"]) for thing_id, said in reversed(list(last.get("things", {}).items()))}
    pairs = last["copies"]["was"] if "copies" in last else None
    if "copies" in last and pairs is None:  # there were no pairs kept before the change
        s.made.get("table", {}).pop("copies", None)
    undo = {"by": by, "did": "back", **{key: last[key] for key in ("line", "cable", "plant", "thing") if key in last}}
    fields = {name: said["was"] for name, said in last.get("fields", {}).items()}
    changed = _put(folder, s, {i: _path(curves["was"]) for i, curves in last.get("lines", {}).items()}, undo, things, pairs, fields=fields, in_order=True)
    kept = [json.dumps(e, separators=(",", ":")) for e in entries[:-1]]  # the change and its taking back both leave the journal
    (Path(folder) / JOURNAL_FILE).write_bytes(("\n".join(kept) + ("\n" if kept else "")).encode("utf-8"))
    return changed


# --- cables and plants -------------------------------------------------------------------


def _pairs(s: Structure) -> dict:
    """Which thing is whose copy, and in which sense: kept at the table where it began, or else read off the structure as it stands."""
    pairs = s.made.get("table", {}).get("copies")
    if pairs is None:
        return {thing: [[other, sense] for other, sense in likes] for thing, likes in structure.copies(s).items()}
    return copy.deepcopy(pairs)


def _free(base: str, taken) -> str:
    """`base`, or `base` with a number after it where that is taken."""
    if base not in taken:
        return base
    n = 2
    while f"{base}.{n}" in taken:
        n += 1
    return f"{base}.{n}"


def _copy_id(cable_id: str, here: str, there: str, taken) -> str:
    """A name for a cable's copy: its own name with the copy's line, or module, in place of its own."""
    if cable_id.startswith(here + "."):
        return _free(there + cable_id[len(here):], taken)
    return _free(f"{there}.{cable_id}", taken)


def _side_of_copy(here, there, start: float, end: float, side: str, sense: int, here_module: dict, there_module: dict) -> str:
    """Which face of a copy's section a cable stands off, worked out from the geometry.

    The way the cable stands off at the middle of its run is carried into the other module and
    set against the copy's own depth and width axes there. A copy drawn from its other end, or
    a mirrored one, faces the other way across its width (the width axis is the depth axis
    crossed with the way the line runs), and this finds that without being told.
    """
    way, sign = structure.SIDES[side]
    middle = (start + end) / 2.0
    st = here.path.station_at(middle)
    off = tuple(sign * c for c in (st.depth_axis if way == "depth" else st.width_axis))
    _, into_way = structure._into(here_module)
    _, out_way = structure._out_of(there_module)
    carried = out_way(into_way(off))
    other = there.path.station_at(middle if sense > 0 else there.path.length - middle)
    deep, wide = (sum(a * b for a, b in zip(carried, axis)) for axis in (other.depth_axis, other.width_axis))
    near, along = ("depth", deep) if abs(deep) >= abs(wide) else ("width", wide)
    return near + ("+" if along > 0 else "-")


def _carried_cable(s: Structure, cable: dict) -> list:
    """A cable as each of its copies: on each copy of its line (along), or between the copies of its two lines in one other module (span).

    Each is (the copy, without a name of its own yet; its sense; the copy's module; the line
    or module the cable is on; the copy's).
    """
    pairs, homes = _pairs(s), structure.home(s)
    lines = {m.id: structure.as_filed(m) for m in s.lines}
    out = []
    if structure._cable_faults(cable, lines):  # a cable that does not hold together has no copies to be worked out
        return []
    if cable.get("kind") == "along":
        here = cable.get("line")
        if here not in lines or here not in homes:
            return []
        for other, sense in pairs.get(here, ()):
            if other not in lines or other not in homes:
                continue
            length, there_length = lines[here].path.length, lines[other].path.length
            start, end = cable["from_m"], length if cable["to_m"] is None else cable["to_m"]
            if sense > 0:
                f, t = cable["from_m"], cable["to_m"]
            else:  # measured from the other end
                f = 0.0 if cable["to_m"] is None else max(0.0, round(there_length - cable["to_m"], 6))
                t = None if cable["from_m"] <= 1e-9 else round(there_length - cable["from_m"], 6)
            side = _side_of_copy(lines[here], lines[other], start, end, cable["side"], sense, homes[here], homes[other])
            out.append(({**cable, "line": other, "from_m": f, "to_m": t, "side": side}, sense, homes[other]["id"], here, other))
        return out
    ends = cable.get("ends") or []
    if len(ends) != 2 or any(not isinstance(end, dict) or end.get("line") not in lines or end.get("line") not in homes for end in ends):
        return []
    by_module = [{homes[other]["id"]: (other, sense) for other, sense in pairs.get(end["line"], ()) if other in lines and other in homes} for end in ends]
    for module in by_module[0]:
        if module not in by_module[1]:
            continue
        moved = []
        for end, (other, sense) in zip(ends, (by_module[0][module], by_module[1][module])):
            at = end["at_m"] if sense > 0 else round(lines[other].path.length - end["at_m"], 6)
            moved.append({**end, "line": other, "at_m": at})
        out.append(({**cable, "ends": moved}, 1, module, homes[ends[0]["line"]]["id"], module))
    return out


def _with_copies(s: Structure, cable: dict) -> tuple[dict, dict]:
    """A cable and its copies, by id, and which is whose copy as it is to be.

    A copy already paired with the cable keeps its name; a new one is named for its line.
    """
    pairs, homes, known = _pairs(s), structure.home(s), structure.things(s)
    kept = {homes[other]["id"]: other for other, _ in pairs.get(cable["id"], ()) if other in homes}
    taken = set(known) | {cable["id"]}
    out, group = {cable["id"]: cable}, [(cable["id"], 1)]
    for carried, sense, module, here, there in _carried_cable(s, cable):
        cable_id = kept.get(module) or _copy_id(cable["id"], here, there, taken)
        taken.add(cable_id)
        out[cable_id] = {"id": cable_id, **{key: value for key, value in carried.items() if key != "id"}}
        group.append((cable_id, sense))
    for cable_id, sense in group:
        pairs[cable_id] = [[other, sense * other_sense] for other, other_sense in group if other != cable_id]
    return out, pairs


def _paired_cables(s: Structure, line_pairs: dict) -> dict:
    """Which cable is whose copy, read off a structure whose modules are true copies: a cable, and the one on a copy of its line that runs where the first would be carried to."""
    probe = _replace(s, made={**s.made, "table": {"copies": line_pairs}})
    runs = {}
    for cable in s.cables:
        try:
            runs[cable["id"]] = structure.cable_points(s, cable)
        except (StructureError, KeyError, TypeError):
            continue
    found = {}
    for cable in s.cables:
        if cable.get("id") not in runs:
            continue
        for carried, sense, *_ in _carried_cable(probe, cable):
            try:
                want = structure.cable_points(s, carried)
            except StructureError:
                continue
            for other in s.cables:
                there = runs.get(other.get("id"))
                if other is cable or there is None or other.get("diameter_mm") != cable.get("diameter_mm") or len(there) != len(want):
                    continue
                if all(math.dist(a, b) <= structure.COPY_WITHIN_M for a, b in zip(there, want)) or all(math.dist(a, b) <= structure.COPY_WITHIN_M for a, b in zip(there, want[::-1])):
                    found.setdefault(cable["id"], []).append([other["id"], sense])
                    break
    return found


def _default_standing(defaulted: list, by: str) -> dict:
    """The standing of a cable put at the table: a guess where any of it is the table's own default, and given by whoever put it where none is."""
    if defaulted:
        return {"status": "guess", "source": f"{', '.join(defaulted)}: the table's defaults for a cable, which nobody has chosen. Put at the table by {by}."}
    return {"status": "given", "source": f"given at the table by {by}"}


def string(folder, line_id: str, by: str = "hand", cable_id: str | None = None, **fields) -> list:
    """Put a cable along a line, and the same cable along each of the line's copies; give back the cables made.

    Where nothing is said it runs the whole length of the line, 0.05 m off the depth+ face, 4 mm
    thick (CABLE_DEFAULTS), and its standing says these are the table's defaults and a guess.
    """
    s = read(folder)
    if line_id not in {m.id for m in s.lines}:
        raise TableError(f"{line_id!r} is not a line of {s.name}")
    wrong = sorted(set(fields) - set(CABLE_FIELDS))
    if wrong:
        raise TableError(f"a cable along a line is given {', '.join(CABLE_FIELDS)}, not {', '.join(wrong)}")
    known = structure.things(s)
    if cable_id is None:
        cable_id = next(f"{line_id}.c{n}" for n in range(1, 10_000) if f"{line_id}.c{n}" not in known)
    elif cable_id in known:
        raise TableError(f"{cable_id!r} is already the name of something in {s.name}")
    defaulted = [key for key in ("side", "off_m", "diameter_mm") if key not in fields]
    if "from_m" not in fields and "to_m" not in fields:
        defaulted.insert(0, "the whole length")
    cable = {"id": cable_id, "kind": "along", "line": line_id, **{key: fields.get(key, value) for key, value in CABLE_DEFAULTS.items()}}
    if fields.get("surface") is not None:
        cable["surface"] = fields["surface"]
    cable["standing"] = fields.get("standing") or _default_standing(defaulted, by)
    if fields.get("note"):
        cable["note"] = fields["note"]
    made, pairs = _with_copies(s, cable)
    return _put(folder, s, {}, {"by": by, "did": "string", "cable": cable_id}, {i: ("cables", c, None) for i, c in made.items()}, pairs, own=set(made))


def span(folder, line_a: str, at_a: float, line_b: str, at_b: float, by: str = "hand", cable_id: str | None = None, diameter_mm: float | None = None, surface: str | None = None, standing: dict | None = None, note: str | None = None) -> list:
    """Put a straight cable between a point on one line and a point on another; give back the cables made.

    Where both lines have a copy in one other module, the span is put between those too.
    """
    s = read(folder)
    lines = {m.id for m in s.lines}
    for line_id in (line_a, line_b):
        if line_id not in lines:
            raise TableError(f"{line_id!r} is not a line of {s.name}")
    known, homes = structure.things(s), structure.home(s)
    if cable_id is None:
        base = f"{homes[line_a]['id']}.net" if line_a in homes else "net"
        cable_id = next(f"{base}.{n}" for n in range(1, 10_000) if f"{base}.{n}" not in known)
    elif cable_id in known:
        raise TableError(f"{cable_id!r} is already the name of something in {s.name}")
    cable = {"id": cable_id, "kind": "span", "ends": [{"line": line_a, "at_m": at_a}, {"line": line_b, "at_m": at_b}], "diameter_mm": CABLE_DEFAULTS["diameter_mm"] if diameter_mm is None else diameter_mm}
    if surface is not None:
        cable["surface"] = surface
    cable["standing"] = standing or _default_standing(["diameter_mm"] if diameter_mm is None else [], by)
    if note:
        cable["note"] = note
    made, pairs = _with_copies(s, cable)
    return _put(folder, s, {}, {"by": by, "did": "span", "cable": cable_id}, {i: ("cables", c, None) for i, c in made.items()}, pairs, own=set(made))


def _cable(s: Structure, cable_id: str) -> dict:
    cable = next((c for c in s.cables if isinstance(c, dict) and c.get("id") == cable_id), None)
    if cable is None:
        raise TableError(f"{cable_id!r} is not a cable of {s.name}")
    return cable


def restring(folder, cable_id: str, by: str = "hand", **changes) -> list:
    """Change a cable: any of where it runs, the face it stands off, how far, how thick, its surface. Its copies follow; give back every cable changed.

    A surface given as None is taken away (nothing is then said of it).
    """
    s = read(folder)
    cable = _cable(s, cable_id)
    allowed = CABLE_FIELDS if cable.get("kind") == "along" else SPAN_FIELDS
    wrong = sorted(set(changes) - set(allowed))
    if wrong:
        raise TableError(f"a {cable.get('kind')} cable may be changed in {', '.join(allowed)}, not {', '.join(wrong)}")
    new = {key: value for key, value in cable.items() if not (key == "surface" and changes.get("surface", "") is None)}
    new.update({key: value for key, value in changes.items() if not (key == "surface" and value is None)})
    figures = [key for key in changes if key not in ("standing", "note", "surface")]
    if "standing" not in changes and figures and isinstance(cable.get("standing"), dict):
        new["standing"] = {**cable["standing"], "source": f"{cable['standing'].get('source', '')} Then {', '.join(figures)} set at the table by {by}.".strip()}
    made, pairs = _with_copies(s, new)
    return _put(folder, s, {}, {"by": by, "did": "restring", "cable": cable_id}, {i: ("cables", c, None) for i, c in made.items()}, pairs, own=set(made))


def unstring(folder, cable_id: str, by: str = "hand") -> list:
    """Take a cable away, and its copies; give back the cables taken.

    A plant that climbed it is left as it is: the working copy is then unsound, and the notes
    say that the plant climbs something that is not there.
    """
    s = read(folder)
    _cable(s, cable_id)
    pairs = _pairs(s)
    there = {c.get("id") for c in s.cables if isinstance(c, dict)}
    gone = [cable_id] + [other for other, _ in pairs.get(cable_id, ()) if other in there]
    pairs = {thing: [pair for pair in likes if pair[0] not in gone] for thing, likes in pairs.items() if thing not in gone}
    return _put(folder, s, {}, {"by": by, "did": "unstring", "cable": cable_id}, {i: ("cables", None, None) for i in gone}, pairs)


def plant(folder, plant_id: str, taxon: str, bed: str, climbs, by: str = "hand", note: str | None = None, stock: dict | None = None, cut: str | None = None) -> list:
    """Plant a plant in a bed, or change one, and say what it is given to climb, in order from the ground.

    `taxon` is the plant library's id for it and is not checked here. `climbs` is cables, or
    lines where it is to climb the timber itself, as a list or as one string split by commas
    ("-" for nothing, for a tree that is trained as a living member). `stock` is what goes in
    the ground (diameter_mm, length_m, age_years): where it has no standing it is given by
    whoever put it. `cut` is how it is to be cut, in the plant library's words.
    """
    s = read(folder)
    climbs = [step.strip() for step in climbs.split(",") if step.strip() and step.strip() != "-"] if isinstance(climbs, str) else list(climbs)
    known = structure.things(s)
    if plant_id in known and known[plant_id][0] != "plants":
        raise TableError(f"{plant_id!r} is already the name of something in {s.name} that is not a plant")
    thing = {"id": plant_id, "taxon": taxon, "bed": bed, "climbs": climbs}
    if stock is not None:
        thing["stock"] = {"diameter_mm": None, "length_m": None, "age_years": None, **stock}
        thing["stock"].setdefault("standing", {"status": "given", "source": f"a buying decision, given at the table by {by}"})
    if cut is not None:
        thing["cut"] = cut
    if note:
        thing["note"] = note
    things = {plant_id: ("plants", thing, None)}
    for other, _ in _pairs(s).get(plant_id, ()):  # a plant's copies, made by training it on a line's copies, stay of its kind
        copied = next((p for p in s.plants if isinstance(p, dict) and p.get("id") == other), None)
        if copied is not None:
            things[other] = ("plants", {**{k: v for k, v in copied.items() if k not in ("taxon", "stock", "cut", "note")}, **{k: copy.deepcopy(thing[k]) for k in ("taxon", "stock", "cut", "note") if k in thing}}, None)
    own = {plant_id}
    if not climbs:  # a tree to be trained is planted before its living members are drawn: told until then, not refused
        wrong = [f"{plant_id}: {fault}" for fault in structure._plant_faults(thing)] + ([] if known.get(bed, ("",))[0] == "beds" else [f"{plant_id}: its bed {bed!r} is not a bed of {s.name}"])
        if wrong or not taxon:
            raise TableError("; ".join(wrong) or f"{plant_id}: a plant has a taxon, the plant library's id for it")
        own = set()
    return _put(folder, s, {}, {"by": by, "did": "plant", "plant": plant_id}, things, own=own)


def _gone_with_copies(s: Structure, kind: str, thing_id: str) -> tuple[dict, dict]:
    """A thing and its copies taken away, by id, and which is whose copy once they have gone."""
    pairs = _pairs(s)
    there = {x.get("id") for x in getattr(s, kind) if isinstance(x, dict)}
    gone = [thing_id] + [other for other, _ in pairs.get(thing_id, ()) if other in there]
    pairs = {thing: [pair for pair in likes if pair[0] not in gone] for thing, likes in pairs.items() if thing not in gone}
    return {i: (kind, None, None) for i in gone}, pairs


def unplant(folder, plant_id: str, by: str = "hand") -> list:
    """Take a plant away, and its copies (made by training it on a line's copies). Its living members are left, and the notes say they name a plant that is not there."""
    s = read(folder)
    if not any(isinstance(p, dict) and p.get("id") == plant_id for p in s.plants):
        raise TableError(f"{plant_id!r} is not a plant of {s.name}")
    things, pairs = _gone_with_copies(s, "plants", plant_id)
    return _put(folder, s, {}, {"by": by, "did": "unplant", "plant": plant_id}, things, pairs)


# --- living members, bonds, phases and the record -----------------------------------------

LIVING_FIELDS = ("from_m", "to_m", "side", "gap_m", "after", "tie_every_m", "counts", "note")  # what a living member may be given


def _new_or_same(s: Structure, thing_id: str, kind: str) -> None:
    known = structure.things(s)
    if thing_id in known and known[thing_id][0] != kind:
        raise TableError(f"{thing_id!r} is already the name of something in {s.name} that is not one of its {kind.replace('_', ' ')}")


def train(folder, member_id: str, plant_id: str, along: str, by: str = "hand", **fields) -> list:
    """Train a plant along a line or a cable as a living member, or change one.

    Where nothing is said it runs the whole of what it follows, lying on the depth+ face of a
    line with no gap. `counts` given as (diameter_mm, phase) is a target given by whoever gave
    it, and says that nobody has sized it.
    """
    s = read(folder)
    wrong = sorted(set(fields) - set(LIVING_FIELDS))
    if wrong:
        raise TableError(f"a living member is given {', '.join(LIVING_FIELDS)}, not {', '.join(wrong)}")
    _new_or_same(s, member_id, "living_members")
    on_line = along in {m.id for m in s.lines}
    member = {"id": member_id, "plant": plant_id, "along": along, "from_m": 0.0, "to_m": None, "side": "depth+" if on_line else None, "gap_m": 0.0 if on_line else None, "after": None, "tie_every_m": None, "counts": None}
    member.update({key: value for key, value in fields.items() if key != "note"})
    if isinstance(member["counts"], (tuple, list)):
        diameter, phase = member["counts"]
        member["counts"] = {"diameter_mm": diameter, "by": phase, "standing": {"status": "given", "source": f"a target, given at the table by {by}; nobody has sized it"}}
    if fields.get("note"):
        member["note"] = fields["note"]
    things, pairs = _trained_with_copies(s, member)
    return _put(folder, s, {}, {"by": by, "did": "train", "thing": member_id}, things, pairs, own=set(things))


def bond(folder, bond_id: str, ends, how: str, held_by: str, bark: str, plan, by: str = "hand", note: str | None = None) -> list:
    """Put a bond between two living members, or a living member and a line, or change one.

    `ends` is two of {"living": member, "at_m": ...} or {"line": line, "at_m": ...}; `plan` is
    its steps, each {"state": ..., "by": phase}, a tested step with its {"test": {"what": ...}}.
    """
    s = read(folder)
    _new_or_same(s, bond_id, "bonds")
    thing = {"id": bond_id, "joins": [dict(end) for end in ends], "how": how, "held_by": held_by, "bark": bark, "plan": [dict(step) for step in plan]}
    if note:
        thing["note"] = note
    things, pairs = _bonded_with_copies(s, thing)
    return _put(folder, s, {}, {"by": by, "did": "bond", "thing": bond_id}, things, pairs, own=set(things))


def phase(folder, phase_id: str, year: int, name: str, by: str = "hand") -> list:
    """Add a phase where its year puts it, or change one where it is (a change that puts it out of order is told, as a fault)."""
    s = read(folder)
    _new_or_same(s, phase_id, "phases")
    at = next((n for n, p in enumerate(s.phases) if isinstance(p, dict) and isinstance(p.get("year"), int) and p["year"] > year), len(s.phases))
    return _put(folder, s, {}, {"by": by, "did": "phase", "thing": phase_id}, {phase_id: ("phases", {"id": phase_id, "name": name, "year": year}, at)}, own={phase_id})


def take(folder, kind: str, thing_id: str, by: str = "hand") -> list:
    """Take away a living member or a bond, with its copies, or a phase. Whatever named it is left as it is, and the notes say it names something that is not there."""
    s = read(folder)
    if kind not in ("living_members", "bonds", "phases") or not any(isinstance(x, dict) and x.get("id") == thing_id for x in getattr(s, kind)):
        raise TableError(f"{thing_id!r} is not one of the {kind.replace('_', ' ')} of {s.name}")
    if kind == "phases":
        return _put(folder, s, {}, {"by": by, "did": "take", "thing": thing_id}, {thing_id: (kind, None, None)})
    things, pairs = _gone_with_copies(s, kind, thing_id)
    return _put(folder, s, {}, {"by": by, "did": "take", "thing": thing_id}, things, pairs)


def planted(folder, on: str | None, by: str = "hand") -> list:
    """Say the day the structure was planted (YYYY-MM-DD), which turns each phase's year into a date for the record; None takes it away."""
    s = read(folder)
    if on is not None and structure.planting_date(on) is None:
        raise TableError(f"{on!r} is not a day written as YYYY-MM-DD")
    return _put(folder, s, {}, {"by": by, "did": "planted", "thing": "planted_on"}, fields={"planted_on": on})


# --- a trained tree on a line's copies ---------------------------------------------------


def _module_of(s: Structure, homes: dict, thing_id: str) -> dict | None:
    """The module a line, a cable, a bed, a plant or a living member is in: a member is in the module of what it follows."""
    if thing_id in homes:
        return homes[thing_id]
    member = next((m for m in s.living_members if isinstance(m, dict) and m.get("id") == thing_id), None)
    return homes.get(member.get("along")) if member is not None and isinstance(member.get("along"), str) else None


def _copies_by_module(s: Structure, pairs: dict, homes: dict, thing_id: str) -> dict:
    """A thing's copies, by the module each is in: {module id: (copy id, sense)}."""
    out = {}
    for other, sense in pairs.get(thing_id, ()):
        module = _module_of(s, homes, other)
        if module is not None:
            out.setdefault(module["id"], (other, sense))
    return out


def _follows_length(s: Structure, along: str, lines: dict) -> float | None:
    if along in lines:
        return lines[along].path.length
    cable = next((c for c in s.cables if isinstance(c, dict) and c.get("id") == along), None)
    try:
        points = structure.cable_points(s, cable, s.sample_spacing_m / 10.0) if cable is not None else None
    except StructureError:
        return None
    return None if points is None else sum(math.dist(a, b) for a, b in zip(points, points[1:]))


def _carried_member(s: Structure, member: dict, pairs: dict, homes: dict, lines: dict) -> list:
    """Where a living member is on each copy of what it follows: each (its run there, sense, the copy's module, the member's module).

    Its run there is `along`, `from_m`, `to_m` and `side`. On a copy drawn from its other end
    each distance is measured from that end, so the copy starts at the same end of the timber
    in space as the member it copies and grows the same way, against its own line (a far end
    is written null). The side is turned by the same rule as a cable's. Because each copy
    starts where its first does, a distance along a member (a bond's end) is the same on every
    copy.
    """
    along = member.get("along")
    if not isinstance(along, str) or along not in homes or structure._run_faults(s, member, lines)[0]:
        return []
    here = homes[along]
    out = []
    for other, sense in pairs.get(along, ()):
        if other not in homes or homes[other]["id"] == here["id"]:
            continue
        length, there_length = _follows_length(s, along, lines), _follows_length(s, other, lines)
        if length is None or there_length is None:
            continue
        start, end = structure.run_ends(member, length)
        if sense > 0:
            f, t = member.get("from_m"), member.get("to_m")
        else:  # measured from the other end: the same end in space
            near = structure.COPY_WITHIN_M  # two copies' lengths differ by a few microns: an end that near either end of the line is that end
            f, t = (None if v <= near else 0.0 if there_length - v <= near else round(there_length - v, 6) for v in (start, end))
        side = member.get("side")
        if along in lines and other in lines:
            side = _side_of_copy(lines[along], lines[other], min(start, end), max(start, end), member["side"], sense, here, homes[other])
        out.append(({"along": other, "from_m": f, "to_m": t, "side": side}, sense, homes[other], here))
    return out


def _bed_for_copy(s: Structure, homes: dict, plant: dict, here: dict, there: dict) -> str:
    """The bed a plant's copy goes in, in the copy's module: the copy of the plant's own bed, or the module's only bed. Refused, in words, where nothing says which."""
    beds = [b for b in s.beds if isinstance(b, dict) and homes.get(b.get("id"), {}).get("id") == there["id"]]
    own = next((b for b in s.beds if isinstance(b, dict) and b.get("id") == plant.get("bed")), None)
    if own is not None and homes.get(own["id"], {}).get("id") == here["id"] and structure._point(own.get("at_m")):
        into, _ = structure._into(here)
        out, _ = structure._out_of(there)
        at = out(into(own["at_m"]))
        found = [b for b in beds if structure._point(b.get("at_m")) and math.dist(b["at_m"], at) <= structure.COPY_WITHIN_M]
        if len(found) == 1:
            return found[0]["id"]
    if len(beds) == 1:
        return beds[0]["id"]
    if not beds:
        raise TableError(f"{there['id']} has no bed, so the copy of {plant['id']} trained on {there['id']}'s copy of the line has nowhere to be planted. Add a bed to {there['id']}, or train it on a line that is in no module")
    raise TableError(f"{there['id']} has {len(beds)} beds ({', '.join(b['id'] for b in beds)}) and nothing says which the copy of {plant['id']} goes in: none is where {plant.get('bed')} would be carried to. Plant {plant['id']} in a bed of {here['id']} that each copy of the module has, or plant the copies by hand first")


def _regroup(pairs: dict, group: list) -> None:
    """Pair each of a group of things with every other, each (id, sense against the first)."""
    for thing_id, sense in group:
        pairs[thing_id] = [[other, sense * other_sense] for other, other_sense in group if other != thing_id]


def _trained_with_copies(s: Structure, member: dict) -> tuple[dict, dict | None]:
    """A living member and its copies on the copies of what it follows, with their plants' copies, by id (for `_put`), and which is whose copy as it is to be.

    A copy already paired keeps its name, and so does a plant's copy, which takes the plant's
    kind, stock and cut. A copy no longer wanted (the member moved to a line with no copy in
    that module) is taken away.
    """
    pairs, homes, known = _pairs(s), structure.home(s), structure.things(s)
    lines = {m.id: structure.as_filed(m) for m in s.lines}
    things = {member["id"]: ("living_members", member, None)}
    carried = _carried_member(s, member, pairs, homes, lines)
    kept = _copies_by_module(s, pairs, homes, member["id"])
    if not carried and not kept:
        return things, None
    plant = known.get(member.get("plant"), (None, None))
    plant = plant[1] if plant[0] == "plants" else None
    if plant is None and carried:
        raise TableError(f"{member['id']}: its plant {member.get('plant')!r} is not a plant of {s.name}, so it cannot be planted again on the copies of {member['along']}")
    taken = set(known) | {member["id"]}
    group, plant_group = [(member["id"], 1)], [(plant["id"], 1)] if plant else []
    plant_copies = _copies_by_module(s, pairs, homes, plant["id"]) if plant else {}
    plant_home = _module_of(s, homes, plant["id"]) if plant else None
    plants_made = {}
    for run, sense, there, here in carried:
        if plant_home is not None and plant_home["id"] == there["id"]:
            plant_id = plant["id"]
        elif there["id"] in plant_copies:
            plant_id = plant_copies[there["id"]][0]
            old = known[plant_id][1]
            things[plant_id] = ("plants", {**old, **{k: copy.deepcopy(plant[k]) for k in ("taxon", "stock", "cut") if k in plant}}, None)
        else:
            plant_id = _copy_id(plant["id"], (plant_home or here)["id"], there["id"], taken)
            taken.add(plant_id)
            made = {"id": plant_id, "taxon": plant.get("taxon"), "bed": _bed_for_copy(s, homes, plant, plant_home or here, there), "climbs": []}
            made.update({k: copy.deepcopy(plant[k]) for k in ("stock", "cut") if k in plant})
            things[plant_id] = ("plants", made, None)
            plants_made[there["id"]] = plant_id
            plant_copies[there["id"]] = (plant_id, 1)
        after = member.get("after")
        if after is not None:
            after_copy = _copies_by_module(s, pairs, homes, after).get(there["id"])
            if after_copy is None:
                raise TableError(f"{member['id']} grows on from {after}, which has no copy in {there['id']}, so its copy on {run['along']} would grow on from nothing. Train {after} on a line with a copy in {there['id']} first")
            after = after_copy[0]
        copy_id = kept.pop(there["id"], (None,))[0] or _copy_id(member["id"], here["id"], there["id"], taken)
        taken.add(copy_id)
        things[copy_id] = ("living_members", {**copy.deepcopy(member), "id": copy_id, "plant": plant_id, **run, "after": after}, None)
        group.append((copy_id, sense))
    for module_id, (other, _) in kept.items():  # copies no longer wanted
        things[other] = ("living_members", None, None)
    if plant is not None:
        plant_group += [(plant_id, 1) for module_id, (plant_id, _) in plant_copies.items() if plant_id != plant["id"]]
    for _, (other, _) in kept.items():
        pairs.pop(other, None)
        for likes in pairs.values():
            likes[:] = [pair for pair in likes if pair[0] != other]
    _regroup(pairs, group)
    if len(plant_group) > 1:
        _regroup(pairs, plant_group)
    return things, pairs


def _carried_bond(s: Structure, bond: dict, pairs: dict, homes: dict, lines: dict) -> list:
    """A bond as each of its copies: between the copies of its two ends in each other module where both have one. Each (its ends there, the module, the bond's module).

    Only a bond whose two ends are in one module has copies: one between two modules is in neither.
    """
    known = structure.things(s)
    if structure._joins_faults(s, bond, known, lines):
        return []
    homes_of = [_module_of(s, homes, end.get("living", end.get("line"))) for end in bond["joins"]]
    if any(m is None for m in homes_of) or homes_of[0]["id"] != homes_of[1]["id"]:
        return []
    by_module = []
    for end in bond["joins"]:
        name = end.get("living", end.get("line"))
        copies = _copies_by_module(s, pairs, homes, name)
        moved = {}
        for module_id, (other, sense) in copies.items():
            if "living" in end:
                if other not in known or known[other][0] != "living_members":
                    continue
                run = structure._run_length(s, known[other][1], lines)
                if run is None:
                    continue
                moved[module_id] = {"living": other, "at_m": end["at_m"]}  # each copy starts where its first does, so the distance is the same
            elif other in lines:
                moved[module_id] = {"line": other, "at_m": end["at_m"] if sense > 0 else round(lines[other].path.length - end["at_m"], 6)}
        by_module.append(moved)
    here = homes_of[0]["id"]
    return [([by_module[0][m], by_module[1][m]], m, here) for m in by_module[0] if m in by_module[1] and m != here]


def _bonded_with_copies(s: Structure, bond: dict) -> tuple[dict, dict | None]:
    """A bond and its copies between the copies of what it joins, by id (for `_put`), and which is whose copy as it is to be."""
    pairs, homes, known = _pairs(s), structure.home(s), structure.things(s)
    lines = {m.id: structure.as_filed(m) for m in s.lines}
    things = {bond["id"]: ("bonds", bond, None)}
    kept = {}
    for other, _ in pairs.get(bond["id"], ()):
        if other in known and known[other][0] == "bonds":
            first = (known[other][1].get("joins") or [{}])[0]
            module = _module_of(s, homes, first.get("living", first.get("line")))
            if module is not None:
                kept[module["id"]] = other
    carried = _carried_bond(s, bond, pairs, homes, lines)
    if not carried and not kept:
        return things, None
    taken, group = set(known) | {bond["id"]}, [(bond["id"], 1)]
    for ends, module_id, here_id in carried:
        copy_id = kept.pop(module_id, None) or _copy_id(bond["id"], here_id, module_id, taken)
        taken.add(copy_id)
        things[copy_id] = ("bonds", {**copy.deepcopy(bond), "id": copy_id, "joins": ends}, None)
        group.append((copy_id, 1))
    for other in kept.values():
        things[other] = ("bonds", None, None)
        pairs.pop(other, None)
        for likes in pairs.values():
            likes[:] = [pair for pair in likes if pair[0] != other]
    _regroup(pairs, group)
    return things, pairs


def _paired_trees(s: Structure, pairs: dict) -> dict:
    """Which living member, plant and bond is whose copy, read off a structure whose modules are true copies: the member on a copy of a line that runs where the first would be carried to, of a plant of the same kind, and its plant; then the bond between such copies."""
    probe = _replace(s, made={**s.made, "table": {"copies": pairs}})
    homes, lines = structure.home(s), {m.id: structure.as_filed(m) for m in s.lines}
    members = [m for m in s.living_members if isinstance(m, dict) and isinstance(m.get("id"), str)]
    taxon = {p.get("id"): p.get("taxon") for p in s.plants if isinstance(p, dict)}
    found = {}

    def near(a, b) -> bool:
        return (a is None and b is None) or (a is not None and b is not None and abs(a - b) <= structure.COPY_WITHIN_M)

    for member in members:
        for run, sense, there, _ in _carried_member(probe, member, pairs, homes, lines):
            other = next((m for m in members if m is not member and m.get("along") == run["along"] and near(m.get("from_m"), run["from_m"]) and near(m.get("to_m"), run["to_m"]) and m.get("side") == run["side"] and taxon.get(m.get("plant")) == taxon.get(member.get("plant"))), None)
            if other is not None:
                found.setdefault(member["id"], []).append([other["id"], sense])
                if other.get("plant") != member.get("plant") and [other.get("plant"), 1] not in found.setdefault(member.get("plant"), []):
                    found[member.get("plant")].append([other.get("plant"), 1])
    probe = _replace(s, made={**s.made, "table": {"copies": {**pairs, **found}}})
    bonds = [b for b in s.bonds if isinstance(b, dict) and isinstance(b.get("id"), str)]
    for bond in bonds:
        for ends, _, _ in _carried_bond(probe, bond, {**pairs, **found}, homes, lines):
            other = next((b for b in bonds if b is not bond and len(b.get("joins") or []) == 2 and all(e.get("living") == f.get("living") and e.get("line") == f.get("line") and near(e.get("at_m"), f.get("at_m")) for e, f in zip(b["joins"], ends))), None)
            if other is not None:
                found.setdefault(bond["id"], []).append([other["id"], 1])
    return found


def record(folder, line: dict) -> dict:
    """Add a line to the working copy's record of what happened. It does not change the design, and is not taken back."""
    try:
        return R.add(folder, line)
    except R.RecordError as error:
        raise TableError(str(error)) from None


def _options(args: list, names: dict) -> dict:
    if not all(a.startswith("--") and "=" in a for a in args):
        raise TableError("options are given as --name=value")
    given = dict(a[2:].split("=", 1) for a in args)
    if set(given) - set(names):
        raise TableError(f"takes --{', --'.join(names)}")
    return {names[key]: value for key, value in given.items()}


def _number_or_none(value: str):
    """A number as typed: a whole one stays whole."""
    if value in ("", "none", "null"):
        return None
    return int(value) if value.lstrip("-").isdigit() else float(value)


def _end(text: str) -> dict:
    """A bond's end as typed: member@at_m, or line:<line>@at_m."""
    name, _, at = text.rpartition("@")
    if not name:
        raise TableError(f"a bond's end is <member>@<at_m> or line:<line>@<at_m>, not {text!r}")
    return {"line": name[5:], "at_m": float(at)} if name.startswith("line:") else {"living": name, "at_m": float(at)}


def watch(folder, every: float = 0.25, say=print) -> None:
    """Keep the notes beside a working copy fresh, until stopped."""
    while True:
        try:
            if not N.fresh(folder):
                found = look(folder)
                tally = "; ".join(f"{c['id']} " + ", ".join(f"{n} {w}" for w, n in c["lines"].items() if n) for c in found["checks"] if "lines" in c)
                say(f"{_now()}  looked in {found['took_s']:.2f} s: {tally}")
        except (StructureError, OSError, ValueError) as error:  # a folder caught half written is whole again on the next look
            say(f"{_now()}  not yet: {error}")
        time.sleep(every)


if __name__ == "__main__":
    args = sys.argv[1:]
    try:
        if len(args) in (3, 4) and args[0] == "start" and args[3:] in ([], ["--again"]):
            print(json.dumps(structure.summary(start(args[1], args[2], replace=bool(args[3:]))), indent=1))
        elif len(args) in (2, 3, 4) and args[0] in ("look", "said") and all(a.startswith("--phase=") or a == "--more" for a in args[2:]) and sum(a.startswith("--phase=") for a in args[2:]) <= 1 and args[2:].count("--more") <= 1:
            year = next((a[len("--phase="):] for a in args[2:] if a.startswith("--phase=")), None)
            if year is not None and year not in structure.phase_years(read(args[1])):
                raise TableError(f"{year!r} is not a phase of {read(args[1]).name}: its phases are {', '.join(structure.phase_years(read(args[1]))) or 'none'}")
            print(in_words(look(args[1]) if args[0] == "look" else looked(args[1]), phase=year, more="--more" in args[2:]))
        elif len(args) == 2 and args[0] == "counts":
            s = read(args[1])
            print(C.in_words(s, C.check(s, args[1])[2]))
        elif len(args) == 3 and args[0] == "planted":
            print("changed: " + ", ".join(planted(args[1], None if args[2] in ("-", "none") else args[2])))
            print(C.in_words(read(args[1]), C.check(read(args[1]), args[1])[2]))
        elif len(args) == 2 and args[0] == "watch":
            watch(args[1])
        elif len(args) == 7 and args[0] == "nudge":
            print("changed: " + ", ".join(nudge(args[1], args[2], int(args[3]), args[4:7])))
            print(in_words(look(args[1])))
        elif len(args) >= 3 and args[0] == "string" and all(a.startswith("--") and "=" in a for a in args[3:]):
            given = dict(a[2:].split("=", 1) for a in args[3:])
            names = {"side": "side", "off": "off_m", "diameter": "diameter_mm", "from": "from_m", "to": "to_m"}
            if set(given) - set(names) - {"id"}:
                raise TableError(f"string takes --{', --'.join(list(names) + ['id'])}")
            fields = {names[key]: (value if key == "side" else float(value)) for key, value in given.items() if key != "id"}
            print("changed: " + ", ".join(string(args[1], args[2], cable_id=given.get("id"), **fields)))
            print(in_words(look(args[1])))
        elif len(args) == 3 and args[0] in ("unstring", "unplant"):
            print("changed: " + ", ".join((unstring if args[0] == "unstring" else unplant)(args[1], args[2])))
            print(in_words(look(args[1])))
        elif len(args) >= 6 and args[0] == "plant":
            given = _options(args[6:], {"stock-diameter": "diameter_mm", "stock-length": "length_m", "stock-age": "age_years", "cut": "cut"})
            cut = given.pop("cut", None)
            stock = {key: _number_or_none(value) for key, value in given.items()} or None
            print("changed: " + ", ".join(plant(args[1], args[2], args[3], args[4], args[5], stock=stock, cut=cut)))
            print(in_words(look(args[1])))
        elif len(args) == 5 and args[0] == "phase":
            print("changed: " + ", ".join(phase(args[1], args[2], int(args[3]), args[4])))
            print(in_words(look(args[1])))
        elif len(args) >= 5 and args[0] == "train":
            given = _options(args[5:], {"from": "from_m", "to": "to_m", "side": "side", "gap": "gap_m", "after": "after", "tie": "tie_every_m", "counts": "counts"})
            fields = {key: (_number_or_none(value) if key in ("from_m", "to_m", "gap_m", "tie_every_m") else value) for key, value in given.items()}
            if "counts" in fields:
                diameter, _, by_phase = fields["counts"].partition("@")
                fields["counts"] = (_number_or_none(diameter), by_phase)
            print("changed: " + ", ".join(train(args[1], args[2], args[3], args[4], **fields)))
            print(in_words(look(args[1])))
        elif len(args) >= 5 and args[0] == "bond":
            given = _options(args[5:], {"how": "how", "held": "held_by", "bark": "bark", "plan": "plan", "test": "test"})
            steps = [dict(zip(("state", "by"), step.split("@", 1))) for step in given.get("plan", "").split(",") if step]
            for step in steps:
                if step.get("state") == "tested" and "test" in given:
                    step["test"] = {"what": given["test"]}
            print("changed: " + ", ".join(bond(args[1], args[2], [_end(args[3]), _end(args[4])], given.get("how"), given.get("held_by"), given.get("bark"), steps)))
            print(in_words(look(args[1])))
        elif len(args) == 3 and args[0] in ("untrain", "unbond", "unphase"):
            kind = {"untrain": "living_members", "unbond": "bonds", "unphase": "phases"}[args[0]]
            print("changed: " + ", ".join(take(args[1], kind, args[2])))
            print(in_words(look(args[1])))
        elif len(args) == 3 and args[0] == "record":
            print(json.dumps(record(args[1], json.loads(args[2]))))
        elif len(args) == 2 and args[0] == "back":
            print("changed: " + ", ".join(back(args[1])))
            print(in_words(look(args[1])))
        elif len(args) == 3 and args[0] == "freeze":
            print(json.dumps(structure.summary(freeze(args[1], args[2])), indent=1))
        else:
            sys.exit(__doc__[__doc__.index("    python -m") :])
    except (StructureError, TableError, R.RecordError, json.JSONDecodeError, KeyboardInterrupt) as error:
        sys.exit(str(error))
