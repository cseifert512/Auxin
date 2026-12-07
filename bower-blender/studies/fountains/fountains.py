"""Water under the Bower: seven fountains and pools, side by side in one scene, to judge by eye.

Builds the Bower from design.json (as scripts/generate.py does, but writes no schedules), then
puts each water feature in a collection of its own under "Fountains", one shown at a time. The
"Fountains" tab in the 3D view's sidebar (N) switches between them and says what each one is.

Run, from bower-blender/:
    blender --python studies/fountains/fountains.py                       # open a window to look round
    blender --python studies/fountains/fountains.py -- --full             # the timber with its joints cut (about a minute)
    blender --background --python studies/fountains/fountains.py -- --render=studies/fountains/views

None of this is designed or engineered: sizes are first guesses at what reads well under a room
about 12 m across, and nothing is said here about pumps, filtration, splash, wind, freezing or
the plants' roots. The water is modelled as still geometry, frozen at an instant.

The sky and the gravel floor are Poly Haven's (CC0), fetched by the inhabited-room study:
    python studies/inhabited-room/fetch_assets.py --only meadow_2,gravel_ground_01
Without them the scene falls back to a plain sky and floor.
"""
import math
import random
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
DESIGN = REPO / "design.json"

ROOT = "Fountains"
GROUND_Z = -0.02
# borrowed assets (Poly Haven, CC0, not in git), fetched by ../inhabited-room/fetch_assets.py --only meadow_2,gravel_ground_01
ASSETS = HERE.parent / "inhabited-room" / "assets" / "polyhaven"
SKY = ASSETS / "hdris" / "meadow_2_2k.hdr"
GRAVEL = ASSETS / "textures" / "gravel_ground_01"  # top of the context ground disc (bower/blender_scene.build_context)

# --- materials -------------------------------------------------------------------


def _principled(name, colour, roughness=0.5, transmission=0.0, ior=1.45, alpha=1.0, emission=None, bump=0.0, bump_scale=6.0, streaks=False):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Base Color"].default_value = (*colour, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["IOR"].default_value = ior
    bsdf.inputs["Transmission Weight"].default_value = transmission
    bsdf.inputs["Alpha"].default_value = alpha
    if emission:
        bsdf.inputs["Emission Color"].default_value = (*emission[0], 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission[1]
    if bump:
        noise = nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = bump_scale
        noise.inputs["Detail"].default_value = 6.0
        bump_node = nodes.new("ShaderNodeBump")
        bump_node.inputs["Strength"].default_value = bump
        links.new(noise.outputs["Fac"], bump_node.inputs["Height"])
        links.new(bump_node.outputs["Normal"], bsdf.inputs["Normal"])
    if streaks:  # falling water breaks into streaks: alpha from noise stretched along the fall
        coords = nodes.new("ShaderNodeTexCoord")
        mapping = nodes.new("ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = (45.0, 45.0, 2.5)
        streak = nodes.new("ShaderNodeTexNoise")
        streak.inputs["Scale"].default_value = 1.0
        streak.inputs["Detail"].default_value = 4.0
        ramp = nodes.new("ShaderNodeMapRange")
        ramp.inputs["From Min"].default_value = 0.35
        ramp.inputs["From Max"].default_value = 0.65
        ramp.inputs["To Min"].default_value = 0.08
        ramp.inputs["To Max"].default_value = alpha
        links.new(coords.outputs["Object"], mapping.inputs["Vector"])
        links.new(mapping.outputs["Vector"], streak.inputs["Vector"])
        links.new(streak.outputs["Fac"], ramp.inputs["Value"])
        links.new(ramp.outputs["Result"], bsdf.inputs["Alpha"])
    mat.diffuse_color = (*colour, max(alpha, 0.35))
    if alpha < 1.0 or transmission > 0.0:
        for attr, value in (("surface_render_method", "BLENDED"), ("use_transparency_overlap", True)):
            if hasattr(mat, attr):
                try:
                    setattr(mat, attr, value)
                except TypeError:
                    pass
    return mat


def _volume(name, colour, density):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    vol = nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (*colour, 1.0)
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 1.6
    ramp = nodes.new("ShaderNodeMapRange")
    ramp.inputs["From Min"].default_value = 0.4
    ramp.inputs["From Max"].default_value = 0.7
    ramp.inputs["To Max"].default_value = density
    links.new(noise.outputs["Fac"], ramp.inputs["Value"])
    links.new(ramp.outputs["Result"], vol.inputs["Density"])
    links.new(vol.outputs["Volume"], out.inputs["Volume"])
    mat.diffuse_color = (*colour, 0.3)
    return mat


def materials():
    return {
        "still": _principled("FTN_still_water", (0.015, 0.035, 0.04), roughness=0.02, ior=1.33, bump=0.02, bump_scale=3.0),
        "ripple": _principled("FTN_rippled_water", (0.02, 0.05, 0.055), roughness=0.05, ior=1.33, bump=0.12, bump_scale=9.0),
        "moving": _principled("FTN_moving_water", (0.9, 0.95, 0.97), roughness=0.08, transmission=0.6, ior=1.33, alpha=0.75, emission=((0.8, 0.88, 0.92), 0.08)),
        "falling": _principled("FTN_falling_water", (0.9, 0.95, 0.97), roughness=0.08, transmission=0.6, ior=1.33, alpha=0.8, emission=((0.8, 0.88, 0.92), 0.08), streaks=True),
        "foam": _principled("FTN_foam", (0.92, 0.95, 0.96), roughness=0.6, alpha=0.7),
        "stone": _principled("FTN_limestone", (0.42, 0.39, 0.34), roughness=0.75),
        "dark_stone": _principled("FTN_basalt", (0.12, 0.12, 0.12), roughness=0.55),
        "gravel": _principled("FTN_gravel", (0.42, 0.40, 0.36), roughness=0.95, bump=0.3, bump_scale=60.0),
        "metal": _principled("FTN_bronze", (0.35, 0.22, 0.12), roughness=0.35),
        "mist": _volume("FTN_mist", (0.9, 0.94, 0.97), 0.6),
    }


# --- geometry --------------------------------------------------------------------


def _object(name, mesh_or_curve, collection, material):
    obj = bpy.data.objects.new(name, mesh_or_curve)
    collection.objects.link(obj)
    if material is not None:
        mesh_or_curve.materials.append(material)
    return obj


def lathe(name, profile, collection, material, centre, segments=96, smooth=True):
    """A surface of revolution about a vertical axis through `centre`, from (radius, z) points."""
    cx, cy = centre
    bm = bmesh.new()
    rings = []
    for r, z in profile:
        if r <= 1e-6:
            rings.append([bm.verts.new((cx, cy, z))])
        else:
            rings.append([bm.verts.new((cx + r * math.cos(2 * math.pi * i / segments), cy + r * math.sin(2 * math.pi * i / segments), z)) for i in range(segments)])
    for a, b in zip(rings, rings[1:]):
        for i in range(segments):
            j = (i + 1) % segments
            if len(a) == 1 and len(b) == 1:
                continue
            if len(a) == 1:
                bm.faces.new((a[0], b[i], b[j]))
            elif len(b) == 1:
                bm.faces.new((a[i], b[0], a[j]))
            else:
                bm.faces.new((a[i], b[i], b[j], a[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    if smooth:
        for poly in mesh.polygons:
            poly.use_smooth = True
    return _object(name, mesh, collection, material)


def disc(name, collection, material, centre, radius, z, segments=96):
    return lathe(name, [(0.0, z), (radius, z)], collection, material, centre, segments)


def box(name, collection, material, corners, z0, z1):
    """A prism over a plan polygon (counter-clockwise points)."""
    bm = bmesh.new()
    low = [bm.verts.new((x, y, z0)) for x, y in corners]
    high = [bm.verts.new((x, y, z1)) for x, y in corners]
    bm.faces.new(list(reversed(low)))
    bm.faces.new(high)
    n = len(corners)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((low[i], low[j], high[j], high[i]))
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return _object(name, mesh, collection, material)


def tubes(name, paths, collection, material, radius):
    """Thin tubes along polylines: jets and falling strands."""
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = radius
    curve.bevel_resolution = 2
    curve.use_fill_caps = True
    for path in paths:
        spline = curve.splines.new("POLY")
        spline.points.add(len(path) - 1)
        for point, co in zip(spline.points, path):
            point.co = (*co, 1.0)
    return _object(name, curve, collection, material)


def arc(start, end, apex_rise, steps=24):
    """A parabola from `start` to `end` that rises `apex_rise` above the higher end: a jet's path."""
    s, e = Vector(start), Vector(end)
    top = max(s.z, e.z) + apex_rise
    # z(t) = s.z + b t + c t^2 with z(1) = e.z and peak value `top`; solve for b
    dz = e.z - s.z
    b = 2 * (top - s.z) + 2 * math.sqrt(max((top - s.z) * (top - e.z), 0.0))
    c = dz - b
    return [((s.x + (e.x - s.x) * t), (s.y + (e.y - s.y) * t), s.z + b * t + c * t * t) for t in (i / steps for i in range(steps + 1))]


def sheet(name, collection, material, centre, r0, z0, r1, z1, segments=96, steps=10, belly=0.15):
    """A curtain of water falling from a rim at (r0, z0) to (r1, z1), bowed outward like a weir."""
    profile = []
    for i in range(steps + 1):
        t = i / steps
        r = r0 + (r1 - r0) * math.sqrt(t) + belly * math.sin(math.pi * t) * 0.3
        z = z0 + (z1 - z0) * t * t
        profile.append((r, z))
    return lathe(name, profile, collection, material, centre, segments)


# --- the room --------------------------------------------------------------------


def room_geometry(design):
    room = design["rooms"][0]
    centre = tuple(room["crown"]["centre_m"])
    piers = {p["id"]: tuple(p["position_m"][:2]) for p in room["piers"]}
    bearings = [math.atan2(y - centre[1], x - centre[0]) for x, y in piers.values()]
    mids = []
    for bay in room["bays"]:
        a, b = piers[bay["from"]], piers[bay["to"]]
        mids.append(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2))
    entrance = min(mids, key=lambda m: m[1])  # the bay facing south, where the figure and the cameras arrive
    crown = room["crown"]
    return {"centre": centre, "pier_bearings": bearings, "entrance": entrance, "crown_ring_r": crown["radius_m"], "crown_z": crown["height_m"]}


# --- the seven variants ----------------------------------------------------------

VARIANTS = [
    ("mirror", "Mirror pool", "A round pool 4 m across, its water a few centimetres below a thin stone lip, almost flush with the floor. Still, dark and shallow (about 0.3 m), so the timber and the crown are seen again in it. No sound."),
    ("oculus", "Rain from the crown", "Water dropped in strands from a drip ring hung under the crown ring, 6 m down into a ring channel on the floor. The room's centre becomes a column of falling water you can walk round. Needs the building to carry a gutter and a supply up a pier: a change to the building, not just the floor."),
    ("tiered", "Tiered basin", "The classic: a low basin 2.8 m across, a pedestal and an upper bowl spilling a sheet into it, a jet in the middle about 1.6 m high. A strong centre that faces every bay alike."),
    ("arches", "Eight arching jets", "One jet from in front of each pier, arcing about 1.4 m up into a small pool at the centre. The jets repeat the eight arches overhead at a small scale. Noisy, lively; spray drifts in wind."),
    ("rill", "Rill and bubbler", "A narrow channel, 0.3 m wide, runs in from the entrance bay to a small round pool where a bubbler stirs the surface. Water leads you in. Quiet, and leaves the floor open on both sides."),
    ("rimflow", "Overflowing drum", "A stone drum at seat height (0.45 m), 2 m across, brim full, its water sheeting over the whole rim into a gravel trough. A place to sit with a hand in the water; a steady soft sound."),
    ("mist", "Mist ring", "A ring of fine nozzles in a dark stone disc breathes a low cloud of mist under the crown, in among which you stand. Cools the room in summer; nothing to see when it is off but the disc."),
]


def build_mirror(col, m, g):
    c = g["centre"]
    lathe("FTN_mirror_basin", [(1.75, GROUND_Z - 0.3), (2.0, GROUND_Z - 0.3), (2.0, 0.02), (2.25, 0.02), (2.25, GROUND_Z + 0.001)], col, m["stone"], c, 128)
    disc("FTN_mirror_floor", col, m["dark_stone"], c, 2.0, GROUND_Z - 0.3, 128)
    disc("FTN_mirror_water", col, m["still"], c, 2.0, -0.005, 128)


def build_oculus(col, m, g):
    c, r, top = g["centre"], g["crown_ring_r"] * 0.8, g["crown_z"] - 0.35
    # a drip ring hung under the crown ring, and the channel it falls into
    lathe("FTN_oculus_drip_ring", [(r - 0.06, top), (r + 0.06, top), (r + 0.06, top + 0.05), (r - 0.06, top + 0.05), (r - 0.06, top)], col, m["metal"], c, 96)
    lathe("FTN_oculus_channel", [(r - 0.45, GROUND_Z + 0.001), (r - 0.45, 0.06), (r - 0.3, 0.06), (r - 0.3, GROUND_Z + 0.002), (r + 0.3, GROUND_Z + 0.002), (r + 0.3, 0.06), (r + 0.45, 0.06), (r + 0.45, GROUND_Z + 0.001)], col, m["stone"], c, 128, smooth=False)
    disc("FTN_oculus_centre_stone", col, m["stone"], c, r - 0.45, 0.06, 96)
    lathe("FTN_oculus_channel_water", [(r - 0.3, 0.04), (r + 0.3, 0.04)], col, m["ripple"], c, 128)
    rng = random.Random(7)
    strands = []
    for i in range(72):
        a = 2 * math.pi * i / 72 + rng.uniform(-0.01, 0.01)
        x, y = c[0] + r * math.cos(a), c[1] + r * math.sin(a)
        z = top
        while z > 0.0:  # each strand breaks into drops as it falls
            length = rng.uniform(0.15, 0.9) * (0.4 + z / top)
            strands.append([(x, y, z), (x, y, max(z - length, -0.02))])
            z -= length + rng.uniform(0.04, 0.25) * (1.2 - z / top)
    tubes("FTN_oculus_rain", strands, col, m["moving"], 0.006)


def build_tiered(col, m, g):
    c = g["centre"]
    lathe("FTN_tiered_basin", [(1.25, GROUND_Z + 0.001), (1.25, 0.42), (1.4, 0.45), (1.48, 0.42), (1.5, GROUND_Z + 0.001)], col, m["stone"], c, 128)
    disc("FTN_tiered_basin_water", col, m["ripple"], c, 1.25, 0.34, 128)
    lathe("FTN_tiered_pedestal", [(0.0, 0.34), (0.22, 0.34), (0.14, 0.5), (0.11, 0.75), (0.16, 0.88), (0.0, 0.88)], col, m["stone"], c, 48)
    lathe("FTN_tiered_bowl", [(0.0, 0.84), (0.25, 0.86), (0.5, 0.95), (0.62, 1.04), (0.6, 1.06), (0.48, 0.99), (0.0, 0.98)], col, m["stone"], c, 96)
    disc("FTN_tiered_bowl_water", col, m["ripple"], c, 0.55, 1.03, 96)
    sheet("FTN_tiered_spill", col, m["falling"], c, 0.62, 1.04, 0.78, 0.35)
    lathe("FTN_tiered_jet", [(0.0, 1.03), (0.03, 1.05), (0.02, 1.5), (0.06, 1.62), (0.0, 1.66)], col, m["moving"], c, 24)
    top = (c[0], c[1], 1.62)
    tubes("FTN_tiered_jet_fall", [arc(top, (c[0] + 0.42 * math.cos(a), c[1] + 0.42 * math.sin(a), 1.03), 0.04, 12) for a in (2 * math.pi * i / 20 for i in range(20))], col, m["moving"], 0.008)
    disc("FTN_tiered_foam", col, m["foam"], c, 0.12, 1.035, 24)


def build_arches(col, m, g):
    c = g["centre"]
    lathe("FTN_arches_pool_rim", [(0.85, GROUND_Z + 0.001), (0.85, 0.25), (1.0, 0.25), (1.0, GROUND_Z + 0.001)], col, m["stone"], c, 96, smooth=False)
    disc("FTN_arches_pool_water", col, m["ripple"], c, 0.85, 0.18, 96)
    disc("FTN_arches_paving", col, m["dark_stone"], c, 3.3, GROUND_Z + 0.004, 128)
    paths = []
    for a in g["pier_bearings"]:
        nozzle = (c[0] + 2.9 * math.cos(a), c[1] + 2.9 * math.sin(a), 0.03)
        land = (c[0] + 0.3 * math.cos(a), c[1] + 0.3 * math.sin(a), 0.18)
        paths.append(arc(nozzle, land, 1.25, 32))
        lathe(f"FTN_arches_nozzle_{len(paths)}", [(0.0, 0.0), (0.05, 0.0), (0.04, 0.035), (0.0, 0.035)], col, m["metal"], nozzle[:2], 16)
    tubes("FTN_arches_jets", paths, col, m["moving"], 0.018)
    disc("FTN_arches_foam", col, m["foam"], c, 0.4, 0.185, 48)


def build_rill(col, m, g):
    c, e = Vector((*g["centre"], 0)), Vector((*g["entrance"], 0))
    d = (e - c).normalized()
    n = Vector((-d.y, d.x, 0))
    start, end = c + d * 0.55, c + d * (e - c).length * 1.25  # out through the bay to beyond the piers
    w, edge = 0.15, 0.12

    def strip(a, b, half):
        return [tuple(a + n * half)[:2], tuple(b + n * half)[:2], tuple(b - n * half)[:2], tuple(a - n * half)[:2]]

    box("FTN_rill_edge_left", col, m["stone"], [tuple(start + n * w)[:2], tuple(end + n * w)[:2], tuple(end + n * (w + edge))[:2], tuple(start + n * (w + edge))[:2]][::-1], GROUND_Z, 0.07)
    box("FTN_rill_edge_right", col, m["stone"], [tuple(start - n * (w + edge))[:2], tuple(end - n * (w + edge))[:2], tuple(end - n * w)[:2], tuple(start - n * w)[:2]][::-1], GROUND_Z, 0.07)
    box("FTN_rill_bed", col, m["dark_stone"], strip(start, end, w)[::-1], GROUND_Z, GROUND_Z + 0.005)
    box("FTN_rill_water", col, m["still"], strip(start, end, w)[::-1], GROUND_Z + 0.005, 0.045)
    cc = tuple(c)[:2]
    lathe("FTN_rill_pool_rim", [(0.6, GROUND_Z + 0.001), (0.6, 0.08), (0.75, 0.08), (0.75, GROUND_Z + 0.001)], col, m["stone"], cc, 96, smooth=False)
    disc("FTN_rill_pool_water", col, m["ripple"], cc, 0.6, 0.05, 96)
    lathe("FTN_rill_bubble", [(0.0, 0.13), (0.08, 0.11), (0.16, 0.045), (0.0, 0.045)], col, m["moving"], cc, 32)


def build_rimflow(col, m, g):
    c = g["centre"]
    lathe("FTN_rimflow_trough", [(0.95, GROUND_Z + 0.001), (0.95, -0.01), (1.45, -0.01), (1.45, 0.03), (1.6, 0.03), (1.6, GROUND_Z + 0.001)], col, m["stone"], c, 128, smooth=False)
    disc("FTN_rimflow_gravel", col, m["gravel"], c, 1.45, 0.0, 128)
    lathe("FTN_rimflow_drum", [(0.0, 0.0), (0.92, 0.0), (0.92, 0.43), (1.0, 0.43), (1.0, 0.0)], col, m["dark_stone"], c, 128)
    disc("FTN_rimflow_water", col, m["still"], c, 1.0, 0.445, 128)
    sheet("FTN_rimflow_sheet", col, m["falling"], c, 1.0, 0.445, 1.07, 0.01, steps=12, belly=0.05)
    lathe("FTN_rimflow_wet_rim", [(1.0, 0.445), (1.012, 0.43)], col, m["moving"], c, 128)


def build_mist(col, m, g):
    c = g["centre"]
    lathe("FTN_mist_disc", [(0.0, 0.02), (2.2, 0.02), (2.3, GROUND_Z + 0.001)], col, m["dark_stone"], c, 128)
    disc("FTN_mist_film", col, m["still"], c, 2.1, 0.022, 128)
    for i in range(24):
        a = 2 * math.pi * i / 24
        p = (c[0] + 1.6 * math.cos(a), c[1] + 1.6 * math.sin(a))
        lathe(f"FTN_mist_nozzle_{i}", [(0.0, 0.0), (0.025, 0.0), (0.02, 0.04), (0.0, 0.04)], col, m["metal"], p, 12)
    cloud = lathe("FTN_mist_cloud", [(0.0, 0.02), (2.6, 0.02), (2.9, 0.4), (2.4, 1.1), (1.2, 1.5), (0.0, 1.4)], col, m["mist"], c, 64)
    cloud.display_type = "WIRE" if not bpy.app.background else "TEXTURED"


BUILDERS = {"mirror": build_mirror, "oculus": build_oculus, "tiered": build_tiered, "arches": build_arches, "rill": build_rill, "rimflow": build_rimflow, "mist": build_mist}


# --- switching between them --------------------------------------------------------


def show(key):
    for k, title, _ in VARIANTS:
        col = bpy.data.collections.get(f"{ROOT}: {title}")
        if col:
            col.hide_viewport = col.hide_render = k != key


def _on_change(self, context):
    show(self.bower_fountain)


class FTN_PT_panel(bpy.types.Panel):
    bl_label = "Water under the Bower"
    bl_idname = "FTN_PT_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Fountains"

    def draw(self, context):
        layout = self.layout
        layout.prop(context.scene, "bower_fountain", expand=True)
        note = dict((k, n) for k, _, n in VARIANTS)[context.scene.bower_fountain]
        box = layout.box()
        words, line = note.split(), ""
        for word in words:  # the sidebar does not wrap text
            if len(line) + len(word) > 38:
                box.label(text=line)
                line = ""
            line += word + " "
        box.label(text=line)
        row = layout.row()
        row.operator("ftn.camera", text="Under").which = "CAM_fountain_under"
        row.operator("ftn.camera", text="Approach").which = "CAM_fountain_approach"
        row.operator("ftn.camera", text="Up").which = "CAM_fountain_up"


class FTN_OT_camera(bpy.types.Operator):
    bl_idname = "ftn.camera"
    bl_label = "Look through"
    which: bpy.props.StringProperty()

    def execute(self, context):
        context.scene.camera = bpy.data.objects[self.which]
        for area in context.screen.areas:
            if area.type == "VIEW_3D":
                area.spaces.active.region_3d.view_perspective = "CAMERA"
        return {"FINISHED"}


def register_ui():
    for cls in (FTN_PT_panel, FTN_OT_camera):
        old = getattr(bpy.types, cls.__name__, None)
        if old is not None:
            bpy.utils.unregister_class(old)
        bpy.utils.register_class(cls)
    bpy.types.Scene.bower_fountain = bpy.props.EnumProperty(name="Water", items=[(k, t, n) for k, t, n in VARIANTS], update=_on_change)


# --- the scene ---------------------------------------------------------------------


def camera(name, location, target, lens):
    cam = bpy.data.objects.get(name)
    if cam is None:
        cam = bpy.data.objects.new(name, bpy.data.cameras.new(name))
        bpy.context.scene.collection.objects.link(cam)
    cam.data.lens = lens
    cam.data.clip_start = 0.05
    cam.location = location
    cam.rotation_euler = (Vector(target) - Vector(location)).to_track_quat("-Z", "Y").to_euler()
    return cam


def light_the_scene(scene):
    for engine in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            scene.render.engine = engine
            break
        except TypeError:
            continue
    eevee = scene.eevee
    for attr, value in (("use_raytracing", True), ("taa_render_samples", 48), ("use_shadows", True), ("volumetric_tile_size", "4")):
        if hasattr(eevee, attr):
            try:
                setattr(eevee, attr, value)
            except (TypeError, AttributeError):
                pass
    scene.view_settings.view_transform = "AgX" if "AgX" in [i.identifier for i in scene.view_settings.bl_rna.properties["view_transform"].enum_items] else "Filmic"
    world = scene.world or bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    nodes, links = world.node_tree.nodes, world.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputWorld")
    bg = nodes.new("ShaderNodeBackground")
    grad = nodes.new("ShaderNodeTexGradient")
    coords = nodes.new("ShaderNodeTexCoord")
    sep = nodes.new("ShaderNodeSeparateXYZ")
    ramp = nodes.new("ShaderNodeValToRGB")
    links.new(coords.outputs["Generated"], sep.inputs[0])
    links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[0].color = 0.5, (0.78, 0.82, 0.84, 1)
    ramp.color_ramp.elements[1].position, ramp.color_ramp.elements[1].color = 0.85, (0.32, 0.5, 0.75, 1)
    links.new(ramp.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 1.0
    links.new(bg.outputs["Background"], out.inputs["Surface"])
    del grad
    if SKY.exists():  # the Poly Haven sky the inhabited-room study fetches; the plain gradient otherwise
        env = nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(str(SKY), check_existing=True)
        mapping = nodes.new("ShaderNodeMapping")
        mapping.inputs["Rotation"].default_value = (0.0, 0.0, math.radians(-60))
        coords2 = nodes.new("ShaderNodeTexCoord")
        links.new(coords2.outputs["Generated"], mapping.inputs["Vector"])
        links.new(mapping.outputs["Vector"], env.inputs["Vector"])
        links.new(env.outputs["Color"], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = 0.8
    sun = bpy.data.objects.get("FTN_sun")
    if sun is None:
        sun = bpy.data.objects.new("FTN_sun", bpy.data.lights.new("FTN_sun", "SUN"))
        scene.collection.objects.link(sun)
    sun.data.energy = 3.0 if SKY.exists() else 4.0
    sun.data.angle = math.radians(1.5)
    sun.rotation_euler = (math.radians(38), 0.0, math.radians(35))  # mid-afternoon from the south-west


def colour_the_bower():
    """The Bower's materials carry only a viewport colour; give EEVEE the same colour to render."""
    finish = {"BOWER_ground": ((0.30, 0.34, 0.22), 0.95), "BOWER_figure": ((0.22, 0.22, 0.25), 0.6)}
    for mat in bpy.data.materials:
        if not mat.name.startswith("BOWER_"):
            continue
        mat.use_nodes = True
        bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf is None:
            continue
        colour, rough = finish.get(mat.name, (tuple(mat.diffuse_color)[:3], 0.65))
        bsdf.inputs["Base Color"].default_value = (*colour, 1.0)
        bsdf.inputs["Roughness"].default_value = rough
        if mat.name == "BOWER_ground" and (GRAVEL / "gravel_ground_01_diff_1k.jpg").exists():
            _texture(mat, bsdf, GRAVEL, "gravel_ground_01", "1k", scale=0.6)


def _texture(mat, bsdf, folder, name, res, scale):
    """Image maps (colour, roughness, normal) on object coordinates, `scale` repeats a metre."""
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    coords, mapping = nodes.new("ShaderNodeTexCoord"), nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (scale, scale, scale)
    links.new(coords.outputs["Object"], mapping.inputs["Vector"])

    def image(kind, colour):
        node = nodes.new("ShaderNodeTexImage")
        node.image = bpy.data.images.load(str(folder / f"{name}_{kind}_{res}.jpg"), check_existing=True)
        if not colour:
            node.image.colorspace_settings.name = "Non-Color"
        links.new(mapping.outputs["Vector"], node.inputs["Vector"])
        return node

    links.new(image("diff", True).outputs["Color"], bsdf.inputs["Base Color"])
    links.new(image("rough", False).outputs["Color"], bsdf.inputs["Roughness"])
    normal = nodes.new("ShaderNodeNormalMap")
    links.new(image("nor_gl", False).outputs["Color"], normal.inputs["Color"])
    links.new(normal.outputs["Normal"], bsdf.inputs["Normal"])


def clear_startup_scene():
    for obj in list(bpy.data.objects):
        if not obj.get("bower_generated"):
            bpy.data.objects.remove(obj, do_unlink=True)
    for col in list(bpy.data.collections):
        if col.name.startswith(ROOT):
            bpy.data.collections.remove(col)


def build(detail="draft"):
    if str(REPO) not in sys.path:
        sys.path.insert(0, str(REPO))
    from bower import topology
    from bower.blender_scene import build_design

    scene = bpy.context.scene
    clear_startup_scene()
    design = topology.load(DESIGN)
    report = build_design(scene, design, detail)
    if "timber" in design:
        from bower.blender_ground import build_ground
        from bower.blender_lines import build_lines
        from bower.lines import design_lines

        strung = design_lines(design)
        build_lines(scene, design, groups=strung)
        build_ground(scene, design, groups=strung)
    for obj in bpy.data.objects:  # the planning aids are left out of the look
        if obj.get("bower_kind") in ("handle", "control_polygon", "guide"):
            obj.hide_viewport = obj.hide_render = True
    colour_the_bower()

    g = room_geometry(design)
    m = materials()
    root = bpy.data.collections.new(ROOT)
    scene.collection.children.link(root)
    for key, title, note in VARIANTS:
        col = bpy.data.collections.new(f"{ROOT}: {title}")
        root.children.link(col)
        BUILDERS[key](col, m, g)
        for obj in col.objects:
            obj["fountain_note"] = note
    c = g["centre"]
    camera("CAM_fountain_under", (c[0] + 2.6, c[1] - 4.4, 1.55), (c[0] - 0.2, c[1] + 0.6, 1.1), 18)
    camera("CAM_fountain_approach", (c[0] - 3.0, c[1] - 13.0, 1.6), (c[0], c[1], 1.2), 28)
    camera("CAM_fountain_up", (c[0] + 1.3, c[1] - 1.8, 1.4), (c[0] - 0.1, c[1] + 0.3, 5.6), 14)
    scene.camera = bpy.data.objects["CAM_fountain_under"]
    light_the_scene(scene)
    register_ui()
    scene.bower_fountain = "mirror"
    show("mirror")
    return {"detail": detail, "timber": report.get("rooms", [{}])[0].get("timber", {}).get("members") if report.get("rooms") else None, "variants": [k for k, _, _ in VARIANTS]}


def render_all(folder, size=(1280, 800)):
    scene = bpy.context.scene
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.resolution_percentage = 100
    written = []
    for key, _, _ in VARIANTS:
        show(key)
        for cam in ("CAM_fountain_under", "CAM_fountain_approach", "CAM_fountain_up"):
            scene.camera = bpy.data.objects[cam]
            scene.render.filepath = str(folder / f"{key}_{cam.split('_')[-1]}.jpg")
            scene.render.image_settings.file_format = "JPEG"
            bpy.ops.render.render(write_still=True)
            written.append(scene.render.filepath)
    return written


def _set_viewport():
    """In a window: look through the 'under' camera, in material preview, with the sidebar on the Fountains tab."""
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == "VIEW_3D":
                space = area.spaces.active
                space.shading.type = "MATERIAL"
                space.shading.use_scene_world = True
                space.shading.use_scene_lights = True
                space.show_region_ui = True
                space.region_3d.view_perspective = "CAMERA"
                space.clip_start = 0.05
                for region in area.regions:
                    if region.type == "UI":
                        try:
                            region.active_panel_category = "Fountains"
                        except (AttributeError, TypeError):
                            pass
    return None


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    detail = "full" if "--full" in args else "draft"
    report = build(detail)
    render = next((a.split("=", 1)[1] for a in args if a.startswith("--render=")), None)
    if render:
        report["views"] = render_all(render if Path(render).is_absolute() else REPO / render)
    if not bpy.app.background:
        bpy.app.timers.register(_set_viewport, first_interval=0.5)
    print(__import__("json").dumps(report))


if __name__ == "__main__":
    main()
