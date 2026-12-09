"""The table in an open Blender: a working copy of a structure that follows a hand and an agent, with the checks' answers painted on it.

Open a working copy (`open_table`, or scripts/table.py) and three things are kept going, ten
times a second:

    the hand     every line is drawn as its timber and as the curve the timber is swept along
                 (CL_<line>). Move that curve, or its points in edit mode, and a moment after
                 it comes to rest the line in the folder is that curve. Its timber is drawn
                 again, its copies in other modules follow, its feet go with its ends, and
                 the cables strung on it go with it, and so do the stems trained along it
                 (LM_<id>) and the bonds between them (BD_<id>). Cables (CB_<id>), plants
                 (PLT_<id>), stems and bonds are changed from the panel: string a cable along
                 a line, take one away, plant something to climb a cable or a line, take a
                 plant away, train a tree along a line, bond two stems where they come
                 closest, take a stem or a bond away, add a year.
    the years    the panel shows the structure's phases as a row of buttons. The one chosen
                 (the first, until another is) is the year the stems are drawn at: each as
                 thick as the notes say it is that year (notes.json `stems`, its low figure),
                 and as thick as it goes in where they say nothing, which the panel tells.
                 What is painted is the notes' paint with what they say of that year
                 (`paint_by_phase`). Choosing a year asks no check again.
    the folder   when the folder changes and Blender did not change it (an agent did, or
                 another program), what changed is drawn again: the lines, cables and plants
                 that changed, and nothing else.
    the checks   after either, the checks look at the folder as it stands (bower/table.py)
                 and each timber and cable is painted along its length with what they say:
                 its own colour where it is fine, amber where it can be made at a cost, red
                 where it cannot, violet where nothing is known. The notes are listed in the
                 viewport's sidebar (N) under "Table". Cables are drawn at their true size,
                 a hair from any distance, so a line a few pixels wide is laid over each,
                 seen through the timber, in the same colours (green where fine, a quiet
                 grey where nothing is said of it yet).

Checks that live outside this code (bower/voices.py: the plants' voice is one) are never
waited for. After a change the checks here answer at once and are painted, and the voices are
started; at each look after, any voice that has finished is gathered and painted. Until then
the notes say which voices have not answered. A voice that finishes with an answer for a state
the folder has since left is asked again.

Blender is only what shows the working copy and one of the hands on it. The structure is the
folder, the checks never see Blender, and everything here can be thrown away for another way
of showing a structure without the folder, the checks or the moves changing.

Only curves that this table drew are followed. A curve drawn fresh or copied by hand is not a
line until it is made one from the panel ("Make this curve a line like <the line last
picked>", `table.draw`), and a line is removed from the panel ("Remove this line",
`table.remove`; where things hang on it the panel names them and offers to remove it with
everything on it): a line's curve that is deleted is put back. A cable, plant, stem or bond
drawn here is not moved by hand either: one that is moved or deleted is put back from the
folder at the next look. A stem keeps its bark colour; what is said of it is the line laid
over it, as a cable's is.

What is painted is chosen in the panel ("Paint by", `paint_by`): what needs you (the default:
only no and unknown, so that costs on every blade do not turn a structure gold), everything,
nothing, or one question at a time (notes.json `paint_by_check`). Each move a note offers with
a number has a button that takes it (`table.take`); a refusal is said in words. A note or move
that says where it is (`at`, `from_to`) is marked with the table's one mark (TABLE_here) when
its note is chosen, when the pointer rests on its button, or with "Look at it". A line not
there in the year shown is drawn as a ghost, in wire; a sensor is a small named mark (SN_<id>).
"""
from __future__ import annotations

import json
import time
import traceback
from pathlib import Path

import bpy
import gpu
import numpy as np
from gpu_extras.batch import batch_for_shader
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty, StringProperty
from bpy.types import Operator, Panel
from mathutils import Matrix, Vector

from . import blender_scene as bs
from . import blocks as B
from . import notes as N
from . import structure
from . import table
from . import voices
from .blender_structure import draw_blocks, draw_sensors, PLACE_WIRE, BOND_BAND, SAMPLING, STEM_UNSIZED_MM,_living, _stem_at, bond_places, cable_radius_m, draw, draw_bond, draw_cable, draw_plant, draw_stem, line_tags, plant_places, stem_run
from .centreline import Anchor
from .structure import STRUCTURE_FILE, TIMBER_FILE, StructureError

EVERY_S = 0.1  # how often the table looks at the hand, at the folder and for voices that have answered
STILL_S = 0.25  # how long a curve must be at rest before it is taken as moved
MOVED_M = 2e-5  # a curve is moved where a point of it is this far from where the folder has it
LEAST_RADIUS_M = 0.0  # cables are drawn at their true size at the table: the line laid over each (below) is what shows them. A thicker tube (6 mm) was tried and picks no better
LINE_PX = 3.0  # how wide the line laid over each cable is on the screen, at any distance
FINE_LINE = (0.18, 0.86, 0.36, 1.0)  # fine, on a cable's line: a clear green that reads against the timber and the ground
QUIET_LINE = (0.70, 0.72, 0.75, 0.85)  # a cable nothing is said of yet: a quiet grey
LINE_SHADERS = ("POLYLINE_SMOOTH_COLOR", "POLYLINE_FLAT_COLOR")  # the first of these this Blender has draws the lines
SAID = {"costs": (0.95, 0.60, 0.08, 1.0), "no": (0.84, 0.15, 0.13, 1.0), "unknown": (0.52, 0.45, 0.82, 1.0)}
SLOT = {"f": 0, "c": 1, "n": 2, "u": 3, ".": 0}  # "." where something is said that the paint chosen does not show: its own colour
ICON = {"no": "CANCEL", "costs": "ERROR", "unknown": "QUESTION", "fine": "CHECKMARK"}
STEMS_PAINTED = False  # a stem painted the colour of what is said of it vanished into its rib, painted the same (seen in the window, 9 December 2026): it keeps its bark, and what is said of it is the line laid over it, as a cable's is

_STATE = {
    "folder": None, "scene": "", "s": None, "state": "", "stamp": None, "shape": {}, "pending": {}, "painted": {}, "notes": None, "log": [], "said": "", "busy": False, "took": [],
    "cables": {},  # what each drawn cable is drawn as: its points, flat, and its drawn radius
    "plants": {},  # what each drawn plant is drawn as: the plant, and where it stands
    "stems": {},  # what each drawn living member is drawn as: its centre's points, flat, its drawn radius, and the member
    "bonds": {},  # what each drawn bond is drawn as: where its band is (blender_structure.bond_place)
    "year": "",  # the phase the stems are drawn and painted for ("" where the structure has none)
    "diameters": {},  # the thickness each stem is drawn at for that year, in mm: None where nothing says, and it is drawn at its stock's
    "unsized": [],  # the stems whose thickness that year nothing says
    "sources": {},  # where each stem's thickness that year comes from, in the panel's words
    "record_stamp": None,  # when the record beside the folder was last written, and how long it is (`_record_stamp`)
    "record_of": None,  # the state of that record the notes were last gathered for (notes.record_state)
    "note_shown": "",  # the note last chosen with its arrow: its evidence (`more`) is listed under it
    "running": {},  # the voices asked and not yet finished (bower/voices.py, `start`)
    "asked_of": "",  # the state of the folder they were last asked about
    "heard_of": "",  # the last state whose voices' answers were all painted
    "changed_at": None,  # when the last change was taken (time.perf_counter)
    "longest_s": 0.0,  # the longest any one look took
    "look_again": None,  # why the last look could not be written, where it is to be made again
    "last_line": "",  # the line whose curve was last picked: a curve drawn by hand is made a line like it
    "refused_remove": None,  # the line last refused removal and the words that named what hangs on it, until something else is done
}
_OVERLAY = {"handle": None, "shader": None, "shader_name": "", "batch": None, "segments": 0}  # the lines laid over the cables in every 3D view



# --- reading the hand -----------------------------------------------------------------------


def _spline(obj):
    splines = obj.data.splines if obj is not None and obj.type == "CURVE" else ()
    return splines[0] if len(splines) == 1 and splines[0].type == "BEZIER" and len(splines[0].bezier_points) >= 2 else None


def _anchors(obj) -> list | None:
    """The curve as it stands in Blender, as a line's anchors, to a hundredth of a millimetre. Their facing is not Blender's to say."""
    spline = _spline(obj)
    if spline is None:
        return None
    world = obj.matrix_world
    return [Anchor(*(tuple(round(c, 5) + 0.0 for c in world @ v) for v in (p.co, p.handle_left, p.handle_right))) for p in spline.bezier_points]


def _shape(anchors) -> tuple:
    return tuple(c for a in anchors for p in (a.co, a.handle_left, a.handle_right) for c in p)


def _differs(a: tuple, b: tuple) -> bool:
    return len(a) != len(b) or any(abs(x - y) > MOVED_M for x, y in zip(a, b))


def _set_points(obj, path) -> bool:
    """Put a path into the curve an object already has, point for point. Works while the curve is being edited."""
    spline = _spline(obj)
    if spline is None or len(spline.bezier_points) != len(path.anchors):
        return False
    back = obj.matrix_world.inverted()
    for point, anchor in zip(spline.bezier_points, path.anchors):
        point.co, point.handle_left, point.handle_right = back @ Vector(anchor.co), back @ Vector(anchor.handle_left), back @ Vector(anchor.handle_right)
    obj.data.update_tag()
    return True


def _leave_edit(obj) -> bool:
    try:
        with bpy.context.temp_override(active_object=obj, object=obj, selected_objects=[obj], selected_editable_objects=[obj]):
            bpy.ops.object.mode_set(mode="OBJECT")
    except RuntimeError:
        return False
    return obj.mode == "OBJECT"


def _off(obj, matrix) -> bool:
    """Whether an object has been moved, turned or scaled from where it was drawn."""
    return any(abs(obj.matrix_basis[i][j] - matrix[i][j]) > 1e-6 for i in range(4) for j in range(4))  # its own place, turn and scale, which hold at once where the world matrix waits for Blender's next update


# --- drawing --------------------------------------------------------------------------------


def _drawn(line) -> tuple:
    """Everything about a line that its drawing shows."""
    return (line.path.anchors, line.width, line.depth, line.family, line.role, line.start_cut, line.end_cut)


def _ids(things) -> list:
    return [thing.get("id") if isinstance(thing, dict) else None for thing in things]


def _cable_runs(s) -> dict:
    """What each cable that holds together is drawn as, by id: its points (flat, as drawn) and its drawn radius."""
    out = {}
    for cable in s.cables:
        if not isinstance(cable, dict) or not isinstance(cable.get("id"), str):
            continue
        try:
            points = structure.cable_points(s, cable, SAMPLING["mesh_station_spacing_m"])
            radius = cable_radius_m(cable, LEAST_RADIUS_M)
        except (StructureError, KeyError, TypeError, ValueError):
            continue
        out[cable["id"]] = (tuple(round(c, 7) for p in points for c in p), radius)
    return out


def _plant_records(s) -> dict:
    """What each plant that has a bed is drawn as, by id: the plant as the folder has it, and where it stands."""
    plants = {p["id"]: p for p in s.plants if isinstance(p, dict) and isinstance(p.get("id"), str)}
    return {plant_id: (json.dumps(plants[plant_id], sort_keys=True), tuple(round(c, 7) for c in at)) for plant_id, at in plant_places(s).items()}


def _cable(s, cable_id: str):
    return next((c for c in s.cables if isinstance(c, dict) and c.get("id") == cable_id), None)


def _phases(s) -> list:
    return [p for p in (s.phases if s is not None else []) if isinstance(p, dict) and isinstance(p.get("id"), str)]


def chosen_year(s=None, scene=None) -> str:
    """The phase the stems are shown at: the one picked in the panel where the structure has it, the first where not, none where it has no phases."""
    s = _STATE["s"] if s is None else s
    ids = [p["id"] for p in _phases(s)]
    picked = getattr(scene or _scene(), "bower_table_year", "")
    return picked if picked in ids else (ids[0] if ids else "")


def _figure(value) -> float | None:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0 else None


FROM_WORDS = {"stock": "as bought", "observed": "measured on stems of this kind", "grown": "as grown by the simulator, a guess"}  # where a stem's thickness in a year comes from (notes.json stems[..][..]["from"]), in the panel's words
NOT_KNOWN_WORDS = "not known: drawn as bought"


def thickness(s, found: dict | None, year: str) -> tuple[dict, list, dict]:
    """How thick each stem is drawn in a year, by member id in mm, from what the notes say of it (`stems`, its low figure); the stems nothing says the thickness of that year; and where each one's thickness comes from, in plain words.

    Where the notes give no figure for a stem that year, its figure is None and it is drawn at
    its stock's thickness. Where they say it is the stock's ("from": "stock"), that is a known
    thickness, the size it went in at. Blender holds no figure of its own for how a stem thickens.
    """
    told = (found or {}).get("stems")
    told = told if isinstance(told, dict) else {}
    out, unknown, sources = {}, [], {}
    for member_id in _living(s):
        per_year = told.get(member_id) if isinstance(told.get(member_id), dict) else {}
        said = per_year.get(year) if year and isinstance(per_year.get(year), dict) else {}
        out[member_id] = _figure(said.get("low_mm"))
        if not year:
            continue
        if out[member_id] is not None and said.get("from") in FROM_WORDS:
            sources[member_id] = FROM_WORDS[said["from"]]
        elif out[member_id] is None and said.get("from") == "stock":
            sources[member_id] = FROM_WORDS["stock"]  # the size it went in at: known, drawn at the stock's thickness
        elif out[member_id] is not None:
            sources[member_id] = "said in the notes, with nothing said of where it comes from"
        else:
            unknown.append(member_id)
            sources[member_id] = NOT_KNOWN_WORDS
    return out, unknown, sources


def year_paint(found: dict | None, year: str | None = None) -> dict:
    """What is painted for the year shown: the notes' paint with what they say for that year (`paint_by_phase`), the most pressing kept at each step."""
    found = found or {}
    year = _STATE["year"] if year is None else year
    by_phase = found.get("paint_by_phase") if isinstance(found.get("paint_by_phase"), dict) else {}
    more = by_phase.get(year) if year and isinstance(by_phase.get(year), dict) else {}
    return table.merged_paint(found.get("paint", {}), more) if more else found.get("paint", {})


PAINT_WORDS = {"needs": "What needs you", "all": "Everything", "none": "Nothing"}  # what the timbers can be painted by, besides one question at a time
MAKING_WORDS = "Can our line make each rib: its lamellae, its twist, its length?"  # the making checks paint as one (notes.json paint_by_check "making")


def paint_mode(scene=None) -> str:
    """What the timbers are painted by: needs (only no and unknown: what needs the designer), all, none, or one check's id."""
    return getattr(scene or _scene(), "bower_table_paint", "") or "needs"


def shown_paint(found: dict | None, year: str | None = None, mode: str | None = None) -> dict:
    """What is painted, by what the paint is chosen to show (`paint_mode`).

    all     the notes' paint for the year shown (`year_paint`)
    needs   the same with only no and unknown kept: fine and costs are its own colour ("."), so a
            structure where laminating costs on every blade is not gold from end to end
    none    nothing
    <check> that check's own paint (notes.json `paint_by_check`); years are not kept apart by check
    """
    found = found or {}
    mode = paint_mode() if mode is None else mode
    if mode == "none":
        return {}
    if mode in ("all", "needs"):
        paint = year_paint(found, year)
        if mode == "all":
            return paint
        by_check = found.get("paint_by_check") if isinstance(found.get("paint_by_check"), dict) else None
        if by_check:  # from each question's own paint: the merged paint keeps costs over unknown, and would hide an unknown under a cost
            year = _STATE["year"] if year is None else year
            by_phase = found.get("paint_by_phase") if isinstance(found.get("paint_by_phase"), dict) else {}
            sources = list(by_check.values()) + ([by_phase[year]] if year and isinstance(by_phase.get(year), dict) else [])
            paint = {}
            for source in sources:
                paint = table.merged_paint(paint, {thing: {**entry, "says": "".join(letter if letter in "nu" else "f" for letter in entry.get("says", ""))} for thing, entry in source.items() if isinstance(entry, dict)})
        out = {}
        for thing, entry in paint.items():
            says = "".join(letter if letter in "nu" else "." for letter in entry.get("says", ""))
            if says.strip("."):
                out[thing] = {**entry, "says": says}
        return out
    by_check = found.get("paint_by_check") if isinstance(found.get("paint_by_check"), dict) else {}
    return by_check.get(mode, {})


def paint_choices(found: dict | None) -> list:
    """The questions the timbers can be painted by one at a time, each (its key in paint_by_check, its words)."""
    found = found or {}
    asks = {c.get("id"): c.get("asks", "") for c in found.get("checks", [])}
    out = []
    for key in (found.get("paint_by_check") or {}):
        if key == "making":
            words = MAKING_WORDS
        elif key in asks:
            words = asks[key]
        elif key.startswith("voice."):
            words = f"What the {key[len('voice.'):]} voice says"
        else:
            words = key
        out.append((key, words))
    return out


def paint_by(scene, mode: str) -> int:
    """Paint by something else (`shown_paint`), without asking any check again. Gives back how many things were painted afresh."""
    scene.bower_table_paint = mode
    _STATE["painted"] = {thing: None for thing in _STATE["painted"]}  # each painted afresh, those now said nothing of back to their own colour
    done = _paint(_STATE["notes"]) if _STATE["notes"] is not None else 0
    _build_overlay()
    if not bpy.app.background:
        _redraw()
    return done


def _stems_and_bonds(s) -> tuple[dict, dict, dict, list, str]:
    """What each living member and bond that holds together is drawn as for the year shown; the thickness each stem is drawn at; the stems whose thickness that year is not known; and the year."""
    year = chosen_year(s)
    diameters, unknown, _STATE["sources"] = thickness(s, _STATE["notes"], year)
    runs = {}
    for member_id, member in _living(s).items():
        try:
            points, radius, _ = stem_run(s, member, diameters[member_id], SAMPLING["mesh_station_spacing_m"])
        except (StructureError, KeyError, TypeError, ValueError):
            continue
        runs[member_id] = (tuple(round(c, 7) for p in points for c in p), radius, json.dumps(member, sort_keys=True, default=str))
    places = {bond_id: tuple(tuple(round(c, 7) for c in v) if isinstance(v, tuple) else round(v, 7) for v in place) for bond_id, place in bond_places(s, diameters).items()}
    return runs, places, diameters, unknown, year


def _draw_all(scene, s) -> None:
    _STATE["s"] = s
    runs, places, diameters, unknown, year = _stems_and_bonds(s)
    draw(scene, s, checks=False, cable_least_radius_m=LEAST_RADIUS_M, stems=diameters)
    _STATE["blocks"] = None
    _draw_neighbours(scene, s)
    for line in s.lines:
        timber = bpy.data.objects.get(f"TM_{line.id}")
        if timber is not None:
            timber.hide_select = True  # a click on a timber picks the curve it is swept along, which is what a hand moves
    _STATE["shape"] = {m.id: _shape(m.path.anchors) for m in s.lines}
    _STATE["pending"], _STATE["painted"] = {}, {}
    _STATE["cables"], _STATE["plants"] = _cable_runs(s), _plant_records(s)
    _STATE.update(stems=runs, bonds=places, diameters=diameters, unsized=unknown, year=year)


def _draw_line(scene, s, line, curve: bool) -> None:
    """Draw one line again: its timber, and its curve too unless the curve is the hand's own."""
    obj = bpy.data.objects.get(f"CL_{line.id}")
    curve = curve or obj is None
    put = False  # the curve put where the folder has the line, without being made anew
    if curve and obj is not None and obj.mode == "EDIT":
        put = _set_points(obj, line.path) or not _leave_edit(obj)  # someone else moved the line the hand is editing: the curve follows under the hand
    if curve and not put:
        bs.build_member(scene, line, SAMPLING, tags=line_tags(s, line.id), checks=False)
    else:
        stations = line.path.stations(SAMPLING["mesh_station_spacing_m"])
        bs._place(f"TM_{line.id}", bs._member_mesh(line, stations), bs._collection(scene, bs.MESH_COLLECTION[line.role]), {})
    bpy.data.objects[f"TM_{line.id}"].hide_select = True
    _STATE["painted"].pop(line.id, None)
    if curve:
        _STATE["shape"][line.id] = _shape(line.path.anchors)
        _STATE["pending"].pop(line.id, None)


def _draw_cable(scene, s, cable_id: str) -> None:
    """Draw one cable again, where the folder has it."""
    obj = draw_cable(scene, s, _cable(s, cable_id), LEAST_RADIUS_M)
    if obj is not None and obj.mode == "OBJECT":
        obj.hide_select = False
    _STATE["painted"].pop(cable_id, None)


def _sync_cables_and_plants(scene, s) -> tuple[list, list]:
    """Draw again the cables whose points or thickness have changed and the plants that changed, take away those gone, and give back both."""
    runs, plants = _cable_runs(s), _plant_records(s)
    cables = [cable_id for cable_id, run in runs.items() if _STATE["cables"].get(cable_id) != run or bpy.data.objects.get(f"CB_{cable_id}") is None]
    for cable_id in cables:
        _draw_cable(scene, s, cable_id)
    gone = [cable_id for cable_id in _STATE["cables"] if cable_id not in runs]
    if gone:
        bs._remove_stale({f"CB_{cable_id}" for cable_id in runs}, bower_kind="cable", bower_structure=s.name)
        for cable_id in gone:
            _STATE["painted"].pop(cable_id, None)
    changed = [plant_id for plant_id, record in plants.items() if _STATE["plants"].get(plant_id) != record or bpy.data.objects.get(f"PLT_{plant_id}") is None]
    homes = structure.home(s)
    for plant_id in changed:
        draw_plant(scene, s, plant_id, plants[plant_id][1], homes)
    left = [plant_id for plant_id in _STATE["plants"] if plant_id not in plants]
    if left:
        bs._remove_stale({f"PLT_{plant_id}" for plant_id in plants}, bower_kind="plant", bower_structure=s.name)
    _STATE["cables"], _STATE["plants"] = runs, plants
    return cables + gone, changed + left


def _sync_stems_and_bonds(scene, s) -> tuple[list, list]:
    """Draw again the stems and bonds whose place or thickness for the year shown has changed, take away those gone, and give back both."""
    runs, places, diameters, unknown, year = _stems_and_bonds(s)
    members, homes = _living(s), structure.home(s)
    stems = [member_id for member_id, run in runs.items() if _STATE["stems"].get(member_id) != run or bpy.data.objects.get(f"LM_{member_id}") is None]
    for member_id in stems:
        draw_stem(scene, s, members[member_id], diameters[member_id], homes)
        _STATE["painted"].pop(member_id, None)
    gone = [member_id for member_id in _STATE["stems"] if member_id not in runs]
    if gone:
        bs._remove_stale({f"LM_{member_id}" for member_id in runs}, bower_kind="stem", bower_structure=s.name)
        for member_id in gone:
            _STATE["painted"].pop(member_id, None)
    bonds_by_id = {b["id"]: b for b in s.bonds if isinstance(b, dict) and isinstance(b.get("id"), str)}
    bonds = [bond_id for bond_id, place in places.items() if _STATE["bonds"].get(bond_id) != place or bpy.data.objects.get(f"BD_{bond_id}") is None]
    for bond_id in bonds:
        draw_bond(scene, s, bonds_by_id[bond_id], places[bond_id], homes)
        _STATE["painted"].pop(bond_id, None)
    parted = [bond_id for bond_id in _STATE["bonds"] if bond_id not in places]
    if parted:
        bs._remove_stale({f"BD_{bond_id}" for bond_id in places}, bower_kind="bond", bower_structure=s.name)
        for bond_id in parted:
            _STATE["painted"].pop(bond_id, None)
    _STATE.update(stems=runs, bonds=places, diameters=diameters, unsized=unknown, year=year)
    return stems + gone, bonds + parted


def show_year(scene, phase_id: str) -> dict:
    """Show the stems at one phase: each drawn again at that year's thickness and everything painted for that year, without asking any check again. Gives back the stems and bonds drawn again."""
    scene.bower_table_year = phase_id
    try:
        said = N.read(_STATE["folder"])  # what the notes beside the folder say now, which may say more of the stems than when last gathered
        if said is not None and N.fresh(_STATE["folder"], said):
            _STATE["notes"] = said
    except (OSError, ValueError):
        pass
    stems, bonds = _sync_stems_and_bonds(scene, _STATE["s"])
    if _STATE["notes"] is not None:
        _paint(_STATE["notes"])
        _paint_places(_STATE["notes"])
    _ghosts(_STATE["s"])
    _build_overlay()
    if not bpy.app.background:
        _redraw()
    return {"stems": stems, "bonds": bonds, "year": _STATE["year"]}


def line_when(s, line_id: str) -> str:
    """When a line is there, in words (`s.line_phases`): "" where it is there always."""
    stay = (getattr(s, "line_phases", None) or {}).get(line_id) if s is not None else None
    if not stay:
        return ""
    years = structure.phase_years(s)
    start, until = stay.get("from"), stay.get("until")
    said = []
    if start is not None:
        said.append(f"put up at year {years.get(start, start)}")
    if until is not None:
        said.append(f"taken away at year {years.get(until, until)}")
    return " and ".join(said)


def absent(s, line_id: str, year: str | None = None) -> bool:
    """Whether a line is not there in the year shown (structure.present)."""
    year = _STATE["year"] if year is None else year
    if s is None or not year:
        return False
    try:
        return not structure.present(s, line_id, year)
    except (KeyError, TypeError):
        return False


def _ghosts(s) -> list:
    """Draw each line that is not there in the year shown as a faint ghost (its timber in wire), and every other as itself. Gives back the lines drawn as ghosts."""
    ghosts = []
    for line in (s.lines if s is not None else []):
        obj = bpy.data.objects.get(f"TM_{line.id}")
        if obj is None:
            continue
        ghost = absent(s, line.id)
        obj.display_type = "WIRE" if ghost else "TEXTURED"
        if ghost:
            ghosts.append(line.id)
    return ghosts


MARK = "TABLE_here"  # the one mark the table owns: a small ring where a note or an offered move is, while it is looked at
MARK_SIZE_M = 0.12


def note_place(thing: dict | None):
    """Where a note or an offered move is, as one point: its `at`, or the middle of its `from_to`; None where it says no place."""
    if not isinstance(thing, dict):
        return None
    at = thing.get("at")
    if isinstance(at, (list, tuple)) and len(at) == 3:
        return tuple(float(c) for c in at)
    span = thing.get("from_to")
    if isinstance(span, (list, tuple)) and len(span) == 2:
        return tuple((float(a) + float(b)) / 2.0 for a, b in zip(*span))
    return None


def mark_at(point, words: str = ""):
    """Put the table's mark at a point (a small ring seen from any side, drawn in front), or take it away where the point is None. Gives back the mark."""
    obj = bpy.data.objects.get(MARK)
    if point is None:
        if obj is not None:
            obj.hide_viewport = True
        return obj
    if obj is None:
        obj = bs._place(MARK, None, bs._collection(_scene(), "59_MARKS"), {"bower_kind": "table_mark"})
        obj.empty_display_type, obj.empty_display_size = "SPHERE", MARK_SIZE_M
        obj.show_in_front = obj.show_name = True
        obj.hide_select = True
    obj.hide_viewport = False
    obj.location = point
    obj["bower_words"] = words
    if not bpy.app.background:
        _redraw()
    return obj


def _point_text(point) -> str:
    return "" if point is None else ",".join(f"{c:.4f}" for c in point)


def _text_point(text: str):
    try:
        point = tuple(float(c) for c in text.split(","))
    except ValueError:
        return None
    return point if len(point) == 3 else None


def _move_feet(s) -> None:
    for foot in s.feet:
        marker = bpy.data.objects.get(f"FT_{foot['id']}") if isinstance(foot, dict) and "id" in foot else None
        if marker is not None and "at_m" in foot:
            marker.location = foot["at_m"]


def _said_material(word: str):
    name = f"BOWER_said_{word}"
    material = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    material.diffuse_color = SAID[word]
    return material


def _paint_along(obj, said: str, along) -> None:
    """Colour one mesh along its length: each face takes what is said at the step nearest it.

    `said` is one letter a step, start to end (an empty string: nothing is said, so its own
    colour throughout). `along(n)` gives n points equally spaced from its start to its end.
    """
    mesh = obj.data
    for word in ("costs", "no", "unknown")[len(mesh.materials) - 1 :]:
        mesh.materials.append(_said_material(word))
    count = len(mesh.polygons)
    if not said or set(said) == {"f"}:
        slots = np.zeros(count, dtype=np.int32)
    elif len(said) < 2:
        slots = np.full(count, SLOT[said], dtype=np.int32)
    else:
        steps = np.asarray(along(len(said)), dtype=np.float64)
        centres = np.empty(count * 3, dtype=np.float32)
        mesh.polygons.foreach_get("center", centres)
        nearest = ((centres.reshape(-1, 1, 3) - steps[None, :, :]) ** 2).sum(axis=2).argmin(axis=1)
        slots = np.array([SLOT[letter] for letter in said], dtype=np.int32)[nearest]
    mesh.polygons.foreach_set("material_index", slots)
    mesh.update()


def _along_line(line):
    length = line.path.length
    return lambda n: [line.path.station_at(length * j / (n - 1)).point for j in range(n)]


def _along_points(flat):
    """Points equally spaced along a run of points, by the length run along it."""
    points = np.asarray(flat, dtype=np.float64).reshape(-1, 3)
    run = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))])

    def along(n: int):
        at = np.linspace(0.0, run[-1], n)
        return np.stack([np.interp(at, run, points[:, k]) for k in range(3)], axis=1)

    return along


def _paint(found: dict) -> int:
    """Colour each timber, cable, stem and bond along its length with what is said of it there, for the year shown. Gives back how many were painted afresh."""
    done, paint = 0, shown_paint(found)
    things = [(line.id, f"TM_{line.id}", _along_line(line)) for line in _STATE["s"].lines]
    things += [(cable_id, f"CB_{cable_id}", _along_points(run[0])) for cable_id, run in _STATE["cables"].items()]
    things += [(member_id, f"LM_{member_id}", _along_points(run[0])) for member_id, run in _STATE["stems"].items()]
    things += [(bond_id, f"BD_{bond_id}", (lambda centre: lambda n: [centre] * n)(place[0])) for bond_id, place in _STATE["bonds"].items()]  # a bond is one place: what is said of it colours the whole band
    for thing_id, name, along in things:
        entry, obj = paint.get(thing_id), bpy.data.objects.get(name)
        said = entry["says"] if entry else ""
        if obj is None or _STATE["painted"].get(thing_id, None if said else "") == said:
            continue
        _paint_along(obj, "" if name.startswith("LM_") and not STEMS_PAINTED else said, along)  # a stem keeps its bark: what is said of it is the line laid over it
        _STATE["painted"][thing_id] = said
        done += 1
    return done


# --- places and neighbours -------------------------------------------------------------------

PLACE_CHECK = "place.clear"  # bower/places.py: is each place clear to its headroom
BLOCK_CHECK = B.CHECK  # bower/blocks.py: does anything pass through a neighbour


def blocks_of(s=None) -> list:
    """The neighbouring blocks of the folder open at the table."""
    s = _STATE["s"] if s is None else s
    return B.of(s, _STATE["folder"]) if s is not None else []


def _draw_neighbours(scene, s) -> list:
    """Draw the neighbouring blocks again where they have changed. Gives back their ids."""
    blocks = blocks_of(s)
    if blocks != _STATE.get("blocks") or any(bpy.data.objects.get(f"BLK_{b.get('id')}") is None for b in blocks):
        draw_blocks(scene, s, blocks, B.box)
        _STATE["blocks"] = blocks
        _STATE["block_notes"] = None
    return [b.get("id") for b in blocks]


def block_notes(found: dict | None) -> list:
    """What is said of the neighbours: the notes of the table's look where it ran the neighbours' check, else that check run here, once for each state of the folder."""
    told = [n for n in (found or {}).get("notes", []) if n.get("check") == BLOCK_CHECK]
    if told or not blocks_of():
        return told
    of = (found or {}).get("of")
    kept = _STATE.get("block_notes")
    if kept is None or kept[0] != of:
        try:
            kept = (of, B.check(_STATE["s"], _STATE["folder"])[1])
        except Exception as e:  # the neighbours' check is not the table's: what it cannot answer is said in words
            kept = (of, [N.note(BLOCK_CHECK, [], "unknown", f"The neighbours could not be looked at: {e}")])
        _STATE["block_notes"] = kept
    return kept[1]


def said_of(found: dict | None, thing_id: str, year: str | None = None) -> list:
    """What each check says of one place or block, for the year shown: [(check, worst word, [its notes' words])], the worst first. A note given for another year is left out."""
    year = chosen_year() if year is None else year
    notes = list((found or {}).get("notes", [])) + [n for n in block_notes(found) if n not in (found or {}).get("notes", [])]
    by = {}
    for note in notes:
        if thing_id not in note.get("about", []) or (note.get("phase") and year and note["phase"] != year):
            continue
        word, texts = by.get(note["check"], ("fine", []))
        by[note["check"]] = (N.worst([word, note["says"]]), texts + [note["text"]])
    order = {word: k for k, word in enumerate(N.PRESSING)} if hasattr(N, "PRESSING") else {"no": 0, "costs": 1, "unknown": 2, "fine": 3}
    return sorted(((check, word, texts) for check, (word, texts) in by.items()), key=lambda c: (order.get(c[1], 9), c[0]))


def place_word(found: dict | None, place_id: str, year: str | None = None) -> str | None:
    """What the places' own check says of a place, worst first, or nothing."""
    return next((word for check, word, _ in said_of(found, place_id, year) if check == PLACE_CHECK), None)


def _paint_places(found: dict | None) -> list:
    """Colour each place's wire box with what the places' check says of it: a quiet grey where it is clear or nothing is said, the colour of costs, no or unknown where it is not. Gives back the places painted a colour."""
    coloured = []
    for place in (_STATE["s"].places if _STATE["s"] is not None else []):
        obj = bpy.data.objects.get(f"PL_{place.get('id')}")
        if obj is None:
            continue
        word = place_word(found, place["id"])
        obj.color = SAID[word] if word in SAID else PLACE_WIRE
        if word in SAID:
            coloured.append(place["id"])
    return coloured


def _look_and_paint() -> dict:
    """Gather what every check has said of the folder as it stands, voices included where they have answered for it, without asking any voice; and paint it."""
    found = table.look(_STATE["folder"], ask=False)
    _STATE["notes"], _STATE["log"] = found, table.journal(_STATE["folder"])[-3:]
    if _STATE["s"] is not None:
        _sync_stems_and_bonds(_scene(), _STATE["s"])  # the notes may say a stem is a different thickness this year now
    _paint(found)
    _paint_places(found)
    heard = found.get("voices") or {}
    if heard and all(said.get("answered") for said in heard.values()) and found["of"] != _STATE["heard_of"]:
        _STATE["heard_of"] = found["of"]
        now = time.perf_counter()
        since = None if _STATE["changed_at"] is None else round(now - _STATE["changed_at"], 3)
        _STATE["took"] = (_STATE["took"] + [{"took": "answer", "voices": sorted(heard), "painted_at_s": now, "after_change_s": since, "voice_took_s": {v: said.get("took_s") for v, said in heard.items()}}])[-40:]
    _build_overlay()
    return found


# --- the lines over the cables --------------------------------------------------------------


def _line_colour(letter: str | None) -> tuple:
    if letter is None or letter == ".":
        return QUIET_LINE
    return FINE_LINE if letter == "f" else SAID[N.WORD[letter]]


def said_runs() -> list:
    """The lines laid over the cables, stems and bonds for the year shown, each (kind, id, its points as an n x 3 array, the colour of each of its n - 1 stretches).

    Every cable has one, quiet grey where nothing is said of it; a stem only where something is
    said of it (it is thick enough to be seen, and keeps its bark); a bond something is said of,
    a ring of its colour round where it is. The window draws them as lines of constant width on
    the screen (`_build_overlay`); a still picture as thin tubes (scripts/table_picture.py).
    """
    if _STATE["s"] is None:
        return []
    paint, out = shown_paint(_STATE["notes"]), []
    runs = [("cable", cable_id, flat, True) for cable_id, (flat, _) in _STATE["cables"].items()]
    runs += [("stem", member_id, run[0], False) for member_id, run in _STATE["stems"].items()]
    for kind, thing_id, flat, always in runs:
        points = np.asarray(flat, dtype=np.float64).reshape(-1, 3)
        said = (paint.get(thing_id) or {}).get("says", "")
        if (not said and not always) or len(points) < 2:
            continue
        count = len(points) - 1
        out.append((kind, thing_id, points, [_line_colour(said[round((k + 0.5) / count * (len(said) - 1))] if said else None) for k in range(count)]))
    for bond_id, (centre, axis, _, outer, _) in _STATE["bonds"].items():
        said = (paint.get(bond_id) or {}).get("says", "")
        if not said:
            continue
        shown = [N.WORD[letter] for letter in said if letter in N.WORD]
        if not shown:
            continue
        colour = _line_colour(N.LETTER[N.worst(shown)])
        a = Vector(axis).orthogonal().normalized()
        b = Vector(axis).cross(a).normalized()
        ring = np.asarray([tuple(Vector(centre) + (outer * 1.3) * (a * np.cos(2 * np.pi * k / 24) + b * np.sin(2 * np.pi * k / 24))) for k in range(25)])
        out.append(("bond", bond_id, ring, [colour] * 24))
    return out


def _build_overlay() -> None:
    """Lay a line along each cable, each stretch coloured with what is said of the cable there, ready to draw. Built when the drawing or the notes change, never at each frame."""
    if _OVERLAY["handle"] is None or _STATE["s"] is None:
        return
    positions, colours = [], []
    for _, _, points, stretch in said_runs():
        for k, colour in enumerate(stretch):
            positions += [tuple(float(c) for c in points[k]), tuple(float(c) for c in points[k + 1])]
            colours += [colour, colour]
    _OVERLAY["segments"] = len(positions) // 2
    _OVERLAY["batch"] = batch_for_shader(_OVERLAY["shader"], "LINES", {"pos": positions, "color": colours}) if positions else None


def _draw_overlay() -> None:
    batch, shader = _OVERLAY["batch"], _OVERLAY["shader"]
    if batch is None:
        return
    gpu.state.depth_test_set("NONE")  # drawn through the timber, so a cable behind a rib can still be followed
    gpu.state.blend_set("ALPHA")
    shader.bind()
    shader.uniform_float("viewportSize", gpu.state.viewport_get()[2:])
    shader.uniform_float("lineWidth", LINE_PX)
    batch.draw(shader)
    gpu.state.blend_set("NONE")


def _add_overlay() -> None:
    """Begin drawing the lines over the cables in every 3D view. Not without a window: there is nothing to draw on."""
    if bpy.app.background or _OVERLAY["handle"] is not None:
        return
    for name in LINE_SHADERS:
        try:
            _OVERLAY["shader"], _OVERLAY["shader_name"] = gpu.shader.from_builtin(name), name
            break
        except (ValueError, SystemError):
            continue
    if _OVERLAY["shader"] is None:
        return
    _OVERLAY["handle"] = bpy.types.SpaceView3D.draw_handler_add(_draw_overlay, (), "WINDOW", "POST_VIEW")


def _remove_overlay() -> None:
    if _OVERLAY["handle"] is not None:
        bpy.types.SpaceView3D.draw_handler_remove(_OVERLAY["handle"], "WINDOW")
    _OVERLAY.update(handle=None, batch=None, segments=0)


# --- voices ---------------------------------------------------------------------------------


def _ask_voices() -> None:
    """Start the voices that have not answered for the folder as it stands, without waiting for them.

    Not while some are still running: when they finish they are gathered and, where the folder
    has moved on meanwhile, asked again. Not twice for one state: a voice that failed for it
    says so as a note until the folder changes.
    """
    found = _STATE["notes"]
    if _STATE["running"] or not found:
        return
    silent = [voice_id for voice_id, said in (found.get("voices") or {}).items() if not said.get("answered")]
    if not silent or _STATE["asked_of"] == found["of"]:
        return
    try:
        running = voices.start(_STATE["folder"])
    except (StructureError, OSError, ValueError):  # caught while it was being written: asked again at the next change
        return
    _STATE["running"] = running
    _STATE["asked_of"] = next(iter(running.values()))["of"] if running else found["of"]


def _hear() -> list:
    """Gather the voices that have finished, without waiting for any; paint what they said; ask again where the folder has moved on. Gives back those gathered."""
    if not _STATE["running"]:
        return []
    done = voices.collect(_STATE["folder"], _STATE["running"], wait=False)
    if done:
        _changed(again=True)  # not a change: what was said of the last one
    return done


def _changed(again: bool = False) -> None:
    """After a change is drawn: the checks here answer and are painted now, and the voices are asked.

    Where the notes cannot be written this moment (another program writing them too), the
    look is made again at the next tick rather than lost.
    """
    if not again:
        _STATE["changed_at"] = time.perf_counter()
    try:
        _look_and_paint()
    except (OSError, ValueError) as error:
        _STATE["look_again"] = str(error)
        return
    _STATE["look_again"] = None
    _ask_voices()


# --- following ------------------------------------------------------------------------------


def _stamp(folder) -> tuple:
    """When the folder's two files were last written, and how long they are: cheap to ask, and enough to tell that nothing has changed."""
    return tuple((at.st_mtime_ns, at.st_size) for at in ((folder / name).stat() for name in (STRUCTURE_FILE, TIMBER_FILE)))


def _record_stamp(folder) -> tuple | None:
    """The same for the record beside the folder (record.jsonl), or nothing where there is none."""
    path = folder / N.RECORD_FILE
    if not path.exists():
        return None
    at = path.stat()
    return (at.st_mtime_ns, at.st_size)


def _sync(scene, hand: str | None = None) -> dict:
    """Draw again whatever the folder now holds differently from what is drawn, and give back the lines, cables and plants that changed.

    `hand` is a line whose curve the hand has just left: that curve is the hand's own and stays as it is.
    """
    stamp = _stamp(_STATE["folder"])  # both taken before the read, so a change that lands during it is seen at the next look
    state = N.state(_STATE["folder"])
    s, old = table.read(_STATE["folder"]), _STATE["s"]
    same = old is not None and [m.id for m in old.lines] == [m.id for m in s.lines] and _ids(old.feet) == _ids(s.feet) and all(getattr(old, kind) == getattr(s, kind) for kind in ("places", "beds", "views", "dressing"))
    if not same:
        _draw_all(scene, s)
        changed = {"lines": [m.id for m in s.lines], "cables": list(_STATE["cables"]), "plants": list(_STATE["plants"]), "stems": list(_STATE["stems"]), "bonds": list(_STATE["bonds"])}
    else:
        before = {m.id: m for m in old.lines}
        lines = [m.id for m in s.lines if _drawn(m) != _drawn(before[m.id])]
        for line in s.lines:
            if line.id in lines:
                _draw_line(scene, s, line, curve=line.id != hand)
        _move_feet(s)
        _STATE["s"] = s
        cables, plants = _sync_cables_and_plants(scene, s)
        stems, bonds = _sync_stems_and_bonds(scene, s)
        changed = {"lines": lines, "cables": cables, "plants": plants, "stems": stems, "bonds": bonds}
    _STATE["state"], _STATE["stamp"] = state, stamp
    _STATE["record_stamp"], _STATE["record_of"] = _record_stamp(_STATE["folder"]), N.record_state(_STATE["folder"])  # the look that follows a sync gathers what the record says as it now stands
    draw_sensors(scene, s)
    _draw_neighbours(scene, s)
    _ghosts(s)
    _build_overlay()
    return changed


def _put_back(scene) -> list:
    """Put back from the folder any cable or plant that has been moved or deleted in Blender, and say which."""
    said, s = [], _STATE["s"]
    for cable_id in _STATE["cables"]:
        obj = bpy.data.objects.get(f"CB_{cable_id}")
        if obj is None or (obj.mode == "OBJECT" and _off(obj, Matrix.Identity(4))):
            _draw_cable(scene, s, cable_id)
            said.append(f"{cable_id} was put back: a cable goes where its timber holds it, and is changed from the panel, not by moving it")
    for plant_id, (_, at) in _STATE["plants"].items():
        obj = bpy.data.objects.get(f"PLT_{plant_id}")
        if obj is None or _off(obj, Matrix.Translation(at)):
            draw_plant(scene, s, plant_id, at)
            said.append(f"{plant_id} was put back: a plant stands in its bed, and is changed from the panel, not by moving it")
    members = _living(s)
    for member_id in _STATE["stems"]:
        obj = bpy.data.objects.get(f"LM_{member_id}")
        if obj is None or (obj.mode == "OBJECT" and _off(obj, Matrix.Identity(4))):
            draw_stem(scene, s, members[member_id], _STATE["diameters"].get(member_id))
            _STATE["painted"].pop(member_id, None)
            said.append(f"{member_id} was put back: a stem lies along its timber, and is changed from the panel, not by moving it")
    bonds = {b["id"]: b for b in s.bonds if isinstance(b, dict) and isinstance(b.get("id"), str)}
    for bond_id, place in _STATE["bonds"].items():
        obj = bpy.data.objects.get(f"BD_{bond_id}")
        if obj is None or (obj.mode == "OBJECT" and _off(obj, Matrix.Identity(4))):
            draw_bond(scene, s, bonds[bond_id], place)
            _STATE["painted"].pop(bond_id, None)
            said.append(f"{bond_id} was put back: a bond is where its two stems meet, and is changed from the panel, not by moving it")
    return said


def _follow(scene, now: float) -> dict:
    folder = _STATE["folder"]
    began = time.perf_counter()
    if _STATE.get("look_again"):
        _changed(again=True)
    try:
        stamp = _stamp(folder)
        if stamp != _STATE["stamp"]:
            if N.state(folder) != _STATE["state"]:
                changed = _sync(scene)
                _changed()
                return {"took": "folder", **changed, "in_s": round(time.perf_counter() - began, 3)}
            _STATE["stamp"] = stamp  # written again with nothing in it changed
        record_stamp = _record_stamp(folder)
        if record_stamp != _STATE["record_stamp"]:
            _STATE["record_stamp"] = record_stamp
            record_of = N.record_state(folder)
            if record_of != _STATE["record_of"]:  # a new line in the record: what it says may change what is said, so the checks look again; nothing is drawn again until they do
                _STATE["record_of"] = record_of
                _changed()
                return {"took": "record", "in_s": round(time.perf_counter() - began, 3)}
    except (ValueError, OSError) as error:  # caught while it was being written: it is whole again at the next look
        return {"waiting": str(error)}
    moved, said = [], _put_back(scene)
    for line in _STATE["s"].lines:
        obj = bpy.data.objects.get(f"CL_{line.id}")
        if obj is None:
            _draw_line(scene, _STATE["s"], line, curve=True)
            said.append(f"{line.id} was put back: a line is removed with Remove this line in the panel, not by deleting its curve")
            continue
        anchors = _anchors(obj)
        if anchors is None:
            continue
        shape = _shape(anchors)
        if not _differs(shape, _STATE["shape"][line.id]):
            _STATE["pending"].pop(line.id, None)
            continue
        seen = _STATE["pending"].get(line.id)
        if seen is None or _differs(shape, seen[0]):
            _STATE["pending"][line.id] = (shape, now)  # still on the move
        elif now - seen[1] >= STILL_S:
            moved.append((line.id, anchors, shape))
    if not moved:
        if said:
            _STATE["said"] = "; ".join(said)
            _paint(_STATE["notes"])
            return {"took": "nothing", "lines": [], "refused": said}
        return {}
    changed = {"lines": [], "cables": [], "plants": [], "stems": [], "bonds": []}
    for line_id, anchors, shape in moved:
        _STATE["pending"].pop(line_id, None)
        try:
            table.move(folder, line_id, anchors, by="hand")
        except (ValueError, ZeroDivisionError) as error:  # a curve the line cannot take: say why, and put the curve back where the folder has it
            said.append(f"{line_id} was put back: {error}")
            _draw_line(scene, _STATE["s"], next(m for m in _STATE["s"].lines if m.id == line_id), curve=True)
            continue
        for key, ids in _sync(scene, hand=line_id).items():
            changed[key] += [i for i in ids if i not in changed[key]]
        _STATE["shape"][line_id] = shape
    _STATE["said"] = "; ".join(said)
    _changed()
    return {"took": "hand", **changed, "refused": said, "in_s": round(time.perf_counter() - began, 3)}


def _note_the_pick() -> None:
    """Keep the line whose curve is picked as the last line picked; and make a copy of a line's curve made by hand (Shift D) a plain curve of the hand's, which the table does not follow until it is made a line."""
    layer = getattr(bpy.context, "view_layer", None)
    obj = layer.objects.active if layer is not None else None
    if obj is None or _STATE["s"] is None or obj.get("bower_kind") != "centreline" or obj.get("bower_structure") != _STATE["s"].name:
        return
    if object_of(obj.get("bower_id", "")) is obj:
        _STATE["last_line"] = obj["bower_id"]
    elif obj.type == "CURVE":
        for key in [k for k in obj.keys() if k.startswith("bower_")]:
            del obj[key]


def hand_curve(obj) -> bool:
    """Whether an object is a curve drawn by hand that the table does not know: one Bezier spline of two points or more, not drawn by this table."""
    return obj is not None and _spline(obj) is not None and not (obj.get("bower_generated") and object_of(obj.get("bower_id", "")) is obj)


def follow(scene, now: float | None = None) -> dict:
    """One look at the folder, at the hand and at the voices. Gives back what was taken, if anything was. Never waits for a voice."""
    if _STATE["folder"] is None:
        return {}
    began = time.perf_counter()
    try:
        _note_the_pick()
        out = _follow(scene, time.monotonic() if now is None else now)
        heard = _hear()
        if heard:
            out = {**out, "heard": heard} if out.get("took") else {"took": "voice", "heard": heard, "in_s": round(time.perf_counter() - began, 3)}
    finally:
        _STATE["longest_s"] = max(_STATE["longest_s"], time.perf_counter() - began)
    return out


def _scene():
    return bpy.data.scenes.get(_STATE["scene"]) or bpy.context.scene


def _redraw() -> None:
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == "VIEW_3D":
                area.tag_redraw()


def tick():
    """The table's heartbeat. An error is said in the panel and the table keeps going."""
    if _STATE["folder"] is None:
        return None
    if not _STATE["busy"]:
        _STATE["busy"] = True
        try:
            took = follow(_scene())
            if took.get("took"):
                _STATE["took"] = (_STATE["took"] + [took])[-40:]
                _redraw()
        except Exception as error:  # noqa: BLE001
            traceback.print_exc()
            _STATE["said"] = f"{type(error).__name__}: {error}"
        finally:
            _STATE["busy"] = False
    return EVERY_S


def _stop_voices() -> None:
    for job in _STATE["running"].values():
        if job.get("process") is not None and job["process"].poll() is None:
            job["process"].kill()
    _STATE["running"] = {}


def open_table(scene, folder, ask: bool = True) -> dict:
    """Draw a working copy and begin following it. Gives back what the checks here say of it; the voices are asked and answer later.

    With `ask` false the voices are not asked: what they last said of the folder as it stands
    is painted, and they are said not to have answered where they have not (a still picture).
    """
    _stop_voices()
    _STATE.update(folder=Path(folder).resolve(), scene=scene.name, s=None, state="", stamp=None, notes=None, log=[], said="", took=[], cables={}, plants={}, stems={}, bonds={}, year="", diameters={}, unsized=[], sources={}, note_shown="", record_stamp=None, record_of=None, asked_of="", heard_of="", changed_at=time.perf_counter(), longest_s=0.0, look_again=None, last_line="", refused_remove=None)
    _add_overlay()
    _sync(scene)
    found = _look_and_paint()
    if ask:
        _ask_voices()
    if not bpy.app.background and not bpy.app.timers.is_registered(tick):
        bpy.app.timers.register(tick, first_interval=EVERY_S, persistent=True)
    return found


def _extent(points) -> tuple:
    """The middle of some points and how far the furthest of them reaches from it."""
    points = [tuple(p) for p in points]
    low, high = (tuple(f(p[k] for p in points) for k in range(3)) for f in (min, max))
    middle = tuple((a + b) / 2 for a, b in zip(low, high))
    return middle, max(0.5, max(sum((c - m) ** 2 for c, m in zip(p, middle)) ** 0.5 for p in points))


def look_at_points(points, distance: float = 2.6) -> None:
    """Turn every 3D view to these points, at `distance` times how far they reach. The way the view faces is left as it is."""
    middle, reach = _extent(points)
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == "VIEW_3D":
                view = area.spaces.active.region_3d
                view.view_location, view.view_distance = middle, distance * reach
                if view.view_perspective == "CAMERA":
                    view.view_perspective = "PERSP"
                area.tag_redraw()


def look_at(lines) -> None:
    """Turn every 3D view to these lines, at a distance that takes them all in."""
    look_at_points([a.co for line in lines for a in line.path.anchors])


def points_of(thing_id: str) -> list:
    """Where a line, cable or plant is drawn, as points, for turning the view to it."""
    s = _STATE["s"]
    line = next((m for m in s.lines if m.id == thing_id), None)
    if line is not None:
        return [a.co for a in line.path.anchors]
    if thing_id in _STATE["cables"]:
        return [tuple(p) for p in np.asarray(_STATE["cables"][thing_id][0]).reshape(-1, 3)]
    if thing_id in _STATE["plants"]:
        return [_STATE["plants"][thing_id][1]]
    if thing_id in _STATE["stems"]:
        return [tuple(p) for p in np.asarray(_STATE["stems"][thing_id][0]).reshape(-1, 3)]
    if thing_id in _STATE["bonds"]:
        return [_STATE["bonds"][thing_id][0]]
    return []


def object_of(thing_id: str):
    """The object this table drew for a line (its curve), cable, plant, stem or bond, or nothing."""
    s = _STATE["s"]
    names = {"CL": {m.id for m in s.lines}, "CB": _STATE["cables"], "PLT": _STATE["plants"], "LM": _STATE["stems"], "BD": _STATE["bonds"]}
    prefix = next((p for p, ids in names.items() if thing_id in ids), None)
    return bpy.data.objects.get(f"{prefix}_{thing_id}") if prefix else None


def set_up_views() -> None:
    """Show flat colours and the sidebar's Table tab in every 3D view, with the structure filling the view and its cameras out of the way."""
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type != "VIEW_3D":
                continue
            space = area.spaces.active
            space.shading.type, space.shading.light, space.shading.color_type = "SOLID", "STUDIO", "MATERIAL"
            space.shading.wireframe_color_type = "OBJECT"  # a place's wire box shows what is said of it in its own colour
            space.show_object_viewport_camera = False  # in this view only: the cameras are still there for rendering the structure's views
            space.show_region_ui = True
    show_table_tab()
    if _STATE["s"] is not None and _STATE["s"].lines:
        look_at(_STATE["s"].lines)


def show_table_tab() -> list:
    """Open the sidebar of every 3D view on its Table tab, and give back the tab each sidebar is on.

    A sidebar only just opened has not drawn its tabs yet and keeps the first one: call this
    again a moment later (a timer tick) to be sure, before anything is pictured.
    """
    on = []
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type != "VIEW_3D":
                continue
            area.spaces.active.show_region_ui = True
            for region in area.regions:
                if region.type == "UI":
                    try:
                        region.active_panel_category = "Table"
                    except (AttributeError, TypeError, ValueError):  # a Blender that does not let a script choose the tab, or a sidebar not drawn yet
                        pass
                    on.append(getattr(region, "active_panel_category", ""))
                    region.tag_redraw()
            area.tag_redraw()
    return on


# --- the panel ------------------------------------------------------------------------------


def note_key(note: dict) -> str:
    """A short name for one note, the same each time it is said: its check, what it is about and its words."""
    import hashlib

    return hashlib.sha1(json.dumps([note.get("check"), note.get("about"), note.get("text")]).encode("utf-8")).hexdigest()[:12]


def evidence(note: dict) -> list:
    """What a note rests on (`more`), sentence by sentence, where it is the chosen one; nothing where it is not, or says no more."""
    more = note.get("more")
    if note_key(note) != _STATE["note_shown"] or not isinstance(more, list):
        return []
    return [str(sentence) for sentence in more if str(sentence).strip()]


def shown_notes(found: dict) -> list:
    """The notes the panel lists for the year shown: those said of no one year, and those said of it."""
    return [note for note in found.get("notes", []) if note.get("phase") in (None, _STATE["year"])]


def _fits(context, taken_px: int = 0) -> int:
    """About how many letters fit across the sidebar as it is now, less what icons and edges take."""
    scale = context.preferences.system.ui_scale
    return max(16, int((context.region.width / scale - 44 - taken_px) / 6.1))


def _lines(text: str, width: int = 46) -> list:
    out, line = [], ""
    for word in text.split():
        if line and len(line) + 1 + len(word) > width:
            out.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    return out + ([line] if line else [])


def _tally(check: dict) -> str:
    """How many things a check found fine, costly, impossible or could not say, from whichever tally it gives."""
    tallies = [key for key, counts in check.items() if isinstance(counts, dict) and counts and set(counts) <= set(N.SAYS) and all(isinstance(n, int) for n in counts.values())]  # lines, plants, stems, bonds, or whatever a check counts in the four words
    if tallies:
        said = [", ".join(f"{count} {word}" for word, count in check[key].items() if count) for key in tallies]
        return "; ".join(f"{key}: {words or 'nothing to say'}" for key, words in zip(tallies, said)) if len(tallies) > 1 else (said[0] or "nothing to say")
    if isinstance(check.get("faults"), int):
        return "nothing wrong" if not check["faults"] else f"{check['faults']} wrong"
    return "has not answered" if check.get("answered") is False else ""


def _picked(context, *kinds):
    """The active object where this table drew it and it is one of these kinds (centreline, cable, plant), and the id of what it shows."""
    obj = context.view_layer.objects.active if context.view_layer else None
    if _STATE["folder"] is None or _STATE["s"] is None or obj is None or not obj.get("bower_generated") or obj.get("bower_kind") not in kinds:
        return None
    if obj.get("bower_structure") != _STATE["s"].name or not isinstance(obj.get("bower_id"), str):
        return None
    if obj.get("bower_kind") in ("centreline", "cable", "plant", "stem", "bond") and object_of(obj["bower_id"]) is not obj:
        return None  # a copy made by hand of something the table drew: not it
    return obj.get("bower_id")


def _made_here(op, context, move) -> set:
    """Carry out one of the table's own moves for the hand, draw what changed and look again; or say, as a warning, why it was refused."""
    try:
        changed = move()
    except (table.TableError, ValueError) as error:
        op.report({"WARNING"}, str(error))
        _STATE["said"] = f"Refused: {error}"
        return {"CANCELLED"}
    _STATE["said"], _STATE["refused_remove"] = "", None
    _sync(context.scene)
    _changed()
    _redraw()
    op.report({"INFO"}, "changed: " + ", ".join(changed))
    return {"FINISHED"}


class BOWER_OT_table_show(Operator):
    """Pick the lines, cables, plants, stems and bonds a note is about, turn the view to them, and list what the note rests on under it"""

    bl_idname, bl_label = "bower.table_show", "Show"
    about: StringProperty()
    note: StringProperty()  # which note was chosen (`note_key`), so its evidence is listed under it

    def execute(self, context):
        _STATE["note_shown"] = self.note
        chosen = next((n for n in (_STATE["notes"] or {}).get("notes", []) if note_key(n) == self.note), None) if self.note else None
        place = note_place(chosen)
        mark_at(place, (chosen or {}).get("text", ""))
        if context.object is not None and context.object.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")
        for obj in context.view_layer.objects:
            if obj is not None:
                obj.select_set(False)
        picked, points = [], []
        for thing_id in self.about.split(","):
            obj = object_of(thing_id)
            if obj is not None:
                picked.append(obj)
                points += points_of(thing_id)
        for obj in picked:
            obj.select_set(True)
        if picked:
            context.view_layer.objects.active = picked[0]
        if place is not None:
            look_at_points([place], distance=2.0)  # the place the note is about, rather than the whole of what it is about
        elif picked:
            look_at_points(points)
        return {"FINISHED"}


class BOWER_OT_table_back(Operator):
    """Take the last change at this table back, whoever made it"""

    bl_idname, bl_label = "bower.table_back", "Take the last change back"

    def execute(self, context):
        try:
            table.back(_STATE["folder"], by="hand")
        except ValueError as error:
            self.report({"WARNING"}, str(error))
            return {"CANCELLED"}
        return {"FINISHED"}  # the table sees the folder change at its next look, like anyone else's change


class BOWER_OT_table_look(Operator):
    """Gather what the checks say again now, and ask the voices again"""

    bl_idname, bl_label = "bower.table_look", "Look again"

    def execute(self, context):
        _STATE["painted"], _STATE["said"], _STATE["asked_of"] = {}, "", ""
        _look_and_paint()
        _ask_voices()
        return {"FINISHED"}


def _took_words(result) -> list:
    return [str(x) for x in (result if isinstance(result, (list, tuple)) else [result])]


def _mark_later(point, words: str = "") -> None:
    """Put the mark at a point at the next moment Blender lets a script change the scene (not while a tooltip is being drawn)."""
    def put():
        mark_at(point, words)
        return None
    if not bpy.app.timers.is_registered(put):
        bpy.app.timers.register(put, first_interval=0.0)


class BOWER_OT_table_take(Operator):
    """Make the move this note offers, as it offers it. Refused, in words, where the folder has moved on since the look"""

    bl_idname, bl_label = "bower.table_take", "Take this move"
    n: IntProperty(name="Move", description="The number the notes give the move (notes.json offers)")
    at: StringProperty(name="At", description="Where the move is, x,y,z, to mark it while the pointer is over the button")
    words: StringProperty()

    @classmethod
    def description(cls, context, properties):
        point = _text_point(properties.at)
        if point is not None:
            _mark_later(point, f"move {properties.n}")
        return f"Take move {properties.n}: {properties.words}" if properties.words else f"Take move {properties.n}"

    @classmethod
    def poll(cls, context):
        return _STATE["folder"] is not None

    def execute(self, context):
        return _made_here(self, context, lambda: _took_words(table.take(_STATE["folder"], self.n, by="hand")))


class BOWER_OT_table_look_there(Operator):
    """Mark the place and turn the view to it"""

    bl_idname, bl_label = "bower.table_look_there", "Look at it"
    at: StringProperty()
    words: StringProperty()

    def execute(self, context):
        point = _text_point(self.at)
        if point is None:
            return {"CANCELLED"}
        mark_at(point, self.words)
        look_at_points([point], distance=2.0)
        return {"FINISHED"}


class BOWER_OT_table_paint_by(Operator):
    """Paint the timbers, cables and stems by this: what needs you (no and unknown only), everything, nothing, or one question"""

    bl_idname, bl_label = "bower.table_paint_by", "Paint by"
    mode: StringProperty()

    def execute(self, context):
        paint_by(context.scene, self.mode or "needs")
        return {"FINISHED"}


_FACE_ITEMS: list = []  # kept here: Blender does not keep the words of a list of choices made as it is drawn
FACE_KEYS = (("towards", "towards the middle"), ("away", "away from the middle"), ("up", "up"), ("down", "down"))  # the words a face is offered by, each with the word structure.faces names it by


def face_choices(s, line_id: str | None) -> list:
    """The faces of a line offered by word, each (the word the moves take, what the panel says, the face it names); then the four faces by name."""
    out = []
    if s is not None and line_id in {m.id for m in s.lines}:
        try:
            told = structure.faces(s, line_id)
        except (StructureError, KeyError, ValueError, ZeroDivisionError):
            told = {}
        module = structure.home(s).get(line_id, {}).get("id")
        for key, word in FACE_KEYS:
            face = told.get(word)
            if face:
                out.append((key, (f"towards the middle of {module}" if key == "towards" and module else word) + f" ({face})", face))
    return out + [(face, face, face) for face in structure.SIDES]


def _face_items(self, context):
    line_id = _picked(context, "centreline") if context is not None else None
    _FACE_ITEMS[:] = [(key, words, f"The face that looks {words}" if key != face else f"The {face} face") for key, words, face in face_choices(_STATE["s"], line_id)]
    return _FACE_ITEMS


class BOWER_OT_table_string(Operator):
    """String a cable along the picked line, and the same cable along each of its copies"""

    bl_idname, bl_label = "bower.table_string", "String a cable along this line"
    side: EnumProperty(name="Face", description="Which face of the line's section the cable stands off, by the way it looks, with its name beside it", items=_face_items)
    off_m: FloatProperty(name="Off (m)", description="How far the cable's centre stands off that face", default=table.CABLE_DEFAULTS["off_m"], min=0.0, soft_max=0.5, precision=3, step=0.5)
    diameter_mm: FloatProperty(name="Diameter (mm)", description="How thick the cable is", default=table.CABLE_DEFAULTS["diameter_mm"], min=0.0, soft_max=30.0, precision=1)

    @classmethod
    def poll(cls, context):
        return _picked(context, "centreline") is not None

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        line_id = _picked(context, "centreline")
        given = {"side": self.side or table.CABLE_DEFAULTS["side"], "off_m": round(self.off_m, 6), "diameter_mm": round(self.diameter_mm, 4)}
        fields = {key: value for key, value in given.items() if value != table.CABLE_DEFAULTS[key]}  # what was left as the table's default stays a guess in the cable's standing
        return _made_here(self, context, lambda: table.string(_STATE["folder"], line_id, by="hand", **fields))


class BOWER_OT_table_unstring(Operator):
    """Take the picked cable away, and its copies. A plant climbing it is left, and the notes say so"""

    bl_idname, bl_label = "bower.table_unstring", "Remove this cable"

    @classmethod
    def poll(cls, context):
        return _picked(context, "cable") is not None

    def execute(self, context):
        cable_id = _picked(context, "cable")
        return _made_here(self, context, lambda: table.unstring(_STATE["folder"], cable_id, by="hand"))


def _bed_for(s, thing_id: str) -> str | None:
    """The bed a plant to climb a thing is planted in: the bed of that thing's module, or where its module has none, the nearest bed to the thing's middle."""
    homes = structure.home(s)
    module = homes.get(thing_id, {}).get("id")
    beds = [bed for bed in s.beds if isinstance(bed, dict) and "id" in bed]
    own = [bed for bed in beds if module is not None and homes.get(bed["id"], {}).get("id") == module]
    if own:
        return own[0]["id"]
    points = points_of(thing_id)
    if not beds or not points:
        return None
    middle = np.mean(np.asarray(points, dtype=np.float64), axis=0)
    return min(beds, key=lambda bed: float(np.linalg.norm(np.asarray(bed["at_m"], dtype=np.float64) - middle)))["id"]


def plant_here(folder, s, thing_id: str, taxon: str, by: str = "hand") -> list:
    """Plant a taxon to climb a cable or a line: in the bed of its module (or the nearest bed), with the first free id <module>.p<n>."""
    taxon = taxon.strip()
    if not taxon:
        raise table.TableError("say what to plant: the plant library's id for it, such as wisteria-sinensis")
    bed = _bed_for(s, thing_id)
    if bed is None:
        raise table.TableError(f"there is no bed in {s.name} to plant in")
    module = structure.home(s).get(thing_id, {}).get("id") or structure.home(s).get(bed, {}).get("id") or "plant"
    known = structure.things(s)
    plant_id = next(f"{module}.p{n}" for n in range(1, 10_000) if f"{module}.p{n}" not in known)
    return table.plant(folder, plant_id, taxon, bed, [thing_id], by=by)


class BOWER_OT_table_plant(Operator):
    """Plant something to climb the picked cable or line, in the bed of its module"""

    bl_idname, bl_label = "bower.table_plant", "Plant something to climb this"
    taxon: StringProperty(name="Taxon", description="The plant library's id for it, such as wisteria-sinensis. Nothing here checks it: the plants' voice says what it knows of it")

    @classmethod
    def poll(cls, context):
        return _picked(context, "cable", "centreline") is not None

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        thing_id = _picked(context, "cable", "centreline")
        return _made_here(self, context, lambda: plant_here(_STATE["folder"], table.read(_STATE["folder"]), thing_id, self.taxon, by="hand"))


class BOWER_OT_table_unplant(Operator):
    """Take the picked plant away"""

    bl_idname, bl_label = "bower.table_unplant", "Remove this plant"

    @classmethod
    def poll(cls, context):
        return _picked(context, "plant") is not None

    def execute(self, context):
        plant_id = _picked(context, "plant")
        return _made_here(self, context, lambda: table.unplant(_STATE["folder"], plant_id, by="hand"))


# --- lines drawn and removed by hand --------------------------------------------------------


def curve_anchors(obj) -> list:
    """A curve drawn by hand, as the anchors `table.draw` takes: each [point, left handle, right handle] in metres where the structure stands, to a hundredth of a millimetre."""
    return [[list(a.co), list(a.handle_left), list(a.handle_right)] for a in _anchors(obj)]


def new_line_id(s, like: str) -> str:
    """A name for a line drawn by hand like another: <that line>.h<n>, the first free."""
    known = structure.things(s)
    return next(f"{like}.h{n}" for n in range(1, 10_000) if f"{like}.h{n}" not in known)


def make_line(folder, obj, like: str, line_id: str | None = None, copies: bool = True, by: str = "hand") -> list:
    """Make a curve drawn by hand a line like `like` (`table.draw`): its section, word and role, and its section faced as that line's. Where `like` is in a module and `copies` holds, it is drawn in that module and copied into every module of the same type. Gives back what was made; the curve is the hand's and is left for the caller to take away."""
    s = table.read(folder)
    lines = {m.id: m for m in s.lines}
    if like not in lines:
        raise table.TableError(f"pick a line's curve first: a curve drawn by hand is made a line like the line last picked, and {like or 'none'} is not a line of {s.name}")
    module = lines[like].parent if copies else None
    return table.draw(folder, line_id or new_line_id(s, like), like, curve_anchors(obj), module=module, by=by)


class BOWER_OT_table_make_line(Operator):
    """Make the picked curve, drawn or copied by hand, a line of the structure like the line last picked: its section, word and role, and its section faced as that line's"""

    bl_idname, bl_label = "bower.table_make_line", "Make this curve a line"
    like: StringProperty(name="Like", description="The line it is made like: the line last picked where empty")
    line_id: StringProperty(name="Name", description="The new line's name: <like>.h<n> where empty")
    copies: bpy.props.BoolProperty(name="Copy it into the other modules", description="Where the line it is like is in a module, draw it in that module and copy it into every module of the same type, so copies stay copies", default=True)

    @classmethod
    def poll(cls, context):
        obj = context.view_layer.objects.active if context.view_layer else None
        return _STATE["folder"] is not None and _STATE["s"] is not None and hand_curve(obj)

    def execute(self, context):
        obj = context.view_layer.objects.active
        like = self.like.strip() or _STATE["last_line"]
        if obj.mode != "OBJECT":
            _leave_edit(obj)
        result = _made_here(self, context, lambda: make_line(_STATE["folder"], obj, like, self.line_id.strip() or None, self.copies))
        if result == {"FINISHED"}:
            data = obj.data
            bpy.data.objects.remove(obj, do_unlink=True)  # the hand's curve is now the line's own curve, drawn by the table
            if data is not None and data.users == 0:
                bpy.data.curves.remove(data)
            made = next((e.get("line") for e in reversed(table.journal(_STATE["folder"])) if e.get("did") == "draw"), None)
            curve = object_of(made) if made else None
            if curve is not None:
                for other in context.view_layer.objects:
                    other.select_set(False)
                curve.select_set(True)
                context.view_layer.objects.active = curve
        return result


class BOWER_OT_table_remove_line(Operator):
    """Take the picked line away. Refused, naming them, while anything hangs on it, unless taken with everything on it"""

    bl_idname, bl_label = "bower.table_remove_line", "Remove this line"
    take_with: bpy.props.BoolProperty(name="With everything on it", description="Take with it the cables, stems, bonds and stated joints on it and its copies in other modules; plants that climbed only it go too", default=False)

    @classmethod
    def poll(cls, context):
        return _picked(context, "centreline") is not None

    def execute(self, context):
        line_id = _picked(context, "centreline")
        obj = object_of(line_id)
        if obj is not None and obj.mode != "OBJECT":
            _leave_edit(obj)
        try:
            changed = table.remove(_STATE["folder"], line_id, take_with=self.take_with, by="hand")
        except (table.TableError, ValueError) as error:
            self.report({"WARNING"}, str(error))
            _STATE["refused_remove"] = {"line": line_id, "words": str(error)}
            return {"CANCELLED"}
        _STATE["said"], _STATE["refused_remove"] = "", None
        if _STATE["last_line"] == line_id:
            _STATE["last_line"] = ""
        _sync(context.scene)
        _changed()
        _redraw()
        self.report({"INFO"}, "removed: " + ", ".join(changed))
        return {"FINISHED"}


# --- trees trained along the timber ---------------------------------------------------------


def _free(base: str, taken) -> str:
    return base if base not in taken else next(f"{base}.{n}" for n in range(2, 10_000) if f"{base}.{n}" not in taken)


def _made_by_this_table(obj, kind: str) -> bool:
    return obj is not None and bool(obj.get("bower_generated")) and obj.get("bower_kind") == kind and _STATE["s"] is not None and obj.get("bower_structure") == _STATE["s"].name and isinstance(obj.get("bower_id"), str)


def _picked_stems(context) -> list:
    """The stems this table drew that are selected, the active one first."""
    if _STATE["folder"] is None or _STATE["s"] is None or context.view_layer is None:
        return []
    active = context.view_layer.objects.active
    chosen = [obj for obj in context.view_layer.objects if obj.select_get() and _made_by_this_table(obj, "stem")]
    chosen.sort(key=lambda obj: obj != active)
    return [obj["bower_id"] for obj in chosen]


def closest_ats(s, first: str, second: str, coarse_m: float = 0.01) -> tuple[float, float, float]:
    """Where two stems come closest, at the thickness they go in: how far along each, measured along what it follows from where it starts, and how far apart their centres are there."""
    members = _living(s)
    a, b = members[first], members[second]
    runs = [structure.stem_points(s, m, spacing=coarse_m) for m in (a, b)]
    pa, pb = (np.asarray([p for _, p, _ in run], dtype=np.float64) for run in runs)
    i, j = np.unravel_index(((pa[:, None, :] - pb[None, :, :]) ** 2).sum(axis=2).argmin(), (len(pa), len(pb)))
    at, ends = [runs[0][i][0], runs[1][j][0]], [runs[0][-1][0], runs[1][-1][0]]
    places = [_stem_at(s, m) for m in (a, b)]
    sizes = [structure.stock_diameter_mm(s, m) or 0.0 for m in (a, b)]

    def apart(at_a: float, at_b: float) -> float:
        return float(np.linalg.norm(np.subtract(places[0](at_a, sizes[0])[0], places[1](at_b, sizes[1])[0])))

    step = coarse_m
    for _ in range(4):  # narrowed on each in turn, ten times finer each round
        for k in (0, 1):
            tries = np.clip(np.linspace(at[k] - step, at[k] + step, 21), 0.0, ends[k])
            at[k] = float(min(tries, key=lambda t: apart(*((t, at[1]) if k == 0 else (at[0], t)))))
        step /= 10.0
    return round(at[0], 4), round(at[1], 4), apart(*at)


_PHASE_ITEMS: list = []  # kept here: Blender does not keep the words of a list of choices made as it is drawn


def _phase_items(self, context):
    _PHASE_ITEMS[:] = [(p["id"], f"{p.get('name', p['id'])} ({p.get('year')})", f"By {p.get('name', p['id'])}, year {p.get('year')}") for p in _phases(_STATE["s"])] or [("NONE", "no years yet", "The structure has no years: add one first")]
    return _PHASE_ITEMS


class BOWER_OT_table_train(Operator):
    """Plant a tree in a bed and train it along the picked line as a stem"""

    bl_idname, bl_label = "bower.table_train", "Train a tree along this line"
    taxon: StringProperty(name="Taxon", description="The plant library's id for it, such as salix-alba. Nothing here checks it")
    bed: StringProperty(name="Bed", description="The bed it is planted in: filled in with the bed of the line's module, or the nearest")
    side: EnumProperty(name="Face", description="Which face of the timber the stem lies on, by the way it looks, with its name beside it", items=_face_items)
    gap_m: FloatProperty(name="Gap (m)", description="The clear gap between the face and the bark the day it goes in. As the stem thickens its bark stays there and its centre moves out", default=0.0, min=0.0, soft_max=0.2, precision=3, step=0.5)
    stock_diameter_mm: FloatProperty(name="Stock thickness (mm)", description="How thick the stem is when it goes in: a buying decision. Nought for not said", default=0.0, min=0.0, soft_max=150.0, precision=1)
    stock_length_m: FloatProperty(name="Stock length (m)", description="How long the stock is when it goes in. Nought for not said", default=0.0, min=0.0, soft_max=8.0, precision=2)
    stock_age_years: IntProperty(name="Stock age (years)", description="How old the stock is when it goes in. Nought for not said", default=0, min=0, soft_max=20)
    counts_mm: FloatProperty(name="Counts at (mm)", description="How thick it must be before it counts as structure. Nought for not said", default=0.0, min=0.0, soft_max=300.0, precision=1)
    counts_by: EnumProperty(name="By", description="By which year it must be that thick", items=_phase_items)

    @classmethod
    def poll(cls, context):
        return _picked(context, "centreline") is not None

    def invoke(self, context, event):
        self.bed = _bed_for(_STATE["s"], _picked(context, "centreline")) or ""
        return context.window_manager.invoke_props_dialog(self, width=360)

    def execute(self, context):
        return _made_here(self, context, lambda: train_here(_STATE["folder"], _picked(context, "centreline"), self.taxon, self.bed, side=self.side, gap_m=round(self.gap_m, 6), stock={"diameter_mm": self.stock_diameter_mm or None, "length_m": self.stock_length_m or None, "age_years": self.stock_age_years or None}, counts=(self.counts_mm, self.counts_by) if self.counts_mm and self.counts_by != "NONE" else None))


def train_here(folder, line_id: str, taxon: str, bed: str, side: str = "depth+", gap_m: float = 0.0, stock: dict | None = None, counts=None, by: str = "hand") -> list:
    """Plant a tree in a bed and train it along a line: the moves plant and train, with the first free ids (<module>.p<n> for the plant, LM.<line> for the stem). Where the stem is refused the planting is taken back."""
    taxon, bed = taxon.strip(), bed.strip()
    if not taxon:
        raise table.TableError("say what to plant: the plant library's id for it, such as salix-alba")
    s = table.read(folder)
    known = structure.things(s)
    module = structure.home(s).get(line_id, {}).get("id") or structure.home(s).get(bed, {}).get("id") or "plant"
    plant_id = next(f"{module}.p{n}" for n in range(1, 10_000) if f"{module}.p{n}" not in known)
    member_id = _free(f"LM.{line_id}", known)
    stock = {key: value for key, value in (stock or {}).items() if value is not None}
    changed = table.plant(folder, plant_id, taxon, bed, [], by=by, stock=stock or None)
    fields = {"side": side, "gap_m": gap_m}
    if counts is not None:
        fields["counts"] = tuple(counts)
    try:
        changed += table.train(folder, member_id, plant_id, line_id, by=by, **fields)
    except (table.TableError, ValueError):
        table.back(folder, by=by)
        raise
    return changed


class BOWER_OT_table_untrain(Operator):
    """Take the picked stem away. Its plant stays in its bed, and a bond on it is left, which the notes say"""

    bl_idname, bl_label = "bower.table_untrain", "Take this stem away"

    @classmethod
    def poll(cls, context):
        return _picked(context, "stem") is not None

    def execute(self, context):
        member_id = _picked(context, "stem")
        return _made_here(self, context, lambda: table.take(_STATE["folder"], "living_members", member_id, by="hand"))


class BOWER_OT_table_bond(Operator):
    """Join the two selected stems where they come closest"""

    bl_idname, bl_label = "bower.table_bond", "Bond these two stems"
    how: EnumProperty(name="How", description="How the two are joined, in the plant library's words", items=[(w, w.replace("_", " "), w) for w in structure.HOWS])
    held_by: EnumProperty(name="Held by", description="What holds them while they grow together", items=[(w, w, w) for w in structure.HELD_BY])
    bark: EnumProperty(name="Bark", description="Whether the bark is left or cut where they meet", items=[(w, w, w) for w in structure.BARKS])
    plan: StringProperty(name="Plan", description="Its steps, each state@year, in order: held@y0,grown_over@y5,tested@y10")
    test: StringProperty(name="Test", description="What the tested step tests, in words")

    @classmethod
    def poll(cls, context):
        return len(_picked_stems(context)) == 2

    def invoke(self, context, event):
        phases = _phases(_STATE["s"])
        if not self.plan and phases:
            self.plan = f"held@{phases[0]['id']}"
        return context.window_manager.invoke_props_dialog(self, width=420)

    def execute(self, context):
        first, second = _picked_stems(context)
        steps = [dict(zip(("state", "by"), step.strip().split("@", 1))) for step in self.plan.split(",") if step.strip()]
        for step in steps:
            if step.get("state") == "tested" and self.test.strip():
                step["test"] = {"what": self.test.strip()}

        def move():
            s = table.read(_STATE["folder"])
            at_a, at_b, _ = closest_ats(s, first, second)
            bond_id = next(f"BD.{n}" for n in range(1, 10_000) if f"BD.{n}" not in structure.things(s))
            return table.bond(_STATE["folder"], bond_id, [{"living": first, "at_m": at_a}, {"living": second, "at_m": at_b}], self.how, self.held_by, self.bark, steps, by="hand")

        return _made_here(self, context, move)


class BOWER_OT_table_unbond(Operator):
    """Take the picked bond away"""

    bl_idname, bl_label = "bower.table_unbond", "Take this bond away"

    @classmethod
    def poll(cls, context):
        return _picked(context, "bond") is not None

    def execute(self, context):
        bond_id = _picked(context, "bond")
        return _made_here(self, context, lambda: table.take(_STATE["folder"], "bonds", bond_id, by="hand"))


class BOWER_OT_table_year(Operator):
    """Show the stems as thick as they are said to be in this year, and what is said of that year"""

    bl_idname, bl_label = "bower.table_year", "Show this year"
    phase: StringProperty()

    def execute(self, context):
        show_year(context.scene, self.phase)
        return {"FINISHED"}


class BOWER_OT_table_add_year(Operator):
    """Add a year the design is looked at"""

    bl_idname, bl_label = "bower.table_add_year", "Add a year"
    phase: StringProperty(name="Id", description="A short name for it, such as y5")
    year: IntProperty(name="Year", description="Growing seasons after planting", default=0, min=0, soft_max=100)
    name: StringProperty(name="Name", description="What it is called, such as Year 5")

    @classmethod
    def poll(cls, context):
        return _STATE["folder"] is not None

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        phase_id = self.phase.strip() or f"y{self.year}"
        return _made_here(self, context, lambda: table.phase(_STATE["folder"], phase_id, self.year, self.name.strip() or f"Year {self.year}", by="hand"))


class BOWER_PT_table(Panel):
    bl_idname, bl_label = "BOWER_PT_table", "Table"
    bl_space_type, bl_region_type, bl_category = "VIEW_3D", "UI", "Table"

    def draw(self, context):
        layout, found, s = self.layout, _STATE["notes"], _STATE["s"]
        if _STATE["folder"] is None or s is None or found is None:
            layout.label(text="No working copy is open.")
            return
        layout.label(text=s.name, icon="OUTLINER_COLLECTION")
        if _STATE["said"]:
            box = layout.box()
            for line in _lines(_STATE["said"], _fits(context, 34)):
                box.label(text=line, icon="ERROR")
        self.draw_years(context, layout)
        self.draw_paint_by(context, layout)
        self.draw_places_and_blocks(context, layout)
        self.draw_moves(context, layout.box())
        column = layout.column(align=True)
        for check in found["checks"]:
            for n, line in enumerate(_lines(check["asks"], _fits(context, 22))):
                column.label(text=line, icon="DOT" if n == 0 else "BLANK1")
            column.label(text=_tally(check), icon="BLANK1")
            for sentence in check.get("more") or [] if isinstance(check.get("more"), list) else []:
                for line in _lines(str(sentence), _fits(context, 22)):
                    column.label(text=line, icon="BLANK1")
        silent = {voice_id: said for voice_id, said in (found.get("voices") or {}).items() if not said.get("answered")}
        if silent:
            box = layout.box()
            box.label(text="Not answered yet", icon="TIME")
            for voice_id, said in silent.items():
                asking = "asking now" if voice_id in _STATE["running"] else said.get("why", "")
                for n, line in enumerate(_lines(f"{voice_id}: {asking}", _fits(context, 22))):
                    box.label(text=line, icon="BLANK1")
        for note in shown_notes(found):
            box = layout.box()
            about = note["about"]
            row = box.row()
            row.label(text=", ".join(about[:2]) + (f" and {len(about) - 2} more" if len(about) > 2 else "") + (": measured" if note.get("measure") else ""), icon="INFO" if note.get("measure") else ICON[note["says"]])  # a measure states and does not judge: never shown as fine
            if about or note.get("more"):
                chosen = row.operator(BOWER_OT_table_show.bl_idname, text="", icon="RESTRICT_SELECT_OFF")
                chosen.about, chosen.note = ",".join(about), note_key(note)
            column = box.column(align=True)
            for line in _lines(note["text"], _fits(context, 12)):
                column.label(text=line)
            more = evidence(note)
            if more:
                inner = box.column(align=True)
                for sentence in more:
                    for n, line in enumerate(_lines(sentence, _fits(context, 34))):
                        inner.label(text=line, icon="RIGHTARROW_THIN" if n == 0 else "BLANK1")
            rows = note.get("rows")
            if isinstance(rows, list) and rows:
                width = max(len(str(r)) for r in rows)
                grid = box.grid_flow(row_major=True, columns=width, even_columns=True, even_rows=True, align=True)  # a fixed-width table (a calendar): one cell a letter
                for r in rows:
                    for ch in str(r).ljust(width):
                        grid.label(text=ch if ch.strip() else " ")
            if note.get("guess"):
                column.label(text="rests on a guess", icon="QUESTION")
            place = note_place(note)
            if place is not None:
                there = column.operator(BOWER_OT_table_look_there.bl_idname, text="Look at it", icon="HIDE_OFF")
                there.at, there.words = _point_text(place), note.get("text", "")[:120]
            for move in note["moves"]:
                lines = _lines(move["words"], _fits(context, 60 if move.get("n") else 34))
                for n, line in enumerate(lines):
                    if n == 0 and isinstance(move.get("n"), int):
                        row = column.row(align=True)
                        row.label(text=line, icon="FORWARD")
                        took = row.operator(BOWER_OT_table_take.bl_idname, text=f"Take {move['n']}", icon="CHECKMARK")
                        took.n, took.at, took.words = move["n"], _point_text(note_place(move) or place), move["words"][:200]
                    else:
                        column.label(text=line, icon="FORWARD" if n == 0 else "BLANK1")
        if _STATE["log"]:
            column = layout.column(align=True)
            column.label(text="Last changes")
            for entry in reversed(_STATE["log"]):
                what = entry.get("line") or entry.get("cable") or entry.get("plant") or entry.get("thing") or ""
                column.label(text=f"{entry['by']}: {entry['did']} {what}", icon="BLANK1")
        row = layout.row(align=True)
        row.operator(BOWER_OT_table_back.bl_idname)
        row.operator(BOWER_OT_table_look.bl_idname, text="", icon="FILE_REFRESH")
        layout.label(text=f"Checked in {found['took_s']:.2f} s")

    @staticmethod
    def draw_years(context, layout) -> None:
        """The structure's years as a row of buttons, the one shown pressed in; and which stems nobody has said the thickness of that year."""
        phases = _phases(_STATE["s"])
        box = layout.box()
        header = box.row()
        header.label(text="Years", icon="TIME")
        header.operator(BOWER_OT_table_add_year.bl_idname, text="", icon="ADD")
        if not phases:
            for line in _lines("No years yet: stems are drawn as thick as they go in.", _fits(context, 12)):
                box.label(text=line)
            return
        flow = box.grid_flow(row_major=True, columns=0, even_columns=True, align=True)
        for p in phases:
            flow.operator(BOWER_OT_table_year.bl_idname, text=f"{p.get('name', p['id'])} ({p.get('year')})", depress=p["id"] == _STATE["year"]).phase = p["id"]
        if _STATE["sources"]:
            column = box.column(align=True)
            members = _living(_STATE["s"])
            for member_id, words in _STATE["sources"].items():
                d = _STATE["diameters"].get(member_id)
                d = d if d is not None else (structure.stock_diameter_mm(_STATE["s"], members[member_id]) if member_id in members else None)  # drawn at its stock's where nothing says: the panel still says how thick it is drawn
                for n, line in enumerate(_lines(f"{member_id}" + (f" drawn {d:g} mm" if d is not None else " drawn as a mark") + f": {words}", _fits(context, 34))):
                    column.label(text=line, icon=("QUESTION" if words == NOT_KNOWN_WORDS else "MOD_SKIN") if n == 0 else "BLANK1")
        if _STATE["unsized"]:
            members = _living(_STATE["s"])
            bare = [m for m in _STATE["unsized"] if m in members and structure.stock_diameter_mm(_STATE["s"], members[m]) is None]
            year = next((p.get("name", p["id"]) for p in phases if p["id"] == _STATE["year"]), _STATE["year"])
            text = f"Nobody has said how thick {', '.join(_STATE['unsized'])} {'is' if len(_STATE['unsized']) == 1 else 'are'} by {year}: drawn as thick as {'it goes' if len(_STATE['unsized']) == 1 else 'they go'} in."
            if bare:
                text += f" {', '.join(bare)} {'has' if len(bare) == 1 else 'have'} no stock thickness either, so {'it is' if len(bare) == 1 else 'they are'} drawn as a thin mark ({STEM_UNSIZED_MM:g} mm) where the bark is tied."
            column = box.column(align=True)
            for n, line in enumerate(_lines(text, _fits(context, 34))):
                column.label(text=line, icon="QUESTION" if n == 0 else "BLANK1")

    @staticmethod
    def draw_places_and_blocks(context, layout) -> None:
        """The places people use and the neighbours round about, each under its own heading, with what each check says of it."""
        found, s = _STATE["notes"], _STATE["s"]
        places = [p for p in s.places if isinstance(p, dict) and "size" in p]
        blocks = blocks_of(s)
        for heading, icon, things, words in (
                ("Places", "MOD_WIREFRAME", places, lambda p: f"{p['id']}  {p['size'][0]:g} by {p['size'][1]:g} m, {p.get('headroom_m') or structure.PLACE_HEADROOM_M:g} m of headroom"),
                ("Neighbours", "HOME", blocks, lambda b: f"{b['id']}  {b['size'][0]:g} by {b['size'][1]:g} m, {b['height_m']:g} m high")):
            if not things:
                continue
            box = layout.box()
            box.label(text=heading, icon=icon)
            column = box.column(align=True)
            for thing in things:
                try:
                    head = words(thing)
                except (KeyError, TypeError, ValueError, IndexError):
                    head = f"{thing.get('id')}  (does not hold together as a box)"
                column.label(text=head, icon="DOT")
                if thing.get("note"):
                    for line in _lines(str(thing["note"]), _fits(context, 34)):
                        column.label(text=line, icon="BLANK1")
                said = said_of(found, thing.get("id"))
                if not said:
                    column.label(text="No check says anything of it yet", icon="BLANK1")
                for check, word, texts in said:
                    column.label(text=f"{check}: {word}", icon=ICON.get(word, "DOT"))
                    for line in _lines(texts[0], _fits(context, 40))[:3]:
                        column.label(text=line, icon="BLANK1")
                    if len(texts) > 1:
                        column.label(text=f"and {len(texts) - 1} more", icon="BLANK1")

    @staticmethod
    def draw_paint_by(context, layout) -> None:
        """What the timbers are painted by: what needs you (the default), everything, nothing, or one question at a time, by its words."""
        mode = paint_mode(context.scene)
        box = layout.box()
        box.label(text="Paint by", icon="BRUSH_DATA")
        row = box.row(align=True)
        for key in ("needs", "all", "none"):
            row.operator(BOWER_OT_table_paint_by.bl_idname, text=PAINT_WORDS[key], depress=mode == key).mode = key
        column = box.column(align=True)
        for key, words in paint_choices(_STATE["notes"]):
            text = _lines(words, _fits(context, 30))
            column.operator(BOWER_OT_table_paint_by.bl_idname, text=text[0] + (" ..." if len(text) > 1 else ""), depress=mode == key).mode = key

    @staticmethod
    def draw_moves(context, box) -> None:
        """The hand's moves for what is picked."""
        column = box.column(align=True)
        stems = _picked_stems(context)
        active = context.view_layer.objects.active if context.view_layer else None
        refused = _STATE["refused_remove"]
        if refused and refused["line"] in {m.id for m in _STATE["s"].lines}:
            inner = box.column(align=True)
            for n, line in enumerate(_lines(f"{refused['line']} was not removed: {refused['words'].split(': ', 1)[-1]}", _fits(context, 34))):
                inner.label(text=line, icon="ERROR" if n == 0 else "BLANK1")
            inner.operator(BOWER_OT_table_remove_line.bl_idname, text="Remove it with everything on it", icon="TRASH").take_with = True
        if hand_curve(active):
            like = _STATE["last_line"]
            column.label(text=f"A curve drawn by hand: {active.name}", icon="CURVE_BEZCURVE")
            if like:
                column.operator(BOWER_OT_table_make_line.bl_idname, text=f"Make this curve a line like {like}", icon="ADD")
            else:
                for line in _lines("Pick a line's curve first: a curve drawn by hand is made a line like the line last picked.", _fits(context, 12)):
                    column.label(text=line)
            return
        if len(stems) == 2:
            column.label(text=f"Stems {stems[0]} and {stems[1]}", icon="MOD_SKIN")
            column.operator(BOWER_OT_table_bond.bl_idname, text="Bond them where they come closest", icon="LINKED")
        elif _picked(context, "centreline") is not None:
            line_id = _picked(context, 'centreline')
            column.label(text=f"Line {line_id}", icon="CURVE_BEZCURVE")
            when = line_when(_STATE["s"], line_id)
            if when:
                year = next((p.get("name", p["id"]) for p in _phases(_STATE["s"]) if p["id"] == _STATE["year"]), _STATE["year"])
                for n, line in enumerate(_lines(f"{line_id} is {when}" + (f": not there in {year}, drawn as a ghost" if absent(_STATE["s"], line_id) else ""), _fits(context, 34))):
                    column.label(text=line, icon="GHOST_ENABLED" if n == 0 else "BLANK1")
            column.operator(BOWER_OT_table_string.bl_idname, text="String a cable along it", icon="ADD")
            column.operator(BOWER_OT_table_plant.bl_idname, text="Plant something to climb it", icon="OUTLINER_OB_POINTCLOUD")
            column.operator(BOWER_OT_table_train.bl_idname, text="Train a tree along it", icon="MOD_SKIN")
            column.operator(BOWER_OT_table_remove_line.bl_idname, text="Remove this line", icon="X").take_with = False
            for line in _lines("Draw or copy (Shift D) a curve by hand and pick it to make it a line like this one.", _fits(context, 12)):
                column.label(text=line)
        elif _picked(context, "stem") is not None:
            member_id = _picked(context, "stem")
            d = _STATE["diameters"].get(member_id)
            column.label(text=f"Stem {member_id}: " + (f"{d:g} mm this year" if d is not None else "thickness this year not known"), icon="MOD_SKIN")
            column.operator(BOWER_OT_table_untrain.bl_idname, text="Take this stem away", icon="X")
            for line in _lines("Select a second stem as well to bond the two.", _fits(context, 12)):
                column.label(text=line)
        elif _picked(context, "bond") is not None:
            obj = context.view_layer.objects.active
            column.label(text=f"Bond {_picked(context, 'bond')}: {obj.get('bower_joins', '').replace(',', ' and ')}", icon="LINKED")
            column.operator(BOWER_OT_table_unbond.bl_idname, text="Take this bond away", icon="X")
        elif _picked(context, "cable") is not None:
            column.label(text=f"Cable {_picked(context, 'cable')}", icon="IPO_LINEAR")
            column.operator(BOWER_OT_table_plant.bl_idname, text="Plant something to climb it", icon="OUTLINER_OB_POINTCLOUD")
            column.operator(BOWER_OT_table_unstring.bl_idname, text="Remove this cable", icon="X")
        elif _picked(context, "plant") is not None:
            obj = context.view_layer.objects.active
            column.label(text=f"Plant {_picked(context, 'plant')}: {obj.get('bower_taxon', '')}", icon="OUTLINER_OB_POINTCLOUD")
            column.operator(BOWER_OT_table_unplant.bl_idname, text="Remove this plant", icon="X")
        else:
            for line in _lines("Pick a line's curve, a cable, a plant, a stem or a bond to change it here.", _fits(context, 12)):
                column.label(text=line)


_CLASSES = (BOWER_OT_table_show, BOWER_OT_table_back, BOWER_OT_table_look, BOWER_OT_table_take, BOWER_OT_table_look_there, BOWER_OT_table_paint_by, BOWER_OT_table_string, BOWER_OT_table_unstring, BOWER_OT_table_plant, BOWER_OT_table_unplant, BOWER_OT_table_make_line, BOWER_OT_table_remove_line, BOWER_OT_table_train, BOWER_OT_table_untrain, BOWER_OT_table_bond, BOWER_OT_table_unbond, BOWER_OT_table_year, BOWER_OT_table_add_year, BOWER_PT_table)


def unregister() -> None:
    if bpy.app.timers.is_registered(tick):
        bpy.app.timers.unregister(tick)
    for cls in reversed(_CLASSES):
        if hasattr(bpy.types, cls.__name__):
            bpy.utils.unregister_class(cls)
    for name in ("bower_table_year", "bower_table_paint"):
        if hasattr(bpy.types.Scene, name):
            delattr(bpy.types.Scene, name)
    _stop_voices()
    _remove_overlay()
    _STATE["folder"] = None


def register() -> None:
    unregister()
    bpy.types.Scene.bower_table_year = StringProperty(name="Year shown", description="The phase the table shows the stems at: empty for the first")
    bpy.types.Scene.bower_table_paint = StringProperty(name="Paint by", description="What the timbers are painted by: needs, all, none, or one check's id", default="needs")
    for cls in _CLASSES:
        bpy.utils.register_class(cls)
