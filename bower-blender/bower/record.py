"""The record: what happened to a structure, kept beside the design and never in it.

    <structure folder>/record.jsonl    one line for each thing seen or measured, added to and
                                       never rewritten

The design (structure.json) says what is meant. The record says what was found: a girth taped
on a date, a join seen to have grown over, a test. Each line is about one living member or one
bond of the structure, by its id, and says when (`on`, a date, YYYY-MM-DD) and how it was known
(`by`: tape, seen, cut, or another word). Then either

    a measurement   `diameter_mm` of a living member, `at_m` along it
    a state         of a bond, one of SEEN: held, grown_over and parted are all anyone can see
                    without cutting a join open. merged_wood and shared_ring show only in a cut
                    section, so they are refused unless the line says it was cut (`by`: cut).
                    tested is refused unless it names its test (`test`: what, result, source)

A line may carry a `note` in words. A line that is refused is not written, and a file with a
refused line in it is not read. A frozen copy carries the record as it stood when it was
frozen, and nothing is added to it.

Pure Python (no bpy).

    python -m bower.record <folder>                  says what the record holds
    python -m bower.record <folder> '<json line>'    adds a line, or says why not
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

from . import structure
from .structure import Structure

RECORD_FILE = "record.jsonl"
SEEN = ("held", "grown_over", "parted", "tested", "merged_wood", "shared_ring")
CUT_ONLY = ("merged_wood", "shared_ring")  # what only a cut section shows


class RecordError(ValueError):
    """A line the record will not take, or a record that cannot be read. The message lists every fault found."""


def _words(x) -> bool:
    return isinstance(x, str) and bool(x.strip())


def line_faults(line, s: Structure | None = None) -> list[str]:
    """Everything wrong with one line of the record, in words; against the structure it is about where one is given."""
    if not isinstance(line, dict):
        return ["a line of the record is a set of named values"]
    out = []
    try:
        date.fromisoformat(line.get("on"))
        if len(line["on"]) != 10:
            raise ValueError
    except (TypeError, ValueError):
        out.append(f"on {line.get('on')!r}: a line says the day it is about, as YYYY-MM-DD")
    if not _words(line.get("about")):
        out.append("a line says what it is about: a living member or a bond, by its id")
    if not _words(line.get("by")):
        out.append("a line says how it was known (by): tape, seen, cut, or another word")
    measured, state = "diameter_mm" in line, "state" in line
    if measured == state:
        return out + ["a line is a measurement (diameter_mm, at_m) or a state of a bond (state), and one of them only"]
    known = structure.things(s) if s is not None else {}
    kind = known.get(line.get("about"), (None,))[0]
    if measured:
        d, at = line.get("diameter_mm"), line.get("at_m")
        if not (structure._number(d) and d > 0):
            out.append("diameter_mm is a thickness above nothing")
        if not (structure._number(at) and at >= 0):
            out.append("at_m is how far along the member it was measured, nought or more")
        if s is not None and kind != "living_members":
            out.append(f"{line.get('about')!r} is not a living member of {s.name}: a thickness is measured on a stem")
        elif s is not None and structure._number(at):
            run = structure._run_length(s, known[line["about"]][1], {m.id: structure.as_filed(m) for m in s.lines})
            if run is not None and at > run + structure.ON_LINE_M:
                out.append(f"at_m {at} is off {line['about']}, which runs {run:.3f} m")
        return out
    state = line.get("state")
    if state not in SEEN:
        out.append(f"state {state!r} is not one of {SEEN}")
    elif state in CUT_ONLY and line.get("by") != "cut":
        out.append(f"{state} shows only in a cut section, and this line does not say the join was cut (by: cut)")
    elif state == "tested":
        test = line.get("test")
        if not (isinstance(test, dict) and all(_words(test.get(key)) for key in ("what", "result", "source"))):
            out.append("tested names its test: what it was, its result and its source (test: {what, result, source})")
    if s is not None and kind != "bonds":
        out.append(f"{line.get('about')!r} is not a bond of {s.name}: a state is a bond's")
    return out


def read(folder, s: Structure | None = None) -> list[dict]:
    """The lines of a folder's record, in the order they were added; none where it has no record. Refused, in words, where any line is."""
    path = Path(folder) / RECORD_FILE
    if not path.exists():
        return []
    out, wrong = [], []
    for n, text in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not text.strip():
            continue
        try:
            line = json.loads(text)
        except json.JSONDecodeError as error:
            wrong.append(f"line {n}: is not JSON ({error.msg})")
            continue
        wrong += [f"line {n}: {fault}" for fault in line_faults(line, s)]
        out.append(line)
    if wrong:
        raise RecordError(f"{Path(folder).name}/{RECORD_FILE}: " + "; ".join(wrong))
    return out


def add(folder, line: dict) -> dict:
    """Add a line to the record of the structure in a folder, at its end. Refused, in words, where the line is wrong or the structure is a frozen copy."""
    s = structure.read(folder, sound=False)
    if s.made.get("table", {}).get("frozen"):
        raise RecordError(f"{s.name}: is a frozen copy, which carries the record as it stood. What happens is added to the working copy")
    wrong = line_faults(line, s)
    if wrong:
        raise RecordError(f"{s.name}: " + "; ".join(wrong))
    read(folder, s)  # a record that is already wrong is not added to
    with open(Path(folder) / RECORD_FILE, "a", encoding="utf-8", newline="\n") as record:
        record.write(json.dumps(line, separators=(",", ":"), ensure_ascii=False) + "\n")
    return line


if __name__ == "__main__":
    args = sys.argv[1:]
    try:
        if len(args) == 1:
            s = structure.read(args[0], sound=False)
            print(json.dumps(read(args[0], s), indent=1))
        elif len(args) == 2:
            print(json.dumps(add(args[0], json.loads(args[1]))))
        else:
            sys.exit(__doc__[__doc__.index("    python -m") :])
    except (RecordError, structure.StructureError, json.JSONDecodeError) as error:
        sys.exit(str(error))
