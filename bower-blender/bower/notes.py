"""How a check speaks: notes about named things, written beside the structure they are about.

A check reads a structure, answers one question, and gives back notes. It never changes the
structure. Every check speaks in this one form, so that whatever shows a structure (Blender, a
page, an agent reading the file) shows every check's answers the same way, and a check can be
thrown away for a better one without anything else changing.

    <structure folder>/notes.json
        schema   "bower.notes/1"
        of       the state of the structure these notes are about (`state`). Notes about any
                 other state are stale, and `fresh` says so
        record_of  the sha256 of the record beside it (record.jsonl, bower/record.py) these notes
                 were written with, or null where there was none. What counts as structure by the
                 record is in the notes, so notes about another record are stale too
        took_s   how long every check together took
        checks   each check that was run: its id, the question it asks, the book it leaned on,
                 and how many things it found fine, costly, impossible or could not say. A check
                 may carry `more`: plain sentences that every one of its answers rests on, said
                 once here and not under each note (left out where none): printed only when asked
                 for, under the check's question
        notes    what is worth telling, most pressing first. Each:
            check      which check says so
            about      the things it is about, by ID. Copies of one module share one note
            says       fine | costs | no | unknown
            text       the answer in plain words, with its numbers
            figures    the numbers alone, for a program to read
            rests_on   the figures of the book the answer leans on, each with its status
            moves      what would change the answer: each has words, and what to do in a form
                       a hand or an agent can carry out
            guess      true where any figure the answer rests on is a guess. Worked out when
                       the notes are gathered, so it holds for every check alike
            more       plain sentences, the evidence behind a short text (left out where none):
                       printed only when asked for
            phase      the phase (by id) the note is about, where it is about one year; left out
                       where it is not about a year
            measure    true where the note measures and does not judge (which months a planting
                       is in leaf): there is no pass mark for it. Its `says` is fine in the file,
                       so a reader that does not know the key is not misled into alarm, but it is
                       shown as [measure], counted apart ("1 measured", never "1 fine") and paints
                       nothing. Left out where the note judges
            rows       lines of text of one fixed width (a calendar of months), printed under the
                       note as they are, without --more. Left out where there is no table
        paint    for each line, what is said at each step along it (`step_m` apart), one
                 letter a step: f fine, c costs, n no, u unknown. This is what colours a
                 line where it is tight, and not the whole of it
        voices   for each check that lives outside this code and answers by command
                 (bower/voices.py): whether it answered for this state, and how long it took
        meetings where the timbers meet, as the meetings check found them for this state
                 (bower/meetings.py `find`), written by the table so that whatever shows the
                 structure, and the voices, need not search again
        green_wood  where a voice sends one, its `green_wood` object, copied unchanged
        paint_by_check  each check's own paint, kept apart from the merged `paint`: {check id: {thing id:
                 {"step_m", "says"}}}. A source that runs several checks with one paint is kept under one
                 name for them all (the making checks under "making"); a voice's paint goes under the
                 check each painted thing names (its entry's "check"), or, where any entry names none,
                 under "voice.<id>". Years are not kept apart by check: `paint_by_phase` is merged only
        offers   every move a note offers with a command, numbered from 1 in the order of the notes:
                 {"n", "note" (its place in `notes`), "command", "words"}; the move itself carries its
                 "n" too. `python -m bower.table take <folder> <n>` makes it while these notes are fresh

and, where the structure has phases:

        phases          the structure's phases, each its id, name and year
        paint_by_phase  for each phase, paint as above for that year alone. What is shown for a
                        year is `paint` merged with that year's entry (`paint_for`), the most
                        pressing answer kept at each step. A bond is painted as one letter with
                        step_m 0
        stems           how thick the plants' voice says each living member is at each phase:
                        {member: {phase: {"low_mm", "high_mm", "from": observed | grown | null}}}
        counts          what counts as structure at each phase, as planned and as recorded
                        (bower/counts.py): {phase: {"planned": [...], "recorded": [...], "on"}}

`says` has four words because whether a thing can be made is not yes or no:

    fine      as the line makes things by default
    costs     can be made, but not by default: say what it takes
    no        outside everything the book holds
    unknown   the book has nothing to answer with. This is an answer, and it is never
              rounded up to fine

Pure Python (no bpy).
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .structure import STRUCTURE_FILE, TIMBER_FILE

RECORD_FILE = "record.jsonl"  # bower/record.py's, named here so that notes need not read the record

SCHEMA = "bower.notes/1"
NOTES_FILE = "notes.json"
SAYS = ("fine", "costs", "no", "unknown")
PRESSING = ("no", "costs", "unknown", "fine")  # the order notes are told in
LETTER = {"fine": "f", "costs": "c", "no": "n", "unknown": "u"}
WORD = {letter: word for word, letter in LETTER.items()}


def worst(says) -> str:
    """The most pressing of several answers."""
    says = list(says)
    return next((word for word in PRESSING if word in says), "fine")


def note(check: str, about, says: str, text: str, figures: dict | None = None, rests_on=(), moves=(), phase: str | None = None) -> dict:
    if says not in SAYS:
        raise ValueError(f"a note says one of {SAYS}, not {says!r}")
    about = [about] if isinstance(about, str) else list(about)
    out = {"check": check, "about": about, "says": says, "text": text, "figures": figures or {}, "rests_on": [f.cited() for f in rests_on], "moves": list(moves)}
    if phase is not None:
        out["phase"] = phase
    return out


def state(folder) -> str:
    """The state of a structure folder: one hash of its two files."""
    folder, h = Path(folder), hashlib.sha256()
    for name in (STRUCTURE_FILE, TIMBER_FILE):
        h.update((folder / name).read_bytes())
    return h.hexdigest()


def record_state(folder) -> str | None:
    """The state of a folder's record: the sha256 of record.jsonl's bytes, or None where it has none. Kept apart from `state`, which the voices work out too."""
    path = Path(folder) / RECORD_FILE
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def rests_on_a_guess(note_: dict) -> bool:
    """Whether any figure a note's answer rests on is a guess."""
    return any(isinstance(f, dict) and f.get("status") == "guess" for f in note_.get("rests_on", []))


YEARLY = ("phases", "paint_by_phase", "stems", "counts")  # written only where there is something to say of the years


def checks_out_of_shape(checks) -> str:
    """Why a list of checks cannot be written, or nothing where it can: each has an id and the question it asks, and its `more`, where it has one, is a list of plain sentences."""
    if not isinstance(checks, list) or not all(isinstance(c, dict) and isinstance(c.get("id"), str) and isinstance(c.get("asks"), str) for c in checks):
        return "each check has an id and the question it asks"
    for c in checks:
        if "more" in c and not (isinstance(c["more"], list) and all(isinstance(x, str) for x in c["more"])):
            return f"the more of check {c['id']} is a list of plain sentences, or is left out"
    return ""


def record(folder, checks: list, notes: list, paint: dict, took_s: float, voices: dict | None = None, *, of: str | None = None, record_of=False, **yearly) -> dict:
    """notes.json for these answers about the folder as it stands. `yearly` is any of YEARLY. `of` and `record_of`, where given, are the states already read (the folder is not read again for them)."""
    wrong = checks_out_of_shape(checks)
    if wrong:
        raise ValueError(wrong)
    order = {word: n for n, word in enumerate(PRESSING)}
    out = {
        "schema": SCHEMA,
        "of": state(folder) if of is None else of,
        "record_of": record_state(folder) if record_of is False else record_of,
        "took_s": round(took_s, 3),
        "checks": checks,
        "notes": sorted(({**n, "guess": rests_on_a_guess(n)} for n in notes), key=lambda n: (order[n["says"]], n["check"], n["about"])),
        "paint": paint,
    }
    if voices is not None:
        out["voices"] = voices
    wrong = sorted(set(yearly) - set(YEARLY))
    if wrong:
        raise ValueError(f"notes.json says of the years only {YEARLY}, not {wrong}")
    out.update({key: yearly[key] for key in YEARLY if yearly.get(key)})
    return out


def write(folder, checks: list, notes: list, paint: dict, took_s: float, voices: dict | None = None, **yearly) -> dict:
    out = record(folder, checks, notes, paint, took_s, voices, **yearly)
    (Path(folder) / NOTES_FILE).write_bytes((json.dumps(out, indent=1) + "\n").encode("utf-8"))
    return out


def read(folder) -> dict | None:
    """The notes beside a structure, or nothing where none have been written."""
    path = Path(folder) / NOTES_FILE
    if not path.exists():
        return None
    out = json.loads(path.read_text(encoding="utf-8"))
    if out.get("schema") != SCHEMA:
        raise ValueError(f"{path}: is not a {SCHEMA} file")
    return out


def fresh(folder, notes: dict | None = None) -> bool:
    """Whether the notes beside a structure are about the structure as it now stands, and about its record as it now stands."""
    notes = read(folder) if notes is None else notes
    return notes is not None and notes.get("of") == state(folder) and notes.get("record_of") == record_state(folder)


def said_along(paint: dict, line_id: str) -> tuple[float, list]:
    """What is said along one line: the step between answers, and the answers start to end."""
    entry = paint.get(line_id)
    if not entry:
        return 0.0, []
    return entry["step_m"], [WORD[letter] for letter in entry["says"]]
