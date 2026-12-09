"""Open a working copy of a structure in Blender as a table: move a line and the checks answer on the model.

    blender.exe --python scripts/table.py -- <working folder> [--from=<frozen structure folder>]

The working folder is begun from the frozen structure where it is not there yet (the frozen
one is only read). Then, in the window that opens:

    click a timber and its centre line is picked; G moves it, Tab goes into its points
    a moment after it comes to rest, the folder has the line as you left it, its copies in
    other modules have followed, so have the cables on it, and the timbers and cables are
    painted with what the checks say
    the sidebar (N), under Table, lists what they say, most pressing first, and with a
    line, a cable or a plant picked, offers to string a cable, plant something to climb it,
    or take a cable or a plant away

An agent, or anything else, changes the same folder while the window is open
(`python -m bower.table nudge <working folder> <line> <anchor> <dx> <dy> <dz>`) and the window
follows it. What is drawn, how a hand is read and how the answers are painted are in
bower/blender_table.py. The moves and the checks are in bower/table.py and know nothing of
Blender.

    ... -- <working folder> --from=<frozen> --check=<folder>

runs the table through its paces by itself and writes what it found to <folder>/table_check.json:
windowless (with --background) by stepping it, and in a window by letting it run while a
hand's move is made in it and another program changes the folder, strings cables and plants
on them. Both plant from ../Horti-code-ture/species and need Node for the plants' voice, and
say so and do not pass where either is missing. Use a working folder made for the purpose:
the check changes it, and takes its changes back where it can.

With --screen=<folder> --seat=<folder> (working copies of a screen with a neighbouring wall and
of a seat with stems over years) the windowless check also steps the neighbours, a span, two
places and the years of each on one sheet in <check folder>; --only=site steps those alone.
"""
import json
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SPECIES = REPO.parent / "Horti-code-ture" / "species"  # the plant library the plants' voice reads
TAXA = ("wisteria-sinensis", "thunbergia-alata")  # plants the checks plant: ids in that library
WILLOWS = REPO.parent / "releases" / "crossed-willows-v1"  # two stems trained along two ribs and a bond where they cross: the checks of the stems begin a working copy of it
HAIR_M = 1e-4  # how far past its drawn radius a point of a cable's tube may be from the cable, for the rounding of a mesh
VOICE_WAIT_S = 10.0  # how long the checks wait for the plants' voice
HELD_UP_S = 1.5  # no one look of the table, and no operator, may take longer than this. It was 0.5 s; on this 16 GB laptop under load (other sessions rendering) one look took 0.85 s and planting by the panel 0.76 s, with the voices started and not waited for. 1.5 s is near twice the slowest seen, and still says when the window is held up by something that waits


def begin(working: Path, frozen: Path | None) -> dict:
    import bpy

    sys.path.insert(0, str(REPO))
    from bower import blender_structure, blender_table, table

    if not (working / "structure.json").exists():
        if frozen is None:
            raise SystemExit(f"{working} is not a working copy yet: say what to begin it from with --from=<frozen structure folder>")
        table.start(frozen, working)
    if not bpy.data.filepath:  # a new, unsaved scene: the cube it opens with is nobody's
        blender_structure.clear_factory_scene()
    blender_table.register()
    return blender_table.open_table(bpy.context.scene, working)


# --- the check --------------------------------------------------------------------------------


def _tally(found: dict) -> dict:
    return {c["id"]: c.get("lines", {"faults": c.get("faults")}) for c in found["checks"]}


def _painted_as_said(found: dict) -> list:
    """Timbers, cables, stems and bonds of the structure open at the table not coloured with just what is said along them for the year shown: one nothing is said of keeps its own colour."""
    import bpy

    from bower import blender_table as T
    from bower.blender_table import SLOT

    wrong, paint = [], T.shown_paint(found)
    for obj in bpy.data.objects:
        if not obj.get("bower_generated") or obj.get("bower_kind") not in ("timber_preview", "cable", "stem", "bond") or obj.get("bower_structure") != T._STATE["s"].name:
            continue
        entry = paint.get(obj["bower_id"])
        if obj.get("bower_kind") == "stem" and not T.STEMS_PAINTED:
            entry = None  # a stem keeps its bark: what is said of it is the line laid over it
        used = {p.material_index for p in obj.data.polygons}
        if used != ({SLOT[letter] for letter in entry["says"]} if entry else {0}):
            wrong.append(obj["bower_id"])
    return wrong


def _beside(cable_id: str, s) -> tuple[bool, float]:
    """Whether every point of a cable's tube is within its drawn radius, and a hair, of the cable's points as the folder has them; and the furthest any is past that radius."""
    import bpy
    import numpy as np

    from bower import structure
    from bower.blender_structure import SAMPLING

    obj = bpy.data.objects.get(f"CB_{cable_id}")
    cable = next((c for c in s.cables if c.get("id") == cable_id), None)
    if obj is None or cable is None:
        return False, float("inf")
    radius = obj.get("bower_drawn_diameter_mm", cable["diameter_mm"]) / 2000.0
    points = np.asarray(structure.cable_points(s, cable, SAMPLING["mesh_station_spacing_m"]))
    verts = np.empty(len(obj.data.vertices) * 3)
    obj.data.vertices.foreach_get("co", verts)
    world = np.asarray(obj.matrix_basis)
    verts = verts.reshape(-1, 3) @ world[:3, :3].T + world[:3, 3]
    nearest = np.sqrt(((verts[:, None, :] - points[None, :, :]) ** 2).sum(axis=2).min(axis=1))
    past = float((nearest - radius).max())
    return past <= HAIR_M, round(past, 7)


def _picture_cable(out: Path, s, cable: dict) -> str:
    """Render the middle of a cable as painted, close enough that a cable drawn 6 mm thick shows, and take the check's camera away again.

    The camera looks across the line the cable is strung on, along the section's width axis
    and from the side away from the middle of its module, so that the cable is seen beside its
    timber and not behind it. The whole of a cable several metres long would be a hair across
    a picture of this size, so only about a metre of it is in view.
    """
    import bpy
    from mathutils import Vector

    from bower import blender_scene as bs
    from bower import blender_table as T
    from bower import structure

    points = [Vector(p) for p in T.points_of(cable["id"])]
    middle = points[len(points) // 2]
    line = next(m for m in s.lines if m.id == cable["line"])
    near = min((line.path.station_at(line.path.length * j / 199) for j in range(200)), key=lambda st: (Vector(st.point) - middle).length)
    across = Vector(near.width_axis).normalized()
    origin = Vector(structure.home(s).get(cable["id"], {}).get("origin_m", (0.0, 0.0, 0.0)))
    if (middle + across - origin).length < (middle - across - origin).length:
        across = -across
    camera = bpy.data.cameras.new("table_check")
    camera.lens, camera.clip_end = 35.0, 200.0
    obj = bs._place("CAM_table_check", camera, bs._collection(bpy.context.scene, bs.CAMERAS), {"bower_kind": "check_camera"})
    obj.location = middle + across * 1.4
    obj.rotation_euler = (-across).to_track_quat("-Z", "Y").to_euler()  # the camera upright
    try:
        return bs.render_views(bpy.context.scene, {"views": [{"id": "table_check", "projection": "persp"}], "display": {"envelope": False}}, out, prefix="", size=(1600, 1000))[0]
    finally:
        bs._remove_stale(set(), bower_kind="check_camera")


def _click_near(cable_id: str, view) -> dict:
    """Click, as a hand would, on a cable and a few pixels off it, at the distance the view is at, and say what each click picked."""
    import bpy
    from bpy_extras import view3d_utils

    from bower import blender_table as T

    window, area, region = view
    points = T.points_of(cable_id)
    at = view3d_utils.location_3d_to_region_2d(region, area.spaces.active.region_3d, points[len(points) // 2])
    out = {}
    for off in (0, -2, 2, 4):
        with bpy.context.temp_override(window=window, area=area, region=region):
            bpy.ops.object.select_all(action="DESELECT")
            bpy.ops.view3d.select(location=(int(round(at.x)) + off, int(round(at.y))))
        active = bpy.context.view_layer.objects.active
        out[f"{off}_px_off"] = active.name if active is not None and active.select_get() else None
    out["picked_the_cable"] = all(name == f"CB_{cable_id}" for name in out.values())
    return out


def _face_module(module_id: str, s, plants: list) -> None:
    """Turn every 3D view to the whole of one module, from a little above and to the south, with nothing picked."""
    import bpy
    from mathutils import Vector

    from bower import blender_table as T
    from bower import structure

    homes = structure.home(s)
    points = [a.co for m in T._STATE["s"].lines if homes.get(m.id, {}).get("id") == module_id for a in m.path.anchors] + [T.points_of(p)[0] for p in plants]
    middle, reach = T._extent(points)
    way = Vector((-0.35, -1.0, 0.45)).normalized()  # from the view to the module, reversed
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == "VIEW_3D":
                view = area.spaces.active.region_3d
                view.view_perspective = "PERSP"
                view.view_rotation = (-way).to_track_quat("-Z", "Y")
                view.view_location, view.view_distance = middle, 2.4 * reach
                area.tag_redraw()
    bpy.context.view_layer.objects.active = None  # nothing picked, so the panel offers no moves and nothing is outlined


def _plants_missing() -> list:
    """Why the plants' voice cannot be run here, in words, or nothing where it can."""
    import shutil

    out = [] if shutil.which("node") else ["node is not on the PATH, so the plants' voice cannot run"]
    out += [f"{SPECIES / taxon} is not there, so the plants' voice has no {taxon} to read" for taxon in TAXA if not (SPECIES / taxon).is_dir()]
    return out


def _curve_is(line) -> bool:
    """Whether the curve drawn for a line is the line as the folder has it."""
    import bpy

    from bower.blender_table import _anchors, _differs, _shape

    return not _differs(_shape(_anchors(bpy.data.objects[f"CL_{line.id}"])), _shape(line.path.anchors))


def _shift(obj, index: int, by) -> None:
    from mathutils import Vector

    point = obj.data.splines[0].bezier_points[index]
    for name in ("co", "handle_left", "handle_right"):
        setattr(point, name, getattr(point, name) + Vector(by))
    obj.data.update_tag()


def _agent(working: Path, line_id: str, anchor: int, by) -> None:
    """Another program changes the folder: a separate process, as an agent's change would be."""
    done = subprocess.run([sys.executable, "-m", "bower.table", "nudge", str(working), line_id, str(anchor), *(str(v) for v in by)], cwd=REPO, capture_output=True, text=True)
    if done.returncode != 0:
        raise RuntimeError(f"the other program could not change the folder: {done.stderr or done.stdout}")


def settle(looks, within_s: float = 30.0) -> float:
    """Step the table, really waiting, until no voice is running and one more look takes nothing; give back how long it took."""
    from bower import blender_table as T

    began = time.perf_counter()
    while time.perf_counter() - began < within_s:
        looks(0.1)
        if not T._STATE["running"] and not looks(0.1):
            break
        time.sleep(0.1)
    return round(time.perf_counter() - began, 2)


def check_windowless(working: Path, out: Path, opened: dict, willows: Path = WILLOWS, site: dict | None = None, only: str = "") -> dict:
    import bpy

    from bower import blender_scene as bs
    from bower import blender_table as T
    from bower import notes as N
    from bower import table

    scene, clock = bpy.context.scene, [1000.0]
    found = {"opened": _tally(opened), "steps": []}

    def held(name: str, **what) -> None:
        failed = [key for key, value in what.items() if not (value is True or (type(value).__module__ == "numpy" and type(value).__name__ in ("bool", "bool_") and bool(value)))]  # numpy's own true counts
        found["steps"].append({"step": name, "held": not failed, **({"failed": failed, "saw": {k: repr(what[k]) for k in failed}} if failed else {})})

    def looks(wait: float = 0.5) -> dict:
        clock[0] += wait
        return T.follow(scene, now=clock[0])

    def line(line_id: str):
        return next(m for m in table.read(working).lines if m.id == line_id)

    if only == "site":  # the site's steps alone: neighbours, spans, places and the years on one sheet
        check_site(site, out, held)
        found["pictures"] = site.get("pictures", [])
        found["held"] = all(step["held"] for step in found["steps"])
        return found
    began = {name: (working / name).read_bytes() for name in ("structure.json", "centrelines.json")}
    s = table.read(working)
    first, pairs = s.lines[0].id, s.made["table"]["copies"]
    twin = pairs[first][0][0] if pairs.get(first) else None
    other = next(m.id for m in s.lines if m.id not in (first, twin))
    held("opened and painted", every_timber_painted_as_said=_painted_as_said(opened) == [], nothing_to_take=looks() == {})

    # a hand moves a point of a line, as G does to an object's data
    obj = bpy.data.objects[f"CL_{first}"]
    before = line(first).path.anchors[2].co
    _shift(obj, 2, (0.2, 0.0, 0.1))
    on_the_move = looks(0.0)
    _shift(obj, 2, (0.05, 0.0, 0.0))  # and goes on moving it
    still_moving, too_soon = looks(0.2), looks(0.2)
    took = looks(0.2)
    now = line(first).path.anchors[2].co
    foot = next((f for f in table.read(working).feet if f["line"] == first), None)
    held(
        "a hand's move is taken once the curve is at rest",
        not_while_moving=on_the_move == {} and still_moving == {} and too_soon == {},
        taken=took.get("took") == "hand" and first in took.get("lines", []),
        folder_has_it=all(abs(a - b - d) < 2e-5 for a, b, d in zip(now, before, (0.25, 0.0, 0.1))),
        copy_followed=twin is None or (twin in took.get("lines", []) and _curve_is(line(twin))),
        notes_are_of_this_state=N.fresh(working),
        painted_as_said=_painted_as_said(N.read(working)) == [],
        journal_names_the_hand=table.journal(working)[-1]["by"] == "hand",
        foot_stayed_on_its_end=foot is None or tuple(round(v, 5) for v in bpy.data.objects[f"FT_{foot['id']}"].location) == tuple(foot["at_m"]),
        nothing_more_to_take=looks() == {},
    )
    found["after_hand"] = {"took": took, "says": _tally(N.read(working))}

    # the same in edit mode, where a hand works on a curve's points, and an agent's change to the line being edited
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    _shift(obj, 1, (0.0, 0.0, 0.15))
    looks(0.0)
    took = looks()
    in_edit = obj.mode == "EDIT" and took.get("took") == "hand" and _curve_is(line(first))
    table.nudge(working, first, 1, (0.0, 0.0, -0.15))
    under = looks()
    settle(looks)  # a voice answering meanwhile is not a hand's move: wait for them before judging
    held(
        "a curve being edited is followed, and follows",
        taken_in_edit_mode=in_edit,
        agents_change_taken=under.get("took") == "folder" and first in under.get("lines", []),
        still_being_edited=obj.mode == "EDIT",
        curve_followed_under_the_hand=_curve_is(line(first)),
        not_taken_for_a_hands_move=looks().get("took") in (None, "voice") and looks() == {},
    )
    bpy.ops.object.mode_set(mode="OBJECT")

    # another program changes another line
    _agent(working, other, 1, (0.1, 0.0, 0.05))
    took = looks()
    mate = pairs[other][0][0] if pairs.get(other) else None
    held(
        "another program's change is drawn",
        taken=took.get("took") == "folder" and other in took.get("lines", []),
        curve_is_the_folders=_curve_is(line(other)) and (mate is None or _curve_is(line(mate))),
        painted_as_said=_painted_as_said(N.read(working)) == [],
        not_taken_for_a_hands_move=looks() == {} and looks() == {},
    )
    found["after_agent"] = {"took": took, "says": _tally(N.read(working))}

    # a curve no line can take, and a curve deleted
    state = N.state(working)
    for point in obj.data.splines[0].bezier_points:
        point.co = point.handle_left = point.handle_right = (1.0, 1.0, 1.0)
    looks(0.0)
    refused = looks()
    bpy.data.objects.remove(bpy.data.objects[f"CL_{other}"], do_unlink=True)
    gone = looks()
    held(
        "what cannot be taken is said and put back",
        refused_in_words=bool(refused.get("refused")) and first in refused["refused"][0],
        deleted_curve_put_back=bool(gone.get("refused")) and f"CL_{other}" in bpy.data.objects,
        folder_untouched=N.state(working) == state,
        curves_are_the_folders=_curve_is(line(first)) and _curve_is(line(other)),
        nothing_more_to_take=looks() == {},
    )
    found["refused"] = refused.get("refused", []) + gone.get("refused", [])

    check_cables_and_plants(working, out, found, held, looks, first, twin, s)

    # everything taken back
    while table.journal(working):
        table.back(working)
    took = looks()
    left = [obj.name for obj in bpy.data.objects if obj.get("bower_kind") in ("cable", "plant")]
    held(
        "taking every change back gives the lines that were begun with",
        taken=took.get("took") == "folder",
        timber_as_begun=(working / "centrelines.json").read_bytes() == began["centrelines.json"],
        structure_as_begun=(working / "structure.json").read_bytes() == began["structure.json"],
        no_cable_or_plant_left_drawn=left == [],
        curves_are_the_folders=all(_curve_is(m) for m in table.read(working).lines),
        painted_as_said=_painted_as_said(N.read(working)) == [],
        says_what_it_said=_tally(N.read(working)) == found["opened"],
    )
    check_willows_windowless(working, willows, out, found, held, clock)
    if site:
        check_site(site, out, held)
        found["pictures"] = site.get("pictures", [])
    found["longest_follow_s"] = round(T._STATE["longest_s"], 3)
    found["held"] = all(step["held"] for step in found["steps"])
    return found


def check_cables_and_plants(working: Path, out: Path, found: dict, held, looks, line_id: str, twin: str | None, s) -> None:
    """Windowless: a cable strung and a plant planted by the hand's own operators, the plants' voice answering while the table keeps going, the cable following its line, put back when moved, and taken away under its plant."""
    import bpy

    from bower import blender_scene as bs
    from bower import blender_table as T
    from bower import notes as N
    from bower import table

    missing = _plants_missing()
    if missing:
        held("the plants' voice can be run here", runs=" ".join(missing))
        return

    def pick(name: str) -> None:
        for obj in bpy.context.view_layer.objects:
            if obj is not None:
                obj.select_set(False)
        obj = bpy.data.objects[name]
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj

    def wait_for_plants(log: dict) -> dict:
        """Step the table by its own looks, really waiting between them, until the plants' answer for the folder as it stands is painted."""
        began, slowest, looked = time.perf_counter(), 0.0, 0
        while time.perf_counter() - began < VOICE_WAIT_S:
            at = time.perf_counter()
            looks(0.1)
            slowest, looked = max(slowest, time.perf_counter() - at), looked + 1
            said = N.read(working)
            if N.fresh(working, said) and said.get("voices", {}).get("plants", {}).get("answered"):
                break
            time.sleep(0.05)
        log.update(waited_s=round(time.perf_counter() - began, 3), looks=looked, slowest_look_s=round(slowest, 3))
        return N.read(working)

    # a cable strung along a line by the hand's operator, with the panel's defaults
    pick(f"CL_{line_id}")
    done = bpy.ops.bower.table_string(side=table.CABLE_DEFAULTS["side"], off_m=table.CABLE_DEFAULTS["off_m"], diameter_mm=table.CABLE_DEFAULTS["diameter_mm"])
    now = table.read(working)
    cable_id = table.journal(working)[-1].get("cable")
    cable = next((c for c in now.cables if c.get("id") == cable_id), {})
    copies = [other for other, _ in now.made["table"]["copies"].get(cable_id, [])]
    copy = next((c for c in now.cables if c.get("id") in copies), {})
    beside = {c: _beside(c, now) for c in [cable_id] + copies}
    obj = bpy.data.objects.get(f"CB_{cable_id}")
    held(
        "a cable strung by the hand's operator is in the folder and drawn beside its line",
        finished=done == {"FINISHED"},
        in_the_folder=cable.get("line") == line_id and table.journal(working)[-1]["by"] == "hand",
        its_copy_on_the_copy_line=twin is None or copy.get("line") == twin,
        standing_says_the_defaults_are_a_guess=cable.get("standing", {}).get("status") == "guess",
        drawn_with_its_copies=all(bpy.data.objects.get(f"CB_{c}") is not None for c in [cable_id] + copies),
        tagged=obj is not None and obj.get("bower_kind") == "cable" and obj.get("bower_line") == line_id and obj.get("bower_module") != "",
        drawn_as_thick_as_the_table_draws_it=obj is not None and (obj.get("bower_drawn_diameter_mm") == round(T.LEAST_RADIUS_M * 2000.0, 3) if T.LEAST_RADIUS_M * 2000.0 > cable.get("diameter_mm", 0) else "bower_drawn_diameter_mm" not in obj),
        lies_beside_its_line=all(ok for ok, _ in beside.values()),
        pickable=obj is not None and not obj.hide_select,
        painted_as_said=_painted_as_said(N.read(working)) == [],
    )
    found["cable"] = {"id": cable_id, "copies": copies, "furthest_past_its_radius_m": {c: past for c, (_, past) in beside.items()}}

    # a plant planted to climb it, by the hand's operator: the plants' voice answers later, and the table does not wait
    pick(f"CB_{cable_id}")
    began = time.perf_counter()
    done = bpy.ops.bower.table_plant(taxon=TAXA[0])
    in_s = time.perf_counter() - began
    plant = table.read(working).plants[-1] if table.read(working).plants else {}
    before = N.read(working)
    asking = dict(T._STATE["running"])
    waiting = {}
    after = wait_for_plants(waiting)
    answer = [t for t in T._STATE["took"] if t.get("took") == "answer"]
    paint = after["paint"].get(cable_id, {}).get("says", "")
    held(
        "a plant planted by the hand's operator is answered by the plants' voice without the table waiting",
        finished=done == {"FINISHED"},
        planted_in_the_bed_of_the_module=plant.get("taxon") == TAXA[0] and plant.get("climbs") == [cable_id] and plant.get("bed") in {b["id"] for b in table.read(working).beds} and plant.get("id", "").startswith(obj.get("bower_module", "?") + ".p"),
        drawn=bpy.data.objects.get(f"PLT_{plant.get('id')}") is not None and bpy.data.objects[f"PLT_{plant.get('id')}"].get("bower_taxon") == TAXA[0],
        notes_said_not_answered_at_first=before.get("voices", {}).get("plants", {}).get("answered") is False and any(n["check"] == "voice.plants" and n["says"] == "unknown" for n in before["notes"]),
        voice_was_asked=bool(asking),
        operator_did_not_wait=in_s < HELD_UP_S,
        answered=after.get("voices", {}).get("plants", {}).get("answered") is True and N.fresh(working, after),
        no_look_held_the_table_up=waiting["slowest_look_s"] < HELD_UP_S,
        answer_recorded=bool(answer) and answer[-1]["after_change_s"] is not None,
        cable_painted=bool(paint),
        painted_as_said=_painted_as_said(after) == [],
    )
    found["plant"] = {"id": plant.get("id"), "operator_s": round(in_s, 3), "its_look_took_s": before.get("took_s"), **waiting, "answer": answer[-1] if answer else None, "cable_says": paint, "notes": [n["text"] for n in after["notes"] if n["check"].startswith("plants.")]}
    found["pictures"] = [Path(_picture_cable(out, table.read(working), cable)).name]

    # the line the cable is strung on moved by the hand: the cable goes with it
    line_obj = bpy.data.objects[f"CL_{line_id}"]
    was = [tuple(p) for p in T.points_of(cable_id)]
    _shift(line_obj, 2, (0.0, 0.0, 0.2))
    looks(0.0)
    took = looks()
    now = table.read(working)
    beside = {c: _beside(c, now) for c in [cable_id] + copies}
    held(
        "a cable goes with its line",
        taken=took.get("took") == "hand" and cable_id in took.get("cables", []) and all(c in took.get("cables", []) for c in copies),
        not_redrawn_where_nothing_changed=set(took.get("cables", [])) == {cable_id, *copies},
        moved=bool(max(abs(a - b) for p, q in zip(was, T.points_of(cable_id)) for a, b in zip(p, q)) > 0.05),
        lies_beside_its_line=all(ok for ok, _ in beside.values()),
    )
    found["after_line_moved"] = {"took": took, "waiting": {}}
    wait_for_plants(found["after_line_moved"]["waiting"])

    # a cable moved in Blender, and a plant deleted, are put back from the folder
    state = N.state(working)
    bpy.data.objects[f"CB_{cable_id}"].location = (0.3, 0.0, 0.0)
    bpy.data.objects.remove(bpy.data.objects[f"PLT_{plant['id']}"], do_unlink=True)
    took = looks()
    held(
        "a cable moved and a plant deleted in Blender are put back",
        said=any(cable_id in r for r in took.get("refused", [])) and any(plant["id"] in r for r in took.get("refused", [])),
        cable_back_beside_its_line=_beside(cable_id, table.read(working))[0],
        plant_back=bpy.data.objects.get(f"PLT_{plant['id']}") is not None,
        folder_untouched=N.state(working) == state,
        painted_as_said=_painted_as_said(N.read(working)) == [],
    )

    # the cable taken away by the hand's operator with the plant still on it: not refused, told as a fault
    pick(f"CB_{cable_id}")
    done = bpy.ops.bower.table_unstring()
    now, said = table.read(working), N.read(working)
    held(
        "a cable taken away under its plant is not refused, and the notes say what is wrong",
        finished=done == {"FINISHED"},
        gone_with_its_copies=not any(c.get("id") in [cable_id] + copies for c in now.cables),
        not_drawn=all(bpy.data.objects.get(f"CB_{c}") is None for c in [cable_id] + copies),
        plant_left=any(p.get("id") == plant["id"] for p in now.plants),
        a_fault_note_about_the_plant=any(n["check"] == "file.sound" and n["says"] == "no" and plant["id"] in n["about"] for n in said["notes"]),
    )
    found["unstrung"] = [n["text"] for n in said["notes"] if n["check"] == "file.sound"]
    wait_for_plants({})


# --- trees trained along the timber: a working copy of the crossed willows ---------------------


def willows_copy(working: Path, frozen: Path) -> Path:
    """A fresh working copy of the crossed willows beside the grove's working copy: a new folder each run, so nothing of an earlier run is changed."""
    sys.path.insert(0, str(REPO))
    from bower import table

    stamp = time.strftime("%Y%m%d-%H%M%S")
    there = working.parent / f"{working.name}-willows-{stamp}"
    n = 2
    while there.exists():
        there, n = working.parent / f"{working.name}-willows-{stamp}-{n}", n + 1
    table.start(frozen, there)
    return there


def _verts(obj):
    import numpy as np

    verts = np.empty(len(obj.data.vertices) * 3)
    obj.data.vertices.foreach_get("co", verts)
    world = np.asarray(obj.matrix_basis)
    return verts.reshape(-1, 3) @ world[:3, :3].T + world[:3, 3]


def _stem_beside(member_id: str, s) -> tuple[bool, float, float]:
    """Whether a stem's tube is a tube about the stem's centre as the structure works it out at the thickness it is drawn at, and its radius as drawn (mm, from the furthest vertex), and the furthest any vertex is off that radius."""
    import bpy
    import numpy as np

    from bower import structure

    obj = bpy.data.objects.get(f"LM_{member_id}")
    member = next((m for m in s.living_members if m.get("id") == member_id), None)
    if obj is None or member is None:
        return False, float("nan"), float("inf")
    d = obj.get("bower_diameter_mm", obj.get("bower_drawn_diameter_mm"))
    centre = np.asarray([p for _, p, _ in structure.stem_points(s, member, d if "bower_diameter_mm" in obj else 0.0, 0.004)])
    verts = _verts(obj)
    nearest = np.sqrt(((verts[:, None, :] - centre[None, :, :]) ** 2).sum(axis=2).min(axis=1))
    off = float(np.abs(nearest - d / 2000.0).max())
    return off <= 1e-3, round(float(nearest.max()) * 2000.0, 2), round(off, 6)


def _bark_off_face(member_id: str, s) -> float:
    """How far the stem's bark, as drawn, is from where its face and gap put it: the nearest of its tube's points to its timber's face, less the gap the member is given. Nought where it lies on its face."""
    import bpy
    import numpy as np

    from bower import structure

    obj = bpy.data.objects[f"LM_{member_id}"]
    member = next(m for m in s.living_members if m.get("id") == member_id)
    line = structure.as_filed(next(m for m in s.lines if m.id == member["along"]))
    way, sign = structure.SIDES[member["side"]]
    half = (line.depth if way == "depth" else line.width) / 2.0
    stations = [line.path.station_at(line.path.length * j / 799) for j in range(800)]
    points = np.asarray([st.point for st in stations])
    axes = np.asarray([st.depth_axis if way == "depth" else st.width_axis for st in stations])
    verts = _verts(obj)
    near = ((verts[:, None, :] - points[None, :, :]) ** 2).sum(axis=2).argmin(axis=1)
    out = sign * ((verts - points[near]) * axes[near]).sum(axis=1) - half - member["gap_m"]
    return round(float(out.min()), 6)


def _band(bond_id: str) -> tuple:
    """Where a bond's band is drawn: the middle of its points, and its inside radius (the nearest any point is to its axis through that middle)."""
    import bpy
    import numpy as np

    verts = _verts(bpy.data.objects[f"BD_{bond_id}"])
    middle = (verts.min(axis=0) + verts.max(axis=0)) / 2.0
    return tuple(round(float(c), 5) for c in middle), verts


def _ends_m(working: Path, bond_id: str) -> list:
    """A bond's two ends as the structure file has them (worked out on every write, at the stocks' thickness)."""
    record = json.loads((working / "structure.json").read_text(encoding="utf-8"))
    return next(b for b in record.get("bonds", []) if b["id"] == bond_id)["ends_m"]


def _middle(ends) -> tuple:
    return tuple((a + b) / 2.0 for a, b in zip(*ends))


def _near(a, b, within: float = 1e-3) -> bool:
    return max(abs(x - y) for x, y in zip(a, b)) <= within


def hand_written_notes(working: Path) -> dict:
    """What the plant side would say of the stems in a year, written by hand into the notes beside the working copy, as the plants' voice is to write it: LM.A 80 mm by year 10, as grown; LM.B as bought at year 0 and not known at year 10; paint and a note with its evidence (`more`) for year 10, and a note for year 5."""
    from bower import notes as N

    said = N.read(working)
    said["stems"] = {**(said.get("stems") or {}), "LM.A": {"y10": {"low_mm": 80, "high_mm": 110, "from": "grown"}}, "LM.B": {"y0": {"low_mm": None, "high_mm": None, "from": "stock"}, "y10": {"low_mm": None, "high_mm": None, "from": None}}}
    said["paint_by_phase"] = {**(said.get("paint_by_phase") or {}), "y10": {"LM.A": {"step_m": 0.45, "says": "ffffffcc"}, "BD.1": {"step_m": 0, "says": "c"}}}
    said["notes"] = said["notes"] + [
        {"check": "hand.written", "about": ["LM.A"], "says": "costs", "text": "Written by hand for the check: said of year 10.", "figures": {}, "rests_on": [], "moves": [], "guess": True, "phase": "y10", "more": ["The first sentence of what it rests on, written by hand.", "And a second, long enough that the panel has to wrap it over more than one line to fit it in."]},
        {"check": "hand.written", "about": ["LM.B"], "says": "unknown", "text": "Written by hand for the check: said of year 5.", "figures": {}, "rests_on": [], "moves": [], "guess": True, "phase": "y5"},
    ]
    (working / "notes.json").write_text(json.dumps(said, indent=1) + "\n", encoding="utf-8")
    return said


def check_willows_windowless(working: Path, frozen: Path, out: Path, found: dict, held, clock: list) -> None:
    """Windowless: the crossed willows' two stems and their bond drawn on their faces, following their ribs, put back when moved, shown at year 10 as thick as the notes say and at stock size where they do not, trained, bonded, untrained and taken back by the hand's own operators."""
    import bpy

    from bower import blender_table as T
    from bower import notes as N
    from bower import table

    scene = bpy.context.scene
    willows = willows_copy(working, frozen)
    found["willows"] = {"working": str(willows)}
    began = {name: (willows / name).read_bytes() for name in ("structure.json", "centrelines.json")}

    def looks(wait: float = 0.5) -> dict:
        clock[0] += wait
        return T.follow(scene, now=clock[0])

    def pick(*names: str) -> None:
        for obj in bpy.context.view_layer.objects:
            obj.select_set(False)
        for name in names:
            bpy.data.objects[name].select_set(True)
        bpy.context.view_layer.objects.active = bpy.data.objects[names[0]]

    def on_faces(s, ids=("LM.A", "LM.B")) -> dict:
        return {m: _bark_off_face(m, s) for m in ids}

    opened = T.open_table(scene, willows)
    s = table.read(willows)
    stems, bond = [bpy.data.objects.get(f"LM_{m}") for m in ("LM.A", "LM.B")], bpy.data.objects.get("BD_BD.1")
    beside, faces = {m: _stem_beside(m, s) for m in ("LM.A", "LM.B")}, on_faces(s)
    ends, (band, _) = _ends_m(willows, "BD.1"), _band("BD.1")
    held(
        "willows: the two stems and the bond are drawn",
        stems_drawn=all(o is not None and o.get("bower_kind") == "stem" and o.users_collection[0].name == "59_STEMS" for o in stems),
        bond_drawn=bond is not None and bond.get("bower_kind") == "bond" and bond.users_collection[0].name == "59_BONDS" and bond.get("bower_joins") == "LM.A,LM.B",
        first_year_shown=T._STATE["year"] == "y0",
        at_the_stocks_thickness=all(o.get("bower_diameter_mm") == 30.0 for o in stems if o is not None),
        thickness_not_known_is_told=sorted(T._STATE["unsized"]) == ["LM.A", "LM.B"],
        tubes_about_their_centres=all(ok for ok, _, _ in beside.values()),
        bark_on_its_face=all(abs(v) <= 1e-3 for v in faces.values()),
        bond_where_the_stems_cross=_near(band, _middle(ends)),
        painted_as_said=_painted_as_said(opened) == [],
        nothing_to_take=looks().get("took") in (None, "voice"),  # a voice may answer meanwhile: nothing else is to be taken
    )
    found["willows"].update(opened=_tally(opened), tubes=beside, bark_off_face_m=faces, bond_middle=band, bond_ends_m=ends)

    done = bpy.ops.bower.table_show(about="LM.A,BD.1")
    picked = sorted(o.name for o in bpy.context.view_layer.objects if o.select_get())
    held("willows: Show picks a stem and a bond", finished=done == {"FINISHED"}, picked=picked == ["BD_BD.1", "LM_LM.A"])

    check_paint_by(willows, found, held, looks)
    check_offers(willows, found, held, looks)

    # a hand nudges the top of rib R.A: its stem and the bond go with it, the other stem does not
    was_a, was_b = T.points_of("LM.A"), T.points_of("LM.B")
    _shift(bpy.data.objects["CL_R.A"], 1, (0.1, 0.0, 0.0))
    looks(0.0)
    took = looks()
    s = table.read(willows)
    ends, (band, _) = _ends_m(willows, "BD.1"), _band("BD.1")
    held(
        "willows: nudging a rib moves its stem and the bond",
        taken=took.get("took") == "hand" and "R.A" in took.get("lines", []),
        its_stem_redrawn=took.get("stems") == ["LM.A"],
        the_bond_redrawn=took.get("bonds") == ["BD.1"],
        stem_moved=max(abs(a - b) for p, q in zip(was_a, T.points_of("LM.A")) for a, b in zip(p, q)) > 0.05,
        other_stem_stayed=T.points_of("LM.B") == was_b,
        tube_about_its_centre=_stem_beside("LM.A", s)[0],
        bark_still_on_its_face=abs(_bark_off_face("LM.A", s)) <= 1e-3,
        bond_where_the_stems_now_cross=_near(band, _middle(ends)),
        painted_as_said=_painted_as_said(N.read(willows)) == [],
    )
    found["willows"]["after_nudge"] = {"took": took, "bond_middle": band, "bond_ends_m": ends}

    # a stem moved and a bond deleted by hand are put back
    state = N.state(willows)
    bpy.data.objects["LM_LM.A"].location = (0.0, -0.3, 0.0)
    bpy.data.objects.remove(bpy.data.objects["BD_BD.1"], do_unlink=True)
    took = looks()
    held(
        "willows: a stem moved and a bond deleted in Blender are put back",
        said=any("LM.A" in r for r in took.get("refused", [])) and any("BD.1" in r for r in took.get("refused", [])),
        stem_back=_stem_beside("LM.A", table.read(willows))[0] and tuple(bpy.data.objects["LM_LM.A"].location) == (0.0, 0.0, 0.0),
        bond_back=bpy.data.objects.get("BD_BD.1") is not None and _near(_band("BD.1")[0], _middle(_ends_m(willows, "BD.1"))),
        folder_untouched=N.state(willows) == state,
        painted_as_said=_painted_as_said(N.read(willows)) == [],
    )

    # a line added to the record beside the folder: the table looks again, as for a change to the structure
    state = N.state(willows)
    table.record(willows, {"on": "2029-06-12", "about": "LM.A", "at_m": 1.2, "diameter_mm": 41, "by": "tape"})
    took = looks()
    held(
        "willows: a new line in the record is noticed and the checks look again",
        taken=took.get("took") == "record",
        notes_fresh_for_the_record=N.fresh(willows) and T._STATE["notes"].get("record_of") == N.record_state(willows),
        structure_untouched=N.state(willows) == state,
        nothing_more_to_take=looks() == {},
    )

    # a stem trained against its line, by another program: drawn in the order it grows
    table.train(willows, "LM.back", "PL.B", "R.B", by="agent", from_m=3.0, to_m=0.5, side="depth+", gap_m=0.0)
    took = looks()
    record = json.loads((willows / "structure.json").read_text(encoding="utf-8"))
    filed = next(m for m in record["living_members"] if m["id"] == "LM.back")["points_m"]
    drawn = T.points_of("LM.back")
    held(
        "willows: a stem trained against its line is drawn from where it starts, the way it grows",
        taken=took.get("took") == "folder" and "LM.back" in took.get("stems", []),
        starts_where_the_file_says=_near(drawn[0], filed[0], 2e-3) and _near(drawn[-1], filed[-1], 2e-3),
        runs_down_the_rib=drawn[0][2] > drawn[-1][2],
        on_its_face=abs(_bark_off_face("LM.back", table.read(willows))) <= 1e-3,
    )
    table.back(willows)
    took = looks()
    held("willows: and taken back", gone=bpy.data.objects.get("LM_LM.back") is None and took.get("took") == "folder")

    # year 10, with what the plant side would say of it written by hand into the notes
    y0_a, y0_band = T.points_of("LM.A"), _band("BD.1")
    said = hand_written_notes(willows)
    notes_before, journal_before, running_before = (willows / "notes.json").read_bytes(), len(table.journal(willows)), set(T._STATE["running"])
    done = bpy.ops.bower.table_year(phase="y10")
    s = table.read(willows)
    a, b = bpy.data.objects["LM_LM.A"], bpy.data.objects["LM_LM.B"]
    beside, faces = {m: _stem_beside(m, s) for m in ("LM.A", "LM.B")}, on_faces(s)
    out_by = sum(((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 + (p[2] - q[2]) ** 2) ** 0.5 for p, q in zip(y0_a, T.points_of("LM.A"))) / len(y0_a)
    band, verts = _band("BD.1")
    held(
        "willows: year 10 draws a stem thicker where the notes say so, and at its stock where they do not",
        finished=done == {"FINISHED"},
        year_shown=T._STATE["year"] == "y10" and scene.bower_table_year == "y10",
        said_thickness_drawn=a.get("bower_diameter_mm") == 80.0 and abs(beside["LM.A"][1] - 80.0) < 0.5,
        not_known_at_stock=b.get("bower_diameter_mm") == 30.0 and abs(beside["LM.B"][1] - 30.0) < 0.5,
        not_known_is_told=T._STATE["unsized"] == ["LM.B"],
        tubes_about_their_centres=all(ok for ok, _, _ in beside.values()),
        bark_stays_on_its_face=all(abs(v) <= 1e-3 for v in faces.values()),
        centre_moved_out_by_the_thickening=abs(out_by - 0.025) < 1e-3,
        bond_moved_with_the_thicker_stem=bool(verts.size) and not _near(band, y0_band[0], 1e-4),
        bond_sized_to_the_thicker_stem=abs(T._STATE["bonds"]["BD.1"][2] - T.BOND_BAND["clear"] * 0.04) < 1e-6,
        paint_for_the_year="c" in T.year_paint(said)["LM.A"]["says"] and T._STATE["painted"].get("LM.A") == T.year_paint(said)["LM.A"]["says"] and T._STATE["painted"].get("BD.1") == T.year_paint(said)["BD.1"]["says"],  # the year's paint merged with what the checks paint, most pressing kept
        painted_as_said=_painted_as_said(said) == [],
        notes_of_that_year_listed=[n["text"] for n in T.shown_notes(said) if n["check"] == "hand.written"] == ["Written by hand for the check: said of year 10."],
        where_each_thickness_comes_from=T._STATE["sources"] == {"LM.A": "as grown by the simulator, a guess", "LM.B": T.NOT_KNOWN_WORDS},
        no_check_asked=(willows / "notes.json").read_bytes() == notes_before and len(table.journal(willows)) == journal_before and set(T._STATE["running"]) == running_before,
    )
    found["willows"]["year_10"] = {"tubes": beside, "bark_off_face_m": faces, "centre_moved_out_m": round(out_by, 5), "bond_middle": band, "unsized": T._STATE["unsized"]}

    done = bpy.ops.bower.table_year(phase="y5")
    held(
        "willows: a year nothing is said of draws every stem at its stock, and says so",
        finished=done == {"FINISHED"},
        at_stock=all(bpy.data.objects[f"LM_{m}"].get("bower_diameter_mm") == 30.0 for m in ("LM.A", "LM.B")),
        told=sorted(T._STATE["unsized"]) == ["LM.A", "LM.B"],
        notes_of_that_year_listed=[n["text"] for n in T.shown_notes(said) if n["check"] == "hand.written"] == ["Written by hand for the check: said of year 5."],
    )
    noted = next(n for n in said["notes"] if n.get("more"))
    hidden = T.evidence(noted)
    done = bpy.ops.bower.table_show(about="LM.A", note=T.note_key(noted))
    held(
        "willows: a note's evidence is listed only once the note is chosen",
        not_before=hidden == [],
        after=done == {"FINISHED"} and T.evidence(noted) == noted["more"],
        not_for_another_note=all(T.evidence(n) == [] for n in said["notes"] if n is not noted),
    )
    bpy.ops.bower.table_year(phase="y0")
    held(
        "willows: back at year 0 the stems are where they began, and a stem said to be as bought is known",
        same=_near([c for p in T.points_of("LM.A") for c in p], [c for p in y0_a for c in p], 1e-6),
        as_bought_is_known=T._STATE["unsized"] == ["LM.A"] and T._STATE["sources"] == {"LM.A": T.NOT_KNOWN_WORDS, "LM.B": "as bought"},
        drawn_at_stock=all(bpy.data.objects[f"LM_{m}"].get("bower_diameter_mm") == 30.0 for m in ("LM.A", "LM.B")),
    )

    # a tree trained along a line by the hand's operator, with its dialog's fields given
    pick("CL_R.A")
    done = bpy.ops.bower.table_train(taxon="salix-alba", bed="bed.A", side="depth+", gap_m=0.0, stock_diameter_mm=30.0, stock_length_m=3.5, stock_age_years=3, counts_mm=80.0, counts_by="y10")
    s, journal = table.read(willows), table.journal(willows)
    member = next((m for m in s.living_members if m.get("along") == "R.A" and m.get("side") == "depth+"), {})
    held(
        "willows: a tree trained by the hand's operator is planted, trained and drawn on its face",
        finished=done == {"FINISHED"},
        planted_and_trained=[e["did"] for e in journal[-2:]] == ["plant", "train"] and all(e["by"] == "hand" for e in journal[-2:]),
        member=member.get("id") == "LM.R.A" and member.get("counts", {}).get("diameter_mm") == 80.0 and member.get("counts", {}).get("by") == "y10",
        stock=next((p for p in s.plants if p.get("id") == member.get("plant")), {}).get("stock", {}).get("diameter_mm") == 30.0,
        drawn=bpy.data.objects.get("LM_LM.R.A") is not None,
        on_its_face=bpy.data.objects.get("LM_LM.R.A") is not None and abs(_bark_off_face("LM.R.A", s)) <= 1e-3,
    )

    # the bond taken away and made again by the hand's operators, where the two stems come closest
    pick("BD_BD.1")
    gone = bpy.ops.bower.table_unbond()
    unbonded = bpy.data.objects.get("BD_BD.1") is None
    pick("LM_LM.A", "LM_LM.B")
    done = bpy.ops.bower.table_bond(how="crossed", held_by="tied", bark="left", plan="held@y0,grown_over@y5,tested@y10", test="the two stems pulled apart square to the face")
    record = json.loads((willows / "structure.json").read_text(encoding="utf-8"))
    made = next((b for b in record.get("bonds", []) if b["id"] == "BD.1"), {})
    held(
        "willows: a bond taken away and made again by the hand's operators, where the stems come closest",
        unbonded=gone == {"FINISHED"} and unbonded,
        finished=done == {"FINISHED"},
        joins_the_two=[j.get("living") for j in made.get("joins", [])] == ["LM.A", "LM.B"],
        barks_touch_there=made.get("gap_mm") is not None and abs(made["gap_mm"]) <= 0.5,
        plan_as_given=[p["state"] for p in made.get("plan", [])] == ["held", "grown_over", "tested"] and "test" in made.get("plan", [{}])[-1],
        drawn=bpy.data.objects.get("BD_BD.1") is not None and _near(_band("BD.1")[0], _middle(made.get("ends_m") or [[0, 0, 0], [9, 9, 9]])),
    )
    found["willows"]["bond_made"] = {k: made.get(k) for k in ("joins", "gap_mm", "angle_deg", "ends_m")}

    # a stem untrained by the hand's operator, and taken back
    pick("LM_LM.B")
    done = bpy.ops.bower.table_untrain()
    said = N.read(willows)
    untrained = {"stem_gone": bpy.data.objects.get("LM_LM.B") is None, "bond_not_drawn": bpy.data.objects.get("BD_BD.1") is None}
    fault = any(n["check"] == "file.sound" and "BD.1" in n["about"] for n in said["notes"])
    back = bpy.ops.bower.table_back()
    took = looks()
    held(
        "willows: a stem untrained, and taken back",
        finished=done == {"FINISHED"} and back == {"FINISHED"},
        stem_gone_and_its_bond_not_drawn=all(untrained.values()),
        the_notes_say_the_bond_has_lost_its_stem=fault,
        taken_back=took.get("took") == "folder" and "LM.B" in took.get("stems", []) and "BD.1" in took.get("bonds", []),
        drawn_again=bpy.data.objects.get("LM_LM.B") is not None and bpy.data.objects.get("BD_BD.1") is not None and _stem_beside("LM.B", table.read(willows))[0],
    )

    check_years_and_sensors(willows, found, held, looks)
    check_hand_lines(willows, found, held, looks, pick)

    while table.journal(willows):
        table.back(willows)
    took = looks()
    held(
        "willows: taking every change back gives the willows begun with",
        taken=took.get("took") == "folder",
        structure_as_begun=(willows / "structure.json").read_bytes() == began["structure.json"],
        timber_as_begun=(willows / "centrelines.json").read_bytes() == began["centrelines.json"],
        stems_and_bond_drawn=sorted(o.name for o in bpy.data.objects if o.get("bower_kind") in ("stem", "bond") and o.get("bower_structure") == s.name) == ["BD_BD.1", "LM_LM.A", "LM_LM.B"],
        painted_as_said=_painted_as_said(N.read(willows)) == [],
    )


def check_paint_by(willows: Path, found: dict, held, looks) -> None:
    """Windowless: the table opens painting what needs you (no and unknown only); everything, one question, and nothing, each painted as said; left at everything for the stages after."""
    import bpy

    from bower import blender_table as T
    from bower import notes as N

    scene = bpy.context.scene
    said = N.read(willows)
    opened_with = T.paint_mode(scene)
    needs = dict(T._STATE["painted"])
    needs_ok = _painted_as_said(said) == []
    T.paint_by(scene, "all")
    everything = dict(T._STATE["painted"])
    all_ok = _painted_as_said(said) == []
    keys = [key for key, _ in T.paint_choices(said)]
    question = next((k for k in keys if k != "making"), keys[0] if keys else None)
    one = {}
    if question:
        T.paint_by(scene, question)
        one = dict(T._STATE["painted"])
    one_ok = _painted_as_said(said) == []
    T.paint_by(scene, "none")
    nothing = dict(T._STATE["painted"])
    none_ok = _painted_as_said(said) == []
    T.paint_by(scene, "all")
    theirs = (said.get("paint_by_check") or {}).get(question, {})
    held(
        "paint by: what needs you by default, everything, one question, nothing",
        opens_on_what_needs_you=opened_with == "needs",
        needs_shows_no_costs_or_fine=all(set(v) <= {".", "n", "u", ""} for v in needs.values()) and needs_ok,
        everything_shows_costs_where_said=any("c" in v for v in everything.values()) == any("c" in e["says"] for e in T.year_paint(said).values()) and all_ok,
        a_question_to_choose=bool(question),
        one_question_paints_its_own=bool(one) and all(v == (theirs.get(k) or {}).get("says", "") for k, v in one.items()) and one_ok,
        nothing_paints_nothing=all(v == "" for v in nothing.values()) and none_ok,
        questions_listed_by_their_words=all(words and words != key for key, words in T.paint_choices(said)),
    )
    found.setdefault("willows", {})["paint_by"] = {"questions": T.paint_choices(said), "question_tried": question}


def check_offers(willows: Path, found: dict, held, looks) -> None:
    """Windowless: a move a note offers taken by the panel's button and taken back; one the table refuses said in words; the place an offered move is marked and looked at."""
    import bpy

    from bower import blender_table as T
    from bower import notes as N
    from bower import table

    settle(looks)
    said = N.read(willows)
    offers = said.get("offers") or []
    moves = {m.get("n"): m for n in said["notes"] for m in n.get("moves", []) if isinstance(m.get("n"), int)}
    good = next((o for o in offers if "refused" not in o.get("words", "")), None)
    log = found.setdefault("willows", {})["offers"] = {"offered": len(offers), "taken": good and good["n"]}
    place = T.note_place(moves.get(good["n"])) if good else None
    if place is not None:
        bpy.ops.bower.table_look_there(at=T._point_text(place), words=good["words"][:80])
    mark = bpy.data.objects.get(T.MARK)
    journal = len(table.journal(willows))
    done = bpy.ops.bower.table_take(n=good["n"]) if good else None
    entry = table.journal(willows)[-1] if table.journal(willows) else {}
    held(
        "offers: a move a note offers is taken with one click, by the hand",
        offered=bool(offers) and good is not None,
        place_marked=place is not None and mark is not None and not mark.hide_viewport and _near(tuple(mark.location), place, 1e-3),
        finished=done == {"FINISHED"},
        made_and_journalled_by_the_hand=len(table.journal(willows)) == journal + 1 and entry.get("by") == "hand",
        notes_fresh=N.fresh(willows),
    )
    log["took"] = entry.get("did")
    table.back(willows, by="hand")
    looks()
    settle(looks)
    said = N.read(willows)
    offers = said.get("offers") or []
    stale = offers[0]["n"] if offers else None
    table.nudge(willows, "R.A", 1, (0.0, 0.0, 0.01), who="agent")  # another program moves on before the hand clicks: the offer is stale
    state, journal = N.state(willows), len(table.journal(willows))
    refused = bpy.ops.bower.table_take(n=stale) if stale else None
    made = len(table.journal(willows)) != journal
    if made:
        table.back(willows, by="hand")
    held(
        "offers: a move offered before the folder moved on is refused in words, and nothing changes",
        one_to_refuse=stale is not None,
        refused=refused == {"CANCELLED"},
        said_in_words=T._STATE["said"].startswith("Refused:") and "changed" in T._STATE["said"],
        folder_untouched=not made and N.state(willows) == state,
    )
    table.back(willows, by="hand")
    looks()
    log["refusal"] = T._STATE["said"]
    T.mark_at(None)


def check_years_and_sensors(willows: Path, found: dict, held, looks) -> None:
    """Windowless: a rib taken away at year 10 is a ghost in year 10 and itself before, and says when it goes; a sensor put on a rib is a small named mark where it sits; both taken back."""
    import bpy

    from bower import blender_table as T
    from bower import structure, table

    table.stays(willows, "R.B", until="y10", by="agent")
    took = looks()
    bpy.ops.bower.table_year(phase="y10")
    ghost = bpy.data.objects["TM_R.B"].display_type
    other = bpy.data.objects["TM_R.A"].display_type
    when = T.line_when(T._STATE["s"], "R.B")
    bpy.ops.bower.table_year(phase="y0")
    before = bpy.data.objects["TM_R.B"].display_type
    held(
        "years: a rib taken away at year 10 is a ghost in year 10, itself before, and says when it goes",
        taken=took.get("took") == "folder",
        ghost_in_year_10=ghost == "WIRE" and other != "WIRE",
        itself_at_year_0=before != "WIRE",
        says_when=when == "taken away at year 10",
    )
    table.back(willows, by="hand")
    looks()
    table.sense(willows, "S.1", "R.A", "movement", at_m=1.0, by="agent")
    took = looks()
    s = table.read(willows)
    mark = bpy.data.objects.get("SN_S.1")
    sensor = next((x for x in s.sensors if x.get("id") == "S.1"), None)
    held(
        "sensors: a sensor is a small named mark on what it sits on",
        taken=took.get("took") == "folder",
        drawn=mark is not None and mark.get("bower_kind") == "sensor" and mark.show_name and mark.get("bower_on") == "R.A",
        where_it_sits=mark is not None and sensor is not None and _near(tuple(mark.location), structure.sensor_point(s, sensor), 1e-3),
    )
    table.back(willows, by="hand")
    looks()
    held("sensors: taken back, its mark goes", gone=bpy.data.objects.get("SN_S.1") is None)


def check_site(site: dict, out: Path, held) -> None:
    """Windowless: the screen's neighbour (a wall) is a plain pale solid, named, unpicked, unpainted, and its check speaks of it; a span between two lines is a straight taut cable at its diameter, named and pickable; a place is a faint wire box to its headroom, quiet where it is clear and in the colour of what is said where a timber comes into it; then the screen's years, and the seat's, each on one sheet from one camera, worded as the sketch words a year. Each change is taken back."""
    import bpy
    import numpy as np

    from bower import blocks as B
    from bower import blender_structure as BS
    from bower import blender_table as T
    from bower import structure, table

    sys.path.insert(0, str(REPO / "scripts"))
    import table_picture as TP

    screen, seat, scene = site["screen"], site["seat"], bpy.context.scene
    began = {name: (screen / name).read_bytes() for name in ("structure.json", "centrelines.json")}
    clock = [5000.0]

    def looks(wait: float = 0.5) -> dict:
        clock[0] += wait
        return T.follow(scene, now=clock[0])

    T.open_table(scene, screen, ask=False)
    s = T._STATE["s"]
    blocks = T.blocks_of(s)
    wall = bpy.data.objects.get("BLK_WALL")
    corners = B.box(s, blocks[0]) if blocks else []
    said = T.said_of(T._STATE["notes"], "WALL")
    held(
        "neighbours: the screen's wall is a plain pale solid, named, not picked by a click, never painted, and its check speaks of it",
        listed=[b.get("id") for b in blocks] == ["WALL"],
        drawn=wall is not None and wall.get("bower_kind") == "block" and wall.display_type != "WIRE" and wall.show_name,
        where_it_stands=wall is not None and np.allclose(sorted(tuple(v.co) for v in wall.data.vertices), sorted(tuple(c) for c in corners), atol=1e-5),
        not_picked=wall is not None and wall.hide_select,
        pale=wall is not None and tuple(wall.data.materials[0].diffuse_color)[:3] == tuple(round(c, 6) for c in BS.BLOCK_COLOUR) or (wall is not None and np.allclose(tuple(wall.data.materials[0].diffuse_color)[:3], BS.BLOCK_COLOUR, atol=1e-4)),
        never_painted="WALL" not in T._STATE["painted"] and wall is not None and len(wall.data.materials) == 1,
        its_check_speaks=any(check == T.BLOCK_CHECK for check, _, _ in said),
    )

    for folder in (screen, seat):  # before any move: a move by bower/table.py may not yet carry a structure's blocks through
        said = TP.years(folder, site["sheets"] / f"{folder.name}_years.png")
        phases = [p for p, _ in sorted(structure.phase_years(table.read(folder)).items(), key=lambda kv: kv[1])]
        s = table.read(folder)
        site.setdefault("pictures", []).append(said.get("sheet") or said.get("unjoined"))
        held(
            f"years: {folder.name}'s years on one sheet from one camera, each named as the sketch names it",
            sheet=said["sheet"] is not None and Path(said["sheet"]).exists(),
            one_picture_a_year=[y["phase"] for y in said["years"]] == phases and all(Path(y["picture"]).exists() for y in said["years"]),
            one_camera=said["one_camera"],
            worded_as_the_sketch=said["labels"] == [TP.year_label(s, p, phases[k - 1] if k else None) for k, p in enumerate(phases)] and said["labels"][0].startswith("year "),
            neighbours_drawn=(folder != screen) or said["blocks"] == ["BLK_WALL"],
        )
        (out / f"years_{folder.name}.json").write_text(json.dumps(said, indent=1), encoding="utf-8")
    T.open_table(scene, screen, ask=False)

    made = table.span(screen, "P1", 1.5, "P2", 1.5, by="agent")
    took = looks()
    s = table.read(screen)
    cable = next((c for c in s.cables if c.get("kind") == "span"), None)
    obj = bpy.data.objects.get(f"CB_{cable['id']}") if cable else None
    if cable is not None:
        a, b = (np.asarray(next(m for m in s.lines if m.id == end["line"]).path.station_at(end["at_m"]).point) for end in cable["ends"])
        verts = np.asarray([obj.matrix_world @ v.co for v in obj.data.vertices]) if obj else np.zeros((0, 3))
        ab = b - a
        t_ = np.clip(((verts - a) @ ab) / float(ab @ ab), 0.0, 1.0)
        off = np.linalg.norm(verts - (a + t_[:, None] * ab), axis=1) if len(verts) else np.zeros(1)
        r = float(cable["diameter_mm"]) / 2000.0
    held(
        "spans: a cable between two points on two lines is a straight taut line at its diameter, named and pickable",
        made=bool(made) and cable is not None and took.get("took") == "folder",
        drawn=obj is not None and obj.get("bower_cable_kind") == "span" and obj.show_name,
        straight_between_its_ends=cable is not None and obj is not None and bool(np.all(np.abs(off - r) < HAIR_M + 1e-6)),
        pickable=obj is not None and not obj.hide_select,
        says_its_ends=obj is not None and obj.get("bower_ends", "").startswith("P1@"),
    )
    table.back(screen, by="hand")
    looks()
    held("spans: taken back, it goes", gone=cable is None or bpy.data.objects.get(f"CB_{cable['id']}") is None)

    table.place(screen, "SEAT.1", "3.0,-1.2", "1.2x0.6", headroom_m=2.2, note="a bench before the screen", by="agent")
    looks()
    table.place(screen, "PATH.1", "1.45,0.0", "0.6x0.6", note="a way through the screen", by="agent")
    took = looks()
    s, found = table.read(screen), T._STATE["notes"]
    seat_box, path_box = bpy.data.objects.get("PL_SEAT.1"), bpy.data.objects.get("PL_PATH.1")
    clear, blocked = T.place_word(found, "SEAT.1"), T.place_word(found, "PATH.1")
    held(
        "places: a place is a faint wire box to its headroom, not picked by a click, quiet where it is clear and coloured where a timber comes into it",
        drawn=seat_box is not None and path_box is not None and seat_box.display_type == "WIRE" and seat_box.show_name,
        to_its_headroom=seat_box is not None and np.allclose(sorted(tuple(v.co) for v in seat_box.data.vertices), sorted(tuple(c) for c in structure.place_box(s, next(p for p in s.places if p["id"] == "SEAT.1"))), atol=1e-5),
        not_picked=seat_box is not None and seat_box.hide_select and path_box is not None and path_box.hide_select,
        never_solid_in_a_picture=seat_box is not None and not seat_box.visible_shadow,
        clear_is_quiet=clear in (None, "fine") and seat_box is not None and np.allclose(tuple(seat_box.color), BS.PLACE_WIRE, atol=1e-4),
        blocked_is_coloured=blocked in T.SAID and path_box is not None and np.allclose(tuple(path_box.color), T.SAID[blocked], atol=1e-4),
        listed_with_what_is_said=any(check == T.PLACE_CHECK for check, _, _ in T.said_of(found, "PATH.1")),
        taken=took.get("took") == "folder",
    )
    table.back(screen, by="hand")
    table.back(screen, by="hand")
    looks()
    held(
        "places: taken back, their boxes go and the screen is as begun (its neighbours kept)",
        gone=bpy.data.objects.get("PL_SEAT.1") is None and bpy.data.objects.get("PL_PATH.1") is None,
        as_begun=all((screen / name).read_bytes() == data for name, data in began.items()),
    )


def hand_drawn_curve(name: str, points) -> object:
    """A curve drawn by hand, as a person adds one (Add > Curve > Bezier) and puts its points: one Bezier spline through `points`, its handles a third of the way to each neighbour."""
    import bpy
    from mathutils import Vector

    data = bpy.data.curves.new(name, "CURVE")
    data.dimensions = "3D"
    spline = data.splines.new("BEZIER")
    spline.bezier_points.add(len(points) - 1)
    pts = [Vector(p) for p in points]
    for n, (point, p) in enumerate(zip(spline.bezier_points, pts)):
        before, after = pts[max(n - 1, 0)], pts[min(n + 1, len(pts) - 1)]
        way = (after - before) / (6.0 if 0 < n < len(pts) - 1 else 3.0)
        point.co, point.handle_left_type, point.handle_right_type = p, "FREE", "FREE"
        point.handle_left, point.handle_right = p - way, p + way
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def check_hand_lines(willows: Path, found: dict, held, looks, pick) -> None:
    """Windowless: a curve drawn by hand made a line like the line last picked, by the panel's operator; removed again; and a rib that stems hang on refused removal, naming them, then removed with everything on it and taken back."""
    import bpy

    from bower import blender_table as T
    from bower import notes as N
    from bower import table

    pick("CL_R.A")
    looks()  # the table notes the line picked
    points = [(0.6, 0.0, 0.0), (1.0, 0.0, 1.3), (1.2, 0.0, 2.4)]
    hand = hand_drawn_curve("hand curve", points)
    pick(hand.name)
    offered = bpy.ops.bower.table_make_line.poll()
    shape = T.curve_anchors(hand)
    done = bpy.ops.bower.table_make_line()
    s, journal = table.read(willows), table.journal(willows)
    made = journal[-1].get("line") if journal and journal[-1].get("did") == "draw" else None
    line = next((m for m in s.lines if m.id == made), None)
    curve = bpy.data.objects.get(f"CL_{made}")
    held(
        "hand: a curve drawn by hand is made a line like the line last picked",
        last_line_noted=T._STATE["last_line"] == "R.A",
        offered=offered,
        finished=done == {"FINISHED"},
        named_like_it=made == "R.A.h1",
        in_the_folder_by_the_hand=line is not None and journal[-1]["by"] == "hand",
        section_and_word_of_the_line_like=line is not None and (line.width, line.depth, line.family) == next((m.width, m.depth, m.family) for m in s.lines if m.id == "R.A"),
        where_the_hand_drew_it=line is not None and all(_near(a.co, p[0], 1e-4) and _near(a.handle_left, p[1], 1e-4) and _near(a.handle_right, p[2], 1e-4) for a, p in zip(line.path.anchors, shape)),
        hand_curve_gone=bpy.data.objects.get("hand curve") is None,
        drawn_as_its_line_and_picked=curve is not None and bpy.data.objects.get(f"TM_{made}") is not None and bpy.context.view_layer.objects.active == curve,
        a_foot_on_the_ground=any(f.get("line") == made for f in s.feet),
        painted_as_said=_painted_as_said(N.read(willows)) == [],
        nothing_more_to_take=looks().get("took") in (None, "voice"),
    )
    found.setdefault("willows", {})["hand_line"] = {"id": made, "anchors": shape}

    pick(f"CL_{made}")
    done = bpy.ops.bower.table_remove_line()
    held(
        "hand: a line with nothing on it is removed by the panel's operator",
        finished=done == {"FINISHED"},
        gone_from_the_folder=all(m.id != made for m in table.read(willows).lines) and table.journal(willows)[-1]["did"] == "remove",
        not_drawn=bpy.data.objects.get(f"CL_{made}") is None and bpy.data.objects.get(f"TM_{made}") is None,
        nothing_more_to_take=looks().get("took") in (None, "voice"),
    )

    state = N.state(willows)
    pick("CL_R.B")
    refused = bpy.ops.bower.table_remove_line()
    told = T._STATE["refused_remove"] or {}
    held(
        "hand: removing a rib that a stem hangs on is refused, naming what hangs on it",
        refused=refused == {"CANCELLED"},
        folder_untouched=N.state(willows) == state,
        names_them=told.get("line") == "R.B" and "LM.B" in told.get("words", "") and "BD.1" in told.get("words", ""),
        still_drawn=bpy.data.objects.get("CL_R.B") is not None and bpy.data.objects.get("LM_LM.B") is not None,
    )
    found["willows"]["remove_refused"] = told.get("words")
    done = bpy.ops.bower.table_remove_line(take_with=True)
    s = table.read(willows)
    held(
        "hand: and removed with everything on it",
        finished=done == {"FINISHED"},
        rib_stem_and_bond_gone=all(m.id != "R.B" for m in s.lines) and all(m.get("id") != "LM.B" for m in s.living_members) and all(b.get("id") != "BD.1" for b in s.bonds),
        not_drawn=all(bpy.data.objects.get(n) is None for n in ("CL_R.B", "TM_R.B", "LM_LM.B", "BD_BD.1")),
        refusal_cleared=T._STATE["refused_remove"] is None,
        painted_as_said=_painted_as_said(N.read(willows)) == [],
    )
    table.back(willows, by="hand")
    took = looks()
    held(
        "hand: taken back, the rib, its stem and the bond are drawn again",
        taken=took.get("took") == "folder",
        drawn_again=all(bpy.data.objects.get(n) is not None for n in ("CL_R.B", "TM_R.B", "LM_LM.B", "BD_BD.1")),
    )


def check_in_window(working: Path, out: Path, opened: dict, willows: Path = WILLOWS, only_willows: bool = False) -> None:
    """Let the table run by its own heartbeat while a hand's move is made, another program changes the folder, then strings two cables and plants on them; picture the window once the plants' answer is painted. Then open a working copy of the crossed willows at the same table: another program nudges a rib, the willows are pictured at year 0 and, with hand-written notes, at year 10, a stem is untrained and taken back. Say what happened and close."""
    import bpy

    from bower import blender_table as T
    from bower import notes as N
    from bower import structure, table

    s = table.read(working)
    first = s.lines[0].id
    pairs = s.made["table"]["copies"]
    homes = structure.home(s)

    def kin(line_id: str) -> set:
        return {line_id} | {other for other, _ in pairs.get(line_id, [])}

    other = next(m.id for m in s.lines if m.id not in kin(first))
    third = next(m.id for m in s.lines if m.id not in kin(first) | kin(other) and homes.get(m.id, {}).get("id") == homes.get(other, {}).get("id"))
    cables = [f"{other}.c1", f"{third}.c1"]
    modules = [homes[cables_line]["id"] for cables_line in (other, third)]
    plants = [f"{modules[0]}.p1", f"{modules[1]}.p1" if modules[1] != modules[0] else f"{modules[1]}.p2"]
    changes = [
        ["string", str(working), other, f"--id={cables[0]}"],
        ["plant", str(working), plants[0], TAXA[0], T._bed_for(s, other), cables[0]],
        ["string", str(working), third, f"--id={cables[1]}"],
        ["plant", str(working), plants[1], TAXA[1], T._bed_for(s, third), cables[1]],
    ]
    found = {"opened": _tally(opened), "held": False, "stages": [], "answers": []}
    T.paint_by(bpy.context.scene, "all")  # the grove's stages look for the cables' paint, which what-needs-you leaves out where it is fine
    stage = {"at": 7 if only_willows else 0, "since": time.monotonic(), "began": time.monotonic(), "agent": None, "change": 0, "launched": None}  # --only=willows: straight to the willows' stages, the grove's skipped

    def view():
        for window in bpy.context.window_manager.windows:
            for area in window.screen.areas:
                if area.type == "VIEW_3D":
                    return window, area, next(r for r in area.regions if r.type == "WINDOW")
        return None

    def finish(why: str | None = None):
        for name in w.get("hidden", []):  # the scale figure, left out of the pictures, put back
            if name in bpy.data.objects:
                bpy.data.objects[name].hide_viewport = False
        found["held"] = why is None
        if why:
            found["stopped"] = why
        found["took"], found["said"] = T._STATE["took"], T._STATE["said"]
        found["longest_follow_s"] = round(T._STATE["longest_s"], 3)
        (out / "table_check.json").write_text(json.dumps(found, indent=1, default=str), encoding="utf-8")
        print("TABLE " + json.dumps({"held": found["held"], "stages": found["stages"], "stopped": found.get("stopped"), "answers": found["answers"], "longest_follow_s": found["longest_follow_s"]}))
        bpy.ops.wm.quit_blender()

    def launch(args: list) -> None:
        said = open(out / f"other_program_{stage['change'] + 1}.txt", "w", encoding="utf-8")  # what it prints goes to a file: a pipe nobody reads would stop it once full
        stage.update(agent=subprocess.Popen([sys.executable, "-m", "bower.table", *args], cwd=REPO, stdout=said, stderr=subprocess.STDOUT, text=True), launched=time.perf_counter(), said=said)

    def step():
        now = time.monotonic()
        taken = [t["took"] for t in T._STATE["took"]]
        if now - stage["began"] > 240:
            return finish(f"timed out at stage {stage['at']}")
        if stage["at"] == 0 and now - stage["since"] > 1.5:
            missing = _plants_missing()
            if missing:
                return finish(" ".join(missing))
            window, area, region = view()
            obj = bpy.data.objects[f"CL_{first}"]
            with bpy.context.temp_override(window=window, area=area, region=region):
                bpy.context.view_layer.objects.active = obj
                obj.select_set(True)
                bpy.ops.object.mode_set(mode="EDIT")
                bpy.ops.curve.select_all(action="DESELECT")
                point = obj.data.splines[0].bezier_points[2]
                point.select_control_point = point.select_left_handle = point.select_right_handle = True
                bpy.ops.transform.translate(value=(0.25, 0.0, 0.1))  # the operator G runs
            found["stages"].append("a point moved in edit mode with Blender's own move")
            stage.update(at=1, since=now)
        elif stage["at"] == 1 and "hand" in taken:
            found["hand_taken_after_s"] = round(now - stage["since"], 2)
            found["hand_look_s"] = next(t for t in T._STATE["took"] if t["took"] == "hand").get("in_s")
            found["stages"].append("the hand's move was taken")
            stage.update(at=2, since=now, agent=subprocess.Popen([sys.executable, "-m", "bower.table", "nudge", str(working), other, "1", "0.1", "0.0", "0.05"], cwd=REPO, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        elif stage["at"] == 2 and "folder" in taken:
            found["agent_drawn_after_s"] = round(now - stage["since"], 2)
            found["stages"].append("another program's change was drawn")
            window, area, region = view()
            with bpy.context.temp_override(window=window, area=area, region=region):
                bpy.ops.object.mode_set(mode="OBJECT")
                bpy.ops.object.select_all(action="DESELECT")
            stage.update(at=3, since=now)
        elif stage["at"] == 3 and stage["launched"] is None and now - stage["since"] > 0.5:
            launch(changes[stage["change"]])
        elif stage["at"] == 3 and stage["launched"] is not None and stage["agent"].poll() is not None:
            done = stage["agent"]
            stage["said"].close()
            if done.returncode != 0:
                return finish(f"the other program refused {changes[stage['change']][0]}: {Path(stage['said'].name).read_text(encoding='utf-8')[-2000:]}")
            state = N.state(working)
            planted = bool(table.read(working).plants)
            if T._STATE["state"] != state or (planted and T._STATE["heard_of"] != state):
                return 0.05  # the table has not yet drawn it, or the plants' answer for it is not painted yet
            change = changes[stage["change"]]
            answer = next((t for t in reversed(T._STATE["took"]) if t["took"] == "answer" and t["painted_at_s"] >= stage["launched"]), None)
            found["answers"].append({
                "change": " ".join([change[0], *change[2:]]),
                "drawn": True,
                "plants_to_answer": planted,
                "plants_answer_painted_after_launch_s": round(answer["painted_at_s"] - stage["launched"], 3) if answer else None,
                "after_the_table_saw_it_s": answer["after_change_s"] if answer else None,
                "voice_took_s": answer["voice_took_s"] if answer else None,
            })
            found["stages"].append(f"the other program's {change[0]} was drawn" + (" and the plants' answer painted" if planted else ""))
            stage["change"] += 1
            stage["launched"] = None
            stage["since"] = now
            if stage["change"] == len(changes):
                stage.update(at=4, since=now)
        elif stage["at"] == 4 and now - stage["since"] > 0.5:
            T.set_up_views()
            window, area, region = view()
            with bpy.context.temp_override(window=window, area=area, region=region):
                bpy.ops.object.select_all(action="DESELECT")
            T.look_at_points(T.points_of(cables[0]), distance=1.1)  # a usual distance for working on one rib
            stage.update(at=5, since=now)
        elif stage["at"] == 5 and now - stage["since"] > 0.5:
            found["picking"] = _click_near(cables[0], view())
            window, area, region = view()
            with bpy.context.temp_override(window=window, area=area, region=region):
                bpy.ops.object.select_all(action="DESELECT")
            _face_module(homes[other]["id"], s, plants)
            found["painted"] = {cable_id: T._STATE["painted"].get(cable_id) for cable_id in cables}
            found["wrong_paint"] = _painted_as_said(N.read(working))
            found["overlay"] = {"shader": T._OVERLAY["shader_name"], "line_px": T.LINE_PX, "segments": T._OVERLAY["segments"], "drawing": T._OVERLAY["handle"] is not None}
            stage.update(at=6, since=now)
        elif stage["at"] == 6 and now - stage["since"] > 1.0:
            window = bpy.context.window_manager.windows[0]
            with bpy.context.temp_override(window=window):
                bpy.ops.screen.screenshot(filepath=str(out / "table_window.png"))
            found["stages"].append("the window was pictured")
            if found["wrong_paint"] or not all(found["painted"].values()):
                return finish(f"the cables are not painted as the notes say: {found['wrong_paint']}, {found['painted']}")
            if not found["overlay"]["drawing"] or not found["overlay"]["segments"]:
                return finish(f"no line is laid over the cables: {found['overlay']}")
            if T._STATE["longest_s"] > HELD_UP_S:  # told at the end: the willows' stages still run
                found["held_up"] = f"one look on the grove held the table up for {T._STATE['longest_s']:.2f} s"
            stage.update(at=7, since=now)
        elif stage["at"] >= 7:
            return willows_step(now)
        return 0.2

    # the crossed willows, opened at the same table once the grove's stages are done
    w = {"folder": None, "agent": None, "said": None, "was": None}

    def settled() -> bool:
        """Whether the table has drawn the willows as they stand and every voice due has answered for them, or failed for them, with none still running."""
        state = N.state(w["folder"])
        silent = [v for v, said in ((T._STATE["notes"] or {}).get("voices") or {}).items() if not said.get("answered")]
        return T._STATE["state"] == state and (T._STATE["notes"] or {}).get("of") == state and not T._STATE["running"] and (not silent or T._STATE["asked_of"] == state)

    def picture(name: str) -> str:
        window = bpy.context.window_manager.windows[0]
        area = view()[1] if view() else None
        r3d = area.spaces.active.region_3d if area else None
        active = bpy.context.view_layer.objects.active
        found.setdefault("picture_views", {})[name] = {"distance_m": round(r3d.view_distance, 3) if r3d else None, "looking_at": [round(c, 3) for c in r3d.view_location] if r3d else None, "active": active.name if active else None, "selected": [o.name for o in bpy.context.view_layer.objects if o.select_get()]}  # what the view was when pictured, so a picture that does not look as framed can be told from one that was framed so
        with bpy.context.temp_override(window=window):
            bpy.ops.screen.screenshot(filepath=str(out / name))
        found.setdefault("pictures", []).append(str(out / name))
        return name

    def run_op(op, **props):
        window, area, region = view()
        with bpy.context.temp_override(window=window, area=area, region=region):
            return op(**props)

    def pick(*names: str) -> None:
        for obj in bpy.context.view_layer.objects:
            obj.select_set(False)
        for name in names:
            bpy.data.objects[name].select_set(True)
        bpy.context.view_layer.objects.active = bpy.data.objects[names[0]] if names else None

    def willows_step(now: float):
        ws = found.setdefault("willows", {})
        if stage["at"] == 7:
            grove = s.name
            for obj in bpy.data.objects:  # the grove's drawing, out of sight: it is the table's own, and only hidden
                if obj.get("bower_generated") and obj.get("bower_structure") == grove:
                    obj.hide_viewport = True
            w["folder"] = willows_copy(working, willows)
            ws["working"] = str(w["folder"])
            T.open_table(bpy.context.scene, w["folder"])
            T.paint_by(bpy.context.scene, "needs")  # as a person opening the table has it: what needs them
            T.set_up_views()  # flat colours and the sidebar's Table tab, as a person opening the table has them
            pick()
            _face_willows()
            found["stages"].append("the crossed willows were opened at the table")
            stage.update(at=8, since=now)
        elif stage["at"] == 8 and settled() and now - stage["since"] > 0.5:
            drawn = sorted(o.name for o in bpy.data.objects if o.get("bower_kind") in ("stem", "bond") and o.get("bower_structure") == T._STATE["s"].name)
            if drawn != ["BD_BD.1", "LM_LM.A", "LM_LM.B"]:
                return finish(f"the willows' stems and bond are not drawn: {drawn}")
            ws["voices"] = (T._STATE["notes"] or {}).get("voices")
            found["stages"].append("the willows' two stems and bond were drawn")
            w["was"] = (T.points_of("LM.A"), T.points_of("BD.1"))
            w["said"] = open(out / "other_program_willows.txt", "w", encoding="utf-8")
            w["agent"] = subprocess.Popen([sys.executable, "-m", "bower.table", "nudge", str(w["folder"]), "R.A", "1", "0.1", "0.0", "0.0"], cwd=REPO, stdout=w["said"], stderr=subprocess.STDOUT, text=True)
            stage.update(at=9, since=now)
        elif stage["at"] == 9 and w["agent"].poll() is not None and settled():
            w["said"].close()
            if w["agent"].returncode != 0:
                return finish(f"the other program refused to nudge R.A: {Path(w['said'].name).read_text(encoding='utf-8')[-2000:]}")
            moved = max(abs(a - b) for p, q in zip(w["was"][0], T.points_of("LM.A")) for a, b in zip(p, q))
            bond_moved = max(abs(a - b) for a, b in zip(w["was"][1][0], T.points_of("BD.1")[0]))
            ws["after_nudge"] = {"stem_moved_m": round(moved, 4), "bond_moved_m": round(bond_moved, 4)}
            if moved < 0.05 or bond_moved < 0.01:
                return finish(f"nudging R.A did not move its stem and the bond: {ws['after_nudge']}")
            found["stages"].append("another program nudged a rib and its stem and the bond followed")
            run_op(bpy.ops.bower.table_year, phase="y0")
            pick()
            _face_willows()
            stage.update(at=10, since=now)
        elif stage["at"] == 10 and now - stage["since"] > 1.0 and settled():  # the voices have answered: nothing will write the notes again while the hand-written ones are read
            ws["y0"] = {"year": T._STATE["year"], "diameters": dict(T._STATE["diameters"]), "unsized": list(T._STATE["unsized"]), "wrong_paint": _painted_as_said(T._STATE["notes"])}
            w["hidden"] = [o.name for o in bpy.data.objects if o.name.startswith("CTX_scale_figure") and not o.hide_viewport]
            for name in w["hidden"]:  # the scale figure out of the pictures: put back after them
                bpy.data.objects[name].hide_viewport = True
            pick()
            _frame_stems(close=False)
            T.show_table_tab()
            stage.update(at=11, since=now)
        elif stage["at"] == 11 and now - stage["since"] > 0.3:
            ws["sidebar_tab"] = T.show_table_tab()  # a tick after the first: a sidebar just opened takes its tab only once it has drawn
            stage.update(at=12, since=now)
        elif stage["at"] == 12 and now - stage["since"] > 1.0:
            ws["sidebar_tab_pictured"] = T.show_table_tab()
            picture("table_willows_y0.png")
            _frame_stems(close=True)
            stage.update(at=13, since=now)
        elif stage["at"] == 13 and now - stage["since"] > 1.0:
            pick()
            picture("table_willows_y0_close.png")
            found["stages"].append("the willows were pictured at year 0, whole and close at the crossing, with the Table tab open")
            hand_written_notes(w["folder"])
            done = run_op(bpy.ops.bower.table_year, phase="y10")
            ws["y10"] = {"finished": list(done), "year": T._STATE["year"], "diameters": dict(T._STATE["diameters"]), "unsized": list(T._STATE["unsized"]), "drawn_mm": {m: bpy.data.objects[f"LM_{m}"].get("bower_diameter_mm") for m in ("LM.A", "LM.B")}, "wrong_paint": _painted_as_said(T._STATE["notes"])}
            if ws["y10"]["drawn_mm"] != {"LM.A": 80.0, "LM.B": 30.0} or ws["y10"]["unsized"] != ["LM.B"] or ws["y10"]["wrong_paint"]:
                return finish(f"year 10 is not drawn as the hand-written notes say: {ws['y10']}")
            pick()
            _frame_stems(close=False)
            stage.update(at=14, since=now)
        elif stage["at"] == 14 and now - stage["since"] > 1.0:
            picture("table_willows_y10.png")
            _frame_stems(close=True)
            pick()
            stage.update(at=15, since=now)
        elif stage["at"] == 15 and now - stage["since"] > 1.0:
            pick()
            picture("table_willows_y10_close.png")
            found["stages"].append("the willows were pictured at year 10, whole and close, LM.A drawn 80 mm as the notes say and LM.B at its stock")
            pick("LM_LM.B")
            done = run_op(bpy.ops.bower.table_untrain)
            gone = bpy.data.objects.get("LM_LM.B") is None and bpy.data.objects.get("BD_BD.1") is None
            if done != {"FINISHED"} or not gone:
                return finish(f"untraining LM.B did not take it and its bond's drawing away: {done}, {gone}")
            found["stages"].append("LM.B was untrained by the panel's operator")
            run_op(bpy.ops.bower.table_back)
            stage.update(at=16, since=now)
        elif stage["at"] == 16 and settled() and bpy.data.objects.get("LM_LM.B") is not None:
            if bpy.data.objects.get("BD_BD.1") is None:
                return finish("LM.B came back but its bond was not drawn again")
            found["stages"].append("taking it back drew LM.B and the bond again")
            pick("CL_R.A")  # the table notes the line picked at its next tick
            stage.update(at=17, since=now)
        elif stage["at"] == 17 and now - stage["since"] > 0.5:
            if T._STATE["last_line"] != "R.A":
                return finish(f"the table did not note R.A as the line last picked: {T._STATE['last_line']!r}")
            window, area, region = view()
            with bpy.context.temp_override(window=window, area=area, region=region):
                bpy.ops.object.duplicate()  # Shift D, as a hand copies a curve
                bpy.ops.transform.translate(value=(0.7, 0.0, 0.0))
            w["copy"] = bpy.context.view_layer.objects.active.name
            stage.update(at=18, since=now)
        elif stage["at"] == 18 and now - stage["since"] > 0.5:
            copy = bpy.data.objects.get(w["copy"])
            if copy is None or any(k.startswith("bower_") for k in copy.keys()):
                return finish(f"the hand's copy of R.A's curve was not made a plain curve of the hand's: {w['copy']}, {list(copy.keys()) if copy else None}")
            offered = run_op(bpy.ops.bower.table_make_line.poll)
            shape = T.curve_anchors(copy)
            done = run_op(bpy.ops.bower.table_make_line)
            made = table.journal(w["folder"])[-1].get("line")
            line = next((m for m in table.read(w["folder"]).lines if m.id == made), None)
            ws["hand_line"] = {"copy": w["copy"], "offered": offered, "done": list(done), "id": made}
            if not offered or done != {"FINISHED"} or line is None or made != "R.A.h1" or bpy.data.objects.get(w["copy"]) is not None or not all(_near(a.co, p[0], 1e-4) for a, p in zip(line.path.anchors, shape)):
                return finish(f"the hand's copy of a curve was not made a line like R.A: {ws['hand_line']}")
            found["stages"].append("a curve copied by hand (Shift D, moved) was made a line like R.A by the panel's operator")
            stage.update(at=19, since=now)
        elif stage["at"] == 19 and settled() and now - stage["since"] > 0.5:
            _frame_stems(close=False, extra=[a.co for m in T._STATE["s"].lines for a in m.path.anchors])
            picture("table_hand_line.png")
            pick("CL_R.B")
            done = run_op(bpy.ops.bower.table_remove_line)
            told = T._STATE["refused_remove"] or {}
            ws["remove_refused"] = told.get("words")
            if done != {"CANCELLED"} or "LM.B" not in told.get("words", ""):
                return finish(f"removing R.B was not refused naming its stem: {done}, {told}")
            found["stages"].append("removing R.B was refused, naming LM.B and BD.1 that hang on it")
            stage.update(at=20, since=now)
        elif stage["at"] == 20 and now - stage["since"] > 1.0:
            picture("table_remove_refused.png")
            done = run_op(bpy.ops.bower.table_remove_line, take_with=True)
            gone = all(bpy.data.objects.get(n) is None for n in ("CL_R.B", "LM_LM.B", "BD_BD.1"))
            if done != {"FINISHED"} or not gone:
                return finish(f"R.B was not removed with everything on it: {done}, {gone}")
            found["stages"].append("R.B was removed with everything on it by the panel's operator")
            run_op(bpy.ops.bower.table_back)
            stage.update(at=21, since=now)
        elif stage["at"] == 21 and settled() and bpy.data.objects.get("LM_LM.B") is not None:
            found["stages"].append("taking it back drew R.B, LM.B and the bond again")
            said = T._STATE["notes"]
            chosen = next((n for n in said["notes"] if T.note_place(n) is not None and any(isinstance(m.get("n"), int) and "refused" not in m.get("words", "") for m in n.get("moves", []))), None)
            if chosen is None:
                return finish(f"no note offers a move at a place to picture: {[(n['check'], 'at' in n, [m.get('n') for m in n.get('moves', [])]) for n in said['notes']]}")
            w["offer"] = next(m for m in chosen["moves"] if isinstance(m.get("n"), int) and "refused" not in m.get("words", ""))
            pick()
            run_op(bpy.ops.bower.table_show, about=",".join(chosen["about"]), note=T.note_key(chosen))
            pick()
            mark = bpy.data.objects.get(T.MARK)
            ws["offer"] = {"note": chosen["text"][:160], "n": w["offer"]["n"], "at": T.note_place(chosen), "marked": list(mark.location) if mark is not None and not mark.hide_viewport else None}
            if ws["offer"]["marked"] is None:
                return finish(f"the chosen note's place was not marked: {ws['offer']}")
            stage.update(at=22, since=now)
        elif stage["at"] == 22 and now - stage["since"] > 1.0:
            picture("table_willows_offer.png")
            found["stages"].append("a note was chosen and its place marked and looked at")
            journal = len(table.journal(w["folder"]))
            done = run_op(bpy.ops.bower.table_take, n=w["offer"]["n"])
            if done != {"FINISHED"} or len(table.journal(w["folder"])) != journal + 1:
                return finish(f"the offered move {w['offer']['n']} was not taken by its button: {done}, {T._STATE['said']}")
            found["stages"].append(f"offered move {w['offer']['n']} was taken by its button")
            run_op(bpy.ops.bower.table_back)
            stage.update(at=23, since=now)
        elif stage["at"] == 23 and settled() and now - stage["since"] > 0.5:
            found["stages"].append("and taken back")
            if T._STATE["longest_s"] > HELD_UP_S or found.get("held_up"):
                return finish(found.get("held_up") or f"one look held the table up for {T._STATE['longest_s']:.2f} s")
            return finish()
        return 0.1

    def _frame_stems(close: bool, extra=()) -> None:
        """Turn every 3D view to the willows' two stems face on, a quarter turned and a little above, from the side they lie on (depth-, here -y): the whole of both stems, or close at the bond where they cross, near enough that a 30 mm stem and an 80 mm one can be told apart by eye."""
        from mathutils import Vector

        if close:
            middle, distance = tuple(T.points_of("BD.1")[0]), 0.75
        else:
            middle, reach = T._extent([p for m in ("LM.A", "LM.B") for p in T.points_of(m)] + list(extra))
            distance = 2.0 * reach
        way = Vector((0.45, -1.0, 0.22)).normalized()  # from what is looked at to the eye
        for window in bpy.context.window_manager.windows:
            for area in window.screen.areas:
                if area.type == "VIEW_3D":
                    view3d = area.spaces.active.region_3d
                    view3d.view_perspective = "PERSP"
                    view3d.view_rotation = (-way).to_track_quat("-Z", "Y")
                    view3d.view_location, view3d.view_distance = middle, distance
                    area.tag_redraw()

    def _face_willows():
        """Turn every 3D view to the willows from the side their stems lie on (depth-, here -y), a little above and to one side, with nothing picked."""
        from mathutils import Vector

        points = [p for m in ("LM.A", "LM.B") for p in T.points_of(m)] + [a.co for m in T._STATE["s"].lines for a in m.path.anchors]
        middle, reach = T._extent(points)
        way = Vector((-0.30, -1.0, 0.20)).normalized()
        for window in bpy.context.window_manager.windows:
            for area in window.screen.areas:
                if area.type == "VIEW_3D":
                    view3d = area.spaces.active.region_3d
                    view3d.view_perspective = "PERSP"
                    view3d.view_rotation = (-way).to_track_quat("-Z", "Y")
                    view3d.view_location, view3d.view_distance = middle, 1.6 * reach
                    area.tag_redraw()

    def guarded():
        try:
            return step()
        except Exception as error:  # noqa: BLE001
            import traceback

            traceback.print_exc()
            return finish(repr(error))

    bpy.context.preferences.view.show_splash = False
    bpy.app.timers.register(guarded, first_interval=0.5)


if __name__ == "__main__":
    import bpy

    args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    named = dict(a[2:].split("=", 1) for a in args if a.startswith("--") and "=" in a)
    plain = [a for a in args if not a.startswith("--")]
    if len(plain) != 1:
        print("TABLE_FAILED give the working folder")
        sys.exit(1)
    working, frozen, out = Path(plain[0]).resolve(), (Path(named["from"]).resolve() if "from" in named else None), (Path(named["check"]).resolve() if "check" in named else None)
    try:
        opened = begin(working, frozen)
        if out is None:
            from bower import blender_table, table

            print(table.in_words(opened))
            if not bpy.app.background:
                bpy.app.timers.register(blender_table.set_up_views, first_interval=0.5)
        else:
            out.mkdir(parents=True, exist_ok=True)
            willows = Path(named["willows"]).resolve() if "willows" in named else WILLOWS
            if bpy.app.background:
                site = {"screen": Path(named["screen"]).resolve(), "seat": Path(named["seat"]).resolve(), "sheets": out} if "screen" in named and "seat" in named else None
                found = check_windowless(working, out, opened, willows, site, named.get("only", ""))
                (out / "table_check.json").write_text(json.dumps(found, indent=1), encoding="utf-8")
                print("TABLE " + json.dumps({"held": found["held"], "steps": found["steps"], "longest_follow_s": found.get("longest_follow_s")}))
                sys.exit(0 if found["held"] else 1)
            else:
                from bower import blender_table

                bpy.app.timers.register(blender_table.set_up_views, first_interval=0.5)
                check_in_window(working, out, opened, willows, only_willows=named.get("only") == "willows")
    except SystemExit:
        raise
    except Exception as error:  # a windowless Blender would otherwise end with a clean exit code
        import traceback

        traceback.print_exc()
        print("TABLE_FAILED " + repr(error))
        if bpy.app.background:
            sys.exit(1)
