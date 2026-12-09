"""The hollow's garden for the website, lean: its timber and stones as one small glb, and a summary of the layout.

Pure numpy, no Blender: hollow.py calls it after a run on a pocket setting (land.SETTINGS["six"]), and it can be run on
its own (the stones are then those land.py sets out, without the seep's rocks):

    python web.py --design=../../../releases/six-bay-radial-v3/design.json --out=web/six-bay-radial-v3

garden-timber.glb   every timber piece (deck, tongue, upstand, the deck's bench, boardwalk, the hide's leaf, hood and
                    feet, every seat ribbon, kick and back, the edging) and the stones and logs. glTF axes (y up), metres,
                    origin at the design's origin: three (x, y, z) = plan (x, z, -y). Four materials, one mesh each:
                    garden_timber, garden_timber_dark (the kicks), garden_stone, garden_log. A strake's UVs run along it in
                    metres (u = distance along the piece) and across it 0 to 1 (v), so that a grain follows each curve;
                    its normals are smooth along it and hard across its arrises. Strakes are resampled where they run
                    straight, so the file stays small.
garden.json         the layout without the strake curves: boundary, paths with width profiles, places, waters, trees,
                    seats, stones, and eye-level viewpoints up the centre channel to the deck.
"""
import json
import math
import struct
from pathlib import Path

import numpy as np

import land
import timber

UP = np.array([0.0, 0.0, 1.0])
MATERIALS = {  # name: base colour (linear), roughness
    "garden_timber": ((0.50, 0.36, 0.22), 0.75),
    "garden_timber_dark": ((0.11, 0.08, 0.05), 0.9),
    "garden_stone": ((0.30, 0.29, 0.26), 0.9),
    "garden_log": ((0.22, 0.17, 0.12), 0.95),
}
KEEP_DEG = 3.5  # a strake keeps a sample where its tangent, face or width direction has turned this far since the last
KEEP_WIDTH = 0.004  # or its width (or a cut edge) has changed this much
KEEP_RUN = 2.0  # and at least every this many metres


def _unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


class Mesh:
    """Positions, normals, uvs and triangles for one material, in plan coordinates (z up) until written."""

    def __init__(self):
        self.P, self.N, self.UV, self.I = [], [], [], []
        self.n = 0

    def add(self, P, N, UV, tris):
        P, N, UV, tris = (np.asarray(a) for a in (P, N, UV, tris))
        self.P.append(P.astype(np.float32))
        self.N.append(_unit(N).astype(np.float32))
        self.UV.append(UV.astype(np.float32))
        self.I.append((tris + self.n).astype(np.uint32))
        self.n += len(P)

    def strip(self, A, B, NA, NB, uA, uB, vA, vB, want):
        """A strip of quads between two polylines A and B (same count), each quad two triangles facing `want` (per
        sample normals NA, NB are written as they are)."""
        L = len(A)
        P = np.vstack([A, B])
        N = np.vstack([NA, NB])
        UV = np.vstack([np.column_stack([uA, vA]), np.column_stack([uB, vB])])
        i = np.arange(L - 1)
        t1 = np.stack([i, i + 1, L + i + 1], -1)
        t2 = np.stack([i, L + i + 1, L + i], -1)
        tris = np.vstack([t1, t2])
        # wind them to face `want`
        e1, e2 = P[tris[:, 1]] - P[tris[:, 0]], P[tris[:, 2]] - P[tris[:, 0]]
        face = np.cross(e1, e2)
        w = np.vstack([want[:-1], want[:-1]])
        flip = np.einsum("ij,ij->i", face, w) < 0
        tris[flip] = tris[flip][:, ::-1]
        self.add(P, N, UV, tris)

    def tris_count(self):
        return int(sum(len(t) for t in self.I))


def _keep(st):
    """The samples of a strake worth keeping: where it bends, twists or changes width, and at its ends."""
    P, W, N = st["P"], st["W"], st["N"]
    ea = st.get("edge_a", st["width"] / 2)
    eb = st.get("edge_b", -st["width"] / 2)
    T = _unit(np.gradient(P, axis=0)) if len(P) > 1 else np.tile([1.0, 0, 0], (len(P), 1))
    cum = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    cos_lim = math.cos(math.radians(KEEP_DEG))
    keep, k = [0], 0
    for i in range(1, len(P) - 1):
        if (np.dot(T[i], T[k]) < cos_lim or np.dot(W[i], W[k]) < cos_lim or np.dot(N[i], N[k]) < cos_lim
                or abs(ea[i] - ea[k]) > KEEP_WIDTH or abs(eb[i] - eb[k]) > KEEP_WIDTH or cum[i] - cum[k] > KEEP_RUN):
            # keep the one before, so the turn is not cut across
            if i - 1 > k:
                keep.append(i - 1)
            keep.append(i)
            k = i
    keep.append(len(P) - 1)
    return np.unique(keep)


def strake(mesh, st, thick=timber.STRAKE_T, underside=True):
    """A strake as four long faces (top, the two sides, the underside unless it lies on bearers out of sight) and two end caps."""
    if len(st["P"]) < 2:
        return
    j = _keep(st)
    P, W, N = st["P"][j], _unit(st["W"][j]), _unit(st["N"][j])
    thick = st.get("thick", thick)
    w = st["width"][j]
    ea = st.get("edge_a", st["width"] / 2)[j]
    eb = st.get("edge_b", -st["width"] / 2)[j]
    u = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(st["P"], axis=0), axis=1))])[j]  # along the uncut piece
    a, b = P + W * ea[:, None], P + W * eb[:, None]
    a2, b2 = a - N * thick, b - N * thick
    sa = _unit(a - b)  # toward side a
    one, zero = np.ones(len(P)), np.zeros(len(P))
    mesh.strip(a, b, N, N, u, u, zero, one, N)  # top
    if underside:
        mesh.strip(b2, a2, -N, -N, u, u, zero, one, -N)  # underside
    mesh.strip(a2, a, sa, sa, u, u, zero, one, sa)  # side a
    mesh.strip(b, b2, -sa, -sa, u, u, zero, one, -sa)  # side b
    for k, sgn in ((0, -1.0), (len(P) - 1, 1.0)):  # end caps
        T = _unit(st["P"][min(j[k] + 1, len(st["P"]) - 1)] - st["P"][max(j[k] - 1, 0)])
        q = np.array([a[k], b[k], b2[k], a2[k]])
        nn = np.tile(T * sgn, (4, 1))
        uv = np.array([[u[k], 0.0], [u[k], 1.0], [u[k] + thick, 1.0], [u[k] + thick, 0.0]])
        tris = np.array([[0, 1, 2], [0, 2, 3]])
        face = np.cross(q[1] - q[0], q[2] - q[0])
        if np.dot(face, T * sgn) < 0:
            tris = tris[:, ::-1]
        mesh.add(q, nn, uv, tris)


def solid(mesh, V, F):
    """A block or shoe: flat faces, each with its own vertices; UVs a planar map of the face in metres."""
    V = np.asarray(V, float)
    for f in F:
        q = V[list(f)]
        nrm = _unit(np.cross(q, np.roll(q, -1, axis=0)).sum(0))  # Newell's: the face's own way round, whatever its first corner
        if not np.isfinite(nrm).all() or np.linalg.norm(nrm) < 0.5:
            continue
        ax = _unit(q[1] - q[0])
        ay = np.cross(nrm, ax)
        uv = np.column_stack([(q - q[0]) @ ax, (q - q[0]) @ ay])
        tris = np.array(_ears(uv))
        mesh.add(q, np.tile(nrm, (len(q), 1)), uv, tris)


def _ears(uv):
    """Triangles of a simple polygon, anticlockwise in its own uv (a face seen from the side it faces), by clipping
    ears: a fan from the first corner folds over where the polygon is not convex."""
    idx = list(range(len(uv)))
    cr = lambda a, b, c: (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])  # noqa: E731
    out = []
    guard = 0
    while len(idx) > 3 and guard < 1000:
        guard += 1
        for k in range(len(idx)):
            i0, i1, i2 = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            a, b, c = uv[i0], uv[i1], uv[i2]
            if cr(a, b, c) <= 1e-12:
                continue
            if any(cr(a, b, uv[j]) >= 0 and cr(b, c, uv[j]) >= 0 and cr(c, a, uv[j]) >= 0 for j in idx if j not in (i0, i1, i2)):
                continue
            out.append([i0, i1, i2])
            idx.pop(k)
            break
        else:
            break
    if len(idx) == 3:
        out.append(idx)
    elif len(idx) > 3:  # no ear left to clip (collinear corners): fan what remains rather than lose it
        out += [[idx[0], idx[i], idx[i + 1]] for i in range(1, len(idx) - 1)]
    return out if out else [[0, i, i + 1] for i in range(1, len(uv) - 1)]


# --- stones and logs ---------------------------------------------------------------------------------------------------

def _ico():
    t = (1 + 5 ** 0.5) / 2
    V = np.array([[-1, t, 0], [1, t, 0], [-1, -t, 0], [1, -t, 0], [0, -1, t], [0, 1, t], [0, -1, -t], [0, 1, -t], [t, 0, -1], [t, 0, 1], [-t, 0, -1], [-t, 0, 1]], float)
    F = [[0, 11, 5], [0, 5, 1], [0, 1, 7], [0, 7, 10], [0, 10, 11], [1, 5, 9], [5, 11, 4], [11, 10, 2], [10, 7, 6], [7, 1, 8],
         [3, 9, 4], [3, 4, 2], [3, 2, 6], [3, 6, 8], [3, 8, 9], [4, 9, 5], [2, 4, 11], [6, 2, 10], [8, 6, 7], [9, 8, 1]]
    V = _unit(V)
    mid = {}
    out = []
    Vl = list(V)
    for a, b, c in F:  # one subdivision: 80 faces
        def m(i, j):
            key = (min(i, j), max(i, j))
            if key not in mid:
                Vl.append(_unit((Vl[i] + Vl[j]) / 2))
                mid[key] = len(Vl) - 1
            return mid[key]
        ab, bc, ca = m(a, b), m(b, c), m(c, a)
        out += [[a, ab, ca], [b, bc, ab], [c, ca, bc], [ab, bc, ca]]
    return np.array(Vl), np.array(out)


ICO = _ico()


def stone(mesh, centre, size, flat, rng):
    """A rounded stone, size across, `flat` its height over its width; its base a little below centre's z."""
    V, F = ICO
    bump = 1.0 + 0.12 * rng.standard_normal(len(V))
    yaw = rng.uniform(0, 2 * np.pi)
    R = np.array([[math.cos(yaw), -math.sin(yaw), 0], [math.sin(yaw), math.cos(yaw), 0], [0, 0, 1]])
    sc = np.array([size / 2 * rng.uniform(0.9, 1.1), size / 2 * rng.uniform(0.75, 0.95), size / 2 * flat])
    Q = (V * bump[:, None] * sc) @ R.T
    Q[:, 2] = np.maximum(Q[:, 2], -sc[2] * 0.6)  # a flattened underside, sunk in the ground
    P = Q + np.asarray(centre, float)
    Nn = _unit((V * bump[:, None] / sc) @ R.T)
    uv = P[:, :2]
    mesh.add(P, Nn, uv, F)


def log(mesh, a, b, r0, r1=None, seg=10):
    """A log from a to b (3D), radius r0 tapering to r1; u along it in metres, v round it 0 to 1."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    r1 = r0 if r1 is None else r1
    ax = _unit(b - a)
    side = _unit(np.cross(ax, UP if abs(ax[2]) < 0.9 else np.array([1.0, 0, 0])))
    up = np.cross(side, ax)
    L = float(np.linalg.norm(b - a))
    ang = np.linspace(0, 2 * np.pi, seg + 1)
    ring = np.cos(ang)[:, None] * side + np.sin(ang)[:, None] * up
    A, B = a + ring * r0, b + ring * r1
    mesh.strip(A, B, ring, ring, np.zeros(seg + 1), np.full(seg + 1, L), ang / (2 * np.pi), ang / (2 * np.pi), ring)
    for c, rr, sgn, ringP in ((a, r0, -1.0, A), (b, r1, 1.0, B)):  # end grain
        P = np.vstack([c, ringP[:-1]])
        tris = np.array([[0, 1 + i, 1 + (i + 1) % seg] for i in range(seg)])
        if np.dot(np.cross(P[1] - P[0], P[2] - P[0]), ax * sgn) < 0:
            tris = tris[:, ::-1]
        uv = np.column_stack([(P - c) @ side, (P - c) @ up])
        mesh.add(P, np.tile(ax * sgn, (len(P), 1)), uv, tris)


def stones_and_logs(site, stones, ms, ml):
    """The stones (as hollow.py placed them, from layout.json's list) and the dead wood (as land.py and garden.py set
    it out)."""
    import garden
    rng = np.random.default_rng(31)
    for s in stones or []:
        kind, (x, y, z), size = s["kind"], s["position_m"], s.get("size_m")
        if kind.startswith("log") or size is None:
            continue
        flat = {"stepping stone": 0.3, "step stone": 0.35, "seep rock": 0.7, "sitting boulder": 0.75}.get(kind, 0.55)
        zc = z - size * flat * 0.5 if kind == "stepping stone" else z + size * flat * 0.15
        if s.get("top_m") is not None:  # from its foot (z, sunk 0.12 into the ground) up to its top
            foot = z - 0.12
            hgt = max(float(s["top_m"]) - foot, 0.1)
            flat = hgt / 0.8 / size  # half-height above centre is size/2*flat; the underside is cut at 0.6 of it
            zc = foot + 0.6 * size / 2 * flat
        stone(ms, (x, y, zc), size, flat, rng)
    if not stones:  # on its own: the stepping stones land.py sets out
        for q, size, _ in site.stones:
            stone(ms, (q[0], q[1], site.h1(*q) + 0.04 - size * 0.15), size, 0.3, rng)
    pc = site.pc
    bank_end, water_end = pc + np.array([-2.4, -0.4]), pc + np.array([-0.7, -0.05])
    log(ml, (*bank_end, site.h1(*bank_end) + 0.18), (*water_end, land.WL - 0.02), 0.2, 0.13)  # the dead trunk into the pool
    dw = garden.deadwood(site)
    lp, ax = dw["log"], site.bog_axis
    g = site.h1(*lp)
    log(ml, (*(lp - ax * 1.3), g + 0.1), (*(lp + ax * 1.3), g + 0.06), 0.18, 0.14)  # the log in the bog
    sp = dw["stump"]
    g = site.h1(*sp)
    log(ml, (sp[0], sp[1], g - 0.1), (sp[0], sp[1], g + 0.42), 0.26, 0.22)  # the stump
    for k in range(3):  # its branch pile
        bp = sp + np.array([0.75 + 0.08 * k, -0.45 - 0.06 * k])
        d = np.array([math.cos(0.4 + 1.1 * k), math.sin(0.4 + 1.1 * k)]) * 0.7
        gb = site.h1(*bp)
        log(ml, (*(bp - d), gb + 0.06 + 0.07 * k), (*(bp + d), gb + 0.05 + 0.06 * k), 0.05, 0.035, seg=6)


# --- the glb ---------------------------------------------------------------------------------------------------------

def to_gltf(P):
    """Plan (x, y, z up) to glTF (x, y up, z toward the viewer): (x, z, -y)."""
    P = np.asarray(P, np.float32)
    return np.column_stack([P[:, 0], P[:, 2], -P[:, 1]]).astype(np.float32)


def write_glb(path, meshes):
    """meshes: {material name: Mesh}. One node and mesh per material, positions and normals in glTF axes."""
    buf = bytearray()
    views, accessors, gl_meshes, nodes, mats = [], [], [], [], []

    def add_view(data, target):
        while len(buf) % 4:
            buf.append(0)
        off = len(buf)
        buf.extend(data)
        views.append({"buffer": 0, "byteOffset": off, "byteLength": len(data), "target": target})
        return len(views) - 1

    for name, mesh in meshes.items():
        if not mesh.P:
            continue
        P = to_gltf(np.vstack(mesh.P))
        N = to_gltf(np.vstack(mesh.N))
        UV = np.vstack(mesh.UV).astype(np.float32)
        I = np.vstack(mesh.I).astype(np.uint32).ravel()
        base = len(accessors)
        accessors.append({"bufferView": add_view(P.tobytes(), 34962), "componentType": 5126, "count": len(P), "type": "VEC3",
                          "min": P.min(0).tolist(), "max": P.max(0).tolist()})
        accessors.append({"bufferView": add_view(N.tobytes(), 34962), "componentType": 5126, "count": len(N), "type": "VEC3"})
        accessors.append({"bufferView": add_view(UV.tobytes(), 34962), "componentType": 5126, "count": len(UV), "type": "VEC2"})
        accessors.append({"bufferView": add_view(I.tobytes(), 34963), "componentType": 5125, "count": len(I), "type": "SCALAR"})
        colour, rough = MATERIALS[name]
        mats.append({"name": name, "pbrMetallicRoughness": {"baseColorFactor": [*colour, 1.0], "metallicFactor": 0.0, "roughnessFactor": rough}})
        gl_meshes.append({"name": name, "primitives": [{"attributes": {"POSITION": base, "NORMAL": base + 1, "TEXCOORD_0": base + 2},
                                                         "indices": base + 3, "material": len(mats) - 1}]})
        nodes.append({"name": name, "mesh": len(gl_meshes) - 1})
    gltf = {"asset": {"version": "2.0", "generator": "Auxin bower-blender/studies/hollow/web.py"},
            "scene": 0, "scenes": [{"name": "garden_timber", "nodes": list(range(len(nodes)))}],
            "nodes": nodes, "meshes": gl_meshes, "materials": mats, "accessors": accessors, "bufferViews": views,
            "buffers": [{"byteLength": len(buf)}],
            "extras": {"about": "The hollow garden's timber and stones. glTF axes (y up), metres, origin at the design's origin: "
                                "three (x, y, z) = plan (x, z, -y). UVs on timber run along each piece in metres (u) and across it 0 to 1 (v)."}}
    js = json.dumps(gltf, separators=(",", ":")).encode()
    while len(js) % 4:
        js += b" "
    while len(buf) % 4:
        buf.append(0)
    total = 12 + 8 + len(js) + 8 + len(buf)
    out = struct.pack("<III", 0x46546C67, 2, total) + struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(buf), 0x004E4942) + bytes(buf)
    Path(path).write_bytes(out)
    return len(out)


def write_timber_glb(site, path, stones=None, elements=None):
    """garden-timber.glb: every timber element and the stones and logs. Returns its size and triangle counts."""
    els = elements if elements is not None else (list(site.timber.values()) if hasattr(site, "timber") else timber.all_elements(site))
    meshes = {k: Mesh() for k in MATERIALS}
    per = {}
    for e in els:
        m = meshes["garden_timber_dark" if e["kind"] == "kick" else ("garden_stone" if e["kind"] in ("stone_edging", "setts") else "garden_timber")]
        before = m.tris_count()
        for st in e["strakes"]:  # floors lie on bearers: their undersides are never seen
            strake(m, st, underside=e["kind"] not in ("deck", "tongue", "boardwalk", "platform", "stone_edging"))
        for V, F in e.get("solids", ()):
            solid(m, V, F)
        per[e["name"]] = m.tris_count() - before
    stones_and_logs(site, stones, meshes["garden_stone"], meshes["garden_log"])
    size = write_glb(path, meshes)
    tris = {k: m.tris_count() for k, m in meshes.items()}
    return {"bytes": size, "triangles": sum(tris.values()), "by_material": tris, "by_element": per}


# --- garden.json -------------------------------------------------------------------------------------------------------

def _r(a, n=3):
    return np.round(np.asarray(a, float), n).tolist()


def viewpoints(site, n=6):
    """Points on the centre channel from the boundary to the deck, and one on the deck under the crown: [x, y, ground]."""
    cp = site.paths["centre"]
    ss = np.linspace(0.6, float(cp["s"][-1]) - 0.6, n)
    out = []
    for s in ss:
        p, d, nl, hw, lev = site.path_frame("centre", float(s))
        out.append({"at": _r([p[0], p[1], lev]), "looking_toward": _r([site.c[0], site.c[1], 2.2]), "on": "centre channel"})
    sd = float(site.walk_s[int(np.argmin(np.hypot(*(site.walk - site.c).T)))])
    p, nn, hi, ho, z = site.deck_frame(sd)
    out.append({"at": _r([p[0], p[1], z]), "looking_toward": _r([site.c[0], site.c[1], site.crown_z]), "on": "the deck, under the crown"})
    return out


def write_garden_json(site, path, planting, stones=None, people=None):
    trees = planting["zones"]["north"]["specimens"]["trees"]
    paths = []
    for name, p in site.paths.items():
        k = 1  # every sample (0.25 m), so the labels end where the boards are laid
        paths.append({"name": name, "centreline": _r(p["points"][::k]), "width_m": _r(p["width"][::k], 2), "level_m": _r(p["level"][::k]),
                      "surface": ["timber boardwalk" if b >= land.BOARD_FROM else "bound gravel" for b in p["boardwalk"][::k]]})
    places = [{"name": nm, "outline": _r(pl["outline"]), "level_m": round(float(pl["level"]), 3), "note": pl["note"]} for nm, pl in site.places.items()]
    waters = [{"name": "pool", "outline": _r(site.water_outline(site.pc, land.WL, 7.0, 96)), "level_m": land.WL},
              {"name": "seep basin", "outline": _r(site.water_outline(site.basin, land.BASIN_WL, 0.8, 24)), "level_m": land.BASIN_WL}]
    for k, q in enumerate(site.bog_pools):
        waters.append({"name": f"bog pool {k + 1}", "outline": _r(site.water_outline(q["centre"], q["level"], q["r"] * 2.2, 40)), "level_m": round(q["level"], 3)})
    seats = []
    for name, sp in site.seat_specs.items():
        k = max(1, len(sp["s"]) // 60)
        back = np.array([timber.seat_back_side(sp, i) for i in range(0, len(sp["s"]), k)])
        seats.append({"name": name, "centreline": _r(sp["line"][::k]), "top_m": _r((sp["base_z"] + sp["z"])[::k]),
                      "back_toward": _r(sp["across"][::k] * back[:, None]), "has_back": [bool(v) for v in (sp["back"][::k] != 0)],
                      "on": sp.get("on", "berm")})
    data = {
        "frame": "Plan coordinates in metres, z up, origin at the design's origin (the Bower's crown centre). For three.js (glTF axes) "
                 "use (x, z, -y): plan +x is three +x, plan +y (north) is three -z, up is three +y. The way in from the street is from "
                 "the south (plan -y, three +z).",
        "setting": site.S["name"], "crown_z_m": site.crown_z, "piers": {k: _r(v) for k, v in site.piers.items()},
        "boundary": {"polygon": _r(site.boundary) if site.boundary is not None else None,
                     "level_m": _r(site.plot["edge"]["level_m"], 3) if getattr(site, "plot", None) else land.EDGE_LEVEL,
                     "note": "the park edge (plot-six.json, from the website's setting-out); level_m: the pavement's level at each point, "
                             "where the ground inside meets it" if getattr(site, "plot", None) else "the boundary polygon"},
        "paths": paths,
        "deck": {"outline": _r(site.deck_outline()), "level_m": [round(float(site.deck_level.min()), 3), round(float(site.deck_level.max()), 3)]},
        "places": places, "waters": waters,
        "trees": [{"species": t["species"], "position_m": t["position_m"], "height_m": t["height_m"],
                   "crown_width_m": t.get("crown_width_m", round(4.0 * t["height_m"] / 6.5, 2)), "stems": t.get("stems", 3), "edge": bool(t.get("edge"))} for t in trees],
        "seats": seats,
        "stones": [dict({"kind": s["kind"], "position_m": s["position_m"], "size_m": s.get("size_m")}, **({"top_m": s["top_m"]} if "top_m" in s else {}))
                   for s in (stones or [])],
        "viewpoints": {"eye_height_m": 1.6, "note": "each 'at' is [x, y, ground level]; add the eye height", "points": viewpoints(site)},
        "files": {"timber": "garden-timber.glb", "heights_and_masks": "layout.json (grid), layout_heights.bin, layout_masks.bin",
                  "planting": "planting.json", "senses": "senses.json"},
    }
    ed = getattr(site, "edging", None)
    if ed:  # the made edge: edging, gates, the seats on it (their ribbons are among "seats", "on": "edge")
        data["edge"] = {
            "note": "A stone edging along the park edge, inside it: width_m wide, its top up_m above the pavement (top_m per point, "
                    "every 0.5 m along each run's centreline), continuous but for the four gates. At each gate the edging turns out in "
                    "a cheek to the plot's flare end, and a flush band of stone setts (setts_polygon) fills the mouth, its top 4 mm over level_m inside the park edge and 4 mm "
                    "over the pavement as plot.json draws it beyond (at the north gate falling with the pavement to the promenade). The "
                    "edge seats ride the edging's centreline. All of it is in garden-timber.glb (garden_stone: edging and setts).",
            "width_m": ed["width_m"], "up_m": ed["up_m"], "material": "garden stone",
            "runs": [{"from_gate": r["from_gate"], "to_gate": r["to_gate"], "centreline": _r(r["line"][::5]), "top_m": _r(r["top"][::5])} for r in ed["runs"]],
            "gates": [{"name": n, "centre": _r(m["centre"]), "travel_out": _r(m["out"]), "clear_m": m["clear_m"], "level_m": round(m["level"], 3),
                       "setts_polygon": _r(m["polygon"])} for n, m in ed["mouths"].items()],
            "seats": [n for n in site.seat_specs if n.startswith("edge_seat")]}
    if people:
        data["people"] = people
        data["files"].update({"people": "garden-people.glb (still figures, one named mesh each, origin at its position_m)",
                              "walkers": "garden-walkers.glb (skinned walkers, each looping its walk in place at the origin, facing plan +x)",
                              "people_licence": "garden-people.LICENSE.txt"})
    text = json.dumps(data, separators=(",", ":"))
    Path(path).write_text(text, encoding="utf-8")
    return len(text)


if __name__ == "__main__":
    import sys
    import time
    import garden
    t0 = time.time()
    site = land.Site(land.load_design(land.design_arg(sys.argv)))
    out = Path(next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--out=")), "."))
    out.mkdir(parents=True, exist_ok=True)
    print(write_timber_glb(site, out / "garden-timber.glb"))
    if "--json" in sys.argv:
        print(write_garden_json(site, out / "garden.json", garden.plan(site)))
    print(f"{time.time() - t0:.1f} s")


def setts_top_check(site):
    """Each gate's setts as written to garden-timber.glb (web.solid's own triangles): the top triangles sampled on a
    5 cm grid over the setts' polygon, against the surface a person stands on around them (plot.json's pavement, the
    promenade floor where that lies higher, the gate's level inside the park): the top should stand 0.2 to 0.6 cm
    over it everywhere. Also every upward face's triangles wound to face up. Returns (line, ok) per gate."""
    out = []
    ed = getattr(site, "edging", None)
    if not ed:
        return out
    for name, m in ed["mouths"].items():
        poly = np.asarray(m["polygon"], float)
        V, F = timber.draped_setts(site, poly, m["level"])
        mesh = Mesh()
        solid(mesh, V, F)
        P = np.vstack(mesh.P).astype(float)
        T = np.vstack(mesh.I).astype(int) if mesh.I else np.zeros((0, 3), int)
        T = T - 0  # indices are already global in the mesh
        a, b, c = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]
        nz = np.cross(b - a, c - a)
        nz = nz / np.maximum(np.linalg.norm(nz, axis=1, keepdims=True), 1e-12)
        top = nz[:, 2] > 0.5
        zmin = float(P[:, 2].min())
        down = int(np.sum((nz[:, 2] < -0.5) & ((a[:, 2] + b[:, 2] + c[:, 2]) / 3 > zmin + 1e-4)))  # the bottom faces down, as it should
        tops = T[top]
        lo, hi = poly.min(0), poly.max(0)
        gx, gy = np.meshgrid(np.arange(lo[0], hi[0] + 1e-9, 0.05), np.arange(lo[1], hi[1] + 1e-9, 0.05))
        Q = np.column_stack([gx.ravel(), gy.ravel()])
        Q = Q[land.inside_polygon(Q[:, 0], Q[:, 1], poly)]
        z = np.full(len(Q), -np.inf)
        for t3 in tops:
            A, B, C = P[t3]
            det = (B[1] - C[1]) * (A[0] - C[0]) + (C[0] - B[0]) * (A[1] - C[1])
            if abs(det) < 1e-14:
                continue
            l1 = ((B[1] - C[1]) * (Q[:, 0] - C[0]) + (C[0] - B[0]) * (Q[:, 1] - C[1])) / det
            l2 = ((C[1] - A[1]) * (Q[:, 0] - C[0]) + (A[0] - C[0]) * (Q[:, 1] - C[1])) / det
            l3 = 1 - l1 - l2
            inn = (l1 >= -1e-6) & (l2 >= -1e-6) & (l3 >= -1e-6)
            z = np.where(inn, np.maximum(z, l1 * A[2] + l2 * B[2] + l3 * C[2]), z)
        found = np.isfinite(z)
        inside = site.garden_edge(Q[:, 0], Q[:, 1]) > 0
        surf = np.where(inside, np.maximum(site.h_grid_v(Q[:, 0], Q[:, 1]), m["level"]), site.visible_surface(Q[:, 0], Q[:, 1], m["level"]))
        surf = np.where(inside & np.isfinite(site.pave_exact(Q[:, 0], Q[:, 1])), site.pave_exact(Q[:, 0], Q[:, 1]), surf)
        d = np.where(found, z - surf, np.nan)
        kl, kh = int(np.nanargmin(d)), int(np.nanargmax(d))
        ok = found.all() and np.nanmin(d) >= 0.002 - 1e-6 and np.nanmax(d) <= 0.006 + 1e-6 and down == 0
        out.append((f"setts {name} gate top as exported, over the surface around it on a 5 cm grid: {np.nanmin(d) * 100:+.2f} cm "
                    f"(at ({Q[kl, 0]:.2f},{Q[kl, 1]:.2f})) to {np.nanmax(d) * 100:+.2f} cm (at ({Q[kh, 0]:.2f},{Q[kh, 1]:.2f})), want +0.2 to +0.6; "
                    f"{len(Q)} samples, {int((~found).sum())} not under a top face; {int(top.sum())} top triangles face up, {down} upper triangles face down", ok))
    return out
