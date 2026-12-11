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
    python -m bower.table look <working folder> [--phase=<id>] [--needs] [--no-judging]   run the checks now and say what they say (of one year); --needs: only what it is for, every no, every unknown a move would answer, a line a question, and the moves. Each offer is then judged by take's rule in a process apart, picked up by the next look or said (with --wait=all, before it answers; --no-judging, for a script that reads no offer, starts none)
    python -m bower.table said <working folder> [--phase=<id>]   say what the notes beside it say (of one year)
                                       (--more: each note's evidence too, under its text)
    python -m bower.table counts <working folder>        what counts as structure in each year, as planned and as recorded
    python -m bower.table watch <working folder>         keep answering as the folder changes
    python -m bower.table nudge <working folder> <line> <anchor> <dx> <dy> <dz>
    python -m bower.table string <working folder> <line> [--side=<face> --off=<m> --diameter=<mm, 1 to 60> --from=<m> --to=<m> --id= --fixing=<id> --why=<words>]   a cable along a line
    python -m bower.table span <working folder> <cable id> <line>@<m> <line>@<m> [--diameter=<mm, 1 to 60>] [--fixing=<id>] [--why=<words>] [--through=<line>[,<line>]]   a straight cable across a gap, from a point on one line to a point on another (--through: the timbers it is meant to pass through, each drilled for it; refused where it does not pass inside one)
    python -m bower.table restring <working folder> <cable> [--side= --off=<m> --diameter=<mm> --from=<m> --to=<m> --fixing=<id> --why=<words>]   (a span: --from=<line>@<m> --to=<line>@<m>, in place, all else and its plants kept; --through=<line>[,<line>] or --through=none)
    python -m bower.table unstring <working folder> <cable>
    python -m bower.table plant <working folder> <plant id> <taxon> <bed> <climbs,comma,separated or -> [--stock-diameter= --stock-length= --stock-age= --cut= --stop=<m>] [--only] [--unknown-kind]   on each copy of its module too, unless --only; its line says its route. A kind the plant library does not hold is refused, naming the nearest it holds, unless --unknown-kind. --stop=<m> ends its route that far along its last support (- clears it)
    python -m bower.table unplant <working folder> <plant id> [--with] [--only]   (--with takes the stems trained from it too; --only leaves its copies)
    python -m bower.table taxa [<word>]                        the plants the library holds (that word in their names)
    python -m bower.table phase <working folder> <phase id> <year> <name>
    python -m bower.table train <working folder> <member id> <plant> <line or cable> [--from= --to= --side= --gap= --after= --tie= --counts=<mm>@<phase>]
    python -m bower.table bond <working folder> <bond id> <member>@<at_m> <member or line:<line>>@<at_m> --how= --held= --bark= --plan=<state>@<phase>,... [--test=<what>]
    python -m bower.table retrain <working folder> <member> [--side= --from= --to= --gap= --tie=]   change a stem in place, keeping its bonds where they still lie on it
    python -m bower.table untrain|unbond|unphase <working folder> <id>
    python -m bower.table take <working folder> <n> [<n> ...] | --check=<check id> [--keep]   make moves offered in the last look (could [n]), in order. Refused once the folder has changed (look again); a move that leaves a fault, or after which a check says a new no of what it touched or a want no longer holds, is taken back (--keep keeps the second). An offer that says it breaks a want is not made without --keep. A want that rests on a voice (the plants') is judged only as far as that voice has answered: one that breaks when the voice answers later is said first by the next look, with back. An offer of several moves is one change: one row in the journal, one back
    Any move, and take, takes --by=hand or --by=agent: who made it, written with its row in the journal (left out, each move says its own)
    python -m bower.table accept <working folder> <n> [<n> ...] (a run as a cost row prints it: 31 to 52) | --note=<check>:<kind>:<about,..>[:<year>] [--why=<words>]   say yes to a cost (look --stops numbers each): it is then not counted as open, and lapses when its note goes or its figures change; a no or an unknown is refused
    python -m bower.table unaccept <working folder> <n> | --note=...   take a yes back (n: its place among the costs accepted, as look --stops gives it)
    python -m bower.table take <working folder> '<command>' ['<command>' ...] [--keep]   whole commands in quotes, as a note gives them, made with the same guards; several are made in order as ONE change, judged once at the end and taken back by one back
    python -m bower.table place <working folder> <id> --at=<x,y> --size=<w>x<d> [--turned=<deg>] [--headroom=<m>] [--note=]   what the design is for: a box on the ground; and unplace <folder> <id>
    python -m bower.table block <working folder> <id> --at=<x,y> --size=<w>x<d> --height=<m> [--turned=<deg>] [--base=<m>] [--fixing=none] [--note=]   a neighbour, not ours (a wall, a building); --fixing=none: nothing of ours may be fixed to it (no tie to it; --fixing=- takes that back); and unblock <folder> <id> [--with] (--with takes the ties to it too)
    python -m bower.table tie <working folder> <tie id> <line>@<m> --to=<block id> [--at=<x,y,z>] [--holds=pin|stiff] [--with=<anchor id>] [--why=<words>]   a line held to a block at a station (--at left out: the nearest point of the block's faces; --with: the anchor that fixes it, of the book of details, which `details` lists); its copies get their own; and untie <folder> <tie id>
    python -m bower.table container <working folder> <id> <line>@<m> --volume=<litres> [--side=<face> --size=WxDxH --from=<phase> --until=<phase> --until-bond=<bond> --why=]   soil hung at height for adding plants, taken off when they have joined those below (or --on-block=<block> --at=x,y,z in place of <line>@<m>); its copies get their own; and uncontainer <folder> <id>. A plant's bed may name a container
    python -m bower.table route <working folder> <id> --what=water|nutrient|sensor|power --along=<line>:<from>-<to>[:channel|bore|clipped][@<face>][,<line>:...] --serves=<id,id> [--from=x,y,z --diameter=<mm>]   a conduit through or on the members, each stretch following on from the last within 0.3 m; and unroute <folder> <id>
    python -m bower.table extend <working folder> <line> --start=<m> | --end=<m> [--with]   run a timber on at one end, straight along its way there (below nothing cuts it back); everything stated along it keeps its place in space (--with takes what would fall off a cut)
    python -m bower.table want <working folder> <id> <measure> <of> [--by=<phase>] [--least=<n>] [--most=<n>] [--opening=<width>x<height>] [--months=<months>] [--note=]   what it is for, as a figure a measure gives (a want refused prints each measure in a line; a percent on cover is a share of what is to be covered, 100% to its end; --opening, metres, for gate; --months, as Dec-Feb or 12,1,2, for in-flower); and unwant <folder> <id>
    python -m bower.table try <working folder> <n> [<n> ...] | '<command>' ['<command>' ...] [--each] [--wait=]   a command whole or short ('reshape R4 --turn=30'); several are made in order, each on top of the last, or with --each each alone, a line each: what moves would do, made on a scratch copy and thrown away: the folder is not touched
    python -m bower.table foot <working folder> <foot> --holds=stiff|pin [--what=<words>] [--shoe=<id>] [--why=<words>] | --unstated   what holds a foot (its copies follow)
    python -m bower.table unmodule <working folder> <module>   the module's lines and what hangs on them stand by themselves; its copies stay, as lines of their own
    python -m bower.table new <working folder> [--name=<words>] [--latitude=<deg>] [--north=<deg>]   begin from nothing: flat ground and a site
    python -m bower.table bed <working folder> <id> --at=<x,y> --radius=<m> [--module=<id>] [--depth=<m>]   --at is its middle; a bed that is there already is moved (--at) or resized (--radius), its plants and their routes kept, its copies with it; and unbed <folder> <id>
    python -m bower.table view <working folder> <id> --from=<x,y,z> --to=<x,y,z> [--lens=<mm>] [--phase=<id>] [--note=]   and unview <folder> <id>
    python -m bower.table module <working folder> <type> <line,line,...> --copies='[{"id":"B","at":[x,y,0],"turned":180}]' [--id=A]
    python -m bower.table stays <working folder> <line> [--from=<phase>] [--until=<phase>] | --always   when a line is there (on its copies too)
    python -m bower.table sense <working folder> <id> <on> [--at=<m>] --reads=<what> [--note=<words>]   a sensor on a line, a living member or a bond (no --at on a bond)
    python -m bower.table unsense <working folder> <id>
    python -m bower.table parts <working folder> [<id>] [--json]   what is there: modules, lines and their faces in words and by compass, what comes near, beds, plants, stems ... (with a line: how near it comes to every other)
    A face (--side=) is depth+, depth-, width+, width-, or said: up, down, towards-middle, away, clockwise, anticlockwise, north, south, east, west.
    Every move prints what it did and what changed in what the checks say (--all: everything). look, take and every move wait for the voices at most --wait=<seconds> (2; 0 never waits; all waits for each as long as it takes): one still working is named, its answer left out, and it is left to answer for the next said. look and said take --about=<id> and --check=<check id>; said never runs a check.
    python -m bower.table record <working folder> '<json line>'      add what happened to the record (bower/record.py)
    python -m bower.table planted <working folder> <YYYY-MM-DD or ->  the day it was planted (- takes it away)
    python -m bower.table draw <working folder> <new line> --anchors='<json>' [--like=<line>] [--section=<w>x<d mm> --word=<rib ...>] [--depth-towards=<x,y,z | up | middle | north ...>] [--module=] [--facing-like]   with no --like, --section and --word are needed; --like gives its section and when it is there, not its facing (--facing-like does)
    python -m bower.table reshape <working folder> <line> --section=<w>x<d mm>   a new section, its curve and facing kept, on its copies too (refused, naming it, where something stated on it would not fit)
    python -m bower.table reshape <working folder> <line> --flat   its curve laid in one plane by the making check's rule, its ends kept, on its copies too
    python -m bower.table reshape <working folder> <line> --turn=<degrees>   its section turned that much about its centre line at every anchor, its twist kept (the turn the making check offers)
    python -m bower.table reshape <working folder> <line> [--anchors='<json>'] [--depth-towards=...]   a new curve (an anchor giving its own facing keeps it; the rest carried with least turn); --depth-towards sets the facing at the START only, carried with least turn as draw does, which is not --turn. What hangs on it stays
    python -m bower.table look <working folder> --only=<check id>[,<check id>...] [--lines=<line>,...] [--fresh]   ask those checks alone (in-process checks by their ids, as timber.meet or room.spans; a voice by voice.<id> or a check it gives), nothing else run, no voice not named started, nothing written: their notes as JSON. --lines: the lines one move changed, for a check that can answer for those alone. --fresh on any look: every check asked again, nothing kept
    python -m bower.table look <working folder> --year=<n> [--about=<plant>]   how far each plant has climbed by the end of that year, along its route and on each support, slow to fast; then each bed, least covered first (said takes it too)
    python -m bower.table look <working folder> --stops [--all] [--json]  what stops it, under who must answer: you (with a move, or none), a growth run, the plant library, the fabricator, an engineer, the site; and what no rule sorts (said takes it too). --how-sorted, a switch for the tool's makers, not a designer: in place of that, each fact the sorting read off a note's words where its check gave no field
    python -m bower.table details <working folder>   what the book of details holds: bolts (join --with=), cable fixings (string, span, restring --fixing=), foot shoes (foot --shoe=)
    python -m bower.table grow <working folder> [--check] [--drawing] [--planting-year=] [--seed=]   grow its planting (drawings-in-code/table/grow.mjs): minutes; not a move, nothing in the design changes; the plants' voice is asked again after. --check: the simulator's own check of the plan, nothing grown, in a second (accepted, refused with its words, or not checked)
    python -m bower.table branch <working folder> <new line> <parent>@<m> --to=x,y,z [--over=<m, 0.6>] [--side=<face; the one nearest the target>] [--section=<w>x<d mm; the parent's>] [--via=x,y,z]   a fork: flank to flank with its parent up to m, then away with no kink; the stretch stated bound, made in the shop
    python -m bower.table remove <working folder> <line> [--with]
    python -m bower.table join <working folder> <meeting id> <line>@<at_m> <line>@<at_m> --what=lap|bolted|bound|splice [--over=<m>] [--made=shop|site] [--cut=half|first|second|<share 0 to 1>] [--with=<bolt id> --count=<n>] [--holds=stiff|pin|unstated] [--fit=curve|slot] [--uncut=yes|clear] [--why=<words>] [--note=<words>]   (--uncut=yes: of a binding, bound as the two lie with nothing cut, a strap or a lashing, and no bolt; --cut: of a lap, the share of the pass cut out of the first timber; --fit=curve: of a lap, the notch's walls follow the crossing timber instead of straight sides: five-axis work the fabricator must confirm; --with: a bolt of the book of details. Given again, what is not given is kept; --<name>=- takes one away)
    python -m bower.table unjoin <working folder> <meeting id>    and its copies
    python -m bower.table pass <working folder> <id> <line>@<m> <line>@<m> [--why=<words>]   two timbers that pass close on purpose, not joined (the answer to "did you mean them to meet?" when they are not to): refused where they are stated to meet there; on each copy too; and unpass <folder> <id>
    python -m bower.table site <working folder> [--latitude=<degrees> --north=<degrees clockwise from +Y>]
    python -m bower.table back <working folder>          take the last change back
    python -m bower.table freeze <working folder> <new frozen folder>

Two movers at once. Every move reads the folder, changes it and writes it, and holds the
folder's lock (`table.lock`) for that whole span, so two moves made in the same instant are
made one after the other and neither is lost. A mover that finds the lock held waits up to
LOCK_WAIT_S, then is refused with who holds it, doing what, since when. A lock held longer than
LOCK_STALE_S (no move takes a tenth of that) is taken to be left by a process that died: the
next mover breaks it, and the journal says so in an entry that is no change and that `back`
passes over. `look` takes the lock only for the instant it reads the two files (and reads
without it if it cannot have it within LOOK_WAIT_S), never while its checks and voices run;
its notes are stamped with the state it read, so if a move lands meanwhile they are stale and
say so, and the next look answers for the move.
"""
from __future__ import annotations

import collections
import contextlib
import copy
import functools
import inspect
import json
import math
import os
import random
import re
import shutil
import socket
import sys
import threading
import time
import uuid
from contextlib import contextmanager
from dataclasses import replace as _replace
from datetime import datetime, timezone
from pathlib import Path

from . import counts as C
from . import making
from . import meetings
from . import reach
from . import notes as N
from . import record as R
from . import room
from . import structure
from . import travel
try:  # what the design is for: bower/places.py, written by another hand; asked where it is there
    from .places import check as places_check
except ImportError:
    places_check = None
try:  # a neighbour: bower/blocks.py
    from .blocks import check as blocks_check
except ImportError:
    blocks_check = None
try:  # what it is for, held against what the others measure: bower/wants.py
    from . import wants as wants_module
except ImportError:
    wants_module = None
WANTS_UNJUDGED = "wants are not judged here yet"
WANTS_CHECK = "wants.held"
from . import voices
from .book import Book, BookError, read as read_book
from .centreline import Anchor, BezierPath, add, norm, reject, sub, unit
from .member import Member
from .structure import Structure, StructureError

BOOKS = Path(__file__).resolve().parents[1] / "book"
MAKING_BOOK_VARIABLE, CARE_BOOK_VARIABLE, TRAVEL_BOOK_VARIABLE = "BOWER_MAKING_BOOK_DIR", "BOWER_CARE_BOOK_DIR", "BOWER_TRAVEL_BOOK_DIR"  # where to look for making.json, care.json and travel.json instead of bower-blender/book (tests point them at books of their own, or at nothing)


def _book_path(name: str, variable: str) -> Path:
    """Where a book is read from: the folder its variable names, where it is set, or bower-blender/book."""
    folder = os.environ.get(variable)
    return (Path(folder) if folder else BOOKS) / name
JOURNAL_FILE = "journal.jsonl"
ACCEPTED_FILE = "accepted.json"  # costs the designer has said yes to, beside the structure and not in it: a yes is a judgement of a note, not a fact of the building, so no check, voice, kept answer or look's numbers turn on it; journalled, so back takes one back
MORE_MAKING = (lambda s, book, folder, cures=True: making.send_check(s, book, folder, cures=cures),)  # checks on making beyond making.check, run in the look beside it and kept with it: making.send, the maker's verdict as a check at the table (cures False: its first pass, no trial made)
SEND_CHECK = getattr(making, "SEND", "making.send")
OFFERS_KEPT_FILE = "offers.kept.json"  # what was found when each offer was made on a scratch copy and judged, for one state of the folder
KEPT_FILES = (making.KEPT_FILE, getattr(making, "SEND_KEPT_FILE", "making.send.kept.json"), getattr(making, "SEND_FIRST_FILE", "making.send.first.kept.json"), "meetings.kept.json", "travel.kept.json", "checks.kept.json", OFFERS_KEPT_FILE)  # the checks' kept answers in a working folder (each written through a .part): cleared by start, carried by a try
SOUND = "file.sound"
ASKS_SOUND = "Does the description hold together?"
CABLE_DEFAULTS = {"from_m": 0.0, "to_m": None, "side": "depth+", "off_m": 0.05, "diameter_mm": 4.0}  # a cable put along a line where nothing else is said
CABLE_FIELDS = ("from_m", "to_m", "side", "off_m", "diameter_mm", "surface", "standing", "note", "fixing", "why")  # what a cable along a line may be given
SPAN_FIELDS = ("diameter_mm", "surface", "standing", "note", "fixing", "why", "from_end", "to_end", "through")  # and a span (its ends, each (line, m), given in place)


def _made_words(made) -> str:
    """Where a meeting is made, as a person says it: "made in the shop", "made on site"."""
    return {"shop": "made in the shop", "site": "made on site"}.get(made, f"made {made}")


def stated_words(kind: str, thing: dict | None) -> str:
    """What is now stated of a meeting, a cable or a foot, whole, in one clause: what a stating move's line ends with."""
    if not isinstance(thing, dict):
        return ""
    why = f" (why: {thing['why']})" if thing.get("why") else ""
    if kind == "meetings":
        bolts = (f", {thing['count']} x {thing['with']}" if thing.get("count") else f", with {thing['with']}") if thing.get("with") else ""
        rest = "".join(x for x in (bolts, f", holds {'stiff' if thing.get('holds') == 'stiff' else 'as a pin'}" if thing.get("holds") else "",
                                   f", over {thing['over_m']:g} m" if thing.get("over_m") else "", f", {_made_words(thing['made'])}" if thing.get("made") else "",
                                   ", bound as they lie with nothing cut" if thing.get("cut") == UNCUT else "",
                                   f", {thing['cut_share']:g} of the pass cut from the first" if thing.get("cut_share") is not None else "",
                                   ", its notch cut to the crossing timber's curve" if thing.get("fit") == "curve" else ", its notch a straight slot" if thing.get("fit") == "slot" else ""))
        ends = ", ".join(f"{e.get('line')} at {e.get('at_m'):.2f} m" for e in thing.get("joins") or [] if isinstance(e, dict) and isinstance(e.get("at_m"), (int, float)))
        return f"{thing.get('id')}: {thing.get('what')}{rest}; {ends}{why}"
    if kind == "cables":
        fixing = f", fixed with {thing['fixing']}" if thing.get("fixing") else ""
        if thing.get("kind") == "span":
            (a, b) = (thing.get("ends") or [{}, {}])[:2]
            drilled = [t for t in thing.get("through") or [] if isinstance(t, str)]
            through = f", through {', '.join(drilled[:-1]) + ' and ' + drilled[-1] if len(drilled) > 1 else drilled[0]} (a hole drilled in {'each' if len(drilled) > 1 else 'it'})" if drilled else ""
            return f"{thing.get('id')}: a span from {a.get('line')} at {a.get('at_m', 0):.2f} m to {b.get('line')} at {b.get('at_m', 0):.2f} m, {thing.get('diameter_mm', 0):g} mm{fixing}{through}{why}"
        to = "its end" if thing.get("to_m") is None else f"{thing['to_m']:.2f} m"
        return f"{thing.get('id')}: along {thing.get('line')} from {thing.get('from_m') or 0:.2f} m to {to}, {(thing.get('off_m') or 0) * 1000:.0f} mm off its {thing.get('side')} face, {thing.get('diameter_mm', 0):g} mm{fixing}{why}"
    if kind == "feet":
        d = thing.get("detail")
        held = "its detail not stated" if not isinstance(d, dict) else f"holds {'stiff' if d.get('holds') == 'stiff' else 'as a pin'}" + (f", {d['what']}" if d.get("what") else "") + (f", shoe {d['shoe']}" if d.get("shoe") else "")
        return f"{thing.get('id')}: {held}{why}"
    return ""
DETAILS_BOOK_VARIABLE = "BOWER_DETAILS_BOOK_DIR"  # where the book of details is read from, where it is set (else bower-blender/book)
DETAIL_KINDS = {"bolts": "bolt", "fixings": "cable fixing", "shoes": "foot shoe", "anchors": "anchor"}  # what the book of details holds, and what each is called


def details_book() -> dict | None:
    """The book of details (book/details.json: bolts, fixings, shoes, each entry with an id), or None where this checkout has none. Read only here, so a test can hand the table a made-up book. One that is not JSON is refused, in words."""
    path = _book_path("details.json", DETAILS_BOOK_VARIABLE)
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise TableError(f"the book of details ({path}) cannot be read: {error}") from None


def _detail(kind: str, value: str) -> str:
    """An id of the book of details, of one kind (bolts, fixings, shoes), as given. Refused, in words, where there is no book (so nothing is written) or the book does not hold it, naming the ids it does hold."""
    book = details_book()
    word = DETAIL_KINDS[kind]
    if book is None:
        raise TableError(f"there is no book of details in this checkout (bower-blender/book/details.json), so no {word} can be named: nothing was written")
    held = [e.get("id") for e in book.get(kind) or [] if isinstance(e, dict) and e.get("id")]
    if value not in held:
        import difflib

        near = difflib.get_close_matches(str(value), held, n=3, cutoff=0.5)
        article = "an" if word[:1] in "aeiou" else "a"
        raise TableError(f"{value!r} is not {article} {word} the book of details holds" + (f": the nearest {'is' if len(near) == 1 else 'are'} {', '.join(near)}; it holds" if near else ": it holds")
                         + f" {', '.join(held) or 'none'}")
    return value


def details_words() -> str:
    """What the book of details holds, a line a kind: the ids a move can name (join --with, string, span or restring --fixing, foot --shoe)."""
    book = details_book()
    if book is None:
        return "There is no book of details in this checkout (bower-blender/book/details.json): no bolt, cable fixing or foot shoe can be named yet."
    out = [f"The book of details ({book.get('name') or 'details.json'}):"]
    moves = {"bolts": "join ... --with=<id> --count=<n>", "fixings": "string, span or restring ... --fixing=<id>", "shoes": "foot ... --shoe=<id>", "anchors": "tie ... --with=<id>"}
    for kind, word in DETAIL_KINDS.items():
        entries = [e for e in book.get(kind) or [] if isinstance(e, dict) and e.get("id")]
        out.append(f"  {word}s ({moves[kind]}): " + ("; ".join(f"{e['id']}" + (f" ({e['what']})" if e.get("what") else "") + (f" [{e['status']}]" if e.get("status") else "") for e in entries) or "none"))
    return "\n".join(out)


class TableError(ValueError):
    """A move that cannot be made at the table."""


def book_of_making() -> Book | None:
    """The book of making figures, or None where this checkout has none (book/ is not in git). One that is there and faulty is refused, in words."""
    path = _book_path("making.json", MAKING_BOOK_VARIABLE)
    return read_book(path) if path.exists() else None


def _no_book(s: Structure) -> tuple[list, list, dict]:
    """What the checks on making say where there is no book: each answers once, unknown, and says why."""
    where = "bower-blender/book/making.json"
    text = f"There is no book of making figures in this checkout ({where}), so nothing here can say "
    why = {making.LAMINATE: "whether the line can make each rib, or with what lamellae.", making.TWIST: "whether the line can give each rib its twist.", making.LENGTH: "whether each rib fits the bed it is formed on."}
    checks = [{"id": key, "asks": asks, "book": None, "lines": {word: (len(s.lines) if word == "unknown" else 0) for word in N.SAYS}} for key, asks in making.ASKS.items()]
    return checks, [N.note(key, [], "unknown", text + why.get(key, "what it asks.")) for key in making.ASKS], {}


WAITING = "trees.waiting"
BESIDE_BED_M = 0.5  # a line end this far beyond a bed's edge, at about its level, is a line a tree in it can be trained up. A choice of this tool
ASKS_WAITING = "Is a stem trained from each tree planted to be trained?"


def _trees_waiting(s: Structure, folder) -> list:
    """A note for each tree planted to be trained (a plant with its stock, climbing nothing) that no stem is trained from yet: unknown, with the train command along the line that starts nearest its bed."""
    trained = {m.get("plant") for m in s.living_members if isinstance(m, dict)}
    beds = {b.get("id"): b for b in s.beds if isinstance(b, dict) and structure._point(b.get("at_m"))}
    taken = set(structure.things(s))
    out = []
    for p in s.plants:
        if not isinstance(p, dict) or p.get("climbs") or p.get("id") in trained or not isinstance(p.get("stock"), dict):
            continue
        bed, best = beds.get(p.get("bed")), None
        if bed is not None:
            for m in s.lines:
                for end, anchor in (("start", m.path.anchors[0]), ("end", m.path.anchors[-1])):
                    reach = math.hypot(anchor.co[0] - bed["at_m"][0], anchor.co[1] - bed["at_m"][1])
                    if reach <= (bed.get("radius_m") or 0.0) + BESIDE_BED_M and abs(anchor.co[2] - bed["at_m"][2]) <= 0.5 and (best is None or reach < best[0]):
                        best = (reach, m, end)
        member_id = _free(f"{p['id']}.S1", taken)
        if best is not None:
            _, m, end = best
            command = f"python -m bower.table train {folder} {member_id} {p['id']} {m.id} --side=away" + (f" --from={structure.as_filed(m).path.length:.4f} --to=0" if end == "end" else "")
            words = f"Train a first stem from it along {m.id}, which {'starts' if end == 'start' else 'ends'} in its bed, on the face away from the middle (choose the face): {command}"
        else:
            command = f"python -m bower.table train {folder} {member_id} {p['id']} <line> --side=<face>"
            words = f"Train a first stem from it along a line: {command}"
        out.append(N.note(WAITING, [p["id"]], "unknown", f"{p['id']} is planted to be trained ({p.get('taxon')}, its stock given), and nothing is trained from it yet, so nothing can be said of it as a tree.",
                          moves=[{"do": "train", "plant": p["id"], "command": command, "words": words}]))
    return out


def _kept_apart(by_check: dict, checks: list, paint: dict, group: str) -> None:
    """Keep one source's paint apart from the rest, under its check's id where it ran one check, or under `group` where its one paint is for several."""
    if paint:
        by_check[checks[0]["id"] if len(checks) == 1 else group] = paint


UNJUDGED_SAID = " (not yet tried against the other checks)"  # said of an offer not yet judged; take judges it all the same
TRIED_BEFORE_SAID = " (tried before the last change elsewhere: being tried again)"  # said of an offer whose verdict (or whose cure) was found in an earlier state: never the plain tried mark


def _offer_mark(o: dict | None) -> str:
    """What is said after an offer's number: not yet tried, or tried before the last change elsewhere; nothing where it was tried in this state."""
    return "" if not o else UNJUDGED_SAID if o.get("unjudged") else TRIED_BEFORE_SAID if o.get("tried_before") else ""
REFUSED_WORDS = re.compile(r"\b(would be |is |are )?refused\b", re.I)  # an offer whose own words say the move is refused is never numbered


def offer_commands(move: dict) -> list:
    """The table commands an offered move is made of, in order: its `commands` where it has them, else its `command`, and an older offer's `and_then` (a second command to make with it) after that. One change, however many."""
    if not isinstance(move, dict) or not isinstance(move.get("command"), str):
        return []
    listed = [c for c in move.get("commands") or [] if isinstance(c, str)]
    if listed:
        return listed
    second = move.get("and_then")
    return [move["command"]] + ([second] if isinstance(second, str) and second.startswith("python -m bower.table ") else [])


def offer_breaks(move: dict) -> list:
    """The wants an offered move says it breaks: the offering check's own word (`breaks_wants`, or a stop's `breaks` from the plants' voice), and any want its judging found no longer held."""
    out = [str(w) for w in (move.get("breaks_wants") or []) if w]
    stop = move.get("stop")
    out += [str(w) for w in ((stop.get("breaks") or []) if isinstance(stop, dict) else []) if w]
    out += [str(a) for x in move.get("makes_noes") or [] if isinstance(x, dict) and x.get("check") == WANTS_CHECK for a in x.get("about") or []]
    return list(dict.fromkeys(out))


def _short_command(command: str) -> str:
    """A table command said short: its move and what it is of ("extend B5", "join MT.2")."""
    words = command.split()
    return f"{words[3]} {words[5]}" if len(words) > 5 else " ".join(words[3:5]) if len(words) > 3 else command


def several_words(commands: list) -> str:
    """The head of an offer of several commands: how many, made as one change, and each said short."""
    shorts = [_short_command(c) for c in commands]
    listed = ", then ".join(shorts) if len(shorts) <= 6 else ", then ".join(shorts[:5]) + f", and {len(shorts) - 5} more"
    return f"{len(commands)} moves, made as one change and judged once at the end: {listed}."


def _numbered(notes: list, pairs: dict | None = None) -> list:
    """Number every offered move that can be taken as it stands, in the order of the notes, and give back the offers: each its number, the notes it is under (their places), the command and the words.

    Not numbered, and shown as words: a command with a blank to fill in (<bond id>), and an
    offer whose own words say it is refused. One command offered by several notes has one
    number, naming each. An offer that is the copy of one already numbered (the same move, by
    the same check, about the copies in another module of what that one is about) has no number
    of its own: it is made with the original, which says so.
    """
    offers, by_command, pairs = [], {}, pairs or {}
    for at, n in enumerate(notes):
        for move in n.get("moves", []):
            if not (isinstance(move, dict) and isinstance(move.get("command"), str)):
                continue
            command = move["command"]
            commands = offer_commands(move)
            if any(re.search(r"<[^<>]*>", c) for c in commands) or REFUSED_WORDS.search(move.get("words", "")):
                continue
            if len(commands) > 1 and not re.search(r"\b\w+ moves, made as one change", move.get("words", ""), re.I):  # the check that offered it may have said so already
                move["words"] = several_words(commands) + " " + move.get("words", "")  # says it is several before what it does
            key = tuple(commands)  # one number a move: the same commands offered by several notes share it, but two moves that only begin alike do not
            if key in by_command:
                same = by_command[key]
                move["n"] = same["n"]
                same["notes"].append(at)
                same["about"] += [a for a in n.get("about") or [] if a not in same["about"]]  # an offer on several notes acts on all they are about: the page lights each, the line names each
                continue
            verb = command.split()[3] if len(command.split()) > 3 else None
            original = next((o for o in offers if o["verb"] == verb and o["check"] == n["check"] and n["about"] and o["about"] and o["note"] != at and not set(n["about"]) & set(o["about"])
                             and all(any(a in [x for x, _ in pairs.get(b, ())] for b in o["about"]) for a in n["about"])), None)
            if original is not None:
                move["copy_of"] = original["n"]
                original["copies"] += [a for a in n["about"] if a not in original["copies"]]
                notes[original["note"]]["moves"][original["move"]].setdefault("copies", []).extend(a for a in n["about"] if a not in notes[original["note"]]["moves"][original["move"]].get("copies", []))
                continue
            move["n"] = len(offers) + 1
            offer = {"n": move["n"], "note": at, "notes": [at], "move": n["moves"].index(move), "command": command, "words": move.get("words", ""), "check": n["check"], "about": list(n["about"]), "verb": verb, "copies": []}
            if len(commands) > 1:
                offer["commands"] = commands
            if move.get("makes_noes"):  # `take` would take it back: said, and kept, so the page can say so too
                offer["makes_noes"] = move["makes_noes"]
            if move.get("unjudged"):
                offer["unjudged"] = True
            if move.get("tried_before"):
                offer["tried_before"] = True
            breaks = offer_breaks(move)
            if breaks:
                offer["breaks_wants"] = breaks
            offers.append(offer)
            by_command[key] = offer
    return offers


JUDGED = {"offers": 0}  # how many offers this process has made and judged on a scratch copy: what a test counts, never a time


def _refused_offers(folder, notes: list, book: Book | None = None, judge: bool = False, of: str | None = None, only: set | None = None) -> int:
    # `only`: the ids of the moves to put through, of all `notes` (which still say who offers each, so that what is kept is found by the same key)
    """Put each commanded offer through its move's own refusals before it is numbered: made on a scratch copy of the folder's two files (no voices asked), one offer at a time, all of its commands as one change.
    An offer that `take` would refuse is a fault of the tool, not the designer's to find: it is not numbered (its command is taken off it, kept as `refused_command`), and its words say the table
    would refuse it and why, so it is said among the tool's own gaps. Gives back how many were refused.

    With `judge`, each offer made there is then judged by the rule `take` keeps a move by (`_counted_against`: a new no of what it touched, or a want that no longer holds), with the
    checks of this process and the voices' answers left as they were. One that `take` would take back is still offered, and numbered, but never as a clean cure: its words begin by saying so
    ("Cures this; makes a new no: ..."), it carries `makes_noes`, and `_sorted_offers` puts it after the offers of its note that make none. Without `judge`, only what was judged before
    for this very state is used (offers.kept.json); an offer not yet judged carries `unjudged`, and a look says so of it, and asks for the judging apart (`judge_offers`)."""
    import tempfile as _tempfile

    tried, count, moved = {}, 0, False
    owners = {}  # the commands of an offer, and what the notes offering it are about: what `take` counts as touched
    for n in notes:
        for m in n.get("moves") or []:
            if isinstance(m, dict) and _takeable(m.get("command")):
                owners.setdefault(tuple(offer_commands(m)), {"about": set(), "keys": [], "notes": []})
                owners[tuple(offer_commands(m))]["about"].update(str(a) for a in n.get("about") or [])
                owners[tuple(offer_commands(m))]["keys"].append(note_key(n))
                owners[tuple(offer_commands(m))]["notes"].append(n)
    first = lambda n: (n.get("says") != "no", n.get("waits_on") not in (None, "designer"))  # noqa: E731 - the designer's own noes are judged first: a pass stopped by a move has done those
    moves = [m for n in sorted(notes, key=first) for m in n.get("moves") or [] if isinstance(m, dict) and _takeable(m.get("command")) and (only is None or id(m) in only)]
    if not moves:
        return 0
    import hashlib
    try:  # what was found of each offer for this very state, by the same code: a second look at it does not make and judge them again
        state = json.dumps([N.state(folder), N.record_state(folder), _sources_key(_sources_stamp()), None if book is None else [book.name, sorted((k, repr(v)) for k, v in book.figures.items())]], default=str)  # the checks of this process answer from these alone; the voices are not asked
        was = json.loads((Path(folder) / OFFERS_KEPT_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError, StructureError):
        was = {}
    files = {name: (Path(folder) / name).read_bytes() for name in (structure.STRUCTURE_FILE, structure.TIMBER_FILE)}  # read once: the scratch copy is made from these too
    try:
        parsed = [json.loads(files[name]) for name in (structure.STRUCTURE_FILE, structure.TIMBER_FILE)]
        whole = not isinstance(parsed[0], dict) or bool(parsed[0].get("wants"))  # a want may break by a move anywhere: then a verdict turns on the whole state
    except ValueError:
        parsed, whole = None, True
    elsewhere = None if whole else [N.record_state(folder), _sources_key(_sources_stamp()), None if book is None else [book.name, sorted((k, repr(v)) for k, v in book.figures.items())]]

    def key_of(commands):
        bare = [" ".join(c.split()[3:4] + c.split()[5:]) for c in commands]  # the folder word left out: it is only how the offering check named the folder
        # what a verdict turns on: with no want, a new no of what the move touches, so the records of what its notes are about (kept across a move elsewhere); with wants, the whole state
        on = state if whole else json.dumps([_records_of(folder, owners[commands]["about"], parsed)] + elsewhere, default=str)
        return hashlib.sha256(json.dumps([on, bare, sorted(owners[commands]["about"]), sorted(str(k) for k in owners[commands]["keys"])]).encode()).hexdigest()
    now_state = N.state(folder)
    of_of, stale = {}, set()  # the state each verdict was found in; the offers whose verdict was found in another state (taken up across a move elsewhere: shown at once, never as tried here)
    for commands in owners:
        v = was.get(key_of(commands))
        if isinstance(v, list) and len(v) >= 2 and (not judge or v[0] is not None or v[1] is not None):  # refused, or judged: a refusal alone is judged when judging is asked
            v_of = v[2] if len(v) > 2 else None
            if whole or v_of == now_state:
                tried[commands], of_of[commands] = tuple(v[:2]), now_state
            elif not judge:  # shown at once, marked as tried before the last change
                tried[commands], of_of[commands] = tuple(v[:2]), v_of
                stale.add(commands)
            else:  # tried again in this state, after every offer never tried
                stale.add(commands)
    if judge:
        moves.sort(key=lambda m: tuple(offer_commands(m)) in stale)
        shadow = copy.deepcopy(notes)  # which offers are copies (the same move about the copies in another module): made with their original, so judged with it and never tried apart
        _numbered(shadow, _pairs(read(folder)))
        copies = {id(m) for n, sn in zip(notes, shadow) for m, sm in zip(n.get("moves") or [], sn.get("moves") or []) if isinstance(sm, dict) and "copy_of" in sm}
        moves = [m for m in moves if id(m) not in copies]
    scratch = Path(_tempfile.mkdtemp(prefix="bower-offer-")) / read(folder).name
    try:
        scratch.mkdir()
        _PRIVATE.add(str(scratch.resolve()))  # this process's own: its moves and looks make no lock there
        for name, data in files.items():
            (scratch / name).write_bytes(data)
        if judge:
            for kept in KEPT_FILES:  # what each check answered, kept by what it reads: an offer that leaves a rib as it was does not work it out again
                if (Path(folder) / kept).exists():
                    shutil.copyfile(Path(folder) / kept, scratch / kept)
        base = []  # the state the offers are judged against, asked as each trial is asked (every check's first pass, cures off), once and only where an offer is tried
        for move in moves:
            commands = tuple(offer_commands(move))
            if any("<" in c for c in commands):
                continue
            if judge and of is not None and commands not in tried and N.state(folder) != of:  # the folder has moved on: what is judged of the state it left is kept, and no more
                moved = True
                break
            if commands not in tried:
                why, verdict = None, None
                try:
                    if judge and not base and not REFUSED_WORDS.search(move.get("words", "")):  # first pass against first pass: a check's whole answer may tell a trouble by another kind or other words
                        base.append(look(scratch, book, ask=False, numbered=False, tried=False, cures=False)["notes"])
                    results = []
                    for c in commands:
                        args = _command_args(folder, c, offered=True)
                        results.append(_move([args[0], str(scratch)] + list(args[2:])))
                    if judge and not REFUSED_WORDS.search(move.get("words", "")):
                        touched = set(owners[commands]["about"]) | {str(i) for r in results for i in (r if isinstance(r, (list, tuple)) else []) if isinstance(i, str)}
                        touched |= {m["id"] for m in read(scratch).living_members if isinstance(m, dict) and m.get("along") in touched}
                        after = look(scratch, book, ask=False, numbered=False, tried=False, cures=False)["notes"]  # the checks' first pass, the maker's too: their noes, with no cure looked for and no trial made
                        JUDGED["offers"] += 1
                        against = [{"check": x.get("check"), "about": list(x.get("about") or []), "short": _no_short(x), **({"text": _first_sentence(x["text"])} if x.get("check") == WANTS_CHECK and x.get("text") else {})}
                                   for x in _counted_against(base[0], after, touched)]  # a broken want keeps its own first sentence, with its figure: the verdict is kept apart from the notes, and is said without them
                        noes = [x for x in after if x.get("says") == "no"]
                        still = {note_key(x) for x in noes}
                        verdict = (against, not any(note_key(o) in still or _told_the_other_way(o, noes) is not None for o in owners[commands]["notes"]))  # its own notes, which may be the whole answer's, matched by identity
                except (TableError, StructureError, R.RecordError, BookError) as error:
                    why = str(error).replace(str(scratch), str(folder))
                except Exception as error:  # noqa: BLE001 - a move that breaks is refused all the same, and said
                    why = f"the move broke ({type(error).__name__}: {error})"
                finally:
                    for name, data in files.items():
                        (scratch / name).write_bytes(data)
                    (scratch / JOURNAL_FILE).unlink(missing_ok=True)
                tried[commands], of_of[commands] = (why, verdict), now_state
                stale.discard(commands)
            why, verdict = tried[commands]
            if "words_before_judging" in move:  # put through again: what an earlier judging said of it comes off first
                move["words"] = move["words_before_judging"]
            for key in ("tried_before", "makes_noes", "unjudged"):
                move.pop(key, None)
            move["words_before_judging"] = move.get("words", "")
            if commands in stale:
                move["tried_before"] = True  # judged in an earlier state, before a change elsewhere: being tried again
            if why is not None:
                count += 1
                move["refused_command"] = move.pop("command")
                move.pop("commands", None)
                move["words"] = f"{move.get('words', '')} The table would refuse it as it stands, so it is not offered (a gap of the tool's own): {why}".strip()
            elif verdict is None:
                if not REFUSED_WORDS.search(move.get("words", "")):
                    move["unjudged"] = True  # not yet made against the other checks: take judges it all the same
            elif verdict[0]:
                against, cures = verdict
                said = [x for x in against if not (x.get("check") == WANTS_CHECK and set(x.get("about") or []) & set(move.get("breaks_wants") or []))]  # a want the offering check has already named as broken is not said twice
                move["makes_noes"] = against
                if said:
                    def no_said(x):  # a broken want by its name and its own figures; any other no by its short name and what it is of
                        if x.get("check") == WANTS_CHECK and x.get("about"):
                            return f"it breaks {x['about'][0]}" + (f" ({_first_sentence(x['text']).rstrip('.')})" if x.get("text") else "")
                        return x["short"] + (f" ({', '.join(x['about'][:3])})" if x.get("about") and not x["short"].startswith(tuple(x["about"])) else "")
                    shown = "; ".join(no_said(x) for x in said[:2]) + (f"; and {len(said) - 2} more" if len(said) > 2 else "")
                    head = ("cures this; " if cures else "this stays a no, and it ") + ("makes a new no: " if len(said) == 1 else f"makes {len(said)} new noes: ") + shown
                    head += ", so a take of it is taken back unless it is kept anyway." if any(x.get("check") == WANTS_CHECK for x in said) else "."
                    own = " ".join(str(move.get("words", "")).split())
                    first = _first_sentence(own)
                    move["words"] = f"{first.rstrip('.:;')}: {head} {own[len(first):].strip()}".strip()  # the move in its own words leads; the verdict follows
    finally:
        _PRIVATE.discard(str(scratch.resolve()))
        shutil.rmtree(scratch.parent, ignore_errors=True)
    if moved:  # judged of a state the folder has left: kept under that state, beside what is kept of others, in case back returns to it
        try:
            kept = json.loads((Path(folder) / OFFERS_KEPT_FILE).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            kept = {}
        kept.update({key_of(c): list(v) + [of_of.get(c)] for c, v in tried.items() if c in owners and v[1] is not None})
        part = Path(folder) / (OFFERS_KEPT_FILE + f".{os.getpid()}.part")
        part.write_bytes(json.dumps(kept, separators=(",", ":")).encode("utf-8"))
        structure._put_in_place(part, Path(folder) / OFFERS_KEPT_FILE)
        return count
    try:  # only this state's are kept, so the file stays small; one judged meanwhile by a process apart is kept over a refusal-only answer of ours
        mine = {key_of(c): list(v) + [of_of.get(c)] for c, v in tried.items() if c in owners}
        try:
            now = json.loads((Path(folder) / OFFERS_KEPT_FILE).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            now = {}
        for k, v in now.items():
            if k in mine and isinstance(v, list) and len(v) >= 2 and mine[k][1] is None and mine[k][0] is None and v[1] is not None:
                mine[k] = v
            elif k in mine and isinstance(v, list) and len(v) > 2 and v[2] == now_state and v[1] is not None and mine[k][2] != now_state:  # judged here meanwhile, over ours of an earlier state
                mine[k] = v
        others = {k: v for k, v in now.items() if k not in mine and isinstance(v, list) and len(v) >= 2 and v[1] is not None}  # judged of another offer, or of another state: a pass after a move elsewhere takes them up
        kept = dict(list(others.items())[-max(0, OFFERS_KEPT_MOST - len(mine)):]) if OFFERS_KEPT_MOST > len(mine) else {}
        kept.update(mine)
        part = Path(folder) / (OFFERS_KEPT_FILE + f".{os.getpid()}.part")
        part.write_bytes(json.dumps(kept, separators=(",", ":")).encode("utf-8"))
        structure._put_in_place(part, Path(folder) / OFFERS_KEPT_FILE)
    except OSError:
        pass
    return count


OFFERS_KEPT_MOST = 2000  # verdicts kept beside a folder; the oldest go first


def _sorted_offers(notes: list) -> None:
    """Within each note, the offers `take` would take back after those that make no new no. Done after numbering, so a number is the same whether or not the offers have been judged yet."""
    for n in notes:
        if any(isinstance(m, dict) and m.get("makes_noes") for m in n.get("moves") or []):
            n["moves"] = sorted(n["moves"], key=lambda m: bool(isinstance(m, dict) and m.get("makes_noes")))


def keep_numbers(before: dict, after: dict) -> None:
    """Number `after`'s offers (notes of the same state, made again when a voice answered) so that every move `before` numbered keeps its number, and a new one is numbered after the
    highest: a number a person has read never comes to mean another move. One no longer offered leaves its number unused, so taking it is refused in words."""
    def bare(o):  # an offer by its moves, the folder word left out: one process names the folder as typed, a process apart by its full path, and the move is the same
        return tuple(" ".join(c.split()[3:4] + c.split()[5:]) for c in (o.get("commands") or [o["command"]]))
    was = {bare(o): o["n"] for o in before.get("offers") or [] if o.get("n")}
    nxt = max(list(was.values()) + [int(before.get("highest_n") or 0), 0])  # never below a number printed for this state, even one whose offer has gone
    new = {}
    for o in after.get("offers") or []:
        key = bare(o)
        if key in was:
            new[o["n"]] = was[key]
        else:
            nxt += 1
            new[o["n"]] = nxt
    for o in after.get("offers") or []:
        o["n"] = new.get(o["n"], o["n"])
    for n in after.get("notes") or []:
        for m in n.get("moves") or []:
            if isinstance(m, dict):
                for field in ("n", "copy_of"):
                    if m.get(field) in new:
                        m[field] = new[m[field]]
    after["offers"] = sorted(after.get("offers") or [], key=lambda o: o["n"])
    after["highest_n"] = max([nxt] + [o["n"] for o in after["offers"]])  # the highest number printed for this state: a later pass numbers after it
    if after.get("unjudged"):
        after["unjudged"] = sorted(new.get(n, n) for n in after["unjudged"])
    costs ={note_key(n): n["accept_n"] for n in before.get("notes") or [] if n.get("accept_n")}  # a cost's number to accept by is kept the same way
    if costs and not after.get("unnumbered"):
        k, used = max(costs.values()), set()
        for n in after.get("notes") or []:
            if n.get("accept_n"):
                n["accept_n"] = costs.get(note_key(n)) if costs.get(note_key(n)) not in used else None
                used.add(n["accept_n"])
        for n in after.get("notes") or []:
            if "accept_n" in n and n["accept_n"] is None:
                k += 1
                n["accept_n"] = k


JUDGING_FILE = "offers.judging.json"  # a process apart is judging the offers of this state now: {"of", "began"}
JUDGE_APART_VARIABLE = "BOWER_JUDGE_APART"  # "0": no judging is started apart (a test's folder is gone before a judge could finish)
JUDGING_MOST_S = 900.0  # one judging longer than this is taken to have died, and may be asked again


def _judging(folder, of: str) -> bool:
    """Whether a process apart is judging this folder's offers in the state `of` now."""
    try:
        said = json.loads((Path(folder) / JUDGING_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(said, dict) and said.get("of") == of and time.time() - float(said.get("began", 0)) < JUDGING_MOST_S


def judge_apart(folder, of: str) -> bool:
    """Ask for this state's offers to be judged in a process of its own, which outlives the look that asks (as the voices are asked apart). Gives back whether one was started: none where one is at it already."""
    import subprocess

    if os.environ.get(JUDGE_APART_VARIABLE) == "0" or _judging(folder, of):  # set to 0 (the tests do), none is started: the offers are judged at take, or by look --wait=all
        return False
    part = Path(folder) / (JUDGING_FILE + ".part")
    part.write_text(json.dumps({"of": of, "began": time.time()}), encoding="utf-8")
    structure._put_in_place(part, Path(folder) / JUDGING_FILE)
    flags = {"creationflags": 0x00000008 | 0x00000200 | 0x00004000} if os.name == "nt" else {"start_new_session": True}  # detached, with no window, below normal priority (niced elsewhere, when it starts): it goes on when the look has printed, and gives way to the next
    here = Path(__file__).resolve().parents[1]
    env = {**os.environ, "PYTHONPATH": str(here) + os.pathsep + os.environ.get("PYTHONPATH", "")}
    subprocess.Popen([sys.executable, "-m", "bower.table", "judge", str(Path(folder).resolve())], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=str(here), env=env, close_fds=True, **flags)
    return True


def judge_offers(folder, book: Book | None = None) -> int:
    """Judge every offer of the folder as it stands that has not been judged for this state (made on a scratch copy and judged by take's rule), keep each answer, and, where the notes beside the
    folder are still of this state and numbered, make them again with the answers in: worded and sorted, each offer keeping its number. Gives back how many were judged now."""
    of = N.state(folder)
    try:
        found = N.read(folder)
        if found is None or not N.fresh(folder, found):
            found = look(folder, book, ask=False, numbered=False)
        elif any(_cures_pending(n) for n in found["notes"]) and not found.get("unnumbered"):  # first the cures a move's own look left to come, as a look would look for them
            found = looked_for_cures(folder, book, found)
        if N.state(folder) != of:
            return 0
        before = JUDGED["offers"]
        _refused_offers(folder, copy.deepcopy(found["notes"]), book or book_of_making(), judge=True, of=of)  # on scratch copies, without the folder's lock; it stops when the folder moves on
        done = JUDGED["offers"] - before
        again = N.read(folder)
        if again is not None and N.fresh(folder, again) and not again.get("unnumbered") and N.state(folder) == of:  # only of the state judged; no check is run for it
            again = _judged_in(folder, book or book_of_making(), again)
            if any(n.get("cures_from_before") for n in again["notes"]) and N.state(folder) == of:  # last: the cures taken up from before the change are looked for in this state, and what is found judged
                CURES_LOOKED["passes"] += 1
                found = _looked_again(folder, book or book_of_making(), again)
                if N.state(folder) == of and found.get("of") == of:
                    before = JUDGED["offers"]
                    _refused_offers(folder, copy.deepcopy(found["notes"]), book or book_of_making(), judge=True, of=of)
                    done += JUDGED["offers"] - before
                    latest = N.read(folder)
                    if latest is not None and N.fresh(folder, latest) and not latest.get("unnumbered"):
                        _judged_in(folder, book or book_of_making(), latest)
        return done
    finally:
        try:
            said = json.loads((Path(folder) / JUDGING_FILE).read_text(encoding="utf-8"))
            if said.get("of") == of:
                (Path(folder) / JUDGING_FILE).unlink()
        except (OSError, ValueError, AttributeError):
            pass


CURES_LOOKED = {"passes": 0, "taken_up": 0}  # how many times this process has looked for the cures a move's own look left to come: what a test counts


def _looked_again(folder, book, before: dict, **how) -> dict:
    """The notes of the folder made again by a numbered look (no voice asked, nothing judged now, nothing started), every number `before` printed kept on its move and every cost on its
    number (keep_numbers), and written where they are still of the folder as it stands."""
    return look(folder, book, ask=False, numbered=True, judge="kept", keep_from=before, **how)


CURES_KEPT_FILE = "cures.kept.json"  # the cures found for a note, kept by what they turn on (_cure_key), across states: a pass started again after a move elsewhere takes them up


def _records_of(folder, ids, files: list | None = None) -> list:
    """What the folder's two files say of the things named (any entry, at any depth, whose id is one of them), and of the lines those entries name: as JSON, in a fixed order.
    `files`: the two files already read (parsed), so as not to read them again."""
    want = {str(i) for i in ids}
    if files is None:
        try:
            files = [json.loads((Path(folder) / name).read_text(encoding="utf-8")) for name in (structure.STRUCTURE_FILE, structure.TIMBER_FILE)]
        except (OSError, ValueError):
            return [None]

    def named(x, into, keys=("id",)):
        if isinstance(x, dict):
            if any(isinstance(x.get(k), str) and x[k] in want for k in keys):
                into.append(x)
            for v in x.values():
                named(v, into, keys)
        elif isinstance(x, list):
            for v in x:
                named(v, into, keys)
    found = []
    for f in files:
        named(f, found)
    lines = set()
    def lines_in(x):
        if isinstance(x, dict):
            for k, v in x.items():
                if k == "line" and isinstance(v, str):
                    lines.add(v)
                lines_in(v)
        elif isinstance(x, list):
            for v in x:
                lines_in(v)
    lines_in(found)
    if lines - want:
        want = lines - want
        for f in files:
            named(f, found)
    return sorted(json.dumps(x, sort_keys=True, default=str) for x in found)


def _cure_key(folder, n: dict, book) -> str:
    """What the cures of one note truly turn on, as far as can be told cheaply: the note itself (its identity and figures), what its two files say of the things it is about and of the lines
    they are fixed to, every source and book (the checks that cure it). A move elsewhere leaves it as it was."""
    import hashlib

    book_key = None if book is None else [book.name, sorted((k, repr(v)) for k, v in book.figures.items())]
    whole = _reads_of(folder, "making.send") if n.get("check") == SEND_CHECK else None  # a lap's turn is judged by the bench order of the shop piece it is in, which a timber added to that piece changes: the maker's cures turn on all it reads
    return hashlib.sha256(json.dumps([list(map(str, note_key(n))), n.get("figures"), n.get("says"), _records_of(folder, n.get("about") or []), _sources_key(_sources_stamp()), book_key, whole],
                                     sort_keys=True, default=str).encode()).hexdigest()


def _reads_of(folder, name: str) -> list | None:
    """What one in-process check reads of the folder's structure (CHECK_READS, with the floor every check reads), as JSON in a fixed order: None where it cannot be read."""
    try:
        record = json.loads((Path(folder) / structure.STRUCTURE_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    reads = CHECK_READS.get(name)
    keys = sorted(record) if reads is None else sorted({k for k in reads if k != "lines"} | (set(LINE_KEYS) if "lines" in reads else set()) | {k for k in record if k not in LEAVABLE_KEYS})
    return [json.dumps([k, record.get(k)], sort_keys=True, default=str) for k in keys]


def _bare_note(n: dict) -> dict:
    """A note with its numbers taken off (each move's n, copy_of and copies), as kept apart from any one look's numbering."""
    out = copy.deepcopy(n)
    out.pop("cures_from_before", None)
    for m in out.get("moves") or []:
        if isinstance(m, dict):
            if "words_before_judging" in m:
                m["words"] = m.pop("words_before_judging")
            for k in ("n", "copy_of", "copies", "unjudged", "makes_noes", "tried_before"):
                m.pop(k, None)
    return out


def _judged_in(folder, book, before: dict, fresh_notes: list | None = None) -> dict:
    """The notes beside the folder with what has been judged put in (offers.kept.json), no check run: each offer still marked unjudged (and every offer of `fresh_notes`, places in the
    notes newly put in) put through _refused_offers, the offers numbered again with every printed number kept on its move (keep_numbers), sorted, and written while still of this state."""
    out = copy.deepcopy(before)
    fresh_notes = set(fresh_notes or [])
    asked = {id(m) for i, n in enumerate(out["notes"]) for m in n.get("moves") or [] if isinstance(m, dict) and (i in fresh_notes or m.get("unjudged") or m.get("tried_before"))}
    if asked:
        _refused_offers(folder, out["notes"], book, only=asked)
    for n in out["notes"]:
        if n.get("cures_from_before"):  # its cures were found before the last change elsewhere: offers of an earlier state until its check is asked in this one
            for m in n.get("moves") or []:
                if isinstance(m, dict) and m.get("command"):
                    m["tried_before"] = True
    for n in out["notes"]:
        for m in n.get("moves") or []:
            if isinstance(m, dict):
                for key in ("n", "copy_of", "copies"):
                    m.pop(key, None)
    out["offers"] = _numbered(out["notes"], _pairs(read(folder)))
    _sorted_offers(out["notes"])
    out.pop("unjudged", None)
    keep_numbers(before, out)
    waiting = [o["n"] for o in out["offers"] if o.get("unjudged")]
    if waiting:
        out["unjudged"] = waiting
    if N.state(folder) == before.get("of"):
        _put_notes(folder, out)
    return out


def looked_for_cures(folder, book: Book | None, before: dict) -> dict:
    """Look for the cures that a move's own look left to come (its notes marked meetings.CURES_NOT_YET), as a look would: the checks whose cures were not looked for are asked again with
    them; every other check's answer is kept, as its key has not changed, so none is run twice. The offers are numbered after those printed, each printed number keeping its move. Done in
    the process apart that judges (judge_offers), first; gives back the notes as they now are, or `before` where the folder has moved on.

    Each note's cures, once found, are kept by what they turn on (_cure_key). Where every note waiting has its cures kept, they are taken up and no check is asked; where any has not, the
    checks are asked again whole (a check is asked for all its notes or none), and what is kept is not used."""
    if N.state(folder) != before.get("of"):
        return before
    book = book or book_of_making()
    try:
        kept = json.loads((Path(folder) / CURES_KEPT_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        kept = {}
    waiting = [(i, n, _cure_key(folder, n, book)) for i, n in enumerate(before["notes"]) if _cures_pending(n)]
    if waiting and all(isinstance(kept.get(k), dict) for _, _, k in waiting):  # every one taken up: the notes made again with them, no check asked
        CURES_LOOKED["taken_up"] += len(waiting)
        given = copy.deepcopy(before)
        for i, _, k in waiting:
            given["notes"][i] = {**copy.deepcopy(kept[k]), "cures_from_before": True}  # until its check is asked in this state, last in the pass
        return _judged_in(folder, book, {**given, "offers": before.get("offers") or []}, fresh_notes=[i for i, _, _ in waiting])  # only those taken up are put through the refusals: the rest were by the look that made them
    CURES_LOOKED["passes"] += 1
    after = _looked_again(folder, book, before)
    if after.get("of") == before.get("of"):  # each cure found kept, by what it turns on, for a pass started again after a move elsewhere
        by_key = {note_key(n): n for n in after["notes"]}
        for _, n, k in waiting:
            cured = by_key.get(note_key(n))
            if cured is not None and not _cures_pending(cured):
                kept[k] = _bare_note(cured)
        if len(kept) > CURES_KEPT_MOST:
            kept = dict(list(kept.items())[-CURES_KEPT_MOST:])
        part = Path(folder) / (CURES_KEPT_FILE + f".{os.getpid()}.part")
        part.write_bytes(json.dumps(kept, separators=(",", ":")).encode("utf-8"))
        structure._put_in_place(part, Path(folder) / CURES_KEPT_FILE)
    return after


CURES_KEPT_MOST = 400  # notes whose cures are kept beside a folder; the oldest go first


def _no_short(n: dict) -> str:
    """A no in a few words: its `short`, else its first sentence, at most twelve words."""
    if isinstance(n.get("short"), str) and n["short"].strip():
        return n["short"].strip()
    words = _first_sentence(str(n.get("text", ""))).rstrip(".").split()
    return " ".join(words[:12]) + (" ..." if len(words) > 12 else "")


def _counted_against(before: list, after: list, touched) -> list:
    """The noes after a move that count against it, as `take` keeps a move: a no not there before (`noes_set_against`) of anything the move touched, or a want that no longer holds, whatever it touched."""
    worse, _ = noes_set_against(before, after)
    return [x for x in worse if set(x.get("about") or []) & set(touched) or x.get("check") == WANTS_CHECK]


SHELL_SIGNS = set("();<>|&`$")  # anything a shell would do more with than pass on as words


def _command_args(folder, command: str, offered: bool = False) -> list:
    """The words of a table command for this folder, after `python -m bower.table`, split as a shell splits them. Refused, in words, for anything else; no shell is ever run.
    `offered`: the command of an offer in this folder's notes. Its folder word is only how somebody once named the folder (another name for it, or the folder it was copied from), so this folder is put in its place, always: nothing is ever made in the folder it names. What guards a wrong take is that the notes are of this folder's state."""
    import shlex

    try:
        lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
        lexer.whitespace_split = True
        if os.name == "nt":  # a Windows path's backslashes are part of it, not escapes
            lexer.escape = ""
        words = list(lexer)
    except ValueError as error:
        raise TableError(f"the command cannot be read as a shell would read it ({error}): {command}") from None
    signs = [w for w in words if w and set(w) <= SHELL_SIGNS]
    if signs:
        raise TableError(f"the command has {' '.join(signs)} in it, which would make a shell do more than one table move: only one table move is taken, never through a shell")
    if len(words) < 5 or Path(words[0]).name.lower() not in ("python", "python3", "python.exe", "python3.exe", "py") or words[1:3] != ["-m", "bower.table"]:
        raise TableError(f"only a table move (python -m bower.table <move> <folder> ...) is taken, not: {command}")
    if words[3] not in MOVES:
        raise TableError(f"{words[3]!r} is not a move that changes the folder: the moves taken are {', '.join(sorted(MOVES))}")
    if offered:
        return [words[3], str(folder)] + words[5:]
    if Path(words[4]).resolve() != Path(folder).resolve():
        raise TableError(f"the command is for {words[4]}, not for this folder ({folder}): a move is taken only in the folder it was offered for")
    return words[3:]


def _weighed(figures) -> dict:
    """The figures a try is asked in order to weigh, from one note's figures, each the one its note states: its glue lines, the largest piece to travel (kg, and its length), how far the structure moves at best (the kindest case that stands, as the standing notes say it) and its first frequency, with timber alone and with the trees at their most, and a place's sun (midsummer hours, the share of the afternoon shaded)."""
    out = {}
    if not isinstance(figures, dict):
        return out
    if isinstance(figures.get("glue_lines"), (int, float)):
        out["glue lines"] = figures["glue_lines"]
    largest = figures.get("largest_timber")
    if isinstance(largest, dict) and isinstance(largest.get("kg"), (int, float)):
        out["largest timber, kg"] = largest["kg"]
        if isinstance(largest.get("box_m"), list) and largest["box_m"]:
            out["largest timber, m long"] = max(largest["box_m"])
    pieces = [p for p in figures.get("pieces") or [] if isinstance(p, dict) and isinstance(p.get("box_m"), list) and p["box_m"]]
    if pieces:  # the pieces it travels as, held as its stated meetings hold it: the largest as the piece want reads it
        out["largest piece as it travels, m long"] = max(max(p["box_m"]) for p in pieces)
    want = figures.get("want")
    if isinstance(want, dict) and isinstance(figures.get("high"), (int, float)):  # a want's own figure: what the try was most likely aimed at
        out[f"{want.get('what')} of {want.get('of')} (a want)"] = figures["high"]
    for key, label in (("midsummer_h", "midsummer sun, h"), ("afternoon_shaded_share", "afternoon shaded, share")):
        if isinstance(figures.get(key), (int, float)):
            out[label] = figures[key]
    def kindest(cases, kind=None):  # the case the note states: the one it names as kindest, else the least movement of those that stand
        standing = [c for c in cases or [] if isinstance(c, dict) and c.get("stands")]
        named = [c for c in standing if kind and [c.get("joints"), c.get("feet")] == list(kind)]
        moved = [(c["move"]["m"] if isinstance(c.get("move"), dict) else c.get("move_m")) for c in (named or standing)]
        moved = [m for m in moved if isinstance(m, (int, float))]
        return min(moved) * 1000.0 if moved else None
    if isinstance(figures.get("cases"), list):  # the timber as it stands (standing.timber)
        most = kindest(figures["cases"], figures.get("kindest"))
        if most is not None:
            out["movement at best, mm"] = most
    for bound, words in (("lower", "timber alone"), ("upper", "trees at their most")):  # a year of the living structure (standing.living)
        side = figures.get(bound)
        if isinstance(side, dict):
            most = kindest(side.get("cases"))
            if most is not None:
                out[f"movement, {words}, mm"] = most
            if isinstance(side.get("frequency_hz"), (int, float)):
                out[f"first frequency, {words}, Hz"] = side["frequency_hz"]
    if isinstance(figures.get("frequency_hz"), (int, float)):
        out["first frequency, Hz"] = figures["frequency_hz"]
    return out


def _weighed_words(before: dict | None, after: dict) -> list:
    """Each weighed figure that moved, before and after, a line each: what it is of, which check, the figure."""
    def table_of(found):
        out = {}
        for n in (found or {}).get("notes", []):
            for label, value in _weighed(n.get("figures")).items():
                out[(n["check"], tuple(n["about"]), n.get("phase"), label)] = value
        return out
    was, now = table_of(before), table_of(after)
    lines = []
    for key in list(dict.fromkeys(list(now) + list(was))):
        check_id, about, phase, label = key
        a, b = was.get(key), now.get(key)
        fmt = lambda v: f"{v:.3g}" if isinstance(v, float) else str(v)  # noqa: E731
        if a is not None and b is not None and (abs(a - b) <= 1e-9 * max(1.0, abs(a)) or fmt(a) == fmt(b)):  # moved less than it is said to: not said as moved
            continue
        who = (", ".join(about[:3]) + (f" and {len(about) - 3} more" if len(about) > 3 else "")) or "the structure"
        where = f"  {who} ({check_id}{', ' + phase if phase else ''}): {label}"
        if b is None:  # the figure is not there after: said in words, never as "none"
            lines.append(f"{where}  {fmt(a)} before; after, the check gives no such figure (no case it works out stands, or it has not answered)")
        elif a is None:
            lines.append(f"{where}  {fmt(b)} after, where the check gave no such figure before")
        else:
            lines.append(f"{where}  {fmt(a)} -> {fmt(b)}")
    return lines


def _whole_command(folder, text: str) -> str:
    """A move as a try is given it: the whole command, or short (`reshape R4 --turn=30`, the move and what follows, the folder left out or given), made whole for this folder."""
    import shlex

    words = text.split()
    if not words or words[0] not in MOVES:
        return text
    rest = text.strip()[len(words[0]):].strip()
    if len(words) > 1 and Path(words[1].strip("'\"")).exists() and Path(words[1].strip("'\"")).resolve() == Path(folder).resolve():
        rest = rest[len(words[1]):].strip()
    where = str(folder)
    where = f'"{where}"' if any(c in where for c in " '") else where if os.name == "nt" else shlex.quote(where)
    return f"python -m bower.table {words[0]} {where} {_words_quoted(rest)}".rstrip()


WORD_OPTIONS = ("why", "note", "what")  # options whose value is words: typed bare inside a quoted move, everything up to the next option is the words


def _words_quoted(rest: str) -> str:
    """A move typed short, with --why=words like these; and more typed bare (the whole move already in quotes at the shell): each such value put in quotes, so its spaces and its ; are words, not more commands."""
    def quoted(m):
        value = m.group(2).strip()
        if not value or value[:1] in "'\"":
            return m.group(0)
        return f"--{m.group(1)}=\"{value.replace(chr(34), chr(39))}\"" + m.group(3)
    return re.sub(rf"--({'|'.join(WORD_OPTIONS)})=(.*?)(\s+(?=--[a-z])|$)", quoted, rest)


def _commands_for(folder, what) -> list:
    """Moves as numbers from the last look (as take takes them) or commands for this folder, as commands; refused, in words, where a number is stale or a command is not a move of this folder."""
    found = N.read(folder)
    commands = []
    for item in what:
        if isinstance(item, int) or str(item).strip().isdigit():
            if found is None or not N.fresh(folder, found) or found.get("unnumbered"):
                raise TableError("the folder has changed since the look whose numbers these are, so they may no longer be what was offered: look again, and try numbers from that")
            offers = {o["n"]: o for o in found.get("offers", [])}
            if int(item) not in offers:
                raise TableError(f"no move {item} is offered: {len(offers)} are")
            commands.append((offers[int(item)]["command"], offers[int(item)]))
        else:
            commands.append((_whole_command(folder, str(item)), None))
    for command, offer in commands:
        for one in (offer or {}).get("commands") or [command]:
            _command_args(folder, one, offered=offer is not None)  # each refused, in words, before anything is made
    return commands


@contextlib.contextmanager
def trying(folder, moves, told: dict | None = None, labels: list | None = None):
    """A scratch copy of the folder (its two files, in a folder of the same structure name under the system's temp) with these moves made in it, in order and unguarded; yields its path, and deletes it after. The folder is not touched. `told`, where given, is filled with what each move did: {"did": [words], "refused": [words], "faulty": {n: [faults it left]}, "touched": {n: set of ids}}."""
    import tempfile as _tempfile

    told = {} if told is None else told
    told.update({"did": [], "refused": [], "faulty": {}, "touched": {}})
    s = read(folder)
    commands = _commands_for(folder, moves)
    scratch = Path(_tempfile.mkdtemp(prefix="bower-try-")) / s.name
    try:
        scratch.mkdir()
        _PRIVATE.add(str(scratch.resolve()))  # this process's own: its moves and looks make no lock there
        for name in (structure.STRUCTURE_FILE, structure.TIMBER_FILE):
            shutil.copyfile(Path(folder) / name, scratch / name)
        if (Path(folder) / ACCEPTED_FILE).exists():
            shutil.copyfile(Path(folder) / ACCEPTED_FILE, scratch / ACCEPTED_FILE)
        for kept in KEPT_FILES:  # each rib's answer, and each meeting's, kept by everything it reads: what the moves leave as it was is not worked out again
            if (Path(folder) / kept).exists():
                shutil.copyfile(Path(folder) / kept, scratch / kept)
        last_s = s  # the copy as the last move left it (the folder's own, before the first)
        for n, (command, offer) in enumerate(commands, 1):
            faults_before = set(structure.faults(last_s))
            count, since = len(journal(scratch)), len(journal(scratch, everything=True))
            results = []
            try:
                for one in (offer or {}).get("commands") or [command]:  # a move of several commands is tried whole
                    args = _command_args(folder, one, offered=offer is not None)
                    results.append(_move([args[0], str(scratch)] + list(args[2:])))
            except (TableError, StructureError) as error:
                for _ in results:
                    back(scratch, by="try")
                name = labels[n - 1] if labels and n <= len(labels) else f"move {n}"
                told["refused"].append(f"{name[:1].upper() + name[1:]} was refused, so the rest were tried without it: {error}")
                continue
            result = results[0] if len(results) == 1 else [i for r in results for i in (r if isinstance(r, (list, tuple)) else [r])]
            if len(results) > 1:  # one change, as take makes it: one row
                _as_one_change(scratch, since)
            told["did"] += [did_words(e) for e in journal(scratch)[count:]]
            now_s = read(scratch)  # read once after the move: its faults and its stems
            left = sorted(set(structure.faults(now_s)) - faults_before)
            if left:
                told["faulty"][n] = left
            found = N.read(folder) or {"notes": []}
            touched = {a for i in ((offer or {}).get("notes") or []) for a in found["notes"][i]["about"]} if offer else set()
            touched |= {str(i) for i in (result if isinstance(result, (list, tuple)) else []) if isinstance(i, str)}
            touched |= {m["id"] for m in now_s.living_members if isinstance(m, dict) and m.get("along") in touched}
            told["touched"][n] = touched
            last_s = now_s
        yield scratch
    finally:
        _PRIVATE.discard(str(scratch.resolve()))
        shutil.rmtree(scratch.parent, ignore_errors=True)


WAIT_ALL_S = 1800.0  # --wait=all: each voice is waited for as long as it takes, up to half an hour, and stopped only after that


def _timeout_for(wait_s) -> float:
    """How long a voice may take before it is stopped: as long as it takes (WAIT_ALL_S) where every voice is waited for, else the usual."""
    return WAIT_ALL_S if wait_s is None else max(voices.TIMEOUT_S, float(wait_s))


WAIT_EVERY = "every"  # the command line's own default: every check that runs apart waited for, as long as each takes (--wait=<s> shortens it, --wait=0 waits for none)


def wait_for_checks(folder, wait_s, registry: dict | None = None, then=None) -> tuple[dict, object]:
    """Every check that runs apart (`voices`) and has not finished for the folder as it stands is asked in a process of its own (one already being asked of this state is not asked
    twice); `then()`, where given, is called while they work; then they are waited for, no longer than `wait_s` seconds (None: as long as each takes, up to WAIT_ALL_S).
    Gives back ({voice id: the seconds it took, or None where it had not finished when the wait ended}, what then() gave back)."""
    registry = voices.VOICES if registry is None else registry
    s, now = read(folder), N.state(folder)

    def unfinished():
        return {v for v in voices.due(s, registry) if (voices.answer_of(folder, v) or {}).get("of") != now or voices.changed_since(voices.answer_of(folder, v), registry[v], folder)}
    def stamp(v):
        try:
            return voices.file_of(folder, v).stat().st_mtime_ns
        except OSError:
            return None
    due = unfinished()
    stamps = {v: stamp(v) for v in due}
    if due:
        voices.ask_apart(folder, {v: registry[v] for v in due}, now, _timeout_for(wait_s))
    got = then() if then is not None else None
    deadline = time.perf_counter() + (WAIT_ALL_S if wait_s is None else float(wait_s))
    still = set(due)
    while still and time.perf_counter() < deadline:
        time.sleep(0.05)
        still = {v for v in still if (voices.answer_of(folder, v) or {}).get("of") != now or (stamp(v) == stamps[v] and voices.changed_since(voices.answer_of(folder, v), registry[v], folder))}  # an answer written since the wait began is finished, whatever other work saves meanwhile
    return {v: (None if v in still else (voices.answer_of(folder, v) or {}).get("took_s")) for v in sorted(due)}, got


def waited_words(waited: dict, wait_s=None, on: str = "") -> list:
    """One line: which checks that run apart were waited for, and how long each took; those that had not finished when the wait ended, and how to wait longer. Nothing where none was waited for."""
    if not waited:
        return []
    done = [f"{voices.named(v)} ({took:.0f} s)" if isinstance(took, (int, float)) else voices.named(v) for v, took in waited.items() if took is not None]
    still = [voices.named(v) for v, took in waited.items() if took is None]
    out = (f"{on + ', w' if on else 'W'}aited for: " + "; ".join(done) + "." if done else "")
    if still:
        how = "not waited for" if wait_s == 0 else f"the wait ended after {float(wait_s):g} s" if wait_s is not None else "the wait ended"
        out += (" " if out else "") + (f"{on + ', n' if on else 'N'}ot finished ({how}): the check{'s' if len(still) > 1 else ''} of {'; '.join(still)}. What {'it says' if len(still) == 1 else 'they say'} of the design as it stands is not in,"
                                       " so nothing above or below is counted as cured or as new because of it."
                                       + ("" if wait_s == 0 else " Leave out --wait= to wait for every check."))  # never waited for: the page, which waits for none, or a person who typed --wait=0, so no flag is named to them
    return [out]


def _move_labels(folder, what) -> list:
    """How a try names each move it was given: by the offer's own number ("move 7"), or, typed, by its place and what it is ("move 2 (restring S11)")."""
    out = []
    for n, item in enumerate(what, 1):
        if isinstance(item, int) or str(item).strip().isdigit():
            out.append(f"move {int(item)}")
        else:
            out.append(f"move {n} ({_short_command(_whole_command(folder, str(item)))})")
    return out


def _cures(before: list, after: list, answered=None) -> list:
    """Each no before that a move cured, in words: gone, or said now as a cost, unknown or fine, with the first sentence of what it says now. Matched as the change report matches notes (check, what it is about, year)."""
    now = {}
    for x in after or []:
        now.setdefault(_key(x), []).append(x)
    answered = set(answered) if answered is not None else {x.get("check") for x in after or []}
    out, seen = [], set()
    for x in before or []:
        k = _key(x)
        if x.get("says") != "no" or k in seen:
            continue
        seen.add(k)
        them = now.get(k, [])
        who = ", ".join(x.get("about") or []) or "the structure"
        if not them:
            if x["check"] in answered:  # a check that has not answered after (a voice still working) has not cured anything
                out.append(f"the no on {who} ({x['check']}), which goes")
        elif all(y.get("says") != "no" for y in them):
            y = them[0]
            word = {"costs": "a cost", "unknown": "an unknown", "fine": "fine"}.get(y.get("says"), y.get("says"))
            out.append(f"the no on {who} ({x['check']}), which becomes {word}: {_first_sentence(y.get('text', '')).rstrip('.')}")
    return out


def _cures_words(cured: list, worse: list) -> str:
    """What a try says of noes, after what happens to what the offer hangs on: what else it cures (where it cures any), and whether a new no comes. Never "it cures no no": a move is not judged by noes alone."""
    head = ("It cures " + "; ".join(cured[:4]) + (f"; and {len(cured) - 4} more noes" if len(cured) > 4 else "") + ". ") if cured else ""
    return head + ("No new no." if not worse else f"{len(worse)} new no{'es' if len(worse) != 1 else ''}: " + "; ".join(f"{', '.join(x.get('about') or []) or 'the structure'} ({x['check']})" for x in worse[:3]) + ".")


def _figure_moves(was: dict, now: dict) -> list:
    """How a note's figures moved, in words, each said as better or worse against its limit where it has one: a want's figure against its least or most; a share of the strength
    against the whole of it ("the wind as a sheet: 123% to 152% of the strength: worse"); else the plain figures that differ, before and after."""
    a, b = was.get("figures") if isinstance(was.get("figures"), dict) else {}, now.get("figures") if isinstance(now.get("figures"), dict) else {}
    out = []
    want = a.get("want") if isinstance(a.get("want"), dict) else None
    if want is not None:
        most = isinstance(want.get("most"), (int, float))
        side = "high" if most else "low"
        x, y = a.get(side), b.get(side)
        if isinstance(x, (int, float)) and isinstance(y, (int, float)) and abs(x - y) > 1e-9 * max(1.0, abs(x)):
            share = want.get("as") == "share"
            fmt = (lambda v: f"{100 * v:.0f}%") if share else (lambda v: f"{v:.3g}")  # noqa: E731
            limit = want.get("most") if most else want.get("least")
            better = (y < x) if most else (y > x)
            out.append(f"its figure moves {fmt(x)} to {fmt(y)} ({'at most' if most else 'at least'} {fmt(limit) if isinstance(limit, (int, float)) else limit}): {'better' if better else 'worse'}")
        return out
    rows = {(r.get("of"), r.get("what")): r for r in b.get("weighed") or [] if isinstance(r, dict)}  # the checks that weigh (standing.WEIGHED_FIELDS): matched by what each is of and what it measures
    for r in a.get("weighed") or []:
        s = rows.get((r.get("of"), r.get("what"))) if isinstance(r, dict) else None
        x, y = (r.get("value"), s.get("value")) if s else (None, None)
        if not isinstance(x, (int, float)) or not isinstance(y, (int, float)):
            continue
        share = r.get("unit") in ("share", "share of its strength") or r.get("limit") == 1.0
        fmt = (lambda v: f"{100 * v:.0f}%") if share else (lambda v: f"{v:.3g} {r.get('unit') or ''}".rstrip())  # noqa: E731
        if fmt(x) == fmt(y):
            continue
        higher_worse = r.get("worse", "higher") == "higher"
        word = "worse" if (y > x) == higher_worse else "better"
        limit = r.get("limit")
        past = lambda v: isinstance(limit, (int, float)) and ((v > limit) if higher_worse else (v < limit))  # noqa: E731
        against = "" if not isinstance(limit, (int, float)) else ", still past it" if past(x) and past(y) else ", now past it" if past(y) else ", now within it" if past(x) else ", within it"
        out.append(f"{r.get('of')}'s {r.get('what')}: {fmt(x)} to {fmt(y)}{' of its strength' if share else ''}: {word}{against}")
    for key, said in (was.get("figures_said") if isinstance(was.get("figures_said"), dict) else {}).items():  # a figure meant to be read, by its plain name and unit
        x, y = a.get(key), b.get(key)
        if not isinstance(said, dict) or not isinstance(x, (int, float)) or not isinstance(y, (int, float)) or f"{x:.3g}" == f"{y:.3g}":
            continue
        unit = f" {said['unit']}" if said.get("unit") else ""
        line = f"{said.get('words', key)}: {x:.3g} to {y:.3g}{unit}"
        if said.get("worse") in ("higher", "lower"):
            higher_worse = said["worse"] == "higher"
            line += ": " + ("worse" if (y > x) == higher_worse else "better")
            limit = said.get("limit")
            if isinstance(limit, (int, float)):
                past = lambda v: (v > limit) if higher_worse else (v < limit)  # noqa: E731
                line += f", still past {limit:g}{unit}" if past(x) and past(y) else f", now past {limit:g}{unit}" if past(y) else f", now within {limit:g}{unit}" if past(x) else f", within {limit:g}{unit}"
        out.append(line)
    return out  # a figure with no plain name is never printed as a bare number: the note is said as going, staying or what it says now


def _hung_words(x: dict, after: list, answered: set) -> str:
    """What a try does to one note an offer hangs on, whatever it says: it goes; it stays; it becomes another word; or its figure moves, better or worse. Cannot yet be told where its check has not finished on the copy."""
    who = f"[{x.get('says')}] {', '.join(x.get('about') or []) or 'the structure'} ({x['check']})"
    if x["check"] not in answered:
        return f"{who}: cannot yet tell: its check has not finished on the copy"
    them = [y for y in after if note_key(y) == note_key(x)] or [y for y in after if _key(y) == _key(x)]
    if not them:
        return f"{who}: it goes"
    y = them[0]
    if y.get("says") != x.get("says"):
        word = {"costs": "a cost", "unknown": "an unknown", "fine": "fine", "no": "a no"}.get(y.get("says"), y.get("says"))
        return f"{who}: it becomes {word}: {_first_sentence(y.get('text', '')).rstrip('.')}"
    moved = _figure_moves(x, y)
    if moved:
        return f"{who}: it stays {x.get('says')}, and " + "; ".join(moved)
    if _first_sentence(x.get("text", "")) != _first_sentence(y.get("text", "")):
        return f"{who}: it stays {x.get('says')}: now: {_first_sentence(y.get('text', '')).rstrip('.')}"  # no figure is printed without a plain name
    return f"{who}: it stays as it was"


def _first_step_with(folder, what, keys: set, book, wait_s) -> int:
    """Where a set of moves fails, the move after which a no it made first appears: the moves made one more at a time on scratch copies and looked at, the last only known."""
    for k in range(1, len(what)):
        with trying(folder, what[:k]) as scratch:
            after = look(scratch, book, wait_s=wait_s, numbered=False, timeout_s=_timeout_for(wait_s))
        if any(x.get("says") == "no" and note_key(x) in keys for x in after["notes"]):
            return k
    return len(what)


def _tried(folder, what, wait_s, book, labels) -> dict:
    """One try of moves made in order on a copy, as parts for try_moves to lay out. The checks apart are waited for first on the folder itself (as long as `wait_s` allows): a trial's
    noes from a check are set only against THAT check's answer for the state the trial starts from; where that answer is not in, a no it gives on the copy is said as not yet told
    new or old, never as new."""
    found = N.read(folder)
    base_waited = wait_for_checks(folder, wait_s)[0] if wait_s is None or wait_s > 0 else {}  # --wait=0: nothing asked of the folder; what has not finished there is said below as not told
    if any(took is not None for took in base_waited.values()) and found is not None and not found.get("unnumbered") and N.fresh(folder, found):  # a check apart finished for the folder as it stands: its answer joins the base, every number kept
        found = look(folder, book, ask=False, numbered=True, judge="kept", keep_from=found)
    before_notes = (found or {}).get("notes", [])
    unfinished = {n.get("voice") for n in before_notes if n.get("unanswered") and n.get("voice")}  # the checks apart with no answer for the state the trial starts from
    check_of = {c: v for n in before_notes if n.get("unanswered") and n.get("voice") for c in (n.get("left_out_checks") or []) + [f"voice.{n['voice']}"] for v in [n["voice"]]}
    offers = {o["n"]: o for o in (found or {}).get("offers") or []}
    told = {}
    with trying(folder, what, told, labels=labels) as scratch:
        after = look(scratch, book, wait_s=wait_s, numbered=False, timeout_s=_timeout_for(wait_s))
        after_facts = _with_want_facts(after, read(scratch))
        where = str(scratch)
        for v in unfinished:  # what each such check answers on the copy: its checks' ids
            check_of.update({c["id"]: v for c in (voices.answer_of(scratch, v) or {}).get("checks") or [] if isinstance(c, dict) and isinstance(c.get("id"), str)})
    found_facts = _with_want_facts(found, read(folder))
    report = changes_in_words(found, after, folder, whole=True).replace(where, str(folder)).splitlines()
    report = [line for line in report if not line.endswith("prints them numbered, to take.") and " prints them" not in line]
    report = [f"Not finished on the copy when the try ended: {line[len('Not finished: '):].split('. ')[0]}; left out (leave out --wait= to wait for every check)." if line.startswith("Not finished: ") else line for line in report]

    def unsettled_by(x):  # the check apart, not finished for the state the trial starts from, that a no on the copy rests on; None where its base is in
        if x.get("check") in check_of:
            return check_of[x["check"]]
        if x.get("check") == WANTS_CHECK:
            if _want_from(x) in check_of:
                return check_of[_want_from(x)]
            for b in before_notes:
                waiting = _waits_for_check(b) if b.get("check") == WANTS_CHECK and set(b.get("about") or []) == set(x.get("about") or []) else None
                if waiting and waiting in unfinished:
                    return waiting
        return None
    worse_all, staying = noes_set_against(before_notes, after["notes"])
    untold = [(x, unsettled_by(x)) for x in worse_all if unsettled_by(x)]
    untold_ids = {id(x) for x, _ in untold}
    worse = [x for x in worse_all if id(x) not in untold_ids]
    cannot = [f"Cannot yet tell whether [no] {', '.join(x.get('about') or []) or 'the structure'} ({x['check']}) is new: the check of {voices.named(v)} has not finished for the design as it stands."
              for x, v in untold[:4]] + ([f"And {len(untold) - 4} more noes cannot yet be told new or old, for the same reason."] if len(untold) > 4 else [])
    answered = {c["id"] for c in after.get("checks") or []} - {f"voice.{v}" for v, said in (after.get("voices") or {}).items() if not said.get("answered")}
    answered -= {c for c, v in check_of.items() if not (after.get("voices") or {}).get(v, {}).get("answered", True)}
    hung, hung_keys = [], set()
    for k, item in enumerate(what, 1):  # what happens to each note the offer hangs on, whatever it says; a move typed hangs on the noes and unknowns of what it touched
        if isinstance(item, int) or str(item).strip().isdigit():
            theirs = [before_notes[i] for i in (offers.get(int(item)) or {}).get("notes") or [] if i < len(before_notes)]
        else:
            theirs = [x for x in before_notes if x.get("says") in ("no", "unknown") and not x.get("unanswered") and set(x.get("about") or []) & told["touched"].get(k, set())][:6]
        for x in theirs:
            if note_key(x) not in hung_keys:
                hung_keys.add(note_key(x))
                hung.append(_hung_words(x, after["notes"], answered))
    guard = []
    for n in sorted(set(told["faulty"]) | set(told["touched"])):
        if n in told["faulty"]:
            guard = [f"`take` would take {labels[n - 1]} back at once" + (", and the moves with it, as one change" if len(what) > 1 else "") + f": it would leave the description faulty ({'; '.join(told['faulty'][n])})."]
            break
        theirs = [x for x in _counted_against(before_notes, after["notes"], told["touched"][n]) if (set(x["about"]) & told["touched"][n] or n == max(told["touched"])) and id(x) not in untold_ids]  # as take judges it: a want no longer held is laid at the last move
        if theirs:
            said = " ".join(f"[no] {', '.join(x['about'])}: {x['text'].split('. ')[0]}." for x in theirs[:3]) + (f" (and {len(theirs) - 3} more)" if len(theirs) > 3 else "")
            if len(what) > 1:
                k = _first_step_with(folder, what, {note_key(x) for x in theirs}, book, wait_s)
                guard = [f"`take` would take these {len(what)} moves back, as one change: the new no first comes after {labels[k - 1]}: {said} (Taken saying keep, take keeps it anyway: add --keep to the take.)"]
            else:
                guard = [f"`take` would take it back: after it, " + ("a check says" if len(theirs) == 1 else f"{len(theirs)} notes say") + f" no of what it touched, where none did before: {said} (Taken saying keep, take keeps it anyway: add --keep to the take.)"]
            break
    if not guard and not told["refused"]:
        kept = staying_words(staying, set().union(*told["touched"].values()) if told["touched"] else None)
        guard = ["`take` would keep it." + (" " + " ".join(kept) if kept else "")]
    cured = [c for c in _cures(before_notes, after["notes"], answered) if not any(h.startswith(f"[no] {c[len('the no on '):].split(' (')[0]} (") for h in hung)]  # a no the offer hangs on is said once, above
    return {"wants": [line.replace(where, str(folder)) for line in wants_moved_words(found_facts, after_facts, folder)], "did": told["did"], "refused": told["refused"],
            "hung": "\n".join(["What it hangs on:"] + [f"  {h}." for h in hung]) if hung else "", "cures": _cures_words(cured, worse), "cannot": cannot, "untold": [x for x, _ in untold],
            "waited": waited_words(base_waited, wait_s, on="For the design as it stands"),
            "guard": guard, "report": report, "weighed": _weighed_words(found, after)}


def try_moves(folder, what, wait_s: float | None = 2.0, book: Book | None = None, each: bool = False) -> str:
    """With `each`, every move is tried alone on its own copy, and said in one line each, by the offer's own number: what it cures, what it would do, whether `take` would keep it, and the weighed figures that moved.

    What moves would do, without making them (`trying`): what they cure and whether a new no comes, then the change report a move prints, set against the folder's present notes, every changed note said and none folded; where `take` would take them back, the move after which the new no first comes; and the weighed figures that moved. The folder is not touched, nothing is journalled, and its numbers stay good."""
    what = list(what)
    labels = _move_labels(folder, what)
    if each:
        _commands_for(folder, what)  # each refused, in words, before anything is tried
        lines, waited = [], []
        for item, label in zip(what, labels):
            r = _tried(folder, [item], wait_s, book, [label])
            waited = waited or r["waited"]
            if r["refused"]:  # refused: the refusal and nothing else
                lines.append(f"{label[:1].upper() + label[1:]} alone: refused: {r['refused'][0].split(': ', 1)[-1]}")
                continue
            lines.append(f"{label[:1].upper() + label[1:]} alone: " + " ".join(x for x in [r["hung"], r["cures"]] + r["cannot"] if x))
            lines.append(f"  If made: {' '.join(r['did']) or 'nothing would be made.'} {' '.join(r['guard'])}")
            lines.append(f"  Weighs: {'; '.join(x.strip() for x in r['weighed'])}." if r["weighed"] else "  None of the figures a try weighs moved.")
        return "\n".join(waited + ["Tried each alone, on a copy of its own; the folder is as it was."] + lines)
    r = _tried(folder, what, wait_s, book, labels)
    if r["refused"] and not r["did"]:  # nothing would be made: the refusal, and nothing else
        return "\n".join(r["refused"])
    several = len(what) > 1
    first = "Tried on a copy; the folder is as it was. " + (f"The {len(what)} moves were made in order, each on top of the last. " if several else "") + "If made: " + " ".join(r["did"])
    tail = (["What it would weigh, before -> after:"] + r["weighed"]) if r["weighed"] else ["None of the figures a try weighs (glue lines, the largest piece, a want's own figure, movement and first frequency, a place's sun) moved."]
    return "\n".join(r["waited"] + [x for x in [r["hung"]] if x] + r["wants"] + [r["cures"]] + r["cannot"] + [first] + r["refused"] + r["guard"] + r["report"] + tail)  # what it hangs on, then what the design is for, lead


def take_offer(folder, offer, by: str | None = None, keep: bool = False, book: Book | None = None):
    """Make an offered move, and give back what the move gives back.

    `offer` is a number, as `look` and `said` print it (could [3]: ...), made as `take_offers`
    makes one; or a command as a note gives it, `python -m bower.table <move> <this folder> ...`,
    split as a shell would and made by the same function the command line calls. Journalled as
    the move itself is, and taken back by `back`. A list of such commands is made in order as ONE
    change: all or none, judged once at the end, one row in the journal, taken back by one `back`.
    """
    if isinstance(offer, int) or (isinstance(offer, str) and offer.strip().isdigit()):
        return take_offers(folder, [int(offer)], by=by, keep=keep, book=book)[0][1]
    commands = [_whole_command(folder, offer)] if isinstance(offer, str) else [_whole_command(folder, str(c)) for c in offer]  # whatever try takes: whole, or short (restring S11 --through=B1,P2)
    if not commands:
        raise TableError("take was given no command")
    with held(folder, by or "agent", "take"):  # `by`, where given, is written with each row too; left out, each move says its own
        for command in commands:
            _command_args(folder, command)  # each refused, in words, before anything is looked at
        if len(commands) > 1:
            _same_new_ids(folder, [{"n": "", "command": c} for c in commands])
        found = N.read(folder)
        if found is None or not N.fresh(folder, found):
            found = look(folder, book, ask=False, numbered=False)

        def stop(n, why):
            return TableError(f"the move {why}" if len(commands) == 1 else f"the {len(commands)} moves, as one change, {why}; none of them is made")
        result, touched = _take_one(folder, {"n": "", "command": commands[0], **({"commands": commands} if len(commands) > 1 else {}), "note": None, "notes": []}, found, stop, by)
        if not keep:
            _judged(folder, found, [("", result, touched)], stop, book)
        return result


def _take_one(folder, offer, found, stop, by: str | None = None):
    """Make one move as `take` makes it: refused in words, or taken back at once where it leaves the description faulty. Gives back what the move gave back and what it touched (what the offer was about, what it changed, and what hangs on those), for `_judged`."""
    faults_before = set(structure.faults(read(folder)))
    notes_file = Path(folder) / N.NOTES_FILE
    numbered = notes_file.read_bytes() if notes_file.exists() else None
    commands = offer.get("commands") or offer_commands(offer) or [offer["command"]]  # a move of several commands (six timbers resized) is made whole or not at all
    since = len(journal(folder, everything=True))
    results = []
    for command in commands:
        try:
            results.append(_move(_command_args(folder, command, offered=offer.get("n") != ""), by=by if by in BY else None))
        except (TableError, StructureError) as error:
            for _ in results:
                back(folder, by="take")
            if results and numbered is not None:
                notes_file.write_bytes(numbered)
            raise stop(offer["n"], f"was refused{f' at its command {len(results) + 1} of {len(commands)}' if len(commands) > 1 else ''}: {error}") from None
    result = results[0] if len(results) == 1 else [i for r in results for i in (r if isinstance(r, (list, tuple)) else [r])]
    offer["steps"] = len(results)
    new_faults = sorted(set(structure.faults(read(folder))) - faults_before)
    if new_faults:
        for _ in results:
            back(folder, by="take")
        if numbered is not None:  # the numbered notes it was taken from are about this state again
            notes_file.write_bytes(numbered)
        raise stop(offer["n"], f"was taken back at once: it left the description faulty ({'; '.join(new_faults)})")
    if len(results) > 1 and _as_one_change(folder, since) is not None:  # one row, one back
        offer["steps"] = 1
    theirs =[found["notes"][i] for i in offer.get("notes", [offer.get("note")]) if i is not None]
    touched = {a for x in theirs for a in x["about"]} | {str(i) for i in (result if isinstance(result, (list, tuple)) else []) if isinstance(i, str)}
    touched |= {m["id"] for m in read(folder).living_members if isinstance(m, dict) and m.get("along") in touched}
    return result, touched


def note_key(n: dict) -> tuple:
    """Which note a note is: its check, what it is about (in any order), its year where it has one, and its own kind of fault (its kind, else its short, as the plants' voice reads them). Never its words: the same no, its figures changed, is the same note."""
    kind = n.get("kind") if isinstance(n.get("kind"), str) and n.get("kind") else (n.get("short") if isinstance(n.get("short"), str) and n.get("short") else "measure" if n.get("measure") else str(n.get("says", "note")))
    kind = re.sub(r"^_+|_+$", "", re.sub(r"[^a-z0-9]+", "_", kind.lower()))  # as the plants' voice makes a note's kind (drawings-in-code/table/taxa.mjs kindOf), so its notes and ours match alike
    if isinstance(n.get("group"), str) and n.get("group"):  # a note gathering many things under one trouble is known by its group; its about is only who it gathers today
        return (n.get("check"), ("group", n["group"]), n.get("phase"), kind)
    return (n.get("check"), tuple(sorted(str(a) for a in n.get("about") or [])), n.get("phase"), kind)


_FIGURE = re.compile(r"-?\d+(?:\.\d+)?(?:\s?(?:mm|m|kg|degrees|%|litres|years?))?(?![\w.])")


def _how_changed(was: str, now: str) -> str:
    """How a standing note's words moved, by its figures where its words are otherwise the same: "24 mm where it was 27 mm"; else its first sentence now."""
    a, b = _first_sentence(was), _first_sentence(now)
    if a == b:
        return "its words the same"
    fa, fb = _FIGURE.findall(a), _FIGURE.findall(b)
    if len(fa) == len(fb) and _FIGURE.sub("#", a) == _FIGURE.sub("#", b):
        pairs = [(x, y) for x, y in zip(fa, fb) if x != y]
        return "; ".join(f"{y} where it was {x}" for x, y in pairs[:3]) + (f" (and {len(pairs) - 3} more figures)" if len(pairs) > 3 else "")
    return f"now: {b}"


def noes_set_against(before: list, after: list) -> tuple[list, list]:
    """The noes after a move set against the noes before it, each note matched by `note_key`: (new, staying). A no is new only where no note of its check about those same things said no before; one that was there and still is is staying, given as (was, now)."""
    was = {}
    for x in before or []:
        if x.get("says") == "no":
            was.setdefault(note_key(x), x)
    two_ways = [x for x in was.values() if x.get("check") == SEND_CHECK and x.get("kind") in SEND_TWO_WAYS]
    new, staying = [], []
    for x in after or []:
        if x.get("says") != "no":
            continue
        k = note_key(x)
        if k in was:
            staying.append((was[k], x))
        elif _told_the_other_way(x, two_ways) is not None:
            staying.append((_told_the_other_way(x, two_ways), x))
        else:
            new.append(x)
    return new, staying


SEND_TWO_WAYS = ("cable_end", "cable_in_way")  # the one trouble the maker's send check tells by another kind in each pass: with cures, the cables whose only trouble is an end are one cable_end no about all of them; its first pass keeps one cable_in_way no each


def _told_the_other_way(x: dict, others: list) -> dict | None:
    """The no among `others` that is the same trouble as `x`, told by the maker's other pass: a cable_in_way no whose cable (the first it is about) is one of a cable_end no's; or a cable_end
    no every one of whose cables has a cable_in_way no among them. None where there is none: compared by check, kind and what each is about, never by words."""
    if x.get("check") != SEND_CHECK or x.get("kind") not in SEND_TWO_WAYS:
        return None
    if x.get("kind") == "cable_in_way":
        cable = str((x.get("about") or [""])[0])
        return next((o for o in others if o.get("check") == SEND_CHECK and o.get("kind") == "cable_end" and cable in {str(a) for a in o.get("about") or []}), None)
    ways = [o for o in others if o.get("check") == SEND_CHECK and o.get("kind") == "cable_in_way" and o.get("about")]
    cables = {str(a) for a in x.get("about") or []}
    return ways[0] if cables and cables <= {str(o["about"][0]) for o in ways} else None


def staying_words(staying: list, touched=None, most: int = 3) -> list:
    """One line for each standing no a move changed the words of (of what it touched, where given): "The no on S11, B1, P2 stays (room.spans): 24 mm where it was 27 mm.". A standing no whose words did not change is not said."""
    moved = [(a, b) for a, b in staying if _first_sentence(a.get("text", "")) != _first_sentence(b.get("text", "")) and (touched is None or set(b.get("about") or []) & set(touched))
             and a.get("kind") == b.get("kind")]  # one trouble told by the maker's other pass (_told_the_other_way) has other words, not other figures
    out = [f"The no on {', '.join(b.get('about') or []) or 'the structure'} stays ({b.get('check')}): {_how_changed(a.get('text', ''), b.get('text', ''))}." for a, b in moved[:most]]
    return out + ([f"And {len(moved) - most} more standing noes changed their figures."] if len(moved) > most else [])


def _judged(folder, found, made: list, stop, book=None, steps: dict | None = None, numbers: dict | None = None) -> None:
    """After moves made in a row (each (n, result, touched)), ONE look: where any check then says a new no of what one of them touched, that move and every one after it are taken back, the first such named with what was said.
    Where what it broke is a want, the error carries `fields` {"taken_back", "keep_n"}: the offer number taken back (`numbers` gives the list for a name of several), and the same to take again
    with keep, or None where those numbers no longer hold."""
    if not made:
        return
    steps = steps or {}
    notes_file = Path(folder) / N.NOTES_FILE
    numbered = notes_file.read_bytes() if notes_file.exists() else None
    now = look(folder, book, ask=False, numbered=True, judge="kept", send_cures=False)  # numbered here, as a look numbers them: the folder is ready for the next take or accept, and no check is run again for it; the maker's cures are left to the pass apart
    worse = _counted_against(found["notes"], now["notes"], set().union(*(touched for _, _, touched in made)))  # a no that stands, its figures changed, is not new
    blamed = {}  # each new no laid at the last move that touched what it is about (a want no longer held, at the last move): the moves before it were made before it was
    for x in worse:
        last = len(made) - 1 if x.get("check") == WANTS_CHECK and not set(x["about"]) & set().union(*(touched for _, _, touched in made)) else max((k for k, (_, _, touched) in enumerate(made) if set(x["about"]) & touched), default=None)
        if last is not None:
            blamed.setdefault(last, []).append(x)
    for k, (n, _, touched) in enumerate(made):
        theirs = blamed.get(k)
        if not theirs:
            continue
        later = [m for m, _, _ in made[k + 1:]]
        for m, _, _ in made[k:]:
            for _ in range(steps.get(m, 1)):  # a move of several commands is taken back whole
                back(folder, by="take")
        if k == 0 and numbered is not None:
            notes_file.write_bytes(numbered)  # the folder is as the numbered look left it: its numbers are good again
        del made[k:]
        error = stop(n, f"was taken back{(', with ' + ', '.join(str(m) for m in later) + ' made after it') if later else ''}: after it, {'a check says' if len(theirs) == 1 else 'checks say'} no of what it touched, where {'it' if len(theirs) == 1 else 'they'} did not before: " + " ".join(f"[no] {', '.join(x['about'])}: {x['text']}" for x in theirs[:4]) + (f" (and {len(theirs) - 4} more)" if len(theirs) > 4 else "")
                   + (f" To keep it anyway, take it again saying so: python -m bower.table take {folder} {n} --keep" if str(n).isdigit() else " To keep it anyway, take it again saying so (--keep after it)"))
        if any(x.get("check") == WANTS_CHECK for x in theirs):  # taken back because it broke a want: the page offers to take it again, kept, by these numbers
            taken = (numbers or {}).get(n, int(n) if str(n).isdigit() else None)
            error.fields = {"taken_back": taken, "keep_n": taken if k == 0 and taken not in (None, []) else None}  # with moves before it left made, the numbers it was offered under no longer hold
        raise error


def _breaks_said(offer: dict, found: dict) -> str:
    """What an offer breaks, in the words that say so: the want as its judging found it no longer held, else the offer's own sentence that names it, else the want's own words."""
    wants = [str(w) for w in offer.get("breaks_wants") or []]
    said = [_first_sentence(x.get("text", "")).rstrip(".") for x in offer.get("makes_noes") or [] if isinstance(x, dict) and x.get("check") == WANTS_CHECK and set(x.get("about") or []) & set(wants)]
    if said:
        return "; ".join(said)
    own = [x for x in re.split(r"(?<=[.;])\s", str(offer.get("words", ""))) if any(re.search(rf"\b{re.escape(w)}\b", x) for w in wants)]
    if own:
        return f"{', '.join(wants)}, as the offer says: {own[0].rstrip('.;')}"
    theirs = [n.get("text", "").split("): ", 1)[0] + ")" for n in (found or {}).get("notes") or [] if n.get("check") == WANTS_CHECK and set(n.get("about") or []) & set(wants) and "): " in n.get("text", "")]
    return "; ".join(dict.fromkeys(theirs)) if theirs else ", ".join(wants)


def _cannot_both(folder, chosen: list, refused: dict):
    """Of offers taken together, the earlier one after which `refused` is refused though it is made alone: tried on scratch copies, no check asked. None where it is refused alone too, or none is found."""
    if not str(refused.get("n", "")).isdigit():
        return None
    try:
        told = {}
        with trying(folder, [refused["n"]], told):
            pass
        if told["refused"]:
            return None
        for o in chosen:
            if o is refused:
                break
            if str(o.get("n", "")).isdigit():
                told = {}
                with trying(folder, [o["n"], refused["n"]], told):
                    pass
                if told["refused"]:
                    return o
    except (TableError, StructureError, OSError):
        return None
    return None


MAKES_BY_ID = {"plant": "a plant", "bed": "a bed", "block": "a block", "want": "a want", "tie": "a tie", "span": "a cable", "join": "a meeting", "draw": "a line", "branch": "a line",
               "place": "a place", "container": "a container", "route": "a route", "sense": "a sensor", "view": "a view", "phase": "a phase", "train": "a stem", "bond": "a bond"}  # the moves whose third word is the id of what they make (string's is its --id=)


def _new_id_of(args: list, there: set) -> tuple[str, str] | None:
    """The id a move would make that the design does not have yet, and what it is, as (id, "a plant"); None for a move that makes nothing new by name."""
    name = args[0] if args else None
    if name == "string":
        made = next((a.split("=", 1)[1] for a in args[3:] if a.startswith("--id=")), None)
        kind = "a cable"
    else:
        made = args[2] if name in MAKES_BY_ID and len(args) > 2 and not args[2].startswith("--") else None
        kind = MAKES_BY_ID.get(name)
    return (made, kind) if made and (there is None or made not in there) else None


def _same_new_ids(folder, chosen: list) -> None:
    """Refused whole, before anything is made: two of the moves taken together that would each make, or each state anew, a thing of the same id (the second would silently undo or change what the first did). Moves of one offer are its own steps, and are not set against each other."""
    there = set(structure.things(read(folder)))
    first = {}
    for offer in chosen:
        mine = set()
        for command in offer.get("commands") or [offer["command"]]:
            made = _new_id_of(_command_args(folder, command, offered=True), None)
            if made is None or made[0] in mine:
                continue
            mine.add(made[0])
            label = str(offer["n"]) if offer.get("n") else f"'{_short_command(offer['command'])}'"
            if made[0] in first:
                was, kind = first[made[0]]
                both = f"offers {was} and {label}" if offer.get("n") and was.isdigit() else f"moves {was} and {label}"
                if made[0] in there:
                    raise TableError(f"Nothing was made: {both} would both change {made[0]} ({kind} already there), so the second would undo what the first did. Take one of them")
                raise TableError(f"Nothing was made: {both} would both make {kind} called {made[0]}, so the second would change the first. Take one, or give the second its own id")
            first[made[0]] = (label, made[1])


def take_offers(folder, numbers=(), check: str | None = None, by: str | None = None, keep: bool = False, book: Book | None = None) -> list:
    """Make several moves offered in ONE look, in order, with no look between: those numbered, or every one offered by a check. Give back (n, what the move gave back) for each.

    The numbers belong to the look that printed them: any change after it (a move's own look
    prints no numbers) and `take` is refused, saying look again. One take is one change: the
    offers taken together are one journal row with their steps, judged once at the end, taken
    back by one `back`, all or none, whether given as numbers, as moves typed (short or whole,
    as try takes them) or a mix. A move that leaves the description faulty takes the change
    back at once, and the fault is said in words; so does a new no of what the change touched,
    unless `keep`.
    """
    with held(folder, by or "agent", "take"):  # `by`, where given, is written with each row too; left out, each move says its own
        found = N.read(folder)
        if found is None:
            raise TableError("nothing has been offered here yet: look first")
        if not N.fresh(folder, found) or found.get("unnumbered"):
            raise TableError("the folder has changed since the look whose numbers these are, so they may no longer be what was offered: look again, and take numbers from that")
        offers = {o["n"]: o for o in found.get("offers", [])}
        if check is not None:
            check = _check_id(found, check)
            chosen = [o for o in found.get("offers", []) if any(found["notes"][i]["check"] == check for i in o.get("notes", [o["note"]]))]
            if not chosen:
                raise TableError(f"no move is offered by {check}: the checks that offer moves are {', '.join(sorted({found['notes'][o['note']]['check'] for o in offers.values()})) or 'none'}")
        else:
            numbered = lambda x: isinstance(x, int) or str(x).strip().isdigit()  # noqa: E731
            missing = [n for n in numbers if numbered(n) and int(n) not in offers]
            if missing:
                raise TableError(f"no move {', '.join(str(n) for n in missing)} is offered: {len(offers)} are")
            chosen = [offers[int(n)] if numbered(n) else {"n": "", "command": _whole_command(folder, str(n)), "note": None, "notes": []} for n in numbers]  # a move typed, short or whole, beside the numbers
        made = []
        since = len(journal(folder, everything=True))
        whole = len(chosen) > 1  # one take is one change: one row, one back, all or none
        name = " and ".join([", ".join(str(o["n"] or _short_command(o["command"])) for o in chosen[:-1]), str(chosen[-1]["n"] or _short_command(chosen[-1]["command"]))]) if whole else None

        def stop(n, why):
            if whole and n == name:
                return TableError(f"moves {name}, as one change, {why.replace('was taken back', 'were taken back, all of them', 1)}. None of them is made")
            if whole:
                return TableError(f"moves {name}, taken as one change, are none of them made: move {n} {why}")
            return TableError(f"move {n} {why}. The rest were not made. Made before it: {', '.join(str(m) for m, _, _ in made) or 'none'}")
        for offer in chosen:  # each refused, in words, before any is made: one that is not a move of this folder (grow is not) makes none
            try:
                for command in offer.get("commands") or [offer["command"]]:
                    _command_args(folder, command, offered=True)
            except TableError as error:
                raise TableError(f"move {offer['n']} cannot be taken: {error}. None were made") from None
        _same_new_ids(folder, chosen)
        breaking = [o for o in chosen if o.get("breaks_wants")] if not keep else []  # an offer that says it breaks a want is not made unless taken saying keep: the want may rest on a check that has not finished for the move, which the guard cannot wait for
        if breaking:
            rest = [str(o["n"]) for o in chosen if not o.get("breaks_wants") and o["n"]]
            them = " ".join(f"Move {o['n']} would break {_breaks_said(o, found)}." for o in breaking)
            error = TableError(f"Nothing was made: none of {', '.join(str(o['n'] or _short_command(o['command'])) for o in chosen)}. {them}"
                             + (f" To make the rest, take them without {'it' if len(breaking) == 1 else 'those'}: python -m bower.table take {folder} {' '.join(rest)}." if rest and len(rest) == len(chosen) - len(breaking) else "")
                             + f" To make {'it' if len(breaking) == 1 else 'them'} anyway, take again saying so (--keep).")
            taken = [o["n"] for o in breaking]  # as a take taken back for a want gives them (_judged): which broke it, and the numbers to take again kept, which still hold as nothing was made
            error.fields = {"taken_back": taken[0] if len(taken) == 1 else taken, "keep_n": (chosen[0]["n"] if len(chosen) == 1 else [o["n"] for o in chosen]) if all(o["n"] for o in chosen) else None}
            raise error
        for offer in chosen:  # faults move by move; the checks once, at the end
            try:
                result, touched = _take_one(folder, offer, found, stop, by)
                if offer.get("breaks_wants"):
                    _said_on_last_row(folder, f"it breaks {', '.join(offer['breaks_wants'])} (the offer said so): kept because it was taken saying keep; back undoes it")
            except TableError as error:
                if whole:  # one change: what was made before it goes back with it
                    for _ in range(len([e for e in journal(folder, everything=True)[since:] if e.get("did") != LOCK_BROKEN])):
                        back(folder, by="take")
                    other = _cannot_both(folder, chosen, offer) if made and " was refused" in str(error) else None
                    if other is not None:  # alone it is made: two offers that cannot both stand, named, and one to take
                        why = str(error).split(" was refused", 1)[-1].lstrip(":, ")
                        raise TableError(f"Nothing was made: none of {name}. Moves {other['n']} and {offer['n']} cannot both stand: each is made alone, but after {other['n']} ({_first_sentence(other.get('words', '')).rstrip('.')}), "
                                         f"{offer['n']} ({_first_sentence(offer.get('words', '')).rstrip('.')}) is refused: {why}. Take one of them.") from None
                elif not keep:
                    _judged(folder, found, made, stop, book, {o["n"]: o.get("steps", 1) for o in chosen})  # those made before it are judged all the same
                raise
            made.append((offer["n"], result, touched))
        if whole and len(journal(folder, everything=True)) - since > 1:
            _as_one_change(folder, since)
        if not keep:
            if whole:
                _judged(folder, found, [(name, [r for _, r, _ in made], set().union(*(t for _, _, t in made)))], stop, book,
                        numbers={name: [o["n"] for o in chosen] if all(o["n"] for o in chosen) else None})  # a typed move among them: no numbers to take them again by
            else:
                _judged(folder, found, made, stop, book, {o["n"]: o.get("steps", 1) for o in chosen})
        return [(n, result) for n, result, _ in made]


# --- the lock -------------------------------------------------------------------------------

LOCK_FILE = "table.lock"
LOCK_WAIT_S = 10.0  # how long a mover waits for the lock before it is refused
LOCK_STALE_S = 30.0  # a lock held longer than this was left by a process that died, and is broken
LOOK_WAIT_S = 2.0  # how long `look` waits for the lock before it reads without it
LOCK_BROKEN = "broke the lock"  # a journal entry that is no change, and that `back` passes over
_HERE = threading.local()


def _holder(path: Path) -> dict | None:
    """What a lock file says of who holds it, with its age; None where there is no lock. A lock still being written says nothing yet and is aged by its file."""
    try:
        age = time.time() - path.stat().st_mtime
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except PermissionError:  # Windows: being put in place or taken away this instant
        return {"age_s": 0.0}
    try:
        said = json.loads(text)
    except json.JSONDecodeError:
        return {"age_s": age}
    return {**said, "age_s": time.time() - said["since_s"] if isinstance(said.get("since_s"), (int, float)) else age}


_PRIVATE: set = set()  # scratch copies this process made and alone uses, by their resolved paths: `held` makes no lock in them


def _stamp_of(path: Path) -> tuple | None:
    """Which file a path is now, without opening it: its file number, size and time. None where there is none."""
    try:
        st = os.stat(path)
    except OSError:
        return None
    return (st.st_ino, st.st_size, st.st_mtime_ns)


def _unlink(path: Path, tries: int = 40) -> None:
    for n in range(tries):
        try:
            path.unlink()
            return
        except FileNotFoundError:
            return
        except PermissionError:  # Windows refuses for the instant someone has it open
            if n == tries - 1:
                raise
            time.sleep(0.025)


def _make(path: Path, content: str) -> bool:
    """Make a file only where there is none, at once: True where this made it."""
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except (FileExistsError, PermissionError):  # Windows says PermissionError for a file being taken away
        return False
    with os.fdopen(fd, "w", encoding="utf-8") as out:
        out.write(content)
    return True


def _break_if_stale(path: Path) -> dict | None:
    """Break a lock left by a process that died, and give back what it said; None where the lock is not stale or someone else broke it."""
    seen = _holder(path)
    if seen is None or seen["age_s"] <= LOCK_STALE_S:
        return None
    breaking = path.with_name(path.name + ".breaking")  # only one mover breaks a lock, so none breaks the next holder's by mistake
    if not _make(breaking, str(os.getpid())):
        try:
            if time.time() - breaking.stat().st_mtime > LOCK_STALE_S:
                _unlink(breaking)
        except FileNotFoundError:
            pass
        return None
    try:
        now = _holder(path)
        if now is None or now.get("token") != seen.get("token") or now["age_s"] <= LOCK_STALE_S:
            return None
        _unlink(path)
        return now
    finally:
        _unlink(breaking)


def _held_words(said: dict | None) -> str:
    if not said or "pid" not in said:
        return "someone whose lock does not yet say who"
    return f"{said.get('by')} ({said.get('did')}, process {said.get('pid')} on {said.get('host')}) since {said.get('since')}"


@contextmanager
def held(folder, by: str = "agent", did: str = "a move", wait_s: float | None = None, refuse: bool = True):
    """Hold the working folder's lock for as long as the block runs. Held again by the same thread, it is already held.

    Gives back True where the lock is held, False where it could not be had within `wait_s`
    and `refuse` is off (the block then runs without it).
    """
    key = str(Path(folder).resolve())
    depth = _HERE.__dict__.setdefault("depth", {})
    if key in _PRIVATE:  # a scratch copy this process made and alone uses (a try, an offer made to be judged): no lock to make, read or take away
        yield True
        return
    if depth.get(key):
        depth[key] += 1
        try:
            yield True
        finally:
            depth[key] -= 1
        return
    if not Path(folder).is_dir():
        raise TableError(f"there is no working folder at {folder}")
    path = Path(folder) / LOCK_FILE
    token = uuid.uuid4().hex
    mine = json.dumps({"by": by, "did": did, "pid": os.getpid(), "host": socket.gethostname(), "since": _now(), "since_s": time.time(), "token": token})
    until = time.monotonic() + (LOCK_WAIT_S if wait_s is None else wait_s)
    broken = []
    while not _make(path, mine):
        gone = _break_if_stale(path)
        if gone is not None:
            broken.append(gone)
            continue
        if time.monotonic() > until:
            said = _holder(path)
            if not refuse:
                yield False
                return
            left = max(0.0, LOCK_STALE_S - (said or {}).get("age_s", 0.0))
            raise TableError(f"{Path(folder).name} is being changed by {_held_words(said)}, and was still after {LOCK_WAIT_S if wait_s is None else wait_s:g} s. Try again; if that process has died its lock is broken {left:.0f} s from now")
        time.sleep(0.005 + random.random() * 0.01)
    made = _stamp_of(path)  # which file is ours, by the file itself: let go of without opening it again (a file just written can take most of a second to open on Windows)
    depth[key] = 1
    try:
        for gone in broken:
            entry = {"at": _now(), "by": by, "did": LOCK_BROKEN, "held_by": {k: gone.get(k) for k in ("by", "did", "pid", "host", "since")}, "held_s": round(gone["age_s"], 1),
                     "why": f"the lock had been held by {_held_words(gone)} for {gone['age_s']:.0f} s, longer than the {LOCK_STALE_S:g} s any move takes, so its holder is taken to have died; whatever it was doing is not in the folder unless the journal has it"}
            with open(Path(folder) / JOURNAL_FILE, "a", encoding="utf-8", newline="\n") as journal_file:
                journal_file.write(json.dumps(entry, separators=(",", ":")) + "\n")
        yield True
    finally:
        depth.pop(key, None)
        if made is not None and made[0]:
            if _stamp_of(path) == made:
                _unlink(path)
        elif (_holder(path) or {}).get("token") == token:  # a file system that numbers no file: read it
            _unlink(path)


def _locked(fn):
    """A move made holding the folder's lock, named in the lock for whoever waits on it."""
    shape = inspect.signature(fn)

    @functools.wraps(fn)
    def run(folder, *args, **kwargs):
        bound = shape.bind(folder, *args, **kwargs)
        bound.apply_defaults()
        who = bound.arguments.get("by", bound.arguments.get("who", "agent"))
        with held(folder, str(who), fn.__name__):
            return fn(folder, *args, **kwargs)

    return run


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
    pairs.update(_paired_meetings(s, pairs))
    s = _replace(s, name=working.name, made={**s.made, "table": {"begun_from": s.name, "begun": _now(), "copies": pairs}})
    structure.write(s, working, replace=replace)
    old = [working / name for name in (N.NOTES_FILE, JOURNAL_FILE, *KEPT_FILES, *(k + ".part" for k in KEPT_FILES))] + list(working.glob("voice.*.json")) + list(working.glob("voice.*.json.part"))
    for path in old:
        if path.exists():
            path.unlink()
    return s


def start_words(s: Structure) -> str:
    """What `start` did, in one line: and where the working folder's name is not the frozen structure's, that the structure now goes by the folder's name."""
    was = (s.made.get("table") or {}).get("begun_from")
    if was is not None and was != s.name:
        return f"Began a working copy of {was}, named {s.name} after its folder: the structure is renamed from {was} to {s.name} in it (the frozen one keeps its name). To keep the name, start it in a folder named {was}."
    return f"Began a working copy of {s.name}, under the same name."


def freeze(working, frozen) -> Structure:
    """Freeze the working copy as a new structure. Refused, in words, while anything in it does not hold together.

    Only the structure is frozen, with its record as it stands: notes, voices' answers and the
    journal are about the working copy and stay with it.
    """
    frozen = Path(frozen)
    with held(working, "freeze", "freeze"):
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


def look(folder, book: Book | None = None, ask: bool = True, registry: dict | None = None, timeout_s: float | None = None, wait_s: float | None = None, numbered: bool = True, tried: bool = True, fresh: bool = False, only=None, lines=None, cures: bool = True, judge: str | None = None, keep_from: dict | None = None, send_cures: bool | None = None) -> dict:
    """Run every check on the working copy as it stands and write what they say beside it.

    The checks here are run in this process. Checks that live outside it (`voices`) are asked
    first and waited for, no longer than `timeout_s`, where `ask` holds; without it only their
    answers already in the folder are gathered. A voice that has something to say of the
    structure and has not answered for it as it now stands, or failed, is told as one note that
    says unknown: never as silence, and never as fine.

    The folder's lock is held only while the two files are read (see the top of this module),
    and the notes are stamped with the state then read. Where this checkout has no book of
    making figures, the checks on making each answer once, unknown, saying so.

    `judge` "apart" starts, once the notes are written, a process of its own that first looks for any cures the checks left to come (a move's own look) and then judges the offers.
    `keep_from`: numbered notes printed before, of this state; every number they printed keeps its move (keep_numbers) in what is written.
    """
    began = time.perf_counter()
    timeout_s = voices.TIMEOUT_S if timeout_s is None else timeout_s  # read when called, so that a test can wait as long as a voice takes
    with held(folder, "look", "look", wait_s=LOOK_WAIT_S, refuse=False):
        s = read(folder)
        now, record_now = N.state(folder), N.record_state(folder)
    registry = voices.VOICES if registry is None else registry
    if only is not None:  # a named few: no voice is asked, or gathered, that is not named (by voice.<id>, its id, or a check its last answer gave)
        named = {str(x) for x in only}
        registry = {v: e for v, e in registry.items() if v in named or f"voice.{v}" in named
                    or named & {c.get("id") for c in (voices.answer_of(folder, v) or {}).get("checks") or [] if isinstance(c, dict)}}
    still, changed, asked_again = set(), set(), set()
    if ask and wait_s is None:  # every voice waited for: only those with no answer for this state, or whose code has changed since, are asked (fresh asks all)
        due_now = voices.due(s, registry)
        wanted = {v: registry[v] for v in due_now if fresh or (voices.answer_of(folder, v) or {}).get("of") != now or (voices.answer_of(folder, v) or {}).get("failed") or voices.asked_otherwise(folder, v, registry[v]) or voices.changed_since(voices.answer_of(folder, v), registry[v], folder)}
        if wanted:
            voices.ask(folder, wanted, s, timeout_s)
    elif ask:  # asked in a process of their own, waited for no longer than wait_s, and left to answer for the next look or said
        def unanswered():
            return {v for v in voices.due(s, registry) if (voices.answer_of(folder, v) or {}).get("of") != now or voices.changed_since(voices.answer_of(folder, v), registry[v], folder)}
        asked_again = {v for v in voices.due(s, registry) if voices.changed_since(voices.answer_of(folder, v), registry[v], folder)}
        voices.ask_apart(folder, {v: registry[v] for v in unanswered()}, now, timeout_s)
        deadline = time.perf_counter() + wait_s
        still = unanswered()
        while still and time.perf_counter() < deadline:
            time.sleep(0.05)
            still = unanswered()
    book = book or book_of_making()
    kept = _Kept(folder, fresh=fresh, line_ids=[m.id for m in s.lines])
    if send_cures is None:  # the maker's send check makes its trials (a turn for each loose lap, a clear place for each blocked fixing) only in a whole look: a look that judges apart, and a move's own look, answer what is so at once and leave its cures to the pass apart
        send_cures = cures and tried and judge != "apart"
    runs = check_runs(s, folder, book, tried=tried, lines=lines, cures=cures, send_cures=send_cures)
    groups = None if only is None else _groups_for(only, kept)

    def asked(name):
        return groups is None or name in groups

    def ask(name, empty=([], [], {})):
        return kept(name, runs[name], extra=runs.extra(name)) if asked(name) else copy.deepcopy(empty)

    checks, found, paint = ask("making") if book is not None else (_no_book(s) if asked("making") else ([], [], {}))
    if book is not None and "making.send" in runs:
        more_checks, more_notes, more_paint = ask("making.send")
        checks, found, paint = checks + more_checks, found + more_notes, merged_paint(paint, more_paint)
    by_check = {}
    _kept_apart(by_check, checks, paint, "making")
    more_checks, more_found, _ = ask("room")  # after a move its offers are not tried (a second a pair): the next look tries them
    checks, found = checks + more_checks, found + more_found
    if s.living_members or s.plants:  # can a gardener get to every tie, join and tip: with no book of care it answers unknown, in words
        reach_checks, reach_notes, reach_paint = ask("reach")
        checks, found, paint = checks + reach_checks, found + reach_notes, merged_paint(paint, reach_paint)
        _kept_apart(by_check, reach_checks, reach_paint, "care")
    met = []
    if asked("meetings") or asked("travel"):  # where timbers meet, found once: kept in hand for the checks that read it (travel asks it too), and written beside the notes
        met_checks, met_notes, met_paint, met = kept("meetings", runs["meetings"], extra=runs.extra("meetings"))
        if asked("meetings"):
            checks, found, paint = checks + met_checks, found + met_notes, merged_paint(paint, met_paint)
            _kept_apart(by_check, met_checks, met_paint, "meetings")
    runs.met = met
    travel_checks, travel_notes, travel_paint = ask("travel")  # how each module goes to site on a lorry: in this process, with the meetings already found
    checks, found, paint = checks + travel_checks, found + travel_notes, merged_paint(paint, travel_paint)
    _kept_apart(by_check, travel_checks, travel_paint, "travel")
    if "places" in runs:  # what the design is for: in this process, where bower/places.py is there
        place_checks, place_notes, place_paint = ask("places")
        checks, found, paint = checks + place_checks, found + place_notes, merged_paint(paint, place_paint)
        _kept_apart(by_check, place_checks, place_paint, "places")
    if "blocks" in runs:  # a neighbour: in this process
        block_checks, block_notes, block_paint = ask("blocks")
        checks, found, paint = checks + block_checks, found + block_notes, merged_paint(paint, block_paint)
        _kept_apart(by_check, block_checks, block_paint, "blocks")
    counted_checks, counted_notes, counted = ask("counts", ([], [], None))
    checks, found = checks + counted_checks, found + counted_notes
    by_phase, stems = {}, {}
    known, faults = structure.things(s), structure.faults(s)
    if not s.lines:  # begun from nothing: not unsound, only empty
        faults = [f for f in faults if f != "a structure has at least one line"]
        checks.append({"id": EMPTY, "asks": ASKS_EMPTY, "book": None, "faults": 1})
        found.append(_empty_note(s, folder))
    for fault in faults:
        about = fault.split(":", 1)[0]
        found.append(N.note(SOUND, [about] if about in known else [], "no", fault))
    for key in (s.kept.get("top") or {}) if isinstance(s.kept, dict) else ():  # not a fault: carried through every move unchanged
        found.append(N.note(SOUND, [], "unknown", f"the file holds {key!r}, which this table does not read yet: kept as it is, and no check of ours has seen it"))
    for line_id, more in ((s.kept.get("lines") or {}) if isinstance(s.kept, dict) else {}).items():
        for key in [k for k in more if k != "phases"]:
            found.append(N.note(SOUND, [line_id], "unknown", f"{line_id} holds {key!r}, which this table does not read yet: kept as it is, and no check of ours has seen it"))
    for kind, keys in (("places", structure.PLACE_KEYS), ("blocks", structure.BLOCK_KEYS), ("wants", structure.WANT_KEYS)):
        for thing in getattr(s, kind):
            if isinstance(thing, dict) and (kind != "places" or "size" in thing):
                for key in [k for k in thing if k not in keys]:
                    found.append(N.note(SOUND, [thing.get("id")], "unknown", f"{thing.get('id')} holds {key!r}, which this table does not read yet: kept as it is, and no check of ours has seen it"))
    waiting = _trees_waiting(s, folder)
    if waiting:
        checks.append({"id": WAITING, "asks": ASKS_WAITING, "book": None, "plants": {"fine": 0, "costs": 0, "no": 0, "unknown": len(waiting)}})
        found += waiting
    heard, green = {}, {}
    for voice_id, voice in voices.due(s, registry).items():
        answer = voices.answer_of(folder, voice_id) or {}
        took = answer.get("took_s")
        wrong = voices._out_of_shape(voice_id, answer) or N.checks_out_of_shape(answer.get("checks"))
        if not wrong and "green_wood" in answer and not (isinstance(answer["green_wood"], dict) and all(isinstance(k, str) for k in answer["green_wood"])):
            wrong = "its green_wood is an object keyed by names, or is left out"
        if voices.changed_since(answer, voice, folder):  # its code has changed since it answered: what it said is not what it would say
            changed.add(voice_id)
        if answer.get("of") == now and not answer.get("failed") and not wrong and voice_id not in changed:
            if "green_wood" in answer:
                green.update(answer["green_wood"])
            checks += answer["checks"]
            found += [{"figures": {}, "rests_on": [], "moves": [], **n} for n in answer["notes"]]
            measuring = {c["id"] for c in answer["checks"] if any(n.get("check") == c["id"] for n in answer["notes"]) and all(n.get("measure") for n in answer["notes"] if n.get("check") == c["id"])}
            theirs = {thing: entry for thing, entry in answer.get("paint", {}).items() if entry.get("check") not in measuring}  # a measure paints nothing
            paint = merged_paint(paint, {thing: {k: v for k, v in entry.items() if k != "check"} for thing, entry in theirs.items()})
            if theirs and all(isinstance(entry.get("check"), str) for entry in theirs.values()):  # the voice says which check each painted thing is for
                for thing, entry in theirs.items():
                    by_check.setdefault(entry["check"], {})[thing] = {"step_m": entry["step_m"], "says": entry["says"]}
            elif theirs:
                by_check[f"voice.{voice_id}"] = {thing: {"step_m": entry["step_m"], "says": entry["says"]} for thing, entry in theirs.items()}
            for phase_id, more in answer.get("paint_by_phase", {}).items():
                by_phase[phase_id] = merged_paint(by_phase.get(phase_id, {}), more)
            for member, years in answer.get("stems", {}).items():
                stems.setdefault(member, {}).update(years)
            heard[voice_id] = {"answered": True, "took_s": took, **({"why": "it had changed since it answered: asked again"} if voice_id in asked_again else {})}
            continue
        if voice_id in changed and voice_id not in still:
            why = "it has changed since it answered" + (": asked again" if ask else "")
            text = f"The check of {voices.named(voice_id)} has changed since it finished, so what it said is left out" + (": it has been asked again." if ask else ".")
        elif voice_id in still:
            why = ("it has changed since it answered: asked again, and " if voice_id in asked_again else "") + f"still working: its answer will be in the next said or look (python -m bower.table said {folder})"
            text = f"The check of {voices.named(voice_id)} has not finished, so its answer will be in the next said or look. What it said of an earlier state, if anything, is left out, as the window leaves it out."
        elif answer.get("of") == now:
            why = answer.get("failed") or wrong
            text = f"The check of {voices.named(voice_id)} failed, so nothing is known of what it would say: {why}"
        else:
            why = "it has not answered for the structure as it now stands"
            text = f"The check of {voices.named(voice_id)} has not finished for the design as it stands, so nothing is known of what it would say."
        earlier = [n for n in answer.get("notes") or [] if isinstance(n, dict)] if not wrong else []
        found.append(N.note(f"voice.{voice_id}", [], "unknown", text) | {"voice": voice_id, "unanswered": "failed" if answer.get("of") == now and voice_id not in changed and voice_id not in still else "changed" if voice_id in changed and voice_id not in still else "waiting",
                                                                         "left_out": sum(1 for n in earlier if n.get("says") in ("no", "unknown")), "left_out_checks": sorted({c["id"] for c in answer.get("checks") or [] if isinstance(c, dict) and isinstance(c.get("id"), str)} if not wrong else set())})  # what `--stops` says of it in place of its notes
        checks.append({"id": f"voice.{voice_id}", "asks": voice["asks"], "book": None, "answered": False})
        heard[voice_id] = {"answered": False, "took_s": took, "why": why}
    if s.wants and (only is None or WANTS_CHECK in {str(x) for x in only}):  # what it is for: judged last, from every other check's and voice's figures for this state
        if wants_module is None:
            checks.append({"id": WANTS_CHECK, "asks": "Is it doing what it is for?", "book": None, "answered": False})
            found.append(N.note(WANTS_CHECK, [w.get("id") for w in s.wants if isinstance(w, dict)], "unknown", f"There are {len(s.wants)} wants, but {WANTS_UNJUDGED}: bower/wants.py is not in this checkout."))
        else:
            want_checks, want_notes, _ = wants_module.check(s, found, folder, cures=bool(send_cures))  # a first pass, and a scratch look that judges or tries, make no trial of a want: only the pass apart and --wait=all do
            checks, found = checks + want_checks, found + want_notes
    checks.append({"id": SOUND, "asks": ASKS_SOUND, "book": None, "faults": len(faults)})
    phases = [{"id": p.get("id"), "name": p.get("name"), "year": p.get("year")} for p in s.phases if isinstance(p, dict)]
    kept.save()
    if only is not None:  # a named few: their notes alone, of the state read; nothing written, nothing numbered, the look's own notes left as they are
        named = {str(x) for x in only}
        mine = {c["id"] for c in checks}
        dropped = {x for x in (SOUND, EMPTY, WAITING) if x not in named}  # the look's own housekeeping, unless named
        checks = [c for c in checks if c["id"] not in dropped]
        found = [n for n in found if n.get("check") not in dropped]
        return {"of": now, "only": sorted(named), "checks": checks, "notes": found, "paint": paint, "asked": kept.asked, "kept": kept.kept, "voices": heard,
                "not_known": sorted(n for n in named if n not in mine and not any(c.startswith(n + ".") for c in mine))}
    accepted = _accepted_marks(accepted_of(folder), found)  # a cost the designer has said yes to is marked so, or said to have lapsed
    out = N.record(folder, checks, found, paint, time.perf_counter() - began, heard, of=now, record_of=record_now, phases=phases, paint_by_phase=by_phase, stems=stems, counts=counted if phases else None)
    out["accepted"] = accepted
    out["not_finished"] = sorted(v for v, h in heard.items() if not h.get("answered"))  # the checks apart with no answer for this state: their old noes are left out, so a count that drops is not a cure
    out.update({"of": now, "record_of": record_now})  # about the state that was read, so a move that landed meanwhile leaves them stale
    out["meetings"] = met
    out["paint_by_check"] = by_check
    if numbered:
        how = judge or "kept"  # "now", "apart" (a process of its own, started only where asked: the command line's look and the page), or "kept" (only what was judged before; nothing started)
        _refused_offers(folder, out["notes"], book, judge=how == "now")
        out["offers"] = _numbered(out["notes"], _pairs(s))
        _sorted_offers(out["notes"])
        waiting = [o["n"] for o in out["offers"] if o.get("unjudged")]
        if waiting:
            out["unjudged"] = waiting
        apart = how == "apart" and (waiting or any(_cures_pending(n) for n in out["notes"]))  # started once the notes are written: the cures still to look for first, then the judging
        k = 0
        for n in out["notes"]:  # each cost not accepted is numbered, for accept to take
            if n.get("says") == "costs" and not n.get("measure") and not n.get("accepted"):
                k += 1
                n["accept_n"] = k
        if keep_from is not None and not keep_from.get("unnumbered"):  # notes made again of a state whose numbers were printed: each keeps its move, before anyone can read them
            keep_numbers(keep_from, out)
    else:  # a look after a move: its offers are shown as words, so no number is ever taken from a look that was not printed as one
        out["offers"], out["unnumbered"] = [], True
        apart = False
    if green:
        out["green_wood"] = green  # as a voice sent it, unchanged
    _put_notes(folder, out, guard=keep_from is not None)  # notes made again apart may land after a move: those are guarded
    if apart:
        judge_apart(folder, now)
    return out


def _put_notes(folder, out: dict, guard: bool = True) -> bool:
    """Write the notes beside the folder, unless (with `guard`) a move has landed since the state they are of and the notes already there are of the state it left: notes of an older state
    never put those of a newer one out (a process apart, judging or looking for cures, may finish after the folder has moved on). Gives back whether they were written."""
    if guard and out.get("of") and N.state(folder) != out["of"]:
        try:
            there = N.read(folder)
        except ValueError:
            there = None
        if there is not None and N.fresh(folder, there):
            return False
    part = Path(folder) / (N.NOTES_FILE + f".{os.getpid()}.part")
    part.write_bytes((json.dumps(out, indent=1) + "\n").encode("utf-8"))
    structure._put_in_place(part, Path(folder) / N.NOTES_FILE)
    return True


class _Runs(dict):
    """The in-process checks of a look, by name, each a call of nothing: what `look` asks (through what is kept) and what a test asks fresh. `extra(name)` is what else its answer rests on."""

    def __init__(self, extras: dict):
        super().__init__()
        self.extras, self.met = extras, []

    def extra(self, name: str):
        return self.extras.get(name)


def check_runs(s: Structure, folder, book: Book | None, tried: bool = True, lines=None, cures: bool = True, send_cures: bool | None = None) -> _Runs:
    """Every in-process check a look asks of this structure, by name (the names of CHECK_READS). `lines`: the line ids one move changed, passed to a check that can answer for those alone (the meetings check's `only`).
    `cures` False: the meetings, room and travel checks say what they say without looking for cures (their first pass), kept apart from their whole answers.
    `send_cures`: the same for the maker's send check (making.send), where it differs from `cures`: False asks its first pass, which makes no trial (no turn, no clear place, no cables moved together)."""
    book_key = None if book is None else [book.name, sorted((k, repr(v)) for k, v in book.figures.items())]  # the book it was asked with: a test's own, or the checkout's
    lines = tuple(lines) if lines else None
    send_cures = cures if send_cures is None else send_cures
    runs = _Runs({"making": book_key if cures else [book_key, "no cures"], "making.send": book_key if send_cures else [book_key, "no cures"], "room": tried if cures else [tried, "no cures"], "counts": N.record_state(folder) if folder is not None and Path(folder).is_dir() else None,
                  "meetings": lines if cures else [lines, "no cures"], **({} if cures else {"travel": "no cures"})})
    if book is not None:
        runs["making"] = (lambda: making.check(s, book, folder=folder)) if cures or "cures" not in inspect.signature(making.check).parameters else (lambda: making.check(s, book, folder=folder, cures=False))
        for more in MORE_MAKING[:1]:  # making.send, the maker's verdict as a check at the table
            runs["making.send"] = (lambda: more(s, book, folder)) if send_cures else (lambda: more(s, book, folder, cures=False))
    runs["room"] = (lambda: room.check(s, folder, tried=tried)) if cures else (lambda: room.check(s, folder, tried=tried, cures=False))
    care = _book_path("care.json", CARE_BOOK_VARIABLE)
    runs["reach"] = lambda: reach.check(s, read_book(care) if care.exists() else None, folder)
    takes_only = "only" in inspect.signature(meetings.at_table).parameters
    no_cures = {} if cures else {"cures": False}
    runs["meetings"] = (lambda: meetings.at_table(s, folder, only=lines, **no_cures)) if lines and takes_only else (lambda: meetings.at_table(s, folder, **no_cures))
    runs["travel"] = lambda: travel.check(s, travel.book(), runs.met, folder=folder, **no_cures)
    if places_check is not None and (s.places or s.containers):  # with containers and no places it still says how each container is tended (place.tend)
        places_cures = cures and tried  # as room: a move's own look and a trial take its first pass (no nudge out of a place solved or tried), each such note marked cures not looked for yet
        if not places_cures and "cures" in inspect.signature(places_check).parameters:
            runs["places"] = lambda: places_check(s, cures=False)
            runs.extras["places"] = "no cures"
        else:
            runs["places"] = lambda: places_check(s)
    if blocks_check is not None and s.blocks:
        runs["blocks"] = lambda: blocks_check(s, folder)
    runs["counts"] = lambda: C.check(s, folder)
    return runs


CHECK_IDS = {  # the check ids each in-process check gives, by the start of each: `look --only=` names checks by these
    "making": ("making.laminate", "making.twist", "making.length", "making.count", "making.unknown"),
    "making.send": ("making.send",),
    "room": ("room.",),
    "reach": ("care.",),
    "meetings": ("timber.meet",),
    "travel": ("make.travel",),
    "places": ("place.",),
    "blocks": ("site.blocks", "block."),
    "counts": ("counts.",),
}


def _groups_for(only, kept=None) -> set:
    """The in-process checks a look --only= asks: those whose check ids (as CHECK_IDS starts them, or as their last answer gave them) are named, or that are named themselves."""
    named = {str(x) for x in only}
    out = set()
    for group, starts in CHECK_IDS.items():
        given = [c.get("id") for c in ((kept.store.get(group) or {}).get("out") or [[]])[0] if isinstance(c, dict)] if kept is not None else []
        if group in named or any(n.startswith(st) or st.startswith(n + ".") for n in named for st in starts) or set(given) & named:
            out.add(group)
    return out


CHECKS_KEPT_FILE = "checks.kept.json"  # each in-process check's last answer, by a key made from what it reads: asked again only when that changes
CHECK_READS = {  # what of the structure each in-process check reads (top-level keys of structure.json; "lines" is the timber, when each line is there, and how lines are copied); None: everything.
    # Found by changing each key in turn on a facade of 20 timbers, 20 ties and 11 plants, and widened where the module plainly reads more; kept honest by tests/test_table.py
    "making": ("lines", "meetings", "cables", "ties", "feet", "modules", "phases", "containers", "routes", "living_members", "bonds", "sensors", "site"),
    "making.send": ("lines", "meetings", "cables", "ties", "feet", "modules", "phases", "containers", "routes", "living_members", "bonds", "sensors", "site"),
    "room": ("lines", "meetings", "cables", "ties", "feet", "modules", "phases", "blocks", "places", "beds", "plants", "living_members", "bonds", "sensors", "containers", "routes", "site"),
    "reach": ("lines", "meetings", "cables", "ties", "feet", "modules", "phases", "blocks", "places", "beds", "plants", "living_members", "bonds", "sensors", "containers", "routes", "site"),
    "meetings": ("lines", "meetings", "passes", "modules", "phases", "site"),
    "travel": ("lines", "meetings", "cables", "ties", "feet", "modules", "phases", "containers", "routes", "site"),
    "places": None,
    "blocks": None,
    "counts": ("lines", "phases", "modules", "living_members", "bonds", "plants", "sensors", "feet", "meetings", "cables", "ties"),
}
LINE_KEYS = ("timber", "lines")  # what "lines" stands for in structure.json: the timber file's hash and when each line is there
LEAVABLE_KEYS = frozenset(structure.KINDS) | frozenset(LINE_KEYS)  # the only top-level keys a check's list can leave out of its key; every other (made, with the table's copies; planted_on, name, site, anything new) is in every key


@functools.lru_cache(maxsize=1)
def _sources_key(stamp: tuple) -> str:
    """Every module of bower/ and every book, by its bytes: a builder's edit, or a new figure in a book, asks every check again."""
    import hashlib

    h = hashlib.sha256()
    for path in sorted(Path(__file__).parent.glob("*.py")) + sorted(p for folder in {BOOKS, *(Path(os.environ[v]) for v in (MAKING_BOOK_VARIABLE, CARE_BOOK_VARIABLE, TRAVEL_BOOK_VARIABLE, "BOWER_DETAILS_BOOK_DIR") if os.environ.get(v))} if folder.is_dir() for p in folder.glob("*.json")):
        h.update(str(path.name).encode() + b"\0" + path.read_bytes())
    return h.hexdigest()


def _sources_stamp() -> tuple:
    paths = list(Path(__file__).parent.glob("*.py")) + [p for folder in {BOOKS, *(Path(os.environ[v]) for v in (MAKING_BOOK_VARIABLE, CARE_BOOK_VARIABLE, TRAVEL_BOOK_VARIABLE, "BOWER_DETAILS_BOOK_DIR") if os.environ.get(v))} if folder.is_dir() for p in folder.glob("*.json")]
    return tuple(sorted((str(p), p.stat().st_mtime_ns, p.stat().st_size) for p in paths))


CHECKS_ASKED = collections.Counter()  # (folder, check) -> how many times this process has asked an in-process check there, not kept: what a test counts, never a time


class _Kept:
    """The in-process checks' answers kept beside the notes, each by a key made from what it reads (CHECK_READS), the folder's own name for nothing, every source and book.
    A check is asked again only where its key has changed, or with `fresh`. What a check gives back is kept as JSON, and given back the same whether it was asked now or kept."""

    def __init__(self, folder, fresh: bool = False, line_ids=()):
        self.folder, self.fresh, self.changed, self.line_ids = Path(folder), fresh, False, set(line_ids)
        try:
            self.record = json.loads((self.folder / structure.STRUCTURE_FILE).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.record = None
        try:
            self.store = json.loads((self.folder / CHECKS_KEPT_FILE).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.store = {}
        self.sources = _sources_key(_sources_stamp())
        try:  # the record of tests and joins, by its bytes: a check that reads it (counts) is asked again when it changes; kept in every key as a floor
            import hashlib
            self.records = hashlib.sha256((self.folder / R.RECORD_FILE).read_bytes()).hexdigest()
        except OSError:
            self.records = None
        self.asked, self.kept = [], []

    def key(self, name: str, extra=None) -> str | None:
        import hashlib

        if self.record is None:
            return None
        reads = CHECK_READS.get(name)
        if reads is None:
            parts = {k: v for k, v in self.record.items()}
        else:
            parts = {k: self.record.get(k) for k in reads if k != "lines"}
            if "lines" in reads:
                parts.update({k: self.record.get(k) for k in LINE_KEYS})
            # the floor: a check leaves out only the kinds (and the timber) its list does not name; every other top-level key, known or added tomorrow, is read by every check until proven otherwise
            parts.update({k: v for k, v in self.record.items() if k not in LEAVABLE_KEYS})
        return hashlib.sha256(json.dumps([name, parts, self.sources, self.records, extra], sort_keys=True, default=str).encode()).hexdigest()

    def __call__(self, name: str, run, extra=None):
        key = self.key(name, extra)
        had = self.store.get(name)
        if not self.fresh and key is not None and isinstance(had, dict) and had.get("key") == key:
            self.kept.append(name)
            return had["out"]
        out = json.loads(json.dumps(run(), default=str))
        self.asked.append(name)
        CHECKS_ASKED[(str(self.folder.resolve()), name)] += 1
        if key is not None:
            self.store[name] = {"key": key, "out": out}
            self.changed = True
        return out

    def save(self) -> None:
        if self.changed:
            part = self.folder / (CHECKS_KEPT_FILE + ".part")
            part.write_bytes(json.dumps(self.store, separators=(",", ":")).encode("utf-8"))
            structure._put_in_place(part, self.folder / CHECKS_KEPT_FILE)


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
    """What the checks say of the working copy as it stands: the notes beside it where they are fresh, a new look where they are not.

    This runs every check where the notes are stale (as Blender wants). The command line's
    `said` does not call it: it never runs a check, and prints the notes as they are, saying so
    where they are of an earlier state of the folder."""
    found = N.read(folder)
    return found if N.fresh(folder, found) else look(folder)


STOPS = (  # who must answer what stops a design, in the order they are said; a note's own "waits_on" wins over every rule
    ("designer", "yours, with a move"),
    ("designer_cures_pending", "yours, cures not looked for yet"),  # a check's first pass left its cures to come (meetings.CURES_NOT_YET): never said as having no move
    ("designer_decision", "yours, a decision between two things asked for"),  # the move that cures it would break a want (the note's own "decision"): never one of the tool's gaps
    ("designer_blank", "yours, a blank to fill: a figure only you can give"),  # its move is there but for a figure it leaves for the designer (--diameter=<mm>): never one of the tool's gaps
    ("designer_no_move", "yours, with no move the table can make (the tool's own gaps)"),
    ("growth", "a growth run of the planting"),
    ("library", "the plant library"),
    ("maker", "the fabricator (the book of making figures)"),
    ("engineer", "an engineer"),
    ("site", "the site or the client"),
    ("tool", "the tool's own gaps: what this tool cannot state yet, not a fault of the design"),  # the note's own waits_on "tool": the table's makers must answer it, never the designer
    ("unsorted", "not sorted (nothing says who answers it)"),
    ("costs", "costs for you to accept, or to change the design for"),
    ("accepted", "costs accepted, not counted as open"),
)
STOPS_SHOWN = 5  # items said under a group before the rest are counted (--all lists every one)
NOT_KNOWN = re.compile(r"\b((?:how|what|whether|who)\b[^.;:]*?) (?:is|are) not known")
LIBRARY_FIGURE = re.compile(r"\b(?:mechanics|extension)\.[A-Za-z0-9_.\-]*[A-Za-z0-9_]")
BOOK_FIGURE = re.compile(r"[Tt]he book has no figure for ([^.;:]+)")
BOOK_NAMED = re.compile(r"\(((?:[a-z][a-z0-9_]*\.)+[a-z][a-z0-9_]*)\)")  # a book figure named in brackets, as the maker names one it lacks: "(drill.most_off_square_deg)"


def _leaves(figures) -> dict:
    """A note's figures that are plain numbers, to one level down ("drilled.off_square_deg"): what a folded row gives the range of."""
    out = {}
    for k, v in (figures.items() if isinstance(figures, dict) else ()):
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            out[str(k)] = v
        elif isinstance(v, dict):
            out.update({f"{k}.{k2}": v2 for k2, v2 in v.items() if isinstance(v2, (int, float)) and not isinstance(v2, bool)})
    return out


def _row_of(items: list, everything: bool = False) -> list:
    """Open things as a person meets them: those of one check, kind and short name are one row (a list), each other one alone. With `everything`, every one alone."""
    rows = []
    for x in items:
        same = None if everything or not x.get("short") else next((r for r in rows if isinstance(r, list) and r[0]["short"] == x["short"] and r[0]["check"] == x["check"] and r[0].get("kind") == x.get("kind")), None)
        if same is not None:
            same.append(x)
        else:
            rows.append([x] if x.get("short") and not everything else x)
    return [r[0] if isinstance(r, list) and len(r) == 1 else r for r in rows]


UNIT_WORDS = {"deg": "degrees", "mm": "mm", "m": "m", "kg": "kg"}


def _range_words(r: list) -> str:
    """The figures a folded row's notes all have and differ in, as ranges ("7 to 62 degrees off square"): at most two."""
    def named(x, k):  # a figure's plain name and unit as its check gives them (figures_said), else None: a figure its check has not named is never printed in a row
        d = (x.get("said") or {}).get(k)
        return (d.get("words"), d.get("unit")) if isinstance(d, dict) and isinstance(d.get("words"), str) and d["words"].strip() else None
    keys = [k for k in (r[0].get("said") or {}) if named(r[0], k) and all(k in (x.get("figures") or {}) and named(x, k) == named(r[0], k) for x in r)]
    said = []
    for k in keys[:2]:
        words, unit = named(r[0], k)
        lo, hi = min(x["figures"][k] for x in r), max(x["figures"][k] for x in r)
        show = (lambda v: f"{v * 100:.0f}%") if unit == "share" else (lambda v: f"{v:.3g}")
        tail = "" if unit in ("share", None, "") else f" {unit}"
        said.append(f"{words}: {show(lo)}{tail}" if show(lo) == show(hi) else f"{words}: {show(lo)} to {show(hi)}{tail}")
    return "; ".join(said)


def _first_sentence(text: str) -> str:
    text = " ".join(str(text).split())
    cut = re.search(r"(?<=[.?!])\s(?=[A-Z])", text)
    return text[:cut.start()] if cut else text


def _takeable(command) -> bool:
    return isinstance(command, str) and bool(command.strip()) and "<" not in command


WANT_FROM = re.compile(r"\(([a-z]+(?:\.[a-z_]+)+)\)\W*$")  # the check a want's figure is read from, as its note ends: "... (plants.cover)."
BY_WORDS = None  # while stops() sorts, a list:: each fact learnt from a note's words where its check gave no field ({"check", "kind", "learnt"}), so each fallback can be driven to nothing; None otherwise


def _by_words(note: dict, learnt: str) -> None:
    """Count one fact learnt from a note's words, not from a field its check gives (stops() gathers them as "by_words"; look --stops --how-sorted prints them for the tool's makers)."""
    if BY_WORDS is not None:
        BY_WORDS.append((str(note.get("check")), str(note.get("kind") or note.get("short") or ""), learnt))


def _waits_for_check(note: dict) -> str | None:
    """The check a want's note waits for: its "waits_for_check" (wants gives it; its words are never read for it)."""
    return note["waits_for_check"] if isinstance(note.get("waits_for_check"), str) else None


def _want_from(note: dict) -> str | None:
    """The check that feeds a want's note: its figures' `from`, or (counted) the check named at the end of its words."""
    figures = note.get("figures") if isinstance(note.get("figures"), dict) else {}
    if isinstance(figures.get("from"), str):
        return figures["from"]
    found = WANT_FROM.search(str(note.get("text", "")))
    if found:
        _by_words(note, "want_from")
    return found.group(1) if found else None


def _want_waits_on(note: dict, notes: list) -> str | None:
    """Who a want waits on, where its note does not say: whoever the notes of the check that feeds it wait on (their own `waits_on`, else the rules), the most of them, nearest the thing the want is of where any are."""
    source = _want_from(note)
    if not source:
        return None
    of = ((note.get("figures") or {}).get("want") or {}).get("of") if isinstance(note.get("figures"), dict) else None
    theirs = [n for n in notes if n.get("check") == source and n is not note]
    near = [n for n in theirs if of is not None and of in (n.get("about") or [])] or theirs
    votes = [n["waits_on"] for n in near if n.get("waits_on") in ("designer", "growth", "library", "maker", "engineer", "site")]
    votes = votes or [g for n in near if n.get("says") in ("no", "unknown") for g in [_waits_on(n, [])] if g != "unsorted"]
    if not votes:
        return None
    order = [key for key, _ in STOPS]
    best = max(set(votes), key=lambda g: (votes.count(g), -order.index("designer_no_move" if g == "designer" else g)))
    return "designer_no_move" if best == "designer" else best


def _waits_on(note: dict, offered: list, notes: list | None = None) -> str:
    """Who must answer one open note, by its own `waits_on` or else by the rules (bower-blender/README.md, "What stops it"). `notes` are all the notes it stands among: a want with no `waits_on` goes where the check that feeds it goes."""
    said = note.get("waits_on")
    if said == "tool":  # what the tool cannot state yet: its makers' gap, never the designer's fault, unless it carries a move the table can make
        return "designer" if offered else "tool"
    if said in ("designer", "growth", "library", "maker", "engineer", "site"):
        return "designer" if said == "designer" and offered else "designer_no_move" if said == "designer" else said
    check, text = str(note.get("check", "")), str(note.get("text", ""))
    commands = [m.get("command") for m in note.get("moves") or [] if isinstance(m, dict)]
    if any(_takeable(c) and c.split()[3:4] == ["grow"] for c in commands):
        return "growth"
    if check.startswith("grown.") and "no grown run" in text.lower():
        _by_words(note, "waits_on:growth")
        return "growth"
    if offered:
        return "designer"
    if any(isinstance(m, dict) and m.get("refused_command") for m in note.get("moves") or []):  # an offer the table would refuse: a gap of the tool's own
        return "designer_no_move"
    if check == WANTS_CHECK and notes is not None:
        fed = _want_waits_on(note, notes)
        if fed:
            return fed
    if check.startswith(("plants.", "living.", "bond.", "gives.")) and "a test would" in text.lower():
        _by_words(note, "waits_on:engineer")
        return "engineer"
    if check.startswith(("plants.", "living.", "bond.", "gives.")) and note.get("missing"):
        return "library"
    if check.startswith(("plants.", "living.", "bond.", "gives.")) and (LIBRARY_FIGURE.search(text + json.dumps(note.get("figures") or {})) or any(w in text.lower() for w in ("library", " not known", "nothing is known", "nothing measured"))):
        _by_words(note, "waits_on:library")
        return "library"
    if check.startswith(("making.", "make.")) and isinstance(note.get("missing"), list) and note["missing"]:  # what the book lacks, by its field
        return "maker"
    if check.startswith(("making.", "make.")) and ("book has no figure" in text.lower() or "no book of making figures" in text.lower()):
        _by_words(note, "waits_on:maker")
        return "maker"
    if check.startswith("standing."):
        return "engineer"
    if check.startswith(("place.", "block.", "site.", "counts.")) and any(w in text.lower() for w in ("not given", "does not hold", "no planting date", "is not there")):
        _by_words(note, "waits_on:site")
        return "site"
    if any(isinstance(m, dict) and m.get("words") and not _takeable(m.get("command")) for m in note.get("moves") or []):
        return "designer_no_move"
    return "unsorted"


def _key_dict(n: dict) -> dict:
    """Which note a note is (`note_key`), as the structure keeps it beside a cost accepted."""
    check, about, phase, kind = note_key(n)
    return {"check": check, **({"group": about[1]} if isinstance(n.get("group"), str) and n.get("group") else {"about": list(about)}), "phase": phase, "kind": kind}


def _key_of(d: dict) -> tuple:
    """A kept note identity (`_key_dict`) as `note_key` gives it."""
    return (d.get("check"), ("group", d["group"]) if d.get("group") else tuple(sorted(str(a) for a in d.get("about") or [])), d.get("phase"), d.get("kind"))


def accepted_of(folder) -> list:
    """The costs said yes to in a working folder (ACCEPTED_FILE), [] where none have been."""
    try:
        out = json.loads((Path(folder) / ACCEPTED_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [a for a in out if isinstance(a, dict) and isinstance(a.get("note"), dict)] if isinstance(out, list) else []


def _put_accepted(folder, now: list, entry: dict) -> list:
    """Write the costs said yes to, and journal it (fields.accepted, was and now) so that back takes it back. The structure's two files are not touched, so its state is as it was."""
    was = accepted_of(folder)
    part = Path(folder) / (ACCEPTED_FILE + ".part")
    part.write_bytes((json.dumps(now, indent=1) + "\n").encode("utf-8"))
    structure._put_in_place(part, Path(folder) / ACCEPTED_FILE)
    entry = {**entry, "words": str(entry.get("words", "")).rstrip(".")}  # its own full stop is put on when it is said
    with open(Path(folder) / JOURNAL_FILE, "a", encoding="utf-8", newline="\n") as journal_file:
        journal_file.write(json.dumps({**entry, "fields": {"accepted": {"was": was, "now": now}}}, separators=(",", ":")) + "\n")
    _accepted_again(folder)
    return ["accepted"]


def _accepted_again(folder) -> None:
    """After a yes, or a yes taken back: the notes beside the folder marked again with the costs accepted, no check run, so the folder is ready for the next accept or take. Each open cost keeps its
    number (the numbers the last answer printed still take); one now accepted gives its number up, and one open again is numbered after the rest. Notes of another state are left as they are."""
    try:
        found = N.read(folder)
    except ValueError:
        return
    if found is None or not N.fresh(folder, found):
        return
    for n in found["notes"]:
        n.pop("accepted", None)
        n.pop("accepted_lapsed", None)
    found["accepted"] = _accepted_marks(accepted_of(folder), found["notes"])
    if not found.get("unnumbered"):
        k = max([n.get("accept_n") or 0 for n in found["notes"]] + [0])
        for n in found["notes"]:
            if n.get("accepted"):
                n.pop("accept_n", None)
            elif n.get("says") == "costs" and not n.get("measure") and not n.get("accept_n"):
                k += 1
                n["accept_n"] = k
    part = Path(folder) / (N.NOTES_FILE + ".part")
    part.write_bytes((json.dumps(found, indent=1) + "\n").encode("utf-8"))
    structure._put_in_place(part, Path(folder) / N.NOTES_FILE)


def _natural(name) -> list:
    """A name's sort key with its runs of digits as numbers: TY2 before TY10."""
    return [(0, int(p), "") if p.isdigit() else (1, 0, p) for p in re.split(r"(\d+)", str(name)) if p]


def _names_said(names: list, most: int = 2) -> str:
    """Names in words: "A", "A and B", or the first `most` and "and N more"; never "and 1 more": where one is left over, it is named ("A, B and C")."""
    names = list(names)
    if len(names) <= most + 1:
        return " and ".join(names) if len(names) <= 2 else ", ".join(names[:-1]) + " and " + names[-1]
    return ", ".join(names[:most]) + f" and {len(names) - most} more"


ACCEPTED_BY_WORDS = collections.Counter()  # by check: each yes whose lapse was told from its note's first sentence, because the note names no figure (figures_said); what a test drives to nothing


def _said_figures(n: dict) -> dict:
    """The figures a note's check names (figures_said) that it gives as plain numbers: {key: {"value", "words", "unit"}}. A cost accepted keeps these values, and lapses when one moves."""
    said = n.get("figures_said") if isinstance(n.get("figures_said"), dict) else {}
    leaves = _leaves(n.get("figures"))
    return {k: {"value": leaves[k], "words": str(d.get("words") or k), "unit": d.get("unit")} for k, d in said.items() if isinstance(d, dict) and k in leaves}


def _figure_said(v, unit) -> str:
    """One named figure as a person reads it: a share as a percent, else to three places with its unit."""
    if not isinstance(v, (int, float)) or isinstance(v, bool):
        return str(v)
    return f"{v * 100:.0f}%" if unit == "share" else f"{v:.3g}" + ("" if unit in (None, "") else f" {UNIT_WORDS.get(unit, unit)}")


def _accepted_marks(given: list, notes: list) -> list:
    """Mark each cost the structure says was accepted: `accepted` ({"k", "by", "why"}) where it still says costs with the figures it had, or `accepted_lapsed` (in words, asking again) where its
    figures or its word changed. Gives back the accepted list, each with its place (k, from 1) and whether it holds, lapsed, or is gone (its note no longer there: it lapses, and nothing is said)."""
    by_key = {}
    for n in notes:
        by_key.setdefault(note_key(n), n)
    out = []
    for k, a in enumerate(given if isinstance(given, list) else [], 1):
        if not isinstance(a, dict) or not isinstance(a.get("note"), dict):
            continue
        n = by_key.get(_key_of(a["note"]))
        state = "gone" if n is None else "held"
        if n is None:  # one cost about several things, now told as one note for each (its check's notes are one per thing): the yes is asked again, saying so, not as if the design had changed
            was_key = _key_of(a["note"])
            whole = {str(x) for x in a["note"].get("about") or []}
            split = [m for m in notes if m.get("says") == "costs" and note_key(m)[0] == was_key[0] and note_key(m)[3] == was_key[3] and m.get("about") and {str(x) for x in m["about"]} < whole]
            if split:
                state = "split"
                names = _names_said(sorted(whole, key=_natural))
                for m in split:
                    m["accepted_lapsed"] = f"Accepted as one cost for {names}; that cost is now told as one for each of them, so the yes is asked again: accept them again (their numbers are on this row)."
        if n is not None:
            now = _first_sentence(str(n.get("text", "")))
            said_now = _said_figures(n)
            by_value = isinstance(a.get("said"), dict) and bool(a["said"]) and bool(said_now)  # the figures its check names (figures_said), compared by value; never its words
            moved = [(k, a["said"][k], said_now[k]) for k in a["said"] if k in said_now and _figure_said(a["said"][k], said_now[k]["unit"]) != _figure_said(said_now[k]["value"], said_now[k]["unit"])] if by_value else []
            if by_value and set(a["said"]) != set(said_now):  # a figure named then is gone, or one is named now that was not: asked again
                moved = moved or [(k, a["said"].get(k), said_now.get(k)) for k in set(a["said"]) ^ set(said_now)][:1]
            if n.get("says") != "costs":
                state = "lapsed"
                n["accepted_lapsed"] = f"Accepted as a cost; it says {n.get('says')} now, and a {n.get('says')} is not accepted: it is cured, or answered."
            elif by_value and moved:
                state = "lapsed"
                parts = [f"{d['words']}: accepted at {_figure_said(was, d['unit'])}; it is {_figure_said(d['value'], d['unit'])} now" for _, was, d in moved[:2] if isinstance(d, dict) and was is not None]
                n["accepted_lapsed"] = (("; ".join(parts) if parts else f"Accepted when it said: {str(a.get('words') or '').rstrip('.')}") + ": accept again?")
                n["accepted_lapsed"] = n["accepted_lapsed"][:1].upper() + n["accepted_lapsed"][1:]
            elif not by_value and (ACCEPTED_BY_WORDS.update([str(n.get("check"))]) or _FIGURE.findall(now) != list(a.get("figures") or [])):
                # a note whose check names no figure (no figures_said), or a yes kept before figures were kept by name: its first sentence's figures are compared, and counted (ACCEPTED_BY_WORDS)
                state = "lapsed"
                pairs = [(x, y) for x, y in zip(a.get("figures") or [], _FIGURE.findall(now)) if x != y]
                said = "; ".join(f"accepted at {x}; it is {y} now" for x, y in pairs[:2]) if pairs and len(a.get("figures") or []) == len(_FIGURE.findall(now)) else f"accepted when it said: {str(a.get('words') or '').rstrip('.')}"
                n["accepted_lapsed"] = f"{said[:1].upper() + said[1:]}: accept again?"
            else:
                n["accepted"] = {"k": k, "by": a.get("by"), **({"why": a["why"]} if a.get("why") else {})}
        out.append({"k": k, "state": state, **a})
    return out


def _cost_note(folder, n=None, note: str | None = None) -> tuple[dict, dict]:
    """The note a cost to accept is, by its number in the last numbered look or by `--note=<check>:<kind>:<about,..>[:<year>]`, with the notes it is among. Refused in words where it is not a cost."""
    found = N.read(folder)
    fresh = found is not None and N.fresh(folder, found)
    if n is not None:
        if not fresh or found.get("unnumbered"):
            raise TableError("the folder has changed since the look whose numbers these are, so they may no longer be what was numbered: look again, and accept a number from that")
        theirs = [x for x in found["notes"] if x.get("accept_n") == int(n)]
        if not theirs:
            k = max([x.get("accept_n") or 0 for x in found["notes"]] + [0])
            raise TableError(f"no cost is numbered {n}: " + (f"the costs to accept are numbered 1 to {k} (look --stops lists them)" if k else "no cost is open to accept"))
        return theirs[0], found
    parts = str(note or "").split(":")
    if len(parts) not in (3, 4) or not all(parts[:3]):
        raise TableError("a note is named as <check>:<kind>:<what it is about, by commas>[:<year>], as look --json gives its check, kind and about")
    if not fresh:
        found = look(folder, ask=False, numbered=True, judge="kept")  # the folder is left numbered, ready for the next move
    kind = re.sub(r"^_+|_+$", "", re.sub(r"[^a-z0-9]+", "_", parts[1].lower()))
    about = [a for a in parts[2].split(",") if a]
    year = parts[3] if len(parts) == 4 else None
    want = {(parts[0], tuple(sorted(about)), year, kind), (parts[0], ("group", parts[2]), year, kind)}
    theirs = [x for x in found["notes"] if note_key(x) in want]
    if not theirs:  # named as it is printed ("[costs] facade: ... [make.travel]"): the word it says for its kind, what it is about as printed
        said = {"costs": "costs", "cost": "costs", "no": "no", "unknown": "unknown", "unknowns": "unknown"}.get(kind)
        theirs = [x for x in found["notes"] if x.get("check") == parts[0] and (year is None or x.get("phase") == year) and (set(about) == set(x.get("about") or []) or x.get("group") == parts[2])
                  and (said is None and note_key(x)[3] == kind or x.get("says") == said)]
        if len(theirs) > 1:
            raise TableError(f"{len(theirs)} notes of {parts[0]} about {', '.join(about)} say {said or kind}: name one by its own kind: " + "; ".join(f"--note={note_form(x)}" for x in theirs[:6]))
    if not theirs:
        near = [note_form(x) for x in found["notes"] if x.get("check") == parts[0] and set(about) & set(x.get("about") or [])]
        raise TableError(f"no note of {parts[0]} of the kind {kind!r} about {', '.join(about)}" + (f" in {year}" if year else "") + " is said of the structure as it stands"
                         + (f": of {parts[0]} about {', '.join(about)} there are " + "; ".join(f"--note={f}" for f in near[:6]) if near else ""))
    return theirs[0], found


def note_form(x: dict) -> str:
    """How a note is named to accept or unaccept it: <check>:<kind>:<about,..>[:<year>]."""
    return f"{x.get('check')}:{note_key(x)[3]}:{','.join(x.get('about') or []) or x.get('group', '')}" + (f":{x['phase']}" if x.get("phase") else "")


@_locked
def accept(folder, n=None, note: str | None = None, why: str | None = None, by: str = "agent") -> list:
    """Say yes to costs: one number, or several (a list) as ONE change, one row in the journal and one back. Where any of them cannot be accepted, none is, and the refusal names which."""
    numbers = list(n) if isinstance(n, (list, tuple)) else [n]
    if len(numbers) > 1 and note is None:
        given, said, refused = accepted_of(folder), [], []
        for one in dict.fromkeys(numbers):
            try:
                given, words, names = _accepted_with(folder, given, one, None, None, by)  # why is said once, for them all
            except TableError as error:
                refused.append(f"{one}: {error}")
                continue
            said.append(words)
        if refused:
            raise TableError(f"none was accepted, as {'one' if len(refused) == 1 else len(refused)} of them cannot be: " + "; ".join(refused))
        for a in given[-len(said):]:
            if why:
                a["why"] = why
        why_said = f" Why: {why.rstrip('.')}." if why else ""
        return _put_accepted(folder, given, {"by": by, "did": "accept", "thing": f"{len(said)} costs", "words": f"accepted {len(said)} costs as one change.{why_said}" + "".join(f"\n  ({k}) {w.removeprefix('accepted the cost of ')}" for k, w in enumerate(said, 1))})  # one line each, in the note's own first sentence
    given, words, names = _accepted_with(folder, accepted_of(folder), numbers[0], note, why, by)
    return _put_accepted(folder, given, {"by": by, "did": "accept", "thing": names, "words": words})


def _accepted_with(folder, given: list, n, note, why, by) -> tuple:
    """The costs said yes to with one more (by number or by note), the words said of it and what it is about. Refused in words where it is not a cost.
    Say yes to a cost: the note, by its number (`look --stops` gives it) or by `note`, is kept as accepted beside the structure (ACCEPTED_FILE), with its words and figures as they are now, who said so and why.
    It is then printed under its own heading and not counted as open; it lapses when its note is gone, or when its figures or its word change, and the look then asks again. Only a cost is
    accepted: a no is cured or the design changed, and an unknown waits on whoever can answer it, and each is refused in words."""
    x, found = _cost_note(folder, n, note)
    names = ", ".join((x.get("about") or [])[:3]) or "the structure"
    if x.get("says") == "no":
        raise TableError(f"{names} ({x.get('check')}) says no, not costs: a no is not accepted. It is cured, by a move offered or by changing the design")
    if x.get("says") == "unknown":
        raise TableError(f"{names} ({x.get('check')}) is unknown, not a cost: nothing yet says what it costs, so there is nothing to accept. It waits on whoever can answer it")
    if x.get("says") != "costs" or x.get("measure"):
        raise TableError(f"{names} ({x.get('check')}) says {x.get('says')}, not costs: only a cost is accepted")
    words = _first_sentence(str(x.get("text", "")))
    key = _key_dict(x)
    present = {note_key(m) for m in found["notes"]}
    kept = [a for a in given if _key_of(a["note"]) != _key_of(key) and _key_of(a["note"]) in present]  # one entry a note; those whose notes are gone lapse here
    named = {k: d["value"] for k, d in _said_figures(x).items()}  # the figures its check names, by value: what its lapse is told by
    entry = {"note": key, "says": "costs", "words": words, "figures": _FIGURE.findall(words), **({"said": named} if named else {}), "by": by, **({"why": why} if why else {})}
    gone = len(given) - len(kept) - (1 if any(_key_of(a["note"]) == _key_of(key) for a in given) else 0)
    short = x.get("short") if isinstance(x.get("short"), str) and x.get("short").strip() else None
    said = (f"accepted the cost of {names}" + (f" ({short})" if short else "") + f": {words}" + (f" Why: {why.rstrip('.')}." if why else "")
            + f" To take the yes back: python -m bower.table unaccept {folder} {len(kept) + 1}.")  # the thing and the note's own short words, its first sentence, then the way back by number; the --note= form is the usage text's + (f" {gone} accepted before, whose notes are gone, lapsed." if gone > 0 else "")
    return kept + [entry], said, names


@_locked
def unaccept(folder, k=None, note: str | None = None, by: str = "agent") -> list:
    """Take back a yes to a cost: by its place among the costs accepted (`look --stops` gives it) or by `note`. The cost is open again."""
    listed = accepted_of(folder)
    if not listed:
        raise TableError("no cost has been accepted here")
    if k is not None:
        if not (1 <= int(k) <= len(listed)):
            raise TableError(f"no cost accepted is numbered {k}: they are numbered 1 to {len(listed)}")
        gone = listed[int(k) - 1]
    else:
        x, _ = _cost_note(folder, None, note)
        gone = next((a for a in listed if _key_of(a["note"]) == note_key(x)), None)
        if gone is None:
            raise TableError(f"{', '.join((x.get('about') or [])[:3]) or 'that note'} ({x.get('check')}) has not been accepted")
    names = ", ".join((gone["note"].get("about") or [gone["note"].get("group", "")])[:3]) or "the structure"
    return _put_accepted(folder, [a for a in listed if a is not gone], {"by": by, "did": "unaccept", "thing": names, "words": f"took back the yes to the cost of {names} ({gone['note'].get('check')}): it is open again"})


def stops(found: dict) -> dict:
    """What `_stops` gives, and "by_words": each fact the sorting learnt from a note's words where its check gave no field, counted by check, kind and fact
    ([{"check", "kind", "learnt", "n"}], never printed to a designer: `how_sorted_words` prints it for the tool's makers)."""
    global BY_WORDS
    was, BY_WORDS = BY_WORDS, []
    try:
        out = _stops(found)
    finally:
        learnt, BY_WORDS = BY_WORDS, was
    tally = {}
    for k in learnt:
        tally[k] = tally.get(k, 0) + 1
    out["by_words"] = [{"check": c, "kind": kind, "learnt": what, "n": k} for (c, kind, what), k in sorted(tally.items())]
    return out


def how_sorted_words(found: dict) -> str:
    """For the tool's makers, not a designer (look --stops --how-sorted): each fact the sorting of what is open learnt from a note's words, not from a field its check gives, one row a check and fact."""
    rows = {}
    for x in stops(found)["by_words"]:
        rows[(x["check"], x["learnt"])] = rows.get((x["check"], x["learnt"]), 0) + x["n"]
    if not rows:
        return "Every fact the sorting used came from a field its check gives: nothing was read off words."
    return "\n".join(["Facts read off a note's words, where its check gives no field (count, check, fact):"] + [f"  {k:4d}  {c}  {what}" for (c, what), k in sorted(rows.items(), key=lambda kv: (-kv[1], kv[0]))])


def _stops(found: dict) -> dict:
    """Everything open (each no and unknown, every want not held) under who must answer it: {group: [{"n": offer numbers, "about", "check", "says", "text", "missing": [figures]}]}, in STOPS' order;
    and under "unanswered" each voice that has not answered for the state as it stands ({"voice", "how": waiting, changed or failed, "left_out": its open notes from before, "checks", "wants": the wants left out with it}), its own note and the wants that rest on it sorted nowhere."""
    notes = found.get("notes") or []
    numbers = {}
    for o in found.get("offers") or []:
        if o.get("n"):
            for i in o.get("notes") or [o.get("note")]:
                if isinstance(i, int):
                    numbers.setdefault(i, []).append(o["n"])
    out = {key: [] for key, _ in STOPS}
    unanswered = {}  # a voice that has not answered for this state: its notes from before are left out, and so is each want that rests on one of its checks
    for n in notes:
        if str(n.get("check", "")).startswith("voice.") and n.get("says") == "unknown":
            v = n.get("voice") or str(n["check"])[len("voice."):]
            how = n.get("unanswered") or ("waiting" if "still working" in str(n.get("text", "")) else "changed" if "has changed since" in str(n.get("text", "")) else "failed" if " failed" in str(n.get("text", "")) else "waiting")
            if not n.get("unanswered"):
                _by_words(n, "unanswered")
            unanswered[v] = {"voice": v, "how": how, "left_out": n.get("left_out"), "checks": list(n.get("left_out_checks") or []), "wants": []}
    out["unanswered"] = list(unanswered.values())

    def voice_of(check):
        return next((v for v, u in unanswered.items() if check in u["checks"] or (not u["checks"] and str(check).split(".")[0] == v.split(".")[0])), None)

    out["echoes"] = []  # notes that repeat a fact another check owns, where the owner's note of the same thing is there: not counted
    owned = {(m.get("check"), a) for m in notes if m.get("says") in ("no", "unknown") for a in m.get("about") or []}
    for i, n in enumerate(notes):
        if n.get("says") == "costs" and not n.get("measure") and not str(n.get("check", "")).startswith("voice."):  # a cost waits on the designer's yes, or on a change
            item = {"n": numbers.get(i, []), "about": list(n.get("about") or []), "check": n.get("check"), "says": "costs", "text": n.get("text", ""), "short": n.get("short") if isinstance(n.get("short"), str) and n.get("short").strip() else None}
            if n.get("accepted"):
                out["accepted"].append({**item, "k": n["accepted"].get("k"), "by": n["accepted"].get("by"), "why": n["accepted"].get("why")})
            else:
                out["costs"].append({**item, "accept": n.get("accept_n"), **({"lapsed": n["accepted_lapsed"]} if n.get("accepted_lapsed") else {})})
            continue
        if n.get("says") not in ("no", "unknown") or n.get("check") == SOUND and n.get("says") != "no":
            continue
        if str(n.get("check", "")).startswith("voice.") and (n.get("voice") or str(n["check"])[len("voice."):]) in unanswered:
            continue
        if isinstance(n.get("echo_of"), str) and n.get("about") and any((n["echo_of"], a) in owned for a in n["about"]):
            out["echoes"].append({"about": list(n["about"]), "check": n.get("check"), "echo_of": n["echo_of"]})
            continue
        if n.get("check") == WANTS_CHECK and not n.get("waits_on") and not numbers.get(i):
            source = _want_from(n)
            waiting = _waits_for_check(n)
            v = (voice_of(source) if source and not any(m.get("check") == source for m in notes) else None) or (waiting if waiting in unanswered else None) or (voice_of(waiting) if waiting else None)
            if v:
                unanswered[v]["wants"].append(next(iter(n.get("about") or []), "a want"))
                continue
        group = _waits_on(n, numbers.get(i, []) or [m["command"] for m in n.get("moves") or [] if isinstance(m, dict) and _takeable(m.get("command"))], notes)  # a note that carries a move the table can make is never filed as having none, numbered or not
        if group in ("designer_no_move", "unsorted") and _cures_pending(n):  # its check has not looked for its cures yet: not a gap of the tool's
            group = "designer_cures_pending"
        blanks = [m["command"] for m in n.get("moves") or [] if isinstance(m, dict) and isinstance(m.get("command"), str) and "<" in m["command"] and not m.get("refused_command")]
        if group in ("designer_no_move", "unsorted") and blanks:  # a move whose one blank is a figure only the designer can give: theirs to fill, not a gap of the tool's
            group = "designer_blank"
        if isinstance(n.get("decision"), dict) and group not in ("growth", "library", "maker", "engineer", "site"):  # its cure would break a want: a choice between two things asked for, read off the field
            group = "designer_decision"
        item = {"n": numbers.get(i, []), "about": list(n.get("about") or []), "check": n.get("check"), "says": n.get("says"), "text": n.get("text", ""), "short": n.get("short") if isinstance(n.get("short"), str) and n.get("short").strip() else None,
                "kind": n.get("kind"), "figures": _leaves(n.get("figures")), "said": n.get("figures_said") if isinstance(n.get("figures_said"), dict) else {}}
        if group == "designer_blank":
            item["blanks"] = blanks  # the move with its blank, to fill in and type
        if group == "designer_decision":
            item["decision"] = n["decision"]
        if group == "library":
            missing = n.get("missing")
            figures = [m if isinstance(m, str) else str(m.get("figure") or m.get("id") or m) for m in (missing if isinstance(missing, list) else [missing] if missing else [])]
            if not figures and not isinstance(missing, list):  # no "missing" field: read off its words, counted
                figures = list(dict.fromkeys(LIBRARY_FIGURE.findall(item["text"] + json.dumps(n.get("figures") or {}))))
                _by_words(n, "missing")
            taxon = (n.get("figures") or {}).get("taxon") if isinstance(n.get("figures"), dict) else None
            said = NOT_KNOWN.findall(item["text"])
            item["missing"] = figures or [re.sub(r"\b\d+(?:\.\d+)? mm ", "", f) + (f" ({taxon})" if taxon else "") for f in said[:1]] or [_first_sentence(item["text"]) + (f" ({taxon})" if taxon else "")]
        if group == "maker":  # the figures the book lacks, by name: said once for every note that waits on them; none named, the notes fold by their kind (stops_words)
            given = n.get("missing")
            if isinstance(given, list) and given:
                item["missing"] = [m if isinstance(m, str) else str(m.get("figure") or m.get("id") or m) for m in given]
            else:  # no "missing" field: read off its words, counted
                item["missing"] = list(dict.fromkeys([m.strip() for m in BOOK_FIGURE.findall(item["text"])] + BOOK_NAMED.findall(item["text"])))
                if item["missing"]:
                    _by_words(n, "missing")
        out[group].append(item)
    open_ns = {n for key, items in out.items() if isinstance(items, list) for x in items if isinstance(x, dict) for n in (x.get("n") or ())}
    out["also_offered"] = []  # offers on notes not open (a measure, a fine): never counted as open; each its number, what it acts on, what it does and one line of why
    for o in found.get("offers") or []:
        if o.get("n") and o["n"] not in open_ns:
            note = notes[o["note"]] if isinstance(o.get("note"), int) and o["note"] < len(notes) else {}
            out["also_offered"].append({"n": [o["n"]], "about": list(o.get("about") or []), "check": o.get("check"), "says": note.get("says"), "text": _first_sentence(note.get("text", "")) if note else "",
                                        "words": _first_sentence(o.get("words", "")), "short": None})
    out["offers_unjudged"] = [o["n"] for o in found.get("offers") or [] if o.get("n") and o.get("unjudged")]  # numbers not yet tried against the other checks
    out["offers_tried_before"] = [o["n"] for o in found.get("offers") or [] if o.get("n") and o.get("tried_before") and not o.get("unjudged")]  # tried before the last change elsewhere: being tried again
    return out


def _cures_pending(n: dict) -> bool:
    """Whether a note's check left its cures to come (its first pass, as meetings and room mark it): not that none exists."""
    return isinstance(n, dict) and n.get(meetings.CURES_KEY) == meetings.CURES_NOT_YET


def _cures_pending_words(folder, found: dict) -> str:
    """What is said after the heading of the notes whose cures are not looked for yet: that they are being looked for now (a process apart is at it), or the command that looks."""
    if folder is None:
        return ""
    if found.get("of") and _judging(folder, found["of"]):
        return f"being looked for now (python -m bower.table said {folder} --stops shows them once found)"
    return f"python -m bower.table look {folder} looks for them"


def _offer_named(o: dict | None) -> str:
    """What an offer acts on, as a lead for its line ("B2: "), where its own first words do not name it already."""
    if not o or not o.get("about"):
        return ""
    head = re.split(r"(?<=[.:])\s", o.get("words", ""), 1)[0]
    return "" if any(a in head for a in o["about"]) else ", ".join(o["about"][:3]) + (" ..." if len(o["about"]) > 3 else "") + ": "


def _offers_not_shown(found: dict, groups: dict, printed: set, unjudged: set = frozenset(), everything: bool = False) -> list:
    """The offers `look --stops` has not printed above: those on open notes left out of a short list, and those that hang on notes not open (a measure, a fine). Each with its number, what it acts on, what it does, and one line of why."""
    offers = [o for o in found.get("offers") or [] if o.get("n") and o["n"] not in printed]
    if not offers:
        return []
    notes = found.get("notes") or []
    open_ns = {n for key, items in groups.items() if key not in ("accepted", "also_offered") and isinstance(items, list) for x in items if isinstance(x, dict) for n in (x.get("n") or ())}
    def line(o):
        note = notes[o["note"]] if isinstance(o.get("note"), int) and o["note"] < len(notes) else {}
        why = _first_sentence(note.get("text", "")) if note else ""
        return f"  [{o['n']}]{UNJUDGED_SAID if o['n'] in unjudged else _offer_mark(o)} {_offer_named(o) or (', '.join(o.get('about', [])[:3]) + ': ' if o.get('about') else '')}{_first_sentence(o.get('words', ''))}" + (f"  Why: {why}" if why else "") + f"  [{o.get('check')}]"
    out = []
    hidden = [o for o in offers if o["n"] in open_ns]
    quiet = [o for o in offers if o["n"] not in open_ns]
    if hidden:
        out.append(f"Also offered, on open things not listed above ({len(hidden)}; --all lists the things):")
        out += [line(o) for o in hidden]
    if quiet:  # one row a thing: its moves by number, why once; each move's own words under it with everything
        out.append(f"Also offered, where nothing is open ({len(quiet)}):")
        by_thing = {}
        for o in quiet:
            by_thing.setdefault(next(iter(o.get("about") or []), ""), []).append(o)
        for thing, theirs in by_thing.items():
            if len(theirs) == 1:
                out.append(line(theirs[0]))
                continue
            note = notes[theirs[0]["note"]] if isinstance(theirs[0].get("note"), int) and theirs[0]["note"] < len(notes) else {}
            why = _first_sentence(note.get("text", "")) if note else ""
            out.append(f"  {thing or 'the structure'}: {len(theirs)} moves, numbered {_spans(sorted(o['n'] for o in theirs))}" + (f": {why}" if why else "") + f"  [{theirs[0].get('check')}]"
                       + ("" if everything else " (--all says each)"))
            if everything:
                out += [f"    could [{o['n']}]{UNJUDGED_SAID if o['n'] in unjudged else _offer_mark(o)}: {_first_sentence(o.get('words', ''))}" for o in theirs]
    return out


SEEN_FILE = "stops.seen.json"  # what the last look printed of whose each open thing is: what the next look's "Since the last look" line is set against. Never read by a check
OTHERS_SAID = {"growth": "a growth run", "library": "the plant library", "maker": "the fabricator", "engineer": "an engineer", "site": "the site or client", "tool": "the tool's makers", "unsorted": "nobody yet (not sorted)"}


def _item_key(x: dict) -> str:
    return f"{x.get('check')}|{','.join(sorted(str(a) for a in x.get('about') or []))}"


def _seen_all(folder) -> dict:
    try:
        got = json.loads((Path(folder) / SEEN_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return {}
    return got if isinstance(got, dict) and "whose" not in got else {}


def seen_of(folder, key: str = "table") -> dict | None:
    """What the last look of this folder by `key` (who is looking: "table" for the command line, "page" for the page) printed of whose each open thing is (SEEN_FILE), or None. Each looker's is kept apart, so "since the last look" means since its own."""
    got = _seen_all(folder).get(key)
    return got if isinstance(got, dict) else None


def remember_seen(folder, said: dict, key: str = "table") -> None:
    """Keep what this look by `key` printed of whose each thing is, beside the other lookers', for its next look to say what changed since."""
    try:
        every = {**_seen_all(folder), key: said.get("seen") or {}}
        part = Path(folder) / (SEEN_FILE + ".part")
        part.write_bytes((json.dumps(every, separators=(",", ":")) + "\n").encode("utf-8"))
        structure._put_in_place(part, Path(folder) / SEEN_FILE)
    except OSError:
        pass


def _decision_words(d: dict) -> str:
    """A choice between two things asked for, from a note's "decision" ({"between": [thing, want], "want", "least_m", "would_m"}): "A decision: P1.c1 as it asks, or covP1 keeps its 3.05 m: 3.01 m would be left"."""
    between = [str(b) for b in d.get("between") or []]
    want = str(d.get("want") or (between[1] if len(between) > 1 else "the want"))
    thing = next((b for b in between if b != want), "this")
    least, would = d.get("least_m"), d.get("would_m")
    figures = f" keeps its {least:.2f} m" if isinstance(least, (int, float)) else " holds"
    left = f": {would:.2f} m would be left" if isinstance(would, (int, float)) else ""
    return f"A decision: {thing} as it asks, or {want}{figures}{left}."


CHANGED_TOOL_SAID = "the tool itself has changed since {this} answered: look again asks {it} again"  # an answer of this state made by code that has changed since, and nothing at it: never "not finished"


def _settle_unanswered(found: dict, folder) -> None:
    """Where the notes say a check apart has not finished, but nothing is at it now (voices.asking) and its answer for this very state is there, made by code that has changed since:
    its holder note is said as that ("changed"), never as not finished, for the count would never change however long one waited. Read off the files beside the folder, at the time of reading."""
    if folder is None or not found.get("of"):
        return
    for n in found.get("notes") or []:
        if not (str(n.get("check", "")).startswith("voice.") and n.get("says") == "unknown" and n.get("unanswered") == "waiting"):
            continue
        v = n.get("voice") or str(n["check"])[len("voice."):]
        voice = voices.VOICES.get(v)
        answer = voices.answer_of(folder, v) or {}
        if voice is None or voices.asking(folder, v, found["of"]) or answer.get("of") != found["of"] or answer.get("failed"):
            continue
        if voices.changed_since({**answer, "voice": v}, voice, folder):
            n["unanswered"] = "changed"
            n["text"] = f"The check of {voices.named(v)} answered for this state, but {CHANGED_TOOL_SAID.format(this='it', it='it')}; what it said is left out."


def _not_finished(found: dict, changed: bool = False) -> tuple[list, list]:
    """The checks that run apart with no answer for the state the notes are of, as (not finished, failed): the look's own `not_finished` where it gives it, else each check's own note of it.
    One whose answer for this state was made by code since changed ("changed") is in neither: with `changed`, those alone are given back, as a list."""
    marked = {n.get("voice") or str(n["check"])[len("voice."):]: n.get("unanswered") for n in found.get("notes") or [] if str(n.get("check", "")).startswith("voice.") and n.get("says") == "unknown"}
    given = found.get("not_finished")
    ids = [v for v in given if isinstance(v, str)] if isinstance(given, list) else list(marked)
    if changed:
        return [v for v in ids if marked.get(v) == "changed"]
    return [v for v in ids if marked.get(v) not in ("failed", "changed")], [v for v in ids if marked.get(v) == "failed"]


def headline(found: dict, seen: dict | None = None, groups: dict | None = None, folder=None) -> dict:
    """The first line of a look, and the page's: the designer's own count first, then the costs to accept or change, then what waits on others, by whom; and, against `seen` (what the last look printed, seen_of), one line of what changed since, by whose it is.

    Gives {"line", "since" (None with nothing to set against), "yours", "yours_with_move", "yours_no_move", "yours_cures_pending" (its cures not looked for yet: counted in yours, never in no_move), "costs", "accepted", "others" ({group: count}), "seen" (what to keep for the next look)}."""
    _settle_unanswered(found, folder)  # `folder`: an answer of this state made by code since changed is said so, never as not finished
    groups = groups if groups is not None else stops(found)
    count = lambda key: len(groups.get(key) or [])  # noqa: E731
    move, none, costs, accepted = count("designer"), count("designer_no_move"), count("costs"), count("accepted")
    pending = count("designer_cures_pending")  # its cures not looked for yet: counted as yours, never as having none
    blank = count("designer_blank")  # a move that waits on a figure only the designer can give: yours, never with none
    decide = count("designer_decision")  # a cure that would break a want: yours to choose
    order = [key for key, _ in STOPS]
    met = lambda key: len(_row_of(groups.get(key) or []))  # noqa: E731 - what waits on others, counted as it is met: one row (one question to one party, about N things) is one
    others = {key: met(key) for key in sorted((k for k in OTHERS_SAID if count(k) and k != "unsorted"), key=lambda k: (-met(k), order.index(k) if k in order else 99))}
    yours = move + none + pending + blank + decide
    unfinished, failed = _not_finished(found)
    redo = _not_finished(found, changed=True)  # answered for this state by code since changed, and nothing at them: said so, never as not finished
    least = "at least " if unfinished or failed or redo else ""  # a check that has not answered for this change may yet add to the count: never a bare count then
    missing = "".join(f"; not yet counted: {'; '.join(voices.named(v) for v in these)} ({why[len(these) > 1]})" for these, why in ((unfinished, ("this check has not finished for this change", "these checks have not finished for this change")),
                                                                                                                     (failed, ("this check failed", "these checks failed"))) if these)
    if redo:
        missing += f"; not counted: {'; '.join(voices.named(v) for v in redo)} ({CHANGED_TOOL_SAID.format(this='this check' if len(redo) == 1 else 'these checks', it='it' if len(redo) == 1 else 'them')})"
    parts_ = [(f"Yours: {least}{yours} ({move} with a move, {none} with none" + (f", {pending} whose cures are not looked for yet" if pending else "") + (f", {blank} with a blank to fill" if blank else "") + (f", {decide} a decision between two things asked for" if decide else "") + ")" if yours else "Nothing counted yet is yours to do" if least else "Nothing here is yours to do") + missing + "."]
    if costs:
        parts_.append(f"Costs to accept or change: {least}{costs}.")
    if others:
        parts_.append(f"Waiting on others: {sum(others.values())} (" + ", ".join(f"{k} {OTHERS_SAID[key]}" for key, k in others.items()) + ").")
    if count("unsorted"):
        parts_.append(f"Not sorted: {count('unsorted')}.")
    if accepted:
        parts_.append(f"{accepted} cost{'s' if accepted != 1 else ''} accepted, not counted.")
    whose = {"yours": groups.get("designer", []) + groups.get("designer_cures_pending", []) + groups.get("designer_decision", []) + groups.get("designer_blank", []) + groups.get("designer_no_move", []), "costs": groups.get("costs", []), **{key: groups.get(key, []) for key in OTHERS_SAID}}
    now = {who: {_item_key(x): [next(iter(x.get("about") or []), "the structure"), x.get("says"), x.get("short") or _first_sentence(x.get("text", "")).rstrip(".")] for x in items} for who, items in whose.items()}
    since = None
    if isinstance(seen, dict) and isinstance(seen.get("whose"), dict):
        was = seen["whose"]
        said = []
        def names(keys, table):
            got = list(dict.fromkeys(table[k][0] for k in keys))
            return ", ".join(got[:4]) + (f" and {len(got) - 4} more" if len(got) > 4 else "")
        gone = [k for k in was.get("yours", {}) if k not in now["yours"]]
        for word in ("no", "unknown"):
            these = [k for k in gone if was["yours"][k][1] == word]
            if these:
                said.append(f"{len(these)} {'noes' if word == 'no' and len(these) != 1 else word + 's' if len(these) != 1 else word} of yours gone ({names(these, was['yours'])})")
        came = [k for k in now["yours"] if k not in was.get("yours", {})]
        if came:
            said.append(f"{len(came)} came for you ({names(came, now['yours'])})")
        came = [k for k in now["costs"] if k not in was.get("costs", {})]
        if came:
            shorts = list(dict.fromkeys(now["costs"][k][2] for k in came))
            said.append(f"{len(came)} cost{'s' if len(came) != 1 else ''} came ({'; '.join(shorts[:2])}{' ...' if len(shorts) > 2 else ''})")
        gone = [k for k in was.get("costs", {}) if k not in now["costs"]]
        if gone:
            said.append(f"{len(gone)} cost{'s' if len(gone) != 1 else ''} gone or accepted ({names(gone, was['costs'])})")
        for key in OTHERS_SAID:
            came = [k for k in now[key] if k not in was.get(key, {})]
            gone = [k for k in was.get(key, {}) if k not in now[key]]
            if came:
                said.append(f"{len(came)} came for {OTHERS_SAID[key]}")
            if gone:
                said.append(f"{len(gone)} no longer wait{'s' if len(gone) == 1 else ''} on {OTHERS_SAID[key]}")
        since = "Since the last look: " + ("; ".join(said) if said else "nothing open has changed") + "."
    return {"line": " ".join(parts_), "since": since, "unfinished": unfinished + failed + redo, "tool_changed": redo, "yours_blank": blank, "yours_decision": decide, "yours": yours, "yours_with_move": move, "yours_no_move": none, "yours_cures_pending": pending, "costs": costs, "accepted": accepted, "others": others, "unsorted": count("unsorted"),
            "seen": {"of": found.get("of"), "whose": now}}


def stops_words(found: dict, folder=None, everything: bool = False, seen: dict | None = None) -> str:
    """`look --stops`: one sentence of the whole, then one line a group with its count and up to STOPS_SHOWN items in each note's own first sentence (every one with `everything`); the library and the fabricator name each missing figure once, with how many notes wait on it; what no rule sorts is listed whole."""
    _settle_unanswered(found, folder)
    groups = stops(found)
    unanswered = groups.pop("unanswered", [])
    echoes = groups.pop("echoes", [])
    groups.pop("also_offered", None)  # said at the end, from the offers themselves
    groups.pop("offers_unjudged", None)
    groups.pop("offers_tried_before", None)
    groups.pop("by_words", None)  # for the tool's makers only (how_sorted_words)
    total = sum(len(v) for key, v in groups.items() if key != "accepted")  # a cost accepted is not open
    taken = len(groups.get("accepted") or [])
    late = []
    quiet = [u for u in unanswered if u["how"] == "waiting" and u["left_out"] == 0 and not u["wants"]]
    quiet = quiet if len(quiet) > 1 else []  # nothing of theirs was open: one line for them all, after the rest
    for u in [u for u in unanswered if u not in quiet]:  # said plainly, in place of its notes from before, which are not sorted as if they still held
        how = {"waiting": "has not finished for this change", "changed": "answered, but " + CHANGED_TOOL_SAID.format(this="it", it="it").replace(" since it answered", " since"), "failed": "failed"}.get(u["how"], "has not finished for this change")
        k = u["left_out"]
        before = "what it said before is left out" if not isinstance(k, int) else f"{k} note{'s' if k != 1 else ''} from before {'are' if k != 1 else 'is'} left out" if k else "it had nothing open before"
        wants = f", and {len(u['wants'])} want{'s' if len(u['wants']) != 1 else ''} that rest{'s' if len(u['wants']) == 1 else ''} on it ({', '.join(u['wants'][:5])}{' ...' if len(u['wants']) > 5 else ''}) wait{'s' if len(u['wants']) == 1 else ''} with it" if u["wants"] else ""
        late.append(f"The check of {voices.named(u['voice'])} {how}{'; ' if u['how'] == 'changed' else ': '}{before}{wants}.")
    if quiet:
        late.append(f"The checks of {', of '.join(voices.named(u['voice']) for u in quiet[:-1])} and of {voices.named(quiet[-1]['voice'])} have not finished for this change; they had nothing open before.")
    if folder is not None and any(u["how"] == "waiting" for u in unanswered):  # the command on its own line, to type (only while one is at work: a changed one waits for a look)
        late += [f"What {'they say' if len(unanswered) > 1 else 'it says'}, once {'they have' if len(unanswered) > 1 else 'it has'} finished:", f"  python -m bower.table said {folder}"]
    echoed = [f"{len(echoes)} note{'s' if len(echoes) != 1 else ''} repeat{'s' if len(echoes) == 1 else ''} one above and {'is' if len(echoes) == 1 else 'are'} not counted ({', '.join(sorted({e['check'] + ' of ' + e['echo_of'] for e in echoes}))})."] if echoes else []
    if not total:
        yes = f" {taken} cost{'s' if taken != 1 else ''} {'are' if taken != 1 else 'is'} accepted." if taken else ""
        since = headline(found, seen, groups)["since"]
        return "\n".join((["Nothing else is open." + yes] if late or echoed else [f"Nothing is open: no check says no or unknown, and every want is held.{yes}"]) + ([since] if since else []) + late + echoed
                         + _offers_not_shown(found, groups, set(), {o["n"] for o in found.get("offers") or [] if o.get("n") and o.get("unjudged")}, everything))
    offer_words = {o["n"]: o.get("words", "") for o in found.get("offers") or [] if o.get("n")}
    offers_by_n = {o["n"]: o for o in found.get("offers") or [] if o.get("n")}
    unjudged = {o["n"] for o in found.get("offers") or [] if o.get("n") and o.get("unjudged")}
    printed = set()  # every offer number printed: any other is listed at the end, so none is offered unseen

    def could(ns) -> list:
        """The offers a row's numbers name, each under it: its words under the first row that names it, "as above" under each later one."""
        lines = []
        for n in ns:
            if n in printed:
                lines.append(f"    could [{n}], as above")
                continue
            printed.add(n)
            lines.append(f"    could [{n}]{UNJUDGED_SAID if n in unjudged else _offer_mark(offers_by_n.get(n))}: {_offer_named(offers_by_n.get(n))}{_first_sentence(offer_words.get(n, ''))}")
        return lines

    tails = {"growth": "a growth run", "library": "the plant library", "maker": "the fabricator", "engineer": "an engineer", "site": "the site or client", "tool": "the tool's makers"}
    count = lambda key: len(groups[key])
    are = lambda k: "is" if k == 1 else "are"
    parts_ = []
    if count("designer"):
        parts_.append(f"{count('designer')} {are(count('designer'))} yours with a move")
    if count("designer_no_move"):
        parts_.append(f"{count('designer_no_move')} with no move" if count("designer") else f"{count('designer_no_move')} {are(count('designer_no_move'))} yours with no move")
    order = [key for key, _ in STOPS]
    rest = sorted((key for key in order if key not in ("designer", "designer_cures_pending", "designer_decision", "designer_blank", "designer_no_move", "costs", "accepted") and count(key)), key=lambda key: (-count(key), order.index(key)))
    for j, key in enumerate(rest):  # the largest first; the first says what they do, the rest lean on it
        k = count(key)
        parts_.append(f"{k} {are(k)} not sorted" if key == "unsorted" else f"{k} wait{'s' if k == 1 else ''} on {tails[key]}" if not any(r != "unsorted" for r in rest[:j]) else f"{k} on {tails[key]}")
    if count("costs"):
        parts_.append(f"{count('costs')} {'are costs' if count('costs') != 1 else 'is a cost'} for you to accept or change")
    told = headline(found, seen, groups)  # the designer's own count leads; the old sentence of the whole follows it
    out = [told["line"]] + ([told["since"]] if told["since"] else []) + late
    for key in ["designer", "designer_cures_pending", "designer_decision", "designer_blank", "designer_no_move"] + rest + ["costs", "accepted"]:
        words = dict(STOPS)[key]
        items = groups[key]
        if not items:
            continue
        being = key == "designer_cures_pending" and folder is not None and bool(found.get("of")) and _judging(folder, found["of"])
        out.append(f"{words[:1].upper() + words[1:]} ({len(_row_of(items)) if key in OTHERS_SAID else len(items)}):" + (" being looked for now" if being else ""))  # what waits on others counted as it is met: a row a question
        if folder is not None and key == "designer_cures_pending":  # a heading says whose and what; a command is a line of its own, to type
            out += ["  Shown once found:", f"    python -m bower.table said {folder} --stops"] if being else ["  To look for them:", f"    python -m bower.table look {folder}"]
        if folder is not None and key == "growth":
            out += ["  To grow it (minutes), or to ask the simulator in a second whether it would take the plan, nothing grown:", f"    python -m bower.table grow {folder}", f"    python -m bower.table grow {folder} --check"]
        if key == "library":
            counted, alone = {}, {}
            for x in items:
                for figure in x["missing"]:
                    counted[figure] = counted.get(figure, 0) + 1
                    alone.setdefault(figure, x)
            for figure, k in counted.items():  # a figure several notes wait on, once with their count; one only one note waits on, as that note
                x = alone[figure]
                out.append(f"  {figure}: {k} notes wait on it" if k > 1 else f"  [{x['says']}] {', '.join(x['about'][:3]) + ': ' if x['about'] else ''}{_first_sentence(x['text'])}  [{x['check']}]")
            if not everything:
                continue
        rows = _row_of(items, everything)  # notes of one check, kind and short name are one row, unless every one is asked for
        shown = rows if everything or key == "unsorted" else rows[:STOPS_SHOWN]
        for r in shown:
            if isinstance(r, list):
                names = sorted(dict.fromkeys(next(iter(x["about"]), "?") for x in r), key=_natural)
                figures = list(dict.fromkeys(f for x in r for f in x.get("missing") or [])) if key == "maker" else []
                ranges = _range_words(r)
                taking = sorted(x["accept"] for x in r if x.get("accept")) if key == "costs" else []
                out.append(f"  {'accept ' + _spans(taking) + ': ' if taking else ''}{len(r)}: {r[0]['short']} ({_names_said(names)})" + (f"; the book lacks {', '.join(figures)}" if figures else "") + (f"; {ranges}" if ranges else "") + f"  [{r[0]['check']}]")
                out += could(sorted({n for x in r for n in x["n"]}))
                filled = list(dict.fromkeys(c for x in r for c in x.get("blanks") or ()))
                if filled:  # each move with its blank, on lines of their own
                    out += ["    Fill in the blank and type:"] + [f"      {c}" for c in filled]
                lapsed = {}  # one cost split into one for each thing says so once, naming them
                for x in r:
                    if x.get("lapsed"):
                        lapsed.setdefault(x["lapsed"], []).extend(x["about"][:1])
                out += [f"    {_names_said(sorted(dict.fromkeys(who), key=_natural))}: {words}" for words, who in lapsed.items()]
                continue
            x = r
            mark = f"[{', '.join(str(n) for n in x['n'])}] " if x["n"] else ""
            if key == "costs" and x.get("accept"):
                mark = f"accept {x['accept']}: " + mark
            if key == "accepted":
                mark = f"(accepted {x.get('k')}, by {x.get('by') or 'someone'}" + (f": {x['why']}" if x.get("why") else "") + ") "
            about = f"{', '.join(x['about'][:3])}{' ...' if len(x['about']) > 3 else ''}: " if x["about"] else ""
            out.append(f"  {mark}[{x['says']}] {about}{x['text'] if key == 'unsorted' else _first_sentence(x['text'])}  [{x['check']}]")
            if isinstance(x.get("decision"), dict):  # the two things asked for and the two figures, read off the field
                out.append(f"    {_decision_words(x['decision'])}")
            out += could(x["n"] or ())  # a number printed on a row is never without its words
            if x.get("blanks"):  # the move, its blank to fill in, on a line of its own
                out += ["    Fill in the blank and type:"] + [f"      {c}" for c in x["blanks"]]
            if x.get("lapsed"):
                out.append(f"    {x['lapsed']}")
        if len(rows) > len(shown):
            out.append(f"  and {len(rows) - len(shown)} more (--all lists every one)")
    out += _offers_not_shown(found, groups, printed, unjudged, everything)
    if groups["designer"] and folder is not None:  # each command on its own line, to type
        out += ["Moves are taken by their numbers (could [n]):", f"  python -m bower.table take {folder} <n>"]
    if groups.get("costs") and folder is not None:
        out += ["A cost is accepted by its number (accept n), and a yes taken back by the number it was accepted under:", f"  python -m bower.table accept {folder} <n> [--why=<words>]", f"  python -m bower.table unaccept {folder} <n>"]
    return "\n".join(out + echoed)


def _m_said(v) -> str:
    """A length in metres to two figures, as the cover figures are said: 0.89, 1.8, 6.4; from 10 m, to 0.1 m: 14.1."""
    return "0" if not v else f"{float(v):.2g}" if abs(float(v)) < 10 else f"{float(v):.1f}"


def _lo_hi(slow, fast) -> str:
    """A slow-to-fast figure in metres, one figure where the two read alike."""
    a, b = _m_said(slow), _m_said(fast)
    return f"{a} m" if a == b else f"{a} to {b} m"


def year_words(found: dict, year: int, about: str | None = None) -> str:
    """look --year=<n>: from the plants' cover figures (figures.by_year), each plant by the end of that year, and each support it climbs; then each bed, least covered first.
    `about`: one plant only (the beds are then left out). Past the last year the figures go to, says so."""
    plants = [n for n in found.get("notes") or [] if n.get("check") == "plants.cover" and n.get("group") != "beds" and isinstance((n.get("figures") or {}).get("by_year"), list) and n.get("about")]
    beds = [n for n in found.get("notes") or [] if n.get("check") == "plants.cover" and n.get("group") == "beds" and isinstance((n.get("figures") or {}).get("by_year"), list)]
    if about is not None:
        plants, beds = [n for n in plants if n["about"][0] == about], []
    out, last = [], max([r.get("year") for n in plants + beds for r in n["figures"]["by_year"] if isinstance(r.get("year"), int)], default=None)
    if last is None:
        return "No cover figures by year are said yet" + (f" of {about}" if about else "") + ": they come from the check of what the plants can climb and how far they get."
    if year > last:
        return f"The cover figures go to year {last}, the last phase's; add a later phase to see further."
    for n in sorted(plants, key=lambda n: _natural(n["about"][0])):
        name, f = n["about"][0], n["figures"]
        row = next((r for r in f["by_year"] if r.get("year") == year), None)
        if row is None:
            continue
        if row.get("not_yet"):
            out.append(f"{name}: not yet planted by the end of year {year}")
            continue
        if row.get("gone"):
            out.append(f"{name}: gone by year {year}, its container off")
            continue
        out.append(f"{name}: by the end of year {year}, {_lo_hi(row.get('slow_m'), row.get('fast_m'))} along its {_m_said(f.get('route_m'))} m route")
        way = f.get("way_on") if isinstance(f.get("way_on"), dict) else {}
        for sid, on in (row.get("on") or {}).items():
            of = (way.get(sid) or {}).get("of_m")
            out.append(f"  {sid}: {_lo_hi(on.get('slow_m'), on.get('fast_m'))}" + (f" of the {_m_said(of)} m it climbs of it" if isinstance(of, (int, float)) else ""))
    for n in beds:
        row = next((r for r in n["figures"]["by_year"] if r.get("year") == year), None)
        if not row:
            continue
        places = n["figures"].get("beds") or {}
        out.append(f"Each bed by the end of year {year}, least covered first:")
        for bed, b in sorted((row.get("beds") or {}).items(), key=lambda kv: (kv[1].get("slow_m") or 0.0, kv[0])):
            words = ((places.get(bed) or {}).get("place") or {}).get("words")
            out.append(f"  {bed}" + (f" ({words})" if words else "") + f": {_lo_hi(b.get('slow_m'), b.get('fast_m'))} covered of {_m_said(b.get('of_m'))} m of support")
    return "\n".join(out) if out else f"Nothing is said of year {year}" + (f" for {about}" if about else "") + "."


def needs_words(found: dict, folder=None) -> str:
    """What a designer reads between moves: what it is for, in full; every note that says no; every unknown that a move offered would answer; one line a question with its tally; and the offered moves, numbered as look numbers them."""
    out = []
    notes = found["notes"]
    wanted = [n for n in notes if n["check"] == WANTS_CHECK]
    if wanted:
        out.append("What it is for:")
        out += [line for n in wanted for line in _note_words(n, False)]
    rest = [n for n in notes if n["check"] != WANTS_CHECK]
    nos = [n for n in rest if n["says"] == "no"]
    answerable = [n for n in rest if n["says"] == "unknown" and any(isinstance(m, dict) and m.get("command") for m in n.get("moves", []))]
    wants_no = any(n["says"] == "no" for n in wanted)
    out.append((f"Else, says no ({len(nos)}):" if wants_no else f"Says no ({len(nos)}):") if nos else ("Nothing else says no." if wants_no else "Nothing says no."))
    out += [line for n in nos for line in _note_words(n, False)]
    if answerable:
        out.append(f"Not known, and a move offered would answer it ({len(answerable)}):")
        out += [line for n in answerable for line in _note_words(n, False)]
    out.append("Each question:")
    out += [f"  {c['asks']}  {_tally(c, notes)}".rstrip() + f"  [{c['id']}]" for c in found["checks"]]
    offers = [o for o in found.get("offers", []) if o.get("n")]
    if offers:
        out.append(f"Moves offered ({len(offers)}), taken by number (python -m bower.table take {folder} <n>):")
        named = lambda o: "" if not o.get("about") or any(a in o["words"].split(":")[0] for a in o["about"]) else ", ".join(o["about"][:3]) + ": "  # the note it hangs on is not printed here, so the move says what it is of
        out += [f"  [{o['n']}] {named(o)}{re.split(r'(?<=[.:])' + chr(92) + 's', o['words'], 1)[0]}" for o in offers]
    elif found.get("unnumbered"):
        out.append(f"These notes are from a move's own look, so their moves are not numbered: python -m bower.table look {folder} numbers them.")
    return "\n".join(out)


def _tally(check: dict, notes: list | None = None) -> str:
    """What a check counted, under whatever key it counts (lines, plants, stems, bonds, faults ...). Where any of its notes measures and does not judge, its notes are counted instead, the measures apart."""
    theirs = [n for n in notes or [] if n.get("check") == check.get("id")]
    if any(n.get("measure") for n in theirs):
        counted = {}
        for n in theirs:
            word = "measured" if n.get("measure") else n["says"]
            counted[word] = counted.get(word, 0) + 1
        return ", ".join(f"{counted[word]} {word}" for word in ("measured",) + tuple(N.SAYS) if counted.get(word))
    for key, value in check.items():
        if isinstance(value, dict) and value and set(value) <= set(N.SAYS) and all(isinstance(n, int) for n in value.values()):
            said = ", ".join(f"{n} {word}" for word, n in value.items() if n)
            hidden = {}
            for n in theirs:  # a note whose word the tally does not count is said beside it, never hidden under it
                if not value.get(n["says"]):
                    hidden[n["says"]] = hidden.get(n["says"], 0) + 1
            more = ", ".join(f"{k} {w}" for w, k in hidden.items())
            return f"{said}, {more} under them" if said and more else said or more
    if isinstance(check.get("faults"), int):
        return f"{check['faults']} faults"
    return "has not answered" if check.get("answered") is False else ""


def _check_id(found: dict, given: str) -> str:
    """A check's id from what was typed: the id itself, or an ending of it that only one check has (travel for make.travel). Refused, in words listing the ids, for anything else."""
    ids = list(dict.fromkeys([c["id"] for c in found.get("checks", [])] + [n.get("check") for n in found.get("notes", []) if n.get("check")]))  # any id the look prints in brackets: a check's, or a note's own
    if given in ids:
        return given
    ends = [i for i in ids if i.endswith("." + given) or i.endswith(given)]
    if len(ends) == 1:
        return ends[0]
    raise TableError(f"{given!r} is not a check that answered here" + (f": it could be {', '.join(ends)}" if ends else "") + f". The checks are: {', '.join(ids)}")


LEGEND = "costs: it can be made or done, and takes more. no: not as drawn. unknown: nothing yet says."


def _year_name(found: dict, phase_id: str) -> str:
    phase = next((p for p in found.get("phases", []) if p.get("id") == phase_id), None)
    if phase is None:
        return f"{phase_id}, which is not a phase of the structure"
    return f"{phase.get('name')} ({phase_id}, year {phase.get('year')})"


def _note_words(n: dict, more: bool = False) -> list:
    names = (", ".join(n["about"][:3]) + (f" and {len(n['about']) - 3} more" if len(n["about"]) > 3 else "")) or "the structure"
    out = [f"[{'measure' if n.get('measure') else n['says']}] {names}: {n['text']}" + ("  (rests on a guess)" if n.get("guess") else "")]
    out += [f"      {sentence}" for sentence in (n.get("more") or [])] if more else []
    if more and not n.get("more"):  # no evidence in words: its figures and what it rests on, as the check gave them, so --more never promises what it does not print
        leaves = _leaves(n.get("figures"))
        if leaves:
            out.append("      Its figures: " + "; ".join(f"{k.replace('_', ' ')} {v:.4g}" if isinstance(v, float) else f"{k.replace('_', ' ')} {v}" for k, v in list(leaves.items())[:12]) + (f"; and {len(leaves) - 12} more" if len(leaves) > 12 else "") + ".")
        rests = [r for r in n.get("rests_on") or [] if isinstance(r, dict) and r.get("id")]
        if rests:
            out.append("      It rests on: " + "; ".join(f"{r['id']} {r.get('value')} ({r.get('status', 'no status')})" for r in rests[:8]) + (f"; and {len(rests) - 8} more" if len(rests) > 8 else "") + ".")
        if not leaves and not rests:
            out.append("      Its check gives no evidence for it beyond these words.")
    if more and n.get("says") == "costs" and not n.get("measure"):  # its name, to accept it by when its number is not to hand
        out.append(f"      To accept it by name: --note={note_form(n)}")
    rows = n.get("rows")
    out += [f"      {row}" for row in rows if isinstance(row, str)] if isinstance(rows, list) and not more else []  # a table of fixed width, printed as it is (with more, it is in the evidence)
    def could(move):
        if "n" in move:
            return f"    could [{move['n']}]{_offer_mark(move)}: {move['words']}" + (f" (and its cop{'y' if len(move['copies']) == 1 else 'ies'} {', '.join(move['copies'])}, made with it)" if move.get("copies") else "")
        if "copy_of" in move:
            return f"    could (made with [{move['copy_of']}]): {move['words']}"
        return f"    could: {move['words']}"
    return out + [could(move) for move in n.get("moves", [])]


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


def in_words(found: dict, phase: str | None = None, more: bool = False, folder=None, about: str | None = None, check: str | None = None) -> str:
    """Notes as lines of plain text, most pressing first. Runs no check: it says what `found` holds.

    With `phase`, only the notes about that year and those about no one year, and it says which
    year it is showing. Without, every note, grouped by the year it is about. With `more`, each
    note's evidence (`more`) is printed indented under it; without, only its text. With `about`,
    only the notes about that thing; with `check`, only that check's question and notes.
    """
    if check is not None:
        check = _check_id(found, check)
    if about is not None or check is not None:
        found = {**found, "notes": [n for n in found["notes"] if (about is None or about in n["about"]) and (check is None or n["check"] == check)],
                 "checks": [c for c in found["checks"] if check is None or c["id"] == check]}
        if check is not None and not found["checks"] and found["notes"]:  # a note's own id, under a question of another id: its notes, under their own heading
            found["checks"] = [{"id": check, "asks": f"Notes of {check}:"}]
        if check is not None and not found["checks"]:
            raise TableError(f"{check!r} is not a check that answered here")
    def words(n):
        return _note_words(n, more)

    phases = [p.get("id") for p in found.get("phases", [])]
    if phase is not None and phase not in phases:
        raise TableError(f"{phase!r} is not a phase of the structure: its phases are {', '.join(phases) or 'none'}")
    out = [f"Showing {_year_name(found, phase)}: the notes about that year, and those about no one year."] if phase is not None else []
    wanted = [n for n in found["notes"] if n["check"] == WANTS_CHECK]
    if wanted:  # what the designer asked of it, first
        out.append("What it is for:")
        out += [line for n in wanted for line in words(n)]
        found = {**found, "notes": [n for n in found["notes"] if n["check"] != WANTS_CHECK]}
    for check in found["checks"]:
        out.append(f"{check['asks']}  {_tally(check, found['notes'])}".rstrip() + f"  [{check['id']}]")
        out += [f"      {sentence}" for sentence in (check.get("more") or [])] if more else []
    if found["checks"]:
        out.append(LEGEND)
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
    offers = found.get("offers") or []
    if offers and folder is not None:
        out.append(f"{len(offers)} move{'s are' if len(offers) != 1 else ' is'} offered: python -m bower.table take {folder} <n>")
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


def _line_dict(member: Member) -> dict:
    """A whole line as the journal keeps it: everything the file holds of it, so that it comes back to the last digit."""
    m = structure.as_filed(member)
    return {"id": m.id, "role": m.role, "width_m": m.width, "depth_m": m.depth, "parent": m.parent, "family": m.family, "nodes": list(m.nodes),
            "start_cut": None if m.start_cut is None else list(m.start_cut), "end_cut": None if m.end_cut is None else list(m.end_cut), **_curve(m.path)}


def _member(said: dict) -> Member:
    return Member(said["id"], said["role"], said["width_m"], said["depth_m"], _path(said), said.get("parent"), said.get("family", ""), tuple(said.get("nodes", ())),
                  None if said.get("end_cut") is None else tuple(said["end_cut"]), None if said.get("start_cut") is None else tuple(said["start_cut"]))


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
        if kind == "lines":  # a whole line drawn or taken away: kept in the journal as the file holds it
            thing = _member(thing) if isinstance(thing, dict) else thing
            at = next((n for n, x in enumerate(listed) if x.id == thing_id), None)
            told[thing_id] = {"kind": kind, "index": at, "was": _line_dict(listed[at]) if at is not None else None, "now": None if thing is None else _line_dict(thing)}
        else:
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


@_locked
def move(folder, line_id: str, anchors, by: str = "hand", more: dict | None = None) -> list:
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
    return _put(folder, s, new, {"by": by, "did": "move", "line": line_id, **(more or {})})  # more: what a nudge moved, how far and which way


def _laid_in_plane(line: Member, book: Book | None = None) -> dict:
    """A line laid in one plane by the making check's own rule (`making.in_one_plane`), with what it says of it: its words come from that, never from a default. Refused, in words, where there is no book to choose its facing by."""
    book = book or book_of_making()
    if book is None:
        raise TableError("there is no book of making figures in this checkout, so which way to face a line laid in its plane cannot be chosen: --flat cannot be made here")
    return making.in_one_plane(line, book)


@_locked
def reshape(folder, line_id: str, anchors=None, depth_towards=None, by: str = "agent", turn=None, section=None, flat: bool = False, book: Book | None = None) -> list:
    """Give a line a new curve, or turn its section about the curve it has, or both; its copies follow, and what hangs on it stays (refused, in words, where something would no longer be on it).

    `anchors` as `draw` takes them: an anchor that gives its own facing keeps it, the others
    carry the old line's with least turn (`faced`). `turn` (degrees) turns the section about the
    centre line by the same angle at every anchor, keeping the twist it has: the making check's
    own rule (`making.turned`), so a turn it offers does what it tried. `depth_towards` (x,y,z,
    up, middle, or a compass word) is different: the way its depth faces at its START only,
    carried along the curve with least turn, as `draw` does. `flat` lays its curve in one plane,
    by the making check's own rule (`making.in_one_plane`: its best plane, the ends kept, faced
    with its depth or its width in that plane as the check chooses), so the move does what the
    check offered; its words say which. What is on
    its faces (cables, stems) stays on the faces it was on, and the move says which way each
    now looks.
    """
    s = read(folder)
    lines = {m.id: m for m in s.lines}
    if line_id not in lines:
        raise TableError(f"{line_id!r} is not a line of {s.name}")
    if section is not None:
        if anchors is not None or depth_towards is not None or turn is not None:
            raise TableError("--section changes the line's section, its curve and facing kept: give it alone")
        return _resectioned(folder, s, line_id, section, by)
    if flat and (anchors is not None or depth_towards is not None or turn is not None):
        raise TableError("--flat lays the line's curve as it is in one plane: give it alone")
    if anchors is None and depth_towards is None and turn is None and not flat:
        raise TableError("reshape is given --flat, --turn=<degrees>, --anchors='<json>', or --depth-towards=<x,y,z | up | middle | north ...>")
    if turn is not None and (anchors is not None or depth_towards is not None):
        raise TableError("--turn turns the section of the line as it is: give it alone, not with --anchors or --depth-towards")
    old = lines[line_id]
    given = anchors_of(anchors) if anchors is not None else [Anchor(a.co, a.handle_left, a.handle_right, None) for a in old.path.anchors]
    entry = {"by": by, "did": "reshape", "line": line_id}
    homes = structure.home(s)
    if flat:
        laid = _laid_in_plane(structure.as_filed(old), book)
        path = laid["member"].path
        way = "its width in that plane (squarer to it, as the making check chose)" if laid.get("square") else "its depth in that plane"
        if laid.get("laid", True):
            entry["facing"] = (f"its curve laid in one plane (it left it by {laid.get('out_of_plane_mm', 0.0):.0f} mm), its ends kept, faced with {way}; the furthest point moved {laid.get('moved_mm', 0.0):.0f} mm. "
                               f"The curve's look has changed: try it and look (python -m bower.sketch {folder} --try=...)")
        else:
            entry["facing"] = f"its curve was already in one plane within a flat bed's reach ({laid.get('out_of_plane_mm', 0.0):.0f} mm), so only faced to it, with {way}; the furthest point moved {laid.get('moved_mm', 0.0):.0f} mm"
    elif turn is not None:
        try:
            turn = float(turn)
        except (TypeError, ValueError):
            raise TableError(f"--turn is an angle in degrees, not {turn!r}") from None
        path = making.turned(structure.as_filed(old), turn).path
        entry["facing"] = f"its section turned {turn:g} deg about its centre line at every anchor, keeping its twist"
    elif depth_towards is None:
        path = structure.path_of(faced(old.path, given))
    else:
        middle = tuple(homes[line_id]["origin_m"][:2]) if line_id in homes else structure.middle_of(s, line_id)
        path, entry["facing"] = _faced_from_nothing(given, depth_towards, middle, structure.north_deg(s))
    new = {line_id: path}
    pairs = s.made.get("table", {}).get("copies")
    for other, sense in (structure.copies(s) if pairs is None else pairs).get(line_id, ()):
        if other in lines and line_id in homes and other in homes:
            new[other] = _carried(path, homes[line_id], homes[other], sense)
    hangs = _hanging(s, set(new))
    own = set(new) | set(hangs["cables"]) | set(hangs["members"]) | set(hangs["bonds"]) | set(hangs["meetings"]) | set(hangs["passes"]) | set(hangs["sensors"]) | set(hangs["ties"]) | set(hangs["containers"]) | set(hangs["routes"])
    seen = _replace(s, lines=[_replace(m, path=new[m.id]) if m.id in new else m for m in s.lines])
    entry["faces"] = _faces_words(seen, line_id)
    on_faces = [c for c in s.cables if isinstance(c, dict) and c.get("line") == line_id and c.get("side") in structure.SIDES] + [x for x in s.living_members if isinstance(x, dict) and x.get("along") == line_id and x.get("side") in structure.SIDES]
    if on_faces:
        told = structure.faces(seen, line_id)
        entry["words"] = "on its faces: " + "; ".join(f"{x['id']} stays on its {x['side']} face, which now looks {told['faces'][x['side']]['compass']}" for x in on_faces)
    things, kept = _kept_along(s, new)
    if kept:
        entry["words"] = (entry.get("words", "") + "; " if entry.get("words") else "") + kept
        entry["kept"] = sorted(things)  # said as one clause; listed one by one only with --all
    return _put(folder, s, new, entry, things, own=own)


def _kept_along(s: Structure, new: dict) -> tuple[dict, str]:
    """Where a line's length changes with its curve, everything stated along it (cables' runs and ends, stems' runs, bonds, meetings, sensors) keeps its place on the piece, as a share of its length. Gives (the things changed, for `_put`; the words, naming the one that moved most), or ({}, "") where no length changed."""
    lines = {m.id: m for m in s.lines}
    scale = {}
    for line_id, path in new.items():
        was = structure.as_filed(lines[line_id]).path.length
        now = structure.as_filed(_replace(lines[line_id], path=path)).path.length
        if was > 0 and abs(now - was) > 1e-6:
            scale[line_id] = (now / was, now)
    if not scale:
        return {}, ""
    things, most = {}, (0.0, None, None, None)

    def at(line_id, value, who):
        nonlocal most
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            return value
        r, length = scale[line_id]
        moved = min(round(value * r, 4), math.floor(length * 1e4) / 1e4)  # never past the new end
        if abs(moved - value) > most[0]:
            most = (abs(moved - value), who, value, moved)
        return moved
    for kind, key in (("cables", "cables"), ("living_members", "living_members"), ("bonds", "bonds"), ("meetings", "meetings"), ("passes", "passes"), ("sensors", "sensors"), ("ties", "ties"), ("containers", "containers"), ("routes", "routes")):
        for x in getattr(s, key):
            if not isinstance(x, dict):
                continue
            y = copy.deepcopy(x)
            if kind in ("cables", "living_members") and y.get("line" if kind == "cables" else "along") in scale and (kind == "living_members" or y.get("kind") == "along"):
                line_id = y.get("line" if kind == "cables" else "along")
                for f in ("from_m", "to_m"):
                    y[f] = at(line_id, y.get(f), y["id"])
                for fix in y.get("fixings") or []:
                    if isinstance(fix, dict):
                        fix["at_m"] = at(line_id, fix.get("at_m"), y["id"])
            for end in (y.get("ends") if kind == "cables" else y.get("joins") if kind in ("bonds", "meetings", "passes") else None) or []:
                if isinstance(end, dict) and end.get("line") in scale:
                    end["at_m"] = at(end["line"], end.get("at_m"), y["id"])
            if kind == "sensors" and y.get("on") in scale:
                y["at_m"] = at(y["on"], y.get("at_m"), y["id"])
            if kind == "ties" and y.get("line") in scale:  # its station on the piece; where it is held on the block stays
                y["at_m"] = at(y["line"], y.get("at_m"), y["id"])
            if kind == "containers" and isinstance(y.get("on"), dict) and y["on"].get("line") in scale:
                y["on"]["at_m"] = at(y["on"]["line"], y["on"].get("at_m"), y["id"])
            if kind == "routes":
                for x in y.get("along") or []:
                    if isinstance(x, dict) and x.get("line") in scale:
                        x["from_m"], x["to_m"] = at(x["line"], x.get("from_m"), y["id"]), at(x["line"], x.get("to_m"), y["id"])
            if y != x:
                things[y["id"]] = (kind, y, None)
    if not things:
        return {}, ""
    ids = ", ".join(scale)
    words = f"{len(things)} thing{'s' if len(things) != 1 else ''} stated along {ids} keep{'' if len(things) != 1 else 's'} their place as a share of its length" + (f"; {most[1]} moved most, {most[2]:g} -> {most[3]:g} m" if most[1] else "")
    return things, words


def _resectioned(folder, s: Structure, line_id: str, section: str, by: str) -> list:
    """A line given a new section (width x depth in mm), its curve and facing kept, and its copies with it. Refused, naming it, where anything stated on it is then faulty."""
    width, depth = _section(section) if isinstance(section, str) else section
    lines = {m.id: m for m in s.lines}
    pairs = _pairs(s)
    ids = [line_id] + [other for other, _ in pairs.get(line_id, []) if other in lines]
    old = lines[line_id]
    # a cable, a stem, a sensor or a meeting is stated off a face or along the centre line, so none of them is inside the new section by itself;
    # what the description then finds faulty about any of them refuses it, in words, through `own`
    things = {i: ("lines", structure.as_filed(_replace(lines[i], width=width, depth=depth)), None) for i in ids}
    hangs = _hanging(s, set(ids))
    own = set(ids) | {i for kind in ("cables", "members", "bonds", "meetings", "passes", "sensors", "ties", "containers", "routes") for i in hangs[kind]}
    words = f"{line_id}" + (f" and its cop{'y' if len(ids) == 2 else 'ies'} {', '.join(ids[1:])}" if len(ids) > 1 else "") + f": its section is now {width * 1000:g} x {depth * 1000:g} mm (was {old.width * 1000:g} x {old.depth * 1000:g}), its curve and facing kept"
    return _put(folder, s, {}, {"by": by, "did": "resection", "thing": line_id, "words": words}, things, pairs, own=own)


@_locked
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
    return move(folder, line_id, anchors, who, more={"nudged": {"anchor": anchor % len(anchors), "of": len(anchors), "by_m": [round(v, 4) for v in by_m]}})


def journal(folder, everything: bool = False) -> list:
    """The changes made at the table, in order; with `everything`, the entries that are no change too (a lock broken)."""
    path = Path(folder) / JOURNAL_FILE
    entries = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()] if path.exists() else []
    return entries if everything else [e for e in entries if e.get("did") != LOCK_BROKEN]


@_locked
def back(folder, by: str = "agent") -> list:
    """Take the last change back, and give back the lines that changed. An entry that is no change (a lock broken) is passed over and kept."""
    entries = journal(folder, everything=True)
    changes = [n for n, e in enumerate(entries) if e.get("did") != LOCK_BROKEN]
    if not changes:
        raise TableError("nothing has been changed at this table")
    last = entries[changes[-1]]
    changed = []
    for step in reversed(last["steps"]) if isinstance(last.get("steps"), list) else [last]:  # several moves made as one change are taken back together, the last first
        changed += [i for i in _undo(folder, step, by) if i not in changed]
    kept = [json.dumps(e, separators=(",", ":")) for n, e in enumerate(entries) if n != changes[-1]]  # the change and its taking back both leave the journal
    part = Path(folder) / (JOURNAL_FILE + ".part")
    part.write_bytes(("\n".join(kept) + ("\n" if kept else "")).encode("utf-8"))
    structure._put_in_place(part, Path(folder) / JOURNAL_FILE)
    return changed


def _undo(folder, last: dict, by: str) -> list:
    """Put back what one journalled move changed (it writes a row of its own, which `back` then leaves out), and give back what changed."""
    if last.get("did") in ("accept", "unaccept") and isinstance(last.get("fields", {}).get("accepted"), dict):  # a yes is kept beside the structure: put back there, the structure untouched
        was = last["fields"]["accepted"].get("was") or []
        if not was:  # none before: the folder is as it was, with no file of them
            (Path(folder) / ACCEPTED_FILE).unlink(missing_ok=True)
        else:
            part = Path(folder) / (ACCEPTED_FILE + ".part")
            part.write_bytes((json.dumps(was, indent=1) + "\n").encode("utf-8"))
            structure._put_in_place(part, Path(folder) / ACCEPTED_FILE)
        _accepted_again(folder)  # the notes marked again at once: no check is asked
        return ["accepted"]
    s = read(folder)
    things = {thing_id: (said["kind"], said["was"], said["index"]) for thing_id, said in reversed(list(last.get("things", {}).items()))}
    pairs = last["copies"]["was"] if "copies" in last else None
    if "copies" in last and pairs is None:  # there were no pairs kept before the change
        s.made.get("table", {}).pop("copies", None)
    undo = {"by": by, "did": "back", **{key: last[key] for key in ("line", "cable", "plant", "thing") if key in last}}
    fields = {name: said["was"] for name, said in last.get("fields", {}).items()}
    return _put(folder, s, {i: _path(curves["was"]) for i, curves in last.get("lines", {}).items()}, undo, things, pairs, fields=fields, in_order=True)


def _said_on_last_row(folder, words: str) -> None:
    """Words said of the last change, kept on its journal row (`also`) and said with it."""
    entries = journal(folder, everything=True)
    rows = [k for k, e in enumerate(entries) if e.get("did") != LOCK_BROKEN]
    if not rows:
        return
    entries[rows[-1]]["also"] = (entries[rows[-1]].get("also", "") + " " + words).strip()
    part = Path(folder) / (JOURNAL_FILE + ".part")
    part.write_bytes(("\n".join(json.dumps(e, separators=(",", ":")) for e in entries) + "\n").encode("utf-8"))
    structure._put_in_place(part, Path(folder) / JOURNAL_FILE)


GROWN_FILE = "grown.json"  # the last growth run made here: when, after how many changes, and what each want said just before it ({"at", "rows", "wants_before"})


def _grown_kept(folder) -> None:
    """A growth run has just finished: keep when, after how many changes, and what each want said before it, so the next look hangs what the run changed on the run, never on the last move."""
    rows = journal(folder) if Path(folder, JOURNAL_FILE).exists() else []
    found = N.read(folder) or {}
    before = {next(iter(n.get("about") or []), None): n.get("says") for n in found.get("notes") or [] if isinstance(n, dict) and n.get("check") == WANTS_CHECK}
    before.pop(None, None)
    (Path(folder) / GROWN_FILE).write_text(json.dumps({"at": _now(), "rows": len(rows), "wants_before": before}), encoding="utf-8")


def _grown_since(folder, rows: list) -> dict | None:
    """The growth run made since the last change, as _grown_kept kept it; None where none was (or a change came after it)."""
    try:
        grown = json.loads((Path(folder) / GROWN_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return grown if isinstance(grown, dict) and grown.get("rows") == len(rows) and isinstance(grown.get("wants_before"), dict) else None


def _when_said(at: str) -> str:
    """A stamp as a person reads it: "11 December 2026 at 00:20 (UTC)"."""
    try:
        t = datetime.fromisoformat(str(at))
    except ValueError:
        return str(at)
    return f"{t.day} {MONTH_NAMES[t.month - 1]} {t.year} at {t:%H:%M} (UTC)"


def _late_broken_wants(folder, found: dict) -> list:
    """Wants that held, or were not yet known, before the last change and say no now: said first, with the way back. A want resting on a voice that answered after the change is caught here.
    Where a growth run came after the last change, what it changed is hung on the run ("Since the growth run of ..."), against what each want said just before it, and no back is offered: the run is not a move."""
    rows = journal(folder) if Path(folder, JOURNAL_FILE).exists() else []
    grown = _grown_since(folder, rows)
    if found is None or (grown is None and (not rows or not isinstance(rows[-1].get("wants_before"), dict))):
        return []
    was = grown["wants_before"] if grown is not None else rows[-1]["wants_before"]
    out = []
    for n in found.get("notes") or []:
        wid = next(iter(n.get("about") or []), None)
        if n.get("check") == WANTS_CHECK and n.get("says") == "no" and wid in was and was[wid] != "no":
            if grown is not None:
                out.append(f"Since the growth run of {_when_said(grown.get('at'))}, {wid} no longer holds: {_first_sentence(str(n.get('text', '')))} "
                           f"Before the run, it {'held' if was[wid] == 'fine' else 'was not yet known'}. The run changed nothing in the design: this is what it grew on it.")
                continue
            out.append(f"Since the last change ({_first_sentence(did_words(rows[-1]).splitlines()[0]).rstrip('.:')}), {wid} no longer holds: {_first_sentence(str(n.get('text', '')))} "
                       f"Before it, it {'held' if was[wid] == 'fine' else 'was not yet known'}. python -m bower.table back {folder} takes that change back.")
    return out


def _as_one_change(folder, since: int) -> dict | None:
    """The journal rows written after the first `since` made into ONE row, as one change: `steps` holds each as it was, so `back` takes them all back together; its `did` names each move in turn
    ("extend, then join") and `thing` what each was of. An entry that is no change (a lock broken) is left as it was. Gives back the row, or None where there were fewer than two."""
    entries = journal(folder, everything=True)
    head, rows = entries[:since], entries[since:]
    steps = [step for e in rows if e.get("did") != LOCK_BROKEN for step in (e["steps"] if isinstance(e.get("steps"), list) else [e])]  # a row that is already several moves gives its own steps
    if len([e for e in rows if e.get("did") != LOCK_BROKEN]) < 2:
        return None
    one = {"at": steps[-1].get("at"), "by": steps[0].get("by"), "did": ", then ".join(str(e.get("did")) for e in steps),
           "thing": ", ".join(dict.fromkeys(str(e["thing"]) for e in steps if e.get("thing"))), "steps": steps}
    kept = head + [e for e in rows if e.get("did") == LOCK_BROKEN] + [one]
    part = Path(folder) / (JOURNAL_FILE + ".part")
    part.write_bytes(("\n".join(json.dumps(e, separators=(",", ":")) for e in kept) + "\n").encode("utf-8"))
    structure._put_in_place(part, Path(folder) / JOURNAL_FILE)
    return one


# --- a line drawn fresh, a line taken away, where it stands ---------------------------------


def _vector(x) -> bool:
    return structure._point(x)


def anchors_of(given) -> list:
    """A curve's anchors as typed or given: the file's own `bezier_m` (each [point, left handle, right handle], or with a
    fourth, the way the section faces there), a {"bezier_m": ..., "anchor_depth_axes": ...} as a line is filed, or bare
    points, which a smooth curve is drawn through (two points: a straight line). Refused, in words, where they do not make a curve."""
    if isinstance(given, str):
        try:
            given = json.loads(given)
        except json.JSONDecodeError as error:
            raise TableError(f"the anchors are not JSON: {error}") from None
    facings = None
    if isinstance(given, dict):
        facings, given = given.get("anchor_depth_axes"), given.get("bezier_m")
    if not isinstance(given, list) or len(given) < 2:
        raise TableError("a line's anchors are a list of two or more: each [point, left handle, right handle] as centrelines.json holds them, or a bare point [x, y, z]")
    if all(_vector(a) for a in given):  # bare points: a smooth curve through them (each point's handles along the line from the point before it to the one after)
        points = [tuple(float(c) for c in a) for a in given]
        anchors = []
        for i, p in enumerate(points):
            before, after = points[max(i - 1, 0)], points[min(i + 1, len(points) - 1)]
            way = tuple((b - a) / (6.0 if 0 < i < len(points) - 1 else 3.0) for a, b in zip(before, after))
            anchors.append(Anchor(p, sub(p, way), add(p, way), None))
    else:
        anchors = []
        for n, a in enumerate(given):
            if not isinstance(a, list) or len(a) not in (3, 4) or not all(_vector(p) for p in a):
                raise TableError(f"anchor {n} is not [point, left handle, right handle] (or with a fourth, the way its section faces), each three numbers in metres: {json.dumps(a)}")
            axis = a[3] if len(a) == 4 else (facings[n] if isinstance(facings, list) and n < len(facings) and _vector(facings[n]) else None)
            anchors.append(Anchor(*(tuple(float(c) for c in p) for p in a[:3]), None if axis is None else tuple(float(c) for c in axis)))
    for n, (a, b) in enumerate(zip(anchors, anchors[1:])):
        if math.dist(a.co, b.co) < 1e-4:
            raise TableError(f"anchors {n} and {n + 1} are in one place, so they do not make a curve")
    for n, a in enumerate(anchors):
        if a.depth_axis is not None and norm(a.depth_axis) < 1e-9:
            raise TableError(f"anchor {n} is said to face no way at all (its facing has no length)")
    trial = BezierPath(Anchor(a.co, a.handle_left, a.handle_right) for a in anchors)
    for seg in range(trial.segment_count):
        for t in (0.0, 0.5, 1.0):
            if norm(trial.velocity(seg, t)) < 1e-9:  # a curve that stands still there runs no way, and a section cannot be laid square to it
                raise TableError(f"these anchors do not make a curve: between anchors {seg} and {seg + 1} it stands still and runs no way (a handle on top of its point)")
    return anchors


def _turned(d, was, now):
    """`d`, square to the way `was`, turned by the smallest turn that takes `was` to `now`, and laid square to `now`."""
    c = max(-1.0, min(1.0, sum(p * q for p, q in zip(was, now))))
    axis = (was[1] * now[2] - was[2] * now[1], was[2] * now[0] - was[0] * now[2], was[0] * now[1] - was[1] * now[0])
    if norm(axis) <= 1e-12 and c > 0 and abs(sum(p * q for p, q in zip(d, now))) < 1e-5 and abs(norm(d) - 1.0) < 1e-5:
        return tuple(d)  # no turn asked for, and already square to it as filed: kept to the last digit
    if norm(axis) > 1e-12:
        k, s_ = unit(axis), math.sqrt(max(0.0, 1.0 - c * c))
        kd = sum(p * q for p, q in zip(k, d))
        kxd = (k[1] * d[2] - k[2] * d[1], k[2] * d[0] - k[0] * d[2], k[0] * d[1] - k[1] * d[0])
        d = tuple(d[i] * c + kxd[i] * s_ + k[i] * kd * (1.0 - c) for i in range(3))
    flat = reject(d, now)
    if norm(flat) < 1e-9:
        raise TableError("the new line runs straight along the way its section would face: give that anchor its facing as a fourth point")
    return unit(flat)


def faced_like(like: BezierPath, anchors) -> list:
    """A new curve's anchors faced as the line it is drawn like.

    Where the new line has as many anchors as `like`, each anchor takes the facing of `like`'s
    anchor of the same number; otherwise the facing of `like` at the same fraction of its
    length. That facing is carried onto the new curve as `nudge` carries a moved anchor's,
    turned no more than the new curve asks: by the smallest turn that takes the way `like`
    runs there to the way the new line runs there (for a line drawn running the same way as
    `like`, its section faces exactly as `like`'s). An anchor given its own facing keeps it,
    laid square to the curve.
    """
    bare = BezierPath(Anchor(a.co, a.handle_left, a.handle_right, None) for a in anchors)
    same = len(anchors) == len(like.anchors)
    out = []
    for i, a in enumerate(anchors):
        way = _direction(anchors, i)
        if a.depth_axis is not None:
            out.append(Anchor(a.co, a.handle_left, a.handle_right, _turned(unit(a.depth_axis), way, way)))
            continue
        if same:
            hint, was = like.anchors[i].depth_axis, _direction(like.anchors, i)
        else:
            st = like.station_at(bare._lengths[i * BezierPath.TABLE_STEPS] / bare.length * like.length)
            hint, was = st.depth_axis, st.tangent
        out.append(Anchor(a.co, a.handle_left, a.handle_right, _turned(hint, was, way)))
    return out


def _section(text: str) -> tuple[float, float]:
    try:
        width, depth = (float(v) for v in text.lower().split("x"))
    except ValueError:
        raise TableError(f"a section is its width and depth in millimetres, as 60x140, not {text!r}") from None
    if not (width > 0 and depth > 0 and math.isfinite(width) and math.isfinite(depth)):
        raise TableError(f"a section has a width and a depth above nothing, not {text!r}")
    return width / 1000.0, depth / 1000.0


@_locked
def draw(folder, line_id: str, like: str | None, anchors, module: str | None = None, section: str | tuple | None = None, word: str | None = None, depth_towards=None, by: str = "agent", facing_like: bool = False) -> list:
    """Draw a new line, and give back everything made with it.

    `anchors` are its curve as `anchors_of` reads them, in metres where the structure stands.
    It takes its section, its word (family: blade, rib, rim ...), its role and when it is there
    (its stay through the phases) from the line `like`, but not how it faces: that falls to the
    rule for a line drawn like no other, for its own curve, unless `facing_like` (then
    `faced_like`). The move's line says which. `section` (width x depth in millimetres, or
    (width_m, depth_m)) and `word` say otherwise. Its ends are square. An end on the ground's
    level gets a foot, named as `structure.ground_ends` names one. With `module`, it joins that
    module, and is drawn in every other module of the same type through each one's own placing,
    its feet with it, so that the copies stay copies.

    With no `like` (there may be no line to be like), `section` and `word` must be given, and
    the section faces as `depth_towards` says: the way the depth side faces at the start, as
    x,y,z or a word (up, middle), carried along the curve as the solids carry their frame. Not
    given, the depth lies in the curve's plane where it is planar, turned up. The move's line
    says how it faces, in the words `parts` uses.
    """
    s = read(folder)
    known = structure.things(s)
    if not isinstance(line_id, str) or not line_id or any(c in line_id for c in ' /\\"'):
        raise TableError(f"{line_id!r} is not a name a line can have: one word, no spaces or slashes")
    if line_id in known:
        raise TableError(f"{line_id!r} is already the name of something in {s.name} (one of its {known[line_id][0].replace('_', ' ')})")
    lines = {m.id: m for m in s.lines}
    if like is not None and like not in lines:
        raise TableError(f"{like!r} is not a line of {s.name}, so a new line cannot be drawn like it")
    modules = {m.get("id"): m for m in s.modules if isinstance(m, dict)}
    if module is not None and module not in modules:
        raise TableError(f"{module!r} is not a module of {s.name}: its modules are {', '.join(modules) or 'none'}")
    entry = {"by": by, "did": "draw", "line": line_id}
    if like is None:
        if section is None or not word:
            raise TableError("a line drawn like no other is given its section (--section=<width>x<depth>, in mm) and its word (--word=rib, blade, rim ...)" + (f"; or drawn --like=<a line> of {s.name}" if lines else ""))
        width, depth = _section(section) if isinstance(section, str) else tuple(float(v) for v in section)
        given = anchors_of(anchors)
        middle = tuple(modules[module]["origin_m"][:2]) if module is not None else (structure.middle_of(s, s.lines[0].id) if s.lines else None)
        path, entry["facing"] = _faced_from_nothing(given, depth_towards, middle, structure.north_deg(s))
        made = Member(line_id, "primary", width, depth, path, module, word, ())
    else:
        if depth_towards is not None and facing_like:
            raise TableError("a line drawn --facing-like another faces as that one does: --depth-towards is for one faced by its own curve")
        first = lines[like]
        width, depth = (first.width, first.depth) if section is None else _section(section) if isinstance(section, str) else tuple(float(v) for v in section)
        if facing_like:
            path = structure.path_of(faced_like(first.path, anchors_of(anchors)))
            entry["facing"] = f"faced like {like} (--facing-like)"
        else:
            middle = tuple(modules[module]["origin_m"][:2]) if module is not None else structure.middle_of(s, like)
            path, facing = _faced_from_nothing(anchors_of(anchors), depth_towards, middle, structure.north_deg(s))
            entry["facing"] = f"its section and when it is there are {like}'s, its facing its own: {facing} (--facing-like faces it as {like} does)"
        made = Member(line_id, first.role, width, depth, path, module, first.family if word is None else word, ())
    things, group, pairs, seen = _drawn(s, made, module)
    entry["faces"] = _faces_words(seen, made)
    fields = None
    if like is not None and s.line_phases.get(like) is not None:  # when it is there is like's: the new line and its copies stay as like does
        fields = {"line_phases": {**copy.deepcopy(s.line_phases), **{i: copy.deepcopy(s.line_phases[like]) for i, _ in group}}}
    return _put(folder, s, {}, entry, things, pairs, own=set(things), fields=fields)


BRANCH_OVER_M = 0.6  # how far a branch runs flank to flank with its parent before it peels away, where nothing says. A choice of this tool, not a rule
BRANCH_CLEAR_M = 0.0007  # how far a branch's flank is drawn off its parent's: inside the meetings check's touch, never into it
BRANCH_STEP_M = 0.1  # anchors along the shared stretch, this far apart, so the branch keeps to the parent's flank within a fraction of a millimetre
BRANCH_LONGER = (1.0, 1.25, 1.5, 1.75, 2.0)  # the departure's handles, as so many times a third of the run to the next point, tried in turn until its bend is within the laminate rule


BRANCH_SHIFTS_M = (0.1, 0.2, 0.3)  # how far along its parent a fork is moved, each way, to find a place where it cuts into nothing. A choice of this tool
BRANCH_INTO_M = 0.002  # a fork this far into another timber, or less, is taken as touching it, not cutting it. A choice of this tool


def _branch_places(parent: Member, asked: tuple, over: float) -> list:
    """Where a fork is tried, in order: as asked, then the other faces at that station, then each face at stations a little either way."""
    face, at = asked
    faces = [face] + [f for f in structure.SIDES if f != face]
    out = [(f, at) for f in faces]
    for shift in BRANCH_SHIFTS_M:
        for there in (at - shift, at + shift):
            if over <= there <= parent.path.length + 1e-9:
                out += [(f, round(there, 4)) for f in faces]
    return out


def _branch_clashes(s: Structure, made: Member, parent_id: str) -> list:
    """Where a fork as drawn would cut into a timber, by the meetings check's own search: each (line, how far into it, m), deepest first. The parent beside its stretch is touched, not cut, and is held to the same."""
    try:
        mine = meetings._line(made)
    except ValueError:
        return []
    out = []
    for m in s.lines:
        if m.id == made.id:
            continue
        try:
            theirs = meetings._line(m)
        except ValueError:
            continue
        reach = (mine.diag + theirs.diag) / 2.0 + mine.coarse_step + theirs.coarse_step + meetings.NEAR_M
        if min(math.dist(a.point, b.point) for a in mine.coarse for b in theirs.coarse) > reach:
            continue
        found = meetings._between(mine, theirs, meetings.NEAR_M, meetings.TOUCH_M)
        deepest = min((x["gap_m"] for x in found), default=1.0)
        if deepest < -BRANCH_INTO_M:
            out.append((m.id, -deepest))
    return sorted(out, key=lambda x: -x[1])


def _branch_side(s: Structure, parent: Member, at: float, to, side: str | None) -> str:
    """The face of the parent a branch runs on: as given (a face, or a word for one), else the one nearest the way to the target."""
    if side is not None:
        if side in structure.SIDES:
            return side
        named = structure.face_named(s, parent.id, side)
        if not named:
            raise TableError(f"{side!r} is not a face of {parent.id}: a face is depth+, depth-, width+ or width-, or said as up, down, towards-middle, away, clockwise, anticlockwise or a compass point")
        return named
    st = parent.path.station_at(at)
    d = sub(to, st.point)
    scores = {face: sign * sum(p * q for p, q in zip(d, st.depth_axis if way == "depth" else st.width_axis)) for face, (way, sign) in structure.SIDES.items()}
    return max(scores, key=scores.get)


def _branch_path(parent: Member, start: float, at: float, side: str, width: float, depth: float, then: list, longer: float) -> tuple[BezierPath, float]:
    """A branch's curve: flank to flank with the parent on `side` from `start` to `at` along it, faced as the parent there, then away through `then` (points) with no kink, its facing carried with least turn. Gives the curve and how long its shared stretch is."""
    way, sign = structure.SIDES[side]
    off = sign * ((parent.depth + depth) / 2.0 if way == "depth" else (parent.width + width) / 2.0) + sign * BRANCH_CLEAR_M
    count = max(2, math.ceil((at - start) / BRANCH_STEP_M))
    stations = [parent.path.station_at(start + (at - start) * k / count) for k in range(count + 1)]
    points = [add(st.point, tuple(c * off for c in (st.depth_axis if way == "depth" else st.width_axis))) for st in stations]
    ways = [unit(st.tangent) for st in stations]  # the flank runs the parent's own way, so the branch leaves with the parent's tangent
    ends = [points[-1]] + [tuple(p) for p in then]
    anchors = []
    for k, (q, w, st) in enumerate(zip(points, ways, stations)):
        h_in = math.dist(q, points[k - 1]) / 3.0 if k else 0.0
        h_out = math.dist(q, points[k + 1]) / 3.0 if k < count else longer * math.dist(q, ends[1]) / 3.0
        anchors.append(Anchor(q, sub(q, tuple(c * h_in for c in w)), add(q, tuple(c * h_out for c in w)), unit(reject(st.depth_axis, w))))
    for k in range(1, len(ends)):
        q = ends[k]
        w = unit(sub(ends[k + 1], ends[k - 1])) if k + 1 < len(ends) else unit(sub(q, ends[k - 1]))
        if k + 1 == len(ends):  # the end: its way the departure's (or the last point's) mirrored about the chord, so the bend is shared out along the run as an arc's is, not all at one end
            before = ways[-1] if k == 1 else unit(sub(ends[k - 1], ends[k - 2]))
            c = unit(sub(q, ends[k - 1]))
            dot_tc = sum(x * y for x, y in zip(before, c))
            mirrored = tuple(2.0 * dot_tc * y - x for x, y in zip(before, c))
            w = unit(mirrored) if norm(mirrored) > 1e-9 and dot_tc > 0 else w
        h_in = (longer if k == 1 else 1.0) * math.dist(q, ends[k - 1]) / 3.0
        h_out = math.dist(q, ends[k + 1]) / 3.0 if k + 1 < len(ends) else 0.0
        anchors.append(Anchor(q, sub(q, tuple(c * h_in for c in w)), add(q, tuple(c * h_out for c in w)), None))
    # the facing beyond the departure: carried on from the departure's with the least turn, as draw carries a line's
    bare = BezierPath(Anchor(a.co, a.handle_left, a.handle_right, None) for a in anchors)
    lengths = [bare._lengths[i * BezierPath.TABLE_STEPS] for i in range(len(anchors))]
    out, d, was, done = list(anchors[:count + 1]), anchors[count].depth_axis, _direction(anchors, count), lengths[count]
    step = max(bare.length / 200.0, 0.005)
    for i in range(count + 1, len(anchors)):
        while done + step < lengths[i]:
            done += step
            now = unit(bare.velocity(*bare._locate(done)))
            d, was = _turned(d, was, now), now
        w = _direction(anchors, i)
        d, was, done = _turned(d, was, w), w, max(done, lengths[i])
        out.append(Anchor(anchors[i].co, anchors[i].handle_left, anchors[i].handle_right, d))
    return structure.path_of(out), lengths[count]


def _too_tight(member: Member, beyond: float, book) -> list:
    """Where, past `beyond` along it, a line bends tighter than its own laminate rule allows: [(way, radius m, the least its rule allows m)]; [] where it does not, or where there is no book to say."""
    if book is None:
        return []
    found = making.laminate(member, book)
    along = making.bends(member)
    out = []
    for way, word, standard, _ in making.WAYS:  # each way by its own rule, at each step past the departure
        size = getattr(member, word)
        bad = [p for p in along if p["s"] > beyond + 1e-6 and p[way] > 1e-9 and making.boards(1.0 / p[way] - size / 2.0, size, book.value(standard), book)["says"] == "no"]
        if bad:
            out.append((word, min(1.0 / p[way] for p in bad), found[way].get("least_radius_m")))
    return out


@_locked
def branch(folder, line_id: str, parent_at: str, to, over_m: float | None = None, side: str | None = None, section=None, via=None, by: str = "agent", book: Book | None = None) -> list:
    """A fork: a new line that runs flank to flank with its parent from (m - over) to m along it, faced as the parent there, then peels away with no kink to `to` (through `via`).

    Its flank is drawn BRANCH_CLEAR_M off the parent's, never into it. The shared stretch is
    stated as a meeting, bound over `over_m`, made in the shop, in the same move, so `remove
    --with` (or `back`) takes both. Where the departure would bend tighter than the branch's own
    laminate rule allows, its first handle is lengthened until it does not, and the line says so.
    In a module, it is drawn in every copy, its meeting with it.
    """
    s = read(folder)
    parent_id, _, at_text = str(parent_at).partition("@")
    lines = {m.id: m for m in s.lines}
    if parent_id not in lines:
        raise TableError(f"{parent_id!r} is not a line of {s.name}: a branch is given <parent>@<m along it>")
    try:
        at = float(at_text)
    except ValueError:
        raise TableError(f"a branch leaves its parent at <parent>@<m along it>, not {parent_at!r}") from None
    parent = structure.as_filed(lines[parent_id])
    over = BRANCH_OVER_M if over_m is None else float(over_m)
    if not 0.0 < over <= at <= parent.path.length + 1e-9:
        raise TableError(f"{parent_id} runs {parent.path.length:.3f} m: a branch leaving it at {at:g} m after running {over:g} m beside it starts {at - over:g} m along it, which is off it")
    point = lambda v: tuple(float(c) for c in (v.split(",") if isinstance(v, str) else v))  # noqa: E731
    try:
        target = point(to)
        then = ([point(via)] if via is not None else []) + [target]
        assert all(len(p) == 3 for p in then)
    except (ValueError, AssertionError, TypeError):
        raise TableError("--to= and --via= are points, x,y,z in metres") from None
    width, depth = (parent.width, parent.depth) if section is None else _section(section) if isinstance(section, str) else tuple(float(v) for v in section)
    face = _branch_side(s, parent, at, target, side)
    book = book or book_of_making()

    def drawn_at(face, at):
        shown, tries = None, []
        for longer in BRANCH_LONGER:
            path, shared = _branch_path(parent, at - over, at, face, width, depth, then, longer)
            made = Member(line_id, parent.role, width, depth, path, None, parent.family, ())
            tight = _too_tight(made, shared, book)
            if shown is None:
                shown = tight
            tries.append((sum(max(0.0, (least or 0.0) - r) for _, r, least in tight), longer, path, shared, made, tight))
            if not tight:
                break
        return (shown,) + min(tries, key=lambda x: (x[0], x[1]))[1:]  # within the rule, or else the nearest to it

    asked = (face, at)
    clear, nearest, first_clash = None, None, None
    module_here = structure.home(s)[parent_id]["id"] if parent_id in structure.home(s) else None
    for face_here, at_here in _branch_places(parent, asked, over):  # what it would make, and its copies in the other modules, is put through the meetings check before it is written
        shown, longer, path, shared, made, tight = drawn_at(face_here, at_here)
        try:
            _, drawn_group, _, seen_then = _drawn(s, _replace(made, parent=module_here), module_here)
        except (TableError, StructureError, KeyError):
            drawn_group, seen_then = [(line_id, 1)], None
        if seen_then is None:
            clashes = _branch_clashes(s, made, parent_id)
        else:
            new_lines = {m.id: m for m in seen_then.lines if m.id in {i for i, _ in drawn_group}}
            clashes, said_pairs = [], set()
            for new_id, new_line in new_lines.items():
                for other, depth in _branch_clashes(seen_then, new_line, parent_id):
                    pair = frozenset((new_id, other))
                    if pair not in said_pairs:
                        said_pairs.add(pair)
                        clashes.append((other if new_id == line_id else f"{other} (from its copy {new_id})", depth))
        if first_clash is None:
            first_clash = clashes
        if not clashes:
            clear = (face_here, at_here)
            break
        worst = sum(d for _, d in clashes)
        if nearest is None or worst < nearest[0]:
            nearest = (worst, face_here, at_here, clashes)
    if clear is None:
        _, f, a_m, clashes = nearest
        raise TableError(f"{line_id} would cut into " + ", ".join(f"{o} by {d * 1000:.0f} mm" for o, d in first_clash) + f" on {parent_id}'s {face} face at {at:g} m, and no other face, nor any station within {BRANCH_SHIFTS_M[-1]:g} m, is clear (this tool's own reach). "
                         f"The nearest: python -m bower.table branch {folder} {line_id} {parent_id}@{a_m:g} --to={','.join(f'{c:g}' for c in target)} --side={f}" + (f" --via={','.join(f'{c:g}' for c in then[0])}" if via is not None else "")
                         + f" (still into " + ", ".join(f"{o} by {d * 1000:.0f} mm" for o, d in clashes) + "); or move --to, or give --via")
    moved_to = None if clear == asked else clear
    if moved_to is not None:
        face, at = moved_to
    homes = structure.home(s)
    module = homes[parent_id]["id"] if parent_id in homes else None
    known = structure.things(s)
    if line_id in known or not line_id or any(c in line_id for c in ' /\\"'):
        raise TableError(f"{line_id!r} is already the name of something in {s.name}, or not a name a line can have")
    made = _replace(made, parent=module)
    things, group, pairs, seen = _drawn(s, made, module)
    meeting_id = _free(f"{line_id}.bound", set(known) | set(things))
    meeting = {"id": meeting_id, "joins": [{"line": parent_id, "at_m": round(at - over / 2.0, 4)}, {"line": line_id, "at_m": round(shared / 2.0, 4)}], "what": "bound", "over_m": over, "made": "shop"}
    met, met_pairs = _stated_with_copies(seen, meeting)
    things.update(met)
    if met_pairs is not None:
        pairs = met_pairs
    looks = structure.faces(s, parent_id, at)["faces"][face]
    if moved_to is not None:
        words_moved = (f"; it was asked on {parent_id}'s {asked[0]} face at {asked[1]:g} m, where it would cut into " + ", ".join(f"{o} by {d * 1000:.0f} mm" for o, d in first_clash)
                       + f", so it was drawn on the {face} face at {at:g} m, the first place near that is clear")
    else:
        words_moved = ""
    words = (f"branched {line_id} from {parent_id}: flank to flank on its {face} face ({looks['compass']}) from {at - over:.2f} to {at:.2f} m along it, faced as {parent_id} there, "
             f"then away with no kink to ({', '.join(f'{c:g}' for c in target)})" + (f" through ({', '.join(f'{c:g}' for c in then[0])})" if via is not None else ""))
    if book is None:
        words += "; there is no book of making figures here, so its departure was not set against its laminate rule"
    elif shown and longer > 1.0 and not tight:
        words += f"; its departure was lengthened ({longer:g} times) because it would have bent to {shown[0][1]:.2f} m in its {shown[0][0]}, tighter than its own laminate rule allows ({shown[0][2]:.2f} m)"
    elif tight:
        words += (f"; {'even lengthened ' + format(longer, 'g') + ' times, ' if longer > 1.0 else ''}it bends to {tight[0][1]:.2f} m in its {tight[0][0]} past the departure, tighter than its own laminate rule allows ({tight[0][2]:.2f} m)"
                  + ("" if longer > 1.0 else ", and lengthening its departure did not ease it") + ": move --to further off, or give --via")
    else:
        words += "; its departure is within its own laminate rule"
    words += words_moved
    words += f"; stated the stretch as {meeting_id}, bound over {over:g} m, made in the shop" + (f", with its copies {', '.join(i for i in met if i != meeting_id)}" if len(met) > 1 else "")
    if len(group) > 1:
        words += f"; drawn in each copy of {module} too: {', '.join(i for i, _ in group[1:])}"
    return _put(folder, s, {}, {"by": by, "did": "branch", "line": line_id, "words": words}, things, pairs, own=set(things))


GROW_SCRIPT = voices.REPO_ROOT / "drawings-in-code" / "table" / "grow.mjs"  # the plants' own grow, run as it is
PLANT_LIBRARY = voices.REPO_ROOT / "Horti-code-ture" / "node_modules"  # the simulator's installs, which the grow reads
GROW_NOT_CHECKED = 3  # grow.mjs --check's exit code where the simulator could not be asked (0 accepted, 1 refused, its words printed)


def grow(folder, options=(), out=None) -> int:
    """Grow the folder's planting with the plants' own grow (node drawings-in-code/table/grow.mjs <folder>), its lines passed through as they come, then ask the plants' voice again so its grown answers (what the run hides and shades) are of this run.

    Not a move of the design: structure.json is not touched and no journal line is written. Refused, in words, where Node or the plant library is not installed. Gives back the grow's exit code."""
    import subprocess

    out = out or sys.stdout
    folder = Path(folder)
    read(folder)  # a working folder, or refused in words
    node = shutil.which("node")
    if node is None:
        raise TableError("Node is not installed here (no node on the path), so the planting cannot be grown: install Node 24, then grow again")
    if not GROW_SCRIPT.exists():
        raise TableError(f"the plants' grow is not in this checkout ({GROW_SCRIPT}), so the planting cannot be grown")
    if not PLANT_LIBRARY.exists():
        raise TableError("the plant library is not installed (Horti-code-ture/node_modules is missing), so the planting cannot be grown: run npm install in Horti-code-ture first")
    name = json.loads((folder / structure.STRUCTURE_FILE).read_text(encoding="utf-8")).get("name") or folder.name
    check = "--check" in options  # a dry run: the simulator's own check of the planting plan, nothing grown (under a second)
    if check:
        print(f"Checking {folder.name}'s planting with the simulator: nothing is grown.", file=out, flush=True)
    else:
        print(f"Growing {folder.name}: a heavy job of some minutes (run one at a time on this laptop). The run is written to drawings-in-code/scenes/{Path(str(name)).name}/bonds/. Nothing in the design is changed.", file=out, flush=True)
    done = subprocess.Popen([node, str(GROW_SCRIPT), str(folder.resolve()), *options], cwd=str(voices.REPO_ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace")
    for line in done.stdout:
        print(line.rstrip("\r\n"), file=out, flush=True)
    code = done.wait()
    if check:  # its own words say accepted or refused, and why: nothing more is said of a refusal, and no voice is asked
        if code == GROW_NOT_CHECKED:
            print("Not checked: the simulator could not be asked (no plant library installed), so nothing is known of whether the plan would be accepted.", file=out)
        elif code == 0:
            print(f"The simulator would accept this planting: python -m bower.table grow {folder} grows it.", file=out)
        return code
    if code != 0:
        print(f"The grow stopped (exit code {code}): the plants' voice was not asked again.", file=out)
        return code
    _grown_kept(folder)
    plants = {v: voices.VOICES[v] for v in ("plants",) if v in voices.VOICES}
    voices.ask(folder, plants, read(folder))
    print("Asked the plants' voice again, so what the grown run hides and shades is of this run: python -m bower.table look shows it.", file=out)
    return 0


def _drawn(s: Structure, made: Member, module: str | None) -> tuple[dict, list, dict | None, Structure]:
    """A new line as a move puts it: with a foot at each end on the ground, and, with `module`, joined to it and drawn in every other module of its type, its feet with it. Gives (things for `_put`, the line and its copies as a group, which is whose copy or None, the structure as it would then be)."""
    known = structure.things(s)
    modules = {m.get("id"): m for m in s.modules if isinstance(m, dict)}
    line_id, path = made.id, made.path
    level = s.site.get("ground", {}).get("level_m", 0.0) if isinstance(s.site, dict) else 0.0
    taken = set(known) | {line_id}
    things, group = {line_id: ("lines", made, None)}, [(line_id, 1)]
    feet = []
    for foot in structure.ground_ends([made], level):
        foot["id"] = _free(foot["id"], taken)
        taken.add(foot["id"])
        feet.append(foot)
        things[foot["id"]] = ("feet", foot, None)
    joined = {}
    if module is not None:
        here = modules[module]
        joined[module] = [line_id] + [f["id"] for f in feet]
        for there in s.modules:
            if not isinstance(there, dict) or there is here or there.get("type") != here.get("type"):
                continue
            copy_id = _copy_id(line_id, module, there["id"], taken)
            taken.add(copy_id)
            carried = structure.as_filed(_replace(made, id=copy_id, parent=there["id"], path=_carried(path, here, there, 1)))
            things[copy_id] = ("lines", carried, None)
            group.append((copy_id, 1))
            joined[there["id"]] = [copy_id]
            for foot in feet:
                foot_id = _copy_id(foot["id"], line_id, copy_id, taken)
                taken.add(foot_id)
                end = carried.path.anchors[0 if foot["end"] == "start" else -1].co
                things[foot_id] = ("feet", {"id": foot_id, "line": copy_id, "end": foot["end"], "at_m": list(end), "detail": None}, None)
                joined[there["id"]].append(foot_id)
    for module_id, ids in joined.items():
        things[module_id] = ("modules", {**modules[module_id], "members": list(modules[module_id]["members"]) + ids}, None)
    pairs = None
    if len(group) > 1:
        pairs = _pairs(s)
        _regroup(pairs, group)
    feet_all = [x[1] for x in things.values() if x[0] == "feet"]
    seen = _replace(s, lines=s.lines + [x[1] for x in things.values() if x[0] == "lines"], feet=s.feet + feet_all, modules=[things[m["id"]][1] if isinstance(m, dict) and m.get("id") in things else m for m in s.modules],
                    made={**s.made, "table": {**(s.made.get("table") or {}), "copies": pairs if pairs is not None else _pairs(s)}})
    return things, group, pairs, seen


def _faces_words(s: Structure, line) -> str:
    """How a line's section faces, in the words parts uses: by the middle and the compass where it is in a module, by the compass alone where it is not."""
    told = structure.faces(s, line)
    homed = (line if isinstance(line, str) else line.id) in structure.home(s)

    def looks(face):
        said = told["faces"][face]
        return f"{_short(said['word'])} ({said['compass']})" if homed else said["compass"]
    return f"its depth+ face looks {looks('depth+')} and its width+ face {looks('width+')} at its middle" + "".join(
        f"; {face} turns {x['deg']:g} deg, {(_short(x['start']) if homed else x['start_compass'])} at the start to {(_short(x['end']) if homed else x['end_compass'])} at the end" for face, x in told["turns"].items() if face in ("depth+", "width+")) + _north_said(s)


def _faced_from_nothing(anchors, towards, middle, north_deg: float = 0.0) -> tuple[BezierPath, str]:
    """A curve faced with nothing to be like: the depth side facing `towards` at its start (x,y,z, or up, or middle: level towards `middle`), carried along the curve with the least turn; not given, in the curve's plane where it is planar, turned up. Gives back the curve and how its facing was chosen, in words."""
    bare = BezierPath(Anchor(a.co, a.handle_left, a.handle_right, None) for a in anchors)
    start, way0 = bare.anchors[0].co, _direction(anchors, 0)
    said = None
    if towards is None:
        points = [bare.point(*bare._locate(bare.length * k / 40.0)) for k in range(41)]
        normal = None
        for q in points[1:]:
            for r in points[2:]:
                n = _cross3(sub(q, points[0]), sub(r, points[0]))
                if norm(n) > 1e-6 * max(1.0, bare.length) ** 2 and (normal is None or norm(n) > norm(normal)):
                    normal = n
        planar = normal is not None and all(abs(sum(a * b for a, b in zip(unit(normal), sub(q, points[0])))) < 0.002 for q in points)
        if planar and normal is not None:
            hint = _cross3(unit(normal), way0)
            inside = sub(tuple((a + b) / 2.0 for a, b in zip(points[0], points[-1])), points[20])  # from the curve's middle to its chord's: the inside of its bend
            hint = hint if sum(a * b for a, b in zip(hint, inside)) >= 0 else tuple(-c for c in hint)
            said = "its depth in the plane of its curve, its depth+ face on the inside of the bend"
        else:
            hint, said = (0.0, 0.0, 1.0), "its depth turned up at its start (its curve is not in one plane: give --depth-towards to say otherwise)"
    elif isinstance(towards, str) and towards.strip().lower() == "up":
        hint, said = (0.0, 0.0, 1.0), "its depth turned up at its start"
    elif isinstance(towards, str) and towards.strip().lower() in structure.COMPASS:
        bearing = math.radians(structure.COMPASS.index(towards.strip().lower()) * 45.0 + north_deg)
        hint, said = (math.sin(bearing), math.cos(bearing), 0.0), f"its depth turned {towards.strip().lower()} at its start"
    elif isinstance(towards, str) and towards.strip().lower() == "middle":
        if middle is None:
            raise TableError("there is no middle yet to face towards: no module and no other line. Give --depth-towards=x,y,z or up")
        hint, said = (middle[0] - start[0], middle[1] - start[1], 0.0), "its depth turned towards the middle at its start"
    else:
        try:
            hint = tuple(float(v) for v in (towards.split(",") if isinstance(towards, str) else towards))
            assert len(hint) == 3
        except (ValueError, AssertionError, TypeError):
            raise TableError(f"--depth-towards is x,y,z or up or middle, not {towards!r}") from None
        said = f"its depth turned towards ({', '.join(f'{v:g}' for v in hint)}) at its start"
    flat = reject(hint, way0)
    if norm(flat) < 1e-6:
        flat = reject((1.0, 0.0, 0.0) if abs(way0[2]) > 0.9 else (0.0, 0.0, 1.0), way0)
        said += ", which is the way the line runs, so it faces square to that instead"
    # carried along the curve with the least turn, as the solids carry their frame
    out, d, was, done = [], unit(flat), way0, 0.0
    lengths = [bare._lengths[i * BezierPath.TABLE_STEPS] for i in range(len(anchors))]
    step = max(bare.length / 200.0, 0.005)
    for i, a in enumerate(anchors):
        while done + step < lengths[i]:
            done += step
            now = unit(bare.velocity(*bare._locate(done)))
            d, was = _turned(d, was, now), now
        way = _direction(anchors, i)
        d, was, done = _turned(d, was, way), way, max(done, lengths[i])
        out.append(Anchor(a.co, a.handle_left, a.handle_right, d))
    return structure.path_of(out), said


def _cross3(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _hanging(s: Structure, gone_lines: set) -> dict:
    """What hangs on these lines, by kind: what would be left naming something not there were they taken away.

    feet       at their ends (theirs, and always go with them)
    cables     strung along them, or spanned to them
    members    living members along them or along those cables, and those that grow on from those
    bonds      to them, or to those members
    meetings   stated between them and another timber, or two of them
    sensors    on them, on those members or on those bonds
    plants     that climb them or those cables: each with what it would climb once they are gone
    modules    that list any of these, each with what it would then list
    """
    feet = [f["id"] for f in s.feet if isinstance(f, dict) and f.get("line") in gone_lines]
    cables = [c["id"] for c in s.cables if isinstance(c, dict) and (c.get("line") in gone_lines or any(isinstance(e, dict) and e.get("line") in gone_lines for e in c.get("ends") or []))]
    along = gone_lines | set(cables)
    members = [m["id"] for m in s.living_members if isinstance(m, dict) and m.get("along") in along]
    grown = True
    while grown:  # a member that grows on from one that goes has nothing to grow from
        more = [m["id"] for m in s.living_members if isinstance(m, dict) and m.get("after") in members and m["id"] not in members]
        members += more
        grown = bool(more)
    bonds = [b["id"] for b in s.bonds if isinstance(b, dict) and any(isinstance(e, dict) and (e.get("line") in gone_lines or e.get("living") in members) for e in b.get("joins") or [])]
    climbed = along
    plants = {p["id"]: [step for step in p.get("climbs") or [] if step not in climbed] for p in s.plants if isinstance(p, dict) and any(step in climbed for step in p.get("climbs") or [])}
    meetings = [m["id"] for m in s.meetings if isinstance(m, dict) and any(isinstance(e, dict) and e.get("line") in gone_lines for e in m.get("joins") or [])]
    passes = [p["id"] for p in s.passes if isinstance(p, dict) and any(isinstance(e, dict) and e.get("line") in gone_lines for e in p.get("joins") or [])]
    sensors = [x["id"] for x in s.sensors if isinstance(x, dict) and x.get("on") in gone_lines | set(members) | set(bonds)]
    ties = [t["id"] for t in s.ties if isinstance(t, dict) and t.get("line") in gone_lines]
    containers = [c["id"] for c in s.containers if isinstance(c, dict) and (c.get("on") or {}).get("line") in gone_lines]
    routes = [r["id"] for r in s.routes if isinstance(r, dict) and any(isinstance(x, dict) and x.get("line") in gone_lines for x in r.get("along") or [])]
    gone = gone_lines | set(feet) | set(cables) | set(members) | set(bonds) | set(meetings) | set(passes) | set(sensors) | set(ties) | set(containers) | set(routes)
    modules = {m["id"]: [x for x in m["members"] if x not in gone] for m in s.modules if isinstance(m, dict) and isinstance(m.get("members"), list) and any(x in gone for x in m["members"])}
    return {"feet": feet, "cables": cables, "members": members, "bonds": bonds, "meetings": meetings, "passes": passes, "sensors": sensors, "ties": ties, "containers": containers, "routes": routes, "plants": plants, "modules": modules}


@_locked
def remove(folder, line_id: str, take_with: bool = False, by: str = "agent") -> list:
    """Take a line away, and give back everything taken or changed with it.

    Its feet are its own and go with it. Refused, in words naming them, while anything else
    hangs on it (`_hanging`), or while it is in a module. With `take_with` it takes all of
    those with it, and its copies in other modules with theirs: the cables, the living members
    and the bonds go; each plant that climbed any of it is left climbing the rest of what it
    climbs, and goes too where that is nothing and no living member of it is left; each module
    lists what is left of it. One journal entry, which `back` takes back whole.
    """
    s = read(folder)
    lines = {m.id: m for m in s.lines}
    if line_id not in lines:
        raise TableError(f"{line_id!r} is not a line of {s.name}")
    pairs = _pairs(s)
    copies = [other for other, _ in pairs.get(line_id, ()) if other in lines]
    hangs = _hanging(s, {line_id})
    if not take_with:
        told = []
        for kind, words in (("cables", "cables strung on it"), ("members", "living members along it"), ("bonds", "bonds to it or to those members"), ("meetings", "meetings stated with it"), ("passes", "passes stated with it"), ("sensors", "sensors on it or on those"), ("ties", "ties holding it to a block"), ("containers", "containers hung on it"), ("routes", "routes along it")):
            if hangs[kind]:
                told.append(f"{words}: {', '.join(hangs[kind])}")
        if hangs["plants"]:
            told.append(f"plants that climb it: {', '.join(hangs['plants'])}")
        if hangs["modules"]:
            told.append(f"it is in module {', '.join(hangs['modules'])}" + (f", and has copies in the other modules of its type ({', '.join(copies)})" if copies else ""))
        if told:
            raise TableError(f"{line_id} cannot be removed while things hang on it: " + "; ".join(told) + ". Take them away first, or remove it with --with to take them all (and its copies) with it")
    gone_lines = {line_id} | (set(copies) if take_with else set())
    hangs = _hanging(s, gone_lines)
    trained = {m.get("plant") for m in s.living_members if isinstance(m, dict) and m.get("id") not in hangs["members"]}
    things = {}
    for kind, ids in (("sensors", hangs["sensors"]), ("living_members", hangs["members"]), ("bonds", hangs["bonds"]), ("meetings", hangs["meetings"]), ("passes", hangs["passes"]), ("cables", hangs["cables"]), ("feet", hangs["feet"]), ("ties", hangs["ties"]), ("containers", hangs["containers"]), ("routes", hangs["routes"])):
        things.update({i: (kind, None, None) for i in ids})
    in_gone = [p["id"] for p in s.plants if isinstance(p, dict) and p.get("bed") in hangs["containers"]]
    if in_gone:
        raise TableError(f"{line_id} cannot be removed while plants are planted in a container on it ({', '.join(hangs['containers'])}): {', '.join(in_gone)}. Unplant them first, or plant them in a bed")
    for r in s.routes:  # a route left serving a container that goes serves it no longer
        if isinstance(r, dict) and r.get("id") not in hangs["routes"] and any(x in hangs["containers"] for x in r.get("serves") or []):
            things[r["id"]] = ("routes", {**r, "serves": [x for x in r["serves"] if x not in hangs["containers"]]}, None)
    plants = {p["id"]: p for p in s.plants if isinstance(p, dict)}
    for plant_id, left in hangs["plants"].items():
        things[plant_id] = ("plants", None if not left and plant_id not in trained else {**plants[plant_id], "climbs": left}, None)
    gone = set(things) - {i for i, (_, thing, _) in things.items() if thing is not None}
    modules = {m["id"]: m for m in s.modules if isinstance(m, dict)}
    for module_id, left in hangs["modules"].items():
        things[module_id] = ("modules", {**modules[module_id], "members": [x for x in left if x not in gone]}, None)
    for i in sorted(gone_lines, key=[m.id for m in s.lines].index):
        things[i] = ("lines", None, None)
    gone |= gone_lines
    pairs = {thing: [pair for pair in likes if pair[0] not in gone] for thing, likes in pairs.items() if thing not in gone}
    pairs = {thing: likes for thing, likes in pairs.items() if likes}
    stays_now = {k: v for k, v in s.line_phases.items() if k not in gone_lines}  # when a line is there goes with it
    fields = {"line_phases": stays_now} if len(stays_now) != len(s.line_phases) else None
    return _put(folder, s, {}, {"by": by, "did": "remove", "line": line_id}, things, pairs, fields=fields)


def _carried_meeting(s: Structure, meeting: dict, pairs: dict, homes: dict, lines: dict) -> list:
    """A stated meeting as each of its copies: between the copies of its two lines in each other module where both have one. Each (its joins there, the module, the meeting's module).

    Only a meeting whose two lines are in one module has copies. A distance along a copy drawn
    from its other end is measured from that end, so it is the same place on the timber.
    """
    if (structure.meeting_faults if "what" in meeting else structure.pass_faults)(meeting, lines):  # a pass (no "what") is carried as a meeting is
        return []
    ends = meeting["joins"]
    here = [homes.get(end["line"]) for end in ends]
    if any(m is None for m in here) or here[0]["id"] != here[1]["id"]:
        return []
    by_module = []
    for end in ends:
        moved = {}
        for other, sense in pairs.get(end["line"], ()):
            if other in lines and other in homes and homes[other]["id"] != here[0]["id"]:
                moved.setdefault(homes[other]["id"], {"line": other, "at_m": end["at_m"] if sense > 0 else round(lines[other].path.length - end["at_m"], 6)})
        by_module.append(moved)
    return [([by_module[0][m], by_module[1][m]], m, here[0]["id"]) for m in by_module[0] if m in by_module[1]]


def _paired_meetings(s: Structure, pairs: dict) -> dict:
    """Which stated meeting is whose copy, read off a structure whose modules are true copies."""
    homes, lines = structure.home(s), {m.id: structure.as_filed(m) for m in s.lines}
    stated = [m for m in s.meetings if isinstance(m, dict) and isinstance(m.get("id"), str)]
    found = {}
    for meeting in stated:
        for joins, _, _ in _carried_meeting(s, meeting, pairs, homes, lines):
            other = next((m for m in stated if m is not meeting and m.get("what") == meeting.get("what") and len(m.get("joins") or []) == 2
                          and all(e.get("line") == f["line"] and isinstance(e.get("at_m"), (int, float)) and abs(e["at_m"] - f["at_m"]) <= structure.COPY_WITHIN_M for e, f in zip(m["joins"], joins))), None)
            if other is not None:
                found.setdefault(meeting["id"], []).append([other["id"], 1])
    return found


UNCUT = "none"  # a binding's "cut" when it is bound as the two lie, nothing cut: as pieces.UNCUT reads it (not imported here: pieces brings numpy)
CLEAR = "-"  # a value given as this, on a move that restates a thing already there, takes that value away; anything not given again is kept

KEPT_NAMES = {"cut_share": "cut", "uncut": "nothing cut (bound as they lie)", "anchor": "anchor","with": "bolts", "count": "bolt count", "holds": "how it holds", "why": "why", "made": "where it is made", "over_m": "length bound",
              "note": "note", "by": "year", "least": "least", "most": "most", "as": "figures as shares", "side": "side", "size_mm": "size", "from": "from", "until": "until",
              "until_bond": "until bond", "base_m": "underside", "turned": "turn", "headroom_m": "headroom", "point": "point on the block", "lens_mm": "lens", "year": "year",
              "season": "season", "at_m": "station", "diameter_mm": "diameter", "serves": "what it serves", "what": "words", "shoe": "shoe", "volume_l": "volume",
              "from_m": "start", "fit": "notch fit", "to_m": "end", "gap_m": "gap", "after": "after", "tie_every_m": "ties every", "counts": "target", "how": "how", "held_by": "held by",
              "bark": "bark", "plan": "plan", "fixing": "fixing", "surface": "surface", "through": "through", "opening_m": "opening", "months": "months"}


def _keep_unsaid(thing: dict, had: dict | None, keys, clear=()) -> list:
    """A thing restated in place: each of `keys` that it was given before and is not given now (absent or None) is kept from `had`, unless named in `clear` (given as "-"), which takes it away. Gives back the keys kept, in order."""
    kept = []
    for k in keys:
        if k in clear:
            thing.pop(k, None)
        elif had and had.get(k) is not None and thing.get(k) is None:
            thing[k] = copy.deepcopy(had[k])
            kept.append(k)
    return kept


def _kept_value(k: str, v, thing: dict | None = None) -> str:
    if k in ("why", "note", "what"):  # words: named, not repeated
        return ""
    if k == "uncut":  # a binding's nothing cut, named whole by KEPT_NAMES
        return ""
    if k == "anchor":  # a tie's anchor, kept as its "with"
        return str((thing or {}).get("with") or "")
    if k == "cut_share" and isinstance(v, (int, float)):
        return {0.5: "half and half", 1.0: "all out of the first", 0.0: "all out of the second"}.get(float(v), f"{v * 100:.0f}% out of the first")
    if k == "with" and thing and thing.get("count"):
        return f"{thing['count']} x {v}"
    if isinstance(v, float):
        return f"{v:g}"
    if isinstance(v, (list, tuple)) and all(isinstance(x, (str, int, float)) for x in v):
        return ",".join(f"{x:g}" if isinstance(x, float) else str(x) for x in v)
    if isinstance(v, dict):
        return ""
    return str(v)


def _kept_words(kept: list, thing: dict, gone=()) -> str:
    """What a restating move kept, and what it took away, in words: 'kept as it was: cut 0.5, bolts B-M12 (give one as - to take it away)'."""
    said = []
    if kept:
        order = ["cut_share", "with"]
        kept = sorted(kept, key=lambda k: order.index(k) if k in order else len(order))
        said.append("kept as it was: " + ", ".join(f"{KEPT_NAMES.get(k, k.replace('_', ' '))}" + (f" {_kept_value(k, thing.get(k), thing)}" if _kept_value(k, thing.get(k), thing) else "") for k in kept)
                    + " (give one as --<name>=- to take it away)")
    if gone:
        said.append("taken away: " + ", ".join(gone))
    return "; ".join(said)


def _cleared(given: dict) -> set:
    """The options given as "-": taken out of `given`, and their names given back."""
    out = {k for k, v in given.items() if v == CLEAR}
    for k in out:
        given.pop(k)
    return out


def _end_on_line(text: str) -> dict:
    """A meeting's end as typed: <line>@<at_m>."""
    line, _, at = text.rpartition("@")
    try:
        return {"line": line, "at_m": float(at)}
    except ValueError:
        raise TableError(f"a meeting's end is <line>@<metres along it>, not {text!r}") from None


@_locked
def join(folder, meeting_id: str, ends, what: str, over_m: float | None = None, by: str = "agent", note: str | None = None, made: str | None = None, cut_share: float | None = None, with_: str | None = None, count: int | None = None, holds: str | None = None, why: str | None = None, clear=(), fit: str | None = None, uncut: str | None = None) -> list:
    """State a meeting, or change one: what holds two timbers together, at a distance along each (`ends`, two {"line", "at_m"}). Give back the meetings made.
    `uncut` ("yes"; "clear" or "-" takes it off): a binding bound as the two lie, with nothing cut ("cut": "none" on the meeting, pieces.UNCUT), as a strap or a lashing; kept when given again.

    Between two lines of one module, it is stated in every other module of the type where both
    have copies, as a bond is. A meeting that does not hold together (a line not there, an end
    off its line, a word not one of lap, bolted, bound, splice) is refused, in words. Timbers
    that are far apart are not: the meetings check says so.
    """
    s = read(folder)
    _new_or_same(s, meeting_id, "meetings")
    clear = set(clear or ())
    thing = {"id": meeting_id, "joins": [{"line": end["line"], "at_m": end["at_m"]} for end in ends], "what": what}
    if over_m is not None:
        thing["over_m"] = over_m
    if made is not None:
        thing["made"] = made
    was = next((m for m in s.meetings if isinstance(m, dict) and m.get("id") == meeting_id), None) or {}
    kept, gone = [], []
    if with_ is None and count is None and was.get("with") and "with" not in clear:  # given again, a bolt, how it holds and why are kept unless said
        with_, count = was["with"], (None if "count" in clear else was.get("count"))
        kept.append("with")
    if holds is None and was.get("holds") and "holds" not in clear:
        holds, _ = was["holds"], kept.append("holds")
    if why is None and was.get("why") and "why" not in clear:
        why, _ = was["why"], kept.append("why")
    if note is None and was.get("note") and "note" not in clear:
        note, _ = was["note"], kept.append("note")
    if cut_share is None and was.get("cut_share") is not None and "cut_share" not in clear:
        if what == "lap":
            names = [e.get("line") for e in was.get("joins") or []]
            flipped = len(names) == 2 and names[0] != names[1] and names == [end["line"] for end in reversed(ends)]
            cut_share = round(1.0 - was["cut_share"], 6) if flipped else was["cut_share"]  # the share is of the first timber named
            kept.append("cut_share")
        else:
            gone.append(f"its cut ({_cut_words(was)}), since only a lap is cut")
    if fit is None and was.get("fit") and "fit" not in clear:
        if what == "lap":
            fit = was["fit"]
            kept.append("fit")
        else:
            gone.append(f"its notch's fit ({was['fit']}), since only a lap has a notch")
    if fit is not None:
        thing["fit"] = fit
    if uncut not in (None, "yes", "clear", CLEAR):
        raise TableError(f"{meeting_id}: --uncut is yes or clear (- also clears it), not {uncut!r}")
    if uncut == "yes":
        if what != "bound":
            raise TableError(f"{meeting_id}: --uncut is said only of a binding (--what=bound): only a binding is bound as the two lie, with nothing cut")
        if with_ is not None or count is not None:
            raise TableError(f"{meeting_id}: a binding with nothing cut has no bolt through it: leave out --with and --count (or --with=- to take the bolt off)")
        thing["cut"] = UNCUT
    elif uncut is None and was.get("cut") == UNCUT and "uncut" not in clear:
        if what == "bound" and with_ is None:
            thing["cut"] = UNCUT
            kept.append("uncut")
        else:
            gone.append("its nothing cut" + (", since only a binding is bound with nothing cut" if what != "bound" else ", since a bolt goes through it"))
    kept += _keep_unsaid(thing, was, ("over_m", "made"), clear)
    if holds is not None and holds != "unstated":
        if holds not in structure.FOOT_HOLDS:
            raise TableError(f"{meeting_id}: --holds is {' or '.join(structure.FOOT_HOLDS)} (or unstated), not {holds!r}")
        thing["holds"] = holds
    if why:
        thing["why"] = why
    if count is not None and with_ is None:
        raise TableError(f"{meeting_id}: --count is how many of the bolt given --with=<id>: give that too")
    if with_ is not None:
        thing["with"] = _detail("bolts", with_)
        if count is not None:
            if not (isinstance(count, int) or (isinstance(count, float) and count.is_integer())) or count < 1:
                raise TableError(f"{meeting_id}: --count is a whole number of bolts, one or more, not {count!r}")
            thing["count"] = int(count)
    if cut_share is not None:
        thing["cut_share"] = cut_share  # of a lap: the share of the pass cut out of the first timber named  # shop: the two travel as one piece; site: they are joined where it stands
    if note:
        thing["note"] = note
    things, pairs = _stated_with_copies(s, thing)
    entry = {"by": by, "did": "join", "thing": meeting_id, "stated": stated_words("meetings", thing)}
    if kept or gone:
        entry["kept_as_was"] = _kept_words(kept, thing, gone)
    return _put(folder, s, {}, entry, things, pairs, own=set(things))


def _stated_with_copies(s: Structure, thing: dict, kind: str = "meetings") -> tuple[dict, dict | None]:
    """A stated meeting (or, with kind "passes", a stated pass) and its copies in every other module where both its lines have copies, for `_put`: (things, which is whose copy, or None where it has none). Refused, in words, where it does not hold together."""
    meeting_id = thing["id"]
    pairs, homes, known = _pairs(s), structure.home(s), structure.things(s)
    lines = {m.id: structure.as_filed(m) for m in s.lines}
    wrong = (structure.pass_faults if kind == "passes" else structure.meeting_faults)(thing, lines)
    if wrong:
        raise TableError(f"{meeting_id}: " + "; ".join(wrong))
    things = {meeting_id: (kind, thing, None)}
    kept = {}
    for other, _ in pairs.get(meeting_id, ()):
        if other in known and known[other][0] == kind:
            module = homes.get(((known[other][1].get("joins") or [{}])[0]).get("line"))
            if module is not None:
                kept[module["id"]] = other
    carried = _carried_meeting(s, thing, pairs, homes, lines)
    if carried or kept:
        taken, group = set(known) | {meeting_id}, [(meeting_id, 1)]
        for joins, module_id, here_id in carried:
            copy_id = kept.pop(module_id, None) or _copy_id(meeting_id, here_id, module_id, taken)
            taken.add(copy_id)
            things[copy_id] = (kind, {**copy.deepcopy(thing), "id": copy_id, "joins": joins}, None)
            group.append((copy_id, 1))
        for other in kept.values():
            things[other] = (kind, None, None)
            pairs.pop(other, None)
            for likes in pairs.values():
                likes[:] = [pair for pair in likes if pair[0] != other]
        _regroup(pairs, group)
    else:
        pairs = None
    return things, pairs


PASS_AT_MEETING_M = 0.15  # a pass whose two places are each within this of a stated meeting's two ends is at that meeting. A choice of this tool


def _pass_words(thing: dict) -> str:
    """A stated pass in words: "X1: R1 at 2.10 m and R3 at 1.40 m pass each other on purpose, not joined (why: ...)"."""
    places = " and ".join(f"{e.get('line')} at {e.get('at_m'):.2f} m" for e in thing.get("joins") or [] if isinstance(e, dict) and isinstance(e.get("at_m"), (int, float)))
    return f"{thing['id']}: {places} pass each other on purpose, not joined" + (f" (why: {thing['why']})" if thing.get("why") else "")


@_locked
def pass_(folder, pass_id: str, ends, why: str | None = None, by: str = "agent", clear=()) -> list:
    """State that two timbers pass each other close ON PURPOSE, not joined, at a distance along each (`ends`, two {"line", "at_m"}, as a meeting's): the answer to "did you mean them to meet?". Kept as "passes", never among the meetings, so nothing reads it as a joint; copied with modules as a meeting is. Given again, it is changed (its why kept unless said).
    Refused, in words, where a line is not there, a place is off its line, or the two already have a stated meeting at that place."""
    s = read(folder)
    _new_or_same(s, pass_id, "passes")
    thing = {"id": pass_id, "joins": [{"line": e["line"], "at_m": round(float(e["at_m"]), 4)} for e in ends]}
    if why:
        thing["why"] = why
    was = next((p for p in s.passes if isinstance(p, dict) and p.get("id") == pass_id), None)
    kept = _keep_unsaid(thing, was, ("why",), clear)
    pair = [e["line"] for e in thing["joins"]]
    for m in s.meetings:
        joins = m.get("joins") if isinstance(m, dict) else None
        if not (isinstance(joins, list) and len(joins) == 2 and all(isinstance(e, dict) for e in joins)):
            continue
        for a, b in ((joins[0], joins[1]), (joins[1], joins[0])):
            if [a.get("line"), b.get("line")] == pair and all(isinstance(x.get("at_m"), (int, float)) and abs(x["at_m"] - e["at_m"]) <= PASS_AT_MEETING_M for x, e in zip((a, b), thing["joins"])):
                raise TableError(f"{pass_id}: {pair[0]} and {pair[1]} are stated to meet there, in {m.get('id')} (a {m.get('what')}): they cannot also pass each other there. unjoin {m.get('id')} first, if they are not to meet")
    things, pairs = _stated_with_copies(s, thing, "passes")
    words = _pass_words(thing) + (f"; and on each copy: {', '.join(i for i in things if i != pass_id)}" if len(things) > 1 else "")
    return _put(folder, s, {}, {"by": by, "did": "pass", "thing": pass_id, "words": words, **({"kept_as_was": _kept_words(kept, thing)} if kept else {})}, things, pairs, own=set(things))


@_locked
def unpass(folder, pass_id: str, by: str = "agent") -> list:
    """Take a stated pass away, with its copies: the two timbers are then asked about again (did you mean them to meet?)."""
    s = read(folder)
    if not any(isinstance(p, dict) and p.get("id") == pass_id for p in s.passes):
        raise TableError(f"{pass_id!r} is not a pass stated in {s.name}: its passes are {', '.join(p.get('id') for p in s.passes if isinstance(p, dict)) or 'none'}")
    things, pairs = _gone_with_copies(s, "passes", pass_id)
    return _put(folder, s, {}, {"by": by, "did": "unpass", "thing": pass_id}, things, pairs)


@_locked
def site(folder, latitude: float | None = None, north: float | None = None, by: str = "agent") -> dict:
    """Say where the structure stands: its latitude (degrees north, south below nothing) and the way true north lies (degrees clockwise from +Y, seen from above).

    Only what is given is changed, each with a standing that says who gave it. Gives back the
    site as it then stands; given nothing, the site as it stands, unchanged and not journalled.
    """
    s = read(folder)
    if latitude is None and north is None:
        return s.site
    now = copy.deepcopy(s.site)
    standing = now.get("standing") if isinstance(now.get("standing"), dict) else {}
    if latitude is not None:
        latitude = float(latitude)
        if not (math.isfinite(latitude) and -90.0 <= latitude <= 90.0):
            raise TableError(f"a latitude is from -90 (the south pole) to 90 (the north pole) degrees, not {latitude:g}")
        now["latitude_deg"] = latitude
        standing["latitude_deg"] = {"status": "given", "source": f"given at the table by {by}"}
    if north is not None:
        north = float(north)
        if not math.isfinite(north):
            raise TableError(f"north is a number of degrees clockwise from +Y, not {north}")
        now["north_deg"] = round(north % 360.0, 6) % 360.0
        standing["north_deg"] = {"status": "given", "source": f"given at the table by {by}"}
    now["standing"] = standing
    _put(folder, s, {}, {"by": by, "did": "site", "thing": "site"}, fields={"site": now}, own={"site"})
    return now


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
        carried = {**cable, "ends": moved}
        if isinstance(cable.get("through"), list):  # the timbers it passes through, as their copies in that module
            carried.pop("through")
            there = [other for t in cable["through"] for other, _ in pairs.get(t, ()) if other in homes and homes[other]["id"] == module]
            if there:
                carried["through"] = there
        out.append((carried, 1, module, homes[ends[0]["line"]]["id"], module))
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


@_locked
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
    entry = {"by": by, "did": "string", "cable": cable_id}
    _diameter(fields.get("diameter_mm"), cable_id)
    if fields.get("side") is not None and fields["side"] not in structure.SIDES:
        fields["side"], entry["face"] = _face_by_word(s, line_id, fields["side"], fields.get("from_m"), fields.get("to_m"))
    defaulted = [key for key in ("side", "off_m", "diameter_mm") if key not in fields]
    if "from_m" not in fields and "to_m" not in fields:
        defaulted.insert(0, "the whole length")
    cable = {"id": cable_id, "kind": "along", "line": line_id, **{key: fields.get(key, value) for key, value in CABLE_DEFAULTS.items()}}
    if fields.get("fixing") is not None:
        cable["fixing"] = _detail("fixings", fields["fixing"])
    if fields.get("surface") is not None:
        cable["surface"] = fields["surface"]
    cable["standing"] = fields.get("standing") or _default_standing(defaulted, by)
    if fields.get("note"):
        cable["note"] = fields["note"]
    if fields.get("why"):
        cable["why"] = fields["why"]
    made, pairs = _with_copies(s, cable)
    entry["stated"] = stated_words("cables", made.get(cable_id, cable))
    return _put(folder, s, {}, entry, {i: ("cables", c, None) for i, c in made.items()}, pairs, own=set(made))


DIAMETER_MM = (1.0, 60.0)  # the thickness a cable is given, in millimetres: outside this it was surely given in other units


def _diameter(value, cable_id: str = "a cable") -> None:
    if value is None:
        return
    if not isinstance(value, (int, float)) or not DIAMETER_MM[0] <= value <= DIAMETER_MM[1]:
        raise TableError(f"{cable_id}: --diameter is the cable's thickness in millimetres, from {DIAMETER_MM[0]:g} to {DIAMETER_MM[1]:g}, not {value!r} (4 is a 4 mm wire rope)")


@_locked
def span(folder, line_a: str, at_a: float, line_b: str, at_b: float, by: str = "hand", cable_id: str | None = None, diameter_mm: float | None = None, surface: str | None = None, standing: dict | None = None, note: str | None = None, fixing: str | None = None, why: str | None = None, through=None) -> list:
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
        if known[cable_id][0] == "cables":
            raise TableError(f"{cable_id} is already there: `restring` changes it in place (python -m bower.table restring {folder} {cable_id} --from=<line>@<m> --to=<line>@<m> [--diameter=] [--fixing=]), keeping all else and the plants on it")
        raise TableError(f"{cable_id!r} is already the name of something in {s.name}")
    _diameter(diameter_mm, cable_id)
    for line_id, at in ((line_a, at_a), (line_b, at_b)):
        length = next(m for m in s.lines if m.id == line_id).path.length
        if not (isinstance(at, (int, float)) and -1e-3 <= at <= length + 1e-3):
            raise TableError(f"{cable_id}: {at!r} m is not along {line_id}, which runs {length:.3f} m")
    cable = {"id": cable_id, "kind": "span", "ends": [{"line": line_a, "at_m": at_a}, {"line": line_b, "at_m": at_b}], "diameter_mm": CABLE_DEFAULTS["diameter_mm"] if diameter_mm is None else diameter_mm}
    if surface is not None:
        cable["surface"] = surface
    if fixing is not None:
        cable["fixing"] = _detail("fixings", fixing)
    cable["standing"] = standing or _default_standing(["diameter_mm"] if diameter_mm is None else [], by)
    if note:
        cable["note"] = note
    if why:
        cable["why"] = why
    through = _through(s, cable, through)
    if through:
        cable["through"] = through
    made, pairs = _with_copies(s, cable)
    return _put(folder, s, {}, {"by": by, "did": "span", "cable": cable_id, "stated": stated_words("cables", made.get(cable_id, cable))}, {i: ("cables", c, None) for i, c in made.items()}, pairs, own=set(made))


def _through(s: Structure, cable: dict, given) -> list:
    """The timbers a span is said to pass through (each drilled for it), checked: each a line of the structure that the span's centre line in fact passes inside, between its ends. Given as a list or as words split by commas; nothing, or "none", is none."""
    if given is None or given == "none" or given == []:
        return []
    names = [x.strip() for x in given.split(",")] if isinstance(given, str) else list(given)
    if not all(isinstance(x, str) and x for x in names):
        raise TableError(f"{cable['id']}: --through names the timbers it passes through, split by commas, or none")
    lines = {m.id: m for m in s.lines}
    for x in names:
        if x not in lines:
            raise TableError(f"{cable['id']}: {x!r} is not a line of {s.name}")
    ends = [e.get("line") for e in cable.get("ends") or []]
    hits = {h[0]: h for h in room._span_hits(s, {k: v for k, v in cable.items() if k != "through"},{x: structure.as_filed(lines[x]) for x in names if x not in ends}, {})}
    for x in names:
        if x in ends:
            raise TableError(f"{cable['id']}: is fixed to {x} at its end, so it does not pass through it: --through names a timber between its ends")
        if x not in hits or not hits[x][6]:
            how = f"it cuts only {hits[x][3]:.0f} mm into {x}'s face, its centre line {hits[x][5]:.0f} mm off {x}'s and outside it" if x in hits else f"it runs clear of {x}"
            raise TableError(f"{cable['id']} does not pass within {x}'s section, so there is nothing to drill: {how}. --through names a timber the span runs through, its centre line inside it")
    return list(dict.fromkeys(names))


def _cable(s: Structure, cable_id: str) -> dict:
    cable = next((c for c in s.cables if isinstance(c, dict) and c.get("id") == cable_id), None)
    if cable is None:
        raise TableError(f"{cable_id!r} is not a cable of {s.name}")
    return cable


@_locked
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
    _diameter(changes.get("diameter_mm"), cable_id)
    if changes.get("fixing") is not None:
        _detail("fixings", changes["fixing"])
    if cable.get("kind") == "along" and changes.get("side") is not None and changes["side"] not in structure.SIDES:
        changes["side"], _ = _face_by_word(s, cable["line"], changes["side"], changes.get("from_m", cable.get("from_m")), changes.get("to_m", cable.get("to_m")))
    ends = None
    if cable.get("kind") == "span" and ("from_end" in changes or "to_end" in changes):  # a span's ends moved in place: all else kept, and the plants on it
        ends = copy.deepcopy(cable["ends"])
        for k, key in ((0, "from_end"), (1, "to_end")):
            if key in changes:
                line_id, at = changes.pop(key)
                found = next((m for m in s.lines if m.id == line_id), None)
                if found is None:
                    raise TableError(f"{line_id!r} is not a line of {s.name}")
                if not (isinstance(at, (int, float)) and -1e-3 <= at <= found.path.length + 1e-3):
                    raise TableError(f"{cable_id}: {at!r} m is not along {line_id}, which runs {found.path.length:.3f} m")
                ends[k] = {"line": line_id, "at_m": at}
        changes["ends"] = ends
    cleared = {key for key in ("surface", "through", "fixing", "why") if key in changes and not changes[key]}  # given as nothing (or "-"): taken away, and nothing is then said of it; all not given is kept
    new = {key: value for key, value in cable.items() if key not in cleared}
    new.update({key: value for key, value in changes.items() if key not in cleared})
    if cable.get("kind") == "span" and (new.get("through") or ("ends" in changes and cable.get("through"))):  # still passes within each timber it is said to pass through
        new["through"] = _through(s, new, new["through"])
    figures = [key for key in changes if key not in ("standing", "note", "surface", "fixing", "why", "through")]
    if "standing" not in changes and figures and isinstance(cable.get("standing"), dict):
        source = cable["standing"].get("source", "").strip()
        new["standing"] = {**cable["standing"], "source": f"{source}{'' if not source or source.endswith('.') else '.'} Then {', '.join(figures)} set at the table by {by}.".strip()}
    made, pairs = _with_copies(s, new)  # its copies follow under their own names, a span's ends with it
    return _put(folder, s, {}, {"by": by, "did": "restring", "cable": cable_id, "stated": stated_words("cables", made.get(cable_id) or new)}, {i: ("cables", c, None) for i, c in made.items()}, pairs, own=set(made))


@_locked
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


def _library_dir() -> Path:
    """The plant library the plants' voice reads: HORTI_DIR where set, else Horti-code-ture beside this part (drawings-in-code/table/taxa.mjs LIBRARY)."""
    return Path(os.environ["HORTI_DIR"]) if os.environ.get("HORTI_DIR") else voices.REPO_ROOT / "Horti-code-ture"


def _library_taxa() -> dict | None:
    """The kinds the plant library holds, as the plants' voice lists them (species folders with a taxon file), each with every name it goes by; None where there is no library here. Read only."""
    species = _library_dir() / "species"
    if not species.is_dir():
        return None
    held = {}
    for folder in sorted(species.iterdir()):
        f = folder / "taxon.json"
        if not f.is_file():
            continue
        try:
            n = (json.loads(f.read_text(encoding="utf-8")) or {}).get("names") or {}
        except (OSError, ValueError, AttributeError):
            n = {}
        names = [n.get("label"), (n.get("rhs") or {}).get("name") if isinstance(n.get("rhs"), dict) else None, n.get("kew"), *(n.get("common") or []), *(n.get("synonyms") or [])]
        held[folder.name] = [x for x in dict.fromkeys(names) if isinstance(x, str) and x.strip()]
    return held


def _fold(word: str) -> str:
    """A word folded for matching, as the plants' voice folds it (taxa.mjs fold): lower case, accents off, quotes and dots dropped."""
    import unicodedata
    w = "".join(c for c in unicodedata.normalize("NFD", str(word or "")) if not unicodedata.combining(c))
    return " ".join(re.sub("[‘’\"“”.×']", " ", w).split()).lower()


def _far(a: str, b: str) -> int:
    row = list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        diag, row[0] = row[0], i
        for j in range(1, len(b) + 1):
            up = row[j]
            row[j] = min(row[j] + 1, row[j - 1] + 1, diag + (a[i - 1] != b[j - 1]))
            diag = up
    return row[len(b)]


def nearest_taxa(name: str, held: dict) -> list:
    """The ids nearest a name the library does not hold, nearest first, at most three, as the plants' voice finds them (taxa.mjs nearestTaxa): a name holding it or held in it first, then a slip of the keys within a third of its letters. A reading aid, not a figure about plants."""
    w = _fold(str(name).replace("-", " "))
    if not w:
        return []
    scored = []
    for tid, names in held.items():
        folded = [_fold(x) for x in [tid.replace("-", " "), *names]]
        hit = any(w in x or (len(w) >= 4 and x in w) for x in folded)
        scored.append((-1 if hit else min(_far(w, x) for x in folded), tid))
    return [tid for d, tid in sorted(scored) if d <= max(2, math.ceil(len(w) / 3))][:3]


def _held_kind(taxon: str) -> None:
    """Refused, in the plants' voice's words, where the plant library does not hold `taxon`, naming the nearest names it holds. Said nothing where there is no library here to read."""
    held = _library_taxa()
    if held is None or taxon in held:
        return
    near = nearest_taxa(taxon, held)
    listed = near[0] if len(near) < 2 else ", ".join(near[:-1]) + " and " + near[-1]
    raise TableError(f'The plant library holds no plant called "{taxon}".' + (f" The nearest names it holds: {listed}." if near else "")
                     + " Plant it by one of those, or with --unknown-kind to plant it all the same (the plants' voice will say no of it until the library holds it).")


@_locked
def plant(folder, plant_id: str, taxon: str, bed: str, climbs, by: str = "hand", note: str | None = None, stock: dict | None = None, cut: str | None = None, only: bool = False, unknown_kind: bool = False, stop=None) -> list:
    """Plant a plant in a bed, or change one, and say what it is given to climb, in order from the ground.

    `taxon` is the plant library's id for it: one the library does not hold (its species folders,
    read only) is refused with the nearest names it holds, unless `unknown_kind`; a plant changed
    in place keeping its kind is not asked again. `climbs` is cables, or
    lines where it is to climb the timber itself, as a list or as one string split by commas
    ("-" for nothing, for a tree that is trained as a living member). `stock` is what goes in
    the ground (diameter_mm, length_m, age_years): where it has no standing it is given by
    whoever put it. `cut` is how it is to be cut, in the plant library's words. `stop` is how far
    along its last support its route ends, in metres from that support's own start (a cable's own, not its line's; kept as `stop_m`), refused past that
    support's end; "-" clears it, and left out a plant changed in place keeps the stop it has
    while its last support is the same.

    Where its bed, or what it climbs, is in a module with copies, it is planted on each copy
    too (in the copy's bed, on the copies of what it climbs), and the move's line says so;
    `only` keeps it to the one. The line also says its route, climb by climb.
    """
    s = read(folder)
    climbs = [step.strip() for step in climbs.split(",") if step.strip() and step.strip() != "-"] if isinstance(climbs, str) else list(climbs)
    known = structure.things(s)
    if plant_id in known and known[plant_id][0] != "plants":
        raise TableError(f"{plant_id!r} is already the name of something in {s.name} that is not a plant")
    if not unknown_kind and not (plant_id in known and isinstance(known[plant_id][1], dict) and known[plant_id][1].get("taxon") == taxon):
        _held_kind(taxon)  # a kind new to this plant is one the library holds; a plant changed in place keeps the kind it has
    thing = {"id": plant_id, "taxon": taxon, "bed": bed, "climbs": climbs}
    if stock is not None:
        thing["stock"] = {"diameter_mm": None, "length_m": None, "age_years": None, **stock}
        thing["stock"].setdefault("standing", {"status": "given", "source": f"a buying decision, given at the table by {by}"})
    cleared = {k for k, v in (("cut", cut), ("note", note)) if v == CLEAR}
    if cut is not None and "cut" not in cleared:
        thing["cut"] = cut
    if note and "note" not in cleared:
        thing["note"] = note
    had = known[plant_id][1] if plant_id in known and isinstance(known[plant_id][1], dict) else {}
    had = {k: v for k, v in had.items() if k not in cleared}
    if stop is None and "stop_m" in had and climbs and (had.get("climbs") or [None])[-1] == climbs[-1]:
        stop = had["stop_m"]  # changed in place on the same last support: its stop stays
    if stop is not None and str(stop).strip() not in ("-", "none"):
        thing["stop_m"] = _stop_on(s, plant_id, climbs, stop)
    kept_from_before = [k for k in had if k not in thing and k not in ("id", "taxon", "bed", "climbs", "stop_m")]  # changed in place: what is not given anew is kept
    for k in kept_from_before:
        thing[k] = copy.deepcopy(had[k])
    things = {plant_id: ("plants", thing, None)}
    for other, _ in _pairs(s).get(plant_id, ()):  # a plant's copies, made by training it on a line's copies, stay of its kind
        copied = next((p for p in s.plants if isinstance(p, dict) and p.get("id") == other), None)
        if copied is not None:
            things[other] = ("plants", {**{k: v for k, v in copied.items() if k not in ("taxon", "stock", "cut", "note", "stop_m")}, **{k: copy.deepcopy(thing[k]) for k in ("taxon", "stock", "cut", "note", "stop_m") if k in thing}}, None)
    own = {plant_id}
    if not climbs:  # a tree to be trained is planted before its living members are drawn: told until then, not refused
        wrong = [f"{plant_id}: {fault}" for fault in structure._plant_faults(thing)] + ([] if known.get(bed, ("",))[0] in ("beds", "containers") else [f"{plant_id}: its bed {bed!r} is not a bed or a container of {s.name}"])
        if wrong or not taxon:
            raise TableError("; ".join(wrong) or f"{plant_id}: a plant has a taxon, the plant library's id for it")
        own = set()
    entry, pairs = {"by": by, "did": "plant", "plant": plant_id}, None
    words = [_route_words(s, climbs) + (f"; it stops {thing['stop_m']:.2f} m along {climbs[-1]}, from {climbs[-1]}'s start, {_climb_length(s, climbs[-1]) - thing['stop_m']:.2f} m short of its end" if "stop_m" in thing else "")] if climbs else []
    if kept_from_before:
        words.append("kept as it was: its " + ", ".join(k.replace("_", " ") for k in kept_from_before))
    if "stop_m" in had and "stop_m" not in thing and climbs:
        words.append(f"its stop {had['stop_m']:.2f} m along {(had.get('climbs') or ['its last support'])[-1]} is cleared: it climbs to the end")
    homes = structure.home(s)
    here = homes.get(bed) or next((homes[c] for c in climbs if c in homes), None)
    others = [m for m in s.modules if isinstance(m, dict) and here is not None and m is not here and m.get("type") == here.get("type")]
    if others and only:
        words.append(f"planted in {here['id']} only (--only), not on its copies in {', '.join(m['id'] for m in others)}")
    elif others and climbs:  # a climbing plant is planted on each copy of its module: in the copy's bed, on the copies of what it climbs
        pairs = _pairs(s)
        had = _copies_by_module(s, pairs, homes, plant_id)
        taken, group, missed, made = set(known) | {plant_id}, [(plant_id, 1)], [], []
        for there in others:
            try:
                copy_bed = _bed_for_copy(s, homes, thing, here, there) if homes.get(bed) is not None else bed
            except TableError as why:
                missed.append(f"{there['id']} ({why})")
                continue
            mapped, lost = [], []
            for c in climbs:
                if homes.get(c) is None or homes[c]["id"] != here["id"]:
                    mapped.append(c)  # in no module, or another: the same for every copy
                else:
                    found = _copies_by_module(s, pairs, homes, c).get(there["id"])
                    (mapped.append(found[0]) if found else lost.append(c))
            if lost:
                missed.append(f"{there['id']} (it has no copy of {', '.join(lost)})")
                continue
            copy_id = had[there["id"]][0] if there["id"] in had else _copy_id(plant_id, here["id"], there["id"], taken)
            taken.add(copy_id)
            things[copy_id] = ("plants", {**copy.deepcopy(thing), "id": copy_id, "bed": copy_bed, "climbs": mapped}, None)
            group.append((copy_id, 1))
            made.append(f"{copy_id} in {copy_bed}, climbing {', '.join(mapped)}")
        if len(group) > 1:
            _regroup(pairs, group)
            words.append(f"planted on each copy of {here['id']} as well: " + "; ".join(made))
        else:
            pairs = None
        if missed:
            entry["not_copied"] = "it is not planted in " + "; ".join(missed)
    elif others:  # a tree to be trained is copied into every module of the type at once, as lines and cables are
        pairs = _pairs(s)
        had = _copies_by_module(s, pairs, homes, plant_id)
        taken, group, missed = set(known) | {plant_id}, [(plant_id, 1)] + [(other, 1) for other, _ in had.values()], []
        for there in others:
            if there["id"] in had:
                continue
            try:
                copy_bed = _bed_for_copy(s, homes, thing, here, there)
            except TableError as why:
                missed.append(f"{there['id']} ({why})")
                continue
            copy_id = _copy_id(plant_id, here["id"], there["id"], taken)
            taken.add(copy_id)
            things[copy_id] = ("plants", {**copy.deepcopy(thing), "id": copy_id, "bed": copy_bed}, None)
            group.append((copy_id, 1))
        if len(group) > 1:
            _regroup(pairs, group)
        else:
            pairs = None
        if missed:
            entry["not_copied"] = "it is not planted in " + "; ".join(missed)
    if words:
        entry["words"] = "; ".join(words)
    return _put(folder, s, {}, entry, things, pairs, own=own)


def _climb_length(s: Structure, climb: str) -> float | None:
    """How long a climb is, along itself from its own start: a cable's own length (not where it runs along its line) or a line's; None where it is neither."""
    points = _climb_points(s, climb)
    return points[-1][1] - points[0][1] if points else None


def _stop_on(s: Structure, plant_id: str, climbs: list, stop) -> float:
    """A plant's stop as a figure in metres along its last support, refused in words where it is not a figure, the plant climbs nothing, or it lies past that support's end."""
    try:
        at = float(stop)
    except (TypeError, ValueError):
        raise TableError(f"{plant_id}: its stop is how far along its last support its route ends, in metres (or - to clear it), not {stop!r}") from None
    if not climbs:
        raise TableError(f"{plant_id} climbs nothing, so there is no support for its route to stop on")
    length = _climb_length(s, climbs[-1])
    if length is None:
        raise TableError(f"{plant_id}: its last support {climbs[-1]!r} is not a cable or a line of {s.name}, so a stop along it cannot be measured")
    if at < 0 or at > length + 1e-6:
        raise TableError(f"{plant_id}: a stop {at:.2f} m along {climbs[-1]}, from {climbs[-1]}'s start, is past its end: {climbs[-1]} is {length:.2f} m long, so the stop is between 0 and {length:.2f} m from its start")
    return round(at, 4)


ROUTE_MEETS_M = 0.10  # two climbs this near are taken to meet, where a plant goes from one to the next. A choice of this tool, not a measurement


def _climb_points(s: Structure, climb: str) -> list:
    """Where a climb runs, as (point, how far along it) from its start: a cable's points, or a line's stations. [] where it is neither."""
    line = next((m for m in s.lines if m.id == climb), None)
    if line is not None:
        path = structure.as_filed(line).path
        return [(st.point, st.s) for st in path.stations(s.sample_spacing_m)]
    cable = next((c for c in s.cables if isinstance(c, dict) and c.get("id") == climb), None)
    if cable is None:  # neither a line nor a cable: the move's own check says so, in words
        return []
    try:
        points = structure.cable_points(s, cable) or []
    except (StructureError, KeyError, TypeError, ValueError):
        return []
    out, along = [], float(cable.get("from_m") or 0.0) if cable.get("kind") == "along" else 0.0
    for k, q in enumerate(points):
        along += math.dist(points[k - 1], q) if k else 0.0
        out.append((q, along))
    return out


def _route_words(s: Structure, climbs: list) -> str:
    """A plant's route in words, climb by climb: where each next climb leaves the one before it, and what of that one is not on its route. A route may fork: each climb joins the latest
    earlier climb it meets (the nearest earlier one where it meets none), and where that is not the climb just before it, the words say which it leaves."""
    points = {c: _climb_points(s, c) for c in dict.fromkeys(climbs)}
    joins = []  # for each later climb: (the climb it leaves, how far apart, how far along that one, how far along this one), or None where either cannot be placed
    for i, b in enumerate(climbs[1:], 1):
        options = []
        for j, a in enumerate(climbs[:i]):
            if a == b or not points[a] or not points[b]:
                continue
            (qa, at_a), (qb, at_b) = min(((x, y) for x in points[a] for y in points[b]), key=lambda xy: math.dist(xy[0][0], xy[1][0]))
            options.append((math.dist(qa, qb), j, a, at_a, at_b))
        meeting = [o for o in options if o[0] <= ROUTE_MEETS_M]
        joins.append(max(meeting, key=lambda o: o[1]) if meeting else min(options) if options else None)
    furthest = {}
    for o in joins:
        if o is not None:
            furthest[o[2]] = max(furthest.get(o[2], 0.0), o[3])
    words = f"climbs {climbs[0]}"
    for i, (b, o) in enumerate(zip(climbs[1:], joins), 1):
        if o is None:
            words += f", then {b}"
            continue
        gap, _, a, at_a, at_b = o
        before = a == climbs[i - 1]
        if gap > ROUTE_MEETS_M:
            words += f", then {b}, which comes no nearer to {a}{'' if before else ' (the nearest of the climbs before it)'} than {gap:.2f} m ({at_a:.2f} m along {a}): it has that far to go between them"
        elif before:
            words += f", then {b} from where {b} meets it, {at_a:.2f} m along {a} and {at_b:.2f} m along {b}"
        else:
            words += f", then {b}, leaving {a} (not {climbs[i - 1]}) where they meet, {at_a:.2f} m along {a} and {at_b:.2f} m along {b}"
        later = [p for p in joins[i:] if p is not None and p[2] == a]
        if not later and points[a] and points[a][-1][1] - furthest[a] > ROUTE_MEETS_M:  # the last climb to leave it: what of it is past every one is not on the route
            branches = sum(1 for p in joins if p is not None and p[2] == a)
            words += f"; {a} beyond that is not on its route" if branches == 1 else f"; {a} beyond {furthest[a]:.2f} m along it is not on its route"
    return words


def _gone_with_copies(s: Structure, kind: str, thing_id: str) -> tuple[dict, dict]:
    """A thing and its copies taken away, by id, and which is whose copy once they have gone."""
    pairs = _pairs(s)
    there = {x.get("id") for x in getattr(s, kind) if isinstance(x, dict)}
    gone = [thing_id] + [other for other, _ in pairs.get(thing_id, ()) if other in there]
    pairs = {thing: [pair for pair in likes if pair[0] not in gone] for thing, likes in pairs.items() if thing not in gone}
    return {i: (kind, None, None) for i in gone}, pairs


@_locked
def unplant(folder, plant_id: str, by: str = "hand", take_with: bool = False, only: bool = False) -> list:
    """Take a plant away, and its copies (`only`: that one alone, its copies kept), the line saying which. Refused, naming them, while stems are trained from it or its copies; with `take_with` they go too, with the bonds and sensors on them."""
    s = read(folder)
    if not any(isinstance(p, dict) and p.get("id") == plant_id for p in s.plants):
        raise TableError(f"{plant_id!r} is not a plant of {s.name}")
    things, pairs = _gone_with_copies(s, "plants", plant_id)
    copies = [i for i in things if i != plant_id]
    if only and copies:
        things = {plant_id: things[plant_id]}
        pairs = {thing: [pair for pair in likes if pair[0] != plant_id] for thing, likes in _pairs(s).items() if thing != plant_id}
        pairs = {thing: likes for thing, likes in pairs.items() if likes}
    said = (f"took away {plant_id} only (--only), keeping its cop{'y' if len(copies) == 1 else 'ies'} {', '.join(copies)}" if only and copies
            else f"took away {plant_id} and its cop{'y' if len(copies) == 1 else 'ies'} on the module's copies, {', '.join(copies)}" if copies else "")
    stems = [m["id"] for m in s.living_members if isinstance(m, dict) and m.get("plant") in things]
    if stems and not take_with:
        raise TableError(f"{plant_id} cannot be taken away while stems are trained from it or its copies: {', '.join(stems)}. Untrain them first, or unplant it --with to take them too")
    if stems:
        grown = True
        while grown:
            more = [m["id"] for m in s.living_members if isinstance(m, dict) and m.get("after") in stems and m["id"] not in stems]
            stems += more
            grown = bool(more)
        bonds = [b["id"] for b in s.bonds if isinstance(b, dict) and any(isinstance(e, dict) and e.get("living") in stems for e in b.get("joins") or [])]
        sensors = [x["id"] for x in s.sensors if isinstance(x, dict) and x.get("on") in set(stems) | set(bonds)]
        things.update({i: ("living_members", None, None) for i in stems})
        things.update({i: ("bonds", None, None) for i in bonds})
        things.update({i: ("sensors", None, None) for i in sensors})
        pairs = {thing: [pair for pair in likes if pair[0] not in things] for thing, likes in pairs.items() if thing not in things}
        pairs = {thing: likes for thing, likes in pairs.items() if likes}
    return _put(folder, s, {}, {"by": by, "did": "unplant", "plant": plant_id, **({"words": said} if said else {})}, things, pairs)


@_locked
def retrain(folder, member_id: str, by: str = "hand", **changes) -> list:
    """Change a stem in place (its side, where its run starts and ends, its gap, how far apart it is tied), with its copies. Its bonds stay where they still lie on it; those that would not go with it, and are named."""
    s = read(folder)
    old = next((m for m in s.living_members if isinstance(m, dict) and m.get("id") == member_id), None)
    if old is None:
        raise TableError(f"{member_id!r} is not a living member of {s.name}")
    allowed = ("side", "from_m", "to_m", "gap_m", "tie_every_m")
    wrong = sorted(set(changes) - set(allowed))
    if wrong:
        raise TableError(f"retrain changes {', '.join(allowed)}, not {', '.join(wrong)}")
    entry = {"by": by, "did": "retrain", "thing": member_id}
    member = {**copy.deepcopy(old), **changes}
    on_line = member.get("along") in {m.id for m in s.lines}
    if on_line and changes.get("side") is not None and changes["side"] not in structure.SIDES:
        member["side"], entry["face"] = _face_by_word(s, member["along"], changes["side"], member.get("from_m"), member.get("to_m"))
    things, pairs = _trained_with_copies(s, member)
    filed = {m.id: structure.as_filed(m) for m in s.lines}
    seen = _replace(s, living_members=[things[x["id"]][1] if isinstance(x, dict) and x.get("id") in things else x for x in s.living_members])
    dropped = []
    for b in s.bonds:
        if not isinstance(b, dict):
            continue
        for e in b.get("joins") or []:
            if isinstance(e, dict) and e.get("living") in things and things[e["living"]][1] is not None:
                length = structure._run_length(seen, things[e["living"]][1], filed)
                if length is None or not -1e-3 <= (e.get("at_m") or 0.0) <= length + 1e-3:
                    dropped.append(b["id"])
    if dropped:
        things.update({i: ("bonds", None, None) for i in dropped})
        pairs = {thing: [pair for pair in likes if pair[0] not in dropped] for thing, likes in (pairs or _pairs(s)).items() if thing not in dropped}
        entry["words"] = f"its bond{'s' if len(dropped) > 1 else ''} {', '.join(dropped)} no longer lay on it, and went"
    return _put(folder, s, {}, entry, things, pairs, own=set(things) - set(dropped))


@_locked
def place(folder, place_id: str, at, size, turned: float | None = None, headroom_m: float | None = None, note: str | None = None, by: str = "agent", clear=()) -> list:
    """Say what the design is for: a place where people are, as a box on the ground at `at` (x,y), of `size` (width x depth, metres), turned so many degrees anticlockwise from above, with the headroom it needs. Given again, it is changed."""
    s = read(folder)
    known = structure.things(s)
    if place_id in known and known[place_id][0] != "places":
        raise TableError(f"{place_id!r} is already the name of one of the {known[place_id][0].replace('_', ' ')} of {s.name}")
    try:
        w, d = (float(v) for v in str(size).lower().split("x"))
    except ValueError:
        raise TableError(f"--size is width x depth in metres, as 2.4x1.2, not {size!r}") from None
    was = next((x for x in s.places if isinstance(x, dict) and x.get("id") == place_id), None)
    made = {"id": place_id, "at": _xy(at, "--at")[:2], "size": [w, d]}
    if turned is not None:
        made["turned"] = float(turned)
    if headroom_m is not None:
        made["headroom_m"] = float(headroom_m)
    if note:
        made["note"] = note
    kept = []
    if was is not None:  # given again, what the place command does not say (a frozen bench's word, its level, its solids, its note) is kept, never dropped
        kept = [k for k in ("turned", "headroom_m", "note") if k not in made and k not in clear and was.get(k) is not None and was.get(k) != 0.0]
        made = {**{k: v for k, v in copy.deepcopy(was).items() if k not in clear}, **made}
    made.setdefault("turned", 0.0)
    return _put(folder, s, {}, {"by": by, "did": "place", "thing": place_id, **({"kept_as_was": _kept_words(kept, made)} if kept else {})}, {place_id: ("places", made, None)}, own={place_id})


@_locked
def unplace(folder, place_id: str, by: str = "agent") -> list:
    """Take a place away."""
    s = read(folder)
    if not any(isinstance(x, dict) and x.get("id") == place_id for x in s.places):
        raise TableError(f"{place_id!r} is not a place of {s.name}")
    return _put(folder, s, {}, {"by": by, "did": "unplace", "thing": place_id}, {place_id: ("places", None, None)})


@_locked
def foot(folder, foot_id: str, holds: str | None = None, what: str | None = None, unstated: bool = False, by: str = "agent", shoe: str | None = None, why: str | None = None) -> list:
    """State what holds a foot (`holds`: stiff or pin, and in words `what` it is), or, `unstated`, take that back to not stated. Every copy of the foot follows, as lines do.

    `shoe` names a foot shoe of the book of details (refused, naming those it holds, where it holds no such one); where `holds` or `what` is not given, the shoe's own are taken."""
    s = read(folder)
    there = next((f for f in s.feet if isinstance(f, dict) and f.get("id") == foot_id), None)
    if there is None:
        raise TableError(f"{foot_id!r} is not a foot of {s.name}: its feet are {', '.join(f.get('id') for f in s.feet if isinstance(f, dict)) or 'none'}")
    kept, gone = [], []
    if unstated:
        detail = None
    else:
        if shoe is not None:
            entry = next(e for e in details_book().get("shoes") or [] if isinstance(e, dict) and e.get("id") == _detail("shoes", shoe))
            holds = holds or entry.get("holds")
            what = what or entry.get("what")
        old = there.get("detail") if isinstance(there.get("detail"), dict) else {}
        if holds is None and old.get("holds") in structure.FOOT_HOLDS and (what is not None or why is not None):
            holds = old["holds"]  # given again with words only: how it holds is kept
            kept.append("holds")
        if holds not in structure.FOOT_HOLDS:
            raise TableError(f"foot is given --holds={' or --holds='.join(structure.FOOT_HOLDS)} (and --what=<words>), or --shoe=<a shoe of the book of details>, or --unstated")
        if old.get("holds") == holds:  # holding as it did: its words and its shoe are kept unless given again
            if what is None and old.get("what"):
                what = old["what"]
                kept.append("what")
            if shoe is None and old.get("shoe"):
                shoe = old["shoe"]
                kept.append("shoe")
        elif old.get("what") and what is None:
            gone.append(f"its words {old['what']!r}, since it now holds {'stiff' if holds == 'stiff' else 'as a pin'}")
        detail = {"holds": holds, "what": what or ""}
        if shoe is not None:
            detail["shoe"] = shoe
    pairs = _pairs(s)
    feet = {f.get("id"): f for f in s.feet if isinstance(f, dict)}
    lines = {there.get("line")} | {other for other, _ in pairs.get(there.get("line"), [])}  # a foot's copies are the feet at the same end of its line's copies
    ids = [foot_id] + [other for other, _ in pairs.get(foot_id, [])]
    ids += [i for i, f in feet.items() if f.get("line") in lines and f.get("end") == there.get("end") and i not in ids]
    things = {i: ("feet", {**feet[i], "detail": copy.deepcopy(detail), **({"why": why} if why else {})}, None) for i in ids if i in feet}
    words = f"{foot_id}" + (f" and its cop{'y' if len(things) == 2 else 'ies'} {', '.join(i for i in things if i != foot_id)}" if len(things) > 1 else "") + (": its detail is not stated" if detail is None else f" hold{'s' if len(things) == 1 else ''} {'stiff' if holds == 'stiff' else 'as a pin'}" + (f": {what}" if what else ""))
    return _put(folder, s, {}, {"by": by, "did": "foot", "thing": foot_id, "words": words, "stated": stated_words("feet", things[foot_id][1]),
                                **({"kept_as_was": _kept_words(kept, detail or {}, gone)} if kept or gone else {})}, things, own=set(things))


def _named_elsewhere(s: Structure, thing_id: str, kind: str) -> None:
    known = structure.things(s)
    if thing_id in known and known[thing_id][0] != kind:
        raise TableError(f"{thing_id!r} is already the name of one of the {known[thing_id][0].replace('_', ' ')} of {s.name}")


@_locked
def block(folder, block_id: str, at, size, height_m: float, turned: float | None = None, base_m: float | None = None, note: str | None = None, by: str = "agent", clear=(), fixing: str | None = None) -> list:
    """Put a neighbour: a solid that is not ours (a wall, a building), as a box on the ground at `at` (x,y) (its middle), of `size` (width x depth), `height_m` tall, its underside at `base_m`. Never in a module and never copied. Given again, it is changed.
    `fixing`: "none" where nothing of ours may be fixed to it (kept as "fixing": "none"; no tie may be made to it, and the checks never count it as holding anything); kept when given again, taken off by clear={"fixing"}."""
    s = read(folder)
    _named_elsewhere(s, block_id, "blocks")
    try:
        w, d = (float(v) for v in str(size).lower().split("x"))
    except ValueError:
        raise TableError(f"--size is width x depth in metres, as 12x0.3, not {size!r}") from None
    made = {"id": block_id, "at": _xy(at, "--at")[:2], "size": [w, d], "turned": None if turned is None else float(turned), "height_m": float(height_m)}
    if base_m is not None:
        made["base_m"] = float(base_m)
    if note:
        made["note"] = note
    if fixing is not None:
        made["fixing"] = fixing
    had = next((b for b in s.blocks if isinstance(b, dict) and b.get("id") == block_id), None)
    kept = [k for k in _keep_unsaid(made, had, ("turned", "base_m", "note", "fixing"), clear) if not (k == "turned" and not made["turned"])]  # given again, what is not given again is kept
    if made["turned"] is None:
        made["turned"] = 0.0
    wrong = structure._block_faults(made)
    if wrong:
        raise TableError(f"{block_id}: " + "; ".join(wrong))
    ties = [t["id"] for t in s.ties if isinstance(t, dict) and t.get("to") == block_id]
    if made.get("fixing") == NO_FIXING and ties:
        raise TableError(f"{block_id} cannot be stated as taking no fixing of ours while ties are fixed to it: {', '.join(ties)}. Untie them first")
    return _put(folder, s, {}, {"by": by, "did": "block", "thing": block_id, **({"kept_as_was": _kept_words(kept, made)} if kept else {})}, {block_id: ("blocks", made, None)}, own={block_id})


@_locked
def unblock(folder, block_id: str, by: str = "agent", take_with: bool = False) -> list:
    """Take a neighbour away. Refused, naming them, while ties hang on it; with `take_with` they go with it."""
    s = read(folder)
    if not any(isinstance(x, dict) and x.get("id") == block_id for x in s.blocks):
        raise TableError(f"{block_id!r} is not a block of {s.name}")
    ties = [t["id"] for t in s.ties if isinstance(t, dict) and t.get("to") == block_id]
    if ties and not take_with:
        raise TableError(f"{block_id} cannot be taken away while things hang on it: ties to it: {', '.join(ties)}. Untie them first, or unblock it with --with to take them with it")
    return _put(folder, s, {}, {"by": by, "did": "unblock", "thing": block_id}, {block_id: ("blocks", None, None), **{t: ("ties", None, None) for t in ties}})


NO_FIXING = "none"  # a block's "fixing" where nothing of ours may be fixed to it (structure.BLOCK_FIXINGS)
TIE_ON_BLOCK_M = 0.02  # how far off a block's faces a tie's --at may be and still be on it. A choice of this tool


def _nearest_on_block(s: Structure, block: dict, p) -> tuple[list, float]:
    """The nearest point of a block's faces to a point, and how far that is (0 for a point on a face; a point inside is taken to its nearest face)."""
    corners = structure.block_box(s, block)
    (x, y), (w, d) = block["at"], block["size"]
    turn = math.radians(block.get("turned") or 0.0)
    c, si = math.cos(turn), math.sin(turn)
    low, top = corners[0][2], corners[4][2]
    u, v = c * (p[0] - x) + si * (p[1] - y), -si * (p[0] - x) + c * (p[1] - y)
    z = p[2]
    half = (w / 2.0, d / 2.0)
    q = [min(max(u, -half[0]), half[0]), min(max(v, -half[1]), half[1]), min(max(z, low), top)]
    if q == [u, v, z]:  # inside: out to the nearest face
        gaps = [(half[0] - u, 0, half[0]), (u + half[0], 0, -half[0]), (half[1] - v, 1, half[1]), (v + half[1], 1, -half[1]), (top - z, 2, top), (z - low, 2, low)]
        _, axis, value = min(gaps)
        q[axis] = value
    point = [x + c * q[0] - si * q[1], y + si * q[0] + c * q[1], q[2]]
    return [round(a, 4) + 0.0 for a in point], math.dist(point, p)


def _tie_words(tie: dict, far: float | None = None) -> str:
    away = f", {far:.2f} m away" if far is not None else ""
    return f"{tie['id']}: {tie['line']} at {tie['at_m']:.2f} m held to {tie['to']}{away}, {'stiff' if tie.get('holds') == 'stiff' else 'as a pin'}" + (f" ({tie['why']})" if tie.get("why") else "")


@_locked
def tie(folder, tie_id: str, line_id: str, at_m: float, to: str, at=None, holds: str | None = None, why: str | None = None, by: str = "agent", clear=(), with_: str | None = None) -> list:
    """Hold a line to a block (a wall, a building) at a station on it: `at` is where on the block (x,y,z), or, left out, the nearest point of the block's faces to that station. Given again, it is changed.
    `with_`: the anchor that fixes it, an id of the book of details' anchors (kept as "with", as pieces.tie_fixing reads it); kept when given again, taken off by clear={"with"}.
    Where the line has copies in other modules, each gets a tie of its own to the same block, at its own station and the nearest point of the block to it."""
    s = read(folder)
    _named_elsewhere(s, tie_id, "ties")
    lines = {m.id: m for m in s.lines}
    blocks = {b.get("id"): b for b in s.blocks if isinstance(b, dict)}
    if line_id not in lines:
        raise TableError(f"{line_id!r} is not a line of {s.name}")
    if to not in blocks:
        raise TableError(f"{to!r} is not a block of {s.name}: its blocks are {', '.join(blocks) or 'none (block <folder> <id> ... puts one)'}")
    if blocks[to].get("fixing") == NO_FIXING:
        free = [b for b, x in blocks.items() if x.get("fixing") != NO_FIXING]
        raise TableError(f"Nothing of ours may be fixed to {to}: it was stated so when it was put. " + (f"The blocks a tie may be fixed to are {', '.join(free)}." if free else "No block of this design may take a tie."))
    length = structure.as_filed(lines[line_id]).path.length
    if not (isinstance(at_m, (int, float)) and -1e-3 <= at_m <= length + 1e-3):
        raise TableError(f"{tie_id}: {at_m!r} m is not along {line_id}, which runs {length:.3f} m")
    had = next((t for t in s.ties if isinstance(t, dict) and t.get("id") == tie_id), None) or {}
    kept = []
    if holds is None:  # given again, how it holds and why are kept unless said; a new tie holds as a pin
        holds = had.get("holds") if had.get("holds") and "holds" not in clear else "pin"
        if had.get("holds") and "holds" not in clear:
            kept.append("holds")
    if why is None and had.get("why") and "why" not in clear:
        why = had["why"]
        kept.append("why")
    if with_ is not None:
        with_ = _detail("anchors", with_)
    elif had.get("with") and "with" not in clear:
        with_ = had["with"]
        kept.append("anchor")
    if at is None and had.get("point") and "at" not in clear and (had.get("line"), had.get("at_m"), had.get("to")) == (line_id, round(float(at_m), 4), to):
        at = had["point"]  # the same station on the same block: the point it was given stays
    if holds not in structure.FOOT_HOLDS:
        raise TableError(f"{tie_id}: --holds is {' or '.join(structure.FOOT_HOLDS)}, not {holds!r}")
    station = structure.as_filed(lines[line_id]).path.station_at(min(max(at_m, 0.0), length)).point
    if at is None:
        point, far = _nearest_on_block(s, blocks[to], station)
    else:
        point = [float(v) for v in (at.split(",") if isinstance(at, str) else at)]
        if len(point) != 3:
            raise TableError(f"{tie_id}: --at is where on the block, x,y,z in metres, not {at!r}")
        _, off = _nearest_on_block(s, blocks[to], point)
        if off > TIE_ON_BLOCK_M:
            raise TableError(f"{tie_id}: ({', '.join(f'{v:g}' for v in point)}) is {off:.2f} m off {to}'s faces, so it is not on it: leave --at out for the nearest point of {to} to {line_id} at {at_m:.2f} m")
        far = math.dist(point, station)
    made = {"id": tie_id, "line": line_id, "at_m": round(float(at_m), 4), "to": to, "point": point, "holds": holds}
    if why:
        made["why"] = why
    if with_:
        made["with"] = with_
    things = {tie_id: ("ties", made, None)}
    pairs, homes = _pairs(s), structure.home(s)
    taken = set(structure.things(s)) | {tie_id}
    group = [(tie_id, 1)]
    old = {t.get("id"): t for t in s.ties if isinstance(t, dict)}
    for other, sense in pairs.get(line_id, ()):  # the same tie on each copy of the line, to the same block
        if other not in lines:
            continue
        there_length = structure.as_filed(lines[other]).path.length
        there_at = at_m if sense > 0 else round(there_length - at_m, 4)
        there_station = structure.as_filed(lines[other]).path.station_at(min(max(there_at, 0.0), there_length)).point
        there_point, _ = _nearest_on_block(s, blocks[to], there_station)
        mine = next((p for p, _ in pairs.get(tie_id, ()) if p in old and old[p].get("line") == other), None)
        copy_id = mine or _copy_id(tie_id, homes[line_id]["id"] if line_id in homes else line_id, homes[other]["id"] if other in homes else other, taken)
        taken.add(copy_id)
        things[copy_id] = ("ties", {**made, "id": copy_id, "line": other, "at_m": there_at, "point": there_point}, None)
        group.append((copy_id, sense))
    new_pairs = {i: [[o, a * b] for o, b in group if o != i] for i, a in group} if len(group) > 1 else None
    if new_pairs:
        pairs = {**pairs, **new_pairs}
    return _put(folder, s, {}, {"by": by, "did": "tie", "thing": tie_id, "words": _tie_words(made, far) + (f"; and on each copy of {line_id}: {', '.join(i for i in things if i != tie_id)}" if len(things) > 1 else ""),
                                **({"kept_as_was": _kept_words(kept, made)} if kept else {})},
                things, pairs if new_pairs else None, own=set(things))


@_locked
def untie(folder, tie_id: str, by: str = "agent") -> list:
    """Take a tie away, and its copies on the copies of its line."""
    s = read(folder)
    ties = {t.get("id"): t for t in s.ties if isinstance(t, dict)}
    if tie_id not in ties:
        raise TableError(f"{tie_id!r} is not a tie of {s.name}: its ties are {', '.join(ties) or 'none'}")
    pairs = _pairs(s)
    gone = [tie_id] + [o for o, _ in pairs.get(tie_id, ()) if o in ties]
    pairs = {thing: [p for p in likes if p[0] not in gone] for thing, likes in pairs.items() if thing not in gone}
    return _put(folder, s, {}, {"by": by, "did": "untie", "thing": tie_id}, {i: ("ties", None, None) for i in gone}, pairs)


def _phase_said(s: Structure, phase_id) -> str:
    """A phase by its name, as a person says it (its id where it has none)."""
    p = next((x for x in s.phases if isinstance(x, dict) and x.get("id") == phase_id), None)
    return str((p or {}).get("name") or phase_id)


def _container_words(s: Structure, c: dict) -> str:
    """One line for a container: how much, where it hangs, when it is there, what waters it."""
    on = c.get("on") or {}
    out = f"{c['id']}: {c.get('volume_l'):g} litres"
    if "line" in on:
        line = next((m for m in s.lines if m.id == on.get("line")), None)
        up = ""
        if line is not None and isinstance(on.get("at_m"), (int, float)):
            f = structure.as_filed(line)
            level = s.site.get("ground", {}).get("level_m", 0.0) if isinstance(s.site, dict) else 0.0
            up = f", {f.path.station_at(min(max(on['at_m'], 0.0), f.path.length)).point[2] - level:.1f} m above the ground"
        if c.get("size_mm"):
            out += f" ({' x '.join(f'{v:g}' for v in c['size_mm'])} mm)"
        out += f" hung on {on.get('line')}'s {on['side'] + ' face' if on.get('side') else 'centre line'} {on.get('at_m', 0):.2f} m along it{up}"
    else:
        if c.get("size_mm"):
            out += f" ({' x '.join(f'{v:g}' for v in c['size_mm'])} mm)"
        level = s.site.get("ground", {}).get("level_m", 0.0) if isinstance(s.site, dict) else 0.0
        point = on.get("point") or [0.0, 0.0, 0.0]
        out += f" hung on {on.get('block')} at ({', '.join(f'{v:g}' for v in point)}), {point[2] - level:.1f} m above the ground"
    out += f", from {_phase_said(s, c['from'])}" if c.get("from") else ", from the start"
    if c.get("until"):
        out += f", off at {_phase_said(s, c['until'])}"
    if c.get("until_bond"):
        out += f", off once {c['until_bond']} is recorded tested"
    if not c.get("until") and not c.get("until_bond"):
        out += ", for good"
    by = [r["id"] for r in s.routes if isinstance(r, dict) and c["id"] in (r.get("serves") or [])]
    out += f"; watered by {', '.join(by)}" if by else "; nothing waters it yet"
    return out + (f" ({c['why']})" if c.get("why") else "")


def _route_line_words(r: dict) -> str:
    """One line for a route: what it carries, how long it runs along the timber, how much of that is channel, bore and clipped, its stretches, what it serves."""
    stretches = [x for x in r.get("along") or [] if isinstance(x, dict) and isinstance(x.get("from_m"), (int, float)) and isinstance(x.get("to_m"), (int, float))]
    how = {}
    for x in stretches:
        how[x.get("as")] = how.get(x.get("as"), 0.0) + abs(x["to_m"] - x["from_m"])
    length = sum(how.values())
    shares = ", ".join(f"{how[k]:.2f} m {k}" for k in ("channel", "bore", "clipped") if how.get(k))
    runs = ", then ".join(f"{x['line']} {x['from_m']:.2f} to {x['to_m']:.2f} m" + (f" ({x['face']})" if x.get("face") else "") for x in stretches)
    return (f"{r['id']}: carries {r.get('what')}" + (f" in {r['diameter_mm']:g} mm" if r.get("diameter_mm") else "") + f", {length:.2f} m along the timber ({shares}): {runs}"
            + f"; serves {', '.join(r.get('serves') or []) or 'nothing'}")


@_locked
def container(folder, container_id: str, line_at: str | None = None, volume_l: float | None = None, side: str | None = None, size=None, from_phase: str | None = None, until: str | None = None,
              until_bond: str | None = None, why: str | None = None, on_block: str | None = None, at=None, by: str = "agent", clear=()) -> list:
    """Hang a container (soil above the ground, for adding plants at height) on a line at a station (`line_at`, as P2@3.1), or on a block at a point. Given again, it is changed:
    what is not given again (its volume, side on the same line, size, years, why) is kept, and the answer says so; a name in `clear` takes that one away.
    Where the line has copies in other modules, each gets a container of its own at its own station; what waters each is the copy of its route in that module, where there is one."""
    s = read(folder)
    _named_elsewhere(s, container_id, "containers")
    had = next((c for c in s.containers if isinstance(c, dict) and c.get("id") == container_id), None) or {}
    kept = []
    if volume_l is None and had.get("volume_l") is not None:
        volume_l = had["volume_l"]
        kept.append("volume_l")
    if line_at is not None and side is None and "side" not in clear and (had.get("on") or {}).get("side") and (had.get("on") or {}).get("line") == str(line_at).partition("@")[0]:
        side = had["on"]["side"]
        kept.append("side")
    for key, value in (("size_mm", size), ("from", from_phase), ("until", until), ("until_bond", until_bond), ("why", why)):
        if value is None and had.get(key) is not None and key not in clear:
            kept.append(key)
    size = size if size is not None or "size_mm" in clear else had.get("size_mm")
    from_phase = from_phase if from_phase is not None or "from" in clear else had.get("from")
    until = until if until is not None or "until" in clear else had.get("until")
    until_bond = until_bond if until_bond is not None or "until_bond" in clear else had.get("until_bond")
    why = why if why is not None or "why" in clear else had.get("why")
    lines = {m.id: m for m in s.lines}
    blocks = {b.get("id"): b for b in s.blocks if isinstance(b, dict)}
    if (line_at is None) == (on_block is None):
        raise TableError(f"{container_id}: a container hangs on a line at a station (<line>@<m>) or on a block (--on-block=<block> --at=x,y,z), one of the two")
    if not isinstance(volume_l, (int, float)) or volume_l <= 0:
        raise TableError(f"{container_id}: --volume is how much soil it holds, in litres")
    if line_at is not None:
        line_id, _, at_text = str(line_at).partition("@")
        if line_id not in lines:
            raise TableError(f"{container_id}: {line_id!r} is not a line of {s.name}")
        try:
            at_m = float(at_text)
        except ValueError:
            raise TableError(f"{container_id}: where on {line_id} is <line>@<m>, metres along it, not {line_at!r}") from None
        length = structure.as_filed(lines[line_id]).path.length
        if not -1e-3 <= at_m <= length + 1e-3:
            raise TableError(f"{container_id}: {at_m:g} m is not along {line_id}, which runs {length:.3f} m")
        if side is not None and side not in structure.SIDES:
            raise TableError(f"{container_id}: --side is one of {', '.join(structure.SIDES)}, not {side!r}")
        on = {"line": line_id, "at_m": round(at_m, 4), **({"side": side} if side else {})}
    else:
        if on_block not in blocks:
            raise TableError(f"{container_id}: {on_block!r} is not a block of {s.name}: its blocks are {', '.join(blocks) or 'none'}")
        try:
            point = [float(v) for v in (at.split(",") if isinstance(at, str) else at)]
        except (TypeError, ValueError, AttributeError):
            point = []
        if len(point) != 3:
            raise TableError(f"{container_id}: --at is where on {on_block} it hangs, x,y,z in metres")
        _, off = _nearest_on_block(s, blocks[on_block], point)
        if off > TIE_ON_BLOCK_M:
            raise TableError(f"{container_id}: ({', '.join(f'{v:g}' for v in point)}) is {off:.2f} m off {on_block}'s faces, so it is not on it")
        on = {"block": on_block, "point": point}
    if size is not None:
        try:
            size = [float(v) for v in (size.lower().split("x") if isinstance(size, str) else size)]
        except ValueError:
            size = None
        if not size or len(size) != 3:
            raise TableError(f"{container_id}: --size is width x depth x height in millimetres, as 400x300x300")
    years = structure.phase_years(s)
    for key, value in (("--from", from_phase), ("--until", until)):
        if value is not None and value not in years:
            raise TableError(f"{container_id}: {key}={value} is not a phase of {s.name}: its phases are {', '.join(years) or 'none (phase <folder> <id> <year> <name> makes one)'}")
    known = structure.things(s)
    if until_bond is not None and known.get(until_bond, ("",))[0] != "bonds":
        raise TableError(f"{container_id}: --until-bond={until_bond} is not a bond of {s.name}")
    chose = ""
    if "line" in on and not on.get("side") and "side" not in clear:  # no face given: the first face its box is clear on, as room.containers would judge it, written into the file and said
        face, chose = room.clear_face(s, on["line"], on["at_m"], float(volume_l), size, from_phase, until)
        if face:
            on["side"] = face
    made = {"id": container_id, "on": on, "volume_l": float(volume_l), "size_mm": size, "from": from_phase, "until": until, "until_bond": until_bond}
    if why:
        made["why"] = why
    things = {container_id: ("containers", made, None)}
    pairs, homes = _pairs(s), structure.home(s)
    new_pairs = None
    if "line" in on:
        old = {c.get("id"): c for c in s.containers if isinstance(c, dict)}
        taken = set(known) | {container_id}
        group = [(container_id, 1)]
        filed = {i: structure.as_filed(m) for i, m in lines.items()}
        for other, sense in pairs.get(on["line"], ()):
            if other not in lines:
                continue
            there_length = filed[other].path.length
            there = {**on, "line": other, "at_m": on["at_m"] if sense > 0 else round(there_length - on["at_m"], 4)}
            if on.get("side") and on["line"] in homes and other in homes:
                try:
                    there["side"] = _side_of_copy(filed[on["line"]], filed[other], on["at_m"], on["at_m"], on["side"], sense, homes[on["line"]], homes[other])
                except (KeyError, ValueError, IndexError):
                    pass
            mine = next((p for p, _ in pairs.get(container_id, ()) if p in old and (old[p].get("on") or {}).get("line") == other), None)
            copy_id = mine or _copy_id(container_id, homes[on["line"]]["id"] if on["line"] in homes else on["line"], homes[other]["id"] if other in homes else other, taken)
            taken.add(copy_id)
            things[copy_id] = ("containers", {**copy.deepcopy(made), "id": copy_id, "on": there}, None)
            group.append((copy_id, sense))
        if len(group) > 1:
            new_pairs = {**pairs}
            _regroup(new_pairs, group)
    words = _container_words(s, made) + (f"; and on each copy of {on['line']}: {', '.join(i for i in things if i != container_id)}" if len(things) > 1 else "") + (f". {chose.rstrip('.')}" if chose else "")
    return _put(folder, s, {}, {"by": by, "did": "container", "thing": container_id, "words": words, **({"kept_as_was": _kept_words(kept, {**made, "side": on.get("side")})} if kept else {})}, things, new_pairs, own=set(things))


@_locked
def uncontainer(folder, container_id: str, by: str = "agent") -> list:
    """Take a container away, and its copies. Refused, naming them, while plants are planted in it; a route that served it no longer names it."""
    s = read(folder)
    held = {c.get("id"): c for c in s.containers if isinstance(c, dict)}
    if container_id not in held:
        raise TableError(f"{container_id!r} is not a container of {s.name}: its containers are {', '.join(held) or 'none'}")
    pairs = _pairs(s)
    gone = [container_id] + [o for o, _ in pairs.get(container_id, ()) if o in held]
    planted = [p["id"] for p in s.plants if isinstance(p, dict) and p.get("bed") in gone]
    if planted:
        raise TableError(f"{container_id} cannot be taken away while plants are planted in it: {', '.join(planted)}. Unplant them first, or plant them in a bed")
    things = {i: ("containers", None, None) for i in gone}
    served = [r for r in s.routes if isinstance(r, dict) and any(x in gone for x in r.get("serves") or [])]
    for r in served:
        things[r["id"]] = ("routes", {**r, "serves": [x for x in r["serves"] if x not in gone]}, None)
    pairs = {thing: [p for p in likes if p[0] not in gone] for thing, likes in pairs.items() if thing not in gone}
    words = f"took {container_id} away" + (f" and its copies {', '.join(gone[1:])}" if len(gone) > 1 else "") + (f"; {', '.join(r['id'] for r in served)} no longer serve{'s' if len(served) == 1 else ''} it" if served else "")
    return _put(folder, s, {}, {"by": by, "did": "uncontainer", "thing": container_id, "words": words}, things, pairs)


def _stretches(text: str) -> list:
    """--along= as typed: <line>:<from>-<to>[:channel|bore|clipped][@<face>], several by commas."""
    out = []
    for part in [p.strip() for p in str(text).split(",") if p.strip()]:
        face = None
        if "@" in part:
            part, face = part.rsplit("@", 1)
        bits = part.split(":")
        if len(bits) not in (2, 3) or "-" not in bits[1][1:]:
            raise TableError(f"a stretch is <line>:<from>-<to>[:channel|bore|clipped][@<face>], not {part!r}")
        cut = bits[1].index("-", 1)
        try:
            f, t = float(bits[1][:cut]), float(bits[1][cut + 1:])
        except ValueError:
            raise TableError(f"a stretch's from and to are metres along its line, not {bits[1]!r}") from None
        how = bits[2] if len(bits) == 3 else ("channel" if face else "bore")
        out.append({"line": bits[0], "from_m": f, "to_m": t, "as": how, **({"face": face} if face else {})})
    return out


@_locked
def route(folder, route_id: str, what: str, along, serves=None, from_point=None, diameter_mm: float | None = None, by: str = "agent", clear=()) -> list:
    """Run a conduit (water, nutrient, sensor, power) through or on the members: its stretches, each along a line as a channel in a face, a bore along the middle or clipped on a face, each following on from the last; and what it serves. Given again, it is changed.
    Where every line it runs along has a copy in another module, that module gets a route of its own along the copies, serving the copies of what it serves."""
    s = read(folder)
    _named_elsewhere(s, route_id, "routes")
    stretches = _stretches(along) if isinstance(along, str) else list(along)
    had = next((r for r in s.routes if isinstance(r, dict) and r.get("id") == route_id), None)
    serves = None if serves is None else [x.strip() for x in serves.split(",") if x.strip()] if isinstance(serves, str) else list(serves or [])
    made = {"id": route_id, "what": what, "along": stretches, "serves": serves}
    if from_point is not None:
        try:
            made["from"] = [float(v) for v in (from_point.split(",") if isinstance(from_point, str) else from_point)]
        except ValueError:
            raise TableError(f"{route_id}: --from is where it comes from, x,y,z in metres") from None
    if diameter_mm is not None:
        made["diameter_mm"] = float(diameter_mm)
    kept = _keep_unsaid(made, had, ("serves", "from", "diameter_mm"), clear)  # given again, what is not given again is kept
    if made["serves"] is None:
        made["serves"] = []
    serves = made["serves"]
    known = structure.things(s)
    filed = {m.id: structure.as_filed(m) for m in s.lines}
    wrong = structure.route_faults(made, known, filed)
    if wrong:
        raise TableError(f"{route_id}: " + "; ".join(wrong))
    things = {route_id: ("routes", made, None)}
    pairs, homes = _pairs(s), structure.home(s)
    new_pairs, missed = None, []
    here = homes.get(stretches[0]["line"]) if stretches else None
    if here is not None and all(homes.get(x["line"], {}).get("id") == here["id"] for x in stretches):
        old = {r.get("id"): r for r in s.routes if isinstance(r, dict)}
        had = _copies_by_module(s, pairs, homes, route_id)
        taken, group = set(known) | {route_id}, [(route_id, 1)]
        for there in [m for m in s.modules if isinstance(m, dict) and m is not here and m.get("type") == here.get("type")]:
            mapped = []
            for x in stretches:
                found = _copies_by_module(s, pairs, homes, x["line"]).get(there["id"])
                if not found:
                    break
                other, sense = found
                length = filed[other].path.length
                y = {**x, "line": other}
                if sense < 0:
                    y["from_m"], y["to_m"] = round(length - x["from_m"], 4), round(length - x["to_m"], 4)
                if x.get("face"):
                    try:
                        y["face"] = _side_of_copy(filed[x["line"]], filed[other], min(x["from_m"], x["to_m"]), max(x["from_m"], x["to_m"]), x["face"], sense, here, there)
                    except (KeyError, ValueError, IndexError):
                        pass
                mapped.append(y)
            if len(mapped) != len(stretches):
                missed.append(there["id"])
                continue
            served = [(_copies_by_module(s, pairs, homes, x).get(there["id"]) or (x if homes.get(x) is None else None, 1))[0] for x in serves]
            copy_id = had[there["id"]][0] if there["id"] in had and had[there["id"]][0] in old else _copy_id(route_id, here["id"], there["id"], taken)
            taken.add(copy_id)
            things[copy_id] = ("routes", {**copy.deepcopy(made), "id": copy_id, "along": mapped, "serves": [x for x in served if x]}, None)
            group.append((copy_id, 1))
        if len(group) > 1:
            new_pairs = {**pairs}
            _regroup(new_pairs, group)
    words = _route_line_words(made) + (f"; and on each copy of {here['id']}: {', '.join(i for i in things if i != route_id)}" if len(things) > 1 else "") + (f"; not on {', '.join(missed)}, which has no copy of every line it runs along" if missed else "")
    return _put(folder, s, {}, {"by": by, "did": "route", "thing": route_id, "words": words, **({"kept_as_was": _kept_words(kept, made)} if kept else {})}, things, new_pairs, own=set(things))


@_locked
def unroute(folder, route_id: str, by: str = "agent") -> list:
    """Take a route away, and its copies; a container it served is then watered by nothing, and the line says so."""
    s = read(folder)
    held = {r.get("id"): r for r in s.routes if isinstance(r, dict)}
    if route_id not in held:
        raise TableError(f"{route_id!r} is not a route of {s.name}: its routes are {', '.join(held) or 'none'}")
    pairs = _pairs(s)
    gone = [route_id] + [o for o, _ in pairs.get(route_id, ()) if o in held]
    things = {i: ("routes", None, None) for i in gone}
    still = {x for r in s.routes if isinstance(r, dict) and r.get("id") not in gone for x in r.get("serves") or []}
    dry = [c for c in s.containers if isinstance(c, dict) and any(c.get("id") in (held[g].get("serves") or []) for g in gone) and c.get("id") not in still]
    pairs = {thing: [p for p in likes if p[0] not in gone] for thing, likes in pairs.items() if thing not in gone}
    words = f"took {route_id} away" + (f" and its copies {', '.join(gone[1:])}" if len(gone) > 1 else "") + (f"; nothing waters {', '.join(c['id'] for c in dry)} now" if dry else "")
    return _put(folder, s, {}, {"by": by, "did": "unroute", "thing": route_id, "words": words}, things, pairs)


def _run_on(path: BezierPath, at_start: bool, by_m: float) -> BezierPath:
    """A path run on at one end by `by_m` (its end tangent carried straight, as one more anchor), or cut back where `by_m` is below nothing; the rest of the curve as it was, to the digit."""
    if at_start:
        return _run_on(path.reversed(), False, by_m).reversed()
    anchors = list(path.anchors)
    if by_m >= 0:
        end = anchors[-1]
        way = unit(path.velocity(path.segment_count - 1, 1.0))
        tip = tuple(c + w * by_m for c, w in zip(end.co, way))
        anchors[-1] = Anchor(end.co, end.handle_left, tuple(c + w * by_m / 3.0 for c, w in zip(end.co, way)), end.depth_axis)
        anchors.append(Anchor(tip, tuple(c + w * 2.0 * by_m / 3.0 for c, w in zip(end.co, way)), tuple(c + w * (by_m + by_m / 3.0) for c, w in zip(end.co, way)), end.depth_axis))
        return structure.path_of(anchors)
    keep = path.length + by_m
    seg, t = path._locate(keep)
    p0, p1, p2, p3 = path._controls(seg)
    lerp = lambda a, b: tuple(x + (y - x) * t for x, y in zip(a, b))
    a, b, c = lerp(p0, p1), lerp(p1, p2), lerp(p2, p3)
    d, e = lerp(a, b), lerp(b, c)
    f = lerp(d, e)
    head = anchors[:seg + 1]
    first = head[-1]
    head[-1] = Anchor(first.co, first.handle_left, a, first.depth_axis)
    cut = path.station_at(keep)
    head.append(Anchor(f, d, tuple(2 * x - y for x, y in zip(f, d)), cut.depth_axis))
    return structure.path_of(head)


def _held_in_place(s: Structure, shifts: dict) -> tuple[dict, list, list]:
    """Everything stated along lines whose ends run on or are cut back, kept where it is in space: `shifts` is {line id: (how far each station moves, the line's new length)}.
    Gives (the things changed, for `_put`; the ids kept in place; [(id, line, where it would be)] for each that would fall off the piece)."""
    things, kept, fallen = {}, [], []

    def at(line_id, value, who):
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            return value
        moved, length, _ = shifts[line_id]
        new = round(value + moved, 6)
        if new < -1e-3 or new > length + 1e-3:
            fallen.append((who, line_id, new))
        return min(max(new, 0.0), length)

    for kind in ("cables", "living_members", "bonds", "meetings", "passes", "sensors", "ties", "containers", "routes"):
        for x in getattr(s, kind):
            if not isinstance(x, dict):
                continue
            y = copy.deepcopy(x)
            if kind == "containers":
                if isinstance(y.get("on"), dict) and y["on"].get("line") in shifts:
                    y["on"]["at_m"] = at(y["on"]["line"], y["on"].get("at_m"), y["id"])
            if kind == "routes":
                for st in y.get("along") or []:
                    if isinstance(st, dict) and st.get("line") in shifts:
                        st["from_m"], st["to_m"] = at(st["line"], st.get("from_m"), y["id"]), at(st["line"], st.get("to_m"), y["id"])
            line_key = "line" if kind in ("cables", "ties") else "along" if kind == "living_members" else "on" if kind == "sensors" else None
            line_id = y.get(line_key) if line_key else None
            if line_id in shifts and (kind != "cables" or y.get("kind") == "along"):
                if kind in ("cables", "living_members"):
                    old_length = shifts[line_id][2]
                    y["from_m"] = at(line_id, y.get("from_m") or 0.0, y["id"])
                    y["to_m"] = at(line_id, old_length if y.get("to_m") is None else y["to_m"], y["id"])  # "to its end" is said as where its end was, so that it stays
                    for fix in y.get("fixings") or []:
                        if isinstance(fix, dict):
                            fix["at_m"] = at(line_id, fix.get("at_m"), y["id"])
                else:
                    y["at_m"] = at(line_id, y.get("at_m"), y["id"])
            for end in (y.get("ends") if kind == "cables" else y.get("joins") if kind in ("bonds", "meetings", "passes") else None) or []:
                if isinstance(end, dict) and end.get("line") in shifts:
                    end["at_m"] = at(end["line"], end.get("at_m"), y["id"])
            if y != x:
                things[y["id"]] = (kind, y, None)
                kept.append(y["id"])
    return things, kept, fallen


@_locked
def extend(folder, line_id: str, start_m: float | None = None, end_m: float | None = None, take_with: bool = False, by: str = "agent") -> list:
    """Run a timber on at one end, along its own way there (the end's tangent carried straight), or cut it back where the figure is below nothing; its copies follow.
    Everything stated along it keeps its place in space: run on at its start, every station grows by what was added; at its end, none moves. Refused, naming them, where cutting back would leave something stated off the piece, unless `take_with`, which takes those away."""
    s = read(folder)
    lines = {m.id: m for m in s.lines}
    if line_id not in lines:
        raise TableError(f"{line_id!r} is not a line of {s.name}")
    if (start_m is None) == (end_m is None):
        raise TableError("extend is given --start=<m> or --end=<m>: how far to run it on at that end (below nothing cuts it back)")
    at_start, by_m = (True, float(start_m)) if start_m is not None else (False, float(end_m))
    old = structure.as_filed(lines[line_id]).path
    if by_m <= -old.length + 0.05:
        raise TableError(f"{line_id} is {old.length:.3f} m long, so it cannot be cut back {-by_m:.3f} m")
    if abs(by_m) < 1e-6:
        raise TableError("extend is given a length other than nothing")
    pairs, homes = _pairs(s), structure.home(s)
    new, shifts = {}, {}
    new[line_id] = _run_on(old, at_start, by_m)
    shifts[line_id] = (by_m if at_start else 0.0, new[line_id].length, old.length)
    for other, sense in pairs.get(line_id, ()):
        if other in lines and line_id in homes and other in homes:
            there = structure.as_filed(lines[other]).path
            there_start = at_start if sense > 0 else not at_start  # a copy drawn from its other end runs on at its other end
            new[other] = _run_on(there, there_start, by_m)
            shifts[other] = (by_m if there_start else 0.0, new[other].length, there.length)
    things, kept, fallen = _held_in_place(s, shifts)
    if fallen and not take_with:
        raise TableError(f"{line_id} cut back {-by_m:.3f} m at its {'start' if at_start else 'end'} would leave off the piece: " + ", ".join(f"{who} (at {where:.3f} m of {line})" for who, line, where in dict.fromkeys(fallen)) + ". Take them away first, or extend with --with to take them with it")
    gone = sorted({who for who, _, _ in fallen})
    for who in gone:
        kind = things.get(who, (structure.things(s).get(who, ("",))[0],))[0]
        things[who] = (kind, None, None)
        kept = [k for k in kept if k != who]
    for p in s.plants:  # a cable taken with it is no longer climbed
        if isinstance(p, dict) and any(step in gone for step in p.get("climbs") or []):
            things[p["id"]] = ("plants", {**p, "climbs": [step for step in p["climbs"] if step not in gone]}, None)
    end = "start" if at_start else "end"
    did = "runs on" if by_m > 0 else "is cut back"
    kept_part = ""
    if by_m > 0:  # the timber that was there is not moved: said from the two curves, sampled
        old_path = structure.as_filed(lines[line_id]).path
        far = max(math.dist(old_path.station_at(old_path.length * k / 40).point, new[line_id].station_at(min(new[line_id].length, old_path.length * k / 40 + (by_m if at_start else 0.0))).point) for k in range(41))
        kept_part = f"; the timber that was there keeps its curve (no point of it moves more than {far * 1000:.1f} mm)"
    words = (f"{line_id} {did} {abs(by_m) * 1000:.0f} mm at its {end}" + (", straight on along the way its end points" if by_m > 0 else "") + f", now {new[line_id].length:.2f} m" + kept_part
             + (f" (and its cop{'y' if len(new) == 2 else 'ies'} {', '.join(i for i in new if i != line_id)})" if len(new) > 1 else "")
             + (f"; {len(kept)} thing{'s' if len(kept) != 1 else ''} along it keep{'s' if len(kept) == 1 else ''} their place ({', '.join(kept[:8])}{' ...' if len(kept) > 8 else ''})" if kept else "; nothing stated along it moves")
             + (f"; taken with it: {', '.join(gone)}" if gone else ""))
    hangs = _hanging(s, set(new))
    own = set(new) | {i for kind in ("cables", "members", "bonds", "meetings", "passes", "sensors", "ties", "containers", "routes") for i in hangs[kind]}
    return _put(folder, s, new, {"by": by, "did": "extend", "thing": line_id, "words": words}, things, own=own - set(gone))


LAP_CUTS = {"half": 0.5, "first": 1.0, "second": 0.0}  # how a lap's pass is shared: always a notch in both or one, never one timber laid on the other


def _cut_share(value: str) -> float:
    """--cut= as typed: half, first, second, or the share (0 to 1) cut out of the first timber named."""
    text = str(value).strip().lower()
    if text in LAP_CUTS:
        return LAP_CUTS[text]
    try:
        share = float(text[:-1]) / 100.0 if text.endswith("%") else float(text)
    except ValueError:
        raise TableError(f"--cut is half, first, second, or the share of the pass cut out of the first timber (0 to 1), not {value!r}") from None
    if not 0.0 <= share <= 1.0:
        raise TableError(f"--cut is a share from 0 to 1 of the pass, cut out of the first timber; {value!r} is not")
    return share


def _cut_words(meeting: dict) -> str:
    """How a lap's pass is shared, in words."""
    share, (a, b) = meeting["cut_share"], [e.get("line") for e in meeting["joins"]]
    if share == 1.0:
        return f", cut all out of {a}"
    if share == 0.0:
        return f", cut all out of {b}"
    return f", cut {share * 100:g}% out of {a} and {(1 - share) * 100:g}% out of {b}"


def _cut_said(meeting: dict) -> str:
    """How a lap's pass is shared, as a move says it: cut half and half, all out of P3, or 0.3 out of P3, the rest out of P4."""
    share, (a, b) = meeting["cut_share"], [e.get("line") for e in meeting["joins"]]
    if share == 0.5:
        return ", cut half and half"
    if share in (0.0, 1.0):
        return f", cut all out of {a if share == 1.0 else b}"
    return f", cut {share:g} out of {a}, the rest out of {b}"


def _share_or_number(value: str) -> float:
    """A figure as typed: 50% is a share, 0.5; anything else a number."""
    text = str(value).strip()
    if text.endswith("%"):
        try:
            return float(text[:-1]) / 100.0
        except ValueError:
            raise TableError(f"{value!r} is not a share: a share is typed as 50%") from None
    return _number_or_none(text)


def _is_share(want: dict) -> bool:
    if want.get("as") == "share":
        return True
    return wants_module is not None and (wants_module.WHAT.get(want.get("what")) or {}).get("unit") == "share"


MONTH_NAMES = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")


def _months_said(months) -> str:
    """Months by number, in words: "December, January and February"."""
    names = [MONTH_NAMES[m - 1] for m in months if isinstance(m, int) and 1 <= m <= 12]
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1] if names else ""


def _want_words(want: dict) -> str:
    """A want in words, a share said as a percent: shade of P.bench by y5, at most 30%; an opening and months said as they are asked."""
    def figure(v):
        return f"{v * 100:g}%" if _is_share(want) else f"{v:g}"
    o = want.get("opening_m") if isinstance(want.get("opening_m"), dict) else None
    return (f"{want.get('what')} of {want.get('of')}" + (f" by {want['by']}" if want.get("by") else "")
            + (f", an opening {o.get('width', 0):.2f} m wide and {o.get('height', 0):.2f} m high" if o else "")
            + (f", in {_months_said(want['months'])}" if isinstance(want.get("months"), list) and want["months"] else "")
            + (f", at least {figure(want['least'])}" if isinstance(want.get("least"), (int, float)) else "") + (f", at most {figure(want['most'])}" if isinstance(want.get("most"), (int, float)) else ""))


class _WantRefused(TableError):
    """A want refused for its own shape (no measure of that name, of something not there, a figure out of range): the command line prints the want's usage after it."""


def _want_usage(what: str | None = None) -> str:
    """The want's own usage and each measure in a line (the wants check's words); where the wants check is not in this checkout, the usage line alone."""
    if wants_module is not None and hasattr(wants_module, "usage"):
        return wants_module.usage(what)
    return __doc__[__doc__.index("    python -m bower.table want ") :].split("\n", 1)[0].strip()


def _want_asked(option: str, text: str):
    """--opening or --months as typed, read by the wants check's own reader (wants.opening_from, wants.months_from); refused in its words."""
    reader = getattr(wants_module, {"opening": "opening_from", "months": "months_from"}[option], None) if wants_module is not None else None
    if reader is None:
        raise TableError(f"--{option} is not read in this checkout yet: the measure it is for is not built")
    try:
        return reader(text)
    except ValueError as e:
        raise TableError(str(e)) from None


@_locked
def want(folder, want_id: str, what: str, of: str, by_phase: str | None = None, least: float | None = None, most: float | None = None, note: str | None = None, by: str = "agent", as_share: bool = False, clear=(),
         opening: dict | None = None, months: list | None = None) -> list:
    """Say what the design is for, as a figure some measure gives (bower/wants.py's WHAT): of what, by which year, the least and the most that will do. Refused, in words, where it wants something that is not there. Given again, it is changed.

    `as_share` (a percent typed on cover): the figures are shares of what is to be covered, 100% to its end, kept as `"as": "share"` on the want for the wants check to read.
    `opening` ({"width", "height"}, metres: a gate) and `months` (numbers 1 to 12: in-flower) are kept as "opening_m" and "months"; given again without them, kept while the measure is the same."""
    s = read(folder)
    _named_elsewhere(s, want_id, "wants")
    made = {"id": want_id, "what": what, "of": of, "by": by_phase, "least": least, "most": most}
    if opening is not None:
        made["opening_m"] = opening
    if months is not None:
        made["months"] = months
    if as_share and not _is_share(made):
        if what != "cover":
            raise _WantRefused(f"{want_id}: a percent is a share of what is to be covered, so it is given on cover, not on {what}")
        made["as"] = "share"
    if note:
        made["note"] = note
    had = next((w for w in s.wants if isinstance(w, dict) and w.get("id") == want_id), None) or {}
    same = had.get("what") == what  # its figures are kept only while it wants the same measure
    if same and (least is not None or most is not None) and not as_share and had.get("as") == "share" and "as" not in clear:
        pass  # figures typed afresh without a percent are not shares
    elif same and least is None and most is None and "as" not in clear:
        _keep_unsaid(made, had, ("as",))
    kept = _keep_unsaid(made, had, ("by", "note") + (("least", "most", "opening_m", "months") if same else ()), clear)
    if wants_module is not None:
        others = [w for w in s.wants if isinstance(w, dict) and w.get("id") != want_id]
        wrong = [p for p in wants_module.problems(s, others + [made]) if p.startswith(f"{want_id}:")]
        if wrong:
            raise _WantRefused("; ".join(wrong))
    return _put(folder, s, {}, {"by": by, "did": "want", "thing": want_id, **({"kept_as_was": _kept_words(kept, made)} if kept else {})}, {want_id: ("wants", made, None)}, own={want_id})


@_locked
def unwant(folder, want_id: str, by: str = "agent") -> list:
    """Take a want away."""
    s = read(folder)
    if not any(isinstance(x, dict) and x.get("id") == want_id for x in s.wants):
        raise TableError(f"{want_id!r} is not a want of {s.name}")
    return _put(folder, s, {}, {"by": by, "did": "unwant", "thing": want_id}, {want_id: ("wants", None, None)})


# --- living members, bonds, phases and the record -----------------------------------------

def _face_by_word(s: Structure, line_id: str, word: str, from_m=None, to_m=None) -> tuple[str, dict]:
    """The face a word names (up, down, towards-middle, away, clockwise, anticlockwise) at the middle of a run along a line, and what to say of it. Refused, in words, for anything else."""
    side = structure.face_named(s, line_id, word, from_m, to_m)
    if side is None:
        raise TableError(f"{word!r} is not a face: a face is depth+, depth-, width+ or width-, or said as up, down, towards-middle, away, clockwise, anticlockwise, north, south, east or west")
    told = structure.faces(s, line_id, None if from_m is None and to_m is None else ((from_m or 0.0) + (to_m if to_m is not None else next(m for m in s.lines if m.id == line_id).path.length)) / 2.0)
    if side == "":
        raise TableError(f"no face of {line_id} looks within 45 degrees of {word} there: " + ", ".join(f"{face} faces {said['compass']}" for face, said in told["faces"].items()) + _north_said(s))
    homed = line_id in structure.home(s)
    return side, {"word": word, "side": side, "looks": (told["faces"][side]["word"] + ", " if homed else "") + told["faces"][side]["compass"], "at_m": told["at_m"]}


def _north_said(s: Structure) -> str:
    return "" if isinstance(s.site, dict) and s.site.get("north_deg") is not None else " (north taken as +Y: nothing says where north lies; site --north= says)"


LIVING_FIELDS = ("from_m", "to_m", "side", "gap_m", "after", "tie_every_m", "counts", "note")  # what a living member may be given


def _new_or_same(s: Structure, thing_id: str, kind: str) -> None:
    known = structure.things(s)
    if thing_id in known and known[thing_id][0] != kind:
        raise TableError(f"{thing_id!r} is already the name of something in {s.name} that is not one of its {kind.replace('_', ' ')}")


@_locked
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
    entry = {"by": by, "did": "train", "thing": member_id}
    if on_line and fields.get("side") is not None and fields["side"] not in structure.SIDES:
        fields["side"], entry["face"] = _face_by_word(s, along, fields["side"], fields.get("from_m"), fields.get("to_m"))
    member = {"id": member_id, "plant": plant_id, "along": along, "from_m": 0.0, "to_m": None, "side": "depth+" if on_line else None, "gap_m": 0.0 if on_line else None, "after": None, "tie_every_m": None, "counts": None}
    had = next((m for m in s.living_members if isinstance(m, dict) and m.get("id") == member_id), None)
    kept = []
    if had is not None and had.get("along") == along:  # trained again along the same: what is not given again is kept
        cleared = {k for k, v in fields.items() if v == CLEAR}
        fields = {k: v for k, v in fields.items() if v != CLEAR}
        kept = [k for k in LIVING_FIELDS if k not in fields and k not in cleared and had.get(k) is not None and had.get(k) != member.get(k)]
        member.update({k: copy.deepcopy(had[k]) for k in kept})
        if kept:
            entry["kept_as_was"] = _kept_words(kept, member)
    member.update({key: value for key, value in fields.items() if key != "note"})
    if isinstance(member["counts"], (tuple, list)):
        diameter, phase = member["counts"]
        member["counts"] = {"diameter_mm": diameter, "by": phase, "standing": {"status": "given", "source": f"a target, given at the table by {by}; nobody has sized it"}}
    if fields.get("note"):
        member["note"] = fields["note"]
    things, pairs = _trained_with_copies(s, member)
    return _put(folder, s, {}, entry, things, pairs, own=set(things))


@_locked
def bond(folder, bond_id: str, ends, how: str, held_by: str, bark: str, plan, by: str = "hand", note: str | None = None) -> list:
    """Put a bond between two living members, or a living member and a line, or change one.

    `ends` is two of {"living": member, "at_m": ...} or {"line": line, "at_m": ...}; `plan` is
    its steps, each {"state": ..., "by": phase}, a tested step with its {"test": {"what": ...}}.
    """
    s = read(folder)
    _new_or_same(s, bond_id, "bonds")
    thing = {"id": bond_id, "joins": [dict(end) for end in ends], "how": how, "held_by": held_by, "bark": bark, "plan": [dict(step) for step in plan or []] or None}
    if note:
        thing["note"] = note
    had = next((b for b in s.bonds if isinstance(b, dict) and b.get("id") == bond_id), None)
    kept = _keep_unsaid(thing, had, ("how", "held_by", "bark", "plan", "note"))  # given again, what is not given again is kept
    if thing["plan"] is None:
        thing["plan"] = []
    things, pairs = _bonded_with_copies(s, thing)
    return _put(folder, s, {}, {"by": by, "did": "bond", "thing": bond_id, **({"kept_as_was": _kept_words(kept, thing)} if kept else {})}, things, pairs, own=set(things))


@_locked
def phase(folder, phase_id: str, year: int, name: str, by: str = "hand") -> list:
    """Add a phase where its year puts it, or change one where it is (a change that puts it out of order is told, as a fault)."""
    if phase_id in BY:
        raise TableError(f"a phase cannot be called {' or '.join(BY)}: --by= would read it as who made the move")
    s = read(folder)
    _new_or_same(s, phase_id, "phases")
    at = next((n for n, p in enumerate(s.phases) if isinstance(p, dict) and isinstance(p.get("year"), int) and p["year"] > year), len(s.phases))
    return _put(folder, s, {}, {"by": by, "did": "phase", "thing": phase_id}, {phase_id: ("phases", {"id": phase_id, "name": name, "year": year}, at)}, own={phase_id})


def take(folder, what, thing_id: str | None = None, by: str | None = None, keep: bool = False, book: Book | None = None):
    """Two moves under one name. `take(folder, kind, thing_id)` takes a thing away (`take_thing`).
    `take(folder, n)` takes the move offered under number n in the notes beside the folder, and
    `take(folder, "python -m bower.table ...")` makes that command's move (`take_offer`)."""
    if thing_id is None:
        return take_offers(folder, list(what), by=by, keep=keep, book=book) if isinstance(what, (list, tuple)) else take_offer(folder, what, by=by, keep=keep, book=book)
    return take_thing(folder, what, thing_id, by or "hand")


@_locked
def take_thing(folder, kind: str, thing_id: str, by: str = "hand") -> list:
    """Take away a living member or a bond, with its copies, or a phase. Whatever named it is left as it is, and the notes say it names something that is not there."""
    s = read(folder)
    if kind not in ("living_members", "bonds", "phases", "meetings", "sensors") or not any(isinstance(x, dict) and x.get("id") == thing_id for x in getattr(s, kind)):
        raise TableError(f"{thing_id!r} is not one of the {kind.replace('_', ' ')} of {s.name}")
    if kind == "phases":
        naming = sorted(line_id for line_id, stay in s.line_phases.items() if isinstance(stay, dict) and thing_id in (stay.get("from"), stay.get("until")))
        if naming:
            raise TableError(f"{thing_id} cannot be taken away while lines say they come or go with it: {', '.join(naming)}. Say when they are there by another phase first (stays <folder> <line> --from= --until=), or that they are there always (stays <folder> <line> --always)")
        return _put(folder, s, {}, {"by": by, "did": "take", "thing": thing_id}, {thing_id: (kind, None, None)})
    things, pairs = _gone_with_copies(s, kind, thing_id)
    sensors = [x["id"] for x in s.sensors if isinstance(x, dict) and x.get("on") in things] if kind in ("living_members", "bonds") else []
    if sensors:  # a sensor on what goes goes with it, and the move's line names it
        gone = set(things) | set(sensors)
        things.update({i: ("sensors", None, None) for i in sensors})
        pairs = {thing: [pair for pair in likes if pair[0] not in gone] for thing, likes in _pairs(s).items() if thing not in gone}
        pairs = {thing: likes for thing, likes in pairs.items() if likes}
    return _put(folder, s, {}, {"by": by, "did": "take", "thing": thing_id}, things, pairs)


@_locked
def planted(folder, on: str | None, by: str = "hand") -> list:
    """Say the day the structure was planted (YYYY-MM-DD), which turns each phase's year into a date for the record; None takes it away."""
    s = read(folder)
    if on is not None and structure.planting_date(on) is None:
        raise TableError(f"{on!r} is not a day written as YYYY-MM-DD")
    return _put(folder, s, {}, {"by": by, "did": "planted", "thing": "planted_on"}, fields={"planted_on": on})


def _when_words(s: Structure, stay: dict | None) -> str:
    """When a line is there, in words: "there from the start and taken away at year 10 (thinning)"."""
    if not stay:
        return "there always"
    years = structure.phase_years(s)
    names = {p.get("id"): p.get("name") for p in s.phases if isinstance(p, dict)}

    def year(pid):
        return f"year {years.get(pid)} ({names.get(pid) or pid})"
    start, until = stay.get("from"), stay.get("until")
    return ("there from the start" if start is None else f"there from {year(start)}") + (" and stays" if until is None else f" and is taken away at {year(until)}")


@_locked
def stays(folder, line_id: str, start: str | None = None, until: str | None = None, always: bool = False, by: str = "hand") -> list:
    """Say when a line is there: from the phase `start` (the start, where None) until the phase `until` (for good, where None); with `always`, there in every year. Made on the line's copies too; journalled; `back` takes it back. Refused, in words, for a line or phase that is not there, or an `until` not later than its `start`."""
    s = read(folder)
    lines = {m.id for m in s.lines}
    if line_id not in lines:
        raise TableError(f"{line_id!r} is not a line of {s.name}")
    years = structure.phase_years(s)
    if always and (start is not None or until is not None):
        raise TableError("stays is given --always, or --from= and --until=, not both")
    if not always and start is None and until is None:
        raise TableError("stays is given --from=<phase>, --until=<phase> (or both), or --always")
    was_stay = (s.line_phases or {}).get(line_id) if isinstance(s.line_phases, dict) else None
    kept_stay = ""
    if not always and isinstance(was_stay, dict):  # said again with one end: the other end is kept (given as - it is taken away)
        if start is None and was_stay.get("from"):
            start, kept_stay = was_stay["from"], f"kept as it was: from {was_stay['from']} (give --from=- to take it away)"
        if until is None and was_stay.get("until"):
            until, kept_stay = was_stay["until"], f"kept as it was: until {was_stay['until']} (give --until=- to take it away)"
    start = None if start == CLEAR else start
    until = None if until == CLEAR else until
    for word, pid in (("from", start), ("until", until)):
        if pid is not None and pid not in years:
            raise TableError(f"{pid!r} (--{word}) is not a phase of {s.name}: its phases are {', '.join(f'{k} (year {v})' for k, v in years.items()) or 'none: add one with phase <folder> <id> <year> <name>'}")
    if start is not None and until is not None and years[until] <= years[start]:
        raise TableError(f"{line_id} would be taken away at {until} (year {years[until]}), which is not later than {start} (year {years[start]}), when it comes")
    copies = [other for other, _ in _pairs(s).get(line_id, ()) if other in lines]
    now = copy.deepcopy(s.line_phases)
    for i in [line_id] + copies:
        if always:
            now.pop(i, None)
        else:
            now[i] = {"from": start, "until": until}
    stay = None if always else {"from": start, "until": until}
    words = f"{line_id} is {_when_words(s, stay)}" + (f", and so {'is its copy' if len(copies) == 1 else 'are its copies'} {', '.join(copies)}" if copies else "")
    return _put(folder, s, {}, {"by": by, "did": "stays", "line": line_id, "words": words, **({"kept_as_was": kept_stay} if kept_stay else {})}, fields={"line_phases": now}, own={line_id, *copies})


def _home_id(s: Structure, homes: dict, thing_id: str) -> str | None:
    """The module a line, a living member or a bond is in: a bond is in the module of its first end."""
    module = _module_of(s, homes, thing_id)
    if module is not None:
        return module["id"]
    bond_ = next((b for b in s.bonds if isinstance(b, dict) and b.get("id") == thing_id), None)
    if bond_ and bond_.get("joins"):
        end = bond_["joins"][0]
        module = _module_of(s, homes, end.get("line") or end.get("living"))
    return module["id"] if module else None


@_locked
def sense(folder, sensor_id: str, on: str, reads: str, at_m: float | None = None, note: str | None = None, by: str = "hand") -> list:
    """Put a sensor on a line, a living member or a bond (`at_m` along the first two; none on a bond), reading one of structure.SENSOR_READS; given again, it is changed. Copied with its module as a stem is: onto each copy of what it is on, at the same place on the timber. Journalled; `back` takes it back. Refused, in words, where the sensor would be unsound."""
    s = read(folder)
    known = structure.things(s)
    if sensor_id in known and known[sensor_id][0] != "sensors":
        raise TableError(f"{sensor_id!r} is already the name of one of the {known[sensor_id][0].replace('_', ' ')} of {s.name}")
    if on not in known:
        raise TableError(f"{on!r} is not in {s.name}: a sensor is on a line, a living member or a bond")
    sensor = {"id": sensor_id, "on": on, "reads": reads}
    if at_m is not None:
        sensor["at_m"] = at_m
    if note is not None:
        sensor["note"] = note
    had = known[sensor_id][1] if sensor_id in known and isinstance(known[sensor_id][1], dict) else None
    kept = _keep_unsaid(sensor, had, (("at_m",) if had and had.get("on") == on else ()) + ("note",))  # given again, what is not given again is kept
    at_m = sensor.get("at_m")
    things = {sensor_id: ("sensors", sensor, None)}
    pairs, homes = _pairs(s), structure.home(s)
    kept = {}  # its copies as they are, by what each is on
    for other, _ in pairs.get(sensor_id, ()):
        if other in known and known[other][0] == "sensors":
            kept[known[other][1].get("on")] = other
    group, taken, here = [(sensor_id, 1)], set(known) | {sensor_id}, _home_id(s, homes, on)
    kind = known[on][0]
    for other, way in pairs.get(on, ()):
        if other not in known or known[other][0] != kind:
            continue
        there = _home_id(s, homes, other) or other
        copy_id = kept.pop(other, None) or _copy_id(sensor_id, here or on, there, taken)
        taken.add(copy_id)
        made = {**copy.deepcopy(sensor), "id": copy_id, "on": other}
        if at_m is not None and kind == "lines" and way < 0:  # a copy drawn from its other end: the same place on the timber
            made["at_m"] = round(structure.as_filed(known[other][1]).path.length - at_m, 6)
        things[copy_id] = ("sensors", made, None)
        group.append((copy_id, 1))
    for other in kept.values():  # copies no longer wanted
        things[other] = ("sensors", None, None)
        pairs.pop(other, None)
        for likes in pairs.values():
            likes[:] = [pair for pair in likes if pair[0] != other]
    if len(group) > 1:
        _regroup(pairs, group)
    return _put(folder, s, {}, {"by": by, "did": "sense", "thing": sensor_id, **({"kept_as_was": _kept_words(kept, sensor)} if kept else {})}, things, pairs if len(group) > 1 or kept else None, own=set(things))


# --- a structure from nothing: new, beds, views, modules ----------------------------------------

def new(working, name: str | None = None, latitude: float | None = None, north: float | None = None, by: str = "agent") -> Structure:
    """Begin a working copy from nothing: a site, flat ground at level 0, and nothing else. Refused where the folder is there already. `name` is words for what it is; the structure is named as its folder is."""
    working = Path(working)
    if working.exists():
        raise TableError(f"{working} is there already: a new structure is begun in a folder that is not")
    site = structure._site()
    standing = {}
    if latitude is not None:
        latitude = float(latitude)
        if not (math.isfinite(latitude) and -90.0 <= latitude <= 90.0):
            raise TableError(f"a latitude is from -90 (the south pole) to 90 (the north pole) degrees, not {latitude:g}")
        site["latitude_deg"], standing["latitude_deg"] = latitude, {"status": "given", "source": f"given at the table by {by}"}
    if north is not None:
        site["north_deg"], standing["north_deg"] = round(float(north) % 360.0, 6) % 360.0, {"status": "given", "source": f"given at the table by {by}"}
    if standing:
        site["standing"] = standing
    s = Structure(name=working.name, lines=[], site=site, made={"by": "bower.table new", "called": name or working.name, "table": {"begun_from": None, "begun": _now(), "copies": {}}})
    structure.write(s, working, replace=True, sound=False)  # a working copy, which alone may be unsound: here, empty
    return s


EMPTY = "table.empty"
ASKS_EMPTY = "Is there anything here to ask about?"


def _empty_note(s: Structure, folder) -> dict:
    return N.note(EMPTY, [], "unknown", f"There is nothing here yet, so there is nothing to ask. Its ground is flat at {s.site.get('ground', {}).get('level_m', 0.0):g} m" + (f", at latitude {s.site['latitude_deg']:g}" if s.site.get("latitude_deg") is not None else ", and nothing says where on earth it stands") + ".",
                  moves=[{"do": "draw", "command": f"python -m bower.table draw {folder} <id> --section=<width>x<depth mm> --word=<rib, blade ...> --anchors='[[x,y,z], ...]'", "words": f"Draw a first line: python -m bower.table draw {folder} <id> --section=60x140 --word=rib --anchors='[[x,y,z], ...]' (in metres; --depth-towards=up or middle or x,y,z says how its section faces)"},
                         {"do": "bed", "command": f"python -m bower.table bed {folder} <id> --at=<x,y> --radius=<m>", "words": f"Put a bed for a plant: python -m bower.table bed {folder} <id> --at=<x,y> --radius=<m>"},
                         {"do": "view", "command": f"python -m bower.table view {folder} <id> --from=<x,y,z> --to=<x,y,z>", "words": f"Say where it is seen from: python -m bower.table view {folder} <id> --from=<x,y,z> --to=<x,y,z> [--lens=<mm>]"}]
                  + ([] if s.site.get("latitude_deg") is not None else [{"do": "site", "command": f"python -m bower.table site {folder} --latitude=<degrees>", "words": f"Say where on earth it stands: python -m bower.table site {folder} --latitude=<degrees> --north=<degrees>"}]))


def _xy(text, what: str) -> list:
    try:
        out = [float(v) for v in (text.split(",") if isinstance(text, str) else text)]
    except (ValueError, TypeError):
        out = []
    if len(out) not in (2, 3) or not all(math.isfinite(v) for v in out):
        raise TableError(f"{what} is x,y (or x,y,z) in metres, not {text!r}")
    return out


@_locked
def bed(folder, bed_id: str, at, radius_m: float, module: str | None = None, depth_m: float | None = None, by: str = "agent") -> list:
    """Put a bed on the ground at `at` (x,y), of `radius_m`. With `module`, it is that module's, and put in each other module of its type at the same place in it. A line's end on the ground within a bed's radius starts in it, as `parts` says."""
    s = read(folder)
    known = structure.things(s)
    had = next((b for b in s.beds if isinstance(b, dict) and b.get("id") == bed_id), None)
    if had is not None:
        return _bed_moved(folder, s, had, at, radius_m, module, depth_m, by)
    if bed_id in known:
        raise TableError(f"{bed_id!r} is already the name of something in {s.name}")
    if at is None or radius_m is None:
        raise TableError("bed is given --at=<x,y> and --radius=<m>")
    x, y = _xy(at, "--at")[:2]
    level = s.site.get("ground", {}).get("level_m", 0.0)
    made = {"id": bed_id, "at_m": [x, y, level], "radius_m": float(radius_m), "depth_m": depth_m}
    things, group = {bed_id: ("beds", made, None)}, [(bed_id, 1)]
    modules = {m.get("id"): m for m in s.modules if isinstance(m, dict)}
    if module is not None:
        if module not in modules:
            raise TableError(f"{module!r} is not a module of {s.name}: its modules are {', '.join(modules) or 'none'}")
        here = modules[module]
        things[module] = ("modules", {**here, "members": list(here["members"]) + [bed_id]}, None)
        into_point, _ = structure._into(here)
        taken = set(known) | {bed_id}
        for there in s.modules:
            if isinstance(there, dict) and there is not here and there.get("type") == here.get("type"):
                copy_id = _copy_id(bed_id, module, there["id"], taken)
                taken.add(copy_id)
                out_point, _ = structure._out_of(there)
                things[copy_id] = ("beds", {**made, "id": copy_id, "at_m": [round(c, 6) for c in out_point(into_point(made["at_m"]))]}, None)
                things[there["id"]] = ("modules", {**there, "members": list(there["members"]) + [copy_id]}, None)
                group.append((copy_id, 1))
    pairs = None
    if len(group) > 1:
        pairs = _pairs(s)
        _regroup(pairs, group)
    return _put(folder, s, {}, {"by": by, "did": "bed", "thing": bed_id}, things, pairs, own=set(things))


def _bed_moved(folder, s: Structure, had: dict, at, radius_m, module, depth_m, by: str) -> list:
    """A bed that is there already, given again: moved to `at` (its middle) and given `radius_m` and `depth_m` where said, the rest kept; its plants stay in it (a plant names its bed), so their routes are worked out again from its new place; its copies in other modules move with it, each to the same place in its own module."""
    bed_id = had["id"]
    homes, pairs = structure.home(s), _pairs(s)
    here = _module_of(s, homes, bed_id)
    if module is not None and (here or {}).get("id") != module:
        raise TableError(f"{bed_id} is there already" + (f", in module {here['id']}" if here else ", in no module") + f": a bed is not moved into another module (unbed it and put it again)")
    level = s.site.get("ground", {}).get("level_m", 0.0)
    was = [float(c) for c in had.get("at_m") or [0.0, 0.0, level]]
    x, y = _xy(at, "--at")[:2] if at is not None else was[:2]
    radius = float(radius_m) if radius_m is not None else had.get("radius_m")
    made = {**had, "at_m": [x, y, was[2] if len(was) > 2 else level], "radius_m": radius}
    if depth_m is not None:
        made["depth_m"] = depth_m
    if made == had:
        raise TableError(f"{bed_id} is there already, at ({was[0]:g}, {was[1]:g}) with a radius of {had.get('radius_m'):g} m: give --at=<x,y> to move it or --radius=<m> to make it larger or smaller")
    things = {bed_id: ("beds", made, None)}
    copies = []
    if here is not None:
        into_point, _ = structure._into(here)
        beds = {b.get("id"): b for b in s.beds if isinstance(b, dict)}
        others = [o for o, _ in pairs.get(bed_id, ())]
        if not others:  # no copy recorded: a bed at the same place in another module of the same type is its copy
            for m in s.modules:
                if isinstance(m, dict) and m is not here and m.get("type") == here.get("type"):
                    out_point, _ = structure._out_of(m)
                    there_was = out_point(into_point(was))
                    others += [i for i in m.get("members") or [] if i in beds and math.dist(beds[i].get("at_m") or [9e9] * 3, there_was) < 1e-3]
        for other in others:
            there = _module_of(s, homes, other)
            theirs = beds.get(other)
            if there is None or theirs is None:
                continue
            out_point, _ = structure._out_of(there)
            things[other] = ("beds", {**theirs, "at_m": [round(c, 6) for c in out_point(into_point(made["at_m"]))], "radius_m": radius, **({"depth_m": depth_m} if depth_m is not None else {})}, None)
            copies.append(other)
    moved = math.dist(was[:2], [x, y])
    said = []
    if moved > 1e-9:
        said.append(f"moved {bed_id} {moved:.2f} m, its middle from ({was[0]:g}, {was[1]:g}) to ({x:g}, {y:g})")
    if radius != had.get("radius_m"):
        said.append(f"{'gave it' if said else f'gave {bed_id}'} a radius of {radius:g} m (it was {had.get('radius_m'):g} m)")
    if depth_m is not None and depth_m != had.get("depth_m"):
        said.append(f"a depth of {depth_m:g} m")
    plants = [p["id"] for p in s.plants if isinstance(p, dict) and p.get("bed") in things]
    words = ", ".join(said) + (f"; and its cop{'y' if len(copies) == 1 else 'ies'} {', '.join(copies)} the same in {'its' if len(copies) == 1 else 'their'} own module{'' if len(copies) == 1 else 's'}" if copies else "")
    words += (f". Its plants stay in it, their routes worked out again from where it now is: {', '.join(plants)}" if plants else ". No plant is in it")
    words = words[:1].upper() + words[1:]
    return _put(folder, s, {}, {"by": by, "did": "bed", "thing": bed_id, "words": words}, things, None, own=set(things))


@_locked
def unbed(folder, bed_id: str, by: str = "agent") -> list:
    """Take a bed away, with its copies. Refused, naming them, while a plant is in it or in a copy."""
    s = read(folder)
    if not any(isinstance(b, dict) and b.get("id") == bed_id for b in s.beds):
        raise TableError(f"{bed_id!r} is not a bed of {s.name}")
    things, pairs = _gone_with_copies(s, "beds", bed_id)
    planted = [p["id"] for p in s.plants if isinstance(p, dict) and p.get("bed") in things]
    if planted:
        raise TableError(f"{bed_id} cannot be taken away while plants are in it or in its copies: {', '.join(planted)}. Take them away first (unplant)")
    for m in s.modules:
        if isinstance(m, dict) and any(x in things for x in m.get("members") or []):
            things[m["id"]] = ("modules", {**m, "members": [x for x in m["members"] if x not in things]}, None)
    return _put(folder, s, {}, {"by": by, "did": "unbed", "thing": bed_id}, things, pairs)


@_locked
def view(folder, view_id: str, at, towards, lens_mm: float | None = None, phase: str | None = None, note: str | None = None, season: str | None = None, by: str = "agent", clear=()) -> list:
    """Say where the structure is seen from: a camera at `at` looking at `towards` (x,y,z, metres), with a lens; with `phase`, of that phase's year. Given again, it is changed. `python -m bower.sketch <folder> --view=<id>` draws it."""
    s = read(folder)
    known = structure.things(s)
    if view_id in known and known[view_id][0] != "views":
        raise TableError(f"{view_id!r} is already the name of one of the {known[view_id][0].replace('_', ' ')} of {s.name}")
    had = next((v for v in s.views if isinstance(v, dict) and v.get("id") == view_id), None)
    made = {"id": view_id, "projection": "persp", "location_m": _xy(at, "--from"), "target_m": _xy(towards, "--to"), "lens_mm": None if lens_mm is None else float(lens_mm)}
    if len(made["location_m"]) != 3 or len(made["target_m"]) != 3:
        raise TableError("--from and --to are x,y,z in metres")
    if phase is not None:
        years = structure.phase_years(s)
        if phase not in years:
            raise TableError(f"{phase!r} is not a phase of {s.name}: its phases are {', '.join(years) or 'none'}")
        made["year"] = years[phase]
    if season is not None:
        made["season"] = season
    if note is not None:
        made["note"] = note
    kept = _keep_unsaid(made, had, ("lens_mm", "year", "season", "note"), clear)  # given again, what is not given again is kept
    if made["lens_mm"] is None:
        made["lens_mm"] = 35.0
    return _put(folder, s, {}, {"by": by, "did": "view", "thing": view_id, **({"kept_as_was": _kept_words(kept, made)} if kept else {})}, {view_id: ("views", made, None)}, own={view_id})


@_locked
def unview(folder, view_id: str, by: str = "agent") -> list:
    """Take a view away."""
    s = read(folder)
    if not any(isinstance(v, dict) and v.get("id") == view_id for v in s.views):
        raise TableError(f"{view_id!r} is not a view of {s.name}")
    return _put(folder, s, {}, {"by": by, "did": "unview", "thing": view_id}, {view_id: ("views", None, None)})


@_locked
def module(folder, type_id: str, line_ids: list, copies: list, module_id: str = "A", by: str = "agent") -> list:
    """Make these lines one module of the type `type_id`, with what hangs on them, and place its copies.

    The module (`module_id`) stands at the middle of the lines' feet (their ends where they have
    none), on the ground, unturned. What is in it: the lines, their feet, the beds they start
    in (each listed), and what hangs on those, by the rules `structure.home` and the copies
    keep: cables on the lines, plants in the beds, stems along the lines or cables, bonds and
    meetings whose two ends are in it, sensors on any. Each of `copies`, {"id", "at": [x, y, z],
    "turned": degrees anticlockwise from above, "mirrored": false}, is a module of the type
    with a copy of each, named as copies are. The change is refused, in words, where the
    copies would not be copies. One journal entry, which `back` takes back whole.
    """
    s = read(folder)
    known = structure.things(s)
    lines = {m.id: m for m in s.lines}
    missing = [i for i in line_ids if i not in lines]
    if missing or not line_ids:
        raise TableError(f"{', '.join(missing) or 'nothing'} {'is' if len(missing) == 1 else 'are'} not lines of {s.name}: a module is made of lines it has")
    homes = structure.home(s)
    held_ = [i for i in line_ids if i in homes]
    if held_:
        raise TableError(f"{', '.join(held_)} {'is' if len(held_) == 1 else 'are'} in a module already ({', '.join(sorted({homes[i]['id'] for i in held_}))})")
    taken_ids = [m.get("id") for m in s.modules if isinstance(m, dict)]
    for c in copies:
        if not isinstance(c, dict) or not isinstance(c.get("id"), str) or len(c.get("at") or []) not in (2, 3):
            raise TableError('each copy is {"id": "<module id>", "at": [x, y, z], "turned": <degrees>}')
    names = [module_id] + [c["id"] for c in copies]
    clash = [n for n in names if n in known or names.count(n) > 1]
    if clash:
        raise TableError(f"{', '.join(dict.fromkeys(clash))}: a module needs a name nothing else in {s.name} has")
    feet = [f for f in s.feet if isinstance(f, dict) and f.get("line") in line_ids]
    ends = [f["at_m"] for f in feet] or [a.co for i in line_ids for a in (lines[i].path.anchors[0], lines[i].path.anchors[-1])]
    level = s.site.get("ground", {}).get("level_m", 0.0)
    origin = [round(sum(p[0] for p in ends) / len(ends), 6), round(sum(p[1] for p in ends) / len(ends), 6), level]
    here = {"id": module_id, "type": type_id, "origin_m": origin, "mirrored": False, "turn_deg": 0.0, "members": []}
    told = parts(folder)
    beds = sorted({e["bed"] for line in told["lines"] if line["id"] in line_ids for e in line["ends"] if e["bed"]})
    inside = set(line_ids)
    cables = [c for c in s.cables if isinstance(c, dict) and ((c.get("kind") == "along" and c.get("line") in inside) or (c.get("kind") == "span" and all(isinstance(e, dict) and e.get("line") in inside for e in c.get("ends") or [])))]
    inside |= {c["id"] for c in cables}
    plants = [p for p in s.plants if isinstance(p, dict) and p.get("bed") in beds]
    stems = [m for m in s.living_members if isinstance(m, dict) and m.get("along") in inside]
    inside |= {m["id"] for m in stems}
    bonds = [b for b in s.bonds if isinstance(b, dict) and all(isinstance(e, dict) and (e.get("line") or e.get("living")) in inside for e in b.get("joins") or [])]
    meets = [m for m in s.meetings if isinstance(m, dict) and all(isinstance(e, dict) and e.get("line") in inside for e in m.get("joins") or [])]
    inside |= {b["id"] for b in bonds} | {m["id"] for m in meets}
    sensors = [x for x in s.sensors if isinstance(x, dict) and x.get("on") in inside]
    here["members"] = list(line_ids) + [f["id"] for f in feet] + beds
    things = {module_id: ("modules", here, None)}
    pairs, taken = _pairs(s), set(known) | set(names)
    groups = {}
    for c in copies:
        there = {"id": c["id"], "type": type_id, "origin_m": [float(v) for v in (list(c["at"]) + [level])[:3]], "mirrored": bool(c.get("mirrored", False)), "turn_deg": float(c.get("turned", 0.0)), "members": []}
        into_point, into_way = structure._into(here)
        out_point, out_way = structure._out_of(there)
        rename = {}

        def name(old):
            new_id = _copy_id(old, module_id, there["id"], taken)
            taken.add(new_id)
            rename[old] = new_id
            groups.setdefault(old, [(old, 1)]).append((new_id, 1))
            return new_id
        for i in line_ids:
            m = lines[i]
            name(i)
            things[rename[i]] = ("lines", structure.as_filed(_replace(m, id=rename[i], parent=there["id"], path=_carried(m.path, here, there, 1))), None)
        for f in feet:
            moved = {**f, "id": name(f["id"]), "line": rename[f["line"]], "at_m": [round(v, 6) for v in out_point(into_point(f["at_m"]))]}
            things[moved["id"]] = ("feet", moved, None)
        for b in beds:
            old = known[b][1]
            name(b)
            things[rename[b]] = ("beds", {**old, "id": rename[b], "at_m": [round(v, 6) for v in out_point(into_point(old["at_m"]))]}, None)
        for cable in cables:
            made = copy.deepcopy(cable)
            made["id"] = name(cable["id"])
            if made.get("kind") == "along":
                made["line"] = rename[cable["line"]]
            else:
                made["ends"] = [{**e, "line": rename[e["line"]]} for e in cable["ends"]]
            things[made["id"]] = ("cables", made, None)
        for plant in plants:
            name(plant["id"])
            things[rename[plant["id"]]] = ("plants", {**copy.deepcopy(plant), "id": rename[plant["id"]], "bed": rename[plant["bed"]], "climbs": [rename.get(x, x) for x in plant.get("climbs") or []]}, None)
        for stem in stems:
            name(stem["id"])
            things[rename[stem["id"]]] = ("living_members", {**copy.deepcopy(stem), "id": rename[stem["id"]], "along": rename[stem["along"]], "plant": rename.get(stem.get("plant"), stem.get("plant")), "after": rename.get(stem.get("after"), stem.get("after"))}, None)
        for b in bonds:
            joins = [{**e, **({"line": rename[e["line"]]} if e.get("line") else {}), **({"living": rename[e["living"]]} if e.get("living") else {})} for e in b["joins"]]
            name(b["id"])
            things[rename[b["id"]]] = ("bonds", {**copy.deepcopy(b), "id": rename[b["id"]], "joins": joins}, None)
        for m in meets:
            name(m["id"])
            things[rename[m["id"]]] = ("meetings", {**copy.deepcopy(m), "id": rename[m["id"]], "joins": [{**e, "line": rename[e["line"]]} for e in m["joins"]]}, None)
        for x in sensors:
            name(x["id"])
            things[rename[x["id"]]] = ("sensors", {**copy.deepcopy(x), "id": rename[x["id"]], "on": rename[x["on"]]}, None)
        there["members"] = [rename[i] for i in here["members"]]
        things[there["id"]] = ("modules", there, None)
    for group in groups.values():
        _regroup(pairs, group)
    return _put(folder, s, {}, {"by": by, "did": "module", "thing": module_id, "words": f"made {', '.join(line_ids)} module {module_id}, of the type {type_id}, standing at ({origin[0]:g}, {origin[1]:g}), with " + (f"its cop{'y' if len(copies) == 1 else 'ies'} {', '.join(c['id'] for c in copies)}" if copies else "no copies")}, things, pairs, own=set(things))


@_locked
def unmodule(folder, module_id: str, by: str = "agent") -> list:
    """Undo a module, leaving everything where it stands: its lines, and what hangs on them, become lines and things of their own, no longer copies of anything; the module's copies stay, as copies of each other where there are two or more, else as lines of their own too. One journal entry."""
    s = read(folder)
    here = next((m for m in s.modules if isinstance(m, dict) and m.get("id") == module_id), None)
    if here is None:
        raise TableError(f"{module_id!r} is not a module of {s.name}: its modules are {', '.join(m.get('id') for m in s.modules if isinstance(m, dict)) or 'none'}")
    homes = structure.home(s)
    lines = {m.id: m for m in s.lines if homes.get(m.id, {}).get("id") == module_id}
    hangs = _hanging(s, set(lines))
    beds = [b for b in here.get("members") or [] if structure.things(s).get(b, ("",))[0] == "beds"]
    plants = [p["id"] for p in s.plants if isinstance(p, dict) and p.get("bed") in beds]
    mine = set(here.get("members") or []) | set(lines) | set(beds) | set(plants) | {i for kind in ("feet", "cables", "members", "bonds", "meetings", "sensors") for i in hangs[kind]}
    pairs = _pairs(s)
    pairs = {thing: [pair for pair in likes if pair[0] not in mine] for thing, likes in pairs.items() if thing not in mine}
    pairs = {thing: likes for thing, likes in pairs.items() if likes}
    things = {module_id: ("modules", None, None)}
    for line_id, m in lines.items():
        things[line_id] = ("lines", structure.as_filed(_replace(m, parent=None)), None)
    alone = [m["id"] for m in s.modules if isinstance(m, dict) and m.get("id") != module_id and m.get("type") == here.get("type")]
    words = f"undid module {module_id}: {', '.join(lines) or 'nothing'}" + (f" and what hangs on {'it' if len(lines) == 1 else 'them'} now stand by themselves" if lines else "") + (f"; {', '.join(alone)} stay{'s' if len(alone) == 1 else ''}" if alone else "")
    return _put(folder, s, {}, {"by": by, "did": "unmodule", "thing": module_id, "words": words}, things, pairs)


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
    if any(isinstance(c, dict) and c.get("id") == plant.get("bed") for c in s.containers):  # in a container: the copy of that container in the copy's module
        found = _copies_by_module(s, _pairs(s), homes, plant["bed"]).get(there["id"])
        if found:
            return found[0]
        raise TableError(f"{there['id']} has no copy of the container {plant['bed']}, so the copy of {plant['id']} has nowhere to be planted. Hang the container again (its copies follow), or plant {plant['id']} --only")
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


@_locked
def record(folder, line: dict) -> dict:
    """Add a line to the working copy's record of what happened. It does not change the design, and is not taken back."""
    try:
        return R.add(folder, line)
    except R.RecordError as error:
        raise TableError(str(error)) from None


def _options(args: list, names: dict) -> dict:
    if not all(a.startswith("--") and "=" in a for a in args):
        stray = next(a for a in args if not (a.startswith("--") and "=" in a))
        raise TableError(f"options are given as --name=value, and {stray!r} is none: words with spaces go in quotes, --why='words like these', and a whole move typed into take or try"
                         " in the other quotes around it: take <folder> \"tie TY1 T3@1.0 --to=house --why='held at the foot'\"")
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


# --- what is there ----------------------------------------------------------------------------

SHORT = {"towards the middle": "towards", "away from the middle": "away"}


def _short(word: str) -> str:
    return SHORT.get(word, word)


def _along(at) -> str:
    """How far along, as a stem's run says it: null is the far end, 0 its start."""
    return "its far end" if at is None else "its start" if at == 0 else f"{at:g} m"


def _thing_json(thing) -> dict:
    return _line_dict(thing) if isinstance(thing, Member) else thing


def _mentions(value, thing_id: str) -> bool:
    if isinstance(value, str):
        return value == thing_id
    if isinstance(value, dict):
        return any(_mentions(v, thing_id) for k, v in value.items() if k != "id")
    if isinstance(value, list):
        return any(_mentions(v, thing_id) for v in value)
    return False


def parts(folder, thing_id: str | None = None) -> dict:
    """What is there, for someone about to design: modules, lines (with their ends, copies and faces in words), which lines come near, cross or run together, beds, cables, plants, stems, bonds, stated meetings and phases. Runs the meetings check's search; no other check.

    With `thing_id`, that one thing in full and everything that hangs on it.
    """
    s = read(folder)
    homes, pairs, known = structure.home(s), _pairs(s), structure.things(s)
    level = s.site.get("ground", {}).get("level_m", 0.0) if isinstance(s.site, dict) else 0.0
    beds = [b for b in s.beds if isinstance(b, dict) and structure._point(b.get("at_m"))]
    feet = {(f.get("line"), f.get("end")): f.get("id") for f in s.feet if isinstance(f, dict)}
    details = {f.get("id"): f.get("detail") for f in s.feet if isinstance(f, dict)}
    placed = {}  # each bed's place in words, from the plants' answer of this very state (its beds note); else where it is, from the structure
    answer = voices.answer_of(folder, "plants") if beds else None
    if isinstance(answer, dict) and answer.get("of") and answer.get("of") == N.state(folder):
        for n in answer.get("notes") or []:
            if isinstance(n, dict) and n.get("group") == "beds" and isinstance((n.get("figures") or {}).get("beds"), dict):
                placed.update({b: ((x.get("place") or {}).get("words")) for b, x in n["figures"]["beds"].items() if isinstance(x, dict) and isinstance(x.get("place"), dict)})

    def place_of(b):
        return placed.get(b["id"]) or f"at {b['at_m'][0]:g}, {b['at_m'][1]:g}"

    def bed_at(point):
        near = [(math.hypot(point[0] - b["at_m"][0], point[1] - b["at_m"][1]), b["id"]) for b in beds
                if abs(point[2] - b["at_m"][2]) <= 0.5 and math.hypot(point[0] - b["at_m"][0], point[1] - b["at_m"][1]) <= (b.get("radius_m") or 0.0) + BESIDE_BED_M]
        return min(near)[1] if near else None

    def line_part(m) -> dict:
        f = structure.as_filed(m)
        ends = []
        for end, anchor in (("start", f.path.anchors[0]), ("end", f.path.anchors[-1])):
            ends.append({"end": end, "height_m": round(anchor.co[2] - level, 3), "at_m": [round(c, 3) for c in anchor.co], "bed": bed_at(anchor.co), "foot": feet.get((m.id, end)), "foot_detail": details.get(feet.get((m.id, end)))})
        told = structure.faces(s, m)
        return {"id": m.id, "module": homes.get(m.id, {}).get("id"), "word": m.family, "role": m.role, "length_m": round(f.path.length, 3), "section_mm": [round(m.width * 1000), round(m.depth * 1000)],
                "ends": ends, "copies": [other for other, _ in pairs.get(m.id, ())], "faces": {face: said["word"] for face, said in told["faces"].items()}, "compass": {face: said["compass"] for face, said in told["faces"].items()},
                **{word: told[word] for word in structure.FACE_WORDS[:4]}, "turns": told["turns"], "stays": s.line_phases.get(m.id), "when": _when_words(s, s.line_phases.get(m.id))}

    if thing_id is not None:
        if thing_id not in known:
            raise TableError(f"{thing_id!r} is not in {s.name}")
        kind, thing = known[thing_id]
        out = {"id": thing_id, "kind": kind, "it": _thing_json(thing)}
        if kind == "lines":
            out["part"] = line_part(thing)
            out["nearest"] = _nearest(s, thing)
            out["hangs"] = {key: value for key, value in _hanging(s, {thing_id}).items() if value}
        else:
            out["hangs"] = {other: k for other, (k, x) in known.items() if other != thing_id and k != "lines" and _mentions(x, thing_id)}
        out["copies"] = [other for other, _ in pairs.get(thing_id, ())]
        return out
    met = meetings.find(s)
    modules = [m for m in s.modules if isinstance(m, dict)]
    return {
        "name": s.name, "ground_m": level,
        "modules": [{"id": m["id"], "type": m.get("type"), "origin_m": m.get("origin_m"), "turn_deg": m.get("turn_deg", 0.0), "mirrored": m.get("mirrored", False),
                     "copies": [o["id"] for o in modules if o is not m and o.get("type") == m.get("type")]} for m in modules],
        "lines": [line_part(m) for m in s.lines],
        "near": [{"lines": [e["line"] for e in x["between"]], "word": x["word"], "gap_mm": round(x["gap_m"] * 1000.0, 1), "angle_deg": x["angle_deg"],
                  "along": [[e["from_m"], e["to_m"]] for e in x["between"]], "at_m": [e["at_m"] for e in x["between"]]} for x in met],
        "beds": [{"id": b["id"], "radius_m": b.get("radius_m"), "depth_m": b.get("depth_m"), "module": homes.get(b["id"], {}).get("id"), "place": place_of(b),
                  "lines": [m.id for m in s.lines if bed_at(m.path.anchors[0].co) == b["id"] or bed_at(m.path.anchors[-1].co) == b["id"]],
                  "plants": [p["id"] for p in s.plants if isinstance(p, dict) and p.get("bed") == b["id"]]} for b in beds],
        "cables": [c for c in s.cables if isinstance(c, dict)],
        "plants": [p for p in s.plants if isinstance(p, dict)],
        "stems": [{**x, "face": (structure.faces(s, x["along"], None)["faces"][x["side"]]["word"] if x.get("along") in {m.id for m in s.lines} and x.get("side") in structure.SIDES else None)} for x in s.living_members if isinstance(x, dict)],
        "bonds": [b for b in s.bonds if isinstance(b, dict)],
        "meetings": [m for m in s.meetings if isinstance(m, dict)],
        "passes": [p for p in s.passes if isinstance(p, dict)],
        "phases": [p for p in s.phases if isinstance(p, dict)],
        "sensors": [{**x, "point_m": _sensor_point(s, x)} for x in s.sensors if isinstance(x, dict)],
        "views": [v for v in s.views if isinstance(v, dict)],
        "places": [x for x in s.places if isinstance(x, dict)],
        "blocks": [x for x in s.blocks if isinstance(x, dict)],
        "wants": [x for x in s.wants if isinstance(x, dict)],
        "ties": [{**x, "length_m": _tie_length(s, x)} for x in s.ties if isinstance(x, dict)],
        "containers": [{**x, "words": _container_words(s, x)} for x in s.containers if isinstance(x, dict)],
        "routes": [{**x, "words": _route_line_words(x)} for x in s.routes if isinstance(x, dict)],
    }


def _tie_length(s: Structure, tie: dict):
    """How far a tie reaches: from its station on the line to where it is held on the block, in m; None where either is not there."""
    line = next((m for m in s.lines if m.id == tie.get("line")), None)
    if line is None or not isinstance(tie.get("at_m"), (int, float)) or not structure._point(tie.get("point")):
        return None
    filed = structure.as_filed(line)
    return round(math.dist(filed.path.station_at(min(max(tie["at_m"], 0.0), filed.path.length)).point, tie["point"]), 4)


def _nearest(s: Structure, line) -> list:
    """How near a line comes to every other line, surface to surface, where along each, and which way the other lies: the meetings module's own measure (meetings.how_near), never one of the table's."""
    out = []
    searched = {}  # what the meetings search found between this line and each other, the nearest of each: the same figures plain `parts` says
    for x in meetings.find(s):
        ends = x.get("between") or []
        if len(ends) == 2 and line.id in (ends[0]["line"], ends[1]["line"]) and ends[0]["line"] != ends[1]["line"]:
            mine, theirs = (ends[0], ends[1]) if ends[0]["line"] == line.id else (ends[1], ends[0])
            if theirs["line"] not in searched or x["gap_m"] < searched[theirs["line"]][0]["gap_m"]:
                searched[theirs["line"]] = (x, mine, theirs)
    lines = {m.id: m for m in s.lines}
    for m in s.lines:
        if m.id == line.id:
            continue
        if m.id in searched:
            x, mine, theirs = searched[m.id]
            try:
                lie = meetings.lies(s, meetings._way(meetings._line(line), mine["at_m"], meetings._line(lines[m.id]), theirs["at_m"]))
            except (ValueError, KeyError, AttributeError):
                lie = None
            out.append({"line": m.id, "gap_m": x["gap_m"], "at_m": mine["at_m"], "other_at_m": theirs["at_m"], "lies": lie, "word": x.get("word"), "measured": "search"})
            continue
        try:
            near = meetings.how_near(s, line.id, m.id)
        except (ValueError, KeyError):
            continue
        out.append({"line": m.id, "gap_m": near["clear_m"], "at_m": near["at_m"], "other_at_m": near["other_at_m"], "lies": near.get("lies"), "word": near.get("word"), "measured": near.get("measured")})
    return sorted(out, key=lambda x: x["gap_m"])


def _nearest_words(this: str, x: dict) -> str:
    """One line of `parts`' nearness: how clear (or how far into each other), which way the other lies, and where along each."""
    gap = x["gap_m"]
    clear = (f"{abs(gap) * 1000:.0f} mm into each other" if gap < 0 else f"{gap * 1000:.0f} mm clear") if abs(gap) < 1 else f"{gap:.2f} m clear"
    lies = x.get("lies") or {}
    way = []
    if lies.get("up_down") in ("above", "below"):
        way.append(f"{lies['up_down']} it")
    if lies.get("compass"):
        way.append(f"to the {lies['compass']}")
    where = f", {' and '.join(way)}" if way and gap >= 0 else ""
    return f"  {x['line']}: {clear}{where}, nearest {x['at_m']:.2f} m along this and {x['other_at_m']:.2f} m along {x['line']}"


def _sensor_point(s: Structure, sensor: dict):
    try:
        return structure.sensor_point(s, sensor)
    except (KeyError, TypeError, ValueError, StructureError, IndexError):
        return None


def parts_in_words(told: dict) -> str:
    """What `parts` gives, compactly, a line a thing."""
    if "kind" in told:
        out = [f"{told['id']}: one of the {told['kind'].replace('_', ' ')}"]
        if "part" in told:
            out += _line_words(told["part"])
            out.append("How near it comes to each other line, surface to surface, as the meetings check measures it, and which way the other lies from it:")
            out += [_nearest_words(told["id"], x) for x in told.get("nearest", [])]
        if isinstance(told["it"], dict) and told["it"].get("why"):
            out.append(f"Why: {told['it']['why']}")
        out.append(json.dumps(told["it"], indent=1))
        if told["copies"]:
            out.append("Its copies: " + ", ".join(told["copies"]))
        hangs = told["hangs"]
        out.append("What hangs on it: " + ("; ".join(f"{k} {', '.join(v) if isinstance(v, (list, dict)) else v}" for k, v in hangs.items()) if hangs else "nothing"))
        return "\n".join(out)
    out = [f"{told['name']}: {len(told['lines'])} lines, {len(told['modules'])} modules, the ground at {told['ground_m']:g} m. Faces are said at each line's middle; towards and away are towards and away from the upright axis through its module's origin."]
    if told["modules"]:
        out.append("Modules:")
        out += [f"  {m['id']}  {m['type']}, at ({', '.join(f'{c:g}' for c in m['origin_m'])}), turned {m['turn_deg']:g} deg{', mirrored' if m['mirrored'] else ''}" + (f"; copies of it: {', '.join(m['copies'])}" if m["copies"] else "") for m in told["modules"]]
    out.append("Lines:")
    group = object()
    for line in told["lines"]:
        if line["module"] != group:
            group = line["module"]
            out.append(f" in {group}:" if group else " in no module:")
        out += ["  " + x for x in _line_words(line)]
    if told["near"]:
        out.append("Where lines come within 50 mm, cross or run together (the meetings check's search):")
        for x in told["near"]:
            a, b = x["lines"]
            (fa, ta), _ = x["along"]
            gap = f"{abs(x['gap_mm']):g} mm {'into each other' if x['gap_mm'] < 0 else 'apart'}"
            if x["word"] == "crossing":
                out.append(f"  {a} and {b} cross at {x['at_m'][0]:.2f} m along {a}, {x['at_m'][1]:.2f} m along {b} ({gap}, at {x['angle_deg']:.0f} deg)")
            elif x["angle_deg"] < meetings.RUNNING_DEG and ta - fa > 0.05:
                out.append(f"  {a} and {b} run {gap} from {fa:.1f} to {ta:.1f} m along {a}")
            else:
                out.append(f"  {a} and {b} come {gap} at {x['at_m'][0]:.2f} m along {a} ({x['word']}, at {x['angle_deg']:.0f} deg)")
    for key, title, say in (
        ("beds", "Beds", lambda b: f"{b['id']}  radius {b['radius_m']:g} m" + (f", {b['place']}" if b.get("place") else "") + (f", {b['depth_m']:g} m deep" if b.get("depth_m") else "") + (f", in {b['module']}" if b.get("module") else "") + f"; lines starting in it: {', '.join(b['lines']) or 'none'}; plants: {', '.join(b['plants']) or 'none'}"),
        ("cables", "Cables", lambda c: f"{c['id']}  " + (f"along {c['line']} from {_along(c['from_m'])} to {_along(c['to_m'])}, {c['off_m']:g} m off its {c['side']} face" if c.get("kind") == "along" else "span " + " to ".join(f"{e['line']}@{e['at_m']:g}" for e in c.get("ends", []))) + f", {c.get('diameter_mm'):g} mm"),
        ("plants", "Plants", lambda p: f"{p['id']}  {p.get('taxon')} in {p.get('bed')}; climbs {', '.join(p.get('climbs') or []) or 'nothing'}" + (f"; stock {p['stock'].get('diameter_mm')} mm" if isinstance(p.get("stock"), dict) else "")),
        ("stems", "Stems", lambda x: f"{x['id']}  {x.get('plant')} along {x.get('along')} from {_along(x.get('from_m'))} to {_along(x.get('to_m'))}" + (f", on its {x['side']} face ({_short(x['face'])})" if x.get("face") else "") + (f", after {x['after']}" if x.get("after") else "")),
        ("bonds", "Bonds", lambda b: f"{b['id']}  {b.get('how')}, " + " and ".join(f"{e.get('living', e.get('line'))}@{e.get('at_m')}" for e in b.get("joins") or [])),
        ("passes", "Passing on purpose, not joined", lambda p: f"{p['id']}  " + " and ".join(f"{e.get('line')}@{e.get('at_m')}" for e in p.get("joins") or [] if isinstance(e, dict)) + (f"; why: {p['why']}" if p.get("why") else "")),
        ("meetings", "Stated meetings", lambda m: f"{m['id']}  {m.get('what')}, " + " and ".join(f"{e.get('line')}@{e.get('at_m')}" for e in m.get("joins") or []) + (f", over {m['over_m']:g} m" if m.get("over_m") else "") + (_cut_words(m) if m.get("cut_share") is not None else "") + (f", notch fit to the {m['fit']}" if m.get("fit") else "") + (", nothing cut" if m.get("cut") == UNCUT else "") + (f", {_made_words(m['made'])}" if m.get("made") else "")),
        ("phases", "Phases", lambda p: f"{p['id']}  {p.get('name')}, year {p.get('year')}"),
        ("blocks", "Neighbours (not ours)", lambda x: f"{x['id']}  {x['size'][0]:g} by {x['size'][1]:g} m at ({x['at'][0]:g}, {x['at'][1]:g})" + (f", turned {x['turned']:g} deg" if x.get("turned") else "") + f", from {x.get('base_m') or 0:g} to {x['height_m']:g} m up" + ("; nothing of ours may be fixed to it" if x.get("fixing") == NO_FIXING else "") + (f"; {x['note']}" if x.get("note") else "")),
        ("wants", "What it is for", lambda x: f"{x['id']}  " + _want_words(x) + (f"; {x['note']}" if x.get("note") else "")),
        ("ties", "Ties (held to a block)", lambda x: f"{x['id']}  {x.get('line')} at {x.get('at_m', 0):.2f} m to {x.get('to')}, " + (f"{x['length_m']:.2f} m long" if isinstance(x.get("length_m"), (int, float)) else "its length not known") + f", {'stiff' if x.get('holds') == 'stiff' else 'as a pin'}" + (f"; why: {x['why']}" if x.get("why") else "")),
        ("containers", "Containers (soil at height)", lambda x: x["words"].replace(": ", "  ", 1)),
        ("routes", "Routes (conduits)", lambda x: x["words"].replace(": ", "  ", 1)),
        ("places", "Places", lambda x: (f"{x['id']}  {x['size'][0]:g} by {x['size'][1]:g} m at ({x['at'][0]:g}, {x['at'][1]:g})" + (f", turned {x['turned']:g} deg" if x.get("turned") else "") + f", {x.get('headroom_m') or structure.PLACE_HEADROOM_M:g} m of headroom" + (f"; {x['note']}" if x.get("note") else "")) if "size" in x else f"{x['id']}  {x.get('word')}, its surface {x.get('level_m')} m up"),
        ("views", "Views", lambda v: f"{v['id']}  from ({', '.join(f'{c:g}' for c in v.get('location_m') or [])}) towards ({', '.join(f'{c:g}' for c in v.get('target_m') or [])}), " + (f"{v['lens_mm']:g} mm" if v.get("lens_mm") else f"ortho {v.get('ortho_scale_m')} m") + (f", year {v['year']}" if v.get("year") is not None else "") + (f"; {v['note']}" if v.get("note") else "")),
        ("sensors", "Sensors", lambda x: f"{x['id']}  reads {x.get('reads')}, on {x.get('on')}" + (f" at {x['at_m']:g} m" if isinstance(x.get("at_m"), (int, float)) else "") + (f", {x['point_m'][2]:.2f} m up" if x.get("point_m") else "") + (f"; {x['note']}" if x.get("note") else "")),
    ):
        if told.get(key):
            out.append(f"{title}:")
            out += ["  " + say(x) for x in told[key]]
    return "\n".join(out)


def _line_words(line: dict) -> list:
    def end_words(e):
        where = [f"at bed {e['bed']}"] if e["bed"] else []
        where += [f"foot {e['foot']} (" + (f"holds {'stiff' if e['foot_detail']['holds'] == 'stiff' else 'as a pin'}" + (f": {e['foot_detail']['what']}" if e['foot_detail'].get('what') else "") if isinstance(e.get("foot_detail"), dict) else "its detail not stated") + ")"] if e["foot"] else []
        return f"{e['end']} {e['height_m']:g} m up" + (f" ({', '.join(where)})" if where else "")
    first = f"{line['id']}  {line['word'] or line['role']}, {line['length_m']:g} m, {line['section_mm'][0]}x{line['section_mm'][1]} mm; {end_words(line['ends'][0])}; {end_words(line['ends'][1])}"
    first += f"; copies {', '.join(line['copies'])}" if line["copies"] else ""
    first += f"; {line['when']}" if line.get("stays") else ""
    if line.get("module"):
        faces = ", ".join(f"{face} {_short(word)} ({line['compass'][face]})" for face, word in line["faces"].items())
        turns = "; turns: " + ", ".join(f"{face} {t['deg']:g} deg ({_short(t['start'])} at the start, {_short(t['end'])} at the end)" for face, t in line["turns"].items()) if line["turns"] else ""
    else:  # in no module there is no middle worth the name: the compass alone
        faces = ", ".join(f"{face} {line['compass'][face]}" for face in line["faces"])
        turns = "; turns: " + ", ".join(f"{face} {t['deg']:g} deg ({t['start_compass']} at the start, {t['end_compass']} at the end)" for face, t in line["turns"].items()) if line["turns"] else ""
    return [first, f"    faces: {faces}{turns}"]


MOVES = ("planted", "nudge", "string", "unstring", "unplant", "plant", "phase", "train", "bond", "untrain", "unbond", "unphase", "record", "draw", "remove", "join", "unjoin", "site", "stays", "sense", "unsense", "span", "restring", "reshape", "retrain", "place", "unplace", "block", "unblock", "want", "unwant", "unmodule", "foot", "bed", "unbed", "view", "unview", "module", "branch", "tie", "untie", "extend", "container", "uncontainer", "route", "unroute", "pass", "unpass", "accept", "unaccept", "back")  # what changes the folder, from the command line or taken as an offer


BY = ("hand", "agent")  # who made a move, as the journal says it: a person's hand, or an agent


def _move(args: list, by: str | None = None):
    """Make the move a command line names (`args` after `python -m bower.table`), and give back what the move gives back. `by` ("hand" or "agent") is written with each journal row it makes; left out, each move's own default."""
    if by is None:
        return _move_named(args)
    if by not in BY:
        raise TableError(f"a move is made by hand or by an agent, not by {by!r}")
    folder = Path(args[1]) if len(args) > 1 else None
    since = len(journal(folder, everything=True)) if folder is not None and (folder / structure.STRUCTURE_FILE).is_file() else None
    result = _move_named(args)
    if since is not None:
        _stamped(folder, since, by)
    return result


def _stamped(folder, since: int, by: str) -> None:
    """The journal rows written after the first `since` stamped as made by `by` (a row of several moves, each of them too)."""
    entries = journal(folder, everything=True)
    if len(entries) <= since:
        return
    for e in entries[since:]:
        if e.get("did") != LOCK_BROKEN:
            e["by"] = by
            for step in e.get("steps") or []:
                step["by"] = by
    part = Path(folder) / (JOURNAL_FILE + ".part")
    part.write_bytes(("\n".join(json.dumps(e, separators=(",", ":")) for e in entries) + "\n").encode("utf-8"))
    structure._put_in_place(part, Path(folder) / JOURNAL_FILE)


def _move_named(args: list):
    """The move a command line names, made with its own default for who made it."""
    name = args[0] if args else None
    if len(args) == 3 and name == "planted":
        return planted(args[1], None if args[2] in ("-", "none") else args[2])
    if len(args) == 7 and name == "nudge":
        return nudge(args[1], args[2], int(args[3]), args[4:7])
    if len(args) >= 3 and name == "string" and all(a.startswith("--") and "=" in a for a in args[3:]):
        given = dict(a[2:].split("=", 1) for a in args[3:])
        names = {"side": "side", "off": "off_m", "diameter": "diameter_mm", "from": "from_m", "to": "to_m"}
        if set(given) - set(names) - {"id", "fixing", "why"}:
            raise TableError(f"string takes --{', --'.join(list(names) + ['id', 'fixing', 'why'])}")
        fields = {k: given[k] for k in ("fixing", "why") if k in given}
        for key, value in given.items():
            if key in ("id", "side", "fixing", "why"):
                continue
            try:
                fields[names[key]] = float(value)
            except ValueError:
                raise TableError(f"--{key}={value} is a number ({'millimetres' if key == 'diameter' else 'metres'})" + (f". A cable from {args[2]} to another line is a span: python -m bower.table span {args[1]} <id> {args[2]}@<m> <other line>@<m> [--diameter=<mm>]" if key in ("from", "to") else "")) from None
        if "side" in given:
            fields["side"] = given["side"]
        return string(args[1], args[2], cable_id=given.get("id"), **fields)
    if len(args) >= 5 and name == "span":
        ends = []
        for end in args[3:5]:
            line, _, at = end.partition("@")
            try:
                ends += [line, float(at)]
            except ValueError:
                raise TableError(f"each end of a span is <line>@<metres along it>, not {end!r}") from None
        given = _options(args[5:], {"diameter": "diameter_mm", "note": "note", "fixing": "fixing", "why": "why", "through": "through"})
        return span(args[1], ends[0], ends[1], ends[2], ends[3], cable_id=args[2], diameter_mm=_number_or_none(given["diameter_mm"]) if "diameter_mm" in given else None, note=given.get("note"), fixing=given.get("fixing"), why=given.get("why"), through=given.get("through"))
    if len(args) >= 3 and name == "restring":
        given = _options(args[3:], {"side": "side", "off": "off_m", "diameter": "diameter_mm", "from": "from_m", "to": "to_m", "surface": "surface", "fixing": "fixing", "why": "why", "through": "through"})
        for key, end in (("from_m", "from_end"), ("to_m", "to_end")):  # a span's end, given as <line>@<m>
            if "@" in str(given.get(key, "")):
                given[end] = _end_on_line(given.pop(key))
                given[end] = (given[end]["line"], given[end]["at_m"])
        changes = {key: None if value == CLEAR and key in ("surface", "fixing", "why", "through") else (value if key in ("side", "surface", "fixing", "why", "from_end", "to_end") else ([] if value == "none" else [x.strip() for x in value.split(",")]) if key == "through" else _number_or_none(value)) for key, value in given.items()}
        return restring(args[1], args[2], **changes)
    if len(args) == 3 and name in ("unstring", "unplant"):
        return (unstring if name == "unstring" else unplant)(args[1], args[2])
    if len(args) >= 4 and name == "unplant" and set(args[3:]) <= {"--with", "--only"}:
        return unplant(args[1], args[2], take_with="--with" in args[3:], only="--only" in args[3:])
    if len(args) >= 3 and name == "reshape":
        flat = "--flat" in args[3:]
        given = _options([a for a in args[3:] if a != "--flat"], {"anchors": "anchors", "depth-towards": "depth_towards", "turn": "turn", "section": "section"})
        return reshape(args[1], args[2], flat=flat, **given)
    if len(args) >= 3 and name == "retrain":
        given = _options(args[3:], {"side": "side", "from": "from_m", "to": "to_m", "gap": "gap_m", "tie": "tie_every_m"})
        return retrain(args[1], args[2], **{key: (value if key == "side" else _number_or_none(value)) for key, value in given.items()})
    if len(args) >= 3 and name == "place":
        given = _options(args[3:], {"at": "at", "size": "size", "turned": "turned", "headroom": "headroom_m", "note": "note"})
        clear = _cleared(given)
        if "at" not in given or "size" not in given:
            raise TableError("place is given --at=<x,y> and --size=<width>x<depth>, in metres")
        return place(args[1], args[2], given["at"], given["size"], turned=_number_or_none(given["turned"]) if "turned" in given else None, headroom_m=_number_or_none(given["headroom_m"]) if "headroom_m" in given else None, note=given.get("note"), clear=clear)
    if len(args) == 3 and name == "unplace":
        return unplace(args[1], args[2])
    if len(args) >= 3 and name == "block":
        given = _options(args[3:], {"at": "at", "size": "size", "height": "height_m", "turned": "turned", "base": "base_m", "note": "note", "fixing": "fixing"})
        clear = _cleared(given)
        if not {"at", "size", "height_m"} <= set(given):
            raise TableError("block is given --at=<x,y>, --size=<width>x<depth> and --height=<m>, in metres")
        return block(args[1], args[2], given["at"], given["size"], _number_or_none(given["height_m"]), turned=_number_or_none(given["turned"]) if "turned" in given else None,
                     base_m=_number_or_none(given["base_m"]) if "base_m" in given else None, note=given.get("note"), clear=clear, fixing=given.get("fixing"))
    if len(args) >= 3 and name == "foot":
        if args[3:] == ["--unstated"]:
            return foot(args[1], args[2], unstated=True)
        given = _options(args[3:], {"holds": "holds", "what": "what", "shoe": "shoe", "why": "why"})
        return foot(args[1], args[2], holds=given.get("holds"), what=given.get("what"), shoe=given.get("shoe"), why=given.get("why"))
    if len(args) == 3 and name == "unmodule":
        return unmodule(args[1], args[2])
    if len(args) == 3 and name in ("unblock", "unwant"):
        return (unblock if name == "unblock" else unwant)(args[1], args[2])
    if len(args) == 4 and name == "unblock" and args[3] == "--with":
        return unblock(args[1], args[2], take_with=True)
    if len(args) >= 4 and name == "tie":
        line_id, _, at = args[3].partition("@")
        given = _options(args[4:], {"to": "to", "at": "at", "holds": "holds", "why": "why", "with": "with_"})
        clear = _cleared(given)
        if "to" not in given:
            raise TableError("tie is given --to=<block id>: what the line is held to")
        try:
            at_m = float(at)
        except ValueError:
            raise TableError(f"where a tie is on its line is <line>@<metres along it>, not {args[3]!r}") from None
        return tie(args[1], args[2], line_id, at_m, given["to"], at=given.get("at"), holds=given.get("holds"), why=given.get("why"), clear={"with" if k == "with_" else k for k in clear}, with_=given.get("with_"))
    if len(args) == 3 and name == "untie":
        return untie(args[1], args[2])
    if len(args) >= 4 and name == "container":
        on_line = None if args[3].startswith("--") else args[3]
        given = _options(args[4 if on_line else 3:], {"volume": "volume", "side": "side", "size": "size", "from": "from", "until": "until", "until-bond": "until_bond", "why": "why", "on-block": "on_block", "at": "at"})
        clear = {{"size": "size_mm"}.get(k, k) for k in _cleared(given)}
        try:
            volume = float(given["volume"]) if "volume" in given else None
        except ValueError:
            raise TableError("container is given --volume=<litres>: how much soil it holds") from None
        return container(args[1], args[2], on_line, volume, side=given.get("side"), size=given.get("size"), from_phase=given.get("from"), until=given.get("until"),
                         until_bond=given.get("until_bond"), why=given.get("why"), on_block=given.get("on_block"), at=given.get("at"), clear=clear)
    if len(args) == 3 and name == "uncontainer":
        return uncontainer(args[1], args[2])
    if len(args) >= 4 and name == "route":
        given = _options(args[3:], {"what": "what", "along": "along", "serves": "serves", "from": "from", "diameter": "diameter"})
        clear = {{"diameter": "diameter_mm"}.get(k, k) for k in _cleared(given)}
        if "what" not in given or "along" not in given:
            raise TableError("route is given --what=water|nutrient|sensor|power and --along=<line>:<from>-<to>[:channel|bore|clipped][@<face>],...")
        try:
            diameter = float(given["diameter"]) if "diameter" in given else None
        except ValueError:
            raise TableError(f"--diameter is millimetres, not {given['diameter']!r}") from None
        return route(args[1], args[2], given["what"], given["along"], given.get("serves"), from_point=given.get("from"), diameter_mm=diameter, clear=clear)
    if len(args) == 3 and name == "unroute":
        return unroute(args[1], args[2])
    if len(args) >= 5 and name == "pass":
        given = _options(args[5:], {"why": "why"})
        clear = _cleared(given)
        return pass_(args[1], args[2], [_end_on_line(args[3]), _end_on_line(args[4])], why=given.get("why"), clear=clear)
    if len(args) == 3 and name == "unpass":
        return unpass(args[1], args[2])
    if len(args) >= 4 and name == "extend":
        take_with = "--with" in args[3:]
        given = _options([a for a in args[3:] if a != "--with"], {"start": "start", "end": "end"})
        return extend(args[1], args[2], start_m=_number_or_none(given["start"]) if "start" in given else None, end_m=_number_or_none(given["end"]) if "end" in given else None, take_with=take_with)
    if name == "want" and (len(args) < 5 or any(a.startswith("--") for a in args[2:5])):
        raise TableError(f"{' '.join(args)} is not a want as the table takes it:\n" + _want_usage())
    if len(args) >= 5 and name == "want":
        try:  # a want refused for its own shape prints the want's usage and the measures after the words; a lock or a folder fault does not
            given = _options(args[5:], {"by": "by_phase", "least": "least", "most": "most", "note": "note", "opening": "opening", "months": "months"})
            clear = {{"by_phase": "by", "opening": "opening_m"}.get(k, k) for k in _cleared(given)}
            asked = dict(by_phase=given.get("by_phase"), least=_share_or_number(given["least"]) if "least" in given else None,
                         most=_share_or_number(given["most"]) if "most" in given else None, note=given.get("note"),
                         as_share=any(str(given.get(k, "")).strip().endswith("%") for k in ("least", "most")), clear=clear,
                         opening=_want_asked("opening", given["opening"]) if "opening" in given else None, months=_want_asked("months", given["months"]) if "months" in given else None)
            return want(args[1], args[2], args[3], args[4], **asked)
        except (_WantRefused, TableError) as e:
            if not isinstance(e, _WantRefused) and "asked" in locals():
                raise
            raise TableError(f"{e}\n" + _want_usage(args[3])) from None
    if len(args) >= 6 and name == "plant":
        only, unknown_kind = "--only" in args[6:], "--unknown-kind" in args[6:]
        args = [a for a in args if a not in ("--only", "--unknown-kind")]
        given = _options(args[6:], {"stock-diameter": "diameter_mm", "stock-length": "length_m", "stock-age": "age_years", "cut": "cut", "stop": "stop"})
        cut, stop = given.pop("cut", None), given.pop("stop", None)
        stock = {key: _number_or_none(value) for key, value in given.items()} or None
        return plant(args[1], args[2], args[3], args[4], args[5], stock=stock, cut=cut, only=only, unknown_kind=unknown_kind, stop=stop)
    if len(args) == 5 and name == "phase":
        return phase(args[1], args[2], int(args[3]), args[4])
    if len(args) >= 5 and name == "train":
        given = _options(args[5:], {"from": "from_m", "to": "to_m", "side": "side", "gap": "gap_m", "after": "after", "tie": "tie_every_m", "counts": "counts"})
        fields = {key: (_number_or_none(value) if key in ("from_m", "to_m", "gap_m", "tie_every_m") else value) for key, value in given.items()}
        if "counts" in fields:
            diameter, _, by_phase = fields["counts"].partition("@")
            fields["counts"] = (_number_or_none(diameter), by_phase)
        return train(args[1], args[2], args[3], args[4], **fields)
    if len(args) >= 5 and name == "bond":
        given = _options(args[5:], {"how": "how", "held": "held_by", "bark": "bark", "plan": "plan", "test": "test"})
        steps = [dict(zip(("state", "by"), step.split("@", 1))) for step in given.get("plan", "").split(",") if step]
        for step in steps:
            if step.get("state") == "tested" and "test" in given:
                step["test"] = {"what": given["test"]}
        return bond(args[1], args[2], [_end(args[3]), _end(args[4])], given.get("how"), given.get("held_by"), given.get("bark"), steps)
    if len(args) == 3 and name in ("untrain", "unbond", "unphase", "unjoin", "unsense"):
        return take_thing(args[1], {"untrain": "living_members", "unbond": "bonds", "unphase": "phases", "unjoin": "meetings", "unsense": "sensors"}[name], args[2], by="agent" if name == "unjoin" else "hand")
    if len(args) >= 3 and name == "bed":
        given = _options(args[3:], {"at": "at", "radius": "radius", "module": "module", "depth": "depth"})
        try:
            radius = _number_or_none(given["radius"]) if "radius" in given else None
        except ValueError:
            raise TableError(f"--radius is metres, not {given['radius']!r}") from None
        return bed(args[1], args[2], given.get("at"), radius, module=given.get("module"), depth_m=_number_or_none(given["depth"]) if "depth" in given else None)
    if len(args) == 3 and name in ("unbed", "unview"):
        return (unbed if name == "unbed" else unview)(args[1], args[2])
    if len(args) >= 3 and name == "view":
        given = _options(args[3:], {"from": "at", "to": "towards", "lens": "lens", "phase": "phase", "note": "note", "season": "season"})
        clear = {{"lens": "lens_mm", "phase": "year"}.get(k, k) for k in _cleared(given)}
        if "at" not in given or "towards" not in given:
            raise TableError("view is given --from=<x,y,z> and --to=<x,y,z>")
        return view(args[1], args[2], given["at"], given["towards"], lens_mm=_number_or_none(given["lens"]) if "lens" in given else None, phase=given.get("phase"), note=given.get("note"), season=given.get("season"), clear=clear)
    if len(args) >= 4 and name == "module":
        given = _options(args[4:], {"copies": "copies", "id": "id"})
        try:
            placed = json.loads(given.get("copies", "[]"))
        except ValueError:
            raise TableError('--copies is JSON: [{"id": "B", "at": [x, y, 0], "turned": 180}, ...]') from None
        return module(args[1], args[2], [x for x in args[3].split(",") if x], placed, module_id=given.get("id", "A"))
    if len(args) >= 3 and name == "stays":
        always = "--always" in args[3:]
        given = _options([a for a in args[3:] if a != "--always"], {"from": "start", "until": "until"})
        return stays(args[1], args[2], start=given.get("start"), until=given.get("until"), always=always)
    if len(args) >= 4 and name == "sense":
        given = _options(args[4:], {"at": "at_m", "reads": "reads", "note": "note"})
        if "reads" not in given:
            raise TableError(f"sense is given --reads=, one of {', '.join(structure.SENSOR_READS)}")
        return sense(args[1], args[2], args[3], given["reads"], at_m=_number_or_none(given["at_m"]) if "at_m" in given else None, note=given.get("note"))
    if len(args) == 3 and name == "record":
        return record(args[1], json.loads(args[2]))
    if len(args) >= 3 and name == "draw":
        facing_like = "--facing-like" in args[3:]
        args = [a for a in args if a != "--facing-like"]
        given = _options(args[3:], {"like": "like", "anchors": "anchors", "module": "module", "section": "section", "word": "word", "depth-towards": "depth_towards"})
        given["facing_like"] = facing_like
        if "anchors" not in given:
            raise TableError("draw is given --anchors='<json>', and --like=<a line it is drawn like> or --section=<width>x<depth mm> and --word=<rib, blade ...>")
        return draw(args[1], args[2], given.pop("like", None), **given)
    if len(args) >= 4 and name == "branch":
        given = _options(args[4:], {"to": "to", "over": "over_m", "side": "side", "section": "section", "via": "via"})
        if "to" not in given:
            raise TableError("branch is given --to=x,y,z: where it ends")
        return branch(args[1], args[2], args[3], given.pop("to"), **{k: (float(v) if k == "over_m" else v) for k, v in given.items()})
    if len(args) in (3, 4) and name == "remove" and args[3:] in ([], ["--with"]):
        return remove(args[1], args[2], take_with=bool(args[3:]))
    if len(args) >= 5 and name == "join":
        given = _options(args[5:], {"what": "what", "over": "over_m", "made": "made", "cut": "cut", "with": "with_", "count": "count", "holds": "holds", "why": "why", "note": "note", "fit": "fit", "uncut": "uncut"})
        clear = {{"cut": "cut_share", "with_": "with"}.get(k, k) for k in _cleared(given)}
        if "what" not in given:
            raise TableError(f"join is given --what=, one of {', '.join(structure.MEETING_WHATS)}")
        over = _number_or_none(given["over_m"]) if "over_m" in given else None
        return join(args[1], args[2], [_end_on_line(args[3]), _end_on_line(args[4])], given["what"], over_m=over, made=given.get("made"), cut_share=_cut_share(given["cut"]) if "cut" in given else None,
                    with_=given.get("with_"), count=_number_or_none(given["count"]) if "count" in given else None, holds=given.get("holds"), why=given.get("why"), note=given.get("note"), clear=clear, fit=given.get("fit"), uncut=given.get("uncut"))
    if len(args) >= 2 and name == "site":
        given = _options(args[2:], {"latitude": "latitude", "north": "north"})
        try:
            given = {key: float(value) for key, value in given.items()}
        except ValueError:
            raise TableError("--latitude and --north are numbers of degrees") from None
        return site(args[1], **given)
    if len(args) >= 3 and name in ("accept", "unaccept"):
        given = _options([a for a in args[2:] if a.startswith("--")], {"note": "note", "why": "why"} if name == "accept" else {"note": "note"})
        numbers = [a for a in args[2:] if not a.startswith("--")]
        if name == "accept" and numbers and "note" not in given:
            numbers = [str(n) for n in _accept_numbers(numbers)]  # a run as a cost row prints it: 31 to 52
        if (not numbers and "note" not in given) or (numbers and "note" in given) or not all(x.isdigit() for x in numbers) or (name == "unaccept" and len(numbers) > 1):
            raise TableError(f"{name} takes " + ("numbers (look --stops gives them; several are one change)" if name == "accept" else "one number (look --stops gives it)") + " or --note=<check>:<kind>:<about,..>[:<year>]" + (", and --why=<words>" if name == "accept" else ""))
        n = ([int(x) for x in numbers] if len(numbers) > 1 else int(numbers[0])) if numbers else None
        return accept(args[1], n, note=given.get("note"), why=given.get("why")) if name == "accept" else unaccept(args[1], n, note=given.get("note"))
    if len(args) == 2 and name == "back":
        return back(args[1])
    raise TableError(f"{' '.join(args)} is not a move as the table takes it:\n" + __doc__[__doc__.index("    python -m") : __doc__.index("\nTwo movers")])


def _accept_numbers(words: list) -> list:
    """The numbers accept is given, as a cost row prints them: 5, 31 to 52, 31-52, several of each."""
    out, i = [], 0
    bad = TableError("accept takes the numbers a cost row prints: one (5), a run (31 to 52, or 31-52), or several of each")
    while i < len(words):
        w = str(words[i])
        run = re.fullmatch(r"(\d+)-(\d+)", w)
        if run:
            lo, hi = int(run.group(1)), int(run.group(2))
        elif w.isdigit() and i + 2 < len(words) and words[i + 1] == "to" and str(words[i + 2]).isdigit():
            lo, hi = int(w), int(words[i + 2])
            i += 2
        elif w.isdigit():
            lo = hi = int(w)
        else:
            raise bad
        if hi < lo:
            raise bad
        out += [n for n in range(lo, hi + 1) if n not in out]
        i += 1
    return out


def _named(thing: dict | None, kind: str) -> str:
    """A thing as a move's line names it: its id, with what it is along or in."""
    if not isinstance(thing, dict):
        return "?"
    tid = thing.get("id")
    if kind == "living_members":
        return f"{tid} along {thing.get('along')}"
    if kind == "cables":
        return f"{tid} along {thing.get('line')}" if thing.get("kind") == "along" else f"{tid} between {' and '.join(str(e.get('line')) for e in thing.get('ends') or [])}"
    if kind == "plants":
        return f"{tid} ({thing.get('taxon')}) in {thing.get('bed')}"
    if kind == "meetings":
        return (f"{tid}, {thing.get('what')}, between " + " and ".join(f"{e.get('line')} at {e.get('at_m')} m" for e in thing.get("joins") or [])
                + (_cut_said(thing) if thing.get("cut_share") is not None else "") + (", bound as they lie with nothing cut" if thing.get("cut") == UNCUT else "") + (", its notch cut to the curve" if thing.get("fit") == "curve" else "") + (f", {_made_words(thing['made'])}" if thing.get("made") else "") + (f", over {thing['over_m']:g} m" if thing.get("over_m") else ""))
    if kind == "bonds":
        return f"{tid} between " + " and ".join(f"{e.get('living', e.get('line'))} at {e.get('at_m')} m" for e in thing.get("joins") or [])
    if kind == "feet":
        return f"{tid} at the {thing.get('end')} of {thing.get('line')}"
    if kind == "phases":
        return f"{tid} ({thing.get('name')}, year {thing.get('year')})"
    if kind == "blocks":
        return f"{tid}, {thing['size'][0]:g} by {thing['size'][1]:g} m at ({thing['at'][0]:g}, {thing['at'][1]:g}), {thing['height_m']:g} m tall" + (", nothing of ours to be fixed to it" if thing.get("fixing") == NO_FIXING else "")
    if kind == "wants":
        return f"{tid}: " + _want_words(thing)
    if kind == "places" and "size" in thing:
        return f"{tid}, {thing['size'][0]:g} by {thing['size'][1]:g} m at ({thing['at'][0]:g}, {thing['at'][1]:g})" + (f", turned {thing['turned']:g} deg" if thing.get("turned") else "") + f", {thing.get('headroom_m') or structure.PLACE_HEADROOM_M:g} m of headroom"
    if kind == "beds":
        return f"{tid} at ({thing['at_m'][0]:g}, {thing['at_m'][1]:g}), {thing.get('radius_m'):g} m across its radius"
    if kind == "views":
        return f"{tid} from ({', '.join(f'{v:g}' for v in thing['location_m'])}) towards ({', '.join(f'{v:g}' for v in thing['target_m'])}), {thing.get('lens_mm'):g} mm"
    if kind == "sensors":
        return f"{tid}, reading {thing.get('reads')}, on {thing.get('on')}" + (f" at {thing['at_m']:g} m" if isinstance(thing.get("at_m"), (int, float)) else "")
    return str(tid)


VERBS = {"blocks": "put the neighbour", "wants": "said it wants", "places": "put the place", "beds": "put the bed", "views": "set the view", "sensors": "put the sensor", "living_members": "trained", "cables": "strung", "plants": "planted", "meetings": "joined", "bonds": "bonded", "feet": "put a foot", "phases": "added the phase", "lines": "drew"}


def _nudged_words(nudged) -> str:
    """Which point of a line a nudge moved, how far and which way: " (its anchor 2 of 5, 0.12 m east and 0.03 m up)"."""
    if not isinstance(nudged, dict) or not isinstance(nudged.get("by_m"), list) or len(nudged["by_m"]) != 3:
        return ""
    k, of = nudged.get("anchor", 0), nudged.get("of", 0)
    which = "its start" if k == 0 else "its end" if k == of - 1 else f"its anchor {k + 1} of {of}"
    ways = [f"{abs(v):.2f} m {(pos if v > 0 else neg)}" for v, pos, neg in zip(nudged["by_m"], ("towards +X", "towards +Y", "up"), ("towards -X", "towards -Y", "down")) if abs(v) >= 0.005]  # the plan's own axes: north is wherever site --north= says
    return f" ({which}, {' and '.join(ways) if ways else 'less than 5 mm'})"


def did_words(entry: dict, everything: bool = False) -> str:
    """What a journalled move did, in one line, naming every copy it made: "trained LM.A.S2 along A.S.2, and its copy B.LM.A.S2 along B.N.2". Several moves made as one change: a line saying so, then a line each."""
    if isinstance(entry.get("steps"), list):
        return f"{len(entry['steps'])} moves, made as one change (back takes them back together):\n" + "\n".join(f"  {k}. {did_words(step, everything)}" for k, step in enumerate(entry["steps"], 1))
    told = entry.get("things", {})
    if entry.get("did") == "reshape" and entry.get("kept") and not everything:  # what was done leads; what kept its place along it is one clause, and listed only with --all
        told = {i: x for i, x in told.items() if i not in set(entry["kept"])}
    pairs = (entry.get("copies") or {}).get("now") or {}
    said, done = [], set()
    for thing_id, t in told.items():
        if thing_id in done or t["kind"] == "modules" or (t["kind"] == "feet" and t["was"] is None) or t["now"] is None or t["was"] == t["now"]:
            continue
        kind, was, now = t["kind"], t["was"], t["now"]
        copies = [other for other, _ in pairs.get(thing_id, ()) if other in told and other not in done and told[other]["kind"] == kind and (told[other]["was"] is None) == (was is None) and (told[other]["now"] is None) == (now is None)]
        done.update([thing_id] + copies)
        if was is None:
            words = f"{VERBS.get(kind, 'made')} {_named(now, kind) if kind != 'lines' else thing_id}"
            if entry.get("face") and kind in ("living_members", "cables") and thing_id in (entry.get("thing"), entry.get("cable")):
                face = entry["face"]
                words += f" on its {face['side']} face ({face['looks']} at {face["at_m"]:.2f} m, for {face['word']!r})"
            names = [_named(told[c]["now"], kind) if kind != "lines" else c for c in copies]
        elif now is None:
            words, names = f"took away {thing_id}", copies
        else:
            words, names = f"changed {_named(now, kind) if kind != 'lines' else thing_id}", [_named(told[c]["now"], kind) for c in copies]
        if names:
            words += f", and its cop{'y' if len(names) == 1 else 'ies'} {', '.join(names)}"
        said.append(words)
    gone = [i for i, t in told.items() if t["now"] is None and t["was"] is not None and t["kind"] != "feet"]
    gone_feet = [i for i, t in told.items() if t["now"] is None and t["was"] is not None and t["kind"] == "feet"]
    if gone or gone_feet:
        said.append(f"took away {', '.join(gone) or 'feet'}" + (f", with {'its foot' if len(gone_feet) == 1 else 'their feet'} ({', '.join(gone_feet)})" if gone and gone_feet else f" ({', '.join(gone_feet)})" if gone_feet else ""))
    listed = len(said)  # the clauses thing by thing, so far
    if entry.get("did") in ("module", "unmodule", "foot", "resection", "branch", "tie", "extend", "container", "uncontainer", "route", "unroute", "bed", "pass") and entry.get("words"):
        said = [entry["words"]]
        told = {}
    if entry.get("faces"):
        said.append(f"{entry['line']}: " + (f"{entry['facing']}; " if entry.get("facing") else "") + entry["faces"])
    if entry.get("did") in ("reshape", "retrain", "plant", "unplant") and entry.get("words"):
        said.append(entry["words"])
    feet = [i for i, t in told.items() if t["kind"] == "feet" and t["was"] is None]
    if feet:
        said.append(f"put {'a foot' if len(feet) == 1 else 'feet'} where {'an end stands' if len(feet) == 1 else 'ends stand'} on the ground ({', '.join(feet)})")
    moved = list(entry.get("lines", {}))
    if moved and entry.get("did") == "reshape" and entry.get("faces"):  # what was done leads; its copies, then anything listed thing by thing (only with --all where it kept its place along it), after
        said = said[listed:] + ([f"on its cop{'y' if len(moved) == 2 else 'ies'} {', '.join(moved[1:])} too"] if len(moved) > 1 else []) + said[:listed]
    elif moved and entry.get("did") != "extend":  # extend's own words say what moved
        said.insert(0, f"moved {moved[0]}" + _nudged_words(entry.get("nudged")) + (f", and its cop{'y' if len(moved) == 2 else 'ies'} {', '.join(moved[1:])}" if len(moved) > 1 else ""))
    for name, value in entry.get("fields", {}).items():
        if name in ("line_phases", "accepted"):  # said by the move itself, in words, where it was the point of it
            if entry.get("words"):
                said.append(entry["words"])
            continue
        if name == "site":
            now, was = value["now"] or {}, value["was"] or {}
            said.append("said where it stands: " + ", ".join(f"{key} {now.get(key)}" + (f" (was {was.get(key)})" if was.get(key) is not None else "") for key in ("latitude_deg", "north_deg") if now.get(key) != was.get(key)))
        else:
            said.append(f"set {name}" + (f" to {value['now']}" if not isinstance(value["now"], dict) else ""))
    line = "; ".join(said) or f"{entry.get('did')}: nothing changed"
    if entry.get("not_copied"):
        line += f"; {entry['not_copied']}"
    if entry.get("also"):
        line += f"; {entry['also']}"
    if entry.get("kept_as_was"):  # restated in place: what was not given again was kept
        line += f"; {entry['kept_as_was']}"
    if entry.get("stated"):  # a stating move ends with what is now stated of the thing, whole
        line += f". Now stated: {entry['stated']}"
    return line[:1].upper() + line[1:] + "."


def _key(n: dict) -> tuple:
    return (n["check"], tuple(n["about"]), n.get("phase"))


CHANGED_LINES = 8  # how many notes that came, went or changed a move prints, before "and n more"




def _with_want_facts(found: dict | None, s) -> dict | None:
    """The notes with, beside them in memory only, how long each thing a cover want is of is (`_lengths`) and each want's note (`_want_notes`): for wants_moved_words to say when a want broke only because what it covers got shorter."""
    if found is None or s is None:
        return found
    lengths, cables = {}, {c.get("id"): c for c in s.cables if isinstance(c, dict)}
    lines = {m.id: m for m in s.lines}
    for w in s.wants:
        of = w.get("of") if isinstance(w, dict) else None
        try:
            if of in cables:
                lengths[of] = structure.cable_length(s, cables[of])
            elif of in lines:
                lengths[of] = lines[of].path.length
        except (StructureError, KeyError, TypeError, ValueError):
            continue
    return {**found, "_lengths": lengths, "_want_notes": {w["id"]: w["note"] for w in s.wants if isinstance(w, dict) and isinstance(w.get("note"), str) and w.get("id")}}


def wants_moved_words(before: dict | None, after: dict, folder=None) -> list:
    """What a move, take or try did to what the design is for, said before all else: each want that held, or was not known, and now says no, with its own words and how to undo it; then each that said no and no longer does."""
    if not before:
        return []
    def wants(found):
        return {next(iter(n.get("about") or []), ""): n for n in found.get("notes") or [] if n.get("check") == WANTS_CHECK}
    was, now = wants(before), wants(after)
    pending = {w for w, n in now.items() if _want_pending(n, after)}  # judged once a move, when the voice that feeds it has answered: until then not yet known, never flipped
    broke = [w for w, n in now.items() if w not in pending and n.get("says") == "no" and w in was and was[w].get("says") != "no"]
    mended = [w for w, n in now.items() if w not in pending and n.get("says") != "no" and w in was and was[w].get("says") == "no"]
    first = lambda n: re.split(r"(?<=[.])\s", " ".join(str(n.get("text", "")).split()), 1)[0]
    out = []
    lengths_was, lengths_now = before.get("_lengths") or {}, after.get("_lengths") or {}

    def as_share(w):
        """Where a cover want in metres stops holding only because what it covers got shorter (the cover, as a share of it, did not fall): that fact, plainly, with the two shares. Never a command: nothing offers changing a want."""
        n = now[w]
        figures = n.get("figures") if isinstance(n.get("figures"), dict) else {}
        asked = figures.get("want") if isinstance(figures.get("want"), dict) else {}
        of, least = asked.get("of"), asked.get("least")
        old, new = lengths_was.get(of), lengths_now.get(of)
        high_was = ((was[w].get("figures") or {}) if isinstance(was[w].get("figures"), dict) else {}).get("high")
        high_now = figures.get("high")
        if asked.get("what") != "cover" or asked.get("as") == "share" or not isinstance(least, (int, float)) or not (isinstance(old, (int, float)) and isinstance(new, (int, float)) and 0 < new < old - 1e-6):
            return None
        if not (isinstance(high_was, (int, float)) and isinstance(high_now, (int, float)) and high_now / new >= high_was / old - 1e-3):
            return None
        return (f"    {of} is {old - new:.2f} m shorter than it was ({old:.2f} m long, now {new:.2f} m), and the cover as a share of it did not fall: "
                f"it was {high_was / old:.0%}, it is {high_now / new:.0%}. {w} asks {least:g} m of it.")

    if broke:
        k = len(broke)
        out.append(f"{k} want{'s' if k != 1 else ''} no longer hold{'s' if k == 1 else ''}: {', '.join(broke)}. Take the change back with `back`" + (f" (python -m bower.table back {folder})" if folder is not None else "") + ".")
        for w in broke:
            out.append(f"  {first(now[w])}")
            restated = as_share(w) if folder is not None else None
            if restated:
                out.append(restated)
    if mended:
        k = len(mended)
        out.append(f"{k} want{'s' if k != 1 else ''} that said no hold{'s' if k == 1 else ''} now, or {'is' if k == 1 else 'are'} no longer ruled out: {', '.join(mended)}.")
        out += [f"  {first(now[w])}" for w in mended]
    waiting = sorted(w for w in pending if w in was)
    if waiting:
        out.append(f"Not yet known, until the check that feeds {'it' if len(waiting) == 1 else 'them'} has finished for the design as it stands: {', '.join(waiting)} (said by the next said or look).")
    return out


def _want_pending(note: dict, found: dict) -> bool:
    """Whether a want's note waits on a voice that has not answered for the state the notes are of: it says so, or the check that feeds it is one a voice not yet answered would give."""
    if _waits_for_check(note):
        return True
    source = _want_from(note)
    if not source:
        return False
    for n in found.get("notes") or []:
        if n.get("unanswered") and (source in (n.get("left_out_checks") or []) or source.split(".")[0] == str(n.get("voice", "")).split(".")[0]):
            return True
    return False


def changes_in_words(before: dict | None, after: dict, folder=None, whole: bool = False) -> str:
    """What changed in what the checks say, set against the notes of before a move: each question whose tally changed, each note that is new or whose word changed (a note is matched by its check, what it is about and its year), and how many went away; then one line with how many notes and offers there are in all.

    `whole` (a try): a note whose figures or words changed with its word the same is said too, by the first sentence that differs, and nothing that changed is folded."""
    out = []
    working = [v for v, said in (after.get("voices") or {}).items() if "still working" in str(said.get("why", ""))]
    waiting = {f"voice.{v}" for v in working}  # a voice still working is named in one line below, not set against what it said before
    after = {**after, "checks": [c for c in after["checks"] if c["id"] not in waiting], "notes": [n for n in after["notes"] if n["check"] not in waiting]}
    if before is None:
        out.append("There were no notes before this move, so nothing is set against them. What the checks say now:")
        out += [f"{c['asks']}  {_tally(c, after['notes'])}".rstrip() for c in after["checks"]]
    else:
        late = {}  # each check apart that had not answered for the state before the move (its holder note's own fields), by the voice that gives it: what it says now is not the move's doing
        for n in before.get("notes") or []:
            if str(n.get("check", "")).startswith("voice.") and n.get("says") == "unknown":
                v = n.get("voice") or str(n["check"])[len("voice."):]
                late[str(n["check"])] = v
                late.update({str(c): v for c in n.get("left_out_checks") or []})
        answered = {v for v in late.values() if v not in working and f"voice.{v}" not in {x.get("check") for x in after["notes"] if x.get("says") == "unknown"}}  # those that have answered since
        late = {c: v for c, v in late.items() if v in answered}
        for c in after["checks"]:  # a check its voice gives that was not asked before, where the holder note named none
            v = next((v for v in answered if not any(k for k, w in late.items() if w == v and not k.startswith("voice.")) and str(c["id"]).split(".")[0] == v.split(".")[0]), None)
            if v and c["id"] not in {x["id"] for x in before.get("checks", [])}:
                late[c["id"]] = v

        def late_of(n):  # the voice whose late answer a note is, or a want fed by one; None for what the move itself made
            if n.get("check") in late:
                return late[n["check"]]
            return late.get(_want_from(n)) if n.get("check") == WANTS_CHECK else None
        was = {c["id"]: _tally(c, before.get("notes")) for c in before.get("checks", [])}
        for c in after["checks"]:
            if c["id"] in late:
                continue  # said below, with what the late check says
            now = _tally(c, after["notes"])
            if c["id"] not in was:
                out.append(f"{c['asks']}  (asked now) {now or 'nothing'}")
            elif was[c["id"]] != now:
                out.append(f"{c['asks']}  {was[c['id']] or 'nothing'} -> {now or 'nothing'}")
        asks = {c["id"]: c["asks"] for c in before.get("checks", []) + after["checks"]}

        def first(text):
            return re.split(r"(?<=\.)\s", text, 1)[0]

        def keyed(notes):
            out_ = {}
            for n in notes:
                out_.setdefault(_key(n), []).append(n)
            return out_
        old, new = keyed(before.get("notes", [])), keyed(after["notes"])
        asked_now = {c["id"] for c in after["checks"]}
        lines, late_lines = [], {}
        for key in list(dict.fromkeys(list(new) + list(old))):
            check_id, about, _ = key
            who = ", ".join(about[:3]) + (f" and {len(about) - 3} more" if len(about) > 3 else "") or "the structure"
            was = [(n.get("measure") and "measure" or n["says"], first(n["text"])) for n in old.get(key, [])]
            now = [(n.get("measure") and "measure" or n["says"], first(n["text"])) for n in new.get(key, [])]
            lv = late_of((new.get(key) or old.get(key))[0])
            if lv is not None:  # a check that had not answered before: what it says now is not set against the move
                if not str(check_id).startswith("voice.") and now and sorted(was) != sorted(now) and now[0][0] != "fine":
                    late_lines.setdefault(lv, []).append(f"{who}: [{now[0][0]}] {now[0][1]}")
                continue
            if sorted(was) == sorted(now):
                if whole and len(old.get(key, [])) == 1 and len(new.get(key, [])) == 1 and old[key][0].get("text") != new[key][0].get("text"):
                    a, b = _first_differing(old[key][0]["text"], new[key][0]["text"])
                    if a or b:
                        lines.append(f"changed: {who} ({asks.get(check_id, check_id)}): [{now[0][0]}] {a} -> {b}")
                continue
            if key not in old:
                lines.append(f"came: {who} ({asks.get(check_id, check_id)}): [{now[0][0]}] {now[0][1]}")
            elif key not in new:
                if check_id not in asked_now and working:
                    continue  # a voice still working has not answered: its notes are not gone
                lines.append(f"went: {who} ({asks.get(check_id, check_id)}): was [{was[0][0]}] {was[0][1]}")
            else:
                lines.append(f"changed: {who} ({asks.get(check_id, check_id)}): [{was[0][0]}] {was[0][1]} -> [{now[0][0]}] {now[0][1]}")
        shown = len(lines) if whole else CHANGED_LINES
        out += lines[:shown] + ([f"and {len(lines) - shown} more: python -m bower.table said {folder} prints every note"] if len(lines) > shown else [])
        if len(out) == 0:
            out.append("Nothing the checks say has changed." if not working else "Nothing the checks that have answered say has changed.")
        for v, said in late_lines.items():  # apart from what the move did
            most = len(said) if whole else 3
            out.append(f"Also, since the check of {voices.named(v)} has now answered (not the move's doing): " + "; ".join(said[:most]) + (f"; and {len(said) - most} more" if len(said) > most else "") + ".")
    for v, said in (after.get("voices") or {}).items():
        if str(said.get("why", "")).startswith(("it has changed since it answered", "it had changed since it answered")):
            out.append(f"The check of {voices.named(v)} has changed since it finished: asked again.")
    if working:
        out.append(f"Not finished: the check{'s' if len(working) > 1 else ''} of {'; '.join(voices.named(v) for v in working)}. {'Its answer' if len(working) == 1 else 'Their answers'} will be in the next said (python -m bower.table said {folder}); what {'it' if len(working) == 1 else 'they'} said before is not set against this.")
    offers = after.get("offers") or []
    if after.get("unnumbered"):
        shown = sum(1 for n in after["notes"] for m in n.get("moves", []) if isinstance(m, dict) and m.get("command"))
        out.append(f"{len(after['notes'])} notes and {shown} offered moves in all: python -m bower.table look {folder} prints them numbered, to take.")
    else:
        out.append(f"{len(after['notes'])} notes and {len(offers)} offered moves in all: python -m bower.table said {folder} prints them" + (f", and python -m bower.table take {folder} <n> makes one" if offers else "") + ".")
    return "\n".join(out)


def _first_differing(a: str, b: str) -> tuple[str, str]:
    """The first sentence at which two notes' words part, from each: what a figure that moved reads as, before and after."""
    split = lambda text: re.split(r"(?<=[.;])\s", text)  # noqa: E731
    xs, ys = split(a), split(b)
    for x, y in zip(xs, ys):
        if x != y:
            return x, y
    return (xs[len(ys)] if len(xs) > len(ys) else ""), (ys[len(xs)] if len(ys) > len(xs) else "")


def _said_after(name: str, folder, result, entries: list, before: dict | None, everything: bool = False, wait_s: float | None = 2.0) -> dict | None:
    """What the command line prints after a move: one line for what each move did, then what changed in what the checks say (everything, with --all). Gives back now_fields of the notes it
    ended on (None where it ended on none)."""
    if name == "record":
        print(json.dumps(result, indent=1))
        return None
    if name == "site" and not entries:  # given nothing, site says where it stands and changes nothing
        print(json.dumps(result, indent=1))
        return None
    if name in ("accept", "unaccept"):  # a yes changes no check's answer: what was said, then what is now yours from the notes it marked (no check run)
        print("\n".join(did_words(entry, everything) for entry in entries))
        found = N.read(folder) if Path(folder, N.NOTES_FILE).exists() else None
        if found is not None and N.fresh(folder, found):
            print("\n".join(now_words(found, folder)))
            return now_fields(found, folder)
        return None
    did = [did_words(entry, everything) for entry in entries]  # said after what the design is for, which leads
    fresh = N.read(folder) if name == "take" and Path(folder, N.NOTES_FILE).exists() else None
    fresh = fresh if fresh is not None and N.fresh(folder, fresh) and not fresh.get("unnumbered") else None  # take's own guard has just looked at this very state and numbered its notes: said again, not made again
    first = (lambda: fresh) if fresh is not None else (lambda: look(folder, wait_s=0.0, numbered=True, judge="kept", tried=False, timeout_s=_timeout_for(wait_s)))  # the move's own look, made while the checks apart work
    waited, after = wait_for_checks(folder, wait_s, then=first)
    if any(took is not None for took in waited.values()):  # a check apart finished in the wait: its answer gathered, every number already printed kept, its offers judged apart
        after = look(folder, ask=False, numbered=True, judge="apart", tried=False, keep_from=after)
    elif (after.get("unjudged") or any(_cures_pending(n) for n in after["notes"])) and not after.get("unnumbered"):  # cures looked for and offers judged apart, as a look at the command line or the page would ask
        judge_apart(folder, N.state(folder))
    try:
        facts = _with_want_facts(after, read(folder)) if before and before.get("_lengths") is not None else after
    except (StructureError, OSError, ValueError):
        facts = after
    for line in did + wants_moved_words(before, facts, folder):  # the move's own line leads
        print(line)
    if before is not None:  # a standing no is not new: which changed its figures, and how
        for line in staying_words(noes_set_against(before.get("notes"), after.get("notes"))[1]):
            print(line)
    if name == "planted":
        print(C.in_words(read(folder), C.check(read(folder), folder)[2]))
    for line in waited_words(waited, wait_s):  # which checks apart were waited for, and any that had not finished: what they said before is not counted as cured
        print(line)
    print(in_words(after, folder=folder) if everything else changes_in_words(before, after, folder))
    print("\n".join(now_words(after, folder)))  # it says where cures are not looked for yet, and whether they are being looked for now
    return now_fields(after, folder)


NOW_SHOWN = 6  # how many of the designer's moves a move's answer ends on, by number


def now_words(found: dict, folder) -> list:
    """What a move's answer ends on, from the notes it left: the look's first line, then the moves that are yours by number (the first NOW_SHOWN) and the costs to accept by number, so the next
    command can be typed from it."""
    out = ["Now: " + headline(found, folder=folder)["line"]]
    if found.get("unnumbered"):
        return out + [f"Its moves are not numbered: python -m bower.table look {folder} numbers them."]
    groups = stops(found)
    offers = {o["n"]: o for o in found.get("offers") or [] if o.get("n")}
    yours = list(dict.fromkeys(n for x in groups.get("designer") or [] for n in x.get("n") or [] if n in offers))
    for n in yours[:NOW_SHOWN]:
        o = offers[n]
        out.append(f"  [{n}]{_offer_mark(o)} {_offer_named(o)}{_first_sentence(o.get('words', ''))}")
    if len(yours) > NOW_SHOWN:
        out.append(f"  and {len(yours) - NOW_SHOWN} more of yours: python -m bower.table look {folder} --stops lists them.")
    rest = len(offers) - len(yours)
    if yours or rest:
        out.append(f"python -m bower.table take {folder} <n> makes one" + (f" ({rest} more offered on notes not yours: look --stops)." if rest else "."))
    pending = groups.get("designer_cures_pending") or []
    if pending:
        names = list(dict.fromkeys(a for x in pending for a in (x.get("about") or [])[:2]))
        named = ", ".join(names[:4]) + (f" and {len(names) - 4} more" if len(names) > 4 else "")
        out.append(f"{len(pending)} of yours ({named}) {'has its' if len(pending) == 1 else 'have their'} cures not looked for yet: {_cures_pending_words(folder, found)}.")
    rows = sorted((x for x in groups.get("costs") or [] if x.get("accept")), key=lambda x: x["accept"])
    costs = [x["accept"] for x in rows]
    if costs:
        folded = cost_rows(groups)  # as look --stops folds them: one row a check, kind and short name
        out.append(f"Costs to accept are numbered {_spans(costs)}" + (", a row at a time:" if len(folded) < len(rows) else ":"))
        out += [f"  {r['line']}" for r in folded[:NOW_SHOWN]]
        if len(folded) > NOW_SHOWN:
            out.append(f"  and {len(folded) - NOW_SHOWN} more rows (look --stops lists them)")
        out += ["To accept, by the numbers on a row:", f"  python -m bower.table accept {folder} <n> [--why=<words>]"]
    return out


def now_fields(found: dict, folder) -> dict:
    """What a move's answer ends on, as fields for code (the page), with no command in them: {"line": the headline, "offers": [{"n", "words", "about", "unjudged"}] the designer's first
    NOW_SHOWN, with "tried_before" where its verdict or its cure was found before the last change elsewhere and is being tried again, "more_offers": how many more are offered (of yours and on notes not yours), "costs": [first, last] of the numbers to accept by, or None, "untried": {"count", "about",
    "being_looked_for"} for the notes whose cures are not looked for yet, or None, "numbered": whether the offers carry numbers to take, "unfinished": the ids of the checks apart not yet
    answered for this state (the count is "at least" while any is), "cost_rows": the first NOW_SHOWN rows of costs to accept as cost_rows gives them, "more_cost_rows": how many rows more}."""
    told = headline(found, folder=folder)
    out = {"line": told["line"], "unfinished": told["unfinished"], "offers": [], "more_offers": 0, "costs": None, "cost_rows": [], "more_cost_rows": 0, "untried": None, "numbered": not found.get("unnumbered")}
    if found.get("unnumbered"):
        return out
    groups = stops(found)
    offers = {o["n"]: o for o in found.get("offers") or [] if o.get("n")}
    yours = list(dict.fromkeys(n for x in groups.get("designer") or [] for n in x.get("n") or [] if n in offers))
    out["offers"] = [{"n": n, "words": _first_sentence(re.split(r"\s*python -m bower\.table\b", str(offers[n].get("words", "")), 1)[0]), "about": list(offers[n].get("about") or []), "unjudged": bool(offers[n].get("unjudged")),
                      "tried_before": bool(offers[n].get("tried_before"))} for n in yours[:NOW_SHOWN]]
    out["more_offers"] = len(offers) - len(out["offers"])
    costs = sorted(x["accept"] for x in groups.get("costs") or [] if x.get("accept"))
    out["costs"] = [costs[0], costs[-1]] if costs else None
    rows = cost_rows(groups)
    out["cost_rows"], out["more_cost_rows"] = rows[:NOW_SHOWN], max(0, len(rows) - NOW_SHOWN)
    pending = groups.get("designer_cures_pending") or []
    if pending:
        out["untried"] = {"count": len(pending), "about": list(dict.fromkeys(a for x in pending for a in x.get("about") or [])),
                          "being_looked_for": bool(folder is not None and found.get("of") and _judging(folder, found["of"]))}
    return out


def cost_rows(groups: dict) -> list:
    """The costs open to accept, folded as `look --stops` folds them (one check, kind and short name a row), so that they can be accepted from a move's answer with no look: each {"accept": the
    numbers to accept it by, "accept_words": those numbers as runs ("31 to 52"), "count", "short" (None for a cost alone), "about": what each is of, "check", "words": the row with no numbers
    and no check ("22: a meeting made on site (MT.1, MT.2 and 20 more)"), "line": the row as printed,
    "accept 31 to 52: 22: a meeting made on site (MT.1, MT.2 and 20 more)"}. Only rows with a number to accept by."""
    out = []
    for r in _row_of(groups.get("costs") or []):
        r = r if isinstance(r, list) else [r]
        taking = sorted(x["accept"] for x in r if x.get("accept"))
        if not taking:
            continue
        names = sorted(dict.fromkeys(next(iter(x["about"]), "the structure") for x in r), key=_natural)
        words = f"{len(r)}: {r[0]['short']} ({_names_said(names)})" if len(r) > 1 else f"{', '.join(r[0]['about'][:3]) + ': ' if r[0]['about'] else ''}{_first_sentence(r[0]['text'])}"
        out.append({"accept": taking, "accept_words": _spans(taking), "count": len(r), "short": r[0]["short"] if len(r) > 1 else None, "about": names, "check": r[0]["check"], "words": words,
                    "line": f"accept {_spans(taking)}: {words}  [{r[0]['check']}]"})
    return out


SHELL_SAID = re.compile(r"python -m bower\.table\b")


def for_the_page(text: str) -> str:
    """A move's printed answer with every command line in it taken out, for a person at the page, who does not type them: a bracket holding one goes, a clause after a colon that is one
    ends the sentence there, a line that begins with one goes, and the "Now:" tail ends at its headline (the page shows the rest from now_fields)."""
    out = []
    for line in text.splitlines():
        if line.startswith("Now: "):
            out.append(line)
            break
        if SHELL_SAID.match(line.strip()):
            continue
        line = re.sub(r"\s*\([^()]*python -m bower\.table[^()]*\)", "", line)
        if SHELL_SAID.search(line):
            head = line[:SHELL_SAID.search(line).start()]
            ends = [m.end() for m in re.finditer(r"[.?!]\s+(?=[A-Z])", head)]
            if ends and head[ends[-1]:].rstrip().endswith(":"):  # a sentence that only introduces the command ("To take the yes back:") goes whole with it
                out.append(head[:ends[-1]].rstrip())
                continue
            cut = max(head.rfind(": "), head.rfind("; "), head.rfind(", "))
            line = (head[:cut] if cut > 0 else head).rstrip(" :;,") + "."
            if not line.strip(" ."):
                continue
        out.append(line)
    return "\n".join(out)


def _spans(ns: list) -> str:
    """Numbers as runs: 1 to 4, 7, 9 to 10."""
    out, start = [], None
    for i, n in enumerate(ns):
        if start is None:
            start = n
        if i + 1 == len(ns) or ns[i + 1] != n + 1:
            out.append(str(start) if start == n else f"{start} to {n}")
            start = None
    return ", ".join(out)


def _made(folder, run, everything: bool, wait_s: float | None = 2.0, shell: bool = False) -> dict:
    """Make a move and print what it did, set against the notes of before it. Gives back {"now": now_fields of the notes it ended on, or None}.
    `shell` (the command line's own printing): the answer names the commands to type next. Without it (code, as the page calls it) no command line is printed (for_the_page), and the
    answer ends at the headline: the page reads the rest from "now"."""
    if not shell:
        import io

        printed = io.StringIO()
        try:
            with contextlib.redirect_stdout(printed):
                said = _made(folder, run, everything, wait_s, shell=True)
        finally:
            text = for_the_page(printed.getvalue())
            if text:
                print(text)
        return said
    before = N.read(folder) if folder and Path(folder, N.NOTES_FILE).exists() else None
    if before is not None:
        try:
            before = _with_want_facts(before, read(folder))
        except (StructureError, OSError, ValueError):
            pass
    count = len(journal(folder, everything=True)) if folder and Path(folder).is_dir() else 0
    last = journal(folder)[-1] if folder and Path(folder).is_dir() and journal(folder) else None
    name, result = run()
    entries = [e for e in journal(folder, everything=True)[count:] if e.get("did") != LOCK_BROKEN] if name != "back" else []
    if entries and before is not None:  # what each want said before the change, kept on its row: a want that breaks once a voice answers late is then said, with the way back
        held = {next(iter(n.get("about") or []), None): n.get("says") for n in before.get("notes") or [] if n.get("check") == WANTS_CHECK}
        held.pop(None, None)
        if held:
            rows = journal(folder, everything=True)
            rows[-1]["wants_before"] = held
            part = Path(folder) / (JOURNAL_FILE + ".part")
            part.write_bytes(("\n".join(json.dumps(e, separators=(",", ":")) for e in rows) + "\n").encode("utf-8"))
            structure._put_in_place(part, Path(folder) / JOURNAL_FILE)
    if name == "back" and last is not None:
        said = did_words(last)
        first = said.split(" ", 1)[0]
        lower = not first.endswith(":") and first[:1].isupper() and first[1:] == first[1:].lower() and not any(c.isdigit() or c in "._" for c in first)  # "Moved" is lowered; a name (T1, MT.2, P.bench) is kept as it is
        print("Took back the last change: " + (said[:1].lower() + said[1:] if lower else said))
    return {"now": _said_after(name, folder, result, entries, before, everything, wait_s)}


def _filters(args: list) -> tuple[dict, list]:
    """--about=, --check= and --phase= and --more, as look and said take them."""
    given, rest = {}, []
    for a in args:
        if a == "--more":
            given["more"] = True
        elif a == "--needs":
            given["needs"] = True
        elif a == "--stops":
            given["stops"] = True
        elif a == "--json":
            given["json"] = True
        elif a == "--how-sorted":
            given["how_sorted"] = True
        elif a == "--fresh":
            given["fresh"] = True
        elif a.startswith(("--about=", "--check=", "--phase=", "--only=", "--lines=", "--year=")):
            key, value = a[2:].split("=", 1)
            if key in given:
                raise TableError(f"--{key} is given once")
            given[key] = value
        else:
            rest.append(a)
    return given, rest


def taxa(word: str | None = None) -> str:
    """What the plant library holds (with `word`, those whose names have it), as drawings-in-code/table/taxa.mjs prints it; said in words where that is not there or fails."""
    import subprocess
    script = voices.REPO_ROOT / "drawings-in-code" / "table" / "taxa.mjs"
    if not script.exists():
        return f"There is no list of the plant library's taxa yet: {script} is not there."
    try:
        done = subprocess.run(["node", str(script)] + ([word] if word else []), capture_output=True, timeout=60, **voices._quiet())
    except OSError as error:
        return f"The list of taxa could not be asked for: node could not be started ({error})."
    except subprocess.TimeoutExpired:
        return "The list of taxa did not answer within 60 s."
    text = done.stdout.decode("utf-8", "replace")
    if done.returncode != 0:
        return f"The list of taxa failed (exit code {done.returncode}): {done.stderr.decode('utf-8', 'replace').strip()[-600:]}"
    return text.rstrip("\n")


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):  # Platanus x hispanica's sign, and the E of Etoile, print as themselves
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    args = sys.argv[1:]
    everything = "--all" in args
    keep = "--keep" in args
    args = [a for a in args if a != "--keep"]
    made_by = [a[len("--by="):] for a in args if a.startswith("--by=") and a[len("--by="):] in BY]  # who makes a move: hand or agent, written in the journal; any other --by= is the move's own (want ... --by=<phase>)
    args = [a for a in args if not (a.startswith("--by=") and a[len("--by="):] in BY)]
    made_by = made_by[-1] if made_by else None
    waits = [a[len("--wait="):] for a in args if a.startswith("--wait=")]
    args = [a for a in args if a != "--all" and not a.startswith("--wait=")]
    crash_folder = Path(args[1]) if len(args) > 1 and (Path(args[1]) / structure.STRUCTURE_FILE).is_file() else None
    try:
        crash_before = N.state(crash_folder) if crash_folder is not None else None
    except Exception:  # noqa: BLE001 - only to prove afterwards that nothing was written
        crash_before = None
    try:
        try:
            wait_s = None if not waits or waits[-1] in ("all", WAIT_EVERY) else max(0.0, float(waits[-1]))  # how long the command line waits for the checks that run apart: by default for every one, as long as each takes (nothing is counted or compared across a check that has not finished); --wait=<s> shortens it, --wait=0 waits for none
            judge_now = bool(waits) and waits[-1] == "all"  # --wait=all, said: a look also judges every offer before it answers
        except ValueError:
            raise TableError("--wait= is a number of seconds, or all") from None
        if len(args) in (3, 4) and args[0] == "start" and args[3:] in ([], ["--again"]):
            begun = start(args[1], args[2], replace=bool(args[3:]))
            print(start_words(begun))
            print(json.dumps(structure.summary(begun), indent=1))
        elif len(args) >= 2 and args[0] in ("look", "said") and not _filters([a for a in args[2:] if a != "--no-judging"])[1]:
            given = _filters([a for a in args[2:] if a != "--no-judging"])[0]
            year = given.get("phase")
            if year is not None and year not in structure.phase_years(read(args[1])):
                raise TableError(f"{year!r} is not a phase of {read(args[1]).name}: its phases are {', '.join(structure.phase_years(read(args[1]))) or 'none'}")
            if args[0] == "look" and given.get("only"):  # a named few checks, nothing else run and nothing written: their notes as JSON
                only = [x for x in given["only"].split(",") if x]
                told = look(args[1], wait_s=wait_s, timeout_s=_timeout_for(wait_s), only=only, lines=[x for x in given.get("lines", "").split(",") if x] or None, fresh=bool(given.get("fresh")))
                print(json.dumps(told, indent=1))
                sys.exit(0)
            if args[0] == "look":  # the checks apart waited for first (by default every one); the offers judged apart (at once with --wait=all; never with --no-judging, for a script that reads no offer)
                waited = wait_for_checks(args[1], wait_s)[0] if not judge_now and not given.get("fresh") else {}
                found = look(args[1], wait_s=wait_s if judge_now or given.get("fresh") else 0.0, timeout_s=_timeout_for(wait_s), fresh=bool(given.get("fresh")), judge="now" if judge_now else "kept" if "--no-judging" in args else "apart")
                first = waited_words(waited, wait_s)
            else:  # said never runs a check: it prints the notes as they are, and says where they are of an earlier state
                found = N.read(args[1])
                if found is None:
                    raise TableError(f"nothing has been looked at in {args[1]} yet: python -m bower.table look {args[1]} runs the checks")
                first = [] if N.fresh(args[1], found) else [f"These notes are of an earlier state of the folder: it has changed since they were written. python -m bower.table look {args[1]} runs the checks again."]
            seen = seen_of(args[1]) if args[0] == "look" else None  # what the last look printed: this one says what changed since
            told = headline(found, seen, folder=args[1])
            if given.get("how_sorted") and not given.get("stops"):
                raise TableError("--how-sorted goes with --stops: look <folder> --stops --how-sorted")
            if given.get("year") is not None and (not given["year"].isdigit() or given.get("check") not in (None, "plants.cover") or given.get("stops")):
                raise TableError("--year=<n> is a whole year, and says the plants' cover figures: give it alone, with --check=plants.cover, or with --about=<plant>")
            shown = year_words(found, int(given["year"]), about=given.get("about")) if given.get("year") is not None else how_sorted_words(found) if given.get("how_sorted") else (json.dumps(stops(found), indent=1) if given.get("json") else stops_words(found, folder=args[1], everything=everything, seen=seen)) if given.get("stops") else needs_words(found, folder=args[1]) if given.get("needs") else in_words(found, phase=year, more=given.get("more", False), folder=args[1], about=given.get("about"), check=given.get("check"))
            if not given.get("stops") and not given.get("about") and not given.get("check") and given.get("year") is None:  # the full look leads with the same line as --stops
                shown = "\n".join([told["line"]] + ([told["since"]] if told["since"] else []) + [shown])
            if args[0] == "look" and not given.get("about") and not given.get("check") and not given.get("how_sorted") and given.get("year") is None:
                remember_seen(args[1], told)
            print("\n".join(_late_broken_wants(args[1], found) + first + [shown]))
        elif len(args) == 2 and args[0] == "counts":
            s = read(args[1])
            print(C.in_words(s, C.check(s, args[1])[2]))
        elif len(args) == 2 and args[0] == "watch":
            watch(args[1])
        elif args and args[0] == "taxa" and len(args) <= 2:
            print(taxa(args[1] if len(args) == 2 else None))
        elif len(args) >= 2 and args[0] == "new":
            given = _options(args[2:], {"name": "name", "latitude": "latitude", "north": "north"})
            made = new(args[1], given.get("name"), _number_or_none(given["latitude"]) if "latitude" in given else None, _number_or_none(given["north"]) if "north" in given else None)
            print(f"Began {made.name}" + (f" ({made.made['called']})" if made.made.get("called") != made.name else "") + f": flat ground at 0 m, nothing on it. python -m bower.table look {args[1]} says what to do first.")
        elif len(args) >= 2 and args[0] == "parts":
            as_json = "--json" in args
            rest = [a for a in args[2:] if a != "--json"]
            if len(rest) > 1:
                raise TableError("parts takes a folder, at most one id, and --json")
            told = parts(args[1], rest[0] if rest else None)
            print(json.dumps(told, indent=1) if as_json else parts_in_words(told))
        elif len(args) in (1, 2) and args[0] == "details":
            print(details_words())
        elif len(args) >= 2 and args[0] == "grow":
            sys.exit(grow(args[1], args[2:]))
        elif len(args) == 2 and args[0] == "judge":  # what a look starts apart: the offers of this state judged, and the notes made again with them
            if hasattr(os, "nice"):
                try:
                    os.nice(10)  # gives way to a person's next look or move
                except OSError:
                    pass
            judge_offers(args[1])
        elif len(args) >= 3 and args[0] == "try":
            print(try_moves(args[1], [a for a in args[2:] if a != "--each"], wait_s=wait_s, each="--each" in args[2:]))
        elif len(args) >= 3 and args[0] == "take":
            folder = args[1]
            if args[2].startswith("--check="):
                if len(args) != 3:
                    raise TableError("take <folder> --check=<check id> takes nothing more")
                _made(folder, lambda: ("take", take_offers(folder, check=args[2][len("--check="):], keep=keep, by=made_by)), everything, wait_s, shell=True)
            elif all(" " in a for a in args[2:]):  # a command, as a note gives it or short as try takes it, in quotes, made with the same guards; several in quotes are made as one change
                _made(folder, lambda: ("take", take_offer(folder, args[2] if len(args) == 3 else args[2:], keep=keep, by=made_by)), everything, wait_s, shell=True)
            else:
                if not all(a.isdigit() or " " in a for a in args[2:]):
                    raise TableError("take <folder> <n> [<n> ...] takes the numbers look prints (could [n]), moves in quotes as try takes them, or --check=<check id>")
                _made(folder, lambda: ("take", take_offers(folder, [int(a) if a.isdigit() else a for a in args[2:]], keep=keep, by=made_by)), everything, wait_s, shell=True)
        elif args and args[0] in MOVES:
            _made(args[1] if len(args) > 1 else None, lambda: (args[0], _move(args, by=made_by)), everything, wait_s, shell=True)
        elif len(args) == 3 and args[0] == "freeze":
            print(json.dumps(structure.summary(freeze(args[1], args[2])), indent=1))
        else:
            sys.exit(__doc__[__doc__.index("    python -m") :])
    except (StructureError, TableError, R.RecordError, BookError, json.JSONDecodeError, KeyboardInterrupt) as error:
        sys.exit(str(error))
    except Exception as error:  # noqa: BLE001 - no move ends in a traceback: it is said in one line, the folder proved as it was, the traceback kept beside it
        import traceback

        kept = None
        if crash_folder is not None:
            kept = crash_folder / "table-traceback.txt"
            try:
                kept.write_text(f"{_now()}  python -m bower.table {' '.join(sys.argv[1:])}\n\n{traceback.format_exc()}", encoding="utf-8")
            except OSError:
                kept = None
        try:
            after = N.state(crash_folder) if crash_folder is not None else None
        except Exception:  # noqa: BLE001
            after = None
        untouched = "the folder is as it was (its state is the same before and after)" if crash_before is not None and after == crash_before else "the folder may have changed: python -m bower.table back takes the last change back" if crash_folder is not None else "no folder was named"
        sys.exit(f"{args[0] if args else 'the table'} broke, which is a fault of the tool, not of the design ({type(error).__name__}: {error}); {untouched}" + (f"; what broke is written in {kept}" if kept else ""))
