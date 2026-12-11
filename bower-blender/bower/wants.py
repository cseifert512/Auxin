"""Is it doing what it is for? Each want of the structure, held against the figures that measure it.

A want (`s.wants`) says what the design is for, as a figure some measure gives:

    id      its name
    what    which figure (WHAT below)
    of      what it is a figure of: a cable or line, a place, a block, a foot, a bound, or the
            structure (WHAT says which)
    by      the phase (by id) it is wanted by, or null where it is wanted always
    least   the least that will do, or null
    most    the most that will do, or null
    note    words, for whoever reads it
    as      "share" on a want of cover: least and most are shares of the cable's or line's own
            length (1 is to its end), and the covered length is said against that length

A want is judged only from a measure's `figures`, never from its words: the figures every other
check and voice has already given for this state of the folder (the table passes them; this reads
nothing else of theirs). Each answers:

    fine     every value the figures allow is inside what is wanted
    no       every value the figures allow is outside it
    unknown  the figures allow both: a band (slow and fast) either side of it, or a one-sided
             figure on the side that cannot settle it. A floor (the timber alone shades 18% of the
             afternoon; leaves add to it by an amount not known) can say no to a most and never
             fine to a least; a ceiling (the furthest a plant can get) can say no to a least and
             never fine: "not ruled out". Also unknown where the measure has not answered for this
             state, naming the voice to wait for

Each answer is one line: the figure, where it came from, and the measure's own caveat. A want of
something that is not there (no such place, year or figure) is refused in words by `problems`,
which the table can call when the want is put in; `check` says unknown of it, with the same words.

The structure does not yet read wants (the table is to add the kind); until it does, `of_` reads
them from the folder's structure.json where a folder is given, as bower/blocks.py does.

A want that says no or unknown lists, under it, only offered moves tried against it, each with its
figure, the best three carried as its own moves (the same command, so the table numbers each once):
for the figures measured again here (TRIED), each offer made on a copy (`_tried`); for the rest, the
offers whose `would.against` names this want, with the figure before and after as the offering check
tried it (`_against`; for cover `cover_m_before`, `cover_m_after`, `meets`). An offer that would take
another want from held to not held says so first, with both figures, and comes after every offer
that breaks none. Where no offer was tried against it, it says so and lists none. A want is never
offered changed.

Answers in the form every check speaks (bower/notes.py): (checks, notes, paint), with no paint.
Each note is `about` the want's id and what it is of, and `at` where that has a place, so a sketch
outlines what a want that says no is of, as it does for any other no.

Pure Python (no bpy).
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

from . import notes as N
from . import structure
from .structure import Structure

CHECK = "wants.held"
ASKS = "Is it doing what it is for?"
EPS = 1e-6  # how far past a wanted figure a value may be and still be said to meet it: rounding only

BOUNDS = {"timber-alone": "lower", "trees-at-most": "upper", "structure": None}  # what `moves` and `hums` may be of: a bound, or the structure as it will be (between the two)

# each what: the measure that gives it, the voice that measure is in (None: the table's own), what it is of, its unit, and whether it needs a year
WHAT = {
    "cover": {"check": "plants.cover", "voice": "plants", "of": "cable or line", "unit": "m", "by": True,
              "reads": "how far along it the plants' routes reach by a year, slow and fast growth (by_phase slow_m, fast_m, laid on route)"},
    "sun": {"check": "sun.place", "voice": "sun", "of": "place", "unit": "h",
            "reads": "hours of direct sun at its middle on a clear midsummer day (hours_midsummer, that year's in by_phase)"},
    "shade": {"check": "sun.place", "voice": "sun", "of": "place", "unit": "share",
              "reads": "the share of a midsummer afternoon shaded at its middle, by neighbours and timber (afternoon_shaded_share, that year's in by_phase)"},
    "glue-lines": {"check": "making.count", "voice": None, "of": "structure", "unit": "glue lines",
                   "reads": "glue lines in all its ribs (glue_lines)"},
    "moves": {"check": "standing.living", "voice": "standing", "of": "bound", "unit": "mm", "by": True,
              "reads": "how far it moves at most in the kindest case that stands (lower or upper cases, move_m)"},
    "hums": {"check": "standing.living", "voice": "standing", "of": "bound", "unit": "Hz", "by": True,
             "reads": "its first natural frequency (lower or upper frequency_hz)"},
    "largest-piece": {"check": "make.travel", "voice": None, "of": "structure", "unit": "m",
                      "reads": "the longest side of its largest piece as it travels (pieces box_m)"},
    "clear-height": {"check": "place.clear", "voice": None, "of": "place", "unit": "m",
                     "reads": "the height of the lowest thing over it (clear_m)"},
    "apart": {"check": "site.blocks", "voice": None, "of": "block", "unit": "m",
              "reads": "how near the structure comes to it (nearest apart_m, or 0 where anything enters)"},
    "hold-down": {"check": "standing.feet", "voice": "standing", "of": "foot", "unit": "kN",
                  "reads": "how hard the foot must be held down at most: the worst of its own weight and of a wind (down_kn, negative where it is pulled up; the wind bare a floor, as a sheet a ceiling)"},
    "hidden": {"check": "grown.hides", "voice": "plants", "of": "block", "unit": "share", "by": True,
               "reads": "the share of the neighbour's face hidden from each eye by a year, from one grown run: with leaves in June and in January (a guess), by timber and stems alone (a floor)"},
    "flowerless-months": {"check": "gives.calendar", "voice": "gives", "of": "structure", "unit": "months",
                          "reads": "months of the year with nothing in flower (months_nothing_in_flower)"},
    "longest-timber": {"check": "making.laminate", "voice": None, "of": "structure", "unit": "m",
                       "reads": "the length of its longest timber along its own centreline, as the maker's check reads it (length_m)"},
    "gate": {"check": "make.travel", "voice": None, "of": "structure", "unit": "m", "asks": "opening_m",
             "reads": "whether every piece as it travels passes an opening (opening_m width and height): the two smaller sides of its box, either way up; its length is not limited (pieces box_m)"},
}
WHAT["in-flower"] = {"check": "gives.calendar", "voice": "gives", "of": "structure", "unit": "months", "by": True, "asks": "months",
                     "reads": "whether something the design plants and that stands is in flower in each named month, and which (flowering_by_plant; a kind put in new each year said beside, flowering_by_replanted_plant; plants not known, flowering_not_known)"}
WHAT["made-on-site"] = {"check": "site.order", "voice": "assembly", "of": "structure", "unit": "meetings",
                        "reads": "meetings put together on site, in the order of putting up (steps joins_made)"}
WHAT["canopy"] = {"check": "plants.canopy", "voice": "plants", "of": "place", "unit": "share", "by": True,
                  "reads": "the share of the place's own rectangle with timber or leaf straight over it at sitting height, by a year (by_phase any_share low and high; timber_share and leaf_share said apart); a grown run's grown.canopy where there is one"}
ASKS_INSTEAD = {"gate": "an opening", "in-flower": "months"}  # measures whose want is not a least or a most but a field of its own (WHAT[...]["asks"]): judged as "past it by at most nothing"


MEASURE_LINES = {  # each measure in one line a designer reads: what it is of, and how its figure is given
    "cover": "of a cable or line, by a year: metres of it the plants reach (or a share of its length, typed as a percent, 100% to its end)",
    "sun": "of a place: hours of direct sun at its middle on a clear midsummer day",
    "shade": "of a place: the share of a midsummer afternoon (noon to six) shaded at its middle, typed 60% or 0.6",
    "glue-lines": "of the structure: glue lines in all its curved timbers, a count",
    "moves": "of a bound (timber-alone, trees-at-most, or structure for both), by a year: how far it moves at most, in millimetres",
    "hums": "of a bound (timber-alone, trees-at-most, or structure for both), by a year: its first natural frequency, in hertz",
    "largest-piece": "of the structure: the longest side, in metres, of the box its largest piece fills as it travels",
    "clear-height": "of a place: metres from the ground to the lowest thing over it",
    "apart": "of a block (a neighbour's wall, a tree): metres between it and the nearest part of the structure",
    "hold-down": "of a foot: kilonewtons the foot must be held down by, at most, in its own weight and a steady wind",
    "hidden": "of a block, by a year: the share of its face hidden from each eye by the grown planting, typed 60% or 0.6",
    "flowerless-months": "of the structure, by a year: months of the year with nothing in flower, a count",
    "longest-timber": "of the structure: metres along its own length of its longest timber, curve and all (largest-piece is the box a piece travels in)",
    "gate": "of the structure, with --opening=<width>x<height> in metres and no least or most: every piece as it travels passes the opening (its length is not limited)",
    "in-flower": "of the structure, by a year, with --months=<months> (Dec-Feb, or December,January, or 12,1,2) and no least or most: something planted is in flower in each",
    "made-on-site": "of the structure: meetings of timbers put together on site, a count",
    "canopy": "of a place, by a year: the share of its area with timber or leaf straight over it at sitting height, typed 60% or 0.6",
}
WANT_USAGE = ("python -m bower.table want <working folder> <id> <measure> <of> [--by=<phase>] [--least=<n>] [--most=<n>] [--note=<words>]   "
              "what the design is for, as a figure a measure gives; given again, it is changed. unwant <working folder> <id> takes it away")


def usage(what: str | None = None) -> str:
    """For a want the table refuses: the want's own usage, then each measure in one line (what it is of, how its figure is given); where `what` is a measure, its line first."""
    lines = [WANT_USAGE, "The measures:"]
    order = ([what] if what in MEASURE_LINES else []) + [w for w in MEASURE_LINES if w != what]
    lines += [f"    {w:<18} {MEASURE_LINES[w]}" for w in order if w in WHAT]
    return "\n".join(lines)


# --- reading the wants ---------------------------------------------------------------------

def of_(s: Structure, folder=None) -> list:
    """The structure's wants: its own `wants` where it has them, else those in the folder's structure.json, else none."""
    own = getattr(s, "wants", None)
    if isinstance(own, list):
        return list(own)
    if folder is not None:
        try:
            record = json.loads((Path(folder) / structure.STRUCTURE_FILE).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return []
        return list(record.get("wants") or [])
    return []


def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _things(s: Structure, kind: str) -> set:
    if kind == "cable or line":
        return {m.id for m in s.lines} | {c.get("id") for c in s.cables if isinstance(c, dict)}
    if kind == "place":
        return {p.get("id") for p in s.places if isinstance(p, dict)}
    if kind == "block":
        from . import blocks
        return {b.get("id") for b in blocks.of(s)}
    if kind == "foot":
        return {f.get("id") for f in s.feet if isinstance(f, dict)}
    if kind == "bound":
        return set(BOUNDS)
    return {"structure", s.name}


def problems(s: Structure, wants: list | None = None) -> list[str]:
    """What is wrong with the structure's wants, each in words: a want of something that is not there, a year that is not one of its phases, a figure no measure gives. Empty where nothing is."""
    wants = of_(s) if wants is None else wants
    out, seen = [], set()
    for k, want in enumerate(wants):
        wid = want.get("id") if isinstance(want, dict) else None
        name = wid if isinstance(wid, str) and wid else f"want {k + 1}"
        out += [f"{name}: {p}" for p in _faults(s, want, seen)]
        if isinstance(wid, str):
            seen.add(wid)
    return out


def _faults(s: Structure, want, seen: set = frozenset()) -> list[str]:
    if not isinstance(want, dict):
        return ["a want is an object: id, what, of, by, least, most, note"]
    out = []
    wid = want.get("id")
    if not isinstance(wid, str) or not wid:
        out.append("it has no id")
    elif wid in seen:
        out.append("another want has the same id")
    what = want.get("what")
    kind = WHAT.get(what)
    if kind is None:
        out.append(f"no measure gives {what!r}: a want is one of {', '.join(WHAT)}")
    else:
        of = want.get("of")
        if of not in _things(s, kind["of"]):
            if kind["of"] == "bound":
                out.append(f"{what} is of a bound: timber-alone, trees-at-most or structure (between the two), not {of!r}")
            elif kind["of"] == "structure":
                out.append(f"{what} is of the structure: give of as \"structure\", not {of!r}")
            else:
                out.append(f"there is no {kind['of']} {of!r} in the structure" + (": a want of cover is of one cable or line, and none is of every cable at once, so give one for each" if what == "cover" else ""))
    years = structure.phase_years(s)
    by = want.get("by")
    if by is not None and by not in years:
        out.append(f"there is no phase {by!r}: the phases are {', '.join(years) or 'none'}")
    elif by is None and kind is not None and kind.get("by"):
        out.append(f"{what} is measured year by year, so it needs a year (by)" + ("" if years else ", and the structure has no phases"))
    least, most = want.get("least"), want.get("most")
    unit = kind["unit"] if kind is not None else ""
    said = lambda v: _fmt(v, "share") if unit == "share" else f"{v:g}"  # noqa: E731 - a share said as a percent
    for word, v in (("least", least), ("most", most)):
        if v is not None and not _num(v):
            out.append(f"its {word} is a number or null, not {v!r}")
    instead = ASKS_INSTEAD.get(what)
    if instead:  # a want of its own field, never a least or a most
        out += _asks_faults(what, want)
        if least is not None or most is not None:
            out.append(f"a want of {what} asks for {instead}, not a least or a most")
    elif least is None and most is None:
        out.append("it gives neither a least nor a most, so it asks for nothing")
    elif _num(least) and _num(most) and least > most:
        out.append(f"its least ({said(least)}) is more than its most ({said(most)})")
    if want.get("as") is not None:
        if want.get("as") != "share":
            out.append(f"as is \"share\" or left out, not {want.get('as')!r}")
        elif what != "cover":
            out.append("only a want of cover can be a share (of the cable's or line's own length)")
        elif any(_num(v) and not 0.0 <= v <= 1.0 for v in (least, most)):
            out.append(f"a share of its length is from 0% to 100%, not {', '.join(f'{v * 100:g}%' for v in (least, most) if _num(v) and not 0.0 <= v <= 1.0)}")  # typed with % always (the table makes a share only so)
    if unit == "share" and any(_num(v) and not 0.0 <= v <= 1.0 for v in (least, most)):
        of_what = {"hidden": "the neighbour's face", "canopy": "the place's area"}.get(what, "the afternoon")
        out.append(f"{what} is a share of {of_what}, from 0% to 100%, not {', '.join(_share_misread(v) for v in (least, most) if _num(v) and not 0.0 <= v <= 1.0)}")
    if want.get("note") is not None and not isinstance(want.get("note"), str):
        out.append("its note is words, or left out")
    return out


ASKED_FIELDS = ("opening_m", "months")  # the fields a want of its own field carries, kept on its note's figures


def _as_judged(want: dict) -> dict:
    """A want as it is judged: one of its own field (an opening) wants its figure, how far past the field, to be at most nothing; any other as it is."""
    if want.get("what") in ASKS_INSTEAD:
        return {**want, "least": None, "most": 0.0}
    return want


def _asked_words(want: dict) -> str:
    """What a want of its own field asks, in words: "every piece through an opening 0.90 m wide and 2.00 m high"."""
    if want.get("what") == "gate":
        o = want.get("opening_m") or {}
        return f"every piece through an opening {_fmt(o.get('width'), 'm')} wide and {_fmt(o.get('height'), 'm')} high"
    if want.get("what") == "in-flower":
        return f"something in flower in {_month_names(want.get('months') or [])}"
    return str(want.get("what"))


def _asks_faults(what: str, want: dict) -> list[str]:
    """What is wrong with the field a want of its own field asks for (an opening): in words; empty where nothing is."""
    if what == "in-flower":
        m = want.get("months")
        if not isinstance(m, list) or not m or not all(isinstance(x, int) and not isinstance(x, bool) and 1 <= x <= 12 for x in m):
            return ["a want of in-flower names the months, 1 to 12 or their names (--months=Dec-Feb)"]
    if what == "gate":
        o = want.get("opening_m")
        if not isinstance(o, dict) or not _num(o.get("width")) or not _num(o.get("height")):
            return ["a want of gate gives the opening, its width and height in metres (--opening=0.9x2)"]
        if o["width"] <= 0 or o["height"] <= 0:
            return [f"an opening is wider and higher than nothing, not {o['width']:g} m by {o['height']:g} m"]
    return []


def months_from(text: str) -> list[int]:
    """Months as typed, "Dec-Feb", "12,1,2", "December, January" or "dec,jan,feb": a list of month numbers in the order given, a range running on over the year's end.
    ValueError in words where one is not a month."""
    def one(word: str) -> int:
        w = word.strip().rstrip(".").lower()
        if w.isdigit() and 1 <= int(w) <= 12:
            return int(w)
        for k, name in enumerate(MONTHS):
            if len(w) >= 3 and name.lower().startswith(w):
                return k + 1
        raise ValueError(f"{word.strip()!r} is not a month: give months as names (December), their first three letters (Dec) or numbers 1 to 12, and a range as Dec-Feb")
    out = []
    for part in [p for p in re.split(r"[,;\s]+", re.sub(r"\s*[-–]\s*", "-", str(text or "").strip())) if p]:
        ends = part.split("-")
        if len(ends) == 2:
            a, b = one(ends[0]), one(ends[1])
            got = [(a - 1 + k) % 12 + 1 for k in range((b - a) % 12 + 1)]
        elif len(ends) == 1:
            got = [one(ends[0])]
        else:
            raise ValueError(f"{part!r} is not a month or a range of months (Dec-Feb)")
        out += [m for m in got if m not in out]
    if not out:
        raise ValueError("no months given: give them as Dec-Feb, or December,January,February, or 12,1,2")
    return out


def opening_from(text: str) -> dict:
    """An opening as typed, "0.9x2" (width by height, metres; "0.9 x 2" and "0.9X2" too): {"width", "height"}. ValueError in words where it is not one."""
    parts = re.split(r"\s*[xX×]\s*", str(text or "").strip().removesuffix("m").strip())
    try:
        w, h = (float(p.strip().removesuffix("m")) for p in parts)
    except ValueError:
        raise ValueError(f"an opening is its width and height in metres, typed 0.9x2, not {text!r}") from None
    if not (w > 0 and h > 0 and math.isfinite(w) and math.isfinite(h)):
        raise ValueError(f"an opening is wider and higher than nothing, not {text!r}")
    return {"width": w, "height": h}


def _share_misread(v: float) -> str:
    """A share out of range in words: a bare number over 1 is read as that many wholes, so 60 is 6000%; said with how to type what was likely meant."""
    if 1.0 < v <= 100.0:
        return f"{v * 100:g}% (a number without % is a fraction of the whole, so {v:g} is {v * 100:g}%; for {v:g}% type {v:g}% or {v / 100:g})"
    return f"{v * 100:g}%"


# --- words ---------------------------------------------------------------------------------

def _fmt(v: float, unit: str) -> str:
    if v is None:
        return "?"
    if math.isinf(v):
        return "no end" if v > 0 else "nothing"
    if unit == "share":
        return f"{v * 100:.0f}%"
    if unit in ("glue lines", "months", "meetings"):
        return f"{v:.0f} {unit}" if v != 1 else f"1 {unit[:-1]}"
    if unit == "mm":
        return f"{v:.1f} mm"
    if unit == "Hz":
        return f"{v:.1f} Hz"
    if unit == "kN":
        return f"{v:.3f} kN"
    if unit == "h":
        return f"{v:.1f} h"
    return f"{v:.2f} {unit}"


def _wanted(want: dict, unit: str) -> str:
    least, most = want.get("least"), want.get("most")
    if least is not None and most is not None:
        return f"between {_fmt(least, unit)} and {_fmt(most, unit)}"
    return f"at least {_fmt(least, unit)}" if least is not None else f"at most {_fmt(most, unit)}"


def _year(s: Structure, by) -> str:
    if by is None:
        return ""
    p = next((p for p in s.phases if isinstance(p, dict) and p.get("id") == by), {})
    return f" by year {p.get('year')}" + (f" ({p['name']})" if p.get("name") and p.get("name") != f"Year {p.get('year')}" else "")


def _first(text: str) -> str:
    text = str(text or "").strip()
    cut = text.find(". ")
    return (text[:cut] if cut > 0 else text.rstrip("."))


def _judge(lo: float, hi: float, want: dict) -> str:
    least, most = want.get("least"), want.get("most")
    if (least is not None and hi < least - EPS) or (most is not None and lo > most + EPS):
        return "no"
    if (least is None or lo >= least - EPS) and (most is None or hi <= most + EPS):
        return "fine"
    return "unknown"


# --- what each measure's figures say -------------------------------------------------------
# A reading: {"lo", "hi"} the values the figures allow; "words" the figure; "band" (slow, fast) where it is
# one; "caveat"; "at". Or a string: why nothing can be read.

def _guessed(note: dict) -> bool:
    return bool(note.get("guess")) or N.rests_on_a_guess(note)


def _length_and_point(s: Structure, thing: str, along: float | None = None):
    """A line's or cable's length, and the point `along` metres along it (None where not asked or not found)."""
    lines = {m.id: m for m in s.lines}
    try:
        if thing in lines:
            path = structure.as_filed(lines[thing]).path
            if along is None:
                return path.length, None
            return path.length, [round(float(c), 4) for c in path.station_at(min(max(along, 0.0), path.length)).point]
        cable = next((c for c in s.cables if isinstance(c, dict) and c.get("id") == thing), None)
        if cable is None:
            return None, None
        pts = structure.cable_points(s, cable, 0.05)
        total, at = 0.0, None
        for a, b in zip(pts, pts[1:]):
            step = math.dist(a, b)
            if along is not None and at is None and total + step >= along:
                t = (along - total) / step if step else 0.0
                at = [round(float(p + (q - p) * t), 4) for p, q in zip(a, b)]
            total += step
        if along is not None and at is None and pts:
            at = [round(float(c), 4) for c in pts[-1]]
        return total, at
    except Exception:  # noqa: BLE001 - a thing whose geometry cannot be read has no length to say
        return None, None


def _union(spans: list) -> float:
    total, end = 0.0, -math.inf
    for a, b in sorted(spans):
        if b > end:
            total += b - max(a, end)
            end = b
    return total


def _cover(s, want, mine):
    thing, by = want["of"], want["by"]
    spans = {"slow": [], "fast": []}
    runs, guess, stopped, rests, chosen = [], False, [], [], []
    for n in mine:
        f = n.get("figures") or {}
        route = f.get("route") if isinstance(f.get("route"), list) else []
        start, legs = 0.0, []
        for leg in route:
            if not isinstance(leg, dict) or not _num(leg.get("from_m")) or not _num(leg.get("to_m")):
                continue
            length = abs(leg["to_m"] - leg["from_m"])
            if leg.get("on") == thing:
                legs.append((start, length, leg["from_m"], 1.0 if leg["to_m"] >= leg["from_m"] else -1.0))
            start += length
        if not legs:
            continue
        b = (f.get("by_phase") or {}).get(by)
        if not isinstance(b, dict) or not _num(b.get("slow_m")) or not _num(b.get("fast_m")):
            return f"{n['about'][0] if n.get('about') else 'a plant'}'s route runs along {thing}, but plants.cover gives no figure for it{_year(s, by)}"
        runs.append(n["about"][0] if n.get("about") else "?")
        guess = guess or _guessed(n)
        rests += [r for r in n.get("rests_on") or [] if isinstance(r, dict) and r.get("status") == "guess" and r.get("id")]
        if _num(f.get("stops_at_m")):
            stopped.append(runs[-1])
        stop = f.get("stop") if isinstance(f.get("stop"), dict) else None  # a route stopped partway by choice (plant --stop): said, so a chosen stop is never read as a plant that fails
        if stop and stop.get("on") == thing and _num(stop.get("at_m")):
            short = f", {_fmt(stop['short_m'], 'm')} short of its end" if _num(stop.get("short_m")) and stop["short_m"] > 0.0005 else ""
            chosen.append(f"{runs[-1]}'s route is stopped {_fmt(stop['at_m'], 'm')} along {thing} (plant --stop){short}")
        for end, reach in (("slow", b["slow_m"]), ("fast", b["fast_m"])):
            for c, length, origin, way in legs:
                got = min(max(reach - c, 0.0), length)
                if got > 0:
                    spans[end].append(tuple(sorted((origin, origin + way * got))))
    length, _ = _length_and_point(s, thing)
    long = f" ({_fmt(length, 'm')} long)" if length else ""
    if not runs:
        return {"lo": 0.0, "hi": 0.0, "words": f"no plant's route runs along {thing}{long}, so nothing covers it", "caveat": "", "at": None, "length": length}
    slow, fast = _union(spans["slow"]), _union(spans["fast"])
    reach = max((b for _, b in spans["fast"]), default=0.0)
    _, at = _length_and_point(s, thing, reach)
    got = _fmt(slow, "m") if abs(fast - slow) < 0.0005 else f"{_fmt(slow, 'm')} to {_fmt(fast, 'm')} (slow to fast growth)"
    caveat = "these are the furthest the plants' figures allow: nothing is taken off for shade or for the turns round the support" + (", and they rest on guesses" if guess else "")
    if stopped:
        caveat += f"; by those figures {', '.join(stopped)} {'does' if len(stopped) == 1 else 'do'} not get across the air from {'its bed' if len(stopped) == 1 else 'their beds'}, so {'it stops' if len(stopped) == 1 else 'they stop'} there"
    whose = f"the route of {runs[0]}" if len(runs) == 1 else f"the routes of {', '.join(runs)}"
    cable = next((c for c in s.cables if isinstance(c, dict) and c.get("id") == thing), None)
    on = [thing] + ([cable["line"]] if cable and isinstance(cable.get("line"), str) else []) + runs  # what the want rests on: the thing, the line it hangs on, the plants on it
    return {"lo": 0.0, "hi": fast, "band": (slow, fast), "words": f"{_year(s, by).strip() or 'in time'} {whose} {'covers' if len(runs) == 1 else 'cover'} {got} of {thing}{long}", "caveat": caveat, "at": at, "ceiling": True, "length": length,
            "on": on, "rests": rests, **({"stopped": "; ".join(chosen)} if chosen else {})}


def _cover_verdict(s, want: dict, reading: dict, says: str):
    """A cover want's verdict in words that keep what is known: the plants' figures are the most a stem can do (a ceiling),
    so short of the want even at the fastest pace is a plain no, and reaching it is not a promise. None where it does not apply."""
    if reading.get("judged") or not reading.get("ceiling") or not reading.get("band") or want.get("least") is None or want.get("most") is not None:
        return None
    slow, fast = reading["band"]
    least, length, year = want["least"], reading.get("length"), _year(s, want.get("by"))
    if says == "no":
        return f"short even at the fastest pace: {_fmt(fast, 'm')} of {_fmt(least, 'm')}{year}"
    if says == "unknown":
        if slow < least - EPS:
            return None  # the ends fall either side of it: said so as it was
        whole = _num(length) and fast >= length - 0.005
        got = f"to the end of {want['of']}" if whole else f"{_fmt(fast, 'm')} along {want['of']}"
        return f"not known: at the library's pace the stems can get {got}{year} (the most they can do, so not a promise); a growth run settles it"
    return None


GROWN_COVER = "grown.cover"  # the plants' voice's cover from a grown run of this very state (drawings-in-code/table/plants.mjs)
NARROWS = "the plant library's range for a year's growth"  # what would narrow a grown band that straddles a want: its slow and fast ends are the library's


def _grown_cover(s, want: dict, notes: list, estimate) -> dict | None:
    """A cover want judged by the grown run of this state (the plants' grown.cover note for its support, that year's band): held where the low end meets it, a no where the
    high end misses it, else unknown saying the band; with no ends (the stems bound: one run only) unknown on the as-modelled figure alone. None where no such note gives that
    year (no run, a stale run, or a run made before cover was measured): the library's estimate stands."""
    thing, by = want["of"], want.get("by")
    note = next((n for n in notes if isinstance(n, dict) and n.get("check") == GROWN_COVER and (n.get("about") or [None])[0] == thing
                 and isinstance((n.get("figures") or {}).get("by_phase"), dict) and isinstance(n["figures"]["by_phase"].get(by), dict)), None)
    if note is None:
        return None
    f, b = note["figures"], note["figures"]["by_phase"][by]
    length = f.get("length_m") if _num(f.get("length_m")) else (estimate.get("length") if isinstance(estimate, dict) else None)
    share = want.get("as") == "share"
    if share and (not _num(length) or length <= 0):
        return None
    unit = "share" if share else "m"
    scaled = lambda v: (min(v / length, 1.0) if share else float(v)) if _num(v) else None  # noqa: E731 - metres of the support, or a share of its length
    runs = [b.get(k) for k in ("low_m", "as_modelled_m", "high_m") if _num(b.get(k))]  # low and high name the slow and fast RUNS, not the ends: the slow run may cover more
    least_m = b.get("least_m") if _num(b.get("least_m")) else (min(runs) if len(runs) > 1 else None)
    most_m = b.get("most_m") if _num(b.get("most_m")) else (max(runs) if len(runs) > 1 else None)
    lo, mid, hi = scaled(least_m), scaled(b.get("as_modelled_m")), scaled(most_m)
    if mid is None and (lo is None or hi is None):
        return None
    year = _year(s, by)
    rests = [r for r in note.get("rests_on") or [] if isinstance(r, dict)]
    taxa = list(dict.fromkeys(str(r["id"]).split(".model.")[0] for r in rests if r.get("id") and ".model." in str(r["id"])))
    plants = [p for p in (note.get("about") or [])[1:]]
    long = f" ({_fmt(length, 'm')} long)" if _num(length) else ""
    of_len = " of its length" if share else ""
    caveat = ("the grown figure is of this state, from one grown run, and rests on the growth figures' guesses" + (f" ({', '.join(taxa)})" if taxa else "")
              + "; covered means a stretch a stem is held on in the simulator's own record, a stretch two stems share counted once")
    target = _wanted(want, unit) + of_len
    if lo is None or hi is None:  # the stems bound: one run only, no slow and fast ends
        says = "unknown"
        verdict = f"not known: grown, {_fmt(mid, unit)}{of_len}{year} as modelled, from one run with no slow and fast ends (the stems are bound, so the growth models' ends were not grown); the want is {target}"
        lo_v, hi_v, band = mid, mid, None
        words = f"{year.strip()} the grown run of this state covers {_fmt(mid, unit)} of {thing}{long} as modelled"
    else:
        says = _judge(lo, hi, want)
        band = (lo, hi)
        got = (f"{_fmt(lo, unit)} to {_fmt(hi, unit)}{of_len}{year}, the least to the most of the grown runs" + (f" ({_fmt(mid, unit)} as modelled)" if mid is not None else "")
               if hi - lo > 0.0005 else f"{_fmt(lo, unit)}{of_len}{year} in every grown run")
        verdict = {"fine": f"held by the grown run of this state: grown, {got}; the want is {target}",
                   "no": f"not held by the grown run of this state: grown, {got}; the want is {target}"}.get(says) or f"not known: grown, {got}; the want is {target}"
        lo_v, hi_v = lo, hi
        words = (f"{year.strip()} the grown run of this state covers {_fmt(lo, unit)} to {_fmt(hi, unit)} of {thing}{long}" if hi - lo > 0.0005
                 else f"{year.strip()} the grown run of this state covers {_fmt(lo, unit)} of {thing}{long}")
    if says == "no" and _num(hi) and hi < 0.0005:  # nothing grown on it: never a plain no without the plants' own words for it
        verdict += f". The grown run's own words for {thing}: {_first(note.get('text')) or 'none given'}"
    if says == "unknown":
        verdict += f". What would narrow it: {NARROWS}" + (f" ({', '.join(taxa)})" if taxa else "") + ", not another run"
    on = list(estimate.get("on") or []) if isinstance(estimate, dict) else []
    on = list(dict.fromkeys(on + [thing] + plants))
    return {"lo": lo_v, "hi": hi_v, **({"band": band} if band else {}), "judged": (says, verdict), "words": words, "caveat": caveat, "at": estimate.get("at") if isinstance(estimate, dict) else None,
            "length": length, "on": on, "rests": [r for r in rests if r.get("status") == "guess"], "grown": True, "rests_on": rests, "unit": unit, "grown_notes": [note]}


UNLED_WHY = "the simulator joins supports only where they touch"  # why a grown run leaves a stem off a support: the simulator's limit, never the design's


def not_led(grown_notes: list, thing: str | None = None) -> list[str]:
    """What the grown run behind these notes could not lead a stem onto, each as "P1 onto S2 from C4", from each note's figures.not_led_onto:
    {plant: {after, gap_m, joins_within_m, onto or support, words}} or [{plant, support or onto, words}]. `thing` is the support where a note is of one (grown.cover)."""
    out = []
    for note in grown_notes or []:
        unled = ((note or {}).get("figures") or {}).get("not_led_onto") if isinstance(note, dict) else None
        if not unled:
            continue
        if isinstance(unled, dict):
            items = []
            for k, v in unled.items():
                if k == "words":
                    continue
                if isinstance(v, dict) and v and all(isinstance(x, dict) for x in v.values()) and not ({"after", "gap_m", "words", "onto", "support"} & set(v)):
                    items += [dict(x, plant=p, support=k) for p, x in v.items()]  # {support: {plant: {...}}}, as grown.shade gives it: every support the run reads
                else:
                    items.append(dict(v, plant=k) if isinstance(v, dict) else {"plant": k})
        elif isinstance(unled, list):
            items = [x if isinstance(x, dict) else {"plant": x} for x in unled]
        else:
            items = [{}]
        for x in items:
            onto = x.get("support") or x.get("onto") or thing
            said = (f"{x.get('plant') or 'a stem'} onto {onto or 'a support'}" + (f" from {x['after']}" if x.get("after") else "")) if (x.get("plant") or onto) else str(x.get("words") or "a stem onto a support")
            if said not in out:
                out.append(said)
        if not out:
            out.append(f"a stem onto {thing or 'a support'}")
    return out


def grown_judges(want: dict, says: str, grown_notes: list, thing: str | None = None) -> tuple[bool, str | None]:
    """THE rule for every figure a want reads from a grown run (cover, shade, hidden, and any added later): where the run could not lead a stem onto a support it
    reads, the grown figure judges nothing, except that a want of a least held even without those stems stays held (a stem left out only takes leaf away).
    (judges, what was left out in words, or None where nothing was)."""
    said = not_led(grown_notes, thing)
    if not said:
        return True, None
    return says == "fine" and want.get("most") is None, said[0] if len(said) == 1 else ", ".join(said[:-1]) + " and " + said[-1]


def _as_share(want: dict, reading):
    """A reading of cover in metres as shares of the cable's or line's own length, with both said; words where its length is not known."""
    if isinstance(reading, str):
        return reading
    length = reading.get("length")
    if not _num(length) or length <= 0:
        return f"the length of {want['of']} cannot be read, so how much of it is covered cannot be said as a share"
    share = lambda v: v if math.isinf(v) else min(v / length, 1.0)  # noqa: E731 - a route may run on past the end it is measured to
    out = {**reading, "lo": share(reading["lo"]), "hi": share(reading["hi"])}
    if reading.get("band"):
        out["band"] = tuple(share(x) for x in reading["band"])
        got = _fmt(out["band"][0], "share") if abs(out["band"][1] - out["band"][0]) < 0.005 else f"{_fmt(out['band'][0], 'share')} to {_fmt(out['band'][1], 'share')}"
    else:
        got = _fmt(out["hi"], "share")
    out["words"] = f"{reading['words']}: {got} of its length"
    return out


def _gone_by(s: Structure, by) -> list:
    """The lines not there in phase `by` (taken away, or not yet put up): a measure of every line drawn is not of that year."""
    if by is None or not s.line_phases:
        return []
    try:
        return [m.id for m in s.lines if not structure.present(s, m.id, by)]
    except (KeyError, TypeError):
        return []


def _sun(s, want, mine, shade: bool):
    thing, by = want["of"], want.get("by")
    note = next((n for n in mine if (n.get("about") or [None])[0] == thing), None)
    if note is None:
        return f"sun.place said nothing of {thing}"
    top = note.get("figures") or {}
    f = top
    years = (top.get("by_phase") or {}) if isinstance(top.get("by_phase"), dict) else {}
    if by is not None and isinstance(years.get(by), dict):
        f = years[by]  # that year's, with the timber there that year
    else:
        gone = _gone_by(s, by)
        if gone:
            return f"sun.place gives no figure for that year, and counts every line drawn, while {', '.join(gone)} {'is' if len(gone) == 1 else 'are'} not there{_year(s, by)}; wait for the check of sun and shade to answer for each year"
    at = (list(top["at"][:2]) + [top.get("sit_m") or 0.0]) if isinstance(top.get("at"), list) and len(top["at"]) >= 2 else note.get("at")
    neighbours = top.get("blocks_counted") or []
    off = ((f"the neighbour {neighbours[0]} is counted" if len(neighbours) == 1 else f"the neighbours {', '.join(map(str, neighbours))} are counted") + " and nothing else off the structure is"
           if neighbours else "nothing off the structure is counted")
    if shade:
        v = f.get("afternoon_shaded_share")
        if not _num(v):
            return f"sun.place could not read how much of a midsummer afternoon is shaded at {thing}: {_first(note.get('text'))}"
        by_blocks, by_timber = f.get("afternoon_shaded_by_blocks"), f.get("afternoon_shaded_by_timber")
        if neighbours and _num(by_blocks) and by_blocks > 0:
            words = (f"the neighbours and the timber shade {_fmt(v, 'share')} of a midsummer afternoon (noon to six by the sun) at {thing}: "
                     f"the neighbours {_fmt(by_blocks, 'share')}, the timber {_fmt(by_timber, 'share') if _num(by_timber) else 'the rest'} more")
        else:
            words = f"the timber alone shades {_fmt(v, 'share')} of a midsummer afternoon (noon to six by the sun) at {thing}"
        return {"lo": float(v), "hi": 1.0, "words": words, "caveat": f"what leaves add is not known, and {off}, so this is a floor", "at": at, "floor": True}
    v = f.get("hours_midsummer", f.get("midsummer_h"))
    if not _num(v):
        return f"sun.place gives no hours of sun at {thing}: {_first(note.get('text'))}"
    return {"lo": 0.0, "hi": float(v), "words": f"{thing} gets {_fmt(v, 'h')} of direct sun on a clear midsummer day, with {'the neighbours and ' if neighbours else ''}the timber in the way",
            "caveat": f"leaves are not counted and {off}, so this is the most it gets", "at": at, "ceiling": True}


def _glue(s, want, mine):
    note = mine[0]
    f = note.get("figures") or {}
    if not _num(f.get("glue_lines")):
        return f"making.count gives no count of glue lines: {_first(note.get('text'))}"
    v = float(f["glue_lines"])
    straight = f" ({_fmt(f['glue_lines_straight'], 'glue lines')} if they were straight)" if _num(f.get("glue_lines_straight")) else ""
    left = [x for x in f.get("not_counted") or []]
    if left:
        return {"lo": v, "hi": math.inf, "words": f"the ribs counted take {_fmt(v, 'glue lines')}{straight}", "caveat": f"{', '.join(map(str, left))} {'is' if len(left) == 1 else 'are'} not counted, so this is a floor", "at": None, "floor": True}
    return {"lo": v, "hi": v, "words": f"its ribs take {_fmt(v, 'glue lines')}{straight}", "caveat": "", "at": None}


def _living(s, want, mine, hums: bool):
    by, bound = want["by"], want["of"]
    note = next((n for n in mine if n.get("phase") == by), None)
    if note is None:
        return f"standing.living said nothing of{_year(s, by)}"
    f = note.get("figures") or {}
    sides = {"lower": f.get("lower"), "upper": f.get("upper") if isinstance(f.get("upper"), dict) else None}
    no_trees = sides["upper"] is None
    if no_trees:
        sides["upper"] = sides["lower"]  # no stem counts by then: the trees add nothing, and the two bounds are one
    want_sides = ["lower", "upper"] if BOUNDS[bound] is None else [BOUNDS[bound]]
    values = {}
    for side in want_sides:
        got = sides[side] if isinstance(sides[side], dict) else {}
        if hums:
            v = got.get("frequency_hz")
            if not _num(v):
                return f"standing.living gives no frequency{' for the trees at their most' if side == 'upper' else ' with timber alone'}{_year(s, by)}"
            values[side] = float(v)
        else:
            standing = [c["move_m"] for c in got.get("cases") or [] if isinstance(c, dict) and c.get("stands") and _num(c.get("move_m"))]
            values[side] = min(standing) * 1000.0 if standing else math.inf
    name = {"lower": "with timber alone", "upper": "with the trees at their most"}
    hope = "" if no_trees or "upper" not in values else "; the trees at their most is if every stem reaches its thickness and every join carries, which nothing says they will"
    trees = "; no stem counts as structure by then, so the trees add nothing" if no_trees else ""
    if hums:
        lo, hi = min(values.values()), max(values.values())
        words = "; ".join(f"{_fmt(v, 'Hz')} {name[k]}" for k, v in values.items())
        band = (lo, hi) if len(values) > 1 and hi - lo > EPS else None
        return {"lo": lo, "hi": hi, "band": band, "words": f"{_year(s, by).strip()} its first frequency is {words}", "caveat": "from lumped masses, as the standing check models it" + trees + hope, "at": note.get("at")}
    lo = min(values.values())
    if math.isinf(lo):
        return {"lo": math.inf, "hi": math.inf, "words": f"{_year(s, by).strip()} it falls in every case {' and '.join(name[k] for k in values)}", "caveat": "", "at": note.get("at")}
    words = "; ".join(f"{_fmt(v, 'mm')} {name[k]}" if not math.isinf(v) else f"it falls {name[k]}" for k, v in values.items())
    return {"lo": lo, "hi": math.inf, "words": f"{_year(s, by).strip()} it moves at least {words}", "floor": True, "at": note.get("at"),
            "caveat": "the kindest case that stands, under its own weight and the sideways share alone: no wind, snow or people, so a floor under the real figure" + trees + hope}


def _piece_words(lines: list) -> str:
    """A piece by its timbers: "T2" alone, else "the piece of 16 timbers (T2, T3, ...)", every timber named."""
    lines = [str(x) for x in lines or []]
    return lines[0] if len(lines) == 1 else f"the piece of {len(lines)} timbers ({', '.join(lines)})"


def _travel(s, want, mine):
    whole, least_end, pieces, biggest, unmade, hardest = 0.0, 0.0, True, None, [], None
    for n in mine:
        f = n.get("figures") or {}
        if isinstance(f.get("pieces"), list) and f["pieces"]:
            got = [p for p in f["pieces"] if isinstance(p, dict)]
            top = max(got, key=lambda p: max(p.get("box_m") or [0.0]))
            longest = max(top.get("box_m") or [0.0])
            if biggest is None or longest > max(biggest.get("box_m") or [0.0]):
                biggest = top
            whole, least_end = max(whole, longest), max(least_end, longest)
            stated = f.get("stated") if isinstance(f.get("stated"), dict) else {}
            unmade += [str(x) for x in (stated.get("taken_as_shop") if "taken_as_shop" in stated else f.get("unmade")) or [] if str(x) not in unmade]
            if isinstance(stated.get("largest"), dict):
                hardest = stated["largest"]  # travel's own largest: the hardest to carry (load class first, then box)
        else:
            pieces = False
            w = max((f.get("whole") or {}).get("box_m") or [0.0])
            t = max((f.get("largest_timber") or {}).get("box_m") or [0.0])
            if not w or not t:
                return f"make.travel gives no size of what travels: {_first(n.get('text'))}"
            whole, least_end = max(whole, w), max(least_end, t)
    if pieces:
        lines = list((biggest or {}).get("lines") or [])
        named = f", {_piece_words(lines)}," if lines else ""
        caveat = "make.travel's reading as stated, with every stated meeting kept shut, not opened for the road"
        other = list((hardest or {}).get("lines") or [])
        if other and set(other) != set(lines) and isinstance(hardest.get("box_m"), list) and hardest["box_m"]:
            caveat += f"; the piece make.travel calls hardest to carry is another, {_piece_words(other)}: {_fmt(hardest['box_m'][0], 'm')} long"
        if unmade:
            caveat += f"; {', '.join(unmade)} {'does' if len(unmade) == 1 else 'do'} not say where {'it is' if len(unmade) == 1 else 'they are'} made, and {'is' if len(unmade) == 1 else 'are'} taken as made in the shop"
        return {"lo": whole, "hi": whole, "words": f"as stated, its largest piece as it travels{named} is {_fmt(whole, 'm')} long (the longest side of the box it fills){_along(s, lines)}",
                "caveat": caveat, "at": None, "lines": lines}
    return {"lo": least_end, "hi": whole, "band": (least_end, whole), "at": None,
            "words": f"its largest piece as it travels is between {_fmt(least_end, 'm')} (its largest timber) and {_fmt(whole, 'm')} (the whole) long, the longest side of the box it fills{_along(s, [m.id for m in s.lines])}",
            "caveat": "nothing says how all its timbers are held to each other"}


def _past(box, opening: dict) -> float:
    """How far a box's two smaller sides are past an opening, the better way up: the most either side is over (negative: the room to spare). Its longest side is not limited."""
    _, b, c = sorted((float(x) for x in box), reverse=True)
    w, h = opening["width"], opening["height"]
    return min(max(b - w, c - h), max(b - h, c - w))


def _gate(s, want, mine):
    """Whether every piece as it travels passes the want's opening: the piece that fits worst, with its three sides, from make.travel's pieces (box_m)."""
    o = want["opening_m"]
    door = f"an opening {_fmt(o['width'], 'm')} wide and {_fmt(o['height'], 'm')} high"
    pieces, band = [], None
    for n in mine:
        f = n.get("figures") or {}
        if isinstance(f.get("pieces"), list) and f["pieces"]:
            pieces += [p for p in f["pieces"] if isinstance(p, dict) and isinstance(p.get("box_m"), list) and len(p["box_m"]) == 3 and all(_num(x) for x in p["box_m"])]
        else:
            w, t = (f.get("whole") or {}).get("box_m"), (f.get("largest_timber") or {}).get("box_m")
            if isinstance(w, list) and isinstance(t, list) and len(w) == len(t) == 3:
                band = (dict(f["largest_timber"], lines=[f["largest_timber"].get("line") or "its largest timber"]), dict(f["whole"], lines=["the whole"]))
    def sides(p):
        a, b, c = sorted((float(x) for x in p["box_m"]), reverse=True)
        return f"{_fmt(a, 'm')} long, {_fmt(b, 'm')} by {_fmt(c, 'm')} across"
    def through(p):
        """(how it passes, how far past): "box" its box as laid for a lorry fits (an upper bound, so it passes); "turned" its least section fits; "no" that does not;
        "unknown" its box does not fit and no least section is given yet."""
        e = _past(p["box_m"], o)
        if e <= EPS:
            return "box", e
        ls = p.get("least_section_m")
        if isinstance(ls, list) and len(ls) == 2 and all(_num(x) for x in ls):
            a, b = float(ls[0]), float(ls[1])
            e2 = min(max(a - o["width"], b - o["height"]), max(a - o["height"], b - o["width"]))
            return ("turned" if e2 <= EPS else "no"), e2
        return "unknown", e
    caveat = ("make.travel's box of each piece as stated, every stated meeting kept shut, laid for a lorry, so a box that fits the opening either way up passes; "
              "where it does not, the least section a piece passes through carried straight; its length is not limited, and turning it as it goes through is not worked out")
    if pieces:
        read = [(p, *through(p)) for p in pieces]
        rank = {"no": 3, "unknown": 2, "turned": 1, "box": 0}
        worst, how, e = max(read, key=lambda r: (rank[r[1]], r[2]))
        who = _piece_words(worst.get("lines") or [])
        out = {"lo": e, "hi": e, "at": None, "lines": list(worst.get("lines") or []), "gate": True, "caveat": caveat}
        if how == "no":
            a, b = worst["least_section_m"]
            bad = sum(r[1] == "no" for r in read)
            out["words"] = (f"as stated, {bad} of its {len(pieces)} pieces as they travel {'does' if bad == 1 else 'do'} not pass {door}: not by a straight carry, {who} needs "
                            f"{_fmt(a, 'm')} by {_fmt(b, 'm')} and the opening is {_fmt(o['width'], 'm')} by {_fmt(o['height'], 'm')}, {_fmt(e, 'm')} too big")
        elif how == "unknown":
            out["words"] = f"as stated, {who}, {sides(worst)} as laid for a lorry, does not fit {door} by its box; whether it passes turned is not worked out yet"
            out["judged"] = ("unknown", "not known: its box as laid for a lorry does not fit, and whether it passes turned is not worked out yet")
            out["waits_on"] = "tool"
        else:
            turned = [r[0] for r in read if r[1] == "turned"]
            out["words"] = (f"as stated, every piece as it travels passes {door}; the tightest is {who}, {sides(worst)}, which passes "
                            + (f"it turned (carried straight it needs {_fmt(worst['least_section_m'][0], 'm')} by {_fmt(worst['least_section_m'][1], 'm')}) with {_fmt(-e, 'm')} to spare" if how == "turned"
                               else f"it with {_fmt(-e, 'm')} to spare")
                            + (f"; passing only turned as well: {', '.join(_piece_words(p.get('lines') or []) for p in turned if p is not worst)}" if [p for p in turned if p is not worst] else ""))
        return out
    if band:  # nothing says where some meetings are made: no pieces to judge, unless everything joined passes
        t, w = band
        e = _past(w["box_m"], o)
        if e <= EPS:
            return {"lo": e, "hi": e, "at": None, "gate": True, "caveat": "make.travel's box of the whole, laid for a lorry; not every meeting says where it is made, so there are no pieces, but a box that fits the opening either way up passes",
                    "words": f"everything joined, {sides(w)} as laid for a lorry, passes {door} with {_fmt(-e, 'm')} to spare, so every piece does"}
    said = next((n for n in mine if n.get("text")), None)
    return f"make.travel gives no pieces to pass {door}: {_first(said.get('text')) if said else 'it said nothing'}"


def _longest(s, want, mine):
    """The longest timber along its own length, from the maker's laminate check (length_m of each timber it reads); a floor where some timber has no length from it."""
    lengths = {}
    for n in mine:
        f = n.get("figures") or {}
        if (n.get("about") or [None])[0] is not None and _num(f.get("length_m")):
            lengths[n["about"][0]] = float(f["length_m"])
    if not lengths:
        return f"making.laminate gives no timber's length: {_first(mine[0].get('text')) if mine else 'it said nothing'}"
    gone = set(_gone_by(s, want.get("by")))
    left = [m.id for m in s.lines if m.id not in lengths and m.id not in gone]
    lengths = {k: v for k, v in lengths.items() if k not in gone}
    x = max(lengths, key=lengths.get)
    v = lengths[x]
    words = f"its longest timber, {x}, is {_fmt(v, 'm')} along its own length"
    if left:
        return {"lo": v, "hi": math.inf, "words": words, "caveat": f"{', '.join(left)} {'has' if len(left) == 1 else 'have'} no length from the maker's check, so this is a floor", "at": None, "floor": True, "lines": [x]}
    return {"lo": v, "hi": v, "words": words, "caveat": "measured along the centreline as drawn, end to end, not the box it travels in", "at": None, "lines": [x]}


def _along(s: Structure, lines: list) -> str:
    """What the box of a piece does not say: the longest of its timbers along its own curve, where that is longer than its box ("; R1 itself is 4.02 m along its curve")."""
    got = [(x, _length_and_point(s, x)[0]) for x in lines or []]
    got = [(x, v) for x, v in got if _num(v)]
    if not got:
        return ""
    x, v = max(got, key=lambda g: g[1])
    return f"; {f'{x} itself' if len(lines) == 1 else f'the longest timber in it, {x},'} is {_fmt(v, 'm')} along its own length, which this does not measure (a want of longest-timber does)"


def _by_phase(s: Structure, notes: list, by) -> dict | None:
    """Of notes about one thing, some for the year each starts at: the one that holds `by` (the latest starting at or before it), or the only one."""
    if len(notes) <= 1 or by is None:
        return notes[0] if len(notes) == 1 else None
    years = structure.phase_years(s)
    held = [n for n in notes if n.get("phase") in years and years[n["phase"]] <= years.get(by, -1)]
    return max(held, key=lambda n: years[n["phase"]]) if held else None


def _clear(s, want, mine):
    thing = want["of"]
    note = _by_phase(s, [n for n in mine if (n.get("about") or [None])[0] == thing], want.get("by"))
    if note is None:
        return f"place.clear said nothing of {thing}" + ("" if want.get("by") is None else _year(s, want["by"]))
    f = note.get("figures") or {}
    if "clear_m" not in f:
        return f"place.clear gives no clear height over {thing}: {_first(note.get('text'))}"
    if f["clear_m"] is None:
        return {"lo": math.inf, "hi": math.inf, "words": f"nothing of the structure is over {thing}", "caveat": "", "at": note.get("at")}
    enters = f" ({len(f.get('enters') or [])} {'thing comes' if len(f.get('enters') or []) == 1 else 'things come'} into it)" if f.get("enters") else ""
    return {"lo": float(f["clear_m"]), "hi": float(f["clear_m"]), "words": f"the lowest thing over {thing} is {_fmt(f['clear_m'], 'm')} up ({f.get('clear_under')}){enters}", "caveat": "", "at": note.get("at")}


def _apart(s, want, mine):
    thing = want["of"]
    note = _by_phase(s, [n for n in mine if (n.get("figures") or {}).get("block") == thing or (n.get("about") or [None])[0] == thing], want.get("by"))
    if note is None:
        return f"site.blocks said nothing of {thing}"
    f = note.get("figures") or {}
    if f.get("enters"):
        e = f["enters"][0]
        return {"lo": 0.0, "hi": 0.0, "words": f"{e.get('what')} comes {_fmt(e.get('into_m'), 'm')} into {thing}", "caveat": "", "at": e.get("at")}
    near = f.get("nearest") or {}
    if not _num(near.get("apart_m")):
        return f"site.blocks gives no distance from {thing}: {_first(note.get('text'))}"
    return {"lo": float(near["apart_m"]), "hi": float(near["apart_m"]), "words": f"the structure comes {_fmt(near['apart_m'], 'm')} from {thing} at its nearest ({near.get('what')})", "caveat": "", "at": near.get("at")}


def _feet(s, want, mine):
    thing, by = want["of"], want.get("by")
    note = next((n for n in mine if (n.get("about") or [None])[0] == thing), None)
    if note is None:
        return f"standing.feet said nothing of {thing}"
    years = structure.phase_years(s)
    cases = {k: v for k, v in (note.get("figures") or {}).items() if isinstance(v, dict) and v.get("kind") in FOOT_KINDS and _num(v.get("held_down_kn"))}  # each case by its kind (standing.FOOT_FIELDS); a dict with no kind is never a case
    if by is not None:
        starts = {k: k.split(".", 1)[0] for k in cases}
        held = [years[p] for p in starts.values() if p in years and years[p] <= years[by]]
        cases = {k: v for k, v in cases.items() if held and years.get(starts[k]) == max(held)}
    if not cases:
        return f"standing.feet gives no figure for {thing}" + _year(s, by)
    def pull(c):  # what holds the foot down in that case, never below nothing
        return max(float(c["held_down_kn"]), 0.0)
    wind = {b: {k: c for k, c in cases.items() if c["kind"] == FOOT_KINDS[1] and c.get("bound") == b} for b in WIND_CASES}
    own = {k: c for k, c in cases.items() if c["kind"] == FOOT_KINDS[0]}
    k_own = max(own, key=lambda k: pull(own[k]), default=None)
    own_v = pull(own[k_own]) if k_own else 0.0
    when = f"{_year(s, by).strip()} " if by else ""

    def said(v, k, c):
        if not v:
            return "never pulled up"
        case = str(c.get("case") or k) + (f", the wind from the {c['up_from']}" if c.get("kind") == FOOT_KINDS[1] and c.get("up_from") else "")  # the foot's own words for its case
        return f"held down by {_fmt(v, 'kN')} {case}"
    if not wind["bare"] and not wind["sheet"]:
        words = f"{thing} must be {said(own_v, k_own, own.get(k_own) or {})}" if own_v > 0 else f"{thing} is never pulled up under its own weight"
        return {"lo": own_v, "hi": math.inf, "words": f"{when}{words}", "caveat": "no wind, snow or people, so a floor", "at": note.get("at"), "floor": True}
    ends = []
    for b in ("bare", "sheet"):  # each bound with its own weight: the worse of the two
        k_w = max(wind[b], key=lambda k: pull(wind[b][k]), default=None)
        if k_w is not None and pull(wind[b][k_w]) > own_v:
            ends.append((pull(wind[b][k_w]), k_w, wind[b][k_w]))
        else:
            ends.append((own_v, k_own, (own.get(k_own) or {}) if k_own else {}))
    if not wind["sheet"]:
        return f"standing.feet gives {thing}'s pull in a wind bare but not as a sheet{_year(s, by)}, so there is no ceiling to hold it against"
    (lo, k_lo, c_lo), (hi, k_hi, c_hi) = ends if wind["bare"] else ((own_v, k_own, own.get(k_own) or {}), ends[1])
    if abs(hi - lo) < EPS and k_lo == k_hi:
        words = f"{thing} must be {said(lo, k_lo, c_lo)}"
    else:
        words = f"{thing} must be {said(lo, k_lo, c_lo)} (bare timber, a floor) up to {said(hi, k_hi, c_hi)} (as a solid sheet, a ceiling)"
    return {"lo": lo, "hi": hi, "band": (lo, hi), "words": f"{when}{words}", "caveat": "a steady wind (standing.wind), no snow or people; in leaf it is between the two", "at": note.get("at")}


FOOT_KINDS = ("own weight", "wind")  # the kinds of case standing.feet keeps a foot's figures under (standing.FOOT_OWN, FOOT_WIND); a summary without one was once misread as an own-weight case
WIND_CASES = {"bare": "bare", "sheet": "as a sheet"}  # the wind's cases standing.feet carries for each foot, by the words ending their keys (standing's WIND_BOUND_WORDS)


def _calendar(s, want, mine):
    if len(mine) > 1:
        return "gives.calendar speaks of more than one planting, and the want is of the structure"
    note = mine[0]
    f = note.get("figures") or {}
    unknown = f.get("months_flower_not_known")
    if unknown:
        return f"gives.calendar does not know whether anything is in flower in {_month_names(unknown)}"
    if f.get("not_known"):  # an older answer: plants whose flowering is not known
        return f"gives.calendar does not know when {', '.join(map(str, f['not_known']))} flowers"
    months = f.get("months_nothing_in_flower")
    if not isinstance(months, list):
        return f"gives.calendar gives no months: {_first(note.get('text'))}"
    v = float(len(months))
    return {"lo": v, "hi": v, "words": f"nothing is in flower in {_fmt(v, 'months')} of the year" + (f" ({_month_names(months)})" if months else ""), "caveat": "the flowering months as the plant library gives them", "at": None}


def _in_flower(s, want, mine):
    """Whether something the design plants is in flower in each month the want names, and which plants: read off gives.calendar's plant-by-plant fact (FLOWERING: what
    stands, by plant; a kind put in new each year, by plant; the plants whose months are not known). A plant put in new each year is said beside and holds no month by itself."""
    if len(mine) > 1:
        return "gives.calendar speaks of more than one planting, and the want is of the structure"
    note = mine[0]
    f = note.get("figures") or {}
    stands, again, unknown = (f.get(k) for k in FLOWERING)
    if not isinstance(stands, dict):
        return f"the plants' calendar does not say which plant flowers in which month, so it cannot be read month by month: {_first(note.get('text')) or 'it said nothing'}"
    month_of = lambda by: {m: [str(p) for p, ms in (by or {}).items() if isinstance(ms, list) and m in ms] for m in want["months"]}  # noqa: E731 - the plants in flower in each named month
    standing, replanted = month_of(stands), month_of(again if isinstance(again, dict) else {})
    unknown = [str(p) for p in unknown or []]
    held = [m for m in want["months"] if standing[m]]
    short = [m for m in want["months"] if not standing[m] and not unknown]
    open_ = [m for m in want["months"] if not standing[m] and unknown]

    def beside(m):
        return f"; and, put in new each summer, {', '.join(replanted[m])}" if replanted[m] else ""
    said = []
    if held:
        said.append("in flower in " + "; ".join(f"{MONTHS[m - 1]} ({', '.join(standing[m])}{beside(m)})" for m in held))
    if short:
        plants = list(dict.fromkeys(p for m in short for p in replanted[m]))
        new = [f"{p} in {_month_names([m for m in short if p in replanted[m]])}" for p in plants]
        said.append(f"nothing that stands is in flower in {_month_names(short)}" + (f" (put in new each summer, {'; '.join(new)}, which holds no month by itself)" if new else ""))
    if open_:
        said.append(f"not known whether anything that stands is in flower in {_month_names(open_)}: when {', '.join(unknown)} {'flowers' if len(unknown) == 1 else 'flower'} is not known")
    lo, hi = float(len(short)), float(len(short) + len(open_))
    return {"lo": lo, "hi": hi, **({"band": (lo, hi)} if open_ else {}), "at": None, "words": "; ".join(said),
            "caveat": "the flowering months as the plant library gives them for each kind, the same every year once planted (the calendar does not change with the years as modelled)",
            "months_short": short}


FLOWERING = ("flowering_by_plant", "flowering_by_replanted_plant", "flowering_not_known")  # gives.calendar's fact a want of named months reads: months by plant of what stands, of a kind put in new each year, and the plants whose months are not known


def _place_note(notes: list, check: str, place: str):
    return next((n for n in notes if isinstance(n, dict) and n.get("check") == check and isinstance(n.get("figures"), dict)
                 and (n["figures"].get("place") == place or (n.get("about") or [None])[0] == place)), None)


def _canopy(s, want, mine):
    """What is straight over a place, by a year, from the plants' estimate (plants.canopy): timber and leaf together judge it, low and high; timber and leaf said apart."""
    place, by = want["of"], want["by"]
    note = _place_note(mine, WHAT["canopy"]["check"], place)
    if note is None:
        return f"plants.canopy said nothing of {place}"
    b = (note["figures"].get("by_phase") or {}).get(by)
    span = _span((b or {}).get("any_share")) if isinstance(b, dict) else None
    if span is None:
        return f"plants.canopy gives no share over {place}{_year(s, by)}: {_first(note.get('text'))}"
    timber, leaf = b.get("timber_share"), _span(b.get("leaf_share"))
    said = ([f"timber alone {_fmt(timber, 'share')}"] if _num(timber) else []) + ([f"leaf alone {_span_words(leaf, 'share')}"] if leaf else []) + [f"timber and leaf together {_span_words(span, 'share')}"]
    lo, hi = span
    mine_ = {"waits_on": "designer"} if _judge(lo, hi, want) == "no" else {}  # even the estimate's top end misses it: the design must change, as for cover; a band either side waits on the library (its note says)
    return {"lo": lo, "hi": hi, **({"band": (lo, hi)} if hi - lo > EPS else {}), **mine_, "at": note.get("at"), "timber": timber if _num(timber) else None,
            "words": f"{_year(s, by).strip()} what is straight over {place} at sitting height: {'; '.join(said)} of its area",
            "caveat": "a plan of the place seen from straight above, wires not counted; the spread from low to high is the plant library's guess of how far side shoots and leaves reach"}


GROWN_CANOPY = "grown.canopy"


def _grown_canopy(s, want: dict, reading, notes: list):
    """Canopy by a year where a grown run of this state gives it: judged by the one-grown-run rule beside the timber alone (a floor), both said; the estimate is kept to stand where the run judges nothing."""
    if want.get("by") is None:
        return reading
    note = _place_note(notes, GROWN_CANOPY, want["of"])
    b = ((note or {}).get("figures") or {}).get("by_phase", {}).get(want["by"]) if note else None
    if not isinstance(b, dict) or not _num(b.get("any_share")):
        return reading
    timber = b.get("timber_share") if _num(b.get("timber_share")) else None  # the run's own counting of the timber, never the estimate's beside it: one name, one figure
    floors = [("the timber alone", float(timber))] if _num(timber) else []
    says, verdict = _by_guess(want, floors, [("the grown run", float(b["any_share"]))])
    together = _fmt(b["any_share"], "share")
    if says == "no" and not verdict.startswith("not held, even"):  # the run's timber and leaf together short of it: said with the figure, as a grown cover's no is
        verdict = f"not by the one grown run: timber and grown leaf together are over {together} of it, the want is {_wanted(want, 'share')}"
    elif says == "unknown" and guesses_reach(want, b["any_share"]):
        verdict = f"the one grown run suggests it would hold (timber and grown leaf together over {together} of it" + (f", the timber alone {_fmt(timber, 'share')}" if _num(timber) else "") + f"); {GUESS_WORDS}"
    said = ([f"the timber alone {_fmt(timber, 'share')}"] if _num(timber) else []) + ([f"the grown stems and leaves alone {_fmt(b['leaf_share'], 'share')}"] if _num(b.get("leaf_share")) else []) + [f"timber and grown leaf together {together}"]
    lo = float(timber) if _num(timber) else 0.0
    return {"lo": lo, "hi": 1.0, "judged": (says, verdict), "at": (reading.get("at") if isinstance(reading, dict) else None), "grown_notes": [note],
            **({"waits_on": {"no": "designer", "unknown": "library"}[says]} if says in ("no", "unknown") else {}),  # a grown no is the design's; a run reaching it waits on the library's provisional figures, never on another run
            "words": f"{_year(s, want['by']).strip()} by the one grown run of this state, what is straight over {want['of']} at sitting height: {'; '.join(said)} of its area",
            "caveat": "the grown leaf is a guess from one grown run on provisional assumptions; the timber alone is a floor; a plan seen from straight above, wires not counted"}


def guesses_reach(want: dict, v) -> bool:
    """Whether a guessed figure reaches what is wanted (meets its least, within its most)."""
    return _num(v) and (want.get("least") is None or v >= want["least"] - EPS) and (want.get("most") is None or v <= want["most"] + EPS)


def _on_site(s, want, mine):
    """Meetings put together on site, from the order of putting up (site.order's steps, joins_made), with the ties fixed there said beside; feet cast on site are not counted."""
    note = next((n for n in mine if isinstance((n.get("figures") or {}).get("steps"), list)), None)
    if note is None:
        said = next((n for n in mine if n.get("text")), None)
        return f"site.order gives no order of putting up: {_first(said.get('text')) if said else 'it said nothing'}"
    made, ties, shop = [], [], []
    for st in note["figures"]["steps"]:
        if not isinstance(st, dict):
            continue
        made += [j["meeting"] for j in st.get("joins_made") or [] if isinstance(j, dict) and j.get("meeting") and j["meeting"] not in made]
        ties += [str(t.get("tie") or t.get("id") or t) if isinstance(t, dict) else str(t) for t in st.get("ties") or []]
        shop += [str(x) for x in st.get("shop") or [] if str(x) not in shop]
    v = float(len(made))
    words = (f"{_fmt(v, 'meetings')} {'is' if len(made) == 1 else 'are'} put together on site" + (f" ({', '.join(made)})" if made else "")
             + (f"; {len(ties)} {'tie is' if len(ties) == 1 else 'ties are'} fixed there too" if ties else "")
             + (f"; made in the shop: {', '.join(shop)}" if shop else ""))
    return {"lo": v, "hi": v, "at": None, "words": words,
            "caveat": "meetings only, as the order of putting up has them; what is cast or fixed on site for the feet is not counted, because the book of details does not say which shoe is cast"}


MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")


def _month_names(months: list) -> str:
    names = [MONTHS[m - 1] for m in months if isinstance(m, int) and 1 <= m <= 12]
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1] if names else "some months"


# --- offered moves that would bring a figure back ------------------------------------------

CURES_KEY, CURES_NOT_YET = "cures", "not looked for yet"  # on a want's note from a first pass (cures=False): its offers were not tried yet, as the meetings and making checks mark theirs
LOOKED_FOR = "Moves that would move it are being looked for: each offer of the checks that feed it is tried against it in the look's second pass."
TRIED = ("glue-lines", "largest-piece", "clear-height", "apart", "hold-down", "gate")  # the figures measured again here with an offer made on a copy: the table's own quick measures (meetings._want_readings, and the gate's travel here), and a foot's hold-down (standing's feet and wind alone)
TRIALS_MOST = 30  # trials one want may take in one look, its own figure as it stands counted, whether worked out or kept: a count of work, said where it is reached
TOGETHER_MOST = 4  # moves of one kind made together, at most, where one is not enough
WORK = {"tried": 0, "kept": 0, "brought": 0, "others": 0}  # trials worked out afresh, trials served from what the folder keeps, offers asked what they leave unstated, and the other wants read again with an offer made: read by the tests, which count work
KEPT_FILE = "wants.kept.json"  # each trial's figure, by the state it was made on: a look of the same state asks none again
FIGURE_CODE = ("wants", "travel", "standing", "meetings", "making", "pieces", "places", "blocks", "structure", "notes")  # the code a trial's figure turns on: kept figures go when it changes
BOOK_VARIABLES = ("BOWER_MAKING_BOOK_DIR", "BOWER_CARE_BOOK_DIR", "BOWER_TRAVEL_BOOK_DIR", "BOWER_DETAILS_BOOK_DIR", "BOWER_STANDING_BOOK_DIR")
NOUN = {"largest-piece": "largest piece", "glue-lines": "glue lines", "clear-height": "headroom over {of}", "apart": "room from {of}", "hold-down": "hold-down of {of}", "gate": "the tightest piece through the opening",
        "made-on-site": "put together on site"}  # a tried figure, named
SITE_MOVES = "site_moves"  # on make.travel's figures: each meeting inside a travelling piece that could be made on site instead, with what the piece then becomes (pieces_after), curing nothing of travel's own
SITE_MOVES_FOR = ("gate", "largest-piece")  # the wants that try them: a size of piece, or an opening it must pass
COUNTED = ("made-on-site",)  # other wants a trial says it breaks without measuring again: their figure is a count the moves change by what they state (a meeting made on site, as pieces.made_all reads it)
COUNTS = {2: "two", 3: "three", 4: "four"}
_MISSING, _OVER = object(), object()


class _Kept:
    """The figures trials found on one state of a folder (KEPT_FILE), by the want and the commands tried: read once, written once."""

    def __init__(self, folder, s):
        import hashlib
        import os

        self.path, self.mem, self.dirty = None, {}, False
        try:
            here = Path(folder)
            parts = [(here / name).read_bytes() for name in (structure.STRUCTURE_FILE, structure.TIMBER_FILE)]
        except (OSError, TypeError):
            return
        code = Path(__file__).parent
        digest = hashlib.sha256()
        for part in parts + [(code / f"{m}.py").read_bytes() for m in FIGURE_CODE if (code / f"{m}.py").exists()] + [str(os.environ.get(v)).encode() for v in BOOK_VARIABLES]:
            digest.update(hashlib.sha256(part).digest())
        self.state, self.path = digest.hexdigest(), here / KEPT_FILE
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if data.get("state") == self.state and isinstance(data.get("trials"), dict):
                self.mem = data["trials"]
        except (OSError, ValueError):
            pass

    def get(self, key: str):
        return self.mem.get(key, _MISSING)

    def put(self, key: str, value) -> None:
        self.mem[key] = value
        self.dirty = True

    def save(self) -> None:
        if self.path is None or not self.dirty:
            return
        try:
            part = self.path.with_name(KEPT_FILE + ".part")
            part.write_text(json.dumps({"state": self.state, "trials": self.mem}), encoding="utf-8")
            part.replace(self.path)
        except OSError:
            pass


def _in_memory(s: Structure, commands: list):
    """The structure with these moves made in memory, as the meetings check makes its own offers' moves (join, nudge, extend, restring); None where any is another kind."""
    from . import meetings as M

    t = s
    for c in commands:
        t = M._apply(t, c) if t is not None else None
    return t


def _made(s: Structure, folder, commands: list, scratch_too: bool = False):
    """Run `use(structure, scratch folder or None)` on the design with these moves made: in memory where it can be, else on the table's own scratch copy of the folder."""
    import contextlib

    @contextlib.contextmanager
    def made():
        t = None if scratch_too else (_in_memory(s, commands) if commands else s)
        if t is not None:
            yield t, None
            return
        from . import table as T

        told = {}
        with T.trying(folder, list(commands), told) as scratch:
            yield (None, None) if told.get("refused") else (T.read(scratch), scratch)
    return made()


def _quick_readings(t: Structure, wants_list: list, folder) -> dict:
    """The quick measures' readings of a structure, {want id: reading or None}: the table's own (meetings._want_readings), and a gate's from the travel check run here."""
    from . import meetings as M

    gates = [w for w in wants_list if w.get("what") == "gate"]
    out = M._want_readings(t, [w for w in wants_list if w.get("what") != "gate"], folder) if len(gates) < len(wants_list) else {}
    if gates:
        from . import travel

        said = [n for n in travel.check(t, travel.book(), None, folder=folder, cures=False)[1] if n.get("check") == WHAT["gate"]["check"]]
        for w in gates:
            got = _gate(t, w, said) if said else None
            out[w["id"]] = got if isinstance(got, dict) else None
    return out


def _measure(s: Structure, folder, want: dict, commands: list):
    """The want's own reading with these moves made on a copy: asked only of what the want reads, with no cure looked for. None where it cannot be made or read."""
    try:
        if want["what"] == "hold-down":
            from . import standing

            with _made(s, folder, commands, scratch_too=True) as (t, scratch):
                if scratch is None:
                    return None
                said = standing.answer(scratch, part="is", only=f"{standing.FEET},{standing.WIND}")  # the feet with the wind put in: nothing else of the standing voice
                mine = [n for n in said.get("notes") or [] if n.get("check") == WHAT["hold-down"]["check"]]
                got = _feet(t, want, mine) if mine else None
        else:
            with _made(s, folder, commands) as (t, _):
                got = None if t is None else _quick_readings(t, [want], folder).get(want["id"])  # the travel, making, places and blocks checks with cures off
    except Exception:  # noqa: BLE001 - a trial that cannot be made or read: not tried, and counted so
        return None
    return got if isinstance(got, dict) else None


def _brings(s: Structure, folder, commands: list, notes: list) -> list:
    """What the moves leave unstated that was not so before: each new no or unknown of the maker's verdict (making.send, first pass), in its own words."""
    from . import making
    from . import meetings as M

    WORK["brought"] += 1
    key = lambda n: (n.get("check"), n.get("kind") or "", tuple(str(a) for a in n.get("about") or []))  # noqa: E731 - by identity, never by words
    try:
        book = M._making_book()
        before = [n for n in notes if isinstance(n, dict) and n.get("check") == "making.send"] or making.send_check(s, book, None, cures=False)[1]
        was = {key(n) for n in before}
        with _made(s, folder, commands) as (t, _):
            after = [] if t is None else making.send_check(t, book, None, cures=False)[1]
    except Exception:  # noqa: BLE001 - what it would leave cannot be asked here: nothing claimed
        return []
    return [str(n.get("text") or "").rstrip(".") for n in after if n.get("says") in ("no", "unknown") and key(n) not in was]


def _gap(want: dict, r: dict) -> float:
    """How far a reading is from being held: past the most at its high end, short of the least at its low end; 0 where held."""
    least, most = want.get("least"), want.get("most")
    return (max(r["hi"] - most, 0.0) if most is not None else 0.0) + (max(least - r["lo"], 0.0) if least is not None else 0.0)


def _end(want: dict, r: dict, way: int) -> float:
    return r["hi"] if way < 0 else r["lo"]


def _toward(want: dict, was: dict, now: dict, way: int, unit: str) -> bool:
    """Whether a reading moves toward held from another: nearer it, by more than the figure is said to (a change too small to print is no move)."""
    return _gap(want, now) < _gap(want, was) - EPS and _fmt(_end(want, now, way), unit) != _fmt(_end(want, was, way), unit)


def _figure(want: dict, was: dict, now: dict, way: int, unit: str) -> str:
    """A tried figure in words: "largest piece 9.52 m to 9.14 m, still over 9.00 m" or "...: 8.62 m, held"."""
    noun = NOUN[want["what"]].format(of=want["of"]) + (" at most" if was.get("band") and way < 0 else " at least" if was.get("band") else "")
    limit = want.get("most") if way < 0 else want.get("least")
    tail = "held" if _judge(now["lo"], now["hi"], want) == "fine" else f"still {'over' if way < 0 else 'under'} {_fmt(limit, unit)}"
    if want["what"] == "gate":  # its figure is how far past the opening: said as too big or room to spare
        past = lambda v: f"{_fmt(v, 'm')} too big" if v > EPS else f"{_fmt(-v, 'm')} to spare"  # noqa: E731
        return f"{noun} {past(_end(want, was, way))} to {past(_end(want, now, way))}, {'held' if tail == 'held' else 'still does not pass'}"
    return f"{noun} {_fmt(_end(want, was, way), unit)} to {_fmt(_end(want, now, way), unit)}, {tail}"


def _verb_of(command: str) -> tuple:
    """A move's kind, for making several together: its table move, and whether it makes a meeting on site."""
    parts = str(command).split()
    return (parts[3] if len(parts) > 3 else "", "--made=site" in parts)


def _id_of(command: str) -> str:
    parts = str(command).split()
    return parts[5] if len(parts) > 5 else ""


def _named(command: str, move: dict | None, about: list) -> str:
    """A tried move in a few words: a meeting made on site by its id, else the offer's own words, else its move and what it is of."""
    verb, site = _verb_of(command)
    if verb == "join" and site:
        return f"make {_id_of(command)} on site"
    if move:
        return _short(move, about)
    return f"{verb} {_id_of(command)}".strip()


def _pieces_after(want: dict, mv: dict | None) -> str:
    """What the pieces a meeting made on site leaves then need, from the travel check's own figures of the move (pieces_after): for a gate, the opening each passes carried straight;
    for the largest piece, how long each is. Empty where the move gives none."""
    after = [p for p in ((mv or {}).get("pieces_after") or []) if isinstance(p, dict) and p.get("lines")]
    if not after:
        return ""
    if want["what"] == "gate":
        got = [f"{_piece_words(p['lines'])} {_fmt(p['least_section_m'][0], 'm')} by {_fmt(p['least_section_m'][1], 'm')}" for p in after
               if isinstance(p.get("least_section_m"), list) and len(p["least_section_m"]) == 2 and all(_num(x) for x in p["least_section_m"])]
        return f"; the pieces it makes then need, carried straight: {', '.join(got[:-1]) + ' and ' + got[-1] if len(got) > 1 else got[0]}" if got else ""
    got = [f"{_piece_words(p['lines'])} {_fmt(max(p['box_m']), 'm')}" for p in after if isinstance(p.get("box_m"), list) and p["box_m"] and all(_num(x) for x in p["box_m"])]
    return f"; the pieces it makes are then, by the longest side of each one's box: {', '.join(got[:-1]) + ' and ' + got[-1] if len(got) > 1 else got[0]}" if got else ""


def _site_joins(s: Structure, folder, lines: list, chosen: set) -> list:
    """Each other stated meeting inside the largest piece, made on site, as the travel check states its own split: the rest of that kind, to make together."""
    from . import meetings as M

    inside, out = set(lines or []), []
    for m in s.meetings:
        ends = M._ends_of(m) if isinstance(m, dict) else None
        if not ends or m.get("id") in chosen or m.get("made") == "site" or not all(line in inside for line, _ in ends):
            continue
        (la, at_a), (lb, at_b) = ends
        keep = "".join(f" --{flag}={m[key]:g}" if isinstance(m.get(key), (int, float)) else f" --{flag}={m[key]}" for flag, key in (("over", "over_m"), ("with", "with"), ("count", "count"), ("holds", "holds")) if m.get(key) is not None)
        if m.get("cut_share") is not None:
            keep += f" --cut={m['cut_share']:g}"
        out.append(f"python -m bower.table join {folder} {m['id']} {la}@{at_a:g} {lb}@{at_b:g} --what={m.get('what')}{keep} --made=site")
    return out


def _leaves(left_open: list, said_before: list) -> str:
    """What an offer leaves open that was not before, each in its first sentence; said once, and "the same" for an offer after that leaves the same."""
    if not left_open:
        return ""
    if left_open == said_before[-1:][0] if said_before else False:
        return "; it leaves the same as the one before"
    said_before.append(left_open)
    firsts = [_first(x) for x in left_open]
    return f"; it leaves what was not open before: {'; '.join(firsts[:3])}" + (f"; and {len(firsts) - 3} more" if len(firsts) > 3 else "")


def _measure_others(s: Structure, folder, wants_list: list, commands: list) -> dict:
    """Other wants' own readings with these moves made on a copy, {want id: reading}: the table's quick measures in one asking, the feet in one standing answer. Those that cannot be read are left out."""
    out = {}
    quick = [w for w in wants_list if w["what"] != "hold-down"]
    feet = [w for w in wants_list if w["what"] == "hold-down"]
    try:
        if quick:
            with _made(s, folder, commands) as (t, _):
                if t is not None:
                    out.update({k: v for k, v in _quick_readings(t, quick, folder).items() if isinstance(v, dict)})
        if feet:
            from . import standing

            with _made(s, folder, commands, scratch_too=True) as (t, scratch):
                if scratch is not None:
                    said = standing.answer(scratch, part="is", only=f"{standing.FEET},{standing.WIND}")
                    mine = [n for n in said.get("notes") or [] if n.get("check") == WHAT["hold-down"]["check"]]
                    for w in feet:
                        r = _feet(t, w, mine) if mine else None
                        if isinstance(r, dict):
                            out[w["id"]] = r
    except Exception:  # noqa: BLE001 - what cannot be read with the move made: nothing claimed of it
        pass
    return out


def _judged_breaks(mv, wid: str, named: set) -> list:
    """The wants the table's own judging of a move found it leaves not held (its `makes_noes`), other than this one and those already said with figures, in words."""
    return [f"it breaks {x['about'][0]}" + (f" ({x['short']})" if x.get("short") else "") + ", as the table's own trial of it found"
            for x in ((mv or {}).get("makes_noes") or []) if isinstance(x, dict) and x.get("check") == CHECK and x.get("about") and x["about"][0] not in named | {wid}]


def _tried(want: dict, reading: dict, notes: list, s: Structure, folder, wants_all: list | None = None) -> tuple[str, list]:
    """Under a want, only what moves it, with the figure: each offered move of the checks that feed it made on a copy and the want's own reading taken again; listed only
    where the figure moves toward held, best first. Where the best leaves it unheld and others of its kind remain, several of that kind are made together, greedily, one
    offer of several moves. Every trial is counted, and they stop at TRIALS_MOST a want."""
    what, unit = want["what"], WHAT[want["what"]]["unit"]
    way = _way(want, reading)
    kept = _Kept(folder, s)
    left = [TRIALS_MOST]

    def trial(commands):
        if left[0] <= 0:
            return _OVER
        left[0] -= 1
        key = json.dumps(["r", want, list(commands)], sort_keys=True)
        got = kept.get(key)
        if got is _MISSING:
            WORK["tried"] += 1
            got = _measure(s, folder, want, commands)
            kept.put(key, got)
        else:
            WORK["kept"] += 1
        return got

    def brings(commands):
        key = json.dumps(["b", list(commands)])
        got = kept.get(key)
        if got is _MISSING:
            got = _brings(s, folder, commands, notes)
            kept.put(key, got)
        return got

    feeds = FEEDS.get(what, ())
    cands, seen, engineer = [], set(), None
    for n in notes:
        if not isinstance(n, dict) or n.get("check") == CHECK or not any(str(n.get("check", "")).startswith(f) for f in feeds):
            continue
        site = (n.get("figures") or {}).get(SITE_MOVES) if what in SITE_MOVES_FOR and isinstance(n.get("figures"), dict) else None  # travel's meetings that could be made on site: they cure nothing of its own, so they are kept out of its moves, for a want of a size to try
        for mv in list(n.get("moves") or []) + [m for m in site or [] if isinstance(m, dict)]:
            if not isinstance(mv, dict) or mv.get("do") == "want":
                continue
            commands = [c for c in mv.get("commands") or [] if isinstance(c, str)] or ([mv["command"]] if isinstance(mv.get("command"), str) else [])
            if not commands:
                if engineer is None and "engineer" in str(mv.get("words") or "").lower():
                    engineer = n.get("check")
                continue
            if tuple(commands) not in seen:
                seen.add(tuple(commands))
                cands.append((commands, mv, n))
    cands.sort(key=lambda c: c[2].get("check") != WHAT[what]["check"])  # the measure's own check first
    base = trial([])
    base = base if isinstance(base, dict) else reading
    score = lambda r: (_gap(want, r), -way * _end(want, r, way))  # noqa: E731 - nearest held first, then furthest the right way
    moved, failed, over = [], 0, False
    for commands, mv, n in cands:
        r = trial(commands)
        if r is _OVER:
            over = True
            break
        if r is None:
            failed += 1
        elif _toward(want, base, r, way, unit):
            moved.append((commands, mv, n, r))
    moved.sort(key=lambda m: score(m[3]))
    together = None
    if moved and _judge(moved[0][3]["lo"], moved[0][3]["hi"], want) != "fine" and not over:
        first, mv0, n0, cur = moved[0]
        kind = _verb_of(first[-1])
        chosen = list(first)
        while len(chosen) < TOGETHER_MOST:
            ids = {_id_of(c) for c in chosen}
            pool = [c[0] for c, _, _ in cands if len(c) == 1 and _verb_of(c[0]) == kind and c[0] not in chosen and not (kind[1] and _id_of(c[0]) in ids)]
            if kind == ("join", True):
                pool += [c for c in _site_joins(s, folder, cur.get("lines") or [], ids) if _id_of(c) not in {_id_of(p) for p in pool}]
            best = None
            for c in pool:
                r = trial(chosen + [c])
                if r is _OVER:
                    over = True
                    break
                if isinstance(r, dict) and _toward(want, cur, r, way, unit) and (best is None or score(r) < score(best[1])):
                    best = (c, r)
            if best is None:
                break
            chosen.append(best[0])
            cur = best[1]
            if _judge(cur["lo"], cur["hi"], want) == "fine" or over:
                break
        if len(chosen) > len(first):
            together = (chosen, cur, mv0, n0)
    tried = TRIALS_MOST - left[0]
    cost = f"{tried} {'trial' if tried == 1 else 'trials'}, at most {TRIALS_MOST} a want" + ("; stopped there, so not every offer, or every one together, was tried" if over else "")
    others = [_as_judged(w) for w in (wants_all or []) if isinstance(w, dict) and w.get("id") != want["id"] and w.get("what") in TRIED and not _faults(s, w)
              and (w["what"] != "hold-down" or what == "hold-down")]  # the other wants a trial can read again; a foot's only where this want's trials make the scratch copy standing asks of anyway

    def readings(commands):
        if not others:
            return {}
        key = json.dumps(["o", others, list(commands)], sort_keys=True)
        got = kept.get(key)
        if got is _MISSING:
            WORK["others"] += 1
            got = _measure_others(s, folder, others, commands)
            kept.put(key, got)
        return got if isinstance(got, dict) else {}

    counted = [(w, r) for w in (wants_all or []) if isinstance(w, dict) and w.get("id") != want["id"] and w.get("what") in COUNTED and not _faults(s, w)
               for r in [READ[w["what"]](s, w, [n for n in notes if isinstance(n, dict) and n.get("check") == WHAT[w["what"]]["check"]])] if isinstance(r, dict)]

    def count_after(commands):
        """Each counted want's figure with these moves made: its own reading, and as many more meetings as the moves turn from the shop to the site."""
        if not counted:
            return {}
        t = _in_memory(s, list(commands))
        if t is None:
            return {}
        try:
            from . import pieces

            change = sum(v.get("made") == "site" for v in pieces.made_all(t).values()) - sum(v.get("made") == "site" for v in pieces.made_all(s).values())
        except Exception:  # noqa: BLE001 - where each meeting is made cannot be read: nothing claimed of it
            return {}
        return {w["id"]: (r, {**r, "lo": r["lo"] + change, "hi": r["hi"] + change}) for w, r in counted}

    def breaks_of(commands, mv):
        """Each other want the move takes from held to not held, in words with both figures; and any the table's own judging of it found."""
        was, now, out = readings([]), readings(commands), []
        for w, _ in counted:
            b, a = count_after(commands).get(w["id"], (None, None))
            if isinstance(b, dict) and w.get("most") is not None and _judge(b["lo"], b["hi"], w) == "fine" and _judge(a["lo"], a["hi"], w) != "fine":
                u = WHAT[w["what"]]["unit"]
                out.append(f"it breaks {w['id']} ({NOUN[w['what']]} {_fmt(b['hi'], u)} to {_fmt(a['hi'], u)}, over the {_fmt(w.get('most'), u)} allowed)")
        for w in others:
            b, a = was.get(w["id"]), now.get(w["id"])
            if isinstance(b, dict) and isinstance(a, dict) and _judge(b["lo"], b["hi"], w) == "fine" and _judge(a["lo"], a["hi"], w) != "fine":
                u, w_way = WHAT[w["what"]]["unit"], _way(w, a)
                limit = w.get("most") if w_way < 0 else w.get("least")
                if w["what"] in ASKS_INSTEAD:
                    out.append(f"it breaks {w['id']} ({_figure(w, b, a, w_way, u)})")
                    continue
                out.append(f"it breaks {w['id']} ({NOUN[w['what']].format(of=w['of'])} {_fmt(_end(w, b, w_way), u)} to {_fmt(_end(w, a, w_way), u)}, "
                           f"{'over the' if w_way < 0 else 'under the'} {_fmt(limit, u)} {'allowed' if w_way < 0 else 'asked'})")
        return out + _judged_breaks(mv, want["id"], {w["id"] for w in others})

    entries = []  # (commands, name, figure, tail, carried without words, how its words begin, its own words)
    if together:
        chosen, cur, mv0, n0 = together
        site = _verb_of(chosen[0]) == ("join", True) and all(_verb_of(c) == ("join", True) for c in chosen)
        ids = [_id_of(c) for c in chosen]
        offered_as = {c[0]: (mv, n) for c, mv, n in cands if len(c) == 1}
        name = (f"Make {', '.join(ids[:-1])} and {ids[-1]} on site" if site else
                ", then ".join(_named(c, *((offered_as[c][0], offered_as[c][1].get("about") or []) if c in offered_as else (None, []))) for c in chosen))
        name = name[:1].upper() + name[1:]
        tail = f" ({COUNTS.get(len(chosen), len(chosen))} moves, made as one change and judged once at the end)"
        entries.append((chosen, name, _figure(want, base, cur, way, unit), tail, None,
                        {"do": _verb_of(chosen[0])[0], "command": chosen[0], "commands": chosen, "from_check": n0.get("check"), "tried_against": want["id"],
                         "would": {"against": want["id"], "held": _judge(cur["lo"], cur["hi"], want) == "fine"}}))
    for commands, mv, n, r in moved[:OFFERED - len(entries)]:
        name = _named(commands[0], mv, n.get("about") or []) if len(commands) == 1 else _short(mv, n.get("about") or [])
        entries.append((commands, name[:1].upper() + name[1:], _figure(want, base, r, way, unit) + _pieces_after(want, mv), "", mv,
                        {**{x: y for x, y in mv.items() if x not in ("n", "copy_of", "copies", "cures")}, "from_check": n.get("check"), "tried_against": want["id"],
                         "would": {"against": want["id"], "held": _judge(r["lo"], r["hi"], want) == "fine"}}))
    entries = [(e, breaks_of(e[0], e[4])) for e in entries]
    entries.sort(key=lambda eb: bool(eb[1]))  # an offer that breaks another want after every one that breaks none
    shown, carried, said_before = [], [], []
    for (commands, name, figure, tail, mv, move), broken in entries:
        leaves = _leaves(brings(commands), said_before)
        first = "; ".join(broken) + "; " if broken else ""
        shown.append(f"{name}: {first}{figure}{tail}{leaves}")
        move["words"] = (f"{name}{tail}, tried against {want['id']}: {first}{figure}{leaves}." if mv is None
                         else f"{name}, tried against {want['id']}: {first}{figure}{leaves}. {mv.get('words') or ''}".strip())
        move["would"]["breaks"] = [b.split(" ")[2].rstrip(",") for b in broken if b.startswith("it breaks ")]  # the other wants it takes from held, by id: a decision between two things asked for where every move that holds this one breaks another
        carried.append(move)
    kept.save()
    if shown:
        more = len(moved) - (len(carried) - (1 if together else 0))
        text = f"Offered moves that move it, each tried against it ({cost}), best first: " + "; ".join(shown) + "." + (f" {more} more move it less." if more > 0 else "")
    elif cands:
        text = (f"No offered move was found to move it: {'the one offered move' if len(cands) == 1 else f'each of the {len(cands)} offered moves'} of the checks that feed it "
                f"({', '.join(sorted({n.get('check') for _, _, n in cands}))}) {'was' if len(cands) == 1 else 'were'} tried against it ({cost}), and none brings it nearer what is wanted"
                + (f"; {failed} could not be made or measured here" if failed else "") + ".")
    else:
        text = "No offered move was found to move it: no check that feeds it offers a move to try."
    if engineer:
        text += f" An engineer's check, which {engineer} asks for, is not a move of the design: it holds nothing by itself."
    return text, carried


OFFERED = 3  # how many offered moves a want carries as its own, best first
FEEDS = {"glue-lines": ("making.",), "moves": ("standing.",), "hums": ("standing.",), "largest-piece": ("make.", "making."), "hold-down": ("standing.",),
         "cover": ("plants.", "living."), "sun": ("sun.",), "shade": ("sun.",), "clear-height": ("place.",), "apart": ("site.",), "flowerless-months": ("gives.",), "longest-timber": ("making.", "make."), "gate": ("make.", "making."), "in-flower": ("gives.", "plants."), "made-on-site": ("site.", "make.", "making."), "canopy": ("plants.", "living.")}  # the checks whose offers feed each figure, by the start of their ids


def _way(want: dict, reading: dict) -> int:
    """Which way the figure must go: -1 down, +1 up, 0 where neither is asked."""
    least, most = want.get("least"), want.get("most")
    if most is not None and (least is None or reading["hi"] > most + EPS):
        return -1
    if least is not None:
        return 1
    return 0


def _short(move: dict, about: list) -> str:
    """An offered move in a few words: its own words up to the first bracket, colon or comma, and the thing it is of where they do not name it."""
    words = str(move.get("words") or move.get("do") or "a move").strip()
    cut = min([k for k in (words.find(" ("), words.find(":"), words.find(",")) if k > 0] or [len(words)])
    short = words[:cut].strip().rstrip(".")
    if short[1:2].islower():  # a word, lowered; an id ("B4c at 120x100 mm") kept as it is written
        short = short[:1].lower() + short[1:]
    thing = move.get("line") or move.get("thing") or move.get("plant") or (about[0] if about else None)
    return short if not thing or str(thing) in short else f"{thing}: {short}"


def _change(v: float, unit: str) -> str:
    counted = unit in ("glue lines", "months", "meetings")
    word = ("fewer" if counted else "less") if v < 0 else "more"
    return f"{_fmt(abs(v), unit)} {word}"


def _span(v):
    """A figure an offer gives, as (low, high): a number, {"slow", "fast"} or {"low", "high"}; None where it is none of these."""
    if _num(v):
        return float(v), float(v)
    if isinstance(v, dict):
        for a, b in (("slow", "fast"), ("low", "high")):
            if _num(v.get(a)) and _num(v.get(b)):
                return tuple(sorted((float(v[a]), float(v[b]))))
    return None


def _span_words(span, unit: str) -> str:
    """(low, high) in words: "1.90 to 2.60 m", or one figure where they are the same."""
    lo, hi = span
    if abs(hi - lo) < 0.0005:
        return _fmt(lo, unit)
    a = _fmt(lo, unit)
    return f"{a.split(' ')[0] if unit != 'share' else a} to {_fmt(hi, unit)}"


MEETS = {"at both ends": "meeting the {asked} asked at both ends", "at the fast end": "meeting the {asked} asked at the fast end only", "no": "nearer, still short of the {asked} asked"}  # the plants' words for where a tried move leaves a cover want


def _tail(want: dict, span, unit: str, meets=None) -> str:
    """Where a figure leaves a want, in words: the offering check's own `meets` for a cover want, else judged here."""
    least, most = want.get("least"), want.get("most")
    if isinstance(meets, str) and least is not None and most is None:
        word = next((k for k in MEETS if meets.startswith(k)), None)
        if word:
            return MEETS[word].format(asked=_fmt(least, unit))
    says = _judge(span[0], span[1], want)
    if says == "fine":
        return f"meeting the {_fmt(least, unit)} asked" if most is None else f"within the {_fmt(most, unit)} allowed" if least is None else f"within the {_wanted(want, unit)} asked"
    if says == "unknown":
        return f"one end {_wanted(want, unit)}, the other not"
    return f"short of the {_fmt(least, unit)} asked" if least is not None and span[1] < least - EPS else f"over the {_fmt(most, unit)} allowed"


def _move_name(mv: dict) -> str:
    """An offered move named by its own first clause, its brackets left out: "Take P10's stop off", "Plant a star jasmine in bed4 ..."."""
    words = re.sub(r" \([^()]*\)", "", str(mv.get("words") or mv.get("do") or "a move").strip())
    cut = min([k for k in (words.find(":"), words.find(". ")) if k > 0] or [len(words)])
    name = words[:cut].strip().rstrip(".")
    return name[:1].upper() + name[1:]


NONE_TRIED = "No move has been tried against this want yet."


def _against(want: dict, reading: dict, notes: list, s: Structure | None, wants_all: list | None = None) -> tuple[str, list]:
    """Under a want whose figure this cannot measure again (cover, sun, shade, hidden, flowerless months, movement, frequency): only the offers whose `would.against`
    names it, with the figure before and after as the offering check tried it, in the order given (best first), any that breaks another want last. None other is listed."""
    wid, what = want["id"], want["what"]
    length = reading.get("length")
    share = want.get("as") == "share" and _num(length) and length > 0
    unit = "share" if share else WHAT[what]["unit"]
    cover = what == "cover"
    year = _year(s, want.get("by")) if s is not None else ""
    scaled = lambda sp: None if sp is None else (tuple(min(x / length, 1.0) for x in sp) if share else sp)  # noqa: E731 - metres as a share of the support's own length
    by_id = {w.get("id"): w for w in wants_all or [] if isinstance(w, dict)}
    listed, seen, tried_words, checks = [], set(), None, []
    for n in notes:
        if not isinstance(n, dict) or n.get("check") == CHECK:
            continue
        wt = n.get("wants_tried")
        if tried_words is None and isinstance(wt, dict) and isinstance(wt.get(wid), dict) and wt[wid].get("words"):
            tried_words = str(wt[wid]["words"]).strip()
        for mv in n.get("moves") or []:
            w = mv.get("would") if isinstance(mv, dict) else None
            if not isinstance(w, dict) or w.get("against") != wid:
                continue
            commands = tuple(c for c in mv.get("commands") or [] if isinstance(c, str)) or ((mv["command"],) if isinstance(mv.get("command"), str) else ())
            before, after = (scaled(_span(w.get(k))) for k in (("cover_m_before", "cover_m_after") if cover else ("before", "after")))
            if not commands or commands in seen or before is None or after is None:
                continue
            seen.add(commands)
            broken = []
            for b in w.get("breaks") or []:
                ow = by_id.get(b.get("want") if isinstance(b, dict) else b)
                if not isinstance(ow, dict):
                    continue
                bb, ba = (_span(b.get(k) if isinstance(b, dict) else None) for k in (("cover_m_before", "cover_m_after") if ow.get("what") == "cover" else ("before", "after")))
                uo = "m" if ow.get("as") == "share" else WHAT.get(ow.get("what"), {}).get("unit", "")
                figs = (f" ({_span_words(bb, uo)}{_year(s, ow.get('by')) if s is not None else ''} becomes {_span_words(ba, uo)}" + ("" if ow.get("as") == "share" else f", {_tail(ow, ba, uo)}") + ")"
                        if bb and ba else "")
                broken.append(f"it breaks {ow['id']}{figs}")
            broken += _judged_breaks(mv, wid, {x.split(" ")[2] for x in broken})
            leaves = w.get("leaves")
            leaves = [str(x) for x in leaves] if isinstance(leaves, list) else [str(leaves)] if isinstance(leaves, str) and leaves else []
            figure = f"{_span_words(before, unit)}{year} becomes {_span_words(after, unit)}, {_tail(want, after, unit, w.get('meets') if cover else None)}"
            listed.append((mv, n, figure, broken, leaves))
            if n.get("check") not in checks:
                checks.append(n.get("check"))
    listed.sort(key=lambda x: bool(x[3]))  # one that breaks another want after every one that breaks none, else in the order the check gave
    shown, carried, said_before = [], [], []
    for mv, n, figure, broken, leaves in listed[:OFFERED]:
        first = "; ".join(broken) + "; " if broken else ""
        tail = _leaves(leaves, said_before)
        shown.append(f"{_move_name(mv)}: {first}{figure}{tail}")
        carried.append({**{x: y for x, y in mv.items() if x not in ("n", "copy_of", "copies")}, "from_check": n.get("check"), "tried_against": wid,
                        "words": f"{_move_name(mv)}, tried against {wid}: {first}{figure}{tail}. {mv.get('words') or ''}".strip()})
    head = "Tried against the library's estimate, not a grown run: " if reading.get("grown") else ""
    if shown:
        more = len(listed) - len(shown)
        text = f"{head}{'m' if head else 'M'}oves the {' and '.join(map(str, checks))} check{'s' if len(checks) > 1 else ''} tried against it, best first: " + "; ".join(shown) + "." + (f" {more} more move it less." if more > 0 else "")
        short = _short_words(want, notes)
        return text + (f" {short}" if short else ""), carried
    if tried_words:
        return f"None of the moves tried against it moves it: {tried_words.rstrip('.')}.", []
    band, least = reading.get("band"), want.get("least")
    reaches = cover and not reading.get("grown") and band and least is not None and want.get("most") is None and band[0] >= least - EPS  # even the slow end reaches it: no move is wanting, only a growth run settles it
    text = "" if reaches else NONE_TRIED
    rests = reading.get("rests") or []
    if rests:
        by_kind = {}
        for r in rests:
            kind_of, cut, figure = str(r["id"]).partition(".model.")
            kind_of = kind_of if cut else ""
            said = f"{figure or r['id']} {_fmt(r['value'], str(r.get('unit') or ''))}" if _num(r.get("value")) else (figure or r["id"])
            if said not in by_kind.setdefault(kind_of, []):
                by_kind[kind_of].append(said)
        text += " It rests on these guessed figures, as the plants' notes give them: " + "; ".join(f"{k}: {', '.join(v)}" if k else ", ".join(v) for k, v in by_kind.items()) + "."
    elif cover and "guesses" in str(reading.get("caveat") or ""):
        text += f" It rests on guesses, and {WHAT[what]['check']} names no figure: the plants' check is to say which."
    return text.strip(), []


def _short_words(want: dict, notes: list) -> str:
    """What the offering check says of how far its tried moves fall short of a want, as it gives it (plants.canopy's figures.wants[<id>].short_words): read as a field, never rebuilt; empty where absent."""
    if want.get("what") != "canopy":
        return ""
    for n in notes:
        if isinstance(n, dict) and n.get("check") == WHAT["canopy"]["check"] and isinstance(n.get("figures"), dict):
            got = (n["figures"].get("wants") or {}).get(want["id"]) if isinstance(n["figures"].get("wants"), dict) else None
            if isinstance(got, dict) and isinstance(got.get("short_words"), str) and got["short_words"].strip():
                return got["short_words"].strip()
    return ""


def offered(want: dict, reading, notes: list, s: Structure | None = None, folder=None, wants_all: list | None = None) -> tuple[str, list]:
    """The offered moves tried against a want, as words and as moves to carry (each a copy of the offer, its command unchanged): only those that move its figure, each with the figure.
    Where the figure can be measured again here (TRIED) and the folder is given, each offer is tried against it (`_tried`). Where it cannot (the plants', sun, gives and standing checks'
    figures), the offers the offering check tried against this want (`_against`). With no folder, a TRIED figure's offers that carry their change of it (`would`), ranked by how far."""
    if isinstance(reading, str) or not isinstance(want, dict) or not _way(want, reading):
        return "", []
    if want.get("what") in TRIED and s is not None and folder is not None:
        return _tried(want, reading, notes, s, folder, wants_all)
    if want.get("what") not in TRIED:
        return _against(want, reading, notes, s, wants_all)
    what, kind = want["what"], WHAT[want["what"]]
    unit, way, scale = kind["unit"], _way(want, reading), 1.0
    ranked, seen, against = [], set(), 0
    for n in notes:
        if not isinstance(n, dict) or n.get("check") == CHECK:
            continue
        for move in n.get("moves") or []:
            if not isinstance(move, dict) or move.get("do") == "want" or " want " in str(move.get("command") or ""):
                continue
            key = move.get("command") or move.get("words")
            if not key or key in seen:
                continue
            seen.add(key)
            would = move.get("would") if isinstance(move.get("would"), dict) else {}
            v = would.get(what)
            if _num(v):
                v = v * scale
                if v * way > EPS:
                    ranked.append((abs(v), v, move, n))
                else:
                    against += 1
    ranked.sort(key=lambda r: -r[0])
    down = "bring it down" if way < 0 else "bring it up"
    if ranked:
        best = ranked[:OFFERED]
        listed = "; ".join(f"{_short(m, n.get('about') or [])} ({_change(v, unit)})" for _, v, m, n in best)
        text = f"Offered moves that would {down}, most first: {listed}."
        start = reading["lo"] if way < 0 else reading["hi"]
        limit = want.get("most") if way < 0 else want.get("least")
        if _num(start) and limit is not None:
            total, k = start, 0
            for _, v, _, _ in best:
                total, k = total + v, k + 1
                if (total - limit) * way >= -EPS:
                    break
            got = (total - limit) * way >= -EPS
            about = "about " if reading.get("floor") or reading.get("ceiling") or reading.get("band") else ""
            side = "under" if way < 0 else "over"
            first = best[0][2].get("line") or best[0][2].get("thing") or ((best[0][3].get("about") or [None])[0])
            if k == 1 and got:
                text += f" The first{f' ({first})' if first else ''} alone would bring it to {about}{_fmt(total, unit)}, {side} the {_fmt(limit, unit)} wanted."
            elif got:
                text += f" The first {k} together would bring it to about {_fmt(total, unit)}, {side} the {_fmt(limit, unit)} wanted, if what each does adds up: not tried together, so try them."
            else:
                text += f" All {k} together would bring it only to about {_fmt(total, unit)}, if what each does adds up (not tried together): short of the {_fmt(limit, unit)} wanted."
        carried = [{**{x: y for x, y in m.items() if x not in ("n", "copy_of", "copies")}, "from_check": n.get("check")} for _, _, m, n in best]
        bare = sum(not isinstance(m.get("command"), str) for m in carried)
        if bare:
            text += f" {'None of them has' if bare == len(carried) else f'{bare} of them ' + ('has' if bare == 1 else 'have')} a command yet: words only, until the table can make {'them' if bare != 1 else 'it'}."
        return text, carried
    if against:
        said = "the one offered move that says what it would do to {w} moves it" if against == 1 else f"the {against} offered moves that say what they would do to {{w}} all move it"
        return f"Nothing offered would {down}: {said.format(w=what)} the wrong way.", []
    return NONE_TRIED, []


# --- what one grown run says: a floor that may settle it, a guess that may only say no -----------

GROWN_SHADE = "grown.shade"
GUESS_WORDS = "a scenario on provisional assumptions, so not shown"


def _by_guess(want: dict, floors: list, guesses: list) -> tuple[str, str]:
    """The rule for one grown run: (says, verdict). `floors` and `guesses` are (who, value): a floor reaching what is wanted is fine; a floor past a most is no;
    a guess falling short is no, "not by the one grown run", naming who fell short; a guess reaching it is unknown, never fine."""
    least, most = want.get("least"), want.get("most")
    past = [w for w, v in floors if most is not None and v > most + EPS]
    if past:
        return "no", f"not held, even by the floor ({', '.join(past)})"
    if floors and most is None and all(v >= least - EPS for _, v in floors):
        return "fine", "held: the floor alone reaches it"
    if not guesses:
        return "unknown", "not known: only the floor is known, and it does not settle it"
    short = [w for w, v in guesses if (least is not None and v < least - EPS) or (most is not None and v > most + EPS)]
    if short:
        return "no", f"not by the one grown run: {', '.join(short)} {'falls' if len(short) == 1 else 'fall'} {'short' if least is not None and most is None else 'outside it'}"
    return "unknown", f"the one grown run suggests it would hold; {GUESS_WORDS}"


def _grown_unknown(notes: list, check: str, thing: str) -> str | None:
    """The plants' own words where they give no figures for a thing (no run, or a stale one): their note's text, how to grow it included."""
    said = next((n for n in notes if n.get("check") == check and n.get("says") == "unknown" and not n.get("figures") and (thing in (n.get("about") or []) or not n.get("about"))), None)
    return str(said.get("text") or "").strip().rstrip(".") if said else None


def _hidden(s, want, mine):
    thing, by = want["of"], want["by"]
    rows = [n for n in mine if isinstance(n.get("figures"), dict) and (n["figures"].get("block") == thing)]
    if not rows:
        said = _grown_unknown(mine, "grown.hides", thing)
        return f"the plants' check says: {said}" if said else f"grown.hides said nothing of {thing}"
    floors, guesses, words = [], [], []
    for n in rows:
        f = n["figures"]
        eye = f.get("from") or ((n.get("about") or [None, "?"]) + [None])[1]
        floor = (f.get("hidden_share_by_year") or {}).get(by)
        leaves = (f.get("hidden_with_leaves_by_year") or {}).get(by)
        if not _num(floor) and not isinstance(leaves, dict):
            continue
        said = []
        if isinstance(leaves, dict):
            for season, month in (("midsummer", "June"), ("midwinter", "January")):
                if _num(leaves.get(season)):
                    guesses.append((f"from {eye} in {month}", float(leaves[season])))
                    said.append(f"{_fmt(leaves[season], 'share')} in {month}")
        if _num(floor):
            floors.append((f"from {eye}", float(floor)))
            said.append(f"at least {_fmt(floor, 'share')} by timber and stems alone")
        words.append(f"from {eye}: {', '.join(said)}")
    if not words:
        return f"grown.hides gives no figure for {thing}{_year(s, by)}"
    says, verdict = _by_guess(want, floors, guesses)
    lo = min((v for _, v in floors), default=0.0)
    return {"lo": lo, "hi": 1.0, "judged": (says, verdict), "at": None, "guess_low": min((v for _, v in guesses), default=None), "grown_notes": rows,
            "words": f"{_year(s, by).strip()} {thing} is hidden {'; '.join(words)}",
            "caveat": "with leaves is a guess from one grown run (each leaf a disc of the library's size); timber and stems alone are a floor"}


def _with_leaves(s, want: dict, reading, notes: list):
    """Shade of a place by a year, where the plants' grown.shade gives that year's figure with leaves: judged by the one-grown-run rule beside the timber-alone floor, both said."""
    if isinstance(reading, str) or want.get("by") is None:
        return reading
    note = next((n for n in notes if n.get("check") == GROWN_SHADE and isinstance(n.get("figures"), dict) and n["figures"].get("place") == want["of"]), None)
    f = note["figures"] if note else {}
    guess = (f.get("afternoon_shaded_share_with_leaves_by_year") or {}).get(want["by"])
    if not _num(guess):
        return reading
    bare = (f.get("afternoon_shaded_share_without_leaves_by_year") or {}).get(want["by"])
    alone = str(f.get("without_leaves_is") or "the timber alone")  # what the run's figure without leaves counts, in its own words
    with_ = str(f.get("with_leaves_is") or "with the grown leaves")
    floor = float(bare) if _num(bare) else reading["lo"]  # the run's own pair, one counting: the sky map's figure for the timber is another counting, never set beside it under one name
    says, verdict = _by_guess(want, [(alone, floor)], [(with_, float(guess))])
    if says == "no" and verdict.startswith("not by"):
        verdict = f"not by the one grown run: {with_} shade {_fmt(guess, 'share')} of it, the want is {_wanted(want, 'share')}"
    rays = f.get("counted_by") if isinstance(f.get("counted_by"), dict) else {}
    counted = f", counted by {rays['rays']} rays towards the sun from its middle, one each {rays.get('step_min')} minutes" if _num(rays.get("rays")) else ""
    words = (f"by the one grown run of this state, {with_} shade {_fmt(guess, 'share')} of a midsummer afternoon (noon to six by the sun) at {want['of']}"
             + (f", and {alone} {_fmt(bare, 'share')}" if _num(bare) else "") + counted)
    sky = f"; sun.place, counting the timber another way (from the library's sky map, in patches of sky), gives it {_fmt(reading['lo'], 'share')}, which is not used here" if _num(bare) else ""
    return {**reading, "judged": (says, verdict), "words": words, "grown_notes": [note], "lo": floor,
            **({"waits_on": {"no": "designer", "unknown": "library"}[says]} if says in ("no", "unknown") else {}),  # judged by a grown run: never waits on one
            "caveat": f"with the grown leaves is a guess from one grown run (each leaf a disc of the library's size); without them is a floor{sky}"}


READ = {"cover": _cover, "sun": lambda s, w, m: _sun(s, w, m, False), "shade": lambda s, w, m: _sun(s, w, m, True), "glue-lines": _glue,
        "moves": lambda s, w, m: _living(s, w, m, False), "hums": lambda s, w, m: _living(s, w, m, True), "largest-piece": _travel,
        "clear-height": _clear, "apart": _apart, "hold-down": _feet, "flowerless-months": _calendar, "hidden": _hidden, "longest-timber": _longest, "gate": _gate, "in-flower": _in_flower, "made-on-site": _on_site, "canopy": _canopy}


def _waiting(kind: dict, notes: list) -> str:
    """Why a measure has given nothing: the check that runs apart to wait for, named by its question as the table names it (voices.NAMES), in its own first words; or that the measure has not answered."""
    voice = kind["voice"]
    if voice:
        from . import voices

        name = voices.named(voice)
        said = next((n for n in notes if n.get("check") == f"voice.{voice}"), None)
        if said is not None:
            return f"waiting for the check of {name}, which has not finished: {_first(said.get('text'))}"
        return f"the check of {name} has given no {kind['check']} for this state of the folder: wait for it, or look again"
    return f"{kind['check']} has given nothing for this state of the folder"


# --- the kind of trouble, and who it waits on ---------------------------------------------

MEASURE_WORDS = {"cover": "cover", "sun": "sun", "shade": "shade", "glue-lines": "few glue lines", "moves": "little movement",
                 "hums": "a safe frequency", "largest-piece": "pieces that travel", "clear-height": "headroom", "apart": "room from neighbours",
                 "hold-down": "feet held down", "hidden": "a neighbour hidden", "flowerless-months": "something in flower", "longest-timber": "timbers short enough", "gate": "through the opening", "in-flower": "flowers when asked", "made-on-site": "little site work", "canopy": "cover overhead"}  # what a want asks for, in plain words
WAITERS = ("designer", "growth", "library", "maker", "engineer", "site")
COVER_SHORT = {"estimate": "cover asked for, not grown yet", "no": "cover short even growing fastest", "grown no": "cover grown, and short",
               "grown band": "cover grown, the runs either side of it", "grown one": "cover grown, one run only", "not led": "cover grown, a stem not led onto it"}  # a cover want's trouble, by what judged it


def figures_said(want: dict, reading: dict, unit: str, figures: dict) -> dict:
    """The figures of a want's note a folded row may give the range of, each with its plain name and unit (a share printed as a percent): low and high where they are figures,
    never the end a floor or a ceiling leaves open; never the want's own least or most."""
    if want.get("what") == "canopy" and not reading.get("grown_notes"):
        words = {"low": "timber and leaf over it together, the least", "high": "timber and leaf over it together, the most"}
    elif want.get("what") == "in-flower":
        words = {"low": "named months with nothing in flower"} if not reading.get("band") else \
            {"low": "named months with nothing in flower", "high": "and with those not known"}
    elif want.get("what") == "gate":
        words = {"low": "how far the tightest piece is past the opening, less than nothing where it passes"} if not reading.get("band") else \
            {"low": "how far its largest timber is past the opening", "high": "how far the whole is past the opening"}
    elif want.get("what") == "cover" and not reading.get("grown") and reading.get("ceiling"):
        words = {"high": "the most the stems can cover by then"}  # its low end is nothing by construction
    elif reading.get("grown"):
        words = ({"low": "least of the grown runs", "high": "most of the grown runs"} if reading.get("band")
                 else {"low": "covered in the one grown run, as modelled"})
    else:
        words = {"low": "least it can be", "high": "most it can be"}
        if reading.get("floor"):
            words.pop("high")
        if reading.get("ceiling"):
            words.pop("low")
    return {k: {"words": w, "unit": unit} for k, w in words.items() if _num(figures.get(k))}


def short_of(want: dict, says: str, waits: str | None) -> str | None:
    """The kind of trouble a want's note is, in at most eight plain words, no ids and no figures; None where nothing is open."""
    if says not in ("no", "unknown"):
        return None
    words = MEASURE_WORDS.get(want.get("what"), str(want.get("what") or "it"))
    if want.get("what") == "cover":  # the plants' figures are the most a stem can do: short of it is short at the fastest; reaching it waits on a growth run
        return COVER_SHORT["no"] if says == "no" else COVER_SHORT["estimate"]
    if says == "no":
        return f"{words} wanted and not held"
    if waits == "growth":
        return f"{words} not shown without a growth run" if len(words.split()) <= 2 else f"{words} waits on a growth run"  # the plants' voice's own words for cover
    return f"{words} wanted, not known yet" if waits != "library" else f"{words} wanted, no library figure"


def _near(want: dict, mine: list) -> list:
    """The notes of a want's measure about its thing (named in `about`, or the place their figures are of), or all of them for a want of the structure."""
    of = want.get("of")
    return [n for n in mine if of in (n.get("about") or []) or ((n.get("figures") or {}).get("place") == of if isinstance(n.get("figures"), dict) else False)] or (mine if of == "structure" else [])


def waits_on(want: dict, says: str, mine: list, waiting: str | None) -> str | None:
    """Who a want's open note waits on, from what it rests on: the notes of the measure about its thing (their own waits_on, the most of them), else
    a growth run where the figures wait for one, the plant library where they rest on its guesses, the designer where it is not held."""
    if says not in ("no", "unknown"):
        return None
    kind = WHAT.get(want.get("what"), {})
    plants = kind.get("voice") == "plants" or str(kind.get("check", "")).startswith(("plants.", "grown."))
    near = _near(want, mine)
    votes = [n.get("waits_on") for n in near if n.get("waits_on") in WAITERS and (plants or n.get("waits_on") != "library")]
    if votes:
        return max(WAITERS, key=votes.count)
    said = " ".join([waiting or ""] + [str(n.get("text") or "") for n in near])
    if plants and ("growth run" in said or "grown run" in said or str(kind.get("check", "")).startswith("grown.")):
        return "growth"
    if says == "no":
        return "designer"  # not held: the design must change to hold it
    if plants and any(r.get("status") == "guess" for n in near for r in n.get("rests_on") or [] if isinstance(r, dict)):
        return "library"  # the plant library's guessed figures; a structural measure's guesses (a wood's weight) are not the plant library's
    return "engineer" if kind.get("voice") == "standing" else None


RELATED = {"shade": ("gives.shade", "grown.shade"), "sun": ("gives.shade",)}  # checks besides the measure's own that say why its figure is open: what leaves add to shade waits on the plant library's leaf area index (gives.shade)
WAITS_ELSE = {"canopy": "library", "cover": "growth", "sun": "growth", "shade": "growth", "hidden": "growth", "flowerless-months": "library", "in-flower": "library",
              "moves": "engineer", "hums": "engineer", "hold-down": "engineer", "glue-lines": "maker",
              "largest-piece": "designer", "longest-timber": "designer", "gate": "designer", "made-on-site": "designer", "clear-height": "designer", "apart": "designer"}  # who answers an open want where no note says: what settles each measure's figure


def _missing_of(n: dict) -> list:
    """The figures a note says are missing, as it names them (its own `missing`, or its figures' `missing`): a list."""
    out = []
    for v in (n.get("missing"), (n.get("figures") or {}).get("missing") if isinstance(n.get("figures"), dict) else None):
        out += [str(x) for x in (v if isinstance(v, list) else [v] if isinstance(v, str) and v else []) if str(x) not in out]
    return out


def answered_by(want: dict, says: str, who: str | None, mine: list, notes: list, waiting: bool = False) -> dict:
    """Who answers an open want, as fields carried over from the notes of the check whose figure it reads: {"waits_on", "missing"}. `who` is what the want's own
    reading found (waits_on); where it found none, the open notes of the checks that say why its figure is open (RELATED) vote, and else the measure's own (WAITS_ELSE),
    unless the note waits for a check that runs apart (waits_for_check), which says it. `missing` is every figure those notes name as missing. Empty where nothing is open."""
    if says not in ("no", "unknown"):
        return {}
    what = want.get("what")
    near = _near(want, mine)
    related =[n for n in notes if isinstance(n, dict) and n.get("check") in RELATED.get(what, ()) and n.get("says") in ("no", "unknown")
               and (want.get("of") in (n.get("about") or []) or (n.get("figures") or {}).get("place") in (None, want.get("of")))]
    if not who and says == "unknown":
        votes = [n.get("waits_on") for n in related if n.get("waits_on") in WAITERS]
        who = max(WAITERS, key=votes.count) if votes else None
    if not who and not waiting:
        who = WAITS_ELSE.get(what, "designer" if says == "no" else "tool")
    missing = []
    if says == "unknown":
        for n in near + related:
            missing += [m for m in _missing_of(n) if m not in missing]
    return {k: v for k, v in (("waits_on", who), ("missing", missing)) if v}


# --- the check -----------------------------------------------------------------------------

def check(s: Structure, notes: list, folder=None, cures: bool = True) -> tuple[list, list, dict]:
    """Each want held against the figures in `notes` (every other check's and voice's notes for this state): the check run, its notes, no paint.

    With `cures` False it is a first pass, as the meetings and making checks give one: no offer is tried against a want. Each want that is not held and whose figure would be
    tried (TRIED, a folder given) says that moves that would move it are being looked for, and carries CURES_KEY: CURES_NOT_YET, so the table's pass apart asks again with cures on.
    Every verdict is the same either way. The same call with `cures` True gives the whole answer."""
    wants = of_(s, folder)
    if not wants:
        return [], [], {}
    counts = {word: 0 for word in N.SAYS}
    out, seen = [], set()
    for k, want in enumerate(wants):
        wid = want.get("id") if isinstance(want, dict) and isinstance(want.get("id"), str) and want.get("id") else f"want {k + 1}"
        faults = _faults(s, want, seen)
        seen.add(wid)
        if faults:
            note = N.note(CHECK, [wid], "unknown", f"{wid} cannot be judged: {'; '.join(faults)}.") | {"short": "a want that cannot be judged", "waits_on": "designer"}
            out.append(note)
            counts["unknown"] += 1
            continue
        asked, want = want, _as_judged(want)  # a want of its own field (an opening, months) is judged as its figure past it by at most nothing
        kind = WHAT[want["what"]]
        about = [wid, want["of"]]
        mine = [n for n in notes if isinstance(n, dict) and n.get("check") == kind["check"]]
        reading = READ[want["what"]](s, want, mine) if mine else _waiting(kind, notes)
        unit = kind["unit"]
        estimate, estimate_unit = reading, unit  # what the want reads before any grown run: it stands where the run judges nothing
        if want.get("as") == "share" and want["what"] == "cover":
            estimate, estimate_unit = _as_share(want, reading), "share"
        grown = _grown_cover(s, want, notes, reading) if want["what"] == "cover" else None  # a grown run of this very state settles what the library's pace cannot
        if grown is not None:
            reading, unit = grown, grown["unit"]
        else:
            reading, unit = estimate, estimate_unit
        if want["what"] == "shade":
            reading = _with_leaves(s, want, reading, notes)
        if want["what"] == "canopy":
            reading = _grown_canopy(s, want, reading, notes)
        unled = False
        if isinstance(reading, dict) and reading.get("grown_notes"):  # every figure read from a grown run goes through the one rule (grown_judges)
            first_says = reading["judged"][0] if reading.get("judged") else _judge(reading["lo"], reading["hi"], want)
            judges, left_out = grown_judges(want, first_says, reading["grown_notes"], want["of"] if want["what"] == "cover" else None)
            if not judges:  # the run left a support out: its figure is not a reading of the design, so the estimate stands and says why in one clause
                unled, why = True, f"the grown run could not lead {left_out} ({UNLED_WHY}), so it does not judge this"
                base = estimate if estimate is not reading else None
                if isinstance(base, dict) and not base.get("grown_notes"):
                    reading, unit = {**base, "caveat": "; ".join(x for x in (why, base.get("caveat")) if x), "unled": left_out}, estimate_unit
                else:
                    reading = why
            elif left_out:
                reading = {**reading, "held_without": left_out}
        head = f"{wid} ({want['what']} of {want['of']}, {_asked_words(asked) if want['what'] in ASKS_INSTEAD else _wanted(want, unit)}{' of its length' if want.get('as') == 'share' else ''}{_year(s, want.get('by'))})"
        carried, said_as, decision = [], {}, None
        if isinstance(reading, str):
            says, text, figures, at = "unknown", f"{head}: not known, {reading}.", {}, None
        else:
            says = _judge(reading["lo"], reading["hi"], want)
            verdict = {"fine": "held", "no": "not held"}.get(says)
            if reading.get("judged"):  # judged by the one-grown-run rule: its own word and verdict
                says, verdict = reading["judged"]
            cover_words = _cover_verdict(s, want, reading, says) if want["what"] == "cover" and want.get("as") != "share" else None
            if cover_words:  # where no growth run is made: what the library's pace does tell, never fine from a ceiling
                verdict = cover_words
            if reading.get("held_without") and verdict:
                verdict += f". Held even without the stems the grown run could not lead on ({reading['held_without']}: {UNLED_WHY})"
            if verdict is None:
                band = reading.get("band")
                edges = [x for x in (want.get("least"), want.get("most")) if x is not None]
                if band and any(band[0] + EPS < x < band[1] - EPS or (reading.get("ceiling") and band[0] < x - EPS <= band[1]) for x in edges):
                    verdict = f"not known: the ends, {_fmt(band[0], unit)} and {_fmt(band[1], unit)}, fall either side of it"
                else:
                    verdict = "not ruled out, and not shown"
            caveat = f"; {reading['caveat']}" if reading.get("caveat") else ""
            if reading.get("stopped") and says != "fine":  # not held where a plant on it is stopped by choice: said why, the verdict as it is
                caveat = f"; {reading['stopped']}" + caveat
            text = f"{head}: {verdict}. {reading['words'][0].upper()}{reading['words'][1:]}{caveat} ({kind['check']})."
            figures = {"want": {k2: asked.get(k2) for k2 in ("what", "of", "by", "least", "most", "as", *ASKED_FIELDS) if k2 in ("what", "of", "by", "least", "most") or asked.get(k2) is not None}, "from": kind["check"],
                       "low": None if math.isinf(reading["lo"]) else round(reading["lo"], 6), "high": None if math.isinf(reading["hi"]) else round(reading["hi"], 6)}
            if reading.get("band"):
                figures["band"] = [round(x, 6) for x in reading["band"]]
            if verdict not in ("held", "not held"):
                figures["verdict"] = verdict  # its own words, for a line too short for the whole text (the page's want line)
            if reading.get("guess_low") is not None:
                figures["guess_low"] = round(reading["guess_low"], 6)
            if want.get("as") == "share" and _num(reading.get("length")):
                figures["length_m"] = round(reading["length"], 4)
            said_as = figures_said(want, reading, unit, figures)
            at = reading.get("at")
            pending = False
            if says in ("no", "unknown"):
                if not cures and want["what"] in TRIED and folder is not None and _way(want, reading):
                    said, pending = LOOKED_FOR, True  # a first pass: no trial made
                else:
                    said, carried = offered(want, reading, notes, s, folder, wants)
                text += f" {said}" if said else ""
                holding = [m for m in carried if isinstance(m.get("would"), dict) and m["would"].get("against") == wid and m["would"].get("held")]
                if holding and all(m["would"].get("breaks") for m in holding):  # every move that holds it breaks another want: the designer's to choose, never the tool's to offer changing a want
                    decision = {"between": [wid, holding[0]["would"]["breaks"][0]], "want": holding[0]["would"]["breaks"][0]}
        note = N.note(CHECK, about, says, text, figures, phase=want.get("by"), moves=carried)
        if isinstance(reading, dict) and said_as:
            note["figures_said"] = said_as
        if decision:
            note["decision"] = decision
        if isinstance(reading, str) and kind["voice"] and (not mine or "wait for the check of" in reading):
            note["waits_for_check"] = kind["voice"]  # the check that runs apart it waits for, as voices knows it: the table reads this, never the words
        if isinstance(reading, dict) and says in ("no", "unknown") and pending:
            note[CURES_KEY] = CURES_NOT_YET
        grown_here = isinstance(reading, dict) and reading.get("grown")
        who = waits_on(want, says, mine, reading if isinstance(reading, str) else None)
        if grown_here:  # judged by a grown run: never waits on a growth run; a no is the designer's; a band either side waits on the library's range for a year's growth
            note["rests_on"] = reading["rests_on"]
            who = {"no": "designer", "unknown": "library"}.get(says)
        if isinstance(reading, dict) and reading.get("waits_on") in WAITERS + ("tool",) and says in ("no", "unknown"):
            who = reading["waits_on"]  # the reading's own: a figure the tool does not work out yet
        if unled and says == "unknown":
            who = "library"  # the simulator's limit, to be lifted in the plant library: another run would leave the same stem off
        answer = answered_by(want, says, who, mine, notes, waiting=bool(note.get("waits_for_check")))
        who = answer.get("waits_on")
        if who:
            note["waits_on"] = who
        if answer.get("missing") and not note.get("missing"):
            note["missing"] = answer["missing"]
        if grown_here and says == "unknown":
            guessed = [str(r["id"]) for r in reading.get("rests") or [] if r.get("id")]
            if guessed:  # what would narrow it, listed with the plant library's other figures to find
                note["missing"] = guessed
            note["short"] = COVER_SHORT["grown band"] if reading.get("band") else COVER_SHORT["grown one"]
        elif grown_here and says == "no":
            note["short"] = COVER_SHORT["grown no"]
        elif unled and says in ("no", "unknown"):
            note["short"] = COVER_SHORT["not led"] if want["what"] == "cover" else f"{MEASURE_WORDS.get(want['what'], want['what'])} grown, a stem not led on"
        elif short_of(want, says, who):
            note["short"] = short_of(want, says, who)
        if at is not None:
            note["at"] = at
        if isinstance(want.get("note"), str) and want["note"]:
            note["more"] = [want["note"]]
        out.append(note)
        counts[says] += 1
    out.sort(key=lambda n: N.PRESSING.index(n["says"]))
    more = ["A want is judged only from a measure's figures, never from its words. Where the figures allow values on both sides of what is wanted (a band, or a floor or ceiling on the side that cannot settle it), it says unknown, never fine.",
            "\"figures\": low and high are the values the figures allow (null where there is no end), band the slow and fast ends where there are two."]
    return [{"id": CHECK, "asks": ASKS, "book": None, "wants": counts, "more": more}], out, {}
