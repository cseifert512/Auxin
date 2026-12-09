"""How a check speaks: notes about named things, written beside the structure they are about.

A check reads a structure, answers one question, and gives back notes. It never changes the
structure. Every check speaks in this one form, so that whatever shows a structure (Blender, a
page, an agent reading the file) shows every check's answers the same way, and a check can be
thrown away for a better one without anything else changing.

    <structure folder>/notes.json
        schema   "bower.notes/1"
        of       the state of the structure these notes are about (`state`). Notes about any
                 other state are stale, and `fresh` says so
        took_s   how long every check together took
        checks   each check that was run: its id, the question it asks, the book it leaned on,
                 and how many things it found fine, costly, impossible or could not say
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
        paint    for each line, what is said at each step along it (`step_m` apart), one
                 letter a step: f fine, c costs, n no, u unknown. This is what colours a
                 line where it is tight, and not the whole of it
        voices   for each check that lives outside this code and answers by command
                 (bower/voices.py): whether it answered for this state, and how long it took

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


def note(check: str, about, says: str, text: str, figures: dict | None = None, rests_on=(), moves=()) -> dict:
    if says not in SAYS:
        raise ValueError(f"a note says one of {SAYS}, not {says!r}")
    about = [about] if isinstance(about, str) else list(about)
    return {"check": check, "about": about, "says": says, "text": text, "figures": figures or {}, "rests_on": [f.cited() for f in rests_on], "moves": list(moves)}


def state(folder) -> str:
    """The state of a structure folder: one hash of its two files."""
    folder, h = Path(folder), hashlib.sha256()
    for name in (STRUCTURE_FILE, TIMBER_FILE):
        h.update((folder / name).read_bytes())
    return h.hexdigest()


def rests_on_a_guess(note_: dict) -> bool:
    """Whether any figure a note's answer rests on is a guess."""
    return any(isinstance(f, dict) and f.get("status") == "guess" for f in note_.get("rests_on", []))


def record(folder, checks: list, notes: list, paint: dict, took_s: float, voices: dict | None = None) -> dict:
    """notes.json for these answers about the folder as it stands."""
    order = {word: n for n, word in enumerate(PRESSING)}
    out = {
        "schema": SCHEMA,
        "of": state(folder),
        "took_s": round(took_s, 3),
        "checks": checks,
        "notes": sorted(({**n, "guess": rests_on_a_guess(n)} for n in notes), key=lambda n: (order[n["says"]], n["check"], n["about"])),
        "paint": paint,
    }
    if voices is not None:
        out["voices"] = voices
    return out


def write(folder, checks: list, notes: list, paint: dict, took_s: float, voices: dict | None = None) -> dict:
    out = record(folder, checks, notes, paint, took_s, voices)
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
    """Whether the notes beside a structure are about the structure as it now stands."""
    notes = read(folder) if notes is None else notes
    return notes is not None and notes.get("of") == state(folder)


def said_along(paint: dict, line_id: str) -> tuple[float, list]:
    """What is said along one line: the step between answers, and the answers start to end."""
    entry = paint.get(line_id)
    if not entry:
        return 0.0, []
    return entry["step_m"], [WORD[letter] for letter in entry["says"]]
