"""A picture of a working copy at the table, for an agent designing there to look at between moves.

    blender --background --factory-startup --python scripts/table_picture.py -- <working folder> --out=<png>
            [--view=<a view id from the structure>] [--phase=<phase id>] [--about=<a thing's id>] [--width=1400]
            [--paint=needs|all|none|<check id>] [--marks] [--note=<n>]
    ... -- <working folder> --years --out=<png> [--view=] [--width=] [--paint=]

Windowless. The folder is drawn and painted as the table in a window draws and paints it
(bower/blender_table.py: the same drawing, the same paint, at the year chosen), without asking
any voice: what the voices last said of the folder as it stands is painted, and where they have
not said anything nothing is. Then one picture is rendered with the Workbench engine:

    --view=<id>     from that view of the structure (its camera, as scripts/draw_structure.py renders it)
    --about=<id>    close on one line, cable, plant, stem or bond, looking across it from outside the structure
    --note=<n>      close on the place of the n-th note in notes.json (1 the first), across --about where given
    neither         the whole structure, a quarter turned and a little above

--paint chooses what is painted, as the panel's Paint by does: needs (the default: only no and
unknown, so costs everywhere do not turn the whole structure gold), all, none, or one check's
id from notes.json paint_by_check (making for the making checks together). --marks puts a
numbered mark at the place of each note that has one (`at`, or the middle of `from_to`), only
those about --about where given, coloured with what the note says (blue for a measure, which
does not judge); the line PICTURE prints says what each number is.

--years renders one picture for each phase, in order of year, from one camera framed once on
everything that is ever there (every line, ghosts too, and the stems at their last year), and
joins them on one sheet, each with its year's name and what changes in it under it: the words
and the sheet of bower/sketch.py (`--years --sheet`), so the two say a year alike. The sheet is
<out>; each year is beside it as <out stem>_<phase>.png. The sheet is joined by the machine's
own Python, which has Pillow (Blender's has none); where it cannot be, the pictures are left
and PICTURE says so.

Neighbouring blocks are plain pale solids and cast shadows; a place is a faint wire box to its
headroom, in the colour of what the places' check says of it where it is not clear.

A view that names a year (`"year": 10`) is shown at the phase of that year unless --phase says
otherwise. The scale figure is left out of a close picture.

The window lays a line of constant width on the screen over each cable, and over each stem
something is said of; a render cannot draw those, so here each is a thin tube about two pixels
wide, coloured as the window colours it (green fine, amber costs, red no, violet unknown, grey
where nothing is said of a cable), laid on the near side of a stem so that it shows on its bark.

Prints one line, `PICTURE {...}`, with the file and how long each part took. Changes nothing
in the folder but the notes beside it, which the table writes whenever it looks.
"""
import json
import math
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
WIDTH_PX = 1400  # wide enough to read a stem from a timber, small enough to render in a few seconds
ASPECT = 0.625  # height over width
LENS_MM = 35.0  # the camera made for a whole or close picture (a structure's own view keeps its own)
SENSOR_MM = 36.0
LINE_PX = 2.2  # how wide the lines laid over cables and stems are in the picture, in pixels
MARK_PX = 24.0  # how wide a note's mark is in the picture, in pixels
MEASURE_COLOUR = (0.30, 0.55, 0.85)  # a note that measures and does not judge: never green
NOTE_REACH_M = 0.3  # how much round a note's place a picture of that note takes in
SHADOW = 0.35  # how dark a shadow is, where there are neighbours to cast them on
WAY = (0.45, -1.0, 0.30)  # from what is pictured towards the camera, where nothing better is known: a quarter turned, a little above, from the south


def _args(argv: list) -> tuple[Path, dict]:
    args = argv[argv.index("--") + 1 :] if "--" in argv else []
    named = dict(a[2:].split("=", 1) for a in args if a.startswith("--") and "=" in a)
    plain = [a for a in args if not a.startswith("--")]
    if len(plain) != 1 or "out" not in named:
        raise SystemExit("give the working folder and --out=<png>: table_picture.py -- <working folder> --out=<png> [--view=] [--phase=] [--about=] [--width=]")
    return Path(plain[0]).resolve(), named


def _camera(scene, name: str, at, look_to, lens: float = LENS_MM):
    import bpy
    from mathutils import Vector

    from bower import blender_scene as bs

    data = bpy.data.cameras.new(name)
    data.lens, data.sensor_width, data.clip_start, data.clip_end = lens, SENSOR_MM, 0.01, 500.0
    obj = bs._place(f"CAM_{name}", data, bs._collection(scene, bs.CAMERAS), {"bower_kind": "picture_camera"})
    obj.location = at
    obj.rotation_euler = (Vector(look_to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    return obj


def _spread(points):
    """The middle of some points, how far the furthest reaches from it, and the way they run most (a unit vector)."""
    import numpy as np

    p = np.asarray(points, dtype=np.float64).reshape(-1, 3)
    low, high = p.min(axis=0), p.max(axis=0)
    middle = (low + high) / 2.0
    reach = float(np.sqrt(((p - middle) ** 2).sum(axis=1)).max())
    if len(p) > 1 and reach > 1e-9:
        _, _, vt = np.linalg.svd(p - p.mean(axis=0), full_matrices=False)
        runs = vt[0]
    else:
        runs = np.array([0.0, 0.0, 1.0])
    return middle, reach, runs


def _fit_distance(reach: float, lens: float, aspect: float) -> float:
    """How far a camera of this lens stands for a ball of this radius to fill the picture's height, with a little room."""
    half = math.atan(SENSOR_MM / 2.0 / lens * aspect)
    return 1.08 * reach / math.sin(half)


def _way_across(runs, middle, centre) -> tuple:
    """Where to look at something from: square to the way it runs, level-ish and a little above, from the side away from the middle of the structure (from the south where that does not say)."""
    import numpy as np

    flat = np.array([runs[0], runs[1], 0.0])
    if np.linalg.norm(flat) < 0.3:  # it stands upright: look at it from the usual way
        return WAY
    flat /= np.linalg.norm(flat)
    across = np.array([-flat[1], flat[0], 0.0])
    out = np.asarray(middle) - np.asarray(centre)
    side = float(np.dot(out[:2], across[:2]))
    if abs(side) < 0.05:
        side = -across[1] if abs(across[1]) > 1e-6 else 1.0  # no side away from the middle: the south one
    across *= 1.0 if side > 0 else -1.0
    way = across + np.array([0.0, 0.0, 0.35]) + 0.25 * flat
    return tuple(float(c) for c in way / np.linalg.norm(way))


def _said_lines(scene, camera, width: int) -> int:
    """Lay a thin tube over each run the window lays a line over (blender_table.said_runs), a stretch of one colour at a time, about LINE_PX wide at its distance from the camera. A stem's is laid on its near side. Gives back how many tubes."""
    import bpy
    import numpy as np

    from bower import blender_scene as bs
    from bower import blender_table as T
    from bower.blender_structure import cable_tube

    eye = np.asarray(camera.matrix_world.translation)
    look = -np.asarray(camera.matrix_world.to_3x3().col[2])
    data = camera.data
    if data.type == "ORTHO":
        per_px = lambda p: data.ortho_scale / width  # noqa: E731
    else:
        per_px = lambda p: max(float(np.dot(p - eye, look)), 0.05) * data.sensor_width / data.lens / width  # noqa: E731
    collection = bs._collection(scene, "59_PICTURE_LINES")
    made = 0
    for kind, thing_id, points, colours in T.said_runs():
        points = np.array(points, dtype=np.float64)
        if kind == "stem" and thing_id in T._STATE["stems"]:
            radius = T._STATE["stems"][thing_id][1]
            ahead = np.gradient(points, axis=0)
            ahead /= np.maximum(np.linalg.norm(ahead, axis=1, keepdims=True), 1e-12)
            towards = eye - points
            towards -= (towards * ahead).sum(axis=1, keepdims=True) * ahead  # square to the stem
            towards /= np.maximum(np.linalg.norm(towards, axis=1, keepdims=True), 1e-12)
            points = points + towards * radius  # on its bark, on the side the camera sees
        start = 0
        for k in range(1, len(colours) + 1):
            if k < len(colours) and colours[k] == colours[start]:
                continue
            run = points[start : k + 1]
            middle = run[len(run) // 2]
            mesh = cable_tube(f"said.{thing_id}.{start}", run, LINE_PX / 2.0 * per_px(middle), 6)
            if mesh is not None:
                colour = tuple(colours[start])
                name = "BOWER_said_line_" + "".join(f"{round(c * 255):02x}" for c in colour[:3])
                material = bpy.data.materials.get(name) or bpy.data.materials.new(name)
                material.diffuse_color = (*colour[:3], 1.0)
                mesh.materials.append(material)
                bs._place(f"SAID_{thing_id}.{start}", mesh, collection, {"bower_kind": "picture_line"})
                made += 1
            start = k
    return made


def _render(scene, camera, out: Path, width: int) -> None:
    """Render one still with the Workbench engine, in the flat colours the window shows, and write it. Where there are neighbouring blocks, everything casts a shadow, so the blocks stand on the ground and the structure stands before them."""
    import bpy

    render, shading = scene.render, scene.display.shading
    blocks = any(obj.get("bower_kind") == "block" and not obj.hide_render for obj in scene.objects)
    render.engine = "BLENDER_WORKBENCH"
    render.resolution_x, render.resolution_y, render.resolution_percentage = width, round(width * ASPECT), 100
    render.film_transparent = False
    shading.light, shading.color_type = "STUDIO", "MATERIAL"
    shading.show_cavity = shading.show_object_outline = True
    shading.show_shadows = blocks
    shading.shadow_intensity = SHADOW
    shading.wireframe_color_type = "OBJECT"  # a place's wire box in the colour of what is said of it
    scene.display.render_aa = "8"
    if scene.world is None:
        scene.world = bpy.data.worlds.new("table_picture")
    scene.world.color = (0.80, 0.83, 0.86)
    scene.camera = camera
    render.filepath = str(out)
    render.image_settings.file_format = "PNG"
    bpy.ops.render.render(write_still=True)


def _marks(scene, camera, width: int, notes: list, numbers: list) -> list:
    """A numbered mark at the place of each of these notes (1 from the first note in notes.json), coloured with what it says (grey for a measure), about MARK_PX across at its distance, its number beside it facing the camera. Gives back what each mark is."""
    import bmesh
    import bpy
    import numpy as np

    from bower import blender_scene as bs
    from bower import blender_table as T

    eye = np.asarray(camera.matrix_world.translation)
    look = -np.asarray(camera.matrix_world.to_3x3().col[2])
    up = np.asarray(camera.matrix_world.to_3x3().col[1])
    right = np.asarray(camera.matrix_world.to_3x3().col[0])
    data = camera.data
    collection = bs._collection(scene, "59_PICTURE_MARKS")
    told = []
    for n in numbers:
        note = notes[n - 1]
        place = T.note_place(note)
        if place is None:
            continue
        p = np.asarray(place)
        px = data.ortho_scale / width if data.type == "ORTHO" else max(float(np.dot(p - eye, look)), 0.05) * data.sensor_width / data.lens / width
        colour = MEASURE_COLOUR if note.get("measure") else (T.FINE_LINE if note.get("says") == "fine" else T.SAID.get(note.get("says"), T.QUIET_LINE))
        material = bpy.data.materials.get(f"BOWER_mark_{note.get('says')}{'_measure' if note.get('measure') else ''}") or bpy.data.materials.new(f"BOWER_mark_{note.get('says')}{'_measure' if note.get('measure') else ''}")
        material.diffuse_color = (*colour[:3], 1.0)
        mesh = bpy.data.meshes.new(f"mark.{n}")
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=MARK_PX / 2.0 * px)
        bm.to_mesh(mesh)
        bm.free()
        mesh.materials.append(material)
        obj = bs._place(f"MARK_{n}", mesh, collection, {"bower_kind": "picture_mark"})
        obj.location = place
        text = bpy.data.curves.new(f"mark.{n}.number", "FONT")
        text.body, text.size, text.align_x, text.align_y = str(n), 34 * px, "LEFT", "CENTER"
        ink = bpy.data.materials.get("BOWER_mark_ink") or bpy.data.materials.new("BOWER_mark_ink")
        ink.diffuse_color = (0.05, 0.05, 0.06, 1.0)
        text.materials.append(ink)
        number = bs._place(f"MARK_{n}.number", text, collection, {"bower_kind": "picture_mark"})
        number.location = tuple(p + (right + up * 0.6) * MARK_PX * px)
        number.rotation_euler = camera.matrix_world.to_euler()
        told.append({"n": n, "check": note.get("check"), "says": "measured" if note.get("measure") else note.get("says"), "about": note.get("about"), "at": list(place), "text": note.get("text", "")[:160]})
    return told


def _open(folder: Path, paint: str):
    """Draw and paint the folder as the table does, windowless, in a scene cleared for it. Gives back the scene and the structure."""
    import bpy

    sys.path.insert(0, str(REPO))
    from bower import blender_structure, blender_table as T

    blender_structure.clear_factory_scene()
    for obj in list(bpy.data.objects):  # nothing of another structure drawn earlier in this Blender (the table's own check opens several) comes into the picture
        bpy.data.objects.remove(obj)
    try:
        T.register()
    except ValueError:  # already registered: a Blender that has the table open already, such as the table's own check
        pass
    scene = bpy.context.scene
    T.open_table(scene, folder, ask=False)
    choices = ["needs", "all", "none"] + [key for key, _ in T.paint_choices(T._STATE["notes"])]
    if paint not in choices:
        raise SystemExit(f"--paint={paint} is not one of {', '.join(choices)}")
    T.paint_by(scene, paint)
    return scene, T._STATE["s"]


def _clear_said_lines() -> None:
    import bpy

    for obj in [o for o in bpy.data.objects if o.get("bower_kind") in ("picture_line", "picture_mark")]:
        data = obj.data
        bpy.data.objects.remove(obj)
        if data is not None and data.users == 0:
            (bpy.data.meshes if isinstance(data, bpy.types.Mesh) else bpy.data.curves).remove(data)


def year_label(s, phase: str, before: str | None) -> str:
    """A year's words under its picture: bower/sketch.py's own, so the sketch and the table say a year alike."""
    from bower import sketch, structure

    if hasattr(sketch, "year_label"):
        return sketch.year_label(s, phase, before)
    name = next((p.get("name") for p in s.phases if isinstance(p, dict) and p.get("id") == phase), phase)
    return f"year {structure.phase_years(s)[phase]} ({name}): {sketch.changes(s, phase, before)}"  # as sketch.years words it


def join_sheet(pictures: list, out: Path) -> str | None:
    """Join [(label, png path)] on one sheet with bower/sketch.py's sheet, run by the machine's own Python (it has Pillow; Blender's has none). Gives back nothing where it is joined, else why not."""
    import shutil

    python = shutil.which("python") or shutil.which("py")
    if python is None:
        return "no Python of the machine's own was found to join the sheet (it needs Pillow)"
    listed = out.with_suffix(".json")
    listed.write_text(json.dumps([[label, str(path)] for label, path in pictures]), encoding="utf-8")
    code = ("import json, sys; sys.path.insert(0, sys.argv[1]); from PIL import Image; from bower import sketch; "
            "pics = json.loads(open(sys.argv[2], encoding='utf-8').read()); "
            "sketch.sheet([(label, Image.open(path).convert('RGB')) for label, path in pics]).save(sys.argv[3])")
    try:
        done = subprocess.run([python, "-c", code, str(REPO), str(listed), str(out)], capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.SubprocessError) as error:
        return f"the sheet could not be joined: {error}"
    finally:
        listed.unlink(missing_ok=True)
    return None if done.returncode == 0 and out.exists() else f"the sheet could not be joined: {(done.stderr or done.stdout).strip()[-300:]}"


def years(folder: Path, out: Path, view: str | None = None, width: int = WIDTH_PX, paint: str = "needs") -> dict:
    """One picture for each phase from one camera, framed once on everything ever there, and the sheet that joins them. Gives back what PICTURE prints."""
    import bpy
    import numpy as np

    sys.path.insert(0, str(REPO))
    from bower import blender_table as T
    from bower import structure

    began = time.perf_counter()
    scene, s = _open(folder, paint)
    order = sorted(structure.phase_years(s).items(), key=lambda kv: kv[1])
    if not order:
        raise SystemExit(f"{s.name} has no phases, so it has no years to show")
    views = {v.get("id"): v for v in s.views if isinstance(v, dict)}
    if view is not None and view not in views:
        raise SystemExit(f"{view!r} is not a view of {s.name}: its views are {', '.join(map(str, views)) or 'none'}")
    T.show_year(scene, order[-1][0])  # the stems at their last year, the thickest they are shown
    if view is not None:
        camera = bpy.data.objects[f"CAM_{view}"]
    else:
        points = [a.co for m in s.lines for a in m.path.anchors] or [(0.0, 0.0, 0.0)]
        points += [p for kind in ("cables", "stems") for run in T._STATE[kind].values() for p in np.asarray(run[0]).reshape(-1, 3)]
        middle, reach, _ = _spread(points)
        distance = _fit_distance(max(reach * 0.95, 0.5), LENS_MM, ASPECT)  # roomier than one picture: what comes and goes across the years stays in
        camera = _camera(scene, "table_years", tuple(middle + distance * np.asarray(WAY) / np.linalg.norm(WAY)), tuple(middle))
    bpy.context.view_layer.update()
    seen_from = [list(map(float, camera.matrix_world.translation))]
    pictures, before, each = [], None, []
    out.parent.mkdir(parents=True, exist_ok=True)
    for phase, year in order:
        T.show_year(scene, phase)
        _clear_said_lines()
        bpy.context.view_layer.update()
        _said_lines(scene, camera, width)
        path = out.parent / f"{out.stem}_{phase}.png"
        t0 = time.perf_counter()
        _render(scene, camera, path, width)
        each.append({"phase": phase, "year": year, "picture": str(path), "rendered_s": round(time.perf_counter() - t0, 2), "ghosts": T._ghosts(s), "camera": list(map(float, camera.matrix_world.translation))})
        pictures.append((year_label(s, phase, before), path))
        before = phase
    unjoined = join_sheet(pictures, out)
    done = time.perf_counter()
    return {"sheet": None if unjoined else str(out), "unjoined": unjoined, "structure": s.name, "paint": paint, "years": each, "labels": [label for label, _ in pictures],
            "one_camera": all(y["camera"] == seen_from[0] for y in each), "blocks": [o.name for o in scene.objects if o.get("bower_kind") == "block"], "took_s": round(done - began, 2)}


def picture(folder: Path, out: Path, view: str | None = None, phase: str | None = None, about: str | None = None, width: int = WIDTH_PX, paint: str = "needs", marks: bool = False, note: int | None = None) -> dict:
    import bpy
    import numpy as np

    sys.path.insert(0, str(REPO))
    from bower import blender_structure, blender_table as T

    began = time.perf_counter()
    scene, s = _open(folder, paint)
    views = {v.get("id"): v for v in s.views if isinstance(v, dict)}
    if view is not None and view not in views:
        raise SystemExit(f"{view!r} is not a view of {s.name}: its views are {', '.join(map(str, views)) or 'none'}")
    if phase is None and view is not None and isinstance(views[view].get("year"), int):
        phase = next((p["id"] for p in T._phases(s) if p.get("year") == views[view]["year"]), None)
    if phase is not None:
        if phase not in {p["id"] for p in T._phases(s)}:
            raise SystemExit(f"{phase!r} is not a phase of {s.name}: its phases are {', '.join(p['id'] for p in T._phases(s)) or 'none'}")
        T.show_year(scene, phase)
    drawn = time.perf_counter()

    centre_points = [a.co for m in s.lines for a in m.path.anchors] or [(0.0, 0.0, 0.0)]
    centre, _, _ = _spread(centre_points)
    aspect = ASPECT
    notes = (T._STATE["notes"] or {}).get("notes", [])
    if note is not None and not 1 <= note <= len(notes):
        raise SystemExit(f"--note={note}: the notes beside {s.name} number 1 to {len(notes)}")
    chosen = T.note_place(notes[note - 1]) if note is not None else None
    if note is not None and chosen is None:
        raise SystemExit(f"note {note} says no place (no at or from_to): it cannot be framed")
    if view is not None:
        camera = bpy.data.objects[f"CAM_{view}"]
    elif chosen is not None:  # close on the note's place, looking across what it is about where that is said
        runs_of = T.points_of(about) if about else []
        _, _, runs = _spread(runs_of) if len(runs_of) > 1 else (None, None, np.array([0.0, 0.0, 1.0]))
        way = _way_across(runs, np.asarray(chosen), centre)
        distance = _fit_distance(NOTE_REACH_M, LENS_MM, aspect)
        camera = _camera(scene, "table_picture", tuple(np.asarray(chosen) + distance * np.asarray(way)), tuple(chosen))
        for obj in bpy.data.objects:
            if obj.name.startswith("CTX_scale_figure"):
                obj.hide_render = True
    elif about is not None:
        points = T.points_of(about)
        if not points:
            raise SystemExit(f"{about!r} is not a line, cable, plant, stem or bond drawn at the table for {s.name}")
        middle, reach, runs = _spread(points)
        reach = max(reach, 0.25)
        way = _way_across(runs, middle, centre)
        distance = _fit_distance(reach * 0.85, LENS_MM, aspect)
        camera = _camera(scene, "table_picture", tuple(middle + distance * np.asarray(way)), tuple(middle))
        for obj in bpy.data.objects:
            if obj.name.startswith("CTX_scale_figure"):
                obj.hide_render = True
    else:
        points = centre_points + [p for kind in ("cables", "stems") for run in T._STATE[kind].values() for p in np.asarray(run[0]).reshape(-1, 3)]
        middle, reach, _ = _spread(points)
        distance = _fit_distance(max(reach * 0.8, 0.5), LENS_MM, aspect)  # the ball about the corners of its box is wider than the structure seen from one side
        camera = _camera(scene, "table_picture", tuple(middle + distance * np.asarray(WAY) / np.linalg.norm(WAY)), tuple(middle))
    bpy.context.view_layer.update()
    lines = _said_lines(scene, camera, width)
    marked = []
    if marks or note is not None:
        shown = {id(n) for n in T.shown_notes(T._STATE["notes"] or {})}
        numbers = [k + 1 for k, n in enumerate(notes) if id(n) in shown and T.note_place(n) is not None and (about is None or about in (n.get("about") or []))]
        if note is not None and note not in numbers:
            numbers.append(note)
        marked = _marks(scene, camera, width, notes, numbers if marks else [note])
    out.parent.mkdir(parents=True, exist_ok=True)
    _render(scene, camera, out, width)
    done = time.perf_counter()
    return {"picture": str(out), "structure": s.name, "view": view, "phase": T._STATE["year"] or None, "about": about, "paint": paint, "note": note, "marks": marked, "lines_laid": lines, "drawn_s": round(drawn - began, 2), "rendered_s": round(done - drawn, 2), "took_s": round(done - began, 2)}


if __name__ == "__main__":
    import bpy

    try:
        folder, named = _args(sys.argv)
        marks = "--marks" in sys.argv[sys.argv.index("--") + 1 :]
        if "--years" in sys.argv[sys.argv.index("--") + 1 :]:
            print("PICTURE " + json.dumps(years(folder, Path(named["out"]).resolve(), named.get("view"), int(named.get("width", WIDTH_PX)), named.get("paint", "needs"))))
            sys.exit(0)
        said = picture(folder, Path(named["out"]).resolve(), named.get("view"), named.get("phase"), named.get("about"), int(named.get("width", WIDTH_PX)), named.get("paint", "needs"), marks, int(named["note"]) if "note" in named else None)
        print("PICTURE " + json.dumps(said))
    except SystemExit as stop:
        print(f"PICTURE_FAILED {stop}")
        sys.exit(1)
    except Exception as error:  # a windowless Blender would otherwise end with a clean exit code
        import traceback

        traceback.print_exc()
        print("PICTURE_FAILED " + repr(error))
        sys.exit(1)
