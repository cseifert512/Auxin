"""What counts as structure in each year: worked out from the design and the record, never written in.

A phase does not list what counts as structure. It is worked out here, two ways, so that it can
never disagree with the living members and bonds it follows from:

    as planned    what the design hopes for. A living member counts from the phase by which its
                  `counts` is due and every bond it is an end of is planned as tested (a plan
                  step `tested` by that phase or earlier). A bond planned to part stops counting
                  from the phase it parts by. A member that is an end of no bond counts for
                  nothing in any phase: nothing can pass load to it
    as recorded   what may be claimed. A member counts at a phase only where the record
                  (bower/record.py) says every bond it is an end of was tested on or before the
                  phase's date, and parted on none, and the last day it was measured on or
                  before that date every measurement reached its `counts` thickness

A phase's date is the planting date (`planted_on` in structure.json) and as many years on as the
phase's year. With no planting date no phase has a date, and nothing in the record can be set
against one: as recorded, nothing counts in any phase, and a note says why.

"As planned" is never a claim about a stem. Every note here says so: nothing may be claimed of a
stem until a test is recorded.

Holds no plant figure: whether a stem will be that thick, or a join take, is the plants' to say.

Pure Python (no bpy).
"""
from __future__ import annotations

from datetime import date

from . import notes as N
from . import record as R
from . import structure
from .structure import Structure

PLANNED = "counts.planned"
RECORDED = "counts.recorded"
ASKS_PLANNED = "From which year does each stem count as structure, as planned?"
ASKS_RECORDED = "Which stems may be claimed as structure in each year, from the record?"
HOPE = "As planned is what the design hopes for: nothing may be claimed of a stem until a test is recorded."


def _members(s: Structure) -> dict:
    return {m["id"]: m for m in s.living_members if isinstance(m, dict) and isinstance(m.get("id"), str)}


def bonds_of(s: Structure) -> dict:
    """The bonds each living member is an end of, by member id."""
    out = {}
    for bond in s.bonds:
        if not isinstance(bond, dict) or not isinstance(bond.get("joins"), list):
            continue
        for end in bond["joins"]:
            if isinstance(end, dict) and isinstance(end.get("living"), str):
                out.setdefault(end["living"], []).append(bond)
    return out


def phase_dates(s: Structure) -> dict:
    """Each phase's date, by its id: the planting date and as many years on as its year. Empty where there is no planting date."""
    planted = structure.planting_date(s.planted_on)
    if planted is None:
        return {}
    out = {}
    for phase_id, year in structure.phase_years(s).items():
        try:
            out[phase_id] = planted.replace(year=planted.year + year)
        except ValueError:  # planted on the 29th of February: the 28th in a year that has none
            out[phase_id] = planted.replace(year=planted.year + year, day=28)
    return out


def _tested_span(bond: dict, years: dict) -> tuple[int | None, int | None]:
    """The year a bond's plan has it tested by, and the year it parts by: each None where the plan does not say."""
    tested = parted = None
    for step in bond.get("plan") or []:
        if not isinstance(step, dict) or step.get("by") not in years:
            continue
        if step.get("state") == "tested" and tested is None:
            tested = years[step["by"]]
        elif step.get("state") == "parted":
            parted = years[step["by"]]
    return tested, parted


def planned(s: Structure) -> dict:
    """The living members that count as structure in each phase as planned: {phase id: [member ids]}."""
    years, joined = structure.phase_years(s), bonds_of(s)
    out = {p: [] for p in years}
    for mid, member in _members(s).items():
        counts = member.get("counts") if isinstance(member.get("counts"), dict) else None
        if counts is None or counts.get("by") not in years or not joined.get(mid):
            continue
        spans = [_tested_span(bond, years) for bond in joined[mid]]
        if any(tested is None for tested, _ in spans):
            continue
        start = max([years[counts["by"]]] + [tested for tested, _ in spans])
        stop = min([parted for _, parted in spans if parted is not None], default=None)
        for phase_id, year in years.items():
            if year >= start and (stop is None or year < stop):
                out[phase_id].append(mid)
    return out


def _bond_tested_by(lines: list, bond_id: str, day: date) -> bool:
    on = [line for line in lines if line.get("about") == bond_id and "state" in line and date.fromisoformat(line["on"]) <= day]
    return any(line["state"] == "tested" for line in on) and not any(line["state"] == "parted" for line in on)


def _thick_enough_by(lines: list, member_id: str, threshold: float, day: date) -> bool:
    measured = [line for line in lines if line.get("about") == member_id and "diameter_mm" in line and date.fromisoformat(line["on"]) <= day]
    if not measured:
        return False
    last = max(line["on"] for line in measured)
    return all(line["diameter_mm"] >= threshold for line in measured if line["on"] == last)


def recorded(s: Structure, lines: list) -> dict:
    """The living members that may be claimed as structure in each phase, from the record: {phase id: [member ids]}. Empty lists where there is no planting date."""
    years, dates, joined = structure.phase_years(s), phase_dates(s), bonds_of(s)
    out = {p: [] for p in years}
    if not dates:
        return out
    for mid, member in _members(s).items():
        counts = member.get("counts") if isinstance(member.get("counts"), dict) else None
        threshold = counts.get("diameter_mm") if counts else None
        if not structure._number(threshold) or not joined.get(mid):
            continue
        for phase_id, day in dates.items():
            if all(_bond_tested_by(lines, bond.get("id"), day) for bond in joined[mid]) and _thick_enough_by(lines, mid, threshold, day):
                out[phase_id].append(mid)
    return out


def table_of(s: Structure, lines: list) -> dict:
    """notes.json's `counts`: for each phase, the members that count as planned and as recorded, and the phase's date (None with no planting date)."""
    plan, kept, dates = planned(s), recorded(s, lines), phase_dates(s)
    return {p: {"planned": plan[p], "recorded": kept[p], "on": dates[p].isoformat() if p in dates else None} for p in structure.phase_years(s)}


def check(s: Structure, folder=None, lines: list | None = None) -> tuple[list, list, dict]:
    """Which year each living member counts as structure from, as planned, as notes; then the counts by phase.

    `lines` is the record, read from `folder` where it is not given. A record that cannot be read
    is told as a note, and then nothing counts as recorded.
    """
    notes, said = [], {word: 0 for word in N.SAYS}
    if lines is None:
        try:
            lines = R.read(folder, s) if folder is not None else []
        except R.RecordError as error:
            lines = []
            notes.append(N.note(RECORDED, [], "unknown", f"The record cannot be read, so nothing in it can be set against a year and no stem may be claimed as structure: {error}"))
    members, years, joined = _members(s), structure.phase_years(s), bonds_of(s)
    by_year = {year: phase_id for phase_id, year in years.items()}
    plan = planned(s)
    first = {mid: next((p for p in years if mid in plan[p]), None) for mid in members}
    kept = recorded(s, lines)
    first_kept = {mid: next((p for p in years if mid in kept[p]), None) for mid in members}
    name = {p["id"]: p.get("name", p["id"]) for p in s.phases if isinstance(p, dict) and isinstance(p.get("id"), str)}
    folder_word = str(folder) if folder is not None else s.name

    for mid, member in members.items():
        counts = member.get("counts") if isinstance(member.get("counts"), dict) else None
        if counts is None:
            said["unknown"] += 1
            notes.append(N.note(PLANNED, mid, "unknown", f"Nothing says how thick it must be or by when (counts), so nothing says when it counts as structure. {HOPE}", moves=[{"words": "Give it the thickness it must reach and the phase by which (counts)."}]))
            continue
        if counts.get("by") not in years:
            said["unknown"] += 1
            notes.append(N.note(PLANNED, mid, "unknown", f"Its counts is due by {counts.get('by')!r}, which is not a phase, so nothing says when it counts as structure. {HOPE}"))
            continue
        if not joined.get(mid):
            said["no"] += 1
            notes.append(N.note(PLANNED, mid, "no", f"It is joined to nothing, so nothing can pass load to it and it cannot count as structure in any year. {HOPE}", {"bonds": []},
                                moves=[{"do": "bond", "living": mid, "words": f"Bond it to a stem or a timber it meets: python -m bower.table bond {folder_word} <bond id> {mid}@<at_m> <member or line:<line>>@<at_m> --how= --held= --bark= --plan=<state>@<phase>,..."}]))
            continue
        bonds = sorted(bond.get("id") for bond in joined[mid])
        if first[mid] is None:
            never = [bond.get("id") for bond in joined[mid] if _tested_span(bond, years)[0] is None]
            said["no"] += 1
            why = f"{', '.join(never)} {'is' if len(never) == 1 else 'are'} never planned as tested" if never else "its bonds are planned to part before it is due"
            notes.append(N.note(PLANNED, mid, "no", f"It never counts as structure, as planned: {why}. {HOPE}", {"bonds": bonds},
                                moves=[{"words": "Plan each of its bonds to be tested, by the phase it is to count from (a tested step in the bond's plan, naming its test)."}]))
            continue
        said["fine"] += 1
        p = first[mid]
        waits = [f"its {counts['diameter_mm']:g} mm is due by {counts['by']}"] + [f"{bond.get('id')} is planned as tested by {by_year[_tested_span(bond, years)[0]]}" for bond in joined[mid]]
        claimed = f"As recorded it counts from {first_kept[mid]}." if first_kept[mid] else "As recorded it counts in no year yet."
        notes.append(N.note(PLANNED, mid, "fine", f"It counts as structure from {p} ({name.get(p, p)}), as planned: {', and '.join(waits)}. {HOPE} {claimed}",
                            {"phase": p, "from": p, "recorded_from": first_kept[mid], "bonds": bonds, "diameter_mm": counts["diameter_mm"]}, phase=p))
    checks = [{"id": PLANNED, "asks": ASKS_PLANNED, "book": None, "stems": said}] if members else []
    if members and s.planted_on is None:
        checks.append({"id": RECORDED, "asks": ASKS_RECORDED, "book": None})
        notes.append(N.note(RECORDED, [], "unknown", "No planting date is given (planted_on), so no year has a date and nothing in the record can be set against one: as recorded, no stem may be claimed as structure in any year.",
                            moves=[{"do": "planted", "words": f"Give the day it was planted: python -m bower.table planted {folder_word} YYYY-MM-DD"}]))
    return checks, notes, table_of(s, lines)


def in_words(s: Structure, table: dict) -> str:
    """The counts by phase as a small table, with what "as planned" may and may not be taken to say."""
    names = {p["id"]: p.get("name", "") for p in s.phases if isinstance(p, dict) and isinstance(p.get("id"), str)}
    years = structure.phase_years(s)
    out = ["What counts as structure in each year.", HOPE]
    out.append(f"Planted on {s.planted_on}." if s.planted_on else "No planting date is given, so no year has a date, and as recorded no stem counts in any year.")
    rows = [("year", "phase", "date", "as planned (hoped for)", "as recorded (may be claimed)")]
    for phase_id, entry in table.items():
        rows.append((str(years.get(phase_id, "?")), f"{phase_id} {names.get(phase_id, '')}".strip(), entry.get("on") or "-", ", ".join(entry["planned"]) or "-", ", ".join(entry["recorded"]) or "-"))
    widths = [max(len(row[k]) for row in rows) for k in range(5)]
    out += ["  ".join(cell.ljust(width) for cell, width in zip(row, widths)).rstrip() for row in rows]
    if not table:
        out.append("It has no phases, so there is no year to count in.")
    return "\n".join(out)
