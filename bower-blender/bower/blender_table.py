"""The table in an open Blender: a working copy of a structure that follows a hand and an agent, with the checks' answers painted on it.

Open a working copy (`open_table`, or scripts/table.py) and three things are kept going, ten
times a second:

    the hand     every line is drawn as its timber and as the curve the timber is swept along
                 (CL_<line>). Move that curve, or its points in edit mode, and a moment after
                 it comes to rest the line in the folder is that curve. Its timber is drawn
                 again, its copies in other modules follow, its feet go with its ends, and
                 the cables strung on it go with it. Cables (CB_<id>) and plants (PLT_<id>)
                 are changed from the panel: string a cable along a line, take one away,
                 plant something to climb a cable or a line, take a plant away.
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

Only curves that this table drew are followed. A curve drawn fresh by hand is not yet a line
(it has no name, section or family), and a line cannot yet be removed here: a curve that is
deleted is put back. A cable or plant drawn here is not moved by hand either: one that is
moved or deleted is put back from the folder at the next look.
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
from bpy.props import EnumProperty, FloatProperty, StringProperty
from bpy.types import Operator, Panel
from mathutils import Matrix, Vector

from . import blender_scene as bs
from . import notes as N
from . import structure
from . import table
from . import voices
from .blender_structure import SAMPLING, cable_radius_m, draw, draw_cable, draw_plant, line_tags, plant_places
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
SLOT = {"f": 0, "c": 1, "n": 2, "u": 3}
ICON = {"no": "CANCEL", "costs": "ERROR", "unknown": "QUESTION", "fine": "CHECKMARK"}

_STATE = {
    "folder": None, "scene": "", "s": None, "state": "", "stamp": None, "shape": {}, "pending": {}, "painted": {}, "notes": None, "log": [], "said": "", "busy": False, "took": [],
    "cables": {},  # what each drawn cable is drawn as: its points, flat, and its drawn radius
    "plants": {},  # what each drawn plant is drawn as: the plant, and where it stands
    "running": {},  # the voices asked and not yet finished (bower/voices.py, `start`)
    "asked_of": "",  # the state of the folder they were last asked about
    "heard_of": "",  # the last state whose voices' answers were all painted
    "changed_at": None,  # when the last change was taken (time.perf_counter)
    "longest_s": 0.0,  # the longest any one look took
    "look_again": None,  # why the last look could not be written, where it is to be made again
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


def _draw_all(scene, s) -> None:
    draw(scene, s, checks=False, cable_least_radius_m=LEAST_RADIUS_M)
    for line in s.lines:
        timber = bpy.data.objects.get(f"TM_{line.id}")
        if timber is not None:
            timber.hide_select = True  # a click on a timber picks the curve it is swept along, which is what a hand moves
    _STATE["s"] = s
    _STATE["shape"] = {m.id: _shape(m.path.anchors) for m in s.lines}
    _STATE["pending"], _STATE["painted"] = {}, {}
    _STATE["cables"], _STATE["plants"] = _cable_runs(s), _plant_records(s)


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
    """Colour each timber and each cable along its length with what is said of it there. Gives back how many were painted afresh."""
    done = 0
    things = [(line.id, f"TM_{line.id}", _along_line(line)) for line in _STATE["s"].lines]
    things += [(cable_id, f"CB_{cable_id}", _along_points(run[0])) for cable_id, run in _STATE["cables"].items()]
    for thing_id, name, along in things:
        entry, obj = found["paint"].get(thing_id), bpy.data.objects.get(name)
        said = entry["says"] if entry else ""
        if obj is None or _STATE["painted"].get(thing_id, None if said else "") == said:
            continue
        _paint_along(obj, said, along)
        _STATE["painted"][thing_id] = said
        done += 1
    return done


def _look_and_paint() -> dict:
    """Gather what every check has said of the folder as it stands, voices included where they have answered for it, without asking any voice; and paint it."""
    found = table.look(_STATE["folder"], ask=False)
    _STATE["notes"], _STATE["log"] = found, table.journal(_STATE["folder"])[-3:]
    _paint(found)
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
    if letter is None:
        return QUIET_LINE
    return FINE_LINE if letter == "f" else SAID[N.WORD[letter]]


def _build_overlay() -> None:
    """Lay a line along each cable, each stretch coloured with what is said of the cable there, ready to draw. Built when the drawing or the notes change, never at each frame."""
    if _OVERLAY["handle"] is None or _STATE["s"] is None:
        return
    paint = (_STATE["notes"] or {}).get("paint", {})
    positions, colours = [], []
    for cable_id, (flat, _) in _STATE["cables"].items():
        points = np.asarray(flat, dtype=np.float32).reshape(-1, 3)
        said = (paint.get(cable_id) or {}).get("says", "")
        count = len(points) - 1
        for k in range(count):
            letter = said[round((k + 0.5) / count * (len(said) - 1))] if said else None
            colour = _line_colour(letter)
            positions += [tuple(points[k]), tuple(points[k + 1])]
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
        changed = {"lines": [m.id for m in s.lines], "cables": list(_STATE["cables"]), "plants": list(_STATE["plants"])}
    else:
        before = {m.id: m for m in old.lines}
        lines = [m.id for m in s.lines if _drawn(m) != _drawn(before[m.id])]
        for line in s.lines:
            if line.id in lines:
                _draw_line(scene, s, line, curve=line.id != hand)
        _move_feet(s)
        _STATE["s"] = s
        cables, plants = _sync_cables_and_plants(scene, s)
        changed = {"lines": lines, "cables": cables, "plants": plants}
    _STATE["state"], _STATE["stamp"] = state, stamp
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
    except (ValueError, OSError) as error:  # caught while it was being written: it is whole again at the next look
        return {"waiting": str(error)}
    moved, said = [], _put_back(scene)
    for line in _STATE["s"].lines:
        obj = bpy.data.objects.get(f"CL_{line.id}")
        if obj is None:
            _draw_line(scene, _STATE["s"], line, curve=True)
            said.append(f"{line.id} was put back: a line cannot yet be removed at the table")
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
    changed = {"lines": [], "cables": [], "plants": []}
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


def follow(scene, now: float | None = None) -> dict:
    """One look at the folder, at the hand and at the voices. Gives back what was taken, if anything was. Never waits for a voice."""
    if _STATE["folder"] is None:
        return {}
    began = time.perf_counter()
    try:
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


def open_table(scene, folder) -> dict:
    """Draw a working copy and begin following it. Gives back what the checks here say of it; the voices are asked and answer later."""
    _stop_voices()
    _STATE.update(folder=Path(folder).resolve(), scene=scene.name, s=None, state="", stamp=None, notes=None, log=[], said="", took=[], cables={}, plants={}, asked_of="", heard_of="", changed_at=time.perf_counter(), longest_s=0.0, look_again=None)
    _add_overlay()
    _sync(scene)
    found = _look_and_paint()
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
    return []


def set_up_views() -> None:
    """Show flat colours and the sidebar's Table tab in every 3D view, with the structure filling the view and its cameras out of the way."""
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type != "VIEW_3D":
                continue
            space = area.spaces.active
            space.shading.type, space.shading.light, space.shading.color_type = "SOLID", "STUDIO", "MATERIAL"
            space.show_object_viewport_camera = False  # in this view only: the cameras are still there for rendering the structure's views
            space.show_region_ui = True
            for region in area.regions:
                if region.type == "UI":
                    try:
                        region.active_panel_category = "Table"
                    except (AttributeError, TypeError):  # a Blender that does not let a script choose the tab
                        pass
    if _STATE["s"] is not None and _STATE["s"].lines:
        look_at(_STATE["s"].lines)


# --- the panel ------------------------------------------------------------------------------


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
    for key in ("lines", "plants", "stems", "faults"):
        counts = check.get(key)
        if isinstance(counts, dict):
            return ", ".join(f"{count} {word}" for word, count in counts.items() if count) or "nothing to say"
        if key == "faults" and isinstance(counts, int):
            return "nothing wrong" if not counts else f"{counts} wrong"
    return "has not answered" if check.get("answered") is False else ""


def _picked(context, *kinds):
    """The active object where this table drew it and it is one of these kinds (centreline, cable, plant), and the id of what it shows."""
    obj = context.view_layer.objects.active if context.view_layer else None
    if _STATE["folder"] is None or _STATE["s"] is None or obj is None or not obj.get("bower_generated") or obj.get("bower_kind") not in kinds:
        return None
    if obj.get("bower_structure") != _STATE["s"].name or not isinstance(obj.get("bower_id"), str):
        return None
    return obj.get("bower_id")


def _made_here(op, context, move) -> set:
    """Carry out one of the table's own moves for the hand, draw what changed and look again; or say, as a warning, why it was refused."""
    try:
        changed = move()
    except (table.TableError, ValueError) as error:
        op.report({"WARNING"}, str(error))
        _STATE["said"] = f"Refused: {error}"
        return {"CANCELLED"}
    _STATE["said"] = ""
    _sync(context.scene)
    _changed()
    _redraw()
    op.report({"INFO"}, "changed: " + ", ".join(changed))
    return {"FINISHED"}


class BOWER_OT_table_show(Operator):
    """Pick the lines, cables and plants a note is about and turn the view to them"""

    bl_idname, bl_label = "bower.table_show", "Show"
    about: StringProperty()

    def execute(self, context):
        if context.object is not None and context.object.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")
        for obj in context.view_layer.objects:
            if obj is not None:
                obj.select_set(False)
        lines = {m.id for m in _STATE["s"].lines}
        picked, points = [], []
        for thing_id in self.about.split(","):
            name = f"CL_{thing_id}" if thing_id in lines else f"CB_{thing_id}" if thing_id in _STATE["cables"] else f"PLT_{thing_id}" if thing_id in _STATE["plants"] else None
            obj = bpy.data.objects.get(name) if name else None
            if obj is not None:
                picked.append(obj)
                points += points_of(thing_id)
        for obj in picked:
            obj.select_set(True)
        if picked:
            context.view_layer.objects.active = picked[0]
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


class BOWER_OT_table_string(Operator):
    """String a cable along the picked line, and the same cable along each of its copies"""

    bl_idname, bl_label = "bower.table_string", "String a cable along this line"
    side: EnumProperty(name="Side", description="Which face of the line's section the cable stands off", items=[(side, side, f"Off the {side} face") for side in structure.SIDES], default=table.CABLE_DEFAULTS["side"])
    off_m: FloatProperty(name="Off (m)", description="How far the cable's centre stands off that face", default=table.CABLE_DEFAULTS["off_m"], min=0.0, soft_max=0.5, precision=3, step=0.5)
    diameter_mm: FloatProperty(name="Diameter (mm)", description="How thick the cable is", default=table.CABLE_DEFAULTS["diameter_mm"], min=0.0, soft_max=30.0, precision=1)

    @classmethod
    def poll(cls, context):
        return _picked(context, "centreline") is not None

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        line_id = _picked(context, "centreline")
        given = {"side": self.side, "off_m": round(self.off_m, 6), "diameter_mm": round(self.diameter_mm, 4)}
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
        self.draw_moves(context, layout.box())
        column = layout.column(align=True)
        for check in found["checks"]:
            for n, line in enumerate(_lines(check["asks"], _fits(context, 22))):
                column.label(text=line, icon="DOT" if n == 0 else "BLANK1")
            column.label(text=_tally(check), icon="BLANK1")
        silent = {voice_id: said for voice_id, said in (found.get("voices") or {}).items() if not said.get("answered")}
        if silent:
            box = layout.box()
            box.label(text="Not answered yet", icon="TIME")
            for voice_id, said in silent.items():
                asking = "asking now" if voice_id in _STATE["running"] else said.get("why", "")
                for n, line in enumerate(_lines(f"{voice_id}: {asking}", _fits(context, 22))):
                    box.label(text=line, icon="BLANK1")
        for note in found["notes"]:
            box = layout.box()
            about = note["about"]
            row = box.row()
            row.label(text=", ".join(about[:2]) + (f" and {len(about) - 2} more" if len(about) > 2 else ""), icon=ICON[note["says"]])
            if about:
                row.operator(BOWER_OT_table_show.bl_idname, text="", icon="RESTRICT_SELECT_OFF").about = ",".join(about)
            column = box.column(align=True)
            for line in _lines(note["text"], _fits(context, 12)):
                column.label(text=line)
            if note.get("guess"):
                column.label(text="rests on a guess", icon="QUESTION")
            for move in note["moves"]:
                for n, line in enumerate(_lines(move["words"], _fits(context, 34))):
                    column.label(text=line, icon="FORWARD" if n == 0 else "BLANK1")
        if _STATE["log"]:
            column = layout.column(align=True)
            column.label(text="Last changes")
            for entry in reversed(_STATE["log"]):
                what = entry.get("line") or entry.get("cable") or entry.get("plant") or ""
                column.label(text=f"{entry['by']}: {entry['did']} {what}", icon="BLANK1")
        row = layout.row(align=True)
        row.operator(BOWER_OT_table_back.bl_idname)
        row.operator(BOWER_OT_table_look.bl_idname, text="", icon="FILE_REFRESH")
        layout.label(text=f"Checked in {found['took_s']:.2f} s")

    @staticmethod
    def draw_moves(context, box) -> None:
        """The hand's moves for what is picked."""
        column = box.column(align=True)
        if _picked(context, "centreline") is not None:
            column.label(text=f"Line {_picked(context, 'centreline')}", icon="CURVE_BEZCURVE")
            column.operator(BOWER_OT_table_string.bl_idname, text="String a cable along it", icon="ADD")
            column.operator(BOWER_OT_table_plant.bl_idname, text="Plant something to climb it", icon="OUTLINER_OB_POINTCLOUD")
        elif _picked(context, "cable") is not None:
            column.label(text=f"Cable {_picked(context, 'cable')}", icon="IPO_LINEAR")
            column.operator(BOWER_OT_table_plant.bl_idname, text="Plant something to climb it", icon="OUTLINER_OB_POINTCLOUD")
            column.operator(BOWER_OT_table_unstring.bl_idname, text="Remove this cable", icon="X")
        elif _picked(context, "plant") is not None:
            obj = context.view_layer.objects.active
            column.label(text=f"Plant {_picked(context, 'plant')}: {obj.get('bower_taxon', '')}", icon="OUTLINER_OB_POINTCLOUD")
            column.operator(BOWER_OT_table_unplant.bl_idname, text="Remove this plant", icon="X")
        else:
            for line in _lines("Pick a line's curve, a cable or a plant to change it here.", _fits(context, 12)):
                column.label(text=line)


_CLASSES = (BOWER_OT_table_show, BOWER_OT_table_back, BOWER_OT_table_look, BOWER_OT_table_string, BOWER_OT_table_unstring, BOWER_OT_table_plant, BOWER_OT_table_unplant, BOWER_PT_table)


def unregister() -> None:
    if bpy.app.timers.is_registered(tick):
        bpy.app.timers.unregister(tick)
    for cls in reversed(_CLASSES):
        if hasattr(bpy.types, cls.__name__):
            bpy.utils.unregister_class(cls)
    _stop_voices()
    _remove_overlay()
    _STATE["folder"] = None


def register() -> None:
    unregister()
    for cls in _CLASSES:
        bpy.utils.register_class(cls)
