"""Build one arch-lean option in a windowless Blender, render its four views and write its .glb.

    blender -b --factory-startup --python studies/arch-lean/render.py -- v06a [--draft]

Reads studies/arch-lean/<id>/design.json (variants.py). Writes, in the same folder:
    plan.png, elevation.png   line drawings at one scale (every member's outline in Ink); the elevation is from the
                              east, the front (south) on the left, so that a lean toward the front or the back shows
    view.png                  3/4 view from the south-south-west, standing eye height 1.6 m
    inside.png                from inside the front of the room, seated eye height 1.2 m, looking up to the crown
    bower.glb                 the milled timber meshes, each named by its member ID (not with --draft)
    build.json                the Blender build's own checks

The two views are EEVEE, one pale timber under a sun from the south-west and an ivory sky, with a thin Ink
outline, the same light and lens for every option.
"""
import json
import math
import sys
import traceback
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO))

INK = (0x17 / 255, 0x16 / 255, 0x0F / 255)
IVORY = (0xFA / 255, 0xF8 / 255, 0xF0 / 255)
TIMBER = (0xE6 / 255, 0xD3 / 255, 0xB3 / 255)  # pale oak
SCALE_M = 16.0
EYE_M, SEATED_M = 1.6, 1.2


def linear(c):
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def camera(name, location, target, ortho=None, lens=None):
    data = bpy.data.cameras.new(name)
    data.clip_end = 500.0
    data.clip_start = 0.05
    if ortho:
        data.type, data.ortho_scale = "ORTHO", ortho
    else:
        data.lens = lens
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = location
    look = Vector(target) - Vector(location)
    obj.rotation_euler = (look.to_track_quat("-Z", "Y") if look.xy.length > 1e-9 else Vector((0, 0, -1)).to_track_quat("-Z", "Y")).to_euler()
    return obj


def material(name, colour, emit=False):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    if emit:
        shader = nodes.new("ShaderNodeEmission")
        shader.inputs["Color"].default_value = (*linear(colour), 1.0)
    else:
        shader = nodes.new("ShaderNodeBsdfPrincipled")
        shader.inputs["Base Color"].default_value = (*linear(colour), 1.0)
        shader.inputs["Roughness"].default_value = 0.75
    mat.node_tree.links.new(shader.outputs[0], out.inputs["Surface"])
    return mat


def main(vid: str, draft: bool) -> dict:
    from bower import topology
    from bower.blender_scene import MESH_COLLECTION, build_design

    folder = HERE / vid
    design = topology.load(folder / "design.json")
    design["display"] = {"envelope": False, "outline": False}
    scene = bpy.context.scene
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    report = build_design(scene, design, "draft" if draft else "full")

    timber = set(bpy.data.collections[MESH_COLLECTION["primary"]].all_objects)
    figure = bpy.data.objects.get("CTX_scale_figure")
    for obj in scene.objects:
        obj.hide_render = obj not in timber and obj is not figure
    if figure:  # the figure stands just inside the front arch, where someone would walk in
        figure.location = Vector((0.9, -5.2, 0.0)) - Vector((*design["context"]["scale_figure"]["position_m"], 0.0))

    render = scene.render
    render.engine = "BLENDER_EEVEE"
    render.film_transparent = True
    render.resolution_percentage = 100
    render.image_settings.file_format = "PNG"
    render.image_settings.color_mode = "RGBA"
    render.line_thickness_mode = "ABSOLUTE"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"

    world = bpy.data.worlds.new("sky")
    world.use_nodes = True
    background = world.node_tree.nodes["Background"]
    background.inputs["Color"].default_value = (*linear(IVORY), 1.0)
    background.inputs["Strength"].default_value = 0.7
    scene.world = world
    sun_data = bpy.data.lights.new("sun", "SUN")
    sun_data.energy = 2.6
    sun_data.angle = math.radians(3.0)
    sun = bpy.data.objects.new("sun", sun_data)
    scene.collection.objects.link(sun)
    sun.rotation_euler = (math.radians(40.0), 0.0, math.radians(-135.0))  # high, from the south-west

    paper, oak = material("paper", IVORY, emit=True), material("oak", TIMBER)
    layer = scene.view_layers[0]
    lineset = layer.freestyle_settings.linesets[0] if layer.freestyle_settings.linesets else layer.freestyle_settings.linesets.new("lines")
    lineset.select_by_visibility, lineset.visibility = True, "VISIBLE"
    lineset.linestyle.color = linear(INK)
    lineset.linestyle.thickness_position = "CENTER"
    layer.freestyle_settings.crease_angle = math.radians(140.0)
    render.use_freestyle = True

    floor = design["rooms"][0]["floor_z_m"]
    bearing, distance = math.radians(200.0), 17.0
    eye = (distance * math.sin(bearing), distance * math.cos(bearing), floor + EYE_M)
    views = [
        ("plan", camera("CAM_plan", (0.0, 0.0, 40.0), (0.0, 0.0, 0.0), ortho=SCALE_M), (1200, 1200), "drawing"),
        ("elevation", camera("CAM_elevation", (40.0, 0.0, floor + 4.2), (0.0, 0.0, floor + 4.2), ortho=SCALE_M), (1200, 780), "drawing"),  # from the east: a lean toward the front or back shows
        ("view", camera("CAM_view", eye, (0.0, 0.0, floor + 3.4), lens=30.0), (2000, 1400), "view"),
        ("inside", camera("CAM_inside", (1.0, -3.4, floor + SEATED_M), (-0.2, 1.2, floor + 4.6), lens=13.0), (1200, 1400), "view"),
    ]
    written = []
    for name, cam, (w, h), kind in views:
        scene.camera = cam
        render.resolution_x, render.resolution_y = w, h
        if kind == "drawing":
            layer.material_override = paper
            lineset.select_silhouette = lineset.select_border = lineset.select_crease = True
            lineset.linestyle.thickness = 1.6
        else:
            layer.material_override = oak
            lineset.select_silhouette, lineset.select_border, lineset.select_crease = True, True, False
            lineset.linestyle.thickness = 1.0
        render.filepath = str(folder / f"{name}.png")
        bpy.ops.render.render(write_still=True)
        written.append(render.filepath)

    result = {"variant": vid, "detail": report["detail"], "renders": [Path(p).name for p in written]}
    timber_report = report["rooms"][0]["timber"]
    if timber_report:
        result["blender_checks"] = {k: timber_report.get(k) for k in ("milled", "meshes_closed", "collisions_estimated", "mesh_intersections_in_scene", "max_centreline_deviation_m") if k in timber_report}
    if not draft:
        for obj in scene.objects:
            obj.select_set(obj in timber)
        bpy.ops.export_scene.gltf(filepath=str(folder / "bower.glb"), export_format="GLB", use_selection=True, export_extras=True, export_cameras=False, export_lights=False, export_apply=False, export_yup=True)
        result["glb"] = "bower.glb"
    return result


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    vid, draft = args[0], "--draft" in args
    log = HERE / vid / "build.json"
    try:
        out = main(vid, draft)
        log.write_text(json.dumps({"ok": True, **out}, indent=1, default=str) + "\n", encoding="utf-8")
    except Exception:
        log.write_text(json.dumps({"ok": False, "error": traceback.format_exc()}, indent=1) + "\n", encoding="utf-8")
