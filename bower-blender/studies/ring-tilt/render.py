"""Build one ring-tilt variant in a windowless Blender, render its three views and write its .glb.

    blender -b --factory-startup --python studies/ring-tilt/render.py -- v05 [--draft]

Reads studies/ring-tilt/<id>/design.json (written by variants.py). Writes, in the same folder:
    plan.png, elevation.png, view.png   transparent PNGs at one scale and one light for every variant
    bower.glb                           the milled timber meshes, each carrying its member ID (not with --draft)
    build.json                          the Blender build's own checks: milled, meshes closed, overlaps left

The plan and the elevation are drawn as lines (every member's outline, in Ink); the view is a 3/4 perspective from
the south-south-west at eye height (1.6 m). The scale figure stands in the elevation and the view, 1.75 m tall.
With --draft the timber is swept with no joints cut, in seconds, for judging the form.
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
TIMBER = (0.95, 0.89, 0.78)  # the perspective's single tone: pale timber, so outlines and shade both read
SCALE_M = 16.0  # the width the plan and the elevation show, so they share one scale
EYE_M = 1.6
LINE_PX = 1.6  # Ink line width in the drawings, at the size they are rendered


def srgb_to_linear(c):
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def camera(name, location, target, ortho=None, lens=None):
    data = bpy.data.cameras.new(name)
    data.clip_end = 500.0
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

    render, shading = scene.render, scene.display.shading
    render.engine = "BLENDER_WORKBENCH"
    render.film_transparent = True
    render.resolution_percentage = 100
    scene.view_settings.view_transform = "Standard"
    shading.color_type = "SINGLE"
    shading.show_object_outline = True
    shading.object_outline_color = INK
    shading.show_cavity = False
    shading.show_specular_highlight = False
    render.image_settings.file_format = "PNG"
    render.image_settings.color_mode = "RGBA"

    floor = design["rooms"][0]["floor_z_m"]
    views = [
        # name, camera, size, lighting
        ("plan", camera("CAM_plan", (0.0, 0.0, 40.0), (0.0, 0.0, 0.0), ortho=SCALE_M), (1200, 1200), "FLAT"),
        ("elevation", camera("CAM_elevation", (0.0, -40.0, floor + 4.2), (0.0, 0.0, floor + 4.2), ortho=SCALE_M), (1200, 780), "FLAT"),
        ("view", None, (1800, 1125), "STUDIO"),
    ]
    bearing = math.radians(200.0)  # compass: from the south-south-west
    distance = 17.5
    eye = (distance * math.sin(bearing), distance * math.cos(bearing), floor + EYE_M)
    views[2] = ("view", camera("CAM_view", eye, (0.0, 0.0, floor + 3.3), lens=30.0), (1800, 1125), "STUDIO")

    # The drawings: EEVEE with Freestyle, members filled in the paper's colour and outlined in Ink at a set width.
    paper = bpy.data.materials.new("paper")
    paper.use_nodes = True
    nodes = paper.node_tree.nodes
    nodes.clear()
    emit, out = nodes.new("ShaderNodeEmission"), nodes.new("ShaderNodeOutputMaterial")
    emit.inputs["Color"].default_value = (*srgb_to_linear(IVORY), 1.0)
    paper.node_tree.links.new(emit.outputs[0], out.inputs["Surface"])
    layer = scene.view_layers[0]
    lineset = layer.freestyle_settings.linesets[0] if layer.freestyle_settings.linesets else layer.freestyle_settings.linesets.new("lines")
    lineset.select_by_visibility, lineset.visibility = True, "VISIBLE"
    lineset.select_silhouette = lineset.select_border = lineset.select_crease = True
    lineset.linestyle.color = srgb_to_linear(INK)
    lineset.linestyle.thickness = LINE_PX
    lineset.linestyle.thickness_position = "CENTER"
    layer.freestyle_settings.crease_angle = math.radians(140.0)

    written = []
    for name, cam, (w, h), light in views:
        scene.camera = cam
        render.resolution_x, render.resolution_y = w, h
        shading.light = light
        if light == "FLAT":  # a line drawing
            render.engine = "BLENDER_EEVEE"
            render.use_freestyle = True
            render.line_thickness_mode = "ABSOLUTE"
            layer.material_override = paper
            scene.view_settings.view_transform = "Standard"
            render.filepath = str(folder / f"{name}.png")
            bpy.ops.render.render(write_still=True)
            written.append(render.filepath)
            render.engine, render.use_freestyle, layer.material_override = "BLENDER_WORKBENCH", False, None
            continue
        else:
            shading.single_color = srgb_to_linear(TIMBER)
            shading.show_shadows = True
            shading.shadow_intensity = 0.35
            shading.show_cavity = True
            shading.cavity_type = "WORLD"
        render.filepath = str(folder / f"{name}.png")
        bpy.ops.render.render(write_still=True)
        shading.show_cavity = False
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
