"""The hollow and its garden: the Bower standing in a small wetland landscape, with a planted garden about it. A design study.

    blender --background --factory-startup --python studies/hollow/hollow.py -- --render=<folder>   build, write the data, render the views
    blender --python studies/hollow/hollow.py                                                       build and leave a window
    add --full for the Bower's full detail (draft otherwise); --views=a,b to render only some; --no-export to skip the data files;
    --design=<design.json> and --out=<folder> to set the garden out round another Bower and write its data elsewhere, e.g.
    --design=../releases/six-bay-radial-v3/design.json --out=studies/hollow/web/six-bay-radial-v3   (the website's six-bay
    radial in its city pocket: land.SETTINGS["six"]; that run also writes garden-timber.glb and garden.json for three.js, and
    no hollow.glb). Relative paths are from bower-blender.

Inside the piers the ground falls to a pool with no edge. Water seeps from a ledge of mossy rocks on a hummock to the
north-west, falls thinly from a lip into a small basin, runs down a stepped runnel lying in its own shallow valley, and
leaves by an overflow through bay B8 into a shallow bog that is drawn out to the south-west as a wet swale.

All the timber is pieces a joiner could make (timber.py): strakes 90 x 35 mm with 8 mm gaps laid along the way people
move, no strake or rib bending tighter than 3 m (the few that do are named in layout.json), pieces jointed at 12 m. The
deck crosses from bay B1 to bay B5 and swells beside the pool, with a tongue of straight strakes reaching out over the
water and dipping at its tip; its outer five strakes lift along the swell into a bench.

About it lies a garden of radius 22 m, its paths one flow of buff bound gravel that parts round the Bower like water round
a boulder: the stem (1.8 m) comes in from the south-south-east and parts twice at about 34 degrees, leaving pointed
islands of low planting; the centre (1.55 m, the accessible route) runs on to the deck and the west and east (1.3 m)
part from it decisively; the west channel swings out over the bog on a boardwalk, with a hide grown off it like a leaf (a hood of
leaning arches from two bundled feet); the centre crosses the deck; the east runs close past the Bower, out to the eddy
(a ribbon of seat that peels off its bank and spirals in round a teardrop of gravel) and back; a link joins deck and
east; the east runs into the north channel first, the west at the confluence K, and one path leaves north past a
serpentine seat on the bank. The gravel is one surface, drawn on the land from a signed distance to its edge. Every seat is
the same thing: a ribbon of five strakes rising out of the floor over two arcs, tilted back, over a berm of the land
itself (no legs), its front edge floating over a dark kick; where it has a back, a shell of slender ribs fanning from
tapered shoes in bays about 5 m long, a row of low arches in the hide hood's language.
Stepping stones cross the ridge. The planting is communities, not blocks: a matrix, structure plants in sociable groups,
tall see-through plants scattered across zone edges, and strays (garden.py).

This study is mostly a source of data. The plants are meant to be grown elsewhere (three.js) from the files it writes:

    planting.json   species (all numbers provisional) with layer and sociability, zones with outline, mix and groups,
                    every plant as compact arrays (x, y, species, size, turn), specimen trees and shrubs, the climbers
                    on the piers and the hide's two feet                                                     (garden.py)
    senses.json     what can be heard and smelt, where, when                                                 (garden.py)
    layout.json     c and the piers, a height grid and ground masks (layout_heights.bin, layout_masks.bin),
                    water bodies, paths with width profiles and surfaces, every timber element as strake curves
                    with its makeability, seats with their height profiles, stones, people
    hollow.glb      the land and the made things: terrain (with its zone colours and gravel), water, the timber,
                    rocks and logs; no plants, no Bower, no people (git-ignored, remade by this script)

The plants drawn in Blender are stand-ins that show the layout: every plant in planting.json, one merged mesh per
species, each plant a tuft of blades with heads drawn by kind. Ferns, shrubs, trees, rocks and logs are borrowed Poly
Haven models; the people are Microsoft Rocketbox avatars, sitters lowered onto their seats until they touch (their
lower legs swung forward until their feet rest on the floor), walkers set on the surface they stand on.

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
import timber  # noqa: E402
from land import WL, BASIN_WL, PATH_W, polar, smooth, along, to_polyline, inside_polygon  # noqa: E402,F401

try:
    import bpy
    from mathutils import Matrix, Quaternion, Vector
except ImportError:  # the land and the garden can be checked without Blender
    bpy = None

REPO = HERE.parents[1]
DESIGN = REPO / "design.json"
OUT = HERE  # where the data files are written; --out sets another folder
ASSETS = HERE.parent / "inhabited-room" / "assets"
MODELS = ASSETS / "polyhaven" / "models"
TEXTURES = ASSETS / "polyhaven" / "textures"
ROCKETBOX = ASSETS / "rocketbox"
POCKET_VIEWS = ["garden_plan", "plan_bare", "aerial", "approach", "under", "deck_bench", "eddy", "hide_form", "serpentine"]
SCRATCH_VIEWS = ["garden_plan", "plan_bare", "aerial", "approach", "parting", "west_wide", "confluence", "deck_bench", "tongue", "eddy",
                 "hide_form", "serpentine", "seat_ramp", "back_foot", "in_the_planting", "under", "opening", "threshold",
                 "gate_main", "gate_north", "gate_east", "gate_west", "edge_seat"]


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
    # the bound gravel: one surface over every channel and place, from a signed distance to its edge sampled on a
    # world-space grid (GRAVEL_IMAGE), its texture mapped in world space so that it runs on unbroken along and across
    gmask = gravel_mask(n, link, geo)
    gcol = gravel_colour(n, nt.links, geo)
    withg = n.new("ShaderNodeMix")
    withg.data_type = "RGBA"
    link(gmask, withg.inputs[0])
    link(darken.outputs[2], withg.inputs[6])
    link(gcol, withg.inputs[7])
    cut = n.new("ShaderNodeMix")  # seen from below (in the section) the ground reads as soil
    cut.data_type = "RGBA"
    link(geo.outputs["Backfacing"], cut.inputs[0])
    link(withg.outputs[2], cut.inputs[6])
    cut.inputs[7].default_value = (0.10, 0.07, 0.045, 1.0)
    link(cut.outputs[2], p.inputs["Base Color"])
    rough = n.new("ShaderNodeMapRange")
    link(wet_sep.outputs[0], rough.inputs["Value"])
    rough.inputs["To Min"].default_value, rough.inputs["To Max"].default_value = 0.95, 0.3
    rmix = n.new("ShaderNodeMix")
    link(gmask, rmix.inputs[0])
    link(rough.outputs["Result"], rmix.inputs[2])
    rmix.inputs[3].default_value = 0.92
    link(rmix.outputs[0], p.inputs["Roughness"])
    p.inputs["Specular IOR Level"].default_value = 0.3
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.25
    link(fine.outputs["Fac"], bump.inputs["Height"])
    gnorm = gravel_normal(n, link, geo)
    nmix = n.new("ShaderNodeMix")
    nmix.data_type = "VECTOR"
    link(gmask, nmix.inputs[0])
    link(bump.outputs["Normal"], nmix.inputs[4])
    link(gnorm, nmix.inputs[5])
    link(nmix.outputs[1], p.inputs["Normal"])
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
        # recorded from where it was put, not read back from Blender (an object's matrix is only set at the next update)
        RECORD["stones"].append({"kind": "seep rock", "position_m": [round(float(p[0]), 3), round(float(p[1]), 3), round(float(foot + 0.12), 3)],
                                 "size_m": round(width, 2), "top_m": round(top, 3)})
    # the sitting boulder beside the basin, broad and low
    var = boulder[0]
    bp = site.basin + np.array([math.cos(math.radians(22)), math.sin(math.radians(22))]) * 0.85
    s = (0.62, 0.55, 0.42)
    place("sitting_boulder", var, col, (bp[0], bp[1], site.h1(*bp) + 0.40 - var["hi"][2] * s[2]), math.radians(30), s)
    RECORD["stones"].append({"kind": "sitting boulder", "position_m": [round(float(bp[0]), 3), round(float(bp[1]), 3), round(float(site.h1(*bp)), 3)],
                             "size_m": round(float(max(var["dims"][0] * s[0], var["dims"][1] * s[1])), 2), "top_m": round(float(site.h1(*bp) + 0.40), 3)})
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
    design = topology.load(Path(DESIGN))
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
        "kick": F._principled("HOL_timber_kick", tuple(c * 0.22 for c in wood), roughness=0.9),
        "lily": F._principled("HOL_lily_pad", (0.03, 0.07, 0.018), roughness=0.5, bump=0.1, bump_scale=25.0),
        "moss": F._principled("HOL_moss", (0.07, 0.17, 0.02), roughness=1.0, bump=1.0, bump_scale=90.0),
        "standin": standin_material(),
        "edge_stone": F._principled("HOL_edge_stone", (0.24, 0.225, 0.2), roughness=0.85, bump=0.25, bump_scale=18.0),
        "setts": F._principled("HOL_setts", (0.16, 0.15, 0.135), roughness=0.9, bump=0.6, bump_scale=9.0),
    }


GRAVEL_IMAGE = {"half": 24.5, "spacing": 0.05}  # the gravel's signed distance, sampled on a world grid about c


def gravel_image(site):
    """The signed distance to the bound gravel's edge (negative inside), on a world grid about c, as a float image."""
    if site.boundary is not None:  # the whole pocket, about c
        GRAVEL_IMAGE["half"] = float(np.ceil(np.abs(site.boundary - site.c).max())) + 1.0
    half, step = GRAVEL_IMAGE["half"], GRAVEL_IMAGE["spacing"]
    n = int(round(2 * half / step))
    xs = site.c[0] - half + step * (np.arange(n) + 0.5)
    ys = site.c[1] - half + step * (np.arange(n) + 0.5)
    sdf = np.full((n, n), 1.0, np.float32)
    for j0 in range(0, n, 128):  # in bands, to keep the memory down
        X, Y = np.meshgrid(xs, ys[j0:j0 + 128])
        sdf[j0:j0 + 128] = np.clip(site.gravel_sdf(X, Y), -1.0, 1.0)
    img = bpy.data.images.new("HOL_gravel_sdf", n, n, alpha=False, float_buffer=True)
    img.colorspace_settings.name = "Non-Color"
    px = np.zeros((n, n, 4), np.float32)
    px[..., 0] = px[..., 1] = px[..., 2] = sdf
    px[..., 3] = 1.0
    img.pixels.foreach_set(px.ravel())
    img.pack()
    GRAVEL_IMAGE.update(origin=(float(site.c[0] - half), float(site.c[1] - half)), size=2 * half, image=img, sdf=sdf)
    return img


def gravel_mask(n, link, geo):
    """1 on the gravel, 0 off it, from the distance image: a crisp edge, very slightly broken by fine noise."""
    mp = n.new("ShaderNodeMapping")
    ox, oy = GRAVEL_IMAGE["origin"]
    size = GRAVEL_IMAGE["size"]
    mp.inputs["Location"].default_value = (-ox / size, -oy / size, 0.0)
    mp.inputs["Scale"].default_value = (1.0 / size, 1.0 / size, 1.0)
    mp.vector_type = "POINT"
    link(geo.outputs["Position"], mp.inputs["Vector"])
    # Mapping applies scale before location: (p * s) + loc
    tex = n.new("ShaderNodeTexImage")
    tex.image = GRAVEL_IMAGE["image"]
    tex.interpolation, tex.extension = "Linear", "EXTEND"
    link(mp.outputs["Vector"], tex.inputs["Vector"])
    nz = n.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 9.0
    link(geo.outputs["Position"], nz.inputs["Vector"])
    jit = n.new("ShaderNodeMath")
    jit.operation = "MULTIPLY_ADD"
    link(nz.outputs["Fac"], jit.inputs[0])
    jit.inputs[1].default_value = 0.03
    link(tex.outputs["Color"], jit.inputs[2])
    rng = n.new("ShaderNodeMapRange")
    rng.interpolation_type, rng.clamp = "SMOOTHSTEP", True
    rng.inputs["From Min"].default_value, rng.inputs["From Max"].default_value = 0.0, 0.04  # noise 0.5 * 0.03 sits on the edge
    rng.inputs["To Min"].default_value, rng.inputs["To Max"].default_value = 1.0, 0.0
    link(jit.outputs[0], rng.inputs["Value"])
    return rng.outputs["Result"]


def gravel_colour(n, links, geo):
    """Buff bound gravel: Poly Haven's gravel_ground_01 tinted warm and light, mapped in world space; a second, larger and
    turned copy mixed half and half breaks the repeat without patches of tone."""
    c1 = _image(n, links, geo.outputs["Position"], "gravel_ground_01", 0.75, (1.22, 1.08, 0.81), rot=0.53)
    c2 = _image(n, links, geo.outputs["Position"], "gravel_ground_01", 1.9, (1.22, 1.08, 0.81), rot=1.37)
    mixc = n.new("ShaderNodeMix")
    mixc.data_type = "RGBA"
    mixc.inputs[0].default_value = 0.5
    links.new(c1, mixc.inputs[6])
    links.new(c2, mixc.inputs[7])
    return mixc.outputs[2]


def gravel_normal(n, link, geo):
    mapping = n.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (1 / 0.75, 1 / 0.75, 1.0)
    mapping.inputs["Rotation"].default_value = (0.0, 0.0, 0.53)
    link(geo.outputs["Position"], mapping.inputs["Vector"])
    nimg = n.new("ShaderNodeTexImage")
    nimg.image = bpy.data.images.load(str(TEXTURES / "gravel_ground_01" / "gravel_ground_01_nor_gl_1k.jpg"), check_existing=True)
    nimg.image.colorspace_settings.name = "Non-Color"
    link(mapping.outputs["Vector"], nimg.inputs["Vector"])
    nm = n.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = 0.8
    link(nimg.outputs["Color"], nm.inputs["Color"])
    return nm.outputs["Normal"]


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
    """One polar mesh about c: fine (0.07 m) out to r 6.8, 0.1 m through the garden to r 24 (so that the berms under the
    seats rise behind their kicks), then coarsening to 45 m."""
    radii, r = [], 0.07
    r_fine = 24.0 if site.boundary is None else float(np.abs(site.boundary - site.c).max()) + 1.5
    while r < 45.0:
        radii.append(r)
        if r < 6.8:
            r += 0.07
        elif r < r_fine:
            r += min(0.07 + 0.03 * (r - 6.8), 0.1)
        else:
            r += min(0.1 + 0.1 * (r - r_fine), 2.0)
    radii = np.array(radii)
    N = 1080
    a = np.linspace(0, 2 * np.pi, N, endpoint=False)
    X = (site.c[0] + radii[:, None] * np.cos(a)[None, :]).ravel()
    Y = (site.c[1] + radii[:, None] * np.sin(a)[None, :]).ravel()
    X, Y = np.concatenate([[site.c[0]], X]), np.concatenate([[site.c[1]], Y])
    f = site.fields(X, Y)
    z = site.zones(f)
    # under the planting, the ground is mostly the plants' own lower leaves: drawn as a broken green (the moss layer at
    # half strength) so that gaps between the stand-ins read as leaf and shade, not bare litter. Not in the data's masks.
    gz0 = garden.zone_of(site, f)
    planted = ((gz0 >= 1) & (gz0 <= 5) & (f["d_path"] - PATH_W / 2 > 0.12) & np.where(np.isfinite(f["deck_out"]), f["deck_out"] > 0.1, True))
    z["moss"] = np.maximum(z["moss"], 0.55 * planted * smooth(0.12, 0.6, f["d_path"] - PATH_W / 2))
    verts = np.stack([X, Y, f["h"]], -1)
    faces = [(0, 1 + j, 1 + (j + 1) % N) for j in range(N)]
    for i in range(len(radii) - 1):
        b0, b1 = 1 + i * N, 1 + (i + 1) * N
        faces += [(b0 + j, b1 + j, b1 + (j + 1) % N, b0 + (j + 1) % N) for j in range(N)]
    if getattr(site, "plot", None):  # in the city block the ground stops at the park edge: the pavement and roads beyond are drawn as built
        out = f["d_bound"] < -0.2
        faces = [fc for fc in faces if not all(out[i] for i in fc)]
        beyond = f["d_bound"] < 0.0  # the ground's last sliver past the edge tucked under the pavement, not fighting it
        verts[beyond, 2] = np.minimum(verts[beyond, 2], site.edge_level(X[beyond], Y[beyond]) - 0.04)
    obj = mesh_object("HOL_terrain", verts, faces, col, mat, smooth_shade=True, kind="terrain")
    zones = obj.data.color_attributes.new("zones", "FLOAT_COLOR", "POINT")
    zones.data.foreach_set("color", np.stack([z["moss"], z["pebble"], z["mud"], z["grass"]], -1).astype(np.float32).ravel())
    wet = obj.data.color_attributes.new("wet", "FLOAT_COLOR", "POINT")
    w = z["wet"].astype(np.float32)
    gz = garden.zone_of(site, f).astype(np.float32) / 10.0
    wet.data.foreach_set("color", np.stack([w, w, w, np.ones_like(w)], -1).ravel())
    pz = obj.data.attributes.new("garden_zone", "FLOAT", "POINT")
    pz.data.foreach_set("value", gz * 10.0)
    ga = obj.data.attributes.new("gravel", "FLOAT", "POINT")
    ga.data.foreach_set("value", (f["d_gravel"] < 0).astype(np.float32))
    ba = obj.data.attributes.new("berm", "FLOAT", "POINT")
    ba.data.foreach_set("value", f["berm"].astype(np.float32))
    obj.data.color_attributes.active_color = zones
    obj.data.color_attributes.render_color_index = obj.data.color_attributes.find("zones")
    obj["zones"] = ("colour attribute zones: R moss, G pebbles, B mud, A mown meadow (outside the garden only); leaf litter and soil where all are 0. "
                    "Colour attribute wet: wetness in R, G, B. Float attribute garden_zone: 1 south, 2 east, 3 north, 4 west, 5 bog, 6 hollow, 0 outside. "
                    "Float attribute gravel: 1 on the bound gravel (drawn in the material from a world-space distance image). Float attribute berm: "
                    "metres the land is lifted under and behind a seat.")
    print(f"terrain: {len(verts)} vertices, {len(faces)} faces")
    return obj


def pocket_edge(site, col):
    """The city round the plot, for the renders only (not exported): with a plot file, the pavement as the website builds
    it, the kerbs, the roads, the promenade, the crossing, the lamps and the two buildings' walls, and (for the plans
    only) their lines in outline; without one, pale paving outward from the boundary and a dark kerb along it."""
    pave = F._principled("HOL_paving", (0.2, 0.19, 0.175), roughness=0.85, bump=0.05, bump_scale=6.0)
    if not getattr(site, "plot", None):
        ring, _ = land.resample(np.vstack([site.boundary, site.boundary[:1]]), 0.5)
        ring = ring[:-1]
        outer = site.c + (ring - site.c) / np.linalg.norm(ring - site.c, axis=1)[:, None] * 70.0
        n = len(ring)
        z = land.EDGE_LEVEL + 0.006
        verts = [(p[0], p[1], z) for p in ring] + [(p[0], p[1], z) for p in outer]
        faces = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        mesh_object("HOL_pavement", verts, faces, col, pave, kind="context")
        return
    pl = site.plot
    road = F._principled("HOL_asphalt", (0.045, 0.045, 0.047), roughness=0.8, bump=0.08, bump_scale=30.0)
    kerb = F._principled("HOL_kerb", (0.32, 0.31, 0.29), roughness=0.7)
    prom = F._principled("HOL_promenade", (0.30, 0.285, 0.26), roughness=0.85, bump=0.05, bump_scale=6.0)
    white = F._principled("HOL_road_white", (0.75, 0.75, 0.72), roughness=0.6)
    wall = F._principled("HOL_city_wall", (0.42, 0.40, 0.37), roughness=0.9)
    dark = F._principled("HOL_plan_line", (0.0, 0.0, 0.0), roughness=1.0)
    # the city floor (roads) everywhere under the rest
    # (0.5 m cells, those wholly inside the park left out: the hollow dips below the city floor; the ground stands flat at
    # the pavement's level for the edge's last metre, so the cells that reach in a little are hidden under it)
    R, st = 90.0, 0.5
    xs = np.arange(-R, R + 1e-9, st)
    GX, GY = np.meshgrid(xs, xs)
    lo, hi = site.boundary.min(0) - 2.0, site.boundary.max(0) + 2.0
    near = (GX >= lo[0]) & (GX <= hi[0]) & (GY >= lo[1]) & (GY <= hi[1])
    sd = np.full(GX.shape, -9.0)
    sd[near] = site.garden_edge(GX[near], GY[near])
    n = len(xs)
    keep = np.minimum(np.minimum(sd[:-1, :-1], sd[1:, :-1]), np.minimum(sd[:-1, 1:], sd[1:, 1:])) < 0.3
    vid = np.arange(n * n).reshape(n, n)
    faces = [(int(vid[i, j]), int(vid[i, j + 1]), int(vid[i + 1, j + 1]), int(vid[i + 1, j])) for i, j in zip(*np.nonzero(keep))]
    mesh_object("HOL_city_floor", [(float(x), float(y), -0.002) for x, y in zip(GX.ravel(), GY.ravel())], faces, col, road, kind="context")
    V = np.asarray(pl["pavement"]["vertices"], float)
    T = pl["pavement"]["triangles"]
    mesh_object("HOL_pavement", [tuple(v) for v in V], [tuple(t) for t in T], col, pave, kind="context")
    po = np.asarray(pl["promenade"]["outline"], float)
    mesh_object("HOL_promenade", [(p[0], p[1], 0.003) for p in po], [tuple(range(len(po)))], col, prom, kind="context")
    # the kerbs: a 0.15 m strip on the road side of each back-of-kerb line, its top level with the pavement
    L = pl["lines"]
    kh = pl["kerb_height_m"]
    for k, key in enumerate(("sw_back_of_kerb", "se_back_of_kerb", "turn_back_of_kerb", "east_road_back_of_kerb")):
        a = np.asarray(L[key], float)
        d = (a[1] - a[0]) / np.linalg.norm(a[1] - a[0])
        n = np.array([-d[1], d[0]])
        mid = (a[0] + a[1]) / 2
        if land.inside_polygon(np.array([mid[0] + n[0] * 2]), np.array([mid[1] + n[1] * 2]), site.boundary)[0] or site.garden_edge(np.array([mid[0] + n[0]]), np.array([mid[1] + n[1]]))[0] > site.garden_edge(np.array([mid[0] - n[0]]), np.array([mid[1] - n[1]]))[0]:
            n = -n  # toward the road
        q = [a[0], a[1], a[1] + n * 0.15, a[0] + n * 0.15]
        verts = [(p[0], p[1], kh) for p in q] + [(p[0], p[1], 0.0) for p in q]
        faces = [(0, 1, 2, 3), (2, 6, 7, 3), (1, 5, 6, 2), (0, 3, 7, 4)]
        mesh_object(f"HOL_kerb_{k}", verts, faces, col, kerb, kind="context")
    for k, bar in enumerate(pl["crossing"]["bars"]):
        mesh_object(f"HOL_crossing_{k}", [(p[0], p[1], 0.02) for p in bar], [(0, 1, 2, 3)], col, white, kind="context")
    # the two buildings: the 27 m building's west wall (its depth guessed, 14 m), the 10 m building's footprint
    w = np.asarray(L["wall_27m_west"], float)
    d = (w[1] - w[0]) / np.linalg.norm(w[1] - w[0])
    n = np.array([d[1], -d[0]])
    foot = [w[0], w[1], w[1] + n * 14.0, w[0] + n * 14.0]
    for name, fp, hgt in (("HOL_building_27m", foot, 27.0), ("HOL_building_10m", [np.asarray(q, float) for q in L["building_10m_footprint"]], 10.0)):
        m = len(fp)
        verts = [(p[0], p[1], 0.0) for p in fp] + [(p[0], p[1], hgt) for p in fp]
        faces = [tuple(range(m, 2 * m))] + [(i, (i + 1) % m, m + (i + 1) % m, m + i) for i in range(m)]
        mesh_object(name, verts, faces, col, wall, kind="context")
    # the lamps: a slim pole and a head
    lampm = F._principled("HOL_lamp", (0.08, 0.085, 0.09), roughness=0.5)
    for k, lp in enumerate(pl["lamps"]):
        x, y = lp["at"]
        h = lp["height_m"]
        z0 = float(site.edge_level(np.array([x]), np.array([y]))[0]) if lp["row"] == "street" else 0.0
        linked(f"HOL_lamp_{k}", box_mesh(f"HOL_lamp_mesh_{k}", 0.1, 0.1, h), col, (x, y, z0), 0.0, lampm, "context")
        linked(f"HOL_lamp_head_{k}", box_mesh(f"HOL_lamp_head_mesh_{k}", 0.5, 0.22, 0.12), col, (x, y, z0 + h - 0.12), 0.0, lampm, "context")
    # the lines in outline, for the plans
    segs = [L[k] for k in ("sw_back_of_kerb", "se_back_of_kerb", "turn_back_of_kerb", "east_road_back_of_kerb", "se_road_centre", "wall_27m_west")]
    segs.append(L["building_10m_footprint"] + L["building_10m_footprint"][:1])
    segs.append([[-50.0, pl["promenade"]["south_edge_y"]], [30.0, pl["promenade"]["south_edge_y"]]])
    segs.append(pl["crossing"]["corners"] + pl["crossing"]["corners"][:1])
    for k, sg in enumerate(segs):
        a = np.asarray(sg, float)
        a, _ = land.resample(a, 0.5)
        tg = np.gradient(a, axis=0)
        tg /= np.maximum(np.linalg.norm(tg, axis=1)[:, None], 1e-9)
        nl = np.stack([-tg[:, 1], tg[:, 0]], -1)
        A, B = a + nl * 0.07, a - nl * 0.07
        n = len(a)
        verts = [(p[0], p[1], 0.5) for p in A] + [(p[0], p[1], 0.5) for p in B]
        faces = [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)]
        o = mesh_object(f"HOL_plan_line_{k}", verts, faces, col, dark, kind="plan_line")
        o.hide_render = True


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


# --- made things: timber, stepping stones ------------------------------------------------------------------------
#
# All the timber comes from timber.py as pieces: strakes (90 x 35 mm, 8 mm gaps) laid along the way people move, the
# backs' ribs and the hide's arches, the shoes they spring from, and the dark kicks under the seats. Here each element
# becomes one mesh with every piece a separate solid in it, so the lines of the timber read.


def strake_mesh(name, strakes, col, mat, kind, solids=()):
    verts, faces = [], []
    for st in strakes:
        V, Fs = timber.box(st)
        b = len(verts)
        verts.extend(V.tolist())
        faces.extend([tuple(i + b for i in f) for f in Fs])
    for V, Fs in solids:
        b = len(verts)
        verts.extend(np.asarray(V).tolist())
        faces.extend([tuple(i + b for i in f) for f in Fs])
    if not verts:
        return None
    o = mesh_object(name, verts, faces, col, mat, kind=kind)
    o["strakes"] = len(strakes)
    return o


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



POST = None


def post(site, col, m, q, top, kind="post", size=0.09):
    global POST
    if POST is None:
        POST = box_mesh("HOL_post_mesh", 1.0, 1.0, 1.0)
    g = min(site.h1(*q), top - 0.05)
    o = linked(f"HOL_{kind}_{COUNTS.get(kind, 0):03d}", POST, col, (q[0], q[1], g - 0.25), 0.0, m["post"], kind)
    o.scale = (size, size, max(top - g + 0.25, 0.05))
    return o


def bearers(site, name, frames, col, m, kind, every=1.2, inset=0.35):
    """Under a floor of strakes: a bearer across it every `every` metres (set back from both edges) on two slim posts
    each, also set back, so that from outside the floor seems to float. frames(s) gives (point, left normal, left
    half width, right half width, level) at s; frames.length is the run's length."""
    quads = []
    for s in np.arange(every / 2, frames.length, every):
        p, n, hl, hr, z = frames(s)
        a, b = p + n * (hl - inset), p - n * (hr - inset)
        if np.linalg.norm(a - b) < 0.3:
            continue
        t = np.array([n[1], -n[0]]) * 0.04
        top = z - timber.STRAKE_T
        quads.append([(*(a - t), top), (*(b - t), top), (*(b + t), top), (*(a + t), top)])
        for q in (p + n * (hl - inset - 0.25), p - n * (hr - inset - 0.25)):
            post(site, col, m, q, top - 0.14, f"{kind}_post", 0.08)
    if quads:
        boxes(f"{name}_bearers", quads, 0.14, col, m["post"], kind)


class _Frames:
    def __init__(self, fn, length):
        self.fn, self.length = fn, length

    def __call__(self, s):
        return self.fn(s)


KIND_OF = {"stone_edging": "edging", "setts": "edging", "edging": "edging", "seat": "seat", "back": "seat", "kick": "seat", "upstand": "deck", "tongue": "deck", "platform": "hide", "hood": "hide"}


def made_things(site, col, m):
    """The timber (deck, tongue, the four seats with their kicks and backs, the hide's leaf and hood, boardwalk, the
    short runs of edging), with bearers and posts under the floors. The gravel is not a mesh: it is drawn on the terrain."""
    t0 = time.time()
    els = timber.all_elements(site)
    site.timber = {e["name"]: e for e in els}
    site.timber_list = els
    made = {}
    for e in els:
        kind = KIND_OF.get(e["kind"], e["kind"])
        mat = m["kick"] if e["kind"] == "kick" else (m["post"] if e["kind"] == "edging" else (m["edge_stone"] if e["kind"] == "stone_edging" else
                                                                                               (m["setts"] if e["kind"] == "setts" else m["timber"])))
        o = strake_mesh(f"HOL_{e['name']}", e["strakes"], col, mat, kind, e.get("solids", ()))
        made[e["name"]] = len(e["strakes"])
        if o is not None:
            o["element"] = e["name"]
    bearers(site, "HOL_deck", _Frames(lambda s: site.deck_frame(s), float(site.walk_s[-1])), col, m, "deck")
    for name, path in site.paths.items():
        for r in timber.runs(path["boardwalk"] >= land.BOARD_FROM):
            s0, s1 = float(path["s"][r[0]]), float(path["s"][r[-1]])
            hw = round(float(np.median(path["width"][r])) / timber.PITCH) * timber.PITCH / 2

            def fr(s, name=name, s0=s0, hw=hw):
                p, d, nl, _, lev = site.path_frame(name, s0 + s)
                return p, nl, hw, hw, lev
            bearers(site, f"HOL_boardwalk_{name}", _Frames(fr, s1 - s0), col, m, "boardwalk")
    hd = site.hide
    for a in (0.25, 0.5, 0.75):
        for side in (-0.5, 0.5):
            q = hd["feet"][0] + (hd["feet"][1] - hd["feet"][0]) * a + hd["out"] * side
            post(site, col, m, q, hd["level"] - timber.STRAKE_T - 0.02, "hide_post", 0.08)
    print(f"made things: {time.time() - t0:.1f} s")
    return made


def stepping_stones(site, col, keep):
    """Flat stones at a stride apart from the deck to the sitting boulder, then over the ridge through bay B6 to the north walk."""
    rocks = variants("rock_moss_set_02")
    flat = sorted(rocks, key=lambda v: v["dims"][2] / max(v["dims"][:2]))[:3]
    for j, (q, size, yaw) in enumerate(site.stones):
        var = flat[j % len(flat)]
        s = size / max(var["dims"][:2])
        sc = (s * random.Random(j).uniform(0.85, 1.15), s, s * 0.35)
        top = site.h1(*q) + 0.04
        place("stepping_stone", var, col, (q[0], q[1], top - var["hi"][2] * sc[2]), yaw, sc)
        keep.add(q[0], q[1], size * 0.55)
        RECORD["stones"].append({"kind": "stepping stone", "position_m": [round(float(q[0]), 3), round(float(q[1]), 3), round(top, 3)], "size_m": round(size, 2)})
    return len(site.stones)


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
    dw = garden.deadwood(site)
    sp = dw["stump"]
    place_on_ground(site, "stump", variants("tree_stump_01")[0], col, sp[0], sp[1], 0.7, 0.55, sink=0.06)
    keep.add(sp[0], sp[1], 0.5)
    for i, var in enumerate(variants("dry_branches_medium_01")):
        bp = sp + np.array([0.75 + 0.08 * i, -0.45 - 0.06 * i])
        place_on_ground(site, "branch_pile", var, col, bp[0], bp[1], 0.4 + 0.5 * i, 1.15, sink=-0.05 * i)
    keep.add(sp[0] + 0.75, sp[1] - 0.45, 0.6)
    lp = dw["log"]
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


# --- stand-in plants, one mesh per species, from planting.json's list of every plant -----------------------------
#
# Each plant is a tuft of thin arching blades in its foliage colour; flowering species carry heads drawn by their
# kind: spires as slim tapered spikes, buttons as small spheres, umbels as flat-topped clusters of florets, plumes as
# soft elongated tufts, screens as fine tall stems with tiny heads, daisies as flat discs. Nothing lies under a plant.

LEAF = np.array([0.20, 0.30, 0.10])
HEAD = {  # species whose heads are not their form's
    "iris_sibirica": "button", "iris_pseudacorus": "button", "caltha_palustris": "button", "mentha_aquatica": "button",
    "calamintha_nepeta": "dots", "thymus_serpyllum": "dots", "geranium_rozanne": "dots", "epimedium_rubrum": "dots",
    "molinia_transparent": "screen", "molinia_caerulea": "screen", "panicum_shenandoah": "screen", "calamagrostis_karl_foerster": "plume",
    "sesleria_autumnalis": None, "sporobolus_heterolepis": "screen", "hakonechloa_macra": None, "luzula_sylvatica": None, "carex_elata": None,
    "juncus_effusus": None, "darmera_peltata": None, "rodgersia_podophylla": None,
}
FORM_HEAD = {"spire": "spire", "button": "button", "umbel": "umbel", "plume": "plume", "daisy": "daisy", "screen": "screen"}


def _rgb(hexs):
    return np.array([int(hexs[i:i + 2], 16) / 255.0 for i in (1, 3, 5)]) ** 2.2


def _sphere(seg=6, rings=4):
    v = [(0.0, 0.0, -1.0)]
    for r in range(1, rings):
        ph = -math.pi / 2 + math.pi * r / rings
        for s in range(seg):
            th = 2 * math.pi * s / seg
            v.append((math.cos(ph) * math.cos(th), math.cos(ph) * math.sin(th), math.sin(ph)))
    v.append((0.0, 0.0, 1.0))
    f = [(0, 1 + (s + 1) % seg, 1 + s) for s in range(seg)]
    for r in range(rings - 2):
        b = 1 + r * seg
        f += [(b + s, b + (s + 1) % seg, b + seg + (s + 1) % seg, b + seg + s) for s in range(seg)]
    top, b = len(v) - 1, 1 + (rings - 2) * seg
    f += [(b + s, b + (s + 1) % seg, top) for s in range(seg)]
    return np.array(v), f


def _cone(seg=6):
    v = [(math.cos(2 * math.pi * s / seg), math.sin(2 * math.pi * s / seg), 0.0) for s in range(seg)] + [(0.0, 0.0, 1.0)]
    return np.array(v), [(s, (s + 1) % seg, seg) for s in range(seg)]


SPHERE, CONE = _sphere(7, 4), _cone(7)


class _Parts:
    """Vertices, faces and colours gathered for one mesh."""

    def __init__(self):
        self.V, self.F, self.C, self.n = [], [], [], 0

    def add(self, V, F, C):
        """V: (k, m, 3) instances of an m-vertex template; F: the template's faces; C: (k, 3) or (k, m, 3) colours."""
        k, m = V.shape[:2]
        if k == 0:
            return
        self.V.append(V.reshape(-1, 3))
        C = np.broadcast_to(C[:, None, :] if C.ndim == 2 else C, (k, m, 3))
        self.C.append(C.reshape(-1, 3))
        base = self.n + (np.arange(k) * m)[:, None]
        for f in F:
            self.F.append(base + np.array(f)[None, :])
        self.n += k * m

    def faces(self):
        out = []
        for a in self.F:
            out.extend(map(tuple, a.tolist()))
        return out


def _instances(template, centre, scale):
    return centre[:, None, :] + template[0][None] * scale[:, None, :]


def _stems(parts, base, top, colour, width=0.006):
    """Thin flat stems from base points to top points (k, 3), facing a random way."""
    k = len(base)
    if not k:
        return
    a = np.random.default_rng(len(base)).uniform(0, np.pi, k)
    side = np.stack([np.cos(a), np.sin(a), np.zeros(k)], -1) * width / 2
    V = np.stack([base - side, base + side, top + side * 0.5, top - side * 0.5], 1)
    parts.add(V, [(0, 1, 2, 3)], np.tile(colour, (k, 1)))


def tufts(x, y, z, size, turn, sid, rng):
    """One species' plants: blades, and heads if it flowers."""
    sp = garden.SPECIES[sid]
    form = sp["form"]
    N = len(x)
    parts = _Parts()
    if N == 0:
        return parts
    hmin, hmax = sp["height_m"]
    H = rng.uniform(hmin, hmax, N) * size
    head = HEAD.get(sid, FORM_HEAD.get(form))
    spread = sp["spread_m"] * size
    B = {"grass": 11, "fern": 6, "bold_leaf": 5, "groundcover": 9, "marginal": 9, "screen": 7}.get(form, 8)
    width = {"grass": 0.016, "fern": 0.11, "bold_leaf": 0.2, "groundcover": 0.05, "marginal": 0.022, "screen": 0.02}.get(form, 0.04)
    leaf_h = {"grass": 0.85 if head else 1.0, "groundcover": 1.0, "marginal": 1.0 if sid == "juncus_effusus" else 0.75,
              "screen": 0.3, "bold_leaf": 1.0}.get(form, 0.5)
    upright = sid in ("juncus_effusus", "iris_pseudacorus", "iris_sibirica", "calamagrostis_karl_foerster")
    rows = 4
    t = np.linspace(0, 1, rows)
    a = rng.uniform(0, 2 * np.pi, (N, B)) + np.radians(turn)[:, None]
    Hb = H[:, None] * leaf_h * rng.uniform(0.5, 1.0, (N, B))
    lean = Hb * rng.uniform(0.2, 0.6, (N, B)) * (1.7 if form in ("fern", "bold_leaf", "groundcover") else 1.0) * (0.25 if upright else 1.0)
    lean = np.minimum(lean, spread[:, None] * 0.75)
    r0 = spread[:, None] * 0.1 * np.sqrt(rng.uniform(0, 1, (N, B)))
    a0 = rng.uniform(0, 2 * np.pi, (N, B))
    bx, by = x[:, None] + r0 * np.cos(a0), y[:, None] + r0 * np.sin(a0)
    dx, dy = np.cos(a), np.sin(a)
    T = t[None, None, :]
    cx = bx[..., None] + dx[..., None] * lean[..., None] * T ** 1.6
    cy = by[..., None] + dy[..., None] * lean[..., None] * T ** 1.6
    cz = z[:, None, None] + Hb[..., None] * np.sin(T * np.pi / 2 * (0.75 if not upright else 1.0)) / np.sin(np.pi / 2 * (0.75 if not upright else 1.0)) - 0.3 * lean[..., None] * T ** 3 - 0.02
    hw = width * (1 - T) ** 0.7 / 2 + 0.0015
    hw = np.broadcast_to(hw, cx.shape)
    sx, sy = -dy[..., None], dx[..., None]
    V = np.stack([np.stack([cx + sx * hw, cy + sy * hw, cz], -1), np.stack([cx - sx * hw, cy - sy * hw, cz], -1)], -2)  # N,B,rows,2,3
    foliage = (LEAF * rng.uniform(0.85, 1.15)) if head and form not in ("grass",) else _rgb(sp["colours"]["summer"])
    shade = 0.4 + 0.6 * np.broadcast_to(T, cx.shape)
    C = shade[..., None, None] * foliage * rng.uniform(0.85, 1.15, (N, 1, 1, 1, 1))
    Ft = [(2 * r, 2 * r + 1, 2 * r + 3, 2 * r + 2) for r in range(rows - 1)]
    parts.add(V.reshape(N * B, rows * 2, 3), Ft, np.broadcast_to(C, V.shape).reshape(N * B, rows * 2, 3))
    if form not in ("grass", "marginal", "screen") or sid in ("hakonechloa_macra", "luzula_sylvatica", "carex_elata", "sesleria_autumnalis"):
        # a low skirt of short, broad, splayed leaves: the plant's leaf mass, which is what covers the ground between plants
        K = 7
        la = rng.uniform(0, 2 * np.pi, (N, K))
        ln = (spread[:, None] * rng.uniform(0.35, 0.55, (N, K)))
        t3 = np.linspace(0, 1, 3)[None, None, :]
        lx = x[:, None, None] + np.cos(la)[..., None] * ln[..., None] * t3
        ly = y[:, None, None] + np.sin(la)[..., None] * ln[..., None] * t3
        lz = z[:, None, None] + np.minimum(H, 0.35)[:, None, None] * (0.28 * np.sin(np.pi * t3 * 0.8)) + 0.01
        lw = (0.05 if form not in ("bold_leaf",) else 0.18) * size[:, None, None] * np.sin(np.pi * (0.15 + 0.85 * t3)) + 0.004
        sx2, sy2 = -np.sin(la)[..., None], np.cos(la)[..., None]
        lz, lw = np.broadcast_to(lz, lx.shape), np.broadcast_to(lw, lx.shape)
        V2 = np.stack([np.stack([lx + sx2 * lw, ly + sy2 * lw, lz], -1), np.stack([lx - sx2 * lw, ly - sy2 * lw, lz], -1)], -2)
        base_leaf = (LEAF if head and form != "grass" else _rgb(sp["colours"]["summer"])) * 0.8
        C2 = np.broadcast_to(base_leaf * rng.uniform(0.8, 1.1, (N, K, 1, 1, 1)), V2.shape)
        parts.add(V2.reshape(N * K, 6, 3), [(0, 1, 3, 2), (2, 3, 5, 4)], C2.reshape(N * K, 6, 3))
    if not head:
        return parts
    col = _rgb(sp["colours"]["summer"])
    stem_col = LEAF * 0.8

    def heads_at(n_per, jitter):
        k = N * n_per
        hx = np.repeat(x, n_per) + rng.normal(0, jitter, k) * np.repeat(spread, n_per)
        hy = np.repeat(y, n_per) + rng.normal(0, jitter, k) * np.repeat(spread, n_per)
        hz = np.repeat(z + H, n_per) * 1.0 - np.repeat(H, n_per) * rng.uniform(0.0, 0.15, k)
        base = np.stack([np.repeat(x, n_per), np.repeat(y, n_per), np.repeat(z + H * leaf_h * 0.5, n_per)], -1)
        return np.stack([hx, hy, hz], -1), base, np.repeat(size, n_per)
    if head == "spire":
        n_per = 5
        P, base, s = heads_at(n_per, 0.13)
        L = np.repeat(H, n_per) * rng.uniform(0.2, 0.3, len(P))
        r = (0.016 if sid == "digitalis_ferruginea" else 0.011) * s
        foot = P - np.stack([np.zeros(len(P)), np.zeros(len(P)), L], -1)
        _stems(parts, base, foot, stem_col)
        parts.add(_instances(CONE, foot, np.stack([r, r, L], -1)), CONE[1], col * rng.uniform(0.85, 1.1, (len(P), 1)))
    elif head in ("button", "dots"):
        n_per = {"dots": 8, "button": 6}[head]
        P, base, s = heads_at(n_per, 0.18 if head == "dots" else 0.12)
        r = {"eryngium_yuccifolium": 0.03, "allium_summer_beauty": 0.045, "sanguisorba_red_thunder": 0.016, "sanguisorba_officinalis": 0.014,
             "iris_pseudacorus": 0.028, "iris_sibirica": 0.025, "caltha_palustris": 0.014, "mentha_aquatica": 0.014}.get(sid, 0.016 if head == "dots" else 0.025) * s
        tall = 1.8 if sid.startswith("sanguisorba") else 1.0
        if head == "dots":
            P[:, 2] = np.repeat(z, n_per) + np.repeat(H, n_per) * rng.uniform(0.7, 1.0, len(P))
        else:
            _stems(parts, base, P, stem_col)
        parts.add(_instances(SPHERE, P, np.stack([r, r, r * tall], -1)), SPHERE[1], col * rng.uniform(0.85, 1.1, (len(P), 1)))
    elif head == "umbel":
        P, base, s = heads_at(4, 0.14)
        R = {"eutrochium_maculatum": 0.11, "phlox_paniculata": 0.07, "astrantia_major": 0.035}.get(sid, 0.06) * s
        _stems(parts, base, P, stem_col)
        k = 5
        ang = rng.uniform(0, 2 * np.pi, (len(P), 1)) + np.linspace(0, 2 * np.pi, k, endpoint=False)[None]
        rr = R[:, None] * np.sqrt(rng.uniform(0.15, 1.0, (len(P), k)))
        Q = P[:, None, :] + np.stack([rr * np.cos(ang), rr * np.sin(ang), rng.uniform(-0.008, 0.008, (len(P), k))], -1)
        Q = np.concatenate([Q, P[:, None, :] + np.array([0, 0, 0.008])], 1).reshape(-1, 3)
        fr = np.repeat(R, k + 1) * 0.42
        parts.add(_instances(SPHERE, Q, np.stack([fr, fr, fr * 0.5], -1)), SPHERE[1], np.repeat(col * rng.uniform(0.85, 1.1, (len(P), 1)), k + 1, 0))
    elif head == "plume":
        n_per = 3 if form != "grass" else 6
        P, base, s = heads_at(n_per, 0.1)
        L = np.repeat(H, n_per) * (0.14 if form != "grass" else 0.12)
        _stems(parts, base if form != "grass" else np.stack([np.repeat(x, n_per), np.repeat(y, n_per), np.repeat(z, n_per)], -1), P - np.stack([0 * L, 0 * L, L], -1), stem_col, 0.004)
        k = 7 if form != "grass" else 4  # florets up the plume, widest a third of the way up
        u = rng.uniform(0, 1, (len(P), k))
        rad = (0.035 if form != "grass" else 0.006) * np.repeat(s, 1)[:, None] * np.sin(np.pi * (0.25 + 0.75 * u))
        ang = rng.uniform(0, 2 * np.pi, (len(P), k))
        Q = P[:, None, :] - np.stack([0 * u, 0 * u, (1 - u) * L[:, None]], -1) + np.stack([rad * np.cos(ang), rad * np.sin(ang), 0 * u], -1)
        fr = ((0.018 if form != "grass" else 0.005) * np.repeat(s, k)) * rng.uniform(0.8, 1.2, len(P) * k)
        parts.add(_instances(SPHERE, Q.reshape(-1, 3), np.stack([fr, fr, fr * (1.0 if form != "grass" else 3.0)], -1)), SPHERE[1],
                  np.repeat(col * rng.uniform(0.9, 1.1, (len(P), 1)), k, 0))
    elif head == "daisy":
        P, base, s = heads_at(7, 0.15)
        r = 0.045 * s
        _stems(parts, base, P, stem_col)
        parts.add(_instances(SPHERE, P, np.stack([r, r, r * 0.22], -1)), SPHERE[1], col * rng.uniform(0.9, 1.1, (len(P), 1)))
        parts.add(_instances(SPHERE, P + np.array([0, 0, 0.008]), np.stack([r * 0.35, r * 0.35, r * 0.3], -1)), SPHERE[1], np.tile(_rgb("#5a3a1a"), (len(P), 1)))
    elif head == "screen":
        n_per = {"thalictrum_elin": 8, "verbena_bonariensis": 6}.get(sid, 9)
        P, base, s = heads_at(n_per, 0.16)
        base = np.stack([np.repeat(x, n_per), np.repeat(y, n_per), np.repeat(z, n_per)], -1)
        _stems(parts, base, P, stem_col * (1.3 if form == "grass" else 1.0), 0.004)
        r = {"thalictrum_elin": 0.045, "verbena_bonariensis": 0.02}.get(sid, 0.0055) * s
        tall = {"thalictrum_elin": 0.8, "verbena_bonariensis": 0.6}.get(sid, 4.0)
        if form == "grass":  # seed heads paler than the leaf, as they are in summer
            col = col * 1.25 + 0.04
        parts.add(_instances(SPHERE, P, np.stack([r, r, r * tall], -1)), SPHERE[1], col * rng.uniform(0.85, 1.15, (len(P), 1)))
    return parts


def standin_object(name, parts, col, m, sid):
    if parts.n == 0:
        return None
    mesh = bpy.data.meshes.new(name)
    V = np.vstack(parts.V)
    mesh.from_pydata(V.tolist(), [], parts.faces())
    mesh.shade_smooth()
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    mesh.materials.append(m["standin"])
    C = np.vstack(parts.C)
    att = mesh.color_attributes.new("standin_colour", "FLOAT_COLOR", "POINT")
    att.data.foreach_set("color", np.hstack([np.clip(C, 0, 1), np.ones((len(C), 1))]).astype(np.float32).ravel())
    obj["hollow_kind"] = "plant_standin"
    obj["species"] = sid
    count("plant_standin")
    return obj


def standins(site, planting, col, m, keep, rng):
    """Every plant in planting.json: one merged mesh per species; ferns as borrowed fern models, water lilies as pads."""
    P = planting["plants"]
    names = P["species_order"]
    xs, ys = np.array(P["x_m"]), np.array(P["y_m"])
    sp_i, size, turn = np.array(P["species"]), np.array(P["size"]), np.array(P["turn_deg"], float)
    report = {"species_meshes": 0, "plants_drawn": 0, "ferns": 0, "lily_pads": 0, "vertices": 0}
    ferns = None
    pad = None
    for j, sid in enumerate(names):
        sel = sp_i == j
        if not sel.any() or sid == "moss_mix":
            continue
        x, y, s, tr = xs[sel], ys[sel], size[sel], turn[sel]
        form = garden.SPECIES[sid]["form"]
        if form == "fern":
            ferns = ferns or variants("fern_02")
            for xi, yi, si, ti in zip(x, y, s, tr):
                var = ferns[rng.integers(len(ferns))]
                h = rng.uniform(*garden.SPECIES[sid]["height_m"]) * si
                sc = min(h / max(var["dims"][2], 0.02), garden.SPECIES[sid]["spread_m"] * si / max(var["dims"][:2]))
                place_on_ground(site, "fern", var, col, xi, yi, math.radians(ti), sc)
                report["ferns"] += 1
            continue
        if form == "floating":
            pad = pad or lily_mesh(m["lily"])
            for xi, yi, si in zip(x, y, s):
                for _ in range(4):
                    q = np.array([xi, yi]) + rng.normal(0, 0.22, 2) * si
                    place("lily_pad", pad, col, (q[0], q[1], WL + 0.004), rng.uniform(0, 6.28), rng.uniform(0.12, 0.22) * si)
                    report["lily_pads"] += 1
            continue
        z = site.heights(x, y)
        parts = tufts(x, y, z, s, tr, sid, rng)
        if standin_object(f"HOL_plants_{sid}", parts, col, m, sid) is not None:
            report["species_meshes"] += 1
            report["plants_drawn"] += int(sel.sum())
            report["vertices"] += parts.n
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
        "sit": [("L Thigh", AX, -86), ("R Thigh", AX, -84), ("L Calf", AX, 52), ("R Calf", AX, 56),
                ("L UpperArm", AY, 62), ("R UpperArm", AY, -62), ("L UpperArm", AX, -28), ("R UpperArm", AX, -24),
                ("L Forearm", AX, -48), ("R Forearm", AX, -44), ("Head", AX, 6)],
        "lounge": [("L Thigh", AX, -78), ("R Thigh", AX, -74), ("L Calf", AX, 22), ("R Calf", AX, 30),
                   ("L UpperArm", AY, 62), ("R UpperArm", AY, -62), ("L UpperArm", AX, -18), ("R UpperArm", AX, -14),
                   ("L Forearm", AX, -38), ("R Forearm", AX, -34), ("Head", AX, -4)],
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
    # the fbx brings its take as an action, which would put back its own pose at the next frame change (and at render
    # time), lifting a seated figure some 0.37 m off its seat: the pose here is made by hand, so drop the action
    for o in new:
        if o.animation_data is not None:
            o.animation_data_clear()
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


def _turn_bone(rig, bone, axis, deg):
    pb = next((b for b in rig.pose.bones if b.name.endswith(" " + bone)), None)
    if pb is None:
        return
    mw = rig.matrix_world
    mm = mw @ pb.matrix
    hpt = mm.translation.copy()
    pb.matrix = mw.inverted() @ (Matrix.Translation(hpt) @ Matrix.Rotation(math.radians(deg), 4, axis) @ Matrix.Translation(-hpt) @ mm)
    bpy.context.view_layer.update()


def _body_points(name):
    dg = bpy.context.evaluated_depsgraph_get()
    pts = []
    for o in [o for o in bpy.data.objects if o.name.startswith(name + "_body")]:
        oe = o.evaluated_get(dg)
        mw = oe.matrix_world
        pts += [tuple(mw @ v.co) for v in oe.data.vertices]
    return np.array(pts)


def seat_person(col, avatar, el, i, name, does, u=0.5, pose="sit"):
    """A seated figure on a seat ribbon: placed with its hips over the seat point, lowered or raised until the underside
    of its thighs and seat just touches the strakes' top face; then, if its feet would sink below the floor, its lower
    legs are swung forward a little at a time until they rest on it. Returns the figure, how far it was moved to touch,
    and how far its feet are above (+) or below (-) the floor."""
    q, n = timber.seat_point(el, i, u)
    floor = float(np.asarray(el["spec"]["base_z"])[i])
    root = figure(col, avatar, pose, (q[0], q[1], floor), math.degrees(math.atan2(n[1], n[0])), name, does)
    bpy.context.view_layer.update()
    rig = next(o for o in root.children if o.type == "ARMATURE")
    pelvis = next((b for b in rig.pose.bones if b.name.endswith("Pelvis")), None)
    pw = rig.matrix_world @ pelvis.head if pelvis else Vector((q[0], q[1], q[2] + 0.1))
    shift = Vector((q[0] - pw.x, q[1] - pw.y, 0.0))
    root.location = root.location + shift
    bpy.context.view_layer.update()
    pw = pw + shift
    move, feet = 0.0, 0.0
    for attempt in range(6):
        P = _body_points(name)
        d2 = (P[:, 0] - pw.x) ** 2 + (P[:, 1] - pw.y) ** 2
        under = P[(d2 < 0.16 ** 2) & (P[:, 2] < pw.z + 0.05) & (P[:, 2] > pw.z - 0.25), 2]  # the seat of the body, not a foot tucked under it
        bottom = float(under.min()) if len(under) else pw.z - 0.1
        dz = q[2] + 0.005 - bottom
        root.location.z += dz
        move += dz
        pw.z += dz
        bpy.context.view_layer.update()
        P = _body_points(name)
        d2 = (P[:, 0] - pw.x) ** 2 + (P[:, 1] - pw.y) ** 2
        feet = float(P[d2 > 0.3 ** 2, 2].min()) - floor
        if feet > -0.005 or attempt == 5:
            break
        for calf in ("L Calf", "R Calf"):
            _turn_bone(rig, calf, AX, -9.0)  # swing the lower leg forward: the foot rises
    rec = RECORD["people"][-1]
    rec["position_m"] = [round(float(v), 3) for v in root.location]
    rec["seat"] = {"element": el["name"], "sample": int(i), "seat_point_m": [round(float(v), 3) for v in q],
                   "moved_to_touch_m": round(move, 3), "feet_above_floor_m": round(feet, 3)}
    return root, move, feet


def stand_person(col, avatar, at, facing_deg, name, does):
    """A standing figure whose lowest point is set on the surface at `at` (x, y, z of the surface): no sunk feet."""
    root = figure(col, avatar, "stand", at, facing_deg, name, does)
    bpy.context.view_layer.update()
    P = _body_points(name)
    low = float(P[:, 2].min())
    root.location.z += at[2] + 0.002 - low
    bpy.context.view_layer.update()
    RECORD["people"][-1]["position_m"] = [round(float(v), 3) for v in root.location]
    RECORD["people"][-1]["feet_above_surface_m"] = 0.002
    return root


SIT_U = 0.5  # sitters' hips on the ribbon's centreline, halfway across from the back edge
SITTERS = []


def people(site, col):
    """The cast (cast.py): about twenty people plainly using the place, posed from the Rocketbox takes and baked to still
    meshes (people.py). In a pocket the five walkers are also made again as skinned figures looping a walk take, for
    garden-walkers.glb. Returns a short report; the records go to RECORD["people"]."""
    import people as P
    P.ROCKETBOX = ROCKETBOX
    try:
        recs, objs, _ = P.build(site, col, RECORD["people"])
    except Exception as e:  # noqa: BLE001  a fair try; say so if it fails
        import traceback
        traceback.print_exc()
        print(f"PEOPLE FAILED: {e!r}")
        return {"failed": repr(e)}
    PEOPLE["objects"] = objs
    PEOPLE["records"] = recs
    for r in recs:
        if "seat" in r:
            SITTERS.append({"name": r["name"], "seat": r["seat"], "sample": r["sample"]})
    count("person", len(objs))
    if site.boundary is not None:
        import cast as CAST
        walkers = []
        for r in recs:
            role = r["name"].split("_", 1)[1]
            if role not in CAST.WALKERS:
                continue
            rec = next(c for c in CAST.cast(site) if c["name"] == r["name"])
            wrec = dict(rec, name=rec["name"] + "_walker", xy=[0.0, 0.0], z=0.0, facing_deg=0.0)
            arm, body = P._avatar(col, wrec["avatar"], wrec["name"])
            P._decimate(body, wrec["child"])
            arm.rotation_euler = (0.0, 0.0, 0.0)
            arm.location = (0.0, 0.0, 0.0)
            sex = "f" if wrec["avatar"].startswith("Female") else "m"
            P.transfer(arm, P.WALK_TAKES[sex][0], 1, ref=Quaternion())
            measured = P._hips_forward(arm)
            arm.rotation_euler[2] += math.radians(0.0 - measured)
            bpy.context.view_layer.update()
            loop = P.walk_cycle(arm, P.WALK_TAKES[sex][0])
            low = float(P._lowest(body)[:, 2].min())
            arm.location.z -= low
            for o in [arm] + body:
                o.hide_render = True
            walkers.append((arm, body))
            r["walker"] = {"object": arm.name, "loop": loop, "note": "loops in place at the origin facing plan +x; carry it along its route at the route's speed_mps, "
                                                                     "playing the loop at time_scale (the route's speed over the take's own)"}
            r.setdefault("route", {})["speed_mps"] = loop["speed_mps"]
            o_still = objs.get(r["name"])
            if o_still is not None:
                o_still["web"] = "walker"
        pair = [r for r in recs if r["name"] in ("person_loop_pair_a", "person_loop_pair_b") and r.get("walker")]
        if len(pair) == 2:  # the pair walk together: both at the slower one's pace
            v = min(r["walker"]["loop"]["speed_mps"] for r in pair)
            for r in pair:
                r["route"]["speed_mps"] = v
        for r in recs:
            if r.get("walker"):
                r["walker"]["time_scale"] = round(r["route"]["speed_mps"] / max(r["walker"]["loop"]["speed_mps"], 1e-6), 3)
        PEOPLE["walkers"] = walkers
    return {"people": len(recs), "baked": len(objs), "walkers": len(PEOPLE.get("walkers", []))}


PEOPLE = {}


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


def compact_json(obj):
    """JSON with an indent for its structure but every list of plain numbers on one line."""
    import re
    text = json.dumps(obj, indent=1)
    return re.sub(r"\[(?:\s*-?[\d.eE+-]+,)*\s*-?[\d.eE+-]+\s*\]", lambda mm: re.sub(r"\s+", "", mm.group(0)), text)


def write_layout(site, path, planting=None):
    c = site.c
    spacing, half = 0.25, 24.0
    origin = np.array([c[0] - half, c[1] - half])
    if site.boundary is not None:  # a square grid over the boundary polygon and 2 m beyond it
        lo, hi = site.boundary.min(0) - 2.0, site.boundary.max(0) + 2.0
        side = float(np.ceil(max(hi - lo) / spacing)) * spacing
        origin, half = lo, side / 2
    n = int(round(2 * half / spacing)) + 1
    xs = origin[0] + spacing * np.arange(n)
    ys = origin[1] + spacing * np.arange(n)
    X, Y = np.meshgrid(xs, ys)
    f = site.fields(X, Y)
    z = site.zones(f)
    zone = garden.zone_of(site, f)
    h = f["h"].astype("<f4")
    (path.parent / "layout_heights.bin").write_bytes(h.tobytes())
    masks = np.stack([z["moss"], z["pebble"], z["mud"], z["grass"], z["wet"]], -1)
    masks = np.concatenate([np.clip(np.round(masks * 255), 0, 255).astype(np.uint8), zone[..., None],
                            (f["d_gravel"] < 0).astype(np.uint8)[..., None] * 255,
                            np.clip(np.round(f["berm"] * 500), 0, 255).astype(np.uint8)[..., None]], -1)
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
        paths.append({"name": name, "centreline": rnd(p["points"]), "level_m": rnd(p["level"]), "width_m": rnd(p["width"]),
                      "surface": ["timber boardwalk" if b >= land.BOARD_FROM else "bound gravel" for b in p["boardwalk"]]})
    paths.append({"name": "deck", "centreline": rnd(site.walk[::4]), "level_m": rnd(site.deck_level[::4]),
                  "half_width_pool_side_m": rnd(site.hw_in[::4]), "half_width_outer_m": rnd(site.hw_out[::4]), "surface": "timber deck",
                  "note": "the pool side is to the left going along the centreline"})
    places = {name: {"outline": rnd(pl["outline"]), "level_m": round(float(pl["level"]), 3), "surface": pl["surface"], "note": pl["note"]}
              for name, pl in site.places.items()}
    hd = site.hide
    places["hide"] = {"outline": rnd(hd["outline"]), "feet": rnd(hd["feet"]), "tip": rnd(hd["tip"]), "level_m": round(float(hd["level"]), 3),
                      "surface": "timber", "arches": {"radius_m": round(hd["arch_R"], 3), "rise_m": hd["arch_rise"], "lean_deg": rnd(hd["arch_phi_deg"])},
                      "note": "the hide: a leaf of platform grown off the west channel's boardwalk into the bog, a hood of arches from two bundled feet"}
    sections = {"edging": [timber.RIB_W, timber.RIB_H], "back": [timber.RIB_T, timber.RIB_D], "hood": [timber.ARCH_W, timber.ARCH_D], "kick": [timber.KICK_T, 0.40]}
    elements, seats = [], []
    for name, e in site.timber.items():
        mk = e["makeability"]
        el = {"name": name, "kind": e["kind"], "pieces": len(e["strakes"]), "makeability": mk,
              "section_mm": [round(v * 1000) for v in sections.get(e["kind"], [timber.STRAKE_W, timber.STRAKE_T])],
              "gap_mm": timber.GAP * 1000,
              "strakes": [{"centre_top_m": rnd(st["P"][::max(1, len(st["P"]) // max(2, int(np.linalg.norm(np.diff(st["P"], axis=0), axis=1).sum() / 0.25)))]),
                           "width_m": round(float(np.max(st["width"])), 3)} for st in e["strakes"]]}
        if e["kind"] == "back":
            el["bays"] = [{k: (rnd(v) if k == "feet" else v) for k, v in sh.items()} for sh in e["shell"]]
        if e["kind"] == "hood":
            el["arches"] = [{"lean_deg": round(a, 1), "reach_back_m": round(r, 2), "crown_above_leaf_m": round(z, 2)} for a, r, z in e["arch_clear"]]
        if e["kind"] == "seat":
            sp = e["spec"]
            k = max(1, len(sp["s"]) // 120)
            seats.append({"name": name, "line": rnd(sp["line"][::k]), "across": rnd(sp["across"][::k]), "floor_m": rnd(sp["base_z"][::k]),
                          "seat_height_m": rnd(sp["z"][::k]), "tilt_deg": rnd(sp["tilt_deg"][::k]), "back_side": rnd(sp["back"][::k]),
                          "front_side": rnd(sp["front"][::k]), "on": sp.get("on", "berm"),
                          "back_bays": [{"from_m": round(float(b[0]), 2), "to_m": round(float(b[1]), 2), "side": b[2], "top_m": b[3]} for b in sp.get("bays", [])],
                          "kick_in_m": land.KICK_IN,
                          "note": "line is the ribbon's centreline in plan; across points to the side the seat falls toward (+tilt) and its back stands on "
                                  "(back_side +1), -1 the other side, 0 no back; front_side is where its kick is (0: both sides, at a backless crossover). "
                                  "Under a seat 'on' the berm the land rises to its underside (the masks' berm channel); back_bays run from foot to foot, metres along the line"})
        if e["kind"] == "tongue":
            el["tip"], el["tip_level_m"] = rnd(e["tip"]), round(e["tip_z"], 3)
        elements.append(el)
    flow = {"joins": site.joins, "r_along_m": {nm: rnd(site.r_along(nm, 2.0)[1]) for nm in ("west", "east")},
            "moved_guides": site.moved, "edging_spots": [list(map(lambda v: round(v, 2) if isinstance(v, float) else v, sp)) for sp in site.edging_spots]}
    data = {
        "about": "The hollow and its garden as data: plan coordinates in metres (design.json's frame), z up. Heights and masks "
                 "are row-major grids, rows along +y, columns along +x, starting at origin. Written by hollow.py.",
        "c": rnd(c), "crown_z_m": site.crown_z, "piers": {k: rnd(v) for k, v in site.piers.items()},
        "grid": {"origin_m": rnd(origin), "spacing_m": spacing, "size": [n, n],
                 "heights": {"file": "layout_heights.bin", "type": "float32 little-endian", "count": n * n},
                 "masks": {"file": "layout_masks.bin", "type": "uint8", "channels": ["moss", "pebble", "mud", "mown_meadow", "wet", "garden_zone", "gravel", "berm"],
                           "scale": "0..255 for 0..1, except garden_zone: 1 south, 2 east, 3 north, 4 west, 5 bog, 6 hollow, 0 outside; "
                                    "gravel 255 on the bound gravel; berm: the land's lift under and behind a seat, 2 mm per step (255 = 0.51 m)"}},
        "waters": waters, "streams": streams, "paths": paths, "places": places, "flow": flow,
        "timber": {"about": "Every timber element as pieces: each piece's centre line on its top face, sampled about every 0.25 m. "
                            "Deck, tongue, boardwalk and leaf strakes lie flat; seats are ribbons of five strakes over a berm of the land, on hidden "
                            "bearers, with a dark kick (30 mm) set 0.2 m back under the front edge; backs are shells of slender ribs (35 x 70 mm on "
                            "edge, laminated) fanning from tapered shoes in bays about 5 m long; the hide's arches (45 x 120 mm, laminated) stand in "
                            "their own planes; edging ribs stand on edge (45 x 90 mm). Makeability per element: edgewise is a bend in the plane "
                            "of the piece's face (for a flat strake, its bend in plan), flatwise a bend through its thickness, both measured "
                            "on the uncut line; twist in degrees per metre; pieces jointed at no more than 12 m with joints staggered 3 m; the "
                            "share of length bending tighter than 3.0 m (review) and 1.5 m (floor); and the stretches under 3.0 m, named.",
                   "elements": elements},
        "seats": seats, "stones": RECORD["stones"], "people": RECORD["people"],
    }
    if site.boundary is not None:  # the city pocket: its boundary, the trees and the setting
        data["setting"] = site.S["name"]
        lev_b = rnd(site.edge_lev) if getattr(site, "edge_lev", None) is not None else land.EDGE_LEVEL
        data["boundary"] = {"polygon": rnd(site.boundary), "level_m": lev_b,
                            "note": "the park's edge (the website's, y = -z); the ground meets it at level_m (per point where it is a list: the pavement's level there), flat for the last metre"}
        data["trees"] = [{"species": t["species"], "position_m": t["position_m"], "height_m": t["height_m"], "crown_width_m": t["crown_width_m"],
                          "stems": t.get("stems", 3), "edge": bool(t.get("edge"))} for t in planting["zones"]["north"]["specimens"]["trees"]]
        data["fitted"] = site.moved
    path.write_text(compact_json(data), encoding="utf-8")
    return n


EXPORT_KINDS = {"terrain", "water", "deck", "deck_post", "post", "path", "boardwalk", "boardwalk_post", "hide", "hide_post", "seat", "edging",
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
    tb = site.timber
    cam = lambda key, eye, tgt, lens: cams.__setitem__(key, F.camera(f"HOL_cam_{key}", tuple(map(float, eye)), tuple(map(float, tgt)), lens))  # noqa: E731

    def on(name, s, up=1.6, side=0.0):
        p, d, nl, hw, lev = site.path_frame(name, s)
        q = p + nl * side
        return np.array([q[0], q[1], lev + up]), d
    cp = site.paths["centre"]
    r_c = np.hypot(*(cp["points"] - c).T)
    pocket = site.boundary is not None
    if pocket:  # standing on the deck under the crown, looking up and across the pool to the far piers
        sd = float(site.walk_s[int(np.argmin(np.hypot(*(site.walk - c).T)))])
        p, nn, hi, ho, z = site.deck_frame(sd)
        cam("under", (p[0], p[1], z + 1.6), (c[0] - 5.5, c[1] + 0.6, 3.2), 16)
    else:
        cam("under", (c[0] + 2.6, c[1] - 4.4, 1.55), (c[0] - 0.2, c[1] + 0.6, 0.6), 18)
    centre_xy, scale = (c, 48.0) if not pocket else ((site.boundary.min(0) + site.boundary.max(0)) / 2, float(max(np.ptp(site.boundary, axis=0))) + 3.0)
    for key in ("garden_plan", "plan_bare"):
        cm = F.camera(f"HOL_cam_{key}", (centre_xy[0], centre_xy[1], 40.0), (centre_xy[0], centre_xy[1] + 1.0, 0.0), 50)
        cm.rotation_euler = (0.0, 0.0, 0.0)
        cm.data.type, cm.data.ortho_scale = "ORTHO", scale
        cm.data.clip_start, cm.data.clip_end = 40.0 - 3.0, 80.0
        cams[key] = cm
    if pocket:  # from above the street, the way the website's camera comes
        eye = polar(c, 255, 32.0)
        cam("aerial", (eye[0], eye[1], 22.0), (c[0] - 1.0, c[1] + 1.5, 0.0), 30)
        g = site.h1(-1.3, -17.5)
        cam("approach", (-1.3, -17.5, g + 1.65), (c[0], c[1], 2.4), 30)  # the website's threshold view
    else:
        eye = polar(c, 225, 24.0)
        cam("aerial", (eye[0], eye[1], 20.0), (c[0] + 1.0, c[1] + 1.0, 0.0), 26)
        k = int(np.argmin(np.abs(r_c - 19.0)))
        e, _ = on("centre", float(cp["s"][k]))
        cam("approach", e, (c[0], c[1], 2.2), 30)
    # the parting: on the stem, looking up the channels as they part round the first island
    tip = np.array(next(j["tip"] for j in site.joins if j["channel"] == "west" and j["at"] == "start"))
    e, _ = on("centre", site._s_near("centre", tip) - 7.0, up=1.65)
    cam("parting", e, (tip[0] + 0.4, tip[1] + 4.0, -0.1), 30)
    # the west channel at its widest: looking back over the bog and the hide to the Bower
    wp = site.paths["west"]
    k = int(np.argmax(np.hypot(*(wp["points"] - c).T) * (wp["points"][:, 0] < c[0] - 8)))
    e, _ = on("west", float(wp["s"][k]) + 2.0, up=1.7)
    cam("west_wide", e, (c[0] - 7.5, c[1] - 5.0, 0.2), 28)
    # the confluence: from the stream as it gathers, to the serpentine on its bank
    sp = site.seat_specs["serpentine"]
    smid = sp["line"][len(sp["line"]) // 2]
    e, _ = on("north", site._s_near("north", site.K) - 3.5, up=1.6, side=0.3)
    cam("confluence", e, (smid[0], smid[1], site.K_level + 0.6), 26)
    # the deck's bench, seen from out over the pool
    wv = site.seat_specs["deck_wave"]
    j = len(wv["line"]) // 2
    mid = wv["line"][j]
    nin = -wv["across"][j]
    alo = wv["line"][min(j + 10, len(wv["line"]) - 1)] - wv["line"][max(j - 10, 0)]
    alo /= np.linalg.norm(alo)
    eye = mid + nin * 6.0 - alo * 2.2
    z0 = float(wv["base_z"][j])
    cam("deck_bench", (eye[0], eye[1], z0 + 1.4), (mid[0] + alo[0] * 0.6, mid[1] + alo[1] * 0.6, z0 + 0.45), 24)
    tg = tb["tongue"]
    p, nn, hi, ho, z = site.deck_frame(min(site.s_swell + 4.6, site.walk_s[-1] - 0.5))
    eye = p + nn * (hi - 0.3)
    mid_t = site.deck_frame(site.s_swell)[0] + site.deck_frame(site.s_swell)[1] * (site.deck_frame(site.s_swell)[2] + 1.1)
    cam("tongue", (eye[0], eye[1], z + 1.5), (mid_t[0], mid_t[1], tg["level"] - 0.15), 26)
    # the eddy: from the east channel upstream of the peel, into the pocket
    ed = site.seat_specs["eddy"]
    pocket = site.places["eddy"]["outline"].mean(0)
    mouth = site.places["eddy"]["outline"][len(ed["line"][::5]) + 5]
    eye = mouth + (mouth - pocket) * 0.9
    cam("eddy", (eye[0], eye[1], site.eddy_level + 1.7), (pocket[0] + (pocket - mouth)[0] * 0.5, pocket[1] + (pocket - mouth)[1] * 0.5, site.eddy_level + 0.3), 24)
    # the hide: from the boardwalk as it comes south to it
    hd = site.hide
    e, _ = on("west", hd["s"] - 7.0, up=1.6)
    cen = hd["outline"].mean(0)
    cam("hide_form", e, (cen[0], cen[1], hd["level"] + 0.9), 26)
    # the serpentine, from its west lobe's open side, looking along the S
    lob = site.places["confluence"]["outline"].mean(0)
    eye = lob - (smid - lob) * 0.6
    cam("serpentine", (eye[0], eye[1], site.K_level + 1.55), (smid[0], smid[1], site.K_level + 0.4), 24)
    # close: a ramp rising out of the gravel (the serpentine's west end), and a foot of the eddy's back
    a0 = sp["line"][int(len(sp["line"]) * 0.12)]
    t0 = sp["line"][int(len(sp["line"]) * 0.15)] - sp["line"][int(len(sp["line"]) * 0.09)]
    t0 /= np.linalg.norm(t0)
    side = -sp["across"][int(len(sp["line"]) * 0.12)]
    eye = a0 + side * 2.6 - t0 * 0.6
    cam("seat_ramp", (eye[0], eye[1], site.K_level + 0.75), (a0[0], a0[1], site.K_level + 0.2), 30)
    eb = tb["eddy_back"]["shell"][0]
    ft = eb["feet"][1]
    ii = int(np.argmin(np.hypot(*(ed["line"] - ft).T)))
    outw = ed["across"][ii] * timber.seat_back_side(ed, ii)
    eye = ft - outw * 2.3 + np.array([-outw[1], outw[0]]) * 0.8  # from inside the pocket, in front of the seat
    cam("back_foot", (eye[0], eye[1], site.eddy_level + 0.75), (ft[0], ft[1], site.eddy_level + 0.35), 30)
    ep = site.paths["east"]
    k = int(np.argmin(np.abs(ep["s"] - (ed["peel"][0] - 14.0))))
    eye = ep["points"][k]
    cam("in_the_planting", (eye[0], eye[1], ep["level"][k] + 1.5), (c[0] + 1.5, c[1] + 0.5, 1.6), 28)
    if site.boundary is not None:  # the website's opening frame (on the deck, over the pool) and its threshold view north
        import cast as CAST
        st = CAST.camera_walk(site)[0]
        zd = site.deck_frame(site.s_swell)[4]
        tip = site.timber["tongue"]["tip"]
        cam("opening", (st[0], st[1], zd + 1.55), (tip[0] - 1.5, tip[1], zd + 0.2), 24)
        te = np.asarray(site.S.get("threshold_eye", st), float)
        cam("threshold", (te[0], te[1], site.h1(*te) + 1.6), (c[0], c[1], 1.8), 28)
        for name, g in (getattr(site, "gates", None) or {}).items():  # each gate from the pavement outside, at eye level, looking in
            gc, go = np.asarray(g["centre"], float), np.asarray(g["out"], float)
            eye = gc + go * 4.5
            lev = site.gate_level(name)
            tgt = gc - go * 8.0
            cam(f"gate_{name}", (eye[0], eye[1], lev + 1.6), (tgt[0], tgt[1], lev + 0.9), 26)
        es = tb.get("edge_seat_promenade")
        if es is not None:  # the promenade's edge seat and its sitters, from the promenade a little to one side
            sp = es["spec"]
            j = len(sp["line"]) // 2
            mid, acr = np.asarray(sp["line"][j]), np.asarray(sp["across"][j])
            alo = np.asarray(sp["line"][min(j + 8, len(sp["line"]) - 1)]) - np.asarray(sp["line"][max(j - 8, 0)])
            alo /= np.linalg.norm(alo)
            ppl = [np.asarray(r["xy"], float) for r in CAST.cast(site) if r.get("seat") == "edge_seat_promenade"]
            aim = np.mean(ppl, axis=0) if ppl else mid
            eye = aim - acr * 2.4 + alo * 4.6  # along the promenade, the sitters in three-quarter profile, the garden behind them
            z0 = float(sp["base_z"][j])
            cam("edge_seat", (eye[0], eye[1], z0 + 1.5), (aim[0] + acr[0] * 0.6, aim[1] + acr[1] * 0.6, z0 + 0.55), 30)
        if getattr(site, "gates", None):
            gm = site.gates["main"]
            e = np.asarray(gm["centre"], float) + np.asarray(gm["out"], float) * 1.0
            cam("approach", (e[0], e[1], site.gate_level("main") + 1.65), (c[0], c[1], 2.4), 30)
    if site.boundary is not None:  # in a pocket: at eye level on the west channel, looking along it between its planting
        s0 = float(wp["s"][-1]) * 0.3
        e, d = on("west", s0, up=1.6)
        a, _ = on("west", s0 + 9.0, up=0.9)
        cam("in_the_planting", e, a, 26)
    # one close view of each seated figure, from in front and a little to one side, low enough to see the back behind
    for k, sit in enumerate(SITTERS):
        o = bpy.data.objects.get(sit["name"])
        if o is None:
            continue
        sp = site.seat_specs[sit["seat"]]
        i = sit["sample"]
        q, fwd = timber.seat_point(tb[sit["seat"]], i, SIT_U)
        side = np.array([-fwd[1], fwd[0]])
        floor = float(sp["base_z"][i])
        eye = q[:2] + fwd * 1.7 + side * 1.1
        cam(f"sit_{k}", (eye[0], eye[1], floor + 1.05), (q[0] - fwd[0] * 0.1, q[1] - fwd[1] * 0.1, floor + 0.55), 30)
    for cm in cams.values():
        cm["hollow_kind"] = "camera"
    return cams


def build(detail="draft", export=True):
    t0 = time.time()
    build_bower(detail)
    site = land.Site(land.load_design(DESIGN))
    planting = garden.plan(site)
    senses = garden.senses(site, planting)
    print(f"site and planting plan: {time.time() - t0:.1f} s")
    root = collection("HOL_hollow")
    cols = {k: collection(f"HOL_{k}", root) for k in ("land", "water", "seep", "deck", "paths", "planting", "people", "senses")}
    gravel_image(site)
    m = materials()
    terrain(site, cols["land"], m["ground"])
    if site.boundary is not None:
        pocket_edge(site, cols["land"])
    waters(site, cols["water"], m)
    print(f"land and water: {time.time() - t0:.1f} s")
    rng = np.random.default_rng(7)
    keep = Keep()
    seep(site, cols["seep"], m, keep)
    lip_stone(site, cols["seep"], keep)
    report = {"timber_elements": made_things(site, cols["deck"], m)}
    report["paths_m"] = {k: round(float(p["s"][-1]), 1) for k, p in site.paths.items()}
    report["stepping_stones"] = stepping_stones(site, cols["seep"], keep)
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
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / "planting.json").write_text(compact_json(planting), encoding="utf-8")
        (OUT / "senses.json").write_text(json.dumps(senses, indent=1), encoding="utf-8")
        report["grid"] = write_layout(site, OUT / "layout.json", planting)
        if site.boundary is None:
            report["glb_objects"] = export_glb(OUT / "hollow.glb")
            report["glb"] = read_glb(OUT / "hollow.glb")
        else:  # for the website: the garden's timber and stones, lean, and a small summary of the layout
            import web
            report["garden_timber_glb"] = web.write_timber_glb(site, OUT / "garden-timber.glb", RECORD["stones"])
            report.update(export_people(OUT))
            report["garden_json"] = web.write_garden_json(site, OUT / "garden.json", planting, RECORD["stones"], people=PEOPLE.get("records"))
        print(f"data written: {time.time() - t0:.1f} s")
    report["planting_check"] = garden.check(planting)
    return site, cams, report


def export_people(out):
    """garden-people.glb (the still figures, the walkers left out: the web walks them), garden-walkers.glb, and the
    licence notice beside them."""
    import people as P
    rep = {}
    objs = PEOPLE.get("objects") or {}
    still = [o for o in objs.values() if o.get("web") != "walker"]
    if still:
        rep["garden_people_glb"] = P.export_people(out / "garden-people.glb", still)
    if PEOPLE.get("walkers"):
        rep["garden_walkers_glb"] = P.export_walkers(out / "garden-walkers.glb", PEOPLE["walkers"])
    lic = ROCKETBOX / "LICENSE.md"
    if lic.exists():
        (out / "garden-people.LICENSE.txt").write_text(PEOPLE_NOTICE + lic.read_text(encoding="utf-8"), encoding="utf-8")
    return rep


PEOPLE_NOTICE = ("garden-people.glb and garden-walkers.glb contain figures derived from the Microsoft Rocketbox avatar library\n"
                 "(https://github.com/microsoft/Microsoft-Rocketbox): its avatars, posed from or animated with its motion-captured\n"
                 "takes, decimated, and with their colour textures reduced. They are distributed under the library's licence,\n"
                 "reproduced in full below, as that licence requires.\n"
                 "\n"
                 "Gonzalez-Franco M. et al., 'The Rocketbox library and the utility of freely available rigged avatars',\n"
                 "Frontiers in Virtual Reality (2020), doi:10.3389/frvir.2020.561558\n"
                 "\n"
                 "----------------------------------------------------------------------------------------------------\n"
                 "\n"
                 "\n")


VIEWS = SCRATCH_VIEWS


def plan_mode(key):
    """For the plans: the specimen trees left out and the stand-in planting drawn see-through (garden_plan), or all
    the planting left out (plan_bare), so that paths, timber, water and seats read; every other view as built."""
    for o in bpy.data.objects:
        if o.name.startswith("HOL_plan_line_"):
            o.hide_render = key not in ("garden_plan", "plan_bare")
    planting = bpy.data.collections.get("HOL_planting")
    if planting is None:
        return
    mat = bpy.data.materials.get("HOL_plant_standin")
    bsdf = mat.node_tree.nodes.get("Principled BSDF") if mat else None
    for o in planting.all_objects:
        k = o.get("hollow_kind", "")
        o.hide_render = (key == "plan_bare") or (key == "garden_plan" and k in ("tree", "shrub"))
    if bsdf is not None:
        bsdf.inputs["Alpha"].default_value = 0.45 if key == "garden_plan" else 1.0
        if hasattr(mat, "surface_render_method"):
            mat.surface_render_method = "DITHERED"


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
        plan_mode(key)
        if key in ("garden_plan", "plan_bare"):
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
    if not only or "sitters" in only:
        written += render_sitters(cams, folder)
    return written


def render_sitters(cams, folder, size=(640, 480)):
    """A close view of every seated figure, tiled three across into sitters.jpg."""
    scene = bpy.context.scene
    keys = sorted(k for k in cams if k.startswith("sit_"))
    if not keys:
        return []
    plan_mode("sitters")
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.image_settings.file_format, scene.render.image_settings.color_mode = "JPEG", "RGB"
    parts = Path(folder) / "sitters_parts"
    parts.mkdir(parents=True, exist_ok=True)
    tiles = []
    for key in keys:
        scene.camera = cams[key]
        scene.render.filepath = str(parts / f"{key}.jpg")
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(scene.render.filepath)
        px = np.array(im.pixels[:], np.float32).reshape(size[1], size[0], 4)
        tiles.append(px)
        bpy.data.images.remove(im)
    cols = 3
    rows = (len(tiles) + cols - 1) // cols
    sheet = np.ones((rows * size[1], cols * size[0], 4), np.float32)
    for j, px in enumerate(tiles):
        r, c_ = rows - 1 - j // cols, j % cols  # pixel rows run from the bottom
        sheet[r * size[1]:(r + 1) * size[1], c_ * size[0]:(c_ + 1) * size[0]] = px
    out = bpy.data.images.new("HOL_sitters", cols * size[0], rows * size[1])
    out.pixels.foreach_set(sheet.ravel())
    out.filepath_raw = str(Path(folder) / "sitters.jpg")
    out.file_format = "JPEG"
    out.save()
    print(f"rendered {len(tiles)} sitters")
    return [out.filepath_raw]


def set_paths(args):
    """--design and --out (relative to bower-blender, or absolute)."""
    global DESIGN, OUT
    d = next((a.split("=", 1)[1] for a in args if a.startswith("--design=")), None)
    o = next((a.split("=", 1)[1] for a in args if a.startswith("--out=")), None)
    if d:
        DESIGN = Path(d) if Path(d).is_absolute() else (REPO / d).resolve()
    if o:
        OUT = Path(o) if Path(o).is_absolute() else (REPO / o).resolve()


def people_only(args):
    """--people-only: the site, its land, water, stones and timber and the city round it, the people on it, the audit
    of where they stand and walk, their files (and their records in garden.json and layout.json) and a contact sheet;
    no Bower, plants or other files."""
    t0 = time.time()
    for o in list(bpy.data.objects):  # the factory scene's cube, camera and light (build_bower clears them in a full run)
        bpy.data.objects.remove(o)
    site = land.Site(land.load_design(DESIGN))
    root = collection("HOL_hollow")
    cols = {k: collection(f"HOL_{k}", root) for k in ("land", "water", "seep", "deck", "people")}
    gravel_image(site)
    m = materials()
    terrain(site, cols["land"], m["ground"])
    if site.boundary is not None:
        pocket_edge(site, cols["land"])
    waters(site, cols["water"], m)
    rng = np.random.default_rng(7)
    keep = Keep()
    seep(site, cols["seep"], m, keep)
    lip_stone(site, cols["seep"], keep)
    made_things(site, cols["deck"], m)
    stepping_stones(site, cols["seep"], keep)
    stones_and_wood(site, cols["seep"], m, keep, rng)
    F.light_the_scene(bpy.context.scene)
    print(f"ground and timber: {time.time() - t0:.1f} s")
    report = {"people": people(site, cols["people"])}
    print(f"people made: {time.time() - t0:.1f} s")
    import people as P
    trees = []
    if site.boundary is not None:
        planting = garden.plan(site)
        trees = [("tree trunk", t["position_m"][0], t["position_m"][1], 0.25) for t in planting["zones"]["north"]["specimens"]["trees"]]
    recs = PEOPLE.get("records") or []
    P._hidden_people(True)
    for q in ((-6.42, -8.28), (-7.27, -7.56), (-6.74, -8.65)):  # where the last audit read a foot 13 to 30 cm below the boards
        prof = [(round(dx, 2), P.ray1(site, q[0] + dx, q[1], 1.0)[0][:5], round(P.ray1(site, q[0] + dx, q[1], 1.0)[1] or -9, 3)) for dx in np.arange(-0.06, 0.061, 0.01)]
        print(f"BOARDS at {q}: {prof}")
    P._hidden_people(False)
    rows, nfail = P.audit(site, recs, {r["name"] for r in recs}, extra_obstacles=trees)
    report["audit"] = {"people": len(rows), "failing": nfail}
    au = next((a.split("=", 1)[1] for a in args if a.startswith("--audit=")), None)
    if au:
        Path(au).write_text(json.dumps(rows, indent=1, default=str), encoding="utf-8")
    if "--drop-failing" in args and nfail:
        # whoever the audit still fails leaves the cast: a smaller cast all on real ground rather than a full one not
        gone = {rw["name"] for rw in rows if rw["fails"]}
        report["dropped"] = {rw["name"]: rw["fails"] for rw in rows if rw["fails"]}
        print(f"DROPPED from the cast: {sorted(gone)}")
        for lst in (recs, RECORD["people"]):
            lst[:] = [r for r in lst if r["name"] not in gone]
            for r in lst:
                for key in ("with", "watches"):
                    v = r.get(key)
                    if isinstance(v, list):
                        r[key] = [n for n in v if n not in gone] or None
                    elif isinstance(v, str) and v in gone:
                        r[key] = None
        objs = PEOPLE.get("objects") or {}
        for nm in list(objs):
            if nm in gone:
                objs.pop(nm)
        PEOPLE["walkers"] = [(arm, body) for arm, body in PEOPLE.get("walkers", [])
                             if not any(arm.name.startswith(g) for g in gone)]
    if "--no-export" not in args:
        OUT.mkdir(parents=True, exist_ok=True)
        report.update(export_people(OUT))
        gj = OUT / "garden.json"
        if gj.exists():  # the rest of garden.json as the last full run wrote it; only its people are replaced
            data = json.loads(gj.read_text(encoding="utf-8"))
            if "--timber" in args:  # garden-timber.glb again (the setts' faces wound up), only if the stones are the full run's
                if [(st["kind"], st["position_m"]) for st in data.get("stones", [])] == [(st["kind"], list(st["position_m"])) for st in RECORD["stones"]]:
                    import web
                    report["garden_timber_glb"] = web.write_timber_glb(site, OUT / "garden-timber.glb", RECORD["stones"])
                else:
                    print("TIMBER NOT REWRITTEN: the stones differ from the full run's")
            data["people"] = recs
            data.setdefault("files", {}).update({"people": "garden-people.glb (still figures, one named mesh each, origin at its position_m)",
                                                 "walkers": f"garden-walkers.glb ({len(PEOPLE.get('walkers', []))} skinned walkers, each looping its walk in place at the origin, facing plan +x; "
                                                            "each walker's record carries its closed route)",
                                                 "people_licence": "garden-people.LICENSE.txt"})
            gj.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
        lj = OUT / "layout.json"
        if lj.exists():  # likewise layout.json: only its people
            data = json.loads(lj.read_text(encoding="utf-8"))
            data["people"] = RECORD["people"]
            lj.write_text(compact_json(data), encoding="utf-8")
    sheet = next((a.split("=", 1)[1] for a in args if a.startswith("--sheet=")), None)
    if sheet:
        report["sheet"] = len(P.contact_sheet(sheet, PEOPLE.get("objects") or {}, recs))
    print(json.dumps({"seconds": round(time.time() - t0, 1), "report": report}, default=str))
    if nfail:
        print(f"PEOPLE AUDIT NOT CLEAN: {nfail} of {len(rows)} fail")


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    set_paths(args)
    if "--people-only" in args:
        return people_only(args)
    t0 = time.time()
    site, cams, report = build("full" if "--full" in args else "draft", export="--no-export" not in args)
    print(f"built in {time.time() - t0:.1f} s")
    for b in getattr(site, "board_ends", []):
        print(f"BOARD END {b['path']} {b['end']} at {b['at']}: step {b['step_before_m'] * 100:+.1f} cm before, {b['step_after_m'] * 100:+.1f} cm after, ramp {b['ramp_m']} m")
    if getattr(site, "timber_list", None):  # the site checks on the web's grid against the timber as drawn
        checks = timber.ground_checks(site, site.timber_list)
        for line, ok in checks:
            print(f"SITE CHECK {line}")
        import web
        checks += web.setts_top_check(site)  # the setts' top as written to garden-timber.glb, sampled inside
        for line, ok in checks[-len(site.edging["mouths"]):] if getattr(site, "edging", None) else []:
            print(f"SITE CHECK {'ok  ' if ok else 'FAIL'} {line}")
        report["site_check_failures"] = sum(1 for _, ok in checks if not ok)
    au = next((a.split("=", 1)[1] for a in args if a.startswith("--audit=")), None)
    if au and PEOPLE.get("records"):  # the audit reports on the people; it removes nobody
        import people as P
        recs = PEOPLE["records"]
        trees = []
        if site.boundary is not None:
            trees = [("tree trunk", t["position_m"][0], t["position_m"][1], 0.25) for t in garden.plan(site)["zones"]["north"]["specimens"]["trees"]]
        rows, nfail = P.audit(site, recs, {r["name"] for r in recs}, extra_obstacles=trees)
        Path(au).write_text(json.dumps(rows, indent=1, default=str), encoding="utf-8")
        report["audit"] = {"people": len(rows), "failing": nfail, "trip_steps": P.TRIP_STEPS}
    sheet = next((a.split("=", 1)[1] for a in args if a.startswith("--sheet=")), None)
    if sheet and PEOPLE.get("objects"):
        import people as P
        report["sheet"] = len(P.contact_sheet(sheet, PEOPLE["objects"], PEOPLE["records"]))
    if "--no-export" not in args and (OUT / "garden-walkers.glb").exists():
        import people as P
        report["walkers_read_back"] = P.read_walk_clips(OUT / "garden-walkers.glb")
        for k, v in report["walkers_read_back"].items():
            print(f"WALK CLIP {k}: {v}")
    for g in getattr(site, "gate_setts", []):
        print(f"GATE SETTS {g}")
    fx = next((a.split("=", 1)[1] for a in args if a.startswith("--fix-views=")), None)
    if fx:  # close looks from above: the west boardwalks' junction, the west gate boardwalk's west end; and the north gate's outer edge from the promenade
        from mathutils import Vector as V3
        Path(fx).mkdir(parents=True, exist_ok=True)
        sc = bpy.context.scene
        gn = site.gates["north"]
        c = np.asarray(gn["centre"], float)
        lev = site.gate_level("north")
        ends = [b for b in site.board_ends if b["path"] == "west_gate"]
        bw_ = min(ends, key=lambda b: b["at"][0])  # the western end
        p, d, nl, hw, lv = site.path_frame("west_gate", bw_["s"])
        o = np.asarray(gn["out"], float)
        jz = site.h1(-5.4, -9.9)
        views = {"junction_from_above": ((-5.2, -12.4, jz + 3.2), (-5.4, -9.9, jz)),
                 "west_gate_boardwalk_west_end_from_above": ((p[0] - d[0] * 2.2 + nl[0] * 0.9, p[1] - d[1] * 2.2 + nl[1] * 0.9, lv + 3.0), (p[0], p[1], lv)),
                 "north_gate_from_above": ((-2.4, 14.6, 2.6), (-2.5, 18.0, lev)),
                 "north_junction_from_above": ((-2.0, 11.5, site.h1(-2.0, 11.5) + 3.5), (-2.0, 15.2, site.h1(-2.0, 15.2))),
                 "north_path_walker_eye": ((-1.2, 12.0, site.h1(-1.2, 12.0) + 1.6), (-2.3, 16.5, site.h1(-2.3, 16.5))),
                 "north_gate_outer_edge_from_promenade": ((c[0] + o[0] * 2.6, c[1] + o[1] * 2.6, 0.25), (c[0] + o[0] * 0.4, c[1] + o[1] * 0.4, 0.02))}
        for key, (eye, at) in views.items():
            cd = bpy.data.cameras.new(f"fix_{key}")
            cd.lens = 30
            cam = bpy.data.objects.new(f"fix_{key}", cd)
            sc.collection.objects.link(cam)
            cam.location = V3(eye)
            cam.rotation_euler = (V3(at) - V3(eye)).to_track_quat("-Z", "Y").to_euler()
            sc.camera = cam
            sc.render.resolution_x, sc.render.resolution_y = 1280, 800
            sc.render.image_settings.file_format = "JPEG"
            sc.render.filepath = str(Path(fx) / f"{key}.jpg")
            bpy.ops.render.render(write_still=True)
        # the north gate again with the setts in a loud colour, so no pavement can hide among them
        ms = bpy.data.materials.get("HOL_setts")
        bsdf = ms.node_tree.nodes.get("Principled BSDF") if ms and ms.use_nodes else None
        if bsdf is not None:
            bsdf.inputs["Base Color"].default_value = (0.9, 0.08, 0.02, 1.0)
            for ln in list(bsdf.inputs["Base Color"].links):
                ms.node_tree.links.remove(ln)
            cam = bpy.data.objects["fix_north_gate_from_above"]
            sc.camera = cam
            sc.render.filepath = str(Path(fx) / "north_gate_from_above_setts_red.jpg")
            bpy.ops.render.render(write_still=True)
    folder = next((a.split("=", 1)[1] for a in args if a.startswith("--render=")), None)
    only = next((a.split("=", 1)[1].split(",") for a in args if a.startswith("--views=")), None)
    if folder:
        if only is None and site.boundary is not None:
            only = POCKET_VIEWS
        render_all(cams, folder if Path(folder).is_absolute() else REPO / folder, only=only)
    if not bpy.app.background:
        bpy.app.timers.register(_set_viewport, first_interval=0.5)
    placed = sum(1 for o in bpy.data.objects if o.name.startswith("HOL_"))
    print(json.dumps({"seconds": round(time.time() - t0, 1), "counts": COUNTS, "hol_objects": placed, "report": report}, default=str))


if bpy is not None and __name__ == "__main__":
    main()
elif __name__ == "__main__":  # outside Blender: plan the garden and check it
    set_paths(sys.argv[1:])
    site = land.Site(land.load_design(DESIGN))
    planting = garden.plan(site)
    print(garden.check(planting))
