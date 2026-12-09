"""Draw a structure (bower/structure.py) into the open Blender scene.

Everything drawn comes from the structure: its lines as timbers, each with the curve it is
swept along, its cables as thin tubes where the timber holds them, its plants as named
markers at their beds, its places and beds as plain blocks, its feet as markers, the ground
and the figure it is dressed with, and one camera for each view. Nothing about any one form is known
here, so a form drawn by hand, by an agent or by a generator is drawn the same way.

Used by scripts/draw_structure.py, which draws a frozen folder and renders its views, and by
bower/blender_table.py, which keeps a working copy drawn while it is changed.
"""
from __future__ import annotations

from math import cos, dist, pi, sin

import bmesh
import bpy

from . import blender_scene as bs
from .structure import COLOURED, Structure, StructureError, cable_points, home

SAMPLING = {"curve_resolution_u": 16, "mesh_station_spacing_m": 0.04, "export_station_spacing_m": 0.1}
PLAIN = {"place": (0.60, 0.43, 0.25), "bed": (0.22, 0.17, 0.13), "cable": (0.44, 0.46, 0.49)}  # where the structure's dressing gives no colour: the cable a steel grey
PLACES, BEDS, FEET, CABLES, PLANTS = "55_PLACES", "50_BEDS", "56_FEET", "57_CABLES", "58_PLANTS"
CABLE_SIDES = 8  # a cable's tube is this many sided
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


def draw(scene, s: Structure, sampling: dict = SAMPLING, checks: bool = True, cable_least_radius_m: float = 0.0) -> list:
    """Draw every thing of a structure, replacing what an earlier drawing of it left, and give back each line's report.

    Cables are drawn at their true size, unless `cable_least_radius_m` is more than a cable's
    own radius: it is then drawn that thick, so that a thin cable can be seen and picked, and
    says so (`bower_drawn_diameter_mm`).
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
    obj = bs._place(f"CB_{cable['id']}", mesh, bs._collection(scene, CABLES), tags)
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
