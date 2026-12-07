"""The hollow and its garden: the Bower standing in a small wetland landscape, with a planted garden about it. A design study.

    blender --background --factory-startup --python studies/hollow/hollow.py -- --render=<folder>   build, write the data, render the views
    blender --python studies/hollow/hollow.py                                                       build and leave a window
    add --full for the Bower's full detail (draft otherwise); --views=a,b to render only some; --no-export to skip the data files

Inside the piers the ground falls to a pool with no edge. Water seeps from a ledge of mossy rocks on a hummock to the
north-west, falls thinly from a lip into a small basin, runs down a stepped runnel lying in its own shallow valley, and
leaves by an overflow through bay B8 into a shallow bog that is drawn out to the south-west as a wet swale. A timber
deck, one ribbon, crosses from bay B1 to bay B5 and swells beside the pool's east side, with a bench on its outer edge.

About it lies a garden of radius 22 m: a step-free loop path of bound gravel that turns to a low boardwalk over the bog,
an arrival path, a spur to a sun circle, a hide on the bog and a bench under the trees; and four planted zones (a scented
low meadow to the south, tall grasses to the east, a woodland edge to the north, a wet meadow to the west).

This study is mostly a source of data. The plants are meant to be grown elsewhere (three.js) from the files it writes:

    planting.json   species (all numbers provisional), zones with matrix densities, drift outlines, specimen trees and
                    shrubs, the climber on each pier                                                         (garden.py)
    senses.json     what can be heard and smelt, where, when                                                 (garden.py)
    layout.json     c and the piers, a height grid and ground masks (layout_heights.bin, layout_masks.bin),
                    water bodies, path and deck centrelines, seats, stones, people
    hollow.glb      the land and the made things: terrain (with its zone colours), water, deck, paths, benches,
                    rocks and logs; no plants, no Bower, no people (git-ignored, remade by this script)

The plants drawn in Blender are stand-ins that show the layout: one merged mesh of tufts per drift and per zone's matrix,
tinted with the species' summer colour. Ferns, shrubs, trees, rocks and logs are borrowed Poly Haven models; the three
people are Microsoft Rocketbox avatars.

Everything is set out from design.json's crown centre c and its piers: nothing of the building is hard-coded. The land
is one height function h(x, y) in land.py, written with numpy so that it can be checked outside Blender.

Borrowed assets (not in git) are listed in assets.json and fetched into the shared folder ../inhabited-room/assets by
fetch_assets.py beside this file. The Bower itself, its colouring, the sky and the cameras come from ../fountains/fountains.py.
"""
import importlib.util
import json
import math
import random
import struct
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import garden  # noqa: E402
import land  # noqa: E402
from land import WL, BASIN_WL, PATH_W, polar, smooth, along, to_polyline, inside_polygon  # noqa: E402,F401

try:
    import bpy
    from mathutils import Matrix, Vector
except ImportError:  # the land and the garden can be checked without Blender
    bpy = None

REPO = HERE.parents[1]
DESIGN = REPO / "design.json"
ASSETS = HERE.parent / "inhabited-room" / "assets"
MODELS = ASSETS / "polyhaven" / "models"
TEXTURES = ASSETS / "polyhaven" / "textures"
ROCKETBOX = ASSETS / "rocketbox"
SCRATCH_VIEWS = ["arrive", "under", "landing", "seep", "frog", "plan", "section",
                 "garden_plan", "aerial", "approach", "sun_circle", "hide", "north_bench"]


COUNTS = {}  # objects made, by kind, for the report


def count(kind, n=1):
    COUNTS[kind] = COUNTS.get(kind, 0) + n


def _fountains():
    spec = importlib.util.spec_from_file_location("fountains_study", HERE.parent / "fountains" / "fountains.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


F = _fountains() if bpy is not None else None


def collection(name, parent=None):
    col = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    parent = parent or bpy.context.scene.collection
    if col.name not in parent.children:
        parent.children.link(col)
    return col


def mesh_object(name, verts, faces, col, material=None, smooth_shade=False, kind=None):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(map(float, v)) for v in verts], [], [list(map(int, f)) for f in faces])
    mesh.validate()
    if smooth_shade:
        mesh.shade_smooth()
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    if material is not None:
        mesh.materials.append(material)
    if kind:
        obj["hollow_kind"] = kind
        count(kind)
    return obj


# --- materials -----------------------------------------------------------------------


def _image(nodes, links, coord, tex, size_m, tint, rot=0.31):
    mapping = nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (1.0 / size_m, 1.0 / size_m, 1.0)
    mapping.inputs["Rotation"].default_value = (0.0, 0.0, rot)
    links.new(coord, mapping.inputs["Vector"])
    img = nodes.new("ShaderNodeTexImage")
    img.image = bpy.data.images.load(str(TEXTURES / tex / f"{tex}_diff_1k.jpg"), check_existing=True)
    links.new(mapping.outputs["Vector"], img.inputs["Vector"])
    mix = nodes.new("ShaderNodeMix")
    mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
    mix.inputs[0].default_value = 1.0
    mix.inputs[7].default_value = (*tint, 1.0)
    links.new(img.outputs["Color"], mix.inputs[6])
    return mix.outputs[2]


def terrain_material():
    """Leaf litter, with meadow grass, moss, mud and pebbles laid over it by the mesh's colour attribute
    `zones` (R moss, G pebble, B mud, A grass), each edge broken by noise. `wet` darkens and glosses."""
    mat = bpy.data.materials.new("HOL_ground")
    mat.use_nodes = True
    nt = mat.node_tree
    n, link = nt.nodes, nt.links.new
    n.clear()
    out, p = n.new("ShaderNodeOutputMaterial"), n.new("ShaderNodeBsdfPrincipled")
    geo = n.new("ShaderNodeNewGeometry")
    zones = n.new("ShaderNodeAttribute")
    zones.attribute_name = "zones"
    wet = n.new("ShaderNodeAttribute")
    wet.attribute_name = "wet"
    sep = n.new("ShaderNodeSeparateColor")
    link(zones.outputs["Color"], sep.inputs[0])
    wet_sep = n.new("ShaderNodeSeparateColor")
    link(wet.outputs["Color"], wet_sep.inputs[0])
    noise = n.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 0.9
    noise.inputs["Detail"].default_value = 5.0
    link(geo.outputs["Position"], noise.inputs["Vector"])
    fine = n.new("ShaderNodeTexNoise")
    fine.inputs["Scale"].default_value = 4.0
    fine.inputs["Detail"].default_value = 3.0
    link(geo.outputs["Position"], fine.inputs["Vector"])
    nsep = n.new("ShaderNodeSeparateColor")
    link(noise.outputs["Color"], nsep.inputs[0])

    def ragged(mask, wobble):
        add = n.new("ShaderNodeMath")
        add.operation = "MULTIPLY_ADD"
        link(wobble, add.inputs[0])
        add.inputs[1].default_value = 0.9
        link(mask, add.inputs[2])
        add2 = n.new("ShaderNodeMath")
        add2.operation = "MULTIPLY_ADD"
        link(fine.outputs["Fac"], add2.inputs[0])
        add2.inputs[1].default_value = 0.35
        link(add.outputs[0], add2.inputs[2])
        rng = n.new("ShaderNodeMapRange")
        rng.interpolation_type, rng.clamp = "SMOOTHSTEP", True
        rng.inputs["From Min"].default_value, rng.inputs["From Max"].default_value = 0.82, 0.98  # mask 0.5 + wobble 0.45 + fine 0.17 sits at the middle
        link(add2.outputs[0], rng.inputs["Value"])
        return rng.outputs["Result"]

    pos = geo.outputs["Position"]
    colour = _image(n, nt.links, pos, "forest_leaves_02", 2.2, (0.85, 0.78, 0.7))
    layers = [
        ("leafy_grass", 2.6, (0.75, 0.85, 0.55), zones.outputs["Alpha"], nsep.outputs[0]),
        ("mossy_rock", 2.0, (0.42, 0.62, 0.28), sep.outputs[0], nsep.outputs[1]),
        ("brown_mud_02", 2.0, (0.8, 0.75, 0.68), sep.outputs[2], nsep.outputs[2]),
        ("river_small_rocks", 1.2, (0.9, 0.88, 0.82), sep.outputs[1], noise.outputs["Fac"]),
    ]
    for tex, size, tint, mask, wobble in layers:
        mix = n.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        link(ragged(mask, wobble), mix.inputs[0])
        link(colour, mix.inputs[6])
        link(_image(n, nt.links, pos, tex, size, tint), mix.inputs[7])
        colour = mix.outputs[2]
    darken = n.new("ShaderNodeMix")
    darken.data_type, darken.blend_type = "RGBA", "MULTIPLY"
    link(wet_sep.outputs[0], darken.inputs[0])
    link(colour, darken.inputs[6])
    darken.inputs[7].default_value = (0.5, 0.5, 0.48, 1.0)
    cut = n.new("ShaderNodeMix")  # seen from below (in the section) the ground reads as soil
    cut.data_type = "RGBA"
    link(geo.outputs["Backfacing"], cut.inputs[0])
    link(darken.outputs[2], cut.inputs[6])
    cut.inputs[7].default_value = (0.10, 0.07, 0.045, 1.0)
    link(cut.outputs[2], p.inputs["Base Color"])
    rough = n.new("ShaderNodeMapRange")
    link(wet_sep.outputs[0], rough.inputs["Value"])
    rough.inputs["To Min"].default_value, rough.inputs["To Max"].default_value = 0.95, 0.3
    link(rough.outputs["Result"], p.inputs["Roughness"])
    p.inputs["Specular IOR Level"].default_value = 0.3
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.25
    link(fine.outputs["Fac"], bump.inputs["Height"])
    link(bump.outputs["Normal"], p.inputs["Normal"])
    link(p.outputs["BSDF"], out.inputs["Surface"])
    mat.diffuse_color = (0.3, 0.3, 0.2, 1.0)
    return mat


def pool_material():
    """Still, dark, reflective water, thin enough at the beach for the pebbles to show: alpha from the
    water's depth, kept on the mesh as the attribute `depth`."""
    mat = bpy.data.materials.new("HOL_pool_water")
    mat.use_nodes = True
    nt = mat.node_tree
    n, link = nt.nodes, nt.links.new
    n.clear()
    out, p = n.new("ShaderNodeOutputMaterial"), n.new("ShaderNodeBsdfPrincipled")
    depth = n.new("ShaderNodeAttribute")
    depth.attribute_name = "depth"
    alpha = n.new("ShaderNodeMapRange")
    alpha.interpolation_type = "SMOOTHSTEP"
    link(depth.outputs["Fac"], alpha.inputs["Value"])
    alpha.inputs["From Min"].default_value, alpha.inputs["From Max"].default_value = 0.0, 0.35
    alpha.inputs["To Min"].default_value, alpha.inputs["To Max"].default_value = 0.18, 0.96
    link(alpha.outputs["Result"], p.inputs["Alpha"])
    tint = n.new("ShaderNodeMix")
    tint.data_type = "RGBA"
    link(alpha.outputs["Result"], tint.inputs[0])
    tint.inputs[6].default_value = (0.09, 0.10, 0.07, 1.0)
    tint.inputs[7].default_value = (0.008, 0.016, 0.014, 1.0)
    link(tint.outputs[2], p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = 0.025
    p.inputs["IOR"].default_value = 1.33
    noise, bump = n.new("ShaderNodeTexNoise"), n.new("ShaderNodeBump")
    noise.inputs["Scale"].default_value = 2.5
    bump.inputs["Strength"].default_value = 0.015
    link(noise.outputs["Fac"], bump.inputs["Height"])
    link(bump.outputs["Normal"], p.inputs["Normal"])
    link(p.outputs["BSDF"], out.inputs["Surface"])
    mat.diffuse_color = (0.02, 0.04, 0.04, 0.8)
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "DITHERED"
    return mat


def pool_water(site, col, mat):
    """The pool's surface at WL, out past the shore: the ground hides what lies above the water."""
    N, K = 300, 46
    th = np.linspace(0, 2 * np.pi, N, endpoint=False)
    reach = site.pool_r(th) + 0.45
    k = np.linspace(0.0, 1.0, K)
    X = site.pc[0] + k[:, None] * reach[None, :] * np.cos(th)[None, :]
    Y = site.pc[1] + k[:, None] * reach[None, :] * np.sin(th)[None, :]
    X, Y = np.concatenate([[site.pc[0]], X[1:].ravel()]), np.concatenate([[site.pc[1]], Y[1:].ravel()])
    depth = WL - site.heights(X, Y)
    verts = np.stack([X, Y, np.full_like(X, WL)], -1)
    faces = [(0, 1 + j, 1 + (j + 1) % N) for j in range(N)]
    for i in range(K - 2):
        b0, b1 = 1 + i * N, 1 + (i + 1) * N
        for j in range(N):
            q = (b0 + j, b1 + j, b1 + (j + 1) % N, b0 + (j + 1) % N)
            if max(depth[v] for v in q) > -0.03:
                faces.append(q)
    obj = mesh_object("HOL_water_pool", verts, faces, col, mat, kind="water")
    att = obj.data.attributes.new("depth", "FLOAT", "POINT")
    att.data.foreach_set("value", np.clip(depth, 0, 2).astype(np.float32))
    return obj


def ribbon(name, pts, zs, half, col, mat, kind="water"):
    verts, faces = [], []
    for i, (p, z) in enumerate(zip(pts, zs)):
        d = pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]
        d = d / max(np.linalg.norm(d), 1e-9)
        nrm = np.array([-d[1], d[0]])
        for k in (-1.0, 0.0, 1.0):
            q = p + nrm * half * k
            verts.append((q[0], q[1], z))
        if i:
            b = 3 * (i - 1)
            faces += [(b, b + 3, b + 4, b + 1), (b + 1, b + 4, b + 5, b + 2)]
    return mesh_object(name, verts, faces, col, mat, kind=kind)


def disc(name, centre, radius, z, col, mat, n=48, kind="water"):
    verts = [(centre[0], centre[1], z)] + [(centre[0] + radius * math.cos(2 * math.pi * i / n), centre[1] + radius * math.sin(2 * math.pi * i / n), z) for i in range(n)]
    faces = [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)]
    return mesh_object(name, verts, faces, col, mat, kind=kind)


# --- borrowed models -------------------------------------------------------------------

_LOADED = {}


class Proxy:
    """A home-made mesh dressed like a borrowed one, so that `place` treats both alike."""

    def __init__(self, mesh, name):
        self.data, self.name, self.scale, self.material_slots = mesh, name, (1.0, 1.0, 1.0), []


def variants(asset, prefer=("LOD1", "LOD2", "LOD0", "LOD3")):
    """The mesh objects of a Poly Haven model, one level of detail of each, linked; with their sizes."""
    if asset in _LOADED:
        return _LOADED[asset]
    path = MODELS / asset / f"{asset}_1k.blend"
    if asset.startswith("tree_small"):
        prefer = ("LOD1", "LOD2")
    with bpy.data.libraries.load(str(path), link=True) as (src, dst):
        drop = ("geometry_nodes", "geonodes", "moss_strand", "_tiny_", "_small_") + (("leaves", "_trunk") if asset.startswith("tree_small") else ())
        names = [nm for nm in src.objects if not any(w in nm[len(asset):] for w in drop)
                 and not nm.endswith("_geo")]
        groups = {}
        for nm in names:
            base, lod = (nm.rsplit("_LOD", 1)[0], "LOD" + nm.rsplit("_LOD", 1)[1]) if "_LOD" in nm else (nm, "")
            groups.setdefault(base, {})[lod] = nm
        dst.objects = [next((lods[p] for p in prefer if p in lods), next(iter(lods.values()))) for _, lods in sorted(groups.items())]
    out = []
    for obj in dst.objects:
        if obj is None or obj.type != "MESH":
            continue
        bb = np.array([v[:] for v in obj.bound_box]) * np.array(obj.scale)
        out.append({"obj": obj, "lo": bb.min(0), "hi": bb.max(0), "dims": bb.max(0) - bb.min(0)})
    _LOADED[asset] = out
    print(f"asset {asset}: " + ", ".join(f"{v['obj'].name} {v['dims'][0]:.2f}x{v['dims'][1]:.2f}x{v['dims'][2]:.2f}" for v in out))
    return out


def place(kind, var, col, at, yaw, scale, tilt=(0.0, 0.0)):
    """A linked duplicate of a mesh: its own transform, the source's mesh data."""
    n = COUNTS.get(kind, 0)
    src = var["obj"]
    obj = bpy.data.objects.new(f"HOL_{kind}_{n:03d}", src.data)
    for i, slot in enumerate(src.material_slots):
        if slot.link == "OBJECT" and i < len(obj.material_slots):
            obj.material_slots[i].link = "OBJECT"
            obj.material_slots[i].material = slot.material
    sc = np.array(src.scale) * (np.array(scale, float) if np.ndim(scale) else np.full(3, float(scale)))
    obj.scale = tuple(sc)
    obj.rotation_euler = (tilt[0], tilt[1], float(yaw))
    obj.location = tuple(map(float, at))
    obj["hollow_kind"] = kind
    obj["hollow_source"] = src.name
    col.objects.link(obj)
    count(kind)
    return obj


def place_on_ground(site, kind, var, col, x, y, yaw, scale, sink=0.02, tilt=(0.0, 0.0)):
    sz = scale[2] if np.ndim(scale) else scale
    z = site.h1(x, y) - sink - var["lo"][2] * sz
    return place(kind, var, col, (x, y, z), yaw, scale, tilt)


# --- procedural plants: rushes, irises, lily pads, moss cushions --------------------------


def rush_mesh(name, rng, blades, height, width, mat):
    verts, faces = [], []
    for _ in range(blades):
        a = rng.uniform(0, 2 * math.pi)
        r0 = rng.uniform(0.0, 0.07)
        bx, by = r0 * math.cos(a), r0 * math.sin(a)
        H = height * rng.uniform(0.55, 1.0)
        lean = rng.uniform(0.05, 0.35) * H
        la = a + rng.uniform(-0.6, 0.6)
        w = width * rng.uniform(0.7, 1.2)
        segs = 6
        base = len(verts)
        px, py = -math.sin(la + 1.2), math.cos(la + 1.2)
        for k in range(segs + 1):
            t = k / segs
            cx, cy = bx + math.cos(la) * lean * t * t, by + math.sin(la) * lean * t * t
            z = H * t * (1 - 0.15 * t * lean / H)
            hw = w * (1 - t) ** 0.8 / 2 + 0.0008
            verts += [(cx + px * hw, cy + py * hw, z), (cx - px * hw, cy - py * hw, z)]
            if k:
                b = base + 2 * (k - 1)
                faces.append((b, b + 1, b + 3, b + 2))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.shade_smooth()
    mesh.materials.append(mat)
    return {"obj": Proxy(mesh, name), "lo": np.zeros(3), "hi": np.array([0, 0, height]), "dims": np.array([0.3, 0.3, height])}


def lily_mesh(mat):
    n, verts = 28, [(0.0, 0.0, 0.0)]
    notch = math.radians(28)
    for i in range(n + 1):
        a = notch / 2 + (2 * math.pi - notch) * i / n
        verts.append((0.5 * math.cos(a), 0.5 * math.sin(a), 0.004 * math.sin(i)))
    faces = [(0, i + 1, i + 2) for i in range(n)]
    mesh = bpy.data.meshes.new("HOL_lily_pad_mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.materials.append(mat)
    return {"obj": Proxy(mesh, "lily_pad"), "lo": np.zeros(3), "hi": np.zeros(3), "dims": np.array([1.0, 1.0, 0.0])}


def moss_mesh(mat, seed):
    import bmesh
    rng = random.Random(seed)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.5)
    for v in bm.verts:
        v.co.z = max(v.co.z, -0.05) * 0.28
        v.co *= 1.0 + rng.uniform(-0.12, 0.12)
    mesh = bpy.data.meshes.new(f"HOL_moss_mesh_{seed}")
    bm.to_mesh(mesh)
    bm.free()
    mesh.shade_smooth()
    mesh.materials.append(mat)
    return {"obj": Proxy(mesh, "moss_cushion"), "lo": np.array([-0.5, -0.5, -0.02]), "hi": np.array([0.5, 0.5, 0.22]), "dims": np.array([1.0, 1.0, 0.25])}


# --- the seep: rock face, sheen, drips --------------------------------------------------


class Keep:
    """Discs that later placements keep out of: (x, y, radius)."""

    def __init__(self):
        self.discs = []

    def add(self, x, y, r):
        self.discs.append((float(x), float(y), float(r)))

    def clear(self, x, y, margin=0.0):
        if not self.discs:
            return np.ones(np.shape(x), bool)
        d = np.array(self.discs)
        dist = np.hypot(np.asarray(x)[..., None] - d[:, 0], np.asarray(y)[..., None] - d[:, 1]) - d[:, 2]
        return np.all(dist > margin, axis=-1)


def seep(site, col, m, keep):
    rocks = variants("rock_moss_set_01") + variants("rock_moss_set_02")
    boulder = variants("boulder_01")
    S, fwd = site.hummock, site.to_c
    lat = np.array([-fwd[1], fwd[0]])
    a_lat = math.atan2(lat[1], lat[0])
    rng = random.Random(4)
    spec = [  # lateral, forward from the hummock's centre, top of the stone, width
        (-0.65, 0.30, 0.82, 0.95), (0.0, 0.25, 0.90, 1.05), (0.68, 0.32, 0.76, 0.9),
        (-1.0, 0.62, 0.36, 0.7), (-0.42, 0.60, 0.40, 0.55), (0.45, 0.58, 0.38, 0.55), (1.0, 0.62, 0.30, 0.7),
        (0.06, 0.45, 0.50, 0.48),
    ]
    for i, (v, u, top, width) in enumerate(spec):
        var = rocks[(i * 5 + 2) % len(rocks)]
        s = width / max(var["dims"][0], var["dims"][1])
        p = S + fwd * u + lat * v
        foot = min(site.h1(*(p + fwd * width * 0.45)), site.h1(*p)) - 0.12  # the stone runs down into the ground in front
        s = (s, s, max(s, (top - foot) / var["dims"][2]))
        yaw = (a_lat if var["dims"][0] >= var["dims"][1] else a_lat - math.pi / 2) + rng.uniform(-0.25, 0.25)
        place("seep_rock", var, col, (p[0], p[1], top - var["hi"][2] * s[2]), yaw, s)
        keep.add(p[0], p[1], width * 0.55)
    # the sitting boulder beside the basin, broad and low
    var = boulder[0]
    bp = site.basin + np.array([math.cos(math.radians(22)), math.sin(math.radians(22))]) * 0.85
    s = (0.62, 0.55, 0.42)
    place("sitting_boulder", var, col, (bp[0], bp[1], site.h1(*bp) + 0.40 - var["hi"][2] * s[2]), math.radians(30), s)
    keep.add(bp[0], bp[1], 0.6)
    site.seat = bp
    keep.add(site.basin[0], site.basin[1], 0.35)
    site.seep_eye = site.basin + site.to_c * 2.3 + lat * 0.9
    keep.add(site.seep_eye[0], site.seep_eye[1], 0.7)


def ray(origin, direction, distance=5.0):
    dg = bpy.context.evaluated_depsgraph_get()
    hit, loc, nrm, _, obj, _ = bpy.context.scene.ray_cast(dg, Vector(origin), Vector(direction).normalized(), distance=distance)
    if hit:
        return np.array(loc), np.array(nrm), obj
    return None


def box_mesh(name, w, d, h):
    verts = [(x, y, z) for z in (0, h) for y in (-d / 2, d / 2) for x in (-w / 2, w / 2)]
    faces = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    return mesh


def linked(name, mesh, col, loc, yaw, mat, kind):
    obj = bpy.data.objects.new(name, mesh)
    if not mesh.materials:
        mesh.materials.append(mat)
    obj.location, obj.rotation_euler = tuple(map(float, loc)), (0.0, 0.0, float(yaw))
    obj["hollow_kind"] = kind
    col.objects.link(obj)
    count(kind)
    return obj


def sweep(name, path, profile, col, mat, kind):
    """A closed profile (offset across, z) swept along a list of (x, y, nx, ny) points."""
    verts, faces, k = [], [], len(profile)
    for i, (x, y, nx, ny) in enumerate(path):
        for off, z in profile:
            verts.append((x + nx * off, y + ny * off, z))
        if i:
            b = k * (i - 1)
            faces += [(b + j, b + (j + 1) % k, b + k + (j + 1) % k, b + k + j) for j in range(k)]
    faces += [tuple(range(k))[::-1], tuple(range(k * (len(path) - 1), k * len(path)))]
    return mesh_object(name, verts, faces, col, mat, kind=kind)


def build_bower(detail):
    if str(REPO) not in sys.path:
        sys.path.insert(0, str(REPO))
    from bower import topology
    from bower.blender_scene import build_design

    scene = bpy.context.scene
    F.clear_startup_scene()
    design = topology.load(DESIGN)
    build_design(scene, design, detail)
    if "timber" in design:
        from bower.blender_ground import build_ground
        from bower.blender_lines import build_lines
        from bower.lines import design_lines

        strung = design_lines(design)
        build_lines(scene, design, groups=strung)
        build_ground(scene, design, groups=strung)
    for obj in bpy.data.objects:
        if obj.get("bower_kind") in ("handle", "control_polygon", "guide") or obj.name in ("CTX_ground", "CTX_scale_figure"):
            obj.hide_viewport = obj.hide_render = True
    F.colour_the_bower()
    return design


def section_cut(site, col):
    """The cut face of the ground on the section plane through pc, drawn only in the section view."""
    view = np.array([math.cos(math.radians(45)), math.sin(math.radians(45))])
    along_cut = np.array([-view[1], view[0]])
    ts = np.linspace(-16, 16, 641)
    p = site.pc[None, :] + ts[:, None] * along_cut[None, :] + view * 0.02
    h = site.heights(p[:, 0], p[:, 1])
    verts = [(q[0], q[1], z - 0.004) for q, z in zip(p, h)] + [(q[0], q[1], -3.0) for q in p]
    n = len(p)
    faces = [(i, n + i, n + i + 1, i + 1) for i in range(n - 1)]
    for i in range(n - 1):  # the water, cut, between its surface and the bed
        if h[i] < WL and h[i + 1] < WL:
            b = len(verts)
            verts += [(p[i][0], p[i][1], WL), (p[i + 1][0], p[i + 1][1], WL), (p[i + 1][0], p[i + 1][1], h[i + 1]), (p[i][0], p[i][1], h[i])]
            faces.append((b, b + 3, b + 2, b + 1))
    soil = F._principled("HOL_section_soil", (0.0, 0.0, 0.0), roughness=1.0, emission=((0.36, 0.27, 0.18), 1.0))
    water = F._principled("HOL_section_water", (0.0, 0.0, 0.0), roughness=1.0, emission=((0.45, 0.6, 0.7), 1.0))
    obj = mesh_object("HOL_section_cut", verts, faces, col, soil, kind="section_cut")
    obj.data.materials.append(water)
    obj.data.polygons.foreach_set("material_index", [0] * (n - 1) + [1] * (len(faces) - (n - 1)))
    obj.hide_render = obj.hide_viewport = True
    return obj


def _set_viewport():
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == "VIEW_3D":
                space = area.spaces.active
                space.shading.type = "MATERIAL"
                space.shading.use_scene_world = True
                space.shading.use_scene_lights = True
                space.region_3d.view_perspective = "CAMERA"
                space.clip_start = 0.05
    return None


RECORD = {"stones": [], "people": [], "seats": []}  # what layout.json lists, gathered while building


def materials():
    timber = bpy.data.materials.get("BOWER_timber")
    wood = tuple(timber.diffuse_color)[:3] if timber else (0.72, 0.52, 0.30)
    return {
        "ground": terrain_material(),
        "pool": pool_material(),
        "ripple": F._principled("HOL_rippled_water", (0.03, 0.045, 0.035), roughness=0.12, ior=1.33, alpha=0.85, bump=0.15, bump_scale=14.0),
        "film": F._principled("HOL_basin_water", (0.02, 0.035, 0.03), roughness=0.02, ior=1.33, bump=0.03, bump_scale=8.0),
        "bog": F._principled("HOL_bog_water", (0.03, 0.035, 0.022), roughness=0.04, ior=1.33, alpha=0.92, bump=0.02, bump_scale=4.0),
        "wet_rock": F._principled("HOL_wet_rock", (0.018, 0.02, 0.016), roughness=0.08, ior=1.33, alpha=0.9, bump=0.3, bump_scale=40.0),
        "trickle": F._principled("HOL_trickle", (0.55, 0.62, 0.65), roughness=0.02, transmission=0.4, ior=1.33, alpha=0.7, emission=((0.85, 0.92, 0.95), 0.08), streaks=True),
        "fall": F._principled("HOL_fall", (0.6, 0.7, 0.75), roughness=0.02, transmission=0.5, ior=1.33, alpha=0.55, emission=((0.85, 0.92, 0.95), 0.08), streaks=True),
        "timber": F._principled("HOL_timber", wood, roughness=0.7, bump=0.15, bump_scale=30.0),
        "post": F._principled("HOL_timber_post", tuple(c * 0.75 for c in wood), roughness=0.8),
        "gravel": F._principled("HOL_bound_gravel", (0.30, 0.26, 0.20), roughness=0.95, bump=0.6, bump_scale=120.0),
        "lily": F._principled("HOL_lily_pad", (0.03, 0.07, 0.018), roughness=0.5, bump=0.1, bump_scale=25.0),
        "moss": F._principled("HOL_moss", (0.07, 0.17, 0.02), roughness=1.0, bump=1.0, bump_scale=90.0),
        "standin": standin_material(),
    }


def standin_material():
    """The stand-in plants: one material, the colour from each vertex's `standin_colour`."""
    mat = bpy.data.materials.new("HOL_plant_standin")
    mat.use_nodes = True
    nt = mat.node_tree
    n, link = nt.nodes, nt.links.new
    n.clear()
    out, p, a = n.new("ShaderNodeOutputMaterial"), n.new("ShaderNodeBsdfPrincipled"), n.new("ShaderNodeAttribute")
    a.attribute_name = "standin_colour"
    link(a.outputs["Color"], p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = 0.75
    link(p.outputs["BSDF"], out.inputs["Surface"])
    mat.diffuse_color = (0.2, 0.3, 0.1, 1.0)
    return mat


# --- the terrain and the water ---------------------------------------------------------


def terrain(site, col, mat):
    """One polar mesh about c: fine (0.07 m) out to r 6.8, 0.2 m through the garden to r 24, then coarsening to 45 m."""
    radii, r = [], 0.07
    while r < 45.0:
        radii.append(r)
        if r < 6.8:
            r += 0.07
        elif r < 24.0:
            r += min(0.07 + 0.06 * (r - 6.8), 0.2)
        else:
            r += min(0.2 + 0.1 * (r - 24.0), 2.0)
    radii = np.array(radii)
    N = 720
    a = np.linspace(0, 2 * np.pi, N, endpoint=False)
    X = (site.c[0] + radii[:, None] * np.cos(a)[None, :]).ravel()
    Y = (site.c[1] + radii[:, None] * np.sin(a)[None, :]).ravel()
    X, Y = np.concatenate([[site.c[0]], X]), np.concatenate([[site.c[1]], Y])
    f = site.fields(X, Y)
    z = site.zones(f)
    verts = np.stack([X, Y, f["h"]], -1)
    faces = [(0, 1 + j, 1 + (j + 1) % N) for j in range(N)]
    for i in range(len(radii) - 1):
        b0, b1 = 1 + i * N, 1 + (i + 1) * N
        faces += [(b0 + j, b1 + j, b1 + (j + 1) % N, b0 + (j + 1) % N) for j in range(N)]
    obj = mesh_object("HOL_terrain", verts, faces, col, mat, smooth_shade=True, kind="terrain")
    zones = obj.data.color_attributes.new("zones", "FLOAT_COLOR", "POINT")
    zones.data.foreach_set("color", np.stack([z["moss"], z["pebble"], z["mud"], z["grass"]], -1).astype(np.float32).ravel())
    wet = obj.data.color_attributes.new("wet", "FLOAT_COLOR", "POINT")
    w = z["wet"].astype(np.float32)
    gz = garden.zone_of(site, f).astype(np.float32) / 10.0
    wet.data.foreach_set("color", np.stack([w, w, w, np.ones_like(w)], -1).ravel())
    pz = obj.data.attributes.new("garden_zone", "FLOAT", "POINT")
    pz.data.foreach_set("value", gz * 10.0)
    obj.data.color_attributes.active_color = zones
    obj.data.color_attributes.render_color_index = obj.data.color_attributes.find("zones")
    obj["zones"] = ("colour attribute zones: R moss, G pebbles, B mud, A mown meadow (outside the garden only); leaf litter and soil where all are 0. "
                    "Colour attribute wet: wetness in R, G, B. Float attribute garden_zone: 1 south, 2 east, 3 north, 4 west, 5 bog, 6 hollow, 0 outside.")
    print(f"terrain: {len(verts)} vertices, {len(faces)} faces")
    return obj


def fan(name, outline, z, col, mat, kind="water"):
    outline = np.asarray(outline)
    centre = outline.mean(axis=0)
    verts = [(centre[0], centre[1], z)] + [(p[0], p[1], z) for p in outline]
    n = len(outline)
    faces = [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)]
    return mesh_object(name, verts, faces, col, mat, kind=kind)


def waters(site, col, m):
    pool_water(site, col, m["pool"])
    # the runnel: a rippled strip a few centimetres over its bed, sampled finely so that its steps show
    t = np.linspace(0.04, site.runnel_main, 260)
    pts = np.array([along(site.runnel, ti)[0] for ti in t])
    ribbon("HOL_water_runnel", pts, site.runnel_bed(t) + 0.03, 0.12, col, m["ripple"])
    disc("HOL_water_seep_basin", site.basin, 0.31, BASIN_WL, col, m["film"])
    t = np.linspace(site.overflow_shore, 0.97, 80)
    pts = np.array([along(site.overflow, ti)[0] for ti in t])
    ribbon("HOL_water_overflow", pts, site.overflow_bed(t) + 0.025, 0.2, col, m["ripple"])
    for k, q in enumerate(site.bog_pools):
        q["outline"] = site.water_outline(q["centre"], q["level"], q["r"] * 2.2, 64)
        fan(f"HOL_water_bog_{k}", q["outline"], q["level"], col, m["bog"])


# --- the seep's water: dark wet rock, bright trickles, a thin fall from a lip --------------


def lip_stone(site, col, keep):
    """A flat stone at the back of the basin, its edge overhanging the water by a hand, 0.27 m above it."""
    rocks = variants("rock_moss_set_02")
    flat = sorted(rocks, key=lambda v: v["dims"][2] / max(v["dims"][:2]))[0]
    fwd = site.to_c
    centre = site.basin - fwd * 0.42
    top = BASIN_WL + 0.27
    s = 0.62 / max(flat["dims"][:2])
    sz = (s, s, max(s * 0.6, (top - site.h1(*centre) + 0.25) / flat["dims"][2]))
    yaw = math.atan2(site.lat[1], site.lat[0])
    place("seep_rock", flat, col, (centre[0], centre[1], top - flat["hi"][2] * sz[2]), yaw, sz)
    site.lip = site.basin - fwd * 0.16
    site.lip_z = top
    RECORD["stones"].append({"kind": "seep lip stone", "position_m": [round(float(centre[0]), 3), round(float(centre[1]), 3), round(top, 3)], "size_m": 0.62})


def seep_water(site, col, m):
    """Six wet streaks down the face, each a broad dark glossy band with a bright thread of water in it; the fall."""
    bpy.context.view_layer.update()
    S, fwd, lat = site.hummock, site.to_c, site.lat
    for k, v in enumerate((-0.62, -0.36, -0.12, 0.1, 0.34, 0.6)):
        rows = []
        for z in np.linspace(0.86, BASIN_WL + 0.005, 30):
            base = S + fwd * 1.5 + lat * (v + 0.04 * math.sin(z * 7 + k))
            got = ray((base[0], base[1], z), (-fwd[0], -fwd[1], -0.1), 1.8)
            if got is not None and got[2].name.startswith("HOL_seep_rock"):
                rows.append((got[0], got[1], z))
        if len(rows) < 3:
            continue
        for name, mat, w0, lift in ((f"HOL_seep_wet_{k}", m["wet_rock"], 0.11, 0.004), (f"HOL_seep_trickle_{k}", m["trickle"], 0.022, 0.009)):
            verts, faces = [], []
            for i, (loc, nrm, z) in enumerate(rows):
                w = w0 * (1.0 + 0.35 * math.sin(z * 11 + k * 2))
                q = loc + nrm * lift
                for side in (-1, 1):
                    verts.append(tuple(q + np.array([lat[0], lat[1], 0.0]) * w * side))
                if i:
                    b = 2 * (i - 1)
                    faces.append((b, b + 1, b + 3, b + 2))
            mesh_object(name, verts, faces, col, mat, kind="seep_water")
    # the fall: a thin curved sheet off the lip, 0.12 m wide, down 0.27 m into the basin
    verts, faces = [], []
    p0, z0 = site.lip, site.lip_z - 0.01
    for i, t in enumerate(np.linspace(0, 1, 14)):
        q = p0 + fwd * (0.06 * t + 0.03 * t * t)
        z = z0 - (z0 - BASIN_WL) * t ** 1.6
        w = 0.06 * (1 - 0.25 * t)
        for side in (-1, 1):
            verts.append((q[0] + lat[0] * w * side, q[1] + lat[1] * w * side, z))
        if i:
            b = 2 * (i - 1)
            faces.append((b, b + 1, b + 3, b + 2))
    mesh_object("HOL_seep_fall", verts, faces, col, m["fall"], kind="seep_water")
    # rings where it lands
    disc("HOL_seep_splash", site.lip + fwd * 0.09, 0.07, BASIN_WL + 0.003, col, m["trickle"], 20, kind="seep_water")


def drape(name, centre, size, col, mat, step=0.035, only=("HOL_seep_rock",)):
    """A sheet of moss laid over whatever is below: a small grid of rays, kept where they hit rock facing up."""
    n = int(size / step)
    hits = {}
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            if (i * i + j * j) * step * step > size * size * (0.8 + 0.2 * math.sin(i * 1.3 + j * 0.7)):
                continue
            x, y = centre[0] + i * step, centre[1] + j * step
            got = ray((x, y, 3.0), (0, 0, -1), 6.0)
            if got is None or got[1][2] < 0.35 or not any(got[2].name.startswith(o) for o in only):
                continue
            hits[(i, j)] = got[0] + got[1] * 0.012
    if len(hits) < 6:
        return None
    index, verts = {}, []
    for key, p in hits.items():
        index[key] = len(verts)
        verts.append(tuple(p))
    faces = []
    for (i, j) in hits:
        q = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
        if all(k in hits for k in q):
            zs = [hits[k][2] for k in q]
            if max(zs) - min(zs) < 0.06:
                faces.append(tuple(index[k] for k in q))
    if not faces:
        return None
    return mesh_object(name, verts, faces, col, mat, smooth_shade=True, kind="moss_sheet")


def moss(site, col, m, keep, rng):
    """Green cushions on the seep's rocks and the bank about them, and sheets of moss over the tops of some rocks."""
    bpy.context.view_layer.update()
    cushions = [moss_mesh(m["moss"], k) for k in range(3)]
    made, face = 0, site.hummock + site.to_c * 0.5
    for _ in range(700):
        if made >= 90:
            break
        a, r = rng.uniform(0, 2 * np.pi), math.sqrt(rng.uniform(0, 1.8 ** 2))
        x, y = face[0] + r * math.cos(a), face[1] + r * math.sin(a)
        got = ray((x, y, 3.0), (0, 0, -1), 6.0)
        if got is None or got[1][2] < 0.45:
            continue
        loc, nrm, obj = got
        if not (obj.name.startswith("HOL_seep_rock") or obj.name.startswith("HOL_terrain")) or loc[2] < BASIN_WL + 0.03:
            continue
        if float(site.fields(np.array([x]), np.array([y]))["d_basin"][0]) < 0.4:
            continue
        size = rng.uniform(0.08, 0.24)
        o = place("moss", cushions[made % 3], col, (loc[0], loc[1], loc[2] - 0.02), 0.0, (size, size, size * rng.uniform(0.5, 0.9)))
        o.rotation_mode = "QUATERNION"
        o.rotation_quaternion = Vector(tuple(nrm)).to_track_quat("Z", "Y") @ Matrix.Rotation(rng.uniform(0, 6.28), 4, "Z").to_quaternion()
        made += 1
    sheets = 0
    for o in [o for o in bpy.data.objects if o.name.startswith("HOL_seep_rock")]:
        c = o.matrix_world.translation
        for k in range(2):
            p = (c[0] + rng.uniform(-0.15, 0.15), c[1] + rng.uniform(-0.15, 0.15))
            if drape(f"HOL_moss_sheet_{sheets:02d}", p, rng.uniform(0.18, 0.32), col, m["moss"]) is not None:
                sheets += 1
    return made, sheets


# --- made things: the deck, the paths, the boardwalk, the seats ------------------------------


def boxes(name, quads, thick, col, mat, kind):
    """One mesh of many boards: each from its four top corners (x, y, z), given in order round, dropped by thick."""
    verts, faces = [], []
    for q in quads:
        b = len(verts)
        for x, y, z in q:
            verts.append((x, y, z))
        for x, y, z in q:
            verts.append((x, y, z - thick))
        faces += [(b, b + 1, b + 2, b + 3), (b + 7, b + 6, b + 5, b + 4)]
        faces += [(b + i, b + 4 + i, b + 4 + (i + 1) % 4, b + (i + 1) % 4) for i in range(4)]
    return mesh_object(name, verts, faces, col, mat, kind=kind)


def strip(name, pts, levels, profile, col, mat, kind):
    """A profile [(offset across, dz)] swept along points whose level varies."""
    verts, faces, k = [], [], len(profile)
    for i, (p, z) in enumerate(zip(pts, levels)):
        d = pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]
        d = d / max(np.linalg.norm(d), 1e-9)
        nrm = np.array([-d[1], d[0]])
        for off, dz in profile:
            verts.append((p[0] + nrm[0] * off, p[1] + nrm[1] * off, z + dz))
        if i:
            b = k * (i - 1)
            faces += [(b + j, b + k + j, b + k + j + 1, b + j + 1) for j in range(k - 1)]
    return mesh_object(name, verts, faces, col, mat, kind=kind)


POST = None


def post(site, col, m, q, top, kind="post"):
    global POST
    if POST is None:
        POST = box_mesh("HOL_post_mesh", 0.09, 0.09, 1.0)
    g = min(site.h1(*q), top - 0.05)
    o = linked(f"HOL_{kind}_{COUNTS.get(kind, 0):03d}", POST, col, (q[0], q[1], g - 0.2), 0.0, m["post"], kind)
    o.scale = (1.0, 1.0, max(top - g + 0.2, 0.05))
    return o


def bench_along(name, pts, inward, z, col, m, back=True, depth=0.48):
    """A bench along a line of points, its seat 0.45 m up and `depth` deep, measured inward; a low back on the line."""
    path = [(p[0], p[1], n[0], n[1]) for p, n in zip(pts, inward)]
    sweep(f"{name}_seat", path, [(0.06, z + 0.45), (0.06 + depth, z + 0.45), (0.06 + depth, z + 0.41), (0.06, z + 0.41)], bench_col(col), m["timber"], "bench")
    if back:
        sweep(f"{name}_back", path, [(0.02, z + 0.78), (0.08, z + 0.78), (0.08, z + 0.58), (0.02, z + 0.58)], bench_col(col), m["timber"], "bench")
    leg = box_mesh(f"{name}_leg_mesh", 0.08, depth, 0.41)
    L = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(np.asarray(pts), axis=0).T))])
    for i, s in enumerate(np.linspace(0.1, L[-1] - 0.1, max(2, int(L[-1] / 0.9) + 1))):
        k = int(np.searchsorted(L, s).clip(0, len(pts) - 1))
        q = np.asarray(pts[k]) + np.asarray(inward[k]) * (0.06 + depth / 2)
        linked(f"{name}_leg_{i:02d}", leg, bench_col(col), (q[0], q[1], z), math.atan2(inward[k][1], inward[k][0]) + math.pi / 2, m["post"], "bench")
        if back:
            q = np.asarray(pts[k]) + np.asarray(inward[k]) * 0.05
            o = linked(f"{name}_upright_{i:02d}", POST, bench_col(col), (q[0], q[1], z), 0.0, m["post"], "bench")
            o.scale = (0.6, 0.6, 0.78)
    mid = len(pts) // 2
    seat_line = [np.asarray(p) + np.asarray(n) * 0.06 for p, n in zip(pts, inward)] + [np.asarray(p) + np.asarray(n) * (0.06 + depth) for p, n in zip(pts, inward)][::-1]
    RECORD["seats"].append({"name": name, "outline": np.round(np.array(seat_line)[::2], 3).tolist(), "height_m": round(float(z + 0.45), 3),
                            "facing": np.round(np.asarray(inward[mid]), 3).tolist(), "back": back})
    return np.asarray(pts[mid]) + np.asarray(inward[mid]) * (0.06 + depth * 0.45), np.asarray(inward[mid])


def bench_col(col):
    return col


def deck(site, col, m):
    """One ribbon of boards, each square to the centreline (so the boards fan a little on the curves and never overlap);
    three stringers on posts; the bench along the outer edge of the swell, with a gap where the spur leaves."""
    global POST
    if POST is None:
        POST = box_mesh("HOL_post_mesh", 0.09, 0.09, 1.0)
    thick, pitch, board = 0.035, 0.15, 0.135
    L = site.walk_s[-1]
    quads = []
    for s0 in np.arange(0.02, L - board, pitch):
        a, b = site.deck_frame(s0), site.deck_frame(s0 + board)
        q = []
        for (p, n, hi, ho, z), sides in ((a, (1, -1)), (b, (-1, 1))):
            for sd in sides:
                e = p + n * (hi if sd > 0 else -ho)
                q.append((e[0], e[1], z))
        quads.append(q)
    boxes("HOL_deck_boards", quads, thick, col, m["timber"], "deck")
    for name, off in (("in", lambda hi, ho: hi - 0.1), ("mid", lambda hi, ho: 0.0), ("out", lambda hi, ho: -ho + 0.1)):
        pts, lev = [], []
        for s in np.arange(0.0, L, 0.1):
            p, n, hi, ho, z = site.deck_frame(s)
            pts.append(p + n * off(hi, ho))
            lev.append(z - thick)
        pts = np.array(pts)
        strip(f"HOL_deck_stringer_{name}", pts, np.array(lev), [(-0.035, -0.15), (-0.035, 0.0), (0.035, 0.0), (0.035, -0.15)], col, m["timber"], "deck")
        for i in range(0, len(pts), 12):
            post(site, col, m, pts[i], lev[i] - 0.15, "deck_post")
    # the bench: where the deck is widest, along its outer edge, facing the pool
    w = site.hw_in + site.hw_out
    sel = (w > 2.75) & (np.abs(site.walk_s - site.spur_s) > 1.0)
    runs, cur = [], []
    for i in range(len(sel)):
        if sel[i]:
            cur.append(i)
        elif cur:
            runs.append(cur)
            cur = []
    if cur:
        runs.append(cur)
    sits = []
    for k, run in enumerate(runs):
        if len(run) < 10:
            continue
        pts, inward = [], []
        for i in run[::2]:
            p, n, hi, ho, z = site.deck_frame(site.walk_s[i])
            pts.append(p - n * (ho - 0.02))
            inward.append(n)
        sits.append(bench_along(f"HOL_deck_bench_{k}", pts, inward, float(site.deck_level[run[0]]), col, m))
    site.deck_bench = sits


def paths(site, col, m):
    """Bound gravel ribbons 2.5 cm proud of the graded ground; a low timber boardwalk where the path crosses the wet."""
    made = {}
    for name, path in site.paths.items():
        pts, lev, bw = path["points"], path["level"], path["boardwalk"]
        timber = bw > 0.01
        runs, cur, state = [], [0], timber[0]
        for i in range(1, len(pts)):
            if timber[i] != state:
                runs.append((state, cur + [i]))
                cur, state = [i], timber[i]
            else:
                cur.append(i)
        runs.append((state, cur))
        for k, (is_timber, idx) in enumerate(runs):
            if len(idx) < 2:
                continue
            q, z = pts[idx], lev[idx]
            if not is_timber:
                strip(f"HOL_path_{name}_{k}", q, z, [(-PATH_W / 2 - 0.04, -0.05), (-PATH_W / 2, 0.0), (0.0, 0.004), (PATH_W / 2, 0.0), (PATH_W / 2 + 0.04, -0.05)], col, m["gravel"], "path")
            else:
                boardwalk_run(site, f"HOL_boardwalk_{name}_{k}", q, z, col, m)
        made[name] = round(float(path["s"][-1]), 1)
    return made


def boardwalk_run(site, name, pts, lev, col, m):
    thick = 0.035
    s = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(pts, axis=0).T))])
    quads = []
    half = PATH_W / 2

    def frame(si):
        i = int(np.clip(np.searchsorted(s, si), 1, len(s) - 1))
        f = (si - s[i - 1]) / max(s[i] - s[i - 1], 1e-9)
        p = pts[i - 1] + f * (pts[i] - pts[i - 1])
        d = (pts[i] - pts[i - 1]) / max(np.linalg.norm(pts[i] - pts[i - 1]), 1e-9)
        return p, np.array([-d[1], d[0]]), lev[i - 1] + f * (lev[i] - lev[i - 1])
    for s0 in np.arange(0.0, s[-1] - 0.13, 0.15):
        a, b = frame(s0), frame(s0 + 0.13)
        q = []
        for (p, n, z), sides in ((a, (1, -1)), (b, (-1, 1))):
            for sd in sides:
                e = p + n * half * sd
                q.append((e[0], e[1], z))
        quads.append(q)
    boxes(f"{name}_boards", quads, thick, col, m["timber"], "boardwalk")
    for off in (-half + 0.1, half - 0.1):
        strip(f"{name}_stringer_{'LR'[off > 0]}", pts + np.stack([-np.gradient(pts[:, 1]), np.gradient(pts[:, 0])], -1) / np.hypot(*np.gradient(pts, axis=0).T)[:, None] * off,
              lev - thick, [(-0.035, -0.14), (-0.035, 0.0), (0.035, 0.0), (0.035, -0.14)], col, m["timber"], "boardwalk")
        for si in np.arange(0.3, s[-1], 1.5):
            p, n, z = frame(si)
            post(site, col, m, p + n * off, z - thick - 0.14, "boardwalk_post")


def hide(site, col, m):
    """A 2.0 x 1.6 m timber platform off the bog boardwalk, its bench on the boardwalk side facing the open water and the Bower."""
    h = site.hide
    c, along_, toward = h["centre"], h["along"], h["toward"]
    L, W = h["size"]
    z = h["level"]
    corners = [c + along_ * L / 2 * a + toward * W / 2 * b for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    quads = []
    for k in range(int(L / 0.15)):
        a0, a1 = -L / 2 + k * 0.15, -L / 2 + k * 0.15 + 0.13
        q = [c + along_ * a0 - toward * W / 2, c + along_ * a0 + toward * W / 2, c + along_ * a1 + toward * W / 2, c + along_ * a1 - toward * W / 2]
        quads.append([(p[0], p[1], z) for p in q])
    boxes("HOL_hide_boards", quads, 0.035, col, m["timber"], "hide")
    for p in corners:
        post(site, col, m, c + (p - c) * 0.9, z - 0.035, "hide_post")
    pts = [c - toward * (W / 2 - 0.02) + along_ * a for a in np.linspace(-0.8, 0.8, 9)]
    return bench_along("HOL_hide_bench", pts, [toward] * len(pts), z, col, m)


def sun_circle(site, col, m):
    """A gravel circle 4.8 m across, and a curved bench along about 140 degrees of its north-east edge, facing in."""
    c, r, z = site.sun, site.sun_r, site.sun_level
    n = 96
    ring = [c + r * np.array([math.cos(a), math.sin(a)]) for a in np.linspace(0, 2 * np.pi, n, endpoint=False)]
    verts = [(c[0], c[1], z + 0.004)] + [(p[0], p[1], z) for p in ring] + [(c[0] + (p[0] - c[0]) * (r + 0.05) / r, c[1] + (p[1] - c[1]) * (r + 0.05) / r, z - 0.05) for p in ring]
    faces = [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)] + [(1 + i, 1 + n + i, 1 + n + (i + 1) % n, 1 + (i + 1) % n) for i in range(n)]
    mesh_object("HOL_sun_circle", verts, faces, col, m["gravel"], kind="path")
    mid = 20.0
    pts, inward = [], []
    for a in np.radians(np.linspace(mid - 70, mid + 70, 41)):
        e = np.array([math.cos(a), math.sin(a)])
        pts.append(c + e * (r - 0.05))
        inward.append(-e)
    return bench_along("HOL_sun_bench", pts, inward, z, col, m)


def north_bench(site, col, m):
    b = site.north_bench
    f = b["facing"]
    t = np.array([-f[1], f[0]])
    pts = [b["centre"] - f * 0.27 + t * a for a in np.linspace(-b["length"] / 2, b["length"] / 2, 7)]
    return bench_along("HOL_north_bench", pts, [f] * len(pts), b["level"] - 0.025, col, m)


def stepping_stones(site, col, keep):
    """Five flat stones from the deck's north leg westward through the ferns to the sitting boulder."""
    rocks = variants("rock_moss_set_02")
    flat = sorted(rocks, key=lambda v: v["dims"][2] / max(v["dims"][:2]))[:3]
    d = np.hypot(*(site.walk - site.seat).T)
    i = int(np.argmin(d + 100 * (site.walk_s < site.walk_s[-1] * 0.6)))
    p, n, hi, ho, z = site.deck_frame(site.walk_s[i])
    start = p + n * (hi + 0.4) if np.dot(n, site.seat - p) > 0 else p - n * (ho + 0.4)
    end = site.seat + (start - site.seat) / np.linalg.norm(start - site.seat) * 0.8
    across = np.array([-(end - start)[1], (end - start)[0]]) / np.linalg.norm(end - start)
    rng = random.Random(12)
    k = max(3, int(np.linalg.norm(end - start) / 0.55))
    for j in range(k):
        t = j / max(k - 1, 1)
        q = start + (end - start) * t + across * 0.15 * math.sin(t * 5.0)
        var = flat[j % len(flat)]
        size = rng.uniform(0.45, 0.6)
        s = size / max(var["dims"][:2])
        sc = (s, s, s * 0.35)
        place("stepping_stone", var, col, (q[0], q[1], site.h1(*q) + 0.05 - var["hi"][2] * sc[2]), rng.uniform(0, 6.28), sc)
        keep.add(q[0], q[1], size * 0.55)
        RECORD["stones"].append({"kind": "stepping stone", "position_m": [round(float(q[0]), 3), round(float(q[1]), 3), round(site.h1(*q) + 0.05, 3)], "size_m": round(size, 2)})


def stones_and_wood(site, col, m, keep, rng):
    """Dead wood (a trunk from the west bank into the pool, its roots; a stump and branches; a log in the bog);
    stones by the runnel, two or three across it at each step, on the shore and the beach."""
    pc = site.pc
    trunk = variants("dead_tree_trunk")[0]
    bank_end, water_end = pc + np.array([-2.4, -0.4]), pc + np.array([-0.7, -0.05])
    d = water_end - bank_end
    L = float(np.linalg.norm(d))
    s = 3.2 / trunk["dims"][0]
    z0, z1 = site.h1(*bank_end) + 0.06, WL - 0.06
    mid = (bank_end + water_end) / 2
    obj = place("dead_trunk", trunk, col, (mid[0], mid[1], (z0 + z1) / 2), math.atan2(d[1], d[0]), s, tilt=(0.0, math.atan2(z0 - z1, L)))
    centre_local = Vector(tuple((trunk["lo"] + trunk["hi"]) / 2 * s))
    obj.location = Vector(obj.location) - obj.rotation_euler.to_matrix() @ centre_local
    keep.add(bank_end[0], bank_end[1], 0.5)
    keep.add(mid[0], mid[1], 0.4)
    roots = variants("root_cluster_01")[0]
    rp = bank_end - d / L * 0.35
    place_on_ground(site, "root_plate", roots, col, rp[0], rp[1], math.atan2(d[1], d[0]) + math.pi / 2, 0.28, sink=0.1)
    keep.add(rp[0], rp[1], 0.7)
    sp = site.piers["P3"] + np.array([-1.0, 0.85])
    place_on_ground(site, "stump", variants("tree_stump_01")[0], col, sp[0], sp[1], 0.7, 0.55, sink=0.06)
    keep.add(sp[0], sp[1], 0.5)
    for i, var in enumerate(variants("dry_branches_medium_01")):
        bp = sp + np.array([0.75 + 0.08 * i, -0.45 - 0.06 * i])
        place_on_ground(site, "branch_pile", var, col, bp[0], bp[1], 0.4 + 0.5 * i, 1.15, sink=-0.05 * i)
    keep.add(sp[0] + 0.75, sp[1] - 0.45, 0.6)
    lp = site.bog + site.bog_axis * 0.3 + np.array([-site.bog_axis[1], site.bog_axis[0]]) * 1.6
    place_on_ground(site, "dead_trunk", variants("dead_tree_trunk_02")[0], col, lp[0], lp[1], math.atan2(site.bog_axis[1], site.bog_axis[0]), 0.55, sink=0.12)
    keep.add(lp[0], lp[1], 1.0)
    for name, p in (("dead trunk into the pool", mid), ("root plate", rp), ("stump", sp), ("branch pile", sp + np.array([0.75, -0.45])), ("log in the bog", lp)):
        RECORD["stones"].append({"kind": "log: " + name, "position_m": [round(float(p[0]), 3), round(float(p[1]), 3), round(site.h1(*p), 3)], "size_m": None})

    rocks = variants("rock_moss_set_01") + variants("rock_moss_set_02")
    stone_at = []
    for t, side in ((0.12, 1), (0.42, -1), (0.66, 1), (0.88, -1)):
        p, dd = along(site.runnel, t * site.runnel_main)
        stone_at.append((p + np.array([-dd[1], dd[0]]) * side * rng.uniform(0.38, 0.5), rng.uniform(0.3, 0.45), "runnel bank stone", 0.45))
    for t in site.runnel_steps:  # the stones the water steps over: one in the bed just below the lip of the step, one each side
        p, dd = along(site.runnel, t * site.runnel_main)
        nrm = np.array([-dd[1], dd[0]])
        hw = float(site.runnel_hw(np.array([t]))[0])
        stone_at.append((p + dd * 0.04, 2 * hw * 0.8, "step stone", 0.62))
        for side in (-1, 1):
            stone_at.append((p + nrm * side * (hw + 0.08) - dd * 0.05, rng.uniform(0.22, 0.32), "step side stone", 0.5))
    for th in (105, 150, 172, 280, 300):
        stone_at.append((polar(pc, th, site.pool_r(math.radians(th)) + 0.15), rng.uniform(0.35, 0.55), "shore stone", 0.45))
    for th in (-95, -88, -60):
        stone_at.append((polar(pc, th, site.waterline_r(math.radians(th)) + 0.2), rng.uniform(0.3, 0.45), "beach stone", 0.45))
    stone_at.append((polar(pc, -70, site.waterline_r(math.radians(-70)) - 0.25), 0.4, "beach stone", 0.45))
    flat = sorted(rocks, key=lambda v: v["dims"][2] / max(v["dims"][:2]))
    for p, size, kind, sink in stone_at:
        var = flat[0] if kind == "step stone" else rocks[rng.integers(len(rocks))]
        sc = size / max(var["dims"][:2])
        sc3 = (sc, sc, sc * (0.45 if kind == "step stone" else 1.0))
        place("stone", var, col, (p[0], p[1], site.h1(*p) - var["lo"][2] * sc3[2] - sink * var["dims"][2] * sc3[2]), rng.uniform(0, 6.28), sc3)
        keep.add(p[0], p[1], size * 0.5)
        RECORD["stones"].append({"kind": kind, "position_m": [round(float(p[0]), 3), round(float(p[1]), 3), round(site.h1(*p), 3)], "size_m": round(float(size), 2)})


# --- stand-in plants, from planting.json ---------------------------------------------------

FLOWERING = {"spire", "button", "umbel", "plume", "daisy"}
HEADS_TOO = {"caltha_palustris", "mentha_aquatica", "iris_pseudacorus", "calamintha_nepeta", "thymus_serpyllum", "geranium_rozanne", "epimedium_rubrum", "iris_sibirica"}
LEAF = np.array([0.20, 0.30, 0.10])


def _rgb(hexs):
    return np.array([int(hexs[i:i + 2], 16) / 255.0 for i in (1, 3, 5)]) ** 2.2


def scatter_in(poly, density, rng):
    """Points in a polygon at about `density` per m², on a jittered grid."""
    poly = np.asarray(poly)
    lo, hi = poly.min(0), poly.max(0)
    step = 1.0 / math.sqrt(max(density, 1e-6))
    xs, ys = np.meshgrid(np.arange(lo[0], hi[0], step), np.arange(lo[1], hi[1], step))
    x = xs.ravel() + rng.uniform(-0.45, 0.45, xs.size) * step
    y = ys.ravel() + rng.uniform(-0.45, 0.45, ys.size) * step
    keep = inside_polygon(x, y, poly)
    return x[keep], y[keep]


def rosettes(x, y, z, sid, rng, density):
    """A low domed disc under each plant, in the species' summer colour, so that drifts read as patches from above."""
    sp = garden.SPECIES[sid]
    N = len(x)
    rad = min(sp["spread_m"] / 2, 0.55 / math.sqrt(max(density, 0.1))) * rng.uniform(0.8, 1.1, N)
    top = min(0.12 * sp["height_m"][1], 0.1)
    a = np.linspace(0, 2 * np.pi, 7)[:-1]
    ring = np.stack([x[:, None] + rad[:, None] * np.cos(a), y[:, None] + rad[:, None] * np.sin(a), np.repeat(z[:, None], 6, 1) + 0.01], -1)
    centre = np.stack([x, y, z + top], -1)[:, None, :]
    V = np.concatenate([centre, ring], 1).reshape(-1, 3)
    b0 = (np.arange(N) * 7)[:, None]
    tri = np.array([[0, 1 + i, 1 + (i + 1) % 6] for i in range(6)])
    F = (b0[:, None, :] + tri[None]).reshape(-1, 3)
    col = _rgb(sp["colours"]["summer"]) * 0.8
    C = np.tile(col, (N * 7, 1)) * np.repeat(rng.uniform(0.8, 1.15, N), 7)[:, None]
    return V, F, C


def tufts(x, y, z, sid, rng):
    """Vertices, faces and colours of a tuft of arching blades per point, with small coloured heads for flowering species."""
    sp = garden.SPECIES[sid]
    form = sp["form"]
    N = len(x)
    if N == 0:
        return None
    hmin, hmax = sp["height_m"]
    H = rng.uniform(hmin, hmax, N)
    heads = form in FLOWERING or sid in HEADS_TOO
    B = {"grass": 9, "fern": 6, "bold_leaf": 4, "groundcover": 7, "marginal": 7}.get(form, 6)
    width = {"grass": 0.022, "fern": 0.11, "bold_leaf": 0.16, "groundcover": 0.07, "marginal": 0.03}.get(form, 0.045)
    leaf_h = 1.0 if not heads or form == "marginal" else 0.55
    spread = sp["spread_m"]
    rows = 4
    t = np.linspace(0, 1, rows)
    a = rng.uniform(0, 2 * np.pi, (N, B))
    Hb = H[:, None] * leaf_h * rng.uniform(0.55, 1.0, (N, B))
    lean = Hb * rng.uniform(0.15, 0.55, (N, B)) * (1.6 if form in ("fern", "bold_leaf", "groundcover") else 1.0)
    lean = np.minimum(lean, spread * 0.7)
    r0 = spread * 0.12 * np.sqrt(rng.uniform(0, 1, (N, B)))
    a0 = rng.uniform(0, 2 * np.pi, (N, B))
    bx = x[:, None] + r0 * np.cos(a0)
    by = y[:, None] + r0 * np.sin(a0)
    dx, dy = np.cos(a), np.sin(a)
    T = t[None, None, :]
    cx = bx[..., None] + dx[..., None] * lean[..., None] * T ** 2
    cy = by[..., None] + dy[..., None] * lean[..., None] * T ** 2
    cz = z[:, None, None] + Hb[..., None] * T - 0.25 * lean[..., None] * T ** 3 - 0.02
    hw = width * (1 - T) ** 0.8 / 2 + 0.002
    hw = np.broadcast_to(hw, cx.shape)
    sx, sy = -dy[..., None], dx[..., None]
    V = np.stack([np.stack([cx + sx * hw, cy + sy * hw, cz], -1), np.stack([cx - sx * hw, cy - sy * hw, cz], -1)], -2)  # N,B,rows,2,3
    V = V.reshape(-1, 3)
    base = (np.arange(N * B) * rows * 2)[:, None]
    k = np.arange(rows - 1)[None, :] * 2
    F = np.stack([base + k, base + k + 1, base + k + 3, base + k + 2], -1).reshape(-1, 4)
    leaf = LEAF if heads else _rgb(sp["colours"]["summer"])
    shade = (0.45 + 0.55 * np.broadcast_to(T, cx.shape))[..., None, None] * np.ones((1, 1, 1, 2, 1))
    C = (shade * leaf).reshape(-1, 3) * rng.uniform(0.85, 1.15)
    if heads:
        col = _rgb(sp["colours"]["summer"])
        nh = 3 if form in ("spire", "daisy", "button") else 2
        hx = x[:, None] + rng.uniform(-0.12, 0.12, (N, nh)) * spread
        hy = y[:, None] + rng.uniform(-0.12, 0.12, (N, nh)) * spread
        hz = z[:, None] + H[:, None] * rng.uniform(0.85, 1.0, (N, nh))
        rw, rh = {"spire": (0.025, 0.16), "button": (0.035, 0.035), "umbel": (0.07, 0.025), "plume": (0.05, 0.14), "daisy": (0.045, 0.02)}.get(form, (0.03, 0.03))
        rh = min(rh, max(hmax * 0.3, 0.01))
        o = np.array([[rw, 0, 0], [-rw, 0, 0], [0, rw, 0], [0, -rw, 0], [0, 0, rh], [0, 0, -rh]])
        P = np.stack([hx, hy, hz], -1)[:, :, None, :] + o[None, None]
        b0 = len(V) + (np.arange(N * nh) * 6)[:, None]
        tri = np.array([[0, 2, 4], [2, 1, 4], [1, 3, 4], [3, 0, 4], [2, 0, 5], [1, 2, 5], [3, 1, 5], [0, 3, 5]])
        Fh = (b0[:, None, :] + tri[None]).reshape(-1, 3)
        # stems up to the heads
        V = np.vstack([V, P.reshape(-1, 3)])
        C = np.vstack([C, np.tile(col, (N * nh * 6, 1))])
        Fq = [tuple(f) for f in F] + [tuple(f) for f in Fh]
        return V, Fq, C
    return V, [tuple(f) for f in F], C


def standin_object(name, x, y, sid, site, col, m, rng, density=2.0):
    z = site.heights(x, y)
    got = tufts(x, y, z, sid, rng)
    if got is None:
        return 0
    V, Fs, C = got
    Vr, Fr, Cr = rosettes(x, y, z, sid, rng, density)
    Fs = list(Fs) + [tuple(f + len(V)) for f in Fr]
    V, C = np.vstack([V, Vr]), np.vstack([C, Cr])
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(V.tolist(), [], Fs)
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    mesh.materials.append(m["standin"])
    att = mesh.color_attributes.new("standin_colour", "FLOAT_COLOR", "POINT")
    att.data.foreach_set("color", np.hstack([np.clip(C, 0, 1), np.ones((len(C), 1))]).astype(np.float32).ravel())
    obj["hollow_kind"] = "plant_standin"
    obj["species"] = sid
    count("plant_standin")
    return len(x)


def ferns_in(site, poly, density, col, keep, rng):
    ferns = variants("fern_02")
    x, y = scatter_in(poly, min(density, 1.3), rng)
    f = site.fields(x, y)
    f["x"], f["y"] = x, y
    ok = garden.allowed(site, f, "dryopteris_filix_mas") & keep.clear(x, y, 0.05)
    n = 0
    for xi, yi in zip(x[ok], y[ok]):
        var = ferns[rng.integers(len(ferns))]
        s = rng.uniform(0.7, 1.05) / max(var["dims"][2], 0.02)
        s = min(s, 0.95 * rng.uniform(0.75, 1.0) / max(var["dims"][:2]))
        place_on_ground(site, "fern", var, col, xi, yi, rng.uniform(0, 2 * np.pi), s)
        n += 1
    return n


def standins(site, planting, col, m, keep, rng):
    """One merged mesh of tufts per drift and per zone's matrix. Display densities are capped; the data keeps the real ones."""
    report = {"drift_meshes": 0, "matrix_meshes": 0, "tufts": 0, "ferns": 0, "lily_pads": 0}
    all_drifts = [(zn, d) for zn, z in planting["zones"].items() for d in z["drifts"]]
    pad = lily_mesh(m["lily"])
    for i, (zn, d) in enumerate(all_drifts):
        sid = d["species"]
        form = garden.SPECIES[sid]["form"]
        if form == "fern":
            report["ferns"] += ferns_in(site, d["outline"], d["plants_per_m2"], col, keep, rng)
            continue
        if form == "floating":
            x, y = scatter_in(d["outline"], 6.0, rng)
            hh = site.heights(x, y)
            ok = (hh < WL - 0.12) & (site.fields(x, y)["deck_out"] > 0.2)
            for xi, yi in zip(x[ok], y[ok]):
                place("lily_pad", pad, col, (xi, yi, WL + 0.004), rng.uniform(0, 6.28), rng.uniform(0.12, 0.25))
                report["lily_pads"] += 1
            continue
        if sid == "moss_mix":
            continue
        x, y = scatter_in(d["outline"], min(d["plants_per_m2"], 6.0), rng)
        f = site.fields(x, y)
        f["x"], f["y"] = x, y
        ok = garden.allowed(site, f, sid) & keep.clear(x, y, 0.03)
        n = standin_object(f"HOL_plant_{zn}_{i:03d}_{sid}", x[ok], y[ok], sid, site, col, m, rng, min(d["plants_per_m2"], 6.0))
        report["tufts"] += n
        report["drift_meshes"] += 1
    polys = [np.array(d["outline"]) for _, d in all_drifts]
    for zn, z in planting["zones"].items():
        mats = [mm for mm in z["matrix"] if mm["species"] != "moss_mix"]
        if not mats:
            continue
        total = sum(mm["plants_per_m2"] for mm in mats)
        x, y = scatter_in(z["outline"], min(total, 6.0), rng)
        f = site.fields(x, y)
        f["x"], f["y"] = x, y
        inz = garden.zone_of(site, f) == z["id"]
        free = np.ones(len(x), bool)
        for p in polys:
            free &= ~inside_polygon(x, y, p)
        pick = rng.choice(len(mats), size=len(x), p=np.array([mm["plants_per_m2"] for mm in mats]) / total)
        for j, mm in enumerate(mats):
            sid = mm["species"]
            ok = inz & free & (pick == j) & garden.allowed(site, f, sid) & keep.clear(x, y, 0.03)
            report["tufts"] += standin_object(f"HOL_plant_{zn}_matrix_{sid}", x[ok], y[ok], sid, site, col, m, rng, min(total, 6.0))
            report["matrix_meshes"] += 1
    return report


def specimens(site, planting, col, rng):
    """The woodland edge's trees (each three linked stems, leaning apart) and shrubs, from planting.json."""
    trees = variants("tree_small_02")
    shrubs = variants("shrub_02") + variants("shrub_01")[:4] + variants("shrub_03")[:2] + variants("shrub_04")[:2]
    sp = planting["zones"]["north"]["specimens"]
    for t in sp["trees"]:
        x, y = t["position_m"]
        stems = 3 if t["species"] != "alnus_glutinosa" else 2
        for k in range(stems):
            a = math.radians(t["facing_deg"] + 360 * k / stems)
            var = trees[0]
            s = t["height_m"] / var["dims"][2] * (1.0 - 0.12 * k)
            off = np.array([math.cos(a), math.sin(a)]) * 0.25
            place_on_ground(site, "tree", var, col, x + off[0], y + off[1], a * 1.7, s, sink=0.05, tilt=(0.1 * math.cos(a + 1.57), 0.1 * math.sin(a + 1.57)))
    for t in sp["shrubs"]:
        var = shrubs[rng.integers(len(shrubs))]
        s = t["height_m"] / max(var["dims"][2], 0.1)
        s = min(s, 3.2 / max(var["dims"][:2]))
        place_on_ground(site, "shrub", var, col, t["position_m"][0], t["position_m"][1], math.radians(t["facing_deg"]), s, sink=0.05)
    return len(sp["trees"]), len(sp["shrubs"])


# --- people ------------------------------------------------------------------------------------

if bpy is not None:
    AX, AY, AZ = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
    ARMS = [("L UpperArm", AY, 42), ("R UpperArm", AY, -42), ("L Forearm", AX, -10), ("R Forearm", AX, -12)]
    # as in ../inhabited-room/build_scene.py: an imported figure faces -Y with its left to +X; about X a hanging limb swings
    # forward for a negative angle. The seated pose is this study's own.
    POSES = {
        "stand": ARMS + [("L Thigh", AX, -5), ("Head", AX, 10), ("Head", AZ, 14)],
        "sit": [("L Thigh", AX, -86), ("R Thigh", AX, -84), ("L Calf", AX, 82), ("R Calf", AX, 86),
                ("L UpperArm", AY, 62), ("R UpperArm", AY, -62), ("L UpperArm", AX, -28), ("R UpperArm", AX, -24),
                ("L Forearm", AX, -48), ("R Forearm", AX, -44), ("Head", AX, 6)],
    }


def figure(col, avatar, pose, at, facing_deg, name, does):
    """A Rocketbox avatar, posed by turning its joints; copied from ../inhabited-room/build_scene.py with absolute texture
    paths. `at` is where its feet stand when standing; when sitting, the point under the hips at floor level."""
    folder = ROCKETBOX / avatar
    before, images = set(bpy.data.objects), set(bpy.data.images)
    bpy.ops.wm.fbx_import(filepath=str(folder / f"{avatar}.fbx"))
    new = [o for o in bpy.data.objects if o not in before]
    arm = next(o for o in new if o.type == "ARMATURE")
    body = [o for o in new if o.type == "MESH"]
    for o in new:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        if o.type in ("ARMATURE", "MESH"):
            col.objects.link(o)
        else:
            bpy.data.objects.remove(o)
    for image in set(bpy.data.images) - images:
        bpy.data.images.remove(image)
    textures = {p.stem.split("_")[1]: p for p in (folder / "textures").iterdir()}
    for o in body:
        for slot in o.material_slots:
            mt = slot.material
            key = next((k for k in ("head", "opacity", "body") if k in mt.name.lower()), "body")
            mt.use_nodes = True
            nt = mt.node_tree
            nt.nodes.clear()
            out, p, t = nt.nodes.new("ShaderNodeOutputMaterial"), nt.nodes.new("ShaderNodeBsdfPrincipled"), nt.nodes.new("ShaderNodeTexImage")
            p.inputs["Roughness"].default_value = 0.75
            t.image = bpy.data.images.load(str(textures[key]), check_existing=True)
            nt.links.new(t.outputs["Color"], p.inputs["Base Color"])
            if key == "opacity":
                nt.links.new(t.outputs["Alpha"], p.inputs["Alpha"])
            nt.links.new(p.outputs["BSDF"], out.inputs["Surface"])
    bpy.context.view_layer.update()
    bones = {b.name.split(" ", 1)[1]: b for b in arm.pose.bones if " " in b.name}
    for bone, axis, deg in POSES[pose]:
        if bone not in bones:
            continue
        pb, mw = bones[bone], arm.matrix_world
        mm = mw @ pb.matrix
        h = mm.translation.copy()
        pb.matrix = mw.inverted() @ (Matrix.Translation(h) @ Matrix.Rotation(math.radians(deg), 4, axis) @ Matrix.Translation(-h) @ mm)
        bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    low = min((o.evaluated_get(dg).matrix_world @ v.co).z for o in body for v in o.evaluated_get(dg).data.vertices)
    root = bpy.data.objects.new(name, None)
    root.empty_display_type, root.empty_display_size = "ARROWS", 0.4
    col.objects.link(root)
    arm.location.z -= low
    arm.parent = root
    arm.name = f"{name}_rig"
    for o in body:
        o.name = f"{name}_body"
    root.location = tuple(map(float, at))
    root.rotation_euler = (0.0, 0.0, math.radians(facing_deg + 90.0))
    root["hollow_kind"] = "person"
    root["does"] = does
    count("person")
    RECORD["people"].append({"name": name, "avatar": avatar, "pose": pose, "position_m": [round(float(v), 3) for v in at],
                             "facing_deg": round(float(facing_deg) % 360, 1), "does": does})
    return root


def people(site, col):
    """One seated on the deck bench, one standing on the bog boardwalk, one seated at the sun circle."""
    made = []
    try:
        if site.deck_bench:
            p, inward = site.deck_bench[0]
            back = p - inward * 0.12
            made.append(figure(col, "Female_Adult_01", "sit", (back[0], back[1], land.DECK_Z), math.degrees(math.atan2(inward[1], inward[0])), "HOL_person_deck", "sits on the deck bench looking over the pool"))
        lp = site.paths["loop"]
        wet = np.where(lp["boardwalk"] > 0.99)[0]
        k = int(wet[len(wet) // 4]) if len(wet) else len(lp["points"]) // 3
        q = lp["points"][k]
        to_c = site.c - q
        made.append(figure(col, "Male_Adult_04", "stand", (q[0], q[1], float(lp["level"][k])), math.degrees(math.atan2(to_c[1], to_c[0])), "HOL_person_boardwalk", "stands on the bog boardwalk looking to the Bower"))
        p, inward = site.sun_bench
        back = p - inward * 0.12
        made.append(figure(col, "Female_Adult_08", "sit", (back[0], back[1], site.sun_level - 0.025), math.degrees(math.atan2(inward[1], inward[0])), "HOL_person_sun", "sits on the sun circle's bench"))
    except Exception as e:  # noqa: BLE001  a fair try; say so if it fails
        print(f"PEOPLE FAILED: {e!r}")
    return len(made)


# --- data: senses, layout, glb ---------------------------------------------------------------


def sense_empties(site, senses, col):
    for e in senses["senses"]:
        o = bpy.data.objects.new(e["name"], None)
        o.empty_display_type = "SPHERE" if e["kind"] == "scent" else "SINGLE_ARROW"
        o.empty_display_size = 0.3
        o.location = tuple(e["position_m"])
        for k in ("kind", "what", "radius_m", "time_of_day", "source", "note"):
            o[k] = e[k] if e[k] is not None else ""
        o["position_m"] = e["position_m"]
        o["months"] = e["months"]
        o["hollow_kind"] = "sense"
        o.hide_render = True
        col.objects.link(o)
        count("sense")


def write_layout(site, path):
    c = site.c
    spacing, half = 0.25, 24.0
    n = int(round(2 * half / spacing)) + 1
    xs = c[0] - half + spacing * np.arange(n)
    ys = c[1] - half + spacing * np.arange(n)
    X, Y = np.meshgrid(xs, ys)
    f = site.fields(X, Y)
    z = site.zones(f)
    zone = garden.zone_of(site, f)
    h = f["h"].astype("<f4")
    (path.parent / "layout_heights.bin").write_bytes(h.tobytes())
    masks = np.stack([z["moss"], z["pebble"], z["mud"], z["grass"], z["wet"]], -1)
    masks = np.concatenate([np.clip(np.round(masks * 255), 0, 255).astype(np.uint8), zone[..., None]], -1)
    (path.parent / "layout_masks.bin").write_bytes(masks.tobytes())
    rnd = lambda a: np.round(np.asarray(a, float), 3).tolist()  # noqa: E731
    runnel_t = np.linspace(0.0, site.runnel_main, 60)
    over_t = np.linspace(site.overflow_shore, 0.97, 40)
    waters = [{"name": "pool", "outline": rnd(site.water_outline(site.pc, WL, 7.0, 128)), "level_m": WL},
              {"name": "seep basin", "outline": rnd(site.water_outline(site.basin, BASIN_WL, 0.8, 32)), "level_m": BASIN_WL}]
    for k, q in enumerate(site.bog_pools):
        waters.append({"name": f"bog pool {k + 1}", "outline": rnd(q.get("outline") or site.water_outline(q["centre"], q["level"], q["r"] * 2.2, 64)), "level_m": round(q["level"], 3)})
    streams = [{"name": "runnel", "centreline": rnd([along(site.runnel, t)[0] for t in runnel_t]), "level_m": rnd(site.runnel_bed(runnel_t) + 0.03),
                "width_m": rnd(2 * site.runnel_hw(np.clip(runnel_t / site.runnel_main, 0, 1))), "steps_at": site.runnel_steps},
               {"name": "overflow", "centreline": rnd([along(site.overflow, t)[0] for t in over_t]), "level_m": rnd(site.overflow_bed(over_t) + 0.025), "width_m": 0.4}]
    paths = []
    for name, p in site.paths.items():
        paths.append({"name": name, "centreline": rnd(p["points"]), "level_m": rnd(p["level"]), "width_m": p["width"],
                      "surface": ["timber boardwalk" if b > 0.01 else "bound gravel" for b in p["boardwalk"]]})
    paths.append({"name": "deck", "centreline": rnd(site.walk[::4]), "level_m": rnd(site.deck_level[::4]),
                  "half_width_pool_side_m": rnd(site.hw_in[::4]), "half_width_outer_m": rnd(site.hw_out[::4]), "surface": "timber deck",
                  "note": "the pool side is to the left going along the centreline"})
    places = {"sun_circle": {"centre": rnd(site.sun), "radius_m": site.sun_r, "level_m": round(site.sun_level, 3), "surface": "bound gravel"},
              "hide": {"centre": rnd(site.hide["centre"]), "size_m": list(site.hide["size"]), "along": rnd(site.hide["along"]), "toward": rnd(site.hide["toward"]), "level_m": round(site.hide["level"], 3), "surface": "timber"}}
    data = {
        "about": "The hollow and its garden as data: plan coordinates in metres (design.json's frame), z up. Heights and masks "
                 "are row-major grids, rows along +y, columns along +x, starting at origin. Written by hollow.py.",
        "c": rnd(c), "crown_z_m": site.crown_z, "piers": {k: rnd(v) for k, v in site.piers.items()},
        "grid": {"origin_m": rnd([c[0] - half, c[1] - half]), "spacing_m": spacing, "size": [n, n],
                 "heights": {"file": "layout_heights.bin", "type": "float32 little-endian", "count": n * n},
                 "masks": {"file": "layout_masks.bin", "type": "uint8", "channels": ["moss", "pebble", "mud", "mown_meadow", "wet", "garden_zone"],
                           "scale": "0..255 for 0..1, except garden_zone: 1 south, 2 east, 3 north, 4 west, 5 bog, 6 hollow, 0 outside"}},
        "waters": waters, "streams": streams, "paths": paths, "places": places,
        "seats": RECORD["seats"], "stones": RECORD["stones"], "people": RECORD["people"],
    }
    path.write_text(json.dumps(data, indent=1), encoding="utf-8")
    return n


EXPORT_KINDS = {"terrain", "water", "deck", "deck_post", "post", "path", "boardwalk", "boardwalk_post", "hide", "hide_post", "bench",
                "seep_rock", "stone", "stepping_stone", "sitting_boulder", "dead_trunk", "root_plate", "stump", "branch_pile", "seep_water"}


def export_glb(path):
    bpy.ops.object.select_all(action="DESELECT")
    chosen = [o for o in bpy.context.scene.objects if o.get("hollow_kind") in EXPORT_KINDS and o.type == "MESH"]
    for o in chosen:
        o.select_set(True)
    props = {p.identifier for p in bpy.ops.export_scene.gltf.get_rna_type().properties}
    want = {"filepath": str(path), "export_format": "GLB", "use_selection": True, "export_yup": True, "export_apply": False,
            "export_attributes": True, "export_vertex_color": "ACTIVE", "export_all_vertex_colors": True,
            "export_active_vertex_color_when_no_material": True, "export_colors": True, "export_image_format": "AUTO"}
    bpy.ops.export_scene.gltf(**{k: v for k, v in want.items() if k in props or k == "filepath"})
    return len(chosen)


def read_glb(path):
    """What the glb holds: per mesh, its primitives' attributes; the terrain's in full."""
    data = Path(path).read_bytes()
    magic, version, length = struct.unpack("<III", data[:12])
    clen, ctype = struct.unpack("<II", data[12:20])
    gl = json.loads(data[20:20 + clen])
    out = {"bytes": len(data), "meshes": len(gl.get("meshes", [])), "nodes": len(gl.get("nodes", [])), "materials": len(gl.get("materials", []))}
    for mesh in gl.get("meshes", []):
        if mesh.get("name", "").startswith("HOL_terrain"):
            prims = []
            for p in mesh["primitives"]:
                attrs = {}
                for k, a in p["attributes"].items():
                    acc = gl["accessors"][a]
                    attrs[k] = f"{acc['type']} {acc['componentType']} x{acc['count']}"
                prims.append(attrs)
            out["terrain"] = prims
    return out


# --- cameras and views -------------------------------------------------------------------------


def cameras(site):
    c = site.c
    cams = {}
    ap = site.paths["arrival"]
    r_along = np.hypot(*(ap["points"] - c).T)
    k = int(np.argmin(np.abs(r_along - 10.5)))
    eye = ap["points"][k]
    cams["arrive"] = F.camera("HOL_cam_arrive", (eye[0], eye[1], ap["level"][k] + 1.6), (c[0] + 0.6, c[1] + 0.5, 0.6), 24)
    cams["under"] = F.camera("HOL_cam_under", (c[0] + 2.6, c[1] - 4.4, 1.55), (c[0] - 0.2, c[1] + 0.6, 0.6), 18)
    p, n, hi, ho, z = site.deck_frame(site.s_swell)
    stand = p - n * 0.2
    look = (site.basin + along(site.runnel, 0.5 * site.runnel_main)[0]) / 2
    cams["landing"] = F.camera("HOL_cam_landing", (stand[0], stand[1], z + 1.5), (look[0], look[1], 0.0), 22)
    eye = site.seep_eye
    face = site.hummock + site.to_c * 0.7
    cams["seep"] = F.camera("HOL_cam_seep", (eye[0], eye[1], site.h1(*eye) + 0.7), (face[0], face[1], 0.15), 22)
    eye = polar(site.pc, -97, site.waterline_r(math.radians(-97)) - 0.35)
    tgt = polar(site.pc, 140, 1.6)
    cams["frog"] = F.camera("HOL_cam_frog", (eye[0], eye[1], WL + 0.15), (tgt[0], tgt[1], WL + 1.1), 14)
    for key, scale, clip in (("plan", 26.0, 1.6), ("garden_plan", 48.0, 1.8)):
        cam = F.camera(f"HOL_cam_{key}", (c[0], c[1], 40.0), (c[0], c[1] + 1.0, 0.0), 50)
        cam.rotation_euler = (0.0, 0.0, 0.0)
        cam.data.type, cam.data.ortho_scale = "ORTHO", scale
        cam.data.clip_start, cam.data.clip_end = 40.0 - clip, 80.0
        cams[key] = cam
    view = np.array([math.cos(math.radians(45)), math.sin(math.radians(45))])
    back = 16.0
    eye = site.pc - view * back
    sec = F.camera("HOL_cam_section", (eye[0], eye[1], 2.3), (site.pc[0], site.pc[1], 2.3), 50)
    sec.data.type, sec.data.ortho_scale = "ORTHO", 22.0
    sec.data.clip_start, sec.data.clip_end = back, back + 40.0
    cams["section"] = sec
    eye = polar(c, 225, 24.0)
    cams["aerial"] = F.camera("HOL_cam_aerial", (eye[0], eye[1], 20.0), (c[0] + 1.0, c[1] + 1.0, 0.0), 26)
    k = int(np.argmin(np.abs(r_along - 19.0)))
    eye = ap["points"][k]
    cams["approach"] = F.camera("HOL_cam_approach", (eye[0], eye[1], ap["level"][k] + 1.6), (c[0], c[1], 2.2), 30)
    for key, (p, inward), lev in (("sun_circle", site.sun_bench, site.sun_level), ("hide", site.hide_bench, site.hide["level"]),
                                  ("north_bench", site.north_seat, site.north_bench["level"])):
        eye = p - inward * 0.1 + (np.array([-inward[1], inward[0]]) * 0.75 if key == "sun_circle" else 0.0)  # beside the person sitting there
        cams[key] = F.camera(f"HOL_cam_{key}", (eye[0], eye[1], lev + 1.2), (c[0], c[1], 2.0), 24)
    for cam in cams.values():
        cam["hollow_kind"] = "camera"
    return cams


def build(detail="draft", export=True):
    t0 = time.time()
    build_bower(detail)
    site = land.Site(land.load_design())
    planting = garden.plan(site)
    senses = garden.senses(site, planting)
    print(f"site and planting plan: {time.time() - t0:.1f} s")
    root = collection("HOL_hollow")
    cols = {k: collection(f"HOL_{k}", root) for k in ("land", "water", "seep", "deck", "paths", "planting", "people", "senses")}
    m = materials()
    terrain(site, cols["land"], m["ground"])
    waters(site, cols["water"], m)
    print(f"land and water: {time.time() - t0:.1f} s")
    rng = np.random.default_rng(7)
    keep = Keep()
    seep(site, cols["seep"], m, keep)
    lip_stone(site, cols["seep"], keep)
    for o in [o for o in bpy.data.objects if o.name.startswith("HOL_seep_rock") or o.name.startswith("HOL_sitting_boulder")]:
        p = o.matrix_world.translation
        RECORD["stones"].append({"kind": "seep rock" if "seep" in o.name else "sitting boulder", "position_m": [round(p[0], 3), round(p[1], 3), round(p[2], 3)],
                                 "size_m": round(max(o.dimensions[0], o.dimensions[1]), 2)})
    deck(site, cols["deck"], m)
    report = {"paths_m": paths(site, cols["paths"], m)}
    site.hide_bench = hide(site, cols["paths"], m)
    site.sun_bench = sun_circle(site, cols["paths"], m)
    site.north_seat = north_bench(site, cols["paths"], m)
    stepping_stones(site, cols["seep"], keep)
    stones_and_wood(site, cols["seep"], m, keep, rng)
    seep_water(site, cols["seep"], m)
    report["moss_cushions"], report["moss_sheets"] = moss(site, cols["seep"], m, keep, rng)
    print(f"seep, deck, paths: {time.time() - t0:.1f} s")
    if "--bare" not in sys.argv:
        report.update(standins(site, planting, cols["planting"], m, keep, rng))
        report["trees"], report["shrubs"] = specimens(site, planting, cols["planting"], rng)
        print(f"planting: {time.time() - t0:.1f} s  {report}")
    report["people"] = people(site, cols["people"])
    sense_empties(site, senses, cols["senses"])
    cams = cameras(site)
    section_cut(site, cols["land"])
    bpy.context.scene.camera = cams["under"]
    F.light_the_scene(bpy.context.scene)
    if export:
        (HERE / "planting.json").write_text(json.dumps(planting, indent=1), encoding="utf-8")
        (HERE / "senses.json").write_text(json.dumps(senses, indent=1), encoding="utf-8")
        report["grid"] = write_layout(site, HERE / "layout.json")
        report["glb_objects"] = export_glb(HERE / "hollow.glb")
        report["glb"] = read_glb(HERE / "hollow.glb")
        print(f"data written: {time.time() - t0:.1f} s")
    report["planting_check"] = garden.check(planting)
    return site, cams, report


VIEWS = SCRATCH_VIEWS


def render_all(cams, folder, size=(1280, 800), only=None):
    scene = bpy.context.scene
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.resolution_percentage = 100
    written = []
    for key in VIEWS:
        if only and key not in only:
            continue
        t = time.time()
        scene.camera = cams[key]
        cut = bpy.data.objects.get("HOL_section_cut")
        section = key == "section"
        if cut:
            cut.hide_render = not section
        scene.render.film_transparent = section
        scene.render.image_settings.file_format = "PNG" if section else "JPEG"
        scene.render.image_settings.color_mode = "RGBA" if section else "RGB"
        if key == "garden_plan":
            scene.render.resolution_x = scene.render.resolution_y = 1200
        else:
            scene.render.resolution_x, scene.render.resolution_y = size
        scene.render.filepath = str(folder / f"{key}.{'png' if section else 'jpg'}")
        bpy.ops.render.render(write_still=True)
        if cut:
            cut.hide_render = True
        scene.render.film_transparent = False
        written.append(scene.render.filepath)
        print(f"rendered {key} in {time.time() - t:.1f} s")
    return written


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    t0 = time.time()
    site, cams, report = build("full" if "--full" in args else "draft", export="--no-export" not in args)
    print(f"built in {time.time() - t0:.1f} s")
    folder = next((a.split("=", 1)[1] for a in args if a.startswith("--render=")), None)
    only = next((a.split("=", 1)[1].split(",") for a in args if a.startswith("--views=")), None)
    if folder:
        render_all(cams, folder if Path(folder).is_absolute() else REPO / folder, only=only)
    if not bpy.app.background:
        bpy.app.timers.register(_set_viewport, first_interval=0.5)
    placed = sum(1 for o in bpy.data.objects if o.name.startswith("HOL_"))
    print(json.dumps({"seconds": round(time.time() - t0, 1), "counts": COUNTS, "hol_objects": placed, "report": report}, default=str))


if bpy is not None and __name__ == "__main__":
    main()
elif __name__ == "__main__":  # outside Blender: plan the garden and check it
    site = land.Site(land.load_design())
    planting = garden.plan(site)
    print(garden.check(planting))
