"""Warp a frozen snapshot in Blender for collage: the building bent, twisted, melted or blown apart.

    blender -b -P warp.py -- <snapshot> <warp> [--seed 3] [--amount 1.0]

Reads ../releases/<snapshot>/bower.glb (never writes there) and writes warped/<snapshot>.<warp>.glb.
Each member stays its own object with its own name, so still.html can still find every member's
foot and top for the cut-outs to hold on to. A collage picture, not a design: nothing here is a
proposal for the building.

Warps:
  twist   the whole lattice wrung about its vertical axis, more at the crown
  bend    the six bays curled over sideways like a page lifting
  melt    members sag and drip toward the ground, more the higher they sit
  burst   members pushed outward from the centre and turned, as if cut loose
  spire   pulled up tall and pinched at the top
  wave    a ripple run through the lattice
  fold    one half swung up about a hinge through the middle
"""
import math, random, sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector, noise

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
SNAP, WARP = argv[0], argv[1]
SEED = int(argv[argv.index("--seed") + 1]) if "--seed" in argv else 3
AMT = float(argv[argv.index("--amount") + 1]) if "--amount" in argv else 1.0
HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "releases" / SNAP / "bower.glb"
OUT = HERE / "warped" / f"{SNAP}.{WARP}.glb"
rng = random.Random(SEED)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(SRC))
members = [o for o in bpy.context.scene.objects if o.type == "MESH"]

# make every member single-user and bake its transform, so all warps work in world space (Z up)
for o in members:
    o.data = o.data.copy()
    o.data.transform(o.matrix_world)
    o.matrix_world = Matrix.Identity(4)

allv = [v.co for o in members for v in o.data.vertices]
lo = Vector((min(v.x for v in allv), min(v.y for v in allv), min(v.z for v in allv)))
hi = Vector((max(v.x for v in allv), max(v.y for v in allv), max(v.z for v in allv)))
ctr = (lo + hi) / 2
H = hi.z - lo.z
R = max(hi.x - lo.x, hi.y - lo.y) / 2


def densify(o, cuts):
    """Split long edges so a bend reads as a curve, not a kink."""
    bm = bmesh.new(); bm.from_mesh(o.data)
    long = [e for e in bm.edges if e.calc_length() > 0.25]
    if long:
        bmesh.ops.subdivide_edges(bm, edges=long, cuts=cuts, use_grid_fill=True)
    bm.to_mesh(o.data); bm.free()


def each_vertex(fn):
    for o in members:
        for v in o.data.vertices:
            v.co = fn(v.co.copy(), o)
        o.data.update()


def twist(p, o):
    t = (p.z - lo.z) / H
    a = AMT * math.radians(150) * t ** 1.6
    d = p - ctr
    return Vector((ctr.x + d.x * math.cos(a) - d.y * math.sin(a), ctr.y + d.x * math.sin(a) + d.y * math.cos(a), p.z))


def bend(p, o):
    # curl about a horizontal axis along Y: a point's x becomes an angle round a circle
    k = AMT * math.radians(120) / (hi.x - lo.x)
    rad = 1 / k
    th = (p.x - lo.x) * k
    z = p.z - lo.z
    return Vector((lo.x + (rad - z) * math.sin(th), p.y, lo.z + rad - (rad - z) * math.cos(th)))


def melt(p, o):
    t = (p.z - lo.z) / H
    n = noise.noise(Vector((p.x * 0.7, p.y * 0.7, SEED)))
    drop = AMT * H * 0.55 * t ** 2 * (0.6 + 0.8 * (n * 0.5 + 0.5))
    z = max(lo.z, p.z - drop)
    spread = 1 + AMT * 0.35 * (1 - (z - lo.z) / H) * t
    return Vector((ctr.x + (p.x - ctr.x) * spread, ctr.y + (p.y - ctr.y) * spread, z))


def spire(p, o):
    t = (p.z - lo.z) / H
    pinch = 1 - AMT * 0.75 * t ** 1.4
    return Vector((ctr.x + (p.x - ctr.x) * pinch, ctr.y + (p.y - ctr.y) * pinch, lo.z + (p.z - lo.z) * (1 + AMT * 0.9)))


def wave(p, o):
    a = AMT * 0.55
    return Vector((p.x + a * math.sin(p.z * 1.4 + p.y * 0.6), p.y + a * math.cos(p.z * 1.1 + p.x * 0.5), p.z + a * 0.6 * math.sin(p.x * 0.9)))


def fold(p, o):
    if p.x <= ctr.x:
        return p
    a = AMT * math.radians(70)
    d = p.x - ctr.x
    return Vector((ctr.x + d * math.cos(a), p.y, p.z + d * math.sin(a)))


def burst():
    for o in members:
        vs = [v.co for v in o.data.vertices]
        c = sum(vs, Vector()) / len(vs)
        out = (c - ctr); out.z = 0
        out = out.normalized() if out.length > 1e-6 else Vector((1, 0, 0))
        t = (c.z - lo.z) / H
        move = out * AMT * (0.6 + 1.8 * rng.random()) + Vector((0, 0, AMT * (0.3 + 1.6 * t) * rng.random()))
        rot = Euler((rng.uniform(-1, 1) * 0.5 * AMT, rng.uniform(-1, 1) * 0.5 * AMT, rng.uniform(-1, 1) * 0.4 * AMT)).to_matrix().to_4x4()
        m = Matrix.Translation(c + move) @ rot @ Matrix.Translation(-c)
        o.data.transform(m)
        o.data.update()


if WARP == "burst":
    burst()
else:
    fn = {"twist": twist, "bend": bend, "melt": melt, "spire": spire, "wave": wave, "fold": fold}[WARP]
    for o in members:
        densify(o, 3)
    each_vertex(fn)

# sit the result back on the ground
zmin = min((v.co.z for o in members for v in o.data.vertices))
for o in members:
    o.data.transform(Matrix.Translation((0, 0, lo.z - zmin)))
    o.data.update()

OUT.parent.mkdir(exist_ok=True)
bpy.ops.export_scene.gltf(filepath=str(OUT), export_format="GLB", export_extras=True, export_apply=True)
print(f"WARPED {WARP} {len(members)} members -> {OUT}")
