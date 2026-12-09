"""Draw a structure (bower/structure.py) into the open Blender scene.

Everything drawn comes from the structure: its lines as timbers, each with the curve it is
swept along, its cables as thin tubes where the timber holds them, its plants as named
markers at their beds, the stems trained along its timber as tubes lying on their faces
(LM_<id>, as thick as the caller says for the year shown, the stock's thickness where it says
nothing), each bond as a band round where its two stems meet (BD_<id>), each sensor as a small named mark (SN_<id>), its places and beds as plain blocks, its feet as markers, the ground
and the figure it is dressed with, and one camera for each view. Nothing about any one form is known
here, so a form drawn by hand, by an agent or by a generator is drawn the same way.

Used by scripts/draw_structure.py, which draws a frozen folder and renders its views, and by
bower/blender_table.py, which keeps a working copy drawn while it is changed.
"""
from __future__ import annotations

from math import cos, dist, pi, sin

import bmesh
import bpy
from mathutils import Matrix, Vector

from . import blender_scene as bs
from . import structure
from .structure import COLOURED, Structure, StructureError, cable_points, home, stem_points, stock_diameter_mm

SAMPLING = {"curve_resolution_u": 16, "mesh_station_spacing_m": 0.04, "export_station_spacing_m": 0.1}
PLAIN = {"place": (0.60, 0.43, 0.25), "bed": (0.22, 0.17, 0.13), "cable": (0.44, 0.46, 0.49), "stem": (0.24, 0.27, 0.16), "bond": (0.93, 0.90, 0.80)}  # where the structure's dressing gives no colour: the cable a steel grey, a stem a dark grey-green bark (darker than the tan timber and than every colour the checks paint, so a stem reads against its rib), a bond a pale tie
PLACES, BEDS, FEET, CABLES, PLANTS, STEMS, BONDS, SENSORS = "55_PLACES", "50_BEDS", "56_FEET", "57_CABLES", "58_PLANTS", "59_STEMS", "59_BONDS", "59_SENSORS"
SENSOR_MARK = {"radius_m": 0.035, "colour": (0.10, 0.45, 0.80)}  # a sensor is a small blue stone on what it sits on, named: a mark, not its size
CABLE_SIDES = 8  # a cable's tube is this many sided
STEM_SIDES = 16  # a stem's tube is this many sided: it is thick enough to be seen round
STEM_UNSIZED_MM = 4.0  # a stem nothing says the thickness of (no stock diameter, no note for the year) is drawn this thin along the line its bark is tied on, and says so (`bower_drawn_diameter_mm`): a mark, not a thickness
BOND_BAND = {"clear": 1.15, "wall": 0.18, "least_m": 0.004}  # a bond is drawn as a band round where its two ends meet: its inside this many times the thicker stem's radius, its wall this part of that radius (never less than least_m)
PLANT_SPREAD_M = 0.15  # how far from a bed's middle several plants in one bed are drawn, each by its order (never more than half the bed's radius)


def ring_mesh(name: str, centre, inner: float, outer: float, z0: float, z1: float, sides: int = 96):
    """A closed ring-shaped block about an upright axis (a disc where `inner` is 0)."""
    radii = [r for r in (inner, outer) if r > 1e-9]
    verts = [(centre[0] + r * cos(2 * pi * k / sides), centre[1] + r * sin(2 * pi * k / sides), z) for z in (z0, z1) for r in radii for k in range(sides)]
    rings = len(radii)

    def at(level: int, ring: int, k: int) -> int:
        return (level * rings + ring) * sides + k % sides

    faces = []
    for k in range(sides):
        faces.append((at(0, rings - 1, k), at(0, rings - 1, k + 1), at(1, rings - 1, k + 1), at(1, rings - 1, k)))  # outer wall
        if rings == 2:
            faces.append((at(0, 0, k + 1), at(0, 0, k), at(1, 0, k), at(1, 0, k + 1)))  # inner wall
            faces.append((at(1, 0, k), at(1, 1, k), at(1, 1, k + 1), at(1, 0, k + 1)))  # top
            faces.append((at(0, 0, k + 1), at(0, 1, k + 1), at(0, 1, k), at(0, 0, k)))  # underside
    if rings == 1:
        faces += [tuple(at(1, 0, k) for k in range(sides)), tuple(at(0, 0, k) for k in reversed(range(sides)))]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    return mesh


def clear_factory_scene() -> None:
    """Take away the cube, light and camera a new Blender opens with. Nothing else is touched."""
    for name in ("Cube", "Light", "Camera"):
        obj = bpy.data.objects.get(name)
        if obj is not None and not obj.get("bower_generated"):
            bpy.data.objects.remove(obj, do_unlink=True)


def line_tags(s: Structure, line_id: str, homes: dict | None = None) -> dict:
    homes = home(s) if homes is None else homes
    return {"bower_structure": s.name, "bower_module": homes[line_id]["id"] if line_id in homes else ""}


def draw(scene, s: Structure, sampling: dict = SAMPLING, checks: bool = True, cable_least_radius_m: float = 0.0, stems: dict | None = None) -> list:
    """Draw every thing of a structure, replacing what an earlier drawing of it left, and give back each line's report.

    Cables are drawn at their true size, unless `cable_least_radius_m` is more than a cable's
    own radius: it is then drawn that thick, so that a thin cable can be seen and picked, and
    says so (`bower_drawn_diameter_mm`). Stems are drawn as thick as `stems` says, by member id
    in millimetres, and at their stock's thickness where it says nothing.
    """
    homes = home(s)

    def tags(thing_id: str, kind: str) -> dict:
        return {"bower_kind": kind, "bower_id": thing_id, "bower_structure": s.name, "bower_module": homes[thing_id]["id"] if thing_id in homes else ""}

    reports = [bs.build_member(scene, line, sampling, tags=line_tags(s, line.id, homes), checks=checks) for line in s.lines]
    kept = {name for report in reports for name in report["objects"].values()}
    bs._remove_stale(kept, bower_kind="centreline", bower_structure=s.name)
    bs._remove_stale(kept, bower_kind="timber_preview", bower_structure=s.name)

    places, built = bs._collection(scene, PLACES), set()
    for place in s.places:
        for n, solid in enumerate(place.get("solids", [])):
            part = solid.get("part", str(n + 1))
            mesh = ring_mesh(f"{place['id']}.{part}", solid["centre_m"], solid["inner_m"], solid["outer_m"], solid["from_m"], solid["to_m"])
            mesh.materials.append(bs._material("place"))
            built.add(bs._place(f"PL_{place['id']}.{part}", mesh, places, tags(place["id"], "place")).name)
        if "size" in place and "at" in place:  # a place given as a box: where people are, drawn faint
            obj = draw_place_box(scene, s, place, homes)
            if obj is not None:
                built.add(obj.name)
    bs._remove_stale(built, bower_kind="place", bower_structure=s.name)

    beds, built = bs._collection(scene, BEDS), set()
    for bed in s.beds:
        x, y, z = bed["at_m"]
        soil = ring_mesh(bed["id"] + ".soil", (x, y), 0.0, bed["radius_m"], z, z + 0.01, sides=48)
        soil.materials.append(bs._material("bed"))
        built.add(bs._place(f"BED_{bed['id']}", soil, beds, tags(bed["id"], "bed")).name)
    bs._remove_stale(built, bower_kind="bed", bower_structure=s.name)

    feet, built = bs._collection(scene, FEET), set()
    for foot in s.feet:
        marker = bs._place(f"FT_{foot['id']}", None, feet, {**tags(foot["id"], "foot"), "bower_line": foot["line"], "bower_end": foot["end"]})
        marker.location = foot["at_m"]
        marker.empty_display_type, marker.empty_display_size = "PLAIN_AXES", 0.1
        built.add(marker.name)
    bs._remove_stale(built, bower_kind="foot", bower_structure=s.name)

    built = {obj.name for cable in s.cables for obj in (draw_cable(scene, s, cable, cable_least_radius_m, homes, sampling["mesh_station_spacing_m"]),) if obj is not None}
    bs._remove_stale(built, bower_kind="cable", bower_structure=s.name)
    built = {draw_plant(scene, s, plant_id, at, homes).name for plant_id, at in plant_places(s).items()}
    bs._remove_stale(built, bower_kind="plant", bower_structure=s.name)
    draw_stems_and_bonds(scene, s, stems, homes, sampling["mesh_station_spacing_m"])
    draw_sensors(scene, s, homes)

    if s.dressing:
        bs.build_context(scene, {"context": s.dressing})
    bs.build_views(scene, {"views": s.views})
    colour(s)
    return reports


def cable_tube(name: str, points, radius: float, sides: int = CABLE_SIDES):
    """A closed tube of `sides` sides about a run of points, each ring square to the run and turned no more than the run asks."""
    points = [tuple(float(c) for c in p) for p in points]
    points = [p for n, p in enumerate(points) if n == 0 or dist(p, points[n - 1]) > 1e-9]
    if len(points) < 2:
        return None

    def unit(v):
        size = sum(c * c for c in v) ** 0.5
        return tuple(c / size for c in v) if size > 1e-12 else None

    def cross(a, b):
        return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])

    last = len(points) - 1
    ways = [unit(tuple(b - a for a, b in zip(points[max(n - 1, 0)], points[min(n + 1, last)]))) for n in range(last + 1)]
    across = unit(cross(ways[0], (0.0, 0.0, 1.0))) or unit(cross(ways[0], (1.0, 0.0, 0.0)))
    verts = []
    for p, way in zip(points, ways):
        across = unit(tuple(a - way[k] * sum(x * y for x, y in zip(across, way)) for k, a in enumerate(across))) or across  # carried along, turned only as the run turns
        other = cross(way, across)
        for k in range(sides):
            c, s_ = cos(2 * pi * k / sides), sin(2 * pi * k / sides)
            verts.append(tuple(p[i] + radius * (c * across[i] + s_ * other[i]) for i in range(3)))
    faces = [(n * sides + k, n * sides + (k + 1) % sides, (n + 1) * sides + (k + 1) % sides, (n + 1) * sides + k) for n in range(last) for k in range(sides)]
    faces += [tuple(reversed(range(sides))), tuple(last * sides + k for k in range(sides))]  # the two ends closed
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    return mesh


def cable_radius_m(cable: dict, least_radius_m: float = 0.0) -> float:
    """How thick a cable is drawn, as a radius: its own, or the least asked for where that is more."""
    return max(float(cable["diameter_mm"]) / 2000.0, least_radius_m)


def draw_cable(scene, s: Structure, cable: dict, least_radius_m: float = 0.0, homes: dict | None = None, spacing: float = SAMPLING["mesh_station_spacing_m"]):
    """Draw one cable (CB_<id>) where the timber holds it, and give back its object. A cable that does not hold together is not drawn, and nothing is given back."""
    if not isinstance(cable, dict) or not isinstance(cable.get("id"), str):
        return None
    try:
        points = cable_points(s, cable, spacing)
    except (StructureError, KeyError, TypeError, ValueError):
        return None
    homes = home(s) if homes is None else homes
    radius = cable_radius_m(cable, least_radius_m)
    mesh = cable_tube(f"{cable['id']}.cable", points, radius)
    if mesh is None:
        return None
    mesh.materials.append(cable_material(s))
    tags = {"bower_kind": "cable", "bower_id": cable["id"], "bower_structure": s.name, "bower_module": homes[cable["id"]]["id"] if cable["id"] in homes else "", "bower_cable_kind": cable["kind"], "bower_diameter_mm": float(cable["diameter_mm"])}
    if cable["kind"] == "along":
        tags["bower_line"] = cable["line"]
    else:  # a span between two lines: what each end is on
        tags["bower_ends"] = ",".join(f"{end.get('line')}@{end.get('at_m')}" for end in cable.get("ends") or [] if isinstance(end, dict))
    obj = bs._place(f"CB_{cable['id']}", mesh, bs._collection(scene, CABLES), tags)
    obj.show_name = cable["kind"] != "along"  # a span stands by itself in the air: named where it is
    if radius > float(cable["diameter_mm"]) / 2000.0:
        obj["bower_drawn_diameter_mm"] = round(radius * 2000.0, 3)
    elif "bower_drawn_diameter_mm" in obj:
        del obj["bower_drawn_diameter_mm"]
    return obj


def cable_material(s: Structure | None = None):
    """The cables' own flat colour: the structure's dressing's where it may give one, a steel grey where not."""
    material = bs._material("cable")
    given = s.dressing.get("colours", {}) if s is not None and s.dressing else {}
    material.diffuse_color = (*(given["cables"] if "cables" in COLOURED and "cables" in given else PLAIN["cable"])[:3], 1.0)
    return material


def plant_places(s: Structure) -> dict:
    """Where each plant is drawn, by id: at its bed's middle, or spread a little round it, by their order, where several share a bed. A plant whose bed is not there is not drawn."""
    beds = {bed["id"]: bed for bed in s.beds if isinstance(bed, dict) and "id" in bed}
    sharing = {}
    for plant in s.plants:
        if isinstance(plant, dict) and isinstance(plant.get("id"), str) and plant.get("bed") in beds:
            sharing.setdefault(plant["bed"], []).append(plant["id"])
    out = {}
    for bed_id, ids in sharing.items():
        bed = beds[bed_id]
        x, y, z = bed["at_m"]
        reach = 0.0 if len(ids) == 1 else min(PLANT_SPREAD_M, 0.5 * float(bed.get("radius_m") or 0.0) or PLANT_SPREAD_M)
        for n, plant_id in enumerate(ids):
            turn = 2 * pi * n / len(ids)
            out[plant_id] = (x + reach * cos(turn), y + reach * sin(turn), z + 0.01)
    return out


def draw_plant(scene, s: Structure, plant_id: str, at, homes: dict | None = None):
    """Draw one plant as a named marker (PLT_<id>) standing at `at` (`plant_places`)."""
    homes = home(s) if homes is None else homes
    plant = next(p for p in s.plants if isinstance(p, dict) and p.get("id") == plant_id)
    tags = {"bower_kind": "plant", "bower_id": plant_id, "bower_structure": s.name, "bower_module": homes[plant_id]["id"] if plant_id in homes else "", "bower_taxon": str(plant.get("taxon", "")), "bower_bed": str(plant.get("bed", "")), "bower_climbs": ",".join(str(c) for c in plant.get("climbs", []))}
    marker = bs._place(f"PLT_{plant_id}", None, bs._collection(scene, PLANTS), tags)
    marker.location = at
    marker.empty_display_type, marker.empty_display_size = "SINGLE_ARROW", 0.6
    marker.show_name = True
    return marker


def _living(s: Structure) -> dict:
    return {m["id"]: m for m in s.living_members if isinstance(m, dict) and isinstance(m.get("id"), str)}


def _stem_at(s: Structure, member: dict):
    """A stem's centre at a distance along it and a thickness (mm), and the way it runs there.

    The structure's own working (`structure._stem`): along a line the bark stays on its face,
    `gap_m` off, and a thicker stem's centre is further out; along a cable its centre is the
    cable's. Taken from there rather than worked out again here, so a stem drawn at any year's
    thickness lies where the structure says a stem of that thickness lies.
    """
    return structure._stem(s, member)[0]


def stem_run(s: Structure, member: dict, diameter_mm: float | None = None, spacing: float = SAMPLING["mesh_station_spacing_m"]) -> tuple[list, float, float | None]:
    """Where a stem is drawn and how thick: its centre's points at `diameter_mm` (its stock's where that is None), its drawn radius, and the thickness drawn where anything says one (None where nothing does).

    Refused, as StructureError, for a member whose run does not hold together.
    """
    d = diameter_mm if diameter_mm is not None else stock_diameter_mm(s, member)
    points = [tuple(p) for _, p, _ in stem_points(s, member, d or 0.0, spacing)]
    return points, (d or STEM_UNSIZED_MM) / 2000.0, d


def stem_material(s: Structure | None = None):
    material = bs._material("stem")
    material.diffuse_color = (*PLAIN["stem"], 1.0)
    return material


def bond_material(s: Structure | None = None):
    material = bs._material("bond")
    material.diffuse_color = (*PLAIN["bond"], 1.0)
    return material


def draw_stem(scene, s: Structure, member: dict, diameter_mm: float | None = None, homes: dict | None = None, spacing: float = SAMPLING["mesh_station_spacing_m"]):
    """Draw one living member (LM_<id>) as a closed tube along its run, `diameter_mm` thick (its stock where None), and give back its object. One whose run does not hold together is not drawn, and nothing is given back."""
    try:
        points, radius, d = stem_run(s, member, diameter_mm, spacing)
    except (StructureError, KeyError, TypeError, ValueError):
        return None
    mesh = cable_tube(f"{member['id']}.stem", points, radius, STEM_SIDES)
    if mesh is None:
        return None
    mesh.materials.append(stem_material(s))
    homes = home(s) if homes is None else homes
    tags = {"bower_kind": "stem", "bower_id": member["id"], "bower_structure": s.name, "bower_module": homes[member["id"]]["id"] if member["id"] in homes else "", "bower_plant": str(member.get("plant", "")), "bower_along": str(member.get("along", "")), "bower_side": str(member.get("side") or "")}
    obj = bs._place(f"LM_{member['id']}", mesh, bs._collection(scene, STEMS), tags)
    for key in ("bower_diameter_mm", "bower_drawn_diameter_mm"):
        if key in obj:
            del obj[key]
    if d is None:
        obj["bower_drawn_diameter_mm"] = STEM_UNSIZED_MM
    else:
        obj["bower_diameter_mm"] = float(d)
    return obj


def bond_place(s: Structure, bond: dict, diameters: dict | None = None) -> tuple:
    """Where a bond is drawn: the middle of its two ends, the way the band's axis runs, its inside and outside radius and its height. Its ends are worked out at the thickness each stem is drawn at (`diameters`, by member id; the stock's where it says nothing).

    Refused, as StructureError, for a bond that does not hold together.
    """
    diameters = diameters or {}
    ends, points, sizes = structure.bond_ends(s, bond), [], []
    for end in ends:
        if "member" in end:
            member = end["member"]
            d = diameters.get(member["id"]) if diameters.get(member["id"]) is not None else end["diameter_mm"]
            point, tangent = _stem_at(s, member)(next(j["at_m"] for j in bond["joins"] if j.get("living") == member["id"]), d or 0.0)
            points.append((Vector(point), Vector(tangent)))
            sizes.append((d or STEM_UNSIZED_MM) / 2000.0)
        else:
            points.append((Vector(end["point"]), Vector(end["tangent"])))
    (a, ta), (b, tb) = points
    between = b - a
    axis = between.normalized() if between.length > 1e-6 else ta.cross(tb)
    if axis.length < 1e-9:
        axis = ta.orthogonal()
    r = max(sizes)
    inner = BOND_BAND["clear"] * r
    return tuple((a + b) / 2), tuple(axis.normalized()), inner, inner + max(BOND_BAND["wall"] * r, BOND_BAND["least_m"]), between.length + r


def draw_bond(scene, s: Structure, bond: dict, place: tuple, homes: dict | None = None):
    """Draw one bond (BD_<id>) as a band at `place` (`bond_place`) round where its two ends meet, and give back its object."""
    centre, axis, inner, outer, height = place
    mesh = ring_mesh(f"{bond['id']}.bond", (0.0, 0.0), inner, outer, -height / 2.0, height / 2.0, sides=32)
    mesh.transform(Matrix.Translation(centre) @ Vector((0.0, 0.0, 1.0)).rotation_difference(Vector(axis)).to_matrix().to_4x4())
    mesh.update()
    mesh.materials.append(bond_material(s))
    homes = home(s) if homes is None else homes
    joins = [str(end.get("living") or end.get("line")) for end in bond.get("joins", []) if isinstance(end, dict)]
    tags = {"bower_kind": "bond", "bower_id": bond["id"], "bower_structure": s.name, "bower_module": homes[bond["id"]]["id"] if bond["id"] in homes else "", "bower_joins": ",".join(joins), "bower_how": str(bond.get("how", ""))}
    return bs._place(f"BD_{bond['id']}", mesh, bs._collection(scene, BONDS), tags)


def bond_places(s: Structure, diameters: dict | None = None) -> dict:
    """Where each bond that holds together is drawn, by id (`bond_place`)."""
    out = {}
    for bond in s.bonds:
        if isinstance(bond, dict) and isinstance(bond.get("id"), str):
            try:
                out[bond["id"]] = bond_place(s, bond, diameters)
            except (StructureError, KeyError, TypeError, ValueError, StopIteration):
                continue
    return out


def draw_stems_and_bonds(scene, s: Structure, diameters: dict | None = None, homes: dict | None = None, spacing: float = SAMPLING["mesh_station_spacing_m"]) -> None:
    """Draw every living member and bond, at the thickness `diameters` gives each member (its stock's where it gives none), and take away those an earlier drawing left."""
    diameters, homes = diameters or {}, home(s) if homes is None else homes
    built = {obj.name for member in _living(s).values() for obj in (draw_stem(scene, s, member, diameters.get(member["id"]), homes, spacing),) if obj is not None}
    bs._remove_stale(built, bower_kind="stem", bower_structure=s.name)
    bonds = {b["id"]: b for b in s.bonds if isinstance(b, dict) and isinstance(b.get("id"), str)}
    built = {draw_bond(scene, s, bonds[bond_id], place, homes).name for bond_id, place in bond_places(s, diameters).items()}
    bs._remove_stale(built, bower_kind="bond", bower_structure=s.name)


PLACE_WIRE = (0.35, 0.38, 0.42, 1.0)  # a place's box where nothing is said against it: a faint grey wire
BLOCK_COLOUR = (0.86, 0.85, 0.82)  # a neighbour: a plain pale solid, never painted
BLOCKS = "54_BLOCKS"


def _box_mesh(name: str, corners: list, faces: bool = True):
    """A closed box from eight corners (four on the ground anticlockwise from above, then the four above them), or its twelve edges alone."""
    edges = [(0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6), (6, 7), (7, 4), (0, 4), (1, 5), (2, 6), (3, 7)]
    sides = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(c) for c in corners], [] if faces else edges, sides if faces else [])
    mesh.update()
    return mesh


def draw_place_box(scene, s: Structure, place: dict, homes: dict | None = None):
    """Draw a place given as a box (PL_<id>) as a faint wire box from the ground to its headroom, named, not picked by a stray click, and never a solid in a picture. Gives back its object, or nothing where it does not hold together."""
    try:
        corners = structure.place_box(s, place)
    except (KeyError, TypeError, ValueError):
        return None
    homes = home(s) if homes is None else homes
    tags = {"bower_kind": "place", "bower_id": place["id"], "bower_structure": s.name, "bower_module": homes[place["id"]]["id"] if place["id"] in homes else "", "bower_place_box": True}
    obj = bs._place(f"PL_{place['id']}", _box_mesh(f"{place['id']}.place", corners, faces=True), bs._collection(scene, PLACES), tags)
    obj.display_type = "WIRE"
    obj.show_name, obj.hide_select = True, True
    obj.color = PLACE_WIRE
    obj.visible_shadow = False
    return obj


def draw_blocks(scene, s: Structure, blocks: list, box) -> list:
    """Draw each neighbouring block (BLK_<id>) as a plain pale solid, named, never painted and not picked by a click; take away those an earlier drawing left. `box(s, block)` gives a block's eight corners (bower/blocks.py). Gives back the names drawn."""
    built = []
    for block in blocks or []:
        if not isinstance(block, dict) or not isinstance(block.get("id"), str):
            continue
        try:
            corners = box(s, block)
        except (KeyError, TypeError, ValueError):
            continue
        mesh = _box_mesh(f"{block['id']}.block", corners)
        material = bs._material("block")
        material.diffuse_color = (*BLOCK_COLOUR, 1.0)
        mesh.materials.append(material)
        obj = bs._place(f"BLK_{block['id']}", mesh, bs._collection(scene, BLOCKS), {"bower_kind": "block", "bower_id": block["id"], "bower_structure": s.name})
        obj.show_name, obj.hide_select = True, True
        built.append(obj.name)
    bs._remove_stale(set(built), bower_kind="block", bower_structure=s.name)
    return built


def draw_sensors(scene, s: Structure, homes: dict | None = None) -> list:
    """Draw each sensor (SN_<id>) as a small named mark where it sits (`structure.sensor_point`), take away those an earlier drawing left, and give back the names drawn. A sensor that does not hold together is not drawn."""
    homes = home(s) if homes is None else homes
    built = []
    for sensor in getattr(s, "sensors", []) or []:
        if not isinstance(sensor, dict) or not isinstance(sensor.get("id"), str):
            continue
        try:
            point = structure.sensor_point(s, sensor)
        except (StructureError, KeyError, TypeError, ValueError, StopIteration):
            continue
        mesh = bpy.data.meshes.new(f"{sensor['id']}.sensor")
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=SENSOR_MARK["radius_m"])
        bm.to_mesh(mesh)
        bm.free()
        material = bs._material("sensor")
        material.diffuse_color = (*SENSOR_MARK["colour"], 1.0)
        mesh.materials.append(material)
        tags = {"bower_kind": "sensor", "bower_id": sensor["id"], "bower_structure": s.name, "bower_module": homes[sensor["id"]]["id"] if sensor["id"] in homes else "", "bower_on": str(sensor.get("on", "")), "bower_reads": str(sensor.get("reads", ""))}
        obj = bs._place(f"SN_{sensor['id']}", mesh, bs._collection(scene, SENSORS), tags)
        obj.location = point
        obj.show_name, obj.show_in_front = True, True
        built.append(obj.name)
    bs._remove_stale(set(built), bower_kind="sensor", bower_structure=s.name)
    return built


def colour(s: Structure) -> None:
    """Give the flat colours the structure's dressing names to what has been drawn."""
    given = s.dressing.get("colours", {}) if s.dressing else {}
    colours = {"BOWER_place": given.get("places", PLAIN["place"]), "BOWER_bed": given.get("beds", PLAIN["bed"])}
    if "BOWER_cable" in bpy.data.materials:
        cable_material(s)
    colours.update({f"BOWER_{key}": given[key] for key in ("ground", "figure") if key in given})
    colours.update({f"BOWER_timber_{family}": value for family, value in given.get("families", {}).items()})
    for name, value in colours.items():
        if name in bpy.data.materials:
            bpy.data.materials[name].diffuse_color = (*value[:3], 1.0)
